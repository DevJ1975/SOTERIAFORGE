"""OpenID Connect sign-in (authorization code + PKCE) against a tenant's provider.

Microsoft Entra ID: issuer https://login.microsoftonline.com/<directory id>/v2.0
(one directory, never "common", so only that company's accounts get in).
Google Workspace: issuer https://accounts.google.com, limited to the tenant's domains
by the `hd` claim. Okta and others: their issuer URL.
"""

import base64
import hashlib
import secrets
from urllib.parse import urlencode

import httpx
import jwt
from django.conf import settings
from django.core.cache import cache

from apps.accounts import mfa as crypto

from .models import IdentityProvider

DISCOVERY_TTL = 3600
HTTP_TIMEOUT = 10.0
GOOGLE_ISSUER = "https://accounts.google.com"
ALGORITHMS = ["RS256", "RS384", "RS512", "ES256", "ES384", "PS256"]


class OidcError(Exception):
    """The provider's answer can't be trusted; the message is safe to show an admin."""

    def __init__(self, message: str):
        super().__init__(message)
        # Always one of our own fixed sentences, never a library's text.
        self.message = message


def callback_url() -> str:
    return f"{settings.PUBLIC_URL}/api/auth/sso/oidc/callback"


def discover(issuer: str) -> dict:
    issuer = issuer.rstrip("/")
    key = "sso:oidc:discovery:" + hashlib.sha256(issuer.encode()).hexdigest()
    doc = cache.get(key)
    if doc is None:
        try:
            response = httpx.get(f"{issuer}/.well-known/openid-configuration", timeout=HTTP_TIMEOUT)
            response.raise_for_status()
            doc = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise OidcError("Couldn't read the provider's OpenID configuration.") from exc
        if str(doc.get("issuer", "")).rstrip("/") != issuer:
            raise OidcError("The provider's configuration names a different issuer.")
        for field in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            if not str(doc.get(field, "")).startswith("https://"):
                raise OidcError(f"The provider's configuration has no HTTPS {field}.")
        cache.set(key, doc, DISCOVERY_TTL)
    return doc


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
    return verifier, challenge.rstrip(b"=").decode()


def authorization_url(
    provider: IdentityProvider, *, state: str, nonce: str, challenge: str, login_hint: str = ""
) -> str:
    doc = discover(provider.issuer)
    params = {
        "response_type": "code",
        "client_id": provider.client_id,
        "redirect_uri": callback_url(),
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    if login_hint:
        params["login_hint"] = login_hint
    if provider.preset == IdentityProvider.Preset.GOOGLE and len(provider.email_domains) == 1:
        params["hd"] = provider.email_domains[0]  # Google: go straight to that Workspace
    if provider.preset == IdentityProvider.Preset.MICROSOFT:
        params["prompt"] = "select_account"
    return f"{doc['authorization_endpoint']}?{urlencode(params)}"


def _jwks_client(uri: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(uri, cache_keys=True, lifespan=DISCOVERY_TTL, timeout=HTTP_TIMEOUT)


def exchange_code(provider: IdentityProvider, *, code: str, verifier: str, nonce: str) -> dict:
    """Trade the code for tokens and return the verified ID token's claims."""
    doc = discover(provider.issuer)
    secret = crypto.decrypt(provider.client_secret) if provider.client_secret else ""
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": callback_url(),
        "code_verifier": verifier,
        "client_id": provider.client_id,
    }
    methods = doc.get("token_endpoint_auth_methods_supported") or ["client_secret_basic"]
    auth = None
    if secret and "client_secret_basic" in methods:
        auth = (provider.client_id, secret)
    elif secret:
        data["client_secret"] = secret
    try:
        response = httpx.post(doc["token_endpoint"], data=data, auth=auth, timeout=HTTP_TIMEOUT)
    except httpx.HTTPError as exc:
        raise OidcError("Couldn't reach the provider to finish sign-in.") from exc
    if response.status_code != 200:
        raise OidcError("The provider refused the sign-in code.")
    id_token = (response.json() or {}).get("id_token")
    if not id_token:
        raise OidcError("The provider sent no ID token.")
    return verify_id_token(provider, id_token, nonce=nonce, doc=doc)


def verify_id_token(provider: IdentityProvider, id_token: str, *, nonce: str, doc: dict) -> dict:
    try:
        key = _jwks_client(doc["jwks_uri"]).get_signing_key_from_jwt(id_token)
        claims = jwt.decode(
            id_token,
            key.key,
            algorithms=ALGORITHMS,
            audience=provider.client_id,
            issuer=doc["issuer"],
            leeway=120,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise OidcError("The provider's ID token didn't verify.") from exc
    if not nonce or not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
        raise OidcError("The sign-in answer doesn't match this sign-in.")
    return claims


def person_from_claims(provider: IdentityProvider, claims: dict) -> dict:
    """Subject, email and name, applying each provider's rules for a trusted email."""
    email = str(claims.get("email") or "").strip().lower()
    if provider.preset == IdentityProvider.Preset.MICROSOFT and not email:
        # Work accounts without a mailbox attribute: the sign-in name (UPN) is the email.
        email = str(claims.get("preferred_username") or "").strip().lower()
    if claims.get("email_verified") is False or claims.get("email_verified") == "false":
        raise OidcError("The provider says this email address isn't verified.")
    if provider.preset == IdentityProvider.Preset.GOOGLE:
        if claims.get("email_verified") is not True:
            raise OidcError("Google says this email address isn't verified.")
        if provider.email_domains and str(claims.get("hd", "")).lower() not in {
            d.lower() for d in provider.email_domains
        }:
            raise OidcError("Sign in with your company Google Workspace account.")
    name = str(claims.get("name") or "").strip()
    if not name:
        name = " ".join(
            p for p in (claims.get("given_name"), claims.get("family_name")) if p
        ).strip()
    return {
        "subject": str(claims["sub"]),
        "email": email,
        "name": name,
        "given_name": str(claims.get("given_name") or ""),
        "family_name": str(claims.get("family_name") or ""),
    }
