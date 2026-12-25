# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Skills panel regression tests for the read-only auto-root list.

Ported from the upstream ``tests/app/tui/screens/test_skills_config.py``
additions of the skills-config-dirs batch so the upstream contact surface
stays untouched; the panel itself is an upstream file, so these cases mount
it the same way the upstream suite does.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from textual.app import App, ComposeResult
from textual.widgets import Static

from chrys.app.tui.screens.agents.panels.skills import SkillDirCard, SkillsConfigPanel
from chrys.service.profiles.agents.schema import SkillsConfig


class _SkillsPanelApp(App):
    def compose(self) -> ComposeResult:
        yield Static("placeholder")


@pytest.fixture(autouse=True)
def _english_system_locale(monkeypatch: pytest.MonkeyPatch) -> None:
    """Assert on English panel prose regardless of the machine's language (mirrors tests/conftest).

    The upstream suite installs this autouse; the customization suite has no shared
    equivalent yet, so the ported assertions pin ``system`` to en-US here.
    """
    from chrys.foundation.i18n import locale as locale_module

    monkeypatch.setattr(locale_module, "_system_locale_name", lambda: "en-US")


async def test_auto_load_checkboxes_are_gone() -> None:
    """The two asymmetric .agents checkboxes are replaced by the read-only auto-root list."""
    app = _SkillsPanelApp()
    async with app.run_test(size=(120, 40)) as pilot:
        panel = SkillsConfigPanel(SkillsConfig())
        await app.mount(panel)
        await pilot.pause()

        assert len(panel.query("#sk-auto-load-agents")) == 0
        assert len(panel.query("#sk-auto-load-cwd")) == 0
        assert len(panel.query("#sk-auto-roots")) == 1
        assert len(panel.query(".sk-auto-root-row")) > 0


async def test_panel_lists_auto_roots_in_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Rows show source, path and status in scan order, including the working-folder gate."""
    home = tmp_path / "home"
    cwd = tmp_path / "project"
    extra = tmp_path / "extra"
    (home / ".aixcoding" / "skills").mkdir(parents=True)
    (cwd / ".aixcoding" / "skills").mkdir(parents=True)
    (cwd / ".agents" / "skills").mkdir(parents=True)
    (extra / ".agents" / "skills").mkdir(parents=True)
    fake_platform = SimpleNamespace(
        config_dir=home / ".chrys",
        aixcoding_dir=home / ".aixcoding",
        app_data_dir=home / "app-data",
        is_macos=False,
        is_windows=False,
        is_linux=True,
    )
    monkeypatch.setattr("chrys.foundation.platform.get_platform", lambda: fake_platform)
    monkeypatch.setattr("chrys.service.skills.adapter.user_agents_dir", lambda: home / ".agents")

    app = _SkillsPanelApp()
    async with app.run_test(size=(120, 40)) as pilot:
        panel = SkillsConfigPanel(
            SkillsConfig(),
            workspace_cwd=str(cwd),
            workspace_roots=[str(cwd), str(extra)],
            workdir_skills_enabled=False,
        )
        await app.mount(panel)
        await pilot.pause()

        rows = [label.render().plain for label in panel.query(".sk-auto-root-row")]

    cwd_aixcoding = f"Workspace AIxCoding: {(cwd / '.aixcoding' / 'skills').resolve()} — Searched"
    user_aixcoding = f"AIxCoding user: {(home / '.aixcoding' / 'skills').resolve()} — Searched"
    user_agents = f"User agents: {(home / '.agents' / 'skills').resolve()} — Not found"
    cwd_agents = (
        f"Working folder agents: {(cwd / '.agents' / 'skills').resolve()} — "
        "Not searched: working directory skills are off in Settings"
    )
    workspace_agents = (
        f"Workspace folder agents: {(extra / '.agents' / 'skills').resolve()} — "
        "Not searched: working directory skills are off in Settings"
    )
    for expected in (cwd_aixcoding, user_aixcoding, user_agents, cwd_agents, workspace_agents):
        assert expected in rows
    assert rows.index(cwd_aixcoding) < rows.index(user_aixcoding) < rows.index(user_agents) < rows.index(cwd_agents)
    assert rows.index(cwd_agents) < rows.index(workspace_agents)
    assert rows[0].startswith("Chrys user: ") and rows[0].endswith("— Not found")


@pytest.mark.parametrize(
    "flags",
    [
        {},
        {
            "auto_load_user_agents_skills": False,
            "auto_load_cwd_agents_skills": False,
            "auto_load_aixcoding_user_skills": False,
            "auto_load_aixcoding_cwd_skills": False,
        },
        {
            "auto_load_user_agents_skills": False,
            "auto_load_cwd_agents_skills": True,
            "auto_load_aixcoding_user_skills": False,
            "auto_load_aixcoding_cwd_skills": True,
        },
    ],
)
async def test_get_config_preserves_all_auto_load_flags(flags: dict[str, bool]) -> None:
    """Saving the panel keeps every auto-load flag from the profile, including false values."""
    app = _SkillsPanelApp()
    async with app.run_test(size=(120, 40)) as pilot:
        panel = SkillsConfigPanel(SkillsConfig(**flags))
        await app.mount(panel)
        await pilot.pause()

        config = panel.get_config()

    assert config.auto_load_user_agents_skills is flags.get("auto_load_user_agents_skills", True)
    assert config.auto_load_cwd_agents_skills is flags.get("auto_load_cwd_agents_skills", True)
    assert config.auto_load_aixcoding_user_skills is flags.get("auto_load_aixcoding_user_skills", True)
    assert config.auto_load_aixcoding_cwd_skills is flags.get("auto_load_aixcoding_cwd_skills", True)


async def test_skill_card_preview_note_names_the_settings_switch(tmp_path: Path) -> None:
    """The working-folder preview note no longer points at the removed checkboxes."""
    ws = tmp_path / "ws"
    (ws / ".agents" / "skills").mkdir(parents=True)
    app = _SkillsPanelApp()
    async with app.run_test(size=(120, 40)) as pilot:
        card = SkillDirCard(".agents/skills", index=0, workspace_cwd=str(ws))
        await app.mount(card)
        await pilot.pause()

        note = card._preview_extra_note((ws / ".agents" / "skills").resolve())

    assert "Load working directory skills is on under Settings" in note
    assert "Load skills from" not in note


async def test_auto_root_rows_sanitize_control_characters() -> None:
    """A root path with control characters or lone surrogates renders as safe text."""
    from chrys.app.tui.i18n import widget_localizer
    from chrys.service.aixcoding.skill_paths import SkillRootEntry, SkillRootSource

    app = _SkillsPanelApp()
    async with app.run_test(size=(120, 40)) as pilot:
        panel = SkillsConfigPanel(SkillsConfig())
        await app.mount(panel)
        await pilot.pause()

        entry = SkillRootEntry(source=SkillRootSource.AGENTS_USER, path="/tmp/bad\x1b[31m\ud800", exists=True)
        line = panel._format_auto_root_entry(entry, widget_localizer(panel))

    assert "\x1b" not in line
    assert "\ud800" not in line
    assert line.startswith("User agents: ")


async def test_auto_root_failure_renders_visible_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    """A failure while listing auto roots shows a visible fallback row instead of an empty section."""
    import chrys.service.aixcoding.skill_paths as skill_paths_module

    def _fail(*args: object, **kwargs: object) -> list[object]:
        raise RuntimeError("boom")

    monkeypatch.setattr(skill_paths_module, "skill_root_entries", _fail)
    app = _SkillsPanelApp()
    async with app.run_test(size=(120, 40)) as pilot:
        panel = SkillsConfigPanel(SkillsConfig())
        await app.mount(panel)
        await pilot.pause()

        rows = [label.render().plain for label in panel.query("#sk-auto-roots .sk-auto-root-row")]

    assert rows == ["Auto-loaded directories could not be listed"]
