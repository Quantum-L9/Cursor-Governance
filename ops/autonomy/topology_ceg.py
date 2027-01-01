#!/usr/bin/env python3
"""Send lowered Topology evidence to CEG's ``l9-ops`` domain, check that it arrived, and ask it.

L9-DOMAIN-OPERATIONALIZATION-01. Two owners already exist and stay the owners:
``ops/scripts/topology_query.py`` finds and digest-checks the published packets, and
Cognitive.Engine.Graphs ``tools/lower_topology_packets.py`` lowers them into ``sync`` batches and a
manifest. This module joins the two and carries the result through ``planner_ceg.GateCegPort``,
the one Gate client for that tenant. It adds no client, store, mapping or graph semantics.

    topology_ceg.py index --out INDEX.jsonl
        Fetch every unit's newest packet and write the index the lowering tool reads. It prints
        the ``--bundle-root`` to pass with it.
    topology_ceg.py send --run DIR [--live]
        DIR is one ``lower_topology_packets.py --out`` directory. Without ``--live`` nothing is
        sent: the receipt says what would be.
    topology_ceg.py verify --run DIR
        Ask CEG which repositories provide each capability kind, and compare with DIR.
    topology_ceg.py ask KIND
        Ask CEG which repositories provide KIND (``command``, ``http-route``, ``library-export``),
        best first, each with its status. Those whose every such fact was retired on evidence are
        listed apart. An empty answer means the graph holds none, not that none exists.
    topology_ceg.py dependents OWNER/NAME
        Ask CEG what refers to that repository, with the kind, the file and line, the revision and
        the time. ``dependents``: a package it takes, a workflow or action it runs, a checkout whose
        code it runs. ``checked_out``: a checkout whose use Topology does not state; read the line.
        ``unconfirmed``: a reference the newest packet applied does not state.

    topology_ceg.py feed --ceg CHECKOUT --work DIR [--live]
        One whole refresh for a scheduled job: index, lower with that checkout of
        Cognitive.Engine.Graphs, send, verify. It prints counts, digests, times and a status, and
        no repository, file or message. ``STALE`` means that the newest publication is older than
        ``MAX_AGE_HOURS``; the rows are sent all the same.

    topology_ceg.py feed ... --reconcile ENV (--previous DIR | --sent DIR ... | --empty-graph)
    topology_ceg.py send --run DIR --reconcile ENV [--live]
        The same, and it ends what earlier runs left in the graph of ENV (``staging``, ``prod``).
        See "Ending earlier runs". Without ``--reconcile`` nothing is ended and nothing changes.

**The status of a fact.** ``confirmed``: the newest packet applied states it. ``unconfirmed``: an
earlier packet stated it, the newest one does not, and nothing qualified retired it; that does not
show that it ended. ``retired``: withdrawn by a qualified retirement, which the answer names; it is
never offered. ``not_known``: CEG sent no status, as l9-ops 0.8.0 does; it is never taken for
``confirmed``. A row has its best fact's status. ``retired`` is null when CEG sent no such list.
``fact_status_gaps`` names what CEG could not read: that list, or the id of a candidate, whose row
then has ``status_gap``.

**What ``dependents`` claims.** What Topology observed, never that a list is complete. An empty
answer is ``NOT_OBSERVED``, or ``UNKNOWN_REPOSITORY`` when no published packet describes that
repository and CEG, asked for it by name and for providers, does not name it either.
``possibly_cut_off`` is true when CEG returned as many rows as were asked for. Until CEG serves the
domain the answer is an error, and ``topology_query.py find`` is the way.

**Only what the lowering recorded.** Every batch must match its digest in the manifest, and the
manifest must name this tenant. A mismatch is refused before a client exists.

**Order and failure.** Batches go in the manifest's order, nodes before edges. The first request
that fails stops the run, because later rows name nodes that may be missing. CEG refuses to write
one ``evidence_ref`` twice, so sending the same run again creates nothing. That is why a
stopped run is simply sent again.

**Every row is accounted for.** CEG answers ``success`` for a batch of which it stored only a part,
so the status alone accepts nothing. Each batch's counts must add up to the rows sent, and a count
that is not there is a failure like any other. Repositories, capabilities and references: every row
is stored, new or as it was; one that CEG rejects, that names no stored node, that loses a taxonomy
link or that no count covers is not. Relations: each evidence is created or replayed, or its own
outcome says that it holds. A row that is answered and not stored does not stop the run: the rest
is sent, so that all that can hold does and all that can end does, and the run is ``INCOMPLETE``.
``not_stored`` lists each batch it was in with the counts and the reasons, ``not_applied`` counts
the outcomes of relations that do not hold, and ``accepted`` has every batch taken whole. A
property that the pack does not declare is dropped by CEG and listed there; its row is stored.

**Older than what is stored** is a reason of its own: such a row is not lost. CEG only counts them,
so after the last request the rows of that batch are sent again in halves, which writes nothing
new, and ``older.json`` in the run directory names them; no output does. It means that this run is
not the newest evidence, or that a capability which two repositories provide is no longer in the
newer one's packet: its row then takes the older packet's time, and the relations are right.

**What ``verify`` proves.** Presence of this run's providers, by name. One that comes back
unconfirmed or retired is a defect like a missing one: this run states it. One without a status is
counted, not failed. A repository CEG returns that this run does not name is listed, not failed: an
earlier run's fact may still be stored. It does not read back properties or dependency edges.
With outcomes emitted, each verdict is also recorded in CEG (``ProviderOutcome``) under the
match's id and evaluation coordinates, keyed ``<run>:<kind>:<repository>`` so a re-run records
nothing new. A served provider's scores ride in the fingerprint — the ranking evidence; a
provider CEG did not return has none and teaches no ranking. Incorrect membership is a graph
correctness defect first: outcomes never mask it, and verify's status still says so.

**Ending earlier runs.** Each packet adds its own relations, so without this the graph grows with
every run. ``--reconcile`` lowers with the owner's own ``--reconcile``. Which evidence ends is
decided there and only there; this module sends the withdrawals after the batches and keeps what the
next run needs. CEG must have ``RELATIONSHIP_WITHDRAWAL_ENABLED``,
``WITHDRAWN_EDGES_EXCLUDED_ENABLED`` and ``SYNC_STALE_ROW_GUARD_ENABLED`` on; off, it refuses the
rows.

* The run directory is what to keep, whole, one per environment. ``reconcile.json`` in it names the
  environment, binds every file by digest and holds ``state``: ``lowered``, ``sending``, then
  ``complete`` once CEG has accepted the last withdrawal. Keep it before sending and again after.
* ``--previous`` takes the newest kept run and refuses one that is missing, changed, of the other
  environment or not ``complete``. A run that is not complete is sent again, whole, first.
* ``--sent`` names every run the graph already holds, when there is no kept run to follow: each
  one sent before ``--reconcile`` was used, or after a kept run was lost. Name all of them; one left
  out stays live. ``--empty-graph`` says that there is none. Neither is ever assumed.
* Before anything is sent the run is refused when a publishing run failed after it had stored
  packets and no later one published those units, or when a repository of the earlier run is
  missing. ``absent.json`` in the work directory names the missing ones, the output only counts
  them; ``--absent OWNER/NAME`` says that one is known to be gone. Its facts stay as they are.
* A withdrawal that CEG does not apply (``withdrawal_evidence_not_found``, another owner, a newer
  version) leaves the run not complete, and the receipt counts it.

**Who signs.** ``send`` signs as the feed, whose key only the sending workflow holds. ``verify``,
``ask`` and ``dependents`` only read, and sign as ``l9-ops-session``, which Gate allows ``match``
and nothing else. The one write ``verify`` can make is the outcomes it records with
``--emit-outcomes`` (and the feed cycle does after a live send): those sign as the feed, bind to
the match's own coordinates, and never change verify's status — correctness is proved by the
comparison, learning is CEG's afterwards.

**Which Gate.** Production, unless ``L9_GATE_ENVIRONMENT=staging``. The receipt names it;
``GATE_URL`` there means that the process brought its own Gate settings.

Exit codes: 0 OK, dry run or nothing observed, 1 refused or forbidden, 2 CEG or a packet
unavailable, 3 incomplete, stale or an unknown repository.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
for _path in (str(_HERE), str(_HERE.parent / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import planner_ceg  # noqa: E402
import topology_query  # noqa: E402

SEND_SCHEMA = "l9.topology-ceg-send/v1"
VERIFY_SCHEMA = "l9.topology-ceg-verify/v1"
ASK_SCHEMA = "l9.topology-ceg-ask/v1"
DEPENDENTS_SCHEMA = "l9.topology-ceg-dependents/v1"
FEED_SCHEMA = "l9.topology-ceg-feed/v1"
RUN_SCHEMA = "l9-ops.topology-lower/v1"
RECONCILE_SCHEMA = "l9.topology-ceg-reconcile/v1"
DIRECTION = "capability_providers"
DEPENDENTS_DIRECTION = "repository_references"
#: The kind that shows presence, not use (Topology's owner, 2026-12-30).
CHECKOUT_ONLY = "checkout_only"
#: The edge from a reference to the repository that declares it.
DECLARED_IN = "DECLARED_IN"
#: The edge from a reference to the repository it names.
REFERS_TO = "REFERS_TO"
REFERENCE_PREFIX = "reference:"
#: Asked for by name: CEG's default is 10, and an answer cut there looks complete.
MAX_REFERENCES = 200
#: The kinds asked for when no packet describes a repository: does CEG name it as a provider?
PROVIDER_KINDS = ("command", "http-route", "library-export")
NOT_OBSERVED = "NOT_OBSERVED"
UNKNOWN_REPOSITORY = "UNKNOWN_REPOSITORY"
STALE = "STALE"
CONFIRMED, UNCONFIRMED, RETIRED = "confirmed", "unconfirmed", "retired"
NOT_KNOWN = "not_known"
#: What a status says, given with every answer that holds one.
STATUS_MEANS = {
    CONFIRMED: "stated by the newest packet applied, as of the row's revision and observed_at",
    UNCONFIRMED: "observed earlier and not stated by the newest packet applied, without a qualified"
    " retirement; this does not show that it ended",
    RETIRED: "withdrawn by a qualified retirement: `withdrawn.version` is the publication time of"
    " the observation that showed the end, in seconds since 1970, and `withdrawn.at` is when CEG"
    " recorded it; do not use it",
    NOT_KNOWN: "status not known: the graph sent none; do not take it for confirmed",
}
#: Said of a row that CEG names in `fact_status_gaps`.
STATUS_GAP = "the graph could not read the status of this row: ask again"
#: Topology publishes several times a day; two days without a publication is a stopped feed.
MAX_AGE_HOURS = 48
#: The entity types the lowering emits. Anything else is not Topology evidence.
ENTITIES = (
    "repositories",
    "capabilities",
    "references",
    "provides",
    "depends-on",
    "reference-declared-in",
    "reference-to",
)

#: The entity types of relations: what a withdrawal can name and CEG acknowledges row by row.
RELATIONS = ENTITIES[3:]
#: The Gates a kept run can belong to, as ``L9_GATE_ENVIRONMENT`` spells them.
ENVIRONMENTS = ("staging", "prod")
#: What a later run needs of this one, and what sends this one again.
KEPT_FILES = ("manifest", "batches", "withdrawals", "accepted", "reconciliation")
STATE_FILE = "reconcile.json"
LOWERED, SENDING, COMPLETE = "lowered", "sending", "complete"
#: CEG's per-row outcomes that say: this row holds now (``ceg.relationship_withdrawal_ack.v1``).
ASSERTED = frozenset({"created", "replayed", "version_advanced", "reinstated"})
ENDED = frozenset({"withdrawn", "withdrawal_not_newer"})
#: Where a run directory names the rows that are older than what is stored.
OLDER_FILE = "older.json"
#: Requests that one run spends on finding them.
MAX_LOOKUPS = 100
NODE_IDS = dict(zip(ENTITIES[:3], ("repository_id", "capability_id", "reference_id"), strict=True))
#: Why a row does not count as stored. Fixed texts: the feed prints them.
OLDER = "older than what is stored"
UNMATCHED = "incomplete, and naming no stored node"
REJECTED = "rejected by validation"
UNLINKED = "stored without a taxonomy link"
LINKS_NOT_KNOWN = "stored, but the graph could not check their taxonomy links"
UNACCOUNTED = "not accounted for: the answer's counts do not add up to the rows sent"
NOT_HELD = "the graph did not apply every relation of this run: not_applied counts the outcomes"
SEND_AGAIN = (
    "send that run again, whole, with `send --run DIR --reconcile ENV --live`, then lower the next"
)
NOT_APPLIED = (
    "the graph is not in the state the earlier runs say: it did not apply every row, so this run"
    " is not complete"
)
LOWER_AGAIN = (
    "lower again with --sent for every run this environment really received, this one included"
)
NAME_THE_EARLIER = (
    "name what the graph holds: --previous with the newest kept run, or --sent once for every run"
    " sent to this environment, or --empty-graph when it holds none; a missing run is never taken"
    " for a first one"
)


def feed_port() -> planner_ceg.CegPort:
    """The same bounded client, as the feed. Its key is held only by the workflow that sends,
    which brings its own Gate settings; anywhere else this stops for want of an identity."""
    return planner_ceg.GateCegPort("l9-ops-topology")


def session_port() -> planner_ceg.CegPort:
    """The same bounded client for a session that asks. Gate lets this key ``match`` only."""
    return planner_ceg.GateCegPort("l9-ops-session")


class RunRefused(ValueError):
    """The lowered run is not what its manifest describes. Nothing was sent."""


class EntryRefused(RunRefused):
    """A reconciled run may not start. The text is fixed: it names no repository and no file."""


def _digest(value: Any) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return f"sha256:{hashlib.sha256(data.encode('utf-8')).hexdigest()}"


def _lines(path: Path) -> list[dict[str, Any]]:
    try:
        rows = [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]
    except (OSError, ValueError) as exc:
        raise RunRefused(f"{path.name} is unreadable: {type(exc).__name__}") from exc
    if not all(isinstance(row, dict) for row in rows):
        raise RunRefused(f"{path.name} holds a line that is not an object")
    return [row for row in rows if set(row) != {"_l9_meta"}]


def _in_order(entities: list[Any]) -> bool:
    return all(entity in ENTITIES for entity in entities) and entities == sorted(
        entities, key=ENTITIES.index
    )


def load_run(
    directory: Path, *, reconciled: bool = False
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """``(identity, payloads)`` of one lowered run, each batch checked against the manifest.

    A ``reconciled`` run ends with the repositories again: that row makes its packet current."""
    manifest, payloads = _lines(directory / "manifest.jsonl"), _lines(directory / "batches.jsonl")
    head, tail = (manifest[0], manifest[-1]) if manifest else ({}, {})
    if head.get("schema") != RUN_SCHEMA or head.get("tenant") != planner_ceg.TENANT:
        raise RunRefused(f"the manifest is not a {RUN_SCHEMA} for {planner_ceg.TENANT}")
    recorded = [(row.get("entity_type"), row.get("sha256")) for row in manifest if "batch" in row]
    found = [(p.get("entity_type"), _digest(p)) for p in payloads]
    if not payloads or recorded != found:
        raise RunRefused("the batches are not the ones the manifest records")
    entities = [entity for entity, _ in found]
    while reconciled and len(entities) > 1 and entities[-1] == ENTITIES[0]:
        entities.pop()
    if not _in_order(entities):
        raise RunRefused(f"the batches are not {', '.join(ENTITIES)} in that order")
    identity = {
        "content_sha256": tail.get("content_sha256"),
        "publications": sorted(
            {
                f"{entry['publication']['run_id']} {entry['publication']['published_at']}"
                for entry in head["inputs"]
            }
        ),
    }
    return identity, payloads


def _file_digest(path: Path) -> str:
    try:
        return f"sha256:{hashlib.sha256(path.read_bytes()).hexdigest()}"
    except OSError as exc:
        raise EntryRefused(f"{path.name} of a kept run is missing; {NAME_THE_EARLIER}") from exc


def _write_state(directory: Path, state: Mapping[str, Any]) -> None:
    """Whole or not at all: half a state file would read as a lost run."""
    scratch = directory / f"{STATE_FILE}.tmp"
    scratch.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", "utf-8")
    scratch.replace(directory / STATE_FILE)


def _begin(directory: Path, environment: str) -> None:
    """Bind a run that was just lowered to its environment and its files."""
    files = {name: _file_digest(directory / f"{name}.jsonl") for name in KEPT_FILES}
    state = {
        "schema": RECONCILE_SCHEMA,
        "environment": environment,
        "state": LOWERED,
        "files": files,
    }
    _write_state(directory, state)


def _kept(directory: Path, environment: str) -> dict[str, Any]:
    """The state of a kept run, once its files and its environment are the ones it names."""
    try:
        state = json.loads((directory / STATE_FILE).read_text("utf-8"))
        named = (state["schema"], state["environment"], state["state"], dict(state["files"]))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise EntryRefused(f"no kept run with a readable {STATE_FILE}; {NAME_THE_EARLIER}") from exc
    if named[0] != RECONCILE_SCHEMA or named[2] not in (LOWERED, SENDING, COMPLETE):
        raise EntryRefused(f"{STATE_FILE} is not a {RECONCILE_SCHEMA}; {NAME_THE_EARLIER}")
    if named[1] != environment:
        raise EntryRefused("the kept run belongs to another environment; name this one's own")
    if named[3] != {name: _file_digest(directory / f"{name}.jsonl") for name in KEPT_FILES}:
        raise EntryRefused("the kept run's files are not the ones it was lowered with; restore it")
    return dict(state)


def _reconciled(directory: Path) -> bool:
    return (directory / STATE_FILE).is_file()


def _withdrawals(directory: Path) -> list[dict[str, Any]]:
    payloads = _lines(directory / "withdrawals.jsonl")
    try:
        sound = all(
            payload["entity_type"] in RELATIONS
            and payload["batch"]
            and all(row["op"] == "withdraw" for row in payload["batch"])
            for payload in payloads
        )
    except (KeyError, TypeError) as exc:
        raise RunRefused("the withdrawals are malformed") from exc
    if not sound:
        raise RunRefused("withdrawals.jsonl holds a row that is not a withdrawal of a relation")
    return payloads


def _outcomes(answer: Mapping[str, Any], sent: int) -> dict[str, int]:
    """CEG's per-row outcomes of one relation batch, counted. One for every row, or no answer."""
    counted: dict[str, int] = defaultdict(int)
    try:
        for row in answer["relationship_rows"]:
            counted[_word(row["outcome"])] += 1
    except (KeyError, TypeError, ValueError) as exc:
        raise planner_ceg.CegFailure(
            "UNEXPECTED_ANSWER", "a relation batch without its row outcomes"
        ) from exc
    if sum(counted.values()) != sent:
        raise planner_ceg.CegFailure("UNEXPECTED_ANSWER", "not one outcome for every row")
    return dict(counted)


def _count(answer: Mapping[str, Any], name: str, absent: int | None = None) -> int:
    """One count of an answer. Without ``absent`` it has to be there: no count is no acceptance."""
    value = answer.get(name, absent)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise planner_ceg.CegFailure("UNEXPECTED_ANSWER", f"an answer without a usable {name}")
    return value


def _node_reasons(answer: Mapping[str, Any], sent: int) -> dict[str, int]:
    """Why rows of a node batch are not stored as sent, counted. Empty: all of them are.

    CEG counts a row that named no node as synced too, so it is never added a second time. In its
    two-writer form a refused row stands in ``rows`` only, where stale rows are repeated.
    """
    named: dict[str, int] = defaultdict(int)
    try:
        for row in answer.get("rows", ()):
            named[_word(row["outcome"])] += 1
        unlinked = answer.get("taxonomy_unlinked", {})
        links = sum(_count(unlinked, edge) for edge in unlinked)
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise planner_ceg.CegFailure("UNEXPECTED_ANSWER", "unreadable row outcomes") from exc
    stale = max(_count(answer, "stale_count", 0), named.pop("stale", 0))
    rejected, unmatched = (_count(answer, f"{name}_count", 0) for name in ("rejected", "unmatched"))
    counted = _count(answer, "synced_count") + stale + rejected + named["refused"]
    reasons = {OLDER: stale, REJECTED: rejected, UNMATCHED: unmatched, UNLINKED: links}
    reasons[LINKS_NOT_KNOWN] = sent if answer.get("taxonomy_unlinked_unavailable") else 0
    reasons |= {f"answered with {outcome}": count for outcome, count in named.items()}
    if counted not in (sent, sent - unmatched):  # an update-only endpoint leaves those out
        reasons[UNACCOUNTED] = abs(sent - counted)
    return {reason: count for reason, count in reasons.items() if count}


def _accounted(entity: str, part: Sequence[Mapping[str, Any]], answer: Any) -> dict[str, Any]:
    """The receipt of one batch. ``reasons`` is in it when not every row of it is stored.

    A relation batch with row outcomes has none for them: whether an outcome says that the row
    holds is for ``_Tally`` to judge, because a withdrawal holds by other outcomes.
    """
    status = answer.get("status")
    if status != "success" and (entity in RELATIONS or status != "all_rejected"):
        raise planner_ceg.CegFailure("UNEXPECTED_ANSWER", str(status))
    entry: dict[str, Any] = {"entity_type": entity, "rows": len(part)}
    entry["synced_count"] = _count(answer, "synced_count")
    if entity not in RELATIONS:
        for name in ("stale_count", "unmatched_count", "rejected_count", "undeclared_properties"):
            if name in answer:
                entry[name] = answer[name]
        reasons = _node_reasons(answer, len(part))
    else:
        missing = abs(len(part) - entry["synced_count"])
        for name in ("created_count", "replayed_count"):
            entry[name] = _count(answer, name, 0 if "relationship_rows" in answer else None)
        if "relationship_rows" not in answer:  # one evidence is one relation, however often sent
            evidence = {row.get("evidence_ref") for row in part}
            held = entry["created_count"] + entry["replayed_count"]
            missing = missing or abs(len(evidence) - held)
        reasons = {UNACCOUNTED: missing} if missing else {}
    return {**entry, "reasons": reasons} if reasons else entry


def _older_rows(
    port: planner_ceg.CegPort,
    entity: str,
    part: Sequence[dict[str, Any]],
    older: int,
    lookups: Iterator[int],
) -> list[dict[str, Any]]:
    """The rows of one batch that CEG counted as older. It names none, so halves are sent again:
    a row that is stored is the same row, and an older one is still not written. A lookup that
    fails, or one too many, leaves the rest unnamed: the run is red either way."""
    found: list[dict[str, Any]] = []
    open_halves = [(list(part), older)]
    while open_halves:
        rows, count = open_halves.pop()
        if count >= len(rows):
            found += rows
            continue
        half = len(rows) // 2
        for piece in (rows[half:], rows[:half]):
            if next(lookups, None) is None:
                return found
            try:
                answer = port.call("sync", {"entity_type": entity, "batch": piece})
                inside = _count(answer, "stale_count", 0)
            except Exception:  # noqa: BLE001 - only the names are lost, and that is counted
                return found
            if inside:
                open_halves.append((piece, inside))
    return found


class _Tally:
    """What CEG's answers say of the rows of one run that do not hold."""

    def __init__(self) -> None:
        self.not_applied: dict[str, int] = defaultdict(int)
        self.not_stored: list[dict[str, Any]] = []
        self._older: list[tuple[str, Sequence[dict[str, Any]], int]] = []

    def take(
        self, entity: str, part: Sequence[dict[str, Any]], answer: Any, held: frozenset[str]
    ) -> tuple[dict[str, Any], dict[str, int]]:
        """The receipt of one batch and its row outcomes, none when CEG sent none."""
        entry = _accounted(entity, part, answer)
        outcomes = _outcomes(answer, len(part)) if "relationship_rows" in answer else {}
        for outcome, count in outcomes.items():
            if outcome not in held:
                self.not_applied[outcome] += count
        if "reasons" in entry:
            self.not_stored.append(entry)
            if older := entry["reasons"].get(OLDER):
                self._older.append((entity, part, older))
        return entry, outcomes

    def found(self) -> dict[str, Any]:
        """The counts, for every receipt: one that ends early also says what it met before."""
        said: dict[str, Any] = {"not_applied": dict(self.not_applied)}
        return said | ({"not_stored": self.not_stored} if self.not_stored else {})

    def ended(self, directory: Path, port: planner_ceg.CegPort, relations: str) -> dict[str, Any]:
        """The end of a run that was sent to its last row; ``OK`` only when every row holds."""
        if not self.not_applied and not self.not_stored:
            return {**self.found(), "status": planner_ceg.OK}
        said = [relations] if self.not_applied else []
        for entry in self.not_stored:
            reasons = ", ".join(f"{count} {reason}" for reason, count in entry["reasons"].items())
            said.append(f"{entry['entity_type']}: of {entry['rows']} rows {reasons}")
        if self._older:
            lookups = iter(range(MAX_LOOKUPS))
            rows = [
                {"entity_type": entity, "id": row.get(NODE_IDS[entity])}
                | {"sync_version": row.get("sync_version")}
                for entity, part, older in self._older
                for row in _older_rows(port, entity, part, older, lookups)
            ]
            count = sum(older for _, _, older in self._older)
            named = {"reason": OLDER, "count": count, "rows": rows}
            (directory / OLDER_FILE).write_text(json.dumps(named, indent=2) + "\n", "utf-8")
            said.append(f"{OLDER_FILE} in the run directory names {len(rows)} of these {count}")
        incomplete = {"status": planner_ceg.INCOMPLETE, "detail": "; ".join(said)}
        return {**self.found(), **incomplete}


def _parts(
    payloads: Sequence[Mapping[str, Any]], held: frozenset[str]
) -> Iterator[tuple[str, list[dict[str, Any]], frozenset[str]]]:
    """The batches within the client's bound, in order, with the outcomes that say "it holds"."""
    for payload in payloads:
        batch = payload["batch"]
        for at in range(0, len(batch), planner_ceg.MAX_BATCH):
            yield payload["entity_type"], batch[at : at + planner_ceg.MAX_BATCH], held


def send_reconciled(
    directory: Path,
    environment: str,
    open_port: Callable[[], planner_ceg.CegPort] = feed_port,
    *,
    live: bool = False,
) -> dict[str, Any]:
    """Send one reconciled run: its batches, then its withdrawals, then mark it complete.

    Sending it again in full is always right and changes nothing that already holds. A row that
    CEG answers but does not apply does not stop the run, so that all that can end does; the run
    is then not complete.
    """
    state = _kept(directory, environment)
    identity, batches = load_run(directory, reconciled=True)
    withdrawals = _withdrawals(directory)
    rows: dict[str, int] = defaultdict(int)
    for payload in batches:
        rows[payload["entity_type"]] += len(payload["batch"])
    receipt: dict[str, Any] = {
        "schema": SEND_SCHEMA,
        "tenant": planner_ceg.TENANT,
        "environment": environment,
        "source": identity,
        "rows": dict(rows),
        "withdrawals": sum(len(payload["batch"]) for payload in withdrawals),
        "accepted": [],
        "withdrawn": 0,
        "not_applied": {},
        "state": state["state"],
        "authority_effect": "none",
    }
    if not live:
        return {**receipt, "status": planner_ceg.DRY_RUN}
    tally, entity = _Tally(), "client"
    try:
        port = open_port()
        (directory / OLDER_FILE).unlink(missing_ok=True)
        # Written before the first request: from here on the graph may hold part of this run.
        _write_state(directory, {**state, "state": SENDING})
        receipt["state"] = SENDING
        for entity, part, held in (*_parts(batches, ASSERTED), *_parts(withdrawals, ENDED)):
            answer = port.call("sync", {"entity_type": entity, "batch": part})
            if entity in RELATIONS:
                _outcomes(answer, len(part))  # with withdrawals on, CEG always sends them
            accepted, counts = tally.take(entity, part, answer, held)
            if held is ENDED:
                receipt["withdrawn"] += counts.get("withdrawn", 0)
                continue
            if entity in RELATIONS:
                accepted["created_count"] = counts.get("created", 0)
                accepted["replayed_count"] = counts.get("replayed", 0)
            if "reasons" not in accepted:
                receipt["accepted"].append(accepted)
    except planner_ceg.CegActionRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, detail = planner_ceg.classify(exc)
        failed = {"status": outcome, "detail": f"{entity}: {detail}", "next": SEND_AGAIN}
        return {**receipt, **tally.found(), **failed}
    ended = tally.ended(directory, port, NOT_APPLIED)
    if ended["status"] != planner_ceg.OK:
        lost = any(set(entry["reasons"]) - {OLDER} for entry in tally.not_stored)
        return {**receipt, **ended, "next": SEND_AGAIN if lost else LOWER_AGAIN}
    _write_state(directory, {**state, "state": COMPLETE})
    return {**receipt, **ended, "state": COMPLETE}


def send(
    directory: Path,
    open_port: Callable[[], planner_ceg.CegPort] = feed_port,
    *,
    live: bool = False,
) -> dict[str, Any]:
    """Send one lowered run. Without ``live`` no client is opened."""
    identity, payloads = load_run(directory)
    rows: dict[str, int] = defaultdict(int)
    for payload in payloads:
        rows[payload["entity_type"]] += len(payload["batch"])
    receipt: dict[str, Any] = {
        "schema": SEND_SCHEMA,
        "tenant": planner_ceg.TENANT,
        "source": identity,
        "rows": dict(rows),
        "accepted": [],
        "not_applied": {},
        "authority_effect": "none",
    }
    if not live:
        return {**receipt, "status": planner_ceg.DRY_RUN}
    tally, entity = _Tally(), "client"
    try:
        port = open_port()
        (directory / OLDER_FILE).unlink(missing_ok=True)
        for entity, part, held in _parts(payloads, ASSERTED):
            answer = port.call("sync", {"entity_type": entity, "batch": part})
            accepted, _ = tally.take(entity, part, answer, held)
            if "reasons" not in accepted:
                receipt["accepted"].append(accepted)
    except planner_ceg.CegActionRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, detail = planner_ceg.classify(exc)
        return {**receipt, **tally.found(), "status": outcome, "detail": f"{entity}: {detail}"}
    return {**receipt, **tally.ended(directory, port, NOT_HELD)}


def expected_providers(payloads: list[dict[str, Any]]) -> dict[str, set[str]]:
    """Capability kind to the repositories this run says provide one."""
    kinds = {
        row["capability_id"]: row.get("capability_kind")
        for payload in payloads
        if payload["entity_type"] == "capabilities"
        for row in payload["batch"]
    }
    providers: dict[str, set[str]] = defaultdict(set)
    for payload in payloads:
        if payload["entity_type"] == "provides":
            for row in payload["batch"]:
                if kind := kinds.get(row["to_id"]):
                    providers[kind].add(row["from_id"])
    return dict(providers)


def verify(
    directory: Path,
    open_port: Callable[[], planner_ceg.CegPort] = session_port,
    *,
    emit_outcomes: bool = False,
) -> dict[str, Any]:
    """Compare CEG's answer per capability kind with the providers this run names.

    With ``emit_outcomes`` the same verdicts are recorded in CEG as outcomes
    (the feed-verification learning loop): one per (kind, repository), success
    for a provider this run names that CEG returns confirmed, failure for one
    it names that comes back missing, unconfirmed or retired, and for one CEG
    returns that this run does not name. Emission never changes this
    document's status: correctness is what verify proves, learning is what
    CEG does with the record afterwards. A kind whose answer carries no
    ``match_id``/evaluation coordinates (the deployment flags behind them are
    off) emits nothing and is counted, not failed.
    """
    identity, payloads = load_run(directory, reconciled=_reconciled(directory))
    document: dict[str, Any] = {
        "schema": VERIFY_SCHEMA,
        "tenant": planner_ceg.TENANT,
        "source": identity,
        "kinds": {},
        "authority_effect": "none",
    }
    complete = True
    emitted = 0
    emit_failed = 0
    emit_skipped_kinds = 0
    try:
        port = open_port()
        for kind, expected in sorted(expected_providers(payloads).items()):
            answer = port.call(
                "match",
                {
                    "query": {"capability_kind": kind},
                    "match_direction": DIRECTION,
                    "top_n": planner_ceg.MAX_NODES,
                },
            )
            binding = _outcome_binding(answer) if emit_outcomes else None
            answer = _checked(answer)
            found = _repositories(answer)
            retired = {row["repository_id"] for row in _retired(answer, "repository_id") or ()}
            offered = {name: _status(row) for name, row in found.items() if _status(row) != RETIRED}
            by_status = {
                status: {name for name, given in offered.items() if given == status}
                for status in (UNCONFIRMED, NOT_KNOWN)
            }
            sound = set(offered) - by_status[UNCONFIRMED]
            document["kinds"][kind] = {
                "present": len(expected & sound),
                "missing": sorted(expected - set(offered) - retired),
                "unconfirmed": sorted(expected & by_status[UNCONFIRMED]),
                "retired": sorted(expected & retired),
                "status_not_known": len(expected & by_status[NOT_KNOWN]),
                "not_in_this_run": sorted(set(offered) - expected),
            }
            complete = complete and expected <= sound
            if emit_outcomes:
                if binding is None:
                    emit_skipped_kinds += 1
                else:
                    sent, failed = _emit_verdicts(
                        port,
                        run_id=str(identity.get("content_sha256") or "")[:16],
                        kind=kind,
                        binding=binding,
                        success=sorted(expected & sound),
                        failure=sorted((expected - sound) | (set(offered) - expected)),
                        rows=found,
                    )
                    emitted += sent
                    emit_failed += failed
    except planner_ceg.CegActionRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, detail = planner_ceg.classify(exc)
        return {**document, "status": outcome, "detail": detail}
    if emit_outcomes:
        document["outcomes"] = {
            "emitted": emitted,
            "failed": emit_failed,
            "kinds_without_coordinates": emit_skipped_kinds,
        }
    return {**document, "status": planner_ceg.OK if complete else planner_ceg.INCOMPLETE}


def _outcome_binding(answer: Mapping[str, Any]) -> dict[str, Any] | None:
    """The coordinates an outcome binds to, taken from the raw answer before
    ``_checked`` rebuilds it from named fields. Every value is plain-checked
    the same way; anything missing or malformed means no binding, hence no
    emission for that kind — an unbound verdict teaches nothing traceable."""
    try:
        match_id = _word(answer["match_id"])
        evaluation = answer["evaluation"]
        weights = answer["scoring_meta"]["weights_used"]
        total = answer["total_candidates"]
        if type(total) is not int or total < 0:
            return None
        return {
            "match_id": match_id,
            "evaluation_id": _word(evaluation["evaluation_id"]),
            "spec_digest": _word(evaluation["spec_digest"]),
            "weights_used": {name: _number(value) for name, value in weights.items()},
            "total_candidates": total,
        }
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def _outcome_key(run_id: str, kind: str, repository: str) -> str:
    """The producer's idempotency key. CEG admits [A-Za-z0-9_.:-] up to 128
    characters; repository ids carry '/' and ':', so '/' is encoded."""
    return f"{run_id}:{kind}:{repository.replace('/', '_')}"[:128]


def _emit_verdicts(
    port: planner_ceg.CegPort,
    *,
    run_id: str,
    kind: str,
    binding: Mapping[str, Any],
    success: list[str],
    failure: list[str],
    rows: Mapping[str, Mapping[str, Any]],
) -> tuple[int, int]:
    """Record verify's verdicts as CEG outcomes. Returns (sent, failed).

    A served row carries its scores into the fingerprint — that is the
    ranking evidence CEG learns from. A provider CEG did not return has no
    served row and no scores: its failure is recorded for lineage (the full
    verdict record) and teaches no ranking. Membership correctness stays
    verify's own status either way; nothing here masks a sync defect.
    """
    sent = failed = 0
    for repository, verdict in [(name, "success") for name in success] + [
        (name, "failure") for name in failure
    ]:
        row = rows.get(repository)
        fingerprint: dict[str, Any] = {"match_direction": DIRECTION}
        if row is not None and row.get("dimension_scores"):
            fingerprint.update(
                {
                    "active_dimensions": sorted(row["dimension_scores"]),
                    "candidate_count": binding["total_candidates"],
                    "dimension_scores": row["dimension_scores"],
                    "dimension_weights": binding["weights_used"],
                }
            )
        try:
            port.call(
                "outcomes",
                {
                    "match_id": binding["match_id"],
                    "candidate_id": repository,
                    "outcome": verdict,
                    "outcome_id": _outcome_key(run_id, kind, repository),
                    "evaluation_id": binding["evaluation_id"],
                    "spec_digest": binding["spec_digest"],
                    "fingerprint": fingerprint,
                },
            )
            sent += 1
        except Exception:  # noqa: BLE001 - counted, never fatal to verify
            failed += 1
    return sent, failed


PROVIDERS_LIMIT = (
    "a repository that has stopped providing this kind may still be named:"
    " confirm it at the revision you use"
)
STATUS_LIMIT = (
    "a status says what the packets state, not what the source holds now:"
    " confirm it at the revision you use"
)


def ask(kind: str, open_port: Callable[[], planner_ceg.CegPort] = session_port) -> dict[str, Any]:
    """The repositories CEG says provide ``kind``, in its own order, with what each rests on."""
    document: dict[str, Any] = {
        "schema": ASK_SCHEMA,
        "tenant": planner_ceg.TENANT,
        "capability_kind": kind,
        "providers": [],
        "authority_effect": "none",
    }
    try:
        answer = open_port().call(
            "match",
            {
                "query": {"capability_kind": kind},
                "match_direction": DIRECTION,
                "top_n": planner_ceg.MAX_NODES,
            },
        )
        answer = _checked(answer)
        gaps = _gaps(answer, planner_ceg.REPOSITORY_PREFIX)
        providers = [
            {
                "repository_id": name,
                "score": row.get("score"),
                "dimension_scores": _known_scores(row),
                "revision": row["candidate"].get("revision"),
                "observed_at": row["candidate"].get("observed_at"),
                **_fact_status(row),
                **_status_gap(row["candidate"]["repository_id"], gaps),
            }
            for name, row in _repositories(answer).items()
            if _status(row) != RETIRED
        ]
        retired, retired_cut_off = _retired(answer, "repository_id"), _retired_cut_off(answer)
    except planner_ceg.CegActionRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, detail = planner_ceg.classify(exc)
        return {**document, "status": outcome, "detail": detail}
    given = {row["fact_status"] for row in providers}
    unstated = NOT_KNOWN in given or (not given and retired is None)
    return {
        **document,
        "providers": providers,
        "retired": retired,
        "retired_possibly_cut_off": retired_cut_off,
        "fact_status_gaps": gaps,
        "status_means": _means([*providers, *(retired or ())]),
        "status": planner_ceg.OK,
        "limits": PROVIDERS_LIMIT if unstated else STATUS_LIMIT,
    }


def _malformed(what: object) -> planner_ceg.CegFailure:
    return planner_ceg.CegFailure("UNEXPECTED_ANSWER", f"malformed answer: {what}")


def _repositories(answer: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The rows CEG returned, by repository, in its order."""
    try:
        rows = answer["candidates"]
        returned = {str(row["candidate"]["repository_id"]): row for row in rows}
    except (KeyError, TypeError) as exc:
        raise _malformed(repr(exc)) from exc
    if len(returned) != len(rows):
        raise planner_ceg.CegFailure("UNEXPECTED_ANSWER", "one repository was returned twice")
    return returned


def _plain(kind: type) -> Callable[[Any], Any]:
    """A check for exactly this type. A nested value could carry anything through."""

    def check(value: Any) -> Any:
        if type(value) is not kind:
            raise TypeError("not a plain value")
        return value

    return check


def _word(value: Any) -> str:
    """An id, a code or a time: text without a space, so never a sentence."""
    text = str(_plain(str)(value))
    if text and not re.fullmatch(r"\S+", text):
        raise ValueError("not an id, a code or a time")
    return text


def _number(value: Any) -> Any:
    if value is not None and type(value) not in (int, float):
        raise TypeError("not a number")
    return value


#: Every field of a candidate that is read, with its check. No other field goes past `_checked`.
#: Only a path may hold a space.
_CANDIDATE: dict[str, Callable[[Any], Any]] = {
    "repository_id": _word,
    "reference_id": _word,
    "declaring_repository_id": _word,
    "reference_kind": _word,
    "source_path": _plain(str),
    "source_line": _plain(int),
    "revision": _word,
    "observed_at": _word,
}
_SCORES = {"dimension_scores": _number, "dimension_known": _plain(bool)}


def _checked_row(row: Mapping[str, Any]) -> dict[str, Any]:
    if row.get("eligible", True) is not True:
        raise ValueError("a row that CEG marks as not eligible")
    record = row["candidate"]
    named: dict[str, Any] = {"fact_status": row.get("fact_status")}  # `_fact_status` checks it
    named["candidate"] = {
        key: None if record[key] is None else check(record[key])
        for key, check in _CANDIDATE.items()
        if key in record
    }
    if "score" in row:
        named["score"] = _number(row["score"])
    for key, check in _SCORES.items():
        if row.get(key) is not None:
            named[key] = {_word(name): check(value) for name, value in row[key].items()}
    return named


def _checked(answer: Mapping[str, Any]) -> dict[str, Any]:
    """The answer rebuilt from named fields, each checked. Nothing else of it is kept (F-69-3)."""
    listed = answer.get("retired_candidates")
    try:
        named = {
            "candidates": [_checked_row(row) for row in answer["candidates"]],
            "fact_status_gaps": answer.get("fact_status_gaps"),  # `_gaps` checks it
        }
        if listed is not None:
            rows = [_checked_row(row) for row in listed["rows"]]
            named["retired_candidates"] = {"rows": rows, "truncated": listed.get("truncated")}
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise _malformed(repr(exc)) from exc
    return named


def _fact(fact: Mapping[str, Any]) -> dict[str, Any]:
    """One fact, from its named fields and plain values only."""
    named: dict[str, Any] = {key: _word(fact[key]) for key in ("type", "status", "evidence_ref")}
    named["object"] = {key: _word(fact["object"][key]) for key in ("label", "id")}
    if named["status"] == RETIRED:
        withdrawn = fact["withdrawn"]
        named["withdrawn"] = {
            "version": _plain(int)(withdrawn["version"]),
            "reason": _word(withdrawn["reason"]),
            "at": _word(withdrawn["at"]),
        }
    return named


def _fact_status(row: Mapping[str, Any]) -> dict[str, Any]:
    """A row's status, the facts it rests on and whether that list is cut, as CEG gave them."""
    given = row.get("fact_status")
    if given is None:
        return {"fact_status": NOT_KNOWN}
    try:
        status, cut = given["status"], given["truncated"]
        facts = [_fact(fact) for fact in given["facts"]]
        stated = {status, *(fact["status"] for fact in facts)}
        unnamed = [f for f in facts if f["status"] == RETIRED and not f["withdrawn"]["reason"]]
    except (KeyError, TypeError, ValueError) as exc:
        raise _malformed(repr(exc)) from exc
    if unnamed or (status == RETIRED and not facts):
        raise _malformed("a retirement that names no observation")
    if not cut and _contradicts(status, facts):
        raise _malformed("a status that its own facts contradict")
    if not stated <= {CONFIRMED, UNCONFIRMED, RETIRED} or not isinstance(cut, bool):
        raise _malformed("a fact_status that is not one of the contract's")
    return {"fact_status": status, "facts": facts, "facts_truncated": cut}


def _contradicts(status: str, facts: Sequence[Mapping[str, Any]]) -> bool:
    """Whether a whole list of facts gives another status. The best fact decides; for a reference
    its ``DECLARED_IN`` does, and a reference is retired as a whole or not at all."""
    declared = [fact for fact in facts if fact["type"] == DECLARED_IN]
    deciding = {fact["status"] for fact in declared or facts}
    best = next((one for one in (CONFIRMED, UNCONFIRMED, RETIRED) if one in deciding), None)
    split = bool(declared) and len({fact["status"] == RETIRED for fact in facts}) > 1
    return best != status or split


def _status(row: Mapping[str, Any]) -> str:
    return str(_fact_status(row)["fact_status"])


def _retired(answer: Mapping[str, Any], key: str) -> list[dict[str, Any]] | None:
    """What CEG lists as retired, with the evidence; None when it sent no such list."""
    listed = answer.get("retired_candidates")
    try:
        # A retired row among the candidates is moved here: it is never offered.
        moved = [row for row in answer["candidates"] if _status(row) == RETIRED]
        if listed is None and not moved:
            return None
        rows = [*(listed["rows"] if listed is not None else ()), *moved]
        found = [{key: str(row["candidate"][key]), **_fact_status(row)} for row in rows]
        names = [row[key] for row in found]
        offered = {
            str(row["candidate"][key]) for row in answer["candidates"] if _status(row) != RETIRED
        }
    except (KeyError, TypeError) as exc:
        raise _malformed(repr(exc)) from exc
    if any(row["fact_status"] != RETIRED for row in found):
        raise _malformed("a retired candidate whose status is not retired")
    if len(names) != len(set(names)) or offered & set(names):
        raise _malformed("one candidate is both offered and retired, or retired twice")
    return sorted(found, key=lambda row: row[key])


def _retired_cut_off(answer: Mapping[str, Any]) -> bool | None:
    listed = answer.get("retired_candidates")
    if listed is None:
        return None
    if not isinstance(listed, Mapping) or not isinstance(listed.get("truncated"), bool):
        raise _malformed("retired_candidates without truncated")
    return bool(listed["truncated"])


def _gaps(answer: Mapping[str, Any], prefix: str) -> list[str]:
    """What CEG says it could not read: the list of retired candidates, or a candidate's id."""
    gaps = answer.get("fact_status_gaps")
    if gaps is None:
        return []
    if not isinstance(gaps, list) or not all(
        isinstance(gap, str)
        and re.fullmatch(r"\S+", gap)
        and (gap == "retired_candidates" or gap.startswith(prefix))
        for gap in gaps
    ):
        raise _malformed("fact_status_gaps names something else")
    return gaps


def _status_gap(name: str | None, gaps: Sequence[str]) -> dict[str, str]:
    """What a row says of itself when CEG names it among what it could not read."""
    return {"status_gap": STATUS_GAP} if name in gaps else {}


def _means(rows: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """The meaning of every status that one of the rows or one of its facts shows."""
    shown = {row["fact_status"] for row in rows}
    shown |= {fact["status"] for row in rows for fact in row.get("facts", ())}
    return {status: text for status, text in STATUS_MEANS.items() if status in shown}


def _known_scores(row: Mapping[str, Any]) -> dict[str, Any] | None:
    """The dimension scores, null where CEG says that it does not know one and sends 0.0."""
    scores, known = row.get("dimension_scores"), row.get("dimension_known") or {}
    if scores is None:
        return None
    return {name: None if known.get(name) is False else score for name, score in scores.items()}


COVERS = (
    "the published repositories; a repository that is not in this list may refer to it too,"
    " and so may a shell command, a template or an organization ruleset: search for those"
)


def dependents(
    repository: str,
    open_port: Callable[[], planner_ceg.CegPort] = session_port,
    published: Callable[[], Mapping[str, Any]] = topology_query.resolve,
) -> dict[str, Any]:
    """What CEG holds as referring to ``repository`` (``OWNER/NAME``), by declaring repository."""
    document: dict[str, Any] = {
        "schema": DEPENDENTS_SCHEMA,
        "tenant": planner_ceg.TENANT,
        "repository": repository,
        "authority_effect": "none",
    }
    asked_for = dict(document)
    query = {
        "query": {"repository_id": planner_ceg.REPOSITORY_PREFIX + repository},
        "match_direction": DEPENDENTS_DIRECTION,
        "top_n": MAX_REFERENCES,
    }
    try:
        port = open_port()
        answer = _checked(port.call("match", query))
        asked = planner_ceg.REPOSITORY_PREFIX + repository
        groups = _references(answer, asked)
        retired = _retired_references(answer, asked)
        retired_cut_off, gaps = _retired_cut_off(answer), _gaps(answer, REFERENCE_PREFIX)
    except planner_ceg.CegActionRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, detail = planner_ceg.classify(exc)
        return {**document, "status": outcome, "detail": detail}
    rows = len(answer["candidates"])
    shown = [row for group in groups.values() for of in group.values() for row in of]
    document |= {
        **groups,
        "retired": retired,
        "retired_possibly_cut_off": retired_cut_off,
        "fact_status_gaps": gaps,
        "status_means": _means([*shown, *(retired or ())]),
        "possibly_cut_off": rows >= MAX_REFERENCES,
    }
    rows += len(retired or ())  # a retired reference was observed: the answer is not empty
    # A list of dependents reads as complete, so each answer names the repositories it covers.
    units, unread = None, ""
    try:
        units = _described(published())
        document["covers"] = {"repositories": sorted(units), "detail": COVERS}
    except topology_query.TopologyQueryError as exc:
        unread = f"which repositories are published is unknown: {exc}"
        document["covers"] = {"repositories": None, "detail": unread}
    if rows:
        return {**document, "status": planner_ceg.OK}
    if gaps:
        detail = (
            "nothing observed, but CEG could not read all it holds about this repository: ask again"
        )
        return {**document, "status": NOT_OBSERVED, "detail": detail}
    if units is None:
        return {**document, "status": NOT_OBSERVED, "detail": f"nothing observed; {unread}"}
    # CEG answers the same for a repository nothing depends on and one it does not hold.
    if repository in units:
        return {**document, "status": NOT_OBSERVED, "detail": "nothing observed; not proof of none"}
    try:
        named = _named_as_provider(port, repository)
    except planner_ceg.CegActionRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, why = planner_ceg.classify(exc)
        detail = (
            f"nothing refers to it, but whether CEG holds this repository was not answered: {why}"
        )
        return {**asked_for, "status": outcome, "detail": detail}
    if named is not False:
        holds = (
            "CEG names this repository as a provider" if named else "its list of providers is cut"
        )
        detail = (
            f"nothing observed; not proof of none: no published packet describes it, but {holds}"
        )
        return {**document, "status": NOT_OBSERVED, "detail": detail}
    near = sorted(unit for unit in units if unit.casefold() == repository.casefold())
    detail = (
        "no published packet is of this repository, and CEG does not name it: asked what refers to"
        f" it and who provides {', '.join(PROVIDER_KINDS)}"
    ) + (f"; try {near[0]}" if near else "")
    return {**document, "status": UNKNOWN_REPOSITORY, "detail": detail}


def _described(units: Mapping[str, Any]) -> set[str]:
    """Every repository the published packets describe. A packet is filed under one unit and may
    describe several repositories, so the unit names alone are not that list."""
    inputs = (name for one in units.values() for name in getattr(one, "sources", {}).values())
    return {str(unit) for unit in units} | {n for n in inputs if topology_query.UNIT.fullmatch(n)}


def _named_as_provider(port: planner_ceg.CegPort, repository: str) -> bool | None:
    """Whether CEG names the repository as a provider, now or retired; None when an answer is cut.
    CEG keeps what earlier publications stated, so it may hold one that no packet read describes."""
    asked, whole = planner_ceg.REPOSITORY_PREFIX + repository, True
    for kind in PROVIDER_KINDS:
        query = {"query": {"capability_kind": kind}, "match_direction": DIRECTION}
        answer = _checked(port.call("match", {**query, "top_n": planner_ceg.MAX_NODES}))
        gaps = _gaps(answer, planner_ceg.REPOSITORY_PREFIX)
        retired = {row["repository_id"] for row in _retired(answer, "repository_id") or ()}
        offered = _repositories(answer)
        if asked in retired | set(offered) | set(gaps):
            return True
        cut = len(offered) >= planner_ceg.MAX_NODES or _retired_cut_off(answer)
        whole = whole and not cut and "retired_candidates" not in gaps
    return False if whole else None


def _refers_to_asked(row: Mapping[str, Any], asked: str) -> dict[str, Any]:
    """A reference's status. Refused when its own field or its facts name another repository than
    the one asked, or another one as declaring it."""
    record, fact_status = row["candidate"], _fact_status(row)
    expected = {REFERS_TO: asked, DECLARED_IN: record.get("declaring_repository_id")}
    wrong = record.get("repository_id", asked) != asked
    for fact in fact_status.get("facts", ()):
        named = expected.get(fact["type"])
        wrong = wrong or (named is not None and fact["object"]["id"] != named)
    if wrong:
        raise _malformed("a reference to another repository")
    return fact_status


def _references(
    answer: Mapping[str, Any], asked: str
) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """References by what they show, then by declaring repository, in file and line order."""
    groups: dict[str, dict[str, list[dict[str, Any]]]] = {
        name: defaultdict(list) for name in ("dependents", "checked_out", UNCONFIRMED)
    }
    gaps = _gaps(answer, REFERENCE_PREFIX)
    try:
        for row in answer["candidates"]:
            record, fact = row["candidate"], _refers_to_asked(row, asked)
            kind, line = record["reference_kind"], record.get("source_line")
            current = (_known_scores(row) or {}).get("current_statement")
            if fact["fact_status"] == RETIRED:
                continue
            # A measured 0 is a statement by itself; one not known or not sent is null here.
            if current is not None and not current:
                fact["fact_status"] = UNCONFIRMED
            group = "checked_out" if kind == CHECKOUT_ONLY else "dependents"
            if fact["fact_status"] == UNCONFIRMED:
                group = UNCONFIRMED
            declaring = str(record["declaring_repository_id"])
            groups[group][declaring.removeprefix(planner_ceg.REPOSITORY_PREFIX)].append(
                {
                    **fact,
                    **_status_gap(record.get("reference_id"), gaps),
                    "kind": kind,
                    "at": record["source_path"] + ("" if line is None else f":{line}"),
                    "revision": record["revision"],
                    "observed_at": record["observed_at"],
                }
            )
    except (KeyError, TypeError) as exc:
        raise _malformed(repr(exc)) from exc
    return {name: _by_place(rows) for name, rows in groups.items()}


def _retired_references(answer: Mapping[str, Any], asked: str) -> list[dict[str, Any]] | None:
    """The retired references, each with the repository that declared it when a fact names it."""
    retired = _retired(answer, "reference_id")
    for row in (answer.get("retired_candidates") or {}).get("rows", ()):
        _refers_to_asked(row, asked)
    for row in retired or ():
        declared = [fact["object"]["id"] for fact in row["facts"] if fact["type"] == DECLARED_IN]
        row["declared_in"] = declared[0] if declared else None
    return retired


def _by_place(groups: Mapping[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
    return {
        name: sorted(rows, key=lambda row: (row["at"], row["kind"]))
        for name, rows in sorted(groups.items())
    }


def write_index(out: Path) -> dict[str, Any]:
    """Fetch the newest packet of every unit and write the lowering tool's index."""
    root = topology_query.cache_root() / "packets"
    rows = []
    for unit, published in sorted(topology_query.resolve().items()):
        bundle = topology_query.fetch(published)
        rows.append(
            {
                "bundle": bundle.relative_to(root).as_posix(),
                "manifest_digest": published.manifest_digest,
                "publication": {
                    "oci_ref": published.oci_ref,
                    "published_at": published.run_at,
                    "run_id": published.run_id,
                },
                "unit": unit,
            }
        )
    out.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), "utf-8")
    return {
        "status": planner_ceg.OK,
        "index": str(out),
        "bundle_root": str(root),
        "units": len(rows),
    }


def lower(ceg: Path, work: Path, bundle_root: str, options: Sequence[str] = ()) -> Path:
    """Run the owner's lowering tool from ``ceg`` over ``work``'s index; its output directory."""
    out = work / "run"
    command = [sys.executable, str(ceg / "tools" / "lower_topology_packets.py")]
    command += ["--root", str(work), "--index", str(work / "index.jsonl")]
    command += ["--bundle-root", bundle_root, "--out", str(out), "--evidence-tag", "feed"]
    command += options
    done = subprocess.run(command, cwd=ceg, capture_output=True, text=True, check=False)
    if done.returncode:
        raise RunRefused("the lowering refused the packets")
    return out


def _repositories_of(directory: Path) -> set[str]:
    """The repositories a run's packets describe, as its manifest lists them."""
    try:
        head = _lines(directory / "manifest.jsonl")[0]
        return {row["repository_id"] for unit in head["inputs"] for row in unit["repositories"]}
    except (IndexError, KeyError, TypeError) as exc:
        raise RunRefused("a manifest does not list its repositories") from exc


def _joined(runs: Sequence[Path], out: Path) -> None:
    """Every named run as one earlier run for the owner's ``--previous``: a union, no judgement.

    The tool takes one earlier run, and each of these left its relations in the graph. Evidence is
    kept once. Of a repository the newest row is kept, so no observation is taken for older than it
    was. The tool reads these rows as evidence of no known coverage: it ends what is stated again
    and never retires one of them for being absent.
    """
    repositories: dict[str, dict[str, Any]] = {}
    references: dict[str, dict[str, Any]] = {}
    relations: dict[str, dict[str, dict[str, Any]]] = {entity: {} for entity in RELATIONS}
    for run in runs:
        for payload in load_run(run, reconciled=_reconciled(run))[1]:
            entity = payload["entity_type"]
            for row in payload["batch"]:
                if entity == "repositories" and "observed_at" in row:
                    held = repositories.setdefault(row["repository_id"], row)
                    if _moment(row) > _moment(held):
                        repositories[row["repository_id"]] = row
                elif entity == "references":
                    references[row["reference_id"]] = row
                elif entity in RELATIONS:
                    same = relations[entity].setdefault(row["evidence_ref"], row)
                    if (same["from_id"], same["to_id"]) != (row["from_id"], row["to_id"]):
                        raise RunRefused("two runs name one evidence for different relations")
    payloads = [
        {"entity_type": entity, "batch": [rows[key] for key in sorted(rows)]}
        for entity, rows in (
            ("repositories", repositories),
            ("references", references),
            *relations.items(),
        )
        if rows
    ]
    # The tool skips the first line of every file it reads: that is where its own header stands.
    lines = [{"_l9_meta": {}}, *payloads]
    (out / "batches.jsonl").write_text("".join(json.dumps(row) + "\n" for row in lines), "utf-8")


def _moment(row: Mapping[str, Any]) -> datetime:
    return datetime.fromisoformat(row["observed_at"])


def _unpublished() -> list[int]:
    """Publishing runs that failed after they had stored a unit's packet or record, and whose unit
    no later successful run published.

    ``topology_query.resolve`` does not say so: such a unit answers with the failed run's packet
    when its record was stored, and with an older one when only the packet was.
    """
    runs = topology_query._publishing_runs()  # newest first
    with ThreadPoolExecutor(8) as pool:
        artifacts = list(pool.map(lambda run: topology_query._artifacts(int(run["id"])), runs))
    settled: set[str] = set()
    open_runs = []
    for run, stored in zip(runs, artifacts, strict=True):
        recorded = set(topology_query._newest(stored, topology_query.RECORD_ARTIFACT))
        if run.get("conclusion") == "success":
            settled |= recorded
            continue
        units = recorded | set(topology_query._newest(stored, topology_query.PACKET_ARTIFACT))
        if units - settled:
            open_runs.append(int(run["id"]))
    return open_runs


@dataclass(frozen=True)
class Reconcile:
    """The opt-in of ``feed``: which environment, and what its graph already holds."""

    environment: str
    previous: Path | None = None
    sent: tuple[Path, ...] = ()
    empty_graph: bool = False
    absent: tuple[str, ...] = ()

    def earlier_runs(self, out: Path) -> tuple[Path, ...]:
        """The earlier runs, each checked. Exactly one way to name them, and none is assumed."""
        if self.environment not in ENVIRONMENTS:
            raise EntryRefused(f"--reconcile takes one of {', '.join(ENVIRONMENTS)}")
        if sum((self.previous is not None, bool(self.sent), self.empty_graph)) != 1:
            raise EntryRefused(NAME_THE_EARLIER)
        runs = tuple(run.resolve() for run in (self.previous, *self.sent) if run is not None)
        if out.resolve() in runs:
            raise EntryRefused("an earlier run lies where this one is written: keep it elsewhere")
        if _reconciled(out) and _state_word(out) == SENDING:
            raise EntryRefused(f"the work directory holds a run that was interrupted; {SEND_AGAIN}")
        if self.previous is not None and _kept(runs[0], self.environment)["state"] != COMPLETE:
            raise EntryRefused(f"the earlier run was not sent to its end; {SEND_AGAIN}")
        if self.sent and not all((run / "batches.jsonl").is_file() for run in runs):
            raise EntryRefused(f"a run named with --sent is missing; {NAME_THE_EARLIER}")
        for run in self.sent:
            if _reconciled(run):
                _kept(run, self.environment)
        return runs

    def missing(self, earlier: Sequence[Path], run: Path) -> list[str]:
        """Repositories an earlier run described and this one does not, unless named as gone."""
        known = {planner_ceg.REPOSITORY_PREFIX + name for name in self.absent}
        before = {name for directory in earlier for name in _repositories_of(directory)}
        return sorted(before - _repositories_of(run) - known)


def _state_word(directory: Path) -> Any:
    try:
        return json.loads((directory / STATE_FILE).read_text("utf-8"))["state"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _lower_reconciled(
    ceg: Path, work: Path, bundle_root: str, how: Reconcile, earlier: Sequence[Path]
) -> Path:
    """Lower against the earlier runs and refuse a run from which a repository is missing."""
    out = work / "run"
    (out / STATE_FILE).unlink(missing_ok=True)  # no old state may stand beside new rows
    options = ["--reconcile"]
    if earlier:
        joined = work / "earlier"
        joined.mkdir(exist_ok=True)
        for name in ("accepted", "batches"):
            (joined / f"{name}.jsonl").unlink(missing_ok=True)
        options += ["--previous", str(joined)]
        if how.previous is not None:
            shutil.copyfile(earlier[0] / "accepted.jsonl", joined / "accepted.jsonl")
            options.append("--previous-complete")
        else:
            try:
                _joined(earlier, joined)
            except (KeyError, TypeError) as exc:  # no traceback: it would name what it read
                raise RunRefused("a run named with --sent is malformed") from exc
    lower(ceg, work, bundle_root, options)
    missing = how.missing(earlier, out)
    names = work / "absent.json"
    names.unlink(missing_ok=True)
    if missing:
        names.write_text(json.dumps(missing, indent=2) + "\n", "utf-8")
        raise EntryRefused(
            f"{len(missing)} repositories of the earlier run are missing from this one; absent.json"
            " in the work directory names them: publish them again, or say with --absent OWNER/NAME"
            " that one is gone"
        )
    _begin(out, how.environment)
    return out


def feed(
    ceg: Path,
    work: Path,
    *,
    live: bool = False,
    now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
    reconcile: Reconcile | None = None,
) -> dict[str, Any]:
    """One refresh. The document names no repository, file or error text: a job log may be read
    by more people than the packets are."""
    document: dict[str, Any] = {
        "schema": FEED_SCHEMA,
        "tenant": planner_ceg.TENANT,
        "authority_effect": "none",
    }
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    step = "index"
    try:
        if reconcile is not None:
            step = "earlier run"
            document["environment"] = reconcile.environment
            earlier = reconcile.earlier_runs(work / "run")
            step = "index"
        index = write_index(work / "index.jsonl")
        if reconcile is None:
            step = "lower"
            run = lower(ceg.resolve(), work, index["bundle_root"])
            identity, _ = load_run(run)
        else:
            step = "publications"
            if failed := _unpublished():
                document["failed_publishing_runs"] = failed
                raise EntryRefused(
                    "a publishing run failed after it had stored packets, and no later run"
                    " published those units: publish them again first"
                )
            step = "lower"
            run = _lower_reconciled(ceg.resolve(), work, index["bundle_root"], reconcile, earlier)
            identity, _ = load_run(run, reconciled=True)
            outcomes = [row["outcome"] for row in _lines(run / "reconciliation.jsonl")]
            document["facts"] = {
                name: outcomes.count(name) for name in ("superseded", "retired", "unconfirmed")
            }
        times = [entry.split(" ", 1)[1] for entry in identity["publications"]]
        moments = sorted(datetime.fromisoformat(value) for value in times)
        oldest, newest = moments[0], moments[-1]
        age = round((now() - newest).total_seconds() / 3600, 1)
        document |= {
            "units": index["units"],
            "content_sha256": identity["content_sha256"],
            "newest_publication": newest.isoformat(),
            "oldest_publication": oldest.isoformat(),
            "age_hours": age,
        }
        step = "send"
        if reconcile is None:
            sent = send(run, live=live)
        else:
            sent = send_reconciled(run, reconcile.environment, live=live)
            kept = ("withdrawals", "withdrawn", "state")
            document |= {name: sent[name] for name in kept}
            if "next" in sent:
                document["next"] = sent["next"]
        document["rows"] = sent["rows"]
        document["not_applied"] = sent["not_applied"]
        if "not_stored" in sent:
            document["not_stored"] = sent["not_stored"]
        document["created"] = sum(part.get("created_count", 0) for part in sent["accepted"])
        document["accepted_rows"] = sum(part["rows"] for part in sent["accepted"])
        status = sent["status"]
        if live and status == planner_ceg.OK:
            step = "verify"
            checked = verify(run, feed_port, emit_outcomes=True)
            kinds = checked["kinds"].values()
            document["verified"] = sum(kind["present"] for kind in kinds)
            document["missing"] = sum(len(kind["missing"]) for kind in kinds)
            document["not_confirmed"] = sum(
                len(kind["unconfirmed"]) + len(kind["retired"]) for kind in kinds
            )
            document["status_not_known"] = sum(kind["status_not_known"] for kind in kinds)
            if "outcomes" in checked:
                document["outcomes_emitted"] = checked["outcomes"]["emitted"]
                document["outcomes_failed"] = checked["outcomes"]["failed"]
            status = checked["status"]
    except EntryRefused as exc:  # its text is fixed and names nothing private
        refused = {"status": planner_ceg.REFUSED, "stopped_at": step, "detail": str(exc)}
        return {**document, **refused}
    except (RunRefused, planner_ceg.CegActionRefused, planner_ceg.backend.StateUnavailable):
        return {**document, "status": planner_ceg.REFUSED, "stopped_at": step}
    except (topology_query.TopologyQueryError, OSError):
        return {**document, "status": planner_ceg.CEG_UNAVAILABLE, "stopped_at": step}
    if status not in (planner_ceg.OK, planner_ceg.DRY_RUN):
        return {**document, "status": status, "stopped_at": step}
    return {**document, "status": STALE if age > MAX_AGE_HOURS else status}


_EXIT = {
    STALE: 3,
    planner_ceg.OK: 0,
    NOT_OBSERVED: 0,
    UNKNOWN_REPOSITORY: 3,
    planner_ceg.DRY_RUN: 0,
    planner_ceg.REFUSED: 1,
    planner_ceg.FORBIDDEN: 1,
    planner_ceg.CEG_UNAVAILABLE: 2,
    planner_ceg.INCOMPLETE: 3,
}


def _reconcile_option(args: argparse.Namespace) -> Reconcile | None:
    earlier = (args.previous, args.sent, args.empty_graph, args.absent)
    if args.reconcile is None:
        if any(earlier):
            raise RunRefused("--previous, --sent, --empty-graph and --absent need --reconcile ENV")
        return None
    return Reconcile(
        args.reconcile, args.previous, tuple(args.sent), args.empty_graph, tuple(args.absent)
    )


def _same_gate(environment: str, gate: str) -> None:
    """The run's environment must be the Gate's. A process with its own ``GATE_URL`` says so."""
    if gate != "GATE_URL" and gate != environment:
        raise RunRefused(
            f"--reconcile {environment}, but this process speaks to {gate}:"
            f" set {planner_ceg.backend.GATE_ENVIRONMENT_ENV}={environment}"
        )


def _record_read(action: str, subject: str, result: Mapping[str, Any]) -> None:
    """Leave the read in the session's usage log. Counting must never fail a read."""
    # nosemgrep: l9.baseline.python.broad-except
    try:
        import capability_evidence  # noqa: PLC0415

        capability_evidence.record_read("graph", action, subject, str(result.get("status")))
    except Exception:  # noqa: BLE001
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="topology_ceg.py", allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)
    index = sub.add_parser("index", help="write the lowering tool's index of the newest packets")
    index.add_argument("--out", type=Path, required=True)
    for name, text in (
        ("send", "send one lowered run to CEG"),
        ("verify", "check CEG against one lowered run"),
    ):
        command = sub.add_parser(name, help=text, allow_abbrev=False)
        command.add_argument("--run", type=Path, required=True, help="the lowering's --out")
        if name == "verify":
            command.add_argument(
                "--emit-outcomes",
                action="store_true",
                help="record the verdicts in CEG as outcomes (feed key; learning, not correctness)",
            )
        if name == "send":
            command.add_argument("--live", action="store_true", help="send; default: dry run")
            command.add_argument(
                "--reconcile", metavar="ENV", help="a run lowered with --reconcile for ENV"
            )
    question = sub.add_parser("ask", help="ask CEG which repositories provide a capability kind")
    question.add_argument("kind")
    asked = sub.add_parser("dependents", help="what refers to a repository, as CEG holds it")
    asked.add_argument("repository", metavar="OWNER/NAME")
    refresh = sub.add_parser("feed", help="one whole refresh for a scheduled job")
    refresh.add_argument("--ceg", type=Path, required=True, help="a CEG checkout")
    refresh.add_argument("--work", type=Path, required=True, help="a private working directory")
    refresh.add_argument("--live", action="store_true", help="send; default: dry run")
    refresh.add_argument(
        "--reconcile", metavar="ENV", help="also end what earlier runs left in ENV: staging or prod"
    )
    refresh.add_argument("--previous", type=Path, help="the newest kept run of ENV, complete")
    refresh.add_argument(
        "--sent", type=Path, action="append", default=[], help="a run ENV received; repeat for each"
    )
    refresh.add_argument("--empty-graph", action="store_true", help="ENV received no run yet")
    refresh.add_argument(
        "--absent", action="append", default=[], metavar="OWNER/NAME", help="known to be gone"
    )
    args = parser.parse_args(argv)
    try:
        # Read first: a word that names no Gate stops before anything is sent.
        gate = "GATE_URL" if os.environ.get("GATE_URL") else planner_ceg.backend.gate_environment()
        if args.command == "index":
            result = write_index(args.out)
        elif args.command == "send":
            if args.reconcile is None:
                result = send(args.run, live=args.live)
            else:
                _same_gate(args.reconcile, gate)
                result = send_reconciled(args.run, args.reconcile, live=args.live)
        elif args.command == "feed":
            how = _reconcile_option(args)
            if how is not None:
                _same_gate(how.environment, gate)
            result = feed(args.ceg, args.work, live=args.live, reconcile=how)
        elif args.command == "ask":
            result = ask(args.kind)
            _record_read("ask", args.kind, result)
        elif args.command == "dependents":
            result = dependents(args.repository)
            _record_read("dependents", args.repository, result)
        elif args.emit_outcomes:
            result = verify(args.run, feed_port, emit_outcomes=True)
        else:
            result = verify(args.run)
        if args.command != "index":
            result["gate"] = gate
    except (RunRefused, planner_ceg.backend.StateUnavailable) as exc:
        result = {"status": planner_ceg.REFUSED, "detail": str(exc)}
    except topology_query.TopologyQueryError as exc:
        result = {"status": planner_ceg.CEG_UNAVAILABLE, "detail": f"packets: {exc}"}
    print(json.dumps(result, indent=2, sort_keys=True))
    return _EXIT[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
