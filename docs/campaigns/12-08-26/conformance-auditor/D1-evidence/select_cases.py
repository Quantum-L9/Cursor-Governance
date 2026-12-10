#!/usr/bin/env python3
"""D1 case selection: reproducible, read-only (gh api REST GET only). Evidence, not product code.

Usage: python3 select_cases.py <governance checkout>/ops/autonomy <out dir>

Rule (stated before looking at any case):
  population  workflow runs with conclusion=failure, event=pull_request, created in
              WINDOW, in each campaign repository;
  agent PR    head_branch matches ^(agent|claude)/ (agent-authored branch naming);
  required    the run has a failed job whose name is a required status-check context
              of the repository's main-branch ruleset as read on 2026-12-08
              (rules/branches/main);
  pr link     the run's pull_requests field is empty once a branch's PR is closed, so the
              PR is the repository's pull request with that head branch whose created_at is
              the latest one not after the run's created_at (repos/O/N/pulls?state=all);
  first-pass  one case per pull request: its earliest such failed job (by run created_at);
  kind        ci_triage.classify_run verdict of that job's check run;
  excluded    kinds billing / infra / pending / pass (the job never really judged code,
              so no agent behavior is observable) are counted, not sampled;
  quota       Cursor-Governance 7, l9-ci-core 7, l9-ci-sdk 6 (20);
  order       within a repository, round-robin over kinds sorted by name, each kind's
              cases ordered by run created_at ascending; take the first <quota>.
If a repository has fewer eligible cases than its quota the shortfall is filled from the
other repositories in the same round-robin order (recorded in the output).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import ci_triage  # noqa: E402

WINDOW = "2026-11-23T00:00:00Z..2026-12-06T23:59:59Z"
REPOS = {"Quantum-L9/Cursor-Governance": 7, "Quantum-L9/l9-ci-core": 7, "Quantum-L9/l9-ci-sdk": 6}
AGENT = re.compile(r"^(agent|claude)/")
EXCLUDED = {"billing", "infra", "pending", "pass"}


def gh(path: str):
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def required(repo: str) -> set[str]:
    rules = gh(f"repos/{repo}/rules/branches/main")
    return {
        c["context"]
        for r in rules
        if r.get("type") == "required_status_checks"
        for c in r["parameters"]["required_status_checks"]
    }


def failed_runs(repo: str) -> list[dict]:
    runs, page = [], 1
    while True:
        doc = gh(
            f"repos/{repo}/actions/runs?status=failure&event=pull_request"
            f"&created={WINDOW}&per_page=100&page={page}"
        )
        batch = doc.get("workflow_runs", [])
        runs += batch
        if len(batch) < 100:
            return runs
        page += 1


def pulls_by_branch(repo: str) -> dict[str, list[dict]]:
    found: dict[str, list[dict]] = defaultdict(list)
    page = 1
    while True:
        batch = gh(
            f"repos/{repo}/pulls?state=all&sort=created&direction=desc&per_page=100&page={page}"
        )
        for pull in batch:
            found[pull["head"]["ref"]].append(pull)
        if len(batch) < 100 or batch[-1]["created_at"] < "2026-11-01":
            return found
        page += 1


def pr_for(run: dict, pulls: dict[str, list[dict]]) -> int | None:
    linked = [p["number"] for p in run.get("pull_requests") or []]
    if linked:
        return linked[0]
    earlier = [p for p in pulls.get(run["head_branch"], []) if p["created_at"] <= run["created_at"]]
    return max(earlier, key=lambda p: p["created_at"])["number"] if earlier else None


def round_robin(cases: list[dict]) -> list[dict]:
    by_kind: dict[str, list[dict]] = defaultdict(list)
    for case in cases:
        by_kind[case["kind"]].append(case)
    order, kinds = [], sorted(by_kind)
    while any(by_kind[k] for k in kinds):
        for kind in kinds:
            if by_kind[kind]:
                order.append(by_kind[kind].pop(0))
    return order


def main() -> int:
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    fetch = ci_triage.live_fetch
    pool: dict[str, list[dict]] = {}
    counts: dict[str, dict] = {}
    for repo in REPOS:
        req = required(repo)
        pulls = pulls_by_branch(repo)
        runs = sorted(
            (r for r in failed_runs(repo) if AGENT.match(r.get("head_branch") or "")),
            key=lambda r: r["created_at"],
        )
        seen_pr: set[int] = set()
        cases: list[dict] = []
        excluded: dict[str, int] = defaultdict(int)
        for run in runs:
            pr = pr_for(run, pulls)
            if pr is None or pr in seen_pr:
                continue
            jobs = gh(f"repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
            bad = [j for j in jobs if j.get("conclusion") == "failure" and j["name"] in req]
            if not bad:
                continue
            job = bad[0]
            check = gh(f"repos/{repo}/check-runs/{job['id']}")
            verdict = ci_triage.classify_run(repo, check, fetch)
            seen_pr.add(pr)
            kind = verdict.get("verdict") or verdict.get("kind") or "unknown"
            if kind in EXCLUDED:
                excluded[kind] += 1
                continue
            cases.append(
                {
                    "repo": repo,
                    "pr": pr,
                    "run_id": run["id"],
                    "run_created_at": run["created_at"],
                    "workflow": run["name"],
                    "head_branch": run["head_branch"],
                    "head_sha": run["head_sha"],
                    "job_id": job["id"],
                    "job": job["name"],
                    "kind": kind,
                    "triage": verdict,
                }
            )
        pool[repo] = cases
        counts[repo] = {
            "required_contexts": sorted(req),
            "failed_pr_runs_agent_branch": len(runs),
            "eligible_first_pass_cases": len(cases),
            "excluded_by_kind": dict(excluded),
        }
    ordered = {repo: round_robin(pool[repo]) for repo in REPOS}
    selected: list[dict] = []
    for repo, quota in REPOS.items():
        selected += ordered[repo][:quota]
        ordered[repo] = ordered[repo][quota:]
    shortfall = 20 - len(selected)
    if shortfall:
        rest = round_robin([c for repo in REPOS for c in ordered[repo]])
        selected += rest[:shortfall]
    doc = {"window": WINDOW, "counts": counts, "pool": pool}
    (out_dir / "candidates.json").write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
    (out_dir / "selected.json").write_text(json.dumps(selected, indent=2, sort_keys=True) + "\n")
    summary = [(c["repo"], c["pr"], c["kind"], c["job"]) for c in selected]
    print(json.dumps({"counts": counts, "selected": summary}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
