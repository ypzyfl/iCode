# (test fixture — asserts are pytest idiom, Chinese-free for lint parity,
#  tmp_path trees are the data)
"""Behavior anchors for unrestricted non-empty Agent Skills names (skills-aixcoding-dirs v6).

The CLI accepts desktop-client names such as ``React-Code-Standard`` as well as
names outside the upstream kebab-case grammar.  A frontmatter name also does not
need to match its directory; neither case is a load warning.  The provider-level
anchors pin the warning the TUI shows: the upstream adapter tests of the same
behavior carry the ``integration`` marker, which the default CI scope deselects.
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

import pytest

from chrys.foundation import platform as platform_module
from chrys.service.profiles.agents.schema import SkillsConfig
from chrys.service.skills.adapter import create_skills_provider
from chrys.service.skills.loader import load_file_skill
from chrys.service.skills.model import Skill, SkillLoadFailure

if TYPE_CHECKING:
    from pathlib import Path


def _write_skill(root: Path, directory: str, name: str, *, description: str | None = "A desktop shared skill.") -> Path:
    skill_dir = root / directory
    skill_dir.mkdir(parents=True)
    frontmatter = f"---\nname: {name}\n"
    if description is not None:
        frontmatter += f"description: {description}\n"
    (skill_dir / "SKILL.md").write_text(f"{frontmatter}---\n\nBody.\n", encoding="utf-8")
    return skill_dir


def _load(skill_dir: Path) -> Skill | SkillLoadFailure:
    return load_file_skill(str(skill_dir), script_extensions=(".py",))


def _isolated_config(root: Path, monkeypatch: pytest.MonkeyPatch) -> SkillsConfig:
    """Make *root* the only scanned skill root.

    The ``<config_dir>/skills`` root is always on, so its platform entry is
    redirected to an empty location; every opt-in root is switched off.
    """
    pinned = dataclasses.replace(platform_module.get_platform(), config_dir=root.parent / "platform-config")
    monkeypatch.setattr(platform_module, "get_platform", lambda: pinned)
    return SkillsConfig(
        paths=[str(root)],
        auto_load_user_agents_skills=False,
        auto_load_cwd_agents_skills=False,
        auto_load_aixcoding_user_skills=False,
        auto_load_aixcoding_cwd_skills=False,
    )


@pytest.mark.parametrize(
    "name",
    ["React-Code-Standard", "Bad_Name", "skill name", "技能名称", "-leading", "trailing-", "a" * 65],
)
def test_any_non_empty_skill_name_is_accepted(tmp_path: Path, name: str) -> None:
    skill = _load(_write_skill(tmp_path, name, name))

    assert isinstance(skill, Skill)
    assert skill.name == name


def test_skill_name_need_not_match_directory(tmp_path: Path) -> None:
    skill = _load(_write_skill(tmp_path, "actual-directory", "declared-name"))

    assert isinstance(skill, Skill)
    assert skill.name == "declared-name"
    assert skill.path == str(tmp_path / "actual-directory")


@pytest.mark.parametrize(
    ("directory", "name"),
    [("actual-directory", "declared-name"), ("skill name", "skill name"), ("技能名称", "技能名称")],
)
async def test_provider_loads_skill_without_a_load_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, directory: str, name: str
) -> None:
    """A freed-up name loads at provider level and raises no ``skill_load_error``."""
    root = tmp_path / "skills"
    _write_skill(root, directory, name)

    provider, warnings = await create_skills_provider(_isolated_config(root, monkeypatch))

    assert provider is not None
    assert provider.skill_names() == [name]
    assert warnings == []


async def test_provider_still_warns_for_invalid_skill_metadata(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Metadata that is still invalid keeps producing the load warning."""
    root = tmp_path / "skills"
    _write_skill(root, "nodesc", "nodesc", description=None)

    provider, warnings = await create_skills_provider(_isolated_config(root, monkeypatch))

    assert provider is not None
    assert provider.skill_names() == []
    assert [warning.code for warning in warnings] == ["skill_load_error"]
    assert "missing a `description`" in warnings[0].message


@pytest.mark.parametrize("name", ['"a\\x1b[31mred"', '"a\\x07b"', '"a\\tb"'])
def test_control_character_name_is_rejected(tmp_path: Path, name: str) -> None:
    skill_dir = tmp_path / "ctrl"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(f"---\nname: {name}\ndescription: d\n---\n\nBody.\n", encoding="utf-8")

    result = _load(skill_dir)

    assert isinstance(result, SkillLoadFailure)
    assert "control" in result.reason


@pytest.mark.parametrize("name", ["true", "123", "1.5", "2024-01-01"])
def test_non_string_name_is_rejected(tmp_path: Path, name: str) -> None:
    skill_dir = tmp_path / "nonstr"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(f"---\nname: {name}\ndescription: d\n---\n\nBody.\n", encoding="utf-8")

    result = _load(skill_dir)

    assert isinstance(result, SkillLoadFailure)
    assert "must be text" in result.reason
