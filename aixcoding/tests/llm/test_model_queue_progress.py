# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behavior anchors for the queue-progress channel (model-queue-progress).

The stream cases drive the production client over ``httpx.MockTransport`` so the
SDK's own SSE decoding runs for real.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any, ClassVar
from unittest.mock import MagicMock

import pytest

QUEUE_STATUS = 'event:queue_status\ndata:{"position":%d,"queueSize":%d}'
CHUNK = (
    'data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":1,"model":"m",'
    '"choices":[{"index":0,"delta":{"content":"%s"},"finish_reason":null}]}'
)


def _sse(*frames: str) -> bytes:
    return "".join(f"{frame}\n\n" for frame in frames).encode()


async def _client(body: bytes, *, observer: Any = None) -> Any:
    import httpx

    from chrys.service.llm.chat_completions.client import ChatCompletionsClient
    from chrys.service.llm.clients import _build_openai_sdk_client

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=body)

    sdk = _build_openai_sdk_client(
        api_key="test-key",
        base_url="http://llm.test/v1",
        timeout=5.0,
        max_retries=0,
        default_headers=None,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    return ChatCompletionsClient(model="m", sdk_client=sdk, observer=observer)


def _queue_chunk(position: int, queue_size: int) -> Any:
    return SimpleNamespace(
        choices=None,
        id=None,
        usage=None,
        model_extra={"position": position, "queueSize": queue_size},
    )


def _data_chunk(text: str) -> Any:
    return SimpleNamespace(choices=[], id=None, usage=None, model_extra={"content": text})


def test_queue_note_branches() -> None:
    """Release, next-up and every queued position get their own copy."""
    from chrys.kernel.aixcoding.queue_progress import queue_note

    assert queue_note(-1) == ""
    assert queue_note(0) == "已排到队首，当前为队列第一位"
    for position in (1, 2, 4, 9):
        assert queue_note(position) == f"当前模型请求量大，请求排队约 {position} 人"


def test_queue_note_does_not_show_the_queue_size() -> None:
    """The total is accepted but not rendered: the copy speaks about the position only."""
    from chrys.kernel.aixcoding.queue_progress import queue_note

    assert queue_note(2, 5) == queue_note(2)
    assert "共" not in queue_note(2, 5)


def test_queue_status_event_passes_the_headless_boundary() -> None:
    """CLI and ACP read headless events through the type tuple; this event must pass."""
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus
    from chrys.orchestration.session_host import allows_headless_event

    event = GatewayQueueStatus(session_id="s1", position=2, queue_size=5)

    assert allows_headless_event(event) is True
    assert not hasattr(event, "origin")


async def test_guard_reports_every_absorbed_position() -> None:
    """Each position frame reaches the callback, in order, and never the chunk stream."""
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 5)
        yield _queue_chunk(1, 4)
        yield _data_chunk("hi")

    seen: list[tuple[int, int]] = []

    async def on_status(status: Any) -> None:
        seen.append((status.position, status.queue_size))

    forwarded = [chunk async for chunk in guard_queue_frames(chunks(), on_status=on_status)]

    # The first data chunk reports the release once, so no frontend keeps the note.
    assert seen == [(2, 5), (1, 4), (-1, 0)]
    assert len(forwarded) == 1


async def test_guard_reports_the_release_only_after_a_queue_wait() -> None:
    """A stream that never queued reports no release, so a frontend has nothing to clear."""
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    async def chunks() -> AsyncIterator[Any]:
        yield _data_chunk("hi")

    seen: list[int] = []

    async def on_status(status: Any) -> None:
        seen.append(status.position)

    forwarded = [chunk async for chunk in guard_queue_frames(chunks(), on_status=on_status)]

    assert seen == []
    assert len(forwarded) == 1


async def test_status_callback_failure_never_breaks_the_stream() -> None:
    """A broken frontend is logged, not allowed to fail the queued answer."""
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(1, 2)
        yield _data_chunk("hi")

    async def on_status(status: Any) -> None:
        raise RuntimeError("frontend exploded")

    forwarded = [chunk async for chunk in guard_queue_frames(chunks(), on_status=on_status)]

    assert len(forwarded) == 1


async def test_stream_with_callback_still_returns_the_answer() -> None:
    """End to end: the observer's callback reaches the guard and the reply survives."""
    from chrys.kernel import Message
    from chrys.service.llm.observer import WireCallObserver

    seen: list[int] = []

    async def on_status(status: Any) -> None:
        seen.append(status.position)

    client = await _client(
        _sse(QUEUE_STATUS % (2, 5), CHUNK % "hi", "data: [DONE]"),
        observer=WireCallObserver(on_queue_status=on_status),
    )
    try:
        stream = client._open_stream(messages=[Message("user", ["hi"])], options={})
        updates = [update async for update in stream]
    finally:
        await client.aclose()

    assert seen == [2, -1]
    assert "".join(update.text or "" for update in updates) == "hi"


async def test_tracker_names_every_forwarded_status() -> None:
    """The tracker fills the request id on both the queued positions and the release."""
    from chrys.service.aixcoding.llm_queue import RELEASED_POSITION, QueueRequestTracker, QueueStatus

    seen: list[str | None] = []

    async def on_status(status: Any) -> None:
        seen.append(status.request_id)

    tracker = QueueRequestTracker(request_id="rid-1", model="m", endpoint=None, token="k")
    observe = tracker.observing(on_status)
    await observe(QueueStatus(position=2, queue_size=5))
    await observe(QueueStatus(position=RELEASED_POSITION, queue_size=0))

    assert seen == ["rid-1", "rid-1"]


async def test_untracked_statuses_stay_unnamed() -> None:
    """Without a tracker the observer sees the statuses exactly as the guard built them."""
    from chrys.service.aixcoding.llm_queue import QueueStatus, wire_queue_callback
    from chrys.service.llm.observer import WireCallObserver

    seen: list[str | None] = []

    async def on_status(status: Any) -> None:
        seen.append(status.request_id)

    callback = wire_queue_callback(WireCallObserver(on_queue_status=on_status), None)
    assert callback is not None
    await callback(QueueStatus(position=2, queue_size=5))

    assert seen == [None]


async def test_publisher_carries_the_request_id() -> None:
    """The bus event carries the request id the tracker filled."""
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus, make_queue_status_publisher
    from chrys.service.aixcoding.llm_queue import QueueStatus

    class _Bus:
        def __init__(self) -> None:
            self.events: list[Any] = []

        async def publish(self, event: Any) -> None:
            self.events.append(event)

    bus = _Bus()
    await make_queue_status_publisher(bus, "s1")(QueueStatus(position=2, queue_size=5, request_id="rid-1"))

    event = bus.events[0]
    assert isinstance(event, GatewayQueueStatus)
    assert (event.session_id, event.position, event.queue_size, event.request_id) == ("s1", 2, 5, "rid-1")


async def test_observer_sees_the_attempt_header_id() -> None:
    """End to end: the ids the observer receives are the attempt header the gateway saw."""
    import re

    import httpx

    from chrys.foundation.util.chrys_headers import REQUEST_ATTEMPT_ID_HEADER
    from chrys.kernel import Message
    from chrys.service.llm.chat_completions.client import ChatCompletionsClient
    from chrys.service.llm.clients import _build_openai_sdk_client, _build_profile_http_client
    from chrys.service.llm.observer import WireCallObserver
    from chrys.service.profiles.models.schema import ModelProfile

    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=_sse(QUEUE_STATUS % (2, 5), CHUNK % "hi", "data: [DONE]"),
        )

    http = _build_profile_http_client(
        ModelProfile(id="p", name="p", provider="openai", model_id="m", api_key="test"),
        httpx.Timeout(5),
        transport=httpx.MockTransport(handler),
    )
    sdk = _build_openai_sdk_client(
        api_key="test",
        base_url="http://llm.test/v1",
        timeout=5.0,
        max_retries=0,
        default_headers=None,
        http_client=http,
    )
    seen: list[str | None] = []

    async def on_status(status: Any) -> None:
        seen.append(status.request_id)

    client = ChatCompletionsClient(model="m", sdk_client=sdk, observer=WireCallObserver(on_queue_status=on_status))
    try:
        stream = client._open_stream(messages=[Message("user", ["hi"])], options={})
        updates = [update async for update in stream]
    finally:
        await client.aclose()

    attempt_id = requests[0].headers[REQUEST_ATTEMPT_ID_HEADER]
    assert re.fullmatch(r"[0-9a-f]{32}", attempt_id)
    # The queued position and the release both name the request that was queued.
    assert seen == [attempt_id, attempt_id]
    assert "".join(update.text or "" for update in updates) == "hi"


async def test_gateway_extra_fields_from_real_frames_reach_acp_verbatim() -> None:
    """SDK-recognized choices and gateway extensions take their intended paths."""
    from chrys.app.acp.server import ChrysAcpServer
    from chrys.kernel import Message
    from chrys.kernel.aixcoding.queue_progress import make_queue_status_publisher
    from chrys.service.llm.observer import WireCallObserver

    class _Bus:
        def __init__(self) -> None:
            self.events: list[Any] = []

        async def publish(self, event: Any) -> None:
            self.events.append(event)

    class _Client:
        def __init__(self) -> None:
            self.sent: list[tuple[str, dict[str, Any]]] = []

        async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
            self.sent.append((method, params))

    body = _sse(
        'event:queue_status\ndata:{"choices":[],"type":"queue_status","status":"QUEUED","position":2,'
        '"queueSize":5,"traceId":"trace-1"}',
        'event:queue_status\ndata:{"type":"queue_status","status":"RUNNING","traceId":"trace-1"}',
        CHUNK % "hi",
        "data: [DONE]",
    )
    bus = _Bus()
    publisher = make_queue_status_publisher(bus, "s1")
    client = await _client(body, observer=WireCallObserver(on_queue_status=publisher))
    try:
        stream = client._open_stream(messages=[Message("user", ["hi"])], options={})
        _ = [update async for update in stream]
    finally:
        await client.aclose()

    acp_client = _Client()
    server = ChrysAcpServer(manager=SimpleNamespace(), initial_vision=False)  # type: ignore[arg-type]
    server.on_connect(acp_client)  # type: ignore[arg-type]
    for event in bus.events:
        await server._handle_turn_event("fallback", event, None)  # type: ignore[arg-type]

    assert acp_client.sent == [
        (
            "queue_status",
            {
                "sessionId": "s1",
                "type": "queue_status",
                "status": "QUEUED",
                "position": 2,
                "queueSize": 5,
                "traceId": "trace-1",
            },
        ),
        (
            "queue_status",
            {"sessionId": "s1", "type": "queue_status", "status": "RUNNING", "traceId": "trace-1"},
        ),
    ]


class _RecordingWriter:
    def __init__(self) -> None:
        self.lines: list[tuple[Any, ...]] = []

    def line(self, *parts: Any) -> None:
        self.lines.append(parts)


def test_cli_writes_one_line_per_position_change() -> None:
    """The gateway's position heartbeat repeats a position; the CLI must not repeat its line."""
    from chrys.app.cli.progress import TurnProgress
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    writer = _RecordingWriter()
    progress = TurnProgress(writer, render=lambda reference: "", context=lambda: None)  # type: ignore[arg-type]

    progress.handle(GatewayQueueStatus(session_id="s1", position=3, queue_size=5))
    progress.handle(GatewayQueueStatus(session_id="s1", position=3, queue_size=5))
    progress.handle(GatewayQueueStatus(session_id="s1", position=1, queue_size=4))

    assert len(writer.lines) == 2


def test_cli_release_clears_the_dedupe() -> None:
    """After the queue releases, the same position must print again in a later wait."""
    from chrys.app.cli.progress import TurnProgress
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    writer = _RecordingWriter()
    progress = TurnProgress(writer, render=lambda reference: "", context=lambda: None)  # type: ignore[arg-type]

    progress.handle(GatewayQueueStatus(session_id="s1", position=2, queue_size=5))
    progress.handle(GatewayQueueStatus(session_id="s1", position=-1, queue_size=0))
    progress.handle(GatewayQueueStatus(session_id="s1", position=2, queue_size=5))

    assert len(writer.lines) == 2


def test_cli_turn_started_clears_the_dedupe() -> None:
    """A new turn must print the same position again, not inherit the previous turn's dedupe."""
    from chrys.app.cli.progress import TurnProgress
    from chrys.foundation.events.types import TurnStarted
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    writer = _RecordingWriter()
    progress = TurnProgress(writer, render=lambda reference: "", context=lambda: None)  # type: ignore[arg-type]

    progress.handle(GatewayQueueStatus(session_id="s1", position=2, queue_size=5))
    progress.handle(TurnStarted(session_id="s1", turn_id="t2"))
    progress.handle(GatewayQueueStatus(session_id="s1", position=2, queue_size=5))

    assert len(writer.lines) == 2


async def test_acp_queue_status_is_deduped_per_session() -> None:
    """The same position is sent once per session, and a release lets it be sent again."""
    from chrys.app.acp.server import ChrysAcpServer
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    class _Client:
        def __init__(self) -> None:
            self.sent: list[tuple[str, dict[str, Any]]] = []

        async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
            self.sent.append((method, params))

    client = _Client()
    server = ChrysAcpServer(manager=SimpleNamespace(), initial_vision=False)  # type: ignore[arg-type]
    server.on_connect(client)  # type: ignore[arg-type]

    await server._handle_turn_event("fallback", GatewayQueueStatus(session_id="s1", position=2, queue_size=5), None)  # type: ignore[arg-type]
    await server._handle_turn_event("fallback", GatewayQueueStatus(session_id="s1", position=2, queue_size=5), None)  # type: ignore[arg-type]
    await server._handle_turn_event("fallback", GatewayQueueStatus(session_id="s2", position=2, queue_size=5), None)  # type: ignore[arg-type]
    await server._handle_turn_event("fallback", GatewayQueueStatus(session_id="s1", position=-1, queue_size=0), None)  # type: ignore[arg-type]
    await server._handle_turn_event("fallback", GatewayQueueStatus(session_id="s1", position=2, queue_size=5), None)  # type: ignore[arg-type]

    assert client.sent == [
        ("queue_status", {"sessionId": "s1", "status": "QUEUED", "position": 2, "queueSize": 5}),
        ("queue_status", {"sessionId": "s2", "status": "QUEUED", "position": 2, "queueSize": 5}),
        ("queue_status", {"sessionId": "s1", "status": "RUNNING"}),
        ("queue_status", {"sessionId": "s1", "status": "QUEUED", "position": 2, "queueSize": 5}),
    ]


async def test_acp_turn_started_resets_the_dedupe() -> None:
    """A new turn must notify the same position again, not inherit the previous turn's dedupe.

    A queued turn interrupted without a release leaves no reset behind otherwise:
    the next turn's first notification would be swallowed until the position changes.
    """
    from chrys.app.acp.server import ChrysAcpServer
    from chrys.foundation.events.types import TurnStarted
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    class _Client:
        def __init__(self) -> None:
            self.sent: list[tuple[str, dict[str, Any]]] = []

        async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
            self.sent.append((method, params))

    client = _Client()
    server = ChrysAcpServer(manager=SimpleNamespace(), initial_vision=False)  # type: ignore[arg-type]
    server.on_connect(client)  # type: ignore[arg-type]

    await server._handle_turn_event("fallback", GatewayQueueStatus(session_id="s1", position=2, queue_size=5), None)  # type: ignore[arg-type]
    # The queued turn is interrupted: no release ever arrives, then a new turn starts.
    await server._handle_turn_event("fallback", TurnStarted(session_id="s1", turn_id="t2"), None)  # type: ignore[arg-type]
    await server._handle_turn_event("fallback", GatewayQueueStatus(session_id="s1", position=2, queue_size=5), None)  # type: ignore[arg-type]

    queue_sends = [params for method, params in client.sent if method == "queue_status"]
    assert queue_sends == [
        {"sessionId": "s1", "status": "QUEUED", "position": 2, "queueSize": 5},
        {"sessionId": "s1", "status": "QUEUED", "position": 2, "queueSize": 5},
    ]


async def test_acp_payload_carries_the_request_id() -> None:
    """Both payloads name the queued request; an unknown id omits the key entirely."""
    from chrys.app.acp.server import ChrysAcpServer
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    class _Client:
        def __init__(self) -> None:
            self.sent: list[tuple[str, dict[str, Any]]] = []

        async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
            self.sent.append((method, params))

    client = _Client()
    server = ChrysAcpServer(manager=SimpleNamespace(), initial_vision=False)  # type: ignore[arg-type]
    server.on_connect(client)  # type: ignore[arg-type]

    await server._handle_turn_event(
        "fb", GatewayQueueStatus(session_id="s1", position=2, queue_size=5, request_id="rid-1"), None
    )  # type: ignore[arg-type]
    await server._handle_turn_event(
        "fb", GatewayQueueStatus(session_id="s1", position=-1, queue_size=0, request_id="rid-1"), None
    )  # type: ignore[arg-type]
    await server._handle_turn_event("fb", GatewayQueueStatus(session_id="s1", position=1, queue_size=3), None)  # type: ignore[arg-type]

    assert client.sent == [
        ("queue_status", {"sessionId": "s1", "requestId": "rid-1", "status": "QUEUED", "position": 2, "queueSize": 5}),
        ("queue_status", {"sessionId": "s1", "requestId": "rid-1", "status": "RUNNING"}),
        ("queue_status", {"sessionId": "s1", "status": "QUEUED", "position": 1, "queueSize": 3}),
    ]


async def test_acp_new_request_same_position_is_not_deduped() -> None:
    """A retried request landing on the same position is a fresh fact: its id is the live one."""
    from chrys.app.acp.server import ChrysAcpServer
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    class _Client:
        def __init__(self) -> None:
            self.sent: list[tuple[str, dict[str, Any]]] = []

        async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
            self.sent.append((method, params))

    client = _Client()
    server = ChrysAcpServer(manager=SimpleNamespace(), initial_vision=False)  # type: ignore[arg-type]
    server.on_connect(client)  # type: ignore[arg-type]

    await server._handle_turn_event(
        "fb", GatewayQueueStatus(session_id="s1", position=2, queue_size=5, request_id="rid-a"), None
    )  # type: ignore[arg-type]
    await server._handle_turn_event(
        "fb", GatewayQueueStatus(session_id="s1", position=2, queue_size=5, request_id="rid-a"), None
    )  # type: ignore[arg-type]
    await server._handle_turn_event(
        "fb", GatewayQueueStatus(session_id="s1", position=2, queue_size=5, request_id="rid-b"), None
    )  # type: ignore[arg-type]

    queue_sends = [params for method, params in client.sent if method == "queue_status"]
    assert queue_sends == [
        {"sessionId": "s1", "requestId": "rid-a", "status": "QUEUED", "position": 2, "queueSize": 5},
        {"sessionId": "s1", "requestId": "rid-b", "status": "QUEUED", "position": 2, "queueSize": 5},
    ]


async def test_acp_rejection_payload_is_sent_unduped() -> None:
    """A rejection is terminal: its payload passes through and is never deduped."""
    from chrys.app.acp.server import ChrysAcpServer
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    class _Client:
        def __init__(self) -> None:
            self.sent: list[tuple[str, dict[str, Any]]] = []

        async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
            self.sent.append((method, params))

    client = _Client()
    server = ChrysAcpServer(manager=SimpleNamespace(), initial_vision=False)  # type: ignore[arg-type]
    server.on_connect(client)  # type: ignore[arg-type]

    rejection = GatewayQueueStatus(
        session_id="s1",
        position=-1,
        queue_size=0,
        request_id="rid-1",
        rejected="QUEUE_TIMEOUT",
        reject_message="排队等待超时",
        trace_id="trace-1",
    )
    await server._handle_turn_event("fb", rejection, None)  # type: ignore[arg-type]
    await server._handle_turn_event("fb", rejection, None)  # type: ignore[arg-type]

    assert client.sent == [
        (
            "queue_status",
            {
                "sessionId": "s1",
                "requestId": "rid-1",
                "status": "QUEUE_TIMEOUT",
                "message": "排队等待超时",
                "traceId": "trace-1",
            },
        ),
        (
            "queue_status",
            {
                "sessionId": "s1",
                "requestId": "rid-1",
                "status": "QUEUE_TIMEOUT",
                "message": "排队等待超时",
                "traceId": "trace-1",
            },
        ),
    ]


async def test_acp_rejection_payload_adds_error_code_and_keeps_legacy_fields() -> None:
    """The v2 queue body reaches ACP with errorCode beside its unchanged legacy fields."""
    from chrys.app.acp.server import ChrysAcpServer
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    class _Client:
        def __init__(self) -> None:
            self.sent: list[tuple[str, dict[str, Any]]] = []

        async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
            self.sent.append((method, params))

    client = _Client()
    server = ChrysAcpServer(manager=SimpleNamespace(), initial_vision=False)  # type: ignore[arg-type]
    server.on_connect(client)  # type: ignore[arg-type]
    raw = {
        "error_code": "S00QQ002",
        "err_code": "QUEUE_TIMEOUT",
        "code": 408,
        "message": "queue wait expired",
        "traceId": "trace-1",
    }
    rejection = GatewayQueueStatus(
        session_id="s1",
        position=-1,
        queue_size=0,
        request_id="rid-1",
        rejected="QUEUE_TIMEOUT",
        reject_message="queue wait expired",
        trace_id="trace-1",
        raw=raw,
    )

    await server._handle_turn_event("fb", rejection, None)  # type: ignore[arg-type]

    assert client.sent == [
        (
            "queue_status",
            {
                "sessionId": "s1",
                "requestId": "rid-1",
                **raw,
                "status": "QUEUE_TIMEOUT",
                "errorCode": "S00QQ002",
            },
        )
    ]


async def test_guard_notifies_the_rejection_before_raising() -> None:
    """The frontends learn the timeout before the translated error ends the turn."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    class _QueueRejected(Exception):
        code = "QUEUE_TIMEOUT"
        message = "排队等待超时"
        body: ClassVar[dict[str, str]] = {
            "code": "QUEUE_TIMEOUT",
            "message": "排队等待超时",
            "traceId": "trace-1",
        }

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 5)
        raise _QueueRejected()

    seen: list[Any] = []

    async def on_status(status: Any) -> None:
        seen.append(status)

    stream = guard_queue_frames(chunks(), on_status=on_status)
    with pytest.raises(ProviderResponseError):
        async for _ in stream:
            pass

    assert [(s.position, s.rejected, s.trace_id) for s in seen] == [
        (2, None, None),
        (-1, "QUEUE_TIMEOUT", "trace-1"),
    ]
    assert seen[-1].reject_message == "排队等待超时"


async def test_guard_does_not_notify_a_user_cancelled_rejection() -> None:
    """A user-initiated cancel is already known; it raises without a notice."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    class _Cancelled(Exception):
        code = "QUEUE_CANCELLED"
        message = "请求排队已取消"
        body: ClassVar[dict[str, str]] = {
            "code": "QUEUE_CANCELLED",
            "message": "请求排队已取消",
            "traceId": "t",
        }

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(1, 2)
        raise _Cancelled()

    seen: list[Any] = []

    async def on_status(status: Any) -> None:
        seen.append(status)

    stream = guard_queue_frames(chunks(), on_status=on_status)
    with pytest.raises(ProviderResponseError):
        async for _ in stream:
            pass

    assert [(s.position, s.rejected) for s in seen] == [(1, None)]


async def test_tracker_treats_a_rejection_as_out_of_the_queue() -> None:
    """A rejected request is no longer queued: no cancel can or should follow."""
    from chrys.service.aixcoding.llm_queue import QueueRequestTracker, QueueStatus

    tracker = QueueRequestTracker(request_id="rid-1", model="m", endpoint=None, token="k")
    await tracker.observing(None)(QueueStatus(position=2, queue_size=5))
    await tracker.observing(None)(QueueStatus(position=-1, queue_size=0, rejected="QUEUE_TIMEOUT"))

    assert tracker.queued is False


async def test_tui_turn_started_clears_the_waiting_row_note() -> None:
    """The handler chain must call the presenter's clear before applying the turn."""
    from chrys.app.tui.screens.main.event_handlers import BackendEventHandler
    from chrys.foundation.events.types import TurnStarted

    calls: list[str] = []

    class _Presenter:
        def clear_queue_status(self) -> None:
            calls.append("clear")

    handler = object.__new__(BackendEventHandler)
    handler._presenter = _Presenter()  # type: ignore[attr-defined]

    async def _apply(event: Any) -> None:
        calls.append("apply")

    handler.apply_turn_event = _apply

    await handler.on_turn_started(TurnStarted(session_id="s1", turn_id="t1"))

    assert calls == ["clear", "apply"]


def test_tui_presenter_forwards_queue_status_to_the_view() -> None:
    """The presenter facade is the only path from the handler to the WaitingRow view."""
    from chrys.app.tui.screens.main.main_screen_presenter import MainScreenPresenter

    calls: list[tuple[str, int, int]] = []

    class _View:
        def show_queue_status(self, position: int, queue_size: int = 0) -> None:
            calls.append(("show", position, queue_size))

        def clear_queue_status(self) -> None:
            calls.append(("clear", 0, 0))

    presenter = MainScreenPresenter(_View())  # type: ignore[arg-type]
    presenter.show_queue_status(2, 5)
    presenter.clear_queue_status()

    assert calls == [("show", 2, 5), ("clear", 0, 0)]


def test_tui_view_adapter_sets_and_clears_the_waiting_row_note() -> None:
    """The view adapter maps the presenter call onto the WaitingRow's note, and clears it."""
    from chrys.app.tui.screens.main.view_adapter import MainScreenViewAdapter
    from chrys.app.tui.widgets.chat.waiting_row import WaitingRow
    from chrys.kernel.aixcoding.queue_progress import queue_note

    row = WaitingRow()

    class _Screen:
        def query(self, widget_type: Any) -> list[Any]:
            return [row] if widget_type is WaitingRow else []

    adapter = object.__new__(MainScreenViewAdapter)
    adapter._screen = _Screen()  # type: ignore[attr-defined]

    adapter.show_queue_status(2, 5)
    assert row._queue_note == queue_note(2, 5)

    adapter.clear_queue_status()
    assert row._queue_note == ""


def test_waiting_row_note_is_set_and_cleared() -> None:
    """The row keeps the note until cleared, so a new turn must clear it explicitly."""
    from chrys.app.tui.widgets.chat.waiting_row import WaitingRow

    row = WaitingRow()

    row.set_queue_note("排队中 · 前方 2 个请求")
    assert row._queue_note == "排队中 · 前方 2 个请求"

    row.set_queue_note("")
    assert row._queue_note == ""


class _CallbackCaptured(Exception):
    """Raised by the build stand-in once it has the keyword arguments this test anchors."""


async def test_restored_session_queue_events_reach_the_chat(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A restored session's queue events carry the *target* session id, so the chat keeps showing them.

    Upstream 0.38.0 builds the client for ``target = staged.restore_session or session``. The frontends
    drop queue events whose session id is not the chat's, so a publisher bound to the outbound
    ``session`` silently loses the queue position on restore and on ``/sessions`` switches. This drives
    the real ``construction.build_agent`` up to the ``build_agent_fn`` call, then pushes one frame
    through the real publisher, the real ``EventBus`` and the real TUI handler's session filter.
    """
    # The approval-judge wiring upstream added in 0.38 is outside this anchor: resolve it to a mock judge.
    import chrys.service.approval.judge as judge_mod
    import chrys.service.llm.route_sessions as route_sessions
    import chrys.service.plugins.runtime as plugins
    import chrys.service.profiles.models.resolver as resolver
    from chrys.app.tui.screens.main.event_handlers import BackendEventHandler
    from chrys.foundation.config.settings import Settings
    from chrys.foundation.events.bus import EventBus
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus
    from chrys.orchestration.engine.build import construction
    from chrys.service.aixcoding.llm_queue import QueueStatus
    from chrys.service.profiles.agents.schema import AgentProfile
    from chrys.service.profiles.models.registry import ModelProfileRegistry
    from chrys.service.profiles.models.schema import ModelProfile

    monkeypatch.setattr(plugins, "profile_catalog", lambda *_args, **_kwargs: plugins.Catalog())
    judge_profile = ModelProfile(id="judge", name="judge", provider="mock", model_id="mock")
    monkeypatch.setattr(resolver, "resolve_for_agent", lambda *args, **kwargs: judge_profile)
    monkeypatch.setattr(resolver, "resolve_judge_profile", lambda *args, **kwargs: judge_profile)
    monkeypatch.setattr(
        route_sessions, "derive_llm_route_session_id", lambda session_id, **kwargs: f"{session_id}:judge"
    )
    monkeypatch.setattr(judge_mod, "ApprovalJudge", MagicMock())

    captured: dict[str, Any] = {}

    async def build_agent_fn(**kwargs: Any) -> Any:
        captured.update(kwargs)
        raise _CallbackCaptured

    outbound = SimpleNamespace(
        session_id="session-1", approval_mode="bypass", surface="tui", pause_failed_sub_agents=False
    )
    restored = SimpleNamespace(
        session_id="restored-session",
        session_dir=None,
        mutation_tracker=None,
        todo_tracker=None,
        mutation_coordinator=None,
        spill_quota=None,
        background_tasks=None,
        workspace_id=None,
        runtime_meta=None,
        restore_requires_plugin_state=False,
        hook_manager=None,
    )
    settings = Settings(approval_auto_review=False)
    staged = SimpleNamespace(
        restore_session=restored,
        loaded=SimpleNamespace(settings=settings),
        workspace_plan=SimpleNamespace(
            workspace=SimpleNamespace(id=None, primary_cwd=str(tmp_path)), missing_working_dirs=[], workspace_folders=[]
        ),
        mutation_coordinator=None,
        hook_manager=None,
        workspace_transaction=None,
        restore_tracker=None,
        prepared=None,
    )
    checkpoints = SimpleNamespace(
        save_checkpoint=_noop_async,
        flush=_noop_async,
        persist_now=lambda *args, **kwargs: None,
        persist_barrier=lambda *args, **kwargs: None,
    )
    bus = EventBus()
    with contextlib.suppress(_CallbackCaptured):
        await construction.build_agent(
            AgentProfile(name="P", instructions="x"),
            session=outbound,
            persistence=SimpleNamespace(state_store=None),
            bus=bus,
            agent_registry=None,
            model_registry=ModelProfileRegistry(),
            workspace_change_tracker=MagicMock(),
            turn_state=MagicMock(),
            turn_context=MagicMock(),
            mcp_cache=MagicMock(),
            allow_user_interaction=False,
            allow_git_writes=lambda: False,
            checkpoints=checkpoints,
            usage_publisher=MagicMock(),
            fire_pre_compact=_noop_async,
            publish_load_progress=_noop_async,
            hold_injection_notification=lambda task: None,
            staged=staged,
            build_agent_fn=build_agent_fn,
        )

    # The client is built for the restored target, and the publisher is bound to the very same id.
    assert captured["session_id"] == "restored-session"

    # The real TUI handler, showing the restored chat, keeps the frame the publisher puts on the bus.
    shown: list[tuple[int, int]] = []

    class _Presenter:
        def chat_session_id(self) -> str:
            return "restored-session"

        def show_queue_status(self, position: int, queue_size: int = 0) -> None:
            shown.append((position, queue_size))

        async def drop_retry_note(self) -> None:
            # The handler retires a trailing retry card before the queue note takes over; this chat has none.
            return None

    handler = object.__new__(BackendEventHandler)
    handler._presenter = _Presenter()  # type: ignore[attr-defined]
    handler._state = SimpleNamespace(run=SimpleNamespace(agent_running=True))  # type: ignore[attr-defined]
    handler._predates_active_run = lambda event: False  # type: ignore[method-assign]
    await bus.subscribe(GatewayQueueStatus, handler.on_queue_status)

    # EventBus.publish awaits every handler in turn, so the frame is on the presenter when this returns.
    await captured["on_queue_status"](QueueStatus(position=2, queue_size=5, request_id="rid-1"))

    assert shown == [(2, 5)]


async def _noop_async(*args: Any, **kwargs: Any) -> None:
    return None


async def test_tui_handler_clears_stale_banner_but_keeps_the_retry_card_on_legacy_queue_full() -> None:
    """Legacy QUEUE_FULL keeps the card but clears the old banner and cancel button.

    Without a unified code, QUEUE_FULL remains retryable. The refusal means the
    retried attempt did not queue again, so ``show_queue_status(-1, 0)`` retires
    the stale banner without dropping the card that ``on_retry`` re-shows.
    """
    from chrys.app.tui.screens.main.event_handlers import BackendEventHandler
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    calls: list[Any] = []

    class _Presenter:
        def chat_session_id(self) -> str:
            return "s1"

        async def drop_retry_note(self) -> None:
            calls.append("drop")

        def show_queue_status(self, position: int, queue_size: int = 0) -> None:
            calls.append(("show", position, queue_size))

    handler = object.__new__(BackendEventHandler)
    handler._presenter = _Presenter()  # type: ignore[attr-defined]

    await handler.on_queue_status(GatewayQueueStatus(session_id="s1", position=-1, rejected="QUEUE_FULL"))

    assert calls == [("show", -1, 0)]


@pytest.mark.parametrize(
    ("error_code", "legacy_code", "http_code"),
    [
        pytest.param("S00QQ001", "QUEUE_FULL", 429, id="S00QQ001-QUEUE_FULL"),
        pytest.param("S00QQ002", "QUEUE_TIMEOUT", 408, id="S00QQ002-QUEUE_TIMEOUT"),
    ],
)
async def test_tui_handler_clears_stale_banner_but_keeps_retry_card_for_retryable_unified_queue_rejection(
    error_code: str, legacy_code: str, http_code: int
) -> None:
    """Both unified queue refusals keep the card while clearing the stale banner and cancel button."""
    from chrys.app.tui.screens.main.event_handlers import BackendEventHandler
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    calls: list[Any] = []

    class _Presenter:
        def chat_session_id(self) -> str:
            return "s1"

        async def drop_retry_note(self) -> None:
            calls.append("drop")

        def show_queue_status(self, position: int, queue_size: int = 0) -> None:
            calls.append(("show", position, queue_size))

    handler = object.__new__(BackendEventHandler)
    handler._presenter = _Presenter()  # type: ignore[attr-defined]
    rejection = GatewayQueueStatus(
        session_id="s1",
        position=-1,
        rejected=legacy_code,
        raw={"error_code": error_code, "err_code": legacy_code, "code": http_code},
    )

    await handler.on_queue_status(rejection)

    assert calls == [("show", -1, 0)]


async def test_tui_handler_clears_stale_banner_but_keeps_retry_card_for_unknown_non_r_rejection() -> None:
    """An unknown non-R code keeps the card but still clears the stale banner and cancel button."""
    from chrys.app.tui.screens.main.event_handlers import BackendEventHandler
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    calls: list[Any] = []

    class _Presenter:
        def chat_session_id(self) -> str:
            return "s1"

        async def drop_retry_note(self) -> None:
            calls.append("drop")

        def show_queue_status(self, position: int, queue_size: int = 0) -> None:
            calls.append(("show", position, queue_size))

    handler = object.__new__(BackendEventHandler)
    handler._presenter = _Presenter()  # type: ignore[attr-defined]
    rejection = GatewayQueueStatus(
        session_id="s1",
        position=-1,
        rejected="QUEUE_TIMEOUT",
        raw={"error_code": "S00QZ999", "err_code": "QUEUE_TIMEOUT", "code": 408},
    )

    await handler.on_queue_status(rejection)

    assert calls == [("show", -1, 0)]


async def test_tui_handler_clears_retry_card_for_unknown_r_rejection() -> None:
    """An unknown R code is terminal even when the legacy fallback name is retryable."""
    from chrys.app.tui.screens.main.event_handlers import BackendEventHandler
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    calls: list[Any] = []

    class _Presenter:
        def chat_session_id(self) -> str:
            return "s1"

        async def drop_retry_note(self) -> None:
            calls.append("drop")

        def show_queue_status(self, position: int, queue_size: int = 0) -> None:
            calls.append(("show", position, queue_size))

    handler = object.__new__(BackendEventHandler)
    handler._presenter = _Presenter()  # type: ignore[attr-defined]
    rejection = GatewayQueueStatus(
        session_id="s1",
        position=-1,
        rejected="QUEUE_FULL",
        raw={"error_code": "S00RZ999", "err_code": "QUEUE_FULL", "code": 502},
    )

    await handler.on_queue_status(rejection)

    assert calls == ["drop", ("show", -1, 0)]


async def test_tui_handler_yields_the_retry_card_on_legacy_queue_timeout_without_unified_code() -> None:
    """Legacy QUEUE_TIMEOUT without a unified code keeps the terminal drop+show behavior."""
    from chrys.app.tui.screens.main.event_handlers import BackendEventHandler
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    calls: list[Any] = []

    class _Presenter:
        def chat_session_id(self) -> str:
            return "s1"

        async def drop_retry_note(self) -> None:
            calls.append("drop")

        def show_queue_status(self, position: int, queue_size: int = 0) -> None:
            calls.append(("show", position, queue_size))

    handler = object.__new__(BackendEventHandler)
    handler._presenter = _Presenter()  # type: ignore[attr-defined]
    handler._state = SimpleNamespace(run=SimpleNamespace(agent_running=True))  # type: ignore[attr-defined]
    handler._predates_active_run = lambda event: False  # type: ignore[method-assign]

    await handler.on_queue_status(GatewayQueueStatus(session_id="s1", position=-1, rejected="QUEUE_TIMEOUT"))

    assert calls == ["drop", ("show", -1, 0)]
