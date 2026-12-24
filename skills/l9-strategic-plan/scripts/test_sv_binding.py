"""Synthetic orchestration tests. These do not constitute independent canonical replay."""

import contextlib
import io
import json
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
                "producer_identity": {"compiler": "l9-semantic-compiler"},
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
            "producer_identity": {"compiler": "l9-semantic-compiler"},
            "governing_coordinates": {
                "revision": self.lock["admission_revision"],
                "repository": REPO,
            },
        }
        (self.root / "composed.json").write_text(json.dumps(comp))
        (self.root / "composed.receipt.json").write_text(json.dumps(comp_receipt))
        self.flush()

    def flush(self):
        self.manifest_path = self.root / "manifest.json"
        self.manifest_path.write_text(json.dumps(self.manifest))

    def run_fake(self):
        return verify_binding(
            self.root,
            self.manifest_path,
            engine=self.engine,
            lock_path=self.lock_path,
            generation=self.GENERATION,
        )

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
        with self.assertRaisesRegex(BindingBlocked, "WRONG_PROFILE"):
            self.run_fake()

    def test_reject_composition_missing_namespace(self):
        p = self.root / "composed.json"
        d = json.loads(p.read_text())
        d["payload"].pop("contracts")
        p.write_text(json.dumps(d))
        with self.assertRaisesRegex(BindingBlocked, "NAMESPACED_PAYLOAD_COVERAGE"):
            self.run_fake()

    def test_reject_composition_wrong_component_digest(self):
        p = self.root / "composed.json"
        d = json.loads(p.read_text())
        d["components"][0]["projection_digest"] = "sha256:" + "0" * 64
        p.write_text(json.dumps(d))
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
            verify_binding(
                self.root,
                self.manifest_path,
                lock_path=self.lock_path,
                generation=self.GENERATION,
            )


class CurrentGenerationTests(BindingTests):
    """V2 is current law. The orchestration tests use a synthetic copy of the shipped lock so
    the fake engine's digests match; the shipped lock itself is checked separately."""

    GENERATION = CURRENT_GENERATION

    def lock_path_for(self):
        shipped = Path(_binding.__file__).resolve().parents[1] / GENERATIONS["v2"]["lock_rel"]
        lock = json.loads(shipped.read_text())
        lock["status"] = "synthetic_test_lock_not_admission_evidence"
        lock["producer_projection_digests"] = {c: "sha256:" + "b" * 64 for c in SOURCE_CLASSES}
        lock["producer_composition_digest"] = "sha256:" + "c" * 64
        path = Path(self.tmp.name) / "synthetic-v2-lock.json"
        path.write_text(json.dumps(lock))
        return path

    def test_lock_matches_admitted_not_retired_laws(self):
        self.assertEqual(set(self.lock["new_global_invariants"]), {"L9-SV-001", "L9-SV-002"})
        self.assertEqual(self.lock["release"], "v3.55.0")
        self.assertEqual(
            self.lock["admission_revision"], "88f6f96c2c1d7b61d7be3ede05df603f2174110b"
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
