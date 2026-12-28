# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Fixtures for the model reasoning-effort tests (model-reasoning-effort batch)."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from chrys.service.aixcoding.models import catalog as catalog_module

DETAIL_LEVEL = 5
"""Mirrors ``DETAIL_LEVEL`` in ``kernel/aixcoding/diagnostics/logging_support``."""


@pytest.fixture
def detail_capture() -> Iterator[list[logging.LogRecord]]:
    """Capture the file-only ``aixcoding.detail`` subtree, which ``caplog`` cannot see."""
    detail = logging.getLogger("aixcoding.detail")
    saved = (detail.handlers[:], detail.propagate, detail.level)
    records: list[logging.LogRecord] = []

    class _Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    capture = _Capture()
    capture.setLevel(logging.NOTSET)
    logging.addLevelName(DETAIL_LEVEL, "DETAIL")
    detail.setLevel(DETAIL_LEVEL)
    detail.propagate = False
    detail.addHandler(capture)
    yield records
    detail.handlers[:] = saved[0]
    detail.propagate, detail.level = saved[1], saved[2]


@pytest.fixture
def catalog_disk(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Point the catalog module at a throwaway models directory."""
    directory = tmp_path / "models"
    monkeypatch.setattr(catalog_module, "catalog_directory", lambda: directory)
    monkeypatch.setattr(catalog_module, "catalog_write_directory", lambda: directory)
    monkeypatch.setattr(catalog_module, "catalog_state_path", lambda: directory / catalog_module.STATE_FILENAME)
    return directory
