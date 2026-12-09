#!/usr/bin/env python3
"""A campaign stacked on an open pull request (lane P2-C, ledger H3, #1485).

A campaign may declare the base it is written against as an open PR head,
either in its source (``targets[].base_ref``: ``pull/<N>/head`` or a commit
id) or on the command line (``STACK_ON=<N>``). This module turns that
declaration into one exact commit and the PR head branch publication must
target, records it, and re-checks it at publish time.

Read-only against GitHub: the only remote calls are REST GETs of the declared
pull request (``gh api repos/<o>/<r>/pulls/<n>``). It never pushes, opens,
edits or merges anything; publication stays the governance SSOT ``make pr``
(campaign_publish.py).
"""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

STACK_SCHEMA = "l9.program-execution.stack-base.v1"
STACK_RECORD = Path("runtime") / "STACK_BASE.json"
PULL_HEAD = re.compile(r"pull/([1-9][0-9]*)/head")
COMMIT = re.compile(r"[0-9a-f]{7,40}")
#: The compile schema owns the ``targets[].base_ref`` grammar (PE-COMPILER,
#: FACTORY-RELIABILITY-01): intake reads its pattern so a spelling intake accepts
#: is never one compile rejects, and the reverse.
CAMPAIGN_SOURCE_SCHEMA = (
    Path(__file__).resolve().parents[1]
    / "core"
    / "shared"
    / "schemas"
    / "campaign-source.schema.json"
)
STACK_ON_VALUE = re.compile(r"#?([1-9][0-9]*)")
GH_TIMEOUT_S = 60
GIT_TIMEOUT_S = 120
#: Sentinels that declare no expected_revision (compile_campaign_source keeps the same set).
UNDECLARED_EXPECTED_REVISIONS = frozenset({"", "UNKNOWN", "collect_at_admission"})

#: ``(repository, pull number) -> pull request JSON``; injected by tests.
PullReader = Callable[[str, int], Mapping[str, Any]]
#: ``(repository) -> open pull requests JSON``; injected by tests.
OpenPullsReader = Callable[[str], list[Mapping[str, Any]]]


class StackError(RuntimeError):
    """The declared stack base cannot be used; nothing was published."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


def _now() -> str:
    return datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# -- the declaration ----------------------------------------------------------


def base_ref_pattern() -> str:
    """The ``targets[].base_ref`` pattern of the campaign-source schema, verbatim."""
    schema = json.loads(CAMPAIGN_SOURCE_SCHEMA.read_text(encoding="utf-8"))
    return str(schema["properties"]["targets"]["items"]["properties"]["base_ref"]["pattern"])


def parse_stack_on(value: str | int | None) -> int | None:
    """``STACK_ON=<pr>`` (``123`` or ``#123``) as a pull number; blank means none."""
    text = str(value if value is not None else "").strip()
    if not text:
        return None
    match = STACK_ON_VALUE.fullmatch(text)
    if not match:
        raise StackError("STACK_ON_INVALID", f"STACK_ON={text!r} is not a pull request number")
    return int(match.group(1))


def declared_stack(
    document: Mapping[str, Any], stack_on: str | int | None = None
) -> dict[str, Any] | None:
    """The one stack base the campaign declares, or None when it is not stacked.

    ``targets[].base_ref`` and ``STACK_ON`` are two spellings of the same
    declaration. Both may be given only when they name the same base. A
    campaign with several targets must say which target stacks (base_ref);
    ``STACK_ON`` alone is refused there as ambiguous.
    """
    number = parse_stack_on(stack_on)
    targets = [item for item in document.get("targets") or [] if isinstance(item, Mapping)]
    declared: list[dict[str, Any]] = []
    grammar = re.compile(base_ref_pattern())
    for target in targets:
        raw = target.get("base_ref")
        if raw is None or raw == "":
            continue
        # Verbatim, as the schema reads it (jsonschema applies `pattern` with
        # re.search): no strip, no lower-casing, no stringified YAML integer.
        if not isinstance(raw, str) or not grammar.search(raw):
            raise StackError(
                "BASE_REF_INVALID",
                f"target {target.get('id')}: base_ref {raw!r} is neither pull/<N>/head nor a "
                "lower-case commit id spelled exactly (quote an all-digit commit id)",
            )
        kind = "pull" if PULL_HEAD.fullmatch(raw) else "commit"
        declared.append(
            {
                "target_id": str(target.get("id") or ""),
                "repository_id": str(target.get("repository_id") or ""),
                "expected_revision": str(target.get("expected_revision") or "").strip(),
                "declared": raw,
                "kind": kind,
                "source": "base_ref",
            }
        )
    if len(declared) > 1:
        raise StackError(
            "STACK_BASE_AMBIGUOUS",
            "more than one target declares base_ref; a campaign stacks on one pull request",
        )
    if number is not None:
        if declared:
            mine = declared[0]
            if mine["kind"] != "pull" or mine["declared"] != f"pull/{number}/head":
                raise StackError(
                    "STACK_BASE_CONFLICT",
                    f"STACK_ON={number} disagrees with base_ref {mine['declared']!r} of target "
                    f"{mine['target_id']}",
                )
            mine["source"] = "base_ref+STACK_ON"
            return mine
        if len(targets) != 1:
            raise StackError(
                "STACK_BASE_AMBIGUOUS",
                f"STACK_ON={number} with {len(targets)} targets: declare base_ref on the target "
                "that stacks",
            )
        target = targets[0]
        return {
            "target_id": str(target.get("id") or ""),
            "repository_id": str(target.get("repository_id") or ""),
            "expected_revision": str(target.get("expected_revision") or "").strip(),
            "declared": f"pull/{number}/head",
            "kind": "pull",
            "source": "STACK_ON",
        }
    return declared[0] if declared else None


# -- GitHub reads (REST GET only) ---------------------------------------------


def _gh_get(path: str) -> Any:
    completed = subprocess.run(  # noqa: S603 - fixed argv, read-only REST GET
        ["gh", "api", "--method", "GET", path],
        capture_output=True,
        text=True,
        timeout=GH_TIMEOUT_S,
        check=False,
    )
    if completed.returncode != 0:
        raise StackError(
            "STACK_BASE_UNREADABLE",
            f"gh api GET {path} failed: {(completed.stderr or completed.stdout).strip()[:500]}",
        )
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise StackError("STACK_BASE_UNREADABLE", f"gh api GET {path}: {exc}") from exc


def read_pull(repository: str, number: int) -> Mapping[str, Any]:
    value = _gh_get(f"repos/{repository}/pulls/{number}")
    if not isinstance(value, Mapping):
        raise StackError("STACK_BASE_UNREADABLE", f"{repository}#{number} is not an object")
    return value


def read_open_pulls(repository: str) -> list[Mapping[str, Any]]:
    value = _gh_get(f"repos/{repository}/pulls?state=open&per_page=100")
    if not isinstance(value, list):
        raise StackError("STACK_BASE_UNREADABLE", f"{repository} open pulls is not a list")
    return [item for item in value if isinstance(item, Mapping)]


def _pull_base(repository: str, pull: Mapping[str, Any], number: int) -> dict[str, Any]:
    head = pull.get("head") if isinstance(pull.get("head"), Mapping) else {}
    head_repo = head.get("repo") if isinstance(head.get("repo"), Mapping) else {}
    if str(pull.get("state") or "") != "open":
        raise StackError(
            "STACK_BASE_NOT_OPEN", f"{repository}#{number} is {pull.get('state')!r}, not open"
        )
    full_name = str(head_repo.get("full_name") or "")
    if full_name.lower() != repository.lower():
        raise StackError(
            "STACK_BASE_FOREIGN",
            f"{repository}#{number} head lives in {full_name or 'an unknown repository'}; "
            "a campaign publishes only to a branch of its own repository",
        )
    sha = str(head.get("sha") or "").lower()
    ref = str(head.get("ref") or "")
    if not COMMIT.fullmatch(sha) or len(sha) != 40 or not ref:
        raise StackError(
            "STACK_BASE_UNREADABLE", f"{repository}#{number} names no head sha and branch"
        )
    return {"pull_request": number, "head_ref": ref, "base_sha": sha}


def resolve_stack(
    declaration: Mapping[str, Any],
    *,
    read_pull_request: PullReader | None = None,
    read_open_pull_requests: OpenPullsReader | None = None,
) -> dict[str, Any]:
    """The declared base as an exact commit and the PR head branch publication targets.

    ``pull/<N>/head`` resolves to that open PR's current head. A commit id
    must be the current head of exactly one open PR of the same repository:
    publication goes to a PR branch, and a bare commit names none.
    """
    repository = str(declaration.get("repository_id") or "").strip()
    if not repository or "/" not in repository:
        raise StackError(
            "STACK_BASE_UNRESOLVED",
            f"target {declaration.get('target_id')} names no owner/repository to stack in",
        )
    reader = read_pull_request or read_pull
    if declaration.get("kind") == "pull":
        match = PULL_HEAD.fullmatch(str(declaration.get("declared") or ""))
        if not match:
            raise StackError("BASE_REF_INVALID", f"{declaration.get('declared')!r}")
        number = int(match.group(1))
        resolved = _pull_base(repository, reader(repository, number), number)
    else:
        commit = str(declaration.get("declared") or "").lower()
        lister = read_open_pull_requests or read_open_pulls
        matches = [
            pull
            for pull in lister(repository)
            if str((pull.get("head") or {}).get("sha") or "").lower().startswith(commit)
        ]
        if len(matches) != 1:
            raise StackError(
                "STACK_BASE_NOT_A_PR_HEAD",
                f"base_ref {commit} is the head of {len(matches)} open pull requests of "
                f"{repository}; a stack base must be one open PR's head",
            )
        number = int(matches[0].get("number") or 0)
        resolved = _pull_base(repository, matches[0], number)
    return {
        "schema": STACK_SCHEMA,
        "repository": repository,
        "target_id": str(declaration.get("target_id") or ""),
        "declared": str(declaration.get("declared") or ""),
        "declared_by": str(declaration.get("source") or ""),
        **resolved,
        "resolved_at": _now(),
    }


# -- the host-resolved record (PE-STACK-BASE-HOST) -----------------------------

#: The stack base the host resolved, passed into the PEC container as JSON. The
#: container holds no GitHub credential, so it never resolves the base itself.
HOST_RECORD_ENV = "PEC_STACK_BASE"


def host_resolver(raw: str) -> Callable[[Mapping[str, Any]], dict[str, Any]]:
    """A resolver that answers from the host's record instead of GitHub.

    The record is accepted only for the declaration it was resolved for: the
    same repository and the same declared base. Anything else -- a malformed
    record, or one made for another base -- fails closed rather than binding
    the campaign to a commit it did not declare.
    """
    try:
        record = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise StackError(
            "STACK_BASE_HOST_RECORD_INVALID", f"{HOST_RECORD_ENV} is not JSON: {exc}"
        ) from exc
    sha = str(record.get("base_sha") or "") if isinstance(record, dict) else ""
    if (
        not isinstance(record, dict)
        or record.get("schema") != STACK_SCHEMA
        or not COMMIT.fullmatch(sha)
        or len(sha) != 40
        or not record.get("head_ref")
        or not record.get("pull_request")
        or not record.get("repository")
        or not record.get("declared")
    ):
        raise StackError(
            "STACK_BASE_HOST_RECORD_INVALID", f"{HOST_RECORD_ENV} is not a {STACK_SCHEMA} record"
        )

    def resolve(declaration: Mapping[str, Any]) -> dict[str, Any]:
        repository = str(declaration.get("repository_id") or "")
        declared = str(declaration.get("declared") or "")
        if repository.lower() != str(record["repository"]).lower() or declared != str(
            record["declared"]
        ):
            raise StackError(
                "STACK_BASE_HOST_MISMATCH",
                f"the host resolved {record['repository']} {record['declared']}, but the "
                f"campaign declares {repository or '<no repository>'} {declared or '<nothing>'}",
            )
        return {**dict(record), "resolved_via": "host"}

    return resolve


def verify_host_record(target: Path, record: Mapping[str, Any]) -> None:
    """Prove, without GitHub's API, that a host record is still the PR's head.

    The container cannot re-read the pull request, but git serves it: the
    pull request's head ref (``refs/pull/<N>/head``) and its head branch must
    both name the record's ``base_sha``. A record whose commit was swapped,
    or that the pull request has since moved past, is STALE; an origin that
    cannot be read leaves the record UNVERIFIED. Both refuse the bind.
    """
    sha = str(record.get("base_sha") or "").lower()
    number = int(record.get("pull_request") or 0)
    branch = str(record.get("head_ref") or "")
    refs = [f"refs/pull/{number}/head", f"refs/heads/{branch}"]
    listed = subprocess.run(  # noqa: S603 - fixed argv, read-only
        ["git", "-C", str(target), "ls-remote", "origin", *refs],
        capture_output=True,
        text=True,
        timeout=GIT_TIMEOUT_S,
        check=False,
    )
    if listed.returncode != 0:
        raise StackError(
            "STACK_BASE_HOST_UNVERIFIED",
            f"cannot read {', '.join(refs)} from origin of {target}: "
            f"{(listed.stderr or listed.stdout).strip()[:300]}",
        )
    seen: dict[str, str] = {}
    for line in listed.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2:
            seen[parts[1]] = parts[0].lower()
    for ref in refs:
        if seen.get(ref) != sha:
            raise StackError(
                "STACK_BASE_HOST_STALE",
                f"the host resolved #{number} ({branch}) to {sha}, but origin's {ref} is "
                f"{seen.get(ref) or 'absent'}; the record is substituted or the pull request "
                "has moved since it was resolved",
            )


def host_stack_on(raw: str) -> str | None:
    """The ``STACK_ON`` the host resolved, when ``STACK_ON`` (not base_ref) declared it."""
    try:
        record = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return None
    if not isinstance(record, dict) or "STACK_ON" not in str(record.get("declared_by") or ""):
        return None
    return str(record.get("pull_request") or "") or None


# -- agreement with expected_revision -----------------------------------------


def expected_revision_disagreement(
    declaration: Mapping[str, Any], resolved: Mapping[str, Any]
) -> str | None:
    """A refusal naming both commits when the declared expected_revision is not the base."""
    expected = str(declaration.get("expected_revision") or "").strip().lower()
    if expected in {value.lower() for value in UNDECLARED_EXPECTED_REVISIONS}:
        return None
    base = str(resolved.get("base_sha") or "").lower()
    if base.startswith(expected):
        return None
    return (
        f"target {declaration.get('target_id')}: expected_revision {expected} disagrees with "
        f"the declared stack base {resolved.get('declared')} = {base} "
        f"({resolved.get('repository')}#{resolved.get('pull_request')}). The run would isolate "
        "and bind evidence at the stack base, not at the revision the campaign names. Declare "
        "the base's commit, or UNKNOWN"
    )


def require_agreement(declaration: Mapping[str, Any], resolved: Mapping[str, Any]) -> None:
    problem = expected_revision_disagreement(declaration, resolved)
    if problem:
        raise StackError("EXPECTED_REVISION_DISAGREES_WITH_STACK_BASE", problem)


# -- the record ---------------------------------------------------------------


def write_record(pec_workspace: Path, resolved: Mapping[str, Any]) -> Path:
    path = pec_workspace / STACK_RECORD
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(resolved), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read_record(pec_workspace: Path) -> dict[str, Any] | None:
    """The recorded stack base, None when the campaign is not stacked; malformed fails closed."""
    path = pec_workspace / STACK_RECORD
    if not path.exists():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StackError("STACK_RECORD_UNREADABLE", f"{path}: {exc}") from exc
    if (
        not isinstance(value, dict)
        or value.get("schema") != STACK_SCHEMA
        or not COMMIT.fullmatch(str(value.get("base_sha") or ""))
        or not value.get("head_ref")
        or not value.get("pull_request")
    ):
        raise StackError("STACK_RECORD_UNREADABLE", f"{path} is not a {STACK_SCHEMA} record")
    return value


def refresh_for_publication(
    recorded: Mapping[str, Any], *, read_pull_request: PullReader | None = None
) -> dict[str, Any]:
    """Re-read the recorded PR at publish time: still open, same branch, its current head."""
    repository = str(recorded.get("repository") or "")
    number = int(recorded.get("pull_request") or 0)
    current = _pull_base(repository, (read_pull_request or read_pull)(repository, number), number)
    if current["head_ref"] != recorded.get("head_ref"):
        raise StackError(
            "STACK_BASE_MOVED_BRANCH",
            f"{repository}#{number} head branch is now {current['head_ref']}, recorded "
            f"{recorded.get('head_ref')}",
        )
    return {**dict(recorded), "current_head_sha": current["base_sha"]}


def bind_checkout(target: Path, resolved: Mapping[str, Any]) -> str:
    """Fetch the stack base into the target clone and check it out; return its commit.

    The run isolates, measures admission evidence and starts ``campaign/<id>``
    at this commit, so evidence is bound to the base the campaign declared.
    """
    ref = str(resolved["head_ref"])
    sha = str(resolved["base_sha"])

    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603 - fixed argv
            ["git", "-C", str(target), *args],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_S,
            check=False,
        )

    git("fetch", "origin", f"+refs/heads/{ref}:refs/remotes/origin/{ref}")
    held = git("rev-parse", "--verify", f"{sha}^{{commit}}")
    if held.returncode != 0:
        raise StackError(
            "STACK_BASE_UNFETCHABLE",
            f"{target} does not hold the stack base {sha} ({ref}) after fetching origin",
        )
    checked = git("checkout", "--detach", sha)
    if checked.returncode != 0:
        raise StackError(
            "STACK_BASE_UNBOUND",
            f"cannot check out {sha} in {target}: {(checked.stderr or checked.stdout).strip()}",
        )
    return held.stdout.strip()
