# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""ACP queue-status notification: per-session dedupe for ``queue_status``.

The dedupe and the payload decision live here so ``app/acp/server.py`` keeps a
small hook that still owns the literal ``ext_notification`` call (the upstream
capability pin test scans the server module for the notification literals it
declares). The state is keyed by the server instance (weakly, so closed servers
do not leak entries) and by session within it; within a session a
``(request_id, position)`` pair is announced once — the gateway's heartbeat
repeats a position, while a *new* request landing on the same position must be
announced, because its id is now the live one (design v1.4 D2). A
``TurnStarted`` must reset the session's entry, or an interrupted queued turn
swallows the next turn's first notification when the position repeats (PR #151
review finding). ``requestId`` is omitted when unknown, and a rejection is
terminal — it passes once and is not deduped. On the wire the method name is
``_queue_status``: the Python ACP SDK prepends the underscore.

Verbatim passthrough (llm-status-code-adaptation, owner decision): the
gateway's own frame body goes to the desktop unchanged — the ``status`` values
stay the server's (``QUEUED`` / ``RUNNING`` / its rejection body's fields) and
no local Chinese phase mapping exists any more. The payload adds only the
routing fields the gateway does not send: ``sessionId`` (always) and
``requestId`` (when a tracker armed the request); the gateway's own fields
spread after them and win. When an event carries no raw body (a release the
tracker built, or an older producer), the receiver keeps a fallback shape with
the same ``status`` vocabulary the server uses.

Design: ``aixcoding/docs/batches/model-queue-progress/design.md`` (v1.3 C, v1.4
to v1.7); verbatim contract: ``aixcoding/docs/batches/llm-status-code-adaptation``.
Every notification that actually lands is stamped with the wire-landed local
time (v1.9, ``confirm_queue_status``): the stamp goes to the same detail volume
the reception side uses, so one file holds the whole recv→forward timeline.
"""

from __future__ import annotations

import logging
from typing import Any, Final
from weakref import WeakKeyDictionary

from chrys.service.aixcoding.gateway_status.translate import unified_code_of_body
from chrys.service.aixcoding.llm_queue.queue_frames import queue_timestamp

_detail_logger = logging.getLogger("aixcoding.detail.llm_queue")
"""File-only technical channel (ADR-0017): the same volume the queue frames'
reception lines write, so the recv→forward timeline greps from one file."""

_STATUS_QUEUED: Final = "QUEUED"
_STATUS_RELEASED: Final = "RUNNING"

_STATES: WeakKeyDictionary[Any, dict[str, tuple[str | None, int]]] = WeakKeyDictionary()
"""Per-server dedupe of the last notified (request_id, position), keyed by session id."""


def reset_queue_session(server: Any, session_key: str) -> None:
    """Drop the dedupe entry for *session_key*: a new turn began on *server*."""
    states = _STATES.get(server)
    if states is not None:
        states.pop(session_key, None)


def queue_status_payload(server: Any, session_key: str, event: Any) -> dict[str, Any] | None:
    """The ``queue_status`` payload to send now, or ``None`` to send nothing.

    *event* is the kernel ``GatewayQueueStatus`` (read duck-typed, so this
    module stays decoupled from the kernel tier). The gateway's raw frame body
    (``event.raw``) is forwarded verbatim; ``sessionId``/``requestId`` go in
    front, the server's own fields spread after and win. A rejection is
    terminal and announced once — it also ends any queued view, so the
    session's dedupe entry is dropped. A release (negative position) is the
    same drop, announced once. Otherwise a repeated ``(request_id, position)``
    pair is suppressed — the gateway's heartbeat repeats a position, and a new
    request on the same position is a fresh fact. ``requestId`` is omitted
    when unknown (no tracker armed the request). The caller confirms a landed
    position notification with :func:`confirm_queue_status`, so a failed send
    retries.
    """
    states = _STATES.setdefault(server, {})
    raw = event.raw if isinstance(event.raw, dict) else None
    payload: dict[str, Any] = {"sessionId": session_key}
    if event.request_id:
        payload["requestId"] = event.request_id
    if raw is not None:
        payload.update(raw)
    if event.rejected is not None:
        # The queue finally refused this turn: pass it through, undeduped.
        states.pop(session_key, None)
        # One uniform phase key across the three phases: when the gateway's
        # own body names no ``status`` (its rejections travel as ``code``),
        # the errCode fills it, so the client reads one field to route on.
        payload.setdefault("status", event.rejected)
        unified_code = unified_code_of_body(raw)
        if unified_code is not None:
            payload["errorCode"] = unified_code
        if raw is None:
            # No gateway body to forward: keep the rejection fields readable.
            if event.reject_message:
                payload["message"] = event.reject_message
            if event.trace_id:
                payload["traceId"] = event.trace_id
        return payload
    if event.position < 0:
        # The queue let the request through: tell the client once, per session.
        states.pop(session_key, None)
        payload.setdefault("status", _STATUS_RELEASED)
        return payload
    if states.get(session_key) == (event.request_id, event.position):
        return None
    if raw is None:
        payload["status"] = _STATUS_QUEUED
        payload["position"] = event.position
        payload["queueSize"] = event.queue_size
    return payload


def confirm_queue_status(server: Any, session_key: str, event: Any) -> None:
    """Record a landed position notification: a failed send must retry."""
    # Landed means stamped (design v1.9): the caller runs this only after the
    # ``ext_notification`` await succeeded, so this is the wire-landed time —
    # a suppressed (deduped) frame sends nothing and is never confirmed, so it
    # never gets a stamp.
    _detail_logger.info(
        # Full-width punctuation is this module's established Chinese log style;
        # the exemption stays line-level (same as kernel/aixcoding/queue_progress.py).
        "queue_status 已转发：sessionId=%s requestId=%s status=%s position=%d（转发时间=%s）",  # noqa: RUF001
        session_key,
        event.request_id,
        event.rejected if event.rejected is not None else (_STATUS_RELEASED if event.position < 0 else _STATUS_QUEUED),
        event.position,
        queue_timestamp(),
    )
    states = _STATES.get(server)
    if states is not None and event.position >= 0 and event.rejected is None:
        states[session_key] = (event.request_id, event.position)
