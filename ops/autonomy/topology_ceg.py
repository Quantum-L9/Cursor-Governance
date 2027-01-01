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

**Order and failure.** Batches go in the manifest's order, nodes before edges. The first batch
that fails stops the run, because later rows name nodes that may be missing. CEG refuses to write
one ``evidence_ref`` twice, so sending the same run again creates nothing. That is why a
stopped run is simply sent again.

**What ``verify`` proves.** Presence of this run's providers, by name. One that comes back
unconfirmed or retired is a defect like a missing one: this run states it. One without a status is
counted, not failed. A repository CEG returns that this run does not name is listed, not failed: an
earlier run's fact may still be stored. It does not read back properties or dependency edges.

**Who signs.** ``send`` signs as the feed, whose key only the sending workflow holds. ``verify``,
``ask`` and ``dependents`` only read, and sign as ``l9-ops-session``, which Gate allows ``match``
and nothing else.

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
import subprocess
import sys
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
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


def feed_port() -> planner_ceg.CegPort:
    """The same bounded client, as the feed. Its key is held only by the workflow that sends,
    which brings its own Gate settings; anywhere else this stops for want of an identity."""
    return planner_ceg.GateCegPort("l9-ops-topology")


def session_port() -> planner_ceg.CegPort:
    """The same bounded client for a session that asks. Gate lets this key ``match`` only."""
    return planner_ceg.GateCegPort("l9-ops-session")


class RunRefused(ValueError):
    """The lowered run is not what its manifest describes. Nothing was sent."""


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


def load_run(directory: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """``(identity, payloads)`` of one lowered run, each batch checked against the manifest."""
    manifest, payloads = _lines(directory / "manifest.jsonl"), _lines(directory / "batches.jsonl")
    head, tail = (manifest[0], manifest[-1]) if manifest else ({}, {})
    if head.get("schema") != RUN_SCHEMA or head.get("tenant") != planner_ceg.TENANT:
        raise RunRefused(f"the manifest is not a {RUN_SCHEMA} for {planner_ceg.TENANT}")
    recorded = [(row.get("entity_type"), row.get("sha256")) for row in manifest if "batch" in row]
    found = [(p.get("entity_type"), _digest(p)) for p in payloads]
    if not payloads or recorded != found:
        raise RunRefused("the batches are not the ones the manifest records")
    if [entity for entity, _ in found] != sorted(
        (entity for entity, _ in found), key=lambda e: ENTITIES.index(e) if e in ENTITIES else -1
    ) or any(entity not in ENTITIES for entity, _ in found):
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
        "authority_effect": "none",
    }
    if not live:
        return {**receipt, "status": planner_ceg.DRY_RUN}
    entity = "client"
    try:
        port = open_port()
        for payload in payloads:
            entity, batch = payload["entity_type"], payload["batch"]
            for at in range(0, len(batch), planner_ceg.MAX_BATCH):
                part = batch[at : at + planner_ceg.MAX_BATCH]
                answer = port.call("sync", {"entity_type": entity, "batch": part})
                if answer.get("status") != "success":
                    raise planner_ceg.CegFailure("UNEXPECTED_ANSWER", str(answer.get("status")))
                counts = {k: answer[k] for k in ("created_count", "replayed_count") if k in answer}
                receipt["accepted"].append({"entity_type": entity, "rows": len(part), **counts})
    except planner_ceg.CegActionRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, detail = planner_ceg.classify(exc)
        return {**receipt, "status": outcome, "detail": f"{entity}: {detail}"}
    return {**receipt, "status": planner_ceg.OK}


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
    directory: Path, open_port: Callable[[], planner_ceg.CegPort] = session_port
) -> dict[str, Any]:
    """Compare CEG's answer per capability kind with the providers this run names."""
    identity, payloads = load_run(directory)
    document: dict[str, Any] = {
        "schema": VERIFY_SCHEMA,
        "tenant": planner_ceg.TENANT,
        "source": identity,
        "kinds": {},
        "authority_effect": "none",
    }
    complete = True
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
    except planner_ceg.CegActionRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, detail = planner_ceg.classify(exc)
        return {**document, "status": outcome, "detail": detail}
    return {**document, "status": planner_ceg.OK if complete else planner_ceg.INCOMPLETE}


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


def lower(ceg: Path, work: Path, bundle_root: str) -> Path:
    """Run the owner's lowering tool from ``ceg`` over ``work``'s index; its output directory."""
    out = work / "run"
    command = [sys.executable, str(ceg / "tools" / "lower_topology_packets.py")]
    command += ["--root", str(work), "--index", str(work / "index.jsonl")]
    command += ["--bundle-root", bundle_root, "--out", str(out), "--evidence-tag", "feed"]
    done = subprocess.run(command, cwd=ceg, capture_output=True, text=True, check=False)
    if done.returncode:
        raise RunRefused("the lowering refused the packets")
    return out


def feed(
    ceg: Path,
    work: Path,
    *,
    live: bool = False,
    now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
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
        index = write_index(work / "index.jsonl")
        step = "lower"
        run = lower(ceg.resolve(), work, index["bundle_root"])
        identity, _ = load_run(run)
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
        sent = send(run, live=live)
        document["rows"] = sent["rows"]
        document["created"] = sum(part.get("created_count", 0) for part in sent["accepted"])
        document["accepted_rows"] = sum(part["rows"] for part in sent["accepted"])
        status = sent["status"]
        if live and status == planner_ceg.OK:
            step = "verify"
            checked = verify(run)
            kinds = checked["kinds"].values()
            document["verified"] = sum(kind["present"] for kind in kinds)
            document["missing"] = sum(len(kind["missing"]) for kind in kinds)
            document["not_confirmed"] = sum(
                len(kind["unconfirmed"]) + len(kind["retired"]) for kind in kinds
            )
            document["status_not_known"] = sum(kind["status_not_known"] for kind in kinds)
            status = checked["status"]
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
        if name == "send":
            command.add_argument("--live", action="store_true", help="send; default: dry run")
    question = sub.add_parser("ask", help="ask CEG which repositories provide a capability kind")
    question.add_argument("kind")
    asked = sub.add_parser("dependents", help="what refers to a repository, as CEG holds it")
    asked.add_argument("repository", metavar="OWNER/NAME")
    refresh = sub.add_parser("feed", help="one whole refresh for a scheduled job")
    refresh.add_argument("--ceg", type=Path, required=True, help="a CEG checkout")
    refresh.add_argument("--work", type=Path, required=True, help="a private working directory")
    refresh.add_argument("--live", action="store_true", help="send; default: dry run")
    args = parser.parse_args(argv)
    try:
        # Read first: a word that names no Gate stops before anything is sent.
        gate = "GATE_URL" if os.environ.get("GATE_URL") else planner_ceg.backend.gate_environment()
        if args.command == "index":
            result = write_index(args.out)
        elif args.command == "send":
            result = send(args.run, live=args.live)
        elif args.command == "feed":
            result = feed(args.ceg, args.work, live=args.live)
        elif args.command == "ask":
            result = ask(args.kind)
        elif args.command == "dependents":
            result = dependents(args.repository)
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
