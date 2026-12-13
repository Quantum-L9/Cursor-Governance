#!/usr/bin/env python3
"""Validate the Cursor-Governance consumer mirror of organization policy.

Quantum-L9/.github authors that policy. This checker accepts the local
mirror only when canonical is false and canonical_source pins the candidate
commit. A missing signature stays UNKNOWN and is not treated as verified.
It does not claim that GitHub rulesets or required checks are deployed.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "PyYAML is required. Install repository development dependencies "
        "or run in the repository CI environment."
    ) from exc

ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = ROOT / "ORG_INVARIANTS.yaml"
ASSERTIONS_PATH = ROOT / "governance" / "ASSERTION_TYPES.yaml"
SCHEMA_PATH = ROOT / "schemas" / "org-invariants.schema.json"
# A non-governing snapshot of the upstream release schema. It is checked for
# shape and identity only; no release record is ever validated against it.
RELEASE_SCHEMA_PATH = ROOT / "releases" / "POLICY_RELEASE.schema.yaml"

INVARIANT_ID = re.compile(r"^L9-ORG-[0-9]{3}$")
CONTROL_ID = re.compile(r"^L9-CTRL-[0-9]{3}$")
ASSERTION_TYPE = re.compile(r"^[a-z][a-z0-9_]*$")
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
CONSUMER_SOURCE_REPOSITORY = "Quantum-L9/.github"
CONSUMER_SOURCE_PATH = "policies/ORG_INVARIANTS.yaml"
CONSUMER_SOURCE_REVISION = "ec3f5c6734530a3a90438a80827ebd8edd876734"
CONSUMER_PAYLOAD_SHA256 = "fdb3a6d45af46f237470671b57873557301f1261679d67c352cda5a81661b59c"
# Consumer-mirror identities (CG-ARC-01 ARC-G, D5). Quantum-L9/.github owns
# the canonical grammars; these local copies are derived artifacts and must
# carry an identity distinct from the upstream one, so one identifier never
# names two grammars.
CONSUMER_IDENTITY_NAMESPACE = (
    "https://quantum-l9.github.io/schemas/cursor-governance/consumer-mirror/"
)
CONSUMER_POLICY_SCHEMA_ID = CONSUMER_IDENTITY_NAMESPACE + "org-invariants.schema.json"
CONSUMER_RELEASE_SCHEMA_ID = CONSUMER_IDENTITY_NAMESPACE + "org-policy-release.schema.json"
CONSUMER_ASSERTION_REGISTRY_ID = "cursor-governance.consumer-mirror.org-invariant-assertions"
DERIVED_UPSTREAM_PATHS = {
    "policy_schema": "policies/org-invariants.schema.json",
    "release_schema": "policies/POLICY_RELEASE.schema.yaml",
    "assertion_registry": "policies/ASSERTION_TYPES.yaml",
}
# sha256 of the upstream bytes at CONSUMER_SOURCE_REVISION. A derived header
# must bind these exact digests; a format-valid but different digest fails.
DERIVED_UPSTREAM_SHA256 = {
    "policy_schema": "ba69d5712d893dce7b43229e88a2656465949c3bbbb01ab6a45f12e0f6ca5832",
    "release_schema": "35bc73b7020e81d4cb1aee101d48e39748f270896d43d00a2fefd4065decbd2a",
    "assertion_registry": "c9fe11f8886ba5851e6497131f8984d4628008d780bfa2f77529ec759566aa93",
}
# The canonical release schema that governs every release record, which the
# local snapshot must name (Quantum-L9/.github policies/POLICY_RELEASE.schema.yaml).
GOVERNING_RELEASE_SCHEMA_REVISION = "aa10386465ed4945be11b1ce4c37678c8219fd39"
GOVERNING_RELEASE_SCHEMA_SHA256 = "6256b1f82710c0b48220a18b4f1346b263576dfb51c7991dcdda6be7d8b11094"

ALLOWED_SEVERITIES = {"critical", "high", "medium", "low"}
ALLOWED_POLICY_STATES = {"proposed", "active", "deprecated", "retired"}
ALLOWED_IMPLEMENTATION_STATES = {
    "absent",
    "planned",
    "implemented",
    "verified",
    "degraded",
    "disabled",
}
ALLOWED_ENFORCEMENT_STATES = {
    "unenforced",
    "advisory",
    "blocking",
    "bypassed",
    "indeterminate",
}


class UniqueKeyLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate mapping keys."""


def _construct_mapping(
    loader: UniqueKeyLoader,
    node: yaml.nodes.MappingNode,
    deep: bool = False,
) -> dict[str, Any]:
    mapping: dict[str, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise ValueError(
                f"duplicate YAML mapping key {key!r} at line {key_node.start_mark.line + 1}"
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_mapping,
)


@dataclass(frozen=True)
class Finding:
    code: str
    message: str
    path: str

    def as_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "message": self.message,
            "path": self.path,
        }


def load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.load(handle, Loader=UniqueKeyLoader)


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def require_mapping(value: Any, path: str, findings: list[Finding]) -> dict[str, Any]:
    if not isinstance(value, dict):
        findings.append(Finding("TYPE_MAPPING_REQUIRED", "expected a mapping", path))
        return {}
    return value


def require_list(value: Any, path: str, findings: list[Finding]) -> list[Any]:
    if not isinstance(value, list):
        findings.append(Finding("TYPE_LIST_REQUIRED", "expected a list", path))
        return []
    return value


def duplicate_values(values: list[str]) -> list[str]:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for value in values:
        if value in seen:
            duplicates.add(value)
        seen.add(value)
    return sorted(duplicates)


def validate_derived_header(header: Any, kind: str, location: str, findings: list[Finding]) -> None:
    """A local copy of an upstream grammar must name its upstream source exactly."""
    if not isinstance(header, dict):
        findings.append(
            Finding(
                "DERIVED_HEADER_MISSING",
                "derived artifact must name its upstream repository, path, revision and sha256",
                location,
            )
        )
        return
    expected = {
        "upstream_repository": CONSUMER_SOURCE_REPOSITORY,
        "upstream_path": DERIVED_UPSTREAM_PATHS[kind],
        "upstream_revision": CONSUMER_SOURCE_REVISION,
    }
    for key, value in expected.items():
        if header.get(key) != value:
            findings.append(
                Finding(
                    "DERIVED_HEADER_INVALID",
                    f"derived artifact {key} must be {value}",
                    f"{location}.{key}",
                )
            )
    if header.get("upstream_sha256") != DERIVED_UPSTREAM_SHA256[kind]:
        findings.append(
            Finding(
                "DERIVED_HEADER_INVALID",
                f"derived artifact upstream_sha256 must be {DERIVED_UPSTREAM_SHA256[kind]}",
                f"{location}.upstream_sha256",
            )
        )


def validate_release_snapshot_governance(
    header: Any, location: str, findings: list[Finding]
) -> None:
    """The local release-schema copy must disclaim being the release schema.

    It must declare release_schema: false and name the canonical upstream
    schema that governs, by repository, path, full revision and sha256.
    """
    header_map = header if isinstance(header, dict) else {}
    if header_map.get("release_schema") is not False:
        findings.append(
            Finding(
                "RELEASE_SNAPSHOT_CLAIMS_AUTHORITY",
                "local release-schema copy must declare release_schema: false",
                f"{location}.release_schema",
            )
        )
    governing = header_map.get("governing_schema")
    governing = governing if isinstance(governing, dict) else {}
    checks = (
        ("repository", governing.get("repository") == CONSUMER_SOURCE_REPOSITORY),
        ("path", governing.get("path") == DERIVED_UPSTREAM_PATHS["release_schema"]),
        ("revision", governing.get("revision") == GOVERNING_RELEASE_SCHEMA_REVISION),
        ("sha256", governing.get("sha256") == GOVERNING_RELEASE_SCHEMA_SHA256),
    )
    for key, ok in checks:
        if not ok:
            findings.append(
                Finding(
                    "RELEASE_SNAPSHOT_GOVERNOR_MISSING",
                    "local release-schema copy must name the governing upstream schema "
                    "repository, path, pinned revision and pinned sha256",
                    f"{location}.governing_schema.{key}",
                )
            )


def validate_schema_document(schema: Any, findings: list[Finding]) -> None:
    schema_map = require_mapping(schema, "schema", findings)
    if schema_map.get("$id") != CONSUMER_POLICY_SCHEMA_ID:
        findings.append(
            Finding(
                "SCHEMA_IDENTITY_NOT_CONSUMER",
                f"consumer policy schema $id must be {CONSUMER_POLICY_SCHEMA_ID}",
                "schemas/org-invariants.schema.json.$id",
            )
        )
    validate_derived_header(
        schema_map.get("x-l9-derived-artifact"),
        "policy_schema",
        "schemas/org-invariants.schema.json.x-l9-derived-artifact",
        findings,
    )
    if schema_map.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
        findings.append(
            Finding(
                "SCHEMA_DRAFT_INVALID",
                "policy schema must declare JSON Schema draft 2020-12",
                "schemas/org-invariants.schema.json.$schema",
            )
        )
    if schema_map.get("additionalProperties") is not False:
        findings.append(
            Finding(
                "SCHEMA_TOP_LEVEL_OPEN",
                "top-level policy schema must reject unknown fields",
                "schemas/org-invariants.schema.json.additionalProperties",
            )
        )


def assertion_versions(registry: Any, findings: list[Finding]) -> set[tuple[str, int]]:
    registry_map = require_mapping(registry, "assertion_registry", findings)
    metadata = registry_map.get("metadata")
    metadata = metadata if isinstance(metadata, dict) else {}
    if metadata.get("registry_id") != CONSUMER_ASSERTION_REGISTRY_ID:
        findings.append(
            Finding(
                "ASSERTION_REGISTRY_IDENTITY_NOT_CONSUMER",
                f"consumer assertion registry_id must be {CONSUMER_ASSERTION_REGISTRY_ID}",
                "assertion_registry.metadata.registry_id",
            )
        )
    validate_derived_header(
        metadata.get("derived_artifact"),
        "assertion_registry",
        "assertion_registry.metadata.derived_artifact",
        findings,
    )
    entries = require_list(
        registry_map.get("assertion_types"),
        "assertion_registry.assertion_types",
        findings,
    )

    resolved: set[tuple[str, int]] = set()
    for index, raw_entry in enumerate(entries):
        path = f"assertion_registry.assertion_types[{index}]"
        entry = require_mapping(raw_entry, path, findings)
        assertion_type = entry.get("type")
        version = entry.get("version")
        if not isinstance(assertion_type, str) or not ASSERTION_TYPE.fullmatch(assertion_type):
            findings.append(
                Finding(
                    "ASSERTION_TYPE_INVALID",
                    "assertion type must match ^[a-z][a-z0-9_]*$",
                    f"{path}.type",
                )
            )
            continue
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            findings.append(
                Finding(
                    "ASSERTION_VERSION_INVALID",
                    "assertion version must be a positive integer",
                    f"{path}.version",
                )
            )
            continue
        key = (assertion_type, version)
        if key in resolved:
            findings.append(
                Finding(
                    "ASSERTION_DUPLICATE",
                    f"duplicate assertion registration {assertion_type}@{version}",
                    path,
                )
            )
        resolved.add(key)
        for required_field in (
            "purpose",
            "required_inputs",
            "normalization",
            "pass_condition",
            "fail_condition",
            "unknown_condition",
            "fail_behavior",
            "compatibility_rules",
        ):
            if required_field not in entry:
                findings.append(
                    Finding(
                        "ASSERTION_FIELD_MISSING",
                        f"missing required assertion field {required_field}",
                        path,
                    )
                )
    return resolved


def _registered_assertion(
    assertion_type: Any,
    assertion_version: Any,
    registered_assertions: set[tuple[str, int]],
) -> bool:
    return (
        isinstance(assertion_type, str)
        and isinstance(assertion_version, int)
        and not isinstance(assertion_version, bool)
        and (assertion_type, assertion_version) in registered_assertions
    )


def _verifier_evidence_matches(
    source_map: dict[str, Any],
    revision_text: str,
    verifier_evidence: Any,
) -> bool:
    """Accept a verified claim only from independent verifier evidence."""
    if not isinstance(verifier_evidence, dict):
        return False
    return (
        verifier_evidence.get("verification_result") == "verified"
        and verifier_evidence.get("signature_status") == "VERIFIED"
        and verifier_evidence.get("admission") is True
        and verifier_evidence.get("revision") == revision_text
        and verifier_evidence.get("payload_sha256") == source_map.get("payload_sha256")
        and source_map.get("admission") is True
    )


def validate_consumer_source(
    source: Any,
    findings: list[Finding],
    verifier_evidence: Any = None,
) -> None:
    """Require an immutable pin of the .github policy source.

    Until a verified release exists, the candidate head and UNKNOWN signature
    stay required. A verified claim is accepted only when independent verifier
    evidence establishes signature status, admission, payload digest, and the
    admitted revision. Self-declared fields on the candidate document are not
    that evidence. An unverified claim still fails.
    """
    source_map = require_mapping(source, "policy.metadata.canonical_source", findings)
    path = "policy.metadata.canonical_source"
    if source_map.get("repository") != CONSUMER_SOURCE_REPOSITORY:
        findings.append(
            Finding(
                "CANONICAL_SOURCE_MISMATCH",
                f"canonical source repository must be {CONSUMER_SOURCE_REPOSITORY}",
                f"{path}.repository",
            )
        )
    if source_map.get("path") != CONSUMER_SOURCE_PATH:
        findings.append(
            Finding(
                "CANONICAL_SOURCE_MISMATCH",
                f"canonical source path must be {CONSUMER_SOURCE_PATH}",
                f"{path}.path",
            )
        )
    revision = source_map.get("revision")
    revision_text = revision if isinstance(revision, str) else ""
    signature_status = source_map.get("signature_status", "UNKNOWN")
    verified_claim = signature_status == "VERIFIED"
    evidence_matches = verified_claim and _verifier_evidence_matches(
        source_map, revision_text, verifier_evidence
    )
    admitted_revision = (
        verifier_evidence.get("revision")
        if evidence_matches and isinstance(verifier_evidence, dict)
        else CONSUMER_SOURCE_REVISION
    )
    if not FULL_SHA.fullmatch(revision_text):
        findings.append(
            Finding(
                "CANONICAL_REF_MUTABLE",
                "canonical source revision must be a full 40-character lowercase commit SHA",
                f"{path}.revision",
            )
        )
    elif revision_text != admitted_revision:
        findings.append(
            Finding(
                "CANONICAL_SOURCE_MISMATCH",
                "canonical source revision is not the pinned candidate head",
                f"{path}.revision",
            )
        )
    branch = source_map.get("branch")
    if isinstance(branch, str) and branch:
        findings.append(
            Finding(
                "CANONICAL_REF_MUTABLE",
                "canonical source must pin a commit revision and must not use a branch ref",
                f"{path}.branch",
            )
        )
    digest = source_map.get("payload_sha256")
    digest_text = digest if isinstance(digest, str) else ""
    if not SHA256.fullmatch(digest_text):
        findings.append(
            Finding(
                "CANONICAL_PAYLOAD_MISMATCH",
                "canonical source payload_sha256 must be a SHA-256 digest",
                f"{path}.payload_sha256",
            )
        )
    elif not verified_claim and digest_text != CONSUMER_PAYLOAD_SHA256:
        findings.append(
            Finding(
                "CANONICAL_PAYLOAD_MISMATCH",
                "canonical source payload_sha256 must be the pinned candidate digest",
                f"{path}.payload_sha256",
            )
        )
    elif verified_claim and digest_text != CONSUMER_PAYLOAD_SHA256:
        findings.append(
            Finding(
                "CANONICAL_PAYLOAD_MISMATCH",
                "verified payload_sha256 must match the admitted policy digest",
                f"{path}.payload_sha256",
            )
        )
    if verified_claim:
        if not evidence_matches:
            findings.append(
                Finding(
                    "SIGNATURE_STATUS_UNVERIFIED",
                    "a verified signature requires matching independent verifier evidence",
                    f"{path}.signature_status",
                )
            )
        return
    if signature_status != "UNKNOWN":
        findings.append(
            Finding(
                "SIGNATURE_STATUS_UNVERIFIED",
                "a missing signature stays UNKNOWN and is not verified",
                f"{path}.signature_status",
            )
        )
    if source_map.get("admission") is True:
        findings.append(
            Finding(
                "SIGNATURE_STATUS_UNVERIFIED",
                "admission cannot be claimed before verification succeeds",
                f"{path}.admission",
            )
        )


def validate_policy(
    policy: Any,
    registered_assertions: set[tuple[str, int]],
    findings: list[Finding],
) -> None:
    policy_map = require_mapping(policy, "policy", findings)

    required_top_level = {
        "l9_schema",
        "artifact_type",
        "status",
        "canonical",
        "metadata",
        "invariants",
    }
    for field in sorted(required_top_level - set(policy_map)):
        findings.append(
            Finding(
                "POLICY_FIELD_MISSING",
                f"missing required top-level field {field}",
                f"policy.{field}",
            )
        )
    if policy_map.get("artifact_type") != "governance_policy":
        findings.append(
            Finding(
                "POLICY_ARTIFACT_TYPE_INVALID",
                "artifact_type must be governance_policy",
                "policy.artifact_type",
            )
        )
    if policy_map.get("canonical") is not False:
        findings.append(
            Finding(
                "POLICY_CONSUMER_CANONICAL",
                "consumer mirror must declare canonical: false",
                "policy.canonical",
            )
        )
    status = policy_map.get("status")
    if status not in ALLOWED_POLICY_STATES:
        findings.append(
            Finding(
                "POLICY_STATUS_INVALID",
                f"status must be one of {sorted(ALLOWED_POLICY_STATES)}",
                "policy.status",
            )
        )
    metadata = require_mapping(policy_map.get("metadata"), "policy.metadata", findings)
    if not metadata.get("policy_id"):
        findings.append(
            Finding(
                "POLICY_ID_MISSING",
                "metadata.policy_id is required",
                "policy.metadata.policy_id",
            )
        )
    if not metadata.get("policy_version"):
        findings.append(
            Finding(
                "POLICY_VERSION_MISSING",
                "metadata.policy_version is required",
                "policy.metadata.policy_version",
            )
        )
    validate_consumer_source(metadata.get("canonical_source"), findings)
    invariants = require_list(
        policy_map.get("invariants"),
        "policy.invariants",
        findings,
    )
    invariant_ids: list[str] = []
    referenced_assertions: list[tuple[str, int, str]] = []
    for index, raw_invariant in enumerate(invariants):
        path = f"policy.invariants[{index}]"
        invariant = require_mapping(raw_invariant, path, findings)
        invariant_id = invariant.get("id")
        if not isinstance(invariant_id, str) or not INVARIANT_ID.fullmatch(invariant_id):
            findings.append(
                Finding(
                    "INVARIANT_ID_INVALID",
                    "invariant id must match ^L9-ORG-[0-9]{3}$",
                    f"{path}.id",
                )
            )
        else:
            invariant_ids.append(invariant_id)
        if not isinstance(invariant.get("title"), str) or not invariant.get("title", "").strip():
            findings.append(
                Finding(
                    "INVARIANT_TITLE_MISSING",
                    "invariant title is required",
                    f"{path}.title",
                )
            )
        severity = invariant.get("severity")
        if severity not in ALLOWED_SEVERITIES:
            findings.append(
                Finding(
                    "INVARIANT_SEVERITY_INVALID",
                    f"severity must be one of {sorted(ALLOWED_SEVERITIES)}",
                    f"{path}.severity",
                )
            )
        policy_state = invariant.get("policy_state", invariant.get("status"))
        if policy_state is not None and policy_state not in ALLOWED_POLICY_STATES:
            findings.append(
                Finding(
                    "INVARIANT_POLICY_STATE_INVALID",
                    f"policy state must be one of {sorted(ALLOWED_POLICY_STATES)}",
                    f"{path}.policy_state",
                )
            )
        if severity == "critical":
            violation = invariant.get("violation")
            if not isinstance(violation, dict):
                findings.append(
                    Finding(
                        "CRITICAL_VIOLATION_MISSING",
                        "critical invariant requires a violation mapping",
                        f"{path}.violation",
                    )
                )
            else:
                if not violation.get("code"):
                    findings.append(
                        Finding(
                            "CRITICAL_VIOLATION_CODE_MISSING",
                            "critical invariant requires violation.code",
                            f"{path}.violation.code",
                        )
                    )
                if not violation.get("action"):
                    findings.append(
                        Finding(
                            "CRITICAL_VIOLATION_ACTION_MISSING",
                            "critical invariant requires violation.action",
                            f"{path}.violation.action",
                        )
                    )
        assertion = invariant.get("assertion")
        if assertion is not None:
            assertion_map = require_mapping(
                assertion,
                f"{path}.assertion",
                findings,
            )
            assertion_type = assertion_map.get("type")
            assertion_version = assertion_map.get("version")
            if not isinstance(assertion_type, str):
                findings.append(
                    Finding(
                        "ASSERTION_REFERENCE_TYPE_MISSING",
                        "assertion.type is required",
                        f"{path}.assertion.type",
                    )
                )
            if (
                not isinstance(assertion_version, int)
                or isinstance(assertion_version, bool)
                or assertion_version < 1
            ):
                findings.append(
                    Finding(
                        "ASSERTION_REFERENCE_VERSION_INVALID",
                        "assertion.version must be a positive integer",
                        f"{path}.assertion.version",
                    )
                )
            if isinstance(assertion_type, str) and isinstance(assertion_version, int):
                referenced_assertions.append((assertion_type, assertion_version, path))
            if severity == "critical" and not _registered_assertion(
                assertion_type,
                assertion_version,
                registered_assertions,
            ):
                findings.append(
                    Finding(
                        "UNKNOWN_CRITICAL_ASSERTION",
                        "unknown critical assertion is rejected",
                        f"{path}.assertion",
                    )
                )
        assurance = invariant.get("assurance")
        if isinstance(assurance, dict):
            enforcement_state = assurance.get("effective_enforcement_state")
            if (
                enforcement_state is not None
                and enforcement_state not in ALLOWED_ENFORCEMENT_STATES
            ):
                findings.append(
                    Finding(
                        "ASSURANCE_ENFORCEMENT_STATE_INVALID",
                        "unsupported effective enforcement state",
                        f"{path}.assurance.effective_enforcement_state",
                    )
                )
    for duplicate in duplicate_values(invariant_ids):
        findings.append(
            Finding(
                "INVARIANT_ID_DUPLICATE",
                f"duplicate invariant id {duplicate}",
                "policy.invariants",
            )
        )
    for assertion_type, version, path in referenced_assertions:
        if (assertion_type, version) not in registered_assertions:
            findings.append(
                Finding(
                    "ASSERTION_REFERENCE_UNRESOLVED",
                    f"unregistered assertion {assertion_type}@{version}",
                    f"{path}.assertion",
                )
            )
    controls = policy_map.get("control_registry", [])
    if controls is not None:
        controls_list = require_list(controls, "policy.control_registry", findings)
        control_ids: list[str] = []
        for index, raw_control in enumerate(controls_list):
            path = f"policy.control_registry[{index}]"
            control = require_mapping(raw_control, path, findings)
            control_id = control.get("id")
            if not isinstance(control_id, str) or not CONTROL_ID.fullmatch(control_id):
                findings.append(
                    Finding(
                        "CONTROL_ID_INVALID",
                        "control id must match ^L9-CTRL-[0-9]{3}$",
                        f"{path}.id",
                    )
                )
            else:
                control_ids.append(control_id)
            implementation_state = control.get("implementation_state")
            if (
                implementation_state is not None
                and implementation_state not in ALLOWED_IMPLEMENTATION_STATES
            ):
                findings.append(
                    Finding(
                        "CONTROL_IMPLEMENTATION_STATE_INVALID",
                        "unsupported control implementation state",
                        f"{path}.implementation_state",
                    )
                )
            enforcement_state = control.get("enforcement_state")
            if (
                enforcement_state is not None
                and enforcement_state not in ALLOWED_ENFORCEMENT_STATES
            ):
                findings.append(
                    Finding(
                        "CONTROL_ENFORCEMENT_STATE_INVALID",
                        "unsupported control enforcement state",
                        f"{path}.enforcement_state",
                    )
                )
            if enforcement_state == "blocking":
                evidence = control.get("evidence")
                if not isinstance(evidence, list) or not evidence:
                    findings.append(
                        Finding(
                            "FALSE_BLOCKING_CLAIM",
                            "blocking control requires non-empty evidence",
                            f"{path}.evidence",
                        )
                    )
                if implementation_state != "verified":
                    findings.append(
                        Finding(
                            "FALSE_BLOCKING_IMPLEMENTATION_STATE",
                            "blocking control must have implementation_state verified",
                            f"{path}.implementation_state",
                        )
                    )
            covers = control.get("covers", [])
            if isinstance(covers, list):
                known_ids = set(invariant_ids)
                for covered_id in covers:
                    if covered_id not in known_ids:
                        findings.append(
                            Finding(
                                "CONTROL_REFERENCE_UNRESOLVED",
                                f"control references unknown invariant {covered_id}",
                                f"{path}.covers",
                            )
                        )
        for duplicate in duplicate_values(control_ids):
            findings.append(
                Finding(
                    "CONTROL_ID_DUPLICATE",
                    f"duplicate control id {duplicate}",
                    "policy.control_registry",
                )
            )


def validate_release_schema(schema: Any, findings: list[Finding]) -> None:
    schema_map = require_mapping(schema, "release_schema", findings)
    if schema_map.get("$id") != CONSUMER_RELEASE_SCHEMA_ID:
        findings.append(
            Finding(
                "RELEASE_SCHEMA_IDENTITY_NOT_CONSUMER",
                f"consumer release schema $id must be {CONSUMER_RELEASE_SCHEMA_ID}",
                "releases/POLICY_RELEASE.schema.yaml.$id",
            )
        )
    validate_derived_header(
        schema_map.get("x-l9-derived-artifact"),
        "release_schema",
        "releases/POLICY_RELEASE.schema.yaml.x-l9-derived-artifact",
        findings,
    )
    validate_release_snapshot_governance(
        schema_map.get("x-l9-derived-artifact"),
        "releases/POLICY_RELEASE.schema.yaml.x-l9-derived-artifact",
        findings,
    )
    if schema_map.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
        findings.append(
            Finding(
                "RELEASE_SCHEMA_DRAFT_INVALID",
                "release schema must declare JSON Schema draft 2020-12",
                "releases/POLICY_RELEASE.schema.yaml.$schema",
            )
        )

    properties = require_mapping(
        schema_map.get("properties"),
        "release_schema.properties",
        findings,
    )
    commit_schema = require_mapping(
        properties.get("canonical_commit"),
        "release_schema.properties.canonical_commit",
        findings,
    )
    if commit_schema.get("pattern") != "^[0-9a-f]{40}$":
        findings.append(
            Finding(
                "RELEASE_COMMIT_NOT_IMMUTABLE",
                "canonical_commit must require a full 40-character lowercase SHA",
                "release_schema.properties.canonical_commit.pattern",
            )
        )
    if schema_map.get("additionalProperties") is not False:
        findings.append(
            Finding(
                "RELEASE_SCHEMA_OPEN",
                "release schema must reject unknown top-level fields",
                "release_schema.additionalProperties",
            )
        )


def run_validation(root: Path = ROOT) -> list[Finding]:
    findings: list[Finding] = []

    required_paths = (
        root / "ORG_INVARIANTS.yaml",
        root / "governance" / "ASSERTION_TYPES.yaml",
        root / "schemas" / "org-invariants.schema.json",
        root / "releases" / "POLICY_RELEASE.schema.yaml",
    )
    for path in required_paths:
        if not path.is_file():
            findings.append(
                Finding(
                    "REQUIRED_FILE_MISSING",
                    "required normative artifact is missing",
                    str(path.relative_to(root)),
                )
            )
    if findings:
        return findings
    try:
        policy = load_yaml(root / "ORG_INVARIANTS.yaml")
        assertions = load_yaml(root / "governance" / "ASSERTION_TYPES.yaml")
        schema = load_json(root / "schemas" / "org-invariants.schema.json")
        release_schema = load_yaml(root / "releases" / "POLICY_RELEASE.schema.yaml")
    except (OSError, ValueError, json.JSONDecodeError, yaml.YAMLError) as exc:
        return [
            Finding(
                "PARSE_FAILURE",
                str(exc),
                "repository",
            )
        ]
    validate_schema_document(schema, findings)
    registered = assertion_versions(assertions, findings)
    validate_policy(policy, registered, findings)
    validate_release_schema(release_schema, findings)
    return findings


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    findings = run_validation()

    if args.format == "json":
        print(
            json.dumps(
                {
                    "result": "pass" if not findings else "fail",
                    "finding_count": len(findings),
                    "findings": [finding.as_dict() for finding in findings],
                },
                indent=2,
                sort_keys=True,
            )
        )
    elif findings:
        for finding in findings:
            print(
                f"{finding.code}: {finding.path}: {finding.message}",
                file=sys.stderr,
            )
    else:
        print("Organization policy validation passed.")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())

# Touch: ensure validate-org-policy runs as a required PR check context.
