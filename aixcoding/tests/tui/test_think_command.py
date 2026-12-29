# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""/think registration in the slash command table."""

from __future__ import annotations

from unittest.mock import MagicMock

from textual.content import Content

from chrys.app.tui.screens.main.buddy_command import BuddyCommandController
from chrys.app.tui.screens.main.commands import MainSlashCommandRegistry
from chrys.foundation.i18n import Localizer


def _build() -> tuple[list, MagicMock]:
    localizer = Localizer("zh-Hans")
    actions = MagicMock()
    registry = MainSlashCommandRegistry(
        actions=actions,
        buddy=BuddyCommandController(MagicMock(), render_message=localizer.render),
        render_message=localizer.render,
    )
    registry.build()
    return registry.commands, actions


def test_think_is_registered_and_not_allowed_while_running() -> None:
    commands, _actions = _build()
    names = [command.name for command in commands]
    assert "think" in names

    think = next(command for command in commands if command.name == "think")
    assert think.allow_while_running is False
    assert think.man_page is not None

    man = next(command for command in commands if command.name == "man")
    assert man.subcommands is not None
    indexed = [value for value, _label in man.subcommands()]
    assert "think" in indexed


def test_subcommands_and_initial_forward_to_the_port() -> None:
    commands, actions = _build()
    think = next(command for command in commands if command.name == "think")
    options = [("off", Content.assemble("  关闭")), ("high", Content.assemble("● high"))]
    actions.think_options.return_value = options
    actions.current_think.return_value = "high"

    assert think.subcommands is not None
    assert think.initial is not None
    assert think.subcommands() == options
    assert think.initial() == "high"

    think.action("high")
    actions.set_think.assert_called_once_with("high")
