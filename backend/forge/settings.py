"""Soteria Forge API settings. Everything environment-specific comes from env vars
(the server's deploy/vps/.env, `.env`
locally)."""

import base64
import hashlib
import os
import re
from pathlib import Path

import dj_database_url
from corsheaders.defaults import default_headers
from django.core.exceptions import ImproperlyConfigured

from forge.logs import split_handlers

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


DEBUG = env_bool("DJANGO_DEBUG")
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is off")
    SECRET_KEY = "dev-only-insecure-key"  # noqa: S105

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
# Only Django admin uses cookies/CSRF (the API authenticates with Django access tokens),
# and it must be served over https on the same host.
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "apps.tenants",
    "apps.accounts",
    "apps.audit",
    "apps.engage",
    "apps.learning",
    "apps.assessments",
    "apps.gamification",
    "apps.coach",
    "apps.standards",
    "apps.games",
    "apps.builder",
    "apps.reports",
    "apps.library",
    "apps.assets",
    "apps.arcade",
    "apps.practical",
    "apps.programs",
    "apps.workforce",
    "apps.crm",
    "apps.notify",
    "apps.mailer",
    "apps.support",
    "apps.suggestions",
    "apps.errorlog",
    # Before oauth2_provider so its templates (consent page) override the toolkit's.
    "apps.mcp",
    "oauth2_provider",
]

MIDDLEWARE = [
    "forge.health.HealthCheckMiddleware",
    # Request id + source address for audit entries and log lines (apps/audit/context.py).
    "apps.audit.context.RequestContextMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # After auth so Django admin staff can be recognized; see apps/tenants/rls.py.
    "apps.tenants.rls.RlsMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "forge.urls"
WSGI_APPLICATION = "forge.wsgi.application"
ASGI_APPLICATION = "forge.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

# RlsMiddleware keeps the tenant in a *session* setting and resets it after each
# request. Transaction-mode poolers (pgbouncer / Supabase port 6543) hand the same
# server connection to different requests mid-session, which could expose one
# tenant's rows to another. Use a direct or session-mode connection string.
if any(m in os.environ.get("DATABASE_URL", "") for m in (":6543", "pgbouncer=true")):
    raise RuntimeError(
        "DATABASE_URL points at a transaction-mode pooler; row-level security needs "
        "a direct or session-mode Postgres connection"
    )
# The API runs under ASGI (uvicorn), where Django runs each sync view in a fresh
# executor thread. A persistent connection (CONN_MAX_AGE > 0) stays open in that
# thread's local storage after the request, so idle connections pile up until
# Postgres refuses new ones ("remaining connection slots are reserved", seen on the
# VPS 2026-12-11 with 87 idle forge_app connections). Django's docs say to disable
# persistent connections in async mode, so close each connection at the end of the
# request by default. DB_CONN_MAX_AGE can raise it for a purely sync (WSGI) process.
DB_CONN_MAX_AGE = int(os.environ.get("DB_CONN_MAX_AGE", "0"))
DATABASES = {
    "default": dj_database_url.config(
        env="DATABASE_URL",
        default="postgres://forge:forge@localhost:5433/forge",
        conn_max_age=DB_CONN_MAX_AGE,
        conn_health_checks=DB_CONN_MAX_AGE > 0,
    )
}
# AWS: an RDS-managed secret holds the owner's username/password as separate values,
# so the connection can be given in parts instead of one DATABASE_URL.
if not os.environ.get("DATABASE_URL") and os.environ.get("DB_HOST"):
    DATABASES["default"].update(
        HOST=os.environ["DB_HOST"],
        PORT=os.environ.get("DB_PORT", "5432"),
        NAME=os.environ.get("DB_NAME", "forge"),
        USER=os.environ.get("DB_USER", "forge"),
        PASSWORD=os.environ.get("DB_PASSWORD", ""),
    )
    DATABASES["default"].setdefault("OPTIONS", {})["sslmode"] = os.environ.get(
        "DB_SSLMODE", "require"
    )

# The web process connects as the RLS-bound runtime role (apps/tenants/dbroles.py);
# migrations and `ensure_app_role` run with DB_USE_OWNER=1 as the owner.
if os.environ.get("DB_APP_PASSWORD") and not env_bool("DB_USE_OWNER"):
    DATABASES["default"]["USER"] = os.environ.get("DB_APP_USER", "forge_app")
    DATABASES["default"]["PASSWORD"] = os.environ["DB_APP_PASSWORD"]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# --- Cache ---------------------------------------------------------------------
# Rate-limit counters and the audit de-duplication window. With FORGE_CACHE_URL (a
# redis:// URL) every API instance shares them; otherwise each instance counts on its
# own. Deliberately not REDIS_URL: the go-live plan removes that unused variable (D7).
if os.environ.get("FORGE_CACHE_URL"):
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": os.environ["FORGE_CACHE_URL"],
            "KEY_PREFIX": "forge",
        }
    }

# --- API ---------------------------------------------------------------------
REST_FRAMEWORK = {
    # Django-issued access tokens only: no session/basic auth on the API.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.TokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["apps.accounts.permissions.IsActiveMember"],
    "DEFAULT_SCHEMA_CLASS": "forge.schema.ForgeAutoSchema",
    "UNAUTHENTICATED_USER": None,
    # Per-IP limits on public endpoints (apps/accounts/throttles.py).
    "DEFAULT_THROTTLE_RATES": {
        "pin_login": os.environ.get("FORGE_PIN_LOGIN_RATE", "30/min"),
        "public_sign_up": os.environ.get("FORGE_PUBLIC_SIGN_UP_RATE", "10/hour"),
        "public_lead": os.environ.get("FORGE_PUBLIC_LEAD_RATE", "10/hour"),
        "public_otis": os.environ.get("FORGE_PUBLIC_OTIS_RATE", "40/hour"),
        "public_verify": os.environ.get("FORGE_PUBLIC_VERIFY_RATE", "60/hour"),
        "password_login": os.environ.get("FORGE_PASSWORD_LOGIN_RATE", "30/min"),
        "password_reset": os.environ.get("FORGE_PASSWORD_RESET_RATE", "10/hour"),
        "mfa_verify": os.environ.get("FORGE_MFA_VERIFY_RATE", "30/min"),
        "passkey_sign_in": os.environ.get("FORGE_PASSKEY_SIGN_IN_RATE", "30/min"),
        "superadmin_door": os.environ.get("FORGE_SUPERADMIN_DOOR_RATE", "10/hour"),
        "tenant_lookup": os.environ.get("FORGE_TENANT_LOOKUP_RATE", "10/min"),
        "email_code_start": os.environ.get("FORGE_EMAIL_CODE_START_RATE", "10/hour"),
        "email_code_verify": os.environ.get("FORGE_EMAIL_CODE_VERIFY_RATE", "30/min"),
        # A tenant admin's "test connection" to their own LRS makes an outbound request.
        "lrs_check": os.environ.get("FORGE_LRS_CHECK_RATE", "30/hour"),
    },
    # Proxies in front of the API that append to X-Forwarded-For (the server's Traefik proxy: 1).
    # The client is the address that many hops back; a client-sent header can't spoof it.
    "NUM_PROXIES": int(os.environ.get("FORGE_TRUSTED_PROXIES", "1")),
}
SPECTACULAR_SETTINGS = {
    "TITLE": "Soteria Forge API",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Separate request and response components, so a response lists every field the
    # server always sends (the zod contract test in libs/shared relies on it).
    "COMPONENT_SPLIT_REQUEST": True,
    # Several models have a `status` field; name each choice set explicitly.
    "ENUM_NAME_OVERRIDES": {
        "TenantStatusEnum": "apps.tenants.models.Tenant.Status",
        "MemberStatusEnum": "apps.accounts.models.Member.Status",
        "PublishStatusEnum": "apps.learning.models.PublishStatus",
        "OfflineReasonEnum": "apps.learning.serializers.OFFLINE_REASONS",
        "OfflineAvailabilityEnum": "apps.learning.serializers.OFFLINE_AVAILABILITY",
        "ReasonsEnum": ["inactive", "overdue", "behind", "low_scores", "missed_sessions"],
        "CoachAgentEnum": "apps.coach.profiles.Agent.choices",
        "RoleEnum": "apps.accounts.models.Role",
        # Live classroom: a trainer's per-person exception for mic, camera or screen.
        "PersonRightEnum": "apps.engage.serializers.RIGHT_CHOICES",
        # Email languages (apps/mailer/content.py LANGS); "" (tenant default) is a BlankEnum.
        "EmailLanguageEnum": "apps.mailer.content.LANGS",
        # The Ideas board has its own "category" choices; name them so they
        # do not collide with the support ticket categories, which keep their
        # original CategoryEnum name so the published schema does not change.
        "IdeaCategoryEnum": "apps.suggestions.models.Category",
        "CategoryEnum": "apps.support.models.Category",
        # Report a problem reasons get their own name, and the coach review queue keeps
        # its ReasonEnum name (two "reason" fields would otherwise rename it).
        "ReasonEnum": ["thumbs_down", "abstained", "blocked"],
        "ProblemReasonEnum": "apps.support.models.ProblemReason",
        "AssignableRoleEnum": "apps.accounts.models.ASSIGNABLE_ROLES",
        "BadgeKindEnum": "apps.gamification.models.Badge.Kind",
        "CoachReviewStatusEnum": "apps.coach.models.Exchange.ReviewStatus",
        "CoachRatingEnum": "apps.coach.models.Exchange.Rating",
        "PracticalSkillResultEnum": "apps.practical.models.SkillResult",
        "PracticalResultEnum": "apps.practical.models.OverallResult",
        "ProgramKindEnum": "apps.programs.models.Program.Kind",
        "OfferingStatusEnum": "apps.programs.models.Offering.Status",
        "RegistrationKindEnum": "apps.programs.models.Registration.Kind",
        "RegistrationStatusEnum": "apps.programs.models.Registration.Status",
    },
}

# Angular apps: learner on <tenant>.<root>, superadmin on app.<root>, the storefront on
# the apex, and admin on <tenant>.<admin root> (docs/archive/railway-go-live-plan.md, D2). Each
# pattern allows exactly one label under its root.
ROOT_DOMAIN = os.environ.get("FORGE_ROOT_DOMAIN", "soteriaforge.com")

# Training matrix rules engine (apps/workforce/rules.py): auto (Rust forge_matrix when
# installed, else Python), rust, or python.
FORGE_MATRIX_ENGINE = os.environ.get("FORGE_MATRIX_ENGINE", "auto")
ADMIN_ROOT_DOMAIN = os.environ.get("FORGE_ADMIN_ROOT_DOMAIN", f"admin.{ROOT_DOMAIN}")
# Platform hosts that never run our apps (SCORM content, static files, the API itself)
# are left out: a script there must not be able to spend the refresh cookie. Keep
# SCORM content on a separate registrable domain anyway (docs/archive/railway-go-live-plan.md, D9).
# The Unity builds on games.<root> and the stand-alone fire trainer are on that list too:
# they only call the cmi5/xAPI paths, which accept any origin anyway (apps/standards/apps.py).
CORS_UNTRUSTED_LABELS = (
    "api",
    "content",
    "static",
    "assets",
    "cdn",
    "media",
    "files",
    "games",
    "firetrainer",
)
_untrusted = "|".join(CORS_UNTRUSTED_LABELS)
CORS_ALLOWED_ORIGIN_REGEXES = [
    rf"^https://(?!(?:{_untrusted})\.)([a-z0-9-]+\.)?{re.escape(domain)}$"
    for domain in (ROOT_DOMAIN, ADMIN_ROOT_DOMAIN)
]
CORS_ALLOWED_ORIGINS = env_list("CORS_EXTRA_ORIGINS")
# The native Forge Immersive apps (apple/) call the API directly, so they need no CORS
# origin. The old Capacitor shell's capacitor://localhost was retired with it.
# Bearer token + the host-resolved tenant (apps/accounts/authentication.py), and the
# client marker the refresh endpoint requires alongside its cookie.
# `x-experience-api-version` is sent by cmi5 Assignable Units (apps/standards/cmi5.py).
# `idempotency-key` rides on a graded quiz submission (POST /api/lessons/<id>/attempts) so
# a resend after a dropped connection doesn't spend a second attempt. The web apps call
# api.<domain> from another origin, so any custom header the browser sends has to be
# listed here or the preflight fails and the request never leaves the browser. Leaving
# it out (2026-12-10 to 12-16) meant "Submit quiz" on every final exam failed on the web.
CORS_ALLOW_HEADERS = (
    *default_headers,
    "x-forge-tenant",
    "x-forge-client",
    "x-experience-api-version",
    "idempotency-key",
)
# The refresh token travels in an HttpOnly cookie on /api/auth/.
CORS_ALLOW_CREDENTIALS = True
# Report exports name their file here; the admin app reads it cross-origin.
CORS_EXPOSE_HEADERS = ["Content-Disposition"]
if DEBUG:
    CORS_ALLOWED_ORIGIN_REGEXES.append(r"^http://([a-z0-9-]+\.)?localhost(:\d+)?$")

# --- Passkeys: Face ID / Touch ID / Windows Hello (apps/accounts/passkeys.py) ---
# Passkeys belong to the root domain, so one passkey works on every Forge site under it:
# <tenant>.<root>, <tenant>.admin.<root> and app.<root>. The API only accepts a passkey
# answer from those app origins (the CORS allow-list above), never from content/files.
PASSKEYS_ENABLED = env_bool("FORGE_PASSKEYS_ENABLED", True)
PASSKEY_RP_ID = os.environ.get("FORGE_PASSKEY_RP_ID", ROOT_DOMAIN)
PASSKEY_RP_NAME = os.environ.get("FORGE_PASSKEY_RP_NAME", "Soteria Forge")
PASSKEY_CHALLENGE_TTL = int(os.environ.get("FORGE_PASSKEY_CHALLENGE_TTL_SECONDS", "300"))
PASSKEYS_PER_MEMBER = int(os.environ.get("FORGE_PASSKEYS_PER_MEMBER", "10"))

# The Forge Android app. Android writes "android:apk-key-hash:<sha256 of the signing
# certificate>" into a passkey answer instead of a web origin, so the app's signing
# certificate fingerprints are listed here (the SHA-256 values Play Console shows under
# App integrity, "AA:BB:..." form, comma separated: the Play app-signing key, plus the
# upload or debug key for test builds). The storefront serves the same list in
# /.well-known/assetlinks.json so Android lets the app use the website's passkeys.
ANDROID_APP_PACKAGE = os.environ.get("FORGE_ANDROID_PACKAGE", "com.soteriaforge.learner").strip()
ANDROID_APP_CERT_SHA256 = [
    part.strip().upper()
    for part in os.environ.get("FORGE_ANDROID_CERT_SHA256", "").split(",")
    if part.strip()
]


def _apk_key_hash_origin(fingerprint: str) -> str | None:
    """A Play Console fingerprint ("AA:BB:...", 32 bytes) as the origin Android signs."""
    try:
        raw = bytes.fromhex(fingerprint.replace(":", ""))
    except ValueError:
        return None
    if len(raw) != 32:
        return None
    return "android:apk-key-hash:" + base64.urlsafe_b64encode(raw).decode().rstrip("=")


PASSKEY_ANDROID_ORIGINS = [
    o for o in (_apk_key_hash_origin(f) for f in ANDROID_APP_CERT_SHA256) if o
]

# --- Sign-in (apps/accounts/auth_views.py) ------------------------------------
AUTH_ACCESS_TTL = int(os.environ.get("AUTH_ACCESS_TTL_SECONDS", "900"))
AUTH_REFRESH_TTL = int(os.environ.get("AUTH_REFRESH_TTL_SECONDS", str(14 * 86400)))
# Absolute session lifetime, however often the session is refreshed.
AUTH_SESSION_MAX_AGE = int(os.environ.get("AUTH_SESSION_MAX_AGE_SECONDS", str(30 * 86400)))
# Admin sessions (SOC 2 CC6.1): end after 12 idle hours and 24 hours at most.
AUTH_PRIVILEGED_ROLES = frozenset(
    env_list("AUTH_PRIVILEGED_ROLES") or ["superadmin", "tenant_admin"]
)
AUTH_PRIVILEGED_REFRESH_TTL = int(os.environ.get("AUTH_PRIVILEGED_REFRESH_TTL_SECONDS", "43200"))
AUTH_PRIVILEGED_SESSION_MAX_AGE = int(
    os.environ.get("AUTH_PRIVILEGED_SESSION_MAX_AGE_SECONDS", "86400")
)
AUTH_RESET_TTL = 3600
# Expired tokens are kept this long for investigations, then purge_expired deletes them.
AUTH_EXPIRED_TOKEN_GRACE_DAYS = 30
AUTH_INVITE_TTL = 7 * 86400
AUTH_LOCKOUT_ATTEMPTS = 5
AUTH_LOCKOUT_SECONDS = 900
# Each lock in a row lasts this many times longer, up to MAX_STEPS growths (16 h).
AUTH_LOCKOUT_GROWTH = 4
AUTH_LOCKOUT_MAX_STEPS = 3
# Per-tenant budget of failed PIN attempts in a rolling window (apps/accounts/guard.py).
# Over it, PIN sign-in pauses for the tenant except on devices members used before.
AUTH_PIN_TENANT_FAILURES = int(os.environ.get("FORGE_PIN_TENANT_FAILURES", "100"))
AUTH_PIN_TENANT_WINDOW = int(os.environ.get("FORGE_PIN_TENANT_WINDOW_SECONDS", "900"))
# Signed token naming the members who signed in on a browser or app (guard.py).
AUTH_DEVICE_COOKIE_NAME = "forge_device"
AUTH_DEVICE_TTL = 365 * 86400
AUTH_COOKIE_NAME = "forge_refresh"
# "Lax" works when the app and API share a site (*.soteriaforge.com); a frontend on
# another site (e.g. *.vercel.app previews) needs "None" (always with Secure).
AUTH_COOKIE_SAMESITE = os.environ.get("AUTH_COOKIE_SAMESITE", "Lax")
# Base URL for emailed links; defaults to the member's tenant host.
AUTH_LINK_BASE_URL = os.environ.get("AUTH_LINK_BASE_URL", "")
# Emailed sign-in codes for the mobile app (apps/accounts/email_code.py).
AUTH_EMAIL_CODE_TTL = int(os.environ.get("AUTH_EMAIL_CODE_TTL_SECONDS", "600"))
AUTH_EMAIL_CODE_ATTEMPTS = 5
# A new code for the same email is not sent more often than this.
AUTH_EMAIL_CODE_RESEND_SECONDS = 30
# Two-step sign-in (apps/accounts/mfa.py). Roles that must enrol an authenticator app;
# with enforcement on, the API serves them only sign-in and enrolment until they do.
MFA_REQUIRED_ROLES = frozenset(
    env_list("FORGE_MFA_REQUIRED_ROLES") or ["superadmin", "tenant_admin"]
)
MFA_ENFORCED = env_bool("FORGE_MFA_ENFORCED", True)
# Fernet key (urlsafe base64, 32 bytes) for secrets stored in the database, such as
# authenticator seeds. Derived from DJANGO_SECRET_KEY when unset; set it explicitly
# in production so rotating the secret key doesn't strand enrolled authenticators.
FIELD_ENCRYPTION_KEY = os.environ.get("FORGE_FIELD_ENCRYPTION_KEY", "")
# The private superadmin sign-in page (apps/accounts/door.py), reached at
# https://app.<root>/door#<key>. Empty turns it off. The key only shows the page:
# the superadmin's password and authenticator code are still needed.
SUPERADMIN_DOOR_KEY = os.environ.get("FORGE_SUPERADMIN_DOOR_KEY", "").strip()
SUPERADMIN_DOOR_MIN_KEY_LENGTH = 32
# Kept in step with MIN_PASSWORD_LENGTH in libs/auth-ui set-password.component.ts.
PASSWORD_MIN_LENGTH = int(os.environ.get("FORGE_PASSWORD_MIN_LENGTH", "8"))
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": PASSWORD_MIN_LENGTH},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Email -------------------------------------------------------------------------
# FORGE_EMAIL_TRANSPORT: "smtp" (below) or "ghl" (GoHighLevel LC Email through the
# GHL_TOKEN / GHL_LOCATION_ID integration; every recipient becomes a GHL contact).
EMAIL_TRANSPORT = os.environ.get("FORGE_EMAIL_TRANSPORT", "smtp").strip().lower()
if EMAIL_TRANSPORT not in ("smtp", "ghl"):
    raise ImproperlyConfigured("FORGE_EMAIL_TRANSPORT must be smtp or ghl")
# Every email goes through apps.mailer (queue, retries, throttle, bounces); see
# docs/email.md. Production sends through the Bluehost mailbox no-reply@<root> over
# SMTP: EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend plus EMAIL_HOST,
# EMAIL_PORT (465 + EMAIL_USE_SSL=true, or 587 + EMAIL_USE_TLS=true), EMAIL_HOST_USER
# (the full mailbox address) and EMAIL_HOST_PASSWORD. Unset, emails print to the log.
_mail_backend = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
# Read here, passed through MAILERS (Django refuses the old EMAIL_HOST* settings with it).
_mail_host = os.environ.get("EMAIL_HOST", "")
_mail_user = os.environ.get("EMAIL_HOST_USER", "")
_mail_password = os.environ.get("EMAIL_HOST_PASSWORD", "")
# For messages only (send_test_email).
MAIL_HOST_LABEL = _mail_host
_mail_ssl = env_bool("EMAIL_USE_SSL", False)
MAILERS = {
    "default": {
        "BACKEND": _mail_backend,
        "OPTIONS": (
            {
                "host": _mail_host,
                "port": int(os.environ.get("EMAIL_PORT", "465" if _mail_ssl else "587")),
                "username": _mail_user,
                "password": _mail_password,
                # Implicit TLS (465) and STARTTLS (587) can't both be on.
                "use_ssl": _mail_ssl,
                "use_tls": False if _mail_ssl else env_bool("EMAIL_USE_TLS", True),
                "timeout": int(os.environ.get("EMAIL_TIMEOUT_SECONDS", "20")),
            }
            if _mail_backend.endswith("smtp.EmailBackend")
            else {}
        ),
    }
}
# Support tickets (apps/support): who is emailed about every new ticket and learner
# reply. Comma-separated. The platform support desk answers every tenant's tickets.
SUPPORT_NOTIFY_EMAILS = [
    e.strip() for e in os.environ.get("FORGE_SUPPORT_NOTIFY_EMAIL", "").split(",") if e.strip()
]
# Also email each tenant's own admins about their tenant's tickets (they can always
# see and answer them in the admin app).
SUPPORT_NOTIFY_TENANT_ADMINS = env_bool("FORGE_SUPPORT_NOTIFY_TENANT_ADMINS")

# Ideas board (apps/suggestions): email a company's admins about every new Safety idea
# (other categories wait on the board). On by default; "false" turns it off.
SUGGESTIONS_SAFETY_EMAIL_ADMINS = env_bool("FORGE_SUGGESTIONS_SAFETY_EMAIL_ADMINS", True)

# --- Error log (apps/errorlog) -----------------------------------------------------
# Server errors and app crashes, kept per tenant; purge_expired deletes older entries.
ERROR_LOG_RETENTION_DAYS = int(os.environ.get("FORGE_ERROR_LOG_RETENTION_DAYS", "90"))
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", f"Soteria Forge <no-reply@{ROOT_DOMAIN}>")
# GHL sends "from" this instead of DEFAULT_FROM_EMAIL when set; the address must be on
# a sending domain verified in GHL (Settings > Email Services).
GHL_EMAIL_FROM = os.environ.get("GHL_EMAIL_FROM", "")
# Tag on contacts GHL creates for Forge email, to keep them out of marketing lists.
GHL_EMAIL_CONTACT_TAG = os.environ.get("GHL_EMAIL_CONTACT_TAG", "forge-transactional")
# Replies go to a person, not the no-reply mailbox (support@ forwards via ImprovMX).
EMAIL_REPLY_TO = os.environ.get("FORGE_EMAIL_REPLY_TO", f"support@{ROOT_DOMAIN}")
EMAIL_LOGO_URL = os.environ.get(
    "FORGE_EMAIL_LOGO_URL", f"https://app.{ROOT_DOMAIN}/assets/forge/logo/forge-shield-180.png"
)
# Sending limits, kept under the mail host's (Bluehost Professional Email: 200/hour and
# 500/day per mailbox; cPanel mail: 200/hour per domain). 0 = no limit.
EMAIL_PER_HOUR = int(os.environ.get("FORGE_EMAIL_PER_HOUR", "180"))
EMAIL_PER_DAY = int(os.environ.get("FORGE_EMAIL_PER_DAY", "480"))
# Reminders, digests and certificates stop this many short of a limit, so password
# resets, invites and sign-in codes still go out on a busy hour.
EMAIL_URGENT_RESERVE = int(os.environ.get("FORGE_EMAIL_URGENT_RESERVE", "30"))
EMAIL_MAX_ATTEMPTS = int(os.environ.get("FORGE_EMAIL_MAX_ATTEMPTS", "8"))
# How long to stop sending after the mail host says a limit was exceeded.
EMAIL_LIMIT_PAUSE_MINUTES = int(os.environ.get("FORGE_EMAIL_LIMIT_PAUSE_MINUTES", "30"))
EMAIL_LOG_RETENTION_DAYS = int(os.environ.get("FORGE_EMAIL_LOG_RETENTION_DAYS", "90"))
# Email learners their Certificate of Completion (PDF attached) when they finish a course.
EMAIL_CERTIFICATES = env_bool("FORGE_EMAIL_CERTIFICATES", True)
# Public page a certificate's QR code opens (the storefront's /verify/<code> page).
CERTIFICATE_VERIFY_URL = os.environ.get(
    "FORGE_CERTIFICATE_VERIFY_URL", f"https://{ROOT_DOMAIN}/verify"
).rstrip("/")
# Days before a certificate expires that the learner and tenant admins are reminded.
CERTIFICATE_REMIND_DAYS = sorted(
    {
        int(d)
        for d in os.environ.get("FORGE_CERTIFICATE_REMIND_DAYS", "90,60,30").split(",")
        if d.strip().isdigit() and int(d) > 0
    },
    reverse=True,
)
# Bounce notices are read from the sending mailbox over IMAP (empty host = off).
EMAIL_BOUNCE_IMAP_HOST = os.environ.get("EMAIL_BOUNCE_IMAP_HOST", "")
EMAIL_BOUNCE_IMAP_PORT = int(os.environ.get("EMAIL_BOUNCE_IMAP_PORT", "993"))
EMAIL_BOUNCE_IMAP_USER = os.environ.get("EMAIL_BOUNCE_IMAP_USER", _mail_user)
EMAIL_BOUNCE_IMAP_PASSWORD = os.environ.get("EMAIL_BOUNCE_IMAP_PASSWORD", _mail_password)
EMAIL_BOUNCE_IMAP_FOLDER = os.environ.get("EMAIL_BOUNCE_IMAP_FOLDER", "INBOX")

# Browser-facing WebSocket URL and server-side HTTP API URL may differ in containers.
LIVEKIT_URL = os.environ.get("LIVEKIT_URL", "")
LIVEKIT_API_URL = os.environ.get("LIVEKIT_API_URL", LIVEKIT_URL)
LIVEKIT_API_KEY = os.environ.get("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET = os.environ.get("LIVEKIT_API_SECRET", "")

# Forge Engage video: "livekit" (Forge's own media server) or "zoom" (embedded Zoom
# Meeting SDK, the instructor joins as the Zoom host). See docs/zoom-setup.md.
ENGAGE_VIDEO_PROVIDER = os.environ.get("ENGAGE_VIDEO_PROVIDER", "livekit").strip().lower()
if ENGAGE_VIDEO_PROVIDER not in {"livekit", "zoom"}:
    raise RuntimeError("ENGAGE_VIDEO_PROVIDER must be 'livekit' or 'zoom'.")
# Server-to-Server OAuth app: creates and ends meetings, fetches the host's ZAK.
ZOOM_ACCOUNT_ID = os.environ.get("ZOOM_ACCOUNT_ID", "")
ZOOM_S2S_CLIENT_ID = os.environ.get("ZOOM_S2S_CLIENT_ID", "")
ZOOM_S2S_CLIENT_SECRET = os.environ.get("ZOOM_S2S_CLIENT_SECRET", "")
# General app with the Meeting SDK enabled: signs the browser's join JWTs.
ZOOM_SDK_CLIENT_ID = os.environ.get("ZOOM_SDK_CLIENT_ID", "")
ZOOM_SDK_CLIENT_SECRET = os.environ.get("ZOOM_SDK_CLIENT_SECRET", "")
# The Zoom user (id or email) who hosts every class meeting; "me" is the account owner.
ZOOM_HOST_USER = os.environ.get("ZOOM_HOST_USER", "").strip() or "me"

# Push notifications to the Forge Immersive apps (docs/forge-immersive.md, "Phase 8"): an APNs
# auth key (.p8) from the Apple Developer account. Off (messages skipped) until all are set.
APNS_KEY_ID = os.environ.get("APNS_KEY_ID", "")
APNS_TEAM_ID = os.environ.get("APNS_TEAM_ID", "")
APNS_KEY = os.environ.get("APNS_KEY", "").replace("\\n", "\n")
# The Android app's notifications go through Firebase Cloud Messaging: the JSON key of a
# Firebase service account (docs/android-push.md). Off (Android devices skipped) until set.
# Like APNS_KEY, it may be given on one line with "\n" for the key's line breaks.
FCM_SERVICE_ACCOUNT = os.environ.get("FCM_SERVICE_ACCOUNT", "").strip()
# Send right after the commit from a background thread; `send_push` (cron) catches up.
PUSH_SEND_ON_COMMIT = env_bool("PUSH_SEND_ON_COMMIT", True)

# The iPhone/iPad app's update check (GET /api/app/ios). Set FORGE_IOS_LATEST_VERSION when
# a new build is on the App Store (the app shows "Update available"), and raise
# FORGE_IOS_MINIMUM_VERSION only when older builds must stop (an API change they can't
# handle): below it the app shows "Update required" and nothing else. Versions are the
# app's marketing version ("1.4" or "1.4.2"). Empty = no prompt.
FORGE_IOS_LATEST_VERSION = os.environ.get("FORGE_IOS_LATEST_VERSION", "").strip()
FORGE_IOS_MINIMUM_VERSION = os.environ.get("FORGE_IOS_MINIMUM_VERSION", "").strip()
FORGE_IOS_STORE_URL = os.environ.get("FORGE_IOS_STORE_URL", "").strip()
FORGE_IOS_UPDATE_NOTE = os.environ.get("FORGE_IOS_UPDATE_NOTE", "").strip()
# The same for the Android app (GET /api/app/android): versionName values, Play link.
FORGE_ANDROID_LATEST_VERSION = os.environ.get("FORGE_ANDROID_LATEST_VERSION", "").strip()
FORGE_ANDROID_MINIMUM_VERSION = os.environ.get("FORGE_ANDROID_MINIMUM_VERSION", "").strip()
FORGE_ANDROID_STORE_URL = os.environ.get(
    "FORGE_ANDROID_STORE_URL",
    "https://play.google.com/store/apps/details?id=com.soteriaforge.learner",
).strip()
FORGE_ANDROID_UPDATE_NOTE = os.environ.get("FORGE_ANDROID_UPDATE_NOTE", "").strip()

# Ask Forge (course tutor). COACH_PROVIDER picks where the models run:
# - "ollama": the local pilot, loopback-only; the server cannot reach a Mac's localhost.
# - "gateway": an OpenAI-compatible hosted API, by default Vercel AI Gateway.
COACH_ENABLED = env_bool("COACH_ENABLED")
COACH_PROVIDER = os.environ.get("COACH_PROVIDER", "").strip().lower() or "ollama"
if COACH_PROVIDER not in {"ollama", "gateway"}:
    raise ImproperlyConfigured("COACH_PROVIDER must be 'ollama' or 'gateway'.")
# Questions and answers are kept this long for the thumbs and the staff review queue.
COACH_LOG_RETENTION_DAYS = int(os.environ.get("COACH_LOG_RETENTION_DAYS", "90"))
COACH_MODEL = "qwen3:8b"
COACH_MODEL_DIGEST = "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41"
COACH_EMBED_MODEL = "qwen3-embedding:0.6b"
COACH_EMBED_DIGEST = "ac6da0dfba84a81fdbfbaf330198c33cd77c4cdfc53e8bc50eb581914a15621d"
# Hosted models (COACH_PROVIDER=gateway). Any OpenAI-compatible base URL works, so a
# self-hosted or fine-tuned model can replace these later without a code change.
COACH_GATEWAY_URL = (
    os.environ.get("COACH_GATEWAY_URL", "").strip() or "https://ai-gateway.vercel.sh/v1"
)
COACH_GATEWAY_API_KEY = os.environ.get("AI_GATEWAY_API_KEY", "")
COACH_GATEWAY_MODEL = os.environ.get("COACH_GATEWAY_MODEL", "").strip() or "alibaba/qwen-3-14b"
COACH_GATEWAY_EMBED_MODEL = (
    os.environ.get("COACH_GATEWAY_EMBED_MODEL", "").strip() or "alibaba/qwen3-embedding-0.6b"
)
# Ask the gateway to route only to providers that keep no copy of prompts. Off by
# default because the default Qwen models have no such provider today (no-training only).
COACH_GATEWAY_ZDR = env_bool("COACH_GATEWAY_ZDR")
# How many answers may be generated at once across all web workers.
COACH_SLOTS = 1 if COACH_PROVIDER == "ollama" else int(os.environ.get("COACH_SLOTS", "4"))
if COACH_PROVIDER == "gateway":
    # Vectors from different embedding models must never be compared. Sources keep the
    # digest they were embedded with; search only matches the current one, and
    # `manage.py reembed_coach_sources` moves existing sources across.
    COACH_EMBED_DIGEST = hashlib.sha256(
        f"gateway:{COACH_GATEWAY_URL}:{COACH_GATEWAY_EMBED_MODEL}".encode()
    ).hexdigest()

# Otis on the public website (apps/coach/site_guide.py). Needs COACH_PROVIDER=gateway.
OTIS_PUBLIC_ENABLED = env_bool("OTIS_PUBLIC_ENABLED")
# Otis's spoken answers on the website (ElevenLabs). Off while the key is empty. The
# default voice is "Otis (SoteriaOS)", the Otis voice used across Soteria products.
OTIS_VOICE_API_KEY = os.environ.get("OTIS_VOICE_API_KEY", "")
OTIS_VOICE_ID = os.environ.get("OTIS_VOICE_ID", "GcBJF9PZXmF5livgmIHw")
OTIS_VOICE_MODEL = os.environ.get("OTIS_VOICE_MODEL", "eleven_flash_v2_5")

STANDARDS_ENABLED = env_bool("STANDARDS_ENABLED")
STANDARDS_CONTENT_ORIGIN = os.environ.get("STANDARDS_CONTENT_ORIGIN", "")
STANDARDS_APP_ORIGINS = env_list("STANDARDS_APP_ORIGINS")
# The iPhone and iPad app hosts SCORM lessons in a page it serves itself under this origin
# (never fetched over the network), so the SCORM player accepts it like the web apps.
STANDARDS_NATIVE_ORIGIN = os.environ.get(
    "STANDARDS_NATIVE_ORIGIN", "https://native-app.soteriaforge.com"
).rstrip("/")
# Also allow each tenant's own learner/admin sites for its launches (apps/standards/origins.py).
STANDARDS_TENANT_ORIGINS = env_bool("STANDARDS_TENANT_ORIGINS", True)
STANDARDS_LAUNCH_TTL = 7200
# cmi5 / Unity lessons: how long one launch may keep reporting statements.
CMI5_SESSION_TTL = 4 * 3600
STANDARDS_S3_ENDPOINT = os.environ.get("STANDARDS_S3_ENDPOINT", "")
STANDARDS_S3_BUCKET = os.environ.get("STANDARDS_S3_BUCKET", "")
STANDARDS_S3_ACCESS_KEY = os.environ.get("STANDARDS_S3_ACCESS_KEY", "")
STANDARDS_S3_SECRET_KEY = os.environ.get("STANDARDS_S3_SECRET_KEY", "")
STANDARDS_S3_REGION = os.environ.get("STANDARDS_S3_REGION", "auto")
STANDARDS_LOCAL_ROOT = os.environ.get("STANDARDS_LOCAL_ROOT", "")
# Video processing for uploads (manage.py process_media, rust/forge-media). ffmpeg runs
# on the CPU; FORGE_MEDIA_THREADS caps its threads (0 = ffmpeg decides).
FORGE_MEDIA_FFMPEG = os.environ.get("FORGE_MEDIA_FFMPEG", "ffmpeg")
FORGE_MEDIA_FFPROBE = os.environ.get("FORGE_MEDIA_FFPROBE", "ffprobe")
FORGE_MEDIA_MAX_VIDEO_SECONDS = int(os.environ.get("FORGE_MEDIA_MAX_VIDEO_SECONDS", "900"))
FORGE_MEDIA_VIDEO_TIMEOUT = int(os.environ.get("FORGE_MEDIA_VIDEO_TIMEOUT", "1800"))
FORGE_MEDIA_THREADS = int(os.environ.get("FORGE_MEDIA_THREADS", "0"))
SCORM_RUNTIME_PATH = os.environ.get("SCORM_RUNTIME_PATH") or str(
    BASE_DIR / "runtime" / "node_modules" / "scorm-again" / "dist" / "scorm-again.min.js"
)
XAPI_RECORDING_ENABLED = env_bool("XAPI_RECORDING_ENABLED")
XAPI_ACTIVITY_BASE = os.environ.get("XAPI_ACTIVITY_BASE", "https://soteriaforge.com/xapi")
XAPI_LRS_ENDPOINT = os.environ.get("XAPI_LRS_ENDPOINT", "")
XAPI_LRS_AUTH = os.environ.get("XAPI_LRS_AUTH", "")

# --- GoHighLevel CRM sync (apps/crm, docs/gohighlevel.md) ---------------------
# Academy sign-ups, program registrations and storefront leads go to one GHL
# sub-account through a Private Integration Token. Off unless GHL_ENABLED.
GHL_ENABLED = env_bool("GHL_ENABLED")
GHL_API_BASE = os.environ.get("GHL_API_BASE", "https://services.leadconnectorhq.com")
GHL_API_VERSION = os.environ.get("GHL_API_VERSION", "2021-07-28")
GHL_TOKEN = os.environ.get("GHL_TOKEN", "")
GHL_LOCATION_ID = os.environ.get("GHL_LOCATION_ID", "")
# Pipelines and their first stage. Unset: contacts and tags only, no opportunities.
GHL_REGISTRATION_PIPELINE_ID = os.environ.get("GHL_REGISTRATION_PIPELINE_ID", "")
GHL_REGISTRATION_STAGE_ID = os.environ.get("GHL_REGISTRATION_STAGE_ID", "")
GHL_SALES_PIPELINE_ID = os.environ.get("GHL_SALES_PIPELINE_ID", "")
GHL_SALES_STAGE_ID = os.environ.get("GHL_SALES_STAGE_ID", "")
# Shared secret GHL's payment workflows send (X-Forge-Webhook-Secret). Unset: the
# payment webhook answers 503 and nothing is granted.
GHL_WEBHOOK_SECRET = os.environ.get("GHL_WEBHOOK_SECRET", "")

# --- MCP server + OAuth 2.1 (apps/mcp, docs/forge-mcp.md) ---------------------
# The API's public origin: the OAuth issuer, and the MCP resource is <origin>/mcp.
PUBLIC_URL = os.environ.get("FORGE_PUBLIC_URL", "").rstrip("/") or "http://localhost:8000"
MCP_ISSUER_URL = PUBLIC_URL
MCP_RESOURCE_URL = f"{PUBLIC_URL}/mcp"
# OAuth clients may only redirect to these hosts (https), or to loopback (http).
MCP_REDIRECT_HOSTS = env_list(
    "MCP_REDIRECT_HOSTS", "claude.ai,claude.com,chatgpt.com,chat.openai.com"
)
# Browser origins allowed to call /mcp directly (server-to-server calls send none).
MCP_ALLOWED_ORIGINS = [f"https://{h}" for h in MCP_REDIRECT_HOSTS] + (
    ["http://localhost:*", "http://127.0.0.1:*"] if DEBUG else []
)
# Hosts forge_import_media may fetch generated files from (https only), comma-separated.
MCP_MEDIA_IMPORT_HOSTS = env_list("MCP_MEDIA_IMPORT_HOSTS")

LOGIN_URL = "/oauth/login/"
AUTHENTICATION_BACKENDS = ["django.contrib.auth.backends.ModelBackend"]
MCP_SCOPE = "forge"
OAUTH2_PROVIDER = {
    "SCOPES": {MCP_SCOPE: "Use Soteria Forge as you, with your role in your organization"},
    "DEFAULT_SCOPES": [MCP_SCOPE],
    "ACCESS_TOKEN_EXPIRE_SECONDS": 60 * 60,
    "REFRESH_TOKEN_EXPIRE_SECONDS": 30 * 24 * 60 * 60,
    "ROTATE_REFRESH_TOKEN": True,
    # A replayed refresh token revokes its whole family (RFC 9700 §4.14.2).
    "REFRESH_TOKEN_REUSE_PROTECTION": True,
    "REQUEST_APPROVAL_PROMPT": "force",
    "PKCE_REQUIRED": True,
    "ALLOWED_REDIRECT_URI_SCHEMES": ["https", "http"],  # http only for loopback (apps/mcp/dcr.py)
    # RFC 9700 (OAuth security BCP): S256 only, bearer in headers only, iss in the
    # authorization response, and access/refresh tokens stored only as hashes.
    "COMPLIANT_BCP_RFC9700_IMPLICIT_GRANT": True,
    "COMPLIANT_BCP_RFC9700_PASSWORD_GRANT": True,
    "COMPLIANT_BCP_RFC9700_PKCE_METHOD": True,
    "COMPLIANT_BCP_RFC9700_PKCE_REQUIRED": True,
    "COMPLIANT_BCP_RFC9700_ACCESS_TOKEN_TRANSPORT": True,
    "COMPLIANT_BCP_RFC9700_AUTHZ_RESPONSE_ISS": True,
    "COMPLIANT_BCP_RFC9700_TOKEN_STORAGE": True,
    "OIDC_ISS_ENDPOINT": PUBLIC_URL,
    # ChatGPT registers with RFC 7591; Claude can also use a client ID metadata document.
    "DCR_ENABLED": True,
    "DCR_REGISTRATION_PERMISSION_CLASSES": ("apps.mcp.dcr.AllowlistedRedirectsDCRPermission",),
    "CIMD_ENABLED": True,
    "CIMD_REGISTRATION_PERMISSION_CLASSES": ("oauth2_provider.cimd.HostAllowlistCIMDPermission",),
    "CIMD_ALLOWED_HOSTS": MCP_REDIRECT_HOSTS,
}

# W008 flags http redirect URIs; they're needed for loopback clients (RFC 8252), and
# registration accepts http only for loopback hosts (apps/mcp/dcr.py).
SILENCED_SYSTEM_CHECKS = [
    "oauth2_provider.W008",
    # HSTS stays host-only and unpreloaded until every host is confirmed HTTPS-only
    # (docs/archive/railway-go-live-plan.md, F12). Preload is hard to undo.
    "security.W005",
    "security.W021",
]

# Release and code tools (platform superadmins). The token is a server setting.
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_REPO = os.environ.get("GITHUB_REPO", "DevJ1975/SOTERIAFORGE")
FORGE_STAGING_BRANCH = os.environ.get("FORGE_STAGING_BRANCH", "feat/angular-22-upgrade")
FORGE_PRODUCTION_BRANCH = os.environ.get("FORGE_PRODUCTION_BRANCH", "main")

# --- Open Badges 3.0 credentials (apps/gamification/credentials.py) ------------
# Ed25519 private key, PEM (PKCS8), as a secret service variable. Without it badge
# awards are still recorded; the signed credential is unavailable (503).
BADGE_SIGNING_KEY = os.environ.get("BADGE_SIGNING_KEY", "").replace("\\n", "\n")

# --- Security ----------------------------------------------------------------
DJANGO_ADMIN_ENABLED = env_bool("FORGE_DJANGO_ADMIN_ENABLED", DEBUG)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = not DEBUG
# Health checks probe over plain HTTP inside the platform's network.
SECURE_REDIRECT_EXEMPT = [r"^healthz$"]
# HSTS tells browsers to only ever use HTTPS for the API host. It started at one hour
# while hosting moved; since the VPS cutover (2026-12-10) every host has a Let's Encrypt
# certificate and plain HTTP only redirects, so it is now a year, the value browsers and
# scanners expect. We still don't add includeSubDomains or preload here: the API host
# has no subdomains, and preload is very hard to take back. Set SECURE_HSTS_SECONDS=0 in
# the server's .env to switch it off in an emergency (browsers that saw it keep it).
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "0" if DEBUG else "31536000"))
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# JSON lines by default outside DEBUG, so the log drain can index them; LOG_FORMAT=text
# for plain lines. Audit entries arrive on the `forge.audit` logger (apps/audit).
LOG_FORMAT = os.environ.get("LOG_FORMAT", "text" if DEBUG else "json")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"below_warning": {"()": "forge.logs.BelowWarning"}},
    "formatters": {
        "json": {"()": "forge.logging.JsonFormatter"},
        "text": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    # Info to stdout, warnings and errors to stderr (log collectors show stderr as errors).
    "handlers": {
        **split_handlers("json" if LOG_FORMAT == "json" else "text"),
        "null": {"class": "logging.NullHandler"},
    },
    "root": {"handlers": ["stdout", "stderr"], "level": os.environ.get("LOG_LEVEL", "INFO")},
    "loggers": {
        "forge.audit": {"level": "INFO"},
        # Scanners probing a stale or raw host get a 400 either way; a traceback per
        # probe only buries real errors.
        "django.security.DisallowedHost": {"handlers": ["null"], "propagate": False},
    },
}

if os.environ.get("SENTRY_DSN"):
    import sentry_sdk

    from forge.sentry import before_send as sentry_before_send

    sentry_sdk.init(
        dsn=os.environ["SENTRY_DSN"],
        environment=os.environ.get("FORGE_ENVIRONMENT", "local"),
        send_default_pii=False,  # FERPA: no learner PII in error reports
        before_send=sentry_before_send,  # request bodies, auth headers, tokens
        traces_sample_rate=float(os.environ.get("SENTRY_TRACES_SAMPLE_RATE", "0")),
    )
