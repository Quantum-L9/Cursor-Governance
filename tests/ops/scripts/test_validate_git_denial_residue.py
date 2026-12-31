"""The git-denial residue gate must catch the drift it exists to catch.

Presence-only coverage would be worthless here: the whole point is that this
gate fires on a sentence a human would read straight past.

It must also FINISH. The gate once hung for minutes on a repository it was only
ever going to clear: its units are whole paragraphs, a generated manifest is one
50k-character paragraph with no blank line in it, and DENIAL_CLAIM is a pair of
zero-width lookaheads that `search` retried from every one of those offsets. A
validator that takes minutes is a validator someone deletes from pre-commit, so
the linear-time property is part of the contract, not a nicety.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "ops" / "scripts" / "validate_git_denial_residue.py"


def _load():
    spec = importlib.util.spec_from_file_location("validate_git_denial_residue", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


validator = _load()


def _scan_line(tmp_path: Path, line: str) -> list[str]:
    path = tmp_path / "doctrine.md"
    path.write_text(f"# Doctrine\n\n{line}\n", encoding="utf-8")
    # scan() reports paths relative to ROOT; point it at the fixture instead.
    original = validator.ROOT
    validator.ROOT = tmp_path
    try:
        return validator.scan([path])
    finally:
        validator.ROOT = original


@pytest.mark.parametrize(
    "line",
    [
        "Raw `git push` / `gh pr create` are denied everywhere else.",
        "Raw `git push` is denied by ops/autonomy/local_execution_gate.py.",
        "mid-execution `git push` / `gh pr create` denied until authorize-release",
        "`gh pr edit` is blocked at every phase.",
        "A raw git push remains denied by the gate.",
    ],
)
def test_denial_claims_are_caught(tmp_path: Path, line: str) -> None:
    assert _scan_line(tmp_path, line), f"gate missed a denial claim: {line}"


@pytest.mark.parametrize(
    "line",
    [
        # The corrected phrasings this remediation introduced.
        "Raw `git push` is NOT denied by ops/autonomy/local_execution_gate.py.",
        "`git push` / `gh pr create` are off doctrine but not mechanically denied.",
        "git and gh are no longer denied; see CANONICAL_LAW §6.2.4.",
        "Where a push IS denied and the message names `make pr`, switch once.",
        # A skill's own discipline: true, self-imposed, names no mechanism.
        "NEVER: raw git push when Makefile pr exists",
        "Never raw `git push`. Publish is `PR_REMEDIATE=0 make pr`.",
        # Denials that are real and must stay sayable.
        "`make push` is denied at every phase.",
        "mcp__github__create_pull_request is denied regardless of L4 phase.",
    ],
)
def test_truthful_and_self_imposed_lines_pass(tmp_path: Path, line: str) -> None:
    assert _scan_line(tmp_path, line) == [], f"gate false-positived on: {line}"


def test_wrapped_denial_across_lines_is_caught(tmp_path: Path) -> None:
    """Markdown wrap must not hide a command + denial split across lines."""
    path = tmp_path / "doctrine.md"
    path.write_text(
        "# Doctrine\n\nRaw `git push` / `gh pr create` are\ndenied at every phase.\n",
        encoding="utf-8",
    )
    original = validator.ROOT
    validator.ROOT = tmp_path
    try:
        hits = validator.scan([path])
    finally:
        validator.ROOT = original
    assert hits, "wrapped denial claim was missed"


def test_denial_verb_must_attach_to_the_command(tmp_path: Path) -> None:
    """A paragraph is the unit for locating a claim, not for asserting one.

    This shape is live in AGENTS.md: a bullet states the remediator publishes
    with `git push`, and a later bullet says a *merge* can be blocked by
    required checks. Neither sentence claims push is denied.
    """
    path = tmp_path / "doctrine.md"
    path.write_text(
        "# Doctrine\n\n"
        "- Publish is `git push` of the already-open PR branch. Pathspecs only.\n"
        "- Do not poll CI after push. If merge is blocked by required checks,\n"
        "  record the blocker.\n",
        encoding="utf-8",
    )
    original = validator.ROOT
    validator.ROOT = tmp_path
    try:
        hits = validator.scan([path])
    finally:
        validator.ROOT = original
    assert hits == [], f"unrelated 'blocked' in the same paragraph flagged: {hits}"


def test_section_citation_alone_does_not_exempt(tmp_path: Path) -> None:
    """Citing §6.2.4 must not wash a still-false denial claim."""
    line = "`git push` is denied by the gate; see CANONICAL_LAW §6.2.4"
    assert _scan_line(tmp_path, line), f"section citation exempted a denial: {line}"


def test_repository_is_clean() -> None:
    """The tree this lands in must already satisfy the gate."""
    assert validator.scan(validator._candidates()) == []


# --- performance contract -------------------------------------------------


def test_denial_claim_is_linear_on_a_manifest_sized_unit() -> None:
    """A large single-line unit must not cost quadratic time."""
    import time

    unit = ("git push " + "x" * 200 + " ") * 250  # ~50k chars, no denial verb
    start = time.perf_counter()
    validator.DENIAL_CLAIM.search(unit)
    assert time.perf_counter() - start < 1.0


@pytest.mark.parametrize(
    "unit,expected",
    [
        ("`git push` is denied by the gate", True),
        ("`gh pr create` is blocked at every phase", True),
        ("`git push` is not denied; prefer `make pr`", True),
        ("`make pr` is the preferred route to GitHub", False),
        ("NEVER use a raw `git push`", False),
        ("squash/rebase denied for a stacked parent", False),
    ],
)
def test_denial_claim_detects_only_a_command_plus_a_denial_verb(unit: str, expected: bool) -> None:
    """Anchoring DENIAL_CLAIM at \\A must not change which units are claims."""
    assert bool(validator.DENIAL_CLAIM.search(unit)) is expected


def test_a_negated_claim_is_exonerated() -> None:
    unit = "`git push` is not denied by the gate"
    assert validator.DENIAL_CLAIM.search(unit)
    assert validator.ALLOW_LINE.search(unit)


# --- publication plane (CANONICAL_LAW §6.2.8) ------------------------------


@pytest.mark.parametrize(
    "line",
    [
        "`git push` of a branch with **no open PR** is denied as a first publication.",
        "A raw `git push` / `gh pr create` that would be a FIRST publication is refused.",
        "Denied by ops/autonomy/first_publication_gate.py: `git push` with no open pull request.",
    ],
)
def test_first_publication_denials_are_truthful(tmp_path: Path, line: str) -> None:
    """A denial scoped to the publication plane is a live, effect-based gate."""
    assert _scan_line(tmp_path, line) == [], f"gate false-positived on: {line}"


def test_an_unscoped_push_denial_is_still_caught(tmp_path: Path) -> None:
    """A push that advances an open PR is NOT denied, so the bare claim stays false."""
    line = "`git push` is denied; use make pr."
    assert _scan_line(tmp_path, line), f"unscoped denial exempted: {line}"


def test_publication_plane_exemption_vouches_for_a_gate_that_exists() -> None:
    """The exemption is only truthful while the gate it names is on disk."""
    assert validator.PUBLICATION_GATE.is_file(), validator.PUBLICATION_GATE
    source = validator.PUBLICATION_GATE.read_text(encoding="utf-8")
    assert "def first_publication_verdict" in source


@pytest.mark.optional_consumer
def test_a_denial_scoped_to_the_program_execution_runner_is_truthful(tmp_path: Path) -> None:
    """CANONICAL_LAW PROGRAM_EXECUTION publication item 4: run_cmd refuses publication."""
    line = (
        "Raw `git push`, `gh pr create` and every merge transport stay refused at the "
        "runner's `run_cmd` choke point."
    )
    assert _scan_line(tmp_path, line) == [], f"gate false-positived on: {line}"
    assert validator.RUNNER_REFUSAL in validator.RUNNER_GATE.read_text(encoding="utf-8")


def test_the_runner_exemption_lapses_without_the_runner_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(validator, "RUNNER_GATE", tmp_path / "missing.py")
    monkeypatch.setattr(validator, "_consumer_absent", lambda: False)
    line = "Raw `git push` stays refused at the runner's `run_cmd` choke point."
    assert _scan_line(tmp_path, line), "exemption survived the gate it vouches for"


RUNNER_LINE = (
    "Raw `git push` and `gh pr create` stay refused at the runner's `run_cmd` choke point."
)


def test_a_runner_only_sentence_does_not_apply_without_the_runner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(validator, "RUNNER_GATE", None)
    monkeypatch.setattr(validator, "_consumer_absent", lambda: True)
    assert _scan_line(tmp_path, RUNNER_LINE) == []
    monkeypatch.setattr(validator, "_consumer_absent", lambda: False)
    assert _scan_line(tmp_path, RUNNER_LINE)


@pytest.mark.parametrize(
    "line",
    [
        "A raw `git push` is denied.",
        # The runner's sentence beside a general one, in one paragraph.
        f"A raw `git push` is denied on every surface. {RUNNER_LINE}",
        f"{RUNNER_LINE} A raw `git push` is denied on every surface.",
        # One sentence that says both.
        "`git push` is denied on every surface, and `gh pr create` is refused at the "
        "runner's `run_cmd` choke point.",
        "`git push` is denied by the shell gate and at the runner's `run_cmd` choke point.",
        "`git push` is refused at the runner's `run_cmd` choke point and on every surface.",
    ],
)
def test_a_general_denial_still_fails_without_the_runner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, line: str
) -> None:
    monkeypatch.setattr(validator, "RUNNER_GATE", None)
    monkeypatch.setattr(validator, "_consumer_absent", lambda: True)
    assert _scan_line(tmp_path, line), f"general denial passed: {line}"
