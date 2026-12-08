"""compile_campaign_source carries the PE-B declared verify checks to task cards.

Lane PE-B (campaign ci-core-analyze-01; #1449, #1450, #1465). Spec:
docs/campaigns/ci-core-analyze-01/lanes/PE-B.md. `invariant_paths`,
`git_blob_equals` and `declared_pins` are declared on a campaign-source task and
must reach the compiled TASK_CARDS.yaml verbatim, where the controller's
Source Contract draft picks them up. A malformed declaration is refused by the
schemas that own each stage.
"""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import jsonschema
import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
SOURCE = PE_ROOT / "campaigns/bounded-replanning-v1/CAMPAIGN_SOURCE.yaml"
SCHEMAS = {
    "campaign-source": PE_ROOT / "core/shared/schemas/campaign-source.schema.json",
    "task-cards": PE_ROOT
    / "core/program-execution-blueprint-template/schemas/task-cards.schema.json",
    "source-contract": PE_ROOT
    / "core/program-execution-controller-template/schemas/source-contract.schema.json",
    "task-contract": PE_ROOT
    / "core/program-execution-controller-template/schemas/task-contract.schema.json",
}
PIN = "a" * 64
DECLARED = {
    "invariant_paths": ["tests/goldens/registry.golden.json"],
    "git_blob_equals": [
        {"path": "vendor/spec.md", "source": "git:acme/authority@" + "b" * 40 + ":spec.md"}
    ],
    "declared_pins": ["sha256:" + PIN, "c" * 40],
}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_existing = _load(
    "compile_declared_checks_existing", Path(__file__).with_name("test_compile_campaign_source.py")
)


class CompileDeclaredChecksTests(unittest.TestCase):
    def setUp(self) -> None:
        self.compiler = _load(
            "compile_campaign_source_declared", PE_ROOT / "scripts/compile_campaign_source.py"
        )
        self.validator = _load(
            "validate_blueprint_declared",
            PE_ROOT / "core/program-execution-blueprint-template/scripts/validate_blueprint.py",
        )

    def _compile(self, source: dict) -> dict:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "CAMPAIGN_SOURCE.yaml"
            path.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
            target = Path(raw) / "blueprint"
            self.compiler.compile_source(
                path, target, stack_proof=_existing._pass_proof(Path(raw) / "stack-proof.json")
            )
            errors = self.validator.validate(target, "template")
            self.assertEqual(errors, [], msg="\n".join(errors))
            return yaml.safe_load((target / "TASK_CARDS.yaml").read_text(encoding="utf-8"))

    def test_declared_checks_reach_the_task_card_verbatim(self) -> None:
        source = _existing._with_declared_scope(yaml.safe_load(SOURCE.read_text(encoding="utf-8")))
        source["tasks"][0].update(json.loads(json.dumps(DECLARED)))
        cards = self._compile(source)
        card = next(item for item in cards["tasks"] if item["id"] == "TASK-001")
        for field, value in DECLARED.items():
            self.assertEqual(card[field], value, field)
        other = [item for item in cards["tasks"] if item["id"] != "TASK-001"]
        for item in other:
            for field in DECLARED:
                self.assertNotIn(field, item)

    def test_absent_declarations_carry_nothing(self) -> None:
        source = _existing._with_declared_scope(yaml.safe_load(SOURCE.read_text(encoding="utf-8")))
        cards = self._compile(source)
        for item in cards["tasks"]:
            for field in DECLARED:
                self.assertNotIn(field, item)

    def test_every_owning_schema_accepts_the_well_formed_fields(self) -> None:
        for name, path in SCHEMAS.items():
            schema = json.loads(path.read_text(encoding="utf-8"))
            for field, value in DECLARED.items():
                with self.subTest(schema=name, field=field):
                    node = _property_node(schema, field)
                    jsonschema.validate(value, node)

    def test_malformed_fields_are_rejected_by_every_owning_schema(self) -> None:
        malformed = {
            "invariant_paths": [[], ["/etc/passwd"], ["../escape"], ["goldens/*.json"], [""]],
            "git_blob_equals": [
                [],
                [{"path": "a.md"}],
                [{"path": "a.md", "source": "repo@rev:path"}],
                [{"path": "a.md", "source": "git:repo@rev:p", "extra": 1}],
                [{"path": "/abs.md", "source": "git:repo@rev:p"}],
            ],
            "declared_pins": [[], ["xyz"], ["sha256:" + "A" * 64], ["d" * 39], [PIN, PIN]],
        }
        for name, path in SCHEMAS.items():
            schema = json.loads(path.read_text(encoding="utf-8"))
            for field, cases in malformed.items():
                node = _property_node(schema, field)
                for case in cases:
                    with self.subTest(schema=name, field=field, value=case):
                        with self.assertRaises(jsonschema.ValidationError):
                            jsonschema.validate(case, node)


def _property_node(schema: dict, field: str) -> dict:
    """The schema node for `field` wherever its owning object declares it."""
    stack: list = [schema]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            props = node.get("properties")
            if isinstance(props, dict) and field in props and "git_sources" in props:
                return props[field]
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    raise AssertionError(f"{field} is not declared beside git_sources")


if __name__ == "__main__":
    unittest.main()
