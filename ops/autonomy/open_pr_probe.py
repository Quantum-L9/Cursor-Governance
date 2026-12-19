#!/usr/bin/env python3
"""Answer one question about GitHub: is there an OPEN pull request for a branch?

Two governance planes need the answer and neither may guess it:

* ``l4_local`` — a stale release receipt is still honoured for a push that
  advances an already-open PR (the remediation path).
* ``first_publication_gate`` — a raw ``git push`` is a *first publication*
  (denied outside ``make pr``) unless the branch already has an open PR.

The answer is tri-state. ``True`` / ``False`` are observations; ``None`` means
the probe could not observe (no ``gh``, no network, unresolvable remote), and
every caller treats ``None`` as "not shown to be open" — fail closed.

Transport (rule 62): REST first, because ``gh pr view --json`` is a GraphQL
call and the session gateway of a model-controlled surface refuses GraphQL
while ``gh api repos/...`` works. GraphQL stays as the fallback so the probe is
unchanged wherever it does work.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

#: Seconds allowed for one GitHub round-trip inside a PreToolUse hook.
PROBE_TIMEOUT_S = 15

_SSH_REMOTE = re.compile(r"^(?:ssh://)?git@[^:/]+[:/](?P<slug>[^/]+/[^/]+?)(?:\.git)?/?$")
_HTTP_REMOTE = re.compile(r"^https?://[^/]+/(?P<slug>[^/]+/[^/]+?)(?:\.git)?/?$")


def _git_out(root: Path, *args: str) -> str | None:
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def repo_slug(root: Path, remote: str = "origin") -> str | None:
    """``owner/name`` of ``remote``, or None when it is not a GitHub-shaped URL."""
    url = _git_out(root, "remote", "get-url", remote)
    if not url:
        return None
    for pattern in (_SSH_REMOTE, _HTTP_REMOTE):
        match = pattern.match(url.strip())
        if match:
            slug = match.group("slug")
            return slug if slug.count("/") == 1 else None
    return None


def _gh(args: list[str], cwd: Path) -> str | None:
    if shutil.which("gh") is None:
        return None
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["gh", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=PROBE_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


def _rest_open_pr(root: Path, slug: str, branch: str) -> bool | None:
    owner = slug.split("/", 1)[0]
    out = _gh(
        ["api", f"repos/{slug}/pulls?head={owner}:{branch}&state=open&per_page=1"],
        cwd=root,
    )
    if out is None:
        return None
    try:
        data = json.loads(out)
    except (json.JSONDecodeError, ValueError):
        return None
    if not isinstance(data, list):
        return None
    return any(
        isinstance(item, dict) and str(item.get("state") or "").lower() == "open" for item in data
    )


def _graphql_open_pr(root: Path, branch: str) -> bool | None:
    out = _gh(["pr", "view", branch, "--json", "state", "-q", ".state"], cwd=root)
    if out is None:
        return None
    return out.strip().upper() == "OPEN"


def open_pr_for_branch(root: Path, branch: str, *, remote: str = "origin") -> bool | None:
    """True/False when GitHub answered; None when the state is undeterminable."""
    if not branch or branch == "HEAD":
        return None
    slug = repo_slug(root, remote)
    if slug is not None:
        answer = _rest_open_pr(root, slug, branch)
        if answer is not None:
            return answer
    return _graphql_open_pr(root, branch)


def _login(value: object) -> str:
    return str(value.get("login") or "") if isinstance(value, dict) else ""


def pr_state_for_branch(
    root: Path, branch: str, *, remote: str = "origin"
) -> dict[str, object] | None:
    """The newest pull request whose head is ``branch``, whatever its state; None when unread.

    One REST read (``pulls?head=…&state=all&per_page=1``; GitHub lists newest first), so a
    caller can tell a PR that has merged or closed (its branch is spent) from a state
    nobody could read. An open PR is answered by that one read. Returns ``{"number", "state",
    "merged_at", "merged_by", "closed_at"}`` with ``state`` one of ``open`` / ``merged`` /
    ``closed``. The list response carries no ``merged_by``, so for a merged PR one more
    read of the PR itself fills it, best effort: an empty ``merged_by`` is not a failure.

    None means GitHub did not answer, the answer was malformed, no PR has that head, or
    the newest PR is spent while another PR for the same head is still open; every caller
    keeps its own ruling then.
    """
    if not branch or branch == "HEAD":
        return None
    slug = repo_slug(root, remote)
    if slug is None:
        return None
    owner = slug.split("/", 1)[0]
    out = _gh(
        ["api", f"repos/{slug}/pulls?head={owner}:{branch}&state=all&per_page=1"],
        cwd=root,
    )
    if out is None:
        return None
    try:
        data = json.loads(out)
    except (json.JSONDecodeError, ValueError):
        return None
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        return None
    item = data[0]
    number = item.get("number")
    raw_state = str(item.get("state") or "").lower()
    if (
        not isinstance(number, int)
        or isinstance(number, bool)
        or raw_state
        not in {
            "open",
            "closed",
        }
    ):
        return None
    merged_at = str(item.get("merged_at") or "")
    state = "merged" if raw_state == "closed" and merged_at else raw_state
    if state != "open" and _rest_open_pr(root, slug, branch) is True:
        # The newest PR for this head is spent, but an older one is still open (a second
        # PR from the same branch to another base): the branch is not shown to be spent.
        return None
    merged_by = _login(item.get("merged_by"))
    if state == "merged" and not merged_by:
        detail = _gh(["api", f"repos/{slug}/pulls/{number}"], cwd=root)
        try:
            parsed = json.loads(detail) if detail is not None else None
        except (json.JSONDecodeError, ValueError):
            parsed = None
        if isinstance(parsed, dict):
            merged_by = _login(parsed.get("merged_by"))
    return {
        "number": number,
        "state": state,
        "merged_at": merged_at,
        "merged_by": merged_by,
        "closed_at": str(item.get("closed_at") or ""),
    }


__all__ = ["PROBE_TIMEOUT_S", "open_pr_for_branch", "pr_state_for_branch", "repo_slug"]
