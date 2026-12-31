#!/usr/bin/env python3
"""Fail if an active authority surface claims `git push` / `gh` is gate-denied.

PR #226 removed execution gating for `git` and `gh`; #235 replaced it with
effect-based guardrails (`ops/autonomy/git_guardrails.py`). The doctrine text did
not follow for three days, so every rung of the authority chain — CANONICAL_LAW
§6.2, the Autonomy Surface Profile, AGENTS.md, CLAUDE.md and rules 53/88/99 —
named a denial that `ops/autonomy/local_execution_gate.py` had stopped
performing. An agent reading any of them would have waited for an error that
never comes.

This gate keeps that from returning. It is deliberately narrow: it flags a
sentence that asserts a `git`/`gh` command IS denied, on a surface an agent
treats as law. Text that marks the claim as retired, or that states the current
model, is allowed — the point is truthfulness, not banning the words.

Historical evidence (docs/plans, reports, releases) is out of scope, same as
the sibling gate `validate_legacy_doctrine_residue.py`.

One denial of a git command IS performed, since CANONICAL_LAW §6.2.8 (2026-09-12):
`ops/autonomy/first_publication_gate.py` refuses a `git push` of a branch with
no open pull request, and `gh pr create`, as a first publication outside
`make pr`. A claim scoped to that effect — it names the first publication, the
missing open PR, or the gate itself — is truthful and is allowed; a bare "git
push is denied" still is not, because a push that advances an open PR is not.

A sentence only about Program Execution's own runner is judged against that runner. Where
Program Execution is absent (no registry entry and no tree) the sentence has no subject, so
it is printed as not applicable and does not fail. Partly present is not absent.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import consumer_registry  # noqa: E402 - names the optional runner the exemption below reads

#: Surfaces an agent reads as standing instruction. Files, then directories.
AUTHORITY_FILES = (
    "CANONICAL_LAW.md",
    "AGENTS.md",
    "CLAUDE.md",
    "ops/autonomy/surface_profile.yaml",
)
AUTHORITY_DIRS = (
    "rules",
    "environment/generated/llm-rules",
    "skills",
    "commands",
)

SKIP_DIR_PARTS = {"_archived", "archived", "reports", "__pycache__", ".git"}

SKIP_NAMES = {
    "validate_git_denial_residue.py",
    "test_validate_git_denial_residue.py",
}

TEXT_SUFFIXES = {".md", ".mdc", ".yaml", ".yml", ".json", ".txt"}

#: An assertion that a git/gh command is refused. Needs the command AND a denial
#: verb on the same line. Requiring a copula ("is denied") was too narrow: the
#: text this gate exists to catch read "`git push` / `gh pr create` / `make pr`
#: denied until `authorize-release`" — a bare participle. A skill's own
#: discipline ("NEVER raw git push") carries no denial verb and stays clean.
#: Anchored at \A deliberately. This is a *containment* test — two zero-width
#: lookaheads that consume nothing — so if it matches anywhere it matches at
#: offset 0, and letting `search` retry it at every offset is pure waste: each
#: retry rescans the rest of the unit, which is O(n^2). Units are whole
#: paragraphs and a generated manifest is one 50k-character paragraph with no
#: blank line in it, so that quadratic term hung this gate for minutes on a file
#: it was only ever going to clear. `[\s\S]` rather than `.` because a unit
#: that ever carries a newline must still be scanned end to end.
DENIAL_CLAIM = re.compile(
    r"(?i)\A"
    r"(?=[\s\S]*\b(?:git\s+push|gh\s+pr\s+create|gh\s+pr\s+edit)\b)"
    r"(?=[\s\S]*\b(?:denied|blocked|refused|rejected|prohibited)\b)"
)

#: The claim is fine when the unit also says it is no longer true, states a
#: condition, or is quoting the historical position. A bare §6.2.4 citation
#: is not an exemption — that section is exactly where a false denial is
#: likely to hide.
ALLOW_LINE = re.compile(
    r"(?i)("
    # `not denied`, `is *not* denied`, `NOT gate-denied`, `not mechanically denied`
    r"\bnot\b[\s*_`]*(?:mechanically |automatically |gate[- ])?deni|"
    r"not denied|"
    r"is NOT denied|"
    r"no longer|"
    r"not blocked|"
    r"never arrives|"
    r"stopped|"
    r"used to|"
    r"formerly|"
    r"historical|"
    r"superseded|"
    r"retired|"
    r"was denied|"
    r"if .*denied|"
    r"where .*denied|"
    r"elsewhere|"
    r"off doctrine but|"
    # The publication plane (§6.2.8): a denial scoped to a FIRST publication is
    # a live, effect-based gate, not the retired name-based one.
    r"first[\s*_`-]*publication|"
    r"no\s+open\s+(?:pull\s+request|pr)\b|"
    r"first_publication_gate"
    r")"
)

#: The live gate the publication-plane exemption above vouches for. Its absence
#: would make every "first publication is denied" sentence the exact untruth
#: this validator exists to catch, so the exemption is only valid while it exists.
PUBLICATION_GATE = ROOT / "ops" / "autonomy" / "first_publication_gate.py"

#: Program Execution's runner refuses every publication at its own ``run_cmd`` choke
#: point (``refuse_publication``). A denial scoped to that runner is a live gate in
#: Program Execution, not the retired agent-side name gate, so it is truthful — but
#: only while that refusal exists, and only when the unit names the choke point.
_CHOKE_POINT = r"runner'?s?\s+[`*]*run_cmd[`*]*\s+choke\s+point"
RUNNER_SCOPE = re.compile(rf"(?i){_CHOKE_POINT}")
RUNNER_REFUSAL = "def refuse_publication("


def _runner_gate() -> Path | None:
    """The runner's file; None when no usable consumer names one, so nothing is vouched for."""
    try:
        return consumer_registry.provider_path("publication-refusal")
    except consumer_registry.ProviderUnavailable:
        return None


RUNNER_GATE = _runner_gate()


#: One sentence whose only denial is the runner's own: a single denial verb, followed at
#: once by the choke point, which ends the sentence. RUNNER_SCOPE alone also matches a
#: paragraph or sentence that adds a general denial, which must keep failing.
_DENIED = r"\b(?:denied|blocked|refused|rejected|prohibited)\b"
DENIAL_VERB = re.compile(rf"(?i){_DENIED}")
RUNNER_ONLY = re.compile(rf"(?i){_DENIED}\s+at\s+the\s+{_CHOKE_POINT}\W*\Z")

CONSUMER = "program-execution-autonomy-consumer"
CONSUMER_TREE = ROOT / "environment" / "program-execution"


def _consumer_absent() -> bool:
    """True only when the registry has no entry and the tree is gone; unreadable is not absent."""
    try:
        return not consumer_registry.registered(CONSUMER) and not CONSUMER_TREE.exists()
    except consumer_registry.DeclarationError:
        return False


def _only_about_the_runner(claims: list[str]) -> bool:
    return all(RUNNER_ONLY.search(c) and len(DENIAL_VERB.findall(c)) == 1 for c in claims)


def _runner_gate_live() -> bool:
    if RUNNER_GATE is None:
        return False
    try:
        return RUNNER_REFUSAL in RUNNER_GATE.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False


def _candidates() -> list[Path]:
    seen: list[Path] = []
    for name in AUTHORITY_FILES:
        path = ROOT / name
        if path.is_file():
            seen.append(path)
    for directory in AUTHORITY_DIRS:
        base = ROOT / directory
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix not in TEXT_SUFFIXES:
                continue
            rel_parts = path.relative_to(ROOT).parts
            if any(part in SKIP_DIR_PARTS for part in rel_parts):
                continue
            if path.name in SKIP_NAMES:
                continue
            seen.append(path)
    return seen


def _paragraphs(text: str) -> list[tuple[int, str]]:
    """Blank-line-separated paragraphs with the first source line of each.

    Authority Markdown wraps mid-sentence. A denial split across two lines
    (command on one line, "denied at every phase" on the next) must still
    match. Location stays the paragraph start so the report is usable.
    """
    units: list[tuple[int, str]] = []
    start: int | None = None
    buf: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if line.strip() == "":
            if buf and start is not None:
                units.append((start, " ".join(buf)))
            buf = []
            start = None
            continue
        if start is None:
            start = number
        buf.append(line)
    if buf and start is not None:
        units.append((start, " ".join(buf)))
    return units


#: Sentence and list-item boundaries inside a joined paragraph. Markdown wraps
#: mid-sentence, so paragraphs are the right unit for *locating* a claim, but
#: they are too coarse for *asserting* one: an AGENTS.md paragraph that said
#: "Publish is `git push` ..." and, three bullets later, "If merge is blocked by
#: required checks" was flagged as claiming push is denied. The denial verb has
#: to attach to the command, so the claim is tested per clause while the
#: exemption stays paragraph-wide.
_CLAUSE_SPLIT = re.compile(r"(?:[.!?]\s+|\s+[-*]\s+|\s+\d+\.\s+)")


def _clauses(unit: str) -> list[str]:
    """Split a joined paragraph into sentence/list-item sized claims."""
    return [part for part in _CLAUSE_SPLIT.split(unit) if part.strip()]


def scan(paths: list[Path], not_applicable: list[str] | None = None) -> list[str]:
    """Untrue denial claims; those about an absent runner go to ``not_applicable`` instead."""
    findings = []
    absent = _consumer_absent()
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        rel = path.relative_to(ROOT).as_posix()
        for number, unit in _paragraphs(text):
            claims = [clause for clause in _clauses(unit) if DENIAL_CLAIM.search(clause)]
            if not claims:
                continue
            if ALLOW_LINE.search(unit):
                continue
            if RUNNER_SCOPE.search(unit) and _runner_gate_live():
                continue
            if absent and _only_about_the_runner(claims):
                if not_applicable is not None:
                    not_applicable.append(f"{rel}:{number}: {claims[0].strip()[:160]}")
                continue
            findings.append(f"{rel}:{number}: {unit.strip()[:160]}")
    return findings


def main(argv: list[str] | None = None) -> int:
    del argv
    if not PUBLICATION_GATE.is_file():
        # The publication-plane exemption vouches for this gate. Without it every
        # "first publication is denied" sentence is the untruth this validator
        # exists to catch, so the exemption cannot stand.
        print(
            "FAIL: ops/autonomy/first_publication_gate.py is missing, so doctrine claiming a "
            "first-publication denial (CANONICAL_LAW §6.2.8) names a gate that does not exist"
        )
        return 1
    not_applicable: list[str] = []
    findings = scan(_candidates(), not_applicable)
    for hit in not_applicable:
        print(f"NOT APPLICABLE (Program Execution is absent): {hit}")
    if findings:
        print("FAIL: active doctrine claims `git`/`gh` is denied by a gate")
        print(
            "local_execution_gate.py exempts git and gh (git_execution_exemption.py); "
            "denial is by effect via git_guardrails.py. See CANONICAL_LAW §6.2.4."
        )
        print("State the preference, or mark the claim retired — do not assert the block.")
        for hit in findings[:80]:
            print(f"  {hit}")
        if len(findings) > 80:
            print(f"  ... and {len(findings) - 80} more")
        return 1
    print("PASS: no active surface claims a git/gh gate denial")
    return 0


if __name__ == "__main__":
    sys.exit(main())
