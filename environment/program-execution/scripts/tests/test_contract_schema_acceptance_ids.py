"""The Controller's contract schemas accept the verification mechanisms the compiler binds.

Witness pec-witness-wp3 (PEC execution renaissance, 2026-12-13): a real worker
wrote the one declared file and every verify gate passed except ``contract``.
The rendered contract's ``verification_mechanisms`` carried the
``acceptance_ids`` that ``compile_campaign_source.py`` emits (W1-3, #1803), and
``task-contract.schema.json`` did not allow the key. The contract gate fails
closed on a schema violation, so every task of every compiled campaign failed
verification whatever its worker did.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import jsonschema
import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
CONTROLLER = PE_ROOT / "core/program-execution-controller-template"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


CCS = _load(
    "compile_campaign_source_contract_schema", PE_ROOT / "scripts/compile_campaign_source.py"
)


def _compiled_mechanisms(tmp_path: Path) -> list[dict[str, Any]]:
    src = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
    source = tmp_path / "CAMPAIGN_SOURCE.yaml"
    source.write_text(yaml.safe_dump(src, sort_keys=False), encoding="utf-8")
    proof = tmp_path / "stack-proof.json"
    proof.write_text(
        json.dumps(
            {
                "schema": "l9.program-execution.stack-proof.v1",
                "campaign_id": src["metadata"]["campaign_id"],
                "status": "pass",
                "tools": [],
                "fetched_at": "2026-12-09T00:00:00Z",
                "validator": {"ok": True, "errors": []},
            }
        ),
        encoding="utf-8",
    )
    CCS.compile_source(source, tmp_path / "blueprint", stack_proof=proof)
    scripts = CONTROLLER / "scripts"
    sys.path.insert(0, str(scripts))
    try:
        from pec.blueprint import build_program_lock
    finally:
        sys.path.remove(str(scripts))
    lock = build_program_lock(tmp_path / "blueprint")
    task = next(item for item in lock["tasks"] if item["id"] == "TASK-001")
    return list(task["verification_mechanisms"])


def _item_schema(name: str) -> dict[str, Any]:
    schema = json.loads(
        (CONTROLLER / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8")
    )
    return schema["properties"]["verification_mechanisms"]["items"]


def test_the_compiled_lock_carries_acceptance_ids(tmp_path: Path) -> None:
    mechanisms = _compiled_mechanisms(tmp_path)
    assert any("acceptance_ids" in item for item in mechanisms), mechanisms


def test_the_rendered_contract_schema_admits_the_compiled_mechanisms(tmp_path: Path) -> None:
    for item in _compiled_mechanisms(tmp_path):
        jsonschema.validate(item, _item_schema("task-contract"))


def test_the_source_contract_schema_admits_the_compiled_mechanisms(tmp_path: Path) -> None:
    for item in _compiled_mechanisms(tmp_path):
        jsonschema.validate(item, _item_schema("source-contract"))


def test_an_unknown_mechanism_key_is_still_refused() -> None:
    item = {
        "id": "VAL-1",
        "method": "command",
        "command_or_inspection": "true",
        "environment": "repo",
        "expected_result": "PASS",
        "acceptance_ids": ["ACC-1"],
        "unexpected": True,
    }
    for name in ("source-contract", "task-contract"):
        try:
            jsonschema.validate(item, _item_schema(name))
        except jsonschema.ValidationError:
            continue
        raise AssertionError(f"{name} accepted an unknown key")


def test_both_contract_schemas_match_the_task_card_binding() -> None:
    cards = json.loads(
        (
            PE_ROOT / "core/program-execution-blueprint-template/schemas/task-cards.schema.json"
        ).read_text(encoding="utf-8")
    )

    def find(node: Any) -> dict[str, Any] | None:
        if isinstance(node, dict):
            if "acceptance_ids" in node and isinstance(node["acceptance_ids"], dict):
                return node["acceptance_ids"]
            for value in node.values():
                hit = find(value)
                if hit is not None:
                    return hit
        elif isinstance(node, list):
            for value in node:
                hit = find(value)
                if hit is not None:
                    return hit
        return None

    expected = find(cards)
    assert expected is not None
    shape = {k: v for k, v in expected.items() if k != "description"}
    for name in ("source-contract", "task-contract"):
        got = _item_schema(name)["properties"]["acceptance_ids"]
        assert {k: v for k, v in got.items() if k != "description"} == shape, name
