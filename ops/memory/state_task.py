"""State-informed hydration for an assigned lane (State–Memory Integration, M1).

State says what work is current. Memory holds what was learned. When an agent
accepts a lane, this adapter reads that lane once through the existing State
read path (``cto_state_backend``) and builds ONE bounded ``memory_hydrate``
request for the agent to send over its own direct lane. It adds no hook and runs
on no message: the agent runs it on assignment, and again only when the context
changes.

What crosses into Memory is a bounded task query: campaign, lane, lane state,
repository, the agent's own objective text and the blocker's description. The
State payload never does. Builder sessions, claims, fencing tokens and PR lists
are operational, so they stay in State and are never put in the query. The exact
lane revision is returned as a ``state_ref`` locator, for citing in any lesson
the work produces (``ops.memory.state_ref``).

Off unless ``L9_CTO_STATE_BACKEND`` is on (State enabled for Claude Code only).
With the switch off it reports ``STATE_NOT_ENABLED``, and the agent keeps the
repository-level hydrate it already has. With the switch on and State unreachable
it reports ``STATE_UNAVAILABLE`` and builds nothing: no fallback to Memory or to
a local ledger.

Receipt reuse: ``context_digest`` identifies the query. Pass the previous one
with ``--previous-digest``; an unchanged context reports ``REUSE`` and makes no
new request, so one assignment hydrates once.

Usage::

    python -m ops.memory.state_task --campaign <c> --lane <l> [--objective "<text>"]
        [--repository owner/name] [--previous-digest <hex>]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Callable, Mapping
from typing import Any

from ops.memory.state_ref import StateRefError, StateRevision

ORG_NAMESPACE = "quantum-l9"
#: The same bounds the session-start envelope admits (memory-hook-envelopes.json).
MAX_RECORDS = 40
TOKEN_BUDGET = 2000
OBJECTIVE_MAX = 400
BLOCKER_MAX = 200
TASK_MAX = 700

STATE_NOT_ENABLED = "STATE_NOT_ENABLED"
STATE_UNAVAILABLE = "STATE_UNAVAILABLE"
LANE_NOT_FOUND = "LANE_NOT_FOUND"
REUSE = "REUSE"
REQUEST = "REQUEST"


def _clip(text: str, limit: int) -> str:
    """Shorten free query text. A query is not an identity: shortening it loses no reference."""
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def build_request(
    lane_read: Mapping[str, Any],
    *,
    objective: str | None = None,
    repository: str | None = None,
) -> dict[str, Any]:
    """The bounded hydrate request for one lane read (a State ``StateReadResult``).

    ``repository`` overrides the lane's own ``repo``. It becomes
    ``prefer_repository``: lessons about that repository rank first, and other
    repositories' relevant lessons still appear. It is never the exact
    ``repository`` filter, which would hide cross-repository knowledge.
    """

    payload = lane_read.get("payload")
    if not isinstance(payload, Mapping):
        raise ValueError("the lane read carries no payload (erased or malformed)")
    state_ref = lane_read.get("state_ref")
    if not isinstance(state_ref, Mapping):
        raise ValueError("the lane read carries no state_ref")
    campaign = str(payload.get("campaign") or "").strip()
    lane = str(payload.get("lane") or "").strip()
    if not campaign or not lane:
        raise ValueError("the lane read names no campaign or lane")
    repo = (repository or str(payload.get("repo") or "")).strip()
    parts = [f"campaign {campaign} lane {lane}"]
    if payload.get("state"):
        parts.append(f"({_clip(str(payload['state']), 40)})")
    if repo:
        parts.append(f"in {repo}")
    task = " ".join(parts)
    if objective and objective.strip():
        task += f": {_clip(objective, OBJECTIVE_MAX)}"
    blocker = payload.get("blocker")
    if isinstance(blocker, Mapping) and blocker.get("what"):
        task += f"; blocked on: {_clip(str(blocker['what']), BLOCKER_MAX)}"
    task = _clip(task, TASK_MAX)

    try:
        locator: str | None = StateRevision.from_state_ref(state_ref).locator()
    except StateRefError:
        locator = None  # still hydrate; the citation is reported unavailable
    arguments: dict[str, Any] = {
        "task": task,
        "namespaces": [ORG_NAMESPACE],
        "max_records": MAX_RECORDS,
        "token_budget": TOKEN_BUDGET,
    }
    if repo:
        arguments["prefer_repository"] = repo
    digest = hashlib.sha256(
        json.dumps(arguments, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {
        "status": REQUEST,
        "tool": "memory_hydrate",
        "arguments": arguments,
        "context_digest": digest,
        "state_ref": locator,
    }


def run(
    *,
    campaign: str,
    lane: str,
    objective: str | None = None,
    repository: str | None = None,
    previous_digest: str | None = None,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    """Read the lane through the existing State backend and build the request."""

    from ops.autonomy import cto_state_backend as backend  # noqa: PLC0415 - optional

    choice = backend.resolve_backend(env, port_factory)
    store = choice.store if choice.name == "state" else None
    if store is None:
        if backend.switch_on(env):
            return {"status": STATE_UNAVAILABLE, "detail": choice.line}
        return {"status": STATE_NOT_ENABLED, "detail": choice.line}
    try:
        read = store.read(backend.campaign_scope(campaign), backend.lane_object(lane))
    except backend.StateUnavailable as exc:
        return {"status": STATE_UNAVAILABLE, "detail": str(exc)}
    if read is None:
        return {"status": LANE_NOT_FOUND, "detail": f"{campaign}/{lane}"}
    request = build_request(read, objective=objective, repository=repository)
    if previous_digest and previous_digest == request["context_digest"]:
        return {
            "status": REUSE,
            "context_digest": request["context_digest"],
            "state_ref": request["state_ref"],
        }
    return request


_EXIT = {REQUEST: 0, REUSE: 0, STATE_NOT_ENABLED: 3, LANE_NOT_FOUND: 4, STATE_UNAVAILABLE: 5}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ops.memory.state_task", description=__doc__)
    parser.add_argument("--campaign", required=True)
    parser.add_argument("--lane", required=True)
    parser.add_argument("--objective", help="the lane objective from the agent's own brief")
    parser.add_argument("--repository", help="owner/name; default the lane's repo")
    parser.add_argument("--previous-digest", help="context_digest of the last hydrate")
    args = parser.parse_args(argv)
    result = run(
        campaign=args.campaign,
        lane=args.lane,
        objective=args.objective,
        repository=args.repository,
        previous_digest=args.previous_digest,
    )
    print(json.dumps(result, indent=2))
    return _EXIT.get(str(result.get("status")), 1)


if __name__ == "__main__":
    sys.exit(main())
