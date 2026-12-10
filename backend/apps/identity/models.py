"""Company sign-in (single sign-on) and the HR directory feeds that load employees.

- `IdentityProvider`: a tenant's Microsoft Entra ID, Google Workspace, Okta or other
  OpenID Connect / SAML 2.0 identity provider. Members sign in there instead of with a
  Forge password (`apps.identity.sign_in`).
- `ExternalIdentity`: which person at the provider a member is (the stable `sub` /
  SAML NameID), so a later email change at the company doesn't break the link.
- `DirectorySettings`: per-tenant rules (SSO required, default role for new people).
- `DirectoryProfile`: HR fields for a member (employee number, department, title) and
  where they came from (CSV import or SCIM), so HR feeds can find them again.
- `ScimToken`: the bearer token Entra ID / Okta use to push employees (SCIM 2.0).
- `SsoAttempt`: one round trip to the provider (state, nonce, PKCE verifier), then
  the one-time hand-off code the app trades for a session.

PIN sign-in (shared devices, no email) and the emailed-code sign-in keep working:
SSO is one more way in, and "SSO required" never touches PIN-only members.
"""

import uuid

from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class IdentityProvider(models.Model):
    class Kind(models.TextChoices):
        OIDC = "oidc", "OpenID Connect"
        SAML = "saml", "SAML 2.0"

    class Preset(models.TextChoices):
        MICROSOFT = "microsoft", "Microsoft Entra ID"
        GOOGLE = "google", "Google Workspace"
        OKTA = "okta", "Okta"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="+")
    # What the sign-in button says: "Sign in with <name>".
    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=8, choices=Kind)
    preset = models.CharField(max_length=12, choices=Preset, default=Preset.OTHER)
    enabled = models.BooleanField(default=True)
    # OpenID Connect: the issuer (discovery document at <issuer>/.well-known/...).
    issuer = models.URLField(max_length=400, blank=True, default="")
    client_id = models.CharField(max_length=400, blank=True, default="")
    # Fernet token (apps.accounts.mfa.encrypt); never returned by the API.
    client_secret = models.TextField(blank=True, default="")
    # SAML 2.0: the identity provider's entity id, sign-in URL and signing certificate.
    idp_entity_id = models.CharField(max_length=400, blank=True, default="")
    idp_sso_url = models.URLField(max_length=400, blank=True, default="")
    idp_certificate = models.TextField(blank=True, default="")
    # Company email domains this provider vouches for ("acme.com"). Sign-ins from other
    # domains are refused, and new people are only created for these domains.
    email_domains = models.JSONField(default=list, blank=True)
    # Create a learner account the first time someone from these domains signs in.
    auto_create = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.kind}) for {self.tenant_id}"

    def allows_domain(self, email: str) -> bool:
        domain = email.rsplit("@", 1)[-1].lower() if "@" in email else ""
        return bool(domain) and domain in {d.lower() for d in self.email_domains or []}


class ExternalIdentity(models.Model):
    """`member` is the person the provider calls `subject`."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="+")
    provider = models.ForeignKey(
        IdentityProvider, on_delete=models.CASCADE, related_name="identities"
    )
    member = models.ForeignKey(
        "accounts.Member", on_delete=models.CASCADE, related_name="external_identities"
    )
    subject = models.CharField(max_length=400)
    email = models.EmailField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    last_sign_in_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "subject"], name="sso_subject_unique"),
            models.UniqueConstraint(fields=["provider", "member"], name="sso_member_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.subject} at {self.provider_id}"


class DirectorySettings(models.Model):
    tenant = models.OneToOneField(
        "tenants.Tenant", on_delete=models.CASCADE, primary_key=True, related_name="+"
    )
    # Members with an email sign in only through the company provider. Tenant admins
    # keep their password (break-glass); PIN-only members are never affected.
    sso_required = models.BooleanField(default=False)
    # Role for people created by SSO, CSV import or SCIM.
    default_role = models.CharField(max_length=20, default="learner")
    # Email people that SCIM creates an invite to set a password (off when SSO is used).
    scim_send_invites = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"directory settings for {self.tenant_id}"


class DirectoryProfile(models.Model):
    """HR fields for a member, and which feed manages them."""

    class Source(models.TextChoices):
        MANUAL = "manual"
        CSV = "csv"
        SCIM = "scim"
        SSO = "sso"

    member = models.OneToOneField(
        "accounts.Member", on_delete=models.CASCADE, primary_key=True, related_name="directory"
    )
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="+")
    employee_number = models.CharField(max_length=64, blank=True, default="")
    department = models.CharField(max_length=120, blank=True, default="")
    title = models.CharField(max_length=120, blank=True, default="")
    given_name = models.CharField(max_length=100, blank=True, default="")
    family_name = models.CharField(max_length=100, blank=True, default="")
    source = models.CharField(max_length=8, choices=Source, default=Source.MANUAL)
    # The SCIM client's own id for this person (Entra's objectId, Okta's id).
    scim_external_id = models.CharField(max_length=400, blank=True, default="")
    # SCIM DELETE: deactivated and hidden from SCIM; the training record stays.
    scim_deleted_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("employee_number"),
                "tenant",
                condition=~Q(employee_number=""),
                name="directory_employee_number_unique",
            ),
        ]

    def __str__(self) -> str:
        return f"directory profile of {self.member_id}"


class ScimToken(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="+")
    label = models.CharField(max_length=80, blank=True, default="")
    token_hash = models.CharField(max_length=64, unique=True)  # sha256
    # First characters of the token, so an admin can tell tokens apart.
    prefix = models.CharField(max_length=12)
    created_by = models.ForeignKey(
        "accounts.Member", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"SCIM token {self.prefix}… for {self.tenant_id}"


class SsoAttempt(models.Model):
    """One trip to the identity provider and back, then the hand-off to the app."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="+")
    provider = models.ForeignKey(IdentityProvider, on_delete=models.CASCADE, related_name="+")
    state_hash = models.CharField(max_length=64, unique=True)
    nonce = models.CharField(max_length=64, blank=True, default="")
    # PKCE verifier (OIDC) or AuthnRequest ID (SAML). Single use, short-lived.
    verifier = models.CharField(max_length=128, blank=True, default="")
    return_to = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    returned_at = models.DateTimeField(null=True, blank=True)
    # After a good answer from the provider: who signed in, and the code the app trades.
    member = models.ForeignKey(
        "accounts.Member", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    handoff_hash = models.CharField(max_length=64, null=True, blank=True, unique=True)
    handoff_expires_at = models.DateTimeField(null=True, blank=True)
    handoff_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["expires_at"])]

    def __str__(self) -> str:
        return f"SSO attempt {self.id} via {self.provider_id}"
