"""Auditor criteria for MEM-HOOK-QUAL (campaign MEMORY-OPERATIONAL-ACTIVATION).

The reconciliation in ``docs/campaigns/MEMORY-OPERATIONAL-ACTIVATION/lanes/MEM-HOOK-QUAL.md``
gives each obligation of the hook qualification plan
(``docs/campaigns/memory-12-07-26/memory-hook-write-qualification-plan.md``) one status. The
plan's standard is that every evidence row is independently produced and bound to the exact
revisions that would run. Where its evidence column asks for "an independent audit verdict at
the bound revision", SATISFIED-ON-MAIN needs a verdict at that revision, not one at an earlier
pull-request head plus the lane's own test run. Otherwise the standard is lowered.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PLAN = REPO / "docs/campaigns/memory-12-07-26/memory-hook-write-qualification-plan.md"
LANE = REPO / "docs/campaigns/MEMORY-OPERATIONAL-ACTIVATION/lanes/MEM-HOOK-QUAL.md"

_ROW = re.compile(r"^\|\s*(?P<id>[SP]\d)\s*\|(?P<rest>.*)\|\s*$")


def _rows(path: Path) -> dict[str, list[str]]:
    rows: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _ROW.match(line)
        if match:
            rows[match.group("id")] = [cell.strip() for cell in match.group("rest").split("|")]
    return rows


def _bound_cg_revision(text: str) -> str:
    match = re.search(r"Cursor-Governance `origin/main` \*\*(?P<sha>[0-9a-f]{40})\*\*", text)
    assert match, "the lane names its bound Cursor-Governance revision"
    return match.group("sha")


# AUDITOR-SECTION-BEGIN (audit of #1822 @a0a5cc32cd939c0bc3128ccf6371e6b8034f6246, auditor
# session_0144YsS4PAADzHenhW2ybtKn).


def _needs_audit_at_bound(plan: dict[str, list[str]], row: str) -> bool:
    # The plan's evidence cell, or (for "As S1") the row it refers to.
    evidence = plan[row][-1]
    if re.match(r"^As (S\d)\b", plan[row][2]):
        evidence += " " + plan[re.match(r"^As (S\d)\b", plan[row][2]).group(1)][-1]
    return "independent audit" in evidence


def test_audit_a_row_needing_an_audit_at_the_bound_revision_is_not_satisfied_without_one() -> None:
    plan = _rows(PLAN)
    lane_text = LANE.read_text(encoding="utf-8")
    lane = _rows(LANE)
    bound = _bound_cg_revision(lane_text)
    lowered = []
    for row, cells in lane.items():
        status, evidence = cells[1], cells[2]
        if row not in plan or status != "SATISFIED-ON-MAIN":
            continue
        if not _needs_audit_at_bound(plan, row):
            continue
        verdicts = re.findall(r"AUDIT PASS @([0-9a-f]{7,40})", evidence)
        if not any(bound.startswith(sha) or sha.startswith(bound[:7]) for sha in verdicts):
            lowered.append((row, verdicts))
    assert lowered == [], (
        "SATISFIED-ON-MAIN on rows whose plan requires an independent audit verdict at the "
        f"bound revision {bound[:9]}, citing only verdicts at other revisions: {lowered}"
    )


# AUDITOR-SECTION-END
