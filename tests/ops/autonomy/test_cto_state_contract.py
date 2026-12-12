"""CTO-STATE-BACKEND: the l9-state consumer contract and its aggregate payload schemas.

The aggregates carry Cursor-Governance's meaning into l9-state, so a successor resuming
from State must be able to do everything the local ledger allowed. These tests hold the
schemas to that: a decision in the campaign aggregate is the ledger's decision, field for
field (review finding on #2041: dropping ``options`` lost what an answer key meant).
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
STATE_DIR = REPO_ROOT / "governance" / "cto-mode" / "state"
LEDGER = json.loads(
    (REPO_ROOT / "governance" / "cto-mode" / "schemas" / "decisions.schema.json").read_text()
)
CAMPAIGN = json.loads((STATE_DIR / "schemas" / "campaign-aggregate.schema.json").read_text())

DECISION = {
    "id": "D1",
    "asked_at": "2026-12-12T01:00:00Z",
    "question": "Ship it?",
    "options": [{"key": "A", "text": "yes"}, {"key": "B", "text": "no"}],
    "recommended": "A",
    "state": "answered",
    "answer": "A",
    "answered_at": "2026-12-12T01:05:00Z",
    "supersedes": None,
    "note": "ship it",
}


def _aggregate_decision() -> dict:
    return CAMPAIGN["properties"]["decisions"]["items"]


def test_the_aggregate_decision_is_the_ledger_decision_field_for_field() -> None:
    ledger = LEDGER["$defs"]["decision"]
    aggregate = _aggregate_decision()
    assert set(aggregate["properties"]) == set(ledger["properties"])
    assert set(aggregate["required"]) == set(ledger["required"])
    for name, spec in ledger["properties"].items():
        if "description" in spec:
            continue
        assert aggregate["properties"][name] == spec, name


def test_a_ledger_decision_round_trips_through_the_campaign_aggregate() -> None:
    jsonschema.validate(DECISION, {"$ref": "#/$defs/decision", "$defs": LEDGER["$defs"]})
    payload = {
        "kind": "cto.campaign",
        "grants_permission": False,
        "campaign": "c1",
        "cto_session": "session_x",
        "repos": ["Quantum-L9/Cursor-Governance"],
        "pool": [],
        "decisions": [DECISION],
    }
    jsonschema.validate(payload, CAMPAIGN)
    option = next(o for o in payload["decisions"][0]["options"] if o["key"] == "A")
    assert option["text"] == "yes"  # what the answer key meant survives


@pytest.mark.parametrize("name", ["campaign-aggregate", "lane-aggregate", "inbox-aggregate"])
def test_each_aggregate_schema_is_valid_and_grants_nothing(name: str) -> None:
    schema = json.loads((STATE_DIR / "schemas" / f"{name}.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    assert schema["properties"]["grants_permission"] == {"const": False}


def test_the_contract_names_every_record_kind_and_the_fallback_order() -> None:
    contract = yaml.safe_load((STATE_DIR / "consumer-contract.yaml").read_text())
    assert contract["grants_permission"] is False
    assert set(contract["record_kinds"]) == {
        "campaign",
        "lane",
        "pool_member",
        "decision",
        "message",
    }
    assert contract["fallback"]["order"] == ["state", "memory", "local"]
    for kind in ("campaign", "lane", "message"):
        assert (REPO_ROOT / contract["record_kinds"][kind]["schema_ref"]).is_file()
