# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Sub-agent entry regression: the real registration reads the child profile, maps it and wires the value.

The tests drive the real ``build_agent`` with a registered ``Explore`` child, capture what
the real ``SubAgentTools._prepare`` passes into ``_make_tool``, then invoke the tool once so
the value's propagation into ``KernelSubAgentPolicy`` and the local-storage ``WireRecipe``
is observed at those constructors.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from _entry_harness import (
    _DETAIL_LOGGER,
    _MODULE,
    ENV_OVERRIDE,
    EntryBuild,
    assert_fallback_logged,
    capture_make_tool,
    capture_policy_and_recipe,
    invoke_sub_agent,
)

from chrys.service.mcp.cache import MCPConnectionCache


@pytest.fixture(autouse=True)
def _clear_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(ENV_OVERRIDE, raising=False)


async def test_sub_agent_registration_maps_default_profile_to_600(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = EntryBuild(tmp_path, sub_agents=True)
    probe.install(monkeypatch)
    make_tool_calls = capture_make_tool(monkeypatch)
    policy_timeouts, recipe_timeouts = capture_policy_and_recipe(monkeypatch)
    cache = MCPConnectionCache()
    result = None
    try:
        result = await probe.build(cache)
        # tools.py wiring: _make_tool(..., stream_attempt_timeout=effective_stall_timeout(...))
        assert make_tool_calls == [("Explore", 600.0)]
        answer = await invoke_sub_agent(result)
        assert "No more scripted responses" in answer  # the child ran to its model answer
        # KernelSubAgentPolicy(stream_attempt_timeout=...) and WireRecipe(stall_timeout_seconds=...)
        assert policy_timeouts == [600.0]
        assert recipe_timeouts == [600.0]
    finally:
        if result is not None:
            await result.prepared.aclose()
        await cache.close_all()


async def test_sub_agent_registration_preserves_explicit_read_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = EntryBuild(tmp_path, sub_agents=True, sub_http_read_timeout=120.0)
    probe.install(monkeypatch)
    make_tool_calls = capture_make_tool(monkeypatch)
    policy_timeouts, recipe_timeouts = capture_policy_and_recipe(monkeypatch)
    cache = MCPConnectionCache()
    result = None
    try:
        result = await probe.build(cache)
        assert make_tool_calls == [("Explore", 120.0)]
        answer = await invoke_sub_agent(result)
        assert "No more scripted responses" in answer
        assert policy_timeouts == [120.0]
        assert recipe_timeouts == [120.0]
    finally:
        if result is not None:
            await result.prepared.aclose()
        await cache.close_all()


async def test_sub_agent_registration_applies_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_OVERRIDE, "777")
    probe = EntryBuild(tmp_path, sub_agents=True)
    probe.install(monkeypatch)
    make_tool_calls = capture_make_tool(monkeypatch)
    policy_timeouts, recipe_timeouts = capture_policy_and_recipe(monkeypatch)
    cache = MCPConnectionCache()
    result = None
    try:
        result = await probe.build(cache)
        assert make_tool_calls == [("Explore", 777.0)]
        answer = await invoke_sub_agent(result)
        assert "No more scripted responses" in answer
        assert policy_timeouts == [777.0]
        assert recipe_timeouts == [777.0]
    finally:
        if result is not None:
            await result.prepared.aclose()
        await cache.close_all()


async def test_sub_agent_registration_falls_back_to_profile_when_module_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv(ENV_OVERRIDE, "900")
    monkeypatch.setitem(sys.modules, _MODULE, None)
    probe = EntryBuild(tmp_path, sub_agents=True)
    probe.install(monkeypatch)
    make_tool_calls = capture_make_tool(monkeypatch)
    policy_timeouts, recipe_timeouts = capture_policy_and_recipe(monkeypatch)
    cache = MCPConnectionCache()
    result = None
    try:
        with caplog.at_level(5, logger=_DETAIL_LOGGER):
            result = await probe.build(cache)
        assert make_tool_calls == [("Explore", 300.0)]
        answer = await invoke_sub_agent(result)
        assert "No more scripted responses" in answer
        assert policy_timeouts == [300.0]
        assert recipe_timeouts == [300.0]
    finally:
        if result is not None:
            await result.prepared.aclose()
        await cache.close_all()
    assert_fallback_logged(caplog)
