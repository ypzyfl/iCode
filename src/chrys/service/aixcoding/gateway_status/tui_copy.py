# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""UI copy helpers for a gateway failure's 8-digit code.

The code rides the TUI's own rendering only: ACP reports it as ``errorCode``
in the structured fields and logs carry it beside the legacy name, so the
shared display message must stay code-free. Appending it there instead would
leak into ACP's ``hint`` (whose ``hint_ref`` recognises the provider-text
message by object identity) and into the headless CLI's error lines.

TUI surfaces render through :func:`append_unified_code`; the upstream
event handlers keep a one-line call per surface (R1: the rule itself lives
here, in the customization).
"""

from __future__ import annotations

from chrys.foundation.models.failures import FailureFacts


def append_unified_code(message: str, facts: FailureFacts | None) -> str:
    """Append the gateway's 8-digit code to UI copy; ACP and logs never take this path."""
    code = facts.unified_code if facts is not None else None
    return f"{message}({code})" if code and code not in message else message
