"""Synthetic orchestration tests. These do not constitute independent canonical replay."""

import contextlib
import hashlib
import importlib.abc
import importlib.util
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from script_loader import load_sibling

_binding = load_sibling("verify_sv_binding")
CONTRACT = _binding.CONTRACT
CURRENT_GENERATION = _binding.CURRENT_GENERATION
GENERATIONS = _binding.GENERATIONS
MODEL = _binding.MODEL
REPO = _binding.REPO
SOURCE_CLASSES = _binding.SOURCE_CLASSES
BindingBlocked = _binding.BindingBlocked
read_lock = _binding.read_lock
verify_binding = _binding.verify_binding


def make_engine(generation, lock):
    """A synthetic engine for one generation's profile pair; never canonical proof."""
    profile = GENERATIONS[generation]["profile"]
    composition = GENERATIONS[generation]["composition"]

    class FakeAuthority:
        def __init__(self, root, revision, *, repository):
            assert repository == REPO
            self.root = root
            self.revision = revision

        def resolve_profile(self, ref):
            if ref == profile:
                return SimpleNamespace(
                    record={"sources": {s: {"selectors": []} for s in SOURCE_CLASSES}},
                    digest="sha256:" + "a" * 64,
                    catalog="synthetic-catalog",
                )
            if ref == composition:
                return SimpleNamespace(
                    record={
                        "composes": {"projection_profile": profile},
                        "required_provenance": [
                            "source_projection_refs",
                            "source_projection_digests",
                            "composition_profile_ref",
                            "composition_profile_digest",
                        ],
                    },
                    digest=lock["composition_profile_digest"],
                )
            raise RuntimeError("unexpected profile ref")

        def resolve_source(self, catalog, cls):
            name = "strategic-value-model" if cls == "strategic_value_model" else cls
            return SimpleNamespace(ref="l9.source/" + name.replace("_", "-") + "@1")

        def load(self, path):
            return SimpleNamespace(
                document={
                    "artifact_id": MODEL,
                    "canonical": True,
                    "governed_by": {"invariants": ["L9-SV-001", "L9-SV-002"]},
                    "identity": {"assessment_contract_ref": CONTRACT},
                    "assessment_applicability": {
                        "claim_gate": (
                            "applies_only_to_assessments_asserting_objective_relative_"
                            "quantitative_strategic_value"
                        )
                    },
                }
            )

    return (
        FakeAuthority,
        lambda authority, artifact: {"result": "pass"},
        lambda authority, artifact, receipt: {"status": "pass"},
        lambda authority, composed, artifacts: {"result": "pass"},
        lambda authority, composed, artifacts, receipt: {"status": "pass"},
    )


class BindingTests(unittest.TestCase):
    """Historical V1 replay against the shipped, recorded V1 lock."""

    GENERATION = "v1"

    def lock_path_for(self):
        return None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.spec = GENERATIONS[self.GENERATION]
        self.lock_path = self.lock_path_for()
        self.lock = read_lock(self.lock_path, self.GENERATION)
        self.engine = make_engine(self.GENERATION, self.lock)
        profile = self.spec["profile"]
        self.manifest = {
            "schema": self.spec["manifest_schema"],
            "authority_revision": self.lock["admission_revision"],
            "projections": [],
            "composition_artifact_path": "composed.json",
            "composition_receipt_path": "composed.receipt.json",
        }
        projections = []
        for cls in sorted(SOURCE_CLASSES):
            sr = self.engine[0](None, None, repository=REPO).resolve_source("", cls).ref
            art = {
                "source_ref": sr,
                "projection_profile_ref": profile,
                "projection_profile_digest": "sha256:" + "a" * 64,
                "projection_digest": self.lock["producer_projection_digests"][cls],
                "payload": {},
            }
            receipt = {
                "result": "pass",
                "verification_basis": {"coverage": "complete", "unresolved_criteria": []},
                "producer_identity": {"compiler": "l9-semantic-compiler", "version": "0.0.0"},
                "governing_coordinates": {
                    "revision": self.lock["admission_revision"],
                    "repository": REPO,
                },
            }
            pa = cls + ".json"
            pr = cls + ".receipt.json"
            (self.root / pa).write_text(json.dumps(art))
            (self.root / pr).write_text(json.dumps(receipt))
            self.manifest["projections"].append(
                {"source_class": cls, "artifact_path": pa, "receipt_path": pr}
            )
            projections.append(art)
        comp = {
            "composition_profile": {
                "ref": self.spec["composition"],
                "digest": self.lock["composition_profile_digest"],
            },
            "composition_digest": self.lock["producer_composition_digest"],
            "components": [
                {
                    "projection_ref": profile + "#" + a["source_ref"],
                    "projection_digest": a["projection_digest"],
                }
                for a in projections
            ],
            "payload": {k: {} for k in SOURCE_CLASSES},
        }
        comp_receipt = {
            "result": "pass",
            "verification_basis": {"coverage": "complete", "unresolved_criteria": []},
            "producer_identity": {"compiler": "l9-semantic-compiler", "version": "0.0.0"},
            "governing_coordinates": {
                "revision": self.lock["admission_revision"],
                "repository": REPO,
            },
        }
        (self.root / "composed.json").write_text(json.dumps(comp))
        (self.root / "composed.receipt.json").write_text(json.dumps(comp_receipt))
        self.resync()
        self.flush()

    def synthetic_bundle_lock(self):
        """A producer bundle lock for the files as they are on disk now; never real evidence."""

        def digest(name):
            return "sha256:" + hashlib.sha256((self.root / name).read_bytes()).hexdigest()

        composed = json.loads((self.root / "composed.json").read_text())
        return {
            "schema": "l9.projection-bundle/v1",
            "authority": {"repository": REPO, "revision": self.lock["admission_revision"]},
            "producer": {
                "compiler": "l9-semantic-compiler",
                "repository": _binding.PRODUCER_REPOSITORY,
                "revision": self.lock["producer_compiler_revision"],
                "revision_basis": "caller_asserted",
                "version": "0.0.0",
            },
            "projection_profile": {
                "ref": self.spec["profile"],
                "digest": self.lock.get("projection_profile_digest"),
            },
            "composition_profile": {
                "ref": self.spec["composition"],
                "digest": self.lock["composition_profile_digest"],
            },
            "components": [
                {
                    "source_class": cls,
                    "projection_digest": json.loads((self.root / f"{cls}.json").read_text())[
                        "projection_digest"
                    ],
                    "sha256": digest(f"{cls}.json"),
                    "path": f"{cls}.json",
                    "receipt": f"{cls}.receipt.json",
                }
                for cls in sorted(SOURCE_CLASSES)
            ],
            "composed": {
                "composition_digest": composed["composition_digest"],
                "sha256": digest("composed.json"),
                "path": "composed.json",
                "receipt": "composed.receipt.json",
            },
        }

    def resync(self, mutate=None):
        """Rewrite the synthetic bundle lock for the current files (current generation only).

        A test that changes an artifact to reach a deeper refusal calls this so the bundle
        lock still describes the bytes; *mutate* then breaks one bundle-lock fact on purpose.
        """
        if not self.spec["bundle_lock"]:
            return
        bundle = self.synthetic_bundle_lock()
        if mutate is not None:
            mutate(bundle)
        (self.root / "bundle.lock.json").write_text(json.dumps(bundle))
        self.manifest["bundle_lock_path"] = "bundle.lock.json"

    def flush(self):
        self.manifest_path = self.root / "manifest.json"
        self.manifest_path.write_text(json.dumps(self.manifest))

    def hooks(self, **overrides):
        """The test hooks of one synthetic run. For a generation with a bundle lock the
        fixture directory itself stands in for the committed bundle."""
        hooks = {
            "engine": self.engine,
            "lock_path": self.lock_path,
            "generation": self.GENERATION,
            "bundle_root": self.root if self.spec["bundle_lock"] else None,
        }
        hooks.update(overrides)
        return hooks

    def run_fake(self, **overrides):
        return verify_binding(self.root, self.manifest_path, **self.hooks(**overrides))

    def test_lock_matches_admitted_not_retired_laws(self):
        self.assertEqual(set(self.lock["new_global_invariants"]), {"L9-SV-001", "L9-SV-002"})
        self.assertEqual(self.lock["release"], "v3.32.0")

    def test_report_names_its_generation_and_law_status(self):
        report = self.run_fake()
        self.assertEqual(report["generation"], self.GENERATION)
        self.assertEqual(report["law_status"], self.spec["law_status"])
        self.assertEqual(report["projection_profile"], self.spec["profile"])

    def test_complete_mock_only_not_canonical_bound(self):
        report = self.run_fake()
        self.assertEqual(report["status"], "SYNTHETIC_ADAPTER_TEST_ONLY")
        self.assertEqual(report["source_projection_count"], 5)
        self.assertFalse(report["numerical_model_verified"])

    def test_reject_omitted_source(self):
        self.manifest["projections"].pop()
        self.flush()
        with self.assertRaisesRegex(BindingBlocked, "FIVE_SOURCE"):
            self.run_fake()

    def test_reject_duplicate_class(self):
        self.manifest["projections"][1]["source_class"] = self.manifest["projections"][0][
            "source_class"
        ]
        self.flush()
        with self.assertRaisesRegex(BindingBlocked, "DUPLICATE_SOURCE_CLASS"):
            self.run_fake()

    def test_reject_wrong_admission_sha(self):
        self.manifest["authority_revision"] = "0" * 40
        self.flush()
        with self.assertRaisesRegex(BindingBlocked, "AUTHORITY_REVISION"):
            self.run_fake()

    def test_reject_tampered_projection_digest(self):
        p = self.root / self.manifest["projections"][0]["artifact_path"]
        data = json.loads(p.read_text())
        data["projection_digest"] = "sha256:" + "0" * 64
        p.write_text(json.dumps(data))
        cls = self.manifest["projections"][0]["source_class"]

        def keep_locked_digest(bundle):
            # The bundle lock keeps the admitted digest; only the artifact's own claim moved.
            for component in bundle["components"]:
                if component["source_class"] == cls:
                    component["projection_digest"] = self.lock["producer_projection_digests"][cls]

        self.resync(keep_locked_digest)
        with self.assertRaisesRegex(BindingBlocked, "ADMITTED_PRODUCER_DIGEST"):
            self.run_fake()

    def test_reject_incomplete_receipt(self):
        p = self.root / self.manifest["projections"][0]["receipt_path"]
        d = json.loads(p.read_text())
        d["verification_basis"]["coverage"] = "incomplete"
        p.write_text(json.dumps(d))
        with self.assertRaisesRegex(BindingBlocked, "UNRESOLVED_PRODUCER_VERIFICATION"):
            self.run_fake()

    def test_reject_wrong_profile(self):
        p = self.root / self.manifest["projections"][0]["artifact_path"]
        d = json.loads(p.read_text())
        d["projection_profile_ref"] = "l9.projection/other@1"
        p.write_text(json.dumps(d))
        self.resync()
        with self.assertRaisesRegex(BindingBlocked, "WRONG_PROFILE"):
            self.run_fake()

    def test_reject_composition_missing_namespace(self):
        p = self.root / "composed.json"
        d = json.loads(p.read_text())
        d["payload"].pop("contracts")
        p.write_text(json.dumps(d))
        self.resync()
        with self.assertRaisesRegex(BindingBlocked, "NAMESPACED_PAYLOAD_COVERAGE"):
            self.run_fake()

    def test_reject_composition_wrong_component_digest(self):
        p = self.root / "composed.json"
        d = json.loads(p.read_text())
        d["components"][0]["projection_digest"] = "sha256:" + "0" * 64
        p.write_text(json.dumps(d))
        self.resync()
        with self.assertRaisesRegex(BindingBlocked, "COMPONENT_COVERAGE_OR_DIGEST"):
            self.run_fake()

    def test_reject_false_composition_pass(self):
        p = self.root / "composed.receipt.json"
        d = json.loads(p.read_text())
        d["result"] = "unknown"
        p.write_text(json.dumps(d))
        with self.assertRaisesRegex(BindingBlocked, "NOT_A_PASS_RECEIPT"):
            self.run_fake()

    def test_release_without_artifacts_is_blocked(self):
        with self.assertRaisesRegex(BindingBlocked, "CANONICAL_COMPILER_UNAVAILABLE"):
            self.run_fake(engine=None)

    def broken_lock(self, mutate):
        shipped = Path(_binding.__file__).resolve().parents[1] / self.spec["lock_rel"]
        lock = json.loads(Path(self.lock_path or shipped).read_text())
        mutate(lock)
        path = Path(self.tmp.name) / "broken-lock.json"
        path.write_text(json.dumps(lock))
        return path

    def test_lock_without_admission_revision_is_blocked_not_a_key_error(self):
        path = self.broken_lock(lambda lock: lock.pop("admission_revision"))
        with self.assertRaisesRegex(BindingBlocked, "FIELD_MISSING: admission_revision"):
            read_lock(path, self.GENERATION)
        with self.assertRaisesRegex(BindingBlocked, "FIELD_MISSING: admission_revision"):
            self.run_fake(lock_path=path)

    def test_every_lock_field_the_verifier_reads_is_required(self):
        required = [
            "producer_composition_digest",
            "composition_profile_digest",
            "admission_revision",
            *self.spec["lock_digest_fields"],
            *self.spec["lock_sha_fields"],
        ]
        for field in required:
            with self.subTest(field=field):
                path = self.broken_lock(lambda lock, field=field: lock.pop(field))
                with self.assertRaisesRegex(BindingBlocked, f"FIELD_MISSING: {field}"):
                    read_lock(path, self.GENERATION)

    def test_malformed_lock_values_are_blocked_not_raised(self):
        cases = {
            "producer_projection_digests": (None, "DIGEST_COVERAGE"),
            "new_global_invariants": (7, "ADMISSION_LOCK_MALFORMED"),
            "admission_revision": ("not-a-sha", "REVISION_FORMAT: admission_revision"),
            "producer_composition_digest": ("sha256:short", "DIGEST_FORMAT"),
        }
        for field, (value, reason) in cases.items():
            with self.subTest(field=field):
                path = self.broken_lock(lambda lock, f=field, v=value: lock.update({f: v}))
                with self.assertRaisesRegex(BindingBlocked, reason):
                    read_lock(path, self.GENERATION)

    def test_lock_without_a_status_is_blocked(self):
        for mutate in (
            lambda lock: lock.pop("status"),
            lambda lock: lock.update(status=""),
            lambda lock: lock.update(status="   "),
            lambda lock: lock.update(status=None),
        ):
            with self.assertRaisesRegex(BindingBlocked, "ADMISSION_LOCK_STATUS_MISSING"):
                read_lock(self.broken_lock(mutate), self.GENERATION)

    def test_lock_status_must_be_an_exact_accepted_value(self):
        """Only this generation's listed status verifies; every other value blocks."""
        accepted = self.lock["status"]
        other = next(g for g in GENERATIONS if g != self.GENERATION)
        refused = [
            "revoked",
            "downstream_rung_failed",
            "PENDING",
            "Pending_review",
            " " + accepted,
            accepted + " ",
            accepted.upper(),
            accepted + "_revoked",
            "some_status_nobody_listed",
            GENERATIONS[other]["lock_statuses"][0],
        ]
        for value in refused:
            with self.subTest(status=value):
                path = self.broken_lock(lambda lock, v=value: lock.update(status=v))
                with self.assertRaises(BindingBlocked) as blocked:
                    read_lock(path, self.GENERATION)
                self.assertEqual(
                    str(blocked.exception), f"ADMISSION_LOCK_STATUS_NOT_ACCEPTED: {value}"
                )
        for value in ("pending", "pending_qualified_producer_run"):
            with self.subTest(status=value):
                path = self.broken_lock(lambda lock, v=value: lock.update(status=v))
                with self.assertRaisesRegex(BindingBlocked, "PRODUCER_DIGESTS_UNRECORDED"):
                    read_lock(path, self.GENERATION)
        self.assertEqual(self.spec["lock_statuses"], (accepted,))

    def test_a_run_through_a_lock_or_bundle_hook_is_never_a_canonical_verdict(self):
        """The compiler loader is replaced by the synthetic engine, so no ``engine`` hook is
        passed. A run that still names its own lock or bundle root (the V2 fixture) reports
        SYNTHETIC_ADAPTER_TEST_ONLY. The V1 fixture uses neither, so it reaches the token
        choice: historical, never the current-law token. Neither is a canonical replay."""
        original = _binding._load_compiler
        _binding._load_compiler = lambda: self.engine
        self.addCleanup(setattr, _binding, "_load_compiler", original)
        hooks = self.hooks(engine=None)
        hooked = hooks["lock_path"] is not None or hooks["bundle_root"] is not None
        report = self.run_fake(engine=None)
        expected = (
            "SYNTHETIC_ADAPTER_TEST_ONLY"
            if hooked
            else {
                "current": "CANONICAL_BINDING_VERIFIED",
                "historical_replay_only": "HISTORICAL_BINDING_VERIFIED",
            }[self.spec["law_status"]]
        )
        self.assertEqual(report["status"], expected)
        self.assertEqual(report["law_status"], self.spec["law_status"])
        if self.spec["law_status"] != "current":
            self.assertNotEqual(report["status"], "CANONICAL_BINDING_VERIFIED")
        if self.spec["bundle_lock"]:
            self.assertTrue(hooked)


class HistoricalGenerationTests(unittest.TestCase):
    """V1 behaviour that must not move with the V2 additions."""

    def test_historical_replay_can_never_return_the_current_law_token(self):
        for generation, spec in GENERATIONS.items():
            token = _binding.verdict_token(spec, synthetic=False)
            self.assertEqual(
                token == "CANONICAL_BINDING_VERIFIED", generation == CURRENT_GENERATION, generation
            )
            self.assertEqual(
                _binding.verdict_token(spec, synthetic=True), "SYNTHETIC_ADAPTER_TEST_ONLY"
            )
        self.assertEqual(
            _binding.verdict_token(GENERATIONS["v1"], synthetic=False),
            "HISTORICAL_BINDING_VERIFIED",
        )

    def test_v1_reads_no_bundle_lock_and_needs_no_v2_lock_field(self):
        spec = GENERATIONS["v1"]
        self.assertFalse(spec["bundle_lock"])
        self.assertEqual((spec["lock_digest_fields"], spec["lock_sha_fields"]), ((), ()))
        shipped = json.loads(
            (Path(_binding.__file__).resolve().parents[1] / spec["lock_rel"]).read_text()
        )
        self.assertNotIn("projection_profile_digest", shipped)
        self.assertNotIn("limitations", shipped)
        self.assertFalse(spec["lock_limitations"])
        self.assertIsNone(spec["committed_bundle"])
        self.assertEqual(read_lock(None, "v1")["release"], "v3.32.0")


class CurrentGenerationTests(BindingTests):
    """V2 is current law. The orchestration tests use a synthetic copy of the shipped lock so
    the fake engine's digests match; the shipped lock itself is checked separately."""

    GENERATION = CURRENT_GENERATION

    def lock_path_for(self):
        shipped = Path(_binding.__file__).resolve().parents[1] / GENERATIONS["v2"]["lock_rel"]
        lock = json.loads(shipped.read_text())
        lock["producer_projection_digests"] = {c: "sha256:" + "b" * 64 for c in SOURCE_CLASSES}
        lock["producer_composition_digest"] = "sha256:" + "c" * 64
        # The synthetic authority resolves the projection profile to this digest.
        lock["projection_profile_digest"] = "sha256:" + "a" * 64
        path = Path(self.tmp.name) / "synthetic-v2-lock.json"
        path.write_text(json.dumps(lock))
        return path

    def test_lock_matches_admitted_not_retired_laws(self):
        self.assertEqual(set(self.lock["new_global_invariants"]), {"L9-SV-001", "L9-SV-002"})
        self.assertEqual(self.lock["release"], "v3.55.0")
        # The authority the committed bundle was produced at; v3.55.0 admitted the profile pair.
        self.assertEqual(
            self.lock["admission_revision"], "bd9cf6641f8cd11837c5abce220381539e862227"
        )

    def test_current_generation_is_v2_and_v1_is_historical_only(self):
        self.assertEqual(CURRENT_GENERATION, "v2")
        self.assertEqual(_binding.PROFILE, "l9.projection/strategic-planner-value@2")
        self.assertEqual(_binding.HISTORICAL_GENERATIONS, ("v1",))
        self.assertEqual(GENERATIONS["v1"]["law_status"], "historical_replay_only")

    def test_shipped_v2_lock_is_recorded_from_a_producer_run(self):
        lock = read_lock(None, "v2")
        digests = [
            *lock["producer_projection_digests"].values(),
            lock["producer_composition_digest"],
        ]
        self.assertEqual(set(lock["producer_projection_digests"]), set(SOURCE_CLASSES))
        for digest in digests:
            self.assertRegex(digest, r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(lock["producer_compiler_revision"], r"^[0-9a-f]{40}$")

    def test_pending_v2_lock_refuses(self):
        pending = json.loads(Path(self.lock_path).read_text())
        pending["status"] = "pending_qualified_producer_run"
        path = Path(self.tmp.name) / "pending-v2-lock.json"
        path.write_text(json.dumps(pending))
        with self.assertRaisesRegex(BindingBlocked, "PRODUCER_DIGESTS_UNRECORDED"):
            read_lock(path, "v2")

    def test_blocked_current_run_does_not_fall_back_to_v1(self):
        pending = json.loads(Path(self.lock_path).read_text())
        pending["status"] = "pending_qualified_producer_run"
        path = Path(self.tmp.name) / "pending-v2-lock.json"
        path.write_text(json.dumps(pending))
        with self.assertRaisesRegex(BindingBlocked, "PRODUCER_DIGESTS_UNRECORDED"):
            verify_binding(self.root, self.manifest_path, engine=self.engine, lock_path=path)

    def test_v2_request_is_refused_as_v1_replay(self):
        with self.assertRaisesRegex(BindingBlocked, "AUTHORITY_REVISION|REQUEST_SCHEMA"):
            verify_binding(self.root, self.manifest_path, engine=self.engine, generation="v1")

    def test_unknown_generation_is_refused(self):
        with self.assertRaisesRegex(BindingBlocked, "UNKNOWN_SV_GENERATION"):
            verify_binding(self.root, self.manifest_path, engine=self.engine, generation="v3")

    def test_shipped_v2_lock_claims_only_what_happened(self):
        lock = read_lock(None, "v2")
        self.assertNotIn("qualified", lock["status"])
        self.assertIn("unattested_producer_run", lock["status"])
        self.assertIn("not_consumer_binding", lock["status"])
        limitations = " ".join(lock["limitations"])
        for fact in ("caller_asserted", "No trusted replay", "DOWNSTREAM_USABLE", "UNKNOWN"):
            self.assertIn(fact, limitations)

    def test_report_carries_the_lock_status_limitations_and_producer_basis(self):
        report = self.run_fake()
        self.assertEqual(report["admission_lock_status"], self.lock["status"])
        self.assertEqual(report["admission_lock_limitations"], self.lock["limitations"])
        self.assertEqual(
            report["producer"],
            {
                "compiler": "l9-semantic-compiler",
                "repository": _binding.PRODUCER_REPOSITORY,
                "revision": self.lock["producer_compiler_revision"],
                "revision_basis": "caller_asserted",
                "version": "0.0.0",
            },
        )

    def test_request_without_a_bundle_lock_is_blocked(self):
        for value in (None, "", "REPLACE_PRODUCER_BUNDLE_LOCK.json"):
            self.manifest["bundle_lock_path"] = value
            self.flush()
            with self.assertRaisesRegex(BindingBlocked, "MISSING_BUNDLE_LOCK_PATH"):
                self.run_fake()
        self.manifest["bundle_lock_path"] = "absent.lock.json"
        self.flush()
        with self.assertRaisesRegex(BindingBlocked, "READ_OR_PARSE_FAILED"):
            self.run_fake()

    def bundle_refusal(self, mutate, reason):
        self.resync(mutate)
        self.flush()
        with self.assertRaisesRegex(BindingBlocked, reason):
            self.run_fake()

    def test_compiler_revision_is_checked_against_the_bundle_lock(self):
        self.bundle_refusal(
            lambda b: b["producer"].update(revision="0" * 40),
            "COMPILER_REVISION_DIFFERS_FROM_ADMISSION_LOCK",
        )
        self.bundle_refusal(
            lambda b: b["producer"].update(compiler="another-compiler"), "UNEXPECTED_PRODUCER"
        )

    def test_projection_profile_digest_is_checked_against_the_bundle_lock(self):
        self.bundle_refusal(
            lambda b: b["projection_profile"].update(digest="sha256:" + "0" * 64),
            "BUNDLE_LOCK_PROJECTION_PROFILE_MISMATCH",
        )
        self.bundle_refusal(
            lambda b: b["composition_profile"].update(digest="sha256:" + "0" * 64),
            "BUNDLE_LOCK_COMPOSITION_PROFILE_MISMATCH",
        )

    def test_projection_profile_digest_is_checked_against_the_canonical_profile(self):
        """The lock's digest, the bundle lock's and the authority's resolved profile agree."""
        drifted = json.loads(Path(self.lock_path).read_text())
        drifted["projection_profile_digest"] = "sha256:" + "d" * 64
        path = Path(self.tmp.name) / "drifted-v2-lock.json"
        path.write_text(json.dumps(drifted))
        self.lock = drifted
        self.resync()
        self.flush()
        with self.assertRaisesRegex(BindingBlocked, "PROJECTION_PROFILE_DIGEST_DRIFT"):
            self.run_fake(lock_path=path)

    def test_bundle_lock_must_describe_the_bytes_under_verification(self):
        self.bundle_refusal(
            lambda b: b["components"][0].update(sha256="sha256:" + "0" * 64),
            "COMMITTED_BUNDLE_BYTES_MISMATCH",
        )
        self.bundle_refusal(
            lambda b: b["composed"].update(sha256="sha256:" + "0" * 64),
            "composition: COMMITTED_BUNDLE_BYTES_MISMATCH",
        )
        self.bundle_refusal(
            lambda b: b["composed"].update(composition_digest="sha256:" + "0" * 64),
            "BUNDLE_LOCK_COMPOSED_MISMATCH",
        )
        self.bundle_refusal(lambda b: b["components"].pop(), "BUNDLE_LOCK_COMPONENT_COVERAGE")
        self.bundle_refusal(
            lambda b: b["authority"].update(revision="0" * 40), "BUNDLE_LOCK_AUTHORITY_MISMATCH"
        )
        self.bundle_refusal(lambda b: b.update(schema="other/v1"), "BUNDLE_LOCK_SCHEMA_MISMATCH")

    def test_an_artifact_changed_after_the_bundle_lock_was_cut_is_blocked(self):
        p = self.root / self.manifest["projections"][0]["artifact_path"]
        data = json.loads(p.read_text())
        data["payload"] = {"edited": True}
        p.write_text(json.dumps(data))
        with self.assertRaisesRegex(BindingBlocked, "COMMITTED_BUNDLE_BYTES_MISMATCH"):
            self.run_fake()

    def test_receipt_from_another_compiler_version_is_blocked(self):
        p = self.root / self.manifest["projections"][0]["receipt_path"]
        d = json.loads(p.read_text())
        d["producer_identity"]["version"] = "9.9.9"
        p.write_text(json.dumps(d))
        with self.assertRaisesRegex(BindingBlocked, "RECEIPT_PRODUCER_VERSION_DIFFERS"):
            self.run_fake()

    # --- the request may name only the committed bundle's own bytes ----------------------

    def copy_elsewhere(self):
        """A second directory holding the same request and files; the fixture root stays
        the committed bundle."""
        other = Path(tempfile.mkdtemp(dir=self.tmp.name))
        for path in self.root.iterdir():
            if path.is_file():
                shutil.copy2(path, other / path.name)
        return other

    def run_from(self, other):
        return verify_binding(other, other / "manifest.json", **self.hooks())

    def test_a_byte_equal_copy_of_the_committed_bundle_is_accepted(self):
        report = self.run_from(self.copy_elsewhere())
        self.assertEqual(report["status"], "SYNTHETIC_ADAPTER_TEST_ONLY")
        self.assertEqual(report["producer"]["revision_basis"], "caller_asserted")
        self.assertEqual(report["producer"]["repository"], _binding.PRODUCER_REPOSITORY)

    def forge(self, other):
        """The reviewer's forgery: re-serialize one artifact, rewrite the lock's sha256 for
        it, claim a trusted replay and another producer repository."""
        cls = sorted(SOURCE_CLASSES)[0]
        artifact = other / f"{cls}.json"
        artifact.write_text(json.dumps(json.loads(artifact.read_text()), indent=2))
        lock = json.loads((other / "bundle.lock.json").read_text())
        for component in lock["components"]:
            if component["source_class"] == cls:
                component["sha256"] = "sha256:" + hashlib.sha256(artifact.read_bytes()).hexdigest()
        lock["producer"]["revision_basis"] = "trusted_replay"
        lock["producer"]["repository"] = "evil/fork"
        (other / "bundle.lock.json").write_text(json.dumps(lock))
        return cls

    def test_a_forged_bundle_lock_is_blocked_and_its_claims_never_reported(self):
        other = self.copy_elsewhere()
        self.forge(other)
        with self.assertRaises(BindingBlocked) as blocked:
            self.run_from(other)
        self.assertEqual(str(blocked.exception), "BUNDLE_LOCK_NOT_THE_COMMITTED_LOCK")
        self.assertNotIn("trusted_replay", str(blocked.exception))

    def test_forged_artifacts_under_the_committed_lock_are_blocked(self):
        other = self.copy_elsewhere()
        cls = self.forge(other)
        shutil.copy2(self.root / "bundle.lock.json", other / "bundle.lock.json")
        with self.assertRaisesRegex(BindingBlocked, f"{cls}: ARTIFACT_NOT_THE_COMMITTED_BYTES"):
            self.run_from(other)

    def test_a_receipt_that_is_not_the_committed_receipt_is_blocked(self):
        other = self.copy_elsewhere()
        cls = sorted(SOURCE_CLASSES)[0]
        receipt = other / f"{cls}.receipt.json"
        receipt.write_text(json.dumps(json.loads(receipt.read_text()), indent=2))
        with self.assertRaisesRegex(BindingBlocked, f"{cls}: RECEIPT_NOT_THE_COMMITTED_BYTES"):
            self.run_from(other)
        composed = other / "composed.receipt.json"
        shutil.copy2(self.root / f"{cls}.receipt.json", receipt)
        composed.write_text(json.dumps(json.loads(composed.read_text()), indent=2))
        with self.assertRaisesRegex(BindingBlocked, "composition: RECEIPT_NOT_THE_COMMITTED_BYTES"):
            self.run_from(other)

    def test_a_checkout_without_the_committed_bundle_is_blocked(self):
        empty = Path(tempfile.mkdtemp(dir=self.tmp.name))
        with self.assertRaisesRegex(BindingBlocked, "COMMITTED_BUNDLE_ABSENT"):
            self.run_fake(bundle_root=empty)

    def test_the_committed_lock_must_name_the_declared_producer_repository(self):
        self.bundle_refusal(
            lambda b: b["producer"].update(repository="evil/fork"),
            "BUNDLE_LOCK_PRODUCER_REPOSITORY_MISMATCH",
        )
        self.bundle_refusal(
            lambda b: b["producer"].pop("repository"), "BUNDLE_LOCK_PRODUCER_REPOSITORY_MISMATCH"
        )

    def test_revision_basis_is_reported_from_the_committed_lock_only(self):
        self.resync(lambda b: b["producer"].update(revision_basis="trusted_replay"))
        self.flush()
        # Only a committed lock that says so can make the report say so.
        self.assertEqual(self.run_fake()["producer"]["revision_basis"], "trusted_replay")
        other = self.copy_elsewhere()
        self.resync()
        self.flush()
        with self.assertRaisesRegex(BindingBlocked, "BUNDLE_LOCK_NOT_THE_COMMITTED_LOCK"):
            self.run_from(other)

    def test_a_malformed_bundle_lock_is_blocked_never_raised(self):
        cases = [
            (lambda b: b["components"][0].update(source_class=["contracts"]), "COMPONENT_COVERAGE"),
            (lambda b: b["components"][0].update(source_class={"a": 1}), "COMPONENT_COVERAGE"),
            (lambda b: b.update(components="five"), "COMPONENTS_MALFORMED"),
            (lambda b: b.update(components=[1, 2, 3, 4, 5]), "COMPONENTS_MALFORMED"),
            (lambda b: b["components"][0].update(path=["x"]), "ENTRY_PATHS_MISSING"),
            (lambda b: b["components"][0].pop("receipt"), "ENTRY_PATHS_MISSING"),
            (lambda b: b.update(composed=[]), "BUNDLE_LOCK_COMPOSED_MISSING"),
            (lambda b: b.update(producer="l9-semantic-compiler"), "UNEXPECTED_PRODUCER"),
        ]
        for mutate, reason in cases:
            with self.subTest(reason=reason):
                self.bundle_refusal(mutate, reason)
        (self.root / "bundle.lock.json").write_text("[]")
        with self.assertRaisesRegex(BindingBlocked, "EXPECTED_JSON_OBJECT"):
            self.run_fake()

    def test_an_unanticipated_bundle_lock_shape_is_blocked_with_a_named_reason(self):
        def explode(*_args):
            raise TypeError("unhashable type: 'list'")

        original = _binding._checked_bundle_lock
        _binding._checked_bundle_lock = explode
        self.addCleanup(setattr, _binding, "_checked_bundle_lock", original)
        with self.assertRaisesRegex(BindingBlocked, "BUNDLE_LOCK_MALFORMED: TypeError"):
            self.run_fake()

    def test_v2_lock_without_limitations_is_blocked(self):
        for mutate in (
            lambda lock: lock.pop("limitations"),
            lambda lock: lock.update(limitations=[]),
            lambda lock: lock.update(limitations=["  "]),
            lambda lock: lock.update(limitations="caller_asserted"),
            lambda lock: lock.update(limitations=[1]),
        ):
            with self.assertRaisesRegex(BindingBlocked, "ADMISSION_LOCK_LIMITATIONS_MISSING"):
                read_lock(self.broken_lock(mutate), "v2")


class FlippedSource(importlib.abc.InspectLoader):
    """Imports the source it holds, never the file's cached bytecode."""

    def __init__(self, source):
        self.source = source

    def get_source(self, fullname):
        return self.source


class GenerationSwitchTests(unittest.TestCase):
    """The one switch, exercised: the verifier's source with ``CURRENT_GENERATION = "v1"``."""

    SWITCH = 'CURRENT_GENERATION = "v2"\n'

    def flipped(self):
        source = Path(_binding.__file__).read_text()
        self.assertEqual(source.count(self.SWITCH), 1)
        flipped = source.replace(self.SWITCH, 'CURRENT_GENERATION = "v1"\n')
        spec = importlib.util.spec_from_loader(
            "l9_strategic_plan_scripts.verify_sv_binding_v1_current", FlippedSource(flipped)
        )
        module = importlib.util.module_from_spec(spec)
        module.__file__ = _binding.__file__
        spec.loader.exec_module(module)
        return module

    def test_every_default_follows_the_switch(self):
        flipped = self.flipped()
        v1, v2 = flipped.GENERATIONS["v1"], flipped.GENERATIONS["v2"]
        self.assertEqual(flipped.CURRENT_GENERATION, "v1")
        self.assertEqual(flipped.HISTORICAL_GENERATIONS, ("v2",))
        self.assertEqual(
            (v1["law_status"], v2["law_status"]), ("current", "historical_replay_only")
        )
        self.assertEqual(flipped.PROFILE, "l9.projection/strategic-planner-value@1")
        self.assertEqual(flipped.COMPOSITION, "l9.compose/strategic-planner-value@1")
        self.assertEqual(flipped.MANIFEST_SCHEMA, "l9.planner-strategic-value-binding-request/v1")
        self.assertEqual(flipped.LOCK_REL, "references/strategic-value-admission-lock.json")
        self.assertEqual(flipped.read_lock()["release"], "v3.32.0")
        self.assertEqual(flipped.verdict_token(v1, synthetic=False), "CANONICAL_BINDING_VERIFIED")
        self.assertEqual(flipped.verdict_token(v2, synthetic=False), "HISTORICAL_BINDING_VERIFIED")
        # The live module is untouched by the flipped copy.
        self.assertEqual(CURRENT_GENERATION, "v2")
        self.assertEqual(GENERATIONS["v2"]["law_status"], "current")

    def test_the_command_line_and_the_default_run_follow_the_switch(self):
        flipped = self.flipped()
        calls = []

        def fake_verify(authority_root, manifest_path, **kwargs):
            calls.append(kwargs["generation"])
            raise flipped.BindingBlocked("SYNTHETIC_BLOCK")

        flipped.verify_binding = fake_verify
        base = ["--authority-root", ".", "--manifest", "manifest.json"]
        with contextlib.redirect_stdout(io.StringIO()):
            flipped.main(base)
            flipped.main([*base, "--historical", "v2"])
        self.assertEqual(calls, ["v1", "v2"])
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            flipped.main([*base, "--historical", "v1"])

    def test_a_default_run_on_the_flipped_verifier_is_a_v1_run(self):
        flipped = self.flipped()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        manifest = Path(tmp.name) / "manifest.json"
        lock = flipped.read_lock()
        manifest.write_text(
            json.dumps(
                {
                    "schema": "l9.planner-strategic-value-binding-request/v2",
                    "authority_revision": lock["admission_revision"],
                }
            )
        )
        # A V2-shaped request is refused by the V1 request schema: the default is V1 now.
        with self.assertRaisesRegex(flipped.BindingBlocked, "BINDING_REQUEST_SCHEMA_MISMATCH"):
            flipped.verify_binding(Path(tmp.name), manifest, engine=make_engine("v1", lock))


class CommandLineTests(unittest.TestCase):
    """The CLI verifies current law by default; V1 is reachable only when asked for by name."""

    def run_cli(self, *extra):
        calls = []

        def fake_verify(authority_root, manifest_path, **kwargs):
            calls.append(kwargs)
            raise BindingBlocked("SYNTHETIC_BLOCK")

        original = _binding.verify_binding
        _binding.verify_binding = fake_verify
        self.addCleanup(setattr, _binding, "verify_binding", original)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = _binding.main(["--authority-root", ".", "--manifest", "manifest.json", *extra])
        return code, json.loads(out.getvalue()), calls

    def test_default_run_is_current_generation(self):
        code, report, calls = self.run_cli()
        self.assertEqual(calls, [{"generation": CURRENT_GENERATION}])
        self.assertEqual((code, report["status"]), (2, "CANONICAL_BINDING_BLOCKED"))

    def test_a_blocked_current_run_is_reported_blocked_and_never_retried_as_v1(self):
        _code, report, calls = self.run_cli()
        self.assertEqual(len(calls), 1)
        self.assertEqual(
            report, {"status": "CANONICAL_BINDING_BLOCKED", "reason": "SYNTHETIC_BLOCK"}
        )

    def test_historical_v1_runs_only_when_named(self):
        _code, _report, calls = self.run_cli("--historical", "v1")
        self.assertEqual(calls, [{"generation": "v1"}])

    def test_the_current_generation_is_not_a_historical_choice(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            _binding.main(["--authority-root", ".", "--manifest", "m.json", "--historical", "v2"])


if __name__ == "__main__":
    unittest.main()
