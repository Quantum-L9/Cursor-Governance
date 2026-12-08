"""Declared generators reach the worker exactly, and only as declared (lane PEC-GENERATORS).

Spec: docs/campaigns/ci-core-analyze-01/lanes/PEC-GENERATORS.md. GATE-99's worker
could not reach `make lock` or `lock_semgrep.py`: its allowedTools carried only
validation commands and `write-from-git`. These tests pin the dispatch side:

* a declared generator is in allowedTools as one exact controller operation; an
  undeclared one is not, and the generator's own command line never is;
* a generator command that is also a validation command is refused, by the
  campaign-source validator (check-input), by every owning schema's validator
  entry point, and by the allow-list renderer (where it would become a raw
  grant);
* `network` is schema-owned at every stage and reaches the task card.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import jsonschema
import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = PE_ROOT / "core/program-execution-controller-template"
PEC = (CONTROLLER / "scripts/pec.py").resolve()
SOURCE = PE_ROOT / "campaigns/bounded-replanning-v1/CAMPAIGN_SOURCE.yaml"
TASK = "TASK-001"
WORKSPACE = "/srv/pec/runtime"
SCHEMAS = {
    "campaign-source": PE_ROOT / "core/shared/schemas/campaign-source.schema.json",
    "task-cards": PE_ROOT
    / "core/program-execution-blueprint-template/schemas/task-cards.schema.json",
    "source-contract": CONTROLLER / "schemas/source-contract.schema.json",
    "task-contract": CONTROLLER / "schemas/task-contract.schema.json",
}
VALIDATION = "python3 -m pytest -q tests/test_lock.py"
LOCK = {"command": "python3 tools/lock_semgrep.py", "outputs": ["requirements/semgrep.lock"]}


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _renderer() -> Any:
    # Appended, never prepended: `scripts` is a top-level name both Program
    # Execution and the repository root define (test_pe_scripts_package_binding).
    for path in (str(PE_ROOT), str(CONTROLLER / "scripts")):
        if path not in sys.path:
            sys.path.append(path)
    return _load("pec_generators_renderer", PE_ROOT / "adapters/claude-code/permission_renderer.py")


def _rendered(generators: list[dict[str, Any]]) -> dict[str, Any]:
    """The parts of a rendered contract the allow-list renderer reads."""
    base = f"python3 {PEC} "
    operations: list[dict[str, Any]] = [
        {
            "operation": "write-from-git",
            "command": f"{base}write-from-git {TASK} --workspace {WORKSPACE} --source x --dest y",
        }
    ]
    for index, generator in enumerate(generators):
        operations.append(
            {
                "operation": "run-generator",
                "command": (
                    f"{base}run-generator {TASK} --workspace {WORKSPACE} --generator {index}"
                ),
                "runs": generator["command"],
                "outputs": generator["outputs"],
            }
        )
    if not generators:
        operations.append(
            {"operation": "run-generator", "command": "none: this contract declares no generators"}
        )
    return {
        "task_id": TASK,
        "validation_commands": [VALIDATION],
        "generators": generators,
        "mediated_writes": {"rule": "r", "operations": operations},
    }


PROFILE = {"allowed_actions": ["inspect", "local_write"], "denied_actions": ["push"]}


class AllowedToolsCarryDeclaredGenerators(unittest.TestCase):
    def setUp(self) -> None:
        self.renderer = _renderer()

    def _allowed(self, generators: list[dict[str, Any]]) -> list[str]:
        return self.renderer.render_permissions(PROFILE, _rendered(generators))["allowed"]

    def _run_generator(self, index: int) -> str:
        command = f"python3 {PEC} run-generator {TASK} --workspace {WORKSPACE}"
        return f"Bash({command} --generator {index})"

    def test_a_declared_generator_is_in_allowed_tools(self) -> None:
        allowed = self._allowed([LOCK])
        self.assertIn(self._run_generator(0), allowed)

    def test_an_undeclared_generator_is_not(self) -> None:
        allowed = self._allowed([LOCK])
        self.assertNotIn(self._run_generator(1), allowed)
        self.assertEqual(sum("run-generator" in grant for grant in allowed), 1, allowed)
        without = self._allowed([])
        self.assertFalse(any("run-generator" in grant for grant in without), without)

    def test_the_generator_command_itself_is_never_granted(self) -> None:
        allowed = self._allowed([LOCK, {"command": "make lock", "outputs": ["requirements/**"]}])
        for grant in allowed:
            self.assertFalse(
                grant.startswith(("Bash(python3 tools/", "Bash(make", "Bash(python3 -m l9_ci")),
                grant,
            )
        # Nothing generic: every Bash grant is an exact command or a named git prefix.
        self.assertNotIn("Bash", allowed)
        self.assertFalse(any(grant in {"Bash(*)", "Bash(:*)"} for grant in allowed), allowed)

    def test_a_generator_that_is_also_a_validation_command_is_refused(self) -> None:
        contract = _rendered([{"command": VALIDATION, "outputs": ["requirements/**"]}])
        with self.assertRaisesRegex(ValueError, "validation command"):
            self.renderer.render_permissions(PROFILE, contract)


class CampaignSourceRefusesOverlap(unittest.TestCase):
    def setUp(self) -> None:
        self.compiler = _load(
            "compile_campaign_source_generators", PE_ROOT / "scripts/compile_campaign_source.py"
        )
        self.existing = _load(
            "compile_generators_existing",
            Path(__file__).with_name("test_compile_campaign_source.py"),
        )

    def _source(self, **declared: Any) -> dict[str, Any]:
        source = self.existing._with_declared_scope(
            yaml.safe_load(SOURCE.read_text(encoding="utf-8"))
        )
        task = source["tasks"][0]
        task["validation"] = [{"id": "VAL-LOCK", "method": "command", "command": VALIDATION}]
        task.update(json.loads(json.dumps(declared)))
        return source

    def test_a_generator_declared_as_a_validation_command_is_rejected(self) -> None:
        for command in (VALIDATION, "  python3  -m pytest   -q tests/test_lock.py "):
            with self.subTest(command=command):
                errors = self.compiler.validate_campaign_source(
                    self._source(generators=[{"command": command, "outputs": ["requirements/**"]}])
                )
                self.assertTrue(
                    any("tasks.0.generators.0" in e and "validation command" in e for e in errors),
                    errors,
                )

    def test_a_distinct_generator_with_a_network_host_is_admitted(self) -> None:
        declared = {**LOCK, "network": ["pypi.org"]}
        errors = self.compiler.validate_campaign_source(self._source(generators=[declared]))
        self.assertEqual(errors, [])

    def test_network_reaches_the_task_card(self) -> None:
        # A neutral tool name: the stack-proof binder reads tool names in task text.
        declared = {
            "command": "python3 tools/lock_index.py",
            "outputs": ["requirements/index.lock"],
            "network": ["pypi.org", "files.pythonhosted.org"],
        }
        source = self._source(generators=[declared])
        source["tasks"][0]["paths"] = sorted(
            set(source["tasks"][0].get("paths") or []) | {"requirements/index.lock"}
        )
        source["tasks"][0].pop("validation")
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "CAMPAIGN_SOURCE.yaml"
            path.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
            target = Path(raw) / "blueprint"
            self.compiler.compile_source(
                path, target, stack_proof=self.existing._pass_proof(Path(raw) / "proof.json")
            )
            cards = yaml.safe_load((target / "TASK_CARDS.yaml").read_text(encoding="utf-8"))
        card = next(item for item in cards["tasks"] if item["id"] == source["tasks"][0]["id"])
        self.assertEqual(card["generators"], [declared])


class EveryOwningSchemaDeclaresNetwork(unittest.TestCase):
    def test_well_formed_network_is_accepted(self) -> None:
        for name, path in SCHEMAS.items():
            node = _generators_node(json.loads(path.read_text(encoding="utf-8")))
            for value in ([LOCK], [{**LOCK, "network": ["pypi.org"]}]):
                with self.subTest(schema=name, value=value):
                    jsonschema.validate(value, node)

    def test_malformed_network_is_rejected(self) -> None:
        cases = [[], ["https://pypi.org"], ["*.pypi.org"], ["pypi.org", "pypi.org"], [""], ["a b"]]
        for name, path in SCHEMAS.items():
            node = _generators_node(json.loads(path.read_text(encoding="utf-8")))
            for network in cases:
                with self.subTest(schema=name, network=network):
                    with self.assertRaises(jsonschema.ValidationError):
                        jsonschema.validate([{**LOCK, "network": network}], node)


def _generators_node(schema: dict) -> dict:
    stack: list = [schema]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            props = node.get("properties")
            if isinstance(props, dict) and "generators" in props and "git_sources" in props:
                return props["generators"]
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    raise AssertionError("generators is not declared beside git_sources")


if __name__ == "__main__":
    unittest.main()
