"""FIX-FIRST over every check at a head: one rule for the merge board and the merge tool.

Operator directive 2026-12-08 (FIX-FIRST): never merge over a check that is pending or
failing, required or not. Lane SAFE-MERGE-FIX-FIRST (2026-12-12): ``stack_safe_merge.py
--run`` merged #2037 into a stack base while its Test Suite was still in_progress, because
that base required no check and only required contexts were judged.

Every check run and commit status at the head counts:

* ``success``, ``skipped`` and ``neutral`` pass;
* ``queued``, ``in_progress``, ``pending``, ``waiting``, ``requested`` and ``expected``
  (a context that has not reported) are still running: a wait, never a merge;
* anything else — ``failure``, ``cancelled``, ``timed_out``, ``error``,
  ``action_required``, ``startup_failure``, ``stale``, an empty or unknown state — fails.

Unknown is failing, never passing (L9-UNKNOWN-001). Comparison is case-insensitive,
because REST reports ``in_progress`` and GraphQL rollups report ``IN_PROGRESS``.
"""

from __future__ import annotations

from collections.abc import Mapping

PASSING = frozenset({"success", "skipped", "neutral"})
RUNNING = frozenset({"queued", "in_progress", "pending", "waiting", "requested", "expected"})

PASS = "pass"
RUNNING_VERDICT = "running"
FAIL = "fail"


def classify(state: object) -> str:
    """``pass``, ``running`` or ``fail`` for one check-run conclusion/status or status state."""
    text = str(state or "").strip().lower()
    if text in PASSING:
        return PASS
    if text in RUNNING:
        return RUNNING_VERDICT
    return FAIL


def blockers(states: Mapping[str, object]) -> tuple[list[str], list[str]]:
    """``(running, failing)``: sorted ``name (state)`` labels of every check that blocks."""
    running: list[str] = []
    failing: list[str] = []
    for name, state in states.items():
        verdict = classify(state)
        label = f"{name} ({str(state or 'unknown').lower()})"
        if verdict == RUNNING_VERDICT:
            running.append(label)
        elif verdict == FAIL:
            failing.append(label)
    return sorted(running), sorted(failing)


def reason(running: list[str], failing: list[str]) -> str:
    """One sentence naming each blocking check, failures first."""
    parts = []
    if failing:
        parts.append("check(s) failed: " + ", ".join(failing))
    if running:
        parts.append("check(s) still running: " + ", ".join(running))
    return (
        "fix-first: "
        + "; ".join(parts)
        + " — never merge over a pending or failing check, required or not"
    )


__all__ = [
    "FAIL",
    "PASS",
    "PASSING",
    "RUNNING",
    "RUNNING_VERDICT",
    "blockers",
    "classify",
    "reason",
]
