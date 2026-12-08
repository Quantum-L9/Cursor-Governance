"""Lane PE-A: target validation families, excluded writable scope, derived artifacts.

Spec: docs/campaigns/ci-core-analyze-01/lanes/PE-A.md (#1457-#1462, #1468, #1474).

* #1457-#1462: campaign validation missed lint, type check, generated-artifact,
  golden, governance-test, CodeQL and consumer checks CI ran. Every registered
  target now declares every family, as commands mapped to a named required CI
  check or as a waiver with a reason, and intake refuses a registry that does not.
* #1468: a worker path under .l9/ was ignored by Biome. Intake refuses a
  writable scope under any control or cache directory.
* #1474: a scope omitted the manifest its change regenerated. Intake refuses a
  task whose scope omits a derived artifact its generator rewrites.
"""

from __future__ import annotations

import copy
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PE_ROOT / "scripts/campaign_input.py"
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
REGISTRY = PE_ROOT / "registry/TARGET_VALIDATION_DEFAULTS.yaml"
GOV = "Quantum-L9/Cursor-Governance"
FAMILIES = [
    "lint",
    "typecheck",
    "generated",
    "golden",
    "governance_tests",
    "static_analysis",
    "consumer_tests",
]
PE_DOC = "environment/program-execution/docs/pe-a-note.md"
MANIFEST = "environment/program-execution/MANIFEST.json"
MANIFEST_CHECK = "python3 environment/program-execution/scripts/validate_manifest.py"


def _load():
    spec = importlib.util.spec_from_file_location("campaign_input_pe_a", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _core_check_name() -> str:
    """The org's central required check, read from its one source (core_contract)."""
    spec = importlib.util.spec_from_file_location(
        "core_contract_pe_a", PE_ROOT.parents[1] / "ops/scripts/core_contract.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.required_check_name()


def _source(paths: list[str], validations: list[str]) -> dict:
    document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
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


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        self.ci = _load()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.registry = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))

    def _preflight(self, document: dict) -> None:
        path = Path(self.tmp.name) / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        found = self.ci.classify(path)
        self.assertTrue(found.supported, found)
        self.ci.preflight(found)

    def _refusal(self, document: dict) -> str:
        with self.assertRaises(self.ci.CampaignInputRejected) as caught:
            self._preflight(document)
        return caught.exception.reason

    def _accepted_by_defaults(self, document: dict) -> None:
        try:
            self._preflight(document)
        except self.ci.CampaignInputRejected as exc:
            self.assertNotIn("TARGET_VALIDATION_DEFAULTS", exc.reason)
            self.assertNotIn("target validation defaults", exc.reason)
            self.assertNotIn("writable scope enters", exc.reason)

    def _use_registry(self, registry: dict) -> None:
        path = Path(self.tmp.name) / "registry.yaml"
        path.write_text(yaml.safe_dump(registry, sort_keys=False), encoding="utf-8")
        self.ci.TARGET_VALIDATION_DEFAULTS = path


class RegistryFamilyTests(_Base):
    def test_every_registered_target_declares_every_family(self) -> None:
        self.assertEqual(self.registry["families"], FAMILIES)
        self.assertIn(GOV, self.registry["targets"])
        for target, rule in self.registry["targets"].items():
            with self.subTest(target=target):
                self.assertEqual(sorted(rule["families"]), sorted(FAMILIES))
                for name, family in rule["families"].items():
                    if "waiver" in family:
                        self.assertTrue(family["waiver"].strip(), (target, name))
                    else:
                        self.assertTrue(family["required_check"].strip(), (target, name))
                        self.assertTrue(family["rules"], (target, name))

    def test_governance_typecheck_is_a_waiver_and_codeql_is_a_stand_in(self) -> None:
        families = self.registry["targets"][GOV]["families"]
        self.assertIn("advisory", families["typecheck"]["waiver"])
        static = families["static_analysis"]
        # The registry names CodeQL's required check; it must stay the one the
        # vendored Core contract declares, so a rename there fails here.
        self.assertEqual(static["required_check"], _core_check_name())
        self.assertIn("not equivalent", static["stand_in"].lower())
        self.assertIn("bandit -lll -q {path}", static["rules"][0]["commands"])

    def test_a_target_missing_a_family_is_refused(self) -> None:
        for name in FAMILIES:
            with self.subTest(family=name):
                registry = copy.deepcopy(self.registry)
                del registry["targets"][GOV]["families"][name]
                self._use_registry(registry)
                reason = self._refusal(_source(["docs/x.md"], ["test -s docs/x.md"]))
                self.assertIn(f"omits family {name!r}", reason)

    def test_a_family_neither_mapped_nor_waived_is_refused(self) -> None:
        cases = {
            "no required check": {"rules": [{"paths": ["*.py"], "commands": ["true"]}]},
            "empty waiver": {"waiver": "  "},
            "no rules": {"required_check": "Test Suite"},
            "waiver plus commands": {"waiver": "why", "required_check": "Test Suite"},
        }
        for label, family in cases.items():
            with self.subTest(case=label):
                registry = copy.deepcopy(self.registry)
                registry["targets"][GOV]["families"]["golden"] = family
                self._use_registry(registry)
                reason = self._refusal(_source(["docs/x.md"], ["test -s docs/x.md"]))
                self.assertIn("target validation defaults are incomplete", reason)

    def test_an_incomplete_unrelated_target_still_refuses_every_campaign(self) -> None:
        registry = copy.deepcopy(self.registry)
        registry["targets"]["Quantum-L9/elsewhere"] = {"families": {"lint": {"waiver": "x"}}}
        self._use_registry(registry)
        reason = self._refusal(_source(["docs/x.md"], ["test -s docs/x.md"]))
        self.assertIn("Quantum-L9/elsewhere omits family 'typecheck'", reason)

    def test_a_v1_registry_is_refused(self) -> None:
        registry = copy.deepcopy(self.registry)
        registry["schema"] = "l9.pe-target-validation-defaults/v1"
        self._use_registry(registry)
        reason = self._refusal(_source(["docs/x.md"], ["test -s docs/x.md"]))
        self.assertIn("are not l9.pe-target-validation-defaults/v2", reason)


class FamilyObligationTests(_Base):
    PY = "ops/scripts/pe_a_probe.py"

    def test_a_python_task_owes_lint_governance_tests_and_the_codeql_stand_in(self) -> None:
        reason = self._refusal(_source([self.PY], [f"python3 -m pytest -q {self.PY}"]))
        for owed in (
            f"ruff check --no-cache {self.PY} (lint, Lint and Type Check)",
            f"ruff format --check --no-cache {self.PY} (lint, Lint and Type Check)",
            "python3 ops/scripts/validate_python_contract.py (governance_tests, Test Suite)",
            f"bandit -lll -q {self.PY} (static_analysis, {_core_check_name()})",
        ):
            self.assertIn(owed, reason)
        self.assertNotIn("mypy", reason)

    def test_a_python_task_declaring_every_owed_command_passes(self) -> None:
        self._accepted_by_defaults(
            _source(
                [self.PY],
                [
                    f"ruff check --no-cache {self.PY}",
                    f"ruff format --check --no-cache {self.PY}",
                    "python3 ops/scripts/validate_python_contract.py",
                    f"bandit -lll -q {self.PY}",
                ],
            )
        )

    def test_a_golden_source_owes_its_golden_suite(self) -> None:
        path = "autonomy/notes.md"
        reason = self._refusal(_source([path], [f"test -s {path}"]))
        self.assertIn("python3 -m pytest -q autonomy/tests/golden (golden, Test Suite)", reason)

    def test_a_glob_outside_every_rule_directory_owes_no_directory_rule(self) -> None:
        # docs/** can write a .py file, so it owes the *.py families, but it
        # shares no directory with rules/, skills/, commands/ or autonomy/.
        reason = self._refusal(_source(["docs/campaigns/**"], ["test -d docs/campaigns"]))
        self.assertIn("ruff check --no-cache docs/campaigns (lint", reason)
        for absent in ("RULES-MANIFEST", "skill-registry", "COMMANDS_MANIFEST", "golden"):
            self.assertNotIn(absent, reason)

    def test_a_glob_pinned_to_a_non_python_extension_owes_nothing(self) -> None:
        self._accepted_by_defaults(_source(["docs/campaigns/**/*.md"], ["test -d docs/campaigns"]))


class DerivedArtifactScopeTests(_Base):
    def test_a_scope_omitting_the_manifest_its_change_regenerates_is_refused(self) -> None:
        reason = self._refusal(_source([PE_DOC], [f"test -s {PE_DOC}", MANIFEST_CHECK]))
        self.assertIn("omit derived artifacts", reason)
        self.assertIn(f"TASK-001: {MANIFEST} (generated)", reason)

    def test_the_generator_check_is_owed_too(self) -> None:
        reason = self._refusal(_source([PE_DOC, MANIFEST], [f"test -s {PE_DOC}"]))
        self.assertIn(f"{MANIFEST_CHECK} (generated, governance-self-check)", reason)
        self.assertNotIn("omit derived artifacts", reason)

    def test_a_scope_carrying_the_manifest_and_its_check_passes(self) -> None:
        self._accepted_by_defaults(
            _source([PE_DOC, MANIFEST], [f"test -s {PE_DOC}", MANIFEST_CHECK])
        )

    def test_a_glob_scope_covering_the_manifest_passes(self) -> None:
        docs = "environment/program-execution/*.json"
        self._accepted_by_defaults(_source([PE_DOC, docs], [f"test -s {PE_DOC}", MANIFEST_CHECK]))

    def test_the_rules_manifest_is_owed_for_a_rule_change(self) -> None:
        rule = "rules/77-pe-a-probe.mdc"
        reason = self._refusal(_source([rule], [f"test -s {rule}"]))
        for output in ("rules/RULES-MANIFEST.json", "rules/RULES-MANIFEST.yaml"):
            self.assertIn(f"TASK-001: {output} (generated)", reason)

    def test_core_is_not_a_manifest_input(self) -> None:
        core = "environment/program-execution/core/program-execution-controller-template/x.md"
        self._accepted_by_defaults(_source([core], [f"test -s {core}"]))


class ExcludedWritableScopeTests(_Base):
    def test_a_writable_scope_under_each_excluded_directory_is_refused(self) -> None:
        cases = {
            ".l9": ".l9/pec/out.md",
            ".cursor-commands": ".cursor-commands/commands/x.md",
            ".git": ".git/hooks/pre-commit",
            ".venv": ".venv/lib/x.py",
            "node_modules": "web/node_modules/pkg/index.js",
            "__pycache__": "ops/scripts/__pycache__/x.cpython-312.pyc",
        }
        for directory, path in cases.items():
            with self.subTest(directory=directory):
                reason = self._refusal(_source([path], [f"test -s {path}"]))
                self.assertIn("writable scope enters", reason)
                self.assertIn(f"(under {directory}/)", reason)

    def test_a_glob_into_an_excluded_directory_is_refused(self) -> None:
        reason = self._refusal(_source([".l9/**"], ["test -d .l9"]))
        self.assertIn("(under .l9/)", reason)

    def test_names_that_only_resemble_an_excluded_directory_pass(self) -> None:
        for path in (".github/pe-a.md", "docs/.gitignore-notes.md", "docs/l9/x.md"):
            with self.subTest(path=path):
                self._accepted_by_defaults(_source([path], [f"test -s {path}"]))


if __name__ == "__main__":
    unittest.main()


# --- auditor-contributed criteria (audit of PR #1617 @ 9a6bd16c, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). Spec task 3 (#1468): intake refuses a writable scope
# under .l9/, .cursor-commands/, .git/, .venv/, node_modules/ or __pycache__/. The Controller
# reads a glob entry as every path `fnmatchcase` matches (pec/contracts.py), so a glob
# segment that matches an excluded directory name is a scope under that directory. Each
# entry below was accepted at the audited head. The producer satisfies these by changing
# the candidate, never by editing this section.
# AUDITOR-SECTION-BEGIN


class AuditExcludedScopeGlobTests(_Base):
    ENTRIES = (
        "?l9/state.json",
        ".[l]9/state.json",
        ".l?/state.json",
        ".g?t/description.md",
        "node_module?/pkg/readme.md",
        ".cursor-command[s]/notes.md",
        "docs/__pycache_?/x.md",
    )

    def test_audit_a_glob_segment_matching_an_excluded_directory_is_refused(self) -> None:
        for entry in self.ENTRIES:
            with self.subTest(entry=entry):
                reason = self._refusal(_source([entry], []))
                self.assertIn("writable scope enters", reason)

    def test_audit_a_glob_segment_that_cannot_match_one_is_not_refused_for_it(self) -> None:
        self._accepted_by_defaults(_source(["docs/?otes.md"], []))


# AUDITOR-SECTION-END


# --- auditor-contributed criteria, round 2 (CTO scope call on #1617, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). A broad glob such as `**/*.md` stays accepted at
# intake; the control directories are protected where the writing happens: the Controller
# refuses any worker write whose resolved path falls under .l9/, .cursor-commands/, .git/,
# .venv/, node_modules/ or __pycache__/, whatever glob granted it. A refusal is
# `path_allowed` returning False or raising ContractError. The producer satisfies these by
# changing the candidate, never by editing this section.
# AUDITOR-SECTION-2-BEGIN

_AUDIT2_PEC_SCRIPTS = PE_ROOT / "core/program-execution-controller-template/scripts"


def _audit2_contracts():
    """``pec.contracts`` imported as part of its package (it uses relative imports)."""
    sys.path.insert(0, str(_AUDIT2_PEC_SCRIPTS))
    try:
        from pec import contracts  # noqa: PLC0415
    finally:
        sys.path.remove(str(_AUDIT2_PEC_SCRIPTS))
    return contracts


class AuditControllerControlDirectoryWriteTests(unittest.TestCase):
    WRITES = (
        ".l9/x.md",
        ".cursor-commands/x.md",
        ".git/x.md",
        ".venv/x.md",
        "node_modules/x.md",
        "__pycache__/x.md",
    )

    def setUp(self) -> None:
        self.contracts = _audit2_contracts()

    def _allowed(self, path: str, patterns: list[str]) -> bool:
        try:
            return self.contracts.path_allowed(path, patterns)
        except self.contracts.ContractError:
            return False

    def test_audit2_a_glob_scope_does_not_grant_a_control_directory_write(self) -> None:
        for path in self.WRITES:
            with self.subTest(path=path):
                self.assertFalse(self._allowed(path, ["**/*.md", "*"]), path)

    def test_audit2_the_same_glob_still_grants_an_ordinary_write(self) -> None:
        self.assertTrue(self._allowed("docs/x.md", ["**/*.md"]))


# AUDITOR-SECTION-2-END
