"""Per campaign-host PEC container policy (lane PEC-VELOCITY, 2026-12-08).

The ``campaign_host`` block of ``registry/EXECUTION_CONCURRENCY_POLICY.yaml``
caps the PEC campaign containers one host runs at once and states the host
resource floor below which a launch is refused. Operator directive, verbatim:
"increase container cap to 8 for higher velocity and concurrent production using
PEC - it's slower so running more containers concurrently compensates for it's
lack of coding speed - but the tortoise won the race - so steady progress is the
key - but don't let work that can be done sit in que needlessly EVER".

``validate_autonomy.py`` and ``container/pec_container.py`` both judge the block
with :func:`campaign_host_policy_failures`, so the validator and the runtime
cannot disagree. The block is required: a missing block, an unknown field or a
malformed value is a finding, never a silent default (silent no-op policy fields
are forbidden).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

POLICY_KEY = "campaign_host"
POLICY_FIELDS = frozenset({"max_concurrent_containers", "resource_floor"})
FLOOR_FIELDS = frozenset({"min_available_memory_mb", "min_available_cpus"})
#: A sanity ceiling on the cap, not a grant: the operator's value is 8.
MAX_CONTAINERS_CEILING = 64


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def campaign_host_policy_failures(policy: Mapping[str, Any] | None) -> list[str]:
    """Findings for the ``campaign_host`` block; empty only when it is present and valid."""
    if not isinstance(policy, Mapping) or POLICY_KEY not in policy:
        return [f"{POLICY_KEY} is missing: max_concurrent_containers must be declared"]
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
    cap = block.get("max_concurrent_containers")
    if "max_concurrent_containers" in block and (
        not _is_int(cap) or not 1 <= cap <= MAX_CONTAINERS_CEILING
    ):
        failures.append(
            f"{POLICY_KEY}.max_concurrent_containers must be an integer in "
            f"1..{MAX_CONTAINERS_CEILING}, got {cap!r}"
        )
    if "resource_floor" in block:
        floor = block.get("resource_floor")
        if not isinstance(floor, Mapping):
            failures.append(
                f"{POLICY_KEY}.resource_floor must be a mapping, got {type(floor).__name__}"
            )
        else:
            extra = sorted(set(floor) - FLOOR_FIELDS)
            if extra:
                failures.append(
                    f"{POLICY_KEY}.resource_floor declares fields nothing enforces: {extra}"
                )
            absent = sorted(FLOOR_FIELDS - set(floor))
            if absent:
                failures.append(f"{POLICY_KEY}.resource_floor is missing fields: {absent}")
            memory = floor.get("min_available_memory_mb")
            if "min_available_memory_mb" in floor and (not _is_int(memory) or memory < 0):
                failures.append(
                    f"{POLICY_KEY}.resource_floor.min_available_memory_mb must be a "
                    f"non-negative integer, got {memory!r}"
                )
            cpus = floor.get("min_available_cpus")
            if "min_available_cpus" in floor and (not _is_number(cpus) or cpus < 0):
                failures.append(
                    f"{POLICY_KEY}.resource_floor.min_available_cpus must be a "
                    f"non-negative number, got {cpus!r}"
                )
    return failures


def _require_valid(policy: Mapping[str, Any] | None) -> Mapping[str, Any]:
    failures = campaign_host_policy_failures(policy)
    if failures:
        raise ValueError("; ".join(failures))
    assert isinstance(policy, Mapping)  # narrowed by the check above
    return policy[POLICY_KEY]


def container_cap(policy: Mapping[str, Any] | None) -> int:
    """The per-host PEC container cap. Raises ValueError on an invalid block."""
    return int(_require_valid(policy)["max_concurrent_containers"])


def resource_floor(policy: Mapping[str, Any] | None) -> dict[str, float]:
    """The host resource floor. Raises ValueError on an invalid block."""
    floor = _require_valid(policy)["resource_floor"]
    return {
        "min_available_memory_mb": float(floor["min_available_memory_mb"]),
        "min_available_cpus": float(floor["min_available_cpus"]),
    }
