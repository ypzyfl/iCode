# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behavior anchors for the gateway model-queue guard (model-queue-client).

The stream cases drive the production client over ``httpx.MockTransport`` so the
SDK's own SSE decoding runs for real; the guard cases feed the guarded iterator
directly. Nothing mocks the SDK's framing, which is where the whole risk of this
customization lives.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any

import pytest

QUEUE_STATUS = 'event:queue_status\ndata:{"position":%d,"queueSize":%d}'
QUEUE_STATUS_EMPTY_CHOICES = 'event:queue_status\ndata:{"choices":[],"position":%d,"queueSize":%d}'
QUEUE_STATUS_EMPTY_DELTA = (
    'event:queue_status\ndata:{"choices":[{"index":0,"delta":{},"finish_reason":null}],"position":%d,"queueSize":%d}'
)
QUEUE_FRAMES = (QUEUE_STATUS, QUEUE_STATUS_EMPTY_CHOICES, QUEUE_STATUS_EMPTY_DELTA)
"""The position frame as the gateway has sent it: ``choices`` null, then an empty array or
one empty delta, which a release without the queue guard swallows where a null one fails."""
QUEUE_FRAME_IDS = ("null-choices", "empty-choices", "empty-delta")
CHUNK = (
    'data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":1,"model":"m",'
    '"choices":[{"index":0,"delta":{"content":"%s"},"finish_reason":null}]}'
)
USAGE = (
    'data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":1,"model":"m",'
    '"choices":[],"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}}'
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


async def _updates(client: Any) -> list[Any]:
    from chrys.kernel import Message

    stream = client._open_stream(messages=[Message("user", ["hi"])], options={})
    return [update async for update in stream]


async def _run(body: bytes) -> tuple[list[Any], list[Any]]:
    """The stream's updates and the queue statuses the production client reported for *body*."""
    from chrys.service.llm.observer import WireCallObserver

    statuses: list[Any] = []

    async def on_status(status: Any) -> None:
        statuses.append(status)

    client = await _client(body, observer=WireCallObserver(on_queue_status=on_status))
    try:
        return await _updates(client), statuses
    finally:
        await client.aclose()


def _text(updates: list[Any]) -> str:
    return "".join(update.text or "" for update in updates)


@contextmanager
def _captured(name: str) -> Iterator[list[logging.LogRecord]]:
    """Capture what one AIxCoding logger writes; ``caplog`` only sees it while it propagates."""
    source = logging.getLogger(name)
    saved = (source.handlers[:], source.propagate, source.level)
    records: list[logging.LogRecord] = []

    class _Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    capture = _Capture()
    source.addHandler(capture)
    source.setLevel(logging.DEBUG)
    try:
        yield records
    finally:
        source.handlers[:] = saved[0]
        source.propagate, source.level = saved[1], saved[2]


def _api_error(code: str, message: str = "gateway rejected the request") -> BaseException:
    import httpx
    from openai import APIError

    return APIError(
        message,
        request=httpx.Request("POST", "http://llm.test/v1/chat/completions"),
        body={"code": code, "message": message, "traceId": "trace-1"},
    )


async def _failing(exc: BaseException) -> AsyncIterator[Any]:
    raise exc
    yield  # pragma: no cover - an async generator needs a yield to be one


def _queue_chunk(position: int, queue_size: int) -> Any:
    return SimpleNamespace(
        choices=None,
        id=None,
        usage=None,
        model_extra={"position": position, "queueSize": queue_size},
    )


def _data_chunk(text: str) -> Any:
    return SimpleNamespace(choices=[], id=None, usage=None, model_extra={"content": text})


async def test_queue_status_frames_do_not_break_the_stream() -> None:
    """A position frame is absorbed: the queued stream still returns its answer."""
    client = await _client(_sse(QUEUE_STATUS % (2, 5), CHUNK % "hi", "data: [DONE]"))
    try:
        updates = await _updates(client)
    finally:
        await client.aclose()

    assert "".join(update.text or "" for update in updates) == "hi"


async def test_queue_status_frames_keep_usage() -> None:
    """Absorbed frames do not disturb the usage chunk that follows the answer."""
    client = await _client(_sse(QUEUE_STATUS % (0, 2), CHUNK % "hi", USAGE, "data: [DONE]"))
    try:
        updates = await _updates(client)
    finally:
        await client.aclose()

    assert any(content.type == "usage" for update in updates for content in update.contents)


async def test_chunk_without_queue_fields_is_still_invalid() -> None:
    """The guard is not a general sink: an unexplained ``choices: null`` still fails."""
    from chrys.kernel.exceptions import ChatClientException, ChatClientInvalidResponseException

    client = await _client(_sse('data: {"position":2}', "data: [DONE]"))
    try:
        with pytest.raises(ChatClientException) as caught:
            await _updates(client)
    finally:
        await client.aclose()

    assert isinstance(caught.value.args[1], ChatClientInvalidResponseException)


async def test_terminal_queue_codes_are_not_retryable() -> None:
    """``QUEUE_TIMEOUT`` / ``QUEUE_CANCELLED`` become a terminal provider failure."""
    from chrys.foundation.errors import ProviderResponseError, is_retryable
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    for code in ("QUEUE_TIMEOUT", "QUEUE_CANCELLED"):
        error = _api_error(code)
        with pytest.raises(ProviderResponseError) as caught:
            async for _ in guard_queue_frames(_failing(error)):
                pass
        translated = caught.value
        assert translated.retryable is False
        assert translated.__cause__ is error
        assert is_retryable(translated) is False


async def test_queue_full_stays_retryable() -> None:
    """``QUEUE_FULL`` passes through untouched and keeps its transient verdict."""
    from chrys.foundation.errors import is_retryable
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    error = _api_error("QUEUE_FULL")
    with pytest.raises(BaseException) as caught:
        async for _ in guard_queue_frames(_failing(error)):
            pass

    assert caught.value is error
    assert is_retryable(caught.value) is True


async def test_non_queue_error_passes_through_the_guard_unchanged() -> None:
    """A stream error that is not a queue rejection keeps its own classification."""
    from chrys.foundation.errors import is_retryable
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    error = _api_error("UPSTREAM_TIMEOUT")
    with pytest.raises(BaseException) as caught:
        async for _ in guard_queue_frames(_failing(error)):
            pass

    assert caught.value is error
    assert is_retryable(caught.value) is is_retryable(error)


async def test_queue_status_heartbeat_restarts_the_stall_watchdog() -> None:
    """Every absorbed position frame reports wire progress, as the watchdog expects."""
    from chrys.kernel.client import wire_progress_scope
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 3)
        yield _queue_chunk(1, 2)
        yield _data_chunk("hi")

    reports: list[int] = []
    with wire_progress_scope(lambda: reports.append(1)):
        forwarded = [chunk async for chunk in guard_queue_frames(chunks())]

    assert len(reports) == 2
    assert len(forwarded) == 1


async def test_queue_position_and_release_are_logged(caplog: pytest.LogCaptureFixture) -> None:
    """An intranet run can tell a queue from a silent stream: arrival and release are logged."""
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    caplog.set_level(logging.INFO, logger="chrys.service.aixcoding.llm_queue.queue_frames")

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 5)
        yield _queue_chunk(1, 4)
        yield _data_chunk("hi")

    _ = [chunk async for chunk in guard_queue_frames(chunks())]

    assert "网关排队：position=2 queueSize=5" in caplog.text
    assert "网关已放行排队请求（此前收到 2 个排队帧）" in caplog.text


async def test_queue_frame_payload_is_logged(detail_records: list[logging.LogRecord]) -> None:
    """The received frame's parsed shape and extra fields are visible, not only the numbers."""
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    chunk = SimpleNamespace(
        choices=None,
        id=None,
        usage=None,
        model_extra={"position": 2, "queueSize": 5, "traceId": "t-1"},
    )

    async def chunks() -> AsyncIterator[Any]:
        yield chunk
        yield _data_chunk("hi")

    _ = [item async for item in guard_queue_frames(chunks())]

    messages = [record.getMessage() for record in detail_records]
    assert any("网关排队帧（解析后）" in message and "traceId" in message for message in messages)
    assert any("网关排队等待" in message for message in messages)
    assert any("排队放行后收到首个数据帧" in message for message in messages)


async def test_rejection_body_is_logged(detail_records: list[logging.LogRecord]) -> None:
    """A terminal rejection logs the parsed gateway body, including its traceId."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    with pytest.raises(ProviderResponseError):
        async for _ in guard_queue_frames(_failing(_api_error("QUEUE_TIMEOUT"))):
            pass

    messages = [record.getMessage() for record in detail_records]
    assert any("响应解析" in message and "trace-1" in message for message in messages)


async def test_queue_frame_logs_name_the_request_id(detail_records: list[logging.LogRecord]) -> None:
    """The file-only detail channel ties both transitions to the gateway's request id."""
    from chrys.service.aixcoding.llm_queue import QueueRequestTracker, QueueStatus
    from chrys.service.aixcoding.llm_queue.queue_frames import RELEASED_POSITION

    tracker = QueueRequestTracker(
        request_id="rid", model="m", endpoint="http://h/api/v3/chat/completions/cancel", token="k"
    )
    observe = tracker.observing(None)
    await observe(QueueStatus(position=2, queue_size=5))
    await observe(QueueStatus(position=RELEASED_POSITION, queue_size=0))

    messages = [record.getMessage() for record in detail_records]
    assert any("position=2 queueSize=5" in message and "request_id=rid" in message for message in messages)
    assert any("已放行排队请求" in message and "request_id=rid" in message for message in messages)


@pytest.mark.parametrize(
    "chunk",
    [
        SimpleNamespace(choices=None, id="chatcmpl-x", usage=None, model_extra={"position": 2, "queueSize": 5}),
        SimpleNamespace(
            choices=[SimpleNamespace(index=0, delta=SimpleNamespace(content="hi"), finish_reason=None)],
            id=None,
            usage=None,
            model_extra={"position": 2, "queueSize": 5},
        ),
    ],
    ids=["has-an-id", "carries-text"],
)
def test_unrecognised_queue_shape_is_reported(chunk: Any, caplog: pytest.LogCaptureFixture) -> None:
    """A frame that carries queue fields but fails the contract names why the queue is not shown."""
    from chrys.service.aixcoding.llm_queue import queue_position

    caplog.set_level(logging.WARNING, logger="chrys.service.aixcoding.llm_queue.queue_frames")

    assert queue_position(chunk) is None
    assert "无法识别的网关排队帧" in caplog.text
    assert "position=2" in caplog.text


async def test_terminal_rejection_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    """The translation to a non-retryable failure is visible, not just the final UI message."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    caplog.set_level(logging.INFO, logger="chrys.service.aixcoding.llm_queue.queue_frames")

    with pytest.raises(ProviderResponseError):
        async for _ in guard_queue_frames(_failing(_api_error("QUEUE_TIMEOUT"))):
            pass

    assert "code=QUEUE_TIMEOUT retryable=False" in caplog.text


async def test_queue_full_is_reported_in_the_detail_channel(
    detail_records: list[logging.LogRecord],
) -> None:
    """``QUEUE_FULL`` stays retryable, and the detail log says the retry lane will back off."""
    from openai import APIError

    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    with pytest.raises(APIError):
        async for _ in guard_queue_frames(_failing(_api_error("QUEUE_FULL"))):
            pass

    assert any("QUEUE_FULL" in record.getMessage() for record in detail_records)


async def test_unavailable_customization_falls_back_to_the_plain_stream(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A broken customization import must not take the upstream stream down with it."""
    import sys

    from chrys.kernel.exceptions import ChatClientException, ChatClientInvalidResponseException

    monkeypatch.setitem(sys.modules, "chrys.service.aixcoding.llm_queue", None)
    client = await _client(_sse(QUEUE_STATUS % (1, 2), CHUNK % "hi", "data: [DONE]"))
    try:
        with pytest.raises(ChatClientException) as caught:
            await _updates(client)
    finally:
        await client.aclose()

    # The fallback keeps the original stream: the first queue frame fails it as
    # an invalid event, not as the import error the guard swallowed.
    assert isinstance(caught.value.args[1], ChatClientInvalidResponseException)


@pytest.mark.parametrize("frame", QUEUE_FRAMES, ids=QUEUE_FRAME_IDS)
async def test_queue_frame_shapes_do_not_break_the_stream(frame: str) -> None:
    """Every shape the gateway has sent is absorbed: the queued stream keeps its answer and usage."""
    client = await _client(_sse(frame % (2, 5), frame % (1, 4), CHUNK % "hi", USAGE, "data: [DONE]"))
    try:
        updates = await _updates(client)
    finally:
        await client.aclose()

    assert _text(updates) == "hi"
    assert any(content.type == "usage" for update in updates for content in update.contents)


@pytest.mark.parametrize(
    "choices",
    [
        None,
        [],
        [SimpleNamespace(index=0, delta=None, finish_reason=None)],
        [SimpleNamespace(index=0, delta=SimpleNamespace(role="assistant", content=""), finish_reason=None)],
        [SimpleNamespace(index=0, delta=SimpleNamespace(content=None, tool_calls=None), finish_reason=None)],
    ],
    ids=["null", "empty-array", "no-delta", "role-only", "empty-fields"],
)
def test_queue_frame_is_recognised_by_what_it_carries(choices: Any) -> None:
    """The position frame is read by its content, not by the shape of ``choices``."""
    from chrys.service.aixcoding.llm_queue import queue_position

    chunk = SimpleNamespace(choices=choices, id=None, usage=None, model_extra={"position": 2, "queueSize": 5})

    status = queue_position(chunk)

    assert status is not None
    assert (status.position, status.queue_size) == (2, 5)


async def test_empty_extra_field_on_the_delta_does_not_hide_a_queue_frame() -> None:
    """A provider's empty reasoning field on an otherwise empty delta is still no output."""
    frame = (
        "event:queue_status\n"
        'data:{"choices":[{"index":0,"delta":{"reasoning_content":""},"finish_reason":null}],'
        '"position":2,"queueSize":5}'
    )

    updates, statuses = await _run(_sse(frame, CHUNK % "hi", "data: [DONE]"))

    assert [(status.position, status.queue_size) for status in statuses] == [(2, 5), (-1, 0)]
    assert _text(updates) == "hi"


async def test_reasoning_on_the_delta_keeps_the_frame_a_data_chunk() -> None:
    """Reasoning is output: queue fields on a frame that carries it do not make it a queue frame."""
    frame = (
        'data: {"choices":[{"index":0,"delta":{"reasoning_content":"thinking"},"finish_reason":null}],'
        '"position":2,"queueSize":5}'
    )

    updates, statuses = await _run(_sse(frame, CHUNK % "hi", "data: [DONE]"))

    assert statuses == []
    assert _text(updates) == "hi"


async def test_queue_fields_on_a_frame_with_output_do_not_make_it_a_queue_frame() -> None:
    """Output that carries queue fields still reaches the caller: text, a call and its finish reason."""
    queued = '"position":1,"queueSize":2'
    call = (
        "data: "
        '{"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call-1","type":"function",'
        '"function":{"name":"f","arguments":"{}"}}]},"finish_reason":null}],' + queued + "}"
    )
    body = _sse(
        'data: {"choices":[{"index":0,"delta":{"content":"hi"},"finish_reason":null}],' + queued + "}",
        call,
        'data: {"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}],' + queued + "}",
        "data: [DONE]",
    )

    updates, statuses = await _run(body)

    assert statuses == []
    assert _text(updates) == "hi"
    assert any(content.type == "function_call" for update in updates for content in update.contents)
    assert any(update.finish_reason == "tool_calls" for update in updates)


async def test_usage_chunk_carrying_queue_fields_stays_a_usage_chunk() -> None:
    """``usage`` is a completion field: a frame that has one is never a queue frame."""
    usage = '"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}'
    updates, statuses = await _run(_sse(f'data: {{"choices":[],"position":1,"queueSize":2,{usage}}}', CHUNK % "hi"))

    assert statuses == []
    assert any(content.type == "usage" for update in updates for content in update.contents)


async def test_frame_carrying_an_id_is_not_a_queue_frame() -> None:
    """``id`` is a completion field too, whatever ``choices`` looks like."""
    frame = (
        'data: {"id":"chatcmpl-q","object":"chat.completion.chunk","created":1,"model":"m",'
        '"choices":[{"index":0,"delta":{"role":"assistant","content":""},"finish_reason":null}],'
        '"position":1,"queueSize":2}'
    )

    updates, statuses = await _run(_sse(frame, CHUNK % "hi", "data: [DONE]"))

    assert statuses == []
    assert _text(updates) == "hi"


@pytest.mark.parametrize("frame", QUEUE_FRAMES, ids=QUEUE_FRAME_IDS)
async def test_every_reported_status_reaches_the_acp_client(frame: str) -> None:
    """What the guard reports for the gateway's frames is what the ACP hook sends the desktop."""
    from chrys.app.acp.server import ChrysAcpServer
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    _, statuses = await _run(_sse(frame % (3, 5), frame % (2, 4), frame % (1, 3), CHUNK % "hi", "data: [DONE]"))

    class _Client:
        def __init__(self) -> None:
            self.sent: list[tuple[str, dict[str, Any]]] = []

        async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
            self.sent.append((method, params))

    client = _Client()
    server = ChrysAcpServer(manager=object(), initial_vision=False)  # type: ignore[arg-type]
    server.on_connect(client)  # type: ignore[arg-type]
    for status in statuses:
        event = GatewayQueueStatus(
            session_id="s1",
            position=status.position,
            queue_size=status.queue_size,
            raw=status.raw,
        )
        await server._handle_turn_event("fallback", event, None)  # type: ignore[arg-type]

    # Verbatim: each position's own frame body, plus the release the first data chunk implies.
    assert client.sent == [
        ("queue_status", {"sessionId": "s1", "position": 3, "queueSize": 5}),
        ("queue_status", {"sessionId": "s1", "position": 2, "queueSize": 4}),
        ("queue_status", {"sessionId": "s1", "position": 1, "queueSize": 3}),
        ("queue_status", {"sessionId": "s1", "status": "RUNNING"}),
    ]


async def test_gateway_frame_body_reaches_the_desktop_verbatim() -> None:
    """The gateway's own fields — extras included — are the ACP payload; only routing keys are added.

    The SDK owns ``choices``/``id``/``usage``/``created``/``model``/``object`` and does not keep
    them as extras, so a queue frame's ``choices: []`` cannot be forwarded; every field the
    gateway added arrives unchanged.
    """
    from chrys.app.acp.server import ChrysAcpServer

    body = '{"type":"queue_status","status":"QUEUED","position":2,"queueSize":5,"choices":[]}'
    _, statuses = await _run(_sse(f"event:queue_status\ndata:{body}", CHUNK % "hi", "data: [DONE]"))
    assert len(statuses) == 2  # the position, then the release the first data chunk implies

    class _Client:
        def __init__(self) -> None:
            self.sent: list[tuple[str, dict[str, Any]]] = []

        async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
            self.sent.append((method, params))

    client = _Client()
    server = ChrysAcpServer(manager=object(), initial_vision=False)  # type: ignore[arg-type]
    server.on_connect(client)  # type: ignore[arg-type]
    for status in statuses:
        event = _gateway_event(status, request_id="rid-1")
        await server._handle_turn_event("fallback", event, None)  # type: ignore[arg-type]

    assert client.sent == [
        (
            "queue_status",
            {
                "sessionId": "s1",
                "requestId": "rid-1",
                "type": "queue_status",
                "status": "QUEUED",
                "position": 2,
                "queueSize": 5,
            },
        ),
        ("queue_status", {"sessionId": "s1", "requestId": "rid-1", "status": "RUNNING"}),
    ]


def _gateway_event(status: Any, *, request_id: str | None = None) -> Any:
    """The bus event the publisher builds for *status* (same field mapping)."""
    from chrys.kernel.aixcoding.queue_progress import GatewayQueueStatus

    return GatewayQueueStatus(
        session_id="s1",
        position=status.position,
        queue_size=status.queue_size,
        request_id=request_id,
        rejected=status.rejected,
        reject_message=status.reject_message,
        trace_id=status.trace_id,
        raw=status.raw,
    )


async def test_release_frame_does_not_break_the_stream_and_announces_once() -> None:
    """``{"status":"RUNNING"}`` ends the queue at once; the first data chunk adds no second notice."""
    release = 'event:queue_status\ndata:{"type":"queue_status","status":"RUNNING","choices":[]}'
    frame = QUEUE_STATUS_EMPTY_CHOICES % (2, 5)

    updates, statuses = await _run(_sse(frame, release, CHUNK % "hi", USAGE, "data: [DONE]"))

    assert _text(updates) == "hi"
    assert [(status.position, status.queue_size) for status in statuses] == [(2, 5), (-1, 0)]
    # The release carries the gateway's own body — every field the SDK keeps as extra.
    assert statuses[-1].raw == {"type": "queue_status", "status": "RUNNING"}


async def test_release_frame_carries_the_gateway_body_to_the_desktop() -> None:
    """The ACP payload of a release is the gateway's release frame, not a local word."""
    from chrys.app.acp.server import ChrysAcpServer

    release = 'event:queue_status\ndata:{"type":"queue_status","status":"RUNNING","choices":[]}'
    _, statuses = await _run(_sse(QUEUE_STATUS_EMPTY_CHOICES % (2, 5), release, CHUNK % "hi", "data: [DONE]"))

    class _Client:
        def __init__(self) -> None:
            self.sent: list[tuple[str, dict[str, Any]]] = []

        async def ext_notification(self, method: str, params: dict[str, Any]) -> None:
            self.sent.append((method, params))

    client = _Client()
    server = ChrysAcpServer(manager=object(), initial_vision=False)  # type: ignore[arg-type]
    server.on_connect(client)  # type: ignore[arg-type]
    for status in statuses:
        await server._handle_turn_event("fallback", _gateway_event(status), None)  # type: ignore[arg-type]

    assert client.sent[-1] == (
        "queue_status",
        {"sessionId": "s1", "type": "queue_status", "status": "RUNNING"},
    )


async def test_rejection_body_reaches_the_desktop_verbatim() -> None:
    """A refusal's own body (code/message/traceId) is forwarded as the gateway sent it."""
    from chrys.service.aixcoding.llm_queue import QueueStatus as ServiceQueueStatus

    status = ServiceQueueStatus(
        position=-1,
        queue_size=0,
        rejected="QUEUE_TIMEOUT",
        reject_message="排队等待超时",
        trace_id="trace-1",
        raw={"code": "QUEUE_TIMEOUT", "message": "排队等待超时", "traceId": "trace-1"},
    )

    from chrys.app.aixcoding.acp.queue_notify import queue_status_payload

    class _Server:
        pass

    payload = queue_status_payload(_Server(), "s1", _gateway_event(status, request_id="rid-1"))

    assert payload == {
        "sessionId": "s1",
        "requestId": "rid-1",
        "code": "QUEUE_TIMEOUT",
        "message": "排队等待超时",
        "traceId": "trace-1",
        "status": "QUEUE_TIMEOUT",
    }


async def _queued_stream() -> None:
    """Two heartbeats on one position, then a new position, then the release: what a queue wait looks like."""
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    async def chunks() -> AsyncIterator[Any]:
        yield _queue_chunk(2, 5)
        yield _queue_chunk(2, 5)
        yield _queue_chunk(1, 4)
        yield _data_chunk("hi")

    _ = [chunk async for chunk in guard_queue_frames(chunks())]


async def test_every_queue_frame_is_kept_in_the_detail_file_at_info(
    detail_records: list[logging.LogRecord],
) -> None:
    """A queue wait reads back from ``aixcoding.detail.log`` frame by frame, repeated heartbeats included."""
    await _queued_stream()

    kept = [record.getMessage() for record in detail_records if record.levelno == logging.INFO]
    assert sum("网关排队帧（解析后）" in message for message in kept) == 1
    assert sum("网关排队心跳：position=2 queueSize=5（第 2 帧）" in message for message in kept) == 1
    assert sum("网关排队心跳：position=1 queueSize=4（第 3 帧）" in message for message in kept) == 1
    assert sum("网关排队等待" in message for message in kept) == 1


async def test_a_new_position_is_logged_and_a_repeated_one_stays_quiet(caplog: pytest.LogCaptureFixture) -> None:
    """The module logger says each position once: a heartbeat that repeats it would only be noise."""
    caplog.set_level(logging.DEBUG, logger="chrys.service.aixcoding.llm_queue.queue_frames")

    await _queued_stream()

    positions = [
        (record.levelno, record.getMessage())
        for record in caplog.records
        if record.getMessage().startswith("网关排队：position=")
    ]
    assert positions == [
        (logging.INFO, "网关排队：position=2 queueSize=5"),
        (logging.INFO, "网关排队：position=1 queueSize=4"),
    ]
    repeated = [record.levelno for record in caplog.records if record.getMessage().startswith("网关排队心跳：")]
    assert repeated == [logging.DEBUG]


async def test_queue_transitions_reach_the_user_log() -> None:
    """The user's log volume says, in plain words, that the request queued, moved and was let through."""
    with _captured("aixcoding.llm_queue") as records:
        await _queued_stream()

    messages = [record.getMessage() for record in records]
    assert messages[:2] == ["模型请求量大，排队约 2 人（队列共 5 人）", "模型请求量大，排队约 1 人（队列共 4 人）"]
    assert len(messages) == 3
    assert messages[2].startswith("模型排队已放行，等待 ")


async def test_queue_refusal_reaches_the_user_log() -> None:
    """A refusal and a cancelled wait are each one plain line; the gateway's own message is quoted."""
    from chrys.foundation.errors import ProviderResponseError
    from chrys.service.aixcoding.llm_queue import guard_queue_frames

    with _captured("aixcoding.llm_queue") as records:
        for code in ("QUEUE_TIMEOUT", "QUEUE_CANCELLED"):
            with pytest.raises(ProviderResponseError):
                async for _ in guard_queue_frames(_failing(_api_error(code))):
                    pass

    assert [record.getMessage() for record in records] == [
        "模型排队被拒绝（QUEUE_TIMEOUT）：gateway rejected the request",
        "模型排队已取消",
    ]
