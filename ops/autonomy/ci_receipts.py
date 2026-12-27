#!/usr/bin/env python3
"""What CI already proved about one commit. Read-only; runs no check and writes no receipt.

Founder rule, 2026-12-24: "do not rerun ci tests - instead use the ci receipts - avoid
duplicating CI runs PERIOD". Ask this before running anything locally that CI also runs::

    ci_receipts.py --repo owner/name --sha <commit> [--json]

Two kinds of evidence, each read from its owner:

* ``checks``: every check run and commit status GitHub holds on the commit
  (``pr_board`` reads them, ``fix_first_checks`` classifies them). On a pull request this
  is the proof for lint and governance. It is not proof that tests ran: since 2026-12-21 a
  pull request runs none, and Core's receipt there says ``incomplete``.
* ``tests``: the Analyze receipt of Core's nightly full suite, qualified by Core's own
  ``tools/l9_release/suite_receipt.py`` from Core's default branch, where the nightly
  runs. It names the exact commit and tree, so it proves that commit and no other.

``tests.status`` is ``proven`` only when Core's reader qualifies a receipt. Everything else,
an unreadable one included, is ``not_proven`` with the reason, never a pass
(L9-UNKNOWN-001). Evidence is not authority: nothing here permits a merge.

Exit codes: 0 tests proven and every check passed; 1 not (yet) proven; 2 usage.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
for _path in (str(_HERE), str(_HERE.parent / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import fix_first_checks  # noqa: E402
import l9_release  # noqa: E402
import merge_release_dispatch  # noqa: E402
import pr_board  # noqa: E402

PROVEN = "proven"
NOT_PROVEN = "not_proven"
SHA = re.compile(r"^[0-9a-f]{40}$")
REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def checks(repo: str, sha: str) -> dict[str, Any]:
    """``{"passed", "running", "failing", "error"}`` over every check on ``sha``."""
    try:
        nodes = pr_board._rest_rollup(repo, sha)
    except (pr_board.BoardError, RuntimeError) as exc:
        return {"passed": [], "running": [], "failing": [], "error": str(exc)}
    states = pr_board._fix_first_states({"statusCheckRollup": nodes}, set())
    running, failing = fix_first_checks.blockers(states)
    passed = sorted(
        name
        for name, state in states.items()
        if fix_first_checks.classify(state) == fix_first_checks.PASS
        and str(state).lower() == "success"
    )
    return {"passed": passed, "running": running, "failing": failing, "error": None}


def nightly_pin() -> dict[str, str]:
    """The Core pin at the head of Core's default branch, which is what the nightly runs."""
    pin = l9_release.load_pin()
    branch = l9_release._api(f"repos/{pin['repository']}")["default_branch"]
    head = str(l9_release._api(f"repos/{pin['repository']}/commits/{branch}")["sha"])
    if not SHA.match(head):
        raise RuntimeError(f"the head of {pin['repository']} {branch} could not be read")
    return {**pin, "revision": head}


def _core_qualify(repo: str, sha: str) -> dict[str, Any]:
    """Core's own qualification record for ``sha``, by the Core that wrote the receipt."""
    core = l9_release.materialize_core(nightly_pin())
    if str(core) not in sys.path:
        sys.path.insert(0, str(core))
    reader = importlib.import_module("tools.l9_release.suite_receipt")
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    with tempfile.TemporaryDirectory(prefix="l9-ci-receipts-") as scratch:
        workspace = Path(scratch)
        merge_release_dispatch._checkout(repo, sha, workspace)
        return reader.qualify(workspace, repo, sha, reader.api_from_token(token))


def tests(
    repo: str, sha: str, qualify: Callable[[str, str], dict[str, Any]] = _core_qualify
) -> dict[str, Any]:
    """Whether a nightly receipt proves the full suite at exactly ``sha``."""
    try:
        record = qualify(repo, sha)
    except Exception as exc:  # noqa: BLE001 - any doubt about a receipt is "not proven"
        return {
            "status": NOT_PROVEN,
            "reason": f"the nightly receipt could not be read: {type(exc).__name__}: {exc}",
            "receipt": None,
        }
    receipt = record.get("receipt") if isinstance(record, dict) else None
    qualified = (
        isinstance(record, dict)
        and record.get("qualified") is True
        and record.get("commit") == sha
        and record.get("repository") == repo
        and isinstance(receipt, dict)
    )
    reason = str((record or {}).get("reason") or "") if isinstance(record, dict) else ""
    return {
        "status": PROVEN if qualified else NOT_PROVEN,
        "reason": reason or "Core's reader returned no qualified receipt",
        "receipt": receipt if qualified else None,
    }


def evidence(repo: str, sha: str, *, with_tests: bool = True) -> dict[str, Any]:
    """Everything CI proved about ``sha``. ``with_tests=False`` skips the nightly read."""
    return {
        "repo": repo,
        "sha": sha,
        "checks": checks(repo, sha),
        "tests": tests(repo, sha)
        if with_tests
        else {"status": NOT_PROVEN, "reason": "not asked", "receipt": None},
        "grants_permission": False,
    }


def render(found: dict[str, Any]) -> str:
    """Three lines a person can read."""
    seen = found["checks"]
    parts = [f"{len(seen['passed'])} passed"]
    parts += [f"running: {', '.join(seen['running'])}"] if seen["running"] else []
    parts += [f"failing: {', '.join(seen['failing'])}"] if seen["failing"] else []
    parts += [f"unreadable: {seen['error']}"] if seen["error"] else []
    return "\n".join(
        [
            f"{found['repo']}@{found['sha'][:12]}",
            f"checks: {'; '.join(parts)}",
            f"tests: {found['tests']['status']} ({found['tests']['reason']})",
        ]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument("--sha", required=True, help="the full 40-character commit")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not REPOSITORY.match(args.repo) or not SHA.match(args.sha):
        parser.error("--repo is owner/name and --sha is a full lowercase commit")
    found = evidence(args.repo, args.sha)
    print(json.dumps(found, indent=2, sort_keys=True) if args.json else render(found))
    seen = found["checks"]
    clean = not (seen["running"] or seen["failing"] or seen["error"])
    return 0 if clean and found["tests"]["status"] == PROVEN else 1


if __name__ == "__main__":
    raise SystemExit(main())


# Qualification run; removed before this merges (see #2410).
