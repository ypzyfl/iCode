# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""State-file tests: round trip and the degrade-to-defaults paths.

Design: aixcoding/docs/batches/user-evaluation/design.md §状态文件
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from chrys.service.aixcoding.evaluation.state import (
    STATE_FILE_NAME,
    EvaluationState,
    read_state,
    state_path,
    write_state,
)


def test_round_trip(tmp_path: Path) -> None:
    state = EvaluationState(first_check_at=1_700_000_000.5, suppress_until=1_700_100_000.0, completed_turns=7)
    assert write_state(tmp_path, state) is True
    assert state_path(tmp_path).name == STATE_FILE_NAME
    assert read_state(tmp_path) == state


def test_missing_file_reads_as_defaults(tmp_path: Path) -> None:
    assert read_state(tmp_path) == EvaluationState()


def test_corrupt_content_reads_as_defaults(tmp_path: Path) -> None:
    state_path(tmp_path).write_text("{not json", encoding="utf-8")
    assert read_state(tmp_path) == EvaluationState()


def test_wrong_shapes_read_as_defaults(tmp_path: Path) -> None:
    for payload in ([1, 2], {"first_check_at": "x"}, {"first_check_at": 1, "suppress_until": 2}):
        state_path(tmp_path).write_text(json.dumps(payload), encoding="utf-8")
        assert read_state(tmp_path) == EvaluationState()


def test_negative_turn_count_is_clamped(tmp_path: Path) -> None:
    state_path(tmp_path).write_text(
        json.dumps({"first_check_at": 1, "suppress_until": 0, "completed_turns": -3}), encoding="utf-8"
    )
    assert read_state(tmp_path).completed_turns == 0


def test_unwritable_location_reports_failure(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("", encoding="utf-8")
    assert write_state(blocker / "state", EvaluationState()) is False
    assert read_state(blocker / "state") == EvaluationState()


class _Collector(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=1)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def detail_records() -> Iterator[list[logging.LogRecord]]:
    collector = _Collector()
    logger = logging.getLogger("aixcoding.detail.evaluation")
    previous_level = logger.level
    # Detail records ride level 5 (below DEBUG): read everything from this logger only.
    logger.setLevel(1)
    logger.addHandler(collector)
    try:
        yield collector.records
    finally:
        logger.removeHandler(collector)
        logger.setLevel(previous_level)


def _messages(records: list[logging.LogRecord]) -> list[str]:
    return [record.getMessage() for record in records]


def test_missing_file_is_not_logged(tmp_path: Path, detail_records: list[logging.LogRecord]) -> None:
    assert read_state(tmp_path) == EvaluationState()
    assert _messages(detail_records) == []


def test_corrupt_content_logs_the_degrade_without_its_content(
    tmp_path: Path, detail_records: list[logging.LogRecord]
) -> None:
    state_path(tmp_path).write_text("{not json", encoding="utf-8")
    assert read_state(tmp_path) == EvaluationState()
    (message,) = _messages(detail_records)
    assert "状态文件内容不是合法 JSON" in message
    assert "JSONDecodeError" in message
    assert "not json" not in message


def test_unreadable_file_logs_the_degrade(tmp_path: Path, detail_records: list[logging.LogRecord]) -> None:
    # A directory in place of the file raises an OSError: POSIX uses IsADirectoryError,
    # while Windows reports PermissionError.
    state_path(tmp_path).mkdir()
    assert read_state(tmp_path) == EvaluationState()
    (message,) = _messages(detail_records)
    assert "状态文件无法读取" in message
    assert any(kind in message for kind in ("IsADirectoryError", "PermissionError"))


def test_wrong_shapes_log_the_degrade_without_their_content(
    tmp_path: Path, detail_records: list[logging.LogRecord]
) -> None:
    for payload in ([1, 2], {"first_check_at": "x"}, {"first_check_at": 1, "suppress_until": 2}):
        state_path(tmp_path).write_text(json.dumps(payload), encoding="utf-8")
        assert read_state(tmp_path) == EvaluationState()
    assert len(detail_records) == 3
    assert "状态文件内容不是对象" in _messages(detail_records)[0]
    assert all("状态文件字段缺失或类型不符" in message for message in _messages(detail_records)[1:])
    joined = "\n".join(_messages(detail_records))
    assert "first_check_at" not in joined and "suppress_until" not in joined
