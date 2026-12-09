"""Otis on the public website (POST /api/public/otis)."""

import json

import pytest
from rest_framework.test import APIClient

from apps.coach.provider import Gateway
from apps.coach.site_guide import PRODUCT_FACTS, PublicOtisThrottle
from tests.test_coach_gateway import FakeConnection

pytestmark = pytest.mark.django_db
URL = "/api/public/otis"


@pytest.fixture
def otis(settings, monkeypatch):
    settings.OTIS_PUBLIC_ENABLED = True
    settings.COACH_PROVIDER = "gateway"
    settings.COACH_GATEWAY_URL = "https://ai-gateway.vercel.sh/v1"
    settings.COACH_GATEWAY_API_KEY = "test-key"
    settings.COACH_GATEWAY_MODEL = "alibaba/qwen-3-14b"
    settings.COACH_GATEWAY_ZDR = False

    def serve(status=200, body=None):
        conn = FakeConnection(status, json.dumps(body or {}).encode())
        monkeypatch.setattr(Gateway, "connect", lambda self: conn)
        return conn

    return serve


def ask(*messages):
    turns = [
        {"role": "user" if i % 2 == 0 else "assistant", "content": text}
        for i, text in enumerate(messages)
    ]
    return APIClient().post(URL, {"messages": turns}, format="json")


def test_answers_with_the_product_summary_only(otis):
    conn = otis(body={"choices": [{"message": {"content": "  Yes, it works offline.  "}}]})
    res = ask("Does the app work offline?")
    assert res.status_code == 200
    assert res.json() == {"reply": "Yes, it works offline."}
    sent = conn.sent["body"]
    assert sent["messages"][0] == {"role": "system", "content": PRODUCT_FACTS}
    assert sent["messages"][1:] == [{"role": "user", "content": "Does the app work offline?"}]
    assert sent["model"] == "alibaba/qwen-3-14b"
    assert conn.sent["headers"]["Authorization"] == "Bearer test-key"


def test_off_until_enabled(settings, otis):
    settings.OTIS_PUBLIC_ENABLED = False
    assert ask("hi").status_code == 503
    settings.OTIS_PUBLIC_ENABLED = True
    settings.COACH_PROVIDER = "ollama"
    assert ask("hi").status_code == 503


def test_rejects_long_or_malformed_chats(otis):
    otis(body={"choices": [{"message": {"content": "ok"}}]})
    assert ask("x" * 601).status_code == 400
    assert ask(*["q"] * 9).status_code == 400
    assert ask("q", "a").status_code == 400  # last turn must be the visitor's
    assert APIClient().post(URL, {"messages": []}, format="json").status_code == 400


def test_provider_failure_is_a_503(otis):
    otis(status=500, body={"error": "boom"})
    assert ask("hi").status_code == 503
    otis(body={"choices": []})
    assert ask("hi").status_code == 503


def test_rate_limited(otis, monkeypatch):
    monkeypatch.setattr(PublicOtisThrottle, "THROTTLE_RATES", {"public_otis": "2/hour"})
    otis(body={"choices": [{"message": {"content": "ok"}}]})
    assert [ask(str(n)).status_code for n in range(3)] == [200, 200, 429]
