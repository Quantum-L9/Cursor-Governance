"""Conformance: every emitter of the authority chain ranks org law first.

`rules/01-authority-chain.mdc` places rung 0, `Quantum-L9/.github` org global
semantics and org policy, above `CANONICAL_LAW.md` (CANONICAL_LAW.md
`ORG_AUTHORITY_ABOVE_CG_LAW_V1`, CF-05). Every printed or generated restatement
of the chain must name rung 0 and must name it before `CANONICAL_LAW.md`.

Two layers:

* ``EMITTERS`` pins the known emitters (lane AUTH-ORDER-HOOK, census E1-E7 and
  R1-R3), so that deleting an authority sentence also fails.
* ``test_no_unlisted_emitter_omits_rung_0`` sweeps the surfaces those emitters
  live on, so that a new emitter cannot reintroduce the old order unnoticed. It
  reads Markdown, rules, shell and Python sources, and it treats a chain written
  as a numbered list under an authority heading the same as a `>`/`→` chain
  (audit F1 at a6fd4d48: `doc_root.py` emitted a numbered list from Python).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
RUNG_0 = "Quantum-L9/.github"
LAW = "CANONICAL_LAW.md"

# (path, phrase that opens the authority sentence)
EMITTERS: list[tuple[str, str]] = [
    (
        "environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh",
        "authority order:",
    ),
    (".claude/hooks/session_start_claude_governance.sh", "authority order:"),
    ("environment/agents/adapters/claude-code/hooks/SESSION_START_SPEC.md", "Authority order:"),
    ("environment/agents/adapters/codex/agents-block.md", "Authority order:"),
    ("environment/agents/adapters/gemini/gemini-block.md", "Authority order:"),
    ("environment/agents/adapters/generic/bootstrap.template.md", "Authority order:"),
    ("environment/agents/adapters/manus/session_bootstrap.md", "Apply authority in this order:"),
    ("INVARIANTS.md", "Authority for day-to-day work:"),
    ("environment/agents/HANDOFF.md", "invocation order ("),
    ("environment/agents/HANDOFF.md", "The authority order"),
    ("environment/agents/analysis_notes.md", "Authority order:"),
    ("skills/l9-update-agent-docs/scripts/doc_root.py", r'## Authority chain\n\n"'),
    ("skills/l9-update-agent-docs/scripts/doc_root.py", r'## Authority\n\n"'),
    ("skills/l9-chat-extraction/SKILL.md", "## Authority Order"),
    ("skills/l9-graphiti-memory/SKILL.md", "\n## Authority\n"),
]

SWEEP_GLOBS = (
    "environment/**/*.md",
    "environment/**/*.sh",
    "environment/**/*.py",
    ".claude/hooks/*.sh",
    "governance/**/*.md",
    "docs/governance/**/*.md",
    "rules/*.mdc",
    "skills/**/*.md",
    "skills/**/*.py",
    "ops/**/*.py",
    "ops/**/*.sh",
    "commands/*.md",
    "*.md",
)
# Test fixtures and archived skills are not emitters.
SKIP_PARTS = frozenset({"tests", "_archived", ".venv", "node_modules"})
CHAIN_PHRASE = re.compile(
    r"authority order|invocation order|apply authority in this order|authority chain"
    r"|#{1,6} authority\b",
    re.I,
)
# A heading line, also when it sits inside a quoted string of a generator.
HEADING = re.compile(r"^\W*#{1,6}\s")
NEXT_HEADING = re.compile(r"(?m)^\W*#{1,6}\s")
ORDERED = re.compile(re.escape(LAW) + r"\S*\s*(?:>|→|->|&gt;|, then)")
NUMBERED = re.compile(r"(?m)^\W*1\.\s+\W*" + re.escape(LAW))

# A restatement that cannot be edited in place because its file is additive_only
# (`ops/config/root-file-protection.json`). Each entry names the marker of the
# appended section that corrects it; the exemption holds only while that marker
# and its coordinate are present in the same file.
CORRECTED_IN_PLACE: dict[tuple[str, int], tuple[str, str]] = {
    ("AGENTS.md", 8): ("<!-- ORG_LAW_CONFLICT_RULINGS_V1 -->", "lines 8–9"),
}


def _sentence(text: str, start: int) -> str:
    """Return the paragraph (up to a blank line) that begins at ``start``."""
    end = text.find("\n\n", start)
    return text[start:] if end < 0 else text[start:end]


def _rung_0_errors(where: str, sentence: str) -> list[str]:
    law = sentence.find(LAW)
    if law < 0:
        return []
    org = sentence.find(RUNG_0)
    if org < 0:
        return [f"{where}: names {LAW} without rung 0 ({RUNG_0})"]
    if org > law:
        return [f"{where}: ranks {LAW} above rung 0 ({RUNG_0})"]
    return []


@pytest.mark.parametrize(("path", "anchor"), EMITTERS, ids=lambda v: str(v))
def test_emitter_ranks_rung_0_above_canonical_law(path: str, anchor: str) -> None:
    text = (ROOT / path).read_text(encoding="utf-8")
    start = text.find(anchor)
    assert start >= 0, f"{path}: authority sentence {anchor!r} not found"
    sentence = _scope(text, start + 1 if text[start] == "\n" else start)
    assert LAW in sentence, f"{path}: authority sentence {anchor!r} no longer names {LAW}"
    assert not _rung_0_errors(path, sentence), _rung_0_errors(path, sentence)


def _scope(text: str, match_start: int) -> str:
    """The text a chain phrase governs: its heading's section, else its paragraph."""
    line_start = text.rfind("\n", 0, match_start) + 1
    line_end = text.find("\n", match_start)
    line = text[line_start:] if line_end < 0 else text[line_start:line_end]
    if HEADING.match(line) and line_end >= 0:
        following = NEXT_HEADING.search(text, line_end + 1)
        return text[line_start:] if following is None else text[line_start : following.start()]
    return _sentence(text, line_start)


def _exempt(rel: str, line: int, text: str) -> bool:
    entry = CORRECTED_IN_PLACE.get((rel, line))
    return entry is not None and entry[0] in text and entry[1] in text


def _sweep_errors() -> list[str]:
    errors: list[str] = []
    seen: set[Path] = set()
    for pattern in SWEEP_GLOBS:
        for path in sorted(ROOT.glob(pattern)):
            if path in seen or not path.is_file():
                continue
            seen.add(path)
            rel_parts = path.relative_to(ROOT).parts
            if SKIP_PARTS.intersection(rel_parts):
                continue
            rel = path.relative_to(ROOT).as_posix()
            text = path.read_text(encoding="utf-8", errors="replace")
            for match in CHAIN_PHRASE.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                scope = _scope(text, match.start())
                # Only an ordering of CANONICAL_LAW.md against another rung restates
                # the chain: a `>`/`→` chain, or a numbered list whose first item is
                # CANONICAL_LAW.md. A passing mention of the file does not.
                if not (ORDERED.search(scope) or NUMBERED.search(scope)):
                    continue
                if _exempt(rel, line, text):
                    continue
                errors.extend(_rung_0_errors(f"{rel}:{line}", scope))
    return errors


def test_no_unlisted_emitter_omits_rung_0() -> None:
    errors = _sweep_errors()
    assert not errors, "\n".join(sorted(set(errors)))


def test_corrected_in_place_exemptions_still_hold() -> None:
    for (rel, line), (marker, coordinate) in CORRECTED_IN_PLACE.items():
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert LAW in text.splitlines()[line - 1], f"{rel}:{line} no longer names {LAW}"
        assert marker in text and coordinate in text, (
            f"{rel}:{line} is exempt only while {marker} corrects {coordinate}"
        )
