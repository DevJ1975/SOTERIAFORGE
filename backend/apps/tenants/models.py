import secrets

from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from .library import LIBRARY_TENANT_ID
from .modules import default_modules

# Same shape as `tenantId` in libs/shared: the subdomain label (acme.soteriaforge.com).
tenant_slug = RegexValidator(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$", "Invalid tenant id.")


identity_number_format = RegexValidator(r"^[1-9][0-9]{5}$", "A Tenant ID is six digits.")

IDENTITY_NUMBER_MIN = 100_000
IDENTITY_NUMBER_MAX = 999_999


def random_identity_number() -> str:
    """A random 6-digit Tenant ID. Random, so it says nothing about how many tenants exist."""
    return str(
        IDENTITY_NUMBER_MIN + secrets.randbelow(IDENTITY_NUMBER_MAX - IDENTITY_NUMBER_MIN + 1)
    )


def normalize_identity_number(value: str) -> str | None:
    """The six digits of what a person typed ("482 917", "482-917"), else None."""
    digits = "".join(ch for ch in str(value) if ch not in " -")
    if len(digits) == 6 and digits.isdigit() and digits[0] != "0":
        return digits
    return None


class Tenant(models.Model):
    """A customer organization (e.g. an employer or school). Mirrors `Tenant` in libs/shared."""

    class Status(models.TextChoices):
        PROVISIONING = "provisioning"
        ACTIVE = "active"
        SUSPENDED = "suspended"
        ARCHIVED = "archived"

    id = models.CharField(primary_key=True, max_length=63, validators=[tenant_slug])
    name = models.CharField(max_length=200)
    status = models.CharField(max_length=20, choices=Status, default=Status.PROVISIONING)
    plan = models.CharField(max_length=50, default="starter")
    custom_domain = models.CharField(max_length=253, blank=True, default="")
    branding = models.JSONField(default=dict, blank=True)
    # Plant-specific facts courses fill in ({{site.<slot>}}); see apps/tenants/site_profile.py.
    site_profile = models.JSONField(default=dict, blank=True)
    # Switched-on product modules (keys from `modules.MODULES`).
    modules = models.JSONField(default=default_modules, blank=True)
    # The 6-digit Tenant ID people type to connect the desktop course builder to their
    # organization. Assigned once, never changed or reused. An address, not a secret:
    # it only names the tenant whose sign-in page to show. The library tenant has none.
    identity_number = models.CharField(
        max_length=6,
        unique=True,
        null=True,
        blank=True,
        editable=False,
        validators=[identity_number_format],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.id})"

    def save(self, *args, **kwargs):
        if self.identity_number is None and self.pk != LIBRARY_TENANT_ID:
            self.identity_number = self.unused_identity_number()
        super().save(*args, **kwargs)

    @classmethod
    def unused_identity_number(cls) -> str:
        # 900,000 numbers: a clash is rare, and the unique constraint is the backstop.
        for _ in range(50):
            number = random_identity_number()
            if not cls.objects.filter(identity_number=number).exists():
                return number
        raise RuntimeError("Could not find an unused Tenant ID.")

    @property
    def identity_number_display(self) -> str:
        """`482 917`: two groups of three, as people read it out."""
        n = self.identity_number or ""
        return f"{n[:3]} {n[3:]}" if n else ""

    def has_module(self, key: str) -> bool:
        return key in (self.modules or [])


DEMO_PLAN = "demo"


class DemoBaseline(models.Model):
    """What "Reset demo" puts back for a sales demo tenant (plan "demo"), see `demo.py`.

    `credentials` holds the demo accounts' password and PIN hashes as they were when the
    sign-in sheet was made ({member id: {"password": hash, "pin": hash}}), so a reset
    can undo a password someone changed while trying the demo. Hashes only, as on Member.
    """

    tenant = models.OneToOneField(
        Tenant, on_delete=models.CASCADE, primary_key=True, related_name="demo_baseline"
    )
    credentials = models.JSONField(default=dict, blank=True)
    # When the demo's content was last loaded; courses made after it were made in a demo.
    taken_at = models.DateTimeField(default=timezone.now)
    last_reset_at = models.DateTimeField(null=True, blank=True)
    last_reset_by = models.ForeignKey(
        "accounts.Member", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    def __str__(self) -> str:
        return f"demo baseline for {self.tenant_id}"
