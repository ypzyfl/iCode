# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Gateway queue frames and the gateway's unified failures inside a Chat Completions stream.

The in-house gateway answers a queued request with SSE *named* events that the
OpenAI SDK parses as ordinary chunks: ``event:queue_status`` arrives with
``choices`` null and the position in the chunk's extra fields, and
``event:queue_rejected`` arrives as a bare ``openai.APIError`` carrying the
gateway's error body. The same is true of the gateway's unified ``stream_error``
end frame, whose error body names a numeric status and an errCode. Neither is a
completion chunk for the caller:

* a position frame is not an answer — yielding it fails the stream as an
  invalid event — and the gateway's periodic position heartbeat is what keeps
  a queued connection open, so absorbing a frame also restarts the stall
  watchdog's idle timer. The release frame (``{"status":"RUNNING"}``,
  llm-status-code-adaptation) is absorbed the same way and announces the
  release to the frontends at once, before the first data chunk.
* the gateway's failures translate through
  ``gateway_status.translate_gateway_failure`` first (AIxCoding
  llm-status-code-adaptation): every errCode of its unified status-code spec
  becomes a ``ProviderResponseError`` with the mapped kind and retry decision —
  a full queue (``QUEUE_FULL``) stays retryable, the terminal queue rejections
  (``QUEUE_TIMEOUT`` / ``QUEUE_CANCELLED``) do not — and anything that is not
  a gateway failure is re-raised unchanged. A retried request that queues
  again announces itself through these same queue frames, so the frontends
  swap their retry notice for the queue position (design:
  llm-status-code-adaptation). Received means pushed (design v1.9 A3): a
  ``QUEUE_FULL`` refusal announces itself to the frontends too, before the
  raise hands the call to the wire retry lane, so a client that renders no
  retry notice still sees the queue state instead of a silent window. The
  timeline lines name the local moment each frame was received
  (:func:`queue_timestamp`, v1.9) so the ACP forward side's stamps can be
  joined against them.

Known diagnostic gap: a stream that carries only position frames and then ends
makes the caller report "ended without any events", because absorbed frames set
no data-chunk flag. The guard logs that case itself.

Design and evidence: ``aixcoding/docs/batches/model-queue-client/design.md``.
"""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final

from chrys.foundation.errors import ProviderResponseError
from chrys.kernel import report_wire_progress
from chrys.service.aixcoding.gateway_status import translate_gateway_failure

if TYPE_CHECKING:
    from openai.types.chat import ChatCompletionChunk

logger = logging.getLogger(__name__)
_detail_logger = logging.getLogger("aixcoding.detail.llm_queue")
"""File-only technical channel (ADR-0017): unlike the module logger, it reaches
a file on every surface (CLI, TUI and ACP), at DETAIL level."""

TERMINAL_QUEUE_CODES: Final = frozenset({"QUEUE_TIMEOUT", "QUEUE_CANCELLED"})
"""Gateway queue rejection codes that a later attempt cannot fix."""

_QUEUE_STATUS_FIELDS: Final = ("position", "queueSize")
_QUEUE_RELEASE_FIELD: Final = "status"
_QUEUE_RELEASE_VALUE: Final = "RUNNING"


@dataclass(frozen=True, slots=True)
class QueueStatus:
    """One gateway queue report: a position while waiting, or the terminal rejection.

    ``position == RELEASED_POSITION`` says the queue let this request through:
    the gateway's explicit release frame (``{"status":"RUNNING"}``) or the
    first data chunk arrived, so a frontend showing a queue note must drop it
    (the turn may still wait later, for reasons that are not the queue).
    ``request_id`` names the request the gateway queued (the per-attempt
    ``Chrys-Request-Attempt-Id``); the guard leaves it ``None`` and the tracker
    fills it before the status reaches a frontend (design v1.4). ``rejected``
    names the queue's terminal refusal instead (design v1.6): the guard emits
    one such status before raising the translated error, carrying the
    gateway's own ``message`` and ``traceId`` for diagnostics. A rejection
    keeps ``position == RELEASED_POSITION`` so every frontend's release
    handling also clears its queue note.

    ``raw`` carries the gateway's own frame body verbatim (AIxCoding
    llm-status-code-adaptation): the desktop wire contract forwards it
    unchanged, so the desktop renders the server's wording itself and no
    local Chinese phase mapping exists any more. ``None`` on statuses built
    without a frame body (the tracker's release and the translated
    rejections that carry no body dict).
    """

    position: int
    queue_size: int
    request_id: str | None = None
    rejected: str | None = None
    reject_message: str | None = None
    trace_id: str | None = None
    raw: dict[str, Any] | None = None


RELEASED_POSITION: Final = -1
"""The position reported once, when the first data chunk ends the queue wait."""


def queue_timestamp() -> str:
    """The local wall-clock stamp the queue timeline lines carry (design v1.9).

    ISO-8601 with the local offset at millisecond precision, e.g.
    ``2026-12-03T15:04:05.123+08:00`` — the same clock ``logging``'s asctime
    reads, so a line's explicit stamp and its file-line time agree. The
    gateway's frames carry no time of their own, so this is the moment iCode
    received (or, on the forward side, sent) the frame.
    """
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def queue_position(chunk: object) -> QueueStatus | None:
    """The queue position *chunk* reports, or ``None`` when it is a data chunk.

    The gateway's position frame is recognised by the current gateway contract:
    ``choices`` null, no completion fields, and both integer position fields in
    the chunk's extra fields. The release frame is recognised too
    (llm-status-code-adaptation): ``choices`` null, no completion fields, and
    ``status == "RUNNING"`` in the extra fields without any position fields —
    the gateway's explicit end-of-queue signal, sent once before the data
    chunks flow. Anything else stays a data chunk, so a contract change fails
    the stream loudly instead of silently dropping usage. A frame that
    *carries* queue fields but still fails the contract is reported, because
    the stream will then fail as an invalid response with no other clue.
    """
    choices = getattr(chunk, "choices", None)
    extra = getattr(chunk, "model_extra", None)
    if choices is not None:
        if isinstance(extra, dict) and any(field in extra for field in _QUEUE_STATUS_FIELDS):
            _log_unrecognised_queue_frame(chunk)
        return None
    if not isinstance(extra, dict):
        return None
    if (
        extra.get(_QUEUE_RELEASE_FIELD) == _QUEUE_RELEASE_VALUE
        and not any(field in extra for field in _QUEUE_STATUS_FIELDS)
        and getattr(chunk, "id", None) is None
        and getattr(chunk, "usage", None) is None
    ):
        # The gateway's release frame ({"status":"RUNNING"}): the queue ended,
        # the data chunks follow. Kept strict — only the status field beside
        # the queue fields' absence — so a shaped change logs, not drops.
        return QueueStatus(position=RELEASED_POSITION, queue_size=0, raw=dict(extra))
    queue_fields_present = any(field in extra for field in _QUEUE_STATUS_FIELDS)
    if not queue_fields_present:
        return None
    position = extra.get(_QUEUE_STATUS_FIELDS[0])
    queue_size = extra.get(_QUEUE_STATUS_FIELDS[1])
    if (
        type(position) is not int
        or type(queue_size) is not int
        or getattr(chunk, "id", None) is not None
        or getattr(chunk, "usage", None) is not None
    ):
        _log_unrecognised_queue_frame(chunk)
        return None
    return QueueStatus(position=position, queue_size=queue_size, raw=dict(extra))


def _log_unrecognised_queue_frame(chunk: object) -> None:
    """Report a queue-shaped chunk the contract does not accept, without its text.

    Only field names, their shapes and the queue numbers are logged: a data
    chunk's ``choices`` can carry answer text, so its shape replaces its value.
    """
    choices = getattr(chunk, "choices", None)
    extra = getattr(chunk, "model_extra", None)
    position = extra.get(_QUEUE_STATUS_FIELDS[0]) if isinstance(extra, dict) else None
    queue_size = extra.get(_QUEUE_STATUS_FIELDS[1]) if isinstance(extra, dict) else None
    logger.warning(
        "无法识别的网关排队帧：choices=%s id=%r usage=%r position=%r queueSize=%r model_extra=%s；"
        "该帧不符合契约时，流将以 invalid response 失败",
        _choice_shape(choices),
        getattr(chunk, "id", None),
        getattr(chunk, "usage", None),
        position,
        queue_size,
        _preview(extra),
    )
    _detail_logger.warning(
        "无法识别的网关排队帧：choices=%s id=%r usage=%r position=%r queueSize=%r model_extra=%s",
        _choice_shape(choices),
        getattr(chunk, "id", None),
        getattr(chunk, "usage", None),
        position,
        queue_size,
        _preview(extra),
    )


def _choice_shape(choices: object) -> str:
    """The shape of ``choices`` without its values (a data chunk carries answer text)."""
    if choices is None:
        return "null"
    if isinstance(choices, list):
        return f"list[{len(choices)}]"
    return type(choices).__name__


def _chunk_summary(chunk: object) -> str:
    """The SDK-parsed frame as the client sees it, bounded and without answer text."""
    return _preview(
        {
            "id": getattr(chunk, "id", None),
            "choices": _choice_shape(getattr(chunk, "choices", None)),
            "usage": getattr(chunk, "usage", None),
            "model_extra": getattr(chunk, "model_extra", None),
        }
    )


def _exception_summary(exc: BaseException) -> str:
    """The parsed gateway rejection: code, message, body and exception type."""
    return _preview(
        {
            "type": type(exc).__name__,
            "status_code": getattr(exc, "status_code", None),
            "code": _string_field(exc, "code"),
            "message": _string_field(exc, "message"),
            "body": getattr(exc, "body", None),
        }
    )


def _preview(value: object, limit: int = 500) -> str:
    """A bounded ``repr``: enough to identify a frame, never a whole stream."""
    text = repr(value)
    return text if len(text) <= limit else f"{text[:limit]}…"


async def guard_queue_frames(
    chunks: AsyncIterator[ChatCompletionChunk],
    *,
    on_status: Callable[[QueueStatus], Awaitable[None]] | None = None,
) -> AsyncIterator[ChatCompletionChunk]:
    """Yield the provider's chunks, absorbing the gateway's queue frames.

    A position frame is absorbed after restarting the enclosing stall watchdog;
    a gateway failure (its queue rejections and its unified ``stream_error``
    frame alike) translates through :func:`translate_gateway_failure` — a full
    queue stays retryable, a terminal queue rejection does not, and the
    translated error carries the gateway's own message. Everything that is not
    a gateway failure passes through untouched.

    ``on_status`` receives every absorbed position; it runs after the watchdog
    is restarted so a slow frontend never eats the stall budget, and its
    failure is logged rather than allowed to break the stream.
    """
    iterator = chunks.__aiter__()
    absorbed = 0
    forwarded = 0
    released = False
    queued_at: float | None = None
    while True:
        try:
            chunk = await anext(iterator)
        except StopAsyncIteration:
            if absorbed and not forwarded:
                message = "网关发送了 %d 个排队帧但没有数据帧，流在没有回答的情况下结束"
                logger.info(message, absorbed)
                _detail_logger.info(message, absorbed)
            return
        except Exception as exc:
            body = _body_dict(exc)
            # AIxCoding gateway status: unified gateway failures translate first (src/chrys/service/aixcoding/gateway_status)
            gateway = translate_gateway_failure(exc)
            if gateway is not None:
                if gateway.code == "QUEUE_TIMEOUT":
                    # The frontends learn the refusal before the error ends the turn;
                    # a user-cancelled request (QUEUE_CANCELLED) needs no notice.
                    await _notify(
                        on_status,
                        QueueStatus(
                            position=RELEASED_POSITION,
                            queue_size=0,
                            rejected=gateway.code,
                            reject_message=_string_field(exc, "message"),
                            trace_id=_trace_id(exc),
                            raw=body,
                        ),
                    )
                if gateway.code == "QUEUE_FULL":
                    # Received means pushed (owner decision 2026-12-03, design v1.9
                    # A3): the wire lane backs off next, and a frontend that shows
                    # no retry notice would otherwise sit silent for the whole
                    # window. Same shape as the QUEUE_TIMEOUT notice; every
                    # attempt's refusal goes out (the ACP rejection branch never
                    # dedupes), and a user-cancelled request stays unnotified.
                    await _notify(
                        on_status,
                        QueueStatus(
                            position=RELEASED_POSITION,
                            queue_size=0,
                            rejected=gateway.code,
                            reject_message=_string_field(exc, "message"),
                            trace_id=_trace_id(exc),
                            raw=body,
                        ),
                    )
                    _detail_logger.info(
                        "网关队列已满（QUEUE_FULL），交由 wire 重试通道退避；响应解析：%s",
                        _exception_summary(exc),
                    )
                else:
                    message = "网关统一状态码失败：code=%s retryable=%s"
                    logger.info(message, gateway.code, gateway.retryable)
                    _detail_logger.info(
                        "网关统一状态码失败：code=%s retryable=%s，响应解析：%s",
                        gateway.code,
                        gateway.retryable,
                        _exception_summary(exc),
                    )
                raise gateway from exc
            terminal = terminal_queue_rejection(exc)
            if terminal is None:
                if _string_field(exc, "code") == "QUEUE_FULL":
                    _detail_logger.info(
                        "网关队列已满（QUEUE_FULL），交由 wire 重试通道退避；响应解析：%s",
                        _exception_summary(exc),
                    )
                raise
            if terminal.code == "QUEUE_TIMEOUT":
                # The frontends learn the refusal before the error ends the turn;
                # a user-cancelled request (QUEUE_CANCELLED) needs no notice.
                await _notify(
                    on_status,
                    QueueStatus(
                        position=RELEASED_POSITION,
                        queue_size=0,
                        rejected=terminal.code,
                        reject_message=_string_field(exc, "message"),
                        trace_id=_trace_id(exc),
                        raw=body,
                    ),
                )
            message = "网关拒绝排队请求：code=%s retryable=False"
            logger.info(message, terminal.code)
            _detail_logger.info(
                "网关拒绝排队请求：code=%s retryable=False，响应解析：%s",
                terminal.code,
                _exception_summary(exc),
            )
            raise terminal from exc
        status = queue_position(chunk)
        if status is None:
            if absorbed and not forwarded and not released:
                # The queue let this request through: tell the frontends once.
                released = True
                message = "网关已放行排队请求（此前收到 %d 个排队帧）"
                logger.info(message, absorbed)
                if queued_at is not None:
                    _detail_logger.info("网关排队等待 %.1f 秒后放行", time.monotonic() - queued_at)
                _detail_logger.debug("排队放行后收到首个数据帧：%s", _chunk_summary(chunk))
                await _notify(on_status, QueueStatus(position=RELEASED_POSITION, queue_size=0))
            forwarded += 1
            yield chunk
            continue
        absorbed += 1
        if status.position == RELEASED_POSITION:
            # The gateway's explicit release frame ({"status":"RUNNING"}): the
            # same notice the first data chunk gives, only earlier — the queue
            # note drops on the release signal, before the answer starts
            # (owner decision: opening-assessment option B). Announced once;
            # the data chunks that follow re-check the flag.
            if not released:
                released = True
                message = "网关已放行排队请求（RUNNING 放行帧，此前收到 %d 个排队帧）"
                logger.info(message, absorbed - 1)
                if queued_at is not None:
                    _detail_logger.info("网关排队等待 %.1f 秒后放行（RUNNING 帧）", time.monotonic() - queued_at)
                _detail_logger.debug("网关放行帧（解析后）：%s", _chunk_summary(chunk))
                report_wire_progress()
                await _notify(on_status, status)
            else:
                _detail_logger.debug("网关重复放行帧已忽略：%s", _chunk_summary(chunk))
            continue
        if absorbed == 1:
            queued_at = time.monotonic()
            logger.info("网关排队：position=%d queueSize=%d", status.position, status.queue_size)
            _detail_logger.info("网关排队帧（解析后）：%s", _chunk_summary(chunk))
        else:
            _detail_logger.debug(
                "网关排队心跳：position=%d queueSize=%d（第 %d 帧，接收时间=%s），解析后：%s",
                status.position,
                status.queue_size,
                absorbed,
                queue_timestamp(),
                _chunk_summary(chunk),
            )
        report_wire_progress()
        await _notify(on_status, status)


async def _notify(
    on_status: Callable[[QueueStatus], Awaitable[None]] | None,
    status: QueueStatus,
) -> None:
    """Hand one status to the frontend; a broken frontend never breaks the stream."""
    if on_status is None:
        return
    try:
        await on_status(status)
    except Exception:
        message = "排队状态回调失败，前端将看不到本次排队更新"
        logger.warning(message, exc_info=True)
        _detail_logger.warning(message, exc_info=True)


def terminal_queue_rejection(exc: BaseException) -> ProviderResponseError | None:
    """The translated failure for a terminal queue rejection, else ``None``."""
    code = _string_field(exc, "code")
    if code not in TERMINAL_QUEUE_CODES:
        return None
    message = _string_field(exc, "message") or f"网关排队拒绝了该请求（{code}）"
    return ProviderResponseError(code, message, retryable=False)


def _string_field(exc: BaseException, name: str) -> str | None:
    try:
        value = getattr(exc, name, None)
    except Exception:
        return None
    return value if isinstance(value, str) else None


def _body_dict(exc: BaseException) -> dict[str, Any] | None:
    """The gateway's own body dict an exception carries, for verbatim forwarding."""
    body = getattr(exc, "body", None)
    return body if isinstance(body, dict) else None


def _trace_id(exc: BaseException) -> str | None:
    """The gateway rejection body's ``traceId``, when the exception carries the body."""
    body = getattr(exc, "body", None)
    if not isinstance(body, dict):
        return None
    value = body.get("traceId")
    return value if isinstance(value, str) and value else None
