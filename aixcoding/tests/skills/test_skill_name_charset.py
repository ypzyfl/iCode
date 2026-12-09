# (test fixture — asserts are pytest idiom, Chinese-free for lint parity,
#  tmp_path trees are the data)
"""Behavior anchors for unrestricted non-empty Agent Skills names (skills-aixcoding-dirs v6).

The CLI accepts desktop-client names such as ``React-Code-Standard`` as well as
names outside the upstream kebab-case grammar.  A frontmatter name also does not
need to match its directory; neither case is a load warning.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from chrys.service.skills.loader import load_file_skill
from chrys.service.skills.model import Skill, SkillLoadFailure

if TYPE_CHECKING:
    from pathlib import Path


def _write_skill(root: Path, directory: str, name: str) -> Path:
    skill_dir = root / directory
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: A desktop shared skill.\n---\n\nBody.\n",
        encoding="utf-8",
    )
    return skill_dir


def _load(skill_dir: Path) -> Skill | SkillLoadFailure:
    return load_file_skill(str(skill_dir), script_extensions=(".py",))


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
