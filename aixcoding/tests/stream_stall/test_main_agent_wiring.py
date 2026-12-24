# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Main-agent entry regression: ``builder.build_agent`` reads the profile, maps it and wires the value.

The tests drive the real ``build_agent`` and assert what the real build handed the
downstream consumers (``TurnBindings``, its ``AttemptRunner`` and its local-storage
``WireRecipe``) — never a pre-mapped value computed by the test itself.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from _entry_harness import _DETAIL_LOGGER, _MODULE, ENV_OVERRIDE, EntryBuild, assert_fallback_logged

from chrys.service.mcp.cache import MCPConnectionCache


@pytest.fixture(autouse=True)
def _clear_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(ENV_OVERRIDE, raising=False)


async def test_main_agent_build_maps_default_profile_to_600(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    probe = EntryBuild(tmp_path)
    probe.install(monkeypatch)
    cache = MCPConnectionCache()
    result = None
    try:
        result = await probe.build(cache)
        assert result.active_profile.http_read_timeout == 300.0
        bindings = result.bindings
        # builder.py wiring: TurnBindings(stream_attempt_timeout=effective_stall_timeout(...))
        assert bindings._stream_attempt_timeout == 600.0
        # run/bindings.py service-side storage: AttemptRunner(stream_timeout=lambda: ...)
        assert bindings._attempts._stream_timeout() == 600.0
        # run/bindings.py local storage: WireRecipe(stall_timeout_seconds=...)
        assert bindings._build_wire_retry_policy().stall_timeout_seconds == 600.0
    finally:
        if result is not None:
            await result.prepared.aclose()
        await cache.close_all()


async def test_main_agent_build_preserves_explicit_read_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = EntryBuild(tmp_path, main_http_read_timeout=120.0)
    probe.install(monkeypatch)
    cache = MCPConnectionCache()
    result = None
    try:
        result = await probe.build(cache)
        assert result.active_profile.http_read_timeout == 120.0
        bindings = result.bindings
        assert bindings._stream_attempt_timeout == 120.0
        assert bindings._attempts._stream_timeout() == 120.0
        assert bindings._build_wire_retry_policy().stall_timeout_seconds == 120.0
    finally:
        if result is not None:
            await result.prepared.aclose()
        await cache.close_all()


async def test_main_agent_build_applies_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_OVERRIDE, "777")
    probe = EntryBuild(tmp_path)
    probe.install(monkeypatch)
    cache = MCPConnectionCache()
    result = None
    try:
        result = await probe.build(cache)
        bindings = result.bindings
        assert bindings._stream_attempt_timeout == 777.0
        assert bindings._attempts._stream_timeout() == 777.0
        assert bindings._build_wire_retry_policy().stall_timeout_seconds == 777.0
    finally:
        if result is not None:
            await result.prepared.aclose()
        await cache.close_all()


async def test_main_agent_build_falls_back_to_profile_when_module_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv(ENV_OVERRIDE, "900")
    monkeypatch.setitem(sys.modules, _MODULE, None)
    probe = EntryBuild(tmp_path)
    probe.install(monkeypatch)
    cache = MCPConnectionCache()
    result = None
    try:
        with caplog.at_level(5, logger=_DETAIL_LOGGER):
            result = await probe.build(cache)
        bindings = result.bindings
        assert bindings._stream_attempt_timeout == 300.0
        assert bindings._attempts._stream_timeout() == 300.0
        assert bindings._build_wire_retry_policy().stall_timeout_seconds == 300.0
    finally:
        if result is not None:
            await result.prepared.aclose()
        await cache.close_all()
    assert_fallback_logged(caplog)
