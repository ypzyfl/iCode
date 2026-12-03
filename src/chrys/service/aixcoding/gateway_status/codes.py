# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The gateway errCode vocabulary and its client-side verdicts.

Source of truth: the gateway team's unified status-code spec, committed in
this repo at ``aixcoding/docs/batches/llm-status-code-adaptation/reference/
llm-telemetry-status.md`` (owner-approved 2026-12-02). One entry per errCode:
the unified numeric status it travels with, the local :class:`ErrorKind` the
classifier and the frontends see, and whether sending the same request again
can succeed. An errCode the spec adds later that is missing here degrades to
the numeric status's coarse kind instead of vanishing into ``unknown``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from chrys.foundation.errors.kinds import ErrorKind
from chrys.foundation.errors.provider import status_kind


@dataclass(frozen=True, slots=True)
class GatewayVerdict:
    """One gateway failure's verdict: the unified status, its kind, and its retry."""

    status: int | None
    kind: ErrorKind | None
    retryable: bool


@dataclass(frozen=True, slots=True)
class _Spec:
    """One known errCode's row: unified status, kind, retryability."""

    status: int
    kind: ErrorKind
    retryable: bool


_GATEWAY_FAILURES: Final[Mapping[str, _Spec]] = {
    # Queue rejections (spec §1.2). QUEUE_FULL may clear on a retry (a slot
    # frees); a queue timeout cannot — the wait budget is spent.
    "QUEUE_FULL": _Spec(429, ErrorKind.RATE_LIMITED, True),
    "QUEUE_TIMEOUT": _Spec(408, ErrorKind.REQUEST_REJECTED, False),
    "QUEUE_DUPLICATE": _Spec(409, ErrorKind.REQUEST_REJECTED, False),
    "QUEUE_CANCELLED": _Spec(409, ErrorKind.REQUEST_REJECTED, False),
    "INVALID_MODEL": _Spec(404, ErrorKind.REQUEST_REJECTED, False),
    # Pre-checks (spec §1.3).
    "MODEL_PERMISSION_DENIED": _Spec(403, ErrorKind.AUTH_FAILED, False),
    "MODEL_TIME_WINDOW_VIOLATION": _Spec(403, ErrorKind.AUTH_FAILED, False),
    # Upstream call failures (spec §1.4).
    "UPSTREAM_NON_2XX": _Spec(502, ErrorKind.SERVER_ERROR, True),
    "UPSTREAM_GATEWAY_ERROR": _Spec(502, ErrorKind.SERVER_ERROR, True),
    "UPSTREAM_GATEWAY_TIMEOUT": _Spec(408, ErrorKind.REQUEST_REJECTED, True),
    "UPSTREAM_TIMEOUT": _Spec(408, ErrorKind.REQUEST_REJECTED, True),
    "UPSTREAM_ERROR": _Spec(502, ErrorKind.SERVER_ERROR, True),
    # In-stream failures (spec §2).
    "STREAM_GATEWAY_TIMEOUT": _Spec(408, ErrorKind.REQUEST_REJECTED, True),
    "STREAM_DATA_ERROR": _Spec(502, ErrorKind.SERVER_ERROR, True),
    "UPSTREAM_STREAM_TIMEOUT": _Spec(408, ErrorKind.REQUEST_REJECTED, True),
    "UPSTREAM_STREAM_ERROR": _Spec(502, ErrorKind.SERVER_ERROR, True),
    "EMITTER_TIMEOUT": _Spec(408, ErrorKind.REQUEST_REJECTED, True),
    "MODEL_TIME_OUT": _Spec(408, ErrorKind.REQUEST_REJECTED, True),
    # Client-side drops (spec §2.4).
    "CLIENT_STOP": _Spec(418, ErrorKind.REQUEST_REJECTED, False),
    "NETWORK_ERROR": _Spec(499, ErrorKind.CONNECTION_LOST, False),
}

KNOWN_ERR_CODES: Final = frozenset(_GATEWAY_FAILURES)

# Kinds a retry of the same request meets again (mirrors the classifier's
# ``_FINAL_IN_BAND_KINDS``): the fallback below uses it for an unknown errCode.
_FINAL_KINDS: Final = frozenset(
    {
        ErrorKind.QUOTA_EXHAUSTED,
        ErrorKind.CONTEXT_OVERFLOW,
        ErrorKind.PAYLOAD_TOO_LARGE,
        ErrorKind.AUTH_FAILED,
        ErrorKind.REQUEST_REJECTED,
        ErrorKind.CONTENT_FILTERED,
    }
)


def verdict_for(err_code: str, status: int | None) -> GatewayVerdict:
    """The verdict for a gateway failure named by *err_code* carrying *status*.

    A known errCode uses its table row; the body's own numeric status wins over
    the row's when the gateway sent one (they agree per the spec). An unknown
    errCode — a future spec addition — degrades to the numeric status's coarse
    kind, final for the kinds no retry fixes; without a status it stays an
    unknown, transient failure.
    """
    spec = _GATEWAY_FAILURES.get(err_code)
    if spec is not None:
        return GatewayVerdict(spec.status if status is None else status, spec.kind, spec.retryable)
    if status is None:
        return GatewayVerdict(None, None, True)
    kind = status_kind(status)
    return GatewayVerdict(status, kind, kind not in _FINAL_KINDS)
