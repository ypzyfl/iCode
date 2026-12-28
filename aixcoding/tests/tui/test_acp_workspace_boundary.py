# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Regression guards for the shared workspace-roots boundary of the agents config screen.

The Skills panel consumes loader-semantics roots (registered working dirs only),
but the ACP panel's cwd validation and the draft-store save validation consume
the same screen's shared ``workspace_roots`` as the full workspace boundary.
A multi-root workspace (primary cwd A + additional dir B) with an ACP working
directory under A must keep validating — the round-2 PR fix trimmed the shared
list and rejected A/tools as outside the workspace.
"""

from __future__ import annotations

from pathlib import Path

from aixcoding.tests.tui.conftest import wait_until
from textual.app import App, ComposeResult
from textual.widgets import Static, TabbedContent

from chrys.app.tui.screens.agents.agent_draft_store import validate_acp_draft
from chrys.app.tui.screens.agents.config import AgentsConfigScreen
from chrys.app.tui.screens.agents.panels.acp import AcpConfigPanel
from chrys.service.profiles.agents.registry import AgentProfileRegistry
from chrys.service.profiles.agents.schema import AcpAgentConfig, AgentProfile


class _Host(App):
    def compose(self) -> ComposeResult:
        yield Static("host")


def _profile(cwd: str = "", *, allow_external_cwd: bool = False) -> AgentProfile:
    return AgentProfile(
        name="demo",
        instructions="Follow the user's instructions.",
        acp=AcpAgentConfig(command="demo-agent", cwd=cwd, allow_external_cwd=allow_external_cwd),
    )


def _config(cwd: str, *, allow_external_cwd: bool = False) -> AcpAgentConfig:
    return AcpAgentConfig(command="demo-agent", cwd=cwd, allow_external_cwd=allow_external_cwd)


async def test_acp_cwd_under_primary_root_passes_validation(tmp_path: Path) -> None:
    """Multi-root workspace: the primary cwd stays a valid ACP boundary for the ACP panel."""
    primary = tmp_path / "a"
    additional = tmp_path / "b"
    primary.mkdir()
    additional.mkdir()
    registry = AgentProfileRegistry()
    registry.register(_profile())
    app = _Host()
    async with app.run_test(size=(120, 40)) as pilot:
        screen = AgentsConfigScreen(
            registry,
            current_profile="demo",
            initial_profile="demo",
            workspace_cwd=str(primary),
            workspace_roots=[str(primary), str(additional)],
            skills_workspace_roots=[str(additional)],
            workdir_skills_enabled=True,
            initial_tab="acp",
        )
        await app.push_screen(screen)
        tabs = screen.query_one("#ac-tabs", TabbedContent)
        tabs.active = "acp"
        assert await wait_until(
            lambda: bool(screen.query(AcpConfigPanel)),
            pilot=pilot,
            timeout=15,
        )
        panel = screen.query_one(AcpConfigPanel)
        assert panel._workspace_roots == [str(primary), str(additional)]

        under_primary = panel._validate_cwd(_config(str(primary / "tools")), str(primary / "tools"))
        under_additional = panel._validate_cwd(_config(str(additional / "tools")), str(additional / "tools"))
        outside = panel._validate_cwd(_config(str(tmp_path / "outside")), str(tmp_path / "outside"))
        external_allowed = panel._validate_cwd(
            _config(str(tmp_path / "outside"), allow_external_cwd=True), str(tmp_path / "outside")
        )

    assert under_primary == []
    assert under_additional == []
    assert len(outside) == 1
    assert external_allowed == []


def test_acp_draft_validation_uses_full_shared_roots(tmp_path: Path) -> None:
    """Draft save validation accepts a cwd under the primary root when both roots are given."""
    primary = tmp_path / "a"
    additional = tmp_path / "b"
    primary.mkdir()
    additional.mkdir()
    profile = _profile(cwd=str(primary / "tools"))

    full_roots = validate_acp_draft(
        "demo", profile, workspace_cwd=str(primary), workspace_roots=[str(primary), str(additional)]
    )
    trimmed_roots = validate_acp_draft("demo", profile, workspace_cwd=str(primary), workspace_roots=[str(additional)])

    assert full_roots == []
    assert trimmed_roots != []
