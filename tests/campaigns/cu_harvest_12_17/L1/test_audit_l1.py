"""Independent audit criteria for CU-HARVEST-12-17 lane L1 (auditor AUD-L1).

Written by the lane's auditor, not by L1. Each test recomputes a ledger claim
from the committed raw evidence (snapshot-t0.json, ci-triage records, Core
receipts and resolver outputs) instead of trusting the row that states it.

Audited head: Quantum-L9/Cursor-Governance#2184 @ d4f65c3dfdf6f1be6a9859b380e00507f4013efc.
Lane spec: docs/campaigns/CU-HARVEST-12-17/lanes/L1.md at that head (not read here:
INV-TESTS-NO-DOCS).
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
LANE = Path(__file__).resolve().parent
LEDGER = LANE / "findings.jsonl"
EVIDENCE = LANE / "evidence"
SNAPSHOT = EVIDENCE / "snapshot-t0.json"
RECEIPTS = EVIDENCE / "generated" / "receipts"
RED = {"failure", "timed_out", "startup_failure", "action_required"}


def _rows() -> list[dict]:
    return [
        json.loads(line) for line in LEDGER.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _by_id() -> dict[str, dict]:
    return {row["id"]: row for row in _rows()}


def _snapshot() -> dict:
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def _minutes(check: dict) -> float:
    start = datetime.fromisoformat(check["started_at"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(check["completed_at"].replace("Z", "+00:00"))
    return (end - start).total_seconds() / 60


def _red_checks() -> dict[int, tuple[str, int, dict]]:
    """Red check runs on open PR heads at T0, keyed by check-run id."""
    found: dict[int, tuple[str, int, dict]] = {}
    for name, repo in _snapshot()["repos"].items():
        if repo.get("status") != "OK":
            continue
        for pr in repo["open_prs"]:
            for check in pr["checks"]:
                if check.get("conclusion") in RED:
                    found[check["id"]] = (f"Quantum-L9/{name}", pr["number"], check)
    return found


def _check_id(row: dict) -> int | None:
    match = re.search(r"\(check (\d+)\)", row["subject"]["ref"])
    return int(match.group(1)) if match else None


# 1. Evidence paths exist and their sha256 matches (independent recomputation).
def test_every_local_evidence_path_exists_and_hashes() -> None:
    bad = []
    for row in _rows():
        for item in row["evidence"]:
            where = item["path_or_url"]
            if re.match(r"^https?://", where):
                continue
            path = REPO_ROOT / where
            if not path.is_file():
                bad.append(f"{row['id']}: missing {where}")
            elif hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
                bad.append(f"{row['id']}: sha256 differs {where}")
    assert bad == []


def test_no_evidence_path_is_under_reports() -> None:
    paths = [e["path_or_url"] for r in _rows() for e in r["evidence"]]
    assert [p for p in paths if p.startswith("reports/")] == []


# 2. Metric rows recompute from snapshot-t0.json and the triage records.
def test_red_check_population_reconciles_to_rows() -> None:
    red = _red_checks()
    assert len(red) == 10
    assert len({(repo, pr) for repo, pr, _ in red.values()}) == 6
    covered = {cid for row in _rows() if (cid := _check_id(row)) is not None}
    assert covered == set(red), f"red checks without a row: {set(red) - covered}"


def test_symptom_minutes_recompute_from_snapshot() -> None:
    red = _red_checks()
    checked = 0
    for row in _rows():
        cid = _check_id(row)
        if cid is None or row.get("metric", {}).get("name") != "job_wall_clock":
            continue
        assert round(_minutes(red[cid][2]), 2) == row["metric"]["value"], row["id"]
        if row["disposition"]["type"] == "MEASURED":
            assert row["disposition"]["value"] == row["metric"]["value"], row["id"]
        checked += 1
    assert checked == 10


def test_subject_sha_is_the_pr_head_at_t0() -> None:
    heads = {
        (f"Quantum-L9/{name}", pr["number"]): pr["head"]
        for name, repo in _snapshot()["repos"].items()
        if repo.get("status") == "OK"
        for pr in repo["open_prs"]
    }
    for row in _rows():
        if row["subject"]["kind"] != "pr":
            continue
        number = int(re.match(r"#(\d+)", row["subject"]["ref"]).group(1))
        head = heads[(row["subject"]["repo"], number)]
        assert head.startswith(row["subject"]["sha"]), row["id"]


def test_superseded_and_at_tip_default_runs_recompute() -> None:
    total = superseded = 0
    at_tip = []
    for name, repo in _snapshot()["repos"].items():
        if repo.get("status") != "OK":
            continue
        for run in repo["failed_default_runs"]:
            total += 1
            assert run["superseded"] == (run["head_sha"] != repo["default_tip"]), run["id"]
            if run["superseded"]:
                superseded += 1
            else:
                at_tip.append(run["id"])
    rows = _by_id()
    assert total == 170
    assert superseded == rows["L1-M01-superseded-default-failures"]["metric"]["value"] == 169
    assert rows["L1-M01-superseded-default-failures"]["disposition"]["value"] == 169
    assert at_tip == [49930683622]
    assert rows["L1-C07-gate-image-named-user"]["metric"]["value"] == len(at_tip)
    assert "49930683622" in rows["L1-C07-gate-image-named-user"]["subject"]["ref"]


def test_c08_triage_unknown_count_recomputes() -> None:
    red = unknown = 0
    for path in sorted((EVIDENCE / "triage").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        assert record["schema"] == "l9.ci-triage/v1"
        for check in record["checks"]:
            if check["conclusion"] in RED:
                red += 1
                unknown += check["verdict"] == "unknown"
    assert (
        f"{unknown}/{red}"
        == _by_id()["L1-C08-ci-triage-log-unreadable"]["metric"]["value"]
        == "9/10"
    )


# 3. No row lacks a disposition.
def test_every_row_has_exactly_one_known_disposition() -> None:
    for row in _rows():
        assert row["disposition"]["type"] in {"ROUTED", "MEASURED", "PARKED"}, row["id"]
        if row["disposition"]["type"] == "ROUTED":
            assert row["disposition"]["to"].strip(), row["id"]


# 4. No source_bound item is called released; no unlabelled Assurance figure.
def test_source_bound_rows_never_claim_released() -> None:
    for row in _rows():
        text = json.dumps(row).lower()
        if row["source_bound"]:
            assert not re.search(r"\breleased\b", text), row["id"]
        # An Assurance figure is a metric or evidence item produced by Assurance;
        # naming the l9-assurance repository (an UNKNOWN row) is not one.
        figures = [row.get("metric", {}).get("name", "")] + [e["kind"] for e in row["evidence"]]
        if any("assurance" in f.lower() for f in figures):
            assert "shadow" in text, row["id"]


# 5. No dollar or "billed" figure.
def test_no_cost_figures() -> None:
    text = LEDGER.read_text(encoding="utf-8")
    assert not re.search(r"\$\s?\d", text)
    assert not re.search(r"\bbilled\b", text, re.IGNORECASE)


# 6. Cause counts reconcile to their rows.
def test_cause_counts_reconcile_to_repeat_rows() -> None:
    rows = _rows()
    by = {r["id"]: r for r in rows}
    for row in rows:
        if row.get("repeat_of"):
            parent = by[row["repeat_of"]]
            assert parent["class"] == row["class"], row["id"]
    for cause in (
        "L1-C01-dependabot-gh-token",
        "L1-C02-memory-pin-bump-incomplete",
        "L1-C05-deploy-l9meta-grants-file",
    ):
        children = [r for r in rows if r.get("repeat_of") == cause]
        assert by[cause]["metric"]["name"] == "red_checks_at_t0"
        assert by[cause]["metric"]["value"] == len(children), cause


def test_compression_ratio_reconciles() -> None:
    red = _red_checks()
    rows = _rows()
    cause_of: dict[int, str] = {}
    for row in rows:
        cid = _check_id(row)
        if cid is not None:
            cause_of[cid] = row.get("repeat_of") or row["id"]
    pr_causes = set(cause_of.values())
    assert len(red) == 10 and len(pr_causes) == 5
    assert len(pr_causes | {"L1-C07-gate-image-named-user"}) == 6


# 7. Acceptance: every central_ci_defect row cites an owner attribution or a
# Core receipt plus its ci-triage class, each by path and sha256.
def test_central_ci_defect_rows_cite_attribution_or_receipt_plus_triage() -> None:
    for row in _rows():
        if row["class"] != "central_ci_defect":
            continue
        kinds = {e["kind"]: e for e in row["evidence"]}
        attribution = kinds.get("owner-attribution")
        if attribution:
            record = json.loads(
                (REPO_ROOT / attribution["path_or_url"]).read_text(encoding="utf-8")
            )
            assert record["schema_version"] == "l9.owner-attribution/v1", row["id"]
        else:
            assert "core-analyze-receipt" in kinds and "ci-triage" in kinds, row["id"]


def test_attribution_binds_the_committed_receipt() -> None:
    record = json.loads((EVIDENCE / "attr-49619495557.json").read_text(encoding="utf-8"))
    receipt = RECEIPTS / "core-analyze-receipt-49619495557.json"
    assert record["source"]["sha256"] == hashlib.sha256(receipt.read_bytes()).hexdigest()
    assert (
        record["owner"]["revision"] == json.loads(receipt.read_text(encoding="utf-8"))["core_sha"]
    )


# Spec step 3 / REPORT "The full sha256 values are in the ledger rows":
# every Core run whose receipt is committed must carry its artifact-zip sha256
# in a ledger row. Finding AUD-L1-F1.
@pytest.mark.parametrize(
    "receipt", sorted(RECEIPTS.glob("core-analyze-receipt-*.json")), ids=lambda p: p.stem
)
def test_every_committed_core_receipt_has_its_artifact_zip_sha256_in_the_ledger(
    receipt: Path,
) -> None:
    run = receipt.stem.rsplit("-", 1)[1]
    zips = [
        e
        for r in _rows()
        for e in r["evidence"]
        if e["kind"] == "core-analyze-receipt-artifact-zip"
        and f"/runs/{run}/artifacts/" in e["path_or_url"]
    ]
    assert zips, f"run {run}: no ledger row records the artifact zip sha256"


# Committed evidence must be bound to a ledger claim; unbound evidence cannot be
# checked against the row it supports. Finding AUD-L1-F2.
def test_every_committed_evidence_file_is_cited_by_a_row() -> None:
    cited = {e["path_or_url"] for r in _rows() for e in r["evidence"]}
    uncited = [
        p.relative_to(REPO_ROOT).as_posix()
        for p in sorted(EVIDENCE.rglob("*.json"))
        if p.relative_to(REPO_ROOT).as_posix() not in cited
    ]
    assert uncited == []
