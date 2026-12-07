"""Equivalence witnesses for CG-ARC-01 lane ARC-G (D5: one grammar per identity).

Quantum-L9/.github owns the canonical organization-policy grammars. The local
copies in this repository are consumer-mirror derived artifacts and must carry
identities distinct from the upstream ones. These tests witness that:

* positive: the consumer schema validates the consumer ORG_INVARIANTS.yaml mirror;
* negative: the consumer schema rejects the upstream canonical form;
* negative: the upstream identities no longer resolve to any file here, and no
  tracked file outside this witness names them.
"""

from __future__ import annotations

import ast
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Any

import jsonschema
import yaml
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012

ROOT = Path(__file__).resolve().parents[2]
VALIDATOR_PATH = ROOT / "ops" / "scripts" / "validate_org_policy.py"
SPEC = importlib.util.spec_from_file_location("validate_org_policy_identity", VALIDATOR_PATH)
assert SPEC is not None and SPEC.loader is not None
validator = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = validator
SPEC.loader.exec_module(validator)

POLICY_SCHEMA = ROOT / "schemas" / "org-invariants.schema.json"
RELEASE_SCHEMA = ROOT / "releases" / "POLICY_RELEASE.schema.yaml"
ASSERTIONS = ROOT / "governance" / "ASSERTION_TYPES.yaml"
MIRROR = ROOT / "ORG_INVARIANTS.yaml"

# Upstream identities owned by Quantum-L9/.github. This file is the only
# tracked file allowed to name them: it names them in order to reject them.
UPSTREAM_IDENTITIES = (
    "https://quantum-l9.github.io/schemas/org-invariants.schema.json",
    "https://quantum-l9.github.io/schemas/org-policy-release.schema.json",
    "quantum-l9.org-invariant-assertions",
)
WITNESS_PATH = "tests/org_policy/test_grammar_identity.py"


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _upstream_canonical_form(mirror: dict[str, Any]) -> dict[str, Any]:
    """Rebuild the upstream canonical shape from the mirror.

    Upstream (policies/ORG_INVARIANTS.yaml at the pinned revision) declares
    canonical: true and a canonical_source that names a branch and carries no
    pinned revision or payload digest. The consumer grammar forbids all three.
    """
    document = copy.deepcopy(mirror)
    document["canonical"] = True
    source = document["metadata"]["canonical_source"]
    for key in ("revision", "payload_sha256", "signature_status", "admission"):
        source.pop(key, None)
    source["branch"] = "main"
    return document


class ConsumerGrammarWitnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = _load_json(POLICY_SCHEMA)
        jsonschema.Draft202012Validator.check_schema(cls.schema)
        cls.checker = jsonschema.Draft202012Validator(cls.schema)
        cls.mirror = _load_yaml(MIRROR)

    def test_positive_consumer_schema_validates_consumer_mirror(self) -> None:
        errors = [error.message for error in self.checker.iter_errors(self.mirror)]
        self.assertEqual([], errors)

    def test_negative_consumer_schema_rejects_upstream_canonical_form(self) -> None:
        upstream = _upstream_canonical_form(self.mirror)
        failing = {tuple(error.path) for error in self.checker.iter_errors(upstream)}
        self.assertIn(("canonical",), failing)
        self.assertIn(("metadata", "canonical_source"), failing)

    def test_negative_canonical_true_alone_is_rejected(self) -> None:
        document = copy.deepcopy(self.mirror)
        document["canonical"] = True
        failing = [tuple(error.path) for error in self.checker.iter_errors(document)]
        self.assertEqual([("canonical",)], failing)


class ConsumerIdentityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.policy_schema = _load_json(POLICY_SCHEMA)
        self.release_schema = _load_yaml(RELEASE_SCHEMA)
        self.assertions = _load_yaml(ASSERTIONS)

    def test_local_identities_are_the_consumer_identities(self) -> None:
        self.assertEqual(validator.CONSUMER_POLICY_SCHEMA_ID, self.policy_schema["$id"])
        self.assertEqual(validator.CONSUMER_RELEASE_SCHEMA_ID, self.release_schema["$id"])
        self.assertEqual(
            validator.CONSUMER_ASSERTION_REGISTRY_ID,
            self.assertions["metadata"]["registry_id"],
        )
        for identity in (
            self.policy_schema["$id"],
            self.release_schema["$id"],
            self.assertions["metadata"]["registry_id"],
        ):
            self.assertNotIn(identity, UPSTREAM_IDENTITIES)

    def test_upstream_identity_does_not_resolve_to_a_local_file(self) -> None:
        registry: Registry = Registry().with_resources(
            (document["$id"], Resource(contents=document, specification=DRAFT202012))
            for document in (self.policy_schema, self.release_schema)
        )
        resolver = registry.resolver()
        self.assertIs(
            resolver.lookup(validator.CONSUMER_POLICY_SCHEMA_ID).contents,
            self.policy_schema,
        )
        self.assertIs(
            resolver.lookup(validator.CONSUMER_RELEASE_SCHEMA_ID).contents,
            self.release_schema,
        )
        for identity in UPSTREAM_IDENTITIES[:2]:
            with self.assertRaises(Unresolvable):
                resolver.lookup(identity)

    def test_no_tracked_file_names_an_upstream_identity(self) -> None:
        listed = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z"],
            check=True,
            capture_output=True,
        ).stdout.split(b"\0")
        offenders: list[str] = []
        needles = [identity.encode() for identity in UPSTREAM_IDENTITIES]
        for raw in listed:
            relative = raw.decode()
            if not relative or relative == WITNESS_PATH:
                continue
            path = ROOT / relative
            if not path.is_file() or path.is_symlink():
                continue
            data = path.read_bytes()
            if any(needle in data for needle in needles):
                offenders.append(relative)
        self.assertEqual([], offenders)

    def test_validator_rejects_the_upstream_identity(self) -> None:
        for identity in UPSTREAM_IDENTITIES[:1]:
            schema = copy.deepcopy(self.policy_schema)
            schema["$id"] = identity
            findings: list[Any] = []
            validator.validate_schema_document(schema, findings)
            self.assertIn("SCHEMA_IDENTITY_NOT_CONSUMER", {f.code for f in findings})
        release = copy.deepcopy(self.release_schema)
        release["$id"] = UPSTREAM_IDENTITIES[1]
        findings = []
        validator.validate_release_schema(release, findings)
        self.assertIn("RELEASE_SCHEMA_IDENTITY_NOT_CONSUMER", {f.code for f in findings})
        registry = copy.deepcopy(self.assertions)
        registry["metadata"]["registry_id"] = UPSTREAM_IDENTITIES[2]
        findings = []
        validator.assertion_versions(registry, findings)
        self.assertIn("ASSERTION_REGISTRY_IDENTITY_NOT_CONSUMER", {f.code for f in findings})


class DerivedHeaderTests(unittest.TestCase):
    CASES = (
        (
            POLICY_SCHEMA,
            "x-l9-derived-artifact",
            "policies/org-invariants.schema.json",
            "policy_schema",
        ),
        (
            RELEASE_SCHEMA,
            "x-l9-derived-artifact",
            "policies/POLICY_RELEASE.schema.yaml",
            "release_schema",
        ),
        (ASSERTIONS, "derived_artifact", "policies/ASSERTION_TYPES.yaml", "assertion_registry"),
    )

    def _header(self, path: Path, key: str) -> dict[str, Any]:
        document = _load_json(path) if path.suffix == ".json" else _load_yaml(path)
        if path == ASSERTIONS:
            return document["metadata"][key]
        return document[key]

    def test_each_kept_copy_names_upstream_path_revision_and_digest(self) -> None:
        for path, key, upstream_path, kind in self.CASES:
            with self.subTest(path=path.name):
                header = self._header(path, key)
                self.assertEqual(
                    validator.CONSUMER_SOURCE_REPOSITORY, header["upstream_repository"]
                )
                self.assertEqual(upstream_path, header["upstream_path"])
                self.assertEqual(validator.CONSUMER_SOURCE_REVISION, header["upstream_revision"])
                self.assertEqual(validator.DERIVED_UPSTREAM_SHA256[kind], header["upstream_sha256"])

    def test_missing_or_wrong_header_fails(self) -> None:
        findings: list[Any] = []
        validator.validate_derived_header(None, "policy_schema", "x", findings)
        self.assertIn("DERIVED_HEADER_MISSING", {f.code for f in findings})
        findings = []
        validator.validate_derived_header(
            {
                "upstream_repository": "Quantum-L9/.github",
                "upstream_path": "policies/org-invariants.schema.json",
                "upstream_revision": "0" * 40,
                "upstream_sha256": validator.DERIVED_UPSTREAM_SHA256["policy_schema"],
            },
            "policy_schema",
            "x",
            findings,
        )
        self.assertEqual(["DERIVED_HEADER_INVALID"], [f.code for f in findings])


class ReleaseSnapshotIsNotTheReleaseSchemaTests(unittest.TestCase):
    """CTO directive for ARC-G: the local release-schema copy, whose
    signing_or_attestation is optional, must never be read as the release
    schema. (b) its header names the governing canonical schema; (c) no
    consumer reads it as the release schema."""

    LOCAL_PATH = "releases/POLICY_RELEASE.schema.yaml"
    # The only tracked readers allowed: the shape/identity validator, its
    # tests, and the workflow path filter that re-runs them.
    ALLOWED_READERS = {
        "ops/scripts/validate_org_policy.py",
        ".github/workflows/validate-org-policy.yml",
        "tests/org_policy/test_validate_org_policy.py",
        WITNESS_PATH,
    }
    PROSE_SUFFIXES = {".md", ".sha256"}

    def setUp(self) -> None:
        self.header = _load_yaml(RELEASE_SCHEMA)["x-l9-derived-artifact"]

    def test_b_header_names_the_governing_canonical_schema(self) -> None:
        self.assertIs(False, self.header["release_schema"])
        governing = self.header["governing_schema"]
        self.assertEqual("Quantum-L9/.github", governing["repository"])
        self.assertEqual("policies/POLICY_RELEASE.schema.yaml", governing["path"])
        self.assertEqual(validator.GOVERNING_RELEASE_SCHEMA_REVISION, governing["revision"])
        self.assertEqual(validator.GOVERNING_RELEASE_SCHEMA_SHA256, governing["sha256"])
        self.assertIn("NOT the release schema", self.header["relation"])
        self.assertIn("governs", self.header["relation"])

    def test_b_validator_rejects_a_snapshot_that_claims_authority(self) -> None:
        for mutate, code in (
            (lambda h: h.__setitem__("release_schema", True), "RELEASE_SNAPSHOT_CLAIMS_AUTHORITY"),
            (lambda h: h.pop("governing_schema"), "RELEASE_SNAPSHOT_GOVERNOR_MISSING"),
            (
                lambda h: h["governing_schema"].__setitem__("revision", "main"),
                "RELEASE_SNAPSHOT_GOVERNOR_MISSING",
            ),
        ):
            with self.subTest(code=code):
                header = copy.deepcopy(self.header)
                mutate(header)
                findings: list[Any] = []
                validator.validate_release_snapshot_governance(header, "x", findings)
                self.assertIn(code, {finding.code for finding in findings})

    def test_c_no_consumer_reads_the_snapshot_as_the_release_schema(self) -> None:
        listed = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z"],
            check=True,
            capture_output=True,
        ).stdout.split(b"\0")
        needle = self.LOCAL_PATH.encode()
        readers: set[str] = set()
        for raw in listed:
            relative = raw.decode()
            if not relative or Path(relative).suffix in self.PROSE_SUFFIXES:
                continue
            if relative.startswith((".wave/", "docs/")):
                continue
            path = ROOT / relative
            if not path.is_file() or path.is_symlink():
                continue
            if needle in path.read_bytes():
                readers.add(relative)
        self.assertEqual(set(), readers - self.ALLOWED_READERS)

    def test_c_the_validator_never_validates_a_record_against_the_snapshot(self) -> None:
        # The one code reader checks the snapshot's shape and identity only. It
        # has no JSON Schema engine, so it cannot use the file as a release schema.
        tree = ast.parse(VALIDATOR_PATH.read_text(encoding="utf-8"))
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertTrue({"jsonschema", "fastjsonschema", "referencing"}.isdisjoint(imported))


if __name__ == "__main__":
    unittest.main()
