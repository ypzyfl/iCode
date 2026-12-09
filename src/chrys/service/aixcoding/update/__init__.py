# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Release-check client and persisted state for the AIxCoding auto-update flow.

``client`` talks to the frozen ``releases/check`` contract (see
``aixcoding/mock/update/`` for the wire protocol and its fault drills);
``state`` owns the check cache and the skipped-version record.

Design: aixcoding/docs/batches/auto-update/design.md
"""

from chrys.service.aixcoding.update.client import (
    AppUpdate,
    CheckOutcome,
    CheckResult,
    check_for_update,
    check_url,
    resolve_check_base,
)
from chrys.service.aixcoding.update.state import (
    UpdateState,
    read_state,
    write_state,
)

__all__ = [
    "AppUpdate",
    "CheckOutcome",
    "CheckResult",
    "UpdateState",
    "check_for_update",
    "check_url",
    "read_state",
    "resolve_check_base",
    "write_state",
]
