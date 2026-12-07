"""Independent audit of scu-2026-12 lane V2 (Quantum-L9/Cursor-Governance#1535).

V2's record must state its one outcome consistently with its own receipts. At e4ab0faf the
outcome says the audits "returned **six `AUDIT FAIL` verdicts**" and that "the sixth is a repeat
FAIL at an unchanged head". The document's own step 4 cites seven distinct FAIL comment ids: five
in the table, plus #1525's second and third FAILs (7447174745 and 7447427827), which it excludes
from the defect count. REST agrees: issue comments on #1523-#1533 hold seven FAIL verdicts.
Of the two non-lane FAILs, only one (7447427827) was at an unchanged head. 7447174745 was at a
new head, 0cad6f1. These tests read only the document text.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DOC = REPO / "docs/campaigns/scu-2026-12/V2-utilization-outcome.md"
WORDS = {"five": 5, "six": 6, "seven": 7, "eight": 8}
FAIL_IDS = {
    "7446004927",
    "7446861467",
    "7446896109",
    "7447023266",
    "7447159856",
    "7447174745",
    "7447427827",
}


def _text() -> str:
    return DOC.read_text(encoding="utf-8")


def test_audit_every_fail_verdict_is_cited() -> None:
    assert FAIL_IDS <= set(re.findall(r"\b74\d{8}\b", _text()))


def test_audit_stated_fail_total_matches_the_cited_fail_verdicts() -> None:
    match = re.search(r"returned \*\*(\w+) `AUDIT FAIL` verdicts", _text())
    assert match, "outcome states no FAIL total"
    stated = WORDS.get(match.group(1).lower()) or int(match.group(1))
    assert stated == len(FAIL_IDS), f"outcome says {stated} FAIL verdicts; it cites {len(FAIL_IDS)}"
