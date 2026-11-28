"""The reserved platform tenant that holds shareable library courses.

It is an ordinary tenant row (status archived, so no tenant member can act in it)
that only superadmins reach, through `X-Forge-Tenant: library`.
"""

LIBRARY_TENANT_ID = "library"

# The platform's own open-enrollment tenant: public programs (OSHA 10/30, webinars)
# that individuals and companies sign up for from the storefront landing page. Unlike
# the library it is active, because its learners sign in, at academy.<root domain>
# like any tenant subdomain. Reserved from provisioning; superadmins run it.
PUBLIC_TENANT_ID = "academy"
