"""Lane L3 (CU-HARVEST-12-17) acceptance checks on the committed L3 ledger.

Schema conformance is lane L1's shared ledger test; this file checks the L3
spec's own acceptance criteria (docs/campaigns/CU-HARVEST-12-17/lanes/L3.md,
read by a person, never opened by this test):

1. every capability row has exactly one of the four categories, or is
   ``unknown`` with a stated reason;
2. every ``operational_underutilized`` row has an EXECUTED consumer (k >= 1),
   names its eligible consumers and an adoption mechanism, and cites evidence;
3. every row judged from the Meta executed-consumption census is
   ``source_bound``, and every Assurance-derived figure is labelled SHADOW;
4. operational_underutilized rows rank first; each row has one disposition;
   local evidence digests match the committed bytes.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

LANE = Path(__file__).resolve().parent
REPO = LANE.parents[3]
FINDINGS = LANE / "findings.jsonl"
DETAILS = LANE / "evidence" / "details.jsonl"
CATEGORIES = {
    "operational_underutilized",
    "connected_unexecuted",
    "exposed_unconsumed",
    "implemented_unreachable",
}
TOPOLOGY_NOTE = "topology impact UNKNOWN"


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


ROWS = _jsonl(FINDINGS)
DETAIL = {d["id"]: d for d in _jsonl(DETAILS)}


def test_every_row_has_a_detail_record() -> None:
    assert ROWS, "L3 ledger is empty"
    assert {r["id"] for r in ROWS} == set(DETAIL)


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["id"])
def test_category_is_one_of_four_or_unknown_with_reason(row: dict) -> None:
    if row["class"] == "shadow_calibration":
        assert row["metric"]["name"].startswith("SHADOW")
        return
    assert row["class"] in CATEGORIES | {"unknown"}
    if row["class"] == "unknown":
        reasons = [u for u in row["unknowns"] if not u.startswith(TOPOLOGY_NOTE)]
        assert reasons and all(reason.strip() for reason in reasons)


@pytest.mark.parametrize(
    "row", [r for r in ROWS if r["class"] == "operational_underutilized"], ids=lambda r: r["id"]
)
def test_operational_underutilized_names_an_executing_consumer_and_mechanism(row: dict) -> None:
    detail = DETAIL[row["id"]]
    assert detail["k"] >= 1 and detail["executed_by"], "needs an EXECUTED consumer (TASK 6)"
    assert len(detail["eligible"]) > detail["k"], "needs more eligible consumers than executing"
    assert detail["adoption_mechanism"].strip()
    assert row["evidence"]


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["id"])
def test_census_rows_are_source_bound_and_assurance_rows_shadow(row: dict) -> None:
    detail = DETAIL[row["id"]]
    if any("consumption.json" in e for e in detail["evidence"]):
        assert row["source_bound"] is True
    if detail.get("shadow"):
        assert "metric" in row and row["metric"]["name"].startswith("SHADOW")


def test_operational_underutilized_ranks_first() -> None:
    classes = [r["class"] for r in ROWS]
    first_other = next(i for i, c in enumerate(classes) if c != "operational_underutilized")
    assert "operational_underutilized" not in classes[first_other:]


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["id"])
def test_one_disposition_and_local_evidence_digests_match(row: dict) -> None:
    assert row["disposition"]["type"] in {"ROUTED", "MEASURED", "PARKED"}
    for item in row["evidence"]:
        where = item["path_or_url"]
        if where.startswith("https://"):
            continue
        local = REPO / where
        assert local.is_file(), where
        assert hashlib.sha256(local.read_bytes()).hexdigest() == item["sha256"], where
