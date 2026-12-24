#!/usr/bin/env python3
"""Dispatch a release for a merged head that is an untagged version bump (MC-A544).

``stack_safe_merge.py --run`` calls :func:`after_merge` once it has read the
merge back from GitHub. This module then asks Core's release engine, at the
revision releases run at (``l9_release.released_pin``), to ``plan`` the merge
commit. It dispatches exactly that one repository, through the existing
``ops/scripts/l9_release.py`` ``dispatch(pin, slug)`` (the factory's release
schedule, the same path as ``l9 release DISPATCH=1``), only when:

* the repository is declared (``.l9/release.json``; ``configured`` is true),
* the merge commit's version is untagged (``create_tag`` is true: the version's
  exact tag does not exist yet), and
* that version could not be released from the default branch before this merge:
  the commit it was made on, its first parent, did not have it waiting. So the
  merge brought the version, or what the engine needs to release it (its dated
  changelog section, a valid ``.l9/release.json``).

Anything else is ``skipped`` with its reason: an undeclared repository, one that
releases only through its own merged receipt (``l9_release.RECEIPT_GATED``), a head
whose exact tag already exists (here or elsewhere), a version the engine refuses
(exit 1: not ahead of the latest release, without its dated changelog section, or
under an invalid declaration; the reason quotes the engine), a merge into another
branch, a pull request that was merged before this call, and a version that was
waiting before the merge. That last one is a release that is still running (the
engine tags only after its build), one that stopped, or one nobody asked for yet.
It may deploy to production, so an unrelated merge must not start it: ``l9 release
DISPATCH=1`` does, when no run for it is under way. A plan that fails starts
nothing and is ``failed``, and so is a merge that nobody can attribute to this call.

A release dispatch never fails or reverts the merge. Every outcome, including
an error in this module, is one ``RELEASE-DISPATCH`` line on stderr naming the
slug, the head and the run or the reason, and a record that the caller adds to
its MERGED receipt. No new credential is used (the dispatch is ``gh`` as the
caller already is), nothing is scheduled, and no other repository is touched.

Gaps, by design: a merge made outside ``stack_safe_merge.py --run`` (the GitHub
UI, the merge queue path ``--queue``, a binding-engine auto-merge) is not seen
here. Recovery is ``l9 release DISPATCH=1`` from a checkout of that repository.

Offline (tests): with ``L9_STACK_PROBE_FILE`` set, the PR's probe entry supplies
``release_plan`` (the plan JSON; or ``{"exit": n}`` for a refused or failed
plan), ``release_plan_before`` (the same for the commit the merge was made on;
absent means nothing was waiting there), ``merged_before`` (true: merged before
this call) and ``release_dispatch`` (``{"run": url}`` or ``{"error": text}``); an
entry without ``release_plan`` is skipped. Nothing is fetched or dispatched.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_SCRIPTS = _HERE.parent / "scripts"
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import l9_release  # noqa: E402
from merge_gate import _probe_file_entry  # noqa: E402

DISPATCHED = "dispatched"
SKIPPED = "skipped"
FAILED = "failed"

#: Core's ``plan`` exit codes (tools/l9_release/__main__.py): 1 refused by a
#: precondition (a version not ahead of the latest release is not a release),
#: 2 tool, transport or contract failure. Python also exits 1 when the engine
#: crashes; only this line on its output says that it refused.
_PLAN_REFUSED = 1
_REFUSAL = "l9-release: refused:"
_PLAN_FAILED = 2


def _line(record: dict[str, Any]) -> None:
    detail = (
        f"run={record['run']}"
        if record.get("run")
        else f"reason={' '.join(str(record.get('reason') or 'unknown').split())}"
    )
    print(
        f"RELEASE-DISPATCH slug={record['slug']} head={record['head']} "
        f"result={record['status']} {detail}",
        file=sys.stderr,
        flush=True,
    )


def _plan_json(stdout: str) -> dict[str, Any] | None:
    """The plan's JSON object: the last ``{...}`` block the engine printed."""
    start = stdout.rfind("\n{")
    text = stdout[start + 1 :] if start >= 0 else stdout
    if not text.lstrip().startswith("{"):
        return None
    try:
        document = json.loads(text)
    except ValueError:
        return None
    return document if isinstance(document, dict) else None


def _checkout(repo: str, sha: str, into: Path) -> None:
    """A one-commit checkout of ``repo`` at ``sha`` with ``origin`` set for the plan."""
    url = f"https://github.com/{repo}"
    steps = (
        ("init", "--quiet"),
        ("remote", "add", "origin", url),
        ("fetch", "--quiet", "--depth", "1", "origin", sha),
        ("checkout", "--quiet", "--detach", "FETCH_HEAD"),
    )
    for step in steps:
        proc = l9_release._git(into, *step)
        if proc.returncode != 0:
            raise RuntimeError(
                f"cannot check out {repo}@{sha[:12]}: {(proc.stderr or proc.stdout).strip()}"
            )


def live_plan(repo: str, sha: str, pin: dict[str, str]) -> tuple[int, dict[str, Any] | None, str]:
    """Run the ``plan`` of ``pin``'s Core on ``repo`` at ``sha``: (exit code, plan JSON, output)."""
    core = l9_release.materialize_core(pin)
    with tempfile.TemporaryDirectory(prefix="l9-merge-release-") as scratch:
        workspace = Path(scratch)
        _checkout(repo, sha, workspace)
        argv = [
            sys.executable,
            "-m",
            pin["engine_module"],
            "--workspace",
            str(workspace),
            "--repository",
            repo,
            "plan",
        ]
        env = {k: v for k, v in l9_release.engine_env().items() if k != "GITHUB_OUTPUT"}
        proc = subprocess.run(  # noqa: S603 - argv only
            argv, cwd=core, env=env, text=True, capture_output=True, check=False
        )
    output = (proc.stdout or "") + (proc.stderr or "")
    if "no .l9/release.json" in output and proc.returncode == 0:
        return 0, {"configured": "false"}, output
    if proc.returncode == _PLAN_REFUSED and _REFUSAL not in output:
        return _PLAN_FAILED, None, output
    return proc.returncode, _plan_json(proc.stdout or ""), output


def decide(code: int, plan: dict[str, Any] | None) -> tuple[bool, str]:
    """Whether a plan result is an untagged version bump of a declared repository."""
    if code == _PLAN_REFUSED:
        return False, "release plan refused"
    if code != 0:
        return False, f"release plan failed (exit {code})"
    if plan is None:
        return False, "release plan printed no decision"
    if str(plan.get("configured", "true")).lower() == "false":
        return False, "repository declares no release (.l9/release.json absent)"
    if str(plan.get("create_tag", "")).lower() != "true":
        reason = str(plan.get("reason") or "").strip()
        tag = plan.get("exact_tag") or "the exact tag"
        return False, reason or f"{tag} already exists; not an untagged version bump"
    return True, f"untagged version bump to {plan.get('exact_tag') or plan.get('version')}"


def _said(output: str) -> str:
    """The engine's last line: why it refused or failed, in its own words."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return f": {lines[-1]}" if lines else ""


def _was_waiting(code: int, before: dict[str, Any] | None, plan: dict[str, Any]) -> bool:
    """Whether the commit the merge was made on already had ``plan``'s release waiting.

    ``plan`` is for a version without a tag, so an earlier commit that the engine
    plans at the same version had it waiting too. One it refused could not release it.
    """
    if code == _PLAN_REFUSED:
        return False
    if code != 0 or before is None:
        raise RuntimeError(f"cannot plan the commit before this merge (exit {code})")
    return before.get("exact_tag") == plan.get("exact_tag")


def would_release(
    repo: str,
    head: str,
    base: str,
    *,
    planner: Callable[[str, str, dict[str, str]], tuple[int, dict[str, Any] | None, str]]
    | None = None,
) -> tuple[bool, str]:
    """Whether merging ``head`` into ``base`` would bring a version that starts a release.

    The question :func:`after_merge` answers once the merge exists, asked before it, so a
    batch can leave that pull request to the operator (CANONICAL_LAW 6.2.25 item 9). Reads
    only. Raises when the engine gives no decision: unknown is not "no release".
    """
    if gate := l9_release.receipt_gate(repo):
        return False, gate
    pin = l9_release.released_pin(l9_release.load_pin())
    ask = planner or live_plan
    code, plan, output = ask(repo, head, pin)
    if code not in (0, _PLAN_REFUSED):
        raise RuntimeError(f"release plan failed (exit {code}){_said(output)}")
    release, reason = decide(code, plan)
    if not release or plan is None:
        return False, reason + (_said(output) if code != 0 else "")
    code, before, _ = ask(repo, base, pin)
    if _was_waiting(code, before, plan):
        return False, f"{plan['exact_tag']} was already waiting for its release"
    return True, reason


def _probe_outcome(
    entry: dict[str, Any], key: str = "release_plan"
) -> tuple[int, dict[str, Any] | None] | None:
    plan = entry.get(key)
    if not isinstance(plan, dict):
        return None
    if "exit" in plan:
        return int(plan["exit"]), None
    return 0, plan


def after_merge(
    repo: str,
    pr: str,
    merge_sha: str | None,
    *,
    pin_path: Path = l9_release.PIN_PATH,
    planner: Callable[[str, str, dict[str, str]], tuple[int, dict[str, Any] | None, str]]
    | None = None,
    dispatcher: Callable[[dict[str, str], str], dict[str, Any]] | None = None,
    merged_before: bool | None = False,
) -> dict[str, Any]:
    """Plan the merged head and dispatch its release when this merge is its untagged bump.

    ``merged_before`` says that the pull request was merged before this call, which
    then starts nothing; None says that nobody could tell. Never raises: the merge
    has already happened and is reported regardless.
    """
    record: dict[str, Any] = {"slug": repo, "head": merge_sha, "status": SKIPPED}
    try:
        if not merge_sha:
            record["reason"] = "merge readback named no merge commit"
            return record
        if merged_before is None:
            raise RuntimeError("cannot tell whether this call merged the pull request")
        if merged_before:
            record["reason"] = (
                "the pull request was merged before this call; if its version still waits for "
                "its release, `l9 release DISPATCH=1` starts it when no run for it is under way"
            )
            return record
        if gate := l9_release.receipt_gate(repo):
            record["reason"] = gate
            return record
        entry = (
            _probe_file_entry(repo, str(pr))
            if os.environ.get("L9_STACK_PROBE_FILE", "").strip()
            else None
        )
        if os.environ.get("L9_STACK_PROBE_FILE", "").strip():
            outcome = _probe_outcome(entry or {})
            if outcome is None:
                record["reason"] = "probe supplies no release plan"
                return record
            code, plan = outcome
            output = ""
        else:
            pin = l9_release.load_pin(pin_path)
            if planner is None:
                # Once, for both plans: a second read can fail and name an older engine,
                # and what only that one refuses would look like "not waiting before".
                pin = l9_release.released_pin(pin)
            code, plan, output = (planner or live_plan)(repo, merge_sha, pin)
        release, reason = decide(code, plan)
        record["reason"] = reason + (_said(output) if code != 0 else "")
        if not release or plan is None:
            if code != _PLAN_REFUSED and plan is None:
                record["status"] = FAILED  # no decision, and no later merge makes up for it
            return record
        if os.environ.get("L9_STACK_PROBE_FILE", "").strip():
            earlier = _probe_outcome(entry or {}, "release_plan_before")
            code, before = earlier or (_PLAN_REFUSED, None)
        else:
            base = l9_release._api(f"repos/{repo}/pulls/{pr}")["base"]
            if base["ref"] != base["repo"]["default_branch"]:
                record["reason"] = (
                    f"merged into {base['ref']}; a release is made from "
                    f"{base['repo']['default_branch']}"
                )
                return record
            parents = l9_release._api(f"repos/{repo}/commits/{merge_sha}")["parents"]
            code, before, _ = (planner or live_plan)(repo, parents[0]["sha"], pin)
        if _was_waiting(code, before, plan):
            record["reason"] = (
                f"{plan['exact_tag']} was waiting for its release before this merge, which "
                "starts nothing; `l9 release DISPATCH=1` starts it when no run for it is "
                "under way"
            )
            return record
        if os.environ.get("L9_STACK_PROBE_FILE", "").strip():
            dispatched = (entry or {}).get("release_dispatch") or {}
            if "error" in dispatched:
                raise l9_release.Refused(l9_release.EXIT_TRANSPORT, str(dispatched["error"]))
            run = str(dispatched.get("run") or "")
        else:
            pin = l9_release.load_pin(pin_path)
            run = str((dispatcher or l9_release.dispatch)(pin, repo)["html_url"])
        record.update(status=DISPATCHED, run=run)
        return record
    except Exception as exc:  # noqa: BLE001 - a dispatch failure never fails the merge
        record.update(status=FAILED, reason=f"{type(exc).__name__}: {exc}")
        return record
    finally:
        _line(record)
