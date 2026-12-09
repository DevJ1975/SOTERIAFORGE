# ruff: noqa: F811 (fixtures imported from test_engage_immersive)
"""Forge Immersive phase 8: push notifications to the apps through Apple (APNs)."""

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
