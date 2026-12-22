# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Skills configuration panel — composable widget for the Skills tab."""

from __future__ import annotations

import contextlib
import logging
import os
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from rich.text import Text
from textual import on
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Label, Static

from chrys.app.tui.i18n import render_str, widget_localizer
from chrys.app.tui.screens.agents.skill_paths import normalize_skill_path_for_compare
from chrys.app.tui.screens.agents.validation_messages import (
    CONTEXT_ERROR,
    DUPLICATE_SKILL_DIRECTORY,
    FIELD_POSITIVE_INTEGER,
    FIELD_REQUIRED,
    FIELD_VALID_INTEGER,
    PATH_ABSOLUTE_DISABLE,
    PATH_FIELD,
    PATH_RELATIVE_ENABLE,
    PATHS_MATCH_CASE_INSENSITIVE,
    PATHS_MATCH_NORMALIZED,
    SCRIPT_TIMEOUT_FIELD,
    SKILL_DIRECTORY_CONTEXT,
)
from chrys.app.tui.screens.agents.validation_messages import (
    EXECUTION_TIMEOUT as _EXECUTION_TIMEOUT,
)
from chrys.app.tui.screens.agents.validation_messages import (
    SKILL_DIRECTORY as _SKILL_DIRECTORY,
)
from chrys.app.tui.widgets import ConfigActionButton, ConfigAddButton, HatchedEmptyState
from chrys.app.tui.widgets import EnhancedInput as Input
from chrys.app.tui.widgets.directory_path import PREVIEW_NOTE, DirectoryPathCard
from chrys.app.tui.widgets.path_entry import WORKSPACE_RELATIVE
from chrys.foundation.i18n import DisplayBlock, MessageRef, msg

if TYPE_CHECKING:
    from textual.app import ComposeResult

    from chrys.service.aixcoding.skill_paths import SkillRootEntry
    from chrys.service.profiles.agents.schema import SkillsConfig

_ALL_EXTENSIONS = [".py", ".ts", ".js", ".sh", ".rb", ".ps1"]
_LOG = logging.getLogger(__name__)

_AUTO_LOAD_COVERED = msg(
    "tui.agent_config.skills.auto_load_covered",
    fallback="Also auto-loaded from the working folder when Load working directory skills is on under Settings",
)
_SKILL_DIRECTORIES = msg("tui.agent_config.skills.title", fallback="Skill Directories")
_SKILL_DIRECTORIES_DESCRIPTION = msg(
    "tui.agent_config.skills.description",
    fallback="Configure directories where the agent searches for skills",
)
_AUTO_ROOTS_TITLE = msg("tui.agent_config.skills.auto_roots.title", fallback="Auto-loaded Directories")
_AUTO_ROOTS_DESCRIPTION = msg(
    "tui.agent_config.skills.auto_roots.description",
    fallback="Directories searched automatically, in scan order (read-only)",
)
_AUTO_ROOTS_UNAVAILABLE = msg(
    "tui.agent_config.skills.auto_roots.unavailable",
    fallback="Auto-loaded directories could not be listed",
)
_AUTO_ROOT_SOURCE_CHRYS_USER = msg("tui.agent_config.skills.auto_roots.source.chrys_user", fallback="Chrys user")
_AUTO_ROOT_SOURCE_AIXCODING_WORKSPACE = msg(
    "tui.agent_config.skills.auto_roots.source.aixcoding_workspace",
    fallback="Workspace AIxCoding",
)
_AUTO_ROOT_SOURCE_AIXCODING_USER = msg(
    "tui.agent_config.skills.auto_roots.source.aixcoding_user",
    fallback="AIxCoding user",
)
_AUTO_ROOT_SOURCE_DESKTOP_INSTALLED = msg(
    "tui.agent_config.skills.auto_roots.source.desktop_installed",
    fallback="Desktop installed",
)
_AUTO_ROOT_SOURCE_AGENTS_USER = msg("tui.agent_config.skills.auto_roots.source.agents_user", fallback="User agents")
_AUTO_ROOT_SOURCE_AGENTS_CWD = msg(
    "tui.agent_config.skills.auto_roots.source.agents_cwd",
    fallback="Working folder agents",
)
_AUTO_ROOT_SOURCE_AGENTS_WORKSPACE = msg(
    "tui.agent_config.skills.auto_roots.source.agents_workspace",
    fallback="Workspace folder agents",
)
_AUTO_ROOT_SOURCE_LABELS = {
    "chrys_user": _AUTO_ROOT_SOURCE_CHRYS_USER,
    "aixcoding_workspace": _AUTO_ROOT_SOURCE_AIXCODING_WORKSPACE,
    "aixcoding_user": _AUTO_ROOT_SOURCE_AIXCODING_USER,
    "desktop_installed": _AUTO_ROOT_SOURCE_DESKTOP_INSTALLED,
    "agents_user": _AUTO_ROOT_SOURCE_AGENTS_USER,
    "agents_cwd": _AUTO_ROOT_SOURCE_AGENTS_CWD,
    "agents_workspace": _AUTO_ROOT_SOURCE_AGENTS_WORKSPACE,
}
_AUTO_ROOT_STATUS_SEARCHED = msg("tui.agent_config.skills.auto_roots.status.searched", fallback="Searched")
_AUTO_ROOT_STATUS_MISSING = msg("tui.agent_config.skills.auto_roots.status.missing", fallback="Not found")
_AUTO_ROOT_GATE_AIXCODING_USER_OFF = msg(
    "tui.agent_config.skills.auto_roots.gate.aixcoding_user_off",
    fallback="Not searched: disabled in profile (auto_load_aixcoding_user_skills)",
)
_AUTO_ROOT_GATE_AIXCODING_CWD_OFF = msg(
    "tui.agent_config.skills.auto_roots.gate.aixcoding_cwd_off",
    fallback="Not searched: disabled in profile (auto_load_aixcoding_cwd_skills)",
)
_AUTO_ROOT_GATE_AGENTS_USER_OFF = msg(
    "tui.agent_config.skills.auto_roots.gate.agents_user_off",
    fallback="Not searched: disabled in profile (auto_load_user_agents_skills)",
)
_AUTO_ROOT_GATE_AGENTS_CWD_PROFILE_OFF = msg(
    "tui.agent_config.skills.auto_roots.gate.agents_cwd_profile_off",
    fallback="Not searched: disabled in profile (auto_load_cwd_agents_skills)",
)
_AUTO_ROOT_GATE_WORKDIR_SKILLS_OFF = msg(
    "tui.agent_config.skills.auto_roots.gate.workdir_skills_off",
    fallback="Not searched: working directory skills are off in Settings",
)
_AUTO_ROOT_GATE_LABELS = {
    "aixcoding_user_off": _AUTO_ROOT_GATE_AIXCODING_USER_OFF,
    "aixcoding_cwd_off": _AUTO_ROOT_GATE_AIXCODING_CWD_OFF,
    "agents_user_off": _AUTO_ROOT_GATE_AGENTS_USER_OFF,
    "agents_cwd_profile_off": _AUTO_ROOT_GATE_AGENTS_CWD_PROFILE_OFF,
    "workdir_skills_off": _AUTO_ROOT_GATE_WORKDIR_SKILLS_OFF,
}
_ADD = msg("tui.agent_config.skills.add", fallback="+ Add")
_ALLOWED_EXTENSIONS = msg(
    "tui.agent_config.skills.allowed_extensions",
    fallback="Allowed Script Extensions",
)
_EMPTY = msg("tui.agent_config.skills.empty", fallback="No skill directories configured")
_SKILL_PLACEHOLDER_RELATIVE_POSIX = msg(
    "tui.agent_config.skills.placeholder.relative_posix",
    fallback="relative/path/to/skills",
)
_SKILL_PLACEHOLDER_RELATIVE_WINDOWS = msg(
    "tui.agent_config.skills.placeholder.relative_windows",
    fallback=r"relative\path\to\skills",
)
_SKILL_PLACEHOLDER_ABSOLUTE_MACOS = msg(
    "tui.agent_config.skills.placeholder.absolute_macos",
    fallback="/Users/you/skills",
)
_SKILL_PLACEHOLDER_ABSOLUTE_LINUX = msg(
    "tui.agent_config.skills.placeholder.absolute_linux",
    fallback="/home/you/skills",
)
_SKILL_PLACEHOLDER_ABSOLUTE_WINDOWS = msg(
    "tui.agent_config.skills.placeholder.absolute_windows",
    fallback=r"C:\path\to\skills",
)


def _render_context_error(widget: object, context: str, reference: MessageRef) -> str:
    localizer = widget_localizer(widget)
    return render_str(
        localizer,
        CONTEXT_ERROR.bind(
            context=DisplayBlock(context),
            message=DisplayBlock(render_str(localizer, reference)),
        ),
    )


def _render_duplicate_match_detail(widget: object) -> str:
    from chrys.foundation.platform import get_platform

    definition = (
        PATHS_MATCH_CASE_INSENSITIVE if get_platform().is_macos or get_platform().is_windows else PATHS_MATCH_NORMALIZED
    )
    return render_str(widget_localizer(widget), definition.bind())


# ── Extension toggle chip ────────────────────────────────────────────


class ExtChip(ConfigActionButton):
    """A toggle chip for script extensions."""

    DEFAULT_CSS = """
    ExtChip {
        min-width: 7;
        height: 1;
        border: solid $tui-border-foreground 10%;
        background: $foreground 4%;
        color: $text-muted 50%;
        margin: 0 1 0 0;
    }
    ExtChip.-on {
        border: solid $tui-border-secondary $border-opacity;
        background: $secondary 15%;
        color: $secondary;
    }
    ExtChip:hover {
        border: solid $tui-border-foreground 20%;
        background: $foreground 8%;
        color: $text;
    }
    ExtChip.-on:hover {
        border: solid $tui-border-secondary $border-opacity;
        background: $secondary 25%;
        color: $secondary;
    }
    ExtChip:focus,
    ExtChip.-active {
        border: solid $tui-border-foreground 10%;
        background: $foreground 4%;
        color: $text-muted 50%;
    }
    ExtChip.-on:focus,
    ExtChip.-on.-active {
        border: solid $tui-border-secondary $border-opacity;
        background: $secondary 15%;
        color: $secondary;
    }
    """


# ── Single skill directory card ──────────────────────────────────────


class SkillDirCard(DirectoryPathCard):
    """A single skill directory entry."""

    _title_label = _SKILL_DIRECTORY
    _id_prefix = "sk"
    _style_prefix = "sk"
    _placeholder_relative_posix = _SKILL_PLACEHOLDER_RELATIVE_POSIX
    _placeholder_relative_windows = _SKILL_PLACEHOLDER_RELATIVE_WINDOWS
    _placeholder_absolute_macos = _SKILL_PLACEHOLDER_ABSOLUTE_MACOS
    _placeholder_absolute_linux = _SKILL_PLACEHOLDER_ABSOLUTE_LINUX
    _placeholder_absolute_windows = _SKILL_PLACEHOLDER_ABSOLUTE_WINDOWS

    def _open_browse(self) -> None:
        """Open the folder picker for this row."""
        from chrys.app.tui.screens.dialogs.file_picker import open_folder_picker

        open_folder_picker(self.app, *self._browse_from(), self._take_browsed)

    def _preview_extra_note(self, resolved: Path) -> str:
        """Say when the working folder's own skill folder already covers *resolved*."""
        if not self._workspace_cwd:
            return ""
        cwd_default, _failed = self._resolve_for_preview(Path(self._workspace_cwd) / ".agents" / "skills")
        if resolved != cwd_default:
            return ""
        localizer = widget_localizer(self)
        # AIxCoding skills: working-folder preview note (src/chrys/service/aixcoding/skill_paths)
        return render_str(localizer, PREVIEW_NOTE.bind(note=render_str(localizer, _AUTO_LOAD_COVERED.bind())))


# ── Main skills config panel ─────────────────────────────────────────


class SkillsConfigPanel(VerticalScroll):
    """Composable widget for the Skills configuration tab."""

    DEFAULT_CSS = """
    SkillsConfigPanel {
        height: 1fr;
        padding: 0 0 0 2;
        scrollbar-size-vertical: 1;
    }
    SkillsConfigPanel .sk-section-title {
        color: $secondary;
        text-style: bold;
        height: 1;
    }
    SkillsConfigPanel .sk-section-desc {
        color: $text-muted;
        height: 1;
        margin: 0 0 1 0;
    }
    SkillsConfigPanel .sk-field {
        width: 1fr;
        height: auto;
        margin: 0 1 0 0;
    }
    SkillsConfigPanel #sk-add-btn {
        min-width: 10;
        height: 1;
        margin: 0;
    }
    SkillsConfigPanel .sk-subsection-title {
        color: $secondary;
        text-style: bold;
        height: 1;
    }
    SkillsConfigPanel #sk-auto-roots {
        height: auto;
    }
    SkillsConfigPanel .sk-auto-root-row {
        height: auto;
        color: $text-muted;
        padding: 0 0 0 2;
        margin: 0 1 0 0;
    }
    SkillsConfigPanel .sk-header-bar {
        height: auto;
        margin: 0 0 1 0;
    }
    SkillsConfigPanel .sk-section-separator {
        height: auto;
        max-height: 1;
        margin: 0 2 0 0;
        border-top: solid $tui-border-foreground 15%;
    }
    SkillsConfigPanel #sk-dirs {
        height: auto;
    }
    SkillsConfigPanel .sk-empty {
        margin: 0 2 1 0;
    }
    SkillsConfigPanel .sk-label {
        height: 1;
        color: $text-muted;
        margin: 1 0 0 0;
    }
    SkillsConfigPanel .sk-ext-row {
        height: auto;
        margin: 0 0 1 0;
    }
    SkillsConfigPanel .sk-timeout-row {
        height: auto;
        margin: 0 0 1 0;
    }
    SkillsConfigPanel .sk-timeout-hint {
        color: $text-muted;
        width: auto;
        margin: 0 0 0 1;
    }
    SkillsConfigPanel #sk-timeout {
        width: 16;
        height: 1;
        border: none;
        background: $foreground 8%;
        padding: 0 1;
    }
    SkillsConfigPanel #sk-timeout:focus {
        border: none;
        background: $foreground 12%;
    }
    """

    def __init__(
        self,
        skills_config: SkillsConfig | None = None,
        *,
        workspace_cwd: str | None = None,
        workspace_roots: list[str] | None = None,
        workdir_skills_enabled: bool = False,
        read_only: bool = False,
    ) -> None:
        from chrys.service.profiles.agents.schema import SkillsConfig as SC

        self._skills = skills_config or SC()
        self._workspace_cwd = workspace_cwd
        self._workspace_roots = list(workspace_roots or [])
        self._workdir_skills_enabled = workdir_skills_enabled
        self._read_only = read_only
        # Live source-of-truth for path rows. self._skills.paths is only the
        # initial seed; current values live here and in each card's Input.
        self._paths: list[str] = list(self._skills.paths)
        self._rebuilding_dirs = False
        self._active_extensions: set[str] = set(self._skills.script_extensions)
        super().__init__()

    def compose(self) -> ComposeResult:
        localizer = widget_localizer(self)

        # Directories section
        with Vertical(classes="sk-header-bar"):
            yield Label(render_str(localizer, _SKILL_DIRECTORIES.bind()), classes="sk-section-title")
            yield Label(render_str(localizer, _SKILL_DIRECTORIES_DESCRIPTION.bind()), classes="sk-section-desc")
            add_button = ConfigAddButton(render_str(localizer, _ADD.bind()), id="sk-add-btn")
            add_button.disabled = self._read_only
            add_button.display = not self._read_only
            yield add_button
        yield Vertical(id="sk-dirs")

        yield Static("", classes="sk-section-separator")

        # AIxCoding skills: auto-loaded roots section (src/chrys/service/aixcoding/skill_paths)
        yield Label(render_str(localizer, _AUTO_ROOTS_TITLE.bind()), classes="sk-subsection-title")
        yield Label(render_str(localizer, _AUTO_ROOTS_DESCRIPTION.bind()), classes="sk-section-desc")
        with Vertical(id="sk-auto-roots"):
            entries = self._auto_root_entries()
            if not entries:
                yield Label(
                    Text(render_str(localizer, _AUTO_ROOTS_UNAVAILABLE.bind())),
                    classes="sk-auto-root-row",
                    id="sk-auto-root-unavailable",
                )
            for index, entry in enumerate(entries):
                yield Label(
                    Text(self._format_auto_root_entry(entry, localizer)),
                    classes="sk-auto-root-row",
                    id=f"sk-auto-root-{index}",
                )

        yield Static("", classes="sk-section-separator")

        # Extensions section
        yield Label(render_str(localizer, _ALLOWED_EXTENSIONS.bind()), classes="sk-label")
        with Horizontal(classes="sk-ext-row", id="sk-ext-row"):
            for ext in _ALL_EXTENSIONS:
                chip = ExtChip(ext, id=f"sk-ext-{ext.lstrip('.')}")
                if ext in self._active_extensions:
                    chip.add_class("-on")
                chip.disabled = self._read_only
                yield chip

        # Timeout section
        yield Label(render_str(localizer, _EXECUTION_TIMEOUT.bind()), classes="sk-label")
        with Horizontal(classes="sk-timeout-row"):
            timeout = Input(
                value=str(self._skills.script_timeout),
                placeholder="300",
                id="sk-timeout",
            )
            timeout.disabled = self._read_only
            yield timeout
            yield Static(f"({self._skills.script_timeout}.0s)", id="sk-timeout-hint", classes="sk-timeout-hint")

    def _auto_root_entries(self) -> list[SkillRootEntry]:
        try:
            from chrys.service.aixcoding.skill_paths import skill_root_entries

            return skill_root_entries(
                self._skills,
                workspace_cwd=self._workspace_cwd,
                workspace_roots=self._workspace_roots,
                workdir_skills_enabled=self._workdir_skills_enabled,
            )
        except Exception:
            # Degrade visible, not silent (§9): compose renders a fallback row and
            # the failure is logged with its stack.
            _LOG.exception("skills auto-root entries unavailable; rendering the auto-root fallback row")
            return []

    def _format_auto_root_entry(self, entry: SkillRootEntry, localizer) -> str:
        from chrys.foundation.i18n.formatting import sanitize_legacy_scalar
        from chrys.foundation.platform.files import surrogate_safe_text

        source_ref = _AUTO_ROOT_SOURCE_LABELS.get(entry.source.value)
        source_label = render_str(localizer, source_ref.bind()) if source_ref is not None else entry.source.value
        if entry.gate is not None:
            gate_ref = _AUTO_ROOT_GATE_LABELS.get(entry.gate.value)
            status = render_str(localizer, gate_ref.bind()) if gate_ref is not None else entry.gate.value
        elif entry.exists:
            status = render_str(localizer, _AUTO_ROOT_STATUS_SEARCHED.bind())
        else:
            status = render_str(localizer, _AUTO_ROOT_STATUS_MISSING.bind())
        path = sanitize_legacy_scalar(surrogate_safe_text(entry.path))
        return f"{source_label}: {path} — {status}"

    async def on_mount(self) -> None:
        await self._rebuild_dirs()

    async def _rebuild_dirs(self) -> None:
        container = self.query_one("#sk-dirs", Vertical)
        self._rebuilding_dirs = True
        try:
            with self.app.batch_update():
                await container.remove_children()
                paths = self._paths
                if not paths:
                    await container.mount(
                        HatchedEmptyState(render_str(widget_localizer(self), _EMPTY.bind()), classes="sk-empty")
                    )
                    return
                await container.mount(
                    *(
                        SkillDirCard(p, index=i, workspace_cwd=self._workspace_cwd, read_only=self._read_only)
                        for i, p in enumerate(paths)
                    )
                )
        finally:
            self._rebuilding_dirs = False

    @on(Button.Pressed, "#sk-add-btn")
    async def _on_add_dir(self, _event: Button.Pressed) -> None:
        if self._read_only:
            return
        self._paths = self._collect_paths()
        self._paths.insert(0, "")
        await self._rebuild_dirs()

    @on(SkillDirCard.Removed)
    async def _on_remove_dir(self, event: SkillDirCard.Removed) -> None:
        if self._read_only:
            return
        self._paths = self._collect_paths()
        if 0 <= event.index < len(self._paths):
            self._paths.pop(event.index)
            await self._rebuild_dirs()

    @on(Button.Pressed)
    def _on_ext_toggle(self, event: Button.Pressed) -> None:
        btn = event.button
        if not isinstance(btn, ExtChip):
            return
        if self._read_only:
            return
        ext = btn.label.plain
        if ext in self._active_extensions:
            self._active_extensions.discard(ext)
            btn.remove_class("-on")
        else:
            self._active_extensions.add(ext)
            btn.add_class("-on")

    @on(Input.Changed, "#sk-timeout")
    def _on_timeout_changed(self, event: Input.Changed) -> None:
        try:
            val = int(event.value)
            self.query_one("#sk-timeout-hint", Static).update(f"({val}.0s)")
        except ValueError:
            self.query_one("#sk-timeout-hint", Static).update("")

    def _collect_paths(self) -> list[str]:
        """Snapshot current path inputs, preserving blanks for row indices."""
        # Old cards disappear individually and may briefly match the new count.
        # Keep the captured edits authoritative until replacement mounting ends.
        if self._rebuilding_dirs:
            return list(self._paths)
        cards = list(self.query(SkillDirCard))
        if len(cards) != len(self._paths):
            return list(self._paths)
        return [card.get_path() for card in cards]

    def get_config(self) -> SkillsConfig:
        """Read current widget state into a SkillsConfig."""
        # Collect paths from cards
        paths = [p for p in self._collect_paths() if p]

        # Timeout
        timeout = self._skills.script_timeout
        with contextlib.suppress(ValueError, Exception):
            timeout = int(self.query_one("#sk-timeout", Input).value.strip())

        # AIxCoding skills: preserve auto-load flags (src/chrys/service/aixcoding/skill_paths)
        return replace(
            self._skills,
            paths=paths,
            script_timeout=timeout,
            script_extensions=sorted(self._active_extensions),
        )

    def validate(self) -> list[str]:
        """Validate skills configuration."""
        from chrys.foundation.platform.paths import is_absolute_path

        errors: list[str] = []
        seen_paths: dict[str, int] = {}
        localizer = widget_localizer(self)
        workspace_relative_label = render_str(localizer, WORKSPACE_RELATIVE.bind())
        duplicate_match_description = _render_duplicate_match_detail(self)
        for i, card in enumerate(self.query(SkillDirCard), 1):
            context = render_str(localizer, SKILL_DIRECTORY_CONTEXT.bind(index=i))
            path = card.get_path()
            if not path:
                errors.append(
                    _render_context_error(
                        self,
                        context,
                        FIELD_REQUIRED.bind(field=render_str(localizer, PATH_FIELD.bind())),
                    )
                )
                continue
            expanded = os.path.expanduser(path)
            is_relative = card.is_relative_checked()
            if is_relative and is_absolute_path(expanded):
                errors.append(
                    _render_context_error(
                        self,
                        context,
                        PATH_ABSOLUTE_DISABLE.bind(
                            path=DisplayBlock(path),
                            label=workspace_relative_label,
                        ),
                    )
                )
                continue
            if not is_relative and not is_absolute_path(expanded):
                errors.append(
                    _render_context_error(
                        self,
                        context,
                        PATH_RELATIVE_ENABLE.bind(
                            path=DisplayBlock(path),
                            label=workspace_relative_label,
                        ),
                    )
                )
                continue
            if is_relative and self._workspace_cwd:
                compare_path = str(Path(self._workspace_cwd) / expanded)
            else:
                compare_path = expanded
            normalized = normalize_skill_path_for_compare(compare_path)
            if normalized in seen_paths:
                errors.append(
                    _render_context_error(
                        self,
                        context,
                        DUPLICATE_SKILL_DIRECTORY.bind(
                            path=DisplayBlock(path),
                            other_index=seen_paths[normalized],
                            detail=DisplayBlock(duplicate_match_description),
                        ),
                    )
                )
            else:
                seen_paths[normalized] = i
        try:
            val = self.query_one("#sk-timeout", Input).value.strip()
            if val:
                t = int(val)
                if t <= 0:
                    errors.append(
                        render_str(
                            localizer,
                            FIELD_POSITIVE_INTEGER.bind(field=render_str(localizer, SCRIPT_TIMEOUT_FIELD.bind())),
                        )
                    )
        except ValueError:
            errors.append(
                render_str(
                    localizer,
                    FIELD_VALID_INTEGER.bind(field=render_str(localizer, SCRIPT_TIMEOUT_FIELD.bind())),
                )
            )
        return errors
