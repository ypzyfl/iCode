# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Persisted state for the AIxCoding auto-update flow.

One file under the config dir:

* ``aixcoding-update.json`` — the check cache (``checked_at`` /
  ``latest`` / ``force_upgrade`` / ``skipped_version``), written atomically.
  ``checked_at`` is observability only: the check runs on every start
  (design revision 21), so no interval gate reads it.

The D2 failure bookkeeping (``update-failures`` / ``update-skip-today`` and
the "three failures skip the day" gate) was retired in design revision 32:
a failed update never stops the next start from checking again.

Design: aixcoding/docs/batches/auto-update/design.md
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, replace
from pathlib import Path

from chrys.foundation.platform.files import atomic_write_text

# AIxCoding logging (batches/logging-coverage): update-domain detail trace
# rides the aixcoding tree (ADR-0017, DEVELOPMENT.md §9).
_detail_log = logging.getLogger("aixcoding.detail.update")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

STATE_FILE_NAME = "aixcoding-update.json"


@dataclass(frozen=True, slots=True)
class UpdateState:
    """The persisted snapshot of the last check and the user's answers.

    ``asked_at`` (the once-per-calendar-day "later" record) was removed in
    design revision 9: "remind next time" no longer suppresses anything, so
    there is nothing to remember; a stale field in an old state file is
    ignored on read.
    """

    checked_at: float = 0.0
    latest: str = ""
    force_upgrade: bool = False
    skipped_version: str = ""


def state_path(config_dir: Path) -> Path:
    return config_dir / STATE_FILE_NAME


def read_state(config_dir: Path) -> UpdateState:
    """The cached state; unreadable/corrupt content degrades to the defaults."""
    try:
        data = json.loads(state_path(config_dir).read_text(encoding="utf-8"))
    except OSError, ValueError:
        return UpdateState()
    if not isinstance(data, dict):
        return UpdateState()
    checked_at = data.get("checked_at")
    latest = data.get("latest")
    force_upgrade = data.get("force_upgrade")
    skipped_version = data.get("skipped_version")
    if not isinstance(checked_at, int | float) or not isinstance(latest, str):
        return UpdateState()
    return UpdateState(
        checked_at=float(checked_at),
        latest=latest,
        force_upgrade=force_upgrade is True,
        skipped_version=skipped_version if isinstance(skipped_version, str) else "",
    )


def write_state(config_dir: Path, state: UpdateState) -> bool:
    """Persist ``state`` atomically; False when the write failed."""
    payload = json.dumps(
        {
            "checked_at": state.checked_at,
            "latest": state.latest,
            "force_upgrade": state.force_upgrade,
            "skipped_version": state.skipped_version,
        }
    )
    try:
        atomic_write_text(state_path(config_dir), payload + "\n")
    except OSError:
        _detail_log.log(_DETAIL_LEVEL, "无法保存更新状态 %s。", state_path(config_dir), exc_info=True)
        return False
    return True


def mark_skipped(config_dir: Path, state: UpdateState, version: str, *, now: float) -> UpdateState:
    """Record the skipped version; returns the updated snapshot.

    ``now`` is kept in the signature for the flow's call symmetry; the skip
    needs no timestamp of its own (a skip is a version, not a day).
    """
    updated = replace(state, skipped_version=version)
    write_state(config_dir, updated)
    return updated
