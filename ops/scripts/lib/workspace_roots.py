#!/usr/bin/env python3
"""One answer to: which repositories is this session working in?

A cloud container puts several repositories side by side under a single
workspace root, and `WORKSPACE` then names the *container*, not a checkout.
Three bootstrap planes consume that value. Only one of them — memory hydration
— ever iterated the repositories inside it; the other two acted on the
container root directly, where no manifest and no consumed mirror exists:

    session_deps_cloud.sh   fingerprinted manifests at the container root,
                            found none, and installed nothing while reporting
                            `toolchain ready`.
    project-scope skill /   targeted `<container>/.claude`, so per-repository
    command projection      mirrors were outside every reconciler's target set
                            and kept symlinks to skills the SSOT had removed.

Both defects have the same shape, so they get one definition here rather than a
third private re-derivation. `workspace_roots` is the repository set;
`projection_roots` is the mount set, which additionally keeps the container root
because a session opened *at* the container still reads `<container>/.claude`.

A workspace that is itself a repository returns exactly itself, so single-repo
callers keep their existing behaviour byte-for-byte.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NamedTuple

#: Hydrating or provisioning each repository costs real time, so the count is
#: capped rather than unbounded. Callers report the cap, because a silent
#: truncation reads as "everything was covered".
#:
#: The two callers do NOT pay the same price per root, so they no longer share
#: one answer. Dependency provisioning is fingerprint-cached and its helper
#: already re-launches itself detached when its budget expires, so a root costs
#: real work only the first time it is seen — there `cap=UNCAPPED` serves every
#: repository. Memory hydration pays a Graphiti round trip AND context bytes on
#: EVERY session, cached by nothing, so it keeps a cap and rotates instead.
#:
#: 20 since 2026-11-20 (operator decision): the old cap of 6 was self-imposed
#: and left real repositories out of memory scope every session. Since
#: CANONICAL_LAW §8.9 SessionStart reads no records, so a root in scope costs
#: only local namespace resolution there (one health call is shared by all
#: roots); write-back keeps its own wall-clock budget and names what it defers.
#: The cap stays finite so a container of unrelated checkouts is bounded.
DEFAULT_MAX_ROOTS = 20

#: `cap=UNCAPPED` selects every eligible root. Distinct from a large number so
#: the intent is readable at the call site and cannot drift out of date as a
#: container grows.
UNCAPPED = 0

#: Why a repository present in the container did not make the selection.
DROPPED_NO_NAMESPACE = "no_namespace"
DROPPED_CAP = "cap"


class RootSelection(NamedTuple):
    """What `workspace_roots` chose, and what it left behind and why.

    Reporting *that* a cap exists is not reporting what it dropped. A caller
    holding only the selected list can say "cap 6; repositories with no
    namespace of their own are skipped" — naming two possible rules,
    attributing neither, and naming no repository. In a container of twelve
    that sentence is indistinguishable from "the other six had nothing to
    hydrate", which is how six repositories went unserved unnoticed.

    `dropped` pairs each excluded root with the rule that excluded it, so the
    caller can name both. `selected` is exactly what `workspace_roots` returns.
    """

    selected: list[Path]
    dropped: list[tuple[Path, str]]


def is_repository(path: Path) -> bool:
    """True when `path` is a git checkout root.

    `.git` is a directory in a normal clone and a file in a worktree, so this
    tests for existence rather than for a directory.
    """
    try:
        return (path / ".git").exists()
    except OSError:
        return False


def select_workspace_roots(
    workspace: Path,
    *,
    cap: int = DEFAULT_MAX_ROOTS,
    predicate: Callable[[Path], bool] | None = None,
    offset: int = 0,
) -> RootSelection:
    """`workspace_roots`, plus the roots it excluded and the rule that did it.

    The selection is identical to `workspace_roots` — that function is a thin
    wrapper over this one, so there is a single implementation and no way for
    the reported drops to disagree with the acted-on set.

    Note the ordering: the predicate runs first, so a repository failing it is
    reported as `no_namespace` even when it also sits beyond the cap. That is
    the honest attribution — it would have been excluded either way, and by the
    more specific rule.

    `offset` rotates the eligible list before the cap is applied. A cap plus a
    stable sort meant the same prefix won every session and the same tail was
    never served — deterministic starvation, which is worse than random
    starvation because no session ever corrects it. With a caller that advances
    the offset, every eligible root is served within `ceil(len/cap)` sessions.
    The sort stays stable, so the rotation is the ONLY source of variation and
    a given offset always yields the same window.

    `cap=UNCAPPED` (0) disables truncation entirely, and then `offset` only
    reorders — no root is ever dropped, so coverage is complete every time.
    """
    if is_repository(workspace):
        return RootSelection([workspace], [])
    try:
        children = sorted(child for child in workspace.iterdir() if is_repository(child))
    except OSError:
        children = []
    dropped: list[tuple[Path, str]] = []
    usable: list[Path] = []
    for child in children:
        if predicate is not None and not predicate(child):
            dropped.append((child, DROPPED_NO_NAMESPACE))
            continue
        usable.append(child)
    if usable and offset:
        pivot = offset % len(usable)
        usable = usable[pivot:] + usable[:pivot]
    if cap == UNCAPPED or cap >= len(usable):
        selected, over_cap = usable, []
    else:
        selected, over_cap = usable[:cap], usable[cap:]
    dropped.extend((child, DROPPED_CAP) for child in over_cap)
    if not selected:
        # The fallback covers the whole container, so nothing is unserved and
        # there is no drop to report.
        return RootSelection([workspace], [])
    return RootSelection(selected, dropped)


def workspace_roots(
    workspace: Path,
    *,
    cap: int = DEFAULT_MAX_ROOTS,
    predicate: Callable[[Path], bool] | None = None,
    offset: int = 0,
) -> list[Path]:
    """Repository roots inside `workspace`, in resolution order.

    When `workspace` is itself a repository the result is `[workspace]` and
    `predicate` is not consulted — the caller named a checkout, and filtering it
    out would leave nothing to act on.

    When `workspace` is a container, its immediate children carrying a `.git`
    entry are returned sorted, filtered by `predicate` when given, and truncated
    to `cap`. A container with no usable child falls back to `[workspace]`, so a
    caller always receives at least one root and never has to special-case an
    empty list.

    Use `select_workspace_roots` when the caller must also report what it left
    behind.
    """
    return select_workspace_roots(workspace, cap=cap, predicate=predicate, offset=offset).selected


def projection_roots(workspace: Path, *, cap: int = DEFAULT_MAX_ROOTS) -> list[Path]:
    """Mount roots a project-scope projection must reconcile.

    Identical to `workspace_roots` for a repository workspace. For a container
    the container root is kept *in addition to* the repositories inside it: a
    session opened at the container reads `<container>/.claude`, so dropping it
    would deactivate the mirror the session actually consumes. Adding the
    repositories is what lets the reconciler's existing obsolete-entry sweep
    reach mirrors an earlier single-repo session left behind.
    """
    if is_repository(workspace):
        return [workspace]
    repos = workspace_roots(workspace, cap=cap)
    if repos == [workspace]:
        return [workspace]
    return [workspace, *repos]


def adopted_projection_roots(
    workspace: Path,
    relative_target: Path | str,
    state_name: str,
    exclude_targets: Iterable[Path] = (),
    owner_root: Path | None = None,
) -> list[Path]:
    """Ancestors of `workspace` that already hold a projection of this adapter.

    `projection_roots` answers *which roots does this session project into*. It
    cannot answer *which roots did an earlier session project into*, and the two
    stop agreeing the moment the value a caller passes as the workspace changes.
    That happened in a cloud container: the boot-time reconcile ran with the
    container as its workspace and wrote `<container>/.claude/skills`, while
    every later session ran with the repository as its workspace, where
    `projection_roots` correctly returns `[repository]` alone. The container
    mirror then belonged to no reconciler's target set, so the obsolete-entry
    sweep never reached it and it kept a symlink to a skill the SSOT had since
    removed — a dangling link that fails the consumer test walking the tree.

    The rule here is deliberately narrower than discovery: a directory is
    adopted only when it *already carries our own state file* at exactly this
    adapter's relative target. Nothing new is ever created outside `workspace`,
    an unrelated directory can never be adopted, and the worst case is that a
    projection we already own is reconciled to the state we would have written
    anyway. Only ancestors are considered, so a user-scope target outside the
    workspace's line of parents (`/root/.claude` while the workspace is under
    `/home/user`) is not reachable from here.

    `exclude_targets` is how a caller keeps the USER-scope projection out. A
    normal checkout sits under `$HOME`, and `$HOME/.claude/skills` then answers
    this scan with the same relative path and the same state filename as a
    container mirror — the state file records a governance root, not a scope, so
    nothing in it distinguishes the two. Adopting it would hand the user's own
    projection to a project-scope reconcile, which would rewrite user-level
    links or fail `--check` on drift that has nothing to do with the project.
    Callers pass their resolved user target and it is skipped by path.

    Returned nearest-ancestor first. Pass a *relative* target — an absolute one
    is the same directory for every ancestor and says nothing about ownership,
    and one containing `..` is refused outright: `../../.claude/skills` is
    relative, so an absolute-only check lets it climb back out of the ancestor
    it was joined to and adopt a directory outside the lineage entirely. The
    containment above is a claim this function has to enforce, not merely
    describe.

    `owner_root` makes "our own state file" mean OUR governance root, not just
    our filename. The state file records the `governance_root` that wrote it.
    Without this check a second governance checkout nested in the container
    (`/home/user/Cursor-Governance` beside the SSOT `/root/.cursor-governance`)
    adopted the container mirror the SSOT bootstrap owns and re-pointed every
    link at itself; the next session's bootstrap pointed them back. Given an
    owner, an ancestor is adopted only when its state file names that same root,
    and an unreadable or ownerless state file is not adopted: a projection we
    cannot prove we own is left alone.
    """
    relative = Path(relative_target)
    if relative.is_absolute() or any(part == ".." for part in relative.parts):
        return []
    try:
        resolved = Path(workspace).resolve()
    except OSError:
        return []
    blocked = set()
    for candidate in exclude_targets:
        try:
            blocked.add(Path(candidate).resolve())
        except OSError:
            continue
    adopted: list[Path] = []
    for ancestor in resolved.parents:
        target = ancestor / relative
        try:
            if target.resolve() in blocked:
                continue
            state = target / state_name
            if not state.is_file():
                continue
            if owner_root is not None and not _state_owned_by(state, owner_root):
                continue
            adopted.append(ancestor)
        except OSError:
            continue
    return adopted


def _state_owned_by(state: Path, owner_root: Path) -> bool:
    """True when the projection state file names `owner_root` as its writer."""
    try:
        payload = json.loads(state.read_text(encoding="utf-8"))
        recorded = payload.get("governance_root") if isinstance(payload, dict) else None
        if not isinstance(recorded, str) or not recorded:
            return False
        return Path(recorded).resolve() == Path(owner_root).resolve()
    except (OSError, ValueError):
        return False


# Qualification run; removed before this merges (see #2410).
