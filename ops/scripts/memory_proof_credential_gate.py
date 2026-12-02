#!/usr/bin/env python3
"""Decide whether the exact-head memory lifecycle proof can run on this event.

Called by ``.github/workflows/memory-cross-repo.yml`` (job "Exact-head memory
lifecycle proof") before any proof step. The proof clones the private
``Quantum-L9/l9-graphiti-memory`` repository with ``secrets.GH_TOKEN``; the
workflow token cannot read that repository, and there is no fallback.

A Dependabot-triggered run reads only the Dependabot secret store
(GitHub: "the only secrets available to the workflow are Dependabot secrets";
re-runs keep those privileges). ``GH_TOKEN`` is not in that store, so on
Dependabot PRs (#1200, #1201, #1202) the checkout failed with
"Input required and not supplied: token" — a failure about the credential,
never about the change under test.

Decisions (one of exactly three):

``run``
    ``GH_TOKEN`` is present. The proof runs, whoever the actor is.
``not_run`` (exit 1)
    The one declared exception. ALL of: the token is absent, the actor is
    ``dependabot[bot]``, and the event is ``pull_request``. The proof does NOT
    run, and the job FAILS with the named state
    ``NOT_RUN: Dependabot run lacks GH_TOKEN`` (fail closed: NOT RUN is never
    PASS, so no merge tool reading the check conclusion can count it as a
    proof). The state is announced as an error annotation, a step-summary
    section headed "NOT RUN", and a
    ``cursor.memory-cross-repo-proof-not-run/v1`` record in the proof
    artifact naming the authority, the owner and the removal trigger. What
    distinguishes it from ``fail`` is the declaration, not the conclusion.
fail (exit 1)
    The token is absent under any other condition, or an input is malformed.
    The job fails closed, exactly as the empty-token checkout did before.

Authority: ruling Q-1333-NEUTRAL (master CTO, 2026-12-02) — answer A, fail
closed with the named state above. Owner: the repository owner.

Why a fixture is not appropriate: the proof exists to bind this head to the
real, admitted memory wheel built from the private source; a fixture runtime
would prove nothing about that binding.

Consequence: a Dependabot PR's proof check is red until the owner provisions
the credential; the declaration only names why, so a reviewer is not sent
chasing a defect in the change under test.

Removal trigger: the repository owner provisions ``GH_TOKEN`` (read access to
``Quantum-L9/l9-graphiti-memory``) as a Dependabot secret of this repository.
Every Dependabot run then takes ``run`` and ``not_run`` is dead code. Delete
this exception then.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from pathlib import Path

DEPENDABOT_ACTOR = "dependabot[bot]"
NOT_RUN_EVENT = "pull_request"
NOT_RUN_SCHEMA = "cursor.memory-cross-repo-proof-not-run/v1"
NOT_RUN_STATE = "NOT_RUN: Dependabot run lacks GH_TOKEN"
NOT_RUN_EXIT = 1
AUTHORITY = "ruling Q-1333-NEUTRAL (master CTO, 2026-12-02): fail closed; NOT RUN is never PASS"
OWNER = "the repository owner of Quantum-L9/Cursor-Governance"
REMOVAL_TRIGGER = (
    "the repository owner provisions GH_TOKEN with read access to "
    "Quantum-L9/l9-graphiti-memory as a Dependabot secret of "
    "Quantum-L9/Cursor-Governance"
)


class GateInputError(ValueError):
    """An input the decision depends on is missing or malformed."""


def decide(has_token: str, actor: str, event_name: str) -> tuple[str, str]:
    """Return ``(decision, reason)``; raise ``GateInputError`` on bad input.

    ``decision`` is ``run``, ``not_run`` or ``fail``. Only ``run`` lets the
    job succeed; ``not_run`` and ``fail`` both fail it.
    """
    if has_token not in ("true", "false"):
        raise GateInputError(f"HAS_GH_TOKEN must be 'true' or 'false', got {has_token!r}")
    if not actor:
        raise GateInputError("ACTOR is empty")
    if not event_name:
        raise GateInputError("EVENT_NAME is empty")
    if has_token == "true":
        return "run", "GH_TOKEN is present; the proof runs"
    if actor == DEPENDABOT_ACTOR and event_name == NOT_RUN_EVENT:
        return (
            "not_run",
            "Dependabot-triggered pull_request runs read only the Dependabot secret "
            "store, and GH_TOKEN is not in it, so the private memory source cannot "
            "be cloned",
        )
    return (
        "fail",
        f"GH_TOKEN is empty for actor {actor!r} on event {event_name!r}; the proof "
        "requires it and has no workflow-token fallback",
    )


def _append(path: str | None, text: str) -> None:
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text)


def main(env: Mapping[str, str] | None = None) -> int:
    env = os.environ if env is None else env
    try:
        decision, reason = decide(
            env.get("HAS_GH_TOKEN", ""), env.get("ACTOR", ""), env.get("EVENT_NAME", "")
        )
    except GateInputError as exc:
        print(f"::error title=Memory proof credential gate::{exc}")
        return 1

    if decision == "fail":
        print(f"::error title=Memory proof credential gate::{reason}")
        return 1

    _append(env.get("GITHUB_OUTPUT"), f"proof={decision}\n")
    if decision == "run":
        print(f"memory proof credential gate: run ({reason})")
        return 0

    message = (
        f"{NOT_RUN_STATE}. Exact-head memory lifecycle proof did NOT run: {reason}. "
        f"This is not a proof and the job fails. Authority: {AUTHORITY}. "
        f"Owner: {OWNER}. Removal trigger: {REMOVAL_TRIGGER}."
    )
    print(f"::error title={NOT_RUN_STATE}::{message}")
    _append(
        env.get("GITHUB_STEP_SUMMARY"),
        f"## Memory cross-repo proof — NOT RUN (job fails)\n\n**{NOT_RUN_STATE}**\n\n{message}\n\n",
    )
    record_path = env.get("NOT_RUN_RECORD")
    if record_path:
        record = {
            "schema": NOT_RUN_SCHEMA,
            "proof": "not_run",
            "state": NOT_RUN_STATE,
            "conclusion": "failure",
            "actor": env.get("ACTOR"),
            "event_name": env.get("EVENT_NAME"),
            "cursor_sha": env.get("CURSOR_SHA"),
            "reason": reason,
            "authority": AUTHORITY,
            "owner": OWNER,
            "removal_trigger": REMOVAL_TRIGGER,
        }
        Path(record_path).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return NOT_RUN_EXIT


if __name__ == "__main__":
    sys.exit(main())
