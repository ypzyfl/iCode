# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The gateway's error vocabulary (8-digit ``S00…`` codes) and their verdicts.

The gateway gives every failure scene an 8-digit code (``S`` + ``00`` + a two-letter
domain + three digits) while keeping the legacy errCode, the numeric status and
the client-facing message unchanged. The table below is the client-side mirror
of that contract; batch decisions live in the v2 design.

The unified table and the frozen v1 table are deliberately separate:

- ``_BY_UNIFIED``: ``S00…`` → verdict; the authoritative current table.
- ``_V1_VERDICTS``: legacy errCode → verdict, kept exactly as the v1 table had it
  (an old-format frame must classify byte-for-byte as before). The reverse
  legacy-to-unified index is derived from the current table's canonical rows.

Transparent codes (``S00UM…`` / ``S00UN…``) are matched by prefix: the tail is
the model's own error code or the nginx HTTP status, so they cannot be
enumerated. Every ``S00…`` code shares one retry policy: the ``S00R`` family is
terminal and every other unified code is retryable.

An 8-digit code the spec adds later that is missing here degrades to the numeric
status's coarse kind instead of vanishing into ``unknown``.
"""

from __future__ import annotations

import re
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
    unified_code: str | None = None
    """The 8-digit ``S00…`` code the gateway named, when it named one."""
    err_code: str = ""
    """The legacy errCode (``QUEUE_FULL`` …), empty when the scene has none.

    ``providerCode`` on the ACP wire keeps carrying this value, so a legacy
    client reads exactly what it read before the 8-digit codes existed.
    """


@dataclass(frozen=True, slots=True)
class _Spec:
    """One known failure scene: the 8-digit code, its legacy name, and its verdict."""

    unified: str
    status: int
    kind: ErrorKind
    retryable: bool
    legacy: str | None = None


# Spec §3.1-§3.5. Canonical rows precede their compatibility aliases.
# Row retry values are the pre-v2 verdicts; ``verdict_for`` applies the unified
# prefix policy to every ``S00…`` code.
_GATEWAY_FAILURES: Final[tuple[_Spec, ...]] = (
    # RA —— gateway business validation (the current reference codebook).
    _Spec("S00RA001", 422, ErrorKind.REQUEST_REJECTED, False, "INVALID_REQUEST"),
    _Spec("S00RA002", 422, ErrorKind.REQUEST_REJECTED, False),
    _Spec("S00RA003", 422, ErrorKind.REQUEST_REJECTED, False),
    # The reference says 400; the signed design keeps the existing 404 pending a ruling.
    _Spec("S00RA004", 404, ErrorKind.REQUEST_REJECTED, False, "INVALID_MODEL"),
    # UP —— model invocation failures. These canonical rows precede the QB aliases.
    _Spec("S00UP001", 408, ErrorKind.REQUEST_REJECTED, True, "UPSTREAM_TIMEOUT"),
    _Spec("S00UP002", 502, ErrorKind.SERVER_ERROR, True, "UPSTREAM_ERROR"),
    _Spec("S00UP003", 408, ErrorKind.REQUEST_REJECTED, True, "UPSTREAM_STREAM_TIMEOUT"),
    _Spec("S00UP004", 502, ErrorKind.SERVER_ERROR, True, "UPSTREAM_STREAM_ERROR"),
    # QB —— gateway system-level failures (timeouts included).
    # S00QB001-004 and S00QB006 retain their old verdicts as compatibility aliases.
    _Spec("S00QB001", 408, ErrorKind.REQUEST_REJECTED, True, "UPSTREAM_TIMEOUT"),
    _Spec("S00QB002", 502, ErrorKind.SERVER_ERROR, True, "UPSTREAM_ERROR"),
    _Spec("S00QB003", 408, ErrorKind.REQUEST_REJECTED, True, "UPSTREAM_STREAM_TIMEOUT"),
    _Spec("S00QB004", 502, ErrorKind.SERVER_ERROR, True, "UPSTREAM_STREAM_ERROR"),
    _Spec("S00QB005", 408, ErrorKind.REQUEST_REJECTED, True, "EMITTER_TIMEOUT"),
    _Spec("S00QB006", 408, ErrorKind.REQUEST_REJECTED, True, "MODEL_TIME_OUT"),
    _Spec("S00QB007", 418, ErrorKind.REQUEST_REJECTED, False, "CLIENT_STOP"),
    _Spec("S00QB008", 499, ErrorKind.CONNECTION_LOST, False, "NETWORK_ERROR"),
    # /cancel ran into its own failure: sending the same cancel again cannot help.
    _Spec("S00QB009", 500, ErrorKind.SERVER_ERROR, False, "CANCEL_FAILED"),
    _Spec("S00QB010", 408, ErrorKind.REQUEST_REJECTED, True, "MSG_SYSTEM_EXCEPTION_TIMEOUT"),
    _Spec("S00QB999", 500, ErrorKind.SERVER_ERROR, True, "MSG_BIZ_EXCEPTION_PREFIX"),
    # Superseded by S00QB999; retained as a compatibility alias.
    _Spec("S00QB011", 500, ErrorKind.SERVER_ERROR, False, "MSG_BIZ_EXCEPTION_PREFIX"),
    # QPS / RPM throttling has no legacy errCode in the v1 vocabulary.
    _Spec("S00QB012", 429, ErrorKind.RATE_LIMITED, True),
    _Spec("S00QB013", 429, ErrorKind.RATE_LIMITED, True),
    # RP —— authorization checks (the current reference codebook).
    _Spec("S00RP001", 403, ErrorKind.AUTH_FAILED, False, "MODEL_PERMISSION_DENIED"),
    _Spec("S00RP002", 403, ErrorKind.AUTH_FAILED, False, "URL_PERMISSION_DENIED"),
    _Spec("S00RP003", 403, ErrorKind.AUTH_FAILED, False, "MODEL_TIME_WINDOW_VIOLATION"),
    _Spec("S00RP004", 403, ErrorKind.AUTH_FAILED, False, "BLACKLIST_REJECT"),
    _Spec("S00RP005", 403, ErrorKind.AUTH_FAILED, False, "API_ACCESS_DENIED"),
    # QA/QP —— compatibility aliases for the superseded reference codebook.
    _Spec("S00QA001", 422, ErrorKind.REQUEST_REJECTED, False, "INVALID_REQUEST"),
    _Spec("S00QA002", 422, ErrorKind.REQUEST_REJECTED, False),
    _Spec("S00QA003", 422, ErrorKind.REQUEST_REJECTED, False),
    _Spec("S00QA004", 404, ErrorKind.REQUEST_REJECTED, False, "INVALID_MODEL"),
    _Spec("S00QP001", 403, ErrorKind.AUTH_FAILED, False, "MODEL_PERMISSION_DENIED"),
    _Spec("S00QP002", 403, ErrorKind.AUTH_FAILED, False, "URL_PERMISSION_DENIED"),
    _Spec("S00QP003", 403, ErrorKind.AUTH_FAILED, False, "MODEL_TIME_WINDOW_VIOLATION"),
    _Spec("S00QP004", 403, ErrorKind.AUTH_FAILED, False, "BLACKLIST_REJECT"),
    _Spec("S00QP005", 403, ErrorKind.AUTH_FAILED, False, "API_ACCESS_DENIED"),
    # QQ —— the queue. A full queue may clear on a retry (a slot frees); a queue
    # timeout cannot (the wait budget is spent).
    _Spec("S00QQ001", 429, ErrorKind.RATE_LIMITED, True, "QUEUE_FULL"),
    _Spec("S00QQ002", 408, ErrorKind.REQUEST_REJECTED, False, "QUEUE_TIMEOUT"),
    _Spec("S00QQ003", 409, ErrorKind.REQUEST_REJECTED, False, "QUEUE_DUPLICATE"),
    _Spec("S00QQ004", 409, ErrorKind.REQUEST_REJECTED, False, "QUEUE_CANCELLED"),
    # Spec marks this scene "未归码" (no numeric). Treated as an upstream failure;
    # the non-R unified prefix policy makes it retryable.
    _Spec("S00QQ005", 502, ErrorKind.SERVER_ERROR, True, "QUEUE_CONTINUATION_ERROR"),
    _Spec("S00QQ006", 409, ErrorKind.REQUEST_REJECTED, False, "REQUEST_ALREADY_RUNNING"),
    _Spec("S00QQ007", 404, ErrorKind.REQUEST_REJECTED, False, "REQUEST_NOT_FOUND"),
    # Shares the legacy name with S00RA001; reverse mapping keeps the first row.
    _Spec("S00QQ008", 400, ErrorKind.REQUEST_REJECTED, False, "INVALID_REQUEST"),
)

_BY_UNIFIED: Final[Mapping[str, _Spec]] = {spec.unified: spec for spec in _GATEWAY_FAILURES}

# The v1 vocabulary's own verdicts, frozen: an old-format frame must classify
# exactly as it did before 8-digit codes existed.
_V1_VERDICTS: Final[Mapping[str, tuple[int, ErrorKind, bool]]] = {
    "QUEUE_FULL": (429, ErrorKind.RATE_LIMITED, True),
    "QUEUE_TIMEOUT": (408, ErrorKind.REQUEST_REJECTED, False),
    "QUEUE_DUPLICATE": (409, ErrorKind.REQUEST_REJECTED, False),
    "QUEUE_CANCELLED": (409, ErrorKind.REQUEST_REJECTED, False),
    "INVALID_MODEL": (404, ErrorKind.REQUEST_REJECTED, False),
    "MODEL_PERMISSION_DENIED": (403, ErrorKind.AUTH_FAILED, False),
    "MODEL_TIME_WINDOW_VIOLATION": (403, ErrorKind.AUTH_FAILED, False),
    "UPSTREAM_NON_2XX": (502, ErrorKind.SERVER_ERROR, True),
    "UPSTREAM_GATEWAY_ERROR": (502, ErrorKind.SERVER_ERROR, True),
    "UPSTREAM_GATEWAY_TIMEOUT": (408, ErrorKind.REQUEST_REJECTED, True),
    "UPSTREAM_TIMEOUT": (408, ErrorKind.REQUEST_REJECTED, True),
    "UPSTREAM_ERROR": (502, ErrorKind.SERVER_ERROR, True),
    "STREAM_GATEWAY_TIMEOUT": (408, ErrorKind.REQUEST_REJECTED, True),
    "STREAM_DATA_ERROR": (502, ErrorKind.SERVER_ERROR, True),
    "UPSTREAM_STREAM_TIMEOUT": (408, ErrorKind.REQUEST_REJECTED, True),
    "UPSTREAM_STREAM_ERROR": (502, ErrorKind.SERVER_ERROR, True),
    "EMITTER_TIMEOUT": (408, ErrorKind.REQUEST_REJECTED, True),
    "MODEL_TIME_OUT": (408, ErrorKind.REQUEST_REJECTED, True),
    "CLIENT_STOP": (418, ErrorKind.REQUEST_REJECTED, False),
    "NETWORK_ERROR": (499, ErrorKind.CONNECTION_LOST, False),
}

# Transparent codes: the tail is the model's error code (UM) or the nginx status (UN).
_UM = "S00UM"
_UN = "S00UN"
_UN_TIMEOUT_TAIL: Final = "504"

_LEGACY_FROM_UNIFIED: Final[Mapping[str, str]] = {
    spec.unified: spec.legacy for spec in _GATEWAY_FAILURES if spec.legacy is not None
}
# Reversed so the first codebook row wins when a legacy name is shared by
# split scenes (INVALID_REQUEST belongs to both S00QA001 and S00QQ008).
_UNIFIED_FROM_LEGACY: Final[Mapping[str, str]] = {
    legacy: unified for unified, legacy in reversed(tuple(_LEGACY_FROM_UNIFIED.items()))
}

KNOWN_ERR_CODES: Final = frozenset(_V1_VERDICTS) | frozenset(_BY_UNIFIED)
"""Every code the gateway may name: the v1 legacy names and the 8-digit ones."""

# Kinds a retry of the same request meets again (mirrors the classifier's
# ``_FINAL_IN_BAND_KINDS``): the fallback below uses it for an unknown code.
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


# The fixed families are ``S00`` + two domain letters + three digits. ``S00UM…``
# carries the model's own error code (not enumerable) and ``S00UN…`` the nginx
# status; both are shape-checked by prefix. Anything else that merely starts
# with ``S00`` is not a gateway code and must not be treated as one.
_FIXED_CODE_RE: Final = re.compile(r"S00[A-Z]{2}\d{3}")


def is_unified_code_shape(code: str) -> bool:
    """Whether *code* has the gateway's 8-digit shape (fixed, UM or UN family)."""
    if _FIXED_CODE_RE.fullmatch(code):
        return True
    if code.startswith(_UN):
        tail = code[len(_UN) :]
        return len(tail) == 3 and tail.isdigit()
    if code.startswith(_UM):
        return len(code) > len(_UM) and code[len(_UM) :].isalnum()
    return False


def is_legacy_code(code: str) -> bool:
    """Whether *code* is a legacy errCode from the frozen v1 vocabulary."""
    return code in _V1_VERDICTS


def is_gateway_code(code: str) -> bool:
    """Whether *code* belongs to the gateway vocabulary (legacy or 8-digit)."""
    return code in KNOWN_ERR_CODES or is_unified_code_shape(code)


def is_unknown_unified_code(code: str) -> bool:
    """Whether *code* is an unrecognised ``S00…`` code outside the transparent families."""
    return is_unified_code_shape(code) and code not in _BY_UNIFIED and not code.startswith((_UM, _UN))


def verdict_for(err_code: str, status: int | None) -> GatewayVerdict:
    """The verdict for a gateway failure named by *err_code* carrying *status*.

    An 8-digit code uses its table row (prefix rules for the transparent ones),
    with the unified retry policy overriding the row; a legacy errCode uses the
    frozen v1 verdict; anything else degrades to the numeric status's coarse
    kind, final for the kinds no retry fixes. A status the body itself named
    wins over the row's (they agree per the spec).
    """
    spec = _BY_UNIFIED.get(err_code)
    if spec is not None:
        return GatewayVerdict(
            spec.status if status is None else status,
            spec.kind,
            _unified_retryable(spec.unified),
            unified_code=spec.unified,
            err_code=spec.legacy or "",
        )
    transparent = _transparent_verdict(err_code)
    if transparent is not None:
        return transparent
    v1 = _V1_VERDICTS.get(err_code)
    if v1 is not None:
        row_status, kind, retryable = v1
        return GatewayVerdict(
            row_status if status is None else status,
            kind,
            retryable,
            err_code=err_code,
        )
    unified_code = err_code if is_unified_code_shape(err_code) else None
    if status is None:
        retryable = _unified_retryable(unified_code) if unified_code is not None else True
        return GatewayVerdict(None, None, retryable, unified_code=unified_code)
    kind = status_kind(status)
    retryable = _unified_retryable(unified_code) if unified_code is not None else kind not in _FINAL_KINDS
    return GatewayVerdict(
        status,
        kind,
        retryable,
        unified_code=unified_code,
        err_code="" if unified_code is not None else err_code,
    )


# User-initiated stop/cancel scenes: the user ended the attempt, so no retry
# lane may send it again. The bare ``S00R`` prefix misses these two (owner
# ruling 2026-12-11; kept beside the prefix rule rather than in the table
# because the rows' own verdicts are pre-v2 history).
_TERMINAL_UNIFIED_CODES: Final = frozenset({"S00QB007", "S00QQ004"})


def _unified_retryable(code: str) -> bool:
    """The signed retry policy for every current or future ``S00…`` code."""
    if code in _TERMINAL_UNIFIED_CODES:
        return False
    return not code.startswith("S00R")


def _transparent_verdict(code: str) -> GatewayVerdict | None:
    """The verdict for ``S00UM…`` / ``S00UN…``, whose tail is not enumerable."""
    if code.startswith(_UM):
        return GatewayVerdict(502, ErrorKind.SERVER_ERROR, True, unified_code=code, err_code="STREAM_DATA_ERROR")
    if not code.startswith(_UN):
        return None
    if code[len(_UN) :] == _UN_TIMEOUT_TAIL:
        return GatewayVerdict(
            408, ErrorKind.REQUEST_REJECTED, True, unified_code=code, err_code="STREAM_GATEWAY_TIMEOUT"
        )
    return GatewayVerdict(502, ErrorKind.SERVER_ERROR, True, unified_code=code, err_code="STREAM_DATA_ERROR")


def unified_code_of(err_code: str) -> str | None:
    """The 8-digit code that corresponds to a legacy *err_code*, when one exists."""
    if is_unified_code_shape(err_code):
        return err_code
    return _UNIFIED_FROM_LEGACY.get(err_code)
