import re
import uuid

from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from apps.tenants.models import Tenant


class Role(models.TextChoices):
    """Keep aligned with ROLES in libs/shared/src/lib/constants.ts."""

    SUPERADMIN = "superadmin"
    TENANT_ADMIN = "tenant_admin"
    INSTRUCTOR = "instructor"
    LEARNER = "learner"
    B2C_CUSTOMER = "b2c_customer"


# Roles staff may give; superadmin is granted only by `manage.py grant_superadmin`.
ASSIGNABLE_ROLES = [r for r in Role.values if r != Role.SUPERADMIN]


AUTHORING_ROLES = frozenset({Role.SUPERADMIN, Role.TENANT_ADMIN, Role.INSTRUCTOR})


class Member(models.Model):
    """A person's membership in one tenant, and their role there.

    Postgres is the source of truth for roles (plan §2). Members sign in with an
    email and password that Django verifies (see `auth_views`). Superadmins belong to no tenant.

    Field employees often have no email: a tenant admin gives them a `username`
    (e.g. an employee number) and a 4-digit `pin` for the learner portal instead.
    """

    class Status(models.TextChoices):
        INVITED = "invited"
        ACTIVE = "active"
        DEACTIVATED = "deactivated"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant, on_delete=models.PROTECT, null=True, blank=True, related_name="members"
    )
    # Blank for a PIN-only member (they sign in with `username` + `pin`).
    email = models.EmailField(blank=True, default="")
    # Sign-in id for members without email, unique per tenant; stored lowercase.
    username = models.CharField(max_length=64, blank=True, default="")
    # Django hash of a 4-digit PIN. Empty means PIN sign-in is off for this member.
    pin = models.CharField(max_length=128, blank=True, default="")
    # Django password hash. Empty means no password yet (invited).
    password = models.CharField(max_length=128, blank=True, default="")
    # Sign-in locks (see `guard`), kept in Postgres because API instances share no
    # memory. Per method: consecutive wrong attempts from unknown devices, when the
    # lock ends, and how many locks in a row (each lasts longer).
    failed_logins = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    lockouts = models.PositiveSmallIntegerField(default=0)
    pin_failed_logins = models.PositiveSmallIntegerField(default=0)
    pin_locked_until = models.DateTimeField(null=True, blank=True)
    pin_lockouts = models.PositiveSmallIntegerField(default=0)
    # Wrong attempts from a device the member signed in on before: a short lock of its
    # own, so a stranger's guessing can't lock them out of their own phone or kiosk.
    device_failed_logins = models.PositiveSmallIntegerField(default=0)
    device_locked_until = models.DateTimeField(null=True, blank=True)
    display_name = models.CharField(max_length=200, blank=True, default="")
    # Profile picture: "" (initials), "preset:<slug>" or "asset:<uuid>" (see avatars.py).
    avatar = models.CharField(max_length=64, blank=True, default="")
    role = models.CharField(max_length=20, choices=Role, default=Role.LEARNER)
    status = models.CharField(max_length=20, choices=Status, default=Status.ACTIVE)
    # When they ticked "send me training news and offers" (unticked by default). Only
    # these members get the marketing tag in the CRM (apps/crm); null means no consent.
    marketing_opt_in_at = models.DateTimeField(null=True, blank=True)
    # A prospect trying a sales demo tenant (plan "demo"), invited by a superadmin. They
    # get a tenant admin's view but can't add, change or remove people, and need no
    # authenticator app (the tenant holds only made-up data). See apps/tenants/demo.py.
    demo_tester = models.BooleanField(default=False)
    # Sign-in stops working after this (demo testers); null means no end date.
    access_expires_at = models.DateTimeField(null=True, blank=True)
    # Language of the emails Forge sends them: "en", "es", or "" for the tenant's
    # default (see apps/mailer/i18n.py).
    email_language = models.CharField(
        max_length=2, blank=True, default="", choices=[("en", "English"), ("es", "Español")]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_name", "email"]
        constraints = [
            # One account per email per tenant (and one platform-level per email).
            models.UniqueConstraint(
                Lower("email"),
                "tenant",
                condition=Q(tenant__isnull=False) & ~Q(email=""),
                name="member_email_unique_per_tenant",
            ),
            models.UniqueConstraint(
                "username",
                "tenant",
                condition=~Q(username=""),
                name="member_username_unique_per_tenant",
            ),
            # Everyone needs something to sign in with.
            models.CheckConstraint(
                condition=~Q(email="") | ~Q(username=""),
                name="member_has_sign_in_id",
            ),
            models.UniqueConstraint(
                Lower("email"),
                condition=Q(tenant__isnull=True),
                name="superadmin_email_unique",
            ),
            # Superadmins have no tenant; every other role has exactly one.
            models.CheckConstraint(
                condition=Q(role=Role.SUPERADMIN, tenant__isnull=True)
                | (~Q(role=Role.SUPERADMIN) & Q(tenant__isnull=False)),
                name="member_role_matches_tenant_scope",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.email or self.username} ({self.role}@{self.tenant_id or 'platform'})"

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        self.username = self.username.strip().lower()
        super().save(*args, **kwargs)

    @property
    def label(self) -> str:
        """How to name this member in lists and emails."""
        return self.display_name or self.email or self.username

    def set_password(self, raw: str) -> None:
        self.password = make_password(raw)

    def check_password(self, raw: str) -> bool:
        return bool(self.password) and check_password(raw, self.password)

    def set_pin(self, raw: str) -> None:
        self.pin = make_password(raw)

    def check_pin(self, raw: str) -> bool:
        return bool(self.pin) and check_password(raw, self.pin)

    # DRF calls these on request.user.
    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_active(self) -> bool:
        return self.status == self.Status.ACTIVE and not self.access_expired

    @property
    def access_expired(self) -> bool:
        return self.access_expires_at is not None and self.access_expires_at <= timezone.now()

    @property
    def is_superadmin(self) -> bool:
        return self.role == Role.SUPERADMIN

    @property
    def can_author(self) -> bool:
        return self.role in AUTHORING_ROLES


USERNAME_RE = re.compile(r"[a-z0-9][a-z0-9._-]{1,62}[a-z0-9]")
# New PINs are 6 digits (a million combinations); 4-digit PINs set before that keep
# working until an admin resets them.
PIN_LENGTH = 6

# Common 6-digit choices that aren't runs: keypad shapes, pairs and well-known numbers.
COMMON_PINS = frozenset(
    {
        "159753", "147258", "258369", "369258", "741852", "852963", "963852", "789456",
        "456123", "123789", "102030", "112233", "121212", "123321", "123123", "131313",
        "202020", "696969", "101010", "110110", "112358", "142536", "147852", "159357",
        "246810", "321321", "520520", "654123", "666999", "777888", "999888", "007007",
        "100100", "111000", "000111", "121314", "123654", "123465", "246802", "135790",
    }
)  # fmt: skip


def pin_problem(pin: str) -> str | None:
    """Why `pin` can't be used, or None. Rules out the guesses people try first."""
    if not (len(pin) == PIN_LENGTH and pin.isdigit()):
        return f"A PIN is exactly {PIN_LENGTH} digits."
    digits = [int(c) for c in pin]
    steps = {b - a for a, b in zip(digits, digits[1:], strict=False)}
    repeats = pin[:2] * 3 == pin or pin[:3] * 2 == pin
    if steps in ({0}, {1}, {-1}) or repeats or pin in COMMON_PINS:
        return "Pick a less common PIN (not a run, a repeat, or a keypad pattern)."
    return None


class PinFailure(models.Model):
    """One failed PIN attempt in a tenant, for the per-tenant budget (`guard`).

    Holds no username or address: only that a guess failed, and when. Rows older than
    the budget window are deleted as new ones arrive.
    """

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "created_at"])]

    def __str__(self) -> str:
        return f"failed PIN in {self.tenant_id} at {self.created_at:%Y-%m-%d %H:%M}"


class RefreshToken(models.Model):
    """One refresh token. Rotated on every use; reuse of a spent token revokes its family."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="refresh_tokens")
    # All tokens descended from one sign-in share a family, so a stolen-and-replayed
    # token can end the whole chain.
    family = models.UUIDField(db_index=True)
    token_hash = models.CharField(max_length=64, unique=True)  # sha256 of the secret
    created_at = models.DateTimeField(auto_now_add=True)
    # When the sign-in this family descends from happened; caps the session's
    # absolute lifetime however often it is refreshed.
    session_started_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"refresh {self.family} for {self.member_id}"


class OneTimeToken(models.Model):
    """Emailed single-use link: password reset, or an invited member setting a password."""

    class Purpose(models.TextChoices):
        RESET = "reset"
        INVITE = "invite"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="one_time_tokens")
    purpose = models.CharField(max_length=10, choices=Purpose)
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"{self.purpose} link for {self.member_id}"


class MfaFactor(models.Model):
    """A member's authenticator app (TOTP, RFC 6238). One per member.

    The shared secret is encrypted at rest (`apps.accounts.mfa`). The factor only
    counts once `confirmed_at` is set, after the member typed a code from it.
    """

    member = models.OneToOneField(
        Member, on_delete=models.CASCADE, primary_key=True, related_name="mfa_factor"
    )
    secret = models.TextField()  # Fernet token of the base32 secret
    confirmed_at = models.DateTimeField(null=True, blank=True)
    # Highest time step accepted so far: a code can't be replayed.
    last_step = models.BigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"authenticator for {self.member_id}"


class MfaRecoveryCode(models.Model):
    """Single-use backup code for a member who lost their authenticator."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="mfa_recovery_codes")
    code_hash = models.CharField(max_length=64, unique=True)  # sha256
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"recovery code for {self.member_id}"


class EmailSignInCode(models.Model):
    """A 6-digit code emailed to sign in from the mobile app (`apps.accounts.email_code`).

    The app asks only for a work email: the code proves the person reads that mailbox,
    and the tenant is then found from the members that share the email. Not tenant-owned
    (the tenant isn't known yet), so it lives outside row-level security. Only a keyed
    hash of the code is stored.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(db_index=True)
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    # Set when the right code is typed; the sign-in finishes then, or after the person
    # picks one of several tenants (`used_at`).
    verified_at = models.DateTimeField(null=True, blank=True)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"sign-in code for {self.email}"


class Passkey(models.Model):
    """A passkey (WebAuthn credential): Face ID, Touch ID, Windows Hello, a phone or a
    security key. Signs a member in without a password (`apps.accounts.passkeys`).

    Only the public key is stored; the private key never leaves the member's device
    (or their iCloud Keychain / Google Password Manager, which syncs it).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="passkeys")
    credential_id = models.BinaryField(unique=True)
    public_key = models.BinaryField()
    sign_count = models.BigIntegerField(default=0)
    # e.g. ["internal", "hybrid"]: hints the browser uses to find the passkey.
    transports = models.JSONField(default=list, blank=True)
    # Authenticator model id (all zeros for Apple passkeys); helps name the device.
    aaguid = models.CharField(max_length=36, blank=True, default="")
    # Synced passkeys (iCloud Keychain, Google) are backed up; security keys are not.
    backed_up = models.BooleanField(default=False)
    name = models.CharField(max_length=60)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"passkey {self.name} for {self.member_id}"


class PasskeyChallenge(models.Model):
    """A one-time WebAuthn challenge. Kept in Postgres so each can be used once, on
    whichever API instance the answer reaches. `purge_expired` deletes old rows."""

    class Purpose(models.TextChoices):
        REGISTER = "register"
        SIGN_IN = "sign_in"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purpose = models.CharField(max_length=10, choices=Purpose)
    challenge = models.BinaryField()
    # The member adding a passkey (registration only).
    member = models.ForeignKey(Member, on_delete=models.CASCADE, null=True, blank=True)
    rp_id = models.CharField(max_length=253)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"{self.purpose} challenge {self.id}"
