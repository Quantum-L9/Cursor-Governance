#!/usr/bin/env python3
"""Collect issue/PR conversation comments since the window start (REST GET, explicit pages)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def gh(path: str) -> object:
    proc = subprocess.run(
        ["gh", "api", "--method", "GET", path], capture_output=True, text=True, timeout=120
    )
    if proc.returncode != 0:
        return {"__error__": (proc.stderr or proc.stdout)[-300:]}
    return json.loads(proc.stdout or "null")


def main() -> int:
    out_dir = Path(sys.argv[1])
    t0 = sys.argv[2]
    for repo in sys.argv[3:]:
        rows, page = [], 1
        while True:
            data = gh(
                f"repos/Quantum-L9/{repo}/issues/comments?since=2026-12-03T00:00:00Z&per_page=100&page={page}"
            )
            if not isinstance(data, list):
                rows.append({"__error__": data})
                break
            for c in data:
                if c.get("created_at", "") < "2026-12-03T00:00:00Z" or c.get("created_at", "") > t0:
                    continue
                rows.append(
                    {
                        "id": c["id"],
                        "url": c.get("html_url"),
                        "issue_url": c.get("issue_url"),
                        "login": (c.get("user") or {}).get("login"),
                        "type": (c.get("user") or {}).get("type"),
                        "assoc": c.get("author_association"),
                        "created_at": c.get("created_at"),
                        "body": (c.get("body") or "")[:3000],
                    }
                )
            if len(data) < 100:
                break
            page += 1
        (out_dir / repo).mkdir(parents=True, exist_ok=True)
        (out_dir / repo / "comments.json").write_text(json.dumps(rows))
        print(repo, len(rows), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
