#!/usr/bin/env python3
"""Project the admitted Strategic Plan to CEG and read its graph intelligence back.

STRATEGIC-PLANNER-ACTIVATION-01 steps 4 and 5. The Plan's only store is L9 Memory. CEG's
``l9-ops`` domain holds a read model of one admitted revision beside the repositories and
capabilities Topology observed, so the Planner can ask what only the joined graph answers:
which nodes unblock the most, which repositories they rest on provide observed capabilities,
and which nodes share a repository. The pack (Cognitive.Engine.Graphs
``tests/fixtures/design_packs/l9-ops/spec.yaml``, 0.7.0) owns the labels, edges and the
``strategic_frontier`` direction; this module sends rows to it and adds no graph semantics.

**Only an admitted head is projected.** The revision comes from
``strategic_views.verified_revision``: the admission verifier run in this process on a Memory
read bundle. A candidate, a bare graph file, a revision under a newer head and any status but
``VERIFIED`` are refused before a client exists. There is no option that projects one.

**Not a second store.** Nothing is read back from CEG into the Plan. The rows are a pure
function of the verified revision (``projection_digest``), so the projection can be rebuilt from
Memory at any time and a replay creates nothing. Node ids are ``<revision_ref>#<node_key>``: a
later revision is a new set of nodes and the earlier one stays addressable.

**The Plan's words are not sent.** CEG's ``match`` returns every property of a node to any caller
that may query the tenant, and the Plan's own refs are descriptive names. So a node is known there
only by ``node_key``, a digest over its revision, ref, kind and full statement: confirming a guessed
name takes the exact statement too. Relation rows name themselves by a digest over the relation and
its source node's content, for the same reason. The Planner maps the keys back from the verified
Plan it holds; its own output still shows refs, and a changed node is a new key, so drift shows.

**Epistemic classes stay apart.** A hypothesis is ``hypothesis``, every other node is
``strategic_intent``, and every relation is ``reported``: it says what the Plan states, never
that anything was observed. ``confidence`` is 1.0 because the report itself was verified; it is
no estimate that the Plan is right. ``RELIES_ON`` is sent for a ``depends_on`` relation whose
target is ``repo:<owner>/<name>``, one batch per repository, because CEG creates no missing
endpoint: a refused batch names a repository the graph does not hold and blocks nothing else.
A relation to any other external object is listed in ``not_projected``, never dropped.

**Bounded egress.** Everything goes through Gate under the Planner's own key, ``l9-ops-planner``
(``cto_state_backend.gate_client_overrides``). :class:`GateCegPort` admits ``match`` and
``sync``, for tenant ``l9-ops`` only, and raises :class:`CegActionRefused` on anything else. No
idempotency key is sent: Gate would answer a repeat from its cache, and CEG already refuses to
write one ``evidence_ref`` twice.

**What the answers mean.** Graph presence proves no readiness: nothing here says that a target
is implemented, deployed or of value. ``frontier`` compares what CEG returned with the verified
Plan (``projection``): ``CURRENT`` when every node came back with the Plan's own content and
the relation counts the Plan implies, ``DRIFTED`` or ``INCOMPLETE`` when not, and
``NOT_PROJECTED`` when none did. Only a ``CURRENT`` answer may inform an episode.

Outcomes stay apart: ``FORBIDDEN`` (Gate or CEG refused the caller, tenant or capability),
``REFUSED`` (CEG refused the rows) and ``CEG_UNAVAILABLE`` (no identity, no client, no answer,
or an execution failure in CEG). When CEG is unavailable the Planner still has the Plan from
Memory and the evidence of ``planner_state.py``; it says the graph was not consulted.

Usage: planner_ceg.py project  --bundle MEMORY_READ.json [--dry-run]
       planner_ceg.py frontier --bundle MEMORY_READ.json
``--dry-run`` prints the receipt a projection would start from and sends nothing.
Exit codes: 0 OK, 1 refused or forbidden, 2 CEG_UNAVAILABLE or the bound projection is
unreadable, 3 PARTIAL (a repository the graph does not hold, or a projection not CURRENT).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
for _path in (str(_ROOT), str(_HERE)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import cto_state_backend as backend  # noqa: E402
import planner_state  # noqa: E402
import strategic_plan  # noqa: E402
import strategic_views  # noqa: E402

from ops.memory.plan_write import (  # noqa: E402
    PlanWriteError,
    load_retrieval_key,
    semantic_digest,
)

PROJECTION_SCHEMA = "l9.planner-ceg-projection/v1"
FRONTIER_SCHEMA = "l9.planner-ceg-frontier/v1"

TENANT = "l9-ops"
#: The only CEG actions this module may send.
ACTIONS = frozenset({"match", "outcomes", "sync"})
DIRECTION = "strategic_frontier"
#: The dimensions of that direction. The first is a function of the Plan alone, which is what
#: lets a read prove that the Plan's relations are in the graph as admitted.
PLAN_LEVERAGE = "plan_leverage"
DIMENSIONS = (PLAN_LEVERAGE, "capability_support", "shared_reliance")

#: engine/sync/generator.py bounds: rows per batch, evidence_ref and source_ref length. The
#: batch bound here is lower than CEG's 500 so a batch of long refs stays inside the
#: SDK's 262144-byte packet.
MAX_BATCH = 200
MAX_EVIDENCE_REF = 256
MAX_SOURCE_REF = 512
#: engine match bound on ``top_n``.
MAX_NODES = 999
REPOSITORY_PREFIX = "repo:"
HYPOTHESIS = "strategic_hypothesis"
#: Plan relation -> the ``/v1/sync/<entity type>`` that carries it between two Plan nodes.
RELATION_ENTITY = {
    "advances": "advances",
    "enables": "enables",
    "depends_on": "plan-depends-on",
    "conflicts_with": "conflicts-with",
    "supersedes": "supersedes",
}

OK = "OK"
PARTIAL = "PARTIAL"
REFUSED = "REFUSED"
DRY_RUN = "DRY_RUN"
FORBIDDEN = planner_state.FORBIDDEN
CEG_UNAVAILABLE = "CEG_UNAVAILABLE"
CURRENT = "CURRENT"
DRIFTED = "DRIFTED"
INCOMPLETE = "INCOMPLETE"
NOT_PROJECTED = "NOT_PROJECTED"

#: CEG refusals that name the caller's authority, by the class name its contract freezes
#: (Cognitive.Engine.Graphs docs/contracts/HANDLER_PAYLOADS.md "Access refusals").
AUTHORITY_ERRORS = frozenset(
    {"TenantNotAllowedError", "CapabilityNotGrantedError", "AuthorizationError"}
)
#: CEG refusals of the rows themselves. Every other failure is not an answer about the rows.
ROW_ERRORS = frozenset({"ValidationError", "SyncRowRejectedError"})
FAILURE_PACKET = "failure"
MAX_TEXT = 300

CLAIM = (
    "A projection of one admitted Plan revision, or graph counts read over it. It decides no "
    "Strategy, proves no readiness, and is not a Plan store: L9 Memory is."
)


class CegActionRefused(RuntimeError):
    """An action or tenant this module may not use. Nothing was sent."""


class CegFailure(RuntimeError):
    """CEG answered with a failure packet: ``error`` is its class name, ``message`` its text."""

    def __init__(self, error: str, message: str) -> None:
        super().__init__(f"{error}: {message}" if message else error)
        self.error = error
        self.message = message


class CegPort(Protocol):
    """One CEG action for tenant ``l9-ops``: a payload out, the response payload back."""

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]: ...


class GateCegPort:
    """The live port: the Gate SDK, signing as ``caller``, a key of tenant ``l9-ops`` only."""

    def __init__(self, caller: str = "l9-ops-planner") -> None:
        try:
            from constellation_node_sdk import GateClient  # noqa: PLC0415
            from constellation_node_sdk.gate.config import (  # noqa: PLC0415
                get_gate_client_config_from_env,
            )
        except ImportError as exc:
            raise backend.StateUnavailable(f"Gate SDK not installed ({exc.name})") from exc
        overrides = backend.gate_client_overrides(caller=caller)
        try:
            config = get_gate_client_config_from_env(**overrides)
            self._client = GateClient(config)
        except Exception as exc:  # noqa: BLE001 - a configuration gap means no client
            raise backend.StateUnavailable(
                f"Gate client not configured: {type(exc).__name__}"
            ) from exc
        # Gate admits tenant.actor only as the key's node or the tenant itself; naming the node
        # keeps the real caller in the packet instead of an actor called "l9-ops".
        node = str(config.local_node)
        self._tenant = {
            "actor": node,
            "on_behalf_of": node,
            "originator": node,
            "org_id": TENANT,
        }

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if action not in ACTIONS:
            raise CegActionRefused(
                f"PLANNER_CEG_BOUNDED: {action} is not sent; the Planner uses "
                f"{' and '.join(sorted(ACTIONS))} on {TENANT} only"
            )
        packet = asyncio.run(
            self._client.execute(action=action, payload=payload, tenant=self._tenant)
        )
        answer = dict(packet.payload)
        if packet.header.packet_type == FAILURE_PACKET:
            raise CegFailure(str(answer.get("error") or "UNNAMED"), str(answer.get("message", "")))
        return answer


def classify(exc: BaseException) -> tuple[str, str]:
    """``(outcome, detail)`` of a call that raised. Types and codes decide, never prose.

    The detail of a transport failure is a class name or a status, because its text may name a
    host. A CEG failure packet keeps CEG's own message: it is an answer.
    """
    if isinstance(exc, CegFailure):
        detail = _text(str(exc))
        if exc.error in AUTHORITY_ERRORS:
            return FORBIDDEN, detail
        return (REFUSED if exc.error in ROW_ERRORS else CEG_UNAVAILABLE), detail
    if isinstance(exc, backend.StateUnavailable):
        return CEG_UNAVAILABLE, _text(str(exc))
    outcome, detail = planner_state.classify_failure(exc)
    return (FORBIDDEN if outcome == FORBIDDEN else CEG_UNAVAILABLE), detail


def _text(value: str) -> str:
    return value if len(value) <= MAX_TEXT else value[: MAX_TEXT - 1] + "…"


# --------------------------------------------------------------------------- rows


def node_key(revision_ref: str, node: Mapping[str, Any]) -> str:
    """The opaque name a node has in CEG. It needs the statement: a guessed ref confirms nothing."""
    parts = ("ref", "kind", "statement")
    return semantic_digest([revision_ref, *(str(node[part]) for part in parts)])


def node_id(revision_ref: str, node: Mapping[str, Any]) -> str:
    return f"{revision_ref}#{node_key(revision_ref, node)}"


def _relation_key(revision_ref: str, name: str, source: Mapping[str, Any]) -> str:
    """A relation's opaque name. Its ref spells out both ends, so the source's content is in it."""
    return semantic_digest([name, node_key(revision_ref, source), str(source["statement"])])


def _within(value: str, limit: int) -> str:
    if len(value) > limit:
        raise ValueError(f"a reference of {len(value)} characters exceeds CEG's {limit}")
    return value


def build_payloads(
    revision: Mapping[str, Any], manifest_record_id: str, namespace: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, str]]]:
    """``(core, outward, not_projected)``: ``{entity_type, batch}`` payloads in send order.

    ``core`` is the revision, its nodes and the relations between them, all of which must land.
    ``outward`` rows end at a repository and are batched per repository, which the graph may not
    hold. A node of an earlier revision cannot be named: its key needs content this one lacks.
    Pure and deterministic: the same revision and record give the same payloads.
    """
    rev = str(revision["revision_ref"])
    record = f"memory:{namespace}/{manifest_record_id}"
    nodes = {node["ref"]: node for node in revision["nodes"]}

    def edge(name: str, source: str, to_id: str) -> dict[str, Any]:
        key = _relation_key(rev, name, nodes[source])
        return {
            "from_id": node_id(rev, nodes[source]),
            "to_id": to_id,
            "evidence_ref": _within(f"{rev}/{key}", MAX_EVIDENCE_REF),
            "source_ref": _within(f"{record}#{key}", MAX_SOURCE_REF),
            "confidence": 1.0,
            "assertion_status": "reported",
            "polarity": "positive",
        }

    head = {
        "plan_revision_ref": rev,
        "plan_ref": revision["plan_ref"],
        "graph_digest": revision["graph_digest"],
        "record_ref": record,
        "source_class": "curated",
    }
    if revision.get("predecessor_revision_ref"):
        head["predecessor_revision_ref"] = revision["predecessor_revision_ref"]
    rows: dict[str, list[dict[str, Any]]] = {
        "strategic-plan-revisions": [head],
        "strategic-nodes": [_node_row(revision, node, record) for _, node in sorted(nodes.items())],
        "in-revision": [edge(f"in-revision:{ref}", ref, rev) for ref in sorted(nodes)],
    }
    outward: dict[tuple[str, str], list[dict[str, Any]]] = {}
    not_projected: list[dict[str, str]] = []
    for rel in sorted(revision["relations"], key=lambda item: item["ref"]):
        ref, relation = rel["ref"], rel["relation"]
        source, target = rel["source_ref"], rel["target_ref"]
        if source not in nodes:
            reason = "the source is external and the pack holds no such node"
            not_projected.append({"ref": ref, "external_ref": source, "reason": reason})
            continue
        if target in nodes:
            rows.setdefault(RELATION_ENTITY[relation], []).append(
                edge(ref, source, node_id(rev, nodes[target]))
            )
            hypothesis = rel.get("hypothesis_ref")
            if relation == "enables" and hypothesis in nodes:
                rows.setdefault("enables-under", []).append(
                    edge(f"{ref}|under", source, node_id(rev, nodes[hypothesis]))
                )
        elif relation == "depends_on" and target.startswith(REPOSITORY_PREFIX):
            outward.setdefault(("relies-on", target), []).append(edge(ref, source, target))
        elif relation == "supersedes" and head.get("predecessor_revision_ref"):
            reason = "the target is a node of an earlier revision, whose key needs its statement"
            not_projected.append({"ref": ref, "external_ref": target, "reason": reason})
        else:
            reason = f"the pack carries no {relation} edge to an external object"
            not_projected.append({"ref": ref, "external_ref": target, "reason": reason})
    core = [payload for entity, batch in rows.items() for payload in _chunks(entity, batch)]
    beyond = [
        {**payload, "outside_ref": outside}
        for (entity, outside), batch in sorted(outward.items())
        for payload in _chunks(entity, batch)
    ]
    return core, beyond, not_projected


def _node_row(revision: Mapping[str, Any], node: Mapping[str, Any], record: str) -> dict[str, Any]:
    return {
        "strategic_node_id": node_id(revision["revision_ref"], node),
        "node_key": node_key(revision["revision_ref"], node),
        "node_kind": node["kind"],
        "epistemic_class": "hypothesis" if node["kind"] == HYPOTHESIS else "strategic_intent",
        "plan_revision_ref": revision["revision_ref"],
        "record_ref": record,
        "source_class": "curated",
    }


def _chunks(entity: str, batch: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {"entity_type": entity, "batch": list(batch[at : at + MAX_BATCH])}
        for at in range(0, len(batch), MAX_BATCH)
    ]


def _wire(payload: Mapping[str, Any]) -> dict[str, Any]:
    return {"entity_type": payload["entity_type"], "batch": payload["batch"]}


# --------------------------------------------------------------------------- commands


def _subject(verification: Any) -> tuple[dict[str, Any], str, dict[str, Any]]:
    """The verified head, its manifest record id and its plan reading, or ``ViewsRefused``."""
    schemas = {
        "graph": strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA),
        "candidate": strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA),
    }
    revision, admission = strategic_views.require_verified(verification, schemas)
    record_id = admission["manifest_record_id"]
    if not record_id:
        raise strategic_views.ViewsRefused(
            "MANIFEST_RECORD_MISSING: the admission names no manifest record"
        )
    if len(revision["nodes"]) > MAX_NODES:
        raise strategic_views.ViewsRefused(
            f"TOO_MANY_NODES: {len(revision['nodes'])} nodes; one read returns {MAX_NODES}"
        )
    return revision, record_id, admission["plan_reading"]


def _identity(revision: Mapping[str, Any], record_id: str) -> dict[str, Any]:
    return {
        "plan_ref": revision["plan_ref"],
        "plan_revision_ref": revision["revision_ref"],
        "graph_digest": revision["graph_digest"],
        "manifest_record_id": record_id,
    }


def project(
    verification: Any,
    open_port: Callable[[], CegPort] = GateCegPort,
    *,
    namespace: str,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Send the verified revision to CEG. Raises ``ViewsRefused`` for anything unverified.

    ``open_port`` is called only after the revision passed. A core batch that fails stops the
    projection, because the rows after it name nodes that may be missing. An outward batch
    that CEG refuses is recorded and the rest go on.
    """
    revision, record_id, reading = _subject(verification)
    core, outward, not_projected = build_payloads(revision, record_id, namespace)
    receipt: dict[str, Any] = {
        "schema": PROJECTION_SCHEMA,
        "tenant": TENANT,
        "source": _identity(revision, record_id),
        "plan_reading": reading,
        "projection_digest": semantic_digest([_wire(p) for p in [*core, *outward]]),
        "rows": _row_counts([*core, *outward]),
        "not_projected": not_projected,
        "created": 0,
        "replayed": 0,
        "unresolved_refs": [],
        "claim": CLAIM,
        "authority_effect": "none",
    }
    if dry_run:
        return {**receipt, "status": DRY_RUN}
    try:
        port = open_port()
    except backend.StateUnavailable as exc:
        outcome, detail = classify(exc)
        return {**receipt, "status": outcome, "detail": detail}
    unresolved: list[dict[str, str]] = []
    for payload in [*core, *outward]:
        outside = payload.get("outside_ref")
        try:
            answer = port.call("sync", _wire(payload))
            if answer.get("status") != "success":
                raise CegFailure("UNEXPECTED_ANSWER", str(answer.get("status")))
        except CegActionRefused:
            raise
        except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
            outcome, detail = classify(exc)
            if outcome == REFUSED and outside is not None:
                unresolved.append({"ref": outside, "detail": detail})
                continue
            stopped = f"{payload['entity_type']}: {detail}"
            return {
                **receipt,
                "unresolved_refs": unresolved,
                "status": outcome,
                "detail": stopped,
            }
        receipt["created"] += int(answer.get("created_count") or 0)
        receipt["replayed"] += int(answer.get("replayed_count") or 0)
    receipt["unresolved_refs"] = unresolved
    return {**receipt, "status": PARTIAL if unresolved else OK}


def _row_counts(payloads: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for payload in payloads:
        entity = payload["entity_type"]
        counts[entity] = counts.get(entity, 0) + len(payload["batch"])
    return dict(sorted(counts.items()))


def expected_leverage(revision: Mapping[str, Any]) -> dict[str, float | None]:
    """``plan_leverage`` per node ref, by the pack's own rule, from the verified Plan alone.

    Distinct Plan nodes that depend on the node, that it enables, or whose enabling claim
    rests on it: n/(n+2), or None when there is none.
    """
    refs = {node["ref"] for node in revision["nodes"]}
    reliant: dict[str, set[str]] = {ref: set() for ref in refs}
    for rel in revision["relations"]:
        source, target = rel["source_ref"], rel["target_ref"]
        if source not in refs or target not in refs:
            continue
        if rel["relation"] == "depends_on":
            reliant[target].add(source)
        elif rel["relation"] == "enables":
            reliant[source].add(target)
            if rel.get("hypothesis_ref") in refs:
                reliant[rel["hypothesis_ref"]].add(source)
    return {ref: len(found) / (len(found) + 2) if found else None for ref, found in reliant.items()}


def _score(value: Any) -> float | None:
    """A dimension CEG measured. The pack scores "none recorded" null, which CEG sends as 0."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        return None
    return round(float(value), 6)


def _compare(
    revision: Mapping[str, Any], record: str, returned: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    """How the returned nodes differ from the verified Plan. Empty lists mean they do not."""
    wanted = {node["ref"]: _node_row(revision, node, record) for node in revision["nodes"]}
    leverage = expected_leverage(revision)
    content: list[str] = []
    relations: list[str] = []
    for ref in sorted(set(wanted) & set(returned)):
        stored = returned[ref]["candidate"]
        if any(stored.get(key) != value for key, value in wanted[ref].items()):
            content.append(ref)
        measured = _score((returned[ref].get("dimension_scores") or {}).get(PLAN_LEVERAGE))
        if measured != _score(leverage[ref]):
            relations.append(ref)
    missing, extra = sorted(set(wanted) - set(returned)), sorted(set(returned) - set(wanted))
    if not returned:
        status = NOT_PROJECTED
    elif missing:
        status = INCOMPLETE
    else:
        status = DRIFTED if extra or content or relations else CURRENT
    return {
        "status": status,
        "nodes_expected": len(wanted),
        "nodes_returned": len(returned),
        "missing": missing,
        "unexpected": extra,
        "content_differs": content,
        "relations_differ": relations,
    }


def frontier(
    verification: Any, open_port: Callable[[], CegPort] = GateCegPort, *, namespace: str
) -> dict[str, Any]:
    """What CEG computes over the projected revision, checked against the verified Plan."""
    revision, record_id, reading = _subject(verification)
    request = {
        "query": {"plan_revision_ref": revision["revision_ref"]},
        "match_direction": DIRECTION,
        "top_n": len(revision["nodes"]) + 1,
    }
    document: dict[str, Any] = {
        "schema": FRONTIER_SCHEMA,
        "tenant": TENANT,
        "match_direction": DIRECTION,
        "source": _identity(revision, record_id),
        "plan_reading": reading,
        "nodes": [],
        "projection": None,
        "claim": CLAIM,
        "authority_effect": "none",
    }
    try:
        answer = open_port().call("match", request)
        rows = answer["candidates"]
        rev = revision["revision_ref"]
        refs = {node_key(rev, node): node["ref"] for node in revision["nodes"]}
        keys = [str(row["candidate"]["node_key"]) for row in rows]
        # A key the verified Plan does not have stays a key and is reported as unexpected.
        returned = {refs.get(key, key): row for key, row in zip(keys, rows, strict=True)}
        if len(returned) != len(rows):
            raise CegFailure("UNEXPECTED_ANSWER", "one node was returned more than once")
    except CegActionRefused:
        raise
    except (KeyError, TypeError) as exc:
        return {**document, "status": CEG_UNAVAILABLE, "detail": f"malformed answer: {exc!r}"}
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, detail = classify(exc)
        return {**document, "status": outcome, "detail": detail}
    projection = _compare(revision, f"memory:{namespace}/{record_id}", returned)
    document["projection"] = projection
    document["nodes"] = [
        {
            "node_ref": ref,
            "node_kind": row["candidate"].get("node_kind"),
            "epistemic_class": row["candidate"].get("epistemic_class"),
            "score": _score(row.get("score")),
            "dimensions": {
                name: _score((row.get("dimension_scores") or {}).get(name)) for name in DIMENSIONS
            },
        }
        for ref, row in returned.items()
    ]
    document["query_ref"] = answer.get("query_id")
    # What an episode cites. No statement text: the Plan is read from Memory, not from here.
    document["frontier_digest"] = semantic_digest(
        {"source": document["source"], "nodes": document["nodes"], "projection": projection}
    )
    return {**document, "status": OK if projection["status"] == CURRENT else PARTIAL}


_EXIT = {OK: 0, DRY_RUN: 0, REFUSED: 1, FORBIDDEN: 1, CEG_UNAVAILABLE: 2, PARTIAL: 3}


def _record_read(result: Mapping[str, Any]) -> None:
    """Leave the frontier read in the session's usage log. Counting never fails a read."""
    # nosemgrep: l9.baseline.python.broad-except
    try:
        import capability_evidence  # noqa: PLC0415

        capability_evidence.record_read(
            "graph", "frontier", "strategic-plan", str(result.get("status"))
        )
    except Exception:  # noqa: BLE001
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="planner_ceg.py", allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("project", "send the admitted head to CEG"),
        ("frontier", "read CEG's counts over the projected head"),
    ):
        command = sub.add_parser(name, help=text, allow_abbrev=False)
        command.add_argument("--bundle", type=Path, required=True, help="Memory read bundle")
        if name == "project":
            command.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        namespace = load_retrieval_key().namespace
        verification = strategic_views.verified_revision(args.bundle, strategic_views.MODE_PATH)
        if args.command == "project":
            result = project(verification, namespace=namespace, dry_run=args.dry_run)
        else:
            result = frontier(verification, namespace=namespace)
            _record_read(result)
    except strategic_views.ViewsRefused as exc:
        result = {"status": REFUSED, "reasons": exc.reasons, "authority_effect": "none"}
    except (strategic_plan.ProjectionUnreadable, PlanWriteError) as exc:
        print(json.dumps({"status": "UNRESOLVED", "reason": str(exc)}, sort_keys=True))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return _EXIT[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
