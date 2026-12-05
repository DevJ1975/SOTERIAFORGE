"""The hosted (OpenAI-compatible, Vercel AI Gateway) tutor provider, with a fake server."""

import io
import json

import pytest
from django.core.management import call_command

from apps.accounts.models import Role
from apps.coach import provider
from apps.coach.models import Chunk, Source
from apps.coach.provider import Busy, Gateway, Ollama, Unavailable, inference_slot
from apps.learning.models import Course
from apps.tenants import rls
from conftest import make_member

PASSAGES = [{"id": 7, "text": "Basil needs six hours of sun."}]
ANSWER = {
    "answer": "Basil needs sun.",
    "citations": [7],
    "abstained": False,
    "diagram": None,
    "followUps": [],
}


class FakeResponse:
    def __init__(self, status, body):
        self.status = status
        self._body = io.BytesIO(body)

    def read(self, limit=-1):
        return self._body.read(limit)

    def readline(self, limit=-1):
        return self._body.readline(limit)


class FakeConnection:
    def __init__(self, status=200, body=b""):
        self.status, self.body = status, body
        self.sent = None

    def request(self, method, path, body=None, headers=None):
        self.sent = {"method": method, "path": path, "body": json.loads(body), "headers": headers}

    def getresponse(self):
        return FakeResponse(self.status, self.body)

    def close(self):
        pass


@pytest.fixture
def gateway(settings, monkeypatch):
    settings.COACH_PROVIDER = "gateway"
    settings.COACH_GATEWAY_URL = "https://ai-gateway.vercel.sh/v1"
    settings.COACH_GATEWAY_API_KEY = "test-key"
    settings.COACH_GATEWAY_MODEL = "alibaba/qwen-3-14b"
    settings.COACH_GATEWAY_EMBED_MODEL = "alibaba/qwen3-embedding-0.6b"
    settings.COACH_GATEWAY_ZDR = False

    def serve(status=200, body=b""):
        conn = FakeConnection(
            status, body if isinstance(body, bytes) else json.dumps(body).encode()
        )
        monkeypatch.setattr(Gateway, "connect", lambda self: conn)
        return conn

    return serve


def test_current_follows_the_setting(settings, gateway):
    assert type(provider.current()) is Gateway
    settings.COACH_PROVIDER = "ollama"
    assert type(provider.current()) is Ollama


def test_gateway_requires_https_and_a_key(settings, gateway):
    settings.COACH_GATEWAY_URL = "http://ai-gateway.vercel.sh/v1"
    with pytest.raises(Unavailable):
        Gateway()
    settings.COACH_GATEWAY_URL = "https://ai-gateway.vercel.sh/v1"
    settings.COACH_GATEWAY_API_KEY = ""
    with pytest.raises(Unavailable):
        Gateway().verify_models()


def test_answer_uses_the_same_prompt_and_schema_as_the_local_model(settings, gateway):
    conn = gateway(
        body={"choices": [{"message": {"content": json.dumps(ANSWER)}, "finish_reason": "stop"}]}
    )
    assert Gateway().answer("How much sun?", PASSAGES) == ANSWER
    sent = conn.sent
    assert sent["path"] == "/v1/chat/completions"
    assert sent["headers"]["Authorization"] == "Bearer test-key"
    body = sent["body"]
    local = Ollama().request("How much sun?", PASSAGES, agent="general", stream=False)
    assert body["model"] == "alibaba/qwen-3-14b"
    assert body["messages"] == local["messages"]
    assert body["response_format"]["json_schema"]["schema"] == local["format"]
    assert body["reasoning"] == {"enabled": False}
    assert body["temperature"] == 0
    assert "providerOptions" not in body
    settings.COACH_GATEWAY_ZDR = True
    gateway(body={"choices": [{"message": {"content": json.dumps(ANSWER)}}]})
    conn = gateway(body={"choices": [{"message": {"content": json.dumps(ANSWER)}}]})
    Gateway().answer("How much sun?", PASSAGES)
    assert conn.sent["body"]["providerOptions"] == {"gateway": {"zeroDataRetention": True}}


@pytest.mark.parametrize(
    "status, body",
    [
        (401, {"error": {"message": "bad key"}}),
        (200, {"choices": [{"message": {"content": "{"}, "finish_reason": "stop"}]}),
        (200, {"choices": [{"message": {"content": "{}"}, "finish_reason": "length"}]}),
        (200, {"choices": []}),
        (200, {"error": "upstream"}),
    ],
)
def test_answer_failures_are_503(gateway, status, body):
    gateway(status, body)
    with pytest.raises(Unavailable):
        Gateway().answer("q", PASSAGES)


def sse(*events):
    lines = [b": keep-alive\n\n"]
    for event in events:
        lines.append(b"data: " + json.dumps(event).encode() + b"\n\n")
    return b"".join(lines) + b"data: [DONE]\n\n"


def test_stream_yields_answer_text_then_the_result(gateway):
    text = json.dumps(ANSWER)
    pieces = [text[:20], text[20:40], text[40:]]
    conn = gateway(
        body=sse(
            *[{"choices": [{"delta": {"content": p}, "finish_reason": None}]} for p in pieces],
            {"choices": [{"delta": {}, "finish_reason": "stop"}]},
        )
    )
    events = list(Gateway().answer_stream("q", PASSAGES))
    assert conn.sent["body"]["stream"] is True
    deltas = "".join(value for kind, value in events if kind == "delta")
    assert deltas == "Basil needs sun."
    assert events[-1] == ("result", ANSWER)


def test_stream_cut_off_or_truncated_is_503(gateway):
    gateway(body=b"data: " + json.dumps({"choices": [{"delta": {"content": "{"}}]}).encode())
    with pytest.raises(Unavailable):
        list(Gateway().answer_stream("q", PASSAGES))
    gateway(body=sse({"choices": [{"delta": {"content": "{}"}, "finish_reason": "length"}]}))
    with pytest.raises(Unavailable):
        list(Gateway().answer_stream("q", PASSAGES))


def test_embeddings_keep_input_order_and_add_the_query_instruction(gateway):
    first, second = [1.0] + [0.0] * 1023, [0.0, 1.0] + [0.0] * 1022
    conn = gateway(
        body={"data": [{"index": 1, "embedding": second}, {"index": 0, "embedding": first}]}
    )
    assert Gateway().embed(["a", "b"]) == [first, second]
    assert conn.sent["path"] == "/v1/embeddings"
    assert conn.sent["body"]["model"] == "alibaba/qwen3-embedding-0.6b"
    conn = gateway(body={"data": [{"index": 0, "embedding": first}]})
    Gateway().embed(["How much sun?"], query=True)
    assert conn.sent["body"]["input"][0].startswith("Instruct: ")


@pytest.mark.parametrize(
    "data", [[], [{"index": 0, "embedding": [1.0] * 10}], [{"index": 0, "embedding": [0.0] * 1024}]]
)
def test_bad_embeddings_are_503(gateway, data):
    gateway(body={"data": data})
    with pytest.raises(Unavailable):
        Gateway().embed(["a"])


@pytest.mark.django_db
def test_hosted_provider_admits_several_answers_at_once(settings):
    import psycopg
    from django.db import connection

    settings.COACH_ENABLED = True
    config = connection.settings_dict
    with psycopg.connect(
        dbname=config["NAME"],
        user=config["USER"],
        password=config["PASSWORD"],
        host=config["HOST"],
        port=config["PORT"],
    ) as other:
        other.execute("SELECT pg_advisory_lock(%s)", [provider.LOCK_ID])
        try:
            settings.COACH_SLOTS = 1
            with pytest.raises(Busy), inference_slot():
                pytest.fail("the only slot is taken")
            settings.COACH_SLOTS = 2
            with inference_slot():
                pass  # the second slot is free
        finally:
            other.execute("SELECT pg_advisory_unlock(%s)", [provider.LOCK_ID])


@pytest.mark.django_db
def test_reembed_moves_old_sources_to_the_current_model(lakewood, settings, monkeypatch):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    with rls.bypass():
        course = Course.objects.create(tenant=lakewood, title="Gardening", status="published")
        old = Source.objects.create(
            tenant=lakewood,
            course=course,
            title="Basil",
            content_hash="h",
            embedding_digest="old-model",
            approved_by=teacher,
        )
        for i, text in enumerate(["one", "two"]):
            Chunk.objects.create(
                tenant=lakewood, source=old, ordinal=i, text=text, embedding=[1.0] * 1024
            )
    settings.COACH_EMBED_DIGEST = "new-model"
    seen = []

    def embed(self, texts, **kwargs):
        seen.extend(texts)
        return [[0.0, 2.0] + [0.0] * 1022 for _ in texts]

    monkeypatch.setattr(Ollama, "verify_models", lambda self: None)
    monkeypatch.setattr(Ollama, "embed", embed)
    out = io.StringIO()
    call_command("reembed_coach_sources", "--dry-run", stdout=out)
    assert "1 sources to re-embed" in out.getvalue() and not seen
    call_command("reembed_coach_sources", stdout=io.StringIO())
    assert seen == ["one", "two"]
    with rls.bypass():
        old.refresh_from_db()
        assert old.embedding_digest == "new-model"
        assert all(list(c.embedding[:2]) == [0.0, 2.0] for c in old.chunks.all())
    seen.clear()
    call_command("reembed_coach_sources", stdout=io.StringIO())
    assert not seen  # already current
