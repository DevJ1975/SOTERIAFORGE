"""Logging, Sentry scrubbing, retention, rate limits and production switches."""

import importlib
import json
import logging
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.test import override_settings
from django.urls import clear_url_caches
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import mfa, tokens
from apps.accounts.models import EmailSignInCode, MfaFactor, RefreshToken
from apps.audit.context import RequestContext, _current
from conftest import make_member
from forge.logging import JsonFormatter
from forge.sentry import FILTERED, before_send


def test_json_log_lines_carry_the_request_id():
    token = _current.set(RequestContext(request_id="req-12345678"))
    try:
        record = logging.makeLogRecord(
            {"name": "x", "levelname": "INFO", "msg": "hello %s", "args": ("world",)}
        )
        record.tenant = "acme"
        line = json.loads(JsonFormatter().format(record))
    finally:
        _current.reset(token)
    assert line["msg"] == "hello world" and line["request_id"] == "req-12345678"
    assert line["tenant"] == "acme"


def test_sentry_events_lose_bodies_secrets_and_tokens():
    event = {
        "request": {
            "data": {"password": "hunter2"},
            "cookies": {"forge_refresh": "abc"},
            "headers": {"Authorization": "Bearer xyz", "User-Agent": "ua"},
            "query_string": "token=abc&page=2",
        },
        "breadcrumbs": {"values": [{"data": {"code": "123456", "url": "/x"}}]},
    }
    out = before_send(event, None)
    assert out["request"]["data"] == FILTERED and "cookies" not in out["request"]
    assert out["request"]["headers"] == {"Authorization": FILTERED, "User-Agent": "ua"}
    assert out["request"]["query_string"] == f"token={FILTERED}&page=2"
    assert out["breadcrumbs"]["values"][0]["data"] == {"code": FILTERED, "url": "/x"}


def test_purge_expired_removes_old_tokens_and_keeps_live_ones(acme, capsys):
    learner = make_member(acme, "ada")
    tokens.issue_refresh(learner)
    old = tokens.issue_refresh(learner)
    RefreshToken.objects.filter(token_hash=tokens._hash(old)).update(
        expires_at=timezone.now() - timedelta(days=60)
    )
    mfa.begin_setup(learner)
    MfaFactor.objects.filter(member=learner).update(created_at=timezone.now() - timedelta(days=60))
    EmailSignInCode.objects.create(
        email="ada@example.com", code_hash="x", expires_at=timezone.now() - timedelta(days=60)
    )
    EmailSignInCode.objects.create(
        email="ada@example.com", code_hash="y", expires_at=timezone.now() + timedelta(minutes=5)
    )
    call_command("purge_expired")
    assert list(EmailSignInCode.objects.values_list("code_hash", flat=True)) == ["y"]
    assert RefreshToken.objects.filter(member=learner).count() == 1
    assert not MfaFactor.objects.filter(member=learner).exists()
    out = capsys.readouterr().out
    assert "Deleted 1 refresh tokens" in out and "coach exchanges" in out


@pytest.mark.django_db
def test_password_sign_in_is_rate_limited_per_address(monkeypatch):
    from apps.accounts.throttles import PasswordLoginThrottle

    monkeypatch.setattr(PasswordLoginThrottle, "rate", "2/min", raising=False)
    client = APIClient()
    codes = [
        client.post(
            "/api/auth/login", {"email": f"x{i}@example.com", "password": "nope"}
        ).status_code
        for i in range(3)
    ]
    assert codes == [401, 401, 429]


def test_django_admin_is_off_unless_enabled():
    import forge.urls

    with override_settings(DJANGO_ADMIN_ENABLED=False):
        importlib.reload(forge.urls)
        clear_url_caches()
        assert not any(str(p.pattern) == "admin/" for p in forge.urls.urlpatterns)
    importlib.reload(forge.urls)
    clear_url_caches()
    assert any(str(p.pattern) == "admin/" for p in forge.urls.urlpatterns)
