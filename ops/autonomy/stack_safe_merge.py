#!/usr/bin/env python3
"""Select a stack-safe merge method and execute it. Never guess --squash.

Squash/rebase of a head that is the base of another open PR orphans the child
and can delete-wins the child's unique files with no conflict. This helper is
the only sanctioned way for l9-pr-remediation to choose a merge method.

A long-lived head -- the default branch, a protected branch, a branch whose
rules forbid deletion, force-push or update, or a long-lived name such as
``Staging`` promoted into ``Production`` -- also merges with a merge commit and
is never deleted, on either transport and whatever ``--keep-branch`` says.
Squashing a promotion splits the two branches' histories (the next promotion
re-lists shipped commits and conflicts on every line touched twice), and
deleting its head removes a branch that is meant to last. When those signals
cannot be read the head is treated as long-lived.

    select --json     machine record (method, children, argv, rest_argv, and
                      the live head plus its authorization status; UNBOUND,
                      not a human step, without --head-sha under a disabled
                      switch; merge_queue / effective_method / direct_argv on
                      a queue-protected base; hidden_stack for a contained head)
    select --print    argv only (default)
    --run --head-sha  execute the merge (does not merge when children exist
                      unless method is merge)

Authorization (CANONICAL_LAW §6.2.13). ``--run`` merges only when a human
authorization covers exactly this repository, PR and current head: a GitHub
record (approval or authorization line), or a grant in the account's grant
file -- written by ``authorize_merge.py`` from a controlling terminal or, as
``--operator-instruction``, from the operator's own recorded prompt. Before
merging it rechecks the PR's current head on GitHub: a head that differs from
``--head-sha``, or no authorization for that head, prints a MERGE_PENDING
record and exits MERGE_PENDING_EXIT without merging. An operator cancellation
("do not merge #n", "cancel the merge of #n") recorded by the host prompt hook
after a grant was issued, or while a GitHub record stands, is MERGE_PENDING
too: the latest instruction wins, and the cancellation is read from the same
account-home receipt store on every run, so it survives a restart. The SHA then travels with
the merge (REST ``sha``, CLI ``--match-head-commit``) so GitHub itself refuses
a head that moves in between. After a merge returns success the helper reads
the pull request back and reports ``MERGED`` with GitHub's merge commit; a
merge GitHub does not confirm exits MERGE_UNVERIFIED_EXIT rather than being
reported as done. GitHub evidence is read from GitHub, not from
``L9_MERGE_REVIEW_FILE``. The grant is read from the invoking account's home as
recorded in the password database, not from ``$HOME`` or
``L9_MERGE_AUTHORIZATION_FILE``: this process's environment belongs to whoever
runs it, and an agent controls that. The human session breakglass
L9_MERGE_AUTHORIZED is honoured by merge_gate's hook, not here, for the same
reason.

Base-branch rules (G34). GitHub does not refuse a merge whose credential can
bypass the base branch's rulesets, so ``--run`` checks them itself, after
authorization and the live-head recheck and before the merge-queue hand-off or
any merge transport. It reads ``GET rules/branches/{base}`` (every applicable
ruleset) and classic protection (``404 Branch not protected`` = none) and
refuses, MERGE_PENDING, a PR that a non-bypassing actor could not merge: head
behind its base under a strict up-to-date policy; a required context (union over
every rule, strict or not) absent, pending, or failed at the bound head, from
check runs and commit statuses (a check run passes on ``success`` or ``skipped``,
``neutral`` does not; a status passes on ``success``);
an unresolved review thread under the thread-resolution rule. Any read those
checks need that fails refuses too ("rules could not be read"). Bypass rights
(``current_user_can_bypass``, bypass actors) are never read, so the answer is
the same for every credential, and there is no override. With
``L9_STACK_PROBE_FILE`` naming the PR, its entry supplies ``branch_rules``,
``classic_protection``, ``mergeable_state``, ``required_statuses`` and
``unresolved_threads`` instead (no ``branch_rules`` = a branch with no rules).
``--queue`` does not run this check. A non-zero merge API result is still
returned, not overridden.

Two execution transports, same order as the probe above it:

  1. REST -- PUT /repos/{owner}/{repo}/pulls/{n}/merge, plus an explicit ref
     delete when the branch is meant to go. This leads because it is the
     transport that survives a session gateway serving only a pinned set of
     GraphQL operations, where the CLI subcommand returns 403.
  2. The `gh pr merge` subcommand -- kept so a surface where the reverse holds
     still gets an answer, and because it deletes the branch in one call.

Widening how a merge can be *executed* does not widen who may execute one.
merge_gate recognises both spellings, so a REST merge is gated exactly like the
CLI one; that recognition shipped with this transport, not after it.

Containment (not only stacking) makes a parent. A PR whose head is contained
in another open PR's head -- that PR merged it in rather than basing on it -- is
also merged with a merge commit: squashing it forces every container to
re-apply the same commits and conflict. Containment is read from the REST
compare API (``compare/{this head}...{that head}`` reports ``ahead`` or
``identical``). An unreadable containment probe selects ``merge``, which is
never wrong.

Dead base. ``--run`` refuses, with a MERGE_PENDING record and the exact
retarget call, a PR whose base is neither the repository default nor a
declared long-lived base (``--long-lived-base`` or a long-lived name) when the
compare API shows that base already contained in the default (``behind`` or
``identical``). Merging there lands the change only on a branch nobody
promotes. An unreadable base is MERGE_PENDING too.

Probe: L9_STACK_PROBE_FILE (tests) or live REST / `gh pr view` / `gh pr list`.
Probe entries may carry ``containers`` (open PRs containing this head),
``base``, ``default_branch`` and ``base_compare`` (the compare status of the
base against the default); an entry without ``base`` reads as based on the
default.

Merge queue (``--queue ITEM...``, ITEM = ``<pr>@<head-sha>``)
--------------------------------------------------------------
When the base branch's rules (``GET repos/{o}/{r}/rules/branches/{base}``) carry
a ``merge_queue`` rule, a direct merge is refused by GitHub, so the set is handed
to the queue instead. Every item must be on that queue-protected base, have
``board=merge`` (pr_board) and authorization for the granted head
(``authorization_status``, the same check ``--run`` uses, so it holds with the
merge-authority switch disabled or strict). Items are enqueued in the order
given -- the caller passes ``merge_order``, bottom-up -- and then ONE watcher
polls the set until each PR is merged, ejected or stopped. A base without the
rule is refused here; ``--run`` keeps today's direct merge unchanged.

The watcher writes a stderr line on each PR state change and a heartbeat every
``QUEUE_HEARTBEAT_SECONDS`` (300; override with
``L9_STACK_SAFE_MERGE_HEARTBEAT_SECONDS``) naming the merge-group ref and
pending/failed check counts. A failed progress read prints ``progress unreadable``
and never changes an outcome. Before enqueue, an earlier
``removed_from_merge_queue`` event is noted (``NOTE #<n> was removed from the
queue...``); a same-head ``conflict`` or ``check_failed`` removal refuses unless
``--requeue N`` is given. Admit-time outcomes carry ``earlier_queue_removal`` and
the campaign alias ``previous_eject``. After a confirmed MERGED, stacked children
are retargeted onto the merged PR's base and recorded as ``children_retargeted``
(not ``retargeted``, which ``--run`` already uses for the merge-commit plan).
``--queue`` refuses a set that lists a container before a PR it contains, and
notes a container that is outside the set so it can follow.

Enqueue transport (CIR-L11): GraphQL ``enqueuePullRequest`` where GraphQL is served; on
a REST-only gateway REST ``PUT pulls/{n}/merge-async`` with ``sha=<granted head>``,
``merge_action=merge_queue`` and ``bypass_rules=false``. A 202 or a 409 (a request already
pending) is not a queue entry: the request is reconciled through ``GET
pulls/{n}/merge-async/{uuid}`` and membership is still read back. A request bound to another
head, or one still pending after reconciliation, is UNBOUND_QUEUE_ENTRY (GitHub documents no
cancel). The REST auto-merge enqueue (``PUT ccr/auto_merge``) is retired; ``DELETE
ccr/auto_merge`` remains the REST withdraw (no documented REST dequeue: UNKNOWN ii below).

Head binding is enforced in this code, not assumed from GitHub:

* An enqueue counts only when the PR is observed in the queue at the granted
  head right after the call. Anything else -- armed auto-merge waiting for
  requirements, an unobservable state -- is disarmed and reported
  MERGE_PENDING. Auto-merge is never left armed.
* While queued, the watcher re-reads the head and re-checks authorization on
  every poll, so a moved head or a cancelled instruction withdraws the entry.
* Every withdrawal -- an enqueue not proven at the granted head, a moved head, a
  revoked authorization, a watcher timeout -- runs ``withdraw``: dequeue
  (GraphQL ``dequeuePullRequest``; on the REST-only gateway
  ``DELETE pulls/{n}/ccr/auto_merge``) and disarm, then re-read. Only an entry
  observably neither queued nor armed is reported MERGE_PENDING. Anything else is
  UNBOUND_QUEUE_ENTRY (exit 5): it is recorded in the account's unbound-entry
  ledger, the rest of the set is not enqueued, and no further enqueue runs for
  that repository until the entry has left the queue.

UNKNOWN, settled empirically by the operator-run check in the X8 pull request:
(i) whether GitHub removes a queued PR when its head is pushed -- the
documented removal reasons (failing merge-group CI, timeout, removal by API or
UI, unresolvable branch protection) do not name a push, and the auto-merge
page says a push by someone with write access leaves auto-merge enabled;
(ii) whether ``DELETE ccr/auto_merge`` dequeues a queued PR; (iii) whether the
REST issue timeline reports ``added_to_merge_queue`` / ``removed_from_merge_queue``
(GitHub documents queue membership only over GraphQL: ``isInMergeQueue``,
``mergeQueueEntry.headCommit``). Until (iii) is proven, a REST-only enqueue
whose membership cannot be observed is disarmed, never assumed queued.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import account_home  # noqa: E402
import audit_verdict  # noqa: E402
import dotgithub_protected_paths  # noqa: E402
import fix_first_checks  # noqa: E402
import merge_authority_switch  # noqa: E402
import merge_policy  # noqa: E402
import merge_release_dispatch  # noqa: E402
import operator_merge_instruction as omi  # noqa: E402
import up_to_date_rule  # noqa: E402
from github_merge_authorization import authorization_line, authorize_for_merge  # noqa: E402
from merge_gate import (  # noqa: E402
    _FULL_SHA,
    GRANT_FILE_NAME,
    QueueConfigError,
    _gh_rest_json,
    _probe_file_entry,
    _stacked_children,
    find_grant,
    live_head_sha,
    load_merge_queues,
    merge_queue_file,
)

ANCESTRY_SAFE = "merge"
UNSTACKED = "squash"
#: Branch names that are long-lived by convention, compared case-insensitively.
LONG_LIVED_NAMES = frozenset({"main", "master", "staging", "production", "develop", "development"})
LONG_LIVED_PREFIXES = ("release/",)
#: Branch rule types that only make sense on a branch meant to last. An org
#: ruleset can put `workflows` or `required_status_checks` on every branch, so
#: those are deliberately not on this list: they would make every feature PR
#: look long-lived and stop squash everywhere.
LONG_LIVED_RULE_TYPES = frozenset({"deletion", "non_fast_forward", "update"})
#: compare/{a}...{b} statuses meaning b already contains a.
CONTAINS_STATUSES = frozenset({"ahead", "identical"})
#: compare/{default}...{base} statuses meaning base is already contained in default.
DEAD_BASE_STATUSES = frozenset({"behind", "identical"})
COMPARE_STATUSES = frozenset({"ahead", "behind", "identical", "diverged"})
#: Exit status for "remediated, not merged: a human grant is required".
MERGE_PENDING_EXIT = 3
#: Exit status for "the merge call returned success but GitHub does not show it merged".
MERGE_UNVERIFIED_EXIT = 4

#: Repositories an agent reaches only through the merge queue. Compared case-insensitively.
#: This tool enforces it; no permission rule is relied on.
#:
#: Operator 2026-12-08 (lane DOTGITHUB-QUEUE), verbatim: "use the que do not merge these
#: manually". So ``--run``, ``--train`` and ``--batch`` stay refused here.
#:
#: Operator 2026-12-30 (Ruleset Optimization Mandate), verbatim: "Green PRs merge
#: autonomously." and "Confirm .github merges autonomously through its queue without personal
#: approval." This supersedes the 2026-12-08 requirement of an explicit operator instruction
#: naming the pull request: ``--queue`` needs none. Every gate after this one still runs.
#: One of them is narrower: a pull request that touches an owner-authorized path needs the
#: operator's recorded instruction (:func:`protected_path_refusal`, CANONICAL_LAW §6.2.26).
EXCLUDED_MERGE_REPOSITORIES = frozenset({"quantum-l9/.github"})
#: Exit code of a refusal under EXCLUDED_MERGE_REPOSITORIES: never waiting on a grant.
EXCLUDED_REPOSITORY_EXIT = 6
MODE_RUN = "run"
#: SSM-FRICTION 1: the --json status for "no --head-sha named" while merge-authority
#: enforcement is disabled. There is no human step to name, only a head to bind.
UNBOUND_STATUS = "UNBOUND"
UNBOUND_DISABLED_REASON = (
    "enforcement disabled: --run/--queue authorize the live head; pass --head-sha to bind "
    "(CANONICAL_LAW §6.2.16: no human step is needed)"
)
#: SSM-FRICTION 3: seconds between watcher heartbeat lines (stderr); override with the env var.
QUEUE_HEARTBEAT_SECONDS = 300.0
QUEUE_HEARTBEAT_ENV = "L9_STACK_SAFE_MERGE_HEARTBEAT_SECONDS"
#: Test isolation for the SSM-FRICTION live reads (earlier ejection, merge-group progress,
#: child retarget, containment order): set, each of them reads nothing and reports nothing.
#: tests/ops/autonomy/conftest.py sets it so offline fakes and CLI subprocesses never reach
#: GitHub through a read they do not model; the friction suite unsets it.
EXTRAS_OFFLINE_ENV = "L9_STACK_SAFE_MERGE_EXTRAS_OFFLINE"
MODE_QUEUE = "queue"
MODE_TRAIN = "train"
MODE_BATCH = "batch"


def _normalized_repository(repo: str) -> str:
    normalized = str(repo or "").strip().strip("'\"").strip("/").lower()
    if normalized.endswith(".git") and not normalized.endswith("/.git"):
        normalized = normalized[: -len(".git")]
    return normalized


def excluded_repository_refusal(
    repo: str, *, mode: str = MODE_RUN, prs: list[str] | None = None
) -> dict[str, str] | None:
    """The refusal for a merge or enqueue into an excluded repository, or None.

    Decided before any GitHub call, so a refused run issues no request at all. In
    an excluded repository the merge queue is the only route: ``--run``, ``--train``
    and ``--batch`` are always refused. ``--queue`` needs no operator instruction
    (operator 2026-12-30); it is refused only for a pull request whose merge the
    operator cancelled ("do not merge #n", :func:`_revocation`). Every other gate
    (the queue-tip probe, the exact head, the checks) still runs after this.
    """
    if _normalized_repository(repo) not in EXCLUDED_MERGE_REPOSITORIES:
        return None
    base = {"status": "REFUSED", "code": "MERGE_REPOSITORY_EXCLUDED", "repo": str(repo)}
    if mode != MODE_QUEUE:
        return {
            **base,
            "reason": (
                "Quantum-L9/.github is never merged directly by an agent: the merge queue is "
                "the only route, so enqueue the pull request with --queue <pr>@<head sha> "
                "(operator directive 2026-12-08: use the queue, do not merge manually)."
            ),
        }
    cancelled = [
        f"#{pr} {omi.revocation_reason(entry)}"
        for pr in prs or []
        if (entry := _revocation(repo, pr)) is not None
    ]
    if cancelled:
        return {
            **base,
            "reason": "Quantum-L9/.github set not enqueued: " + "; ".join(cancelled),
        }
    return None


#: The human session breakglass merge_gate.py reads from the hook environment (D-02 F7).
BREAKGLASS_ENV = "L9_MERGE_AUTHORIZED"
BREAKGLASS_NOTE = (
    f"{BREAKGLASS_ENV} is set, but it is a hook-environment breakglass for the direct "
    "transports merge_gate.py judges; this tool's environment belongs to whoever runs it, "
    "so it never authorizes a stack_safe_merge.py merge (merge_gate.py does not waive one "
    "on it either)"
)


def _account_grant_path() -> Path:
    """The grant file under the account's home from the password database."""
    return account_home.autonomy_store(GRANT_FILE_NAME)


def _instruction_store_path() -> Path:
    """The host-recorded operator instructions under the account's home (as the grant is)."""
    return omi.account_store_path()


def _github_authorization(repo: str, pr: str, head_sha: str) -> dict[str, Any]:
    """Live GitHub verdict. Tests replace this; production does not read a fixture."""
    return authorize_for_merge(repo, pr, head_sha)


def _revocation(repo: str, pr: str, *, since: float | None = None) -> dict[str, Any] | None:
    """The operator's live cancellation of ``repo#pr`` recorded at or after ``since``.

    "Do not merge #n" / "cancel the merge of #n", recorded by the same host
    prompt hook as the instruction it withdraws, outranks every authority
    issued before it -- a grant (``since`` is its ``issued_at``) and, lacking a
    comparable issue time, a GitHub record -- until the operator authorizes
    again.
    """
    return omi.revocation_for(repo, str(pr), path=_instruction_store_path(), since=since)


def authorization_status(
    repo: str, pr: str, requested_sha: str, *, path: Path | None = None
) -> dict[str, Any]:
    """AUTHORIZED only for human authorization on the PR's current head.

    Rechecks GitHub first, so an approval or grant for an older head, or a
    caller naming a head that is no longer current, returns MERGE_PENDING
    rather than merging. A legacy grant file still counts; it is not required
    when GitHub already records the human authorization.
    """
    requested = requested_sha.strip().lower()
    record: dict[str, Any] = {
        "repo": repo,
        "pr": int(pr) if str(pr).isdigit() else pr,
        "requested_head_sha": requested or None,
    }
    try:
        live = live_head_sha(repo, str(pr))
    except RuntimeError as exc:
        return {
            **record,
            "status": "MERGE_PENDING",
            "head_sha": None,
            "reason": f"cannot recheck the live head ({exc})",
        }
    record["head_sha"] = live
    line = authorization_line(repo, pr, live) if live else ""
    grant = find_grant(repo, str(pr), live, path=path or _account_grant_path()) if live else None
    issued = grant.get("issued_at") if grant else None
    since = (
        float(issued) if isinstance(issued, (int, float)) and not isinstance(issued, bool) else None
    )
    if requested and requested == live and merge_authority_switch.routine(repo, pr):
        # Scoped mode, L9-ORG-007: no governance class touched, so no human step at the
        # named live head. The routine bar (audit PASS + required CI at the head) is
        # enforced by merge_precondition, which runs in enforce mode for a routine merge.
        # routine() is False under disabled and strict, so neither branch below changes.
        return {
            **record,
            "status": "AUTHORIZED",
            "reason": "scoped merge authority: routine PR (no governance class touched)",
            "channel": "scoped_routine",
            "authorizer": None,
        }
    if not requested and merge_authority_switch.disabled():
        # SSM-FRICTION 1: with enforcement disabled no human authorizes anything, so the
        # record names no grant line and no human prerequisite: only the unbound head.
        return {
            **record,
            "status": UNBOUND_STATUS,
            "reason": UNBOUND_DISABLED_REASON,
            "channel": "enforcement_disabled",
        }
    if not requested:
        reason = "no --head-sha named; authorization binds an exact head"
    elif requested != live:
        reason = f"head moved: requested {requested}, live {live}"
    elif merge_authority_switch.disabled():
        return {
            **record,
            "status": "AUTHORIZED",
            "reason": "merge-authority enforcement disabled (CANONICAL_LAW §6.2.16)",
            "channel": "enforcement_disabled",
            "authorizer": "operator",
        }
    else:
        # The GitHub record is the primary evidence channel (D02-E); the grant
        # transcribed from the operator's recorded prompt instruction is the
        # Claude-surface convenience that mints the same head binding. Either
        # authorizes on its own, and each yields to the operator's later
        # cancellation exactly as before; only the order (and so the channel
        # reported when both exist) changes.
        github = _github_authorization(repo, str(pr), live)
        github_revoked = _revocation(repo, pr) if github.get("authorized") else None
        grant_revoked = _revocation(repo, pr, since=since) if grant is not None else None
        if github.get("authorized") and github_revoked is None:
            return {
                **record,
                "status": "AUTHORIZED",
                "reason": str(
                    github.get("reason") or "human GitHub authorization matches live head"
                ),
                "channel": github.get("channel"),
                "authorizer": github.get("authorizer"),
            }
        if grant is not None and grant_revoked is None:
            raw_provenance = grant.get("provenance")
            provenance: dict[str, Any] = raw_provenance if isinstance(raw_provenance, dict) else {}
            channel = str(provenance.get("channel") or "human_grant")
            return {
                **record,
                "status": "AUTHORIZED",
                "reason": f"human grant ({channel}) matches live head",
                "channel": channel,
                "authorizer": "operator" if channel == "operator_prompt" else "human",
                "grant_provenance": provenance or None,
            }
        if grant_revoked is not None:
            reason = omi.revocation_reason(grant_revoked)
        elif github_revoked is not None:
            reason = omi.revocation_reason(github_revoked)
        else:
            reason = str(
                github.get("reason")
                or "no human GitHub merge authorization for this repository, PR and head"
            )
    if os.environ.get(BREAKGLASS_ENV, "").strip():
        reason += f"; {BREAKGLASS_NOTE}"
    return {
        **record,
        "status": "MERGE_PENDING",
        "reason": reason,
        "grant_command": line,
        "missing_prerequisite": (
            f"A human with write access posts this exact line on the pull request, "
            f"or submits an APPROVED review on {live}: {line}"
        ),
    }


def _long_lived_name(head: str) -> bool:
    name = head.strip().lower()
    return name in LONG_LIVED_NAMES or name.startswith(LONG_LIVED_PREFIXES)


def long_lived_head(repo: str, pr: str, head: str) -> dict[str, Any]:
    """Whether the PR's head branch is meant to outlive this merge.

    A promotion (``Staging`` -> ``Production``) has no stacked children, yet
    squashing it splits the two branches' histories and deleting its head
    removes a long-lived branch. A head is long-lived when it is the
    repository's default branch, GitHub reports it protected, its branch rules
    forbid deletion, force-push or update, or its name is a long-lived
    convention.

    Fails safe: when the signals cannot be read the head counts as long-lived,
    so the merge keeps ancestry and the branch survives. A merge commit is
    never wrong; a deleted long-lived branch cannot be taken back.

    ``L9_STACK_PROBE_FILE`` entries may carry ``default_branch``, ``protected``
    and ``rules`` (rule type names) so tests stay offline; an entry without
    them is read as an ordinary feature branch.
    """
    reasons: list[str] = []
    if not head:
        return {"long_lived": True, "reasons": ["head branch name is unknown"]}
    if _long_lived_name(head):
        reasons.append(f"'{head}' is a long-lived branch name")
    entry = _probe_file_entry(repo, str(pr))
    if entry is not None:
        default = str(entry.get("default_branch") or "")
        protected = bool(entry.get("protected"))
        rules = {str(r) for r in entry.get("rules") or []}
    else:
        branch = urllib.parse.quote(head, safe="")
        try:
            meta = _gh_rest_json(f"repos/{repo}")
            default = str((meta or {}).get("default_branch") or "")
            info = _gh_rest_json(f"repos/{repo}/branches/{branch}")
            protected = bool((info or {}).get("protected"))
            listing = _gh_rest_json(f"repos/{repo}/rules/branches/{branch}")
            rules = {
                str(item.get("type"))
                for item in (listing or [])
                if isinstance(item, dict) and item.get("type")
            }
        except RuntimeError as exc:
            reasons.append(f"long-lived probe unavailable ({exc}); treated as long-lived")
            return {"long_lived": True, "reasons": reasons}
    if default and head == default:
        reasons.append(f"'{head}' is the repository default branch")
    if protected:
        reasons.append(f"GitHub reports '{head}' as protected")
    guarded = sorted(rules & LONG_LIVED_RULE_TYPES)
    if guarded:
        reasons.append(f"'{head}' branch rules forbid {', '.join(guarded)}")
    return {"long_lived": bool(reasons), "reasons": reasons}


def compare_status(repo: str, base: str, head: str) -> str:
    """GitHub's compare status of ``head`` against ``base``. Raises RuntimeError when unknown."""
    a = urllib.parse.quote(base, safe="/")
    b = urllib.parse.quote(head, safe="/")
    view = _gh_rest_json(f"repos/{repo}/compare/{a}...{b}")
    status = str((view or {}).get("status") or "") if isinstance(view, dict) else ""
    if status not in COMPARE_STATUSES:
        raise RuntimeError(f"compare {base}...{head} reported no status")
    return status


def default_branch(repo: str) -> str:
    """The repository default branch. Raises RuntimeError when unknown."""
    meta = _gh_rest_json(f"repos/{repo}")
    name = str((meta or {}).get("default_branch") or "") if isinstance(meta, dict) else ""
    if not name:
        raise RuntimeError("REST did not report a default branch")
    return name


def open_pulls(repo: str) -> list[dict[str, Any]]:
    """Every open pull request of ``repo`` (REST, paginated). Raises RuntimeError."""
    pulls: list[dict[str, Any]] = []
    page = 1
    while True:
        listing = _gh_rest_json(f"repos/{repo}/pulls?state=open&per_page=100&page={page}")
        if not isinstance(listing, list):
            raise RuntimeError("open pull request listing was not a list")
        pulls.extend(item for item in listing if isinstance(item, dict))
        if len(listing) < 100:
            return pulls
        page += 1


def containing_prs(repo: str, pr: str) -> list[int]:
    """Open PRs (other than ``pr``) whose head contains ``pr``'s head. Raises RuntimeError.

    A PR merged *into* another open PR's branch -- rather than stacked as its
    base -- is still that PR's ancestor: squashing it makes the container
    re-apply the same change and conflict. The compare API answers it exactly.
    """
    entry = _probe_file_entry(repo, str(pr))
    if entry is not None:
        return [int(c) for c in entry.get("containers") or []]
    head_sha = str((_pull(repo, str(pr)).get("head") or {}).get("sha") or "").lower()
    if not _FULL_SHA.match(head_sha):
        raise RuntimeError("REST did not report a head sha")
    found: list[int] = []
    for other in open_pulls(repo):
        number = other.get("number")
        sha = str((other.get("head") or {}).get("sha") or "").lower()
        if not isinstance(number, int) or str(number) == str(pr) or not _FULL_SHA.match(sha):
            continue
        if compare_status(repo, head_sha, sha) in CONTAINS_STATUSES:
            found.append(number)
    return sorted(found)


def retarget_argv(repo: str, pr: str, base: str) -> list[str]:
    """The REST call that moves ``repo#pr`` onto ``base``."""
    return ["gh", "api", "--method", "PATCH", f"repos/{repo}/pulls/{pr}", "-f", f"base={base}"]


def dead_base(
    repo: str, pr: str, *, long_lived_bases: tuple[str, ...] = ()
) -> dict[str, Any] | None:
    """MERGE_PENDING record when ``pr`` targets a base already contained in the default.

    None when the base is the default, a declared long-lived base, or a branch
    the default does not yet contain. Unreadable state is MERGE_PENDING, never
    a merge: a PR landed on a dead base reaches nothing downstream.
    """
    record: dict[str, Any] = {
        "status": "MERGE_PENDING",
        "repo": repo,
        "pr": int(pr) if str(pr).isdigit() else pr,
    }
    entry = _probe_file_entry(repo, str(pr))
    try:
        if entry is not None:
            base = str(entry.get("base") or "")
            default = str(entry.get("default_branch") or "") or base
            if not base or base == default:
                return None
            status = str(entry.get("base_compare") or "")
            if status not in COMPARE_STATUSES:
                raise RuntimeError(f"probe names no compare status for base '{base}'")
        else:
            base = pr_base(repo, str(pr))
            if not base:
                raise RuntimeError("REST did not report a base branch")
            default = default_branch(repo)
            if base == default:
                return None
            if base in long_lived_bases or _long_lived_name(base):
                return None
            status = compare_status(repo, default, base)
    except RuntimeError as exc:
        return {
            **record,
            "reason": f"cannot establish whether the base is live ({exc}); not merged",
        }
    if base in long_lived_bases or _long_lived_name(base):
        return None
    if status not in DEAD_BASE_STATUSES:
        return None
    argv = retarget_argv(repo, str(pr), default)
    return {
        **record,
        "base": base,
        "default_branch": default,
        "base_compare": status,
        "reason": (
            f"base '{base}' is already contained in the default branch '{default}' "
            f"({status}); merging here lands #{pr} only on a branch nothing promotes"
        ),
        "retarget": argv,
        "missing_prerequisite": "retarget the pull request, then re-run: " + " ".join(argv),
    }


PRESERVE_ANCESTRY_REASON = (
    "--preserve-ancestry: the operator requires this PR's commits to remain ancestors "
    "of the base, so only a merge commit is acceptable"
)


def select_merge_method(repo: str, pr: str, *, preserve_ancestry: bool = False) -> dict[str, Any]:
    """Return method, head, children and head retention. Raises RuntimeError if the probe fails.

    ``preserve_ancestry`` (#1420) is the operator's explicit demand for a merge
    commit, e.g. a release PR whose commit must stay an ancestor of main. It is
    never inferred; the selection records it so --run and --queue honour it.
    """
    head, children = _stacked_children(repo, str(pr))
    lived = long_lived_head(repo, str(pr), head)
    long_lived = bool(lived["long_lived"])
    containers: list[int] = []
    containment_error = ""
    if not (children or long_lived or preserve_ancestry):
        # Only a would-be squash needs the containment answer.
        try:
            containers = [c for c in containing_prs(repo, str(pr)) if c not in children]
        except RuntimeError as exc:
            containment_error = str(exc)
    method = (
        ANCESTRY_SAFE
        if preserve_ancestry or children or long_lived or containers or containment_error
        else UNSTACKED
    )
    if preserve_ancestry:
        reason = PRESERVE_ANCESTRY_REASON
    elif long_lived:
        reason = (
            f"head '{head}' is long-lived ({'; '.join(lived['reasons'])}); "
            "--merge keeps both branches' history joined and the head is never deleted"
        )
    elif children:
        reason = (
            f"head '{head}' is the base of open PR(s) "
            + ", ".join(f"#{c}" for c in children)
            + "; --merge preserves ancestry"
        )
    elif containers:
        reason = (
            f"head '{head}' is contained in open PR(s) "
            + ", ".join(f"#{c}" for c in containers)
            + "; --merge keeps their history joined (a squash makes each re-apply it)"
        )
    elif containment_error:
        reason = (
            f"containment probe unavailable ({containment_error}); "
            "--merge is never wrong, --squash may be"
        )
    else:
        reason = (
            "no open PR bases on or contains this head and it is not long-lived; --squash is safe"
        )
    keep_head_reason = None
    if long_lived:
        keep_head_reason = "long-lived head: " + "; ".join(lived["reasons"])
    elif children:
        keep_head_reason = "head is the base of open PR(s)"
    return {
        "repo": repo,
        "pr": int(pr) if str(pr).isdigit() else pr,
        "head": head,
        "children": children,
        "containers": containers,
        "head_long_lived": long_lived,
        "keep_head_reason": keep_head_reason,
        "method": method,
        "preserve_ancestry": bool(preserve_ancestry),
        "reason": reason,
    }


def merge_methods_allowed(repo: str, pr: str) -> dict[str, bool]:
    """Which merge methods the repository accepts. Raises RuntimeError when unreadable.

    ``L9_STACK_PROBE_FILE`` entries may carry ``allow_merge_commit`` /
    ``allow_squash_merge`` (absent = allowed); live, ``GET repos/{repo}``.
    """
    entry = _probe_file_entry(repo, str(pr))
    if entry is not None:
        meta: Any = entry
    else:
        meta = _gh_rest_json(f"repos/{repo}")
        if not isinstance(meta, dict) or "allow_merge_commit" not in meta:
            raise RuntimeError("REST did not report the repository's merge settings")
    return {
        "merge": meta.get("allow_merge_commit") is not False,
        "squash": meta.get("allow_squash_merge") is not False,
    }


def merge_commit_plan(repo: str, pr: str, selection: dict[str, Any]) -> dict[str, Any] | None:
    """How ``--run`` merges a PR that needs a merge commit where the repository forbids one.

    None when the selection is not a merge commit, or merge commits are allowed (an
    unreadable setting changes nothing: GitHub still answers the merge itself).
    Otherwise one of:

    - ``squash`` after ``retarget``: every open child is moved onto this PR's own base
      first, so no open PR is left on a head about to be squashed (witness: EIE CTO
      session_01FYrDGXxmuAZbwsn2XV6M1m, ``eie-stack-merge-405``: merging #531 and #542,
      each the base of an open PR, returned HTTP 405 until the child was retargeted);
    - ``squash`` for a head only contained in another PR, reported as such;
    - MERGE_PENDING when the head is long-lived (a squash splits two branches meant to
      stay joined), or when squash is forbidden too.
    """
    if selection.get("method") != ANCESTRY_SAFE:
        return None
    try:
        allowed = merge_methods_allowed(repo, str(pr))
    except RuntimeError:
        return None
    if allowed["merge"]:
        return None
    record: dict[str, Any] = {
        "repo": repo,
        "pr": int(pr) if str(pr).isdigit() else pr,
        "merge_commit_allowed": False,
    }
    if selection.get("preserve_ancestry"):
        return {
            **record,
            "status": "MERGE_PENDING",
            "reason": (
                "the repository forbids merge commits and --preserve-ancestry was named; "
                "a squash would drop this PR's commits from the base's ancestry, so this is "
                "a human merge"
            ),
        }
    if selection.get("head_long_lived"):
        return {
            **record,
            "status": "MERGE_PENDING",
            "reason": (
                "the repository forbids merge commits and the head is long-lived; a squash "
                "would split two branches meant to stay joined, so this is a human merge"
            ),
        }
    if not allowed["squash"]:
        return {
            **record,
            "status": "MERGE_PENDING",
            "reason": "the repository forbids both merge commits and squash merges",
        }
    children = [int(c) for c in selection.get("children") or []]
    base = ""
    if children:
        entry = _probe_file_entry(repo, str(pr))
        base = str((entry or {}).get("base") or "") if entry is not None else ""
        if not base:
            try:
                base = pr_base(repo, str(pr))
            except RuntimeError as exc:
                return {
                    **record,
                    "status": "MERGE_PENDING",
                    "reason": f"cannot read the base to retarget #{children[0]} onto ({exc})",
                }
            if not base:
                return {
                    **record,
                    "status": "MERGE_PENDING",
                    "reason": "REST did not report the base to retarget the open children onto",
                }
    return {
        **record,
        "status": "SQUASH",
        "method": UNSTACKED,
        "retarget": [retarget_argv(repo, str(child), base) for child in children],
        "retarget_base": base or None,
        "reason": (
            "the repository forbids merge commits; "
            + (
                "open PR(s) "
                + ", ".join(f"#{c}" for c in children)
                + f" are retargeted onto '{base}' first, then this PR is squashed"
                if children
                else "this PR is squashed (" + str(selection.get("reason") or "") + ")"
            )
        ),
    }


def apply_merge_commit_plan(selection: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
    """The selection ``--run`` merges with once the plan's retargets have run."""
    return {
        **selection,
        "method": UNSTACKED,
        "children": [],
        "retargeted": list(selection.get("children") or []),
        "keep_head_reason": None,
        "reason": plan["reason"],
    }


def _keep_head(selection: dict[str, Any]) -> str | None:
    """Why the head must survive this merge, or None when it may be deleted.

    Checked at each delete site, not only at selection: a hand-built selection
    without ``head_long_lived`` still never deletes a long-lived name.
    """
    if selection.get("keep_head_reason"):
        return str(selection["keep_head_reason"])
    if selection.get("head_long_lived"):
        return "long-lived head"
    if selection.get("children"):
        return "head is the base of open PR(s)"
    head = str(selection.get("head") or "")
    if head and _long_lived_name(head):
        return f"'{head}' is a long-lived branch name"
    return None


def merge_argv(
    repo: str,
    pr: str,
    *,
    delete_branch: bool = True,
    selection: dict[str, Any] | None = None,
    head_sha: str = "",
) -> list[str]:
    chosen = selection or select_merge_method(repo, str(pr))
    if _keep_head(chosen):
        delete_branch = False
    argv = [
        "gh",
        "pr",
        "merge",
        str(pr),
        "--repo",
        repo,
        f"--{chosen['method']}",
    ]
    if head_sha:
        argv += ["--match-head-commit", head_sha]
    if delete_branch:
        argv.append("--delete-branch")
    return argv


def merge_rest_argv(repo: str, pr: str, method: str, head_sha: str = "") -> list[str]:
    """The REST merge call. Method travels as a field, not a flag.

    ``sha`` makes GitHub refuse the merge if the head moved after the grant.
    """
    argv = [
        "gh",
        "api",
        "--method",
        "PUT",
        f"repos/{repo}/pulls/{pr}/merge",
        "-f",
        f"merge_method={method}",
    ]
    if head_sha:
        argv += ["-f", f"sha={head_sha}"]
    return argv


def delete_ref_argv(repo: str, head: str) -> list[str]:
    """Delete the merged head branch.

    The REST merge endpoint does not delete the branch, while `gh pr merge
    --delete-branch` does. Without this the REST transport would quietly stop
    honouring --delete-branch -- a behaviour difference between transports is
    exactly the kind of thing that gets discovered months later.
    """
    return ["gh", "api", "--method", "DELETE", f"repos/{repo}/git/refs/heads/{head}"]


def ref_exists_argv(repo: str, head: str) -> list[str]:
    """GET the head ref after a failed DELETE.

    A proxy 403 on DELETE is not proof the branch survived. Ask the API
    whether the ref still exists before telling an operator to delete it.
    """
    return ["gh", "api", f"repos/{repo}/git/refs/heads/{head}"]


def _run(argv: list[str]) -> int:
    return int(subprocess.run(argv, check=False).returncode)  # noqa: S603


def merged_state(repo: str, pr: str) -> dict[str, Any]:
    """GitHub's view of whether ``repo#pr`` is merged, and by which commit.

    ``L9_STACK_PROBE_FILE`` entries may carry ``merged`` / ``merge_commit_sha``
    so tests stay offline. Raises RuntimeError when the state cannot be read:
    an unobserved merge is never reported as a merge.
    """
    entry = _probe_file_entry(repo, str(pr))
    if entry is not None:
        merged = bool(entry.get("merged"))
        sha = str(entry.get("merge_commit_sha") or "").strip().lower()
        record: dict[str, Any] = {
            "merged": merged,
            "merge_commit_sha": sha or None,
            "merged_by": str(entry.get("merged_by") or "") or None,
        }
        if "head" in entry:
            probe_head = str(entry.get("head") or "").strip().lower()
            record["head"] = probe_head if _FULL_SHA.match(probe_head) else None
        # Carried only when the probe states them, so an entry that says nothing
        # about open/closed never reads as an observed state.
        for key in ("state", "merged_at", "closed_at"):
            if key in entry:
                record[key] = str(entry.get(key) or "") or None
        return record
    view = _gh_rest_json(f"repos/{repo}/pulls/{pr}")
    if not isinstance(view, dict):
        raise RuntimeError("pull request payload was not an object")
    sha = str(view.get("merge_commit_sha") or "").strip().lower()
    head_obj = view.get("head")
    observed_head = (
        str(head_obj.get("sha") or "").strip().lower() if isinstance(head_obj, dict) else ""
    )
    return {
        "merged": bool(view.get("merged")),
        "merge_commit_sha": sha if _FULL_SHA.match(sha) else None,
        "merged_by": str((view.get("merged_by") or {}).get("login") or "") or None,
        "state": view.get("state"),
        "merged_at": str(view.get("merged_at") or "") or None,
        "closed_at": str(view.get("closed_at") or "") or None,
        # Read from the same response as ``merged`` and ``merge_commit_sha`` so a
        # caller can bind all three to one observation (R01). None when absent.
        "head": observed_head if _FULL_SHA.match(observed_head) else None,
    }


def _merged_record(repo: str, pr: str, head: str) -> dict[str, Any]:
    """A queue-path MERGED record only when readback confirms this granted head."""
    base: dict[str, Any] = {"repo": repo, "pr": int(pr), "granted_head": head}
    try:
        observed = merged_state(repo, pr)
    except RuntimeError as exc:
        return {
            **base,
            "status": "UNBOUND_QUEUE_ENTRY",
            "merge_commit_sha": None,
            "merged_by": None,
            "readback_error": str(exc),
            "reason": "merge readback failed; not certified",
        }
    if "head" in observed:
        # R01: the readback that reports the merge must also report the granted
        # head. A missing or different head in that same response is
        # contradictory evidence, never a certification.
        readback_head = str(observed.get("head") or "").strip().lower()
        if readback_head != str(head).strip().lower():
            return {
                **base,
                "status": "UNBOUND_QUEUE_ENTRY",
                "merge_commit_sha": None,
                "merged_by": observed.get("merged_by"),
                "observed_head": readback_head or None,
                "reason": (
                    "merge readback reports a different head; not certified"
                    if readback_head
                    else "merge readback reports no head; not certified"
                ),
            }
    sha = str(observed.get("merge_commit_sha") or "").strip().lower()
    if not observed.get("merged") or not _FULL_SHA.match(sha):
        return {
            **base,
            "status": "UNBOUND_QUEUE_ENTRY",
            "merge_commit_sha": None,
            "merged_by": observed.get("merged_by"),
            "reason": "merge readback did not confirm a merged commit for the granted head",
        }
    return {
        **base,
        "status": "MERGED",
        "merge_commit_sha": sha,
        "merged_by": observed.get("merged_by"),
    }


def _merged_already(repo: str, pr: str) -> bool | None:
    """Whether ``repo#pr`` is merged before this call merges it; None when unreadable."""
    entry = _probe_file_entry(repo, str(pr))
    if entry is not None:
        return bool(entry.get("merged_before"))
    try:
        return bool(merged_state(repo, pr)["merged"])
    except RuntimeError:
        return None


def _execute(selection: dict[str, Any], *, delete_branch: bool, head_sha: str = "") -> int:
    """Merge over REST, falling back to the CLI subcommand. Report honestly.

    A non-zero REST result is not assumed to be a transport problem: an
    unmergeable PR fails here too. The CLI attempt follows regardless, and its
    status is the one returned, so a genuinely refused merge stays refused
    rather than being reported as a transport quirk.
    """
    repo = str(selection["repo"])
    pr = str(selection["pr"])
    method = str(selection["method"])
    head = str(selection.get("head") or "")
    keep = _keep_head(selection)
    if keep and delete_branch:
        print(f"NOTE: head branch '{head}' is kept ({keep})", file=sys.stderr)
        delete_branch = False

    rc = _run(merge_rest_argv(repo, pr, method, head_sha))
    if rc != 0:
        print(
            f"NOTE: REST merge returned {rc}; retrying over the gh pr merge subcommand",
            file=sys.stderr,
        )
        # The CLI carries --delete-branch itself, so this path needs no explicit
        # ref delete and returns either way -- which is why the block below runs
        # only after a REST merge.
        rc = _run(
            merge_argv(
                repo, pr, delete_branch=delete_branch, selection=selection, head_sha=head_sha
            )
        )
        if rc == 0:
            return 0
        print(f"FAIL: merge failed on both transports (last exit {rc})", file=sys.stderr)
        return rc

    selection["merged_over_rest"] = True
    if delete_branch:
        if not head:
            print(
                "WARN: merged, but the head branch name is unknown so it was not deleted",
                file=sys.stderr,
            )
        elif _run(delete_ref_argv(repo, head)) != 0:
            # DELETE failed. A 403 from a session proxy is not leftover proof.
            if _run(ref_exists_argv(repo, head)) != 0:
                print(
                    f"NOTE: merged, and branch '{head}' is already absent "
                    "(delete returned non-zero)",
                    file=sys.stderr,
                )
            else:
                print(
                    f"WARN: merged, but deleting branch '{head}' failed — delete it manually",
                    file=sys.stderr,
                )
    return 0


# ---------------------------------------------------------------------------
# base-branch rules (G34)
# ---------------------------------------------------------------------------

#: Check-run conclusions / commit-status states that satisfy a required context.
#: ``skipped`` passes: GitHub docs (About protected branches, required status
#: checks) state "A job that is skipped will report its status as 'Success'. It
#: will not prevent a pull request from merging, even if it is a required check."
#: ``neutral`` is not covered by that text, so it does not pass. A required
#: context with no check run or status at all (a workflow skipped by a path,
#: branch or commit-message filter leaves it Pending) is absent and refused.
PASSING_CHECK_CONCLUSIONS = frozenset({"success", "skipped"})
PASSING_STATUS_STATES = frozenset({"success"})
_PAGE_SIZE = 100

_THREADS_QUERY = (
    "query($owner:String!,$name:String!,$cursor:String){"
    "repository(owner:$owner,name:$name){pullRequest(number:__NUMBER__){"
    "reviewThreads(first:100,after:$cursor){nodes{isResolved}"
    "pageInfo{hasNextPage endCursor}}}}}"
)


class RulesUnreadable(RuntimeError):
    """A rule, or an input a rule makes necessary, could not be read."""


def _rest_pages(path: str, key: str | None = None) -> list[Any]:
    """Every page of a REST list (or of ``key`` inside an object) at ``path``."""
    items: list[Any] = []
    sep = "&" if "?" in path else "?"
    page = 1
    while True:
        view = _gh_rest_json(f"{path}{sep}per_page={_PAGE_SIZE}&page={page}")
        chunk = (view or {}).get(key) if key and isinstance(view, dict) else view
        if not isinstance(chunk, list):
            raise RulesUnreadable(f"{path} returned {type(chunk).__name__}, expected a list")
        items.extend(chunk)
        if len(chunk) < _PAGE_SIZE:
            return items
        page += 1


#: GitHub's HTTP 404 messages for "this branch has no classic protection". Only an
#: exact one of these, on a 404, reads as None; any other answer is unreadable.
NO_CLASSIC_PROTECTION_MESSAGES = frozenset(
    {
        "Branch not protected",
        "Branch protection has been disabled on this repository.",
    }
)
_GH_HTTP_ERROR = re.compile(r"^gh: (?P<message>.*) \(HTTP (?P<status>\d{3})\)$")


def _no_classic_protection(detail: str) -> bool:
    """True when ``detail`` is gh's error line for a 404 that means "no classic protection"."""
    match = _GH_HTTP_ERROR.match(detail.strip())
    return bool(
        match
        and match.group("status") == "404"
        and match.group("message") in NO_CLASSIC_PROTECTION_MESSAGES
    )


def _classic_protection(repo: str, base: str) -> dict[str, Any] | None:
    """Classic branch protection, or None when GitHub's 404 says there is none. Fails closed.

    None for exactly ``404 Branch not protected`` or ``404 Branch protection has
    been disabled on this repository.`` (Enrichment.Inference.Engine answers the
    latter). Every other 404, either text on another status, a 403 and a 5xx
    raise ``RulesUnreadable``.
    """
    branch = urllib.parse.quote(base, safe="")
    try:
        view = _gh_rest_json(f"repos/{repo}/branches/{branch}/protection")
    except RuntimeError as exc:
        if _no_classic_protection(str(exc)):
            return None
        raise RulesUnreadable(f"classic protection on '{base}': {exc}") from exc
    if not isinstance(view, dict):
        raise RulesUnreadable(f"classic protection on '{base}' was not an object")
    return view


def required_rules(rules: list[Any], classic: dict[str, Any] | None) -> dict[str, Any]:
    """What a non-bypassing actor must satisfy: strict, required contexts, thread rule.

    ``rules`` is the ``GET rules/branches/{base}`` list (every applicable
    ruleset); ``classic`` is classic protection or None. Bypass actors and
    ``current_user_can_bypass`` are never read: the answer is the same for
    every credential.
    """
    strict = False
    contexts: list[str] = []
    threads = False
    for rule in rules:
        if not isinstance(rule, dict):
            raise RulesUnreadable("a branch rule was not an object")
        params = rule.get("parameters") or {}
        if rule.get("type") == "required_status_checks":
            # Only a strict ruleset that names a check binds (GitHub's own rule).
            strict = strict or up_to_date_rule.rule_requires(rule)
            for check in params.get("required_status_checks") or []:
                context = str((check or {}).get("context") or "")
                if context and context not in contexts:
                    contexts.append(context)
        elif rule.get("type") == "pull_request":
            threads = threads or bool(params.get("required_review_thread_resolution"))
    if classic:
        checks = classic.get("required_status_checks") or {}
        strict = strict or bool(checks.get("strict"))
        named = [str(c) for c in checks.get("contexts") or []]
        named += [str((c or {}).get("context") or "") for c in checks.get("checks") or []]
        for context in named:
            if context and context not in contexts:
                contexts.append(context)
        threads = threads or bool(
            (classic.get("required_conversation_resolution") or {}).get("enabled")
        )
    return {"strict": strict, "contexts": contexts, "threads": threads}


def _context_states(repo: str, head_sha: str) -> dict[str, str]:
    """Latest state per context at ``head_sha``: check runs and commit statuses.

    A context passes when either source reports it passed; otherwise the state
    recorded is the check run's conclusion or status, or the commit status.
    """
    sha = urllib.parse.quote(head_sha, safe="")
    runs = _rest_pages(f"repos/{repo}/commits/{sha}/check-runs", "check_runs")
    statuses = _rest_pages(f"repos/{repo}/commits/{sha}/status", "statuses")
    states: dict[str, str] = {}
    latest: dict[str, tuple[int, int]] = {}
    for order, run in enumerate(runs):
        if not isinstance(run, dict) or not run.get("name"):
            continue
        name = str(run["name"])
        key = (int(run.get("id") or 0), order)
        if name in latest and latest[name] >= key:
            continue
        latest[name] = key
        if run.get("status") != "completed":
            states[name] = str(run.get("status") or "pending")
        else:
            states[name] = str(run.get("conclusion") or "unknown")
    for status in statuses:
        if not isinstance(status, dict) or not status.get("context"):
            continue
        context = str(status["context"])
        state = str(status.get("state") or "pending")
        if states.get(context) not in PASSING_CHECK_CONCLUSIONS:
            states[context] = state
    return states


def _check_identity_states(repo: str, head_sha: str) -> dict[str, str]:
    """Every independent check at ``head_sha``, each with its own state (FIX-FIRST).

    ``_context_states`` collapses by name for required-context matching: the newest run
    of a name wins across workflows, and a passing commit status overwrites a running or
    failed check run of the same name. Either can hide a blocker, so FIX-FIRST reads each
    identity separately.

    A check run's identity is its name plus the app that reports it, at this head (master
    M-ANS-CG-272, matching Foundation's admission runtime F02). Only the latest run of an
    identity counts: a cancelled or failed run superseded by a newer run of the same name
    from the same app does not block (a duplicate ``pr / body`` trigger, #2057), while a
    latest run that is pending, failed, cancelled or timed out still does. A same-named
    run from a different app is its own identity and never masks a failure. "Latest" is
    the highest check-run id (ids are assigned in creation order), then response order.
    A commit status is its context (the combined status endpoint already reports the
    latest per context). Labels are the bare name when unique, else qualified by app or
    ``status``.
    """
    sha = urllib.parse.quote(head_sha, safe="")
    runs = _rest_pages(f"repos/{repo}/commits/{sha}/check-runs", "check_runs")
    statuses = _rest_pages(f"repos/{repo}/commits/{sha}/status", "statuses")
    latest: dict[tuple[str, str], tuple[tuple[int, int], str]] = {}
    for order, run in enumerate(runs):
        if not isinstance(run, dict) or not run.get("name"):
            continue
        name = str(run["name"])
        app = run.get("app")
        app_id = ""
        if isinstance(app, dict):
            app_id = str(app.get("slug") or app.get("id") or "")
        identity = (app_id, name)
        key = (int(run.get("id") or 0), order)
        if identity in latest and latest[identity][0] >= key:
            continue
        if run.get("status") != "completed":
            state = str(run.get("status") or "pending")
        else:
            state = str(run.get("conclusion") or "unknown")
        latest[identity] = (key, state)
    entries: list[tuple[str, str, str]] = [
        (name, f"{name} [app {app_id or '?'}]", state)
        for (app_id, name), (_key, state) in latest.items()
    ]
    for status in statuses:
        if not isinstance(status, dict) or not status.get("context"):
            continue
        context = str(status["context"])
        entries.append((context, f"{context} [status]", str(status.get("state") or "pending")))
    counts: dict[str, int] = {}
    for bare, _qualified, _state in entries:
        counts[bare] = counts.get(bare, 0) + 1
    states: dict[str, str] = {}
    for bare, qualified, state in entries:
        states[bare if counts[bare] == 1 else qualified] = state
    return states


def _unresolved_threads(repo: str, pr: str) -> int:
    """Unresolved review threads: REST ``ccr/review_threads``, then GraphQL. Fails closed."""
    try:
        threads = _gh_rest_json(f"repos/{repo}/pulls/{pr}/ccr/review_threads")
        if not isinstance(threads, list):
            raise RuntimeError(f"ccr/review_threads returned {type(threads).__name__}")
        return sum(1 for t in threads if isinstance(t, dict) and not t.get("resolved"))
    except RuntimeError as rest_exc:
        owner, _, name = repo.partition("/")
        count = 0
        cursor = ""
        try:
            while True:
                # gh -f sends strings; the PR number is an Int, so it is inlined.
                query = _THREADS_QUERY.replace("__NUMBER__", str(int(pr)))
                variables = {"owner": owner, "name": name}
                if cursor:
                    variables["cursor"] = cursor
                data = _gh_graphql(query, **variables)
                block = data["repository"]["pullRequest"]["reviewThreads"]
                count += sum(1 for n in block["nodes"] if not (n or {}).get("isResolved"))
                info = block.get("pageInfo") or {}
                if not info.get("hasNextPage"):
                    return count
                cursor = str(info.get("endCursor") or "")
                if not cursor:
                    raise RuntimeError("reviewThreads page has no cursor")
        except (RuntimeError, KeyError, TypeError, ValueError) as gql_exc:
            raise RulesUnreadable(
                f"review threads unreadable (REST: {rest_exc}; GraphQL: {gql_exc})"
            ) from gql_exc


def _rules_inputs(repo: str, pr: str, head_sha: str) -> dict[str, Any]:
    """Rules plus the PR state they are judged against, from the probe file or GitHub.

    Probe mode (``L9_STACK_PROBE_FILE`` names this PR): the entry supplies
    ``branch_rules`` (the rules-endpoint list; absent = a branch with no rules),
    ``classic_protection`` (object; absent = none), ``mergeable_state``,
    ``required_statuses`` (``{context: state}``) and ``unresolved_threads``
    (int). Nothing is read from GitHub.
    """
    entry = _probe_file_entry(repo, str(pr))
    if entry is not None:
        return {
            "rules": list(entry.get("branch_rules") or []),
            "classic": entry.get("classic_protection") or None,
            "mergeable_state": str(entry.get("mergeable_state") or ""),
            "behind": str(entry.get("mergeable_state") or "") == "behind",
            "states": {str(k): str(v) for k, v in (entry.get("required_statuses") or {}).items()},
            "unresolved_threads": int(entry.get("unresolved_threads") or 0),
            "probe": True,
        }
    try:
        pull = _pull(repo, pr)
    except RuntimeError as exc:
        raise RulesUnreadable(f"pull request unreadable: {exc}") from exc
    base_info = pull.get("base") or {}
    base = str(base_info.get("ref") or "")
    if not base:
        raise RulesUnreadable("base branch is unknown")
    try:
        rules = _rest_pages(f"repos/{repo}/rules/branches/{urllib.parse.quote(base, safe='')}")
    except RuntimeError as exc:
        raise RulesUnreadable(f"branch rules on '{base}': {exc}") from exc
    return {
        "base": base,
        "rules": rules,
        "classic": _classic_protection(repo, base),
        "mergeable_state": str(pull.get("mergeable_state") or ""),
        "probe": False,
    }


def _behind(repo: str, base: str, head_sha: str, mergeable_state: str) -> bool:
    """Whether ``head_sha`` lacks commits on ``base``. Fails closed."""
    if mergeable_state == "behind":
        return True
    a = urllib.parse.quote(base, safe="/")
    try:
        view = _gh_rest_json(f"repos/{repo}/compare/{a}...{head_sha}")
    except RuntimeError as exc:
        raise RulesUnreadable(f"compare {base}...{head_sha}: {exc}") from exc
    if not isinstance(view, dict):
        raise RulesUnreadable(f"compare {base}...{head_sha} was not an object")
    if isinstance(view.get("behind_by"), int):
        return view["behind_by"] > 0
    status = str(view.get("status") or "")
    if status not in COMPARE_STATUSES:
        raise RulesUnreadable(f"compare {base}...{head_sha} reported no status")
    return status in {"behind", "diverged"}


def branch_rules_refusal(repo: str, pr: str, head_sha: str) -> dict[str, Any] | None:
    """MERGE_PENDING record when a non-bypassing actor could not merge ``pr`` at ``head_sha``.

    Checks (a) strict up-to-date (head behind its base under a strict policy),
    (b) every required context (union over all rulesets and classic protection)
    passed at the exact head, and (c) no unresolved review thread under the
    thread-resolution rule. Every unreadable input refuses. Bypass rights are
    never read, so the answer is the same for every credential.

    (a) does not apply on a base whose rules carry a ``merge_queue`` rule: the
    queue builds each merge group on the latest base and runs the required
    checks there, so a head behind its base is the queue's normal input, not a
    refusal (2026-12-03: every green Cursor-Governance PR behind main was
    refused here). (b) and (c) still apply there; every base without the rule
    is judged exactly as before.
    """
    unmet: list[str] = []
    try:
        inputs = _rules_inputs(repo, pr, head_sha)
        need = required_rules(inputs["rules"], inputs["classic"])
        queue_base = any(
            isinstance(rule, dict) and rule.get("type") == "merge_queue"
            for rule in inputs["rules"] or []
        )
        if need["strict"] and not queue_base:
            behind = (
                inputs["behind"]
                if inputs["probe"]
                else _behind(repo, inputs["base"], head_sha, inputs["mergeable_state"])
            )
            if behind:
                unmet.append(
                    "head is behind its base and the rules require strict up-to-date checks"
                )
        if need["contexts"]:
            states = inputs["states"] if inputs["probe"] else _context_states(repo, head_sha)
            for context in need["contexts"]:
                state = states.get(context)
                if state is None:
                    unmet.append(f"required context '{context}' is absent at {head_sha}")
                elif state not in PASSING_CHECK_CONCLUSIONS | PASSING_STATUS_STATES:
                    unmet.append(f"required context '{context}' is {state} at {head_sha}")
        if need["threads"]:
            open_threads = (
                inputs["unresolved_threads"] if inputs["probe"] else _unresolved_threads(repo, pr)
            )
            if open_threads:
                unmet.append(
                    f"{open_threads} unresolved review thread(s) and the rules require "
                    "thread resolution"
                )
    except RuntimeError as exc:
        return _pending(repo, pr, head_sha, f"base-branch rules could not be read: {exc}")
    if not unmet:
        return None
    return _pending(
        repo, pr, head_sha, "base-branch rules not met: " + "; ".join(unmet), unmet=unmet
    )


def fix_first_refusal(repo: str, pr: str, head_sha: str) -> dict[str, Any] | None:
    """MERGE_PENDING record when any check at ``head_sha`` is pending or failing.

    FIX-FIRST (operator directive 2026-12-08): every check run and commit status at the
    head counts, required or not. ``branch_rules_refusal`` judges only the contexts the
    base requires, so on a base requiring none (a stack base) a running check passed
    straight through: #2037 was merged with its Test Suite in_progress (lane
    SAFE-MERGE-FIX-FIRST, 2026-12-12). ``skipped`` and ``neutral`` pass; everything
    else that is not ``success`` blocks, and the reason names each check. An unreadable
    check list refuses.

    Probe mode (``L9_STACK_PROBE_FILE`` names this PR) reads the entry's
    ``check_states`` (``{name: state}``, every check at the head), falling back to its
    ``required_statuses`` — the same source ``branch_rules_refusal`` judges there.
    """
    entry = _probe_file_entry(repo, str(pr))
    if entry is not None:
        raw = entry.get("check_states")
        if raw is None:
            raw = entry.get("required_statuses") or {}
        states = {str(k): str(v) for k, v in dict(raw).items()}
    else:
        try:
            states = _check_identity_states(repo, head_sha)
        except RuntimeError as exc:
            return _pending(repo, pr, head_sha, f"checks at {head_sha} could not be read: {exc}")
    running, failing = fix_first_checks.blockers(states)
    if not running and not failing:
        return None
    return _pending(
        repo,
        pr,
        head_sha,
        fix_first_checks.reason(running, failing),
        checks_running=running,
        checks_failing=failing,
    )


# ---------------------------------------------------------------------------
# merge queue
# ---------------------------------------------------------------------------


class LiveRequiredChecks:
    """``merge_policy.ChecksClient`` over the REST reads G34 makes (rules, classic, statuses)."""

    def required_contexts(self, repo: str, pr: int) -> list[str]:
        base = pr_base(repo, str(pr))
        if not base:
            raise RuntimeError("base branch is unknown")
        rules = _rest_pages(f"repos/{repo}/rules/branches/{urllib.parse.quote(base, safe='')}")
        return list(required_rules(rules, _classic_protection(repo, base))["contexts"])

    def context_states(self, repo: str, sha: str) -> dict[str, str]:
        return _context_states(repo, sha)


def _verdict_client() -> Any:
    return audit_verdict.GhRestClient()


def _checks_client() -> Any:
    return LiveRequiredChecks()


def merge_precondition(repo: str, pr: str, head: str) -> dict[str, Any] | None:
    """D10: evaluate the merge precondition at ``head`` in the repository's policy mode.

    ``off`` evaluates nothing. ``report`` prints every reason it would refuse to stderr and
    returns None, so the merge proceeds as before. ``enforce`` returns a MERGE_PENDING record
    when any condition is unmet. The policy is ``ops/config/merge-policy.json``.
    """
    mode, note = merge_policy.mode_for(repo)
    if merge_authority_switch.routine(repo, pr):
        # Scoped merge authority waives the human step only for a routine PR; its bar is
        # an audit PASS plus required CI green at the head, so the precondition binds.
        mode, note = "enforce", "scoped merge authority: routine PR carries the audit bar"
    if mode == "off":
        return None
    result = merge_policy.evaluate(
        repo,
        int(pr),
        head,
        verdict_client=_verdict_client(),
        checks_client=_checks_client(),
        # PR-P B2: a head that only merges the base into an audited head carries its PASS,
        # proven by merge_policy.pure_merge_carry; unproven carries nothing.
        merge_facts=merge_policy.GhMergeFacts(),
    )
    if mode == "report" and not result.met:
        # SSM-FRICTION 3: one line per PR in report mode, not one per finding plus a footer.
        # The line keeps each finding's detail (what to do, e.g. "re-post the PASS at the
        # live head") and the "merges as before" contract test_merge_policy pins.
        codes = ", ".join(f.code for f in result.findings) or "unmet"
        findings = "; ".join(f"{f.code}: {f.detail}" for f in result.findings) or "unmet"
        line = (
            f"precondition report: would refuse ({codes}); report mode, merging"
            f" — {repo}#{pr}@{head}: {findings}; merges as before"
        )
        if note:
            line = f"{line} ({note})"
        print(line, file=sys.stderr)
    else:
        for line in merge_policy.report_lines(result, mode, note):
            print(line, file=sys.stderr)
    if mode == "enforce" and not result.met:
        return _pending(
            repo,
            pr,
            head,
            "merge precondition not met: "
            + "; ".join(f"{f.code}: {f.detail}" for f in result.findings),
            precondition=result.to_dict(),
        )
    return None


def queue_drift(repo: str, base: str, live_queue: bool) -> tuple[str, str] | None:
    """Compare the live queue read with the committed queue file for ``repo``/``base``.

    The file is read only through ``merge_gate.load_merge_queues`` (MQ-c), the one
    parser of ``ops/config/merge-queue.json`` (``L9_MERGE_QUEUE_FILE`` overrides it).

    ``("refuse", reason)``: GitHub has a queue the file is silent about, the unsafe
    state the activation order (file first, ruleset second) and the rollback order
    (ruleset first, file second) exist to avoid; or the file cannot be read, which
    fails closed for this one merge. ``("warn", reason)``: the file declares a queue
    GitHub does not report. None: they agree.
    """
    try:
        declared = (repo.lower(), base) in load_merge_queues()
    except QueueConfigError as exc:
        return ("refuse", f"merge-queue file {merge_queue_file()} {exc}; not merged")
    if live_queue and not declared:
        return (
            "refuse",
            f"base '{base}' has a live merge queue that {merge_queue_file().name} does not "
            f"declare for {repo}; add the file entry first (activation order); not enqueued",
        )
    if declared and not live_queue:
        return (
            "warn",
            f"{merge_queue_file().name} declares a merge queue on {repo}@{base} that GitHub "
            "does not report; continuing as a base without a queue",
        )
    return None


def queue_ref_prefix(base: str, pr: str) -> str:
    """``heads/gh-readonly-queue/<base>/pr-<n>-``: GitHub's merge-group ref prefix for one PR."""
    return f"heads/gh-readonly-queue/{base}/pr-{int(pr)}-"


def queue_refs(repo: str, base: str, pr: str) -> list[str]:
    """This PR's live merge-group refs (``refs/heads/gh-readonly-queue/<base>/pr-<n>-<sha>``).

    Read over REST ``git/matching-refs``. Only refs naming exactly this PR count: ``pr-12-`` is
    not ``pr-123-``. Raises RuntimeError when the read fails.
    """
    prefix = queue_ref_prefix(base, pr)
    listing = _gh_rest_json(f"repos/{repo}/git/matching-refs/{urllib.parse.quote(prefix)}")
    if not isinstance(listing, list):
        raise RuntimeError(f"git/matching-refs/{prefix} returned {type(listing).__name__}")
    exact = re.compile(rf"^refs/{re.escape(prefix)}[0-9a-f]+$")
    return [
        str(item.get("ref"))
        for item in listing
        if isinstance(item, dict) and exact.match(str(item.get("ref") or ""))
    ]


#: ``--queue-membership`` exit codes (MQ-E-LIVE): one command, distinct reasons.
MEMBERSHIP_NOT_QUEUED = 0
MEMBERSHIP_QUEUED = 20
MEMBERSHIP_PR_UNREADABLE = 21
MEMBERSHIP_QUEUE_FILE_UNREADABLE = 22
MEMBERSHIP_RULE_UNREADABLE = 23
MEMBERSHIP_REFS_UNREADABLE = 24
MEMBERSHIP_TIMELINE_UNREADABLE = 25
_TIMELINE_MAX_PAGES = 50
#: GitHub REST's default ``per_page`` for ``pulls``.
_PULLS_DEFAULT_PAGE = 30


def _latest_queue_event(repo: str, pr: str) -> str | None:
    """The PR's latest ``added_to_merge_queue`` / ``removed_from_merge_queue`` event, or None.

    Reads every page of the REST issue timeline. Raises RuntimeError when a page cannot be read.
    """
    latest: str | None = None
    for page in range(1, _TIMELINE_MAX_PAGES + 1):
        events = _gh_rest_json(
            f"repos/{repo}/issues/{int(pr)}/timeline?per_page={_PAGE_SIZE}&page={page}"
        )
        if not isinstance(events, list):
            raise RuntimeError(f"timeline page {page} returned {type(events).__name__}")
        for event in events:
            name = event.get("event") if isinstance(event, dict) else None
            if name in ("added_to_merge_queue", "removed_from_merge_queue"):
                latest = name
        if len(events) < _PAGE_SIZE:
            return latest
    raise RuntimeError(f"more than {_TIMELINE_MAX_PAGES} timeline pages")


def _open_prs_for_branch(repo: str, branch: str) -> list[tuple[str, str]]:
    """Every open PR whose head is ``branch``, as (number, base). RuntimeError on a failed read.

    A head branch can have open PRs against several bases; a push updates all of them, so the
    membership check must see every one.
    """
    owner = repo.split("/", 1)[0]
    head = urllib.parse.quote(f"{owner}:{branch}", safe=":/")
    found: list[tuple[str, str]] = []
    for page in range(1, 11):
        # GitHub's default page size (30): every page is read until a short one.
        pulls = _gh_rest_json(f"repos/{repo}/pulls?head={head}&state=open&page={page}")
        if not isinstance(pulls, list):
            raise RuntimeError(f"pulls?head={owner}:{branch} returned {type(pulls).__name__}")
        for item in pulls:
            number = item.get("number") if isinstance(item, dict) else None
            base = (
                str(((item or {}).get("base") or {}).get("ref") or "")
                if isinstance(item, dict)
                else ""
            )
            if not isinstance(number, int) or not base:
                raise RuntimeError(f"an open PR for {owner}:{branch} has no number or base")
            found.append((str(number), base))
        if len(pulls) < _PULLS_DEFAULT_PAGE:
            return found
    raise RuntimeError(f"more than 10 pages of open PRs for {owner}:{branch}")


def queue_membership(
    repo: str, *, pr: str = "", branch: str = "", base: str = ""
) -> tuple[int, str]:
    """Whether an open PR is in its base's merge queue, from live evidence (MQ-E-LIVE).

    The one implementation behind ``ops/autonomy/queue_membership.py``: ``make pr``'s push
    guard, the execution gate and the auditor all run that command. Returns
    ``(exit code, one-line reason)``:

    - ``MEMBERSHIP_NOT_QUEUED`` (0): no open PR for ``branch``; the base is not a queue base
      in ``ops/config/merge-queue.json``; GitHub reports no live ``merge_queue`` rule (the
      reason is then the merge tool's drift warning, prefixed ``WARN:``); or, under a live
      rule, both this PR's merge-group refs and its timeline were read and neither shows it
      queued.
    - ``MEMBERSHIP_QUEUED`` (20): a live rule and either a ref
      ``refs/heads/gh-readonly-queue/<base>/pr-<n>-<sha>`` or a latest timeline event
      ``added_to_merge_queue``.
    - 21-25: a read failed (the PR, the queue file, the live rule, the refs, the timeline).
      Unknown is never "not queued".
    """
    if not pr:
        try:
            open_prs = _open_prs_for_branch(repo, branch)
        except RuntimeError as exc:
            return (
                MEMBERSHIP_PR_UNREADABLE,
                f"the open PRs for {branch!r} could not be read ({exc})",
            )
        if not open_prs:
            return MEMBERSHIP_NOT_QUEUED, f"no open PR for {repo}:{branch}"
        # A push updates every open PR on this head: any queued one or any unreadable one stops it.
        verdicts = [queue_membership(repo, pr=n, base=b) for n, b in open_prs]
        for code, line in verdicts:
            if code == MEMBERSHIP_QUEUED:
                return code, line
        for code, line in verdicts:
            if code != MEMBERSHIP_NOT_QUEUED:
                return code, line
        return MEMBERSHIP_NOT_QUEUED, "; ".join(line for _code, line in verdicts)
    if not base:
        try:
            base = pr_base(repo, pr)
        except RuntimeError as exc:
            return MEMBERSHIP_PR_UNREADABLE, f"the base of {repo}#{pr} could not be read ({exc})"
        if not base:
            return MEMBERSHIP_PR_UNREADABLE, f"{repo}#{pr} has no base branch"
    target = f"{repo}#{pr} on {base}"
    try:
        listed = (repo.lower(), base) in load_merge_queues()
    except QueueConfigError as exc:
        return MEMBERSHIP_QUEUE_FILE_UNREADABLE, f"merge-queue file {merge_queue_file()} {exc}"
    if not listed:
        return MEMBERSHIP_NOT_QUEUED, f"{target}: not a merge-queue base"
    try:
        rule = queue_rule(repo, base)
    except RuntimeError as exc:
        return (
            MEMBERSHIP_RULE_UNREADABLE,
            f"{target}: the live merge_queue rule is unreadable ({exc})",
        )
    if rule is None:
        drift = queue_drift(repo, base, False)
        return MEMBERSHIP_NOT_QUEUED, (
            f"WARN: {drift[1]}" if drift is not None else f"{target}: no live merge_queue rule"
        )
    try:
        refs = queue_refs(repo, base, pr)
    except RuntimeError as exc:
        return MEMBERSHIP_REFS_UNREADABLE, f"{target}: the merge-group refs are unreadable ({exc})"
    if refs:
        return MEMBERSHIP_QUEUED, f"{target}: in the merge queue ({refs[0]})"
    try:
        latest = _latest_queue_event(repo, pr)
    except RuntimeError as exc:
        return (
            MEMBERSHIP_TIMELINE_UNREADABLE,
            f"{target}: the REST issue timeline is unreadable ({exc})",
        )
    if latest == "added_to_merge_queue":
        return MEMBERSHIP_QUEUED, f"{target}: in the merge queue (latest timeline event: added)"
    return (
        MEMBERSHIP_NOT_QUEUED,
        f"{target}: not in the merge queue (no merge-group ref; "
        f"timeline: {latest or 'no queue event'})",
    )


#: Exit status for "a queued entry is no longer bound to its granted head".
UNBOUND_QUEUE_EXIT = 5
UNBOUND_LEDGER_NAME = "merge-queue-unbound.json"
QUEUE_POLL_SECONDS = 30
QUEUE_TIMEOUT_SECONDS = 4 * 3600

#: A clone of the target repository for the queue-tip probe, when the cwd is not one.
QUEUE_REPO_PATH_ENV = "L9_QUEUE_REPO_PATH"
#: Merge-group check conclusions that eject an entry.
_GROUP_FAILURES = frozenset({"failure", "cancelled", "timed_out", "action_required", "stale"})


# --- queue tip: does this PR merge onto what is already queued? --------------------------
#
# 2026-12-07, Cursor-Governance: #1573 and #1585 were clean against `main`, queued, and
# ejected twice each, because each conflicted with a PR queued ahead of it on a
# regenerated manifest. GitHub builds a merge group on the queue tip (main + every entry
# ahead), never on main alone, and runs no custom merge driver while doing so. The tool
# admitted them because nothing looked past main. It now probes the tip the way GitHub
# builds it (github_merge_probe) before enqueuing, holds a PR that would be ejected, and
# names the entry it collides with.


def _origin_names(repo: str, clone: Path) -> bool:
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(clone), "remote", "get-url", "origin"],  # noqa: S607
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    url = (proc.stdout or "").strip().lower().removesuffix(".git").rstrip("/")
    return proc.returncode == 0 and (
        url.endswith("/" + repo.lower()) or url.endswith(":" + repo.lower())
    )


def queue_repo_clone(repo: str) -> Path | None:
    """A local clone of ``repo`` to probe in: ``$L9_QUEUE_REPO_PATH``, else the cwd."""
    for candidate in (os.environ.get(QUEUE_REPO_PATH_ENV, ""), "."):
        if candidate and _origin_names(repo, Path(candidate)):
            return Path(candidate).resolve()
    return None


def _git_fetch(clone: Path, refspecs: list[str]) -> None:
    proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", "-C", str(clone), "fetch", "-q", "--no-tags", "origin", *refspecs],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or "").strip().splitlines()
        raise RuntimeError("git fetch failed: " + (detail[-1] if detail else str(proc.returncode)))


_GROUP_REF = re.compile(r"^refs/heads/gh-readonly-queue/(?P<base>.+)/pr-(?P<pr>[0-9]+)-[0-9a-f]+$")


def queue_groups(repo: str, base: str) -> list[tuple[str, str, str]]:
    """Live merge groups on ``base``: ``(pr, ref, commit sha)``. Raises RuntimeError.

    GitHub leaves some group refs behind after their PR merged (``pr-1140-…`` was still
    listed two weeks after #1140 merged), so only refs of PRs that are still open count:
    a stale group in the tip would invent conflicts.
    """
    # No trailing slash: GitHub answers HTTP 400 "could not be canonicalized" to one.
    prefix = f"heads/gh-readonly-queue/{base}"
    listing = _gh_rest_json(f"repos/{repo}/git/matching-refs/{urllib.parse.quote(prefix)}")
    if not isinstance(listing, list):
        raise RuntimeError(f"git/matching-refs/{prefix} returned {type(listing).__name__}")
    groups: list[tuple[str, str, str]] = []
    for item in listing:
        if not isinstance(item, dict):
            continue
        ref = str(item.get("ref") or "")
        match = _GROUP_REF.match(ref)
        sha = str(((item.get("object") or {}).get("sha")) or "").lower()
        if match and match.group("base") == base and len(sha) == 40:
            groups.append((match.group("pr"), ref, sha))
    open_prs = {
        number
        for number in {n for n, _, _ in groups}
        if str(_pull(repo, number).get("state") or "") == "open"
    }
    return [group for group in groups if group[0] in open_prs]


def queue_tip_refusal(
    repo: str, pr: str, head: str, base: str, ahead: list[tuple[str, str]]
) -> dict[str, Any] | None:
    """None when ``head`` merges onto the queue tip as GitHub would build it.

    The tip is ``base`` + every live merge group + ``ahead`` (PRs enqueued earlier in this
    run). A conflict is a MERGE_PENDING ``held`` record naming the colliding PRs and paths,
    and whether the conflict is generated-only (regenerate after the blocker merges:
    ``regen_refresh.py``). Fails closed: a tip that cannot be probed is not enqueued, since
    a PR the tool cannot clear is exactly the one the queue ejects without a reason.
    """
    import github_merge_probe  # noqa: PLC0415

    clone = queue_repo_clone(repo)
    if clone is None:
        return _pending(
            repo,
            pr,
            head,
            f"queue-tip probe unavailable: run from a clone of {repo} or set "
            f"{QUEUE_REPO_PATH_ENV}; not enqueued",
            queue_tip="unprobed",
        )
    try:
        groups = queue_groups(repo, base)
        refspecs = [f"+refs/heads/{base}:refs/remotes/origin/{base}"]
        refspecs += [f"+{ref}:refs/l9-queue-probe/{ref.split('/', 2)[2]}" for _, ref, _ in groups]
        refspecs += [f"+refs/pull/{n}/head:refs/l9-queue-probe/pull/{n}" for n, _ in ahead]
        refspecs.append(f"+refs/pull/{int(pr)}/head:refs/l9-queue-probe/pull/{int(pr)}")
        _git_fetch(clone, refspecs)
        tip_revs = [sha for _, _, sha in groups] + [sha for _, sha in ahead]
        result = github_merge_probe.probe(clone, f"origin/{base}", head, tip_revs)
    except (RuntimeError, github_merge_probe.ProbeError) as exc:
        return _pending(
            repo, pr, head, f"queue-tip probe failed ({exc}); not enqueued", queue_tip="unprobed"
        )
    if result.clean:
        return None
    owner_of = {sha: n for n, _, sha in groups} | {sha: n for n, sha in ahead}
    blockers = sorted({owner_of.get(rev, rev) for rev in result.blockers}, key=str)
    kind = "generated-only" if result.generated_only else "textual"
    who = ", ".join(f"#{b}" for b in blockers) if blockers else "the queue tip"
    advice = (
        "regenerate after the blocker merges (regen_refresh.py), then re-enqueue"
        if result.generated_only
        else "resolve against the blocker once it merges, then re-enqueue"
    )
    return _pending(
        repo,
        pr,
        head,
        f"held: would conflict ({kind}) with {who} on "
        + ", ".join(result.conflicts[:5])
        + f"; GitHub would eject it -- {advice}",
        held=True,
        queue_conflict={**result.to_dict(), "blocking_prs": blockers},
    )


def eject_cause(repo: str, pr: str, head: str) -> dict[str, Any]:
    """Why GitHub took ``repo#pr`` out of the queue, from evidence a REST surface can read.

    ``conflict`` (it no longer merges onto the base as GitHub merges), ``check_failed`` (a
    merge-group run for this PR concluded red), or ``no_visible_cause`` (neither: the group
    was invalidated or rebuilt; ``retryable``). Never raises: an unreadable cause is
    ``undetermined`` and not retried.
    """
    import github_merge_probe  # noqa: PLC0415

    try:
        base = pr_base(repo, pr)
        clone = queue_repo_clone(repo)
        if clone is not None:
            _git_fetch(
                clone,
                [
                    f"+refs/heads/{base}:refs/remotes/origin/{base}",
                    f"+refs/pull/{int(pr)}/head:refs/l9-queue-probe/pull/{int(pr)}",
                ],
            )
            result = github_merge_probe.probe(clone, f"origin/{base}", head)
            if not result.clean:
                return {
                    "eject_cause": "conflict",
                    "retryable": False,
                    "generated_only": result.generated_only,
                    "conflicted_paths": result.conflicts,
                    "eject_detail": (
                        f"conflicts with {base} on "
                        + ", ".join(result.conflicts[:5])
                        + (" (generated-only: regen_refresh.py)" if result.generated_only else "")
                    ),
                }
        runs = _gh_rest_json(f"repos/{repo}/actions/runs?event=merge_group&per_page=100")
        prefix = f"gh-readonly-queue/{base}/pr-{int(pr)}-"
        mine = [
            run
            for run in (runs or {}).get("workflow_runs") or []
            if isinstance(run, dict) and str(run.get("head_branch") or "").startswith(prefix)
        ]
        if mine:
            latest_sha = max(mine, key=lambda r: str(r.get("created_at") or "")).get("head_sha")
            failed = sorted(
                str(run.get("name") or "?")
                for run in mine
                if run.get("head_sha") == latest_sha
                and str(run.get("conclusion") or "").lower() in _GROUP_FAILURES
            )
            if failed:
                return {
                    "eject_cause": "check_failed",
                    "retryable": False,
                    "failed_checks": failed,
                    "eject_detail": "merge-group check failed: " + ", ".join(failed),
                }
        return {
            "eject_cause": "no_visible_cause",
            "retryable": clone is not None,
            "eject_detail": (
                "no conflict with the base and no red merge-group check: the group was "
                "invalidated or rebuilt; safe to re-enqueue"
                if clone is not None
                else "no red merge-group check; conflict state unknown (no local clone)"
            ),
        }
    except Exception as exc:  # noqa: BLE001 - diagnosis must never mask the eject itself
        return {"eject_cause": "undetermined", "retryable": False, "eject_detail": str(exc)}


def _rest_only() -> bool:
    """The skill's one definition of a REST-only surface (no duplicate copy here)."""
    scripts = _HERE.parent.parent / "skills" / "l9-pr-remediation" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import importlib  # noqa: PLC0415

    # Resolved from the skill's scripts directory at runtime, not from site-packages.
    protocol = importlib.import_module("protocol")
    return bool(protocol.rest_only())


def _gh_graphql(query: str, **variables: str | int) -> dict[str, Any]:
    argv = ["gh", "api", "graphql", "-f", f"query={query}"]
    for name, value in variables.items():
        # gh -f always sends a string, so a GraphQL Int! (the pull-request number)
        # is passed as a Python int and sent typed with -F. The encoding follows
        # the caller's type, never the string's content: a String! that looks
        # numeric (a repository named "123") must stay a string.
        flag = "-F" if isinstance(value, int) and not isinstance(value, bool) else "-f"
        argv += [flag, f"{name}={value}"]
    proc = subprocess.run(argv, capture_output=True, text=True, check=False)  # noqa: S603
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"gh api graphql exited {proc.returncode}")
    payload = json.loads(proc.stdout or "{}")
    if payload.get("errors"):
        raise RuntimeError(json.dumps(payload["errors"])[:500])
    return payload.get("data") or {}


def _pull(repo: str, pr: str) -> dict[str, Any]:
    view = _gh_rest_json(f"repos/{repo}/pulls/{pr}")
    if not isinstance(view, dict):
        raise RuntimeError("pull request payload was not an object")
    return view


def pr_base(repo: str, pr: str) -> str:
    entry = _probe_file_entry(repo, str(pr))
    if entry is not None:
        return str(entry.get("base") or "")
    return str((_pull(repo, pr).get("base") or {}).get("ref") or "")


def queue_rule(repo: str, base: str, pr: str = "") -> dict[str, Any] | None:
    """The base branch's ``merge_queue`` rule, or None. Raises RuntimeError when unreadable.

    ``L9_STACK_PROBE_FILE`` entries may carry ``merge_queue`` (bool) and
    ``merge_queue_method`` (default ``MERGE``) so tests stay offline.
    """
    entry = _probe_file_entry(repo, str(pr)) if pr else None
    if entry is not None:
        if not entry.get("merge_queue"):
            return None
        method = str(entry.get("merge_queue_method") or "MERGE")
        return {"type": "merge_queue", "parameters": {"merge_method": method}}
    if not base:
        raise RuntimeError("base branch is unknown")
    branch = urllib.parse.quote(base, safe="")
    listing = _gh_rest_json(f"repos/{repo}/rules/branches/{branch}")
    if not isinstance(listing, list):
        # Anything but a list (null, an object) is not "no rules": it is unreadable.
        raise RuntimeError(f"rules/branches/{base} returned {type(listing).__name__}")
    for item in listing:
        if isinstance(item, dict) and item.get("type") == "merge_queue":
            return item
    return None


def queue_state(repo: str, pr: str) -> dict[str, Any]:
    """``{"queued": True|False|None, "head": sha, "merged": bool}``. ``None`` is unobservable.

    GraphQL reads the documented ``isInMergeQueue`` and the entry's head commit.
    REST has no documented membership signal; the whole issue timeline (every
    page) is read, then read again, and the re-read's last
    ``added_to_merge_queue`` / ``removed_from_merge_queue`` event decides; an
    absence of both stays None (UNKNOWN iii in the module docstring).
    """
    if not _rest_only():
        owner, name = repo.split("/", 1)
        data = _gh_graphql(
            "query($o:String!,$n:String!,$p:Int!){repository(owner:$o,name:$n){"
            "pullRequest(number:$p){merged headRefOid isInMergeQueue autoMergeRequest{enabledAt} "
            "mergeQueueEntry{state headCommit{oid}}}}}",
            o=owner,
            n=name,
            p=int(pr),
        )
        node = ((data.get("repository") or {}).get("pullRequest")) or {}
        entry = node.get("mergeQueueEntry") or {}
        return {
            "queued": bool(node.get("isInMergeQueue")),
            "head": str(node.get("headRefOid") or "").lower(),
            "entry_head": str(((entry.get("headCommit") or {}).get("oid")) or "").lower() or None,
            "merged": bool(node.get("merged")),
            "armed": node.get("autoMergeRequest") is not None,
        }
    # One full read, then a re-read that the decision is taken on: a timeline
    # read while an entry is moving can be stale by the time it is acted on.
    _rest_queue_read(repo, pr)
    view, queued = _rest_queue_read(repo, pr)
    return {
        "queued": queued,
        "head": str((view.get("head") or {}).get("sha") or "").lower(),
        "entry_head": None,
        "merged": bool(view.get("merged")),
        "armed": view.get("auto_merge") is not None,
    }


def _timeline_events(repo: str, pr: str) -> list[Any] | None:
    """Every issue-timeline event, paged until an empty page. None when unreadable."""
    events: list[Any] = []
    page = 1
    while True:
        try:
            chunk = _gh_rest_json(f"repos/{repo}/issues/{pr}/timeline?per_page=100&page={page}")
        except RuntimeError:
            return None
        if not isinstance(chunk, list):
            return None
        if not chunk:
            return events
        events.extend(chunk)
        page += 1


def _rest_queue_read(repo: str, pr: str) -> tuple[dict[str, Any], bool | None]:
    """The pull request and its queue membership from the last queue event of the full timeline."""
    view = _pull(repo, pr)
    queued: bool | None = None
    for event in _timeline_events(repo, pr) or []:
        kind = event.get("event") if isinstance(event, dict) else None
        if kind == "added_to_merge_queue":
            queued = True
        elif kind == "removed_from_merge_queue":
            queued = False
    return view, queued


def _node_id(repo: str, pr: str) -> str:
    node = str(_pull(repo, pr).get("node_id") or "")
    if not node:
        raise RuntimeError("REST did not report the pull request node id")
    return node


#: Bounded reconciliation of a merge-async request still ``pending`` (CIR-L11).
MERGE_ASYNC_POLLS = 10
MERGE_ASYNC_POLL_SECONDS = 3.0
_HTTP_STATUS = re.compile(r"\bHTTP (\d{3})\b")


def _gh_api_capture(argv: list[str]) -> tuple[int, Any, str]:
    """(exit code, parsed JSON body or {}, stderr). gh prints the error body on stdout too."""
    proc = subprocess.run(argv, capture_output=True, text=True, check=False)  # noqa: S603
    try:
        body = json.loads(proc.stdout or "{}")
    except ValueError:
        body = {}
    return proc.returncode, body, proc.stderr or ""


def _merge_async_outcome(body: Any) -> tuple[str, dict[str, Any]]:
    if not isinstance(body, dict):
        return "", {}
    details = body.get("details") if isinstance(body.get("details"), dict) else {}
    return str(body.get("status") or "").lower(), details


def _refuse_downstack(repo: str, pr: str) -> None:
    """Refuse merge-async for a PR that is not based on the default branch (fails closed).

    GitHub documents that merge-async on a stacked PR "includes all open downstack pull
    requests". A PR based directly on the repository's default branch has none: nothing lies
    between it and the trunk. Any other base could carry downstack members whose own
    authorization at their own heads this call cannot prove, so it is refused, not sent.
    """
    view = _pull(repo, pr)
    base = view.get("base") or {}
    ref = str(base.get("ref") or "")
    default = str((base.get("repo") or {}).get("default_branch") or "")
    if not ref or not default:
        raise RuntimeError("base or default branch unreadable; downstack members unverified")
    if ref != default:
        raise RuntimeError(
            f"base '{ref}' is not the default branch '{default}': merge-async would include "
            "downstack pull requests without their own head-bound authorization"
        )


def merge_async_enqueue(repo: str, pr: str, head_sha: str, *, sleep: Any = None) -> dict[str, Any]:
    """REST ``PUT pulls/{n}/merge-async`` with ``merge_action=merge_queue`` bound to ``head_sha``.

    Documented (docs.github.com/en/rest/pulls/pulls, "Merge a pull request asynchronously"):
    ``sha`` is the head the PR must match, ``merge_action=merge_queue`` adds it to the queue,
    ``bypass_rules`` is sent false. 200 = already merged or queued, 202 = accepted
    (``details.uuid``), 409 = a request is already pending (its UUID), 400/422 = refused.
    A pending request is reconciled through ``GET pulls/{n}/merge-async/{uuid}`` ("Get the
    result of an asynchronous merge") a bounded number of times; neither 202 nor 409 is a
    queue entry. Raises RuntimeError for a refusal or a ``failed`` result; returns the
    reconciled outcome otherwise, and the caller still reads queue membership back.
    """
    import time  # noqa: PLC0415

    sleep = sleep or time.sleep
    _refuse_downstack(repo, pr)
    code, body, err = _gh_api_capture(
        [
            "gh",
            "api",
            "--method",
            "PUT",
            f"repos/{repo}/pulls/{pr}/merge-async",
            "-f",
            f"sha={head_sha}",
            "-f",
            "merge_action=merge_queue",
            "-F",
            "bypass_rules=false",
        ]
    )
    status, details = _merge_async_outcome(body)
    if code != 0:
        match = _HTTP_STATUS.search(err)
        http = match.group(1) if match else "unknown"
        if http != "409":
            message = details.get("message") or (body or {}).get("message") or err.strip()
            raise RuntimeError(f"merge-async refused (HTTP {http}): {message}")
        # An earlier request is pending: it is reconciled like a fresh 202, never taken as success.
        status = "pending"
    uuid = str(details.get("uuid") or "")
    expected = str(details.get("expected_head_sha") or "").lower()
    polls = 0
    while status == "pending" and uuid and polls < MERGE_ASYNC_POLLS:
        polls += 1
        sleep(MERGE_ASYNC_POLL_SECONDS)
        code, body, err = _gh_api_capture(
            ["gh", "api", f"repos/{repo}/pulls/{pr}/merge-async/{uuid}"]
        )
        if code != 0:
            break  # the result is unreadable: the request stays pending (unresolved)
        status, details = _merge_async_outcome(body)
        expected = str(details.get("expected_head_sha") or expected).lower()
    if status == "failed":
        raise RuntimeError(f"merge-async request failed: {details.get('message') or 'no detail'}")
    return {
        "transport": "merge-async",
        "status": status or "unknown",
        "uuid": uuid or None,
        "expected_head_sha": expected or None,
        "polls": polls,
    }


def enqueue_call(repo: str, pr: str, head_sha: str) -> dict[str, Any] | None:
    """Ask GitHub to queue ``repo#pr`` at ``head_sha``. Membership is proven by the caller.

    GraphQL ``enqueuePullRequest`` where GraphQL is served; REST merge-async on a REST-only
    surface (CIR-L11). The REST auto-merge enqueue is retired: merge-async is qualified.
    """
    if not _rest_only():
        _gh_graphql(
            "mutation($id:ID!,$h:GitObjectID!){enqueuePullRequest(input:"
            "{pullRequestId:$id,expectedHeadOid:$h}){mergeQueueEntry{id}}}",
            id=_node_id(repo, pr),
            h=head_sha,
        )
        return None
    return merge_async_enqueue(repo, pr, head_sha)


def disarm_call(repo: str, pr: str) -> None:
    """Remove an armed auto-merge (or a queue entry; UNKNOWN ii on REST)."""
    if not _rest_only():
        _gh_graphql(
            "mutation($id:ID!){disablePullRequestAutoMerge(input:{pullRequestId:$id})"
            "{clientMutationId}}",
            id=_node_id(repo, pr),
        )
        return
    if _run(["gh", "api", "--method", "DELETE", f"repos/{repo}/pulls/{pr}/ccr/auto_merge"]) != 0:
        raise RuntimeError("DELETE ccr/auto_merge failed")


def dequeue_call(repo: str, pr: str) -> None:
    if not _rest_only():
        _gh_graphql(
            "mutation($id:ID!){dequeuePullRequest(input:{id:$id}){clientMutationId}}",
            id=_node_id(repo, pr),
        )
        return
    disarm_call(repo, pr)


def board_verdict(repo: str, pr: str) -> dict[str, Any]:
    import pr_board  # noqa: PLC0415

    return pr_board.board_for(repo, str(pr))


def _unbound_ledger_path() -> Path:
    return account_home.autonomy_store(UNBOUND_LEDGER_NAME)


def _read_ledger(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def record_unbound(entry: dict[str, Any], *, path: Path | None = None) -> None:
    target = path or _unbound_ledger_path()
    ledger = _read_ledger(target)
    ledger.setdefault(str(entry["repo"]), {})[str(entry["pr"])] = entry
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _merge_async_unsettled(repo: str, pr: str, entry: Any) -> bool:
    """True while a recorded merge-async request may still run (CIR-L11).

    Only an entry that recorded a request is checked. Its documented result decides: a
    ``pending`` result, an unreadable one, or a request whose uuid was never read stays
    unsettled (unknown is not resolved).
    """
    request = entry.get("merge_async") if isinstance(entry, dict) else None
    if not isinstance(request, dict):
        return False
    uuid = str(request.get("uuid") or "")
    if not uuid:
        return True
    code, body, _err = _gh_api_capture(["gh", "api", f"repos/{repo}/pulls/{pr}/merge-async/{uuid}"])
    if code != 0:
        return True
    status, _details = _merge_async_outcome(body)
    return status not in ("failed", "merged", "enqueued")


def unbound_blockers(repo: str, *, path: Path | None = None) -> list[dict[str, Any]]:
    """Unbound entries for ``repo`` still in the queue. Entries no longer queued are cleared.

    An entry whose state cannot be read stays a blocker: unknown is not resolved.
    """
    target = path or _unbound_ledger_path()
    ledger = _read_ledger(target)
    entries = ledger.get(repo) or {}
    remaining: dict[str, Any] = {}
    for pr, entry in entries.items():
        if _merge_async_unsettled(repo, pr, entry):
            # Not queued yet is not settled: the background request can still enqueue.
            remaining[pr] = entry
            continue
        try:
            state = queue_state(repo, pr)
        except RuntimeError:
            remaining[pr] = entry
            continue
        if state.get("queued") is not False:
            remaining[pr] = entry
    if remaining != entries:
        if remaining:
            ledger[repo] = remaining
        else:
            ledger.pop(repo, None)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return list(remaining.values())


def parse_items(items: list[str]) -> list[tuple[str, str]]:
    parsed: list[tuple[str, str]] = []
    for item in items:
        pr, _, sha = item.partition("@")
        sha = sha.strip().lower()
        if not pr.strip().isdigit() or not _FULL_SHA.match(sha):
            raise ValueError(f"item {item!r} is not <pr>@<40-hex head sha>")
        parsed.append((pr.strip(), sha))
    return parsed


def _pending(repo: str, pr: str, head: str, reason: str, **extra: Any) -> dict[str, Any]:
    return {
        "status": "MERGE_PENDING",
        "repo": repo,
        "pr": int(pr),
        "granted_head": head,
        "reason": reason,
        **extra,
    }


def protected_path_refusal(repo: str, pr: str, head: str) -> dict[str, Any] | None:
    """MERGE_PENDING for a Quantum-L9/.github pull request that touches an owner-authorized
    path with no recorded operator instruction covering it (CANONICAL_LAW §6.2.26); None otherwise.

    It never reads the merge-authority switch. The instruction store is the account's, never
    an environment override. ``admit_for_queue`` rechecks the live head after this, so the
    files judged are the files of the head it enqueues.
    """
    refused = dotgithub_protected_paths.refusal(repo, pr, store=_instruction_store_path())
    if refused is None:
        return None
    detail = {key: value for key, value in refused.items() if key != "reason"}
    return _pending(repo, pr, head, f"{refused['reason']}; not enqueued", **detail)


def release_refusal(
    repo: str, pr: str, head: str, pull: dict[str, Any] | None
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """``(refusal, approval)`` for a merge that starts a release (CANONICAL_LAW 6.2.25 item 9).

    ``(None, None)`` for every other merge. A merge that starts one, or may start one, needs
    a recorded approval of that repository and version; without it nothing is changed.
    """
    if _probe_file_entry(repo, str(pr)) is not None:
        return None, None  # offline (tests): nothing is read or released
    try:
        answer = merge_release_dispatch.merge_starts_release(repo, str(pr), head, pull)
        if not answer.starts:
            return None, None
        version, what = answer.version, f"this merge starts the release of {repo} {answer.version}"
    except merge_release_dispatch.Undetermined as exc:
        version = exc.version
        what = f"whether this merge starts a release of {repo} {version or ''}".rstrip()
        what += f" is unknown ({exc})"
    approval, missing = merge_release_dispatch.recorded_approval(
        repo, str(pr), version, store=_instruction_store_path()
    )
    if approval is not None:
        return None, approval
    return (
        _pending(
            repo,
            pr,
            head,
            f"{what}, and no recorded approval covers it. Looked for: {'; '.join(missing)}. "
            + merge_release_dispatch.approval_remedy(repo, version),
            code="RELEASE_NEEDS_RECORDED_APPROVAL",
            version=version or None,
        ),
        None,
    )


def _queue_method_refusal(
    repo: str, pr: str, head: str, rule: dict[str, Any], *, preserve_ancestry: bool = False
) -> dict[str, Any] | None:
    """MERGE_PENDING when the queue's merge method would break what --run would keep.

    The queue merges with its rule's ``merge_method``, not ours, so admission
    asks ``select_merge_method`` the same question the direct path does: a PR
    that needs a merge commit (stack parent, contained head, long-lived head,
    unreadable containment) is refused by a SQUASH or REBASE queue.

    A rule that declares no method is UNKNOWN, never a guessed default: GitHub's
    REST schema (docs.github.com/en/rest/repos/rules, the ``merge_queue`` rule)
    reads "merge_method: required, string, enum: MERGE, SQUASH, REBASE" and gives
    no default, and neither "Managing a merge queue" ("Merge method: Select which
    method to use when merging queued pull requests: merge, rebase, or squash.")
    nor "Available rules for rulesets" states one. With the method unknown, a PR
    that has a stacked child is refused (the one case where the method decides
    ancestry); any other PR is admitted.
    """
    method = str(((rule.get("parameters") or {}).get("merge_method")) or "").upper()
    if preserve_ancestry and method != "MERGE":
        return _pending(
            repo,
            pr,
            head,
            f"--preserve-ancestry needs a merge commit, but the queue's merge method is "
            f"{method or 'undeclared (UNKNOWN)'}; not enqueued",
            method=ANCESTRY_SAFE,
            queue_method=method or None,
            preserve_ancestry=True,
        )
    if not method:
        try:
            _, children = _stacked_children(repo, str(pr))
        except RuntimeError as exc:
            return _pending(
                repo,
                pr,
                head,
                f"merge-queue rule declares no merge_method and the stack probe is "
                f"unavailable ({exc}); not enqueued",
            )
        if children:
            return _pending(
                repo,
                pr,
                head,
                "merge-queue rule declares no merge_method (UNKNOWN), and #"
                + str(pr)
                + " is the base of open PR(s) "
                + ", ".join(f"#{c}" for c in children)
                + ": a squash or rebase queue would orphan them; not enqueued",
                queue_method=None,
            )
        return None
    if method == "MERGE":
        return None
    try:
        selection = select_merge_method(repo, pr)
    except RuntimeError as exc:
        return _pending(repo, pr, head, f"stack probe unavailable ({exc}); not enqueued")
    if selection["method"] == ANCESTRY_SAFE:
        return _pending(
            repo,
            pr,
            head,
            f"the queue's merge method is {method}: it would {method.lower()} #{pr}, which "
            f"needs a merge commit ({selection['reason']}); not enqueued",
            method=selection["method"],
            queue_method=method,
        )
    return None


#: Set by ``main`` from ``--preserve-ancestry``; queue admission reads it when no explicit
#: value is passed, so every enqueue of that invocation demands a merge commit (#1420).
_PRESERVE_ANCESTRY = False


def admit_for_queue(
    repo: str, pr: str, head: str, *, preserve_ancestry: bool | None = None
) -> dict[str, Any] | None:
    """None when ``repo#pr`` may be enqueued at ``head``; otherwise its MERGE_PENDING record."""
    if preserve_ancestry is None:
        preserve_ancestry = _PRESERVE_ANCESTRY
    try:
        base = pr_base(repo, pr)
        rule = queue_rule(repo, base, pr)
    except RuntimeError as exc:
        return _pending(repo, pr, head, f"merge-queue rule unreadable ({exc}); not enqueued")
    drift = queue_drift(repo, base, rule is not None)
    if drift is not None and drift[0] == "warn":
        print(f"WARN: {drift[1]}", file=sys.stderr)
    if drift is not None and drift[0] == "refuse" and rule is None:
        return _pending(repo, pr, head, drift[1], queue_drift="file-unreadable")
    if rule is None:
        return _pending(
            repo,
            pr,
            head,
            f"base '{base}' has no merge_queue rule; auto-merge is never used outside a queue "
            "-- merge with --run instead",
        )
    if drift is not None and drift[0] == "refuse":
        return _pending(
            repo, pr, head, drift[1], queue_drift="live-queue-file-silent-or-unreadable"
        )
    refusal = _queue_method_refusal(repo, pr, head, rule, preserve_ancestry=preserve_ancestry)
    if refusal is not None:
        return refusal
    auth = authorization_status(repo, pr, head)
    if auth.get("status") != "AUTHORIZED":
        return _pending(repo, pr, head, str(auth.get("reason")), authorization=auth)
    board = board_verdict(repo, pr)
    if board.get("board") != "merge":
        return _pending(repo, pr, head, f"board is {board.get('board')}: {board.get('reason')}")
    protected = protected_path_refusal(repo, pr, head)
    if protected is not None:
        return protected
    try:
        live = live_head_sha(repo, pr)
    except RuntimeError as exc:
        return _pending(repo, pr, head, f"cannot recheck the live head ({exc})")
    if live != head:
        return _pending(repo, pr, head, f"head moved: granted {head}, live {live}", live_head=live)
    return None


def enqueue_one(repo: str, pr: str, head: str) -> dict[str, Any]:
    """Enqueue at ``head`` and prove membership, or disarm and report MERGE_PENDING."""
    try:
        outcome = enqueue_call(repo, pr, head) or {}
    except RuntimeError as exc:
        return _pending(repo, pr, head, f"enqueue refused ({exc})")
    try:
        state = queue_state(repo, pr)
    except RuntimeError as exc:
        state = {"queued": None, "head": "", "error": str(exc)}
    bound = state.get("head") == head and state.get("entry_head") in (None, head)
    asked = outcome.get("expected_head_sha")
    if outcome and asked and asked != head:
        # GitHub bound the request to another head than the one granted: never accept it.
        return _unbound(
            repo,
            pr,
            head,
            asked,
            reason=f"merge-async request {outcome.get('uuid')} is bound to {asked}",
            merge_async=outcome,
        )
    if state.get("queued") is True and bound:
        return {"status": "QUEUED", "repo": repo, "pr": int(pr), "granted_head": head}
    if (
        outcome.get("status") == "enqueued"
        and asked == head
        and state.get("queued") is None
        and state.get("head") == head
    ):
        # REST has no documented membership read, but the request's documented result
        # (``enqueued`` at expected_head_sha == the granted head) is one.
        return {
            "status": "QUEUED",
            "repo": repo,
            "pr": int(pr),
            "granted_head": head,
            "membership": f"merge-async {outcome.get('uuid')} enqueued",
        }
    if outcome.get("status") in ("pending", "unknown") and state.get("queued") is not True:
        # A request that may still run cannot be withdrawn (no documented cancel): it is
        # recorded unbound, so no further enqueue runs for the repository until it settles.
        return _unbound(
            repo,
            pr,
            head,
            state.get("head") or "unknown",
            reason=(
                f"merge-async request {outcome.get('uuid') or '(uuid unread)'} still "
                f"{outcome.get('status')} after reconciliation"
            ),
            merge_async=outcome,
        )
    if state.get("queued") is True:
        reason = f"queued at {state.get('entry_head') or state.get('head')}, not the granted head"
    elif state.get("queued") is None:
        reason = "queue membership could not be observed after the enqueue call"
    else:
        reason = "the pull request did not enter the queue at once (auto-merge would wait armed)"
    return withdraw(repo, pr, head, reason, observed_head=state.get("head") or "")


def _withdrawn(state: dict[str, Any]) -> bool:
    """True only when the PR is observably neither queued nor armed.

    Unknown membership (``queued`` None) is never withdrawn: ``pulls/{n}.auto_merge``
    is null while a PR sits in a merge queue, so a null ``auto_merge`` says nothing
    about the queue.
    """
    return state.get("queued") is False and state.get("armed") is not True


def withdraw(
    repo: str, pr: str, head: str, reason: str, *, observed_head: str = ""
) -> dict[str, Any]:
    """Dequeue and disarm ``repo#pr``, then prove it. MERGE_PENDING if proven, else UNBOUND.

    Every path that stops trusting a queue entry -- an enqueue not proven at the
    granted head, a head that moved, a revoked authorization, a watcher timeout --
    ends here, so no entry is ever abandoned while it might still merge.
    """
    errors: list[str] = []
    for call in (dequeue_call, disarm_call):
        try:
            call(repo, pr)
        except RuntimeError as exc:
            errors.append(f"{call.__name__}: {exc}")
    try:
        after = queue_state(repo, pr)
    except RuntimeError as exc:
        after = {"queued": None, "armed": None, "error": str(exc)}
    if after.get("merged") and (after.get("head") or "") == head:
        return _merged_record(repo, pr, head)
    if after.get("merged"):
        return _unbound(
            repo,
            pr,
            head,
            observed_head or after.get("head") or "unknown",
            reason=f"{reason}; it merged before it could be withdrawn",
            merged=True,
        )
    if after.get("queued") is True and _rest_only():
        # The REST dequeue (DELETE ccr/auto_merge) returned, yet the re-read shows
        # the PR still queued: this surface cannot dequeue. Never report success.
        entry = {
            "status": "DEQUEUE_UNSUPPORTED",
            "repo": repo,
            "pr": int(pr),
            "granted_head": head,
            "moved_head": observed_head or after.get("head") or None,
            "reason": f"{reason}; the REST dequeue left the pull request in the queue",
            "errors": errors,
        }
        record_unbound(entry)
        print(
            f"DEQUEUE_UNSUPPORTED: {repo}#{pr} is still in the merge queue after the REST "
            f"dequeue ({reason}); remove it from the queue on GitHub. No further enqueue "
            f"for {repo} until it has left the queue.",
            file=sys.stderr,
        )
        return entry
    if _withdrawn(after):
        return _pending(
            repo,
            pr,
            head,
            f"{reason}; withdrawn from the queue",
            withdrawn=True,
            moved_head=observed_head or None,
        )
    return _unbound(
        repo,
        pr,
        head,
        observed_head or after.get("head") or "unknown",
        reason=reason,
        observed_queued=after.get("queued"),
        observed_armed=after.get("armed"),
        errors=errors,
    )


def _unbound(repo: str, pr: str, head: str, moved: str, **extra: Any) -> dict[str, Any]:
    entry = {
        "status": "UNBOUND_QUEUE_ENTRY",
        "repo": repo,
        "pr": int(pr),
        "granted_head": head,
        "moved_head": moved,
        **extra,
    }
    record_unbound(entry)
    print(
        f"UNBOUND_QUEUE_ENTRY MERGE_PENDING: {repo}#{pr} (grant covers {head}, observed "
        f"{moved}) could not be proven out of the queue: {extra.get('reason', '')}. "
        f"No further enqueue for {repo} until it has left the queue.",
        file=sys.stderr,
    )
    return entry


def watch_step(repo: str, pr: str, head: str) -> dict[str, Any] | None:
    """One poll of one queued PR. None while it is still queued at the granted head."""
    try:
        state = queue_state(repo, pr)
    except RuntimeError:
        return None
    if state.get("merged"):
        observed_head = str(state.get("head") or "")
        if observed_head != head:
            return {
                "status": "UNBOUND_QUEUE_ENTRY",
                "repo": repo,
                "pr": int(pr),
                "granted_head": head,
                "observed_head": observed_head or None,
                "reason": (
                    "merged observation is not the granted head"
                    if observed_head
                    else "merged observation has no head; not certified"
                ),
            }
        return _merged_record(repo, pr, head)
    moved = state.get("head") or ""
    if state.get("queued") is not False and moved and moved != head:
        return withdraw(repo, pr, head, f"head moved to {moved} while queued", observed_head=moved)
    if state.get("queued") is not False:
        # The latest instruction wins: a cancellation after the enqueue withdraws it.
        auth = authorization_status(repo, pr, head)
        if auth.get("status") != "AUTHORIZED":
            return withdraw(
                repo,
                pr,
                head,
                f"authorization withdrawn while queued ({auth.get('reason')})",
                observed_head=moved,
            )
    if state.get("queued") is False:
        # #1455: a queue merge leaves the queue before GitHub reports the PR merged, so the
        # exit read can say "not merged" for a PR that merged. Re-read the merge before
        # calling it an eject (witness: master CTO session_01FYrDGZqNxLcMEnYvoD6VhW,
        # stack-safe-merge-queue-false-refused: REFUSED for #1455@fd600e27, merged as
        # e6b58f2a). The merge is still certified only through _merged_record's readback.
        try:
            settled = merged_state(repo, pr)
        except RuntimeError as exc:
            settled = {"readback_error": str(exc)}
        if settled.get("merged"):
            return _merged_record(repo, pr, head)
        reason = "removed from the queue without merging; remediate, then re-enqueue"
        if settled.get("readback_error"):
            reason += f" (merge re-read failed: {settled['readback_error']})"
        return {
            "status": "EJECTED",
            "repo": repo,
            "pr": int(pr),
            "granted_head": head,
            "reason": reason,
        }
    return None


# --- SSM-FRICTION 3-6: operator-visible queue state -------------------------------------------
# Each helper below is diagnostic: it never changes a merge outcome except the two refusals
# named in run_queue (an earlier conflict/check ejection at the same head, a container listed
# before a PR it contains). A failed read is reported, never guessed.

_PUSH_EVENTS = frozenset({"committed", "head_ref_force_pushed", "head_ref_restored"})


def _extras_offline() -> bool:
    return bool(os.environ.get(EXTRAS_OFFLINE_ENV, "").strip())


def _say(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


def _heartbeat_seconds() -> float:
    raw = os.environ.get(QUEUE_HEARTBEAT_ENV, "").strip()
    try:
        value = float(raw) if raw else QUEUE_HEARTBEAT_SECONDS
    except ValueError:
        return QUEUE_HEARTBEAT_SECONDS
    return value if value > 0 else QUEUE_HEARTBEAT_SECONDS


def last_queue_removal(repo: str, pr: str) -> dict[str, Any] | None:
    """The PR's latest ``removed_from_merge_queue`` timeline event, or None if it never left one.

    ``head_pushed_since`` is True when a push (``committed`` / force-push / restore) follows
    that removal on the timeline, so the removal judged an older head. Raises RuntimeError when
    a timeline page cannot be read.
    """
    if _extras_offline():
        return None
    removal: dict[str, Any] | None = None
    pushed_after = False
    for page in range(1, _TIMELINE_MAX_PAGES + 1):
        events = _gh_rest_json(
            f"repos/{repo}/issues/{int(pr)}/timeline?per_page={_PAGE_SIZE}&page={page}"
        )
        if not isinstance(events, list):
            raise RuntimeError(f"timeline page {page} returned {type(events).__name__}")
        for event in events:
            if not isinstance(event, dict):
                continue
            name = event.get("event")
            if name == "removed_from_merge_queue":
                actor = event.get("actor") if isinstance(event.get("actor"), dict) else {}
                removal = {"at": event.get("created_at"), "actor": actor.get("login")}
                pushed_after = False
            elif name in _PUSH_EVENTS and removal is not None:
                pushed_after = True
        if len(events) < _PAGE_SIZE:
            break
    else:
        raise RuntimeError(f"more than {_TIMELINE_MAX_PAGES} timeline pages")
    if removal is None:
        return None
    return {**removal, "head_pushed_since": pushed_after}


def prior_eject(repo: str, pr: str, head: str) -> dict[str, Any] | None:
    """SSM-FRICTION 4: an earlier removal from the queue, with its cause, or None.

    ``blocks`` is True only for a removal of this same head caused by a conflict or a red
    merge-group check: re-enqueueing it unchanged repeats the eject. A removal followed by a
    push, an unreadable history, or a cause that is not visible never blocks.
    """
    try:
        removal = last_queue_removal(repo, pr)
    except RuntimeError as exc:
        return {"blocks": False, "eject_cause": "undetermined", "eject_detail": str(exc)}
    if removal is None:
        return None
    if removal.get("head_pushed_since"):
        return {
            **removal,
            "blocks": False,
            "eject_cause": "superseded",
            "eject_detail": "the head was pushed after that removal",
        }
    cause = eject_cause(repo, pr, head)
    return {
        **removal,
        **cause,
        "blocks": cause.get("eject_cause") in ("conflict", "check_failed"),
    }


def group_progress(repo: str, base: str, pr: str) -> dict[str, Any] | None:
    """The PR's live merge-group ref and its sha, ``{"group": None}`` when none, None offline.

    Raises RuntimeError when the refs cannot be read.
    """
    if _extras_offline():
        return None
    prefix = queue_ref_prefix(base, pr)
    listing = _gh_rest_json(f"repos/{repo}/git/matching-refs/{urllib.parse.quote(prefix)}")
    if not isinstance(listing, list):
        raise RuntimeError(f"git/matching-refs/{prefix} returned {type(listing).__name__}")
    exact = re.compile(rf"^refs/{re.escape(prefix)}[0-9a-f]+$")
    found = [
        item
        for item in listing
        if isinstance(item, dict) and exact.match(str(item.get("ref") or ""))
    ]
    if not found:
        return {"group": None, "group_sha": None}
    ref = str(found[-1].get("ref"))
    obj = found[-1].get("object") if isinstance(found[-1].get("object"), dict) else {}
    return {"group": ref.rsplit("/", 1)[-1], "group_sha": obj.get("sha")}


def group_checks_summary(repo: str, sha: str) -> str:
    """``N pending, N failed (names), N passed`` for the merge-group commit ``sha``."""
    states = _context_states(repo, sha)
    failed = sorted(name for name, state in states.items() if state in _GROUP_FAILURES)
    passed = sum(1 for state in states.values() if state in PASSING_CHECK_CONCLUSIONS)
    pending = len(states) - passed - len(failed)
    summary = f"{pending} pending, {len(failed)} failed, {passed} passed"
    if failed:
        summary += " (failed: " + ", ".join(failed[:5]) + ")"
    return summary


def retarget_children(repo: str, pr: str) -> list[dict[str, Any]]:
    """SSM-FRICTION 5: after ``repo#pr`` merged, move every open PR based on its head to its base.

    A stack parent merges with a merge commit and keeps its head branch, so GitHub does not
    retarget the children itself. Never raises: the merge already happened, so a failure is
    recorded in the returned list and printed. ``L9_STACK_SAFE_MERGE_DRY_RUN`` prints the
    calls instead of making them.
    """
    if _extras_offline():
        return []
    try:
        pull = _pull(repo, str(pr))
        head = str((pull.get("head") or {}).get("ref") or "")
        base = str((pull.get("base") or {}).get("ref") or "")
        if not head or not base:
            raise RuntimeError("pull request reports no head or base branch")
        listing = _gh_rest_json(
            f"repos/{repo}/pulls?base={urllib.parse.quote(head, safe='')}&state=open&per_page=100"
        )
        if not isinstance(listing, list):
            raise RuntimeError(f"pulls?base={head} returned {type(listing).__name__}")
    except RuntimeError as exc:
        _say(f"WARN: {repo}#{pr} merged; stacked children not retargeted ({exc})")
        return [{"error": str(exc)}]
    dry = bool(os.environ.get("L9_STACK_SAFE_MERGE_DRY_RUN", "").strip())
    done: list[dict[str, Any]] = []
    for item in listing:
        child = item.get("number") if isinstance(item, dict) else None
        if not isinstance(child, int):
            continue
        argv = retarget_argv(repo, str(child), base)
        if dry:
            print(" ".join(argv))
            done.append({"pr": child, "from": head, "to": base, "rc": None, "dry_run": True})
            continue
        rc = int(
            subprocess.run(  # noqa: S603
                argv, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
            ).returncode
        )
        done.append({"pr": child, "from": head, "to": base, "rc": rc})
        if rc == 0:
            _say(f"RETARGETED {repo}#{child}: {head} -> {base} (#{pr} merged)")
        else:
            _say(f"WARN: retarget of {repo}#{child} onto {base} failed (rc {rc}): {' '.join(argv)}")
    return done


def containment_order_refusal(repo: str, items: list[tuple[str, str]]) -> str | None:
    """SSM-FRICTION 6: a reason when an item contains a later item's head, else None.

    A PR whose head contains another PR's head (a hidden stack: both target the same base)
    must merge after it. Listing the container first makes the contained PR merge second as a
    no-op, or eject. An unreadable comparison is not a refusal.
    """
    if _extras_offline() or len(items) < 2:
        return None
    for i, (outer, outer_head) in enumerate(items):
        for inner, inner_head in items[i + 1 :]:
            if outer_head == inner_head:
                continue
            try:
                status = compare_status(repo, inner_head, outer_head)
            except RuntimeError:
                continue
            if status in CONTAINS_STATUSES:
                return (
                    f"#{outer} contains #{inner}'s head (hidden stack): enqueue #{inner} "
                    f"before #{outer}"
                )
    return None


def containers_outside(repo: str, items: list[tuple[str, str]]) -> None:
    """Print a NOTE for each open PR that contains an item's head but is not in the set."""
    if _extras_offline():
        return
    listed = {pr for pr, _ in items}
    for pr, _ in items:
        try:
            outside = [c for c in containing_prs(repo, pr) if str(c) not in listed]
        except RuntimeError:
            continue
        if outside:
            _say(
                f"NOTE #{pr} is contained in open PR(s) "
                + ", ".join(f"#{c}" for c in outside)
                + "; that container must follow"
            )


def json_queue_view(repo: str, pr: str, selection: dict[str, Any]) -> dict[str, Any]:
    """SSM-FRICTION 2/6: what ``--json`` adds: the base's queue and the hidden-stack flag.

    On a queue-protected base ``argv``/``rest_argv`` become the enqueue that --run takes; the
    direct merge commands move to ``direct_argv``/``direct_rest_argv``, labelled unused.
    """
    view: dict[str, Any] = {}
    try:
        base = pr_base(repo, pr)
        rule = queue_rule(repo, base, pr)
    except RuntimeError as exc:
        return {"merge_queue": {"queued_base": None, "error": str(exc)}}
    containers = selection.get("containers") or []
    if containers and not _extras_offline():
        try:
            bases = {
                int(o["number"]): str((o.get("base") or {}).get("ref") or "")
                for o in open_pulls(repo)
                if isinstance(o, dict) and isinstance(o.get("number"), int)
            }
            view["hidden_stack"] = all(bases.get(int(c)) == base for c in containers)
        except (RuntimeError, ValueError) as exc:
            view["hidden_stack"] = None
            view["hidden_stack_error"] = str(exc)
    if rule is None:
        view["merge_queue"] = {"queued_base": False, "base": base}
        return view
    method = str(((rule.get("parameters") or {}).get("merge_method")) or "").upper()
    effective = method.lower() if method else None
    head = str((selection.get("authorization") or {}).get("head_sha") or "<head-sha>")
    enqueue = [
        "python3",
        str(Path(__file__).resolve()),
        "--repo",
        repo,
        "--queue",
        f"{pr}@{head}",
    ]
    view["merge_queue"] = {
        "queued_base": True,
        "base": base,
        "queue_method": method or None,
        "effective_method": effective,
    }
    view["direct_argv"] = selection.get("argv")
    view["direct_rest_argv"] = selection.get("rest_argv")
    view["direct_note"] = "not used: base is queue-protected; --run hands the PR to the merge queue"
    view["argv"] = enqueue
    view["rest_argv"] = enqueue
    view["effective_method"] = effective
    if effective != selection.get("method"):
        view["note"] = (
            f"the queue merges with {method or 'an undeclared method (UNKNOWN)'}; the selected "
            f"method '{selection.get('method')}' applies only to a direct merge"
        )
    return view


def run_queue(
    repo: str,
    items: list[tuple[str, str]],
    *,
    poll: float = QUEUE_POLL_SECONDS,
    timeout: float = QUEUE_TIMEOUT_SECONDS,
    sleep: Any = None,
    clock: Any = None,
    requeue: int = 0,
) -> list[dict[str, Any]]:
    """Enqueue ``items`` in the given order, then watch them with one watcher.

    Each item is probed against the queue tip first (``queue_tip_refusal``): a PR that
    GitHub could not build a merge group for is held, not enqueued. An EJECTED outcome
    carries ``eject_cause``. With ``requeue`` > 0, an entry ejected with no visible cause
    (no conflict with the base, no red merge-group check) is admitted and enqueued
    again, at most ``requeue`` times, at the same granted head.
    """
    import time  # noqa: PLC0415

    sleep = sleep or time.sleep
    clock = clock or time.monotonic
    blockers = unbound_blockers(repo)
    if blockers:
        return [
            _pending(
                repo,
                pr,
                head,
                "unbound queue entry outstanding for this repository: "
                + ", ".join(f"#{b['pr']}" for b in blockers),
                blockers=blockers,
            )
            for pr, head in items
        ]
    results: dict[str, dict[str, Any]] = {}
    watching: list[tuple[str, str]] = []
    ahead: list[tuple[str, str]] = []
    stopped = False

    order = containment_order_refusal(repo, items)
    if order is not None:
        return [_pending(repo, pr, head, f"set not enqueued: {order}") for pr, head in items]
    containers_outside(repo, items)
    bases: dict[str, str] = {}

    def _admit_and_enqueue(pr: str, head: str, *, check_prior: bool = True) -> dict[str, Any]:
        refusal = admit_for_queue(repo, pr, head)
        if refusal is None:
            try:
                base = pr_base(repo, pr)
            except RuntimeError as exc:
                return _pending(repo, pr, head, f"base unreadable ({exc}); not enqueued")
            bases[pr] = base
            refusal = queue_tip_refusal(repo, pr, head, base, list(ahead))
        if refusal is not None:
            return refusal
        prior = prior_eject(repo, pr, head) if check_prior else None
        if prior is not None:
            _say(
                f"NOTE #{pr} was removed from the queue at {prior.get('at') or '?'} by "
                f"{prior.get('actor') or '?'}: {prior.get('eject_cause')}: "
                f"{prior.get('eject_detail') or ''}".rstrip()
            )
            if prior.get("blocks") and requeue <= 0:
                return _pending(
                    repo,
                    pr,
                    head,
                    "removed from the queue earlier at this head "
                    f"({prior.get('eject_cause')}: {prior.get('eject_detail')}); remediate, "
                    "or pass --requeue N to enqueue it unchanged",
                    earlier_queue_removal=prior,
                    previous_eject=prior,
                )
        outcome = enqueue_one(repo, pr, head)
        if prior is not None:
            outcome = {**outcome, "earlier_queue_removal": prior, "previous_eject": prior}
        return outcome

    def _report(outcome: dict[str, Any]) -> None:
        status = str(outcome.get("status"))
        pr_no = outcome.get("pr")
        if status == "QUEUED":
            head_txt = str(outcome.get("granted_head") or "")[:12]
            _say(f"QUEUE {repo}#{pr_no}: QUEUED at {head_txt}")
        elif status == "MERGED":
            _say(f"QUEUE {repo}#{pr_no}: MERGED as {str(outcome.get('merge_commit_sha'))[:12]}")
        else:
            _say(f"QUEUE {repo}#{pr_no}: {status} — {outcome.get('reason') or ''}".rstrip(" —"))

    for pr, head in items:
        if stopped:
            results[pr] = _pending(repo, pr, head, "not enqueued: an earlier item is unbound")
            _report(results[pr])
            continue
        outcome = _admit_and_enqueue(pr, head)
        results[pr] = outcome
        _report(outcome)
        if outcome["status"] == "QUEUED":
            watching.append((pr, head))
            ahead.append((pr, head))
        elif outcome["status"] in ("UNBOUND_QUEUE_ENTRY", "DEQUEUE_UNSUPPORTED"):
            stopped = True
    requeues: dict[str, int] = {}
    started = clock()
    deadline = started + timeout
    beat = _heartbeat_seconds()
    next_beat = started + beat
    groups: dict[str, Any] = {}

    def _group(pr: str) -> dict[str, Any] | None:
        base = bases.get(pr)
        if not base:
            return None
        try:
            return group_progress(repo, base, pr)
        except RuntimeError as exc:
            return {"group": None, "group_sha": None, "error": str(exc)}

    while watching:
        heartbeat = clock() >= next_beat
        if heartbeat:
            next_beat = clock() + beat
        for pr, head in list(watching):
            outcome = watch_step(repo, pr, head)
            if outcome is None:
                progress = _group(pr)
                if progress is not None:
                    name = progress.get("group")
                    if name != groups.get(pr, "<unset>"):
                        groups[pr] = name
                        _say(
                            f"WATCH {repo}#{pr}: "
                            + (f"in merge group {name}" if name else "queued, no merge group yet")
                        )
                if heartbeat:
                    elapsed = int((clock() - started) // 60)
                    detail = "progress unreadable"
                    if progress is not None and not progress.get("error"):
                        detail = "no merge group yet"
                        if progress.get("group_sha"):
                            try:
                                detail = f"group {progress['group']}: " + group_checks_summary(
                                    repo, str(progress["group_sha"])
                                )
                            except RuntimeError:
                                detail = f"group {progress['group']}: checks unreadable"
                    _say(f"WATCH {elapsed}m {repo}#{pr} queued at {head[:12]}; {detail}")
                continue
            watching.remove((pr, head))
            if (pr, head) in ahead:
                ahead.remove((pr, head))
            if outcome.get("status") == "EJECTED":
                outcome.update(eject_cause(repo, pr, head))
                outcome["reason"] = (
                    f"{outcome['reason']} [{outcome['eject_cause']}: {outcome['eject_detail']}]"
                )
                used = requeues.get(pr, 0)
                if outcome.get("retryable") and used < requeue:
                    requeues[pr] = used + 1
                    again = _admit_and_enqueue(pr, head, check_prior=False)
                    if again.get("status") == "QUEUED":
                        print(
                            f"REQUEUED {repo}#{pr} ({used + 1}/{requeue}): "
                            + str(outcome.get("eject_detail")),
                            file=sys.stderr,
                        )
                        watching.append((pr, head))
                        ahead.append((pr, head))
                        continue
                    outcome = {**again, "previous_eject": outcome}
            if requeues.get(pr):
                outcome["requeued"] = requeues[pr]
            if outcome.get("status") == "MERGED":
                retargeted = retarget_children(repo, pr)
                if retargeted:
                    outcome["children_retargeted"] = retargeted
            results[pr] = outcome
            _report(outcome)
        if not watching:
            break
        if clock() >= deadline:
            # No entry outlives its watcher: withdraw it, or record it unbound.
            for pr, head in watching:
                results[pr] = withdraw(repo, pr, head, "still queued when the watcher timed out")
            break
        sleep(poll)
    return [results[pr] for pr, _ in items]


def queue_status_line(outcomes: list[dict[str, Any]]) -> str:
    """The one top-level status line of a queue run: what happened to the set.

    ``DEQUEUE_UNSUPPORTED`` when any entry is still queued after a dequeue that
    did not dequeue; ``REFUSED <reason>`` for the first entry that neither
    merged nor is queued (an unbound entry included); ``QUEUED`` while any is
    still queued; ``MERGED`` when every entry merged.
    """
    statuses = [str(o.get("status")) for o in outcomes]
    if "DEQUEUE_UNSUPPORTED" in statuses:
        return "DEQUEUE_UNSUPPORTED"
    for outcome in outcomes:
        status = str(outcome.get("status"))
        if status in ("MERGED", "QUEUED"):
            continue
        reason = " ".join(str(outcome.get("reason") or status.lower()).split())
        if len(outcomes) > 1:
            reason = f"#{outcome.get('pr')}: {reason}"
        return f"REFUSED {reason}"
    return "QUEUED" if "QUEUED" in statuses else "MERGED"


def _report_queue(repo: str, outcomes: list[dict[str, Any]]) -> int:
    """Print a queue run's records, then its one status line last; return the exit status."""
    print(json.dumps({"repo": repo, "queue": outcomes}, indent=2, sort_keys=True))
    print(queue_status_line(outcomes))
    statuses = {str(o.get("status")) for o in outcomes}
    if statuses & {"UNBOUND_QUEUE_ENTRY", "DEQUEUE_UNSUPPORTED"}:
        return UNBOUND_QUEUE_EXIT
    return 0 if statuses == {"MERGED"} else MERGE_PENDING_EXIT


def train_without_a_queue(repo: str, prs: list[str]) -> str | None:
    """Why ``--train`` cannot serve these pull requests, or None. Unreadable is not a refusal:
    the train refuses each one it cannot enqueue, with its own reason."""
    try:
        bases = {pr: pr_base(repo, pr) for pr in prs}
        missing = [pr for pr, base in bases.items() if queue_rule(repo, base, pr) is None]
    except RuntimeError:
        return None
    if len(missing) != len(prs):
        return None
    return (
        f"no base of {', '.join('#' + pr for pr in prs)} has a merge queue: "
        "use --batch <pr>@<head sha> ..."
    )


def _run_batch(repo: str, raw: list[str], timeout: float) -> int:
    import queue_train  # noqa: PLC0415

    try:
        items = parse_items(raw)
    except ValueError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2
    try:
        batch = queue_train.Batch(repo, items, queue_train.live_batch_tools())
    except queue_train.BatchRefused as exc:
        print(f"REFUSED: {exc}; nothing was merged", file=sys.stderr)
        return MERGE_PENDING_EXIT
    code = queue_train.run_batch(batch, timeout=timeout)
    print(json.dumps(batch.report(), indent=2, sort_keys=True))
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument("--pr", help="pull request number (not with --queue)")
    parser.add_argument(
        "--keep-branch",
        action="store_true",
        help="omit --delete-branch",
    )
    parser.add_argument(
        "--preserve-ancestry",
        action="store_true",
        help=(
            "require a merge commit (never squash), e.g. a release PR whose commit must "
            "remain an ancestor of the base; applies to --run and --queue (#1420)"
        ),
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print", action="store_true", dest="print_argv", help="print argv")
    mode.add_argument("--json", action="store_true", help="print selection JSON")
    mode.add_argument("--run", action="store_true", help="exec the selected gh pr merge")
    mode.add_argument(
        "--queue",
        nargs="+",
        metavar="PR@SHA",
        help="enqueue these PRs in this order (merge_order, bottom-up) and watch them",
    )
    mode.add_argument(
        "--train",
        nargs="+",
        metavar="PR",
        help=(
            "drive these PRs through the merge queue until merged or stopped: board, "
            "regen_refresh a generated-only conflict, enqueue at the live head, re-board "
            "an eject (queue_train.py)"
        ),
    )
    mode.add_argument(
        "--batch",
        nargs="+",
        metavar="PR@SHA",
        help=(
            "a base without a merge queue: merge these exact heads in this order, parents "
            "first, each through --run; changes no branch, runs no test, starts no CI "
            "(queue_train.py)"
        ),
    )
    parser.add_argument(
        "--head-sha",
        default="",
        help="exact head the human grant covers; required by --run",
    )
    parser.add_argument(
        "--requeue",
        type=int,
        default=0,
        metavar="N",
        help=(
            "with --queue: unblock a same-head conflict/check_failed removal, and "
            "re-enqueue an entry ejected with no visible cause up to N times"
        ),
    )
    parser.add_argument(
        "--long-lived-base",
        action="append",
        default=[],
        metavar="BRANCH",
        help="a base that is meant to last besides the default (repeatable); never a dead base",
    )
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=3,
        metavar="N",
        help="with --train: enqueues and regenerations per PR before it is stopped",
    )
    parser.add_argument(
        "--train-timeout",
        type=float,
        default=6 * 3600,
        metavar="SECONDS",
        help="with --train or --batch: stop waiting after this long",
    )
    args = parser.parse_args(argv)
    if args.run or args.queue or args.train or args.batch:
        mode = (
            MODE_TRAIN
            if args.train
            else MODE_BATCH
            if args.batch
            else MODE_QUEUE
            if args.queue
            else MODE_RUN
        )
        queued: list[str] = []
        if mode == MODE_QUEUE:
            queued = [str(item).partition("@")[0].strip() for item in args.queue]
        excluded = excluded_repository_refusal(args.repo, mode=mode, prs=queued)
        if excluded is not None:
            print(json.dumps(excluded, indent=2, sort_keys=True))
            print(f"REFUSED: {excluded['reason']}", file=sys.stderr)
            return EXCLUDED_REPOSITORY_EXIT
    global _PRESERVE_ANCESTRY  # noqa: PLW0603 - one CLI invocation, one setting (#1420)
    _PRESERVE_ANCESTRY = bool(args.preserve_ancestry)

    if args.train:
        import queue_train  # noqa: PLC0415

        if any(not str(pr).isdigit() for pr in args.train):
            parser.error("--train takes pull request numbers")
        wrong = train_without_a_queue(args.repo, [str(pr) for pr in args.train])
        if wrong is not None:
            print(f"REFUSED: {wrong}", file=sys.stderr)
            return MERGE_PENDING_EXIT
        train = queue_train.Train(
            args.repo,
            [str(pr) for pr in args.train],
            queue_train.live_tools(),
            max_attempts=max(1, args.max_attempts),
        )
        code = queue_train.run(train, timeout=args.train_timeout)
        print(json.dumps(train.report(), indent=2, sort_keys=True))
        return code
    if args.batch:
        return _run_batch(args.repo, args.batch, args.train_timeout)
    if args.queue:
        try:
            items = parse_items(args.queue)
        except ValueError as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        refused = [
            refusal
            for refusal in (
                fix_first_refusal(args.repo, pr, head)
                or merge_precondition(args.repo, pr, head)
                or protected_path_refusal(args.repo, pr, head)
                for pr, head in items
            )
            if refusal is not None
        ]
        if refused:
            # enforce: a set is enqueued whole or not at all, in its given order.
            named = {str(r["pr"]) for r in refused}
            outcomes = [
                next(r for r in refused if str(r["pr"]) == pr)
                if pr in named
                else _pending(
                    args.repo, pr, head, "not enqueued: another item failed the merge precondition"
                )
                for pr, head in items
            ]
            return _report_queue(args.repo, outcomes)
        outcomes = run_queue(args.repo, items, requeue=max(0, args.requeue))
        return _report_queue(args.repo, outcomes)
    if not args.pr:
        parser.error("--pr is required unless --queue is given")

    try:
        selection = select_merge_method(
            args.repo, args.pr, preserve_ancestry=args.preserve_ancestry
        )
    except RuntimeError as exc:
        print(f"FAIL: stack probe: {exc}", file=sys.stderr)
        return 2

    if args.json or args.run:
        selection["dead_base"] = dead_base(
            args.repo, args.pr, long_lived_bases=tuple(args.long_lived_base)
        )
        if args.run and selection["dead_base"] is not None:
            refusal = {**selection["dead_base"], "method": selection["method"]}
            print(json.dumps(refusal, indent=2, sort_keys=True))
            print(
                f"MERGE_PENDING: {args.repo}#{args.pr} not merged — {refusal['reason']}",
                file=sys.stderr,
            )
            return MERGE_PENDING_EXIT
        selection["authorization"] = authorization_status(args.repo, args.pr, args.head_sha)
    bound_sha = ""
    if args.run:
        auth = selection["authorization"]
        if auth["status"] != "AUTHORIZED":
            print(json.dumps({**auth, "method": selection["method"]}, indent=2, sort_keys=True))
            print(
                f"MERGE_PENDING: {args.repo}#{args.pr} not merged — {auth['reason']}",
                file=sys.stderr,
            )
            return MERGE_PENDING_EXIT
        bound_sha = str(auth["head_sha"])
        # A non-bypassing actor's rules, checked here because a credential that
        # can bypass them would otherwise have GitHub accept what it should refuse.
        rules_refusal = branch_rules_refusal(args.repo, args.pr, bound_sha)
        if rules_refusal is not None:
            print(
                json.dumps(
                    {**rules_refusal, "method": selection["method"]}, indent=2, sort_keys=True
                )
            )
            print(
                f"MERGE_PENDING: {args.repo}#{args.pr} not merged — {rules_refusal['reason']}",
                file=sys.stderr,
            )
            return MERGE_PENDING_EXIT
        # FIX-FIRST: every check at the bound head, required or not, before any transport.
        checks_refusal = fix_first_refusal(args.repo, args.pr, bound_sha)
        if checks_refusal is not None:
            print(
                json.dumps(
                    {**checks_refusal, "method": selection["method"]}, indent=2, sort_keys=True
                )
            )
            print(
                f"MERGE_PENDING: {args.repo}#{args.pr} not merged — {checks_refusal['reason']}",
                file=sys.stderr,
            )
            return MERGE_PENDING_EXIT
        # A queue-protected base refuses a direct merge: hand the PR to the queue.
        # An unreadable rule keeps today's direct merge, which GitHub itself
        # refuses on a queue base, so nothing merges around the queue.
        precondition = merge_precondition(args.repo, args.pr, bound_sha)
        if precondition is not None:
            print(
                json.dumps(
                    {**precondition, "method": selection["method"]}, indent=2, sort_keys=True
                )
            )
            print(
                f"MERGE_PENDING: {args.repo}#{args.pr} not merged — {precondition['reason']}",
                file=sys.stderr,
            )
            return MERGE_PENDING_EXIT
        live_read = False
        run_pull: dict[str, Any] | None = None
        try:
            if _probe_file_entry(args.repo, str(args.pr)) is None:
                run_pull = _pull(args.repo, args.pr)
                run_base = str((run_pull.get("base") or {}).get("ref") or "")
            else:
                run_base = pr_base(args.repo, args.pr)
            on_queue = queue_rule(args.repo, run_base, args.pr) is not None
            live_read = True
        except RuntimeError:
            on_queue = False
        if live_read and not on_queue:
            # Queue-file drift on a base GitHub reports without a queue (MQ-f): warn,
            # or refuse this one merge when the file cannot be read. A live queue is
            # judged in admit_for_queue.
            drift = queue_drift(args.repo, run_base, False)
            if drift is not None and drift[0] == "refuse":
                refusal = {
                    **_pending(args.repo, args.pr, bound_sha, drift[1]),
                    "method": selection["method"],
                    "queue_drift": "file-unreadable",
                }
                print(json.dumps(refusal, indent=2, sort_keys=True))
                print(
                    f"MERGE_PENDING: {args.repo}#{args.pr} not merged — {drift[1]}",
                    file=sys.stderr,
                )
                return MERGE_PENDING_EXIT
            if drift is not None:
                print(f"WARN: {drift[1]}", file=sys.stderr)
        if on_queue:
            outcomes = run_queue(args.repo, [(str(args.pr), bound_sha)])
            return _report_queue(args.repo, outcomes)
        # A merge that starts a release needs its recorded approval, before anything changes.
        unapproved, approval = release_refusal(args.repo, args.pr, bound_sha, run_pull)
        if unapproved is not None:
            print(
                json.dumps({**unapproved, "method": selection["method"]}, indent=2, sort_keys=True)
            )
            print(
                f"MERGE_PENDING: {args.repo}#{args.pr} not merged — {unapproved['reason']}",
                file=sys.stderr,
            )
            return MERGE_PENDING_EXIT
        if approval is not None:
            selection["release_approval"] = approval

    plan = merge_commit_plan(args.repo, args.pr, selection) if (args.run or args.json) else None
    if plan is not None:
        selection["merge_commit_plan"] = plan
        if args.run and plan["status"] == "MERGE_PENDING":
            print(json.dumps({**plan, "method": selection["method"]}, indent=2, sort_keys=True))
            print(
                f"MERGE_PENDING: {args.repo}#{args.pr} not merged — {plan['reason']}",
                file=sys.stderr,
            )
            return MERGE_PENDING_EXIT
    if args.run and plan is not None and plan["status"] == "SQUASH":
        dry = bool(os.environ.get("L9_STACK_SAFE_MERGE_DRY_RUN", "").strip())
        for retarget in plan["retarget"]:
            if dry:
                print(" ".join(retarget))
            elif _run(retarget) != 0:
                print(
                    json.dumps(
                        {**plan, "status": "MERGE_PENDING", "failed_retarget": retarget},
                        indent=2,
                        sort_keys=True,
                    )
                )
                print(
                    f"MERGE_PENDING: {args.repo}#{args.pr} not merged — retarget failed: "
                    + " ".join(retarget),
                    file=sys.stderr,
                )
                return MERGE_PENDING_EXIT
        selection = apply_merge_commit_plan(selection, plan)
        print(f"NOTE: {plan['reason']}", file=sys.stderr)

    command = merge_argv(
        args.repo,
        args.pr,
        delete_branch=not args.keep_branch,
        selection=selection,
        head_sha=bound_sha,
    )
    selection["argv"] = command
    selection["rest_argv"] = merge_rest_argv(args.repo, args.pr, selection["method"], bound_sha)

    if args.json:
        selection.update(json_queue_view(args.repo, str(args.pr), selection))
        print(json.dumps(selection, indent=2, sort_keys=True))
        return 0
    if args.run:
        if os.environ.get("L9_STACK_SAFE_MERGE_DRY_RUN", "").strip():
            # Print what would actually run, in attempt order, so a dry run is
            # evidence about the live path rather than about one transport.
            print(" ".join(selection["rest_argv"]))
            print(" ".join(command))
            return 0
        # `gh pr merge` also succeeds on a pull request that is merged already.
        merged_before = _merged_already(args.repo, str(args.pr))
        rc = _execute(selection, delete_branch=not args.keep_branch, head_sha=bound_sha)
        if rc != 0:
            return rc
        if merged_before is None and selection.get("merged_over_rest"):
            merged_before = False  # GitHub answered this call's own request: merged
        # "The merge command returned 0" is not "the pull request merged". Read
        # the result back from GitHub before reporting it.
        try:
            observed = merged_state(args.repo, args.pr)
        except RuntimeError as exc:
            print(
                f"UNVERIFIED: merge call succeeded but GitHub state could not be read ({exc})",
                file=sys.stderr,
            )
            return MERGE_UNVERIFIED_EXIT
        if not observed.get("merged"):
            print(
                f"UNVERIFIED: merge call succeeded but GitHub does not show {args.repo}#{args.pr} "
                "as merged",
                file=sys.stderr,
            )
            return MERGE_UNVERIFIED_EXIT
        # MC-A544: the merge is read back, so the merged head is real. A
        # declared repository gets its release dispatched when this merge brought
        # it an untagged version; any outcome, a failure included, is only
        # recorded here and never changes this MERGED result.
        release_dispatch = merge_release_dispatch.after_merge(
            args.repo,
            str(args.pr),
            observed.get("merge_commit_sha"),
            merged_before=merged_before,
        )
        children_retargeted = retarget_children(args.repo, str(args.pr))
        print(
            json.dumps(
                {
                    "status": "MERGED",
                    "repo": args.repo,
                    "pr": int(args.pr) if str(args.pr).isdigit() else args.pr,
                    "head_sha": bound_sha,
                    "merge_commit_sha": observed.get("merge_commit_sha"),
                    "merged_by": observed.get("merged_by"),
                    "method": selection["method"],
                    "authorization": selection["authorization"],
                    "release_dispatch": release_dispatch,
                    **(
                        {"release_approval": selection["release_approval"]}
                        if selection.get("release_approval")
                        else {}
                    ),
                    **(
                        {"retargeted": selection["retargeted"]}
                        if selection.get("retargeted")
                        else {}
                    ),
                    **({"children_retargeted": children_retargeted} if children_retargeted else {}),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    print(" ".join(command))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
