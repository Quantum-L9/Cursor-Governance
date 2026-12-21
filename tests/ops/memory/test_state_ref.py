"""State–Memory Integration M3: a State revision cited losslessly from Memory."""

from __future__ import annotations

import ast
import json

import pytest

from ops.memory import agent_write as aw
from ops.memory import state_ref as sr

DIGEST = "a" * 64
OTHER = "b" * 64
STATE_REF = {
    "contract_version": "1.0",
    "object_id": "lane.STATE-MEMORY-INTEGRATION",
    "scope_ref": "l9.cto.campaign/campaign-state-convergence",
    "revision": 12,
    "state_digest": DIGEST,
    "schema_ref": "l9/cto-state-lane/v1",
    "schema_digest": "c" * 64,
    "lifecycle": "active",
}


def test_the_locator_round_trips_every_identity_field() -> None:
    revision = sr.StateRevision.from_state_ref(STATE_REF)
    text = revision.locator()
    assert text == (
        "state:l9.cto.campaign/campaign-state-convergence"
        f"|lane.STATE-MEMORY-INTEGRATION@12#{DIGEST}"
    )
    assert sr.parse(text) == revision


def test_a_scope_ref_containing_separators_still_parses() -> None:
    revision = sr.StateRevision("scope|with@odd#chars", "lane.x", 0, DIGEST)
    assert sr.parse(revision.locator()) == revision


def test_an_overlong_ref_is_refused_never_truncated() -> None:
    revision = sr.StateRevision("s" * 300, "lane.x", 1, DIGEST)
    with pytest.raises(sr.StateRefError, match="not truncated"):
        revision.locator()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("state_digest", "A" * 64),
        ("state_digest", "a" * 63),
        ("revision", -1),
        ("revision", True),
        ("object_id", "lane x"),
        ("object_id", "lane|x"),
        ("scope_ref", ""),
        ("scope_ref", "two\nlines"),
    ],
)
def test_an_unfaithful_ref_is_refused(field: str, value: object) -> None:
    with pytest.raises(sr.StateRefError):
        sr.StateRevision.from_state_ref({**STATE_REF, field: value})


def test_a_missing_field_is_refused() -> None:
    with pytest.raises(sr.StateRefError, match="missing state_digest"):
        sr.StateRevision.from_state_ref({k: v for k, v in STATE_REF.items() if k != "state_digest"})


@pytest.mark.parametrize(
    "text",
    ["state:", "state:no-object", "state:s|obj#" + DIGEST, "state:s|obj@x#" + DIGEST, "pr:1"],
)
def test_a_malformed_locator_is_refused(text: str) -> None:
    with pytest.raises(sr.StateRefError):
        sr.parse(text)


def _build(**extra: object) -> dict:
    return aw.build(
        namespace="quantum-l9",
        repository="Quantum-L9/Cursor-Governance",
        memory_class="insight",
        content="A fact learned while executing a State-backed lane",
        agent_id="claude-code",
        tags=["state-memory"],
        **extra,  # type: ignore[arg-type]
    )


def test_the_builder_puts_the_state_ref_in_source_id() -> None:
    payload = _build(state_ref=STATE_REF)
    assert payload["source_id"] == sr.StateRevision.from_state_ref(STATE_REF).locator()
    assert "state_ref" not in payload  # no new field reaches Memory


def test_the_builder_refuses_two_citations_and_overlong_refs() -> None:
    with pytest.raises(aw.AgentWriteError, match="not both"):
        _build(state_ref=STATE_REF, source_id="PR #1")
    with pytest.raises(aw.AgentWriteError, match="not truncated"):
        _build(state_ref={**STATE_REF, "scope_ref": "s" * 300})


def test_the_cli_accepts_a_state_ref(capsys: pytest.CaptureFixture[str], monkeypatch) -> None:
    monkeypatch.setattr(aw, "resolve_agent_id", lambda: "claude-code")
    code = aw.main(
        [
            "build",
            "--namespace",
            "quantum-l9",
            "--repository",
            "Quantum-L9/Cursor-Governance",
            "--class",
            "insight",
            "--content",
            "A fact learned while executing a State-backed lane",
            "--tag",
            "state-memory",
            "--agent-id",
            "claude-code",
            "--state-ref",
            json.dumps(STATE_REF),
        ]
    )
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["arguments"]["source_id"].startswith("state:")


class _Port:
    def __init__(self, result: object = None, exc: Exception | None = None) -> None:
        self.result, self.exc, self.calls = result, exc, []

    def call(self, action: str, request: dict) -> dict:
        self.calls.append((action, request))
        if self.exc:
            raise self.exc
        return self.result  # type: ignore[return-value]


def _read(digest: str = DIGEST, payload_status: str = "present", revision: int = 12) -> dict:
    return {
        "contract_version": "1.0",
        "state_ref": {**STATE_REF, "state_digest": digest, "revision": revision},
        "payload_status": payload_status,
        "payload": {"secret": "never returned"} if payload_status == "present" else None,
    }


REV = sr.StateRevision.from_state_ref(STATE_REF)


@pytest.mark.parametrize(
    ("port", "outcome"),
    [
        (_Port(_read()), sr.Resolution.RESOLVED),
        (_Port(_read(payload_status="erased")), sr.Resolution.ERASED),
        (_Port(_read(digest=OTHER)), sr.Resolution.DIGEST_MISMATCH),
        (_Port(_read(revision=13)), sr.Resolution.DIGEST_MISMATCH),
        (_Port({"status": "failed", "code": "OBJECT_NOT_FOUND"}), sr.Resolution.NOT_FOUND),
        (_Port({"status": "failed", "code": "SCOPE_FORBIDDEN"}), sr.Resolution.FORBIDDEN),
        (_Port({"status": "failed", "code": "SOMETHING_ELSE"}), sr.Resolution.UNKNOWN),
        (_Port(exc=TimeoutError()), sr.Resolution.UNAVAILABLE),
        (_Port("not a mapping"), sr.Resolution.UNKNOWN),
    ],
)
def test_resolution_reports_each_outcome_distinctly(port: _Port, outcome: sr.Resolution) -> None:
    result = sr.resolve(port, REV)
    assert result.outcome is outcome
    assert not hasattr(result, "payload")  # the State payload never crosses into Memory


def test_resolution_reads_exactly_the_cited_revision() -> None:
    port = _Port(_read())
    sr.resolve(port, REV)
    assert port.calls == [
        (
            "state.get",
            {
                "contract_version": "1.0",
                "object_id": "lane.STATE-MEMORY-INTEGRATION",
                "scope_ref": "l9.cto.campaign/campaign-state-convergence",
                "revision": 12,
            },
        )
    ]


def test_the_module_holds_no_transport_and_no_memory_fallback() -> None:
    with open(sr.__file__, encoding="utf-8") as source:
        tree = ast.parse(source.read())
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert imported <= {"__future__", "re", "collections.abc", "dataclasses", "enum", "typing"}
