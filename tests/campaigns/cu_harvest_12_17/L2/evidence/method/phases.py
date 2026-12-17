#!/usr/bin/env python3
"""Download l9-core-phase-durations artifacts (REST GET zip) and extract their JSON payloads.

Usage: phases.py <raw_dir> <dest_dir> <repo>...
Writes <dest_dir>/<repo>/<artifact_id>.json (parsed, re-serialised) and prints a schema summary.
"""

import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path


def fetch_zip(repo: str, aid: int) -> bytes | None:
    proc = subprocess.run(
        ["gh", "api", "--method", "GET", f"repos/Quantum-L9/{repo}/actions/artifacts/{aid}/zip"],
        capture_output=True,
        timeout=120,
    )
    return proc.stdout if proc.returncode == 0 else None


raw, dest = Path(sys.argv[1]), Path(sys.argv[2])
for repo in sys.argv[3:]:
    arts = json.loads((raw / repo / "phase_artifacts.json").read_text())
    (dest / repo).mkdir(parents=True, exist_ok=True)
    ok = 0
    for a in arts:
        target = dest / repo / f"{a['id']}.json"
        if target.exists() or a.get("expired"):
            ok += target.exists()
            continue
        blob = fetch_zip(repo, a["id"])
        if not blob:
            continue
        try:
            zf = zipfile.ZipFile(io.BytesIO(blob))
            docs = {}
            for n in zf.namelist():
                if n.endswith(".json") and zf.getinfo(n).file_size < 2_000_000:
                    docs[n] = json.loads(zf.read(n))
        except (zipfile.BadZipFile, json.JSONDecodeError):
            continue
        target.write_text(json.dumps({"artifact": a, "files": docs}, sort_keys=True))
        ok += 1
    print(repo, ok, "of", len(arts), flush=True)
