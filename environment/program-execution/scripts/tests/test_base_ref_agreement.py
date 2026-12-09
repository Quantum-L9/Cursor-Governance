"""PE-COMPILER (FACTORY-RELIABILITY-01) base_ref: one spelling, one meaning, both sides.

Master handoff #1710, "PE defects" item 1: ``targets[].base_ref`` was accepted by
``campaign_input`` (whose preflight reads it through ``campaign_stack``) but
rejected by the ``compile_campaign_source`` schema. ``campaign_stack`` stripped
and lower-cased the value and stringified a YAML integer, so ``" pull/12/head"``,
``ABCDEF1`` and ``base_ref: 1234567`` passed intake and failed compile; and the
schema's ``$`` let ``"pull/12/head\\n"`` through while intake read it as clean.

The schema is the grammar's one source. ``campaign_stack`` reads its pattern, and
every spelling is accepted by both sides or refused by both, verbatim.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator

PE_ROOT = Path(__file__).resolve().parents[2]
SCHEMA = PE_ROOT / "core/shared/schemas/campaign-source.schema.json"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


stack_mod = _load("campaign_stack_base_ref_agreement", PE_ROOT / "scripts/campaign_stack.py")


def _base_ref_schema() -> dict[str, Any]:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    return schema["properties"]["targets"]["items"]["properties"]["base_ref"]


def _schema_accepts(value: Any) -> bool:
    return not list(Draft202012Validator(_base_ref_schema()).iter_errors(value))


def _intake_accepts(value: Any) -> bool:
    document = {"targets": [{"id": "T1", "repository_id": "o/r", "base_ref": value}]}
    try:
        stack_mod.declared_stack(document)
    except stack_mod.StackError as exc:
        assert exc.code == "BASE_REF_INVALID", exc
        return False
    return True


SPELLINGS = [
    "pull/12/head",
    "pull/1/head",
    "abcdef1",
    "a" * 40,
    "ABCDEF1",
    " pull/12/head",
    "pull/12/head ",
    "pull/12/head\n",
    "abcdef1\n",
    "pull/012/head",
    "pull/0/head",
    "pull/12/head/",
    "refs/pull/12/head",
    "main",
    "origin/main",
    "#12",
    "abcdef",
    "a" * 41,
    1234567,
    "1234567",
]


@pytest.mark.parametrize("value", SPELLINGS, ids=repr)
def test_intake_and_compile_schema_agree_on_every_spelling(value: Any) -> None:
    assert _intake_accepts(value) == _schema_accepts(value), (
        f"base_ref {value!r}: intake {_intake_accepts(value)}, schema {_schema_accepts(value)}"
    )


@pytest.mark.parametrize("value", ["pull/12/head", "abcdef1", "a" * 40, "1234567"])
def test_canonical_spellings_pass_both_sides_verbatim(value: str) -> None:
    assert _schema_accepts(value)
    declaration = stack_mod.declared_stack(
        {"targets": [{"id": "T1", "repository_id": "o/r", "base_ref": value}]}
    )
    assert declaration is not None and declaration["declared"] == value


@pytest.mark.parametrize("value", ["ABCDEF1", " pull/12/head", "pull/12/head\n", 1234567], ids=repr)
def test_non_canonical_spellings_are_refused_on_both_sides(value: Any) -> None:
    assert not _schema_accepts(value)
    assert not _intake_accepts(value)


def test_a_yaml_integer_commit_prefix_is_refused_at_intake_not_at_compile() -> None:
    target = yaml.safe_load("base_ref: 1234567\n")
    assert target["base_ref"] == 1234567  # YAML reads an all-digit prefix as int
    assert not _intake_accepts(target["base_ref"])


def test_intake_reads_its_grammar_from_the_compile_schema() -> None:
    assert stack_mod.base_ref_pattern() == _base_ref_schema()["pattern"]


def test_empty_or_absent_base_ref_declares_no_stack() -> None:
    for target in ({"id": "T1"}, {"id": "T1", "base_ref": None}, {"id": "T1", "base_ref": ""}):
        assert stack_mod.declared_stack({"targets": [target]}) is None
