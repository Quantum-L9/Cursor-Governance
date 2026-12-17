"""Ledger contract for campaign CU-HARVEST-12-17.

Every tests/campaigns/cu_harvest_12_17/*/findings.jsonl row must validate against
schema l9.cu-harvest.finding/v1, carry exactly one disposition, cite local
evidence whose sha256 matches the committed bytes, reference an existing cause
when it carries ``repeat_of``, and contain no dollar amounts or "billed" text
(CI minutes are wall-clock runner minutes, never cost).
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = Path(__file__).resolve().parent / "cu_harvest_12_17"
SCHEMA_PATH = CAMPAIGN / "schema" / "finding.schema.json"
DOLLAR = re.compile(r"\$\s?\d")
BILLED = re.compile(r"\bbilled\b", re.IGNORECASE)
DISPOSITIONS = {"ROUTED", "MEASURED", "PARKED"}


def _validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def _ledgers() -> list[Path]:
    return sorted(CAMPAIGN.glob("*/findings.jsonl"))


def _rows(path: Path) -> list[dict]:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            pytest.fail(f"{path}:{number}: not JSON: {exc}")
    return rows


def row_errors(row: dict, validator: Draft202012Validator, root: Path = REPO_ROOT) -> list[str]:
    """Return every contract violation for one ledger row (empty means valid)."""
    errors = [f"schema: {e.message} at {list(e.absolute_path)}" for e in validator.iter_errors(row)]
    disposition = row.get("disposition")
    if not isinstance(disposition, dict) or disposition.get("type") not in DISPOSITIONS:
        errors.append("row has no disposition (ROUTED, MEASURED or PARKED)")
    for item in row.get("evidence") or []:
        if not isinstance(item, dict):
            continue
        where = str(item.get("path_or_url", ""))
        if re.match(r"^https?://", where):
            continue
        local = root / where
        if not local.is_file():
            errors.append(f"evidence path missing: {where}")
            continue
        actual = hashlib.sha256(local.read_bytes()).hexdigest()
        if actual != item.get("sha256"):
            errors.append(f"evidence sha256 differs: {where} is {actual}")
    text = json.dumps(row, ensure_ascii=False)
    if DOLLAR.search(text):
        errors.append("row contains a dollar amount")
    if BILLED.search(text):
        errors.append('row contains "billed"')
    return errors


def ledger_errors(path: Path) -> list[str]:
    validator = _validator()
    rows = _rows(path)
    errors: list[str] = []
    ids = [r.get("id") for r in rows]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        errors.append(f"duplicate id {dup}")
    known = set(ids)
    for row in rows:
        rid = row.get("id")
        errors += [f"{rid}: {e}" for e in row_errors(row, validator)]
        parent = row.get("repeat_of")
        if parent is not None and parent not in known:
            errors.append(f"{rid}: repeat_of {parent} names no row in this ledger")
    return errors


def test_schema_is_valid_draft_2020_12() -> None:
    _validator()


def test_at_least_one_ledger_is_committed() -> None:
    assert _ledgers(), "no tests/campaigns/cu_harvest_12_17/*/findings.jsonl found"


@pytest.mark.parametrize("ledger", _ledgers(), ids=lambda p: p.parent.name)
def test_committed_ledger_satisfies_contract(ledger: Path) -> None:
    assert _rows(ledger), f"{ledger} is empty"
    assert ledger_errors(ledger) == []


@pytest.mark.parametrize("ledger", _ledgers(), ids=lambda p: p.parent.name)
def test_deleting_a_disposition_fails(ledger: Path) -> None:
    validator = _validator()
    row = copy.deepcopy(_rows(ledger)[0])
    del row["disposition"]
    errors = row_errors(row, validator)
    assert any("no disposition" in e for e in errors)


def test_evidence_sha_mismatch_and_cost_text_fail(tmp_path: Path) -> None:
    validator = _validator()
    (tmp_path / "e.json").write_text("{}", encoding="utf-8")
    row = {
        "id": "L1-probe",
        "lane": "L1",
        "subject": {"repo": "o/r", "kind": "run", "ref": "1", "sha": "UNKNOWN"},
        "class": "unknown",
        "evidence": [{"kind": "file", "path_or_url": "e.json", "sha256": "0" * 64}],
        "source_bound": False,
        "owner": "o/r",
        "disposition": {"type": "PARKED", "reason": "billed $5"},
        "unknowns": [],
    }
    errors = row_errors(row, validator, root=tmp_path)
    assert any("sha256 differs" in e for e in errors)
    assert any("dollar" in e for e in errors)
    assert any("billed" in e for e in errors)
    row["evidence"][0]["path_or_url"] = "absent.json"
    assert any("missing" in e for e in row_errors(row, validator, root=tmp_path))
