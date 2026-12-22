# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""AIxCoding local skill roots consumed by the upstream skill loader.

The desktop client (agent_studio, ``apps/desktop/src/main/local-skill-layout.ts``
is its authoritative layout) shares hand-placed skills with this CLI through a
file-system contract: ``SKILL.md`` directories under two HOME trees and one
per-workspace root.  This module is the CLI side of that contract — it only
reads those roots and never writes to them.

Trees and roots, in the scan order agreed with the desktop client
(``runtime-composition.ts`` puts the workspace root first, then the user trees):

* ``<workspace>/.aixcoding/skills`` — project skills, tied to ``runtime.cwd``.
* ``~/.aixcoding/skills`` — hand-placed user skills.
* ``~/.aixcoding/market-skills`` — reserved desktop-client layout root.
* ``~/.aixcoding/team-skills/<team>`` — one root per immediate subdirectory
  (hidden entries, symbolic links, and Windows junctions skipped, sorted by
  name); enumeration failures yield no roots so a broken container cannot
  block a session.
* ``~/.aixcoding_intellij/...`` — the same three-root layout for IDE-managed
  skills.
* ``<appData>/AIxCoding/<environment>/users/<key>/private/skills/system`` —
  the desktop client's installed-skill storage, enumerated across every
  environment and every account (see :func:`desktop_installed_skill_paths`).

The installed storage is read as installed, not as enabled: the desktop's
per-skill ``enabled`` flag lives in its own index and only filters desktop
sessions, so a skill the user disabled there is still discovered here
(decision of 2026-11-18; both the IntelliJ plugin and this CLI scan the
directory rather than parsing the desktop's internal state files).
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from chrys.foundation.models.session_env import SessionEnvironment
    from chrys.service.profiles.agents.schema import SkillsConfig

# AIxCoding logging (batches/logging-coverage): skill-root loading is a
# background degrade (skills silently absent when it fails), so everything
# here is detail-only on the aixcoding tree (ADR-0017, DEVELOPMENT.md §9).
_detail_log = logging.getLogger("aixcoding.detail.skills")
_DETAIL_LEVEL = 5  # mirrors diagnostics.logging_support (session.py precedent)

# Directory names of the desktop-client local skill layout.
_TREE_NAME = ".aixcoding"
_INTELLIJ_TREE_NAME = ".aixcoding_intellij"
_SKILLS_SUBDIRECTORY = "skills"
_MARKET_SKILLS_SUBDIRECTORY = "market-skills"
_TEAM_SKILLS_SUBDIRECTORY = "team-skills"

# The desktop client's own application directory and its installed-skill storage.
_DESKTOP_APP_DIRECTORY = "AIxCoding"
_DESKTOP_SKILLS_PARTS = ("private", "skills", "system")


def user_aixcoding_dir() -> Path:
    """Return the AIxCoding user directory (``~/.aixcoding``).

    Module-level helper for the same monkeypatch/testing reasons as the
    upstream :func:`chrys.service.skills.adapter.user_agents_dir`; the value
    comes from the platform singleton so the tests' config-dir redirect covers
    it automatically.
    """
    from chrys.foundation.platform import get_platform

    return get_platform().aixcoding_dir


def desktop_app_data_dir() -> Path:
    """Return the OS application-data parent the desktop client writes under.

    Same platform-singleton indirection as :func:`user_aixcoding_dir`, so the
    tests' config-dir redirect covers it too.
    """
    from chrys.foundation.platform import get_platform

    return get_platform().app_data_dir


def _real_subdirectory_paths(container: Path, *, log_label: str) -> list[Path]:
    """Return each immediate real subdirectory of *container*, resolved.

    Mirrors the desktop client's container enumeration (``userTeamSkillRoots``
    and its external-root walk): hidden entries, symbolic links, and Windows
    junctions are skipped, results are sorted by name, an unreadable or
    missing container yields no roots, and one broken entry never removes the
    other roots.  *log_label* names the directory kind in the failure trace
    (team roots vs. desktop environment/account containers).
    """
    try:
        with os.scandir(container) as entries:
            found = sorted(entries, key=lambda entry: entry.name)
    except FileNotFoundError:
        # The common case: the user never created this tree — not an event.
        return []
    except OSError as exc:
        _detail_log.log(_DETAIL_LEVEL, "%s枚举失败：%s", log_label, exc)
        return []
    roots: list[Path] = []
    for entry in found:
        try:
            if entry.name.startswith(".") or entry.is_symlink() or entry.is_junction():
                continue
            if not entry.is_dir(follow_symlinks=False):
                continue
            roots.append(Path(entry.path).resolve())
        except OSError:
            continue
    return roots


def _team_skill_dirs(container: Path) -> list[str]:
    """Return each immediate team directory of *container* as a skill root.

    Stringified view of ``_real_subdirectory_paths`` — the desktop client's
    ``userTeamSkillRoots`` enumeration semantics live there.
    """
    return [str(root) for root in _real_subdirectory_paths(container, log_label="团队技能目录")]


def user_aixcoding_skill_paths(config: SkillsConfig) -> list[str]:
    """Return the HOME-level AIxCoding skill roots when the toggle is on.

    Covers both the ``.aixcoding`` tree and the ``.aixcoding_intellij`` mirror
    (IDE-managed skills), each with the three desktop-client root kinds in the
    desktop scan order, followed by the desktop client's installed-skill
    storage.  Hand-placed roots come first so they win a same-name conflict.
    """
    try:
        if not config.auto_load_aixcoding_user_skills:
            return []
        paths: list[str] = []
        base = user_aixcoding_dir().resolve()
        for tree in (base, base.parent / _INTELLIJ_TREE_NAME):
            paths.append(str((tree / _SKILLS_SUBDIRECTORY).resolve()))
            paths.append(str((tree / _MARKET_SKILLS_SUBDIRECTORY).resolve()))
            paths.extend(_team_skill_dirs(tree / _TEAM_SKILLS_SUBDIRECTORY))
        paths.extend(desktop_installed_skill_paths())
    except Exception:
        # Logged before the upstream adapter's own swallow (batches/logging-coverage
        # plan B): the record lands in the detail volume, then the original
        # exception propagates unchanged.
        _detail_log.log(_DETAIL_LEVEL, "读取 aixcoding 技能根目录（用户）失败。", exc_info=True)
        raise
    if paths:
        _detail_log.log(_DETAIL_LEVEL, "已登记 aixcoding 技能根目录（用户）：%s", ", ".join(paths))
    return paths


def desktop_installed_skill_paths() -> list[str]:
    """Return the desktop client's installed-skill roots, environment by environment.

    Mirrors the IntelliJ plugin's ``getDesktopInstalledSkillRoots``: the data
    root itself and each of its real subdirectories (normally one per release
    environment) are user containers; below each, every ``users/<key>`` account
    contributes ``private/skills/system`` when that is a real directory.
    Everything is read-only; the desktop's ``skill.json`` and
    ``active-candidates.json`` are never parsed, so an installed-but-disabled
    skill is still discovered.
    """
    data_root = desktop_app_data_dir() / _DESKTOP_APP_DIRECTORY
    try:
        if not data_root.is_dir():
            return []
    except OSError:
        # An unreadable data root (e.g. permission denied) yields no installed
        # roots — the hand-placed trees collected by the caller stay intact.
        return []
    roots: list[str] = []
    for user_container in [data_root, *_real_subdirectory_paths(data_root, log_label="桌面端环境目录")]:
        for account in _real_subdirectory_paths(user_container / "users", log_label="桌面端账号目录"):
            content_root = account.joinpath(*_DESKTOP_SKILLS_PARTS)
            try:
                if not content_root.is_dir() or content_root.is_symlink() or content_root.is_junction():
                    continue
            except OSError:
                continue
            roots.append(str(content_root))
    return roots


def cwd_aixcoding_skill_paths(config: SkillsConfig, runtime: SessionEnvironment | None) -> list[str]:
    """Return the workspace AIxCoding skill root when the toggle is on.

    Tied to the agent's ``SessionEnvironment`` (not ``os.getcwd()``) so it
    follows the workspace through soft restarts.  Deliberately independent of
    the project trust gate: the AIxCoding directory is a product-owned root,
    not repository-authored content (skills-aixcoding-dirs design decision 2).
    """
    try:
        if not config.auto_load_aixcoding_cwd_skills:
            return []
        if runtime is None or not runtime.cwd:
            return []
        paths = [str((Path(runtime.cwd) / _TREE_NAME / _SKILLS_SUBDIRECTORY).resolve())]
    except Exception:
        # Same contract as the user variant above: detail trace, then re-raise.
        _detail_log.log(_DETAIL_LEVEL, "读取 aixcoding 技能根目录（工作区）失败。", exc_info=True)
        raise
    _detail_log.log(_DETAIL_LEVEL, "已登记 aixcoding 技能根目录（工作区）：%s", ", ".join(paths))
    return paths


class SkillRootSource(StrEnum):
    """Where an automatically scanned skill root comes from."""

    CHRYS_USER = "chrys_user"
    AIXCODING_WORKSPACE = "aixcoding_workspace"
    AIXCODING_USER = "aixcoding_user"
    DESKTOP_INSTALLED = "desktop_installed"
    AGENTS_USER = "agents_user"
    AGENTS_CWD = "agents_cwd"
    AGENTS_WORKSPACE = "agents_workspace"


class SkillRootGate(StrEnum):
    """Why an automatic skill root is currently not searched."""

    AIXCODING_USER_OFF = "aixcoding_user_off"
    AIXCODING_CWD_OFF = "aixcoding_cwd_off"
    AGENTS_USER_OFF = "agents_user_off"
    AGENTS_CWD_PROFILE_OFF = "agents_cwd_profile_off"
    WORKDIR_SKILLS_OFF = "workdir_skills_off"


@dataclass(frozen=True)
class SkillRootEntry:
    """One automatic skill root as shown in the Skills settings panel."""

    source: SkillRootSource
    path: str
    exists: bool
    gate: SkillRootGate | None = None

    @property
    def searched(self) -> bool:
        """Return whether the loader actually scans this root."""
        return self.gate is None


def _is_directory(path: str) -> bool:
    try:
        return Path(path).is_dir()
    except OSError:
        # Unreadable roots degrade to "not found" (§9: display only, never blocks loading).
        return False


def skill_root_entries(
    config: SkillsConfig,
    *,
    workspace_cwd: str | None = None,
    workspace_roots: Sequence[str] = (),
    workdir_skills_enabled: bool = False,
) -> list[SkillRootEntry]:
    """Return every automatic skill root in the upstream scan order, with gates.

    Mirrors ``chrys.service.skills.adapter._collect_skill_paths`` for the
    automatic roots (profile ``paths`` are excluded: the panel edits them as
    cards).  Fixed roots are listed even when missing or gated off; enumerated
    roots (team subdirectories, desktop installed storage, workspace folders)
    only when their container yields them.  ``gate`` is ``None`` when the root
    is searched; otherwise it names the profile toggle or global setting that
    disables it.  Entries whose ``gate`` is ``None`` carry the same paths, in
    the same order, as the automatic roots ``_collect_skill_paths`` returns,
    with one exception: a profile ``paths`` entry that duplicates an automatic
    root makes the loader keep the profile copy and drop the automatic one
    (fixed roots dedupe by string, workspace folder roots by filesystem
    identity), while the panel still lists the automatic root row.
    """
    from chrys.foundation.models.workspace import path_identity
    from chrys.foundation.platform import get_platform

    entries: list[SkillRootEntry] = []
    shown: set[str] = set()
    scanned: set[str] = set()
    identities: set[str | tuple[int, int]] = set()

    def append_unique(source: SkillRootSource, path: str, gate: SkillRootGate | None) -> None:
        if gate is None:
            if path in scanned:
                return
            scanned.add(path)
            # Only roots the loader actually scans take part in identity dedupe;
            # a gated-off root is absent from the loader's scanned path list.
            identities.add(path_identity(path))
        elif path in shown:
            return
        shown.add(path)
        entries.append(SkillRootEntry(source=source, path=path, exists=_is_directory(path), gate=gate))

    chrys_user_dir = get_platform().config_dir / "skills"
    append_unique(SkillRootSource.CHRYS_USER, str(chrys_user_dir.expanduser().resolve()), None)

    cwd = workspace_cwd or None
    if cwd is not None:
        cwd_aixcoding = str((Path(cwd) / _TREE_NAME / _SKILLS_SUBDIRECTORY).resolve())
        aixcoding_cwd_gate = None if config.auto_load_aixcoding_cwd_skills else SkillRootGate.AIXCODING_CWD_OFF
        append_unique(SkillRootSource.AIXCODING_WORKSPACE, cwd_aixcoding, aixcoding_cwd_gate)

    aixcoding_user_gate = None if config.auto_load_aixcoding_user_skills else SkillRootGate.AIXCODING_USER_OFF
    base = user_aixcoding_dir().resolve()
    for tree in (base, base.parent / _INTELLIJ_TREE_NAME):
        append_unique(
            SkillRootSource.AIXCODING_USER,
            str((tree / _SKILLS_SUBDIRECTORY).resolve()),
            aixcoding_user_gate,
        )
        append_unique(
            SkillRootSource.AIXCODING_USER,
            str((tree / _MARKET_SKILLS_SUBDIRECTORY).resolve()),
            aixcoding_user_gate,
        )
        for team_dir in _team_skill_dirs(tree / _TEAM_SKILLS_SUBDIRECTORY):
            append_unique(SkillRootSource.AIXCODING_USER, team_dir, aixcoding_user_gate)
    for installed in desktop_installed_skill_paths():
        append_unique(SkillRootSource.DESKTOP_INSTALLED, installed, aixcoding_user_gate)

    from chrys.service.skills.adapter import user_agents_dir

    agents_user_gate = None if config.auto_load_user_agents_skills else SkillRootGate.AGENTS_USER_OFF
    append_unique(
        SkillRootSource.AGENTS_USER,
        str((user_agents_dir() / "skills").expanduser().resolve()),
        agents_user_gate,
    )

    if config.auto_load_cwd_agents_skills:
        cwd_agents_gate = None if workdir_skills_enabled else SkillRootGate.WORKDIR_SKILLS_OFF
    else:
        cwd_agents_gate = SkillRootGate.AGENTS_CWD_PROFILE_OFF
    if cwd is not None:
        cwd_agents = str((Path(cwd) / ".agents" / "skills").expanduser().resolve())
        append_unique(SkillRootSource.AGENTS_CWD, cwd_agents, cwd_agents_gate)
        for folder in workspace_roots:
            if not folder:
                continue
            try:
                if not Path(folder).is_dir():
                    continue
            except OSError:
                # Panel-only tolerance: the loader may propagate an unreadable
                # workspace folder instead of skipping it.
                continue
            skill_dir = str((Path(folder) / ".agents" / "skills").expanduser().resolve())
            if cwd_agents_gate is None:
                identity = path_identity(skill_dir)
                if identity in identities or skill_dir in scanned:
                    continue
                identities.add(identity)
                scanned.add(skill_dir)
                shown.add(skill_dir)
            elif skill_dir in shown:
                continue
            else:
                shown.add(skill_dir)
            entries.append(
                SkillRootEntry(
                    source=SkillRootSource.AGENTS_WORKSPACE,
                    path=skill_dir,
                    exists=_is_directory(skill_dir),
                    gate=cwd_agents_gate,
                )
            )
    return entries
