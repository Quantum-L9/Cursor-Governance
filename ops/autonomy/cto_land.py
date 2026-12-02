#!/usr/bin/env python3
"""Land one PR at an exact head through the one sanctioned merge tool, and report it.

    land --repo <owner/name> --pr <n> --head-sha <40-hex>
         [--keep-branch] [--long-lived-base BRANCH ...]

``land`` is a wrapper, not a second merge path (campaign
CG-GOV-FRICTION-2026-12-01-v1, item E2). It:

1. validates the repository, PR number and full head SHA;
2. builds the exact ``stack_safe_merge.py --repo .. --pr .. --head-sha .. --run``
   argv the master would type by hand;
3. asks ``merge_gate.evaluate`` about that exact command, in process, before
   anything runs. The PreToolUse hook only sees the ``cto_land.py`` command
   line, so without this step the executor subprocess would be a transport the
   gate never judged. A denial (a registered swarm child, a missing grant under
   ``strict``, a never-waive form) or a gate that raises refuses the landing and
   the executor never starts;
4. runs the executor once and maps its exit code and JSON record into one
   ``l9.cto-land.v1`` record on stdout.

It does not edit, import into, or reimplement ``stack_safe_merge.py``:
authorization, the live-head recheck, branch rules, the queue hand-off and the
read-back all stay there. It has no ``--admin``, no force and no method flag;
an unknown argument is a usage error. ``grants_permission`` is always false:
this tool reports what the executor did, it never decides whether a merge is
authorized.

Exit codes pass the executor's through (0 MERGED, 3 MERGE_PENDING,
4 MERGE_UNVERIFIED, 5 UNBOUND_QUEUE, other non-zero FAIL). An exit 0 that does
not carry a MERGED record for the requested head is reported as
MERGE_UNVERIFIED (4), never as a merge. 2 is a usage error; 6 a gate refusal.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

EXECUTOR = _HERE / "stack_safe_merge.py"
SCHEMA = "l9.cto-land.v1"

USAGE_EXIT = 2
MERGE_PENDING_EXIT = 3
MERGE_UNVERIFIED_EXIT = 4
UNBOUND_QUEUE_EXIT = 5
GATE_DENIED_EXIT = 6

_STATUS_BY_RC = {
    MERGE_PENDING_EXIT: "MERGE_PENDING",
    MERGE_UNVERIFIED_EXIT: "MERGE_UNVERIFIED",
    UNBOUND_QUEUE_EXIT: "UNBOUND_QUEUE",
}

_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_PR = re.compile(r"^[1-9][0-9]*$")
_FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
_BRANCH = re.compile(r"^[A-Za-z0-9._/-]+$")

Gate = Callable[[str], "str | None"]
Runner = Callable[[list[str]], tuple[int, str, str]]


def build_argv(
    repo: str,
    pr: str,
    head_sha: str,
    *,
    keep_branch: bool = False,
    long_lived_bases: Sequence[str] = (),
) -> list[str]:
    """The exact executor command for one landing."""
    argv = [
        sys.executable,
        str(EXECUTOR),
        "--repo",
        repo,
        "--pr",
        str(pr),
        "--head-sha",
        head_sha,
        "--run",
    ]
    if keep_branch:
        argv.append("--keep-branch")
    for base in long_lived_bases:
        argv += ["--long-lived-base", base]
    return argv


def _default_gate(command: str) -> str | None:
    """merge_gate's verdict on ``command`` as a shell call from this session."""
    import merge_gate  # noqa: PLC0415 - loaded only when a landing is judged
    import session_role  # noqa: PLC0415

    event = {"session_id": session_role.current_session_id()}
    return merge_gate.evaluate("Bash", {"command": command}, event=event)


def _default_runner(argv: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(argv, capture_output=True, text=True, check=False)  # noqa: S603
    return proc.returncode, proc.stdout, proc.stderr


def _last_json(text: str) -> dict[str, Any] | None:
    """The executor prints one indented JSON object; take the outermost one."""
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        value = json.loads(text[start : end + 1])
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _observed_sha(value: Any) -> str | None:
    sha = str(value or "").strip().lower()
    return sha if _FULL_SHA.match(sha) else None


def _bound_row(
    outcome: dict[str, Any], repo: str, pr: str, head_sha: str, *, require_repo: bool
) -> str | None:
    """The merge SHA when this MERGED row is exactly the requested landing."""
    if outcome.get("status") != "MERGED" or str(outcome.get("pr")) != str(pr):
        return None
    observed_repo = outcome.get("repo")
    if require_repo:
        if observed_repo is None or str(observed_repo) != repo:
            return None
    elif observed_repo is not None and str(observed_repo) != repo:
        return None
    # R03: every head the row names must be the requested head; granted_head
    # never masks a contradictory head_sha, and a row naming no head binds nothing.
    heads = [
        outcome.get(key) for key in ("granted_head", "head_sha") if outcome.get(key) is not None
    ]
    if not heads or any(str(observed) != head_sha for observed in heads):
        return None
    return _observed_sha(outcome.get("merge_commit_sha"))


def _certified_merge(
    executor_record: dict[str, Any] | None, repo: str, pr: str, head_sha: str
) -> str | None:
    """Merge SHA iff every identity on the executor record matches the request."""
    if not isinstance(executor_record, dict):
        return None
    queue = executor_record.get("queue")
    if isinstance(queue, list):
        outer = executor_record.get("repo")
        if outer is not None and str(outer) != repo:
            return None
        # R04: count every row for this PR before validating any, so a second row
        # (another head, another status) makes the receipt inconsistent, not ignorable.
        rows = [
            outcome
            for outcome in queue
            if isinstance(outcome, dict) and str(outcome.get("pr")) == str(pr)
        ]
        if len(rows) != 1:
            return None
        row = rows[0]
        # R02: the repository must be named on the envelope or on the row.
        require_repo = outer is None
        return _bound_row(row, repo, pr, head_sha, require_repo=require_repo)
    if executor_record.get("status") == "MERGED":
        return _bound_row(executor_record, repo, pr, head_sha, require_repo=True)
    return None


def _record(repo: str, pr: str, head_sha: str, status: str, **extra: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "schema": SCHEMA,
        "status": status,
        "repo": repo,
        "pr": int(pr) if _PR.match(str(pr)) else pr,
        "head_sha": head_sha,
        "merge_commit_sha": None,
        "grants_permission": False,
    }
    record.update(extra)
    return record


def _usage_error(repo: str, pr: str, head_sha: str, long_lived_bases: Sequence[str]) -> str | None:
    if not _REPO.match(repo or ""):
        return f"repository must be owner/name, got {repo!r}"
    if not _PR.match(str(pr or "")):
        return f"pull request must be a positive number, got {pr!r}"
    if not _FULL_SHA.match(head_sha or ""):
        return "head SHA must be the full 40-character lowercase commit id"
    for base in long_lived_bases:
        if not _BRANCH.match(base or ""):
            return f"long-lived base is not a plain branch name: {base!r}"
    return None


def land(
    repo: str,
    pr: str,
    head_sha: str,
    *,
    keep_branch: bool = False,
    long_lived_bases: Sequence[str] = (),
    gate: Gate | None = None,
    runner: Runner | None = None,
) -> tuple[int, dict[str, Any]]:
    """Land ``repo#pr`` at ``head_sha``. Returns (exit code, l9.cto-land.v1 record)."""
    pr = str(pr)
    problem = _usage_error(repo, pr, head_sha, long_lived_bases)
    if problem:
        return USAGE_EXIT, _record(repo, pr, head_sha, "USAGE", reason=problem)

    argv = build_argv(
        repo, pr, head_sha, keep_branch=keep_branch, long_lived_bases=long_lived_bases
    )
    command = shlex.join(argv)
    judge = gate if gate is not None else _default_gate
    try:
        reason = judge(command)
    except Exception as exc:  # noqa: BLE001 - an unreadable verdict refuses (fail closed)
        reason = f"merge gate could not judge the landing: {exc}"
    if reason:
        return GATE_DENIED_EXIT, _record(
            repo, pr, head_sha, "GATE_DENIED", reason=str(reason), command=command
        )

    run = runner if runner is not None else _default_runner
    rc, stdout, stderr = run(argv)
    executor_record = _last_json(stdout)
    common = {
        "executor_rc": rc,
        "executor_record": executor_record,
        "stderr": (stderr or "").strip()[-1000:],
        "command": command,
    }
    if rc == 0:
        sha = _certified_merge(executor_record, repo, pr, head_sha)
        if sha is None:
            return MERGE_UNVERIFIED_EXIT, _record(
                repo,
                pr,
                head_sha,
                "MERGE_UNVERIFIED",
                reason="the executor exited 0 without a MERGED record for this head",
                **common,
            )
        return 0, _record(repo, pr, head_sha, "MERGED", **{**common, "merge_commit_sha": sha})
    status = _STATUS_BY_RC.get(rc, "FAIL")
    reason = str((executor_record or {}).get("reason") or "") or f"executor exited {rc}"
    return rc, _record(repo, pr, head_sha, status, reason=reason, **common)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser("land", help="land one PR at an exact head via stack_safe_merge.py")
    cmd.add_argument("--repo", required=True, help="owner/name")
    cmd.add_argument("--pr", required=True, help="pull request number")
    cmd.add_argument("--head-sha", required=True, help="exact 40-character head to land")
    cmd.add_argument("--keep-branch", action="store_true", help="keep the head branch")
    cmd.add_argument(
        "--long-lived-base",
        action="append",
        default=[],
        metavar="BRANCH",
        help="passed through to the executor (repeatable)",
    )
    args = parser.parse_args(argv)
    code, record = land(
        args.repo,
        args.pr,
        args.head_sha,
        keep_branch=args.keep_branch,
        long_lived_bases=tuple(args.long_lived_base),
        gate=_default_gate,
        runner=_default_runner,
    )
    print(json.dumps(record, indent=2, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
