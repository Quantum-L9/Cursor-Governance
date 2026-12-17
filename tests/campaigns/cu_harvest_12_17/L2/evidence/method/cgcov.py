#!/usr/bin/env python3
"""Write cg-coverage.json: what the capped Cursor-Governance fetch covered."""

import json
import sys
from collections import Counter
from pathlib import Path

raw, out = Path(sys.argv[1]), Path(sys.argv[2])
runs = json.loads((raw / "runs.json").read_text())
jobs = json.loads((raw / "jobs.json").read_text())
trees = json.loads((raw / "trees.json").read_text())
got = [r for r in runs if isinstance(jobs.get(str(r["id"])), list)]
org_all = [r for r in runs if r["name"] == "Organization CI (Core)"]
doc = {
    "schema": "l9.cu-harvest.l2.cg-coverage/v1",
    "cap_rule": "Organization CI (Core) runs, then pull_request runs, newest first",
    "runs_listed": len(runs),
    "runs_with_jobs": len(got),
    "org_ci_runs_listed": len(org_all),
    "org_ci_runs_with_jobs": sum(1 for r in got if r["name"] == "Organization CI (Core)"),
    "pull_request_non_org_ci_runs_with_jobs": sum(
        1 for r in got if r["name"] != "Organization CI (Core)"
    ),
    "covered_created_from": min(r["created_at"] for r in got),
    "covered_created_to": max(r["created_at"] for r in got),
    "events_covered": dict(Counter(r["event"] for r in got)),
    "trees_resolved": sum(1 for r in got if trees.get(r["head_sha"])),
    "trees_source": "local git clone of Cursor-Governance (no REST call)",
    "calls_total": 1200,
    "calls_note": "1200 counted by the capped collector (446 + 754); about 150 earlier jobs calls "
    "(02:04-02:07Z, before the counter existed) were spent and their results lost",
    "rate_limited": False,
}
out.write_text(json.dumps(doc, indent=2) + "\n")
print(json.dumps(doc, indent=1))
