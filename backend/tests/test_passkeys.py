"""Passkeys (Face ID / Touch ID / Windows Hello): adding, signing in, removing, audit.

A small software authenticator below builds real WebAuthn answers (P-256 keys, CBOR
attestation, signed assertions), so the server's checks run for real.
"""

import base64
import hashlib
import json
import secrets
from datetime import timedelta

import cbor2
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from django.conf import settings
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import mfa
from apps.accounts.models import Member, MfaFactor, Passkey, PasskeyChallenge, Role
from apps.accounts.tokens import issue_access
from apps.audit.models import AuditEntry
from conftest import make_member
from forge import settings as settings_module

PASSWORD = "correct horse battery staple"
RP_ID = "soteriaforge.com"  # tests run with the default FORGE_ROOT_DOMAIN
ACME = "https://acme.soteriaforge.com"
ACME_ADMIN = "https://acme.admin.soteriaforge.com"
CONSOLE = "https://app.soteriaforge.com"


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class Authenticator:
    """A Face ID-style platform authenticator holding one discoverable passkey."""

    def __init__(self, rp_id: str = RP_ID, *, verify_user: bool = True):
        self.rp_id = rp_id
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.credential_id = secrets.token_bytes(16)
        self.user_handle = b""
        self.verify_user = verify_user
        self.count = 0

    def _flags(self, attested: bool) -> int:
        flags = 0x01 | 0x08 | 0x10  # user present, backup eligible, backed up (synced)
        if self.verify_user:
            flags |= 0x04
        if attested:
            flags |= 0x40
        return flags

    def _auth_data(self, attested: bool) -> bytes:
        data = hashlib.sha256(self.rp_id.encode()).digest()
        data += bytes([self._flags(attested)]) + self.count.to_bytes(4, "big")
        if attested:
            numbers = self.key.public_key().public_numbers()
            cose = cbor2.dumps(
                {
                    1: 2,
                    3: -7,
                    -1: 1,
                    -2: numbers.x.to_bytes(32, "big"),
                    -3: numbers.y.to_bytes(32, "big"),
                }
            )
            data += b"\0" * 16 + len(self.credential_id).to_bytes(2, "big")
            data += self.credential_id + cose
        return data

    def _client_data(self, kind: str, options: dict, origin: str) -> bytes:
        return json.dumps(
            {"type": kind, "challenge": options["challenge"], "origin": origin}
        ).encode()

    def create(self, options: dict, origin: str) -> dict:
        self.user_handle = unb64(options["user"]["id"])
        client_data = self._client_data("webauthn.create", options, origin)
        attestation = cbor2.dumps(
            {"fmt": "none", "attStmt": {}, "authData": self._auth_data(attested=True)}
        )
        return {
            "id": b64(self.credential_id),
            "rawId": b64(self.credential_id),
            "type": "public-key",
            "response": {
                "clientDataJSON": b64(client_data),
                "attestationObject": b64(attestation),
                "transports": ["internal", "hybrid"],
            },
            "clientExtensionResults": {},
        }

    def get(self, options: dict, origin: str) -> dict:
        client_data = self._client_data("webauthn.get", options, origin)
        auth_data = self._auth_data(attested=False)
        signature = self.key.sign(
            auth_data + hashlib.sha256(client_data).digest(), ec.ECDSA(hashes.SHA256())
        )
        return {
            "id": b64(self.credential_id),
            "rawId": b64(self.credential_id),
            "type": "public-key",
            "response": {
                "clientDataJSON": b64(client_data),
                "authenticatorData": b64(auth_data),
                "signature": b64(signature),
                "userHandle": b64(self.user_handle),
            },
            "clientExtensionResults": {},
        }


def signed_in_client(member: Member, origin: str = ACME) -> APIClient:
    client = APIClient()
    headers = {"HTTP_AUTHORIZATION": f"Bearer {issue_access(member)}", "HTTP_ORIGIN": origin}
    if member.tenant_id:
        headers["HTTP_X_FORGE_TENANT"] = member.tenant_id
    client.credentials(**headers)
    return client


def add_passkey(member: Member, device: Authenticator, origin: str = ACME, **extra) -> dict:
    client = signed_in_client(member, origin)
    start = client.post(
        "/api/auth/passkeys/register/options", {"password": PASSWORD}, format="json"
    )
    assert start.status_code == 200, start.content
    done = client.post(
        "/api/auth/passkeys/register",
        {
            "challengeId": start.data["challengeId"],
            "credential": device.create(start.data["publicKey"], origin),
            **extra,
        },
        format="json",
    )
    assert done.status_code == 201, done.content
    return done.data


def passkey_sign_in(device: Authenticator, origin: str = ACME, tenant: str | None = "acme"):
    client = APIClient()
    client.credentials(HTTP_ORIGIN=origin)
    body = {"tenant": tenant} if tenant else {}
    start = client.post("/api/auth/passkeys/sign-in/options", body, format="json")
    assert start.status_code == 200, start.content
    res = client.post(
        "/api/auth/passkeys/sign-in",
        {
            "challengeId": start.data["challengeId"],
            "credential": device.get(start.data["publicKey"], origin),
            **body,
        },
        format="json",
    )
    return client, res


@pytest.fixture
def learner(acme):
    member = make_member(acme, "pat", display_name="Pat Doe")
    member.set_password(PASSWORD)
    member.save()
    return member


def test_options_ask_for_face_or_finger_and_a_synced_passkey(learner):
    client = signed_in_client(learner)
    res = client.post("/api/auth/passkeys/register/options", {"password": PASSWORD}, format="json")
    assert res.status_code == 200
    options = res.data["publicKey"]
    assert options["rp"] == {"id": RP_ID, "name": "Soteria Forge"}
    assert options["authenticatorSelection"]["userVerification"] == "required"
    assert options["authenticatorSelection"]["residentKey"] == "required"
    assert unb64(options["user"]["id"]) == learner.id.bytes
    assert options["user"]["name"] == "pat@example.com"


def test_add_passkey_then_sign_in_with_face_id(learner):
    device = Authenticator()
    added = add_passkey(learner, device)
    assert added["name"]  # a default name
    assert added["synced"] is True
    stored = Passkey.objects.get(member=learner)
    assert bytes(stored.credential_id) == device.credential_id
    assert stored.transports == ["internal", "hybrid"]
    assert AuditEntry.objects.filter(action="auth.passkey.added", actor=learner).exists()

    client, res = passkey_sign_in(device)
    assert res.status_code == 200, res.content
    assert res.data["access"]
    assert client.cookies["forge_refresh"].value
    entry = AuditEntry.objects.filter(action="auth.login", actor=learner).latest("id")
    assert entry.details["via"] == "passkey"
    stored.refresh_from_db()
    assert stored.last_used_at is not None


def test_mobile_client_gets_refresh_and_device_tokens(learner):
    device = Authenticator()
    add_passkey(learner, device)
    client = APIClient()
    client.credentials(HTTP_ORIGIN=ACME)
    start = client.post("/api/auth/passkeys/sign-in/options", {}, format="json")
    res = client.post(
        "/api/auth/passkeys/sign-in",
        {
            "challengeId": start.data["challengeId"],
            "credential": device.get(start.data["publicKey"], ACME),
            "tenant": "acme",
            "client": "mobile",
        },
        format="json",
    )
    assert res.status_code == 200
    assert res.data["refresh"] and res.data["device"]


def test_ipad_app_signs_in_without_knowing_the_tenant(learner, lakewood):
    # The Forge iPhone/iPad app on a personal device has no tenant subdomain. iOS signs
    # the passkey for "https://<rp id>" (the app's associated domain), and the passkey
    # itself says which organization the member belongs to.
    device = Authenticator()
    add_passkey(learner, device)
    app_origin = f"https://{settings.PASSKEY_RP_ID}"
    client = APIClient()
    client.credentials(HTTP_ORIGIN=app_origin)
    start = client.post("/api/auth/passkeys/sign-in/options", {}, format="json")
    assert start.status_code == 200, start.content

    def finish(**extra):
        return client.post(
            "/api/auth/passkeys/sign-in",
            {
                "challengeId": start.data["challengeId"],
                "credential": device.get(start.data["publicKey"], app_origin),
                **extra,
            },
            format="json",
        )

    res = finish(client="mobile")
    assert res.status_code == 200, res.content
    assert res.data["refresh"]

    # The web console still refuses a tenant member without a tenant (see above), and a
    # shared iPad set up for another organization still refuses this passkey.
    start = client.post("/api/auth/passkeys/sign-in/options", {}, format="json")
    assert finish(client="mobile", tenant="lakewood").status_code == 403


def test_name_defaults_from_the_device(learner):
    client = signed_in_client(learner)
    client.credentials(
        HTTP_AUTHORIZATION=f"Bearer {issue_access(learner)}",
        HTTP_ORIGIN=ACME,
        HTTP_X_FORGE_TENANT="acme",
        HTTP_USER_AGENT="Mozilla/5.0 (Macintosh; Intel Mac OS X 15_2) Safari/605.1.15",
    )
    device = Authenticator()
    start = client.post(
        "/api/auth/passkeys/register/options", {"password": PASSWORD}, format="json"
    )
    done = client.post(
        "/api/auth/passkeys/register",
        {
            "challengeId": start.data["challengeId"],
            "credential": device.create(start.data["publicKey"], ACME),
        },
        format="json",
    )
    assert done.data["name"] == "Mac"


def test_one_passkey_works_on_the_admin_site_too(acme):
    admin = make_member(acme, "boss", role=Role.TENANT_ADMIN)
    admin.set_password(PASSWORD)
    admin.save()
    device = Authenticator()
    add_passkey(admin, device, origin=ACME)
    _client, res = passkey_sign_in(device, origin=ACME_ADMIN)
    assert res.status_code == 200


def test_adding_needs_the_current_password(learner):
    client = signed_in_client(learner)
    res = client.post("/api/auth/passkeys/register/options", {}, format="json")
    assert res.status_code == 400
    assert "password" in res.data
    res = client.post("/api/auth/passkeys/register/options", {"password": "wrong"}, format="json")
    assert res.status_code == 400


def test_pin_only_and_demo_members_cannot_add(acme):
    pin_member = Member.objects.create(tenant=acme, username="e1001", role=Role.LEARNER)
    res = signed_in_client(pin_member).post(
        "/api/auth/passkeys/register/options", {}, format="json"
    )
    assert res.status_code == 403
    assert "email" in res.data["detail"]
    listed = signed_in_client(pin_member).get("/api/auth/passkeys")
    assert listed.data["canAdd"] is False

    demo = make_member(acme, "demo", demo_tester=True)
    res = signed_in_client(demo).post("/api/auth/passkeys/register/options", {}, format="json")
    assert res.status_code == 403


def test_answers_from_other_origins_are_refused(learner):
    device = Authenticator()
    add_passkey(learner, device)
    for origin in ("https://content.soteriaforge.com", "https://evil.example", ""):
        client = APIClient()
        if origin:
            client.credentials(HTTP_ORIGIN=origin)
        res = client.post("/api/auth/passkeys/sign-in/options", {}, format="json")
        assert res.status_code == 403, origin


def test_answer_signed_for_another_origin_is_refused(learner):
    """A page elsewhere can't relay an answer: the signed origin must match."""
    device = Authenticator()
    add_passkey(learner, device)
    client = APIClient()
    client.credentials(HTTP_ORIGIN=ACME)
    start = client.post("/api/auth/passkeys/sign-in/options", {}, format="json")
    res = client.post(
        "/api/auth/passkeys/sign-in",
        {
            "challengeId": start.data["challengeId"],
            "credential": device.get(start.data["publicKey"], "https://content.soteriaforge.com"),
            "tenant": "acme",
        },
        format="json",
    )
    assert res.status_code == 401
    assert AuditEntry.objects.filter(action="auth.passkey.failed").exists()


def test_user_verification_is_required(learner):
    device = Authenticator()
    add_passkey(learner, device)
    device.verify_user = False  # tapped, but no face / finger / passcode
    _client, res = passkey_sign_in(device)
    assert res.status_code == 401


def test_challenge_is_single_use(learner):
    device = Authenticator()
    add_passkey(learner, device)
    client = APIClient()
    client.credentials(HTTP_ORIGIN=ACME)
    start = client.post("/api/auth/passkeys/sign-in/options", {}, format="json")
    body = {
        "challengeId": start.data["challengeId"],
        "credential": device.get(start.data["publicKey"], ACME),
        "tenant": "acme",
    }
    assert client.post("/api/auth/passkeys/sign-in", body, format="json").status_code == 200
    assert client.post("/api/auth/passkeys/sign-in", body, format="json").status_code == 401


def test_expired_challenge_is_refused(learner):
    device = Authenticator()
    add_passkey(learner, device)
    client = APIClient()
    client.credentials(HTTP_ORIGIN=ACME)
    start = client.post("/api/auth/passkeys/sign-in/options", {}, format="json")
    PasskeyChallenge.objects.filter(pk=start.data["challengeId"]).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    res = client.post(
        "/api/auth/passkeys/sign-in",
        {
            "challengeId": start.data["challengeId"],
            "credential": device.get(start.data["publicKey"], ACME),
            "tenant": "acme",
        },
        format="json",
    )
    assert res.status_code == 401


def test_passkey_from_another_tenant_is_refused(learner, lakewood):
    device = Authenticator()
    add_passkey(learner, device)
    _client, res = passkey_sign_in(
        device, origin="https://lakewood.soteriaforge.com", tenant="lakewood"
    )
    assert res.status_code == 403
    assert res.data["code"] == "other_organization"
    assert "different organization" in res.data["detail"]


def test_console_only_signs_in_platform_admins(learner):
    device = Authenticator()
    add_passkey(learner, device)
    _client, res = passkey_sign_in(device, origin=CONSOLE, tenant=None)
    assert res.status_code == 403


def test_superadmin_passkey_works_in_the_console_and_any_tenant(db, acme):
    boss = Member.objects.create(email="jay@example.com", role=Role.SUPERADMIN)
    boss.set_password(PASSWORD)
    boss.save()
    device = Authenticator()
    add_passkey(boss, device, origin=CONSOLE)
    assert passkey_sign_in(device, origin=CONSOLE, tenant=None)[1].status_code == 200
    assert passkey_sign_in(device, origin=ACME, tenant="acme")[1].status_code == 200


def test_deactivated_member_cannot_sign_in(learner):
    device = Authenticator()
    add_passkey(learner, device)
    learner.status = Member.Status.DEACTIVATED
    learner.save()
    assert passkey_sign_in(device)[1].status_code == 401


def test_unknown_passkey_is_refused(learner):
    stranger = Authenticator()
    stranger.user_handle = learner.id.bytes
    assert passkey_sign_in(stranger)[1].status_code == 401


def test_cloned_counter_going_backwards_is_refused(learner):
    device = Authenticator()
    device.count = 5
    add_passkey(learner, device)
    device.count = 6
    assert passkey_sign_in(device)[1].status_code == 200
    device.count = 3
    assert passkey_sign_in(device)[1].status_code == 401


@override_settings(MFA_ENFORCED=True)
def test_passkey_counts_as_two_step_sign_in(acme):
    admin = make_member(acme, "boss", role=Role.TENANT_ADMIN)
    admin.set_password(PASSWORD)
    admin.save()
    secret = mfa.begin_setup(admin)
    mfa.confirm_setup(admin, mfa.code_at(secret, mfa.current_step()))
    MfaFactor.objects.filter(member=admin).update(last_step=mfa.current_step() - 2)
    device = Authenticator()
    add_passkey(admin, device)

    # The password still needs the authenticator code...
    res = APIClient().post(
        "/api/auth/login",
        {"email": admin.email, "password": PASSWORD, "tenant": "acme"},
        format="json",
    )
    assert res.data["mfaRequired"] is True
    # ...a passkey (device + face / finger) does not.
    _client, res = passkey_sign_in(device)
    assert res.status_code == 200
    assert "access" in res.data


def test_list_rename_and_remove(learner):
    device = Authenticator()
    added = add_passkey(learner, device, name="Work MacBook")
    client = signed_in_client(learner)
    listed = client.get("/api/auth/passkeys")
    assert listed.status_code == 200
    assert [p["name"] for p in listed.data["passkeys"]] == ["Work MacBook"]
    assert listed.data["canAdd"] is True and listed.data["needsPassword"] is True

    res = client.patch(f"/api/auth/passkeys/{added['id']}", {"name": "MacBook Air"}, format="json")
    assert res.data["name"] == "MacBook Air"
    assert AuditEntry.objects.filter(action="auth.passkey.renamed").exists()

    res = client.delete(f"/api/auth/passkeys/{added['id']}")
    assert res.status_code == 204
    assert not Passkey.objects.filter(member=learner).exists()
    assert AuditEntry.objects.filter(action="auth.passkey.removed").exists()
    assert passkey_sign_in(device)[1].status_code == 401


def test_cannot_touch_someone_elses_passkey(learner, acme):
    added = add_passkey(learner, Authenticator())
    other = make_member(acme, "sam")
    client = signed_in_client(other)
    assert client.delete(f"/api/auth/passkeys/{added['id']}").status_code == 404
    assert Passkey.objects.filter(member=learner).exists()


def test_same_device_cannot_be_added_twice(learner):
    device = Authenticator()
    add_passkey(learner, device)
    client = signed_in_client(learner)
    start = client.post(
        "/api/auth/passkeys/register/options", {"password": PASSWORD}, format="json"
    )
    excluded = [c["id"] for c in start.data["publicKey"]["excludeCredentials"]]
    assert excluded == [b64(device.credential_id)]
    res = client.post(
        "/api/auth/passkeys/register",
        {
            "challengeId": start.data["challengeId"],
            "credential": device.create(start.data["publicKey"], ACME),
        },
        format="json",
    )
    assert res.status_code == 400


def test_admin_reset_removes_passkeys(learner, acme):
    add_passkey(learner, Authenticator())
    admin = make_member(acme, "boss", role=Role.TENANT_ADMIN)
    res = signed_in_client(admin).post(f"/api/members/{learner.id}/mfa/reset")
    assert res.status_code == 204
    assert not Passkey.objects.filter(member=learner).exists()
    entry = AuditEntry.objects.filter(action="auth.mfa.reset").latest("id")
    assert entry.details["passkeys_removed"] == 1


@override_settings(PASSKEYS_ENABLED=False)
def test_switch_turns_passkeys_off(learner):
    client = APIClient()
    client.credentials(HTTP_ORIGIN=ACME)
    assert client.post("/api/auth/passkeys/sign-in/options", {}, format="json").status_code == 403


def test_purge_expired_deletes_old_challenges(learner):
    from django.core.management import call_command

    PasskeyChallenge.objects.create(
        purpose="sign_in",
        challenge=b"x",
        rp_id=RP_ID,
        expires_at=timezone.now() - timedelta(minutes=1),
    )
    call_command("purge_expired")
    assert not PasskeyChallenge.objects.exists()


def test_android_app_signs_in_with_its_apk_key_hash_origin(learner, settings):
    # Android's Credential Manager signs a native app's answer for
    # "android:apk-key-hash:<sha256 of the signing cert>" instead of a web origin. The
    # request itself still comes from the app with Origin https://<rp id>, like iOS.
    fingerprint = ":".join(f"{b:02X}" for b in range(32))
    android_origin = "android:apk-key-hash:" + b64(bytes(range(32)))
    settings.PASSKEY_ANDROID_ORIGINS = [android_origin]
    assert settings_module._apk_key_hash_origin(fingerprint) == android_origin
    assert settings_module._apk_key_hash_origin("not hex") is None

    device = Authenticator()
    add_passkey(learner, device)
    client = APIClient()
    client.credentials(HTTP_ORIGIN=f"https://{settings.PASSKEY_RP_ID}")
    start = client.post("/api/auth/passkeys/sign-in/options", {}, format="json")
    res = client.post(
        "/api/auth/passkeys/sign-in",
        {
            "challengeId": start.data["challengeId"],
            "credential": device.get(start.data["publicKey"], android_origin),
            "client": "mobile",
        },
        format="json",
    )
    assert res.status_code == 200, res.content


def test_unlisted_android_app_is_refused(learner, settings):
    # Another app (another signing key) can't relay a passkey answer.
    settings.PASSKEY_ANDROID_ORIGINS = ["android:apk-key-hash:" + b64(b"\x01" * 32)]
    device = Authenticator()
    add_passkey(learner, device)
    client = APIClient()
    client.credentials(HTTP_ORIGIN=f"https://{settings.PASSKEY_RP_ID}")
    start = client.post("/api/auth/passkeys/sign-in/options", {}, format="json")
    res = client.post(
        "/api/auth/passkeys/sign-in",
        {
            "challengeId": start.data["challengeId"],
            "credential": device.get(
                start.data["publicKey"], "android:apk-key-hash:" + b64(b"\x02" * 32)
            ),
            "client": "mobile",
        },
        format="json",
    )
    assert res.status_code == 401
