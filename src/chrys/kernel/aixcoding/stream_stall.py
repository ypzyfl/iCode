# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Streaming watchdog timeout policy for model profiles.

Upstream maps ``ModelProfile.http_read_timeout`` (default 300s) onto both the
streaming watchdogs (kernel loop and attempt runner) and the streaming HTTP
client's socket read timeout.  This module raises that legacy default to 600s
while keeping explicitly configured non-default values, and supports an
environment override for rollout or immediate rollback.

Design: ``aixcoding/docs/batches/stream-stall-timeout/design.md``.
"""

from __future__ import annotations

import logging
import math
import os
from typing import overload

LEGACY_DEFAULT_SECONDS = 300.0
DEFAULT_SECONDS = 600.0
ENV_OVERRIDE = "AIXCODING_STREAM_STALL_TIMEOUT"

# Technical event: only the detail volume (DEVELOPMENT.md §9 log layering).
_detail_log = logging.getLogger("aixcoding.detail.stream_stall")
_DETAIL_LEVEL = 5  # mirrors kernel/aixcoding/model_paths.py


@overload
def effective_stall_timeout(value: None) -> None: ...


@overload
def effective_stall_timeout(value: float) -> float: ...


def effective_stall_timeout(value: float | None) -> float | None:
    """Map a profile read timeout to the streaming watchdog / read timeout.

    ``None`` stays ``None`` (upstream "not supplied" semantics).  A valid
    positive ``AIXCODING_STREAM_STALL_TIMEOUT`` wins over *value*; otherwise
    the legacy 300s default becomes 600s and every other explicit value is
    returned unchanged.  An unset override is silent; an override that is set
    but invalid (blank/whitespace included) is logged to the detail volume
    and the normal mapping rule applies.
    """
    if value is None:
        return None
    override = _env_override()
    if override is not None:
        return override
    if value == LEGACY_DEFAULT_SECONDS:
        return DEFAULT_SECONDS
    return value


def _env_override() -> float | None:
    raw = os.environ.get(ENV_OVERRIDE)
    if raw is None:
        return None
    # float() rejects blank/whitespace-only values, so a set-but-blank
    # override shares the invalid path below instead of passing silently.
    try:
        parsed = float(raw)
    except ValueError:
        parsed = math.nan
    if not math.isfinite(parsed) or parsed <= 0:
        _detail_log.log(_DETAIL_LEVEL, "Ignoring invalid %s=%r; applying the normal mapping rule", ENV_OVERRIDE, raw)
        return None
    return parsed
