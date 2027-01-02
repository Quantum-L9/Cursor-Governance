"""A recorded choice holds names and fixed words, and its result stays a separate record."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import capability_evidence as brain  # noqa: E402


@pytest.fixture(autouse=True)
def session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv(brain.SESSION_ENV, "s1")
    monkeypatch.delenv("L9_SKILL_USAGE_LOGGING", raising=False)
    return tmp_path


def _rows() -> list[dict]:
    path = brain.log_path()
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


def test_choice_then_result(capsys: pytest.CaptureFixture[str]) -> None:
    argv = ["choice", "--subject", "lead-form", "--chose", "configure"]
    argv += ["--provider", "Quantum-L9/Website-Bot", "--rejected", "adopt=unfit"]
    assert brain.main(argv) == 0
    (made,) = _rows()
    assert (made["chose"], made["rejected"]) == ("configure", {"adopt": "unfit"})
    assert made["choice_id"] in capsys.readouterr().out
    done = ["result", made["choice_id"], "--result", "qualified", "--by", "Website-Bot#1"]
    assert brain.main(done) == 0
    assert _rows()[0] == made
    assert _rows()[1]["result"] == "qualified"


@pytest.mark.parametrize(
    "argv",
    [
        ["--subject", "the operator asked for a form", "--chose", "adopt"],
        ["--subject", "x", "--chose", "build"],
        ["--subject", "x", "--chose", "build", "--rejected", "adopt=because I like it"],
        ["--subject", "x", "--chose", "build", "--rejected", "adopt"],
        ["--subject", "x", "--chose", "adopt", "--rejected", "adopt=unfit"],
    ],
)
def test_prose_and_unexplained_builds_are_not_recorded(argv: list[str]) -> None:
    assert brain.main(["choice", *argv]) == 2
    assert _rows() == []


def test_a_result_needs_this_sessions_choice() -> None:
    assert brain.main(["result", "abc", "--result", "qualified", "--by", "x"]) == 2
    assert _rows() == []


def test_outside_a_session_or_with_logging_off_it_says_not_recorded(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["choice", "--subject", "x", "--chose", "adopt"]
    monkeypatch.setenv("L9_SKILL_USAGE_LOGGING", "false")
    assert brain.main(argv) == 1
    monkeypatch.delenv(brain.SESSION_ENV)
    assert brain.main(argv) == 2
    assert capsys.readouterr().err.count("not recorded") == 2
    assert _rows() == []


@pytest.mark.parametrize("stem", ["__init__", "_utils", "[id]", "a b;c", "$(x)", "..."])
def test_the_command_a_denial_prints_is_accepted(stem: str) -> None:
    subject = brain._subject(stem)
    argv = ["choice", "--subject", subject, "--chose", "build", "--rejected", "adopt=unfit"]
    assert brain.main(argv) == 0
