"""Lane L2 regressions for CU-HARVEST-12-17 (CTO remediate CU-R7).

Each test pins one defect found in the L2 method at PR #2183@82272e28:

1. superseded seconds must use the same eligible-job predicate as runner seconds
   (a job that started no step held no runner), so 0 <= sup_s <= job_s;
2. an identical-tree repeat needs a different run's completed, conclusive first
   attempt on the same workflow and tree; an execution never qualifies against itself;
3. the Cursor-Governance coverage sentence states what was measured and does not
   extrapolate the unmeasured runs;
4. the Cursor-Governance execution table is committed, so the baseline replays.
"""

from __future__ import annotations

import importlib.util
import json
from collections import defaultdict
from pathlib import Path

import pytest

LANE = Path(__file__).resolve().parent
EVIDENCE = LANE / "evidence"
METHOD = EVIDENCE / "method"
CONCLUSIVE = {"success", "failure"}


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"l2_{name}", METHOD / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _tables() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for path in sorted(EVIDENCE.glob("executions-*.jsonl")):
        repo = path.name.removeprefix("executions-").rsplit(".", 2)[0]
        out[repo] += [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    return dict(out)


def _waste() -> dict:
    return json.loads((EVIDENCE / "waste.json").read_text())


def _manifest() -> dict:
    return json.loads((EVIDENCE / "raw-manifest.json").read_text())


# ---- defect 1: superseded seconds use the runner-seconds job predicate


def _job(start: str, end: str, steps: bool, conclusion: str = "success") -> dict:
    return {
        "id": 1,
        "name": "j",
        "c": conclusion,
        "a": start,
        "b": end,
        "ran": steps,
        "s": 0.0,
    }


def test_superseded_seconds_skip_a_stepless_job() -> None:
    analyze = _load("analyze")
    moved = analyze.ts("2026-12-10T00:00:10Z")
    eligible = _job("2026-12-10T00:00:00Z", "2026-12-10T00:00:20Z", steps=True)
    stepless = _job("2026-12-10T00:00:00Z", "2026-12-10T00:05:00Z", steps=False)
    # negative control: the stepless job's 290 s after the move must not count
    after, cancelled = analyze.superseded_seconds([eligible, stepless], moved, "cancelled")
    assert after == pytest.approx(10.0)
    assert cancelled == pytest.approx(10.0)
    assert analyze.superseded_seconds([stepless], moved, "cancelled") == (0.0, 0.0)


@pytest.mark.parametrize("repo", sorted(_tables()))
def test_superseded_never_exceeds_runner_seconds(repo: str) -> None:
    over = [
        (r["run_id"], r["attempt"], r["sup_s"], r["job_s"])
        for r in _tables()[repo]
        if not (0 <= r["sup_s"] <= r["job_s"] + 0.1)
    ]
    assert over == [], f"{repo}: sup_s outside [0, job_s] for {over[:10]}"


# ---- defect 2: an identical-tree repeat needs a distinct prior run


def test_zero_duration_execution_does_not_qualify_against_itself() -> None:
    analyze = _load("analyze")
    alone = {"run_id": 1, "start": 100.0, "end": 100.0, "conclusion": "success"}
    assert analyze.identical_tree_flags([alone]) == []
    later = {"run_id": 2, "start": 100.0, "end": 160.0, "conclusion": "success"}
    assert analyze.identical_tree_flags([alone, later]) == [later]
    pending = {"run_id": 3, "start": 0.0, "end": None, "conclusion": "other"}
    assert analyze.identical_tree_flags([pending, alone]) == []


@pytest.mark.parametrize("repo", sorted(_tables()))
def test_every_identical_tree_flag_has_a_distinct_conclusive_prior_run(repo: str) -> None:
    rows = [r for r in _tables()[repo] if r["attempt"] == 1 and r["tree"]]
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        groups[(r["workflow_id"], r["tree"])].append(r)
    orphans = []
    for r in rows:
        if not r["itr"]:
            continue
        prior = [
            o
            for o in groups[(r["workflow_id"], r["tree"])]
            if o["run_id"] != r["run_id"]
            and o["conclusion"] in CONCLUSIVE
            and o["end"] is not None
            and r["start"] is not None
            and o["end"] <= r["start"]
        ]
        if not prior:
            orphans.append(r["run_id"])
    assert orphans == [], f"{repo}: {len(orphans)} repeat flags without a distinct prior run"


# ---- defect 3: the coverage sentence does not extrapolate


def test_coverage_sentence_states_measured_coverage_without_extrapolation() -> None:
    build = _load("build")
    cov = _manifest()["coverage"]["Cursor-Governance"]
    text = build.coverage_sentence(cov, 1.0, "wall-clock min")
    assert f"{cov['trees_resolved']} of {cov['runs_with_jobs']}" in text
    assert f"{cov['org_ci_runs_with_jobs']} of {cov['org_ci_runs_listed']}" in text
    assert "UNKNOWN" in text and "could be zero" in text
    assert "higher" not in text and "every tree" not in text


# ---- defect 4: the Cursor-Governance execution table is committed and replays


def test_cursor_governance_execution_table_is_committed_and_replays() -> None:
    tables = _tables()
    assert "Cursor-Governance" in tables, "executions-Cursor-Governance.*.jsonl not committed"
    rows = tables["Cursor-Governance"]
    cov = _manifest()["coverage"]["Cursor-Governance"]
    assert len({r["run_id"] for r in rows}) == cov["runs_with_jobs"]
    waste = _waste()["repos"]["Cursor-Governance"]["identical_tree_repeat"]
    replay = sum(r["job_s"] for r in rows if r["itr"] and r["org_ci"]) / 60
    assert round(replay, 1) == waste["org_ci_min"]


def test_baseline_replays_from_committed_tables() -> None:
    total = sum(r["job_s"] for rows in _tables().values() for r in rows if r["itr"] and r["org_ci"])
    assert round(total / 60, 1) == _waste()["totals"]["identical_tree_repeat_org_ci_min"]
