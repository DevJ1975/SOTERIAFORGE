import re
import uuid

from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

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
    # Consecutive wrong passwords; kept in Postgres because serverless instances
    # can't share an in-memory throttle.
    failed_logins = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    display_name = models.CharField(max_length=200, blank=True, default="")
    role = models.CharField(max_length=20, choices=Role, default=Role.LEARNER)
    status = models.CharField(max_length=20, choices=Status, default=Status.ACTIVE)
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
        return self.status == self.Status.ACTIVE

    @property
    def is_superadmin(self) -> bool:
        return self.role == Role.SUPERADMIN

    @property
    def can_author(self) -> bool:
        return self.role in AUTHORING_ROLES


USERNAME_RE = re.compile(r"[a-z0-9][a-z0-9._-]{1,62}[a-z0-9]")
PIN_LENGTH = 4


def pin_problem(pin: str) -> str | None:
    """Why `pin` can't be used, or None. Rules out the guesses people try first."""
    if not (len(pin) == PIN_LENGTH and pin.isdigit()):
        return f"A PIN is exactly {PIN_LENGTH} digits."
    digits = [int(c) for c in pin]
    steps = {b - a for a, b in zip(digits, digits[1:], strict=False)}
    if steps in ({0}, {1}, {-1}):
        return "Pick a PIN that isn't a repeated or sequential run (like 1111 or 1234)."
    return None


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
