#!/usr/bin/env python3
"""Fleet plan for l9-pr-remediation: inventory once, then waves, assignments, acceptance.

The remediator's preflight used to be prose: one ``gh pr view --json files``
per open PR, a hand-built overlap matrix, a stack probe re-run at merge time,
and "independent PRs may be remediated in parallel" as an optional sentence.
Its only concrete parallel-launch instruction needed a root-autonomy campaign
admission token that nothing produced for a PR fleet. This module is the
deterministic owner of that gap, and deliberately nothing more:

  plan     one REST pass (parallel per-PR file fetch), stack edges, path-level
           overlap (generated-only overlap does not serialize), oldest-first
           bottom-up merge order, optional board verdicts, a receipt with a
           fingerprint so the fleet is inventoried once until a head moves.
  waves    the largest currently safe concurrent set: merge-train lanes for
           ``merge_now`` (oldest green PRs that will not conflict downstream),
           then remediation, then read-only recon/watch/poll. Mutation lanes
           admitted only when their write claims do not conflict under the
           canonical claim primitive (autonomy.runtime.claims.claim_scopes_conflict).
           Profile caps come from ops/autonomy/execution_profile.py and
           pass through unchanged (maximum_velocity). Safety is
           claim_scopes_conflict plus waves(), not a remediator clamp.
  assign   one bounded assignment packet per (PR, role) in the shape
           environment/agents/cursor-subagents/DELEGATION_CONTRACT.yaml
           requires, plus the Task prompt to launch it with.
  accept   validate one returned result document against its assignment with
           the canonical bridge (result_bridge.validate_result_against_assignment)
           and, when the assignment was recorded, the results gateway.
  model    before/after velocity counters for a fleet (serial v4.6 hot path vs
           the wave plan). A model of the prose, not a timing.

Not a scheduler: no leases, no claims registry, no admission, no capacity
accounting beyond the execution-profile caps it passes through. Not a merge
executor: it names ``merge_now`` and emits merge assignments; only
``stack_safe_merge.py --run`` merges. Not a campaign: identity fields on assignments are
run-scoped correlation keys (``lease_id`` is ``no-root-lease-<assignment>``),
which the results gateway honours because it checks a root lease only when a
runtime database is named. Program Execution is never involved.

Probe: L9_PR_FLEET_PROBE_FILE (tests / offline) or live ``gh api`` REST.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent.parent
for _path in (str(_HERE), str(_ROOT / "ops" / "scripts"), str(_ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import execution_profile  # noqa: E402
from merge_gate import MERGE_COMMAND, _gh_json  # noqa: E402
from sync_generated_artifacts import GENERATED_PATH_PREFIXES, is_generated_path  # noqa: E402

PAGE_SIZE = 100
MAX_PAGES = 20
FETCH_WORKERS = 8
RECEIPT_DIR = Path(".l9") / "pr"
FLEET_RECEIPT = "fleet.json"
ASSIGNMENT_DIR = "assignments"

#: Paths the remediator may never patch (edit axis CI_PIPELINE + secret plane).
#: fnmatch grammar of autonomy.runtime.capability_gateway.path_matches: ``*``
#: crosses ``/``, so ``.github/workflows/*`` covers every nesting level.
FORBIDDEN_PATHS = (
    ".github/workflows/*",
    ".github/actions/*",
    ".github/CODEOWNERS",
    "ops/secrets/*",
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
)

#: The in-place grant (``assign --in-place``, CANONICAL_LAW §6.2.24, ADR-0060): a
#: remediation fixes the defect on the PR that carries it, workflows and actions
#: included (in l9-ci-core they are the product). Only the secret plane and review
#: ownership stay forbidden; what may land in place is decided at publish by
#: first_publication_gate.open_pr_update_decision, which refuses a file another
#: open PR would conflict on.
IN_PLACE_FORBIDDEN_PATHS = tuple(
    path for path in FORBIDDEN_PATHS if path not in {".github/workflows/*", ".github/actions/*"}
)

ROLE_RECON = "recon"
ROLE_REMEDIATE = "pr_remediation"
ROLE_WATCH = "watch"  # live GitHub observation; not recon, never merges
KINDS = {
    "recon": ROLE_RECON,
    "remediate": ROLE_REMEDIATE,
    "watch": ROLE_WATCH,
    "merge": ROLE_REMEDIATE,  # assigned merge kind only; watchers never merge
}

#: Caps are the execution profile. Do not reintroduce a remediator clamp.
SKILL_CAP_OWNER = "ops/autonomy/execution_profile.py"

RESULT_SCHEMA_PATH = (
    "environment/agents/cursor-subagents/schemas/cursor-subagent-result.schema.json"
)


class FleetError(RuntimeError):
    """Telemetry could not be resolved. Callers plan nothing, never guess."""


# ---------------------------------------------------------------------------
# inventory
# ---------------------------------------------------------------------------


def _probe() -> dict[str, Any] | None:
    override = os.environ.get("L9_PR_FLEET_PROBE_FILE", "").strip()
    if not override:
        return None
    try:
        payload = json.loads(Path(override).expanduser().read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise FleetError(f"unreadable L9_PR_FLEET_PROBE_FILE ({exc})") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("prs"), list):
        raise FleetError("L9_PR_FLEET_PROBE_FILE must be an object with a prs list")
    return payload


def _rest_pages(path: str) -> list[Any]:
    out: list[Any] = []
    for page in range(1, MAX_PAGES + 1):
        sep = "&" if "?" in path else "?"
        try:
            body = _gh_json(["api", f"{path}{sep}per_page={PAGE_SIZE}&page={page}"])
        except RuntimeError as exc:
            raise FleetError(f"gh api {path} failed: {exc}") from exc
        if not isinstance(body, list):
            raise FleetError(f"gh api {path} returned a non-list payload")
        out.extend(body)
        if len(body) < PAGE_SIZE:
            return out
    raise FleetError(
        f"gh api {path}: pagination exceeded {MAX_PAGES} pages; refusing a partial set"
    )


def _normalize_pr(item: dict[str, Any]) -> dict[str, Any]:
    head = item.get("head") if isinstance(item.get("head"), dict) else {}
    base = item.get("base") if isinstance(item.get("base"), dict) else {}
    return {
        "number": int(item["number"]),
        "title": str(item.get("title") or ""),
        "createdAt": str(item.get("created_at") or item.get("createdAt") or ""),
        "headRefName": str(head.get("ref") or item.get("headRefName") or ""),
        "headRefOid": str(head.get("sha") or item.get("headRefOid") or ""),
        "baseRefName": str(base.get("ref") or item.get("baseRefName") or ""),
        "baseRefOid": str(base.get("sha") or item.get("baseRefOid") or item.get("base_sha") or ""),
        "isDraft": bool(item.get("draft", item.get("isDraft", False))),
        "files": [str(f) for f in item.get("files") or []],
        # Open PRs whose head this PR's head contains (``_annotate_containment``).
        "contains": sorted({int(n) for n in item.get("contains") or []}),
    }


def _fetch_files(repo: str, number: int) -> list[str]:
    rows = _rest_pages(f"repos/{repo}/pulls/{number}/files")
    return sorted({str(row.get("filename") or "") for row in rows if row.get("filename")})


def inventory(repo: str) -> list[dict[str, Any]]:
    """Open PRs with files, one pass, files fetched concurrently. Raises FleetError."""
    injected = _probe()
    if injected is not None:
        prs = [_normalize_pr(dict(item)) for item in injected["prs"]]
    else:
        rows = _rest_pages(f"repos/{repo}/pulls?state=open")
        prs = [_normalize_pr(row) for row in rows if isinstance(row, dict)]
        with ThreadPoolExecutor(max_workers=FETCH_WORKERS) as pool:
            files = list(pool.map(lambda pr: _fetch_files(repo, pr["number"]), prs))
        for pr, listing in zip(prs, files, strict=True):
            pr["files"] = listing
        _annotate_containment(repo, prs)
    for pr in prs:
        if not pr["headRefOid"] or not pr["headRefName"] or not pr["createdAt"]:
            raise FleetError(f"PR #{pr['number']} is missing head SHA, head ref, or createdAt")
    return sorted(prs, key=lambda pr: (pr["createdAt"], pr["number"]))


def fingerprint(prs: list[dict[str, Any]]) -> str:
    seed = sorted(
        (
            pr["number"],
            pr["headRefOid"],
            pr.get("baseRefName") or "",
            pr.get("baseRefOid") or "",
        )
        for pr in prs
    )
    return hashlib.sha256(json.dumps(seed, sort_keys=True).encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# topology
# ---------------------------------------------------------------------------


def _compare_status(repo: str, base_sha: str, head_sha: str) -> str:
    """GitHub's compare status of ``base_sha...head_sha`` (``ahead`` means head
    contains base). Raises FleetError when unreadable: topology is never guessed."""
    try:
        body = _gh_json(["api", f"repos/{repo}/compare/{base_sha}...{head_sha}"])
    except RuntimeError as exc:
        raise FleetError(f"gh api compare {base_sha[:12]}...{head_sha[:12]} failed: {exc}") from exc
    status = body.get("status") if isinstance(body, dict) else None
    if status not in {"ahead", "behind", "identical", "diverged"}:
        raise FleetError(f"compare {base_sha[:12]}...{head_sha[:12]} returned no status")
    return str(status)


def _annotate_containment(repo: str, prs: list[dict[str, Any]]) -> None:
    """Record, per PR, the open PRs whose head its own head contains.

    A PR based on main can still carry another open PR's commits (a stacked repair
    merged in, or a branch cut from another PR's branch). Its base names no parent,
    so without this the planner sees no stack, and a fix to the parent is never
    carried up. Only pairs that share a file and a base branch are compared (one
    REST compare each); a pair already linked by base is skipped."""
    by_head = {pr["headRefName"]: pr["number"] for pr in prs}
    by_number = {pr["number"]: pr for pr in prs}
    pairs: list[tuple[int, int]] = []
    for row in overlap_matrix(prs):
        left, right = (by_number[n] for n in row["prs"])
        if left["baseRefName"] != right["baseRefName"]:
            continue
        if (
            by_head.get(right["baseRefName"]) == left["number"]
            or by_head.get(left["baseRefName"]) == right["number"]
        ):
            continue
        pairs.append((left["number"], right["number"]))
    if not pairs:
        return

    def judge(pair: tuple[int, int]) -> tuple[int, int, str]:
        a, b = pair
        return a, b, _compare_status(repo, by_number[a]["headRefOid"], by_number[b]["headRefOid"])

    with ThreadPoolExecutor(max_workers=FETCH_WORKERS) as pool:
        verdicts = list(pool.map(judge, pairs))
    contains: dict[int, set[int]] = {pr["number"]: set(pr.get("contains") or []) for pr in prs}
    for a, b, status in verdicts:
        if status == "ahead":
            contains[b].add(a)
        elif status == "behind":
            contains[a].add(b)
    for pr in prs:
        pr["contains"] = sorted(contains[pr["number"]])


def _nearest_contained(number: int, contained: dict[int, set[int]]) -> int | None:
    """The contained PR every other contained PR of ``number`` is below; None when
    there is no single one (independent parents are not one stack)."""
    ancestors = contained.get(number) or set()
    nearest = [
        candidate
        for candidate in ancestors
        if ancestors - {candidate} <= (contained.get(candidate) or set())
    ]
    return nearest[0] if len(nearest) == 1 else None


def stack_edges(prs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """child -> parent where the child's base is another open PR's head, or, for a
    child whose base is no open PR, where its head contains another open PR's head
    (``kind: contains``; the nearest such PR is the parent)."""
    by_head = {pr["headRefName"]: pr["number"] for pr in prs}
    numbers = {pr["number"] for pr in prs}
    contained = {
        pr["number"]: {int(n) for n in pr.get("contains") or []} & (numbers - {pr["number"]})
        for pr in prs
    }
    edges = []
    for pr in prs:
        parent = by_head.get(pr["baseRefName"])
        if parent is not None and parent != pr["number"]:
            edges.append({"child": pr["number"], "parent": parent})
            continue
        nearest = _nearest_contained(pr["number"], contained)
        if nearest is not None:
            edges.append({"child": pr["number"], "parent": nearest, "kind": "contains"})
    return edges


def overlap_matrix(prs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for i, left in enumerate(prs):
        for right in prs[i + 1 :]:
            shared = sorted(set(left["files"]) & set(right["files"]))
            if not shared:
                continue
            out.append(
                {
                    "prs": [left["number"], right["number"]],
                    "files": shared,
                    "generated_only": all(is_generated_path(path) for path in shared),
                }
            )
    return out


def merge_order(prs: list[dict[str, Any]], edges: list[dict[str, Any]]) -> list[int]:
    """Oldest createdAt first, parents before their stacked children (bottom-up)."""
    parents = {edge["child"]: edge["parent"] for edge in edges}
    ordered: list[int] = []
    placed: set[int] = set()
    remaining = [pr["number"] for pr in prs]  # already createdAt-sorted
    while remaining:
        progressed = False
        for number in list(remaining):
            parent = parents.get(number)
            if parent is None or parent in placed or parent not in remaining:
                ordered.append(number)
                placed.add(number)
                remaining.remove(number)
                progressed = True
        if not progressed:
            # A cycle cannot happen on real GitHub topology; fail closed anyway.
            raise FleetError("stack topology cycle: " + ", ".join(map(str, remaining)))
    return ordered


# ---------------------------------------------------------------------------
# waves
# ---------------------------------------------------------------------------


def write_claims(
    pr: dict[str, Any], extra_surfaces: Sequence[str] | None = None
) -> list[dict[str, Any]]:
    """Exclusive write claims one remediation of this PR holds.

    Path-scoped keys use the claim plane's own grammar so overlap resolves the
    way the registry would resolve it; generated paths are omitted because a
    generated-only collision heals after merge (generated-heal.md). The branch
    key is opaque and serializes two mutators of the same head.

    ``extra_surfaces`` are audit-authorized write surfaces for this PR. They
    are claimed alongside the diff, because a remediation that may write a path
    outside ``pr["files"]`` still has to serialize against anyone else holding
    it.
    """
    paths = list(pr["files"])
    for surface in extra_surfaces or []:
        if surface not in paths:
            paths.append(surface)
    claims = [
        {"key": f"path:{path}", "mode": "write", "exclusive": True}
        for path in paths
        if not is_generated_path(path)
    ]
    claims.append({"key": f"branch:{pr['headRefName']}", "mode": "write", "exclusive": True})
    return claims


def _claims_conflict(left: list[dict[str, Any]], right: list[dict[str, Any]]) -> bool:
    from autonomy.runtime.claims import claim_scopes_conflict  # noqa: PLC0415

    for claim in left:
        for other in right:
            if claim_scopes_conflict(
                key=claim["key"],
                mode=claim["mode"],
                exclusive=bool(claim["exclusive"]),
                other_key=other["key"],
                other_mode=other["mode"],
                other_exclusive=bool(other["exclusive"]),
            ):
                return True
    return False


def profile_caps(surface: str | None = None) -> dict[str, Any]:
    """Concurrency caps from the canonical execution-profile owner. Never a local number."""
    policy = execution_profile.load_policy(_ROOT)
    resolved = surface or execution_profile.classify(os.environ, policy)
    profile = policy["profiles"][resolved]
    return {
        "surface": resolved,
        "max_parallel": int(profile["max_parallel"]),
        "max_mutation_lanes": int(profile["max_mutation_lanes"]),
        "owner": (
            "ops/autonomy/claude-execution-profiles.json via ops/autonomy/execution_profile.py"
        ),
    }


def skill_caps(profile: dict[str, Any]) -> dict[str, Any]:
    """Pass through execution-profile caps. Safety is claim_scopes_conflict + waves()."""
    profile_parallel = int(profile["max_parallel"])
    profile_lanes = int(profile["max_mutation_lanes"])
    return {
        **profile,
        "profile_max_parallel": profile_parallel,
        "profile_max_mutation_lanes": profile_lanes,
        "max_parallel": profile_parallel,
        "max_mutation_lanes": profile_lanes,
        "skill_subagent_cap": profile_parallel,
        "skill_cap_owner": SKILL_CAP_OWNER,
    }


def _overlap_partners(overlap: list[dict[str, Any]], number: int) -> set[int]:
    partners: set[int] = set()
    for item in overlap:
        if item.get("generated_only"):
            continue
        prs = [int(n) for n in item.get("prs") or []]
        if number in prs:
            partners.update(prs)
    partners.discard(number)
    return partners


def _stack_ancestors(number: int, parents: dict[int, int]) -> set[int]:
    out: set[int] = set()
    current = parents.get(number)
    while current is not None and current not in out:
        out.add(current)
        current = parents.get(current)
    return out


def _root_bases(prs: list[dict[str, Any]], parents: dict[int, int]) -> dict[int, str]:
    """Branch each PR finally lands on: the base of its bottom open stack ancestor."""
    base_of = {int(pr["number"]): str(pr.get("baseRefName") or "") for pr in prs}
    roots: dict[int, str] = {}
    for number in base_of:
        bottom, seen = number, {number}
        while parents.get(bottom) in base_of and parents[bottom] not in seen:
            bottom = parents[bottom]
            seen.add(bottom)
        roots[number] = base_of[bottom]
    return roots


def merge_now(
    prs: list[dict[str, Any]],
    *,
    edges: list[dict[str, Any]],
    overlap: list[dict[str, Any]],
    boards: dict[int, str],
    order: list[int],
) -> dict[str, Any]:
    """Oldest green PRs that may start a merge train without downstream conflict.

    A ``board=merge`` PR is ready now when every still-open stack ancestor is
    gone and every older non-generated overlap partner is either gone or
    declared leftover. Independent green PRs may start in parallel. Later
    remediations do not hold this prefix.

    An overlap holds a PR only when both land on the same root base (following
    stack chains). An older PR into another long-lived branch never meets this
    PR's merge, so this merge cannot conflict it.
    """
    open_nums = {int(pr["number"]) for pr in prs}
    parents = {int(edge["child"]): int(edge["parent"]) for edge in edges}
    roots = _root_bases(prs, parents)
    leftover = {n for n, board in boards.items() if board == "leftover"}
    ready: list[int] = []
    blocked: list[dict[str, Any]] = []
    for number in order:
        if boards.get(number) != "merge":
            continue
        blockers: list[dict[str, Any]] = []
        for pred in _stack_ancestors(number, parents):
            if pred in open_nums:
                blockers.append({"pr": pred, "reason": "stack_parent_open"})
        for pred in order:
            if pred == number:
                break
            if pred not in open_nums or pred in leftover:
                continue
            if roots.get(pred) != roots.get(number):
                continue
            if pred in _overlap_partners(overlap, number):
                blockers.append({"pr": pred, "reason": "older_nongenerated_overlap"})
        if blockers:
            blocked.append({"pr": number, "blocked_by": blockers})
        else:
            ready.append(number)
    return {"merge_now": ready, "merge_blocked": blocked}


def _mutation_waves(
    pending: list[int],
    *,
    claims: dict[int, list[dict[str, Any]]],
    lane_cap: int,
) -> list[dict[str, Any]]:
    remaining = list(pending)
    mutation_waves: list[dict[str, Any]] = []
    while remaining:
        admitted: list[int] = []
        blocked_claim: list[dict[str, Any]] = []
        blocked_cap: list[int] = []
        for number in remaining:
            if len(admitted) >= lane_cap:
                blocked_cap.append(number)
                continue
            clash = [other for other in admitted if _claims_conflict(claims[number], claims[other])]
            if clash:
                blocked_claim.append({"pr": number, "conflicts_with": clash})
                continue
            admitted.append(number)
        if not admitted:  # cap of zero would loop forever; fail closed instead
            raise FleetError("mutation lane cap admits nothing; check the execution profile")
        mutation_waves.append(
            {"remediate": admitted, "blocked_claim": blocked_claim, "blocked_cap": blocked_cap}
        )
        remaining = [number for number in remaining if number not in admitted]
    return mutation_waves


def surfaces_by_pr(raw: Any) -> dict[int, list[str]]:
    """Normalize an audit-bind ``write_surfaces`` map to int-keyed lists.

    A fleet receipt round-trips through JSON, which turns the PR numbers into
    strings; callers should not have to know which side of that they are on.
    """
    out: dict[int, list[str]] = {}
    if not isinstance(raw, dict):
        return out
    for number, paths in raw.items():
        try:
            key = int(number)
        except (TypeError, ValueError):
            continue
        if isinstance(paths, list):
            out[key] = [str(path) for path in paths]
    return out


def _held_numbers(bind: dict[str, Any]) -> list[int]:
    """PRs an audit bind holds by name: stale evidence or unmutatable blockers."""
    numbers: list[int] = []
    for key in ("held_prs", "stale_prs"):
        for raw in bind.get(key) or []:
            try:
                number = int(raw)
            except (TypeError, ValueError):
                continue
            if number not in numbers:
                numbers.append(number)
    return sorted(numbers)


def recheck_audit_bind(
    bind: dict[str, Any], live_heads: dict[int, str] | None = None
) -> dict[str, Any]:
    """Drop eligibility whose bound head no longer matches the live head."""
    if not live_heads:
        return bind
    heads = bind.get("bound_heads") or {}
    units = [unit for unit in (bind.get("eligible_units") or []) if isinstance(unit, dict)]
    kept: list[int] = []
    stale = False
    stale_numbers: list[int] = []
    for raw in bind.get("eligible_prs") or []:
        try:
            number = int(raw)
        except (TypeError, ValueError):
            continue
        bound = str(heads.get(str(number)) or heads.get(number) or "")
        if not bound:
            for unit in units:
                try:
                    if int(unit.get("pr")) == number and unit.get("head_sha"):
                        bound = str(unit.get("head_sha"))
                        break
                except (TypeError, ValueError):
                    continue
        live = str(live_heads.get(number) or "")
        if not bound or not live or bound != live:
            stale = True
            stale_numbers.append(number)
            continue
        kept.append(number)
    bind = dict(bind)
    bind["eligible_prs"] = kept
    # Losing mutation eligibility is not losing the hold: the PR whose evidence
    # went stale stays a held subject, so it cannot fall into a merge lane.
    bind["held_prs"] = sorted(set(_held_numbers(bind)) | set(stale_numbers))
    # Revoking stale mutation eligibility must not release a merge hold.
    # A stale head stays held until fresh same-head evidence resolves it.
    if stale and not bind.get("no_audit_required"):
        bind["hold_merge"] = True
        bind["reason"] = "stale_heads"
    elif bind.get("no_audit_required") is True:
        bind["hold_merge"] = False
    else:
        # An empty eligible set is the missing/stale receipt shape. Dropping
        # eligibility must not release a hold that fresh same-head evidence
        # has not cleared.
        bind["hold_merge"] = bool(bind.get("hold_merge"))
    return bind


def load_audit_bind(
    path: Path | str | None, live_heads: dict[int, str] | None = None
) -> dict[str, Any]:
    """Read ``require_audit.py`` output. Missing/unreadable evidence holds merge."""
    empty: dict[str, Any] = {
        "hold_merge": True,
        "hold_all": True,
        "eligible_prs": [],
        "held_prs": [],
        "write_surfaces": {},
        "path": None,
        "reason": "no_handoff",
    }
    if path is None:
        return empty
    bind_path = Path(path)
    if not bind_path.is_file():
        return empty
    try:
        doc = json.loads(bind_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        empty["reason"] = "unreadable_handoff"
        return empty
    if not isinstance(doc, dict):
        empty["reason"] = "unreadable_handoff"
        return empty
    if doc.get("no_audit_required") is True:
        return {
            "hold_merge": False,
            "eligible_prs": [],
            "write_surfaces": {},
            "path": str(bind_path),
            "reason": "no_audit_required",
            "no_audit_required": True,
            "hold_all": False,
            "held_prs": [],
        }
    eligible: list[int] = []
    for raw in doc.get("eligible_prs") or []:
        try:
            eligible.append(int(raw))
        except (TypeError, ValueError):
            continue
    # An audit authorizes a write surface that may sit outside the PR's own
    # file list — that is the point of an audit-bound remediation. Dropping it
    # here silently narrows the assignment to the diff.
    surfaces: dict[int, list[str]] = {}
    for unit in doc.get("eligible_units") or []:
        if not isinstance(unit, dict):
            continue
        try:
            number = int(unit.get("pr"))
        except (TypeError, ValueError):
            continue
        if number not in eligible:
            continue
        bucket = surfaces.setdefault(number, [])
        for surface in unit.get("write_surfaces") or []:
            text = str(surface or "").strip()
            if text and text not in bucket:
                bucket.append(text)
    loaded = {
        "hold_merge": bool(doc.get("hold_merge")),
        "eligible_prs": eligible,
        "eligible_units": list(doc.get("eligible_units") or []),
        "bound_heads": dict(doc.get("bound_heads") or {}),
        "write_surfaces": {number: sorted(paths) for number, paths in surfaces.items() if paths},
        "path": str(bind_path),
        "audit_id": doc.get("audit_id"),
        "reason": doc.get("reason")
        or ("same_head_mutation_eligible" if eligible else "no_handoff"),
        "no_audit_required": doc.get("no_audit_required") is True,
        "held_prs": _held_numbers(doc),
        "hold_all": doc.get("hold_all") is True,
        "cleared_prs": sorted(_int_set(doc.get("cleared_prs"))),
        "unaudited_prs": sorted(_int_set(doc.get("unaudited_prs"))),
        "states": dict(doc.get("states") or {}),
        "stale_prs": [
            int(n) for n in (doc.get("stale_prs") or []) if str(n).isdigit() or isinstance(n, int)
        ],
    }
    return recheck_audit_bind(loaded, live_heads)


def waves(
    prs: list[dict[str, Any]],
    *,
    caps: dict[str, Any],
    order: list[int] | None = None,
    boards: dict[int, str] | None = None,
    overlap: list[dict[str, Any]] | None = None,
    edges: list[dict[str, Any]] | None = None,
    force_remediate: list[int] | None = None,
    hold_merge: bool = False,
    write_surfaces: dict[int, list[str]] | None = None,
    held_prs: list[int] | None = None,
    hold_all: bool = False,
    catch_up: Sequence[int] | None = None,
    no_merge: bool = False,
) -> dict[str, Any]:
    """Assign every PR to the earliest wave in which it may safely run.

    ``catch_up`` names the PRs whose board verdict carries ``catch_up: true``; they come
    back as ``catch_up`` in ``sequence`` order (parents before children), the ordered
    lane catch_up.py runs before wave 1. ``no_merge`` (Converge without merging) empties
    every merge lane and records ``merge_disabled: true``; merge-ready PRs are reported
    in ``merge_ready_held`` and get no lane.

    Merge-train lanes take the oldest ``merge_now`` PRs first unless
    ``hold_merge`` (same-head audit-eligible units). Remaining mutation slots
    go to ``board=fix`` remediations — and to ``force_remediate`` PRs even when
    their board is ``merge`` — whose write claims conflict with no PR already
    admitted. ``leftover`` is never forced. ``board=wait`` is watch/poll only.
    Independent non-overlapping remediations launch together up to
    ``max_mutation_lanes``. Nothing here launches anything; it only names the
    largest currently safe wave under the skill cap.
    """
    by_number = {pr["number"]: pr for pr in prs}
    sequence = order or [pr["number"] for pr in prs]
    surfaces = write_surfaces or {}
    claims = {number: write_claims(by_number[number], surfaces.get(number)) for number in sequence}
    board_map = boards or {}
    leftover = {n for n, board in board_map.items() if board == "leftover"}
    forced = {int(n) for n in (force_remediate or [])} - leftover
    edge_list = edges if edges is not None else stack_edges(prs)
    overlap_list = overlap if overlap is not None else overlap_matrix(prs)
    merge_plan = (
        merge_now(prs, edges=edge_list, overlap=overlap_list, boards=board_map, order=sequence)
        if board_map
        else {"merge_now": [], "merge_blocked": []}
    )
    merge_ready = list(merge_plan["merge_now"])
    merge_ready_held: list[int] = []
    if no_merge:
        merge_ready_held = [n for n in sequence if board_map.get(n) == "merge"]
        merge_ready = []
        merge_plan = {"merge_now": [], "merge_blocked": []}
    merge_blocked_nums = [int(item["pr"]) for item in merge_plan["merge_blocked"]]
    # The hold exists to let same-head audit-eligible units remediate before
    # anything merges. Once every one of them is leftover, there is nothing
    # left to wait for, and keeping the hold would suppress merge_now for the
    # whole board forever.
    requested = [int(n) for n in (force_remediate or [])]
    # A stale or missing audit hold has no remaining eligible units. Keep it.
    # Release only when every named eligible unit is leftover.
    held = {int(n) for n in (held_prs or [])}
    hold_merge = bool(hold_merge and (forced or held or hold_all or not requested))
    if hold_merge:
        # Held subjects come from mutation eligibility, named holds (stale
        # evidence, unmutatable blockers), or every PR when the evidence names
        # none. An empty closure under a hold would hold nothing.
        closure = set(sequence) if hold_all else set(forced) | held
        changed = True
        while changed:
            changed = False
            for edge in edge_list:
                child, parent = int(edge["child"]), int(edge["parent"])
                if child in closure or parent in closure:
                    for number in (child, parent):
                        if number not in closure:
                            closure.add(number)
                            changed = True
            for item in overlap_list:
                if item.get("generated_only"):
                    continue
                nums = [int(n) for n in (item.get("prs") or [])]
                if any(n in closure for n in nums):
                    for number in nums:
                        if number not in closure:
                            closure.add(number)
                            changed = True
        held_greens = [n for n in merge_ready if n in closure]
        independent_ready = [n for n in merge_ready if n not in closure]
        merge_admitted = independent_ready[: caps["max_mutation_lanes"]]
        merge_blocked_cap = independent_ready[caps["max_mutation_lanes"] :]
    else:
        closure = set()
        held_greens = []
        merge_admitted = merge_ready[: caps["max_mutation_lanes"]]
        merge_blocked_cap = merge_ready[caps["max_mutation_lanes"] :]
    remediate_cap = max(0, caps["max_mutation_lanes"] - len(merge_admitted))
    if board_map:
        exclude = set(merge_admitted) | {
            n for n, board in board_map.items() if board in {"merge", "leftover", "wait"}
        }
        exclude -= forced
        rest = [n for n in sequence if n not in exclude and n not in forced]
        remediate_candidates = [n for n in sequence if n in forced] + rest
    else:
        remediate_candidates = list(sequence)
    if remediate_candidates and remediate_cap > 0:
        mutation_waves = _mutation_waves(
            remediate_candidates, claims=claims, lane_cap=remediate_cap
        )
    elif remediate_candidates:
        mutation_waves = [
            {
                "remediate": [],
                "blocked_claim": [],
                "blocked_cap": list(remediate_candidates),
            }
        ]
    else:
        mutation_waves = [{"remediate": [], "blocked_claim": [], "blocked_cap": []}]
    first = mutation_waves[0]
    used = len(merge_admitted) + len(first["remediate"])
    read_budget = max(0, caps["max_parallel"] - used)
    watch = [
        n
        for n in sequence
        if n not in first["remediate"]
        and (board_map.get(n) == "wait" or n in merge_blocked_nums or n in held_greens)
    ]
    recon = [
        n
        for n in sequence
        if n not in first["remediate"]
        and n not in merge_admitted
        and n not in watch
        and n not in merge_ready_held
        and board_map.get(n) != "leftover"
    ]
    watch_now = watch[:read_budget]
    recon_now = [n for n in recon if n not in watch_now][: max(0, read_budget - len(watch_now))]
    poll = [n for n in sequence if n not in merge_admitted and board_map.get(n) != "leftover"]
    return {
        "caps": caps,
        "merge_now": merge_admitted,
        "merge_blocked": merge_plan["merge_blocked"],
        "first_wave": {
            "merge": merge_admitted,
            "remediate": first["remediate"],
            "recon": recon_now,
            "watch": watch_now,
            "poll": poll,
            "launch_count": (
                len(merge_admitted) + len(first["remediate"]) + len(recon_now) + len(watch_now)
            ),
            "blocked_claim": first["blocked_claim"],
            "blocked_cap": list(first["blocked_cap"]) + merge_blocked_cap,
        },
        "mutation_waves": mutation_waves,
        "wave_count": len(mutation_waves),
        "hold_merge": hold_merge,
        "held_closure": sorted(closure),
        "force_remediate": sorted(forced),
        "catch_up": [n for n in sequence if n in {int(c) for c in (catch_up or [])}],
        "merge_disabled": bool(no_merge),
        "merge_ready_held": merge_ready_held,
    }


# ---------------------------------------------------------------------------
# plan
# ---------------------------------------------------------------------------


def merge_commands(
    prs: list[dict[str, Any]],
    *,
    edges: list[dict[str, Any]],
    order: list[int],
    verdicts: dict[str, Any] | None,
    held: Sequence[int] = (),
) -> list[dict[str, Any]]:
    """The one ``stack_safe_merge.py`` call per base for everything green and not held.

    A base with a merge queue takes ``--train``; one without takes ``--batch`` with exact
    heads. Unlike ``merge_now``, a stack is listed whole, parents first, because the batch
    merges it in that order. A PR whose open parent is not listed is left out, and so is a
    PR held by an audit finding with everything stacked on it. A base whose board could not
    be read has no mode, so it has no command: unknown is not "no queue".
    """
    by_number = {int(pr["number"]): pr for pr in prs}
    parents = {int(edge["child"]): int(edge["parent"]) for edge in edges}
    roots = _root_bases(prs, parents)
    listed: dict[str, list[int]] = {}
    queued: dict[str, set[bool | None]] = {}
    kept: set[int] = set()
    for number in order:
        verdict = (verdicts or {}).get(str(number)) or {}
        parent = parents.get(number)
        if verdict.get("board") != "merge" or number in set(held):
            continue
        if parent in by_number and parent not in kept:
            continue
        kept.add(number)
        listed.setdefault(roots[number], []).append(number)
        if parent not in by_number:
            # Only a PR that targets the root base itself saw that base's rules.
            queued.setdefault(roots[number], set()).add(verdict.get("merge_queue") is True)
    commands = []
    for base, numbers in listed.items():
        queue = queued.get(base) == {True}
        items = [
            str(n) if queue else f"{n}@{by_number[n].get('headRefOid') or ''}" for n in numbers
        ]
        commands.append({"base": base, "mode": "train" if queue else "batch", "items": items})
    return commands


def catch_up_prs(verdicts: dict[str, Any] | None) -> list[int]:
    """PRs whose board verdict names catch_up.py as owner (``catch_up: true``)."""
    out = []
    for key, verdict in (verdicts or {}).items():
        if isinstance(verdict, dict) and verdict.get("catch_up") is True:
            out.append(int(key))
    return sorted(out)


def _board_for(repo: str, number: int, cache: Any = None) -> dict[str, Any]:
    """One board verdict; ``cache`` is the batch's ``pr_board.BaseFactsCache``."""
    import pr_board  # noqa: PLC0415

    return pr_board.board_for(repo, str(number), cache=cache)


def _base_facts_cache() -> Any:
    """One ``pr_board.BaseFactsCache``: base-branch facts fetched once per base."""
    import pr_board  # noqa: PLC0415

    return pr_board.BaseFactsCache()


def plan(
    repo: str,
    *,
    with_boards: bool = False,
    surface: str | None = None,
    prior: dict[str, Any] | None = None,
    audit_bind: dict[str, Any] | None = None,
    no_merge: bool = False,
) -> dict[str, Any]:
    prs = inventory(repo)
    edges = stack_edges(prs)
    order = merge_order(prs, edges)
    overlap = overlap_matrix(prs)
    boards: dict[int, str] = {}
    verdicts: dict[str, Any] = {}
    if with_boards and prs:
        cache = _base_facts_cache()
        with ThreadPoolExecutor(max_workers=FETCH_WORKERS) as pool:
            results = list(pool.map(lambda pr: _board_for(repo, pr["number"], cache), prs))
        for pr, verdict in zip(prs, results, strict=True):
            boards[pr["number"]] = str(verdict.get("board") or "wait")
            verdicts[str(pr["number"])] = verdict
    caps = skill_caps(profile_caps(surface))
    bind = audit_bind or {"hold_merge": False, "eligible_prs": []}
    live_heads = {int(pr["number"]): str(pr.get("headRefOid") or "") for pr in prs}
    bind = recheck_audit_bind(dict(bind), live_heads)
    hold = bool(bind.get("hold_merge"))
    eligible = [int(n) for n in (bind.get("eligible_prs") or [])]
    bind_surfaces = surfaces_by_pr(bind.get("write_surfaces"))
    wave_plan = (
        waves(
            prs,
            caps=caps,
            order=order,
            boards=boards,
            overlap=overlap,
            edges=edges,
            force_remediate=eligible,
            hold_merge=hold,
            write_surfaces=bind_surfaces,
            held_prs=_held_numbers(bind),
            hold_all=bind.get("hold_all") is True,
            catch_up=catch_up_prs(verdicts),
            no_merge=no_merge,
        )
        if prs
        else None
    )
    # waves() clears the hold when every eligible unit turned out to be
    # leftover; the plan reports what was actually applied.
    hold = bool((wave_plan or {}).get("hold_merge", hold))
    stacked = {edge["child"] for edge in edges} | {edge["parent"] for edge in edges}
    conflicting = {n for item in overlap if not item["generated_only"] for n in item["prs"]}
    print_fp = fingerprint(prs)
    return {
        "repo": repo,
        "fingerprint": print_fp,
        "unchanged": bool(prior and prior.get("fingerprint") == print_fp),
        "open_prs": len(prs),
        "prs": [
            {
                **pr,
                "independent": pr["number"] not in stacked and pr["number"] not in conflicting,
                "board": boards.get(pr["number"]),
            }
            for pr in prs
        ],
        "stack_edges": edges,
        "overlap": overlap,
        "merge_order": order,
        "merge_train": (
            [n for n in order if boards.get(n) == "merge"] if with_boards and not no_merge else None
        ),
        "merge_now": (wave_plan or {}).get("merge_now") if with_boards else None,
        "merge_blocked": (wave_plan or {}).get("merge_blocked") if with_boards else None,
        "merge_commands": (
            merge_commands(
                prs,
                edges=edges,
                order=order,
                verdicts=verdicts,
                held=(wave_plan or {}).get("held_closure") or [],
            )
            if with_boards and not no_merge
            else None
        ),
        "boards": verdicts if with_boards else None,
        "waves": wave_plan,
        "velocity": velocity_model(prs, wave_plan) if wave_plan else None,
        "hold_merge": hold,
        "merge_disabled": bool(no_merge),
        "audit_bind": bind,
    }


def apply_audit_bind(
    receipt: dict[str, Any],
    bind: dict[str, Any],
    *,
    surface: str | None = None,
) -> dict[str, Any]:
    """Apply an audit bind to an existing census without a second board read."""
    prs = [dict(pr) for pr in (receipt.get("prs") or []) if isinstance(pr, dict)]
    live_heads = {int(pr["number"]): str(pr.get("headRefOid") or "") for pr in prs}
    bind = recheck_audit_bind(dict(bind), live_heads)
    boards = {
        int(pr["number"]): str(pr.get("board"))
        for pr in prs
        if pr.get("number") is not None and pr.get("board")
    }
    caps = skill_caps(profile_caps(surface))
    hold = bool(bind.get("hold_merge"))
    eligible = [int(n) for n in (bind.get("eligible_prs") or [])]
    bind_surfaces = surfaces_by_pr(bind.get("write_surfaces"))
    edges = list(receipt["stack_edges"]) if "stack_edges" in receipt else stack_edges(prs)
    overlap = list(receipt["overlap"]) if "overlap" in receipt else overlap_matrix(prs)
    order = list(receipt["merge_order"]) if "merge_order" in receipt else merge_order(prs, edges)
    wave_plan = (
        waves(
            prs,
            caps=caps,
            order=order,
            boards=boards,
            overlap=overlap,
            edges=edges,
            force_remediate=eligible,
            hold_merge=hold,
            write_surfaces=bind_surfaces,
            held_prs=_held_numbers(bind),
            hold_all=bind.get("hold_all") is True,
            catch_up=catch_up_prs(receipt.get("boards")),
            no_merge=receipt.get("merge_disabled") is True,
        )
        if prs
        else None
    )
    hold = bool((wave_plan or {}).get("hold_merge", hold))
    updated = dict(receipt)
    updated["audit_bind"] = bind
    updated["hold_merge"] = hold
    updated["waves"] = wave_plan
    if boards:
        updated["merge_now"] = (wave_plan or {}).get("merge_now")
        updated["merge_blocked"] = (wave_plan or {}).get("merge_blocked")
        updated["merge_commands"] = (
            None
            if receipt.get("merge_disabled") is True
            else merge_commands(
                prs,
                edges=edges,
                order=order,
                verdicts=receipt.get("boards"),
                held=(wave_plan or {}).get("held_closure") or [],
            )
        )
        updated["merge_train"] = (
            None
            if receipt.get("merge_disabled") is True
            else [n for n in order if boards.get(n) == "merge"]
        )
    updated["velocity"] = velocity_model(prs, wave_plan) if wave_plan else None
    return updated


def _int_set(values: Any) -> set[int]:
    out: set[int] = set()
    for raw in values or []:
        try:
            out.add(int(raw))
        except (TypeError, ValueError):
            continue
    return out


def merge_pr_bind(
    prior: dict[str, Any] | None, fresh: dict[str, Any], numbers: Sequence[int]
) -> dict[str, Any]:
    """Fold ``fresh`` evidence for ``numbers`` into the fleet's ``prior`` bind.

    Only the named PRs' entries change: every other PR keeps its eligibility, hold,
    bound head, write surfaces and units exactly as ``prior`` recorded them. The merge
    hold never relaxes here (prior OR fresh); releasing it takes a full ``apply-bind``
    over fresh evidence for the whole fleet.
    """
    named = {int(n) for n in numbers}
    base = dict(prior or {})
    merged = dict(base)
    for key in ("eligible_prs", "held_prs", "stale_prs", "cleared_prs", "unaudited_prs"):
        kept = _int_set(base.get(key)) - named
        merged[key] = sorted(kept | (_int_set(fresh.get(key)) & named))
    heads = {str(k): v for k, v in (base.get("bound_heads") or {}).items()}
    for key, value in (fresh.get("bound_heads") or {}).items():
        try:
            if int(key) in named:
                heads[str(int(key))] = value
        except (TypeError, ValueError):
            continue
    for number in named:
        if str(number) not in {str(k) for k, v in (fresh.get("bound_heads") or {}).items()}:
            heads.pop(str(number), None)
    merged["bound_heads"] = heads
    fresh_states = fresh.get("states") or {}
    merged["states"] = {
        **{k: v for k, v in (base.get("states") or {}).items() if k not in map(str, named)},
        **{k: v for k, v in fresh_states.items() if k in map(str, named)},
    }
    surfaces = {
        str(n): paths
        for n, paths in surfaces_by_pr(base.get("write_surfaces")).items()
        if n not in named
    }
    surfaces.update(
        {
            str(n): paths
            for n, paths in surfaces_by_pr(fresh.get("write_surfaces")).items()
            if n in named
        }
    )
    merged["write_surfaces"] = surfaces

    def _unit_pr(unit: Any) -> int | None:
        try:
            return int(unit.get("pr"))
        except (AttributeError, TypeError, ValueError):
            return None

    merged["eligible_units"] = [
        unit for unit in base.get("eligible_units") or [] if _unit_pr(unit) not in named
    ] + [unit for unit in fresh.get("eligible_units") or [] if _unit_pr(unit) in named]
    merged["hold_merge"] = bool(base.get("hold_merge")) or bool(fresh.get("hold_merge"))
    merged["hold_all"] = base.get("hold_all") is True
    merged["applied_prs"] = sorted(named)
    merged["reason"] = "per_pr_bind"
    return merged


def apply_pr_bind(
    receipt: dict[str, Any],
    fresh: dict[str, Any],
    numbers: Sequence[int],
    live: list[dict[str, Any]],
    *,
    surface: str | None = None,
) -> dict[str, Any]:
    """``apply-bind --pr``: fold one PR's same-head audit into the existing fleet plan.

    Each named PR must be in the census and still open; its census head is refreshed to
    the live head its audit was judged against. Every other PR's bind entry is kept
    (``merge_pr_bind``). ``launch_remediate`` names the PRs that are now mutation-eligible
    and placed in a remediate wave: launch their ``--kind remediate`` lane at once.
    """
    named = sorted({int(n) for n in numbers})
    live_heads = {int(pr["number"]): str(pr.get("headRefOid") or "") for pr in live}
    prs = [dict(pr) for pr in receipt.get("prs") or [] if isinstance(pr, dict)]
    census = {int(pr["number"]): pr for pr in prs}
    for number in named:
        if number not in census:
            raise FleetError(f"apply-bind --pr {number}: not in the fleet census; run plan again")
        if number not in live_heads:
            raise FleetError(f"apply-bind --pr {number}: no longer open")
        census[number]["headRefOid"] = live_heads[number]
    updated = apply_audit_bind(
        {**receipt, "prs": prs},
        merge_pr_bind(receipt.get("audit_bind"), fresh, named),
        surface=surface,
    )
    eligible = _int_set((updated.get("audit_bind") or {}).get("eligible_prs"))
    in_waves: set[int] = set()
    for wave in (updated.get("waves") or {}).get("mutation_waves") or []:
        in_waves |= _int_set(wave.get("remediate"))
    updated["launch_remediate"] = [n for n in named if n in eligible and n in in_waves]
    return updated


def write_receipt(payload: dict[str, Any], root: Path | None = None) -> Path:
    base = root or Path.cwd()
    path = base / RECEIPT_DIR / FLEET_RECEIPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def load_receipt(root: Path | None = None) -> dict[str, Any] | None:
    path = (root or Path.cwd()) / RECEIPT_DIR / FLEET_RECEIPT
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


# ---------------------------------------------------------------------------
# velocity model (a model of the v4.6 prose, not a timing)
# ---------------------------------------------------------------------------


def velocity_model(prs: list[dict[str, Any]], wave_plan: dict[str, Any]) -> dict[str, Any]:
    """Counters for the serial v4.6 hot path versus this wave plan.

    ``serial`` is derived from the prose the pack shipped with: one
    ``gh pr view --json files`` per PR and one ``gh pr view`` per PR for the
    stack probe at preflight, the same stack probe again before each merge,
    every PR remediated one at a time, and a foreground 15 s poll (32 snapshot
    cap) owned by the main agent after each publish. ``waves`` counts what this
    module does. Neither column is wall-clock; both are deterministic counts.
    """
    n = len(prs)
    first = wave_plan["first_wave"]
    pages = max(1, -(-n // PAGE_SIZE))
    fetch_rounds = max(1, -(-n // FETCH_WORKERS)) if n else 0
    return {
        "open_prs": n,
        "serial": {
            "remote_queries_preflight": 1 + 2 * n,
            "duplicate_stack_probes_at_merge": n,
            "first_wave_launched": min(n, 1),
            "first_wave_parallelism": min(n, 1),
            "main_agent_foreground_waits": n,
            "max_foreground_poll_snapshots": 32 * n,
        },
        "waves": {
            "remote_queries_preflight": pages + n,
            "remote_query_rounds_preflight": pages + fetch_rounds,
            "duplicate_stack_probes_at_merge": 0,
            "first_wave_launched": first["launch_count"],
            "first_wave_parallelism": first["launch_count"],
            "first_wave_mutators": len(first["remediate"]),
            "first_wave_mergers": len(first.get("merge") or []),
            "main_agent_foreground_waits": 0,
            "mutation_waves": wave_plan["wave_count"],
            "blocked_claim_first_wave": len(first["blocked_claim"]),
            "blocked_cap_first_wave": len(first["blocked_cap"]),
        },
    }


# ---------------------------------------------------------------------------
# assignments
# ---------------------------------------------------------------------------


def _run_id(explicit: str | None) -> str:
    return explicit or uuid.uuid4().hex[:8]


def _campaign_id(repo: str, run_id: str) -> str:
    return "pr-remediation-" + repo.replace("/", "-") + "-" + run_id


def _objective(kind: str, repo: str, pr: dict[str, Any]) -> str:
    number = pr["number"]
    head = pr["headRefOid"]
    if kind == "recon":
        return (
            f"Read-only diagnosis of {repo}#{number} at head {head}: failed required checks "
            "and their logs, every unresolved review thread (any author), code-review agent "
            "comments, cited files at this head. Record observed / expected / root cause / "
            "Unknown per finding with ownership on the edit axis. Change no files."
        )
    if kind == "watch":
        return (
            f"Run ops/autonomy/pr_watch.py --repo {repo} --pr {number} --head-sha {head} --json "
            "once and return its receipt. That helper is the only poller and the only writer "
            "of .l9/pr/board-"
            f"{number}.json during this wait. Require a live pr_board.py probe; a local "
            "receipt is not current unless source=live_pr_board, head_sha matches the live "
            "head, and observed_at is inside the 60-second TTL. If the live probe is denied, "
            "return blocked immediately. Stop on board=merge at this head, a required check "
            "turning red, a moved head, a closed or merged PR, or helper timeout. Never "
            "AwaitShell on a stale receipt. Never push, merge, edit repository files, or "
            "resolve threads. The parent owns the terminal result and does not foreground-poll."
        )
    if kind == "merge":
        return (
            f"Merge {repo}#{number} at head {head} via `{MERGE_COMMAND} --repo {repo} "
            f"--pr {number} --head-sha {head} --run` only (absolute paths: the lane may "
            "run in a consumer worktree). It merges under the head-bound grant the parent "
            "remediator wrote from the operator's instruction or /l9-pr-remediation invocation "
            "(authorize_merge.py --operator-instruction), or under a human GitHub record for "
            "that head (CANONICAL_LAW §6.2.13–§6.2.15). You never write a grant: never run "
            "authorize_merge.py or the instruction recorder, never post an authorization. "
            "Exit 3 is MERGE_PENDING — report it with the live head so the parent re-grants "
            "or reports it; never retry another transport. Report merged only on MERGED with "
            "GitHub's merge commit. "
            "Immediately before merge: re-run pr_board.py; re-query unresolved "
            "reviewThreads; abort if board is not merge or the head SHA moved. Never "
            "--admin, never hand-typed --squash, never gh pr update-branch, never "
            "force-push, never edit files. Watchers never merge; this assigned merge "
            "kind is the only subagent that may merge."
        )
    return (
        f"Remediate {repo}#{number} on branch {pr['headRefName']} from head {head}. "
        "1. Catch-up first: the parent ran skills/l9-pr-remediation/scripts/catch_up.py "
        "(base into head via update-branch, parent before child) and its receipt "
        ".l9/pr/catch-up.json names this PR updated, skipped or conflicted. When conflicted, "
        "your first cycle item is `git merge origin/<base>` with every conflict resolved "
        "properly (generated paths through ops/autonomy/regen_refresh.py), published on its "
        "own as cycle 0 before the fix cycle. "
        "2. Fix every visible finding now: plan every ingested finding and fix only CODEBASE "
        "clusters inside the allowed paths. Never wait for pending CI before fixing; a check "
        "still running is not a finding and blocks nothing. "
        "3. One commit, one publish: skills/l9-pr-remediation/scripts/publish_cycle.py, then "
        "`python3 ops/autonomy/l4_local.py begin` if not begun, then "
        "`python3 ops/autonomy/l4_local.py authorize-release`, then the receipt's publish "
        "command (`make pr`, or `PR_STACK=auto PR_REMEDIATE=0 make pr` for a scope-expanding "
        "child, ADR-0052), each a separate call. "
        "4. The moment your push lands, reply to and resolve every thread with "
        "`skills/l9-pr-remediation/scripts/reply_threads.py --converge --push-receipt "
        f".l9/pr/cycle-{number}.json`; do not wait for other lanes, CI or result acceptance. "
        "Thread replies are your only GitHub output: no summary or other PR comments. "
        "Never merge origin/main to 'fix' a failing required check. Never merge the PR, "
        "never force-push, never edit CI surfaces, never ask the human to unblock."
    )


def build_assignment(
    repo: str,
    pr: dict[str, Any],
    *,
    kind: str,
    run_id: str,
    graph_id: str,
    write_surfaces: Sequence[str] | None = None,
    in_place: bool = False,
) -> dict[str, Any]:
    if kind not in KINDS:
        raise FleetError(f"unknown assignment kind {kind!r}; expected one of {sorted(KINDS)}")
    role = KINDS[kind]
    number = pr["number"]
    assignment_id = f"{kind}-pr{number}-{run_id}"
    allowed = sorted(set(pr["files"]))
    if kind == "remediate":
        # Audit-authorized write surfaces are the reason an audit-bound
        # remediation can reach a path the PR does not already touch. They are
        # granted only to the kind that mutates. ``in_place`` grants the whole
        # tree minus IN_PLACE_FORBIDDEN_PATHS (CANONICAL_LAW §6.2.24).
        allowed = sorted(
            set(allowed)
            | {str(surface) for surface in (write_surfaces or [])}
            | {f"{prefix}*" for prefix in GENERATED_PATH_PREFIXES}
            | ({"*"} if in_place else set())
        )
    if kind == "merge":
        allowed = []
    if kind == "watch":
        allowed = [f".l9/pr/board-{number}.json"]
    packet = {
        "schema": "l9.pr-fleet.assignment.v1",
        "assignment_id": assignment_id,
        "kind": kind,
        "repo": repo,
        "pr": number,
        "head_ref": pr["headRefName"],
        "worktree": str(lane_worktree(repo, str(pr["headRefName"]))),
        "campaign_id": _campaign_id(repo, run_id),
        "graph_id": graph_id,
        "action_id": assignment_id,
        "agent_id": f"{role}-pr{number}-{run_id}",
        "parent_agent_id": "l9-pr-remediation-main",
        # Correlation key only. No root-autonomy lease exists for a fleet task;
        # the results gateway checks a root lease only when a runtime database
        # is named, so this value is never mistaken for one.
        "lease_id": f"no-root-lease-{assignment_id}",
        "base_sha": pr["headRefOid"],
        "role": role,
        "result_role": role,
        "subagent_role": role,
        "objective": _objective(kind, repo, pr),
        "input_artifact_ids": [],
        "allowed_paths": allowed,
        "forbidden_paths": list(
            IN_PLACE_FORBIDDEN_PATHS if in_place and kind == "remediate" else FORBIDDEN_PATHS
        ),
        "mutation": kind in {"remediate", "merge"},
        "result_kind": "PRRemediationReport" if role == ROLE_REMEDIATE else "ReconReport",
        "result_schema": RESULT_SCHEMA_PATH,
    }
    packet["cursor"] = _cursor_binding(role)
    return packet


def lane_worktree(repo: str, head_ref: str) -> Path:
    """Where a lane works on ``head_ref``: one fixed path per repository and branch.

    Recorded in the assignment so a lane needs no worktree listing: it uses this path,
    creating it with ``ops/scripts/worktree_add_wired.sh`` only when it is absent.
    ``L9_PR_WORKTREE_ROOT`` overrides the root (default ``~/.l9/pr-worktrees``)."""
    override = os.environ.get("L9_PR_WORKTREE_ROOT", "").strip()
    root = Path(override) if override else Path.home() / ".l9" / "pr-worktrees"
    safe = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in head_ref)
    return root / repo.replace("/", "__") / safe


def _cursor_binding(role: str) -> dict[str, Any]:
    """Managed Task type and background policy from their single owners."""
    try:
        from autonomy.adapters.cursor import adapter  # noqa: PLC0415

        return {
            "managed_task_type": adapter._cursor_subagent_type(role),
            "run_in_background": adapter.runs_in_background(role),
            "owner": "environment/agents/cursor-subagents/CURSOR_SUBAGENT_ROLES.yaml",
        }
    except Exception as exc:  # noqa: BLE001 - binding is advisory; report, never invent
        return {"managed_task_type": None, "run_in_background": None, "unavailable": str(exc)}


def render_prompt(packet: dict[str, Any]) -> str:
    lines = [
        "# l9-pr-remediation bounded assignment",
        "",
        f"assignment_id: {packet['assignment_id']}",
        f"repo: {packet['repo']}  pr: #{packet['pr']}  head_ref: {packet['head_ref']}",
        f"base_sha: {packet['base_sha']}",
        f"role: {packet['role']}  kind: {packet['kind']}  "
        f"mutation: {str(packet['mutation']).lower()}",
        f"campaign_id: {packet['campaign_id']}  graph_id: {packet['graph_id']}",
        f"action_id: {packet['action_id']}  agent_id: {packet['agent_id']}",
        f"lease_id: {packet['lease_id']}",
        "",
        "## Objective",
        packet["objective"],
        "",
        "## Allowed paths (exact grant; a document reporting other changed files is rejected)",
        *(f"- {path}" for path in packet["allowed_paths"]),
        "",
        "## Forbidden paths",
        *(f"- {path}" for path in packet["forbidden_paths"]),
        "",
        "## Completion",
        f"Return exactly one document conforming to {packet['result_schema']} with",
        f"result_kind {packet['result_kind']}, identity fields copied verbatim from above,",
        "files_changed truthful, validations reported as PASS/FAIL/BLOCKED/NOT_RUN, and",
        "status completed|partial|blocked|failed. Natural-language completion is invalid.",
        "Stop if the head SHA moves under you; report it as blocked.",
        "",
        "## Memory",
        "Host subagentStart runs ops/hooks/graphiti-prefetch.sh for this conversation",
        "before the write gate authorizes edits. Host subagentStop runs",
        "ops/hooks/graphiti-session-end.sh (canonical memory.close). Do not skip",
        "prefetch. Do not invent a second close path.",
    ]
    return "\n".join(lines)


def write_assignment(packet: dict[str, Any], root: Path | None = None) -> Path:
    base = root or Path.cwd()
    path = base / RECEIPT_DIR / ASSIGNMENT_DIR / f"{packet['assignment_id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(packet, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def record_lifecycle_assignment(packet: dict[str, Any], workspace: Path) -> dict[str, Any]:
    """Durable assignment receipt the results gateway loads at acceptance time."""
    from environment.agents.lifecycle import receipts  # noqa: PLC0415

    fields = {
        key: packet[key]
        for key in (
            "assignment_id",
            "campaign_id",
            "graph_id",
            "action_id",
            "agent_id",
            "parent_agent_id",
            "subagent_role",
            "result_role",
            "objective",
            "input_artifact_ids",
            "allowed_paths",
            "forbidden_paths",
            "lease_id",
            "base_sha",
        )
    }
    fields.update(
        {
            "subject_agent_id": None,
            "workspace": str(workspace),
            "repository": packet["repo"],
            "repository_class": "governed_repository",
            "surface": "cursor-ide",
        }
    )
    if receipts.assignment_path(packet["assignment_id"]).is_file():
        return receipts.load_assignment(packet["assignment_id"]) or fields
    return receipts.write_assignment(fields)


# ---------------------------------------------------------------------------
# acceptance
# ---------------------------------------------------------------------------


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise FleetError(f"unreadable {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise FleetError(f"{path} is not a JSON object")
    return data


def resolve_assignment(ref: str, root: Path | None = None) -> dict[str, Any]:
    path = Path(ref)
    if not path.is_file():
        path = (root or Path.cwd()) / RECEIPT_DIR / ASSIGNMENT_DIR / f"{ref}.json"
    if not path.is_file():
        raise FleetError(f"assignment not found: {ref}")
    return _load_json(path)


def accept(
    packet: dict[str, Any],
    document: dict[str, Any],
    *,
    host_status: str = "completed",
    use_gateway: bool = True,
) -> dict[str, Any]:
    """Judge one result document against its assignment. Never infers success.

    The canonical bridge decides structural validity, identity correlation,
    role, writable scope, and read-only-role change claims. The results gateway
    then writes the durable acceptance receipt when the assignment was
    recorded. A partial, blocked, or failed document that correlates is
    accepted as evidence with its own status preserved, never as completion.
    """
    from environment.agents.results.adapters import cursor_subagent  # noqa: PLC0415

    bridge = cursor_subagent.result_bridge
    spec = {
        "campaign_id": packet["campaign_id"],
        "graph_id": packet["graph_id"],
        "action_id": packet["action_id"],
        "agent_id": packet["agent_id"],
        "lease_id": packet["lease_id"],
        "base_sha": packet["base_sha"],
        "role": packet["role"],
        "allowed_paths": list(packet["allowed_paths"]),
        "action_allowed_paths": [],
        "forbidden_paths": list(packet["forbidden_paths"]),
    }
    try:
        normalized = bridge.validate_result_against_assignment(document, spec)
    except bridge.ResultValidationError as exc:
        return {
            "status": "REJECTED",
            "reason": str(exc),
            "assignment_id": packet["assignment_id"],
            "document_status": document.get("status") if isinstance(document, dict) else None,
        }
    outcome: dict[str, Any] = {
        "status": "ACCEPTED" if normalized["status"] == "completed" else "ACCEPTED_INCOMPLETE",
        "reason": "ok",
        "assignment_id": packet["assignment_id"],
        "document_status": normalized["status"],
        "files_changed": list(normalized["deliverable"]["files_changed"]),
        "validations": list(normalized["deliverable"]["validations"]),
        "artifact_digest": normalized["provenance"]["artifact_digest"],
        "gateway": None,
    }
    if use_gateway:
        outcome["gateway"] = _gateway_accept(packet, normalized, host_status)
        gateway_status = str(outcome["gateway"].get("status") or "")
        if gateway_status == "REJECTED":
            outcome["status"] = "REJECTED"
            outcome["reason"] = str(outcome["gateway"].get("reason") or "gateway rejected")
    return outcome


def _gateway_accept(
    packet: dict[str, Any], normalized: dict[str, Any], host_status: str
) -> dict[str, Any]:
    from environment.agents.lifecycle import receipts  # noqa: PLC0415
    from environment.agents.results import gateway  # noqa: PLC0415

    if receipts.load_assignment(packet["assignment_id"]) is None:
        return {"status": "SKIPPED", "reason": "assignment not recorded; bridge verdict stands"}
    return_receipt = {
        "assignment_id": packet["assignment_id"],
        "status": "RETURNED",
        "campaign_id": packet["campaign_id"],
        "graph_id": packet["graph_id"],
        "action_id": packet["action_id"],
        "agent_id": packet["agent_id"],
        "lease_id": packet["lease_id"],
        "base_sha": packet["base_sha"],
        "parent_agent_id": packet["parent_agent_id"],
        "surface": "cursor-ide",
        "result_role": packet["result_role"],
        "host_status": host_status,
    }
    receipt = gateway.accept(return_receipt=return_receipt, surface_result=normalized)
    return {
        "status": str(receipt.get("status") or ""),
        "reason": str(receipt.get("reason") or ""),
        "result_id": receipt.get("result_id"),
        "receipt_digest": receipt.get("receipt_digest"),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _print(payload: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True, default=str))
        return
    print(json.dumps(payload, sort_keys=True, default=str))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan", help="inventory once, topology, waves, receipt")
    p_plan.add_argument("--repo", required=True, help="owner/name")
    p_plan.add_argument("--board", action="store_true", help="attach pr_board.py verdicts")
    p_plan.add_argument("--surface", choices=["cursor", "claude_local", "claude_cloud"])
    p_plan.add_argument("--json", action="store_true")
    p_plan.add_argument("--no-receipt", action="store_true")
    p_plan.add_argument(
        "--audit-bind",
        type=Path,
        help="require_audit.py receipt; same-head eligible units hold merge",
    )
    p_plan.add_argument(
        "--no-merge",
        action="store_true",
        help="Converge without merging: empty every merge lane, record merge_disabled",
    )

    p_apply = sub.add_parser(
        "apply-bind",
        help="apply an audit bind to the existing fleet receipt without a second board census",
    )
    p_apply.add_argument("--repo", required=True, help="owner/name")
    p_apply.add_argument("--audit-bind", type=Path, required=True)
    p_apply.add_argument(
        "--pr",
        type=int,
        action="append",
        default=[],
        help="repeatable: fold only these PRs' evidence into the fleet bind, keep the rest",
    )
    p_apply.add_argument("--surface", choices=["cursor", "claude_local", "claude_cloud"])
    p_apply.add_argument("--json", action="store_true")
    p_apply.add_argument("--no-receipt", action="store_true")

    p_assign = sub.add_parser("assign", help="emit bounded assignments for a wave")
    p_assign.add_argument("--repo", required=True)
    p_assign.add_argument("--pr", type=int, action="append", default=[], help="repeatable")
    p_assign.add_argument("--kind", choices=sorted(KINDS), required=True)
    p_assign.add_argument("--run-id", default=None)
    p_assign.add_argument("--record", action="store_true", help="write lifecycle assignment")
    p_assign.add_argument("--prompt", action="store_true", help="print the Task prompt")
    p_assign.add_argument("--json", action="store_true")
    p_assign.add_argument(
        "--in-place",
        action="store_true",
        help="remediate: grant the whole tree minus the secret plane; the publish gate "
        "decides what lands on the PR (CANONICAL_LAW §6.2.24, ADR-0060)",
    )

    p_accept = sub.add_parser("accept", help="judge a returned result document")
    p_accept.add_argument("--assignment", required=True, help="assignment id or path")
    p_accept.add_argument("--result", required=True, type=Path)
    p_accept.add_argument("--host-status", default="completed")
    p_accept.add_argument("--no-gateway", action="store_true")
    p_accept.add_argument("--json", action="store_true")

    p_model = sub.add_parser("model", help="before/after velocity counters")
    p_model.add_argument("--repo", required=True)
    p_model.add_argument("--surface", choices=["cursor", "claude_local", "claude_cloud"])
    p_model.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            prior = load_receipt()
            payload = plan(
                args.repo,
                with_boards=args.board,
                surface=args.surface,
                prior=prior,
                audit_bind=load_audit_bind(args.audit_bind),
                no_merge=args.no_merge,
            )
            if not args.no_receipt:
                payload["receipt"] = str(write_receipt(payload))
            _print(payload, args.json)
            return 0
        if args.command == "apply-bind":
            fleet = load_receipt()
            if fleet is None or fleet.get("repo") != args.repo:
                raise FleetError("apply-bind requires the existing fleet receipt for this repo")
            live = inventory(args.repo)
            if args.pr:
                # One PR's audit landed: judge only its head. Other PRs' heads move as
                # their own lanes publish, and that must not force a fleet re-plan.
                payload = apply_pr_bind(
                    fleet, load_audit_bind(args.audit_bind), args.pr, live, surface=args.surface
                )
            else:
                if fleet.get("fingerprint") != fingerprint(live):
                    raise FleetError(
                        "apply-bind refused: fleet fingerprint changed; run plan again"
                    )
                payload = apply_audit_bind(
                    fleet,
                    load_audit_bind(args.audit_bind),
                    surface=args.surface,
                )
            if not args.no_receipt:
                payload["receipt"] = str(write_receipt(payload))
            _print(payload, args.json)
            return 0
        if args.command == "assign":
            fleet = load_receipt()
            if fleet is None or fleet.get("repo") != args.repo:
                fleet = plan(args.repo)
                write_receipt(fleet)
            by_number = {int(pr["number"]): pr for pr in fleet["prs"]}
            numbers = args.pr or [
                int(n)
                for n in (fleet.get("waves") or {})
                .get("first_wave", {})
                .get(
                    {
                        "recon": "recon",
                        "remediate": "remediate",
                        "watch": "watch",
                        "merge": "merge",
                    }[args.kind],
                    [],
                )
            ]
            if args.kind == "merge" and fleet.get("merge_disabled") is True:
                raise FleetError(
                    "the fleet plan is Converge without merging (merge_disabled); no merge lane"
                )
            if args.kind == "merge" and args.pr:
                allowed = {
                    int(n)
                    for n in (fleet.get("waves") or {}).get("first_wave", {}).get("merge", [])
                }
                extra = [n for n in numbers if n not in allowed]
                if extra:
                    raise FleetError(
                        f"explicit merge PR(s) {extra} are not in first_wave.merge "
                        f"{sorted(allowed)}"
                    )
            run_id = _run_id(args.run_id)
            # A fleet receipt is JSON, so the PR keys came back as strings.
            bind_surfaces = surfaces_by_pr((fleet.get("audit_bind") or {}).get("write_surfaces"))
            packets = []
            for number in numbers:
                if number not in by_number:
                    raise FleetError(f"PR #{number} is not in the fleet receipt")
                packet = build_assignment(
                    args.repo,
                    by_number[number],
                    kind=args.kind,
                    run_id=run_id,
                    graph_id=str(fleet["fingerprint"]),
                    write_surfaces=bind_surfaces.get(number),
                    in_place=bool(getattr(args, "in_place", False)),
                )
                written = write_assignment(packet)
                if not written.is_file():
                    raise FleetError(
                        f"assign failed: assignment file missing at {written} "
                        f"(.l9/pr/{ASSIGNMENT_DIR}/ must exist before Task launch)"
                    )
                packet["path"] = str(written)
                if args.record:
                    record_lifecycle_assignment(packet, Path.cwd())
                    if not written.is_file():
                        raise FleetError(
                            f"--record failed: assignment file missing at {written} "
                            "before Task launch"
                        )
                    packet["lifecycle_recorded"] = True
                if args.prompt:
                    packet["prompt"] = render_prompt(packet)
                packets.append(packet)
            _print({"run_id": run_id, "assignments": packets}, args.json)
            return 0
        if args.command == "accept":
            packet = resolve_assignment(args.assignment)
            document = _load_json(args.result)
            outcome = accept(
                packet, document, host_status=args.host_status, use_gateway=not args.no_gateway
            )
            _print(outcome, args.json)
            return 0 if outcome["status"] != "REJECTED" else 1
        if args.command == "model":
            payload = plan(args.repo, surface=args.surface)
            _print(payload.get("velocity") or {}, args.json)
            return 0
    except FleetError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())


# Qualification run; removed before this merges (see #2410).
