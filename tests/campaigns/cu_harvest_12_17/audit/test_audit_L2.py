"""Auditor regressions for lane L2 (PR #2198), derived from raw REST evidence.

D1(a) uses the raw jobs of l9-deploy run 49808436797, read by the auditor over
REST (``GET repos/Quantum-L9/l9-deploy/actions/runs/49808436797/attempts/1/jobs``)
on 2026-12-17, embedded below verbatim in the fields that matter. ``pr / body``
was cancelled after 302 s and never started a step, so it held no runner: none
of its seconds may be counted as superseded, and superseded seconds can never
exceed the seconds of jobs that ran a step.

D1(b) re-derives every identical_tree_repeat flag from the committed execution
tables: a flag needs a *different* run, at attempt 1, completed with a
conclusive result (success or failure) on the same workflow and tree, that
ended no later than the flagged execution started.

D1(c) rejects coverage language that reaches past the measured runs.

INV-TESTS-NO-DOCS (ops/scripts/validate_tests_no_docs.py) forbids a test that
resolves a path under docs/. The D1(c) checks therefore read the report the lane
method generates: ``build.py`` (which reads only ``evidence/*``) is run on a copy
of the lane in a temporary directory and the generated REPORT.md is checked.
The committed docs/.../L2/REPORT.md is that generator's output.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
LANE = ROOT / "tests" / "campaigns" / "cu_harvest_12_17" / "L2"
EVIDENCE = LANE / "evidence"

RAW_49808436797 = [
    {
        "name": "pr / gates",
        "conclusion": "success",
        "started_at": "2026-12-16T13:31:23Z",
        "completed_at": "2026-12-16T13:31:27Z",
        "steps": 3,
    },
    {
        "name": "pr / body",
        "conclusion": "cancelled",
        "started_at": "2026-12-16T13:31:22Z",
        "completed_at": "2026-12-16T13:36:24Z",
        "steps": 0,
    },
    {
        "name": "issue",
        "conclusion": "skipped",
        "started_at": "2026-12-16T13:31:22Z",
        "completed_at": "2026-12-16T13:31:21Z",
        "steps": 0,
    },
]


def _ts(v: str) -> float:
    return datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()


def _rows(repo: str) -> list[dict]:
    out: list[dict] = []
    for p in sorted(EVIDENCE.glob(f"executions-{repo}.*.jsonl")):
        out += [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
    return out


def _repos() -> list[str]:
    return sorted(
        {
            p.name.removeprefix("executions-").rsplit(".", 2)[0]
            for p in EVIDENCE.glob("executions-*.jsonl")
        }
    )


def test_d1a_stepless_cancelled_job_adds_no_superseded_seconds() -> None:
    ran = sum(
        max(0.0, _ts(j["completed_at"]) - _ts(j["started_at"]))
        for j in RAW_49808436797
        if j["steps"] > 0
    )
    assert ran == 4.0
    row = [r for r in _rows("l9-deploy") if r["run_id"] == 49808436797 and r["attempt"] == 1]
    assert len(row) == 1, "run 49808436797 attempt 1 missing from the l9-deploy table"
    assert 0 <= row[0]["sup_s"] <= ran + 0.1, row[0]
    assert row[0]["end"] - row[0]["start"] <= ran + 1, row[0]


@pytest.mark.parametrize("repo", _repos())
def test_d1a_superseded_within_runner_seconds(repo: str) -> None:
    bad = [
        (r["run_id"], r["attempt"], r["sup_s"], r["job_s"])
        for r in _rows(repo)
        if not 0 <= r["sup_s"] <= r["job_s"] + 0.1
    ]
    assert bad == [], f"{repo}: {len(bad)} rows, first {bad[:5]}"


@pytest.mark.parametrize("repo", _repos())
def test_d1b_identical_tree_flag_has_distinct_conclusive_first_attempt(repo: str) -> None:
    rows = _rows(repo)
    firsts: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        if r["attempt"] == 1 and r.get("tree"):
            firsts[(r["workflow_id"], r["tree"])].append(r)
    orphans = []
    for r in rows:
        if not r.get("itr"):
            continue
        if r["attempt"] != 1:
            orphans.append((r["run_id"], "flag on attempt > 1"))
            continue
        ok = any(
            o["run_id"] != r["run_id"]
            and o["conclusion"] in ("success", "failure")
            and o["end"] is not None
            and r["start"] is not None
            and o["end"] <= r["start"]
            for o in firsts[(r["workflow_id"], r["tree"])]
        )
        if not ok:
            orphans.append((r["run_id"], "no distinct conclusive prior first attempt"))
    assert orphans == [], f"{repo}: {len(orphans)} flags, first {orphans[:5]}"


EXTRAPOLATION = re.compile(
    r"(would be (higher|larger|at least)|(higher|larger|more) by an unknown|"
    r"true (baseline|figure|total) is (higher|larger)|org-wide|organi[sz]ation-wide|every tree|"
    r"per (year|month|week)|annuali[sz]ed|projected|extrapolat(e|ed|ing) to)",
    re.IGNORECASE,
)


@pytest.fixture(scope="module")
def generated_report(tmp_path_factory: pytest.TempPathFactory) -> str:
    work = tmp_path_factory.mktemp("l2")
    lane = work / "L2"
    shutil.copytree(EVIDENCE, lane / "evidence")
    report = work / "REPORT.md"
    subprocess.run(
        [sys.executable, str(lane / "evidence" / "method" / "build.py"), str(lane), str(report)],
        check=True,
        capture_output=True,
    )
    return report.read_text()


def test_d1c_report_and_ledger_do_not_extrapolate_beyond_measured_runs(
    generated_report: str,
) -> None:
    texts = {"REPORT.md": generated_report}
    texts["findings.jsonl"] = (LANE / "findings.jsonl").read_text()
    hits = []
    for name, text in texts.items():
        for line in text.splitlines():
            for sentence in re.split(r"(?<=[.;])\s+", line):
                if EXTRAPOLATION.search(sentence) and not re.search(
                    r"\b(not|never|no)\b[^.]*extrapolat", sentence, re.IGNORECASE
                ):
                    hits.append((name, sentence.strip()[:200]))
    assert hits == [], hits


def test_d1c_docs_do_not_say_cg_jobs_unfetched_while_table_committed(
    generated_report: str,
) -> None:
    table = sorted(EVIDENCE.glob("executions-Cursor-Governance.*.jsonl"))
    stale = [
        ("REPORT.md", line.strip()[:160])
        for line in generated_report.splitlines()
        if re.search(r"Cursor-Governance (jobs|minutes)\b.*not fetched", line)
    ]
    # Either the table is committed and no sentence says the jobs were unfetched,
    # or no table is committed (then the sentence is accurate).
    assert not (table and stale), stale


def _ledger() -> list[dict]:
    return [json.loads(x) for x in (LANE / "findings.jsonl").read_text().splitlines() if x.strip()]


@pytest.mark.parametrize(
    "repo",
    ["l9-constellation-topology", "l9-deploy", "l9-meta-injector", "l9-repo-template", "l9-state"],
)
def test_itr_repo_minutes_round_once_from_unrounded_seconds(repo: str) -> None:
    # CU-R7: totals sum unrounded seconds and round once.
    rows = [r for r in _rows(repo) if r.get("itr") and not r["org_ci"]]
    expected = round(sum(r["job_s"] for r in rows) / 60, 1)
    row = next(r for r in _ledger() if r["id"] == f"L2-W-ITR-{repo}")
    got = float(re.search(r"Avoidable: ([0-9.]+)", row["metric"]["basis"]).group(1))
    assert abs(got - expected) < 0.05, (repo, got, expected)
