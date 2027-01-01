#!/usr/bin/env python3
"""Ask the organization's published Topology Packets, from any session, on demand.

The packets already exist: ``l9-meta-injector`` observes the listed repositories,
``l9-constellation-topology`` compiles one Topology Packet per unit, and each
publication leaves a record that names the packet and the exact commits it was
compiled from. This module adds no store, registry or query language of its own.
It finds the newest publication record of each unit, fetches that packet once, checks
it against the record, and asks Topology's own released code (``l9-topology``).

    topology_query.py status [--unit OWNER/NAME]
        Every unit with a published packet, the commit it describes, how far that
        commit is behind the repository's default branch now, and STALE when the
        unit's newest packet is older than the newest publication of any unit.
    topology_query.py find TEXT [--kind KIND] [--repo OWNER/NAME] [--limit N]
        Where TEXT is declared or used in any covered repository, with its file and
        line. Ask it before building something that may already exist elsewhere.
        Every answer names the units searched, each STALE one, and every unit it
        could not read, also when nothing matches.
    topology_query.py bundle OWNER/NAME
        The local path of a unit's packet, for the next command.
    topology_query.py cli ARGS...
        ``l9-topology ARGS...``: impact, change-impact, query-claims, render-report.

An answer describes the named commit, not the default branch now. Nothing found
means nothing found in the units listed, never that it does not exist. Read-only:
it writes only under its cache directory.

Transport: GitHub Actions artifacts over ``gh api``. A session's credential cannot
pull from GHCR, and the same bytes are kept there for the publishing run. The
packet is used only when its manifest digest is the one its publication recorded.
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
import tempfile
import zipfile
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PUBLISHER = "Quantum-L9/l9-meta-injector"
PUBLISHING_WORKFLOW = "release.yml"
#: Runs that publish: a release, and a finished observation (Meta ADR-123, ADR-127).
PUBLISHING_EVENTS = frozenset({"push", "workflow_run"})
TOPOLOGY = "Quantum-L9/l9-constellation-topology"
RECORD_SCHEMA = "l9.topology-publication-record/v1"
RUNS_READ = 30

UNIT = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")
RECORD_ARTIFACT = re.compile(r"^topology-publication-(\d+)-(\d+)-(.+)$")
PACKET_ARTIFACT = re.compile(r"^accepted-topology-packet-(\d+)-(\d+)-[a-z-]+-(.+)$")
SHA256 = re.compile(r"^sha256:[0-9a-f]{64}$")

#: What each ``find --kind`` reads, as predicate prefixes of Topology's own registry.
KINDS: dict[str, tuple[str, ...]] = {
    "symbol": ("source.symbol",),
    "import": ("source.import",),
    "document": ("document",),
    "workflow": ("workflow",),
    "package": ("package",),
    "all": (),
}


class TopologyQueryError(RuntimeError):
    """The question cannot be answered from a verified, published packet."""


@dataclass(frozen=True)
class Published:
    """One unit's newest published packet, as its publication record names it."""

    unit: str
    revision: str
    packet_id: str
    manifest_digest: str
    oci_ref: str
    run_id: int
    run_at: str
    packet_artifact: int | None
    #: ``source_revision`` -> repository, for each input of a packet that spans several.
    sources: dict[str, str] = field(default_factory=dict)


def cache_root() -> Path:
    configured = os.environ.get("L9_TOPOLOGY_CACHE")
    return Path(configured) if configured else Path.home() / ".l9" / "topology"


def _gh(path: str) -> bytes:
    run = subprocess.run(["gh", "api", "--method", "GET", path], capture_output=True, check=False)
    if run.returncode != 0:
        detail = run.stderr.decode("utf-8", "replace").strip().splitlines()
        repository = "/".join(path.split("/")[1:3])
        if repository in (PUBLISHER, TOPOLOGY) and "not enabled for this session" in "".join(
            detail
        ):
            raise TopologyQueryError(
                f"this session cannot read {repository}. Attach both {PUBLISHER} (it publishes the "
                f"packets) and {TOPOLOGY} (its release reads them) with the add_repo tool (access "
                "read), then run this command again. Attaching the repository you search for does "
                "not help."
            )
        raise TopologyQueryError(f"GitHub did not answer {path}: {detail[-1] if detail else ''}")
    return run.stdout


def _gh_json(path: str) -> Any:
    return json.loads(_gh(path))


def _artifacts(run_id: int) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    page = 1
    while True:
        batch = _gh_json(
            f"repos/{PUBLISHER}/actions/runs/{run_id}/artifacts?per_page=100&page={page}"
        )["artifacts"]
        found.extend(batch)
        if len(batch) < 100:
            return found
        page += 1


def _extract(archive: bytes, target: Path) -> None:
    """Unpack an artifact; a member that would leave ``target`` is refused."""
    with tempfile.NamedTemporaryFile(suffix=".zip") as handle:
        handle.write(archive)
        handle.flush()
        with zipfile.ZipFile(handle.name) as bundle:
            for name in bundle.namelist():
                if name.startswith("/") or ".." in Path(name).parts:
                    raise TopologyQueryError(f"artifact member leaves its directory: {name}")
            bundle.extractall(target)


def _read_record(artifact_id: int) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as scratch:
        _extract(_gh(f"repos/{PUBLISHER}/actions/artifacts/{artifact_id}/zip"), Path(scratch))
        record = json.loads((Path(scratch) / "topology-publication.json").read_text("utf-8"))
    if not isinstance(record, dict) or record.get("schema") != RECORD_SCHEMA:
        raise TopologyQueryError(f"artifact {artifact_id} is not a {RECORD_SCHEMA}")
    return record


def _published(record: dict[str, Any], run: dict[str, Any], packet: int | None) -> Published:
    unit = str(record.get("unit", ""))
    topology = record.get("topology_packet") or {}
    revisions = {row.get("subject"): row.get("source_revision") for row in record.get("inputs", [])}
    digest = str(topology.get("bundle_manifest_digest", ""))
    if not UNIT.fullmatch(unit) or unit not in revisions or not SHA256.fullmatch(digest):
        raise TopologyQueryError(f"the publication record of run {run['id']} is incomplete")
    return Published(
        unit=unit,
        revision=str(revisions[unit]).removeprefix("git:"),
        packet_id=str(topology.get("packet_id", "")),
        manifest_digest=digest,
        oci_ref=str(topology.get("oci_ref", "")),
        run_id=int(run["id"]),
        run_at=str(run.get("created_at", "")),
        packet_artifact=packet,
        sources={str(commit): str(subject) for subject, commit in revisions.items()},
    )


def _publishing_runs() -> list[dict[str, Any]]:
    """The publisher's own runs on its default branch, newest first."""
    listing = _gh_json(
        f"repos/{PUBLISHER}/actions/workflows/{PUBLISHING_WORKFLOW}/runs"
        f"?branch=main&status=completed&per_page={RUNS_READ}"
    )
    runs = [
        run
        for run in listing["workflow_runs"]
        if run.get("event") in PUBLISHING_EVENTS
        and run.get("conclusion") != "skipped"
        and (run.get("head_repository") or {}).get("full_name") == PUBLISHER
    ]
    return sorted(runs, key=lambda run: int(run["id"]), reverse=True)


def _newest(artifacts: Iterable[dict[str, Any]], name: re.Pattern[str]) -> dict[str, int]:
    """Each unit slug's newest live artifact id, by run attempt."""
    newest: dict[str, tuple[int, int]] = {}
    for artifact in artifacts:
        matched = name.fullmatch(str(artifact.get("name", "")))
        if matched is None or artifact.get("expired"):
            continue
        candidate = (int(matched[2]), int(artifact["id"]))
        newest[matched[3]] = max(newest.get(matched[3], candidate), candidate)
    return {slug: artifact_id for slug, (_, artifact_id) in newest.items()}


def resolve() -> dict[str, Published]:
    """The newest published packet of every unit.

    Every run in the window is read: the artifact listings in parallel, then only the
    newest record of each unit. A unit is settled by the newest run that names it, so
    an older publication never replaces a newer one, and a unit that the newest runs
    did not publish keeps its last packet instead of disappearing. ``stale`` says which
    of them are older than the newest publication.
    """
    runs = _publishing_runs()
    with ThreadPoolExecutor(8) as pool:
        listings = list(pool.map(lambda run: _artifacts(int(run["id"])), runs))
    newest: dict[str, tuple[dict[str, Any], int, int | None]] = {}
    for run, artifacts in zip(runs, listings, strict=True):
        packets = _newest(artifacts, PACKET_ARTIFACT)
        for slug, artifact_id in _newest(artifacts, RECORD_ARTIFACT).items():
            newest.setdefault(slug, (run, artifact_id, packets.get(slug)))
    wanted = sorted(newest)
    with ThreadPoolExecutor(8) as pool:
        records = list(pool.map(_read_record, [newest[slug][1] for slug in wanted]))
    found: dict[str, Published] = {}
    for slug, record in zip(wanted, records, strict=True):
        run, _, packet = newest[slug]
        published = _published(record, run, packet)
        found.setdefault(published.unit, published)
    if not found:
        raise TopologyQueryError(
            f"no live publication record in the last {RUNS_READ} runs of "
            f"{PUBLISHER} {PUBLISHING_WORKFLOW}"
        )
    return found


def stale(units: dict[str, Published]) -> list[str]:
    """Units whose newest packet is older than the newest publication of any unit."""
    newest = max(item.run_id for item in units.values())
    return sorted(name for name, item in units.items() if item.run_id < newest)


def _bundle_dir(published: Published) -> Path:
    slug = published.unit.replace("/", "--")
    return cache_root() / "packets" / slug / published.manifest_digest.removeprefix("sha256:")


def fetch(published: Published) -> Path:
    """The packet's bundle directory, downloaded once and checked against its record."""
    target = _bundle_dir(published)
    if (target / "manifest.json").is_file():
        return target
    if published.packet_artifact is None:
        raise TopologyQueryError(
            f"{published.unit}: the packet of run {published.run_id} is no longer kept as an "
            f"artifact; it is published at {published.oci_ref}"
        )
    archive = _gh(f"repos/{PUBLISHER}/actions/artifacts/{published.packet_artifact}/zip")
    target.parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(dir=target.parent, prefix="fetch-"))
    try:
        _extract(archive, scratch)
        manifest = scratch / "manifest.json"
        found = (
            f"sha256:{hashlib.sha256(manifest.read_bytes()).hexdigest()}"
            if manifest.is_file()
            else "none"
        )
        if found != published.manifest_digest:
            raise TopologyQueryError(
                f"{published.unit}: the packet's manifest is {found}, its publication "
                f"recorded {published.manifest_digest}"
            )
        try:
            scratch.rename(target)
        except OSError:
            if not (target / "manifest.json").is_file():
                raise
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return target


def ensure_topology() -> Path:
    """Topology's latest released package in its own environment; returns its ``bin``."""
    release = _gh_json(f"repos/{TOPOLOGY}/releases/latest")
    tag = str(release["tag_name"])
    environment = cache_root() / "cli" / tag
    binaries = environment / "bin"
    if (environment / "ready").is_file():
        return binaries
    assets = {asset["name"]: asset["id"] for asset in release["assets"]}
    wheels = [name for name in assets if name.endswith("-py3-none-any.whl")]
    if len(wheels) != 1 or "SHA256SUMS" not in assets:
        raise TopologyQueryError(f"{TOPOLOGY} {tag} does not carry one wheel and SHA256SUMS")
    environment.mkdir(parents=True, exist_ok=True)
    contents = {name: _asset(assets[name]) for name in (wheels[0], "SHA256SUMS")}
    digest = hashlib.sha256(contents[wheels[0]]).hexdigest()
    listed = {
        line.split()[1].lstrip("*"): line.split()[0]
        for line in contents["SHA256SUMS"].decode("utf-8").splitlines()
        if len(line.split()) == 2
    }
    if listed.get(wheels[0]) != digest:
        raise TopologyQueryError(f"{wheels[0]} is not what {tag} SHA256SUMS lists")
    wheel = environment / wheels[0]
    wheel.write_bytes(contents[wheels[0]])
    uv = shutil.which("uv")
    if uv is None:
        raise TopologyQueryError("uv is needed to install l9-topology and is not on PATH")
    for command in (
        [uv, "venv", "--quiet", "--allow-existing", "--python", ">=3.12", str(environment)],
        [uv, "pip", "install", "--quiet", "--python", str(binaries / "python"), str(wheel)],
    ):
        run = subprocess.run(command, capture_output=True, text=True, check=False)
        if run.returncode != 0:
            raise TopologyQueryError(f"l9-topology was not installed: {run.stderr.strip()[-400:]}")
    (environment / "ready").write_text(f"{tag} sha256:{digest}\n", encoding="utf-8")
    return binaries


def _asset(asset_id: int) -> bytes:
    run = subprocess.run(
        [
            "gh",
            "api",
            "--method",
            "GET",
            "-H",
            "Accept: application/octet-stream",
            f"repos/{TOPOLOGY}/releases/assets/{asset_id}",
        ],
        capture_output=True,
        check=False,
    )
    if run.returncode != 0:
        raise TopologyQueryError(f"release asset {asset_id} of {TOPOLOGY} was not readable")
    return run.stdout


#: Runs under Topology's own environment: every claim of one packet, read and
#: interpreted by Topology, one compact line each. Kept beside the packet, whose
#: directory is named by its digest, so the lines can never be of another packet.
READ_CLAIMS = """
import json, sys
from pathlib import Path
from l9_constellation_topology.packets import load_topology_bundle
from l9_constellation_topology.topology.claim_view import ClaimQuery, SemanticClaimIndex
packet, _ = load_topology_bundle(Path(sys.argv[1]))
index = SemanticClaimIndex.from_state(
    packet.state,
    packet_predicate_policy_hash=packet.packet.policy_hashes.get("assertion_predicates"),
)
after = None
while True:
    page = index.query(ClaimQuery(limit=10000, after=after))
    for claim in page.claims:
        places = [[p.source_path, p.line_number, p.source_revision] for p in claim.source_locations]
        print(json.dumps([claim.predicate, claim.raw_value, claim.conflict_status.value, places]))
    after = page.next_after
    if not page.truncated:
        break
"""


def claims_file(bundle: Path, binaries: Path) -> Path:
    # The name carries the line format: 2 added the commit each place was read at.
    lines = bundle.parent / f"{bundle.name}.claims.2.jsonl"
    if lines.is_file():
        return lines
    handle, name = tempfile.mkstemp(dir=bundle.parent, prefix="claims-")
    with os.fdopen(handle, "wb") as output:
        run = subprocess.run(
            [str(binaries / "python"), "-I", "-c", READ_CLAIMS, str(bundle)],
            stdout=output,
            stderr=subprocess.PIPE,
            check=False,
        )
    if run.returncode != 0:
        Path(name).unlink()
        raise TopologyQueryError(f"l9-topology could not read {bundle}: {run.stderr[-400:]!r}")
    Path(name).replace(lines)
    return lines


def search(
    lines: Path, text: str, kind: str, elsewhere: dict[str, str] | None = None
) -> list[tuple[str, str, str, str]]:
    """``(place, predicate, value, conflict)`` of every claim that holds ``text``.

    A packet can hold several repositories. ``elsewhere`` maps the commits of those that
    are not the packet's own to their names, and a place read at one of them says so.
    """
    prefixes = KINDS[kind]
    needle = text.casefold()
    hits = []
    with lines.open(encoding="utf-8") as source:
        for line in source:
            if needle not in line.casefold():
                continue
            predicate, value, conflict, places = json.loads(line)
            if prefixes and not any(
                predicate == prefix or predicate.startswith(f"{prefix}.") for prefix in prefixes
            ):
                continue
            if needle not in str(value).casefold():
                places = [place for place in places if needle in str(place[0]).casefold()]
                if not places:
                    continue
            path, number, commit = places[0] if places else ("?", None, None)
            more = f" (+{len(places) - 1})" if len(places) > 1 else ""
            place = f"{path}:{number}{more}" if number else f"{path}{more}"
            if commit in (elsewhere or {}):
                place = (
                    f"[{(elsewhere or {})[commit]} @ {commit.removeprefix('git:')[:12]}] {place}"
                )
            hits.append((place, predicate, str(value), conflict))
    # A definition answers "does it exist" before a use does, and product code before tests.
    return sorted(
        hits, key=lambda hit: (hit[1] != "source.symbol.definition", "test" in hit[0], hit)
    )


def _behind(published: Published) -> str:
    try:
        compared = _gh_json(f"repos/{published.unit}/compare/{published.revision}...HEAD")
    except TopologyQueryError:
        return "UNKNOWN"
    return str(compared["ahead_by"])


def _selected(units: dict[str, Published], only: str | None) -> list[Published]:
    if only is None:
        return [units[name] for name in sorted(units)]
    matched = [item for name, item in units.items() if name.casefold() == only.casefold()]
    if not matched:
        raise TopologyQueryError(f"no packet is published for {only}; covered: {sorted(units)}")
    return matched


def cmd_status(args: argparse.Namespace) -> int:
    units = resolve()
    old = set(stale(units))
    selected = _selected(units, args.unit)
    with ThreadPoolExecutor(8) as pool:
        behind = list(pool.map(_behind, selected))
    print("unit\tcommit\tcommits behind\tpublished\tpacket\tstate")
    for item, count in zip(selected, behind, strict=True):
        state = "STALE: older than the newest publication" if item.unit in old else "current"
        print(f"{item.unit}\t{item.revision[:12]}\t{count}\t{item.run_at}\t{item.oci_ref}\t{state}")
    return 0


def cmd_find(args: argparse.Namespace) -> int:
    units = resolve()
    selected = _selected(units, args.repo)
    old = [name for name in stale(units) if name in {item.unit for item in selected}]
    binaries = ensure_topology()

    def ask(item: Published) -> tuple[Published, list[tuple[str, str, str, str]] | str]:
        try:
            elsewhere = {c: name for c, name in item.sources.items() if name != item.unit}
            lines = claims_file(fetch(item), binaries)
            return item, search(lines, args.text, args.kind, elsewhere)
        except TopologyQueryError as exc:
            return item, str(exc)

    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(ask, selected))
    unread = [(item, answer) for item, answer in answers if isinstance(answer, str)]
    for item, answer in answers:
        if isinstance(answer, str) or not answer:
            continue
        print(f"{item.unit} @ {item.revision[:12]}: {len(answer)} match(es)")
        for place, predicate, value, conflict in answer[: args.limit]:
            flag = "" if conflict == "none" else f"  [conflict: {conflict}]"
            print(f"  {place}  {predicate}  {' '.join(value.split())[:160]}{flag}")
        if len(answer) > args.limit:
            print(f"  ... {len(answer) - args.limit} more; narrow with --repo, --kind or --limit")
    read = [item.unit for item, answer in answers if not isinstance(answer, str)]
    print(f"searched: {', '.join(read) or 'nothing'}")
    for name in old:
        published = units[name]
        print(
            f"STALE: {name} is searched at {published.revision[:12]} from run "
            f"{published.run_id} ({published.run_at}), older than the newest publication"
        )
    for item, problem in unread:
        print(f"NOT searched: {item.unit}: {problem}", file=sys.stderr)
    return 1 if unread else 0


def cmd_bundle(args: argparse.Namespace) -> int:
    print(fetch(_selected(resolve(), args.unit)[0]))
    return 0


def cmd_cli(args: argparse.Namespace) -> int:
    return subprocess.run(
        [str(ensure_topology() / "l9-topology"), *args.arguments], check=False
    ).returncode


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="topology_query.py", description="Ask the published Topology Packets."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    status = commands.add_parser("status", help="which commit each published packet describes")
    status.add_argument("--unit")
    status.set_defaults(handler=cmd_status)
    find = commands.add_parser("find", help="where a name is declared or used in any repository")
    find.add_argument("text")
    find.add_argument("--kind", choices=sorted(KINDS), default="all")
    find.add_argument("--repo")
    find.add_argument("--limit", type=int, default=15)
    find.set_defaults(handler=cmd_find)
    bundle = commands.add_parser("bundle", help="the local path of one unit's packet")
    bundle.add_argument("unit")
    bundle.set_defaults(handler=cmd_bundle)
    cli = commands.add_parser("cli", help="run Topology's own command line", add_help=False)
    cli.add_argument("arguments", nargs=argparse.REMAINDER)
    cli.set_defaults(handler=cmd_cli)
    args = parser.parse_args(argv)
    try:
        code = int(args.handler(args))
    except (TopologyQueryError, OSError, ValueError, KeyError) as exc:
        print(f"ERROR: topology-query: {exc}", file=sys.stderr)
        _record_find(args, "UNAVAILABLE")
        return 2
    _record_find(args, "OK" if code == 0 else "FAILED")
    return code


def _record_find(args: argparse.Namespace, status: str) -> None:
    """Leave a ``find`` in the session's usage log. Counting must never fail a search."""
    if args.command != "find":
        return
    # nosemgrep: l9.baseline.python.broad-except
    try:
        autonomy = str(Path(__file__).resolve().parents[1] / "autonomy")
        if autonomy not in sys.path:
            sys.path.insert(0, autonomy)
        import capability_evidence  # noqa: PLC0415

        capability_evidence.record_read("topology", "find", args.text, status)
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    raise SystemExit(main())
