"""PE-COMPILER (FACTORY-RELIABILITY-01) finding (d): the lane-spec template stays current.

A PEC lane spec is a ``campaign-source.v2`` document, written from
``templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml``. The template drifted from
the grammar the compiler enforces: it never showed ``targets[].base_ref``, so a
continuation lane's author guessed a spelling (``main``, ``#12``, an unquoted
commit prefix) that intake or compile then refused. The template must validate
against the compile schema, pass intake preflight, and show base_ref in the one
spelling both sides accept.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

PE_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
README = PE_ROOT / "templates/campaign-source-v2/README.md"
SCHEMA = PE_ROOT / "core/shared/schemas/campaign-source.schema.json"
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _base_ref_pattern() -> str:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    return schema["properties"]["targets"]["items"]["properties"]["base_ref"]["pattern"]


def test_the_template_validates_against_the_compile_schema() -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
    errors = [error.message for error in Draft202012Validator(schema).iter_errors(document)]
    assert errors == []


def test_the_template_passes_intake_preflight() -> None:
    intake = _load("campaign_input_template_currency", PE_ROOT / "scripts/campaign_input.py")
    classification = intake.classify(TEMPLATE)
    assert classification.kind is intake.CampaignInputKind.CAMPAIGN_SOURCE_V2
    assert intake.preflight(classification) == []


def _documented_base_refs(text: str) -> list[str]:
    return re.findall(r"^\s*#\s*base_ref:\s*\"([^\"]*)\"", text, flags=re.MULTILINE)


def test_the_template_shows_base_ref_in_the_spelling_both_sides_accept() -> None:
    examples = _documented_base_refs(TEMPLATE.read_text(encoding="utf-8"))
    assert examples, "the template's targets[] must show the base_ref spelling"
    grammar = re.compile(_base_ref_pattern())
    stack = _load("campaign_stack_template_currency", PE_ROOT / "scripts/campaign_stack.py")
    for example in examples:
        assert grammar.search(example), example
        document = {"targets": [{"id": "TARGET-001", "base_ref": example}]}
        assert stack.declared_stack(document)["declared"] == example


def test_the_template_is_not_itself_stacked() -> None:
    document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
    assert all("base_ref" not in target for target in document["targets"])


def test_the_readme_names_the_base_ref_spelling() -> None:
    text = README.read_text(encoding="utf-8")
    assert "base_ref" in text and "pull/<N>/head" in text
