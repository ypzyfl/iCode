# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Workflow-node entry regression: ``build_kernel_node`` reads the model, maps it and wires the value.

The tests drive the real ``build_kernel_node`` and assert what the real build handed
the two downstream consumers — the local-storage ``WireRecipe`` inside the node's
``client_kwargs`` and the executor ``AttemptRunner``'s ``stream_timeout`` — never a
pre-mapped value computed by the test itself.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from _entry_harness import _DETAIL_LOGGER, _MODULE, ENV_OVERRIDE, assert_fallback_logged, build_workflow_node

from chrys.service.mcp.cache import MCPConnectionCache


@pytest.fixture(autouse=True)
def _clear_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(ENV_OVERRIDE, raising=False)


async def test_workflow_node_build_maps_default_profile_to_600(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = MCPConnectionCache()
    parts = await build_workflow_node(monkeypatch, tmp_path, cache)
    try:
        assert parts.run_kwargs["client_kwargs"]["wire_retry_policy"].stall_timeout_seconds == 600.0
        assert parts.backend._attempts._stream_timeout() == 600.0
    finally:
        await parts.backend.owner.aclose()
        await cache.close_all()


async def test_workflow_node_build_preserves_explicit_read_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = MCPConnectionCache()
    parts = await build_workflow_node(monkeypatch, tmp_path, cache, http_read_timeout=120.0)
    try:
        assert parts.run_kwargs["client_kwargs"]["wire_retry_policy"].stall_timeout_seconds == 120.0
        assert parts.backend._attempts._stream_timeout() == 120.0
    finally:
        await parts.backend.owner.aclose()
        await cache.close_all()


async def test_workflow_node_build_applies_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_OVERRIDE, "777")
    cache = MCPConnectionCache()
    parts = await build_workflow_node(monkeypatch, tmp_path, cache)
    try:
        assert parts.run_kwargs["client_kwargs"]["wire_retry_policy"].stall_timeout_seconds == 777.0
        assert parts.backend._attempts._stream_timeout() == 777.0
    finally:
        await parts.backend.owner.aclose()
        await cache.close_all()


async def test_workflow_node_build_falls_back_to_profile_when_module_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv(ENV_OVERRIDE, "900")
    monkeypatch.setitem(sys.modules, _MODULE, None)
    cache = MCPConnectionCache()
    parts = None
    try:
        with caplog.at_level(5, logger=_DETAIL_LOGGER):
            parts = await build_workflow_node(monkeypatch, tmp_path, cache)
        assert parts.run_kwargs["client_kwargs"]["wire_retry_policy"].stall_timeout_seconds == 300.0
        assert parts.backend._attempts._stream_timeout() == 300.0
    finally:
        if parts is not None:
            await parts.backend.owner.aclose()
        await cache.close_all()
    assert_fallback_logged(caplog)
