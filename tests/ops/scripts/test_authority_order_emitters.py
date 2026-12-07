"""Conformance: every emitter of the authority chain ranks org law first.

`rules/01-authority-chain.mdc` places rung 0, `Quantum-L9/.github` org global
semantics and org policy, above `CANONICAL_LAW.md` (CANONICAL_LAW.md
`ORG_AUTHORITY_ABOVE_CG_LAW_V1`, CF-05). Every printed or generated restatement
of the chain must name rung 0 and must name it before `CANONICAL_LAW.md`.

Two layers:

* ``EMITTERS`` pins the known emitters (lane AUTH-ORDER-HOOK, census E1-E7 and
  R1-R3), so that deleting an authority sentence also fails.
* ``test_no_unlisted_emitter_omits_rung_0`` sweeps the surfaces those emitters
  live on, so that a new emitter cannot reintroduce the old order unnoticed.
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
]

SWEEP_GLOBS = (
    "environment/agents/**/*.md",
    "environment/agents/**/*.sh",
    ".claude/hooks/*.sh",
    "governance/*.md",
    "INVARIANTS.md",
    "ARCHITECTURE.md",
    "CLAUDE.md",
)
CHAIN_PHRASE = re.compile(
    r"authority order|invocation order|apply authority in this order|authority chain", re.I
)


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
    sentence = _sentence(text, start)
    assert LAW in sentence, f"{path}: authority sentence {anchor!r} no longer names {LAW}"
    assert not _rung_0_errors(path, sentence), _rung_0_errors(path, sentence)


def test_no_unlisted_emitter_omits_rung_0() -> None:
    errors: list[str] = []
    seen: set[Path] = set()
    for pattern in SWEEP_GLOBS:
        for path in sorted(ROOT.glob(pattern)):
            if path in seen or not path.is_file():
                continue
            seen.add(path)
            text = path.read_text(encoding="utf-8", errors="replace")
            for match in CHAIN_PHRASE.finditer(text):
                line_start = text.rfind("\n", 0, match.start()) + 1
                sentence = _sentence(text, line_start)
                where = f"{path.relative_to(ROOT)}:{text.count(chr(10), 0, match.start()) + 1}"
                # Only a sentence that orders CANONICAL_LAW.md against another rung
                # restates the chain; a passing mention of the file does not.
                if re.search(re.escape(LAW) + r"\S*\s*(?:>|→|->|&gt;|, then)", sentence):
                    errors.extend(_rung_0_errors(where, sentence))
    assert not errors, "\n".join(errors)
