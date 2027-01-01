#!/usr/bin/env python3
"""Which post-merge checks did the pull request already pass on this exact tree?

Called by ``.github/workflows/post-merge.yml`` on a push to main. Founder decision,
2026-12-22: skip a check when the merged code is identical to what the pull request
tested; keep it for a direct push. Writes ``<workflow>=proven`` or ``<workflow>=run``
for each of ``CHECKS`` to ``$GITHUB_OUTPUT``, and the evidence to the job summary.

``proven`` needs all of:

* the pushed commit is the landing of one pull request, from this repository;
* a successful ``pull_request`` run of the same workflow at that pull request's head;
* the revision that run tested (a step's name carries it) is a merge GitHub made and
  signed, of that head into the pushed commit's first parent, and its **tree** is the
  pushed commit's tree. The claim in that name is thereby proved, never trusted;
* every job and step of that run succeeded, except the steps in ``NEVER_AT_MERGE``,
  which a push skips as well.

Anything else, an API error included, is ``run``.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from typing import Any

#: Workflow file stem -> the steps it skips on a push too.
NEVER_AT_MERGE: dict[str, frozenset[str]] = {
    "claude-preservation": frozenset(),
    "governance-self-check": frozenset(
        {
            "Skill plane suites (registry, router, materializer, receipts, hook, projection)",
        }
    ),
    "memory-cross-repo": frozenset({"Report the advisory verdict"}),
    "repo-hygiene": frozenset(),
    "state-client-install": frozenset(),
    "supply-chain": frozenset(),
}
CHECKS = tuple(NEVER_AT_MERGE)
#: Workflow file stem -> the steps that do something else on a pull request than on a
#: push, and why a pass there still counts. A test finds every such step.
DIFFERS_ON_A_PULL_REQUEST: dict[str, dict[str, str]] = {
    "governance-self-check": {
        "Generated-artifact drift (deterministic content, not mtime)": (
            "narrower there; post-merge.yml generated-artifacts runs the whole form"
        ),
        "Scope the Claude Code adapter suite": (
            "when it narrows, it skips the suite's step, and a skipped step is not proven"
        ),
        "Repository documentation obligations (advisory pilot)": (
            "stricter there: only the records a change touches can fail it"
        ),
    },
    "memory-cross-repo": {
        "Decide": "when it says no, the proof job is skipped, and a skipped job is not proven",
        "Decide whether the proof can run (GH_TOKEN present, else fail; Dependabot fails as "
        "declared NOT_RUN)": "a pull request without the credential fails it",
    },
    "state-client-install": {
        "Decide (not run only for a Dependabot pull request without the credential)": (
            "when it says not run, the proof job is skipped, and a skipped job is not proven"
        ),
    },
}
TESTED = re.compile(r"Tested revision ([0-9a-f]{40})")
Api = Callable[[str], Any]


class NotProven(Exception):
    """Why a check has to run."""


def gh(path: str) -> Any:
    done = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True)
    return json.loads(done.stdout)


def landing(api: Api, repo: str, sha: str) -> tuple[str, str, int, str]:
    """(tree, first parent, pull request, its head) of the pushed commit."""
    commit = api(f"repos/{repo}/git/commits/{sha}")
    for pull in api(f"repos/{repo}/commits/{sha}/pulls"):
        if pull["merge_commit_sha"] == sha and pull["merged_at"]:
            if (pull["head"]["repo"] or {}).get("full_name") != repo:
                raise NotProven(f"pull request {pull['number']} comes from a fork")
            parent = commit["parents"][0]["sha"]
            return commit["tree"]["sha"], parent, pull["number"], pull["head"]["sha"]
    raise NotProven("no pull request landed this commit")


def tested_tree(api: Api, repo: str, steps: list[str], base: str, head: str) -> str:
    """The tree a run tested, once the revision it names is proved to be that merge."""
    named = {match[1] for step in steps if (match := TESTED.fullmatch(step))}
    if len(named) != 1:
        raise NotProven("its run does not name the revision it tested")
    merge = api(f"repos/{repo}/git/commits/{named.pop()}")
    signed = merge["verification"]["verified"] is True
    if not signed or merge["committer"]["email"] != "noreply@github.com":
        raise NotProven("the revision it tested is not a merge GitHub made")
    if [parent["sha"] for parent in merge["parents"]] != [base, head]:
        raise NotProven("main moved after it was tested")
    return str(merge["tree"]["sha"])


def prove(api: Api, repo: str, name: str, landed: tuple[str, str, int, str]) -> str:
    """The URL of the pull request run that proves *name*, or ``NotProven``."""
    tree, base, _, head = landed
    listing = api(
        f"repos/{repo}/actions/workflows/{name}.yml/runs"
        f"?event=pull_request&status=success&head_sha={head}&per_page=5"
    )
    reason = "the pull request has no successful run of it"
    for run in listing["workflow_runs"]:
        try:
            jobs = api(f"repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
            steps = [step["name"] for job in jobs for step in job["steps"]]
            if tested_tree(api, repo, steps, base, head) != tree:
                raise NotProven("the landed tree is not the tested one")
            for job in jobs:
                if job["conclusion"] != "success":
                    raise NotProven(f"its job {job['name']!r} was {job['conclusion']}")
                for step in job["steps"]:
                    skippable = step["name"] in NEVER_AT_MERGE[name]
                    if step["conclusion"] != "success" and not (
                        skippable and step["conclusion"] == "skipped"
                    ):
                        raise NotProven(f"its step {step['name']!r} was {step['conclusion']}")
        except NotProven as exc:
            reason = str(exc)
        else:
            return str(run["html_url"])
    raise NotProven(reason)


def decide(api: Api, repo: str, sha: str) -> dict[str, tuple[str, str]]:
    """Per check: ``proven`` or ``run``, and why."""
    unreadable = (KeyError, IndexError, TypeError, ValueError, OSError, subprocess.SubprocessError)
    decisions: dict[str, tuple[str, str]] = {}
    try:
        landed = landing(api, repo, sha)
    except (NotProven, *unreadable) as exc:
        return dict.fromkeys(CHECKS, ("run", str(exc) or type(exc).__name__))
    for name in CHECKS:
        try:
            url = prove(api, repo, name, landed)
            decisions[name] = "proven", f"passed on this tree in pull request {landed[2]}: {url}"
        except (NotProven, *unreadable) as exc:
            decisions[name] = "run", str(exc) or type(exc).__name__
    return decisions


def main() -> int:
    decisions = decide(gh, os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"])
    lines = ["| Check | Decision | Why |", "|---|---|---|"]
    lines += [f"| {name} | {what} | {why} |" for name, (what, why) in decisions.items()]
    print("\n".join(lines))
    if output := os.getenv("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as handle:
            handle.writelines(f"{name}={what}\n" for name, (what, _) in decisions.items())
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
