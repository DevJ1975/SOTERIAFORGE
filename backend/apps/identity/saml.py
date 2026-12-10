"""SAML 2.0 sign-in (SP-initiated, HTTP-Redirect request, HTTP-POST response).

Forge is the service provider. Per provider:
- entity id:   <PUBLIC_URL>/api/auth/sso/saml/<provider id>
- ACS URL:     <PUBLIC_URL>/api/auth/sso/saml/acs
- metadata:    <PUBLIC_URL>/api/auth/sso/saml/<provider id>/metadata

The response (or the assertion in it) must carry an XML signature by the certificate
the tenant admin pasted in. Signatures are checked with signxml; everything we then
read comes only from the element the signature covers, so a forged assertion wrapped
around a signed one is ignored. Encrypted assertions aren't supported: turn assertion
encryption off at the provider (TLS already protects the POST).
"""

import base64
import secrets
import zlib
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from xml.sax.saxutils import escape, quoteattr

from django.conf import settings
from lxml import etree
from signxml import SignatureConfiguration, XMLVerifier
from signxml.exceptions import InvalidInput, InvalidSignature

from .models import IdentityProvider

NS = {
    "samlp": "urn:oasis:names:tc:SAML:2.0:protocol",
    "saml": "urn:oasis:names:tc:SAML:2.0:assertion",
    "ds": "http://www.w3.org/2000/09/xmldsig#",
}
SUCCESS = "urn:oasis:names:tc:SAML:2.0:status:Success"
EMAIL_FORMAT = "urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress"
CLOCK_SKEW = timedelta(minutes=3)
MAX_RESPONSE_BYTES = 512 * 1024

EMAIL_ATTRIBUTES = (
    "email",
    "mail",
    "emailaddress",
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress",
    "urn:oid:0.9.2342.19200300.100.1.3",
)
NAME_ATTRIBUTES = (
    "displayname",
    "name",
    "http://schemas.microsoft.com/identity/claims/displayname",
    "urn:oid:2.16.840.1.113730.3.1.241",
)
GIVEN_ATTRIBUTES = (
    "givenname",
    "firstname",
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/givenname",
    "urn:oid:2.5.4.42",
)
FAMILY_ATTRIBUTES = (
    "surname",
    "lastname",
    "sn",
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/surname",
    "urn:oid:2.5.4.4",
)


class SamlError(Exception):
    """The response can't be trusted; the message is safe to show an admin."""

    def __init__(self, message: str):
        super().__init__(message)
        # Always one of our own fixed sentences, never a library's text.
        self.message = message


def entity_id(provider: IdentityProvider) -> str:
    return f"{settings.PUBLIC_URL}/api/auth/sso/saml/{provider.id}"


def acs_url() -> str:
    return f"{settings.PUBLIC_URL}/api/auth/sso/saml/acs"


def _instant(when: datetime) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_request_id() -> str:
    return "_" + secrets.token_hex(20)  # an XML ID can't start with a digit


def authn_request_url(provider: IdentityProvider, *, request_id: str, relay_state: str) -> str:
    xml = (
        '<samlp:AuthnRequest xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol" '
        'xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion" '
        f'ID="{request_id}" Version="2.0" IssueInstant="{_instant(datetime.now(UTC))}" '
        f"Destination={quoteattr(provider.idp_sso_url)} "
        f"AssertionConsumerServiceURL={quoteattr(acs_url())} "
        'ProtocolBinding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST">'
        f"<saml:Issuer>{escape(entity_id(provider))}</saml:Issuer>"
        '<samlp:NameIDPolicy AllowCreate="true" '
        'Format="urn:oasis:names:tc:SAML:1.1:nameid-format:unspecified"/>'
        "</samlp:AuthnRequest>"
    )
    deflated = zlib.compress(xml.encode())[2:-4]  # raw DEFLATE (RFC 1951)
    query = urlencode(
        {"SAMLRequest": base64.b64encode(deflated).decode(), "RelayState": relay_state}
    )
    separator = "&" if "?" in provider.idp_sso_url else "?"
    return f"{provider.idp_sso_url}{separator}{query}"


def metadata_xml(provider: IdentityProvider) -> str:
    return (
        '<?xml version="1.0"?>\n'
        '<md:EntityDescriptor xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata" '
        f"entityID={quoteattr(entity_id(provider))}>"
        '<md:SPSSODescriptor AuthnRequestsSigned="false" WantAssertionsSigned="true" '
        'protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol">'
        f"<md:NameIDFormat>{EMAIL_FORMAT}</md:NameIDFormat>"
        '<md:AssertionConsumerService Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST" '
        f'Location={quoteattr(acs_url())} index="0" isDefault="true"/>'
        "</md:SPSSODescriptor></md:EntityDescriptor>\n"
    )


def normalize_certificate(text: str) -> str:
    """PEM from what an admin pasted: a PEM block, or the bare base64 from metadata."""
    body = "".join(
        line.strip()
        for line in text.strip().splitlines()
        if line.strip() and not line.startswith("-----")
    )
    if not body:
        return ""
    try:
        base64.b64decode(body, validate=True)
    except ValueError as exc:
        raise SamlError("That isn't a certificate. Paste the PEM or base64 text.") from exc
    lines = [body[i : i + 64] for i in range(0, len(body), 64)]
    return "-----BEGIN CERTIFICATE-----\n" + "\n".join(lines) + "\n-----END CERTIFICATE-----\n"


def _parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    value = value.strip().replace("Z", "+00:00")
    if "." in value:  # fractional seconds of any length
        head, _, tail = value.partition(".")
        frac = "".join(ch for ch in tail if ch.isdigit())
        zone = tail[len(frac) :]
        value = f"{head}.{frac[:6].ljust(6, '0')}{zone}"
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise SamlError("The response has a malformed time.") from exc
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _verified(element, certificate: str):
    """The element the signature directly inside `element` covers (signxml checks it)."""
    try:
        result = XMLVerifier().verify(
            element,
            x509_cert=certificate,
            expect_config=SignatureConfiguration(location="./", expect_references=1),
        )
    except (InvalidSignature, InvalidInput) as exc:
        raise SamlError("The response's signature didn't verify.") from exc
    return result.signed_xml


def parse_response(
    provider: IdentityProvider, saml_response: str, *, request_id: str, now: datetime | None = None
) -> dict:
    """Check a base64 SAMLResponse and return the person it names."""
    now = now or datetime.now(UTC)
    if len(saml_response) > MAX_RESPONSE_BYTES:
        raise SamlError("The response is too large.")
    try:
        raw = base64.b64decode(saml_response, validate=False)
        parser = etree.XMLParser(
            resolve_entities=False, no_network=True, huge_tree=False, remove_comments=True
        )
        root = etree.fromstring(raw, parser=parser)
    except (ValueError, etree.XMLSyntaxError) as exc:
        raise SamlError("The response isn't valid SAML.") from exc
    if root.tag != f"{{{NS['samlp']}}}Response":
        raise SamlError("The response isn't a SAML Response.")
    if root.findall(".//saml:EncryptedAssertion", NS):
        raise SamlError("Encrypted assertions aren't supported; turn encryption off.")
    if len(root.findall(".//saml:Assertion", NS)) != 1:
        raise SamlError("The response must hold exactly one assertion.")

    status = root.find("samlp:Status/samlp:StatusCode", NS)
    if status is None or status.get("Value") != SUCCESS:
        raise SamlError("The identity provider didn't sign you in.")

    certificate = normalize_certificate(provider.idp_certificate)
    if not certificate:
        raise SamlError("No signing certificate is set for this provider.")
    if root.find("ds:Signature", NS) is not None:
        signed = _verified(root, certificate)
        if signed.tag != root.tag:
            raise SamlError("The response's signature covers the wrong element.")
        assertions = signed.findall("saml:Assertion", NS)
        if len(assertions) != 1:
            raise SamlError("The response must hold exactly one assertion.")
        assertion = assertions[0]
        response = signed
    else:
        candidate = root.find("saml:Assertion", NS)
        if candidate is None or candidate.find("ds:Signature", NS) is None:
            raise SamlError("The response isn't signed.")
        assertion = _verified(candidate, certificate)
        if assertion.tag != f"{{{NS['saml']}}}Assertion":
            raise SamlError("The assertion's signature covers the wrong element.")
        response = root

    if response.get("InResponseTo") not in (None, request_id):
        raise SamlError("The response answers a different sign-in.")
    destination = response.get("Destination")
    if destination and destination != acs_url():
        raise SamlError("The response was sent to a different address.")

    issuer = (assertion.findtext("saml:Issuer", namespaces=NS) or "").strip()
    if provider.idp_entity_id and issuer != provider.idp_entity_id:
        raise SamlError("The assertion comes from a different identity provider.")

    conditions = assertion.find("saml:Conditions", NS)
    if conditions is None:
        raise SamlError("The assertion has no conditions.")
    not_before = _parse_time(conditions.get("NotBefore"))
    not_after = _parse_time(conditions.get("NotOnOrAfter"))
    if not_before and now + CLOCK_SKEW < not_before:
        raise SamlError("The assertion isn't valid yet. Check the server clocks.")
    if not_after is None or now - CLOCK_SKEW >= not_after:
        raise SamlError("The assertion has expired. Try signing in again.")
    audiences = [
        (a.text or "").strip()
        for a in conditions.findall("saml:AudienceRestriction/saml:Audience", NS)
    ]
    if entity_id(provider) not in audiences:
        raise SamlError("The assertion is for a different application (check the entity ID).")

    subject = assertion.find("saml:Subject", NS)
    name_id = subject.find("saml:NameID", NS) if subject is not None else None
    if name_id is None or not (name_id.text or "").strip():
        raise SamlError("The assertion names no one.")
    confirmed = False
    for confirmation in subject.findall("saml:SubjectConfirmation", NS):
        if confirmation.get("Method") != "urn:oasis:names:tc:SAML:2.0:cm:bearer":
            continue
        data = confirmation.find("saml:SubjectConfirmationData", NS)
        if data is None:
            continue
        expires = _parse_time(data.get("NotOnOrAfter"))
        if (
            data.get("Recipient") == acs_url()
            and data.get("InResponseTo") in (None, request_id)
            and expires is not None
            and now - CLOCK_SKEW < expires
        ):
            confirmed = True
    if not confirmed:
        raise SamlError("The assertion wasn't issued for this sign-in.")

    attributes: dict[str, str] = {}
    for attribute in assertion.findall("saml:AttributeStatement/saml:Attribute", NS):
        value = attribute.findtext("saml:AttributeValue", namespaces=NS)
        if value:
            attributes[(attribute.get("Name") or "").lower()] = value.strip()

    def pick(names: tuple[str, ...]) -> str:
        for n in names:
            if attributes.get(n.lower()):
                return attributes[n.lower()]
        return ""

    subject_value = name_id.text.strip()
    email = pick(EMAIL_ATTRIBUTES)
    if not email and "@" in subject_value:
        email = subject_value
    given, family = pick(GIVEN_ATTRIBUTES), pick(FAMILY_ATTRIBUTES)
    return {
        "subject": subject_value,
        "email": email.lower(),
        "name": pick(NAME_ATTRIBUTES) or " ".join(p for p in (given, family) if p),
        "given_name": given,
        "family_name": family,
    }
