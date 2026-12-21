"""CTO-STATE-BACKEND: the l9-state consumer contract and its aggregate payload schemas.

The aggregates carry Cursor-Governance's meaning into l9-state, so a successor resuming from
State must be able to do everything the local ledger allowed (PR audit F04). The campaign
aggregate therefore carries the whole ledger: ``campaign_record`` is campaign.json and
``decisions_record`` is decisions.json, and these tests hold the aggregate's definitions equal
to the ledger schemas, so a field added to the ledger cannot be silently dropped from State.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
STATE_DIR = REPO_ROOT / "governance" / "cto-mode" / "state"
LEDGER_DIR = REPO_ROOT / "governance" / "cto-mode" / "schemas"
CAMPAIGN_LEDGER = json.loads((LEDGER_DIR / "campaign.schema.json").read_text())
DECISIONS_LEDGER = json.loads((LEDGER_DIR / "decisions.schema.json").read_text())
AGGREGATE = json.loads((STATE_DIR / "schemas" / "campaign-aggregate.schema.json").read_text())


def _body(schema: dict) -> dict:
    return {k: v for k, v in schema.items() if k not in ("$schema", "$id", "$defs")}


def test_the_aggregate_carries_campaign_json_field_for_field() -> None:
    defs = AGGREGATE["$defs"]
    assert defs["campaign_record"] == _body(CAMPAIGN_LEDGER)
    for name, spec in CAMPAIGN_LEDGER["$defs"].items():
        assert defs[name] == spec, name


def test_the_aggregate_carries_decisions_json_field_for_field() -> None:
    defs = AGGREGATE["$defs"]
    assert defs["decisions_record"] == _body(DECISIONS_LEDGER)
    assert defs["decision"] == DECISIONS_LEDGER["$defs"]["decision"]
    for field in ("options", "recommended", "asked_at", "supersedes", "supersede_target"):
        assert field in defs["decision"]["properties"], field
    for field in ("retracted_at", "retracted_reason", "superseded_by"):
        assert field in defs["decision"]["properties"], field


def test_a_full_ledger_validates_as_a_campaign_aggregate() -> None:
    campaign = {
        "schema": "l9.cto-campaign/v1",
        "grants_permission": False,
        "campaign": "c1",
        "cto_session": "session_x",
        "repos": ["Quantum-L9/Cursor-Governance"],
        "pool": [
            {"agent": "a", "session": "session_a", "lane": "L1", "state": "working", "prs": [7]}
        ],
        "train": None,
        "checkin": {"cadence_min": 10, "last_tick_at": None, "last_digest": None},
        "updated_at": "2026-12-12T01:00:00Z",
    }
    decisions = {
        "schema": "l9.cto-decisions/v1",
        "grants_permission": False,
        "decisions": [
            {
                "id": "D1",
                "asked_at": "2026-12-12T01:00:00Z",
                "question": "Ship it?",
                "options": [{"key": "A", "text": "yes"}],
                "recommended": "A",
                "state": "answered",
                "answer": "A",
                "answered_at": "2026-12-12T01:05:00Z",
                "supersedes": None,
            }
        ],
    }
    jsonschema.validate(campaign, CAMPAIGN_LEDGER)
    jsonschema.validate(decisions, DECISIONS_LEDGER)
    payload = {
        "kind": "cto.campaign",
        "grants_permission": False,
        "campaign": "c1",
        "campaign_record": campaign,
        "decisions_record": decisions,
    }
    jsonschema.validate(payload, AGGREGATE)


@pytest.mark.parametrize(
    "name",
    [
        "campaign-aggregate",
        "lane-aggregate",
        "inbox-aggregate",
        "session-aggregate",
        "ledger-aggregate",
        "reservations-aggregate",
    ],
)
def test_each_aggregate_schema_is_valid_and_grants_nothing(name: str) -> None:
    schema = json.loads((STATE_DIR / "schemas" / f"{name}.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    assert schema["properties"]["grants_permission"] == {"const": False}


def test_the_contract_names_every_record_kind_and_the_backend_authority() -> None:
    contract = yaml.safe_load((STATE_DIR / "consumer-contract.yaml").read_text())
    assert contract["grants_permission"] is False
    assert set(contract["record_kinds"]) == {
        "campaign",
        "lane",
        "pool_member",
        "decision",
        "message",
        "session",
        "ledger",
        "reservations",
    }
    # Switch on: State is the only authority and there is no fallback order at all.
    assert "fallback" not in contract
    authority = contract["backend_authority"]
    assert authority["state_backend_disabled"]["order"] == ["memory", "local"]
    assert authority["state_backend_enabled"]["authoritative_store"] == "State"
    assert authority["state_backend_enabled"]["consequential_mutations_require_state"] is True
    for cache in ("local_cache", "memory_snapshots", "github_registry"):
        assert not any(v is True for k, v in authority[cache].items() if "authoritative" in k)
    assert contract["switch"]["env"] == "L9_CTO_STATE_BACKEND"
    assert contract["switch"]["default"] == "off"
    for kind in ("campaign", "lane", "message", "session", "ledger", "reservations"):
        assert (REPO_ROOT / contract["record_kinds"][kind]["schema_ref"]).is_file()


def test_every_contract_document_is_one_states_catalog_can_admit() -> None:
    """l9-state admits a contract only as a JSON object identified by the sha256 of its bytes;
    a schema must be a valid draft 2020-12 schema and a retention policy must declare the ref its
    catalog entry names (l9-state src/l9_state/admission.py). A YAML retention document, which
    this consumer used to name, is refused there at node start."""
    import hashlib

    import cto_state_backend as backend

    for kind, ref in backend.SCHEMAS.items():
        raw = (REPO_ROOT / ref).read_bytes()
        document = json.loads(raw)
        assert isinstance(document, dict)
        jsonschema.Draft202012Validator.check_schema(document)
        assert backend.schema_digest(kind) == hashlib.sha256(raw).hexdigest()
    raw = (REPO_ROOT / backend.RETENTION_REF).read_bytes()
    policy = json.loads(raw)
    assert isinstance(policy, dict) and policy["ref"] == backend.RETENTION_REF
    assert policy["grants_permission"] is False
    assert backend.retention_digest() == hashlib.sha256(raw).hexdigest()
    contract = yaml.safe_load((STATE_DIR / "consumer-contract.yaml").read_text())
    assert contract["retention"]["ref"] == backend.RETENTION_REF
