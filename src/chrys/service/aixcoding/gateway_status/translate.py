# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Recognise the gateway's unified failures and translate them for the classifier.

The OpenAI SDK raises any in-band SSE event whose data carries an ``error`` key
as a bare ``APIError`` whose ``body`` is that error object — the shape of the
gateway's ``stream_error`` end frame and of its queue rejections alike. The
guard asks this module first: a recognised body becomes a
:class:`~chrys.foundation.errors.ProviderResponseError` with the mapping's
kind and retry decision and the gateway's own Chinese message, carrying a
:class:`GatewayFailure` for ``failure_facts`` and the ACP wire.

Anything that does not read as a gateway failure returns ``None`` and the
caller keeps its existing path; this function never raises (R9 degradation).
"""

from __future__ import annotations

import logging
from typing import Any

from chrys.foundation.errors import ProviderResponseError

from .carrier import GatewayFailure, attach
from .codes import KNOWN_ERR_CODES, verdict_for

_detail_logger = logging.getLogger("aixcoding.detail.gateway_status")
"""File-only technical channel (ADR-0017): reaches a file on every surface, at
DETAIL level. Technical events stay out of the main volume."""

# Same bound as the queue guard's frame preview: enough to identify a failure
# in the detail log, never a whole body.
_MAX_LOGGED_MESSAGE = 500
_MIN_STATUS = 100
_MAX_STATUS = 599


def translate_gateway_failure(exc: BaseException) -> ProviderResponseError | None:
    """The translated gateway failure for *exc*, or ``None`` when it is not one.

    A body qualifies when it names an ``err_code`` (the unified ``stream_error``
    frame's field) or a ``code`` string from the known errCode family (the
    queue rejections' shape). A numeric-only ``code`` alone is never enough:
    other providers send those in-band, and this translation must stay
    gateway-scoped.
    """
    try:
        body = getattr(exc, "body", None)
        if not isinstance(body, dict):
            return None
        err_code = _err_code_of(body)
        if err_code is None:
            return None
        status = _status_of(body)
        verdict = verdict_for(err_code, status)
        message = _message_of(body, err_code)
        failure = GatewayFailure(status=verdict.status, err_code=err_code, trace_id=_trace_of(body))
        error = ProviderResponseError(err_code, message, retryable=verdict.retryable, kind=verdict.kind)
        attach(error, failure)
        _detail_logger.warning(
            "网关统一状态码失败：status=%s errCode=%s traceId=%s message=%s",
            verdict.status,
            err_code,
            failure.trace_id,
            message[:_MAX_LOGGED_MESSAGE],
        )
        return error
    except Exception:
        _detail_logger.debug("网关错误识别失败，保持既有分类路径", exc_info=True)
        return None


def _err_code_of(body: dict[str, Any]) -> str | None:
    """The gateway errCode: the unified frame's ``err_code`` field, else a known ``code`` string."""
    value = body.get("err_code")
    if isinstance(value, str) and value:
        return value
    value = body.get("code")
    return value if isinstance(value, str) and value in KNOWN_ERR_CODES else None


def _status_of(body: dict[str, Any]) -> int | None:
    """The body's numeric unified status, when it is a plain HTTP-range integer."""
    value = body.get("code")
    if type(value) is int and _MIN_STATUS <= value <= _MAX_STATUS:
        return value
    return None


def _message_of(body: dict[str, Any], err_code: str) -> str:
    """The gateway's client-facing message; the errCode alone when it sent none."""
    value = body.get("message")
    return value if isinstance(value, str) and value else f"网关请求失败（{err_code}）"


def _trace_of(body: dict[str, Any]) -> str | None:
    """The body's traceId, when it names one (queue rejections do; stream frames may not)."""
    value = body.get("traceId")
    return value if isinstance(value, str) and value else None
