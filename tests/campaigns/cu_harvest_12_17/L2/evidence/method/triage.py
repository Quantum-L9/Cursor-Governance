#!/usr/bin/env python3
"""Classify every failed org-ci job with the shipped ci_triage.classify_run (l9.ci-triage/v1
verdicts).

Usage: triage.py <waste.json> <out.json>
REST GET only (`gh api --method GET`). Uses ops/autonomy/ci_triage.py from Cursor-Governance main.
"""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, "/home/user/Cursor-Governance/ops/autonomy")
sys.path.insert(0, "/home/user/Cursor-Governance/ops/scripts")
import ci_triage  # noqa: E402


def fetch(path: str):
    # Lane-local fetch adapter: gh 2.106 refuses log text with escape sequences unless allowed.
    argv = ["gh", "api", "--method", "GET", path]
    if path.endswith("/logs"):
        argv.insert(2, "--allow-escape-sequences")
    proc = subprocess.run(argv, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or "gh non-zero").strip().splitlines()[-1][:200])
    return proc.stdout if path.endswith("/logs") else json.loads(proc.stdout)


def one(repo: str, job: dict) -> dict:
    full = f"Quantum-L9/{repo}"
    try:
        cr = fetch(f"repos/{full}/check-runs/{job['job_id']}")
    except RuntimeError as exc:
        return {
            **job,
            "repo": repo,
            "verdict": "unknown",
            "evidence": f"check run unreadable: {exc}",
        }
    res = ci_triage.classify_run(full, cr, fetch)
    return {
        **job,
        "repo": repo,
        "check_name": cr.get("name"),
        **res,
        "core_owned": ci_triage.core_owned(res),
    }


waste = json.loads(Path(sys.argv[1]).read_text())
todo = [(repo, j) for repo, rw in waste["repos"].items() for j in rw["org_ci_failed_jobs"]["jobs"]]
with ThreadPoolExecutor(6) as ex:
    rows = list(ex.map(lambda t: one(*t), todo))
Path(sys.argv[2]).write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n")
from collections import Counter  # noqa: E402

print(len(rows), Counter(r["verdict"] for r in rows), sum(r.get("core_owned", False) for r in rows))
