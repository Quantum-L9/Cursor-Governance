"""REUSE-ATTRIB: CG's record_reuse producer sends the ADR-110 attribution fields.

l9-graphiti-memory #297 (MEM-I7) found that Cursor-Governance sends none of the
five attribution fields on ``record_reuse``, so no reuse event is attributed to
any stage. The contract is memory ADR-110, shipped on memory ``main`` by #290
(``f16fbbedd``): ``MemoryReuseEvent`` gains ``retrieval_ref``, ``delivery_ref``,
``influence_ref``, ``action_ref`` and ``benefit_ref``, each an optional
evidence reference of 1..2048 characters, and an absent field means "not
established".

The one CG producer is ``ReuseRecorder.finalize_outcome``
(``environment/agents/generated-data/retrieval/reuse_recorder.py``); selection
and injection stay local (ADR-110 Decision 4). These tests prove each field the
producer can evidence is sent, from its own recorded fact, and that nothing is
defaulted.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
RECORDER = ROOT / "environment/agents/generated-data/retrieval/reuse_recorder.py"

#: The field names and bound of memory ``main`` #290 (``f16fbbedd``,
#: ``contracts/generated_data.py``), which the pinned 3.4.5 package predates.
MEMORY_290_FIELDS = (
    "retrieval_ref",
    "delivery_ref",
    "influence_ref",
    "action_ref",
    "benefit_ref",
)
MEMORY_290_MAX_LENGTH = 2048


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


recorder_mod = _load("reuse_attrib_reuse_recorder", RECORDER)
store_mod = recorder_mod.load_state_store_module()


class CapturingTransport:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def record(self, event: Any) -> dict[str, str]:
        self.events.append(dict(event))
        return {"status": "recorded"}


def _pending() -> Any:
    return recorder_mod.PendingReuse(
        record_id="6f1c2a52-6a6b-4c5a-9b0e-2f9f0d0b7a11",
        consumer=recorder_mod.ReuseIdentity(
            repository="Quantum-L9/Cursor-Governance",
            campaign_id="c",
            action_id="a",
            agent_id="g",
            role="verifier",
        ),
        context_pack_id="pack-1",
        query="task",
    )


def _finalization() -> Any:
    return recorder_mod.ReuseFinalization(
        outcome="reduced_discovery",
        evidence={"test": True},
        correction_required=False,
        validity_confirmed=True,
    )


@pytest.fixture
def recorder(tmp_path: Path) -> tuple[Any, CapturingTransport]:
    transport = CapturingTransport()
    store = store_mod.PipelineStateStore(tmp_path / "pipeline.sqlite3")
    return recorder_mod.ReuseRecorder(store, transport=transport), transport


def _sent(transport: CapturingTransport) -> dict[str, Any]:
    assert len(transport.events) == 1
    return transport.events[0]


def test_full_ladder_sends_retrieval_delivery_and_influence(recorder) -> None:
    rec, transport = recorder
    pending = _pending()
    selected = rec.record_selection(pending, evidence={"selection_hash": "h"})
    injected = rec.record_injection(pending, evidence={"attached": True})
    result = rec.finalize_outcome(pending, _finalization())

    event = _sent(transport)
    assert event["retrieval_ref"] == selected.event_id
    assert event["delivery_ref"] == injected.event_id
    assert event["influence_ref"] == result.event_id == event["event_id"]


def test_unevidenced_fields_are_absent_never_defaulted(recorder) -> None:
    rec, transport = recorder
    rec.finalize_outcome(_pending(), _finalization())

    event = _sent(transport)
    assert event["influence_ref"] == event["event_id"]
    for name in ("retrieval_ref", "delivery_ref", "action_ref", "benefit_ref"):
        assert name not in event, f"{name} has no recorded source and must be absent"


def test_selection_alone_gives_retrieval_without_delivery(recorder) -> None:
    rec, transport = recorder
    pending = _pending()
    selected = rec.record_selection(pending, evidence={})
    rec.finalize_outcome(pending, _finalization())

    event = _sent(transport)
    assert event["retrieval_ref"] == selected.event_id
    assert "delivery_ref" not in event


def test_fields_match_the_memory_contract(recorder) -> None:
    rec, transport = recorder
    pending = _pending()
    rec.record_selection(pending, evidence={})
    rec.record_injection(pending, evidence={})
    rec.finalize_outcome(pending, _finalization())
    event = _sent(transport)

    assert recorder_mod.REUSE_ATTRIBUTION_FIELDS == MEMORY_290_FIELDS
    assert recorder_mod.EVIDENCE_REF_MAX_LENGTH == MEMORY_290_MAX_LENGTH
    sent = [name for name in event if name.endswith("_ref")]
    assert sent == [n for n in MEMORY_290_FIELDS if n in sent], "ladder order"
    for name in sent:
        assert name in MEMORY_290_FIELDS
        assert isinstance(event[name], str)
        assert 1 <= len(event[name]) <= MEMORY_290_MAX_LENGTH


def test_event_validates_against_the_installed_memory_schema(recorder) -> None:
    """The bound package (ops/config/memory-binding.json) accepts the event.

    3.4.5 predates #290 and admits the fields as extra keys; a package that
    declares them (``REUSE_ATTRIBUTION_FIELDS``) must read back exactly ours.
    """

    contracts = pytest.importorskip("l9_graphite_memory.contracts.generated_data")
    rec, transport = recorder
    pending = _pending()
    rec.record_selection(pending, evidence={})
    rec.record_injection(pending, evidence={})
    rec.finalize_outcome(pending, _finalization())
    event = _sent(transport)

    model = contracts.MemoryReuseEvent.model_validate(event)
    expected = {n: event[n] for n in MEMORY_290_FIELDS if n in event}
    if hasattr(contracts, "REUSE_ATTRIBUTION_FIELDS"):
        assert tuple(contracts.REUSE_ATTRIBUTION_FIELDS) == MEMORY_290_FIELDS
        assert model.attribution() == expected
    else:
        assert {n: getattr(model, n, None) for n in expected} == expected


CALLER_FIELDS = ("action_ref", "benefit_ref")


def _finalization_with(**refs: Any) -> Any:
    return recorder_mod.ReuseFinalization(
        outcome="reduced_discovery",
        evidence={"test": True},
        correction_required=False,
        validity_confirmed=True,
        **refs,
    )


@pytest.mark.parametrize("name", CALLER_FIELDS)
def test_caller_ref_absent_stays_absent(recorder, name: str) -> None:
    rec, transport = recorder
    rec.finalize_outcome(_pending(), _finalization_with(**{name: None}))
    assert name not in _sent(transport)


@pytest.mark.parametrize("name", CALLER_FIELDS)
def test_caller_ref_valid_passes_through_verbatim(recorder, name: str) -> None:
    rec, transport = recorder
    value = {"action_ref": "Quantum-L9/Cursor-Governance#1650", "benefit_ref": "ci:run/123"}[name]
    rec.finalize_outcome(_pending(), _finalization_with(**{name: value}))
    event = _sent(transport)
    assert event[name] == value
    other = next(n for n in CALLER_FIELDS if n != name)
    assert other not in event, "one caller field never implies the other"


def test_both_caller_refs_in_ladder_order(recorder) -> None:
    rec, transport = recorder
    pending = _pending()
    rec.record_selection(pending, evidence={})
    rec.record_injection(pending, evidence={})
    rec.finalize_outcome(
        pending, _finalization_with(action_ref="commit:abc", benefit_ref="verdict:1")
    )
    event = _sent(transport)
    assert [n for n in event if n.endswith("_ref")] == list(MEMORY_290_FIELDS)


@pytest.mark.parametrize("name", CALLER_FIELDS)
@pytest.mark.parametrize(
    "bad",
    ["", "x" * (MEMORY_290_MAX_LENGTH + 1), 7, True, {"ref": "x"}],
    ids=["empty", "too-long", "int", "bool", "object"],
)
def test_caller_ref_invalid_is_rejected(recorder, name: str, bad: Any) -> None:
    rec, transport = recorder
    with pytest.raises(ValueError, match=name):
        _finalization_with(**{name: bad})
    assert transport.events == []


def test_caller_ref_at_the_bound_is_accepted(recorder) -> None:
    rec, transport = recorder
    value = "x" * MEMORY_290_MAX_LENGTH
    rec.finalize_outcome(_pending(), _finalization_with(action_ref=value))
    assert _sent(transport)["action_ref"] == value


def test_cli_passes_caller_refs_through_and_omits_absent(tmp_path: Path, monkeypatch) -> None:
    import json

    captured: list[dict[str, Any]] = []

    class Capture:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def record(self, event: Any) -> dict[str, str]:
            captured.append(dict(event))
            return {"status": "recorded"}

    monkeypatch.setattr(recorder_mod, "CommandReuseTransport", Capture)
    monkeypatch.chdir(tmp_path)
    payload = {
        "record_id": "6f1c2a52-6a6b-4c5a-9b0e-2f9f0d0b7a11",
        "consumer": {
            "repository": "r",
            "campaign_id": "c",
            "action_id": "a",
            "agent_id": "g",
            "role": "verifier",
        },
        "use": {"context_pack_id": "p", "query": "q"},
        "outcome": "reduced_discovery",
        "occurred_at": "2026-12-08T00:00:00Z",
        "action_ref": "commit:abc",
    }
    (tmp_path / "event.json").write_text(json.dumps(payload), encoding="utf-8")
    code = recorder_mod.main(
        ["--database", str(tmp_path / "db.sqlite3"), "--event", "event.json", "--command", "x"]
    )
    assert code == 0
    assert captured[0]["action_ref"] == "commit:abc"
    assert "benefit_ref" not in captured[0]
