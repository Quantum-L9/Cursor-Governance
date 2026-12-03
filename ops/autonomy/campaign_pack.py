#!/usr/bin/env python3
"""Campaign pack publication: a lane spec counts only once it is on origin (lane G27).

A campaign's lane specs, decisions and proofs must not live only in a transcript, a
scratchpad or a ``.l9/`` working file, where nothing can audit or validate against them
(operator ruling 2026-12-01; L9-PROV-001, L9-COORD-001, CANONICAL_LAW §5). This module
answers one question: is this spec published, and at which commit?

``resolve(spec_path, workspace=..., client=...)`` returns a ``PackSpec`` (repository, path
and the commit at which it exists on origin) or ``Unpublished`` with a machine reason.
Published means all of:

* the file is tracked and unmodified in the local checkout (no uncommitted or untracked
  content: what is cited is exactly what is committed);
* the cited commit is the last commit on ``HEAD`` that touched the file;
* GitHub has that commit and the path at it, so it was pushed (to any branch: under
  SPEC-IN-PR the spec travels in the lane's own pull request).

``check(repo, path, commit, client)`` verifies a cited ``<owner>/<repo>:<path>@<sha>`` the
same way without a local checkout; ``parse_ref`` reads that citation form.

The local git runner and the origin client are injectable, so tests need no network. The
default origin client reads GitHub REST through ``gh api`` (never GraphQL). Anything that
cannot be read is ``UNPUBLISHED`` with ``ORIGIN_UNREADABLE``: unknown is never published.
This module reads only; it pushes, publishes and merges nothing.
"""

from __future__ import annotations

import json
import posixpath
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import quote

PUBLISHED = "PUBLISHED"
UNPUBLISHED = "UNPUBLISHED"

#: Why a spec is not published (``Unpublished.reason``).
NOT_A_CHECKOUT = "NOT_A_CHECKOUT"
SPEC_MISSING = "SPEC_MISSING"
SPEC_OUTSIDE_CHECKOUT = "SPEC_OUTSIDE_CHECKOUT"
SPEC_UNTRACKED = "SPEC_UNTRACKED"
SPEC_MODIFIED = "SPEC_MODIFIED"
SPEC_NOT_PUSHED = "SPEC_NOT_PUSHED"
SPEC_NOT_AT_COMMIT = "SPEC_NOT_AT_COMMIT"
SPEC_REF_MALFORMED = "SPEC_REF_MALFORMED"
REPO_UNKNOWN = "REPO_UNKNOWN"
ORIGIN_UNREADABLE = "ORIGIN_UNREADABLE"

_REPO = r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"
_FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
_REPO_RE = re.compile(rf"^{_REPO}$")
#: ``<owner>/<repo>:<path>@<40-hex sha>``
_REF = re.compile(rf"^(?P<repo>{_REPO}):(?P<path>[^@\s]+)@(?P<sha>[0-9a-f]{{40}})$")
#: The last two path segments of a remote URL name the repository.
_REMOTE_REPO = re.compile(r"(?P<owner>[A-Za-z0-9_.-]+)/(?P<name>[A-Za-z0-9_.-]+?)(?:\.git)?/?$")


@dataclass(frozen=True)
class PackSpec:
    """A spec published on origin: ``repo:path@commit``."""

    repo: str
    path: str
    commit: str
    status: str = PUBLISHED

    @property
    def ref(self) -> str:
        return f"{self.repo}:{self.path}@{self.commit}"

    def to_dict(self) -> dict[str, str]:
        return {"repo": self.repo, "path": self.path, "commit": self.commit}


@dataclass(frozen=True)
class Unpublished:
    """Why a spec does not count as published."""

    path: str
    reason: str
    detail: str
    status: str = UNPUBLISHED

    def to_dict(self) -> dict[str, str]:
        return {
            "status": self.status,
            "path": self.path,
            "reason": self.reason,
            "detail": self.detail,
        }


class OriginClient(Protocol):
    """What origin holds. ``False`` means absent; an exception means unreadable."""

    def has_commit(self, repo: str, sha: str) -> bool: ...

    def has_path(self, repo: str, path: str, sha: str) -> bool: ...


#: ``(cwd, git args) -> (returncode, stdout)``
GitRunner = Callable[[Path, list[str]], tuple[int, str]]


def _git(cwd: Path, args: list[str]) -> tuple[int, str]:
    done = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False, timeout=60
    )
    return done.returncode, done.stdout


def parse_ref(text: str) -> tuple[str, str, str] | None:
    """``(repo, path, sha)`` from ``<owner>/<repo>:<path>@<40-hex sha>``, or None."""
    match = _REF.match(text.strip())
    if not match:
        return None
    path = match.group("path")
    if not _clean_relative(path):
        return None
    return match.group("repo"), path, match.group("sha")


def _clean_relative(path: str) -> bool:
    normalized = posixpath.normpath(path)
    return not (
        path.startswith("/")
        or normalized == ".."
        or normalized.startswith("../")
        or normalized != path
    )


def origin_repo(root: Path, git: GitRunner = _git) -> str | None:
    """``owner/name`` of the checkout's ``origin`` remote, or None."""
    code, out = git(root, ["remote", "get-url", "origin"])
    match = _REMOTE_REPO.search(out.strip()) if code == 0 else None
    return f"{match.group('owner')}/{match.group('name')}" if match else None


def check(repo: str, path: str, commit: str, client: OriginClient) -> PackSpec | Unpublished:
    """Whether origin holds ``repo``'s ``path`` at ``commit``."""
    if not _REPO_RE.match(repo) or not _FULL_SHA.match(commit) or not _clean_relative(path):
        return Unpublished(
            path, SPEC_REF_MALFORMED, f"{repo}:{path}@{commit} is not <owner>/<repo>:<path>@<sha>"
        )
    try:
        if not client.has_commit(repo, commit):
            return Unpublished(path, SPEC_NOT_PUSHED, f"{repo} has no commit {commit} on origin")
        if not client.has_path(repo, path, commit):
            return Unpublished(path, SPEC_NOT_AT_COMMIT, f"{repo}@{commit} has no {path}")
    except Exception as exc:  # noqa: BLE001 - unreadable origin is never published
        return Unpublished(path, ORIGIN_UNREADABLE, f"cannot read {repo} on origin: {exc}")
    return PackSpec(repo, path, commit)


def resolve(
    spec_path: str | Path,
    *,
    workspace: Path,
    client: OriginClient,
    repo: str | None = None,
    git: GitRunner = _git,
) -> PackSpec | Unpublished:
    """The published ``repo:path@commit`` of a spec in the checkout at ``workspace``."""
    shown = str(spec_path)
    code, top = git(workspace, ["rev-parse", "--show-toplevel"])
    if code != 0 or not top.strip():
        return Unpublished(shown, NOT_A_CHECKOUT, f"{workspace} is not inside a git checkout")
    root = Path(top.strip()).resolve()
    candidate = Path(spec_path)
    absolute = (candidate if candidate.is_absolute() else workspace / candidate).resolve()
    try:
        rel = absolute.relative_to(root).as_posix()
    except ValueError:
        return Unpublished(shown, SPEC_OUTSIDE_CHECKOUT, f"{absolute} is outside {root}")
    if not absolute.is_file():
        return Unpublished(rel, SPEC_MISSING, f"{rel} does not exist in {root}")

    code, _ = git(root, ["ls-files", "--error-unmatch", "--", rel])
    if code != 0:
        return Unpublished(rel, SPEC_UNTRACKED, f"{rel} is not committed")
    code, status = git(root, ["status", "--porcelain", "--", rel])
    if code != 0 or status.strip():
        return Unpublished(rel, SPEC_MODIFIED, f"{rel} has uncommitted changes")
    code, last = git(root, ["log", "-1", "--format=%H", "HEAD", "--", rel])
    commit = last.strip()
    if code != 0 or not _FULL_SHA.match(commit):
        return Unpublished(rel, SPEC_UNTRACKED, f"no commit on HEAD touches {rel}")

    owner = repo or origin_repo(root, git)
    if not owner:
        return Unpublished(rel, REPO_UNKNOWN, f"cannot tell which repository {root} is")
    return check(owner, rel, commit, client)


#: ``gh`` args -> (returncode, stdout, stderr)
GhRunner = Callable[[list[str]], tuple[int, str, str]]


def _gh(args: list[str]) -> tuple[int, str, str]:
    done = subprocess.run(["gh", *args], capture_output=True, text=True, check=False, timeout=60)
    return done.returncode, done.stdout, done.stderr


@dataclass(frozen=True)
class GhRestOrigin:
    """``OriginClient`` over GitHub REST (``gh api``). 404 and 422 mean absent."""

    run: GhRunner = _gh

    def _exists(self, path: str) -> bool:
        code, _out, err = self.run(["api", "--silent", path])
        if code == 0:
            return True
        if "HTTP 404" in err or "HTTP 422" in err:
            return False
        raise RuntimeError(f"gh api {path} failed: {err.strip()[:300]}")

    def has_commit(self, repo: str, sha: str) -> bool:
        return self._exists(f"repos/{repo}/commits/{sha}")

    def has_path(self, repo: str, path: str, sha: str) -> bool:
        """True only when origin's contents payload is a file, never a directory listing."""
        api = f"repos/{repo}/contents/{quote(path)}?ref={sha}"
        code, out, err = self.run(["api", api])
        if code != 0:
            if "HTTP 404" in err or "HTTP 422" in err:
                return False
            raise RuntimeError(f"gh api {api} failed: {err.strip()[:300]}")
        try:
            payload = json.loads(out) if out.strip() else None
        except json.JSONDecodeError:
            return False
        return isinstance(payload, dict) and payload.get("type") == "file"


def describe(result: PackSpec | Unpublished) -> dict[str, Any]:
    """A JSON-ready summary of either outcome."""
    if isinstance(result, PackSpec):
        return {"status": PUBLISHED, **result.to_dict(), "ref": result.ref}
    return result.to_dict()


__all__ = [
    "PUBLISHED",
    "UNPUBLISHED",
    "GhRestOrigin",
    "OriginClient",
    "PackSpec",
    "Unpublished",
    "check",
    "describe",
    "origin_repo",
    "parse_ref",
    "resolve",
]
