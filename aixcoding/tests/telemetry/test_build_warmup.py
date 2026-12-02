# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""One build's concurrent sub-agents share the Git-info wait and keep their factory order."""

from __future__ import annotations

import asyncio
import threading
from dataclasses import replace

import pytest

import chrys.service.aixcoding.telemetry.model as model

_WAIT = 15
_WORKSPACE = "/workspace"


def _enable_telemetry_with_a_blocked_collection(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[asyncio.Event, threading.Event, list[str]]:
    """Telemetry on; ``collect_git_info`` records its calls and blocks until the test releases it.

    Returns the loop-side event saying a collection started, the release switch and the
    list of collected workspaces.
    """
    settings = model.load_settings()
    monkeypatch.setattr(model, "load_settings", lambda *args, **kwargs: replace(settings, enabled=True))
    loop = asyncio.get_running_loop()
    started = asyncio.Event()
    release = threading.Event()
    collections: list[str] = []

    def collect_git_info(cwd: str) -> None:
        collections.append(cwd)
        loop.call_soon_threadsafe(started.set)
        release.wait(_WAIT)

    monkeypatch.setattr(model, "collect_git_info", collect_git_info)
    return started, release, collections


def _start_builds(names: tuple[str, ...], reached: list[str]) -> list[asyncio.Task[str]]:
    """One build per name, prepared concurrently like the sub-agents of one agent.

    ``reached`` records the names in the order their factories ran.
    """

    async def factory(name: str) -> str:
        reached.append(name)
        return name

    return [asyncio.create_task(model.for_agent_build(factory, name, _WORKSPACE)(name)) for name in names]


async def test_builds_of_one_workspace_collect_git_info_once_and_reach_their_factories_in_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each build waits for the workspace's Git facts before its factory runs.

    One collection serves every build of that workspace, and however long it takes, the
    factories run in the order the builds asked: a collection per build would end in thread
    order, and a sub-agent batch lists its clients by that order.
    """
    started, release, collections = _enable_telemetry_with_a_blocked_collection(monkeypatch)
    reached: list[str] = []
    builds = _start_builds(("Child0", "Child1", "Child2"), reached)
    try:
        await asyncio.wait_for(started.wait(), _WAIT)
    finally:
        release.set()

    assert await asyncio.wait_for(asyncio.gather(*builds), _WAIT) == ["Child0", "Child1", "Child2"]
    assert reached == ["Child0", "Child1", "Child2"]
    assert collections == [_WORKSPACE]


async def test_a_cancelled_build_leaves_the_shared_collection_to_the_others(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cancelling one build must not cancel the collection the other builds still await."""
    started, release, collections = _enable_telemetry_with_a_blocked_collection(monkeypatch)
    first, second = _start_builds(("Child0", "Child1"), [])
    try:
        await asyncio.wait_for(started.wait(), _WAIT)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
    finally:
        release.set()

    assert await asyncio.wait_for(second, _WAIT) == "Child1"
    assert collections == [_WORKSPACE]
