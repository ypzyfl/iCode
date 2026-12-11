# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The classifier's verdict on a failure, as the facts its events carry."""

from __future__ import annotations

import logging

from chrys.foundation.models.failures import FailureFacts

from .classify import classify_error
from .provider import is_2xx

logger = logging.getLogger(__name__)


def failure_facts(exc: BaseException) -> FailureFacts | None:
    """Return what *exc* is for a frontend that acts on it; None on any internal error.

    ``retryable`` is the classifier's ``transient``, not its lane policy: a
    person retrying later starts a new attempt, so a failure only an owner's
    exhausted budget concluded still reads as one that may pass. The status is
    the model service's own error status, kept only when the model service
    answered with one: another client's HTTP status (an MCP server's 401) never
    reads as the model's, nor does the 200 a stream that reported its failure
    in-band was sent under (Anthropic's ``overloaded_error`` event).
    """
    try:
        result = classify_error(exc)
    except Exception:
        logger.debug("Classifying an error for its facts failed", exc_info=True)
        return None
    signal = result.signal
    status = signal.status_code if signal is not None and result.from_model_service else None
    if is_2xx(status):
        status = None
    # AIxCoding gateway status: read gateway carrier from exception (src/chrys/service/aixcoding/gateway_status)
    err_code: str | None = None
    trace_id: str | None = None
    unified_code: str | None = None
    if result.from_model_service:
        try:
            gateway = getattr(exc, "aixcoding_gateway_failure", None)
            gateway_status = getattr(gateway, "status", None)
            if isinstance(gateway_status, int) and not isinstance(gateway_status, bool):
                status = gateway_status
            gateway_err_code = getattr(gateway, "err_code", None)
            if isinstance(gateway_err_code, str) and gateway_err_code:
                err_code = gateway_err_code
            gateway_trace_id = getattr(gateway, "trace_id", None)
            if isinstance(gateway_trace_id, str) and gateway_trace_id:
                trace_id = gateway_trace_id
            gateway_unified = getattr(gateway, "unified_code", None)
            if isinstance(gateway_unified, str) and gateway_unified:
                unified_code = gateway_unified
        except Exception:
            logger.debug("Reading a gateway failure carrier failed", exc_info=True)
    return FailureFacts(
        kind=result.kind,
        retryable=result.transient,
        status_code=status,
        err_code=err_code,
        trace_id=trace_id,
        unified_code=unified_code,
    )
