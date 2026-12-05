"""Per-IP rate limits for the public, unauthenticated endpoints.

The per-account lockout (`AUTH_LOCKOUT_ATTEMPTS`) stops anyone walking one member's
10,000 PINs, but not trying a common PIN against many usernames, or creating accounts
in bulk. These limits cap that per client address. Rates are in
`REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]`; DRF finds the client behind
`NUM_PROXIES` trusted proxies.

The counters live in the Django cache, so they hold per API instance until a shared
cache is configured. The account lockout, kept in Postgres, is the backstop.
"""

from rest_framework.throttling import AnonRateThrottle


class PinLoginThrottle(AnonRateThrottle):
    # Generous enough for a crew signing in at shift start behind one site NAT.
    scope = "pin_login"


class PublicSignUpThrottle(AnonRateThrottle):
    scope = "public_sign_up"


class TenantLookupThrottle(AnonRateThrottle):
    # Tenant IDs are six digits; this keeps anyone from walking them to list customers.
    scope = "tenant_lookup"
