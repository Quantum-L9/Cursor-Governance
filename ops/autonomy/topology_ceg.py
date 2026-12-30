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
        best first. An empty answer means the graph holds none, not that none exists.
    topology_ceg.py dependents OWNER/NAME
        Ask CEG what refers to that repository, with the kind, the file and line, the revision and
        the time. ``dependents``: a package it takes, a workflow or action it runs, a checkout whose
        code it runs. ``checked_out``: a checkout whose use Topology does not state; read the line.

    topology_ceg.py feed --ceg CHECKOUT --work DIR [--live]
        One whole refresh for a scheduled job: index, lower with that checkout of
        Cognitive.Engine.Graphs, send, verify. It prints counts, digests, times and a status, and
        no repository, file or message. ``STALE`` means that the newest publication is older than
        ``MAX_AGE_HOURS``; the rows are sent all the same.

**What ``dependents`` claims.** What Topology observed, never that a list is complete. An empty
answer is ``NOT_OBSERVED``, or ``UNKNOWN_REPOSITORY`` when no published packet is of that
repository. A reference the newest packet no longer states is listed apart.
``possibly_cut_off`` is true when CEG returned as many rows as were asked for. Until CEG serves the
domain the answer is an error, and ``topology_query.py find`` is the way.

**Only what the lowering recorded.** Every batch must match its digest in the manifest, and the
manifest must name this tenant. A mismatch is refused before a client exists.

**Order and failure.** Batches go in the manifest's order, nodes before edges. The first batch
that fails stops the run, because later rows name nodes that may be missing. CEG refuses to write
one ``evidence_ref`` twice, so sending the same run again creates nothing. That is why a
stopped run is simply sent again.

**What ``verify`` proves.** Presence of this run's providers, by name. A repository CEG returns
that this run does not name is listed, not failed: a packet states no retirement, so an earlier
run's fact may still be stored. It does not read back properties or dependency edges.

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
import subprocess
import sys
from collections import defaultdict
from collections.abc import Callable, Mapping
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
#: Asked for by name: CEG's default is 10, and an answer cut there looks complete.
MAX_REFERENCES = 200
NOT_OBSERVED = "NOT_OBSERVED"
UNKNOWN_REPOSITORY = "UNKNOWN_REPOSITORY"
STALE = "STALE"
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
            found = _repositories(answer)
            document["kinds"][kind] = {
                "present": len(expected & found),
                "missing": sorted(expected - found),
                "not_in_this_run": sorted(found - expected),
            }
            complete = complete and expected <= found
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
        _repositories(answer)
    except planner_ceg.CegActionRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, detail = planner_ceg.classify(exc)
        return {**document, "status": outcome, "detail": detail}
    document["providers"] = [
        {
            "repository_id": row["candidate"]["repository_id"],
            "score": row.get("score"),
            "dimension_scores": row.get("dimension_scores"),
            "revision": row["candidate"].get("revision"),
            "observed_at": row["candidate"].get("observed_at"),
        }
        for row in answer["candidates"]
    ]
    return {**document, "status": planner_ceg.OK, "limits": PROVIDERS_LIMIT}


def _repositories(answer: Mapping[str, Any]) -> set[str]:
    try:
        returned = [str(row["candidate"]["repository_id"]) for row in answer["candidates"]]
    except (KeyError, TypeError) as exc:
        raise planner_ceg.CegFailure("UNEXPECTED_ANSWER", f"malformed answer: {exc!r}") from exc
    if len(returned) != len(set(returned)):
        raise planner_ceg.CegFailure("UNEXPECTED_ANSWER", "one repository was returned twice")
    return set(returned)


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
    query = {
        "query": {"repository_id": planner_ceg.REPOSITORY_PREFIX + repository},
        "match_direction": DEPENDENTS_DIRECTION,
        "top_n": MAX_REFERENCES,
    }
    try:
        answer = open_port().call("match", query)
        groups = _references(answer)
    except planner_ceg.CegActionRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, detail = planner_ceg.classify(exc)
        return {**document, "status": outcome, "detail": detail}
    rows = len(answer["candidates"])
    document |= {
        **groups,
        "possibly_cut_off": rows >= MAX_REFERENCES,
    }
    # A list of dependents reads as complete, so each answer names the repositories it covers.
    try:
        units = {str(unit) for unit in published()}
    except topology_query.TopologyQueryError as exc:
        unread = f"which repositories are published is unknown: {exc}"
        document["covers"] = {"repositories": None, "detail": unread}
        if rows:
            return {**document, "status": planner_ceg.OK}
        detail = f"nothing observed; {unread}"
        return {**document, "status": NOT_OBSERVED, "detail": detail}
    document["covers"] = {"repositories": sorted(units), "detail": COVERS}
    if rows:
        return {**document, "status": planner_ceg.OK}
    # CEG answers the same for a repository nothing depends on and one it does not hold.
    if repository in units:
        return {**document, "status": NOT_OBSERVED, "detail": "nothing observed; not proof of none"}
    near = sorted(unit for unit in units if unit.casefold() == repository.casefold())
    detail = "no published packet is of this repository" + (f"; try {near[0]}" if near else "")
    return {**document, "status": UNKNOWN_REPOSITORY, "detail": detail}


def _references(answer: Mapping[str, Any]) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """References by what they show, then by declaring repository, in file and line order."""
    groups: dict[str, dict[str, list[dict[str, Any]]]] = {
        name: defaultdict(list) for name in ("dependents", "checked_out", "no_longer_stated")
    }
    try:
        for row in answer["candidates"]:
            record = row["candidate"]
            kind, line = record["reference_kind"], record.get("source_line")
            group = "checked_out" if kind == CHECKOUT_ONLY else "dependents"
            if not row["dimension_scores"]["current_statement"]:
                group = "no_longer_stated"
            declaring = str(record["declaring_repository_id"])
            groups[group][declaring.removeprefix(planner_ceg.REPOSITORY_PREFIX)].append(
                {
                    "kind": kind,
                    "at": record["source_path"] + ("" if line is None else f":{line}"),
                    "revision": record["revision"],
                    "observed_at": record["observed_at"],
                }
            )
    except (KeyError, TypeError) as exc:
        raise planner_ceg.CegFailure("UNEXPECTED_ANSWER", f"malformed answer: {exc!r}") from exc
    return {name: _by_place(rows) for name, rows in groups.items()}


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
