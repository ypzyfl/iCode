# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Observe the gateway's out-of-band HTTP errors without changing any of them.

An out-of-band failure never travels as an in-band error frame: the gateway
answers a non-streaming or a rejected request with a real 4xx/5xx HTTP status
whose body is its JSON contract — contract B (``JsonResult`` with
``success=false`` and a numeric unified ``code``) or contract A (an ``error``
object carrying a string errCode). The OpenAI SDK turns those into
``APIStatusError``s that the stock classifier sorts by HTTP status alone; no
gateway-specific trace of them reaches the detail volume today. This module
closes that gap for the record only: the observer logs what it recognises to
``aixcoding.detail.gateway_status`` and always returns ``None``, so the
framework keeps the body and the classification exactly as they were.

Structured fields are best-effort by the gateway's own design: contract B
never carries an errCode or a traceId (the gateway keeps those server-side),
so their slots log ``None`` there, while contract A's ``error`` object may
name both. A compressed response skips body observation entirely; the
framework's passthrough record (``unsupported_content_encoding``) is the
durable trace for that case.

Design and evidence: ``aixcoding/docs/batches/llm-status-code-adaptation/design.md``.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from .codes import KNOWN_ERR_CODES

_detail_logger = logging.getLogger("aixcoding.detail.gateway_status")
"""File-only technical channel (ADR-0017): reaches a file on every surface, at
DETAIL level. Technical events stay out of the main volume."""

# Same bound as the in-band translator's message preview: enough to identify a
# failure in the detail log, never a whole body.
_MAX_LOGGED_MESSAGE = 500
_MIN_STATUS = 100
_MAX_STATUS = 599


class OutbandGatewayObserver:
    """An HTTP policy that only logs the gateway's out-of-band 4xx/5xx bodies.

    ``before_response_body`` returns ``None`` — the framework treats the
    response as untouched — and swallows its own mistakes into a detail debug
    record (R9 degradation): observation must never change a model call.
    ``before_sse_event`` is deliberately present but empty: in-band stream
    errors are already logged by the queue guard's translator, and without it
    the framework would log a handler-mismatch record for every SSE stream.
    The request and header stages are declared empty too (the ``HttpPolicy``
    protocol types every stage, and explicit no-ops say "observed, not
    acted on" better than absent methods).
    """

    async def before_request(self, context: Any, headers: httpx.Headers, body: bytes) -> None:
        """Observe nothing: requests are none of this observer's business."""

    async def before_response(self, context: Any, status_code: int, headers: httpx.Headers) -> None:
        """Observe nothing: headers alone cannot identify the gateway."""

    async def before_response_body(self, context: Any, status_code: int, headers: httpx.Headers, body: bytes) -> None:
        """Log a recognised gateway body; never touch the response."""
        try:
            failure = _gateway_failure_of(status_code, body) if status_code >= 400 else None
            if failure is None:
                return
            _detail_logger.warning(
                "网关带外错误：status=%s errCode=%s traceId=%s message=%s provider=%s model=%s attempt=%s",
                status_code,
                failure["err_code"],
                failure["trace_id"],
                failure["message"],
                context.provider,
                context.model,
                context.request_attempt_id,
            )
        except Exception:
            _detail_logger.debug("网关带外观察失败，响应保持原样", exc_info=True)

    async def before_sse_event(self, context: Any, status_code: int, headers: httpx.Headers, event: bytes) -> None:
        """Observe nothing: in-band stream errors belong to the queue guard."""


def _gateway_failure_of(status_code: int, body: bytes) -> dict[str, Any] | None:
    """The gateway identity of an out-of-band error body, or ``None``.

    Contract B (``JsonResult``): ``success`` strictly false plus a numeric
    unified ``code`` in the HTTP range. Contract A (an ``error`` object): its
    ``code`` names a known errCode. Anything else — another provider's
    envelope, a proxy page, garbage — stays unlogged.
    """
    try:
        parsed = json.loads(body)
    except ValueError:
        return None
    if not isinstance(parsed, dict):
        return None
    success = parsed.get("success")
    code = parsed.get("code")
    if success is False and type(code) is int and _MIN_STATUS <= code <= _MAX_STATUS:
        message = parsed.get("message")
        return {
            "err_code": None,
            "trace_id": None,
            "message": message if isinstance(message, str) and message else f"网关请求失败（{code}）",
        }
    error = parsed.get("error")
    if isinstance(error, dict):
        err_code = error.get("code")
        if isinstance(err_code, str) and err_code in KNOWN_ERR_CODES:
            message = error.get("message")
            trace_id = error.get("traceId")
            return {
                "err_code": err_code,
                "trace_id": trace_id if isinstance(trace_id, str) and trace_id else None,
                "message": (message if isinstance(message, str) and message else f"网关请求失败（{err_code}）"),
            }
    return None
