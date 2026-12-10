from rest_framework.throttling import AnonRateThrottle


class SsoStartThrottle(AnonRateThrottle):
    scope = "sso_start"


class SsoExchangeThrottle(AnonRateThrottle):
    scope = "sso_exchange"
