"""Read-only O10/X25 baseline capture for Meta and TOP (REST GET only)."""

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime

PINS = {
    "Quantum-L9/l9-meta-injector": "540e13f7d80969551b76a0e9120658d9cd09864e",
    "Quantum-L9/l9-constellation-topology": "1adca2d47572b4876c02a0d1c4efe5c7fce7848c",
}


def gh(path):
    p = subprocess.run(["gh", "api", "-X", "GET", path], capture_output=True, text=True)
    if p.returncode != 0:
        return {"_error": (p.stdout + p.stderr).strip()[:300], "_exit": p.returncode}
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"_raw": p.stdout[:300]}


def blob_sha256(repo, path, ref):
    d = gh(f"repos/{repo}/contents/{path}?ref={ref}")
    if not isinstance(d, dict) or "content" not in d:
        return {
            "path": path,
            "status": "ABSENT_OR_UNREADABLE",
            "detail": d if isinstance(d, dict) else str(d)[:200],
        }
    import base64

    raw = base64.b64decode(d["content"])
    return {
        "path": path,
        "git_blob_sha": d["sha"],
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
    }


out = {
    "schema": "l9.campaign.o10-baseline/v1",
    "captured_at": datetime.now(UTC).isoformat(),
    "method": "gh api GET (REST)",
    "repos": {},
}
for repo, sha in PINS.items():
    r = {"pinned_main": sha}
    rs = gh(f"repos/{repo}/rulesets")
    r["repo_visible_rulesets"] = (
        rs
        if isinstance(rs, dict)
        else [
            {k: x.get(k) for k in ("id", "name", "enforcement", "source_type", "source", "target")}
            for x in rs
        ]
    )
    details = []
    if isinstance(rs, list):
        for x in rs:
            d = gh(f"repos/{repo}/rulesets/{x['id']}")
            if isinstance(d, dict) and "rules" in d:
                details.append(
                    {
                        "id": x["id"],
                        "rules": d["rules"],
                        "bypass_actors": d.get("bypass_actors"),
                        "conditions": d.get("conditions"),
                    }
                )
            else:
                details.append({"id": x["id"], "detail": d})
    r["ruleset_details"] = details
    bp = gh(f"repos/{repo}/branches/main/protection")
    r["classic_branch_protection"] = (
        bp.get("_error", "PRESENT") if isinstance(bp, dict) else "UNKNOWN"
    )
    tree = gh(f"repos/{repo}/git/trees/{sha}?recursive=1")
    wf = []
    if isinstance(tree, dict) and "tree" in tree:
        for e in tree["tree"]:
            if e["path"].startswith(".github/workflows/") and e["type"] == "blob":
                wf.append({"path": e["path"], "git_blob_sha": e["sha"]})
    r["workflow_files"] = wf
    r["l9_files"] = [
        blob_sha256(repo, p, sha)
        for p in (".l9/ci.json", ".l9/release.json", ".l9/repo-workflow.json")
    ]
    vars_ = gh(f"repos/{repo}/actions/variables")
    r["actions_variables"] = (
        vars_
        if isinstance(vars_, dict) and "_error" in vars_
        else {"names": [v["name"] for v in vars_.get("variables", [])]}
    )
    secrets = gh(f"repos/{repo}/actions/secrets")
    r["actions_secret_names"] = (
        secrets
        if isinstance(secrets, dict) and "_error" in secrets
        else {"names": [v["name"] for v in secrets.get("secrets", [])]}
    )
    out["repos"][repo] = r
json.dump(out, open(sys.argv[1], "w"), indent=2, sort_keys=True)
print("ok")
