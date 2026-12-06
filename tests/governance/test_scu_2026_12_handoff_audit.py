"""Auditor tests for the scu-2026-12 handoff record (PR #1563).

The record must name no model, and it must not leave assessor verdicts
open after the assessor delivered them.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RECORD_DIRS = (
    ROOT / "docs/campaigns/12-05-26/scu-2026-12",
    ROOT / "docs/campaigns/scu-2026-12/CG-ARC-01",
)
HANDOFF_FILES = [
    p
    for d in RECORD_DIRS
    for p in sorted(d.rglob("*"))
    if p.is_file()
    and p.suffix in {".md", ".yaml", ".json"}
    and "lanes" not in p.relative_to(d).parts
]
MODEL_NAME = re.compile(
    r"(?i)\b(deepseek|gpt-?\d|claude-(opus|sonnet|haiku|fable)|gemini|llama|mistral|qwen)\b"
)


@pytest.mark.parametrize("path", HANDOFF_FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_handoff_record_names_no_model(path: Path) -> None:
    hits = [
        f"{n}: {m.group(0)}"
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        for m in MODEL_NAME.finditer(line)
    ]
    assert not hits, f"model names in {path.name}: {hits}"


def test_foundation_census_verdict_recorded() -> None:
    receipt = ROOT / "docs/campaigns/scu-2026-12/CG-ARC-01/G0/census-foundation.receipt.yaml"
    text = receipt.read_text(encoding="utf-8")
    assert "verdict pending" not in text, (
        "assessor delivered 'G0-ASSESS foundation-census PASS' before the head commit"
    )


def test_d02_reconciliation_verdict_recorded() -> None:
    brief = ROOT / "docs/campaigns/12-05-26/scu-2026-12/handoff/cg-arc-01.md"
    text = brief.read_text(encoding="utf-8")
    assert "independent assessment pending" not in text, (
        "assessor delivered 'G0-ASSESS D-02-reconciliation NOT COMPLETE' (finding R2a)"
    )
