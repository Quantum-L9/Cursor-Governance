#!/usr/bin/env python3
"""Verify the producer-emitted canonical-authority bundles l9-pr-audit consumes.

The audit reads the domains ``l9.domain-consumer-binding/pr-audit@2`` requires. Each domain is one
bundle with its own binding file and is judged by the single-bundle verification below. This
script then holds the set to the admitted consumer binding and loads all of it or none of it. It
never merges the views: a citation names its view by composition digest. Given a single-bundle
binding (``--binding``), it verifies that one bundle and nothing more.

l9-pr-audit is the consumer here, never the producer. This verifier executes no selector, merges or
places no payload, and authors no schema. It holds no bundle verification of its own: every
component (bytes, envelope, provenance, currency, receipt, producer), the authority checkout,
and the admission decision are checked by the one consumer verifier Coding Agent uses,
``skills/l9-coding-agent/scripts/verify_canonical_binding.py``, parameterized by this binding.
What stays here is what only the audit consumes: the composed view (its envelope, components, the
contract's placement invariant that each namespace is byte-for-byte its component's payload,
and its composition receipt), the run-state slot, and citation.

Two questions are kept apart. BUNDLE_VERIFIED answers "is this the coherent output the bundle
claims to be?". ADMITTED_AND_CURRENT additionally answers "is that revision admitted global
law?", resolved independently of the bundle lock by the shared admission resolver: integration
into the independently resolved tip of the authority's main, content currency at that tip, an
explicit decision record bound to each exact candidate digest, and then the bundle re-verified
against that tip with every law byte read from hash-checked commit objects. The digests are
recomputable, so neither status attests that the canonical compiler produced the bytes;
production is proven by the CI replay the binding names (AIB-006).

Modes: ``admitted`` (default) loads only ADMITTED_AND_CURRENT and requires an authority checkout
whose HEAD is its main; ``candidate`` permits non-authoritative inspection of a BUNDLE_VERIFIED
bundle.

Outcomes: ADMITTED_AND_CURRENT (0), REJECTED (1), BLOCKED (3), STALE (4), BUNDLE_VERIFIED (5);
2 is a usage error. There is no fallback to the historical observer projection or to any other
input.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - interpreter without PyYAML
    print(
        json.dumps(
            {"status": "BLOCKED", "reason": "VERIFIER_INTERPRETER_UNRESOLVED"}, sort_keys=True
        )
    )
    sys.exit(3)

PACK = Path(__file__).resolve().parents[1]
REPO = PACK.parents[1]
DEFAULT_BINDING = PACK / "integrations/CANONICAL_AUTHORITY_BINDING.yaml"
CORE_PATH = PACK.parent / "l9-coding-agent/scripts/verify_canonical_binding.py"
EXIT = {"ADMITTED_AND_CURRENT": 0, "REJECTED": 1, "BLOCKED": 3, "STALE": 4, "BUNDLE_VERIFIED": 5}
BINDING_REF = "integrations/CANONICAL_AUTHORITY_BINDING.yaml"
COMPOSED_ENVELOPE = "l9.composed-projection/v1"
PROFILES_PATH = "semantics/projection_profiles.yaml"
COMPOSITIONS_PATH = "semantics/composition_profiles.yaml"


def _load_core() -> ModuleType:
    """The shared consumer verifier, loaded by path as tools/authority/verify_coding_projection.py
    loads it. The pack forbids residue directories, so the import writes no bytecode."""
    spec = importlib.util.spec_from_file_location("l9_projection_verifier_core", CORE_PATH)
    if spec is None or spec.loader is None or not CORE_PATH.is_file():
        print(
            json.dumps(
                {"status": "BLOCKED", "reason": "VERIFIER_CORE_UNRESOLVED", "path": str(CORE_PATH)},
                sort_keys=True,
            )
        )
        sys.exit(3)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


core = _load_core()
Outcome = core.Outcome
content_digest = core.content_digest
bytes_digest = core.bytes_digest
resolve_authority_main = core.resolve_authority_main
# The architecture lock is cut under the shared lock schema (the transitional
# architecture-only id retired with the re-cut lock).
LOCK_SCHEMAS = (core.LOCK_SCHEMA,)


def _without(document: dict[str, Any], field: str) -> dict[str, Any]:
    return {k: v for k, v in document.items() if k != field}


def _read_json(path: Path) -> tuple[bytes, Any]:
    if not path.is_file():
        raise Outcome("REJECTED", "BUNDLE_FILE_ABSENT", path=str(path))
    raw = path.read_bytes()
    try:
        return raw, json.loads(raw)
    except json.JSONDecodeError as exc:
        raise Outcome("REJECTED", "BUNDLE_FILE_MALFORMED", path=str(path), error=str(exc))


def load_binding(path: Path) -> dict[str, Any]:
    try:
        binding = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise Outcome("BLOCKED", "BINDING_UNRESOLVED", path=str(path), error=str(exc))
    pins = (binding or {}).get("input", {}).get("authority")
    if not isinstance(pins, dict):
        raise Outcome("BLOCKED", "BINDING_UNRESOLVED", path=str(path))
    return binding


def is_consumer_binding(binding: dict[str, Any]) -> bool:
    """Whether the document names domains (the audit's binding) rather than one bundle."""
    return "domains" in binding["input"]


def domain_bindings(binding: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Each named domain with its own binding document, in declared order."""
    rows = binding["input"]["domains"]
    if not isinstance(rows, list) or not rows:
        raise Outcome("BLOCKED", "DOMAINS_UNDECLARED")
    refs = [row["profile"] for row in rows]
    _expect(len(set(refs)) == len(refs), "DUPLICATE_DOMAIN", domains=refs)
    found = []
    for row in rows:
        domain = load_binding(REPO / row["binding"])
        pinned = domain["input"]["authority"].get("projection_profile_ref")
        _expect(
            pinned == row["profile"],
            "DOMAIN_BINDING_MISMATCH",
            domain=row["profile"],
            binding=row["binding"],
            observed=pinned,
        )
        found.append((row["profile"], domain))
    return found


def verify_consumer_binding(root: Path, main_tip: str, binding: dict[str, Any]) -> dict[str, Any]:
    """The admitted consumer binding, read from the authority, requires exactly these domains.

    It is read at the revision currency is judged at for the newest admitted release, so a
    candidate that merged to main without the owner's decision is not found."""
    pins = binding["input"]["authority"]
    ref, catalog_path = pins["consumer_binding_ref"], pins["consumer_binding_catalog"]
    admitted = core.resolve_admitted_head(root, main_tip)
    revision = core.currency_basis(root, main_tip, admitted) if admitted else main_tip
    tree = core.PinnedTree(root, revision)
    catalog = tree.load(catalog_path, "BINDING_CATALOG") or {}
    entries = [
        b for b in catalog.get("bindings") or [] if isinstance(b, dict) and b.get("id") == ref
    ]
    if len(entries) != 1:
        raise Outcome(
            "BLOCKED",
            "CONSUMER_BINDING_NOT_ADMITTED",
            binding_ref=ref,
            matches=len(entries),
            admitted_release=(admitted or {}).get("release"),
        )
    entry = entries[0]
    core._binding_rules(tree, catalog, entry)
    _expect(
        entry["consumer"].get("identity") == pins["consumer_identity"],
        "CONSUMER_IDENTITY_MISMATCH",
        observed=entry["consumer"].get("identity"),
    )
    declared = [str(r) for r in entry["requires"]]
    observed = [row["profile"] for row in binding["input"]["domains"]]
    _expect(
        declared == observed,
        "CONSUMER_BINDING_DOMAINS_MISMATCH",
        declared=declared,
        observed=observed,
    )
    if entry.get("unresolved"):
        raise Outcome(
            "BLOCKED",
            "CONSUMER_BINDING_UNRESOLVED",
            binding_ref=ref,
            coordinates=[u.get("coordinate") for u in entry["unresolved"]],
        )
    return {"ref": ref, "digest": content_digest(entry), "revision": revision}


def profile_spec(binding: dict[str, Any]) -> Any:
    """The binding's coordinates for the shared verifier; it selects, it adds no check."""
    pins = binding["input"]["authority"]
    return core.ProfileSpec(
        ref=pins["projection_profile_ref"],
        profile_class=pins["projection_profile_class"],
        consumer=pins["projection_profile_consumer"],
        lock_schemas=LOCK_SCHEMAS,
        payload_schema=pins["projection_payload_schema"],
    )


def _expect(condition: bool, reason: str, **detail: Any) -> None:
    if not condition:
        raise Outcome("REJECTED", reason, **detail)


def _pins(binding: dict[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    pins = binding["input"]["authority"]
    return (
        {"ref": pins["projection_profile_ref"], "digest": pins["projection_profile_digest"]},
        {"ref": pins["composition_profile_ref"], "digest": pins["composition_profile_digest"]},
    )


def _composed_receipt(
    bundle: Path,
    lock: dict[str, Any],
    composed: dict[str, Any],
    binding: dict[str, Any],
    tree: Any = None,
) -> None:
    """The composition receipt, through the shared receipt check, bound to every component."""
    projection_pin, composition_pin = _pins(binding)
    entry = lock["composed"]
    receipt = core.verify_receipt(
        bundle / entry["receipt"],
        tree=tree,
        operation="composition",
        subject=f"{composition_pin['ref']}#{projection_pin['ref']}",
        output_digest=composed["composition_digest"],
        profile=composition_pin,
        inputs=[
            {"ref": c["projection_ref"], "digest": c["projection_digest"]}
            for c in composed["components"]
        ],
        payload_schema=binding["input"]["authority"]["composed_payload_schema"],
        revision=lock["authority"]["revision"],
        source_class="composed",
    )
    producer, lock_producer = receipt["producer_identity"], lock["producer"]
    if producer.get("compiler") != lock_producer.get("compiler") or producer.get(
        "version"
    ) != lock_producer.get("version"):
        raise Outcome("REJECTED", "LOCK_PRODUCER_MISMATCH", source_class="composed")


def verify_bundle(bundle: Path, binding: dict[str, Any]) -> dict[str, Any]:
    """Structural verification: the bundle is the coherent output it claims to be.

    Every component goes through the shared ``verify_component`` without an authority checkout;
    the composed view is the audit's own consumption and is checked here."""
    pins = binding["input"]["authority"]
    if not (bundle / "bundle.lock.json").is_file():
        raise Outcome("BLOCKED", "CANONICAL_AUTHORITY_BUNDLE_ABSENT", bundle=str(bundle))
    _, lock = _read_json(bundle / "bundle.lock.json")
    _expect(isinstance(lock, dict) and lock.get("schema") in LOCK_SCHEMAS, "LOCK_SCHEMA_MISMATCH")
    authority = lock.get("authority") or {}
    repository, revision = authority.get("repository"), authority.get("revision")
    if not (
        isinstance(repository, str)
        and repository == pins["repository"]
        and isinstance(revision, str)
        and core._SHA1.fullmatch(revision)
    ):
        raise Outcome("REJECTED", "AUTHORITY_IDENTITY_MISMATCH", observed=authority)
    projection_pin, composition_pin = _pins(binding)
    _expect(
        lock.get("projection_profile") == projection_pin,
        "PROJECTION_PROFILE_MISMATCH",
        expected=projection_pin,
        observed=lock.get("projection_profile"),
    )
    _expect(
        lock.get("composition_profile") == composition_pin,
        "COMPOSITION_PROFILE_MISMATCH",
        expected=composition_pin,
        observed=lock.get("composition_profile"),
    )
    # Without an authority checkout the producer role cannot be read from the owner's
    # vocabulary; the binding's named producer stands in, and admitted mode checks the role.
    lock_producer = lock.get("producer")
    named = binding["input"]["producer"]["compiler"]
    if not isinstance(lock_producer, dict) or lock_producer.get("compiler") != named:
        raise Outcome(
            "REJECTED",
            "LOCK_PRODUCER_NOT_ASSIGNED_PROJECTION_ROLE",
            observed=lock_producer,
            assigned=[named],
            basis="binding",
        )

    expected_classes = list(pins["expected_source_classes"])
    listed = lock.get("components")
    if not isinstance(listed, list) or not all(isinstance(c, dict) for c in listed):
        raise Outcome("REJECTED", "LOCK_COMPONENTS_MALFORMED")
    components: list[dict[str, Any]] = listed
    classes = [str(c.get("source_class")) for c in components]
    duplicates = sorted({c for c in classes if classes.count(c) > 1})
    _expect(not duplicates, "DUPLICATE_SOURCE", source_classes=duplicates)
    missing = [c for c in expected_classes if c not in classes]
    _expect(not missing, "MISSING_COMPONENT", source_classes=missing)
    extra = [c for c in classes if c not in expected_classes]
    _expect(not extra, "UNEXPECTED_COMPONENT", source_classes=extra)

    projections: dict[str, dict[str, Any]] = {}
    for entry in components:
        cls = entry["source_class"]
        _, projections[cls] = core.verify_component(
            bundle,
            entry,
            {"source_class": cls, "source_ref": entry.get("source_ref")},
            tree=None,
            profile=projection_pin,
            payload_schema=pins["projection_payload_schema"],
            revision=revision,
            lock_producer=lock_producer,
        )

    composed_entry = lock.get("composed") or {}
    raw, composed = _read_json(bundle / str(composed_entry.get("path")))
    _expect(
        bytes_digest(raw) == composed_entry.get("sha256"),
        "BUNDLE_BYTES_MISMATCH",
        path=composed_entry.get("path"),
    )
    _expect(
        isinstance(composed, dict) and composed.get("schema") == COMPOSED_ENVELOPE,
        "WRONG_ENVELOPE_SCHEMA",
        path=composed_entry.get("path"),
        observed=composed.get("schema") if isinstance(composed, dict) else None,
    )
    _expect(
        composed.get("composition_digest")
        == content_digest(_without(composed, "composition_digest"))
        == composed_entry.get("composition_digest"),
        "COMPOSITION_DIGEST_MISMATCH",
    )
    _expect(composed.get("composition_profile") == composition_pin, "COMPOSITION_PROFILE_MISMATCH")
    expected_components = [
        {
            "projection_ref": f"{projection_pin['ref']}#{c['source_ref']}",
            "projection_digest": c["projection_digest"],
            "source_class": c["source_class"],
            "source_ref": c["source_ref"],
            "source_digest": c["source_digest"],
        }
        for c in sorted(components, key=lambda c: expected_classes.index(c["source_class"]))
    ]
    _expect(
        composed.get("components") == expected_components,
        "COMPOSED_COMPONENTS_MISMATCH",
    )
    payload = composed.get("payload")
    if not isinstance(payload, dict) or sorted(payload) != sorted(expected_classes):
        raise Outcome(
            "REJECTED",
            "COMPOSED_NAMESPACES_MISMATCH",
            observed=sorted(payload) if isinstance(payload, dict) else None,
        )
    diverged = [
        cls
        for cls in expected_classes
        if content_digest(payload[cls]) != content_digest(projections[cls]["payload"])
    ]
    _expect(not diverged, "NAMESPACE_PAYLOAD_DIVERGENCE", source_classes=diverged)
    _composed_receipt(bundle, lock, composed, binding)
    return {
        "lock": lock,
        "composition_digest": composed["composition_digest"],
        "composed": composed,
        "composed_path": composed_entry["path"],
        "component_digests": {c["source_class"]: c["projection_digest"] for c in components},
    }


def _require_root(root: Path) -> None:
    if not (root / ".git").exists():
        raise Outcome("BLOCKED", "AUTHORITY_ROOT_ABSENT", root=str(root))


def verify_currentness(
    root: Path, expect_revision: str, lock: dict[str, Any], binding: dict[str, Any]
) -> None:
    """The bundle is current at *expect_revision*: same revision, same source and profile bytes."""
    if not core._SHA1.fullmatch(expect_revision):
        raise Outcome("BLOCKED", "AUTHORITY_PIN_MALFORMED", revision=expect_revision)
    _require_root(root)
    observed = lock["authority"]["revision"]
    if observed != expect_revision:
        raise Outcome(
            "STALE", "AUTHORITY_REVISION_MISMATCH", bundle=observed, expected=expect_revision
        )
    verify_content_at(root, expect_revision, lock, binding)


def verify_content_at(
    root: Path, expect_revision: str, lock: dict[str, Any], binding: dict[str, Any]
) -> None:
    """Selection-level currency at *expect_revision* (ADR-0056): one core implementation."""
    core.verify_content_at(
        root, expect_revision, lock, binding, compositions_path=COMPOSITIONS_PATH
    )


def resolve_admission(
    root: Path, revision: str, main_tip: str, lock: dict[str, Any], binding: dict[str, Any]
) -> dict[str, Any]:
    """Whether *revision* is admitted global law, decided without the bundle lock by the shared
    admission resolver: integration into *main_tip*, currency there, and the binding's explicit
    decision record for each exact candidate (the projection and the composition profile)."""
    projection_pin, composition_pin = _pins(binding)
    admission = binding.get("admission") or {}
    result = core.resolve_admission(
        root,
        revision=revision,
        main_tip=main_tip,
        subjects=[
            {**projection_pin, "catalog": PROFILES_PATH, "collection": "projection_profiles"},
            {**composition_pin, "catalog": COMPOSITIONS_PATH, "collection": "profiles"},
        ],
        decisions=admission.get("decisions"),
        currency=lambda at: verify_content_at(root, at, lock, binding),
    )
    return {
        **result,
        "decision_record_required_by": (admission.get("decision_record") or {}).get("required_by"),
    }


def anchor(
    root: Path, bundle: Path, main_tip: str, result: dict[str, Any], binding: dict[str, Any]
) -> dict[str, Any]:
    """Re-verify an admitted bundle against the authority tip with the shared verifier.

    Every law byte comes from hash-checked commit objects of *main_tip*; the checkout's origin,
    HEAD and clean ``semantics/`` are observed; the producer role is read from the owner's
    vocabulary; and the composed receipt is shape-checked against the upstream schema."""
    anchored = core.verify_profile_bundle(root, bundle, main_tip, profile_spec(binding))
    _composed_receipt(bundle, result["lock"], result["composed"], binding, anchored["tree"])
    return anchored["coordinates"]


def _slot(**fields: Any) -> dict[str, Any]:
    """A complete `canonical_authority_binding` slot: every field the run-state template owns,
    except the session-owned `citations`, so recording a verdict replaces the whole slot and no
    field of an earlier verdict survives into a later one."""
    slot: dict[str, Any] = {
        "binding_ref": BINDING_REF,
        "mode": None,
        "status": None,
        "bundle_status": None,
        "authority_status": None,
        "authoritative": False,
        "load_status": "NOT_LOADED",
        "bundle_ref": None,
        "authority_repository": None,
        "authority_revision": None,
        "projection_profile": None,
        "composition_profile": None,
        "composition_digest": None,
        "component_digests": {},
        "component_sources": {},
        "producer": None,
        "production_attested_by_verifier": False,
        "assurance_limitations": [],
        "verifier": "scripts/verify_canonical_authority.py",
        "currentness": None,
        "refusal_reason": None,
        "fallback_used": False,
    }
    unknown = set(fields) - set(slot)
    if unknown:
        raise KeyError(f"not a run-state slot field: {sorted(unknown)}")
    slot.update(fields)
    return slot


#: What the consumer record says once for all domains; the rest is per domain.
DOMAIN_FIELDS = (
    "bundle_ref",
    "authority_revision",
    "projection_profile",
    "composition_profile",
    "composition_digest",
    "component_digests",
    "component_sources",
)


def consumer_slot(**fields: Any) -> dict[str, Any]:
    """The `canonical_authority_binding` slot of an audit: one identity row per domain."""
    slot = {k: v for k, v in _slot().items() if k not in DOMAIN_FIELDS}
    slot.update(authority_revision=None, consumer_binding=None, domains=[])
    unknown = set(fields) - set(slot)
    if unknown:
        raise KeyError(f"not a run-state slot field: {sorted(unknown)}")
    slot.update(fields)
    return slot


def domain_row(result: dict[str, Any], domain: dict[str, Any]) -> dict[str, Any]:
    """The identity of one verified domain view, as the audit records and re-checks it."""
    record = state_record(result, domain, mode="candidate", status="BUNDLE_VERIFIED", admission={})
    return {field: record[field] for field in DOMAIN_FIELDS}


def state_record(
    result: dict[str, Any], binding: dict[str, Any], *, mode: str, status: str, admission: dict
) -> dict[str, Any]:
    """The `canonical_authority_binding` fragment the audit records in audit.json."""
    lock = result["lock"]
    authoritative = status == "ADMITTED_AND_CURRENT"
    if authoritative:
        load_status = "LOADED"
    elif mode == "candidate":
        load_status = "LOADED_AS_CANDIDATE"
    else:
        load_status = "NOT_LOADED"
    return _slot(
        mode=mode,
        status=status,
        bundle_status="BUNDLE_VERIFIED",
        authority_status=admission,
        authoritative=authoritative,
        load_status=load_status,
        bundle_ref=binding["input"]["bundle"]["path"],
        authority_repository=lock["authority"]["repository"],
        authority_revision=lock["authority"]["revision"],
        projection_profile=lock["projection_profile"],
        composition_profile=lock["composition_profile"],
        composition_digest=result["composition_digest"],
        component_digests=result["component_digests"],
        component_sources={
            c["source_class"]: {
                "source_ref": c["source_ref"],
                "source_digest": c["source_digest"],
                "projection_digest": c["projection_digest"],
            }
            for c in lock["components"]
        },
        producer=lock.get("producer"),
        assurance_limitations=binding.get("assurance_limitations") or [],
        refusal_reason=admission.get("reason") if load_status == "NOT_LOADED" else None,
    )


def _pointer(document: Any, pointer: str) -> Any:
    """Read one value by RFC 6901 JSON pointer; reading is not selection or composition."""
    if not pointer.startswith("/"):
        raise Outcome("REJECTED", "CITATION_POINTER_MALFORMED", pointer=pointer)
    value = document
    for raw in pointer[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(value, dict) and token in value:
            value = value[token]
        elif isinstance(value, list) and token.isdigit() and int(token) < len(value):
            value = value[int(token)]
        else:
            raise Outcome("REJECTED", "CITATION_POINTER_UNRESOLVED", pointer=pointer)
    return value


def cite(bundle: Path, result: dict[str, Any], record: dict[str, Any], target: str) -> dict:
    """Read one namespaced fact from the composed view with its exact source provenance.

    Called only after the record (provenance) exists and only when it is loadable."""
    source_class, _, pointer = target.partition(":")
    if record["load_status"] not in ("LOADED", "LOADED_AS_CANDIDATE"):
        raise Outcome("REJECTED", "CITATION_REFUSED_NOT_LOADED", record_status=record["status"])
    provenance = record["component_sources"].get(source_class)
    if provenance is None:
        raise Outcome("REJECTED", "CITATION_SOURCE_CLASS_UNKNOWN", source_class=source_class)
    _, composed = _read_json(bundle / result["composed_path"])
    return {
        "source_class": source_class,
        "namespace_pointer": f"/payload/{source_class}{pointer}",
        "value": _pointer(composed["payload"][source_class], pointer),
        "authoritative": record["authoritative"],
        "mode": record["mode"],
        **provenance,
        "composition_digest": record["composition_digest"],
        "authority_repository": record["authority_repository"],
        "authority_revision": record["authority_revision"],
    }


def cite_domain(rows: list[dict[str, Any]], record: dict[str, Any], target: str) -> dict:
    """``cite`` on the one domain *target* names: ``[PROFILE#]SOURCE_CLASS:/POINTER``.

    The profile may be left out only when a single bound domain carries the source class."""
    if record["load_status"] not in ("LOADED", "LOADED_AS_CANDIDATE"):
        raise Outcome("REJECTED", "CITATION_REFUSED_NOT_LOADED", record_status=record["status"])
    named, _, rest = target.rpartition("#")
    source_class = rest.partition(":")[0]
    carriers = [r for r in rows if source_class in r["row"]["component_sources"]]
    if named:
        carriers = [r for r in carriers if r["ref"] == named]
    if not carriers:
        raise Outcome("REJECTED", "CITATION_SOURCE_CLASS_UNKNOWN", source_class=source_class)
    if len(carriers) > 1:
        raise Outcome(
            "REJECTED",
            "CITATION_DOMAIN_AMBIGUOUS",
            source_class=source_class,
            domains=[r["ref"] for r in carriers],
        )
    [found] = carriers
    view = {**record, **found["row"]}
    return {"domain": found["ref"], **cite(found["bundle"], found["result"], view, rest)}


def _refusal(outcome: Any, mode: str, consumer: bool = False) -> dict[str, Any]:
    """The slot for a refused verdict; *outcome* is the shared verifier's ``Outcome``."""
    return (consumer_slot if consumer else _slot)(
        mode=mode,
        status="UNAVAILABLE" if outcome.status == "BLOCKED" else outcome.status,
        refusal_reason=outcome.reason,
    )


def judge(bundle: Path, binding: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    """One bundle's verdict: structure, then admission (admitted mode) or currency."""
    result = verify_bundle(bundle, binding)
    lock = result["lock"]
    if args.mode == "admitted":
        if args.authority_root is None:
            raise Outcome("BLOCKED", "AUTHORITY_ROOT_REQUIRED")
        main_tip = resolve_authority_main(args.authority_root, args.authority_main)
        admission = resolve_admission(
            args.authority_root, lock["authority"]["revision"], main_tip, lock, binding
        )
        if admission["status"] == "ADMITTED_AND_CURRENT":
            coordinates = anchor(args.authority_root, bundle, main_tip, result, binding)
            admission = {**admission, "authority_root": coordinates}
        currentness: dict[str, Any] = {"checked_against": main_tip, "basis": "authority_main"}
    else:
        if args.authority_root is not None and args.expect_revision is not None:
            verify_currentness(args.authority_root, args.expect_revision, lock, binding)
            currentness = {"checked_against": args.expect_revision, "basis": "named_revision"}
        else:
            currentness = {"checked_against": None, "status": "NOT_CHECKED"}
        admission = {"status": "NOT_EVALUATED", "reason": "CANDIDATE_MODE"}
    status = (
        "ADMITTED_AND_CURRENT"
        if admission.get("status") == "ADMITTED_AND_CURRENT"
        else "BUNDLE_VERIFIED"
    )
    return {
        "status": status,
        "result": result,
        "admission": admission,
        "currentness": currentness,
    }


def report_bundle(binding: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    """The report for a binding that names one bundle."""
    bundle = args.bundle or REPO / binding["input"]["bundle"]["path"]
    verdict = judge(bundle, binding, args)
    status, admission = verdict["status"], verdict["admission"]
    record = state_record(
        verdict["result"], binding, mode=args.mode, status=status, admission=admission
    )
    record["currentness"] = verdict["currentness"]
    out = {
        "status": status,
        "reason": "ADMITTED" if status == "ADMITTED_AND_CURRENT" else admission["reason"],
        "bundle_status": "BUNDLE_VERIFIED",
        "authority_status": admission.get("status"),
        "canonical_authority_binding": record,
    }
    if args.cite is not None:
        try:
            out["citation"] = cite(bundle, verdict["result"], record, args.cite)
        except Outcome as refused:
            out["citation"] = {"refused": refused.reason, **refused.detail}
    return out


#: Which refusal speaks for the set when several domains fail differently.
SEVERITY = ("REJECTED", "BLOCKED", "STALE")


def report_consumer(binding: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    """The report for the audit's binding: every domain judged, all loaded or none."""
    if args.mode == "admitted" and args.authority_root is None:
        raise Outcome("BLOCKED", "AUTHORITY_ROOT_REQUIRED")
    rows: list[dict[str, Any]] = []
    verdicts: dict[str, dict[str, Any]] = {}
    refusals: list[tuple[str, Any]] = []
    for ref, domain in domain_bindings(binding):
        path = Path(domain["input"]["bundle"]["path"])
        bundle = args.bundle / path.name if args.bundle else REPO / path
        try:
            verdict = judge(bundle, domain, args)
        except Outcome as outcome:
            refusals.append((ref, outcome))
            verdicts[ref] = {"status": outcome.status, "reason": outcome.reason}
            continue
        except (KeyError, TypeError, ValueError) as exc:
            broken = Outcome("REJECTED", "BUNDLE_STRUCTURE_INVALID", error=repr(exc))
            refusals.append((ref, broken))
            verdicts[ref] = {"status": broken.status, "reason": broken.reason}
            continue
        reason = verdict["admission"].get("reason")
        verdicts[ref] = {"status": verdict["status"], "reason": reason or "ADMITTED"}
        rows.append(
            {
                "ref": ref,
                "bundle": bundle,
                "row": domain_row(verdict["result"], domain),
                **verdict,
            }
        )
    if refusals:
        ref, first = min(refusals, key=lambda item: SEVERITY.index(item[1].status))
        raise Outcome(
            first.status, first.reason, **{**first.detail, "domain": ref}, domains=verdicts
        )
    consumer, checked = None, None
    if args.mode == "admitted":
        checked = resolve_authority_main(args.authority_root, args.authority_main)
        consumer = verify_consumer_binding(args.authority_root, checked, binding)
    elif args.expect_revision is not None:
        checked = args.expect_revision
    held = [r for r in rows if r["status"] != "ADMITTED_AND_CURRENT"]
    status = "BUNDLE_VERIFIED" if held else "ADMITTED_AND_CURRENT"
    if status == "ADMITTED_AND_CURRENT":
        load_status = "LOADED"
    else:
        load_status = "LOADED_AS_CANDIDATE" if args.mode == "candidate" else "NOT_LOADED"
    reason = held[0]["admission"]["reason"] if held else "ADMITTED"
    producers = [r["result"]["lock"].get("producer") for r in rows]
    record = consumer_slot(
        mode=args.mode,
        status=status,
        bundle_status="BUNDLE_VERIFIED",
        authority_status={r["ref"]: r["admission"] for r in rows},
        authoritative=status == "ADMITTED_AND_CURRENT",
        load_status=load_status,
        authority_repository=binding["input"]["authority"]["repository"],
        # Each view was re-verified at this one revision, whatever revision it was cut at.
        authority_revision=checked,
        consumer_binding=consumer,
        domains=[r["row"] for r in rows],
        producer=producers[0] if all(p == producers[0] for p in producers) else None,
        assurance_limitations=binding.get("assurance_limitations") or [],
        currentness=rows[0]["currentness"],
        refusal_reason=reason if load_status == "NOT_LOADED" else None,
    )
    out = {
        "status": status,
        "reason": reason,
        "bundle_status": "BUNDLE_VERIFIED",
        "authority_status": held[0]["admission"]["status"] if held else "ADMITTED_AND_CURRENT",
        "domains": verdicts,
        "canonical_authority_binding": record,
    }
    if args.cite is not None:
        try:
            out["citation"] = cite_domain(rows, record, args.cite)
        except Outcome as refused:
            out["citation"] = {"refused": refused.reason, **refused.detail}
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify l9-pr-audit's canonical-authority bundles."
    )
    parser.add_argument(
        "--bundle",
        type=Path,
        help="the bundle; for the audit's binding, the directory holding them",
    )
    parser.add_argument("--binding", type=Path, default=DEFAULT_BINDING)
    parser.add_argument("--mode", choices=("admitted", "candidate"), default="admitted")
    parser.add_argument("--authority-root", type=Path)
    parser.add_argument("--authority-main", help="independently resolved tip of authority main")
    parser.add_argument("--expect-revision", help="candidate mode: revision to check currency at")
    parser.add_argument("--cite", metavar="[PROFILE#]SOURCE_CLASS:/POINTER")
    args = parser.parse_args(argv)
    if args.mode == "admitted" and args.expect_revision is not None:
        parser.error("--expect-revision is candidate-mode only; admitted mode resolves main")
    if args.mode == "candidate" and args.expect_revision and args.authority_root is None:
        parser.error("--expect-revision needs --authority-root")
    report: dict[str, Any] = {"verifier": "pr-audit.canonical-authority/v1", "mode": args.mode}
    consumer = False
    try:
        binding = load_binding(args.binding)
        consumer = is_consumer_binding(binding)
        report.update((report_consumer if consumer else report_bundle)(binding, args))
    except Outcome as outcome:
        report.update(
            status=outcome.status,
            reason=outcome.reason,
            detail=outcome.detail,
            canonical_authority_binding=_refusal(outcome, args.mode, consumer),
        )
        if args.cite is not None:
            report["citation"] = {"refused": "CITATION_REFUSED_NOT_LOADED"}
    except (KeyError, TypeError, ValueError) as exc:
        invalid = Outcome("REJECTED", "BUNDLE_STRUCTURE_INVALID")
        report.update(
            status="REJECTED",
            reason="BUNDLE_STRUCTURE_INVALID",
            detail={"error": f"{type(exc).__name__}: {exc}"},
            canonical_authority_binding=_refusal(invalid, args.mode, consumer),
        )
    print(json.dumps(report, indent=2, sort_keys=True))
    return EXIT[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
