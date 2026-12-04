"""Scope-disjoint parallel mutation on one target lineage (owner decision D2 = A).

By default one target lineage admits one mutating task at a time: every writer
takes the exclusive ``target-lineage:<target>`` lock. The opt-in
``scope_disjoint_mutation`` in ``registry/EXECUTION_CONCURRENCY_POLICY.yaml``
lets several mutating tasks share a lineage in one batch, but only when a
recorded proof shows their write scopes are disjoint at the batch base tree.

The proof expands each scope against ``git ls-tree -r --name-only <base>`` with
the Controller's root-anchored matcher (``pec.contracts.path_allowed``), and
also compares the patterns with each other, so two tasks cannot both create
the same new file. Anything the proof cannot establish (a whole-repository
pattern such as ``**``, an expansion error, a missing base) yields no proof,
and the caller falls back to today's exclusive lineage lock.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Mapping, Sequence
from functools import cache
from pathlib import Path
from typing import Any

SCHEMA = "l9.campaign-scope-disjointness.v1"
POLICY_KEY = "scope_disjoint_mutation"
POLICY_FIELDS = frozenset({"enabled", "max_concurrent_per_lineage"})
#: Owner bound HX5: at most 8 mutating tasks share one lineage in a batch.
MAX_CONCURRENT_CEILING = 8

_PE_ROOT = Path(__file__).resolve().parents[2]
_GOV_ROOT = _PE_ROOT.parents[1]
_PEC_SCRIPTS = _PE_ROOT / "core/program-execution-controller-template/scripts"
_GLOB_CHARS = ("*", "?", "[")
_GIT_TIMEOUT_S = 60


# --------------------------------------------------------------------- policy
def scope_disjoint_policy_failures(policy: Mapping[str, Any] | None) -> list[str]:
    """Findings for the ``scope_disjoint_mutation`` block; empty when valid or absent.

    Both validators (``validate_autonomy.py`` and the campaign runner) call this,
    so the two cannot disagree. Silent no-op fields are forbidden: an unknown
    key, a non-boolean ``enabled`` or a limit outside 1..8 is a finding.
    """
    if not policy or POLICY_KEY not in policy:
        return []
    block = policy.get(POLICY_KEY)
    if not isinstance(block, Mapping):
        return [f"{POLICY_KEY} must be a mapping, got {type(block).__name__}"]
    failures: list[str] = []
    unknown = sorted(set(block) - POLICY_FIELDS)
    if unknown:
        failures.append(
            f"{POLICY_KEY} declares fields nothing enforces "
            f"(silent no-op fields are forbidden): {unknown}"
        )
    missing = sorted(POLICY_FIELDS - set(block))
    if missing:
        failures.append(f"{POLICY_KEY} is missing required fields: {missing}")
    enabled = block.get("enabled")
    if "enabled" in block and not isinstance(enabled, bool):
        failures.append(f"{POLICY_KEY}.enabled must be a boolean, got {enabled!r}")
    limit = block.get("max_concurrent_per_lineage")
    if "max_concurrent_per_lineage" in block and (
        isinstance(limit, bool)
        or not isinstance(limit, int)
        or not 1 <= limit <= MAX_CONCURRENT_CEILING
    ):
        failures.append(
            f"{POLICY_KEY}.max_concurrent_per_lineage must be an integer in "
            f"1..{MAX_CONCURRENT_CEILING}, got {limit!r}"
        )
    return failures


def scope_disjoint_limit(policy: Mapping[str, Any] | None) -> int:
    """Mutating tasks one lineage may admit per batch: 1 unless the opt-in is on.

    Call only on a policy that ``scope_disjoint_policy_failures`` accepted.
    """
    block = (policy or {}).get(POLICY_KEY)
    if not isinstance(block, Mapping) or block.get("enabled") is not True:
        return 1
    return int(block["max_concurrent_per_lineage"])


# --------------------------------------------------------------------- matching
@cache
def _contracts() -> Any:
    """The Controller's root-anchored matcher. Never a copy of it.

    The master's C1 helper copied a right-anchored matcher, so ``tests/x.py``
    also matched ``a/tests/x.py``. ``pec.contracts.path_allowed`` is the fixed
    one (#1455); importing it keeps the two from drifting again.
    """
    if str(_PEC_SCRIPTS) not in sys.path:
        sys.path.append(str(_PEC_SCRIPTS))
    from pec import contracts  # noqa: PLC0415

    return contracts


@cache
def _claims() -> Any:
    """``autonomy.runtime.claims``: the glob-aware pattern overlap rule."""
    if str(_GOV_ROOT) not in sys.path:
        sys.path.append(str(_GOV_ROOT))
    from autonomy.runtime import claims  # noqa: PLC0415

    return claims


def path_allowed(path: str, patterns: Sequence[str]) -> bool:
    """Root-anchored scope match. A path the Controller refuses outright
    (controller internals such as a top-level ``contracts/``, or a glob
    character in the name) can be in no writable scope, so it matches none."""
    contracts = _contracts()
    try:
        return bool(contracts.path_allowed(path, list(patterns)))
    except contracts.ContractError:
        return False


def patterns_overlap(left: str, right: str) -> bool:
    """Could one path match both patterns? Conservative: uncertainty overlaps."""
    return bool(_claims().resource_keys_overlap(f"path:{left}", f"path:{right}"))


def unprovable_reason(pattern: str) -> str | None:
    """Why a pattern cannot be proven disjoint from anything, or None.

    A pattern whose first segment is a glob (``**``, ``*``, ``*.py``) names
    the whole repository at the top level. A pattern the Controller would
    refuse (absolute, escaping, controller internals) is not a scope at all.
    """
    try:
        normalized = _contracts().normalize_repo_path(pattern, allow_glob=True)
    except Exception as exc:  # noqa: BLE001 - ContractError, or a bad type
        return f"not a repository scope: {exc}"
    first = normalized.split("/", 1)[0]
    if any(char in first for char in _GLOB_CHARS):
        return f"whole-repository pattern {pattern!r} cannot be proven disjoint"
    return None


# --------------------------------------------------------------------- proof
def _tree_files(repo: Path, base_sha: str) -> list[str]:
    result = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", "-z", base_sha],
        capture_output=True,
        check=False,
        timeout=_GIT_TIMEOUT_S,
    )
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise ValueError(f"git ls-tree {base_sha} failed: {detail}")
    return [item for item in result.stdout.decode("utf-8", "replace").split("\0") if item]


def prove_scope_disjointness(
    repo: Path | None,
    base_sha: str | None,
    scopes: Mapping[str, Sequence[str]],
) -> dict[str, Any]:
    """``l9.campaign-scope-disjointness.v1`` for these task scopes at ``base_sha``.

    ``disjoint`` is True only when every scope is provable, no existing file in
    the base tree falls in two scopes, and no two patterns from different tasks
    can name the same path. Any failure to establish that leaves ``disjoint``
    False with the reason recorded; the caller then serializes.
    """
    proof: dict[str, Any] = {
        "schema": SCHEMA,
        "base_sha": base_sha,
        "scopes": {task: sorted(set(patterns)) for task, patterns in sorted(scopes.items())},
        "expanded_files": {},
        "intersection_existing_files": [],
        "intersection_patterns": [],
        "unprovable": {},
        "error": None,
        "disjoint": False,
    }
    if repo is None or not base_sha:
        proof["error"] = "missing batch base: no repository or base sha to expand against"
        return proof
    for task, patterns in proof["scopes"].items():
        if not patterns:
            proof["unprovable"][task] = "empty write scope"
            continue
        for pattern in patterns:
            reason = unprovable_reason(pattern)
            if reason:
                proof["unprovable"][task] = reason
                break
    if proof["unprovable"]:
        return proof
    try:
        files = _tree_files(repo, base_sha)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        proof["error"] = f"scope expansion failed: {exc}"
        return proof
    owners: dict[str, list[str]] = {}
    for task, patterns in proof["scopes"].items():
        matched = sorted(path for path in files if path_allowed(path, patterns))
        proof["expanded_files"][task] = matched
        for path in matched:
            owners.setdefault(path, []).append(task)
    proof["intersection_existing_files"] = sorted(
        path for path, tasks in owners.items() if len(tasks) > 1
    )
    tasks = list(proof["scopes"])
    for index, left_task in enumerate(tasks):
        for right_task in tasks[index + 1 :]:
            for left in proof["scopes"][left_task]:
                for right in proof["scopes"][right_task]:
                    if patterns_overlap(left, right):
                        proof["intersection_patterns"].append(
                            {"tasks": [left_task, right_task], "patterns": [left, right]}
                        )
    proof["disjoint"] = not (proof["intersection_existing_files"] or proof["intersection_patterns"])
    return proof
