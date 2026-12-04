#!/usr/bin/env python3
"""In-container campaign preflight, ledger E7 (lane L3-P2A).

Runs before admission and refuses loudly (exit 3) when:

* the authority checkout (``Quantum-L9/.github``) is absent or shallow. A
  shallow checkout makes revision checks report false absences;
* a revision the campaign cites as ``Quantum-L9/.github@<rev>`` or
  ``authority_revision: <rev>`` is not a commit in that checkout;
* a target's ``expected_revision`` is a commit id and does not equal the
  workspace HEAD.

A target whose ``expected_revision`` is ``UNKNOWN`` or ``collect_at_admission``
carries no revision to compare. It is reported as such, never treated as a
match. Only git is read here; nothing is fetched or changed.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

EXIT_BLOCKED = 3
HEX = r"[0-9a-f]{7,40}"
CITED_AUTHORITY = re.compile(
    rf"(?:Quantum-L9/\.github@|authority_revision[\"']?\s*:\s*[\"']?)({HEX})\b", re.IGNORECASE
)
EXPECTED_REVISION = re.compile(r"expected_revision[\"']?\s*:\s*[\"']?([A-Za-z0-9_]+)")


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=False
    )


def check(campaign_text: str, authority: Path, workspace: Path) -> tuple[list[str], dict]:
    problems: list[str] = []
    report: dict = {"cited_authority_revisions": [], "expected_revisions": []}

    shallow = _git(authority, "rev-parse", "--is-shallow-repository")
    if shallow.returncode != 0:
        problems.append(f"AUTHORITY_CHECKOUT_MISSING: {authority} is not a git checkout")
    elif shallow.stdout.strip() != "false":
        problems.append(f"AUTHORITY_CHECKOUT_SHALLOW: {authority} is shallow")
    else:
        for rev in sorted({m.lower() for m in CITED_AUTHORITY.findall(campaign_text)}):
            present = _git(authority, "cat-file", "-e", f"{rev}^{{commit}}").returncode == 0
            report["cited_authority_revisions"].append({"revision": rev, "present": present})
            if not present:
                problems.append(f"AUTHORITY_REVISION_ABSENT: {rev} is not in {authority}")

    head = _git(workspace, "rev-parse", "HEAD")
    head_sha = head.stdout.strip() if head.returncode == 0 else ""
    if not head_sha:
        problems.append(f"WORKSPACE_HEAD_UNRESOLVED: {workspace}")
    for value in EXPECTED_REVISION.findall(campaign_text):
        if not re.fullmatch(HEX, value.lower()):
            report["expected_revisions"].append({"value": value, "compared": False})
            continue
        matches = bool(head_sha) and head_sha.startswith(value.lower())
        report["expected_revisions"].append({"value": value, "compared": True, "matches": matches})
        if not matches:
            problems.append(
                f"EXPECTED_REVISION_MISMATCH: campaign expects {value}, workspace HEAD is "
                f"{head_sha or 'unresolved'}"
            )
    report["workspace_head"] = head_sha or None
    return problems, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", type=Path, required=True)
    parser.add_argument("--authority", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        text = args.campaign.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"PEC campaign BLOCKED: CAMPAIGN_UNREADABLE: {exc}", file=sys.stderr)
        return EXIT_BLOCKED
    problems, report = check(text, args.authority, args.workspace)
    print(json.dumps({"pec_campaign_preflight": "FAIL" if problems else "PASS", **report}))
    for problem in problems:
        print(f"PEC campaign BLOCKED: {problem}", file=sys.stderr)
    return EXIT_BLOCKED if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
