# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behaviour anchors for the automatic skill roots shown in the Skills panel.

``skill_root_entries`` must stay in lockstep with the automatic roots the
upstream loader actually scans (``adapter._collect_skill_paths``): same order,
same de-duplication, same profile/global gates.  The anchor test calls the real
upstream function and compares its path list with the entries reported as
searched; the other cases cover status, enumeration and degradation.
"""

from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import pytest
from aixcoding.tests.skills._symlinks import junction_or_skip, symlink_or_skip

import chrys.service.aixcoding.skill_paths as skill_paths
import chrys.service.skills.adapter as skills_adapter
from chrys.foundation import platform as platform_module
from chrys.foundation.models.session_env import SessionEnvironment
from chrys.foundation.models.workspace import Workspace
from chrys.service.aixcoding.skill_paths import (
    SkillRootEntry,
    SkillRootGate,
    SkillRootSource,
    skill_root_entries,
)
from chrys.service.profiles.agents.schema import SkillsConfig
from chrys.service.skills.adapter import _collect_skill_paths

SKILL_MD = "---\nname: demo\ndescription: A demo skill.\n---\n\nDo things.\n"


def _fake_home(monkeypatch: pytest.MonkeyPatch, home: Path) -> None:
    pinned = dataclasses.replace(platform_module.get_platform(), config_dir=home / ".chrys")
    monkeypatch.setattr(platform_module, "get_platform", lambda: pinned)
    monkeypatch.setattr(skill_paths, "user_aixcoding_dir", lambda: home / ".aixcoding")
    monkeypatch.setattr(skill_paths, "desktop_app_data_dir", lambda: home / "app-data")
    monkeypatch.setattr(skills_adapter, "user_agents_dir", lambda: home / ".agents")


def _place_skill(root: Path, skill_name: str = "demo") -> Path:
    skill_dir = root / skill_name
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(SKILL_MD, encoding="utf-8")
    return root


def _place_desktop_skill(app_data: Path, environment: str, account: str) -> Path:
    container = app_data / "AIxCoding"
    if environment:
        container = container / environment
    root = container / "users" / account / "private" / "skills" / "system"
    return _place_skill(root)


def _make_runtime(cwd: Path, workspace_folders: tuple[str, ...] = ()) -> SessionEnvironment:
    return SessionEnvironment.capture(
        workspace=Workspace.from_cwd(str(cwd)),
        workspace_folders=workspace_folders,
    )


def _entry(entries: list[SkillRootEntry], source: SkillRootSource, path: str) -> SkillRootEntry:
    matches = [entry for entry in entries if entry.source is source and entry.path == path]
    assert len(matches) == 1, f"expected one {source} entry at {path}, got {matches}"
    return matches[0]


def _populate_roots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    home = tmp_path / "home"
    cwd = tmp_path / "project"
    extra = tmp_path / "extra"
    _place_skill(home / ".chrys" / "skills")
    _place_skill(home / ".aixcoding" / "skills")
    (home / ".aixcoding" / "market-skills").mkdir(parents=True)
    _place_skill(home / ".aixcoding" / "team-skills" / "alpha")
    _place_skill(home / ".aixcoding" / "team-skills" / "beta")
    _place_skill(home / ".aixcoding_intellij" / "skills")
    (home / ".aixcoding_intellij" / "market-skills").mkdir(parents=True)
    _place_skill(home / ".aixcoding_intellij" / "team-skills" / "ide-team")
    _place_desktop_skill(home / "app-data", "development", "u-1")
    _place_skill(home / ".agents" / "skills")
    _place_skill(cwd / ".aixcoding" / "skills")
    _place_skill(cwd / ".agents" / "skills")
    _place_skill(extra / ".agents" / "skills")
    _fake_home(monkeypatch, home)
    return home, cwd, extra


# --- Behaviour anchor: searched entries == upstream automatic roots -----------


@pytest.mark.parametrize(
    ("config_kwargs", "workdir_skills_enabled"),
    [
        ({}, True),
        ({}, False),
        ({"auto_load_user_agents_skills": False}, True),
        ({"auto_load_cwd_agents_skills": False}, True),
        ({"auto_load_aixcoding_user_skills": False}, True),
        ({"auto_load_aixcoding_cwd_skills": False}, True),
        (
            {
                "auto_load_user_agents_skills": False,
                "auto_load_cwd_agents_skills": False,
                "auto_load_aixcoding_user_skills": False,
                "auto_load_aixcoding_cwd_skills": False,
            },
            False,
        ),
    ],
)
def test_entries_match_upstream_auto_root_order(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    config_kwargs: dict[str, bool],
    workdir_skills_enabled: bool,
) -> None:
    _home, cwd, extra = _populate_roots(tmp_path, monkeypatch)
    config = SkillsConfig(**config_kwargs)

    upstream = _collect_skill_paths(
        config,
        _make_runtime(cwd, workspace_folders=(str(extra),)),
        workdir_skills_enabled=workdir_skills_enabled,
    )
    entries = skill_root_entries(
        config,
        workspace_cwd=str(cwd),
        workspace_roots=[str(cwd), str(extra)],
        workdir_skills_enabled=workdir_skills_enabled,
    )

    assert [entry.path for entry in entries if entry.searched] == upstream


def test_entries_match_upstream_without_workspace_folders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An Unspecified workspace has no reference folders: the loader scans none and the panel lists none."""
    _home, cwd, _extra = _populate_roots(tmp_path, monkeypatch)
    config = SkillsConfig()

    upstream = _collect_skill_paths(
        config,
        _make_runtime(cwd, workspace_folders=()),
        workdir_skills_enabled=True,
    )
    entries = skill_root_entries(
        config,
        workspace_cwd=str(cwd),
        workspace_roots=(),
        workdir_skills_enabled=True,
    )

    assert [entry.path for entry in entries if entry.searched] == upstream
    assert all(entry.source is not SkillRootSource.AGENTS_WORKSPACE for entry in entries)


def test_gated_user_agents_alias_does_not_hide_scanned_workspace_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A gated-off root must not claim identity against a scanned workspace folder alias of the same directory."""
    home = tmp_path / "home"
    cwd = tmp_path / "project"
    extra = tmp_path / "extra"
    shared = _place_skill(home / ".agents" / "skills")
    cwd.mkdir()
    (extra / ".agents").mkdir(parents=True)
    alias_link = extra / ".agents" / "skills"
    if sys.platform == "win32":
        junction_or_skip(alias_link, shared)
    else:
        symlink_or_skip(alias_link, shared, target_is_directory=True)
    _fake_home(monkeypatch, home)
    config = SkillsConfig(auto_load_user_agents_skills=False)

    upstream = _collect_skill_paths(
        config,
        _make_runtime(cwd, workspace_folders=(str(extra),)),
        workdir_skills_enabled=True,
    )
    entries = skill_root_entries(
        config,
        workspace_cwd=str(cwd),
        workspace_roots=[str(cwd), str(extra)],
        workdir_skills_enabled=True,
    )

    alias = str(shared.resolve())
    assert alias in upstream
    assert [entry.path for entry in entries if entry.searched] == upstream
    assert _entry(entries, SkillRootSource.AGENTS_USER, alias).gate is SkillRootGate.AGENTS_USER_OFF
    assert _entry(entries, SkillRootSource.AGENTS_WORKSPACE, alias).searched


def test_profile_path_duplicate_of_fixed_root_keeps_panel_row(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A profile path duplicating a fixed root makes the loader drop the automatic copy; the panel still lists it."""
    home, cwd, _extra = _populate_roots(tmp_path, monkeypatch)
    agents_user = str((home / ".agents" / "skills").resolve())
    config = SkillsConfig(paths=[agents_user])

    upstream = _collect_skill_paths(
        config,
        _make_runtime(cwd, workspace_folders=()),
        workdir_skills_enabled=True,
    )
    entries = skill_root_entries(
        config,
        workspace_cwd=str(cwd),
        workspace_roots=(),
        workdir_skills_enabled=True,
    )

    assert upstream.count(agents_user) == 1
    assert upstream[0] == agents_user
    assert _entry(entries, SkillRootSource.AGENTS_USER, agents_user).searched
    assert [entry.path for entry in entries if entry.searched] != upstream


# --- Fixed and enumerated roots -----------------------------------------------


def test_fixed_roots_listed_when_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    cwd = tmp_path / "project"
    cwd.mkdir()
    _fake_home(monkeypatch, home)

    entries = skill_root_entries(SkillsConfig(), workspace_cwd=str(cwd), workdir_skills_enabled=True)

    fixed = [
        (SkillRootSource.CHRYS_USER, str((home / ".chrys" / "skills").resolve())),
        (SkillRootSource.AIXCODING_WORKSPACE, str((cwd / ".aixcoding" / "skills").resolve())),
        (SkillRootSource.AIXCODING_USER, str((home / ".aixcoding" / "skills").resolve())),
        (SkillRootSource.AIXCODING_USER, str((home / ".aixcoding" / "market-skills").resolve())),
        (SkillRootSource.AIXCODING_USER, str((home / ".aixcoding_intellij" / "skills").resolve())),
        (SkillRootSource.AIXCODING_USER, str((home / ".aixcoding_intellij" / "market-skills").resolve())),
        (SkillRootSource.AGENTS_USER, str((home / ".agents" / "skills").resolve())),
        (SkillRootSource.AGENTS_CWD, str((cwd / ".agents" / "skills").resolve())),
    ]
    assert [(entry.source, entry.path) for entry in entries] == fixed
    assert all(entry.exists is False for entry in entries)
    assert all(entry.searched for entry in entries)


def test_enumerated_roots_only_when_present(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    cwd = tmp_path / "project"
    cwd.mkdir()
    _fake_home(monkeypatch, home)

    without = skill_root_entries(SkillsConfig(), workspace_cwd=str(cwd), workdir_skills_enabled=True)
    assert all(entry.source is not SkillRootSource.DESKTOP_INSTALLED for entry in without)
    assert all("team-skills" not in entry.path for entry in without)

    _place_skill(home / ".aixcoding" / "team-skills" / "beta")
    _place_skill(home / ".aixcoding" / "team-skills" / "alpha")
    desktop_root = _place_desktop_skill(home / "app-data", "development", "u-1")
    extra = tmp_path / "extra"
    _place_skill(extra / ".agents" / "skills")

    entries = skill_root_entries(
        SkillsConfig(),
        workspace_cwd=str(cwd),
        workspace_roots=[str(extra)],
        workdir_skills_enabled=True,
    )

    team_paths = [entry.path for entry in entries if "team-skills" in entry.path]
    assert team_paths == [
        str((home / ".aixcoding" / "team-skills" / "alpha").resolve()),
        str((home / ".aixcoding" / "team-skills" / "beta").resolve()),
    ]
    assert _entry(entries, SkillRootSource.DESKTOP_INSTALLED, str(desktop_root.resolve())).exists is True
    assert _entry(entries, SkillRootSource.AGENTS_WORKSPACE, str((extra / ".agents" / "skills").resolve())).searched
    missing_folder = tmp_path / "missing"
    entries_without_folder = skill_root_entries(
        SkillsConfig(),
        workspace_cwd=str(cwd),
        workspace_roots=[str(missing_folder)],
        workdir_skills_enabled=True,
    )
    assert all(entry.source is not SkillRootSource.AGENTS_WORKSPACE for entry in entries_without_folder)


def test_duplicate_paths_deduped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    cwd = tmp_path / "project"
    _place_skill(cwd / ".agents" / "skills")
    _fake_home(monkeypatch, home)

    entries = skill_root_entries(
        SkillsConfig(),
        workspace_cwd=str(cwd),
        workspace_roots=[str(cwd), str(cwd)],
        workdir_skills_enabled=True,
    )

    cwd_agents = str((cwd / ".agents" / "skills").resolve())
    assert [entry.path for entry in entries].count(cwd_agents) == 1
    assert _entry(entries, SkillRootSource.AGENTS_CWD, cwd_agents).searched


# --- Gates ---------------------------------------------------------------------


def test_workdir_gate_off_marks_agents_cwd_and_workspace_roots_not_searched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    cwd = tmp_path / "project"
    extra = tmp_path / "extra"
    _place_skill(cwd / ".aixcoding" / "skills")
    _place_skill(cwd / ".agents" / "skills")
    _place_skill(extra / ".agents" / "skills")
    _fake_home(monkeypatch, home)

    entries = skill_root_entries(
        SkillsConfig(),
        workspace_cwd=str(cwd),
        workspace_roots=[str(cwd), str(extra)],
        workdir_skills_enabled=False,
    )

    assert _entry(entries, SkillRootSource.AGENTS_CWD, str((cwd / ".agents" / "skills").resolve())).gate is (
        SkillRootGate.WORKDIR_SKILLS_OFF
    )
    assert _entry(entries, SkillRootSource.AGENTS_WORKSPACE, str((extra / ".agents" / "skills").resolve())).gate is (
        SkillRootGate.WORKDIR_SKILLS_OFF
    )
    assert _entry(entries, SkillRootSource.AIXCODING_WORKSPACE, str((cwd / ".aixcoding" / "skills").resolve())).searched
    assert _entry(entries, SkillRootSource.AIXCODING_WORKSPACE, str((cwd / ".aixcoding" / "skills").resolve())).exists


def test_workdir_gate_off_does_not_gate_aixcoding_cwd_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    cwd = tmp_path / "project"
    cwd.mkdir()
    _fake_home(monkeypatch, home)

    entries = skill_root_entries(SkillsConfig(), workspace_cwd=str(cwd), workdir_skills_enabled=False)

    entry = _entry(entries, SkillRootSource.AIXCODING_WORKSPACE, str((cwd / ".aixcoding" / "skills").resolve()))
    assert entry.gate is None
    assert entry.searched


def test_profile_toggles_mark_sources_not_searched(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    cwd = tmp_path / "project"
    extra = tmp_path / "extra"
    _place_skill(home / ".aixcoding" / "skills")
    _place_desktop_skill(home / "app-data", "development", "u-1")
    _place_skill(cwd / ".aixcoding" / "skills")
    _place_skill(cwd / ".agents" / "skills")
    _place_skill(extra / ".agents" / "skills")
    _fake_home(monkeypatch, home)

    config = SkillsConfig(
        auto_load_user_agents_skills=False,
        auto_load_cwd_agents_skills=False,
        auto_load_aixcoding_user_skills=False,
        auto_load_aixcoding_cwd_skills=False,
    )
    entries = skill_root_entries(
        config,
        workspace_cwd=str(cwd),
        workspace_roots=[str(extra)],
        workdir_skills_enabled=True,
    )

    assert (
        _entry(entries, SkillRootSource.AIXCODING_WORKSPACE, str((cwd / ".aixcoding" / "skills").resolve())).gate
        is SkillRootGate.AIXCODING_CWD_OFF
    )
    user_root = _entry(entries, SkillRootSource.AIXCODING_USER, str((home / ".aixcoding" / "skills").resolve()))
    assert user_root.gate is SkillRootGate.AIXCODING_USER_OFF
    desktop_root = next(entry for entry in entries if entry.source is SkillRootSource.DESKTOP_INSTALLED)
    assert desktop_root.gate is SkillRootGate.AIXCODING_USER_OFF
    assert _entry(entries, SkillRootSource.AGENTS_USER, str((home / ".agents" / "skills").resolve())).gate is (
        SkillRootGate.AGENTS_USER_OFF
    )
    assert _entry(entries, SkillRootSource.AGENTS_CWD, str((cwd / ".agents" / "skills").resolve())).gate is (
        SkillRootGate.AGENTS_CWD_PROFILE_OFF
    )
    assert _entry(entries, SkillRootSource.AGENTS_WORKSPACE, str((extra / ".agents" / "skills").resolve())).gate is (
        SkillRootGate.AGENTS_CWD_PROFILE_OFF
    )
    assert _entry(entries, SkillRootSource.CHRYS_USER, str((home / ".chrys" / "skills").resolve())).searched


# --- Degradation ---------------------------------------------------------------


def test_unreadable_root_reports_missing_without_raising(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    cwd = tmp_path / "project"
    cwd.mkdir()
    _fake_home(monkeypatch, home)
    target = (home / ".chrys" / "skills").resolve()
    real_is_dir = Path.is_dir

    def _denied_is_dir(self: Path, *args: object, **kwargs: object) -> bool:
        if self == target:
            raise PermissionError("denied")
        return real_is_dir(self, *args, **kwargs)

    monkeypatch.setattr(Path, "is_dir", _denied_is_dir)

    entries = skill_root_entries(SkillsConfig(), workspace_cwd=str(cwd), workdir_skills_enabled=True)

    entry = _entry(entries, SkillRootSource.CHRYS_USER, str(target))
    assert entry.exists is False
    assert entry.searched


def test_no_workspace_cwd_skips_workspace_scoped_roots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    _fake_home(monkeypatch, home)

    entries = skill_root_entries(SkillsConfig())

    sources = {entry.source for entry in entries}
    assert SkillRootSource.CHRYS_USER in sources
    assert SkillRootSource.AGENTS_USER in sources
    assert SkillRootSource.AIXCODING_WORKSPACE not in sources
    assert SkillRootSource.AGENTS_CWD not in sources
    assert SkillRootSource.AGENTS_WORKSPACE not in sources
