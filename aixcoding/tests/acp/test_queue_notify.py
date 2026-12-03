# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The ACP ``queue_status`` payload forwards the gateway's frame verbatim.

The desktop wire contract (llm-status-code-adaptation): the server's own
``status`` values and fields reach the client unchanged — no local Chinese
phase mapping — with only ``sessionId``/``requestId`` added for routing.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any


class _Server:
    """The dedupe state keys on the server instance (weakly); identity suffices."""


def _event(**overrides: Any) -> Any:
    fields: dict[str, Any] = {
        "position": 2,
        "queue_size": 5,
        "request_id": "req-1",
        "rejected": None,
        "reject_message": None,
        "trace_id": None,
        "raw": {"status": "QUEUED", "position": 2, "queueSize": 5},
    }
    fields.update(overrides)
    return SimpleNamespace(**fields)


def test_queued_frame_is_forwarded_verbatim() -> None:
    """The gateway's body spreads as-is after the routing fields."""
    from chrys.app.aixcoding.acp.queue_notify import queue_status_payload

    payload = queue_status_payload(_Server(), "s1", _event())

    assert payload == {
        "sessionId": "s1",
        "requestId": "req-1",
        "status": "QUEUED",
        "position": 2,
        "queueSize": 5,
    }


def test_repeated_position_is_suppressed_until_confirmed() -> None:
    """A heartbeat repeat sends nothing; a confirmed landing arms the suppression."""
    from chrys.app.aixcoding.acp.queue_notify import confirm_queue_status, queue_status_payload

    server = _Server()
    event = _event()
    assert queue_status_payload(server, "s1", event) is not None
    confirm_queue_status(server, "s1", event)
    assert queue_status_payload(server, "s1", event) is None


def test_release_frame_is_announced_once_and_clears_the_queue_view() -> None:
    """``{"status":"RUNNING"}`` passes once, then a repeat position announces again."""
    from chrys.app.aixcoding.acp.queue_notify import confirm_queue_status, queue_status_payload

    server = _Server()
    queued = _event()
    assert queue_status_payload(server, "s1", queued) is not None
    confirm_queue_status(server, "s1", queued)

    release = _event(position=-1, queue_size=0, raw={"status": "RUNNING"})
    assert queue_status_payload(server, "s1", release) == {
        "sessionId": "s1",
        "requestId": "req-1",
        "status": "RUNNING",
    }
    # The release dropped the session's entry: the next queue view announces afresh.
    assert queue_status_payload(server, "s1", _event(raw={"status": "QUEUED", "position": 3, "queueSize": 4})) == {
        "sessionId": "s1",
        "requestId": "req-1",
        "status": "QUEUED",
        "position": 3,
        "queueSize": 4,
    }


def test_rejection_forwards_the_gateway_body_verbatim() -> None:
    """The rejection body spreads unchanged; only the routing fields join it."""
    from chrys.app.aixcoding.acp.queue_notify import queue_status_payload

    event = _event(
        position=-1,
        queue_size=0,
        rejected="QUEUE_TIMEOUT",
        reject_message="排队超时",
        trace_id="trace-1",
        raw={"code": "QUEUE_TIMEOUT", "message": "排队超时", "traceId": "trace-1"},
    )
    payload = queue_status_payload(_Server(), "s1", event)

    assert payload == {
        "sessionId": "s1",
        "requestId": "req-1",
        "code": "QUEUE_TIMEOUT",
        "message": "排队超时",
        "traceId": "trace-1",
        # The one uniform phase key, filled from the errCode when the gateway
        # body names none.
        "status": "QUEUE_TIMEOUT",
    }


def test_rejection_without_a_body_keeps_a_readable_fallback() -> None:
    """No raw body: the known fields still reach the desktop in the server's vocabulary."""
    from chrys.app.aixcoding.acp.queue_notify import queue_status_payload

    event = _event(
        position=-1,
        queue_size=0,
        rejected="QUEUE_TIMEOUT",
        reject_message="排队超时",
        trace_id="trace-1",
        raw=None,
    )
    payload = queue_status_payload(_Server(), "s1", event)

    assert payload == {
        "sessionId": "s1",
        "requestId": "req-1",
        "status": "QUEUE_TIMEOUT",
        "message": "排队超时",
        "traceId": "trace-1",
    }


def test_queue_full_rejection_is_sent_undeduped() -> None:
    """Every attempt's QUEUE_FULL refusal passes: a repeated refusal is a fresh fact."""
    from chrys.app.aixcoding.acp.queue_notify import confirm_queue_status, queue_status_payload

    server = _Server()
    event = _event(
        position=-1,
        queue_size=0,
        rejected="QUEUE_FULL",
        reject_message="模型排队已满，请稍后重试",
        trace_id="trace-1",
        raw={"code": "QUEUE_FULL", "message": "模型排队已满，请稍后重试", "traceId": "trace-1"},
    )

    for _ in range(2):
        payload = queue_status_payload(server, "s1", event)
        assert payload is not None
        assert payload["status"] == "QUEUE_FULL"
        # A refusal ends any queued view, so a later position announces afresh.
        confirm_queue_status(server, "s1", event)
