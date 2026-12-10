"""Company sign-in: OpenID Connect (Entra ID / Google / Okta) and SAML 2.0."""

import base64
import datetime as dt
import time
import uuid
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from django.conf import settings
from lxml import etree
from rest_framework.test import APIClient
from signxml import XMLSigner

from apps.accounts import mfa
from apps.accounts.models import Member, Role
from apps.audit.models import AuditEntry
from apps.identity import oidc, saml
from apps.identity.models import (
    DirectorySettings,
    ExternalIdentity,
    IdentityProvider,
    SsoAttempt,
)
from conftest import client_for, make_member

ISSUER = "https://login.microsoftonline.com/11111111-2222-3333-4444-555555555555/v2.0"
APP = "https://acme.soteriaforge.com"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


# --- helpers -------------------------------------------------------------------------
@pytest.fixture
def entra(acme):
    return IdentityProvider.objects.create(
        tenant=acme,
        name="Acme Microsoft",
        kind="oidc",
        preset="microsoft",
        issuer=ISSUER,
        client_id="client-123",
        client_secret=mfa.encrypt("s3cret"),
        email_domains=["acme.com"],
    )


DOC = {
    "issuer": ISSUER,
    "authorization_endpoint": "https://login.example/authorize",
    "token_endpoint": "https://login.example/token",
    "jwks_uri": "https://login.example/keys",
    "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic"],
}


class _Jwk:
    def __init__(self, key):
        self.key = key


class _Jwks:
    def __init__(self, *a, **kw):
        pass

    def get_signing_key_from_jwt(self, token):
        return _Jwk(KEY.public_key())


def _id_token(nonce, *, sub="entra-sub-1", email="pat@acme.com", key=KEY, **claims):
    now = int(time.time())
    body = {
        "iss": ISSUER,
        "aud": "client-123",
        "sub": sub,
        "iat": now,
        "exp": now + 600,
        "nonce": nonce,
        "email": email,
        "name": "Pat Rivera",
        **claims,
    }
    return jwt.encode(body, key, algorithm="RS256")


@pytest.fixture
def oidc_provider(monkeypatch):
    """Stands in for the provider: discovery, keys and the token endpoint."""
    state = {"claims": {}, "key": KEY, "posted": []}
    monkeypatch.setattr(oidc, "discover", lambda issuer: DOC)
    monkeypatch.setattr(oidc.jwt, "PyJWKClient", _Jwks)

    class _Response:
        status_code = 200

        def __init__(self, body):
            self._body = body

        def json(self):
            return self._body

    def post(url, data=None, auth=None, timeout=None):
        state["posted"].append({"url": url, "data": data, "auth": auth})
        from apps.tenants import rls

        with rls.bypass():
            attempt = SsoAttempt.objects.order_by("-created_at").first()
        return _Response(
            {"id_token": _id_token(attempt.nonce, key=state["key"], **state["claims"])}
        )

    monkeypatch.setattr(oidc.httpx, "post", post)
    return state


def start(provider, origin=APP, **params):
    res = APIClient().get(f"/api/auth/sso/{provider.pk}/start", {"origin": origin, **params})
    return res


def oidc_round_trip(provider, **params):
    res = start(provider, **params)
    assert res.status_code == 302, getattr(res, "data", res)
    query = parse_qs(urlparse(res["Location"]).query)
    back = APIClient().get(
        "/api/auth/sso/oidc/callback", {"state": query["state"][0], "code": "the-code"}
    )
    assert back.status_code == 302
    return query, back["Location"]


def handoff(location):
    return parse_qs(urlparse(location).query)


def exchange(code):
    return APIClient().post("/api/auth/sso/exchange", {"code": code}, format="json")


# --- OpenID Connect ------------------------------------------------------------------
def test_providers_list_is_public_per_tenant(entra, lakewood):
    res = APIClient().get("/api/auth/sso/providers", HTTP_X_FORGE_TENANT="acme")
    assert res.status_code == 200
    assert res.data["providers"][0]["name"] == "Acme Microsoft"
    assert res.data["required"] is False
    other = APIClient().get("/api/auth/sso/providers", HTTP_X_FORGE_TENANT="lakewood")
    assert other.data["providers"] == []


def test_start_sends_the_browser_to_the_provider_with_pkce(entra, oidc_provider):
    res = start(entra, loginHint="pat@acme.com", returnUrl="/courses")
    assert res.status_code == 302
    url = urlparse(res["Location"])
    query = parse_qs(url.query)
    assert url.netloc == "login.example"
    assert query["client_id"] == ["client-123"]
    assert query["redirect_uri"] == [f"{settings.PUBLIC_URL}/api/auth/sso/oidc/callback"]
    assert query["code_challenge_method"] == ["S256"]
    assert query["login_hint"] == ["pat@acme.com"]
    attempt = SsoAttempt.objects.get()
    assert attempt.return_to == f"{APP}/login?returnUrl=%2Fcourses"
    assert query["state"][0] not in attempt.state_hash  # stored hashed


@pytest.mark.parametrize(
    "origin", ["https://evil.example", "https://api.soteriaforge.com", "javascript:alert(1)"]
)
def test_start_refuses_to_hand_off_to_other_sites(entra, origin):
    assert start(entra, origin=origin).status_code == 400


def test_first_sign_in_creates_a_learner_and_signs_them_in(entra, oidc_provider):
    query, location = oidc_round_trip(entra)
    assert location.startswith(f"{APP}/login?")
    code = handoff(location)["sso"][0]
    res = exchange(code)
    assert res.status_code == 200, res.data
    me = client_for(res.data["access"], tenant="acme").get("/api/me")
    assert me.data["member"]["email"] == "pat@acme.com"
    member = Member.objects.get(email="pat@acme.com")
    assert member.role == Role.LEARNER and member.status == Member.Status.ACTIVE
    assert member.display_name == "Pat Rivera"
    assert ExternalIdentity.objects.get(member=member).subject == "entra-sub-1"
    assert AuditEntry.objects.filter(action="auth.login", target_id=str(member.pk)).exists()
    # The client secret went to the token endpoint, with the PKCE verifier.
    posted = oidc_provider["posted"][0]
    assert posted["auth"] == ("client-123", "s3cret")
    assert posted["data"]["code_verifier"]
    # The hand-off code works once.
    assert exchange(code).status_code == 401


def test_existing_member_is_linked_by_email_then_by_subject(entra, oidc_provider, acme):
    member = Member.objects.create(
        tenant=acme, email="pat@acme.com", role=Role.INSTRUCTOR, status="invited"
    )
    _q, location = oidc_round_trip(entra)
    assert exchange(handoff(location)["sso"][0]).status_code == 200
    member.refresh_from_db()
    assert member.status == Member.Status.ACTIVE and member.role == Role.INSTRUCTOR
    # Their email changes at the company: the subject still finds them.
    oidc_provider["claims"] = {"email": "pat.rivera@acme.com"}
    _q, location = oidc_round_trip(entra)
    res = exchange(handoff(location)["sso"][0])
    me = client_for(res.data["access"], tenant="acme").get("/api/me")
    assert me.data["member"]["uid"] == str(member.pk)


def test_other_domains_are_refused(entra, oidc_provider):
    oidc_provider["claims"] = {"email": "someone@gmail.com", "sub": "x"}
    _q, location = oidc_round_trip(entra)
    assert handoff(location)["sso_error"] == ["not_allowed"]
    assert not Member.objects.filter(email="someone@gmail.com").exists()
    assert AuditEntry.objects.filter(action="auth.sso.failed").exists()


def test_no_auto_create_means_admins_add_people_first(entra, oidc_provider):
    entra.auto_create = False
    entra.save()
    _q, location = oidc_round_trip(entra)
    assert handoff(location)["sso_error"] == ["no_account"]


def test_deactivated_members_cant_sign_in(entra, oidc_provider, acme):
    Member.objects.create(tenant=acme, email="pat@acme.com", status="deactivated")
    _q, location = oidc_round_trip(entra)
    assert handoff(location)["sso_error"] == ["deactivated"]


def test_a_token_signed_by_another_key_is_refused(entra, oidc_provider):
    oidc_provider["key"] = OTHER_KEY  # the provider's published key is still KEY
    _q, location = oidc_round_trip(entra)
    assert handoff(location)["sso_error"] == ["failed"]


def test_state_is_single_use(entra, oidc_provider):
    res = start(entra)
    state = parse_qs(urlparse(res["Location"]).query)["state"][0]
    first = APIClient().get("/api/auth/sso/oidc/callback", {"state": state, "code": "c"})
    assert first.status_code == 302
    again = APIClient().get("/api/auth/sso/oidc/callback", {"state": state, "code": "c"})
    assert again.status_code == 400


def test_a_superadmin_is_never_reached_through_a_tenant_provider(entra, oidc_provider):
    Member.objects.create(tenant=None, email="pat@acme.com", role=Role.SUPERADMIN)
    _q, location = oidc_round_trip(entra)
    res = exchange(handoff(location)["sso"][0])
    me = client_for(res.data["access"], tenant="acme").get("/api/me")
    assert me.data["member"]["role"] == "learner"  # a new tenant learner, not the superadmin


def test_members_with_an_authenticator_still_use_it(entra, oidc_provider, acme):
    member = make_member(acme, "x", Role.TENANT_ADMIN)
    member.email = "pat@acme.com"
    member.save()
    secret = mfa.new_secret()
    from django.utils import timezone

    from apps.accounts.models import MfaFactor

    MfaFactor.objects.create(member=member, secret=mfa.encrypt(secret), confirmed_at=timezone.now())
    _q, location = oidc_round_trip(entra)
    res = exchange(handoff(location)["sso"][0])
    assert res.status_code == 200
    assert res.data["mfaRequired"] is True and "access" not in res.data


def test_google_needs_a_verified_workspace_email(acme, oidc_provider, monkeypatch):
    google = IdentityProvider.objects.create(
        tenant=acme, name="Google", kind="oidc", preset="google",
        issuer=ISSUER, client_id="client-123", client_secret=mfa.encrypt("s"),
        email_domains=["acme.com"],
    )  # fmt: skip
    oidc_provider["claims"] = {"email_verified": True, "hd": "other.com"}
    _q, location = oidc_round_trip(google)
    assert handoff(location)["sso_error"] == ["failed"]
    oidc_provider["claims"] = {"email_verified": True, "hd": "acme.com"}
    _q, location = oidc_round_trip(google)
    assert "sso" in handoff(location)


# --- SSO required --------------------------------------------------------------------
def test_sso_required_blocks_passwords_except_for_tenant_admins_and_pins(
    entra, acme, oidc_provider
):
    DirectorySettings.objects.create(tenant=acme, sso_required=True)
    learner = make_member(acme, "worker")
    learner.set_password("a-long-password-1")
    learner.save()
    admin = make_member(acme, "boss", Role.TENANT_ADMIN)
    admin.set_password("a-long-password-2")
    admin.save()
    pin_only = Member(tenant=acme, username="e1001", role=Role.LEARNER)
    pin_only.set_pin("482613")
    pin_only.save()

    def login(email, password):
        return APIClient().post(
            "/api/auth/login",
            {"email": email, "password": password, "tenant": "acme"},
            format="json",
        )

    refused = login("worker@example.com", "a-long-password-1")
    assert refused.status_code == 403 and refused.data["code"] == "sso_required"
    # A wrong password still gets the ordinary answer (nothing revealed).
    assert login("worker@example.com", "wrong-password-xx").status_code == 401
    assert login("boss@example.com", "a-long-password-2").status_code == 200
    pin = APIClient().post(
        "/api/auth/pin", {"username": "e1001", "pin": "482613", "tenant": "acme"}, format="json"
    )
    assert pin.status_code == 200
    assert APIClient().get("/api/auth/sso/providers", HTTP_X_FORGE_TENANT="acme").data["required"]


def test_sso_required_turns_off_when_the_last_provider_goes(entra, acme, monkeypatch):
    monkeypatch.setattr(oidc, "discover", lambda issuer: DOC)
    make_member(acme, "boss", Role.TENANT_ADMIN)
    from conftest import sign_in

    admin = client_for(sign_in("boss"), tenant="acme")
    res = admin.put(
        "/api/identity/settings",
        {"ssoRequired": True, "defaultRole": "learner", "scimSendInvites": False},
        format="json",
    )
    assert res.status_code == 200 and res.data["ssoRequired"]
    assert admin.delete(f"/api/identity/providers/{entra.pk}").status_code == 204
    assert not DirectorySettings.objects.get(tenant=acme).sso_required


# --- admin configuration -------------------------------------------------------------
@pytest.fixture
def admin(acme):
    from conftest import sign_in

    make_member(acme, "boss", Role.TENANT_ADMIN)
    return client_for(sign_in("boss"), tenant="acme")


def provider_body(**kw):
    return {
        "name": "Microsoft",
        "kind": "oidc",
        "preset": "microsoft",
        "issuer": ISSUER,
        "clientId": "client-123",
        "clientSecret": "s3cret",
        "emailDomains": ["Acme.com", "@acme.co.uk"],
        **kw,
    }


def test_admin_adds_a_provider_and_the_secret_is_never_shown(admin, monkeypatch):
    monkeypatch.setattr(oidc, "discover", lambda issuer: DOC)
    res = admin.post("/api/identity/providers", provider_body(), format="json")
    assert res.status_code == 201, res.data
    assert res.data["emailDomains"] == ["acme.com", "acme.co.uk"]
    assert res.data["hasClientSecret"] and "clientSecret" not in res.data
    stored = IdentityProvider.objects.get()
    assert mfa.decrypt(stored.client_secret) == "s3cret"
    # Saving again without a secret keeps it.
    body = provider_body(clientSecret="", name="Microsoft 365")
    again = admin.put(f"/api/identity/providers/{stored.pk}", body, format="json")
    assert again.status_code == 200
    stored.refresh_from_db()
    assert mfa.decrypt(stored.client_secret) == "s3cret"
    assert AuditEntry.objects.filter(action="directory.provider.created").exists()


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"emailDomains": ["gmail.com"]}, "emailDomains"),
        ({"emailDomains": []}, "emailDomains"),
        ({"issuer": "https://login.microsoftonline.com/common/v2.0"}, "issuer"),
        ({"clientId": ""}, "clientId"),
    ],
)
def test_provider_settings_are_checked(admin, monkeypatch, override, field):
    monkeypatch.setattr(oidc, "discover", lambda issuer: DOC)
    res = admin.post("/api/identity/providers", provider_body(**override), format="json")
    assert res.status_code == 400 and field in res.data


def test_learners_cant_see_sign_in_settings(acme, entra):
    from conftest import sign_in

    make_member(acme, "kid")
    learner = client_for(sign_in("kid"), tenant="acme")
    assert learner.get("/api/identity/providers").status_code == 403


def test_providers_are_tenant_isolated(admin, lakewood):
    other = IdentityProvider.objects.create(
        tenant=lakewood, name="Theirs", kind="oidc", issuer=ISSUER, client_id="c",
        email_domains=["lakewood.edu"],
    )  # fmt: skip
    assert admin.get("/api/identity/providers").data == []
    assert admin.delete(f"/api/identity/providers/{other.pk}").status_code == 404


# --- SAML 2.0 ------------------------------------------------------------------------
def _certificate():
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "idp.acme.com")])
    now = dt.datetime.now(dt.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(KEY.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=365))
        .sign(KEY, hashes.SHA256())
    )
    return cert.public_bytes(serialization.Encoding.PEM).decode()


CERT = _certificate()
KEY_PEM = KEY.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
)


@pytest.fixture
def okta(acme):
    return IdentityProvider.objects.create(
        tenant=acme,
        name="Okta",
        kind="saml",
        preset="okta",
        idp_entity_id="http://www.okta.com/exk1",
        idp_sso_url="https://acme.okta.com/app/sso/saml",
        idp_certificate=CERT,
        email_domains=["acme.com"],
    )


def _assertion_xml(provider, request_id, *, email="lee@acme.com", audience=None, minutes=5):
    now = dt.datetime.now(dt.UTC)
    later = now + dt.timedelta(minutes=minutes)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    audience = audience or saml.entity_id(provider)
    return f"""<saml:Assertion xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
 ID="_a{uuid.uuid4().hex}" Version="2.0" IssueInstant="{now:{fmt}}">
<saml:Issuer>http://www.okta.com/exk1</saml:Issuer>
<saml:Subject>
<saml:NameID Format="urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress"
>{email}</saml:NameID>
<saml:SubjectConfirmation Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">
<saml:SubjectConfirmationData InResponseTo="{request_id}" NotOnOrAfter="{later:{fmt}}"
 Recipient="{saml.acs_url()}"/>
</saml:SubjectConfirmation></saml:Subject>
<saml:Conditions NotBefore="{now - dt.timedelta(minutes=1):{fmt}}" NotOnOrAfter="{later:{fmt}}">
<saml:AudienceRestriction><saml:Audience>{audience}</saml:Audience></saml:AudienceRestriction>
</saml:Conditions>
<saml:AttributeStatement>
<saml:Attribute Name="firstName"><saml:AttributeValue>Lee</saml:AttributeValue></saml:Attribute>
<saml:Attribute Name="lastName"><saml:AttributeValue>Okafor</saml:AttributeValue></saml:Attribute>
</saml:AttributeStatement>
</saml:Assertion>"""


def _sign(element):
    return XMLSigner(c14n_algorithm="http://www.w3.org/2001/10/xml-exc-c14n#").sign(
        element, key=KEY_PEM, cert=CERT
    )


def _response(provider, request_id, *, sign="assertion", extra="", **kw):
    assertion = etree.fromstring(_assertion_xml(provider, request_id, **kw))
    if sign == "assertion":
        assertion = _sign(assertion)
    response = etree.fromstring(
        f"""<samlp:Response xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
 xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion" ID="_r{uuid.uuid4().hex}" Version="2.0"
 IssueInstant="2026-01-01T00:00:00Z" Destination="{saml.acs_url()}" InResponseTo="{request_id}">
<saml:Issuer>http://www.okta.com/exk1</saml:Issuer>
<samlp:Status><samlp:StatusCode Value="urn:oasis:names:tc:SAML:2.0:status:Success"/></samlp:Status>
</samlp:Response>"""
    )
    response.append(assertion)
    if extra:
        response.append(etree.fromstring(extra))
    if sign == "response":
        response = _sign(response)
    return base64.b64encode(etree.tostring(response)).decode()


def saml_start(provider):
    res = start(provider)
    assert res.status_code == 302
    query = parse_qs(urlparse(res["Location"]).query)
    assert res["Location"].startswith(provider.idp_sso_url)
    attempt = SsoAttempt.objects.order_by("-created_at").first()
    return query["RelayState"][0], attempt.verifier


def acs(relay, body):
    return APIClient().post("/api/auth/sso/saml/acs", {"SAMLResponse": body, "RelayState": relay})


@pytest.mark.parametrize("sign", ["assertion", "response"])
def test_saml_sign_in_with_a_signed_assertion_or_response(okta, sign):
    relay, request_id = saml_start(okta)
    res = acs(relay, _response(okta, request_id, sign=sign))
    assert res.status_code == 302, res.content
    query = handoff(res["Location"])
    assert "sso" in query, query
    tokens = exchange(query["sso"][0])
    assert tokens.status_code == 200
    member = Member.objects.get(email="lee@acme.com")
    assert member.display_name == "Lee Okafor"


def test_saml_refuses_unsigned_or_tampered_responses(okta):
    relay, request_id = saml_start(okta)
    assert "sso_error" in handoff(acs(relay, _response(okta, request_id, sign="none"))["Location"])

    relay, request_id = saml_start(okta)
    signed = base64.b64decode(_response(okta, request_id)).decode()
    tampered = signed.replace("lee@acme.com", "ceo@acme.com")
    res = acs(relay, base64.b64encode(tampered.encode()).decode())
    assert handoff(res["Location"])["sso_error"] == ["failed"]
    assert not Member.objects.filter(email="ceo@acme.com").exists()


def test_saml_refuses_a_wrapped_extra_assertion(okta):
    relay, request_id = saml_start(okta)
    forged = _assertion_xml(okta, request_id, email="ceo@acme.com")
    res = acs(relay, _response(okta, request_id, extra=forged))
    assert handoff(res["Location"])["sso_error"] == ["failed"]
    assert not Member.objects.filter(email__in=["ceo@acme.com", "lee@acme.com"]).exists()


def test_saml_checks_audience_and_expiry(okta):
    relay, request_id = saml_start(okta)
    res = acs(relay, _response(okta, request_id, audience="https://someone-else"))
    assert handoff(res["Location"])["sso_error"] == ["failed"]
    relay, request_id = saml_start(okta)
    res = acs(relay, _response(okta, request_id, minutes=-10))
    assert handoff(res["Location"])["sso_error"] == ["failed"]


def test_saml_answer_for_another_sign_in_is_refused(okta):
    relay, _request_id = saml_start(okta)
    res = acs(relay, _response(okta, "_someone_elses_request"))
    assert handoff(res["Location"])["sso_error"] == ["failed"]


def test_saml_metadata_names_our_entity_and_acs(okta):
    res = APIClient().get(f"/api/auth/sso/saml/{okta.pk}/metadata")
    assert res.status_code == 200
    body = res.content.decode()
    assert saml.entity_id(okta) in body and saml.acs_url() in body


def test_certificate_can_be_pasted_without_pem_headers():
    body = "".join(CERT.strip().splitlines()[1:-1])
    assert saml.normalize_certificate(body).strip() == CERT.strip()
