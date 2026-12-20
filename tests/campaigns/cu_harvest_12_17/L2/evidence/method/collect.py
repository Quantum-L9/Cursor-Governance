#!/usr/bin/env python3
"""CU-HARVEST-12-17 L2 collector: Actions runs, jobs (all attempts), head trees, phase artifacts.

REST GET only through `gh api --method GET`. Pages with per_page=100&page=N (no --paginate).
Usage: collect.py <out_dir> <T0 iso> <repo> [<repo> ...]
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

OWNER = "Quantum-L9"
WINDOW_START = datetime(2026, 12, 3, tzinfo=UTC)


_LAST_CALL = [0.0]
RATE_LIMITED = [False]
# CTO answer CU-A4: a total REST-call budget (L2_CALL_BUDGET); 0 means unlimited.
BUDGET = [int(os.environ.get("L2_CALL_BUDGET", "0"))]
CALLS = [0]


def budget_left() -> bool:
    return BUDGET[0] == 0 or CALLS[0] < BUDGET[0]


def gh(path: str, retries: int = 1) -> object:
    """One REST GET, at most one call per second (CTO directive CU-D4). No retry loop.

    On a rate-limit refusal, every later call returns an error without touching GitHub.
    """
    if RATE_LIMITED[0]:
        return {"__error__": "rate-limited (stopped)"}
    if not budget_left():
        return {"__error__": "call budget exhausted (CU-A4)"}
    CALLS[0] += 1
    wait = 1.0 - (time.monotonic() - _LAST_CALL[0])
    if wait > 0:
        time.sleep(wait)
    _LAST_CALL[0] = time.monotonic()
    proc = subprocess.run(
        ["gh", "api", "--method", "GET", path], capture_output=True, text=True, timeout=120
    )
    if proc.returncode == 0:
        return json.loads(proc.stdout or "null")
    last = (proc.stderr or proc.stdout)[-400:]
    if "rate limit" in last.lower():
        RATE_LIMITED[0] = True
        return {"__error__": "rate-limited", "detail": last}
    if "404" in last or "Not Found" in last:
        return {"__error__": "404", "detail": last}
    return {"__error__": "failed", "detail": last}


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def list_runs(repo: str, t0: datetime) -> list[dict]:
    runs: dict[int, dict] = {}

    def chunk(a: datetime, b: datetime) -> None:
        q = f"{iso(a)}..{iso(b)}"
        first = gh(f"repos/{OWNER}/{repo}/actions/runs?created={q}&per_page=100&page=1")
        total = first.get("total_count", 0) if isinstance(first, dict) else 0
        if total > 1000 and (b - a) > timedelta(minutes=30):
            mid = a + (b - a) / 2
            chunk(a, mid)
            chunk(mid + timedelta(seconds=1), b)
            return
        page, data = 1, first
        while True:
            items = data.get("workflow_runs", []) if isinstance(data, dict) else []
            for r in items:
                runs[r["id"]] = r
            if len(items) < 100:
                break
            page += 1
            data = gh(f"repos/{OWNER}/{repo}/actions/runs?created={q}&per_page=100&page={page}")

    day = WINDOW_START
    while day < t0:
        end = min(day + timedelta(days=1) - timedelta(seconds=1), t0)
        chunk(day, end)
        day += timedelta(days=1)
    keep = (
        "id",
        "name",
        "path",
        "workflow_id",
        "event",
        "status",
        "conclusion",
        "head_sha",
        "head_branch",
        "run_attempt",
        "run_number",
        "created_at",
        "run_started_at",
        "updated_at",
    )
    out = []
    for r in runs.values():
        row = {k: r.get(k) for k in keep}
        row["pull_requests"] = [p.get("number") for p in (r.get("pull_requests") or [])]
        row["head_repo"] = (r.get("head_repository") or {}).get("full_name")
        row["actor"] = (r.get("triggering_actor") or {}).get("type")
        out.append(row)
    return sorted(out, key=lambda r: r["created_at"])


def run_jobs(repo: str, run_id: int) -> list[dict] | dict:
    jobs: list[dict] = []
    page = 1
    while True:
        data = gh(
            f"repos/{OWNER}/{repo}/actions/runs/{run_id}/jobs?filter=all&per_page=100&page={page}"
        )
        if not isinstance(data, dict) or "__error__" in data:
            return {"__error__": data}
        items = data.get("jobs", [])
        for j in items:
            jobs.append(
                {
                    "id": j["id"],
                    "run_id": j["run_id"],
                    "run_attempt": j.get("run_attempt"),
                    "name": j.get("name"),
                    "status": j.get("status"),
                    "conclusion": j.get("conclusion"),
                    "started_at": j.get("started_at"),
                    "completed_at": j.get("completed_at"),
                    "runner_group": j.get("runner_group_name"),
                    "labels": j.get("labels"),
                    "steps": [
                        {
                            "name": s.get("name"),
                            "conclusion": s.get("conclusion"),
                            "started_at": s.get("started_at"),
                            "completed_at": s.get("completed_at"),
                        }
                        for s in (j.get("steps") or [])
                    ],
                }
            )
        if len(items) < 100:
            break
        page += 1
    return jobs


def tree_of(repo: str, sha: str) -> str | None:
    local = os.environ.get("L2_LOCAL_CLONE")
    if local:
        proc = subprocess.run(
            ["git", "-C", local, "rev-parse", "--verify", "--quiet", f"{sha}^{{tree}}"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    data = gh(f"repos/{OWNER}/{repo}/git/commits/{sha}")
    if isinstance(data, dict) and "tree" in data:
        return data["tree"]["sha"]
    return None


def phase_artifacts(repo: str) -> list[dict]:
    out, page = [], 1
    while True:
        data = gh(f"repos/{OWNER}/{repo}/actions/artifacts?per_page=100&page={page}")
        items = data.get("artifacts", []) if isinstance(data, dict) else []
        stop = False
        for a in items:
            if a.get("created_at", "") < iso(WINDOW_START):
                stop = True
                continue
            if str(a.get("name", "")).startswith("l9-core-phase-durations-"):
                out.append(
                    {
                        "id": a["id"],
                        "name": a["name"],
                        "size": a.get("size_in_bytes"),
                        "expired": a.get("expired"),
                        "created_at": a.get("created_at"),
                        "run_id": (a.get("workflow_run") or {}).get("id"),
                    }
                )
        if len(items) < 100 or stop or page > 50:
            break
        page += 1
    return out


def main() -> int:
    out_dir = Path(sys.argv[1])
    t0 = datetime.fromisoformat(sys.argv[2].replace("Z", "+00:00"))
    for spec in sys.argv[3:]:
        repo, _, cap = spec.partition(":")
        d = out_dir / repo
        d.mkdir(parents=True, exist_ok=True)
        runs_path = d / "runs.json"
        if runs_path.exists():
            runs = json.loads(runs_path.read_text())
        else:
            runs = list_runs(repo, t0)
            runs_path.write_text(json.dumps(runs))
        print(repo, "runs", len(runs), flush=True)
        jobs_path = d / "jobs.json"
        jobs: dict[str, object] = json.loads(jobs_path.read_text()) if jobs_path.exists() else {}
        # CU-A4 cap: "<repo>:capped" fetches jobs only for Organization CI (Core) runs, then
        # pull_request runs, each newest first, until the call budget less the tree reserve.
        if cap == "capped":
            org = [r for r in runs if r["name"] == "Organization CI (Core)"]
            prs = [r for r in runs if r["event"] == "pull_request" and r not in org]
            scope = sorted(org, key=lambda r: r["created_at"], reverse=True) + sorted(
                prs, key=lambda r: r["created_at"], reverse=True
            )
        else:
            scope = runs
        reserve = int(os.environ.get("L2_TREE_RESERVE", "0"))
        todo = [
            r["id"]
            for r in scope
            if str(r["id"]) not in jobs or isinstance(jobs[str(r["id"])], dict)
        ]
        fetched = 0
        for rid in todo:
            if BUDGET[0] and CALLS[0] >= BUDGET[0] - reserve:
                break
            res = run_jobs(repo, rid)
            if isinstance(res, dict):
                print(repo, "stopped at run", rid, str(res)[:300], flush=True)
                break
            jobs[str(rid)] = res
            fetched += 1
            if fetched % 50 == 0:
                jobs_path.write_text(json.dumps(jobs))
                print(repo, "jobs checkpoint", fetched, "calls", CALLS[0], flush=True)
        jobs_path.write_text(json.dumps(jobs))
        print(repo, "jobs fetched", fetched, "calls", CALLS[0], flush=True)
        scope = [r for r in scope if isinstance(jobs.get(str(r["id"])), list)]
        (d / "coverage.json").write_text(
            json.dumps(
                {
                    "cap": cap or "none",
                    "runs_listed": len(runs),
                    "runs_with_jobs": len(scope),
                    "calls_this_process": CALLS[0],
                    "budget": BUDGET[0],
                    "rate_limited": RATE_LIMITED[0],
                },
                indent=1,
            )
        )
        trees_path = d / "trees.json"
        trees: dict[str, str | None] = (
            json.loads(trees_path.read_text()) if trees_path.exists() else {}
        )
        shas = sorted({r["head_sha"] for r in scope} - {k for k, v in trees.items() if v})
        with ThreadPoolExecutor(1) as ex:
            for sha, tr in zip(shas, ex.map(lambda s: tree_of(repo, s), shas)):
                trees[sha] = tr
        trees_path.write_text(json.dumps(trees))
        print(repo, "trees", len(trees), flush=True)
        art_path = d / "phase_artifacts.json"
        if cap == "capped":
            # CU-A4 budget: phase-duration artifacts not listed (recorded UNKNOWN in the ledger).
            art_path.write_text("[]")
        elif not art_path.exists():
            art_path.write_text(json.dumps(phase_artifacts(repo)))
        print(repo, "done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
