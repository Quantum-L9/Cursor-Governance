"""A target's required validations are a default, not an author's memory.

l9-graphiti-memory#274: worker code passed task validation (pytest only) and
failed the repository CI lint gate, because no campaign author had added the
linter the CI runs. registry/TARGET_VALIDATION_DEFAULTS.yaml now declares the
validations a task must carry for the paths it may write, and preflight
refuses a source that omits one, before anything is created.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PE_ROOT / "scripts/campaign_input.py"
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
MEMORY = "Quantum-L9/l9-graphiti-memory"
PY = "tests/unit/test_probe.py"


def _load():
    spec = importlib.util.spec_from_file_location("campaign_input_target_defaults", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _memory_source(*, paths: list[str], validations: list[str]) -> dict:
    document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
    document["metadata"]["intended_host"] = MEMORY
    document["program"]["target_repository_id"] = MEMORY
    target = document["targets"][0]
    target.update(repository_id=MEMORY, authority_owner=MEMORY)
    task = document["tasks"][0]
    task["paths"] = paths
    task["validation"] = [
        {
            "id": f"VAL-{index:03d}",
            "method": "command",
            "command_or_inspection": command,
            "environment": "repo_local",
            "expected_result": "PASS",
        }
        for index, command in enumerate(validations, 1)
    ]
    return document


class TargetValidationDefaultsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ci = _load()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _preflight(self, document: dict) -> None:
        path = Path(self.tmp.name) / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        found = self.ci.classify(path)
        self.assertTrue(found.supported, found)
        self.ci.preflight(found)

    def test_the_registry_declares_the_memory_targets_lint_gate(self) -> None:
        # Lane PE-A moved the lint gate into the target's `lint` family.
        (rule,) = self.ci._target_validation_defaults()[MEMORY]["families"]["lint"]["rules"]
        self.assertEqual(rule["paths"], ["*.py"])
        self.assertEqual(rule["commands"], ["ruff check --no-cache {path}"])
        self.assertEqual(rule["exact_path_commands"], ["ruff format --check --no-cache {path}"])

    def test_a_python_task_without_the_lint_gate_is_refused(self) -> None:
        document = _memory_source(paths=[PY], validations=[f"python -m pytest -q {PY}"])
        with self.assertRaises(self.ci.CampaignInputRejected) as caught:
            self._preflight(document)
        reason = caught.exception.reason
        self.assertIn(f"ruff check --no-cache {PY}", reason)
        self.assertIn(f"ruff format --check --no-cache {PY}", reason)

    def test_a_python_task_with_the_lint_gate_passes_the_default(self) -> None:
        document = _memory_source(
            paths=[PY],
            validations=[
                f"ruff check --no-cache {PY}",
                f"ruff format --check --no-cache {PY}",
                f"python -m pytest -q {PY}",
            ],
        )
        try:
            self._preflight(document)
        except self.ci.CampaignInputRejected as exc:  # pragma: no cover - failure detail
            self.assertNotIn("TARGET_VALIDATION_DEFAULTS", exc.reason)

    def test_a_non_python_path_needs_no_lint_gate(self) -> None:
        document = _memory_source(paths=["docs/notes.md"], validations=["test -s docs/notes.md"])
        try:
            self._preflight(document)
        except self.ci.CampaignInputRejected as exc:  # pragma: no cover - failure detail
            self.assertNotIn("TARGET_VALIDATION_DEFAULTS", exc.reason)

    def test_an_unregistered_target_is_unaffected(self) -> None:
        # The template's own target (Cursor-Governance) is registered since lane
        # PE-A, so the unregistered case names a repository the registry lacks.
        document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
        unregistered = "Quantum-L9/unregistered-probe"
        self.assertNotIn(unregistered, self.ci._target_validation_defaults())
        document["metadata"]["intended_host"] = unregistered
        document["program"]["target_repository_id"] = unregistered
        document["targets"][0].update(repository_id=unregistered, authority_owner=unregistered)
        document["tasks"][0]["paths"] = ["scripts/probe.py"]
        document["tasks"][0]["validation"][0]["command_or_inspection"] = "test -s scripts/probe.py"
        try:
            self._preflight(document)
        except self.ci.CampaignInputRejected as exc:  # pragma: no cover - failure detail
            self.assertNotIn("TARGET_VALIDATION_DEFAULTS", exc.reason)

    def test_a_glob_scope_owes_the_gate_on_its_literal_directory(self) -> None:
        cases = {
            "src/l9_graphite_memory/**": "src/l9_graphite_memory",
            "src/**/*.py": "src",
            "tests/unit/test_*.py": "tests/unit",
            "*.py": ".",
            "**": ".",
        }
        for entry, root in cases.items():
            with self.subTest(entry=entry):
                self.assertEqual(self.ci._lint_target(entry, ["*.py"]), root)
                # A glob owes ruff check on its directory, not format --check:
                # that directory holds files the task did not write.
                document = _memory_source(
                    paths=[entry], validations=[f"ruff check --no-cache {root}"]
                )
                try:
                    self._preflight(document)
                except self.ci.CampaignInputRejected as exc:  # pragma: no cover - detail
                    self.assertNotIn("TARGET_VALIDATION_DEFAULTS", exc.reason)

    def test_a_scope_that_cannot_write_python_owes_nothing(self) -> None:
        for entry in ("docs/**/*.md", "docs/notes.md", "src/pkg/py.typed", "data/*.json"):
            with self.subTest(entry=entry):
                self.assertIsNone(self.ci._lint_target(entry, ["*.py"]))

    def test_a_missing_registry_is_refused_not_read_as_no_rules(self) -> None:
        document = _memory_source(paths=[PY], validations=[f"python -m pytest -q {PY}"])
        self.ci.TARGET_VALIDATION_DEFAULTS = Path(self.tmp.name) / "absent.yaml"
        with self.assertRaises(self.ci.CampaignInputRejected) as caught:
            self._preflight(document)
        self.assertIn("target validation defaults unreadable", caught.exception.reason)


if __name__ == "__main__":
    unittest.main()
