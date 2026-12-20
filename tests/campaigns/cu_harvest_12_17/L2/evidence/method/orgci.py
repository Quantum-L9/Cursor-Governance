#!/usr/bin/env python3
"""Mark which workflows call Quantum-L9/l9-ci-core (the org-ci subset), from default-branch file
text."""

import base64
import json
import subprocess
import sys
from pathlib import Path


def gh(path: str) -> object:
    proc = subprocess.run(
        ["gh", "api", "--method", "GET", path], capture_output=True, text=True, timeout=120
    )
    return json.loads(proc.stdout) if proc.returncode == 0 else {"__error__": proc.stderr[-200:]}


out = {}
for repo in sys.argv[2:]:
    wfs = gh(f"repos/Quantum-L9/{repo}/actions/workflows?per_page=100&page=1")
    rows = {}
    for w in wfs.get("workflows", []):
        path = w["path"]
        if not path.startswith(".github/"):
            rows[str(w["id"])] = {
                "path": path,
                "name": w["name"],
                "org_ci": False,
                "source": "dynamic",
            }
            continue
        doc = gh(f"repos/Quantum-L9/{repo}/contents/{path}")
        text = (
            base64.b64decode(doc["content"]).decode("utf-8", "replace")
            if isinstance(doc, dict) and "content" in doc
            else None
        )
        rows[str(w["id"])] = {
            "path": path,
            "name": w["name"],
            "state": w.get("state"),
            "org_ci": None
            if text is None
            else ("Quantum-L9/l9-ci-core" in text or "quantum-l9/l9-ci-core" in text),
            "source": "default-branch contents"
            if text is not None
            else "UNKNOWN (file unreadable)",
        }
    out[repo] = rows
    print(repo, sum(1 for r in rows.values() if r["org_ci"]), "org-ci of", len(rows), flush=True)
Path(sys.argv[1]).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
