# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Unit tests for the stream-stall timeout mapping policy."""

from __future__ import annotations

import logging

import pytest

from chrys.kernel.aixcoding import stream_stall
from chrys.kernel.aixcoding.stream_stall import effective_stall_timeout

_DETAIL_LOGGER = "aixcoding.detail.stream_stall"


@pytest.fixture(autouse=True)
def _clear_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(stream_stall.ENV_OVERRIDE, raising=False)


def test_legacy_default_maps_to_600() -> None:
    assert effective_stall_timeout(300.0) == 600.0
    assert effective_stall_timeout(300) == 600.0


@pytest.mark.parametrize("value", [1.0, 60.0, 120.0, 600.0, 900.0])
def test_explicit_values_are_preserved(value: float) -> None:
    assert effective_stall_timeout(value) == value


def test_none_passes_through(monkeypatch: pytest.MonkeyPatch) -> None:
    assert effective_stall_timeout(None) is None
    monkeypatch.setenv(stream_stall.ENV_OVERRIDE, "900")
    assert effective_stall_timeout(None) is None


@pytest.mark.parametrize("value", [60.0, 300.0, 900.0])
def test_env_override_wins(monkeypatch: pytest.MonkeyPatch, value: float) -> None:
    monkeypatch.setenv(stream_stall.ENV_OVERRIDE, "777")
    assert effective_stall_timeout(value) == 777.0


@pytest.mark.parametrize("raw", ["abc", "0", "-5", "nan", "inf", "-inf"])
def test_invalid_env_is_ignored_and_logged_to_detail(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    monkeypatch.setenv(stream_stall.ENV_OVERRIDE, raw)
    with caplog.at_level(5, logger=_DETAIL_LOGGER):
        assert effective_stall_timeout(300.0) == 600.0
    detail_records = [record for record in caplog.records if record.name == _DETAIL_LOGGER]
    assert detail_records, f"invalid override {raw!r} must be traceable in the detail log"
    assert all(record.levelno == 5 for record in detail_records)
    main_volume = [
        record
        for record in caplog.records
        if record.name.startswith("aixcoding.") and not record.name.startswith("aixcoding.detail")
    ]
    assert not main_volume, "technical events must not reach the main aixcoding log volume"


@pytest.mark.parametrize("raw", ["", "   "])
def test_blank_env_is_invalid_and_logged_to_detail(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    monkeypatch.setenv(stream_stall.ENV_OVERRIDE, raw)
    with caplog.at_level(5, logger=_DETAIL_LOGGER):
        assert effective_stall_timeout(300.0) == 600.0
    detail_records = [record for record in caplog.records if record.name == _DETAIL_LOGGER]
    assert detail_records, f"blank override {raw!r} must be traceable in the detail log"
    assert all(record.levelno == 5 for record in detail_records)
    main_volume = [
        record
        for record in caplog.records
        if record.name.startswith("aixcoding.") and not record.name.startswith("aixcoding.detail")
    ]
    assert not main_volume, "technical events must not reach the main aixcoding log volume"
    assert logging.getLogger(_DETAIL_LOGGER).level in (logging.NOTSET, 5, logging.DEBUG)


@pytest.mark.parametrize("raw", ["", "   "])
def test_blank_env_keeps_explicit_profile_value(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    monkeypatch.setenv(stream_stall.ENV_OVERRIDE, raw)
    with caplog.at_level(5, logger=_DETAIL_LOGGER):
        assert effective_stall_timeout(120.0) == 120.0
    assert [record for record in caplog.records if record.name == _DETAIL_LOGGER]


def test_unset_env_is_silent(caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(stream_stall.ENV_OVERRIDE, raising=False)
    with caplog.at_level(5, logger=_DETAIL_LOGGER):
        assert effective_stall_timeout(300.0) == 600.0
    assert not [record for record in caplog.records if record.name == _DETAIL_LOGGER]
