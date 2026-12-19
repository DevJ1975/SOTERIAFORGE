# ruff: noqa: F811 (fixtures imported from test_engage_immersive)
"""Forge Immersive phase 8: push notifications to the apps through Apple (APNs)."""

import json
from datetime import timedelta

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import Member
from apps.learning.models import Enrollment
from apps.notify import apns, push
from apps.notify.models import PushDevice, PushMessage
from tests.content import build_course
from tests.test_engage_immersive import (  # noqa: F401  (fixtures)
    as_,
    media_stub,
    start,
    world,
)

pytestmark = pytest.mark.django_db
DEVICES = "/api/notify/devices"
BUNDLE = "com.soteriaforge.learner"


def token(n: int) -> str:
    return f"{n:064x}"


def register(uid: str, n: int, **extra):
    body = {"token": token(n), "bundleId": BUNDLE, "environment": "sandbox", **extra}
    return as_(uid).post(DEVICES, body, format="json")


@pytest.fixture
def apple(settings, monkeypatch):
    """APNs switched on, with a fake Apple that answers from `replies` by token."""
    key = ec.generate_private_key(ec.SECP256R1())
    settings.APNS_KEY_ID = "KEY1234567"
    settings.APNS_TEAM_ID = "TEAM123456"
    settings.APNS_KEY = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    monkeypatch.setattr(apns, "_token", None)
    replies: dict[str, apns.Result] = {}
    calls: list[dict] = []

    def send(client, *, token, environment, topic, body):
        calls.append({"token": token, "environment": environment, "topic": topic, "body": body})
        return replies.get(token, apns.Result(ok=True))

    monkeypatch.setattr(apns, "send", send)
    return {"replies": replies, "calls": calls, "key": key}


def test_the_app_registers_its_token_and_drops_it_on_sign_out(world):
    assert register("ann", 1).status_code == 204
    device = PushDevice.objects.get(token=token(1))
    assert device.member.email == "ann@example.com" and device.environment == "sandbox"
    # A shared iPad: the next person to sign in takes the token over.
    assert register("bo", 1).status_code == 204
    device.refresh_from_db()
    assert device.member.email == "bo@example.com" and PushDevice.objects.count() == 1
    assert as_("bo").delete(DEVICES, {"token": token(1)}, format="json").status_code == 204
    device.refresh_from_db()
    assert device.disabled_at is not None


def test_tokens_must_look_like_tokens(world):
    assert register("ann", 1, token="not a token").status_code == 400


def test_starting_a_class_tells_the_class_but_not_the_host(world):
    register("ann", 1)
    register("teacher", 2)
    state = start(world)
    messages = list(PushMessage.objects.all())
    # Bo has no app: nothing is queued for Bo.
    assert [m.member.email for m in messages] == ["ann@example.com"]
    message = messages[0]
    assert message.kind == "class_started" and message.title == "Your class is starting"
    assert f"code={state['joinCode']}" in message.link
    assert message.link.startswith("forgeimmersive://join?")


def test_assigned_training_is_announced_once(world, lakewood):
    register("ann", 1)
    ann = Member.objects.get(email="ann@example.com")
    course = build_course(lakewood, Member.objects.get(email="teacher@example.com")).course
    enrollment = Enrollment.objects.create(tenant=lakewood, course=course, member=ann)
    push.training_assigned(enrollment)
    push.training_assigned(enrollment)
    message = PushMessage.objects.get()
    assert message.title == "New training" and course.title in message.body
    assert message.link == f"forgeimmersive://training?course={course.pk}"


def test_messages_go_to_apple_with_a_signed_provider_token(world, apple):
    register("ann", 1)
    start(world)
    call_command("send_push")
    message = PushMessage.objects.get()
    assert message.sent_at is not None and message.attempts == 1
    [call] = apple["calls"]
    assert call["topic"] == BUNDLE and call["environment"] == "sandbox"
    assert call["body"]["aps"]["alert"]["title"] == "Your class is starting"
    assert call["body"]["link"].startswith("forgeimmersive://join")
    signed = apns.provider_token()
    assert jwt.get_unverified_header(signed)["kid"] == "KEY1234567"
    claims = jwt.decode(signed, apple["key"].public_key(), algorithms=["ES256"])
    assert claims["iss"] == "TEAM123456"
    # Sent once: another run has nothing to do.
    call_command("send_push")
    assert len(apple["calls"]) == 1


def test_a_dead_token_is_dropped_and_trouble_is_retried(world, apple):
    register("ann", 1)
    register("bo", 2)
    apple["replies"][token(1)] = apns.Result(ok=False, gone=True, reason="Unregistered")
    apple["replies"][token(2)] = apns.Result(ok=False, retry=True, reason="ServiceUnavailable")
    start(world)
    counts = push.send_due()
    assert counts == {"sent": 0, "failed": 1, "skipped": 1}
    assert PushDevice.objects.get(token=token(1)).disabled_at is not None
    bo = PushMessage.objects.get(member__email="bo@example.com")
    assert bo.sent_at is None and bo.next_attempt_at > timezone.now() + timedelta(seconds=90)
    # Apple recovers: once due again, it goes.
    del apple["replies"][token(2)]
    PushMessage.objects.filter(pk=bo.pk).update(next_attempt_at=timezone.now())
    assert push.send_due()["sent"] == 1


def test_without_an_apns_key_messages_are_skipped(world, settings):
    settings.APNS_KEY_ID = ""
    register("ann", 1)
    start(world)
    assert push.send_due()["skipped"] == 1
    assert PushMessage.objects.get().skipped


def test_devices_stay_in_their_tenant(world, acme):
    register("ann", 1)
    outsider = Member.objects.create(tenant=acme, email="x@example.com")
    assert push.queue(acme, [outsider], kind="class_started", key="k", title="t", body="b") == 0


# --- Android (Firebase Cloud Messaging) ---------------------------------------------

ANDROID_TOKEN = "dGVzdA:APA91b" + "Hx-_Ab" * 25  # the shape FCM hands out: mixed case


def register_android(uid: str, token: str = ANDROID_TOKEN):
    body = {"token": token, "bundleId": BUNDLE, "platform": "android"}
    return as_(uid).post(DEVICES, body, format="json")


@pytest.fixture
def google(settings, monkeypatch):
    """FCM switched on with a made-up service account, and a fake Google by token."""
    from cryptography.hazmat.primitives.asymmetric import rsa

    from apps.notify import fcm

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    settings.FCM_SERVICE_ACCOUNT = json.dumps(
        {"project_id": "forge-test", "client_email": "push@forge-test.iam", "private_key": pem}
    )
    monkeypatch.setattr(fcm, "_access", None)
    replies: dict[str, apns.Result] = {}
    calls: list[dict] = []

    def send(client, *, token, body):
        calls.append({"token": token, "body": body})
        return replies.get(token, apns.Result(ok=True))

    monkeypatch.setattr(fcm, "send", send)
    return {"replies": replies, "calls": calls, "key": key}


def test_an_android_token_is_kept_exactly_as_sent(world):
    assert register_android("ann").status_code == 204
    device = PushDevice.objects.get()
    assert device.token == ANDROID_TOKEN and device.platform == "android"
    # Sign-out finds it again with the same case.
    assert as_("ann").delete(DEVICES, {"token": ANDROID_TOKEN}, format="json").status_code == 204
    device.refresh_from_db()
    assert device.disabled_at is not None


def test_each_platform_checks_its_own_token_shape(world):
    assert register_android("ann", token=token(1)).status_code == 400  # hex is Apple's
    assert register("ann", 1, token=ANDROID_TOKEN).status_code == 400  # and the reverse


def test_android_devices_get_the_message_through_google(world, google, apple):
    register("ann", 1)
    register_android("ann")
    start(world)
    call_command("send_push")
    assert PushMessage.objects.get().sent_at is not None
    [call] = google["calls"]
    message = call["body"]["message"]
    assert call["token"] == ANDROID_TOKEN and message["token"] == ANDROID_TOKEN
    assert message["notification"]["title"] == "Your class is starting"
    assert message["data"]["link"].startswith("forgeimmersive://join")
    assert message["android"]["notification"]["channel_id"] == "forge"
    assert len(apple["calls"]) == 1  # and the iPhone got it too


def test_with_only_google_on_apple_devices_are_left_out(world, google, settings):
    settings.APNS_KEY_ID = ""
    register("bo", 2)
    register_android("ann")
    start(world)
    counts = push.send_due()
    assert counts == {"sent": 1, "skipped": 1, "failed": 0}
    assert PushMessage.objects.get(member__email="bo@example.com").last_error == "No devices"


def test_a_removed_android_app_is_dropped(world, google):
    register_android("ann")
    google["replies"][ANDROID_TOKEN] = apns.Result(ok=False, gone=True, reason="UNREGISTERED")
    start(world)
    assert push.send_due() == {"sent": 0, "skipped": 1, "failed": 0}
    assert PushDevice.objects.get().disabled_at is not None


def test_fcm_signs_in_to_google_once_and_reads_its_errors(settings, monkeypatch):
    """The real sender against a fake Google: token exchange, reuse, error mapping."""
    import httpx
    from cryptography.hazmat.primitives.asymmetric import rsa

    from apps.notify import fcm

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    settings.FCM_SERVICE_ACCOUNT = json.dumps(
        {"project_id": "forge-test", "client_email": "push@forge-test.iam", "private_key": pem}
    )
    monkeypatch.setattr(fcm, "_access", None)
    seen: list[httpx.Request] = []

    def google(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.host == "oauth2.googleapis.com":
            form = dict(x.split("=", 1) for x in request.content.decode().split("&"))
            claims = jwt.decode(
                form["assertion"], key.public_key(), algorithms=["RS256"], audience=fcm.TOKEN_URL
            )
            assert claims["scope"] == fcm.SCOPE and claims["iss"] == "push@forge-test.iam"
            return httpx.Response(200, json={"access_token": "ya29.test", "expires_in": 3600})
        assert request.headers["authorization"] == "Bearer ya29.test"
        assert request.url.path == "/v1/projects/forge-test/messages:send"
        target = json.loads(request.content)["message"]["token"]
        if target == "gone":
            return httpx.Response(
                404,
                json={"error": {"status": "NOT_FOUND", "details": [{"errorCode": "UNREGISTERED"}]}},
            )
        if target == "busy":
            return httpx.Response(503, json={"error": {"status": "UNAVAILABLE"}})
        return httpx.Response(200, json={"name": "projects/forge-test/messages/1"})

    with httpx.Client(transport=httpx.MockTransport(google)) as http:
        assert fcm.send(http, token="ok", body=fcm.payload("ok", "t", "b", "")).ok
        gone = fcm.send(http, token="gone", body=fcm.payload("gone", "t", "b", ""))
        assert gone.gone and gone.reason == "UNREGISTERED"
        busy = fcm.send(http, token="busy", body=fcm.payload("busy", "t", "b", ""))
        assert busy.retry and not busy.gone
    # One sign-in to Google for three sends.
    assert sum(r.url.host == "oauth2.googleapis.com" for r in seen) == 1
    assert "data" not in fcm.payload("x", "t", "b", "")["message"]
