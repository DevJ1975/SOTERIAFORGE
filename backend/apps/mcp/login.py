"""Sign-in for the OAuth authorize step: the same email + password check as the API.

A successful sign-in gives the browser a Django session for the shadow OAuth user of
that membership (apps/mcp/principal.py). Failed attempts count toward the same
lockout as `/api/auth/login`.
"""

from django.conf import settings
from django.contrib.auth import login
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from apps.accounts import mfa, tokens
from apps.accounts.auth_views import BAD_LOGIN, BAD_MFA_CODE, verify_mfa_challenge, verify_password
from apps.accounts.models import Member
from apps.identity.policy import SSO_REQUIRED_MESSAGE, SsoRequired
from apps.tenants import rls
from apps.tenants.models import Tenant

from .principal import user_for


class _SignInError(Exception):
    pass


class _NeedsCode(Exception):
    """Password was right; the member has an authenticator, so ask for a code."""

    def __init__(self, challenge: str):
        super().__init__("code needed")
        self.challenge = challenge


@require_http_methods(["GET", "POST"])
def login_view(request: HttpRequest) -> HttpResponse:
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    org = (request.POST.get("org") or request.GET.get("org") or "").strip().lower()
    email = request.POST.get("email", "").strip()
    error = ""
    challenge = ""
    if request.method == "POST":
        try:
            if request.POST.get("challenge"):
                member, tenant = _second_step(
                    request.POST["challenge"], request.POST.get("code", ""), org
                )
            else:
                member, tenant = _sign_in(email, request.POST.get("password", ""), org)
        except _NeedsCode as exc:
            challenge = exc.challenge
        except _SignInError as exc:
            error = str(exc)
            challenge = request.POST.get("challenge", "") if error == BAD_MFA_CODE else ""
        else:
            login(request, user_for(member, tenant), backend=settings.AUTHENTICATION_BACKENDS[0])
            if url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect("/")
    status = 200 if not error else 401
    return render(
        request,
        "mcp/login.html",
        {"next": next_url, "org": org, "email": email, "error": error, "challenge": challenge},
        status=status,
    )


def _sign_in(email: str, password: str, org: str) -> tuple[Member, Tenant | None]:
    if not email or not password:
        raise _SignInError("Enter your email and password.")
    try:
        member, _locked = verify_password(email, org, password)
    except SsoRequired as exc:
        raise _SignInError(SSO_REQUIRED_MESSAGE) from exc
    # Locked or wrong: one answer, so a lock doesn't confirm the account exists.
    if member is None:
        raise _SignInError(BAD_LOGIN)
    with rls.bypass():
        if mfa.is_enabled(member):
            raise _NeedsCode(mfa.issue_challenge(member, tokens.password_fingerprint(member)))
        if mfa.enrolment_pending(member):
            raise _SignInError(
                "Your role needs two-step sign-in. Set it up in Soteria Forge first, "
                "then connect your assistant."
            )
    return member, _acting_tenant(member, org)


def _second_step(challenge: str, code: str, org: str) -> tuple[Member, Tenant | None]:
    member, locked_for = verify_mfa_challenge(challenge, code)
    if locked_for:
        raise _SignInError("Too many failed attempts. Try again later.")
    if member is None:
        raise _SignInError(BAD_MFA_CODE)
    return member, _acting_tenant(member, org)


def _acting_tenant(member: Member, org: str) -> Tenant | None:
    if member.tenant_id is not None:
        tenant = member.tenant
    elif org:  # a platform admin acting inside an organization
        with rls.bypass():
            tenant = Tenant.objects.filter(pk=org).first()
    else:
        tenant = None
    if tenant is not None and tenant.status != Tenant.Status.ACTIVE:
        raise _SignInError("This organization isn't active.")
    return tenant
