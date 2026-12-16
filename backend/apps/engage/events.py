"""Live session events over Server-Sent Events, carried by Postgres LISTEN/NOTIFY.

When a session's shared state changes, `publish` sends one NOTIFY on `CHANNEL` after
the transaction commits. Each API process keeps a single listening connection (`Hub`)
and fans every notification out to the devices streaming that session, so 30 iPads cost
one Postgres connection per process, not 30.

A device opens the stream in two steps, so the long-lived request never runs Django's
middleware or holds a database connection:

1. `POST /api/engage/sessions/<id>/events-ticket` (normal auth, tenant and access
   checks) returns a ticket signed for that member and session, valid for a minute.
2. `GET /api/engage/events?ticket=...` is served by `events_app`, an ASGI app beside
   Django (see forge/asgi.py). It checks the signature and streams.

Events carry only the session id, its `version` and the Forge Immersive pointer, never
anything private: a device that needs more fetches the state through the API, which
applies the usual checks. Streams end after `STREAM_SECONDS` with a `reconnect` event,
and devices still poll as a fallback, so a lost event only delays an update.
"""

import asyncio
import contextlib
import json
import logging
from collections import defaultdict
from urllib.parse import parse_qs

from django.conf import settings
from django.core import signing
from django.db import connection, transaction

logger = logging.getLogger(__name__)

CHANNEL = "forge_engage"
TICKET_SALT = "engage.events"
TICKET_SECONDS = 60
KEEPALIVE_SECONDS = 15
STREAM_SECONDS = 10 * 60
QUEUE_SIZE = 16
EVENTS_PATH = "/api/engage/events"


# --- Publishing (sync, inside Django) ------------------------------------------------
def publish(session_id, version: int, pointer: dict | None) -> None:
    """Announce a change once the current transaction commits. Best effort."""
    payload = json.dumps({"sessionId": str(session_id), "version": version, "pointer": pointer})

    def send() -> None:
        try:
            with connection.cursor() as cur:
                cur.execute("SELECT pg_notify(%s, %s)", [CHANNEL, payload])
        except Exception:  # noqa: BLE001 - devices still poll; never fail the request
            logger.info("Engage event not published for session %s", session_id)

    transaction.on_commit(send)


# --- Tickets ------------------------------------------------------------------------
def issue_ticket(session, member) -> str:
    return signing.dumps(
        {"s": str(session.pk), "t": str(session.tenant_id), "m": str(member.pk)},
        salt=TICKET_SALT,
    )


def read_ticket(ticket: str) -> dict | None:
    try:
        return signing.loads(ticket, salt=TICKET_SALT, max_age=TICKET_SECONDS)
    except signing.BadSignature:  # includes SignatureExpired
        return None


# --- The per-process listener -------------------------------------------------------
def _conninfo() -> dict:
    db = settings.DATABASES["default"]
    params = {
        "dbname": db.get("NAME"),
        "user": db.get("USER"),
        "password": db.get("PASSWORD"),
        "host": db.get("HOST") or None,
        "port": db.get("PORT") or None,
    }
    for key in ("sslmode", "sslrootcert"):
        if key in (db.get("OPTIONS") or {}):
            params[key] = db["OPTIONS"][key]
    return {k: v for k, v in params.items() if v not in (None, "")}


class Hub:
    """One LISTEN connection per process; subscribers get the payloads of their session."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue]] = defaultdict(set)
        self._task: asyncio.Task | None = None
        self._ready = asyncio.Event()

    def subscribe(self, session_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=QUEUE_SIZE)
        self._subscribers[session_id].add(queue)
        if self._task is None or self._task.done():
            self._ready = asyncio.Event()
            self._task = asyncio.get_running_loop().create_task(self._listen())
        return queue

    def unsubscribe(self, session_id: str, queue: asyncio.Queue) -> None:
        queues = self._subscribers.get(session_id)
        if queues is not None:
            queues.discard(queue)
            if not queues:
                del self._subscribers[session_id]

    async def wait_ready(self, timeout: float = 5) -> bool:
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(self._ready.wait(), timeout)
        return self._ready.is_set()

    def dispatch(self, payload: str) -> None:
        try:
            event = json.loads(payload)
            session_id = event["sessionId"]
        except (ValueError, KeyError, TypeError):
            return
        for queue in list(self._subscribers.get(session_id, ())):
            if queue.full():
                # A slow device only needs the newest state: drop the oldest.
                with contextlib.suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            queue.put_nowait(payload)

    async def _listen(self) -> None:
        import psycopg

        delay = 1.0
        while self._subscribers:
            try:
                async with await psycopg.AsyncConnection.connect(
                    **_conninfo(), autocommit=True
                ) as conn:
                    await conn.execute(f"LISTEN {CHANNEL}")
                    self._ready.set()
                    delay = 1.0
                    # Wake every 30 s to stop listening once nobody is streaming.
                    while self._subscribers:
                        async for note in conn.notifies(timeout=30):
                            self.dispatch(note.payload)
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - reconnect; devices poll meanwhile
                logger.warning("Engage event listener lost its connection; retrying")
                self._ready.clear()
                await asyncio.sleep(delay)
                delay = min(delay * 2, 30)
        self._ready.clear()


hub = Hub()


# --- The SSE endpoint (ASGI) --------------------------------------------------------
def _frame(event: str, data: dict | str) -> bytes:
    body = data if isinstance(data, str) else json.dumps(data)
    return f"event: {event}\ndata: {body}\n\n".encode()


async def _plain(send, status: int, message: str) -> None:
    body = json.dumps({"detail": message}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"cache-control", b"no-store"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


async def events_app(scope, receive, send, *, the_hub: Hub | None = None) -> None:
    the_hub = the_hub or hub
    if scope.get("method") != "GET":
        return await _plain(send, 405, "Use GET.")
    query = parse_qs(scope.get("query_string", b"").decode())
    claims = read_ticket((query.get("ticket") or [""])[0])
    if claims is None:
        return await _plain(send, 401, "This events ticket is missing or has expired.")
    session_id = claims["s"]
    queue = the_hub.subscribe(session_id)
    try:
        await the_hub.wait_ready()
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    (b"content-type", b"text/event-stream"),
                    (b"cache-control", b"no-store"),
                    (b"x-accel-buffering", b"no"),
                ],
            }
        )
        await send(
            {
                "type": "http.response.body",
                "body": b"retry: 2000\n\n" + _frame("ready", {"sessionId": session_id}),
                "more_body": True,
            }
        )
        disconnected = asyncio.ensure_future(_wait_disconnect(receive))
        loop = asyncio.get_running_loop()
        deadline = loop.time() + STREAM_SECONDS
        try:
            while not disconnected.done():
                left = deadline - loop.time()
                if left <= 0:
                    await send(
                        {
                            "type": "http.response.body",
                            "body": _frame("reconnect", {}),
                            "more_body": True,
                        }
                    )
                    break
                getter = asyncio.ensure_future(queue.get())
                done, _ = await asyncio.wait(
                    {getter, disconnected},
                    timeout=min(KEEPALIVE_SECONDS, left),
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if getter in done:
                    chunk = _frame("state", getter.result())
                else:
                    getter.cancel()
                    if disconnected in done:
                        break
                    chunk = b": keepalive\n\n"
                await send({"type": "http.response.body", "body": chunk, "more_body": True})
        finally:
            disconnected.cancel()
        with contextlib.suppress(Exception):
            await send({"type": "http.response.body", "body": b""})
    finally:
        the_hub.unsubscribe(session_id, queue)


async def _wait_disconnect(receive) -> None:
    while True:
        message = await receive()
        if message["type"] == "http.disconnect":
            return
