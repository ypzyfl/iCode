# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Wiring checks for the Skills panel's auto-root context (workspace roots + workdir gate)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from aixcoding.tests.tui.conftest import wait_until
from textual.app import App, ComposeResult
from textual.widgets import Static, TabbedContent

from chrys.app.tui.screens.agents.config import AgentsConfigScreen
from chrys.app.tui.screens.agents.panels.skills import SkillsConfigPanel
from chrys.app.tui.screens.main.config_actions import RuntimeConfigCallbacks, RuntimeConfigController
from chrys.app.tui.screens.main.state import MainScreenServices, MainScreenState
from chrys.foundation.events.bus import EventBus
from chrys.foundation.models.workspace import WorkingDir, Workspace
from chrys.service.profiles.agents.registry import AgentProfileRegistry
from chrys.service.profiles.agents.schema import AgentProfile


class _ConfigView:
    def __init__(self) -> None:
        self.pushed: list[object] = []

    def push_screen(self, screen: object, callback: object | None = None) -> None:
        self.pushed.append(screen)

    def notify(self, *args: object, **kwargs: object) -> None:
        pass

    def run_worker(self, *args: object, **kwargs: object) -> None:
        pass

    def open_runtime_details(self, *args: object, **kwargs: object) -> None:
        pass

    def open_usage(self, *args: object, **kwargs: object) -> None:
        pass

    def set_chat_profile(self, profile: str) -> None:
        pass

    def set_status_profile(self, profile: str, *, description: str = "") -> None:
        pass

    def focus_input(self) -> None:
        pass


def _make_object() -> Any:
    return object()


def _callbacks() -> RuntimeConfigCallbacks:
    return RuntimeConfigCallbacks(
        start_worker=lambda *args, **kwargs: None,
        set_profile_display=lambda _profile: None,
        update_subtitle=lambda: None,
        debug=lambda _key, _message="": None,
        notification_service=_make_object,
        settings_coordinator=_make_object,
        user_picked=lambda: None,
        pick_model=AsyncMock(),
    )


@pytest.mark.parametrize(
    ("gate", "expected"),
    [
        (SimpleNamespace(settings=SimpleNamespace(workdir_skills_enabled=True)), True),
        (SimpleNamespace(settings=SimpleNamespace(workdir_skills_enabled=False)), False),
        (None, False),
    ],
)
def test_config_actions_forward_workdir_gate(gate: Any, expected: bool) -> None:
    """Opening F2 reads the global working-directory skills gate, defaulting to off."""
    view = _ConfigView()
    controller = RuntimeConfigController(
        state=MainScreenState(),
        services=MainScreenServices(
            bus=EventBus(),
            agent_registry=AgentProfileRegistry(),
            settings_handle=gate,
        ),
        view=view,  # type: ignore[arg-type]
        callbacks=_callbacks(),
    )

    controller.open_agent_config()

    assert len(view.pushed) == 1
    screen = view.pushed[0]
    assert isinstance(screen, AgentsConfigScreen)
    assert screen._workdir_skills_enabled is expected


@pytest.mark.parametrize(
    ("registered", "session_dirs"),
    [
        (False, True),
        (True, True),
        (True, False),
    ],
    ids=["unspecified", "registered-additional", "registered-single-root"],
)
def test_config_actions_forward_split_workspace_roots(tmp_path: Path, registered: bool, session_dirs: bool) -> None:
    """The shared screen keeps the full workspace boundary; only Skills gets loader-semantics roots."""
    cwd = tmp_path / "cwd"
    extra = tmp_path / "extra"
    dirs = [WorkingDir(path=str(extra))] if session_dirs else []
    state = MainScreenState()
    state.workspace_marker.current_cwd = str(cwd)
    state.workspace.roots = [str(cwd), *(d.path for d in dirs)]
    if registered:
        state.workspace.membership = Workspace(
            primary_cwd=str(cwd),
            working_dirs=dirs,
            id="ws-1",
        )
    view = _ConfigView()
    controller = RuntimeConfigController(
        state=state,
        services=MainScreenServices(bus=EventBus(), agent_registry=AgentProfileRegistry()),
        view=view,  # type: ignore[arg-type]
        callbacks=_callbacks(),
    )

    controller.open_agent_config()

    screen = view.pushed[0]
    assert isinstance(screen, AgentsConfigScreen)
    expected_shared = [str(cwd), *(d.path for d in dirs)]
    assert screen._workspace_roots == expected_shared
    assert screen._skills_workspace_roots == ([d.path for d in dirs] if registered else [])


class _Host(App):
    def compose(self) -> ComposeResult:
        yield Static("host")


async def test_agents_config_screen_forwards_skill_root_context(tmp_path: Path) -> None:
    """The screen keeps the shared roots intact and hands the skills-only roots to the Skills panel."""
    additional = tmp_path / "extra"
    additional.mkdir()
    registry = AgentProfileRegistry()
    registry.register(AgentProfile(name="demo", instructions="Follow the user's instructions."))
    app = _Host()
    async with app.run_test(size=(120, 40)) as pilot:
        screen = AgentsConfigScreen(
            registry,
            current_profile="demo",
            initial_profile="demo",
            workspace_cwd=str(tmp_path),
            workspace_roots=[str(tmp_path), str(additional)],
            skills_workspace_roots=[str(additional)],
            workdir_skills_enabled=True,
            initial_tab="skills",
        )
        await app.push_screen(screen)
        tabs = screen.query_one("#ac-tabs", TabbedContent)
        tabs.active = "skills"
        assert await wait_until(
            lambda: bool(screen.query(SkillsConfigPanel)),
            pilot=pilot,
            timeout=15,
        )
        panel = screen.query_one(SkillsConfigPanel)
        assert screen._workspace_roots == [str(tmp_path), str(additional)]
        assert panel._workspace_cwd == str(tmp_path)
        assert panel._workspace_roots == [str(additional)]
        assert panel._workdir_skills_enabled is True
