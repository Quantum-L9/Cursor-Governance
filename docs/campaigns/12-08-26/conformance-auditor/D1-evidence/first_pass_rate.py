#!/usr/bin/env python3
"""D1 §8 metric 1 baseline: first-pass CI success rate of agent-authored PRs. Evidence only.

Usage: python3 first_pass_rate.py <out dir>

Population: pull requests whose head branch matches ^(agent|claude)/ and that were created in
WINDOW, per campaign repository (repos/O/N/pulls?state=all). For each, the first CI'd head is
the head_sha of the earliest pull_request workflow run on that branch created at or after the
PR (repos/O/N/actions/runs?branch=<ref>&event=pull_request). Its required contexts (main-branch
ruleset, read on 2026-12-08) are looked up in repos/O/N/commits/<sha>/check-runs:
  pass     every required context present concluded success / skipped / neutral
  fail     any required context present concluded failure / timed_out / cancelled
  unknown  no required context present, or still in progress
Read-only gh api REST GET.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import quote

WINDOW = ("2026-11-23T00:00:00Z", "2026-12-06T23:59:59Z")
REPOS = ("Quantum-L9/Cursor-Governance", "Quantum-L9/l9-ci-core", "Quantum-L9/l9-ci-sdk")
AGENT = re.compile(r"^(agent|claude)/")
OK = {"success", "skipped", "neutral"}


def gh(path: str):
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def required(repo: str) -> set[str]:
    return {
        c["context"]
        for r in gh(f"repos/{repo}/rules/branches/main")
        if r.get("type") == "required_status_checks"
        for c in r["parameters"]["required_status_checks"]
    }


def pulls(repo: str) -> list[dict]:
    found, page = [], 1
    while True:
        batch = gh(
            f"repos/{repo}/pulls?state=all&sort=created&direction=desc&per_page=100&page={page}"
        )
        found += [
            p
            for p in batch
            if WINDOW[0] <= p["created_at"] <= WINDOW[1] and AGENT.match(p["head"]["ref"])
        ]
        if len(batch) < 100 or batch[-1]["created_at"] < WINDOW[0]:
            return found
        page += 1


def first_sha(repo: str, pull: dict) -> str | None:
    ref = quote(pull["head"]["ref"], safe="")
    path = f"repos/{repo}/actions/runs?branch={ref}&event=pull_request&per_page=100"
    runs = gh(path)["workflow_runs"]
    runs = [r for r in runs if r["created_at"] >= pull["created_at"][:19]]
    if not runs:
        return None
    return min(runs, key=lambda r: r["created_at"])["head_sha"]


def verdict(repo: str, sha: str, req: set[str]) -> str:
    checks = gh(f"repos/{repo}/commits/{sha}/check-runs?per_page=100")["check_runs"]
    seen = [c for c in checks if c["name"] in req]
    if not seen or any(c["status"] != "completed" for c in seen):
        return "unknown"
    return "pass" if all((c["conclusion"] or "") in OK for c in seen) else "fail"


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    rows, summary = [], {}
    for repo in REPOS:
        req = required(repo)
        tally: Counter[str] = Counter()
        for pull in pulls(repo):
            sha = first_sha(repo, pull)
            result = verdict(repo, sha, req) if sha else "unknown"
            tally[result] += 1
            rows.append({"repo": repo, "pr": pull["number"], "first_sha": sha, "result": result})
        decided = tally["pass"] + tally["fail"]
        summary[repo] = {
            **tally,
            "first_pass_rate": round(tally["pass"] / decided, 3) if decided else None,
        }
    doc = {"window": WINDOW, "summary": summary, "rows": rows}
    (out / "first_pass_rate.json").write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
