# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""The gateway failure facts one exception carries to the classifier and the ACP wire.

``foundation`` may not import a service-tier customization, so the trip is
duck-typed: the translated error carries a :class:`GatewayFailure` instance
under :data:`CARRIER_ATTRIBUTE`, and ``failure_facts`` (upstream, R2-approved
wiring) reads that attribute's fields with type guards and full error
containment. The behavior-anchored tests pin both ends to the same names.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

CARRIER_ATTRIBUTE: Final = "aixcoding_gateway_failure"
"""The attribute a translated exception carries its :class:`GatewayFailure` under.

Read by ``chrys.foundation.errors.facts.failure_facts`` and
``chrys.foundation.errors.classify.classify_error`` (upstream wiring); renaming
it is an R2-worthy change, not a refactor.
"""


@dataclass(frozen=True, slots=True)
class GatewayFailure:
    """What the gateway said about one failed request, in its own terms.

    ``status`` is the unified numeric status the spec assigns (the value the
    desktop contract sees as ``httpStatus``); ``err_code`` is the gateway's
    legacy errCode (``providerCode`` on the wire) and stays empty when the scene
    has none; ``unified_code`` is the 8-digit ``S00…`` code (``errorCode`` on the
    wire); ``trace_id`` is the gateway's traceId when the failure body named one
    (``requestId``); ``retryable`` is the gateway verdict for the classifier's
    upstream hook, or ``None`` when no verdict is available.
    """

    status: int | None
    err_code: str
    trace_id: str | None = None
    unified_code: str | None = None
    retryable: bool | None = None


def attach(exc: BaseException, failure: GatewayFailure) -> None:
    """Carry *failure* on *exc* for the classifier's duck-typed read."""
    setattr(exc, CARRIER_ATTRIBUTE, failure)


def read(exc: BaseException) -> GatewayFailure | None:
    """The failure *exc* carries, or ``None``; a malformed carrier reads as none."""
    value = getattr(exc, CARRIER_ATTRIBUTE, None)
    return value if isinstance(value, GatewayFailure) else None
