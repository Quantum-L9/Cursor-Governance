#!/usr/bin/env python3
"""Aggregate l9.core-phase-durations/v1 artifacts per repo: seconds per phase, setup share.

Usage: phaseagg.py <phases_dir> <out.json> <repo>...
"""

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])
doc = {"schema_read": "l9.core-phase-durations/v1", "repos": {}}
for repo in sys.argv[3:]:
    per = defaultdict(float)
    arts = []
    for f in sorted((src / repo).glob("*.json")):
        d = json.loads(f.read_text())
        payloads = [
            v
            for v in d["files"].values()
            if isinstance(v, dict) and v.get("schema") == "l9.core-phase-durations/v1"
        ]
        for p in payloads:
            for ph in p.get("phases", []):
                per[ph.get("phase")] += float(ph.get("seconds") or 0)
        arts.append(
            {
                "artifact_id": d["artifact"]["id"],
                "run_id": d["artifact"]["run_id"],
                "name": d["artifact"]["name"],
                "payload_sha256": hashlib.sha256(
                    json.dumps(payloads, sort_keys=True).encode()
                ).hexdigest(),
            }
        )
    total = sum(per.values())
    doc["repos"][repo] = {
        "artifacts": len(arts),
        "phase_seconds": {k: round(v, 1) for k, v in sorted(per.items())},
        "setup_share_of_phase_seconds": round(per.get("setup", 0) / total, 4) if total else None,
        "artifact_index": arts,
    }
    print(repo, len(arts), doc["repos"][repo]["setup_share_of_phase_seconds"])
out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
