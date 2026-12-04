"""Audit of Quantum-L9/Cursor-Governance#1511 (W4-DOG) at head b75cccb.

The CTO's audit asks that BASELINE.md's numbers reproduce from the committed probe. A live run of
``ops/scripts/projection_reuse_probe.py`` at this head reproduces every non-timing fact in the
tables (22 verifications, 10 distinct compositions, 12 repeats, the per-bundle partition). Two
figures in the prose contradict the doc's own table and the repository, so they are not
reproducible (L9-ASSURANCE-001):

F1511-1  "all 63 components would be reusable": the partition table's Components column (and the
         probe's ``bundles[*].partition.components``) sums to 53.
F1511-2  "The other four bundles under generated/governance/ are not selected": the head carries
         15 ``bundle.lock.json`` under ``generated/governance/``; the table probes 10, so five
         were not probed (architecture_intelligence, auditor_execution, coding_agent_execution,
         operating_plane_v2, pr_audit).

Each test re-reads the committed evidence and fails while the prose disagrees with the table or
the tree.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DOC = ROOT / "docs/evidence/dogfood-w4/BASELINE.md"
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
PARTITION_ROW = re.compile(
    r"^\| [a-z-]+@\d+ \| \*{0,2}`[0-9a-f]{8}`\*{0,2} \| (?P<components>\d+) \|",
    re.MULTILINE,
)


def _text() -> str:
    return DOC.read_text("utf-8")


def _partition_components() -> list[int]:
    section = _text().split("### Reused/affected partition", 1)[1].split("## Inferences", 1)[0]
    rows = [int(m["components"]) for m in PARTITION_ROW.finditer(section)]
    assert rows, "BASELINE.md has no partition table rows"
    return rows


def test_f1511_1_component_total_matches_the_partition_table() -> None:
    match = re.search(r"all (\d+) components would be reusable", _text())
    assert match, "BASELINE.md no longer states a component total"
    assert int(match.group(1)) == sum(_partition_components())


def test_f1511_2_unprobed_bundle_count_matches_the_tree() -> None:
    match = re.search(r"The other (\w+) bundles\s+under `generated/governance/`", _text())
    assert match, "BASELINE.md no longer states the unprobed bundle count"
    stated = WORDS.get(match.group(1), None)
    if stated is None:
        stated = int(match.group(1))
    on_disk = len(list((ROOT / "generated/governance").glob("*/bundle.lock.json")))
    assert stated == on_disk - len(_partition_components())
