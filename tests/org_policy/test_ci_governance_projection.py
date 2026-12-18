from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "ops" / "scripts" / "validate_ci_governance_projection.py"
GOVERNANCE = ROOT / ".github" / "governance"

SPEC = importlib.util.spec_from_file_location("validate_ci_governance_projection", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
checker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = checker
SPEC.loader.exec_module(checker)


class CiGovernanceProjectionTests(unittest.TestCase):
    def _run(self, edit: Callable[[Path], None] | None = None, *, rehash: bool = True) -> int:
        """Run main() over a copy of the projections after ``edit``.

        ``rehash`` re-records local digests in the receipt, as an editor would.
        """
        with tempfile.TemporaryDirectory() as tmp:
            governance = Path(tmp) / "governance"
            shutil.copytree(GOVERNANCE, governance)
            if edit is not None:
                edit(governance)
            receipt_path = governance / "PROJECTION.json"
            if rehash and receipt_path.is_file():
                receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                for name, entry in receipt["files"].items():
                    if (governance / name).is_file():
                        entry["sha256"] = hashlib.sha256(
                            (governance / name).read_bytes()
                        ).hexdigest()
                receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
            with (
                mock.patch.object(checker, "GOVERNANCE", governance),
                mock.patch.object(checker, "RECEIPT", receipt_path),
                mock.patch("sys.stderr"),
                mock.patch("sys.stdout"),
            ):
                return checker.main()

    @staticmethod
    def _edit_json(name: str, change: Callable[[dict], None]) -> Callable[[Path], None]:
        def edit(governance: Path) -> None:
            path = governance / name
            document = json.loads(path.read_text(encoding="utf-8"))
            change(document)
            path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

        return edit

    def test_projections_match_core(self) -> None:
        self.assertEqual(checker.main(), 0)
        self.assertEqual(self._run(), 0)

    def test_weaker_release_without_overlay_is_refused(self) -> None:
        def weaken(document: dict) -> None:
            document.pop("overlay")
            document["profiles"]["release"]["strict"] = False

        self.assertEqual(self._run(self._edit_json("execution-profiles.yaml", weaken)), 1)

    def test_weaker_release_with_lying_overlay_is_refused(self) -> None:
        def weaken(document: dict) -> None:
            document["overlay"]["upstream_strict"]["release"] = False
            document["profiles"]["release"]["strict"] = False

        self.assertEqual(self._run(self._edit_json("execution-profiles.yaml", weaken)), 1)

    def test_undeclared_allowed_events_edit_is_refused(self) -> None:
        def widen(document: dict) -> None:
            document["profiles"]["release"]["allowed_events"] = ["push", "workflow_dispatch"]

        self.assertEqual(self._run(self._edit_json("execution-profiles.yaml", widen)), 1)

    def test_undeclared_field_in_unoverlaid_file_is_refused(self) -> None:
        def relax(document: dict) -> None:
            document["defaults"]["release"] = "advisory"

        self.assertEqual(self._run(self._edit_json("rule-modes.yaml", relax)), 1)

    def test_strict_overlay_must_be_stricter(self) -> None:
        def loosen(document: dict) -> None:
            document["profiles"]["pr_fast"]["strict"] = "maybe"

        self.assertEqual(self._run(self._edit_json("execution-profiles.yaml", loosen)), 1)

    def test_tampered_vendored_core_source_is_refused(self) -> None:
        def tamper(document: dict) -> None:
            source = json.loads(document["files"]["execution-profiles.yaml"]["core_source"])
            source["profiles"]["release"]["strict"] = False
            document["files"]["execution-profiles.yaml"]["core_source"] = json.dumps(source)

        self.assertEqual(self._run(self._edit_json("PROJECTION.json", tamper), rehash=False), 1)

    def test_unrehashed_local_edit_is_refused(self) -> None:
        def note(document: dict) -> None:
            document["note"] = "edited"

        edit = self._edit_json("waivers.yaml", note)
        self.assertEqual(self._run(edit, rehash=False), 1)

    def test_malformed_and_empty_inputs_fail_closed(self) -> None:
        self.assertEqual(
            self._run(lambda g: (g / "waivers.yaml").write_text("", encoding="utf-8")), 1
        )
        self.assertEqual(
            self._run(lambda g: (g / "waivers.yaml").write_text("[]", encoding="utf-8")), 1
        )
        self.assertEqual(
            self._run(
                lambda g: (g / "PROJECTION.json").write_text("{", encoding="utf-8"), rehash=False
            ),
            1,
        )
        self.assertEqual(self._run(lambda g: (g / "PROJECTION.json").unlink(), rehash=False), 1)

    @staticmethod
    def _point_sdk_policy(name: str, policy: dict) -> Callable[[Path], None]:
        """Write ``policy`` as ``name`` and point every profile's sdk_policy at it."""

        def edit(governance: Path) -> None:
            (governance / name).write_text(json.dumps(policy, indent=2) + "\n", encoding="utf-8")
            path = governance / "quality-thresholds.yaml"
            document = json.loads(path.read_text(encoding="utf-8"))
            for profile in document["profiles"].values():
                profile["sdk_policy"] = name
            path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

        return edit

    @staticmethod
    def _core_policy() -> dict:
        receipt = json.loads((GOVERNANCE / "PROJECTION.json").read_text(encoding="utf-8"))
        return json.loads(receipt["sdk_policy_source"]["core_source"])

    def test_sdk_policy_with_weaker_default_is_refused(self) -> None:
        weak = {"schema": "l9.finding-policy/v1", "defaults": {"mode": "advisory"}, "rules": {}}
        self.assertEqual(self._run(self._point_sdk_policy("weak-policy.yaml", weak)), 1)

    def test_sdk_policy_demoting_a_rule_below_core_is_refused(self) -> None:
        policy = self._core_policy()
        rule_id = next(iter(policy["rules"]))
        policy["rules"][rule_id]["mode"] = "shadow"
        self.assertEqual(self._run(self._point_sdk_policy("demoted-policy.yaml", policy)), 1)

    def test_sdk_policy_adding_a_rule_below_core_default_is_refused(self) -> None:
        policy = self._core_policy()
        policy["rules"]["new.rule"] = {"policy_key": "new", "mode": "disabled"}
        self.assertEqual(self._run(self._point_sdk_policy("added-policy.yaml", policy)), 1)

    def test_sdk_policy_with_unknown_mode_fails_closed(self) -> None:
        policy = self._core_policy()
        policy["defaults"]["mode"] = "lenient"
        self.assertEqual(self._run(self._point_sdk_policy("unknown-policy.yaml", policy)), 1)

    def test_sdk_policy_equal_to_core_is_accepted(self) -> None:
        self.assertEqual(self._run(self._point_sdk_policy("copy.yaml", self._core_policy())), 0)

    def test_unresolved_default_is_weaker_under_a_non_strict_profile(self) -> None:
        def loosen(document: dict) -> None:
            document["profiles"]["pr_fast"]["strict"] = False

        def edit(governance: Path) -> None:
            self._edit_json("execution-profiles.yaml", loosen)(governance)

        # The shipped policy defaults to unresolved; without strict it no longer
        # fails a run, so it is weaker than Core's blocking default.
        self.assertEqual(self._run(edit), 1)

    def test_missing_vendored_core_sdk_policy_fails_closed(self) -> None:
        def drop(document: dict) -> None:
            del document["sdk_policy_source"]

        self.assertEqual(self._run(self._edit_json("PROJECTION.json", drop)), 1)


if __name__ == "__main__":
    unittest.main()
