"""Per-IP rate limits for the public, unauthenticated endpoints.

The per-account lockout (`AUTH_LOCKOUT_ATTEMPTS`) stops anyone walking one member's
10,000 PINs, but not trying a common PIN against many usernames, or creating accounts
in bulk. These limits cap that per client address. Rates are in
`REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]`; DRF finds the client behind
`NUM_PROXIES` trusted proxies.

The counters live in the Django cache: shared across API instances when
`FORGE_CACHE_URL` is set, per instance otherwise. The account lockout, kept in
Postgres, is the backstop.
"""

from rest_framework.throttling import AnonRateThrottle


class PinLoginThrottle(AnonRateThrottle):
    # Generous enough for a crew signing in at shift start behind one site NAT.
    scope = "pin_login"


class PublicSignUpThrottle(AnonRateThrottle):
    scope = "public_sign_up"


class PasswordLoginThrottle(AnonRateThrottle):
    """Password sign-in: credential stuffing across
    many accounts from one address."""

    scope = "password_login"


class PasswordResetThrottle(AnonRateThrottle):
    """Reset emails: stops one address mail-bombing members or probing at volume."""

    scope = "password_reset"


class MfaVerifyThrottle(AnonRateThrottle):
    scope = "mfa_verify"


class TenantLookupThrottle(AnonRateThrottle):
    # Tenant IDs are six digits; this keeps anyone from walking them to list customers.
    scope = "tenant_lookup"


class EmailCodeStartThrottle(AnonRateThrottle):
    """Sign-in code emails: one address can't mail-bomb members or probe at volume."""

    scope = "email_code_start"


class EmailCodeVerifyThrottle(AnonRateThrottle):
    scope = "email_code_verify"


class SuperadminDoorThrottle(AnonRateThrottle):
    """The private superadmin sign-in page: far stricter than the public sign-in."""

    scope = "superadmin_door"


class PasskeySignInThrottle(AnonRateThrottle):
    """Passkey sign-in (Face ID / Touch ID): challenges are cheap rows; cap them per IP."""

    scope = "passkey_sign_in"
