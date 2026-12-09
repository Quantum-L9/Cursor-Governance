#!/usr/bin/env python3
"""Read code-scanning alerts into a receipt, with the run's own token.

Used by ``.github/workflows/code-scanning-read.yml`` (workflow_dispatch; one job
holding ``security-events: read``; ``GH_TOKEN`` is ``github.token``). No App
token, PAT or secret is involved, so no operator action is needed to read
alerts (VAULT-ACCESS E2, CTO FR-M5).

* ``--numbers 179-186`` reads each named alert by number, whatever its state
  (open, dismissed, fixed): the post-hoc read a listing filtered by state misses.
* Without ``--numbers`` it lists alerts by ``--state`` and ``--tool``, paging
  100 at a time.
* A refused read is kept in ``errors`` with its status and the provider's body,
  never dropped; any error makes the exit code 1 after the receipt is written.

Usage:
  read_code_scanning_alerts.py --repo Quantum-L9/Cursor-Governance --numbers 179-186 \
      --out code-scanning-read.json
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.parse
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = "l9.code-scanning-read.v1"
STATES = ("open", "closed", "dismissed", "fixed")
MAX_ALERTS = 2000
PER_PAGE = 100
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_TOOL_RE = re.compile(r"^[A-Za-z0-9 _.-]{0,64}$")

Fetch = Callable[[str], Any]


class ReadError(Exception):
    """A refused API read: the HTTP status and the provider's (capped) body."""

    def __init__(self, status: int, body: str) -> None:
        super().__init__(f"HTTP {status}")
        self.status = status
        self.body = body


def parse_numbers(spec: str) -> list[int]:
    """``"179-186,190"`` -> sorted unique alert numbers. Refuses anything else."""
    numbers: set[int] = set()
    for part in (p.strip() for p in (spec or "").split(",")):
        if not part:
            continue
        match = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if not match:
            msg = f"bad alert number range: {part!r}"
            raise ValueError(msg)
        low = int(match.group(1))
        high = int(match.group(2) or low)
        if low < 1 or high < low or high - low >= MAX_ALERTS:
            msg = f"bad alert number range: {part!r}"
            raise ValueError(msg)
        numbers.update(range(low, high + 1))
    if len(numbers) > MAX_ALERTS:
        msg = f"more than {MAX_ALERTS} alert numbers"
        raise ValueError(msg)
    return sorted(numbers)


def gh_fetch(path: str) -> Any:
    """One REST GET through ``gh api`` (``GH_TOKEN`` from the job's environment)."""
    proc = subprocess.run(  # noqa: S603 - fixed argv, path built from validated parts
        ["gh", "api", "-H", "Accept: application/vnd.github+json", "-i", path],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    head, _, body = proc.stdout.partition("\r\n\r\n")
    if not body and "\n\n" in proc.stdout:
        head, _, body = proc.stdout.partition("\n\n")
    status_match = re.match(r"HTTP/\S+ (\d{3})", head)
    status = int(status_match.group(1)) if status_match else 0
    if proc.returncode != 0 or status >= 400 or status == 0:
        detail = body.strip() or proc.stderr.strip()
        raise ReadError(status, " ".join(detail.split())[:500])
    return json.loads(body) if body.strip() else None


def _record(alert: dict[str, Any]) -> dict[str, Any]:
    rule = alert.get("rule") or {}
    instance = alert.get("most_recent_instance") or {}
    location = instance.get("location") or {}
    return {
        "number": alert.get("number"),
        "state": alert.get("state"),
        "rule": rule.get("id"),
        "severity": rule.get("security_severity_level") or rule.get("severity"),
        "tool": (alert.get("tool") or {}).get("name"),
        "path": location.get("path"),
        "line": location.get("start_line"),
        "message": (instance.get("message") or {}).get("text"),
        "ref": instance.get("ref"),
        "dismissed_reason": alert.get("dismissed_reason"),
        "created_at": alert.get("created_at"),
        "fixed_at": alert.get("fixed_at"),
        "html_url": alert.get("html_url"),
    }


def read(repo: str, *, numbers: list[int], state: str, tool: str, fetch: Fetch) -> dict[str, Any]:
    if not _REPO_RE.fullmatch(repo) or ".." in repo:
        msg = f"bad repository: {repo!r}"
        raise ValueError(msg)
    if state not in STATES:
        msg = f"state must be one of {', '.join(STATES)}"
        raise ValueError(msg)
    if not _TOOL_RE.fullmatch(tool):
        msg = f"bad tool name: {tool!r}"
        raise ValueError(msg)
    base = f"repos/{repo}/code-scanning/alerts"
    alerts: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    if numbers:
        for number in numbers:
            try:
                alerts.append(_record(fetch(f"{base}/{number}")))
            except ReadError as error:
                errors.append(
                    {"target": f"alerts/{number}", "status": error.status, "error": error.body}
                )
    else:
        page = 1
        while len(alerts) < MAX_ALERTS:
            query = {"state": state, "per_page": PER_PAGE, "page": page}
            if tool:
                query["tool_name"] = tool
            try:
                batch = fetch(f"{base}?{urllib.parse.urlencode(query)}") or []
            except ReadError as error:
                errors.append(
                    {"target": f"alerts?page={page}", "status": error.status, "error": error.body}
                )
                break
            alerts.extend(_record(a) for a in batch)
            if len(batch) < PER_PAGE:
                break
            page += 1
    return {
        "schema": SCHEMA,
        "repository": repo,
        "read_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "query": {"numbers": numbers, "state": None if numbers else state, "tool": tool or None},
        "alerts": alerts,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", required=True)
    parser.add_argument("--numbers", default="", help="e.g. 179-186,190; omit to list by state")
    parser.add_argument("--state", default="open", choices=STATES)
    parser.add_argument("--tool", default="")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    receipt = read(
        args.repo,
        numbers=parse_numbers(args.numbers),
        state=args.state,
        tool=args.tool,
        fetch=gh_fetch,
    )
    args.out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(
        f"code-scanning-read: {len(receipt['alerts'])} alert(s), "
        f"{len(receipt['errors'])} refused read(s) -> {args.out}"
    )
    for error in receipt["errors"]:
        print(f"  refused {error['target']}: HTTP {error['status']}: {error['error']}")
    return 1 if receipt["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
