#!/usr/bin/env python3
"""Admitted Strategic Value consumer verifier. Requires genuine compiler + real artifacts.

This script never fabricates receipts or reports a canonical binding from its own
unit tests. It delegates semantic replay to l9_semantic_compiler at the exact
admitted .github git commit, then applies the pinned admission artifact lock.

Current law is strategic-planner-value@2 (.github v3.55.0, ADR-046). The V1 profile
(v3.32.0, ADR-029) is historical: it is verified only when explicitly requested with
``--historical v1``. Its report says ``historical_replay_only`` and its verdict token is
``HISTORICAL_BINDING_VERIFIED``, never the current-law ``CANONICAL_BINDING_VERIFIED``. A
blocked current verification never falls back to V1.

A V2 request also names the producer's ``bundle.lock.json``. The verifier requires it to
describe the exact files under verification and to carry the admission lock's compiler
revision, authority revision and profile digests. That revision is whatever the producer run
recorded (``revision_basis``, reported back): equality with the lock is not an attestation that
the canonical compiler at that revision produced the bytes.

Exit codes: 0 verified (the report names the generation), 2 ``CANONICAL_BINDING_BLOCKED``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

GENERATIONS: dict[str, dict[str, object]] = {
    "v2": {
        "profile": "l9.projection/strategic-planner-value@2",
        "composition": "l9.compose/strategic-planner-value@2",
        "release": "v3.55.0",
        "adr": "ADR-046",
        "lock_schema": "l9.planner-strategic-value-admission-lock/v2",
        "manifest_schema": "l9.planner-strategic-value-binding-request/v2",
        "lock_rel": "references/strategic-value-admission-lock.v2.json",
        # Lock fields this generation reads beyond the common ones, and whether a request
        # must name the producer's bundle lock.
        "lock_sha_fields": ("producer_compiler_revision",),
        "lock_digest_fields": ("projection_profile_digest",),
        "bundle_lock": True,
    },
    "v1": {
        "profile": "l9.projection/strategic-planner-value@1",
        "composition": "l9.compose/strategic-planner-value@1",
        "release": "v3.32.0",
        "adr": "ADR-029",
        "lock_schema": "l9.planner-strategic-value-admission-lock/v1",
        "manifest_schema": "l9.planner-strategic-value-binding-request/v1",
        "lock_rel": "references/strategic-value-admission-lock.json",
        "lock_sha_fields": (),
        "lock_digest_fields": (),
        "bundle_lock": False,
    },
}
# The one switch: exactly this generation is current law, every other is historical replay.
CURRENT_GENERATION = "v2"
HISTORICAL_GENERATIONS = tuple(g for g in GENERATIONS if g != CURRENT_GENERATION)
for _name, _spec in GENERATIONS.items():
    _spec["law_status"] = "current" if _name == CURRENT_GENERATION else "historical_replay_only"
PROFILE = str(GENERATIONS[CURRENT_GENERATION]["profile"])
COMPOSITION = str(GENERATIONS[CURRENT_GENERATION]["composition"])
MODEL = "l9.strategic.value@1"
CONTRACT = "l9.contract/strategic-value-assessment@1"
SOURCE_CLASSES = frozenset(
    {"strategic_value_model", "vocabulary", "invariants", "contracts", "authority_model"}
)
ADMITTED_INVARIANTS = frozenset({"L9-SV-001", "L9-SV-002"})
REPO = "Quantum-L9/.github"
MANIFEST_SCHEMA = str(GENERATIONS[CURRENT_GENERATION]["manifest_schema"])
LOCK_REL = str(GENERATIONS[CURRENT_GENERATION]["lock_rel"])
BUNDLE_LOCK_SCHEMA = "l9.projection-bundle/v1"
PRODUCER = "l9-semantic-compiler"
VERIFIED_CURRENT = "CANONICAL_BINDING_VERIFIED"
VERIFIED_HISTORICAL = "HISTORICAL_BINDING_VERIFIED"
SYNTHETIC = "SYNTHETIC_ADAPTER_TEST_ONLY"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
_SHA = re.compile(r"[0-9a-f]{40}")


class BindingBlocked(Exception):
    pass


def need(ok: bool, reason: str) -> None:
    if not ok:
        raise BindingBlocked(reason)


def parse_json(path: Path) -> dict:
    try:
        o = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise BindingBlocked(f"READ_OR_PARSE_FAILED: {path}: {e}") from e
    need(isinstance(o, dict), f"EXPECTED_JSON_OBJECT: {path}")
    return o


def generation_spec(generation: str) -> dict[str, object]:
    need(generation in GENERATIONS, f"UNKNOWN_SV_GENERATION: {generation}")
    return GENERATIONS[generation]


def read_lock(path: Path | None = None, generation: str = CURRENT_GENERATION) -> dict:
    """The admission lock of *generation*, or a named refusal. Never a ``KeyError``."""
    spec = generation_spec(generation)
    p = path or Path(__file__).resolve().parents[1] / str(spec["lock_rel"])
    lock = parse_json(p)
    try:
        return _checked_lock(lock, spec)
    except BindingBlocked:
        raise
    except (AttributeError, KeyError, TypeError) as e:
        raise BindingBlocked(f"ADMISSION_LOCK_MALFORMED: {type(e).__name__}: {e}") from e


def _checked_lock(lock: dict, spec: dict[str, object]) -> dict:
    need(lock.get("schema") == spec["lock_schema"], "ADMISSION_LOCK_SCHEMA_MISMATCH")
    need(
        lock.get("repository") == REPO and lock.get("release") == spec["release"],
        "ADMISSION_LOCK_IDENTITY_MISMATCH",
    )
    need(
        lock.get("model") == MODEL and lock.get("contract") == CONTRACT,
        "ADMISSION_LOCK_MODEL_CONTRACT_MISMATCH",
    )
    need(
        lock.get("projection_profile") == spec["profile"]
        and lock.get("composition_profile") == spec["composition"],
        "ADMISSION_LOCK_PROFILE_MISMATCH",
    )
    # A lock that does not say where its producer digests come from, or says they are still
    # pending, is not a lock: it blocks rather than verifying anything.
    status = lock.get("status")
    need(isinstance(status, str) and bool(status.strip()), "ADMISSION_LOCK_STATUS_MISSING")
    need(not str(status).startswith("pending"), "ADMISSION_LOCK_PRODUCER_DIGESTS_UNRECORDED")
    need(
        frozenset(lock.get("new_global_invariants", [])) == ADMITTED_INVARIANTS,
        "ADMISSION_LOCK_EXPECTS_NONADMITTED_SV_LAWS",
    )
    need(
        set(lock.get("required_source_classes", [])) == SOURCE_CLASSES,
        "ADMISSION_LOCK_MISSING_SOURCE_CLASSES",
    )
    digests = lock.get("producer_projection_digests")
    need(
        isinstance(digests, dict) and set(digests) == SOURCE_CLASSES,
        "ADMISSION_LOCK_DIGEST_COVERAGE",
    )
    digest_fields = (
        "producer_composition_digest",
        "composition_profile_digest",
        *_names(spec["lock_digest_fields"]),
    )
    sha_fields = ("admission_revision", *_names(spec["lock_sha_fields"]))
    for field in (*digest_fields, *sha_fields):
        need(
            isinstance(lock.get(field), str) and bool(lock[field]),
            f"ADMISSION_LOCK_FIELD_MISSING: {field}",
        )
    need(
        all(
            isinstance(h, str) and _DIGEST.fullmatch(h)
            for h in [*lock["producer_projection_digests"].values()]
            + [lock[f] for f in digest_fields]
        ),
        "ADMISSION_LOCK_DIGEST_FORMAT",
    )
    for field in sha_fields:
        need(bool(_SHA.fullmatch(lock[field])), f"ADMISSION_LOCK_REVISION_FORMAT: {field}")
    return lock


def _names(value: object) -> tuple[str, ...]:
    return tuple(str(v) for v in value) if isinstance(value, (list, tuple)) else ()


def _bytes_digest(path: Path) -> str:
    try:
        return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as e:
        raise BindingBlocked(f"READ_OR_PARSE_FAILED: {path}: {e}") from e


def check_bundle_lock(
    manifest: dict, manifest_path: Path, lock: dict, spec: dict[str, object], entries: dict
) -> dict:
    """The producer's bundle lock describes exactly the files under verification.

    Binds the admission lock's compiler revision, authority revision and profile digests to the
    artifact bytes the request names. It proves agreement between two records, not that the
    named compiler produced the bytes: the returned ``revision_basis`` says what the producer
    run itself recorded.
    """
    rel = manifest.get("bundle_lock_path")
    need(
        isinstance(rel, str) and bool(rel.strip()) and not str(rel).startswith("REPLACE"),
        "MISSING_BUNDLE_LOCK_PATH",
    )
    base = manifest_path.parent
    bundle = parse_json((base / str(rel)).resolve())
    need(bundle.get("schema") == BUNDLE_LOCK_SCHEMA, "BUNDLE_LOCK_SCHEMA_MISMATCH")
    need(
        bundle.get("authority") == {"repository": REPO, "revision": lock["admission_revision"]},
        "BUNDLE_LOCK_AUTHORITY_MISMATCH",
    )
    need(
        bundle.get("projection_profile")
        == {"ref": spec["profile"], "digest": lock["projection_profile_digest"]},
        "BUNDLE_LOCK_PROJECTION_PROFILE_MISMATCH",
    )
    need(
        bundle.get("composition_profile")
        == {"ref": spec["composition"], "digest": lock["composition_profile_digest"]},
        "BUNDLE_LOCK_COMPOSITION_PROFILE_MISMATCH",
    )
    producer = bundle.get("producer")
    if not (isinstance(producer, dict) and producer.get("compiler") == PRODUCER):
        raise BindingBlocked("BUNDLE_LOCK_UNEXPECTED_PRODUCER")
    need(
        producer.get("revision") == lock["producer_compiler_revision"],
        "BUNDLE_LOCK_COMPILER_REVISION_DIFFERS_FROM_ADMISSION_LOCK",
    )
    components = bundle.get("components")
    if not (isinstance(components, list) and all(isinstance(c, dict) for c in components)):
        raise BindingBlocked("BUNDLE_LOCK_COMPONENTS_MALFORMED")
    by_class = {c.get("source_class"): c for c in components}
    need(
        len(components) == len(SOURCE_CLASSES) and set(by_class) == SOURCE_CLASSES,
        "BUNDLE_LOCK_COMPONENT_COVERAGE",
    )
    for cls in sorted(SOURCE_CLASSES):
        component = by_class[cls]
        need(
            component.get("projection_digest") == lock["producer_projection_digests"][cls],
            f"{cls}: BUNDLE_LOCK_PROJECTION_DIGEST_MISMATCH",
        )
        need(
            component.get("sha256")
            == _bytes_digest((base / entries[cls]["artifact_path"]).resolve()),
            f"{cls}: BUNDLE_LOCK_ARTIFACT_BYTES_MISMATCH",
        )
    composed = bundle.get("composed")
    if not isinstance(composed, dict):
        raise BindingBlocked("BUNDLE_LOCK_COMPOSED_MISSING")
    need(
        composed.get("composition_digest") == lock["producer_composition_digest"]
        and composed.get("sha256")
        == _bytes_digest((base / manifest["composition_artifact_path"]).resolve()),
        "BUNDLE_LOCK_COMPOSED_MISMATCH",
    )
    return {
        "compiler": PRODUCER,
        "revision": producer["revision"],
        "version": producer.get("version"),
        "revision_basis": producer.get("revision_basis"),
    }


def source_set(manifest: dict, manifest_schema: str = MANIFEST_SCHEMA) -> dict[str, dict]:
    need(manifest.get("schema") == manifest_schema, "BINDING_REQUEST_SCHEMA_MISMATCH")
    projections = manifest.get("projections")
    if not (isinstance(projections, list) and len(projections) == 5):
        raise BindingBlocked("FIVE_SOURCE_PROJECTIONS_REQUIRED")
    out: dict[str, dict] = {}
    for item in projections:
        need(isinstance(item, dict), "PROJECTION_ENTRY_INVALID")
        cls = item.get("source_class")
        need(
            isinstance(cls, str) and cls in SOURCE_CLASSES and (cls not in out),
            "UNEXPECTED_OR_DUPLICATE_SOURCE_CLASS",
        )
        for f in ("artifact_path", "receipt_path"):
            need(
                isinstance(item.get(f), str)
                and item[f].strip()
                and (not item[f].startswith("REPLACE")),
                f"MISSING_{f.upper()}: {cls}",
            )
        out[cls] = item
    need(set(out) == SOURCE_CLASSES, "EXACT_FIVE_SOURCE_COVERAGE_REQUIRED")
    for f in ("composition_artifact_path", "composition_receipt_path"):
        need(
            isinstance(manifest.get(f), str)
            and manifest[f].strip()
            and (not manifest[f].startswith("REPLACE")),
            f"MISSING_{f.upper()}",
        )
    return out


def _status_pass(artifact: dict, receipt: dict, role: str) -> None:
    need(receipt.get("result") == "pass", f"{role}: NOT_A_PASS_RECEIPT")
    basis = receipt.get("verification_basis")
    need(
        isinstance(basis, dict)
        and basis.get("coverage") == "complete"
        and (not basis.get("unresolved_criteria")),
        f"{role}: UNRESOLVED_PRODUCER_VERIFICATION",
    )
    need(
        receipt.get("producer_identity", {}).get("compiler") == "l9-semantic-compiler",
        f"{role}: UNEXPECTED_PRODUCER",
    )


def _same_producer(receipt: dict, producer: dict | None, role: str) -> None:
    """A receipt names the compiler version the bundle lock records (current generation)."""
    if producer is None:
        return
    need(
        receipt.get("producer_identity", {}).get("version") == producer["version"],
        f"{role}: RECEIPT_PRODUCER_VERSION_DIFFERS_FROM_BUNDLE_LOCK",
    )


def verdict_token(spec: dict[str, object], *, synthetic: bool) -> str:
    """Current law and historical replay never share a verdict token."""
    if synthetic:
        return SYNTHETIC
    return VERIFIED_CURRENT if spec["law_status"] == "current" else VERIFIED_HISTORICAL


def _load_compiler():
    try:
        from l9_semantic_compiler.engine.registry import CanonicalAuthority
        from l9_semantic_compiler.passes.projection import (
            verify_composed_projection,
            verify_composed_receipt,
            verify_projection_artifact,
            verify_projection_receipt,
        )

        return (
            CanonicalAuthority,
            verify_projection_artifact,
            verify_projection_receipt,
            verify_composed_projection,
            verify_composed_receipt,
        )
    except ImportError as e:
        raise BindingBlocked(
            "CANONICAL_COMPILER_UNAVAILABLE: install the admitted compatible "
            "l9-semantic-compiler-engine; " + str(e)
        ) from e


def verify_binding(
    authority_root: Path,
    manifest_path: Path,
    *,
    engine=None,
    lock_path: Path | None = None,
    generation: str = CURRENT_GENERATION,
) -> dict:
    """Only the compiler engine can grant canonical replay; synthetic engines are not proof.

    ``generation`` selects the admitted profile pair. Only the current generation is current
    law; any other is historical replay, and a blocked current run never retries it.
    """
    spec = generation_spec(generation)
    profile_ref = str(spec["profile"])
    composition_ref = str(spec["composition"])
    lock = read_lock(lock_path, generation)
    m = parse_json(manifest_path)
    need(
        m.get("authority_revision") == lock["admission_revision"],
        "AUTHORITY_REVISION_NOT_ADMITTED_RELEASE",
    )
    entries = source_set(m, str(spec["manifest_schema"]))
    producer = (
        check_bundle_lock(m, manifest_path, lock, spec, entries) if spec["bundle_lock"] else None
    )
    canon_cls, verify_projection, verify_receipt, verify_composition, verify_composed_receipt = (
        engine or _load_compiler()
    )
    try:
        authority = canon_cls(authority_root, m["authority_revision"], repository=REPO)
        profile = authority.resolve_profile(profile_ref)
        source_defs = profile.record["sources"]
        need(set(source_defs) == SOURCE_CLASSES, "CANONICAL_PROFILE_SOURCE_COVERAGE_DRIFT")
        if "projection_profile_digest" in _names(spec["lock_digest_fields"]):
            need(
                profile.digest == lock["projection_profile_digest"],
                "PROJECTION_PROFILE_DIGEST_DRIFT",
            )
        cm = authority.resolve_profile(composition_ref)
        need(
            cm.record.get("composes", {}).get("projection_profile") == profile_ref,
            "CANONICAL_COMPOSITION_PROFILE_WRONG_INPUT",
        )
        need(cm.digest == lock["composition_profile_digest"], "COMPOSITION_PROFILE_DIGEST_DRIFT")
        need(
            set(cm.record.get("required_provenance", []))
            == {
                "source_projection_refs",
                "source_projection_digests",
                "composition_profile_ref",
                "composition_profile_digest",
            },
            "CANONICAL_REQUIRED_PROVENANCE_DRIFT",
        )
        source_model = authority.load("semantics/strategic_value_model.yaml").document
        need(
            source_model.get("artifact_id") == MODEL and source_model.get("canonical") is True,
            "ADMITTED_MODEL_MISSING",
        )
        sv_invariants = {
            i
            for i in source_model.get("governed_by", {}).get("invariants", [])
            if isinstance(i, str) and i.startswith("L9-SV-")
        }
        need(sv_invariants == ADMITTED_INVARIANTS, "RETIRED_CANDIDATE_LAW_CREEP")
        need(
            source_model.get("identity", {}).get("assessment_contract_ref") == CONTRACT,
            "MODEL_ASSESSMENT_CONTRACT_DRIFT",
        )
        need(
            source_model.get("assessment_applicability", {}).get("claim_gate")
            == (
                "applies_only_to_assessments_asserting_objective_relative_"
                "quantitative_strategic_value"
            ),
            "ASSESSMENT_APPLICABILITY_DRIFT",
        )
        artifacts: list[dict] = []
        for cls in sorted(SOURCE_CLASSES):
            entry = entries[cls]
            src = authority.resolve_source(profile.catalog, cls)
            artifact = parse_json((manifest_path.parent / entry["artifact_path"]).resolve())
            receipt = parse_json((manifest_path.parent / entry["receipt_path"]).resolve())
            need(artifact.get("source_ref") == src.ref, f"{cls}: SOURCE_IDENTITY_MISMATCH")
            need(
                artifact.get("projection_profile_ref") == profile_ref
                and artifact.get("projection_profile_digest") == profile.digest,
                f"{cls}: WRONG_PROFILE_OR_DIGEST",
            )
            need(
                artifact.get("projection_digest") == lock["producer_projection_digests"][cls],
                f"{cls}: DIFFERS_FROM_ADMITTED_PRODUCER_DIGEST",
            )
            need(
                receipt.get("governing_coordinates", {}).get("revision")
                == lock["admission_revision"]
                and receipt.get("governing_coordinates", {}).get("repository") == REPO,
                f"{cls}: RECEIPT_GOVERNING_COORDINATES_MISMATCH",
            )
            _status_pass(artifact, receipt, cls)
            _same_producer(receipt, producer, cls)
            result = verify_projection(authority, artifact)
            need(
                result.get("result") in (None, "pass") and (not result.get("unresolved_criteria")),
                f"{cls}: PROJECTION_REPLAY_UNRESOLVED",
            )
            rec = verify_receipt(authority, artifact, receipt)
            need(rec.get("status") == "pass", f"{cls}: RECEIPT_REPLAY_FAILED")
            artifacts.append(artifact)
        composed = parse_json((manifest_path.parent / m["composition_artifact_path"]).resolve())
        receipt = parse_json((manifest_path.parent / m["composition_receipt_path"]).resolve())
        need(
            composed.get("composition_profile", {}).get("ref") == composition_ref
            and composed.get("composition_profile", {}).get("digest") == cm.digest,
            "COMPOSITION_PROFILE_BINDING_MISMATCH",
        )
        need(
            composed.get("composition_digest") == lock["producer_composition_digest"],
            "COMPOSITION_DIFFERS_FROM_ADMITTED_PRODUCER_DIGEST",
        )
        expected = {f"{profile_ref}#{c['source_ref']}": c["projection_digest"] for c in artifacts}
        comp_items = composed.get("components")
        if not (isinstance(comp_items, list) and len(comp_items) == 5):
            raise BindingBlocked("COMPOSITION_EXACT_FIVE_COMPONENTS_REQUIRED")
        observed = {
            c.get("projection_ref"): c.get("projection_digest")
            for c in comp_items
            if isinstance(c, dict)
        }
        need(
            len(observed) == 5 and observed == expected,
            "COMPOSITION_COMPONENT_COVERAGE_OR_DIGEST_MISMATCH",
        )
        payload = composed.get("payload")
        need(
            isinstance(payload, dict) and set(payload) == SOURCE_CLASSES,
            "COMPOSITION_NAMESPACED_PAYLOAD_COVERAGE_MISMATCH",
        )
        _status_pass(composed, receipt, "composition")
        _same_producer(receipt, producer, "composition")
        need(
            receipt.get("governing_coordinates", {}).get("revision") == lock["admission_revision"],
            "COMPOSITION_RECEIPT_GOVERNING_REVISION_MISMATCH",
        )
        report = verify_composition(authority, composed, artifacts)
        need(
            report.get("result") in (None, "pass") and (not report.get("unresolved_criteria")),
            "COMPOSITION_REPLAY_UNRESOLVED",
        )
        rec = verify_composed_receipt(authority, composed, artifacts, receipt)
        need(rec.get("status") == "pass", "COMPOSITION_RECEIPT_REPLAY_FAILED")
    except BindingBlocked:
        raise
    except Exception as e:
        raise BindingBlocked(
            f"CANONICAL_ENGINE_REFUTED_OR_COULD_NOT_VERIFY: {type(e).__name__}: {e}"
        ) from e
    report = {
        "status": verdict_token(spec, synthetic=engine is not None),
        "repository": REPO,
        "generation": generation,
        "law_status": spec["law_status"],
        "admission_release": lock["release"],
        "admission_revision": lock["admission_revision"],
        "projection_profile": profile_ref,
        "composition_profile": composition_ref,
        "source_projection_count": 5,
        "projection_receipts_pass": 5,
        "composition_receipt_pass": 1,
        "composition_digest": composed["composition_digest"],
        "authority_effect": "none",
        "numerical_model_verified": False,
    }
    if producer is not None:
        # What the lock and the producer run say about themselves, carried with the verdict so
        # a reader cannot take it for more than it is.
        report["producer"] = producer
        report["admission_lock_status"] = lock["status"]
        report["admission_lock_limitations"] = list(lock.get("limitations") or [])
    return report


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--authority-root",
        type=Path,
        required=True,
        help="Git checkout containing exact admitted .github objects",
    )
    p.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="Paths of real five projection+receipt pairs and composed artifact+receipt",
    )
    p.add_argument(
        "--historical",
        choices=HISTORICAL_GENERATIONS,
        default=None,
        help="Replay a historical generation; its verdict is HISTORICAL_BINDING_VERIFIED",
    )
    ns = p.parse_args(argv)
    try:
        result = verify_binding(
            ns.authority_root,
            ns.manifest.resolve(),
            generation=ns.historical or CURRENT_GENERATION,
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except BindingBlocked as e:
        print(json.dumps({"status": "CANONICAL_BINDING_BLOCKED", "reason": str(e)}, indent=2))
        return 2


if __name__ == "__main__":
    sys.exit(main())
