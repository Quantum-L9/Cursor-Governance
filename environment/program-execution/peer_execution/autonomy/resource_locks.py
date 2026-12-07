"""Deterministic resource conflict detection for concurrent action lanes."""

from __future__ import annotations

import sys
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .models import ResourceLock

#: Per-scope write locks of the scope-disjoint opt-in: ``scope:<target>:<pattern>``.
#: Unlike every other key, two scope keys compare glob-aware (same target, and
#: one pattern can name a path the other names), never by exact equality.
SCOPE_KEY_PREFIX = "scope:"
_GOV_ROOT = Path(__file__).resolve().parents[4]


@cache
def _resource_keys_overlap():
    """``autonomy.runtime.claims.resource_keys_overlap``: the one glob-aware rule."""
    if str(_GOV_ROOT) not in sys.path:
        sys.path.append(str(_GOV_ROOT))
    from autonomy.runtime.claims import resource_keys_overlap  # noqa: PLC0415

    return resource_keys_overlap


def scope_key(target: str, pattern: str) -> str:
    return f"{SCOPE_KEY_PREFIX}{target}:{pattern}"


def _split_scope_key(key: str) -> tuple[str, str] | None:
    if not key.startswith(SCOPE_KEY_PREFIX):
        return None
    target, sep, pattern = key[len(SCOPE_KEY_PREFIX) :].partition(":")
    if not sep or not target or not pattern:
        # Malformed: compare as an opaque key (exact equality), never as "no conflict".
        return None
    return target, pattern


def keys_overlap(left: str, right: str) -> bool:
    """Exact equality, except two scope keys on one target overlap glob-aware."""
    if left == right:
        return True
    left_scope = _split_scope_key(left)
    right_scope = _split_scope_key(right)
    if left_scope is None or right_scope is None:
        return False
    if left_scope[0] != right_scope[0]:
        return False
    return bool(_resource_keys_overlap()(f"path:{left_scope[1]}", f"path:{right_scope[1]}"))


@dataclass(frozen=True, slots=True)
class LockConflict:
    left_key: str
    right_key: str
    reason: str


def locks_conflict(left: ResourceLock, right: ResourceLock) -> bool:
    """Return True when two declared locks cannot safely coexist.

    Canonical keys define ownership. Different non-empty isolation keys permit
    parallel writes to the same logical key only when both callers explicitly
    declared isolation. This is intended for separate Git worktrees/branches,
    not for shared files or shared external state.
    """

    if not keys_overlap(left.key, right.key):
        return False
    if left.mode == "read" and right.mode == "read":
        return False
    if left.isolation_key and right.isolation_key and left.isolation_key != right.isolation_key:
        return False
    return True


def first_conflict(
    requested: Iterable[ResourceLock],
    held: Iterable[ResourceLock],
) -> LockConflict | None:
    for request in requested:
        for existing in held:
            if locks_conflict(request, existing):
                return LockConflict(
                    left_key=request.key,
                    right_key=existing.key,
                    reason=(
                        f"{request.mode} lock conflicts with {existing.mode} lock "
                        f"on {request.key!r}"
                    ),
                )
    return None


def flatten_locks(lock_groups: Iterable[Iterable[ResourceLock]]) -> tuple[ResourceLock, ...]:
    return tuple(lock for group in lock_groups for lock in group)
