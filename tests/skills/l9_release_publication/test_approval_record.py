"""CANONICAL_LAW 6.2.27: a public pull request never carries the operator's approval words."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PUBLIC_LINE = "approved by the operator on <date>, record kept privately"
PRIVATE_PATH = "release-approvals/<repository>-<version>.md"


def _text(relative: str) -> str:
    return " ".join((ROOT / relative).read_text(encoding="utf-8").split())


def test_the_skill_keeps_the_words_private_unless_the_repository_is_private() -> None:
    skill = _text("skills/l9-release-publication/SKILL.md")
    assert "gh api repos/<owner>/<name> --jq .visibility" in skill
    assert "`private`: in the version's pull request" in skill
    assert PRIVATE_PATH in skill
    assert PUBLIC_LINE in skill
    assert "When the private record cannot be written, stop." in skill


def test_the_law_and_the_skill_name_the_same_line_and_the_same_place() -> None:
    law = _text("CANONICAL_LAW.md").split("## 6.2.27 ", 1)[1]
    assert PUBLIC_LINE in law
    assert PRIVATE_PATH in law
