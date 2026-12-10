# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Persisted state for the AIxCoding user-evaluation popup.

One file under the config dir, ``aixcoding-evaluation.json``:

* ``first_check_at`` -- when this device first had the popup conditions
  checked (``0``: never checked);
* ``suppress_until`` -- no popup before this instant (``0``: no suppression);
* ``completed_turns`` -- normally completed turns counted on this device since
  the feature shipped (never backfilled from older transcripts).

The three fields are per device and shared by every account on it.

Design: aixcoding/docs/batches/user-evaluation/design.md
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from chrys.foundation.platform.files import atomic_write_text

# AIxCoding logging (DEVELOPMENT.md §9): technical trace rides the file-only
# detail volume; nothing here is a user-facing event.
_detail_log = logging.getLogger("aixcoding.detail.evaluation")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

STATE_FILE_NAME = "aixcoding-evaluation.json"


@dataclass(frozen=True, slots=True)
class EvaluationState:
    """The persisted snapshot behind the popup rules."""

    first_check_at: float = 0.0
    suppress_until: float = 0.0
    completed_turns: int = 0


def state_path(config_dir: Path) -> Path:
    return config_dir / STATE_FILE_NAME


def _degraded(config_dir: Path, reason: str, error: BaseException | None = None) -> EvaluationState:
    """Log a read that fell back to the defaults, then return them.

    Only the reason and the exception type reach the log: the file's content
    is never written there (DEVELOPMENT.md §9: a degrade must be traceable).
    """
    kind = f"（{type(error).__name__}）" if error is not None else ""
    _detail_log.log(_DETAIL_LEVEL, "读取用户评价状态失败，按默认值处理：%s%s %s", reason, kind, config_dir)
    return EvaluationState()


def read_state(config_dir: Path) -> EvaluationState:
    """The stored snapshot; unreadable or corrupt content degrades to the defaults.

    A missing file is the normal first-run case and is not logged; every other
    fallback to the defaults writes one detail-log record.
    """
    try:
        data = json.loads(state_path(config_dir).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return EvaluationState()
    except OSError as error:
        return _degraded(config_dir, "状态文件无法读取", error)
    except ValueError as error:
        return _degraded(config_dir, "状态文件内容不是合法 JSON", error)
    if not isinstance(data, dict):
        return _degraded(config_dir, "状态文件内容不是对象")
    first_check_at = data.get("first_check_at")
    suppress_until = data.get("suppress_until")
    completed_turns = data.get("completed_turns")
    if (
        not isinstance(first_check_at, int | float)
        or not isinstance(suppress_until, int | float)
        or not isinstance(completed_turns, int)
    ):
        return _degraded(config_dir, "状态文件字段缺失或类型不符")
    return EvaluationState(
        first_check_at=float(first_check_at),
        suppress_until=float(suppress_until),
        completed_turns=max(completed_turns, 0),
    )


def write_state(config_dir: Path, state: EvaluationState) -> bool:
    """Persist ``state`` atomically; False when the write failed."""
    payload = json.dumps(
        {
            "first_check_at": state.first_check_at,
            "suppress_until": state.suppress_until,
            "completed_turns": state.completed_turns,
        }
    )
    try:
        atomic_write_text(state_path(config_dir), payload + "\n")
    except OSError:
        _detail_log.log(_DETAIL_LEVEL, "无法保存用户评价状态 %s。", state_path(config_dir), exc_info=True)
        return False
    return True
