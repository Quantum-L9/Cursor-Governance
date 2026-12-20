#!/usr/bin/env python3
"""CU-HARVEST-12-17 L2 analyzer: wall-clock runner minutes and the six waste classes.

Inputs: <raw>/<repo>/{runs,jobs,trees,phase_artifacts}.json and <raw>/orgci_workflows.json.
Outputs (committed evidence): <out>/executions-<repo>.<shard>.jsonl, <out>/waste.json,
<out>/raw-manifest.json.

All minutes are WALL-CLOCK runner minutes: sum over jobs of (completed_at - started_at).
Billable minutes are unavailable (timing endpoint reports billable_ms=0); no money is computed.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ORG_CI_NAME = "Organization CI (Core)"
FAIL = {"failure", "timed_out", "startup_failure"}
PASSING = {"success", "skipped", "neutral"}
INSTALL_STEP = re.compile(
    r"(?i)(\bset ?up\b(?! job)|setup-|\binstall|uv sync|\bpip\b|npm (?:ci|install)|pnpm i|"
    r"restore cache|actions/cache|\bcache\b|dependenc|bootstrap toolchain|provision)"
)
RUNNER_SETUP_STEP = re.compile(r"(?i)^set up job$")


def ts(s: str | None) -> float | None:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def raw_job_seconds(j: dict) -> float:
    a, b = ts(j.get("started_at")), ts(j.get("completed_at"))
    return max(0.0, b - a) if a is not None and b is not None and b >= a else 0.0


def ran_steps(j: dict) -> bool:
    return any(s.get("started_at") for s in j.get("steps", []))


def job_seconds(j: dict) -> float:
    """Wall-clock seconds of a job that executed at least one step.

    A job with no started step never held a runner (an environment-approval or queue wait that
    was cancelled): its started_at..completed_at span is reported as stepless_wait, not runner time.
    """
    return raw_job_seconds(j) if ran_steps(j) else 0.0


# Events whose input is the repository tree. Other events (schedule, repository_dispatch,
# workflow_dispatch, workflow_run, issues, dependabot) carry inputs beyond the tree, so a repeat on
# an identical tree is not an identical input; they are reported, not counted as avoidable.
TREE_EVENTS = {"pull_request", "pull_request_target", "push", "merge_group"}
DYNAMIC_TREE_PREFIXES = ("dynamic/github-code-scanning/", "dynamic/github-code-quality/")
PR_EVENTS = {"pull_request", "pull_request_target"}


def tree_determined(e: dict) -> bool:
    return e["event"] in TREE_EVENTS or str(e["workflow"]).startswith(DYNAMIC_TREE_PREFIXES)


def superseded_seconds(jobs: list[dict], moved_at: float | None, conclusion: str) -> tuple:
    """(seconds after the head moved, cancelled seconds before it) over eligible jobs only.

    Eligible is the runner-seconds predicate: a job that started at least one step (``ran``).
    A stepless job held no runner, so it contributes to neither measure (CU-R7 item 1).
    """
    after = cancelled = 0.0
    for j in jobs:
        if not j.get("ran"):
            continue
        ja, jb = ts(j["a"]), ts(j["b"])
        if ja is None or jb is None or jb < ja:
            continue
        if moved_at is not None and jb > moved_at:
            after += jb - max(ja, moved_at)
        if conclusion == "cancelled":
            end = min(jb, moved_at) if moved_at is not None else jb
            cancelled += max(0.0, end - ja)
    return after, cancelled


def identical_tree_flags(group: list[dict]) -> list[dict]:
    """Executions in one (workflow, tree) group that repeat a different run's conclusive result.

    A repeat needs another run id whose completed, conclusive first attempt ended at or before
    the execution started; an execution never qualifies against itself (CU-R7 item 2). The
    caller passes first attempts only.
    """
    done = sorted(
        (e["end"], e["run_id"])
        for e in group
        if e["conclusion"] in ("success", "failure") and e["end"] is not None
    )
    flags = []
    for e in group:
        if e["start"] is None:
            continue
        if any(end <= e["start"] and rid != e["run_id"] for end, rid in done):
            flags.append(e)
    return flags


def step_seconds(s: dict) -> float:
    a, b = ts(s.get("started_at")), ts(s.get("completed_at"))
    return max(0.0, b - a) if a is not None and b is not None and b >= a else 0.0


def attempt_conclusion(jobs: list[dict]) -> str:
    cs = [j.get("conclusion") for j in jobs]
    if any(c in FAIL for c in cs):
        return "failure"
    if any(c == "cancelled" for c in cs):
        return "cancelled"
    if cs and all(c in PASSING for c in cs):
        return "success"
    return "other"


def main() -> int:
    raw, out = Path(sys.argv[1]), Path(sys.argv[2])
    # A repo given as "+name" is listed only: its raw files are hashed into the manifest, not
    # analysed.
    listed = [r[1:] for r in sys.argv[3:] if r.startswith("+")]
    repos = [r for r in sys.argv[3:] if not r.startswith("+")]
    out.mkdir(parents=True, exist_ok=True)
    orgci = json.loads((raw / "orgci_workflows.json").read_text())
    manifest: dict = {"files": {}, "repos": {}, "listed_only": listed}
    for repo in listed:
        for f in ("runs.json", "comments.json"):
            p = raw / repo / f
            if p.exists():
                manifest["files"][f"{repo}/{f}"] = {
                    "sha256": sha256(p),
                    "bytes": p.stat().st_size,
                    "rows": len(json.loads(p.read_text())),
                }
    waste: dict = {"repos": {}, "totals": {}}
    tot_s: dict[str, float] = defaultdict(float)
    all_exec: list[dict] = []
    for repo in repos:
        d = raw / repo
        runs = json.loads((d / "runs.json").read_text())
        jobs = json.loads((d / "jobs.json").read_text())
        trees = json.loads((d / "trees.json").read_text())
        arts = json.loads((d / "phase_artifacts.json").read_text())
        for f in ("runs.json", "jobs.json", "trees.json", "phase_artifacts.json", "comments.json"):
            if (d / f).exists():
                manifest["files"][f"{repo}/{f}"] = {
                    "sha256": sha256(d / f),
                    "bytes": (d / f).stat().st_size,
                }
        wf_org = {k for k, v in orgci.get(repo, {}).items() if v.get("org_ci")}
        job_errors = [rid for rid, v in jobs.items() if isinstance(v, dict)]
        execs: list[dict] = []
        for r in runs:
            js = jobs.get(str(r["id"]))
            if not isinstance(js, list):
                continue
            by_att: dict[int, list[dict]] = defaultdict(list)
            for j in js:
                by_att[int(j.get("run_attempt") or 1)].append(j)
            for att, jl in sorted(by_att.items()):
                # one job predicate for every measure: a job that started a step (CU-R7)
                elig = [j for j in jl if ran_steps(j)]
                starts = [ts(j["started_at"]) for j in elig if j.get("started_at")]
                ends = [ts(j["completed_at"]) for j in elig if j.get("completed_at")]
                inst = sum(
                    step_seconds(s)
                    for j in jl
                    for s in j.get("steps", [])
                    if INSTALL_STEP.search(s.get("name") or "")
                    and not RUNNER_SETUP_STEP.search(s.get("name") or "")
                )
                rsetup = sum(
                    step_seconds(s)
                    for j in jl
                    for s in j.get("steps", [])
                    if RUNNER_SETUP_STEP.search(s.get("name") or "")
                )
                execs.append(
                    {
                        "repo": repo,
                        "run_id": r["id"],
                        "attempt": att,
                        "workflow_id": r["workflow_id"],
                        "workflow": r["name"]
                        if not str(r["path"]).startswith("dynamic/")
                        else r["path"],
                        "event": r["event"],
                        "head_sha": r["head_sha"],
                        "head_branch": r["head_branch"],
                        "tree": trees.get(r["head_sha"]),
                        "org_ci": r["name"] == ORG_CI_NAME or str(r["workflow_id"]) in wf_org,
                        "created_at": r["created_at"],
                        "start": min(starts) if starts else None,
                        "end": max(ends) if ends else None,
                        "conclusion": attempt_conclusion(jl),
                        "job_s": round(sum(job_seconds(j) for j in jl), 1),
                        "install_s": round(inst, 1),
                        "runner_setup_s": round(rsetup, 1),
                        "n_jobs": len(jl),
                        "stepless_wait_s": round(
                            sum(raw_job_seconds(j) for j in jl if not ran_steps(j)), 1
                        ),
                        "jobs": [
                            {
                                "id": j["id"],
                                "name": j["name"],
                                "c": j.get("conclusion"),
                                "s": round(job_seconds(j), 1),
                                "a": j.get("started_at"),
                                "b": j.get("completed_at"),
                                "ran": ran_steps(j),
                            }
                            for j in jl
                        ],
                    }
                )
        # ---- per-repo classes
        rw: dict = {}
        total_s = sum(e["job_s"] for e in execs)
        rw["runs"] = len(runs)
        rw["executions"] = len(execs)
        rw["jobs_fetch_errors"] = len(job_errors)
        rw["total_wallclock_min"] = round(total_s / 60, 1)
        rw["stepless_wait_excluded_min"] = round(sum(e["stepless_wait_s"] for e in execs) / 60, 1)
        rw["stepless_wait_run_ids"] = sorted(
            {e["run_id"] for e in execs if e["stepless_wait_s"] > 0}
        )
        # identical_tree_repeat (attempt 1 only; reruns belong to rerun_attempts)
        groups: dict[tuple, list[dict]] = defaultdict(list)
        unknown_tree_s = 0.0
        non_tree: dict[tuple, list[dict]] = defaultdict(list)
        for e in execs:
            if e["attempt"] != 1:
                continue
            if not tree_determined(e):
                if e["tree"]:
                    non_tree[(e["workflow_id"], e["tree"])].append(e)
                continue
            if not e["tree"]:
                unknown_tree_s += e["job_s"]
                continue
            groups[(e["workflow_id"], e["tree"])].append(e)
        itr_s = itr_org_s = 0.0
        itr_ids: list[int] = []
        itr_org_ids: list[int] = []
        for _, g in groups.items():
            for e in identical_tree_flags(g):
                e["identical_tree_repeat"] = True
                itr_s += e["job_s"]
                itr_ids.append(e["run_id"])
                if e["org_ci"]:
                    itr_org_s += e["job_s"]
                    itr_org_ids.append(e["run_id"])
        nt_s = 0.0
        for g in non_tree.values():
            nt_s += sum(e["job_s"] for e in identical_tree_flags(g))
        rw["identical_tree_non_tree_event_min"] = round(nt_s / 60, 1)
        rw["identical_tree_repeat"] = {
            "min": round(itr_s / 60, 1),
            "runs": len(itr_ids),
            "run_ids": itr_ids,
            "org_ci_min": round(itr_org_s / 60, 1),
            "org_ci_runs": len(itr_org_ids),
            "org_ci_run_ids": itr_org_ids,
            "unknown_tree_min": round(unknown_tree_s / 60, 1),
        }
        # superseded (non-default branches): minutes after the head moved + cancelled minutes
        # before it
        first_seen: dict[tuple, float] = {}
        for r in runs:
            if not r["head_branch"] or r["head_branch"] in ("main", "master"):
                continue
            if r["event"] not in TREE_EVENTS and not str(r["path"]).startswith(
                DYNAMIC_TREE_PREFIXES
            ):
                continue
            k = (r["head_branch"], r["head_sha"])
            c = ts(r["created_at"])
            first_seen[k] = min(first_seen.get(k, c), c)
        by_branch: dict[str, list[tuple[float, str]]] = defaultdict(list)
        for (b, s), c in first_seen.items():
            by_branch[b].append((c, s))
        moved_at: dict[tuple, float] = {}
        for b, lst in by_branch.items():
            lst.sort()
            for i in range(len(lst) - 1):
                moved_at[(b, lst[i][1])] = lst[i + 1][0]
        after_s = cancel_s = 0.0
        sup_ids: set[int] = set()
        for e in execs:
            if not tree_determined(e) or e["head_branch"] in ("main", "master"):
                continue
            tm = moved_at.get((e["head_branch"], e["head_sha"]))
            a_s, c_s = superseded_seconds(e["jobs"], tm, e["conclusion"])
            if not 0 <= a_s + c_s <= sum(j["s"] for j in e["jobs"]) + 0.5:
                raise AssertionError(f"superseded seconds exceed runner seconds: run {e['run_id']}")
            if a_s or c_s:
                sup_ids.add(e["run_id"])
                e["superseded_s"] = round(a_s + c_s, 1)
            after_s += a_s
            cancel_s += c_s
        rw["superseded"] = {
            "min": round((after_s + cancel_s) / 60, 1),
            "after_head_move_min": round(after_s / 60, 1),
            "cancelled_before_move_min": round(cancel_s / 60, 1),
            "runs": len(sup_ids),
            "run_ids": sorted(sup_ids),
        }
        # rerun attempts
        prev: dict[int, str] = {}
        rr = defaultdict(float)
        rr_ids: set[int] = set()
        for e in sorted(execs, key=lambda x: (x["run_id"], x["attempt"])):
            if e["attempt"] > 1:
                rr[prev.get(e["run_id"], "unknown")] += e["job_s"]
                rr_ids.add(e["run_id"])
            prev[e["run_id"]] = e["conclusion"]
        rw["rerun_attempts"] = {
            "min": round(sum(rr.values()) / 60, 1),
            "by_prior_attempt_conclusion_min": {k: round(v / 60, 1) for k, v in rr.items()},
            "runs": len(rr_ids),
            "run_ids": sorted(rr_ids),
        }
        # central failure candidates (org-ci failed jobs; classified separately by ci_triage)
        cf_jobs = [
            (e["run_id"], j["id"], j["s"])
            for e in execs
            if e["org_ci"]
            for j in e["jobs"]
            if j["c"] in FAIL
        ]
        rw["org_ci_failed_jobs"] = {
            "n": len(cf_jobs),
            "min": round(sum(s for *_, s in cf_jobs) / 60, 1),
            "jobs": [{"run_id": a, "job_id": b, "s": s} for a, b, s in cf_jobs],
        }
        # dependency install
        inst_s = sum(e["install_s"] for e in execs)
        rs_s = sum(e["runner_setup_s"] for e in execs)
        rw["dependency_install"] = {
            "install_min": round(inst_s / 60, 1),
            "runner_setup_min": round(rs_s / 60, 1),
            "install_share": round(inst_s / total_s, 4) if total_s else None,
            "phase_duration_artifacts": len(arts),
            "phase_duration_artifacts_unexpired": sum(1 for a in arts if not a.get("expired")),
            # every run whose job steps were summed (complete set, CU-R3)
            "run_ids": sorted({e["run_id"] for e in execs}),
        }
        # low decision value: PR-event checks that never failed in the window
        chk: dict[tuple, list] = defaultdict(lambda: [0, 0, 0.0, set()])
        for e in execs:
            if e["event"] not in ("pull_request", "pull_request_target", "merge_group"):
                continue
            for j in e["jobs"]:
                if j["c"] == "skipped":
                    continue
                k = (e["workflow"], j["name"])
                chk[k][0] += 1
                chk[k][1] += 1 if j["c"] in FAIL else 0
                chk[k][2] += j["s"]
                chk[k][3].add(e["run_id"])
        low = [
            {
                "workflow": k[0],
                "job": k[1],
                "executions": v[0],
                "failures": 0,
                "min": round(v[2] / 60, 1),
                "run_ids": sorted(v[3]),
                "run_count": len(v[3]),
            }
            for k, v in chk.items()
            if v[1] == 0 and v[0] >= 20
        ]
        low.sort(key=lambda x: -x["min"])
        rw["low_decision_value_candidates"] = low
        # union of the candidates' run ids: the complete set the LDV row is computed from (CU-R3)
        rw["low_decision_value_run_ids"] = sorted({i for x in low for i in x["run_ids"]})
        rw["low_decision_value_min"] = round(sum(x["min"] for x in low), 1)
        waste["repos"][repo] = rw
        # Totals sum unrounded seconds across repos and round once (CU-R7: summing per-repo
        # rounded minutes drifted the baseline by 0.1).
        ldv_s = sum(v[2] for v in chk.values() if v[1] == 0 and v[0] >= 20)
        for key, secs in (
            ("total_wallclock_min", total_s),
            ("identical_tree_repeat_min", itr_s),
            ("identical_tree_repeat_org_ci_min", itr_org_s),
            ("superseded_min", after_s + cancel_s),
            ("rerun_attempts_min", sum(rr.values())),
            ("org_ci_failed_jobs_min", sum(s for *_, s in cf_jobs)),
            ("install_min", inst_s),
            ("low_decision_value_min", ldv_s),
            ("stepless_wait_excluded_min", sum(e["stepless_wait_s"] for e in execs)),
            ("identical_tree_non_tree_event_min", nt_s),
        ):
            tot_s[key] += secs
        # A capped fetch (raw/<repo>/coverage.json, CU-A4) records its coverage in the manifest;
        # its execution table is committed like every other repo's (CU-R7 item 4).
        cov_path = d / "coverage.json"
        if cov_path.exists():
            got = [r for r in runs if isinstance(jobs.get(str(r["id"])), list)]
            org_all = [r for r in runs if r["name"] == ORG_CI_NAME]
            manifest.setdefault("coverage", {})[repo] = {
                "cap_rule": "Organization CI (Core) runs, then pull_request runs, newest first",
                "runs_listed": len(runs),
                "runs_with_jobs": len(got),
                "org_ci_runs_listed": len(org_all),
                "org_ci_runs_with_jobs": sum(1 for r in got if r["name"] == ORG_CI_NAME),
                "covered_created_from": min(r["created_at"] for r in got),
                "covered_created_to": max(r["created_at"] for r in got),
                "trees_resolved": sum(1 for r in got if trees.get(r["head_sha"])),
                "trees_source": "local git clone (no REST call)",
                "calls_total": int(os.environ.get("L2_CALLS_TOTAL", "0")) or "UNKNOWN",
                "calls_note": os.environ.get("L2_CALLS_NOTE", ""),
                "execution_table": f"executions-{repo}.00.jsonl (committed, CU-R7 item 4)",
            }
        # compact evidence table (no per-job rows), sharded so each file stays under 1 MB
        shard_rows = 2500
        for old in out.glob(f"executions-{repo}.*.jsonl"):
            old.unlink()
        for i in range(0, max(len(execs), 1), shard_rows):
            with (out / f"executions-{repo}.{i // shard_rows:02d}.jsonl").open("w") as fh:
                for e in execs[i : i + shard_rows]:
                    row = {
                        "run_id": e["run_id"],
                        "attempt": e["attempt"],
                        "workflow_id": e["workflow_id"],
                        "event": e["event"],
                        "head_sha": e["head_sha"],
                        "head_branch": e["head_branch"],
                        "tree": e["tree"],
                        "org_ci": e["org_ci"],
                        "created_at": e["created_at"],
                        "start": int(e["start"]) if e["start"] else None,
                        "end": int(e["end"]) if e["end"] else None,
                        "conclusion": e["conclusion"],
                        "job_s": e["job_s"],
                        "install_s": e["install_s"],
                        "runner_setup_s": e["runner_setup_s"],
                        "itr": bool(e.get("identical_tree_repeat")),
                        "sup_s": e.get("superseded_s", 0),
                    }
                    fh.write(json.dumps(row, separators=(",", ":")) + "\n")
        manifest["repos"][repo] = {
            "workflows": {
                str(r["workflow_id"]): (
                    r["name"] if not str(r["path"]).startswith("dynamic/") else r["path"]
                )
                for r in runs
            }
        }
        all_exec.extend(execs)
    waste["totals"] = {k: round(v / 60, 1) for k, v in tot_s.items()}
    (out / "waste.json").write_text(json.dumps(waste, indent=1, sort_keys=True) + "\n")
    (out / "raw-manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    print(json.dumps(waste["totals"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
