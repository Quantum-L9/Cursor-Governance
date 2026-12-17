"""Auditor criteria for lane L3 of campaign CU-HARVEST-12-17 (PR #2186).

Authored by the independent auditor (AUD-L3), never by the lane builder. Each
test is an executable correctness criterion taken from the lane spec
(lanes/L3.md, its acceptance criteria and CTO directives CU-D2..CU-D6) or the
operator decisions it carries (CU4, CU7, CU8). The tests read only the
committed ledger and evidence under tests/campaigns/cu_harvest_12_17/L3/ and
never build a path into docs/ (INV-TESTS-NO-DOCS).
"""

from __future__ import annotations

import glob
import hashlib
import json
import random
import re
import subprocess
from collections import defaultdict
from pathlib import Path

LANE = Path(__file__).resolve().parent
REPO_ROOT = LANE.parents[3]
LEDGER = LANE / "findings.jsonl"
EVIDENCE = LANE / "evidence"

FOUR_CATEGORIES = {
    "implemented_unreachable",
    "exposed_unconsumed",
    "connected_unexecuted",
    "operational_underutilized",
}
PEER_CAMPAIGNS = {"Meta-Topology Loop (peer campaign)"}
CU7_REASON = re.compile(
    r"unobservable(?: for)? ([^(]*?)\(access: read-only by Founder decision CU7\)"
    r"|unobservable \(access: read-only by Founder decision CU7\): ([^\"]*)"
)


def _rows() -> list[dict]:
    return [
        json.loads(line) for line in LEDGER.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _details() -> dict[str, dict]:
    out = {}
    for line in (EVIDENCE / "details.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            out[d["id"]] = d
    return out


def _capability_key(record: dict) -> str:
    consumed = record["consumed"]
    repo = consumed["repository"].split("/")[1]
    path = consumed.get("path") or ""
    if path.startswith("cli:"):
        return f"cli:{repo}:{path[4:]}"
    path = path.lstrip("/")
    if "/actions/" in "/" + path:
        if not path.endswith((".yml", ".yaml")):
            path += "/action.yml"
        return f"action:{repo}:{path}"
    if "/workflows/" in "/" + path:
        return f"workflow_call:{repo}:{path}"
    return f"other:{repo}:{path}"


def _observed_repositories() -> set[str]:
    return {"Quantum-L9/" + Path(p).stem for p in glob.glob(str(EVIDENCE / "runs" / "*.json"))}


# --- 1. evidence exists and its sha256 matches -------------------------------


def test_every_local_evidence_path_exists_and_matches_its_sha256() -> None:
    problems = []
    for row in _rows():
        for item in row["evidence"]:
            where = item["path_or_url"]
            if re.match(r"^https?://", where):
                continue
            local = REPO_ROOT / where
            if not local.is_file():
                problems.append(f"{row['id']}: missing {where}")
            elif hashlib.sha256(local.read_bytes()).hexdigest() != item["sha256"]:
                problems.append(f"{row['id']}: sha256 differs for {where}")
    assert problems == []


# --- 2. sampled metric rows recompute from the raw evidence ------------------


def test_sampled_executed_by_metrics_recompute_from_consumption_records() -> None:
    """At least 10% (minimum 3) of metric rows, seeded, recompute from
    evidence/consumption.json: EXECUTED records by a consumer other than the
    producer itself."""
    records = json.loads((EVIDENCE / "consumption.json").read_text(encoding="utf-8"))["records"]
    executed: dict[str, set[str]] = defaultdict(set)
    for rec in records:
        if rec["class"] == "EXECUTED" and not rec.get("self"):
            executed[_capability_key(rec)].add(rec["consumer"]["repository"])
    candidates = [
        r
        for r in _rows()
        if (r.get("metric") or {}).get("name") == "executed_by_consumers"
        and r["subject"]["ref"].split(":")[0] in {"action", "cli", "workflow_call"}
    ]
    metric_rows = [r for r in _rows() if r.get("metric")]
    size = max(3, -(-len(metric_rows) // 10))
    nonzero = [r for r in candidates if r["metric"]["value"] > 0]
    rng = random.Random(2186)
    sample = nonzero + rng.sample([r for r in candidates if r not in nonzero], size)
    assert len(sample) >= size
    wrong = [
        (r["id"], r["metric"]["value"], sorted(executed.get(r["subject"]["ref"], set())))
        for r in sample
        if len(executed.get(r["subject"]["ref"], set())) != r["metric"]["value"]
    ]
    assert wrong == []


def test_calibration_figures_recompute_from_results() -> None:
    results = [
        json.loads(line)
        for line in (EVIDENCE / "calibration" / "results.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    evaluated = [r for r in results if "verdict" in r]
    scored = [r for r in evaluated if r["tests_status"] == "pass"]
    agree = [r for r in scored if not r["follow_ups"]]
    summary = json.loads((EVIDENCE / "calibration" / "summary.json").read_text(encoding="utf-8"))
    detail = summary["agreement_detail"]
    assert len(evaluated) == summary["n_evaluated"] == 252
    assert (len(agree), len(scored)) == (
        detail["tests_control_all_windows"]["agree"],
        detail["tests_control_all_windows"]["n"],
    )
    complete = [r for r in scored if r["window_complete"]]
    assert (
        sum(1 for r in complete if not r["follow_ups"])
        == detail["tests_control_complete_windows"]["agree"]
    )
    assert len(complete) == detail["tests_control_complete_windows"]["n"]
    assert detail["tests_control_all_windows"]["rate"] == round(len(agree) / len(scored), 3)
    assert detail["abstention_rate"] == round(
        sum(1 for r in evaluated if r["tests_status"] == "indeterminate") / len(evaluated), 3
    )
    # CU-D4 / CU-R4: the calibration measures a tool, not a capability, so it is
    # never a ledger row under a fifth class.
    assert [r["id"] for r in _rows() if "calibration" in r["subject"]["ref"]] == []


# --- 3. disposition, 4. source_bound / SHADOW, 5. no cost text ---------------


def test_every_row_carries_a_disposition() -> None:
    assert [
        r["id"]
        for r in _rows()
        if (r.get("disposition") or {}).get("type") not in {"ROUTED", "MEASURED", "PARKED"}
    ] == []


def test_no_source_bound_item_is_called_released_and_assurance_figures_are_shadow() -> None:
    problems = []
    for row in _rows():
        if row["source_bound"] and re.search(r"\b(is|was|as) released\b", json.dumps(row), re.I):
            problems.append(f"{row['id']}: source_bound row called released")
        metric = row.get("metric") or {}
        if re.search(r"assurance", json.dumps(metric), re.I) and "executed_by" not in metric.get(
            "name", ""
        ):
            if "SHADOW" not in metric.get("name", "") or "SHADOW" not in metric.get("basis", ""):
                problems.append(f"{row['id']}: Assurance figure not labelled SHADOW")
    assert problems == []


def test_no_dollar_or_billed_figure_in_lane_files() -> None:
    hits = []
    for path in [LEDGER, *sorted(EVIDENCE.rglob("*.json*"))]:
        text = path.read_text(encoding="utf-8")
        if re.search(r"\$\s?\d", text) or re.search(r"\bbilled\b", text, re.I):
            hits.append(str(path.relative_to(REPO_ROOT)))
    assert hits == []


def test_nothing_of_this_campaign_is_committed_under_reports() -> None:
    """Decision CU8: reports/ is gitignored and never holds campaign data."""
    tracked = subprocess.run(
        ["git", "ls-files", "--", "reports"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert [p for p in tracked if re.search(r"cu[-_]harvest", p, re.I)] == []


# --- 6. cause counts reconcile to their rows ---------------------------------


def test_repeat_of_names_a_row_with_the_same_route() -> None:
    rows = {r["id"]: r for r in _rows()}
    bad = [
        rid
        for rid, r in rows.items()
        if "repeat_of" in r
        and (r["repeat_of"] not in rows or rows[r["repeat_of"]]["disposition"] != r["disposition"])
    ]
    assert bad == []


def test_issue_routes_are_one_issue_per_upstream_cause() -> None:
    causes: dict[str, set[str]] = defaultdict(set)
    rows: dict[str, list[str]] = defaultdict(list)
    for d in _details().values():
        routed = d["disposition"].get("ROUTED")
        if routed and routed["via"].startswith("issue"):
            causes[routed["to"]].add(routed["cause"])
            rows[routed["to"]].append(d["id"])
    ledger = {r["id"]: r for r in _rows()}
    for to, ids in rows.items():
        heads = [i for i in ids if "repeat_of" not in ledger[i]]
        assert len(heads) == len(causes[to]), (to, heads, sorted(causes[to]))


# --- 7. spec acceptance criteria and carried decisions -----------------------


def test_every_capability_row_is_one_of_the_four_categories_or_unknown() -> None:
    """Acceptance criterion 1 and CTO DIRECTIVE CU-D4 ("No fifth category")."""
    extra = [
        (r["id"], r["class"])
        for r in _rows()
        if r["subject"]["kind"] == "capability" and r["class"] not in FOUR_CATEGORIES | {"unknown"}
    ]
    assert extra == []


def test_operational_underutilized_rows_name_consumers_and_adoption_mechanism() -> None:
    details = _details()
    bad = []
    for row in _rows():
        if row["class"] != "operational_underutilized":
            continue
        d = details[row["id"]]
        if not d.get("eligible") or not d.get("adoption_mechanism") or not row["evidence"]:
            bad.append(row["id"])
    assert bad == []


def test_unknown_reason_never_blames_cu7_for_a_repository_whose_runs_are_committed() -> None:
    """CU-D6 / CU7: "access: read-only by Founder decision CU7" is the reason only
    for repositories this session cannot observe. A repository whose Actions
    runs are committed under evidence/runs/ is observable; an UNKNOWN there has
    another cause and must say so."""
    observed = _observed_repositories()
    wrong = []
    for row in _rows():
        text = json.dumps(row)
        for match in CU7_REASON.finditer(text):
            named = {
                n.strip()
                for n in re.split(r"[,:]", match.group(1) or match.group(2) or "")
                if n.strip().startswith("Quantum-L9/")
            }
            if named & observed:
                wrong.append((row["id"], tuple(sorted(named & observed))))
    assert sorted(set(wrong)) == []


def test_peer_owned_rows_route_to_that_peer_by_cto_notice() -> None:
    """Decision CU4: a finding in a peer-owned area goes by direct CTO NOTICE to
    that peer; only an unowned repository gets an issue."""
    bad = [
        (r["id"], r["owner"], r["disposition"].get("to"), r["disposition"].get("via"))
        for r in _rows()
        if r["owner"] in PEER_CAMPAIGNS
        and r["disposition"]["type"] == "ROUTED"
        and not (
            r["disposition"]["to"] == r["owner"].removesuffix(" (peer campaign)")
            and "notice" in r["disposition"]["via"].lower()
        )
    ]
    assert bad == []
