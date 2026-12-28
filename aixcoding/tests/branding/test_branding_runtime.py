# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.

"""Behavior anchors for the C4 runtime branding points (C050-C062, C118).

Each test consumes the real upstream symbol and asserts the AIxCoding rendering;
nothing being anchored is mocked (DEVELOPMENT.md §5).
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest
import yaml

from chrys.app.cli import serve as serve_cli
from chrys.foundation.branding import APP_COMMAND, APP_DISPLAY_NAME
from chrys.foundation.i18n.formatting import format_message
from chrys.foundation.observability import setup as otel_setup
from chrys.kernel.aixcoding.command_migration import LEGACY_APP_COMMAND
from chrys.service.agent_middleware.control.approval import _REMEMBER_FAILED
from chrys.service.context.providers.context_management import ReminderInstructionsProvider, context_instructions
from chrys.service.context.providers.documentation import DocumentationProvider
from chrys.service.tools.builtins.filesystem import _ReadMaxTokens
from chrys.service.tools.builtins.web.hosted import hosted_web_tools_warning

_BUILTINS = Path(serve_cli.__file__).parents[2] / "service" / "profiles" / "agents" / "builtins"


def test_c050_branding_constants() -> None:
    assert APP_DISPLAY_NAME == "AIxCoding"
    assert APP_COMMAND == "aixcoding-cli"
    assert LEGACY_APP_COMMAND == "icode"


def test_c051_c052_documentation_prompt_self_reference() -> None:
    instructions = DocumentationProvider(file_read_available=False)._instructions
    assert instructions.startswith("## AIxCoding documentation\n")
    assert "You run inside AIxCoding " in instructions
    assert "Consult product docs for AIxCoding questions or work on AIxCoding itself" in instructions
    # No old-brand self-reference; paths may legitimately contain "iCode".
    assert "You run inside iCode" not in instructions
    assert "Consult product docs for iCode" not in instructions


def test_c052_documentation_prompt_tail_names_the_brand_checkout() -> None:
    instructions = DocumentationProvider(file_read_available=True)._instructions
    assert "in an AIxCoding checkout" in instructions
    assert "in an iCode checkout" not in instructions


def test_context_and_reminder_instructions_carry_no_brand_self_reference() -> None:
    automatic = context_instructions(automatic_compaction=True)
    manual = context_instructions(automatic_compaction=False)
    reminders = ReminderInstructionsProvider().contributed_instructions()
    assert "The platform compacts on its own" in automatic
    assert "Automatic compaction is turned off" in manual
    assert "## System reminders" in reminders
    assert "## Memory" in reminders
    for instructions in (automatic, manual, reminders):
        assert "iCode" not in instructions
        assert "AIxCoding" not in instructions


def test_c057_c058_skill_prompt_carry_no_brand_self_reference() -> None:
    # C057/C058 retired with upstream 0.38.0 on the same ground as C053: the compressed
    # trust notice says "most environment variables" with no product name, so the template
    # binds nothing and renders with no unbound placeholder left behind.
    from chrys.service.skills.adapter import SKILLS_STATIC_PROMPT
    from chrys.service.skills.provider import _create_static_instructions

    assert "iCode" not in SKILLS_STATIC_PROMPT
    assert "AIxCoding" not in SKILLS_STATIC_PROMPT
    assert "{app}" not in SKILLS_STATIC_PROMPT
    rendered = _create_static_instructions(SKILLS_STATIC_PROMPT)
    assert rendered is not None
    assert "{app}" not in rendered


def test_c054_c055_hosted_notice_binds_app() -> None:
    warning = hosted_web_tools_warning(frozenset({"web_search"}), model_profile_id="m", session_id=None)
    display = format_message(warning.display_message)
    assert "not covered by AIxCoding approval rules" in display
    assert "iCode" not in display


def test_c056_read_tool_description() -> None:
    description = _ReadMaxTokens.__metadata__[0].description
    assert "estimated by AIxCoding" in description
    assert "iCode" not in description


def test_c059_otlp_error_message_uses_brand_constant() -> None:
    # The ImportError branch needs an absent OTLP HTTP exporter to trigger, so the
    # anchor is the raise site's source: interpolated, no hardcoded old brand.
    source = inspect.getsource(otel_setup)
    assert "which {APP_DISPLAY_NAME} does not include" in source
    assert "which iCode does not include" not in source


def test_c187_prompt_migration_journal_error_names_the_brand(tmp_path: Path) -> None:
    # Real raise: a journal written by a newer build makes the plan reader refuse it.
    from chrys.service.profiles.agents import prompt_migration

    journal = tmp_path / ".builtin-prompt-migration.json"
    journal.write_text(json.dumps({"version": 2, "completed": [], "entries": []}), encoding="utf-8")
    with pytest.raises(OSError, match="version 2 requires a newer AIxCoding version") as caught:
        prompt_migration._read_plan(journal)
    assert "iCode" not in str(caught.value)


def test_c060_c061_builtin_agent_self_reference() -> None:
    for name in ("Code.yaml", "QA.yaml"):
        instructions = yaml.safe_load((_BUILTINS / name).read_text(encoding="utf-8"))["instructions"]
        assert 'named "AIxCoding"' in instructions
        assert '"iCode"' not in instructions


def test_c146_serve_banner_gbk_safe_block_aixcoding() -> None:
    banner = serve_cli._icode_serve_logo()
    assert "██████  ██  █▄ ▄█ ██     ▄███▄ ▄████ ██ ████▄ ▄███▄" in banner
    assert "▀" not in banner


def test_c118_approval_fallback_names_the_new_command() -> None:
    assert "aixcoding-cli approval" in _REMEMBER_FAILED.fallback
    assert "icode approval" not in _REMEMBER_FAILED.fallback
