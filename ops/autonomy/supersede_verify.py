"""SUPERSEDE-VERIFY: may a later AUDIT PASS clear an earlier FAIL at the same head?

``merge_policy._supersede_finding`` refused every supersede of a FAIL because the
``Auditor:`` line and the ``Grant:`` decision id are self-declared (CTO ruling CA-D17).
This module is the verifier it waited for. A later PASS supersedes an earlier FAIL only
when all four hold:

(a) the same registered auditor posted both: the ``Auditor:`` session is an ``auditors[]``
    entry of a campaign's ``cto-grants.json`` as committed at the governance repository's
    *verified* main (the tip the remote itself publishes, equal to REST ``commits/main``;
    never the local ``origin/main`` ref, which a session can move: C4 / #1799), and the
    commit that added it is not the auditor's own;
(b) it names the live head;
(c) it was posted after the FAIL (GitHub ``created_at``, strictly later);
(d) its ``Grant:`` decision is a recorded decision in the CTO ledger
    (``l9.cto-decisions/v1``) whose ``supersede_target`` names exactly this FAIL (repo,
    PR and FAIL comment id), that was answered with that target's ``clearing_option``, and
    no later than the superseding verdict was posted.

Anything unverified keeps refusing: an unreadable registry, an unverifiable main, an
unparseable time, a missing ledger entry. The verifier only answers; it grants nothing.
"""

from __future__ import annotations

import contextvars
import json
import os
import re
import shlex
import subprocess
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

#: A verifier returns None when the supersede is verified, else why it is not.
Reason = str | None

#: The verifier for the CLI call in progress (``cto_campaign.py`` sets it once per run, so
#: ``ready_check``'s own parameters stay unchanged; test_cto_fix_first pins them). None: no
#: verifier, so every supersede of a FAIL keeps refusing.
ACTIVE: contextvars.ContextVar[Callable[..., Reason] | None] = contextvars.ContextVar(
    "SUPERSEDE_VERIFIER", default=None
)

_GRANTS_FILE = "cto-grants.json"
_AUDITOR_TRAILER = "L9-Session-Role: auditor"
_SESSION_TRAILER = "Claude-Session:"
_COMMIT_ID = re.compile(r"[0-9a-f]{40,64}")


def _git(root: Path, *args: str, timeout: float = 20.0) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, timeout=timeout, check=False
    )


def verified_main(root: Path, remote: str = "origin") -> str | None:
    """The governance remote's own main tip, verified against REST, or None (fail closed).

    Uses ``first_publication_gate.verified_remote_main`` when it exists (#1799); otherwise
    the same two reads: the tip the remote publishes (``_remote_branch_rev``, which also
    fetches its objects without writing a ref) and, for a GitHub remote, REST
    ``commits/main``, which must agree."""
    try:
        import first_publication_gate as fpg  # noqa: PLC0415
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy import first_publication_gate as fpg  # noqa: PLC0415
    # nosemgrep: l9.baseline.python.broad-except -- unverifiable main: nothing
    try:
        shared = getattr(fpg, "verified_remote_main", None)
        if callable(shared):
            sha = shared(root, remote)
            return sha if isinstance(sha, str) and sha else None
        sha = fpg._remote_branch_rev(root, remote, "main")
        if not sha:
            return None
        try:
            from open_pr_probe import repo_slug  # noqa: PLC0415
        except ImportError:  # pragma: no cover - package import
            from ops.autonomy.open_pr_probe import repo_slug  # noqa: PLC0415
        slug = repo_slug(root, remote)
        if slug is None:
            return None
        published = fpg._rest_json([f"repos/{slug}/commits/main"], cwd=root)
        if not isinstance(published, dict) or published.get("sha") != sha:
            return None
        return sha
    except Exception:  # noqa: BLE001 - an unverifiable main verifies nothing
        return None


#: ``git log --format`` for :func:`adding_commit_messages`: each commit's id and message.
ADDING_COMMITS_FORMAT = "%H%n%B%x00"


def adding_commit_messages(
    root: Path, log: bytes, run: Callable[[list[str]], subprocess.CompletedProcess[bytes]]
) -> tuple[list[str], Reason]:
    """(messages, None) of the commits in ``log``, or ([], why their authors are unknown).

    ``log`` is ``git log --format=ADDING_COMMITS_FORMAT`` output; ``run`` runs git in
    ``root``. The one rule for both readers of an auditor's registration: in a shallow clone
    git shows the oldest commit it has as the one that added everything, so a commit at that
    edge says nothing about who really added the auditor. Its message is never judged."""
    ids: set[str] = set()
    messages: list[str] = []
    for record in log.decode("utf-8", "replace").split("\x00"):
        if not record.strip():
            continue
        commit, _, message = record.strip().partition("\n")
        if _COMMIT_ID.fullmatch(commit) is None:
            return [], f"the history of {root} cannot be read"
        ids.add(commit)
        messages.append(message.strip())
    named = run(["rev-parse", "--git-path", "shallow"])
    name = os.fsdecode(named.stdout).rstrip("\n")
    if named.returncode != 0 or not name:
        return [], f"whether {root} is a shallow clone cannot be read"
    try:
        edges = set((root / name).read_text(encoding="ascii").split())
    except FileNotFoundError:
        edges = set()  # git keeps the file only while history is missing
    except (OSError, UnicodeDecodeError) as exc:
        return [], f"whether {root} is a shallow clone cannot be read ({exc})"
    if ids & edges:
        return [], (
            f"{root} is a shallow clone without the commit that registered it, so who did "
            "that is unknown; fetch the missing history, then retry: "
            f"git -C {shlex.quote(str(root))} fetch --unshallow origin main"
        )
    return [message for message in messages if message], None


class RegisteredSessions(set[str]):
    """Registered auditor sessions; ``refused`` says why an entry was not counted."""

    def __init__(self) -> None:
        super().__init__()
        self.refused: dict[str, str] = {}


def _self_registered(root: Path, sha: str, rel: str, session: str) -> Reason:
    """Why ``session``'s entry in ``rel`` at ``sha`` does not count, or None when it does.

    A commit that added it is the auditor's own (an auditor never registers itself), or
    that cannot be read."""
    done = _git(root, "log", f"--format={ADDING_COMMITS_FORMAT}", f"-S{session}", sha, "--", rel)
    unread = f"the commit that registered it cannot be read in {root}"
    if done.returncode != 0:
        return unread
    bodies, unknown = adding_commit_messages(root, done.stdout, lambda args: _git(root, *args))
    if unknown is not None or not bodies:
        return unknown or unread
    for body in bodies:
        if _AUDITOR_TRAILER in body:
            return "an auditor's own commit registered it"
        for line in body.splitlines():
            if line.startswith(_SESSION_TRAILER):
                named = line[len(_SESSION_TRAILER) :].strip().rstrip("/").rsplit("/", 1)[-1]
                if named == session:
                    return "it registered itself"
    return None


def registered_auditor_sessions(root: Path, sha: str) -> RegisteredSessions | None:
    """Auditor sessions registered in any campaign's ``cto-grants.json`` at ``sha``.

    None when the tree cannot be listed. A malformed grant document names no auditor, nor
    does a self-registered entry or one whose adding commit is unknown (``refused``)."""
    try:
        import coding_agent_binding_gate as gate  # noqa: PLC0415
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy import coding_agent_binding_gate as gate  # noqa: PLC0415
    listing = _git(root, "ls-tree", "-r", "--name-only", sha, "--", "docs/campaigns")
    if listing.returncode != 0:
        return None
    sessions = RegisteredSessions()
    for rel in listing.stdout.decode("utf-8", "replace").splitlines():
        parts = rel.split("/")
        if len(parts) != 4 or parts[3] != _GRANTS_FILE:
            continue
        shown = _git(root, "show", f"{sha}:{rel}")
        try:
            document = json.loads(shown.stdout.decode("utf-8")) if shown.returncode == 0 else None
        except ValueError:
            continue
        if not gate._valid_grant_document(document, parts[2]):
            continue
        for entry in document.get("auditors", []):
            session = entry["session"]
            reason = _self_registered(root, sha, rel, session)
            if reason is None:
                sessions.add(session)
            else:
                sessions.refused[session] = reason
    return sessions


def _time(value: str | None) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


class SupersedeVerifier:
    """Answers (a)-(d) for one supersede of a FAIL; None = verified, else the reason."""

    def __init__(
        self,
        registered: Callable[[], set[str] | None],
        decisions: Callable[[], Iterable[Mapping[str, Any]]],
    ) -> None:
        self._registered = registered
        self._decisions = decisions
        self._cache: set[str] | None = None
        self._read = False

    @classmethod
    def for_governance(
        cls, governance_root: Path, decisions: Callable[[], Iterable[Mapping[str, Any]]]
    ) -> SupersedeVerifier:
        def registered() -> set[str] | None:
            sha = verified_main(governance_root)
            return registered_auditor_sessions(governance_root, sha) if sha else None

        return cls(registered, decisions)

    def _registry(self) -> set[str] | None:
        if not self._read:
            # nosemgrep: l9.baseline.python.broad-except -- unreadable registry: no one
            try:
                self._cache = self._registered()
            except Exception:  # noqa: BLE001 - an unreadable registry registers no one
                self._cache = None
            self._read = True
        return self._cache

    def __call__(
        self, repo: str, pr: int, head_sha: str, superseding: Any, superseded: Any
    ) -> Reason:
        # (b) the live head, for both verdicts
        if superseding.head_sha != head_sha or superseded.head_sha != head_sha:
            return f"the supersede is not at the live head {head_sha}"
        # (a) one registered auditor posted both
        if superseding.auditor != superseded.auditor:
            return (
                f"auditor {superseding.auditor!r} supersedes a FAIL by "
                f"{superseded.auditor!r}; only the same auditor may"
            )
        registry = self._registry()
        if registry is None:
            return (
                "the auditor registry at the governance repository's verified main cannot "
                "be read, so the auditor identity is undeterminable"
            )
        if superseding.auditor not in registry:
            why = getattr(registry, "refused", {}).get(superseding.auditor)
            return (
                f"{superseding.auditor!r} is not an auditor registered in any campaign's "
                "cto-grants.json at the verified main" + (f": {why}" if why else "")
            )
        # (c) posted after the FAIL
        posted, failed = _time(superseding.issued_at), _time(superseded.issued_at)
        if posted is None or failed is None:
            return "a verdict's posting time cannot be read"
        if posted <= failed:
            return (
                f"comment {superseding.comment_id} was posted at {superseding.issued_at}, "
                f"not after the FAIL ({superseded.issued_at})"
            )
        # (d) the grant names a recorded, answered decision that predates the verdict
        grant = getattr(superseding, "grant", None)
        if grant is None:
            return "the superseding verdict carries no Grant line"
        try:
            ledger = list(self._decisions())
        except Exception as exc:  # noqa: BLE001 - an unreadable ledger records nothing
            return f"the CTO decisions ledger cannot be read ({exc})"
        decision = next((d for d in ledger if d.get("id") == grant.decision), None)
        if decision is None:
            return f"grant {grant.decision} is not a recorded decision"
        if decision.get("state") != "answered" or not str(decision.get("answer") or "").strip():
            return f"decision {grant.decision} is {decision.get('state')!r}, not answered"
        # The decision must be about this FAIL, and answered with the option that clears it.
        target = decision.get("supersede_target")
        if not isinstance(target, Mapping):
            return (
                f"decision {grant.decision} names no supersede_target, so it clears no FAIL "
                "(record it with decide ask --supersede-repo/--supersede-pr/"
                "--supersede-fail-comment/--clearing-option)"
            )
        if (
            str(target.get("repo") or "").lower() != str(superseded.repo).lower()
            or target.get("pr") != superseded.pr
            or target.get("fail_comment") != superseded.comment_id
        ):
            return (
                f"decision {grant.decision} is about {target.get('repo')}#{target.get('pr')} "
                f"FAIL comment {target.get('fail_comment')}, not "
                f"{superseded.repo}#{superseded.pr} FAIL comment {superseded.comment_id}"
            )
        if decision.get("answer") != target.get("clearing_option"):
            return (
                f"decision {grant.decision} was answered {decision.get('answer')!r}, not its "
                f"clearing option {target.get('clearing_option')!r}"
            )
        answered = _time(decision.get("answered_at"))
        if answered is None or answered > posted:
            return (
                f"decision {grant.decision} was answered at {decision.get('answered_at')}, "
                f"not before comment {superseding.comment_id}"
            )
        return None
