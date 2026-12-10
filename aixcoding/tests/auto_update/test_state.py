# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""State-file tests: the check cache and the skipped version.

``checked_at`` is observability only (the check runs on every start); the D2
failure bookkeeping files are retired since design revision 32, so nothing
here pins an interval constant or a failure gate.

Design: aixcoding/docs/batches/auto-update/design.md §3.2
"""

from __future__ import annotations

import json
from pathlib import Path

from chrys.service.aixcoding.update.state import (
    UpdateState,
    mark_skipped,
    read_state,
    state_path,
    write_state,
)


def test_state_roundtrip(tmp_path: Path) -> None:
    state = UpdateState(checked_at=1.5, latest="0.36.0", force_upgrade=True, skipped_version="0.35.0")

    assert write_state(tmp_path, state) is True
    assert read_state(tmp_path) == state


def test_read_state_degrades_to_defaults(tmp_path: Path) -> None:
    assert read_state(tmp_path) == UpdateState()

    state_path(tmp_path).write_text("{not json", encoding="utf-8")
    assert read_state(tmp_path) == UpdateState()

    state_path(tmp_path).write_text(json.dumps(["not", "a", "dict"]), encoding="utf-8")
    assert read_state(tmp_path) == UpdateState()

    state_path(tmp_path).write_text(json.dumps({"checked_at": "x", "latest": 1}), encoding="utf-8")
    assert read_state(tmp_path) == UpdateState()


def test_read_state_ignores_the_retired_asked_at_field(tmp_path: Path) -> None:
    """A state file from before revision 9 still reads; asked_at is dropped."""
    state_path(tmp_path).write_text(
        json.dumps(
            {"checked_at": 1.5, "latest": "0.36.0", "force_upgrade": False, "skipped_version": "", "asked_at": 2.5}
        ),
        encoding="utf-8",
    )

    assert read_state(tmp_path) == UpdateState(checked_at=1.5, latest="0.36.0")


def test_write_state_is_atomic_json(tmp_path: Path) -> None:
    write_state(tmp_path, UpdateState(latest="0.36.0"))

    data = json.loads(state_path(tmp_path).read_text(encoding="utf-8"))
    assert set(data) == {"checked_at", "latest", "force_upgrade", "skipped_version"}


def test_mark_skipped_persists(tmp_path: Path) -> None:
    state = UpdateState(latest="0.36.0")

    skipped = mark_skipped(tmp_path, state, "0.36.0", now=200.0)
    assert skipped.skipped_version == "0.36.0"
    assert read_state(tmp_path).skipped_version == "0.36.0"
