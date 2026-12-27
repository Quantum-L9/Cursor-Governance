"""``strategic_plan.py admit``: the operator's typed instruction is the grant (ADR-0064).

Founder decision 2026-12-24: Strategic Authority for the Plan works "like architect and CTO".
``admit`` prints the Memory admission arguments for one revision only when every condition
holds, in the host session, and never writes. On the projection bound today the digest rules
and the authority-ref resolution are not declared, so the real path still refuses; the
emission is proven on a test-only projection that carries the proposed declarations.

What these tests do not claim. Every check ``admit`` makes is local, and an agent with a
shell can fabricate local files. The forgery tests below show which fabrications the local
checks catch, and that a hosted admission still needs the operator's event from the session's
own record. The check that does not depend on the acting process is the reader's
(``test_strategic_plan_retrieve.py``).
"""

from __future__ import annotations

import builtins
import io
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import operator_merge_instruction as omi  # noqa: E402
import strategic_plan  # noqa: E402
import strategic_plan_fixture as fx  # noqa: E402

from ops.memory import plan_write as pw  # noqa: E402

R1_ID = "00000000-0000-4000-8000-000000000001"
R2_ID = "00000000-0000-4000-8000-000000000002"
E1 = "e0000000-0000-4000-8000-000000000001"
E2 = "e0000000-0000-4000-8000-000000000002"
E3 = "e0000000-0000-4000-8000-000000000003"
pytestmark = pytest.mark.usefixtures("undeclared_plan_projection")
WRITE_SCHEMA = json.loads(
    (REPO / "ops/memory/schemas/l9.strategic-plan-write.v1.schema.json").read_text("utf-8")
)
WRITE_VALIDATOR = Draft202012Validator(WRITE_SCHEMA, format_checker=FormatChecker())


def active(_workspace: Path, _session: str | None) -> dict[str, Any]:
    return {"mode": "ACTIVE"}


def codes(result: dict[str, Any]) -> list[str]:
    return [reason.split(":", 1)[0] for reason in result["reasons"]]


class Case:
    """One admission attempt: r2 proposed over the admitted r1, everything in order.

    On a local host r1 was admitted on a local receipt that is still live. On a hosted
    session r1's manifest cites the operator's event ``E1``, and this admission's is ``E2``.
    """

    def __init__(
        self,
        tmp_path: Path,
        *,
        hosted: bool = False,
        schemas: tuple[dict, dict] | None = None,
        authority: dict[str, Any] | None = None,
    ) -> None:
        self.tmp = tmp_path
        self.home = tmp_path / "home"
        self.hosted = hosted
        self.schemas = schemas or fx.ruled_schemas()
        self.authority = authority or fx.ruled_authority()
        self.host = fx.HOSTED_HOST if hosted else fx.LOCAL_HOST
        self.r1 = fx.graph("r1")
        self.r2 = fx.graph("r2", "r1")
        self.candidate = fx.candidate_for(self.r2, self.r1)
        first = fx.candidate_for(self.r1, None)
        self.r1_records = fx.stored(self.r1, manifest_id=R1_ID, event_ref=E1 if hosted else None)
        self.bundle: Any = fx.bundle(self.r1_records)
        self.predecessor_events = [fx.event_envelope(fx.instruction_line(first), event_uuid=E1)]
        if not hosted:
            fx.type_instruction(self.home, fx.instruction_line(first), now=time.time() - 60)
            self.predecessor_events = []
        self.event: Any = strategic_plan.OMITTED

    @property
    def line(self) -> str:
        return fx.instruction_line(self.candidate)

    def grant(self, **kwargs: Any) -> dict[str, Any]:
        """The operator types the line: the hook records it, the host transcript carries it,
        and on a hosted session the event exists in the session's record."""
        (receipt,) = fx.type_instruction(self.home, self.line, **kwargs)
        if self.hosted:
            self.event = fx.event_envelope(self.line, event_uuid=E2)
        return receipt

    def admit(self, **over: Any) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "graph_schema": self.schemas[0],
            "candidate_schema": self.schemas[1],
            "authority_model": self.authority,
            "workspace": self.tmp,
            "predecessor_bundle": self.bundle,
            "predecessor_events": self.predecessor_events,
            "instruction_event": self.event,
            "key": fx.KEY,
            "agent_id": fx.AGENT,
            "host": self.host,
            "mode_status": active,
            "instruction": fx.local(self.home),
        }
        kwargs.update(over)
        return strategic_plan.admit(self.candidate, self.r2, **kwargs)


# --- the emission --------------------------------------------------------------------------


def test_a_hosted_admission_cites_the_operators_event(tmp_path: Path) -> None:
    case = Case(tmp_path, hosted=True)
    case.grant()
    result = case.admit()
    assert result["status"] == "ADMISSIBLE", result["reasons"]
    assert result["schema"] == "l9.strategic-plan-admission/v1"
    assert result["evidence"] == "operator_event"
    assert result["subject"] == {
        "plan_ref": fx.PLAN,
        "candidate_digest": case.candidate["candidate_digest"],
        "proposed_graph_digest": case.r2["graph_digest"],
    }
    assert result["authority_effect"] != "none"
    assert not list(WRITE_VALIDATOR.iter_errors(result["parts"]))
    pair = {"phase_lock": result["phase_lock"], "write_governed": result["write_governed"]}
    assert not list(WRITE_VALIDATOR.iter_errors(pair))
    write = result["write_governed"]
    assert write["idempotency_key"] == pw.manifest_key(fx.PLAN, f"{fx.PLAN}@r2")
    assert write["references"] == [R1_ID], "the predecessor manifest's record"
    assert "supersedes" not in write
    manifest = json.loads(write["content"])
    assert manifest["admission"] == result["admission"]
    cited = manifest["admission"]["operator_instruction"]
    assert set(cited) == {"host", "session_id", "event_ref", "recorded_at", "instruction_digest"}
    assert (cited["host"], cited["session_id"], cited["event_ref"]) == (
        "claude-code",
        fx.REMOTE,
        E2,
    )
    assert cited["instruction_digest"] == omi.instruction_digest(case.line)
    assert cited["recorded_at"].endswith("Z") and "T" in cited["recorded_at"]
    parts = [json.loads(item["content"]) for item in result["parts"]]
    assert pw.reassemble(manifest, parts) == case.r2


def test_a_local_admission_is_stamped_local_receipt_only(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant()
    result = case.admit()
    assert result["status"] == "ADMISSIBLE", result["reasons"]
    assert result["evidence"] == "local_receipt_only"
    cited = result["admission"]["operator_instruction"]
    assert (cited["session_id"], cited["event_ref"]) == (fx.SESSION, None)
    assert "only on this machine while the receipt is live" in result["claim"]


def test_admit_writes_no_file_starts_no_process_and_opens_no_socket(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case = Case(tmp_path, hosted=True)
    case.grant()
    store = omi.account_store_path()
    before = store.read_bytes()

    def forbidden(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("admit only prints arguments")

    real_open = builtins.open

    def read_only_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if any(flag in mode for flag in "wax+"):
            raise AssertionError(f"admit opened {file} for writing")
        return real_open(file, mode, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(builtins, "open", read_only_open)
        for target, name in (
            (Path, "write_text"),
            (Path, "write_bytes"),
            (Path, "mkdir"),
            (Path, "unlink"),
            (os, "replace"),
            (os, "rename"),
            (os, "remove"),
            (subprocess, "run"),
            (subprocess, "Popen"),
            (socket, "socket"),
            (socket, "create_connection"),
            (omi, "_write_store"),
        ):
            patch.setattr(target, name, forbidden)
        result = case.admit()
    assert result["status"] == "ADMISSIBLE", result["reasons"]
    assert store.read_bytes() == before, "the receipt is read, never consumed or rewritten"


def test_the_emitted_revision_verifies_and_the_instruction_cannot_be_replayed(
    tmp_path: Path,
) -> None:
    """D-9: after a successful write the store shows the new head, and the same instruction
    admits nothing again."""
    case = Case(tmp_path, hosted=True)
    case.grant()
    result = case.admit()
    after = fx.bundle(
        [
            *case.r1_records,
            *(fx.record(item) for item in result["parts"]),
            fx.record(result["write_governed"], R2_ID),
        ]
    )
    events = [*case.predecessor_events, case.event]
    out = strategic_plan.retrieve_verify(
        after,
        key=fx.KEY,
        graph_schema=case.schemas[0],
        candidate_schema=case.schemas[1],
        authority_model=case.authority,
        admission_events=events,
    )
    assert out["status"] == "VERIFIED", out["reasons"]
    assert out["revision"] == case.r2
    assert out["admission"]["verified_by"] == "operator_event"
    assert [step["record_id"] for step in out["lineage"]] == [R1_ID, R2_ID]
    again = case.admit(predecessor_bundle=after, predecessor_events=events)
    assert codes(again) == ["PREDECESSOR_NOT_CURRENT"]
    assert f"{fx.PLAN}@r2" in again["reasons"][0]


# --- a projection without the declarations refuses ---------------------------------------


def test_without_the_declared_rules_admit_refuses(tmp_path: Path) -> None:
    """Every local condition holds. A projection that declares no digest coverage rule
    and nothing a strategic_authority_ref resolves to, so nothing is emitted."""
    case = Case(tmp_path, hosted=True, schemas=fx.UNDECLARED, authority=fx.UNDECLARED_AUTHORITY)
    case.grant()
    result = case.admit()
    assert result["status"] == "REFUSED" and result["authority_effect"] == "none"
    assert set(codes(result)) == {
        "DIGEST_RULE_UNDECLARED",
        "STRATEGIC_AUTHORITY_REF_UNRESOLVED",
        "PREDECESSOR_NOT_CURRENT",
    }
    listed = " ".join(result["reasons"])
    assert fx.GRAPH_DIGEST_RULE in listed and fx.CANDIDATE_DIGEST_RULE in listed
    assert "GRAPH_DIGEST_UNBOUND" in listed, "the base cannot be verified either"
    assert not {"parts", "phase_lock", "write_governed"} & set(result)


def test_a_bound_projection_that_declares_a_rule_declares_the_one_the_code_reads() -> None:
    """True before and after the bundle is regenerated from Quantum-L9/.github v3.64.0: the
    committed projection either lacks these declarations or carries exactly these values."""
    declared = fx.BOUND_AUTHORITY["strategic_authority"].get(fx.AUTHORITY_RESOLUTION_KEY)
    absent = fx.BOUND_GRAPH["revision_rules"].get("absent_revision")
    assert declared in (None, fx.STRATEGIC_AUTHORITY)
    assert absent is None or {key: absent[key] for key in fx.ABSENT} == fx.ABSENT
    together = {
        declared is not None,
        absent is not None,
        fx.GRAPH_DIGEST_RULE in fx.BOUND_GRAPH["semantic_rules"],
        fx.CANDIDATE_DIGEST_RULE in fx.BOUND_CANDIDATE["semantic_rules"],
        set(fx.CANDIDATE_RULES) <= set(fx.BOUND_CANDIDATE["candidate_rules"]),
    }
    assert len(together) == 1, "one release admitted them, so a bundle holds all or none"
    assert strategic_plan.AUTHORITY_REF_RULE in fx.BOUND_GRAPH["semantic_rules"]


def test_on_the_committed_projection_admit_answers_by_what_it_declares(tmp_path: Path) -> None:
    """No rule here is written by a test: the committed bundle's own text decides. It refuses
    while the bundle predates Quantum-L9/.github v3.64.0 and admits an exact grant after."""
    bound = (fx.BOUND_GRAPH, fx.BOUND_CANDIDATE)
    case = Case(tmp_path, hosted=True, schemas=bound, authority=fx.BOUND_AUTHORITY)
    assert case.admit()["status"] == "REFUSED", "no operator instruction, whatever is declared"
    case.grant()
    declared = fx.AUTHORITY_RESOLUTION_KEY in fx.BOUND_AUTHORITY["strategic_authority"]
    result = case.admit()
    assert result["status"] == ("ADMISSIBLE" if declared else "REFUSED"), result["reasons"]


def test_the_rule_ids_in_the_code_are_the_admitted_ones() -> None:
    assert strategic_plan.GRAPH_DIGEST_RULE == fx.GRAPH_DIGEST_RULE
    assert strategic_plan.CANDIDATE_DIGEST_RULE == fx.CANDIDATE_DIGEST_RULE
    assert strategic_plan.EPISODE_DIGEST_RULE == fx.EPISODE_DIGEST_RULE
    assert strategic_plan.ONE_INITIAL_REVISION_RULE == fx.GRAPH_REVISION_RULES[1]
    assert strategic_plan.ABSENT_NOT_A_REVISION_RULE == fx.GRAPH_REVISION_RULES[2]
    assert (
        strategic_plan.INITIAL_CANDIDATE_RULE,
        strategic_plan.INITIAL_GRAPH_OMITS_PREDECESSOR_RULE,
        strategic_plan.NO_PREDECESSOR_REQUIRES_ABSENT_RULE,
        strategic_plan.ABSENT_CURRENT_RULE,
    ) == fx.CANDIDATE_RULES
    assert strategic_plan.ABSENT_REVISION_KEY == "absent_revision"
    assert pw.semantic_digest(None) == fx.ABSENT["graph_digest"]
    assert strategic_plan.AUTHORITY_RESOLUTION_KEY == fx.AUTHORITY_RESOLUTION_KEY
    assert strategic_plan.STRATEGIC_AUTHORITY_ID == fx.STRATEGIC_AUTHORITY


# --- the session and the mode ----------------------------------------------------------------


def test_the_session_is_the_host_session_and_no_other(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant()
    assert case.admit(session_id=fx.SESSION)["status"] == "ADMISSIBLE"
    other = case.admit(session_id="99999999-8888-7777-6666-555555555555")
    assert codes(other) == ["SESSION_NOT_HOST_SESSION"]
    nohost = strategic_plan.Host(session=None, hosted=False, remote_session="")
    unresolved = case.admit(host=nohost)
    assert "SESSION_NOT_HOST_SESSION" in codes(unresolved)
    assert "NO_OPERATOR_INSTRUCTION" in codes(unresolved)


def test_the_host_binding_comes_from_the_hosts_own_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in ("CURSOR_SESSION_ID", "CLAUDE_SESSION_ID", "CURSOR_CONVERSATION_ID"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", fx.SESSION)
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "true")
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", "cse_01PlannerActsHere00000000")
    assert strategic_plan.host_binding() == fx.HOSTED_HOST
    monkeypatch.delenv("CLAUDE_CODE_REMOTE")
    monkeypatch.delenv("CLAUDE_CODE_REMOTE_SESSION_ID")
    assert strategic_plan.host_binding() == fx.LOCAL_HOST


@pytest.mark.parametrize(
    "report",
    [
        {"mode": "OFF", "reason": "NOT_REQUESTED_IN_THIS_WORKSPACE"},
        {"mode": "OFF", "reason": "REQUESTED_IN_ANOTHER_SESSION"},
        {"mode": "BLOCKED", "reason": None},
        {"mode": "STALE", "reason": "MODE_CONTRACT_CHANGED_SINCE_REQUEST"},
        {"mode": "REJECTED", "reason": "STATE_UNREADABLE"},
    ],
)
def test_planner_mode_not_active(tmp_path: Path, report: dict[str, Any]) -> None:
    case = Case(tmp_path)
    case.grant()
    seen: list[str | None] = []

    def status(_workspace: Path, session: str | None) -> dict[str, Any]:
        seen.append(session)
        return report

    result = case.admit(mode_status=status)
    assert codes(result) == ["MODE_NOT_ACTIVE"]
    assert report["mode"] in result["reasons"][0]
    assert seen == [fx.SESSION], "the mode is evaluated for the host session only"


def test_an_active_mode_behind_a_newer_release_cannot_admit_a_plan(tmp_path: Path) -> None:
    """ADR-0065: a session keeps planning on the earlier release; a durable admission waits."""
    case = Case(tmp_path)
    case.grant()
    report = {"mode": "ACTIVE", "rebind_pending": [{"ref": "l9.projection/strategic-value@1"}]}
    result = case.admit(mode_status=lambda _w, _s: report)
    assert codes(result) == ["PROJECTIONS_NOT_CURRENT"]
    assert "l9.projection/strategic-value@1" in result["reasons"][0]


def test_the_real_mode_reader_reports_off_in_a_workspace_that_never_asked(
    tmp_path: Path,
) -> None:
    """``planner_mode.py status`` semantics: no request in this workspace is OFF."""
    report = strategic_plan.planner_mode_status(tmp_path, fx.SESSION)
    assert (report["mode"], report["reason"]) == ("OFF", "NOT_REQUESTED_IN_THIS_WORKSPACE")
    case = Case(tmp_path)
    case.grant()
    assert codes(case.admit(mode_status=None)) == ["MODE_NOT_ACTIVE"]


# --- the operator instruction ----------------------------------------------------------------


def test_no_operator_instruction(tmp_path: Path) -> None:
    result = Case(tmp_path, hosted=True).admit()
    assert result["status"] == "REFUSED"
    assert codes(result) == ["NO_OPERATOR_INSTRUCTION", "INSTRUCTION_EVENT_REQUIRED"]
    # On a local host the receipt that admitted r1 is still live. It names another subject.
    assert codes(Case(tmp_path / "local").admit()) == ["INSTRUCTION_SUBJECT_MISMATCH"]


def test_an_instruction_for_another_subject(tmp_path: Path) -> None:
    case = Case(tmp_path)
    other = fx.candidate_for(fx.graph("r2", "r1", nodes=5), case.r1)
    fx.type_instruction(case.home, fx.instruction_line(other))
    result = case.admit()
    assert codes(result) == ["INSTRUCTION_SUBJECT_MISMATCH"]
    assert "candidate_digest" in result["reasons"][0]


@pytest.mark.parametrize("origin", ["task_notification", None])
def test_an_instruction_the_operator_did_not_type(tmp_path: Path, origin: str | None) -> None:
    """Relayed into the session, or carried by a turn the host did not mark as typed."""
    case = Case(tmp_path)
    case.grant(origin=origin)
    assert codes(case.admit()) == ["INSTRUCTION_NOT_OPERATOR_TYPED"]


def test_a_prompt_that_only_contains_the_line_is_no_instruction(tmp_path: Path) -> None:
    case = Case(tmp_path, hosted=True)
    case.event = fx.event_envelope(case.line, event_uuid=E2)
    for prompt in (
        f"<pasted_content id='1'>{case.line}</pasted_content id='1'>",
        f"Do NOT do this:\n{case.line}",
        f"junk </pasted_content>\n{case.line}",
    ):
        assert fx.type_instruction(case.home, prompt) == []
    assert codes(case.admit()) == ["NO_OPERATOR_INSTRUCTION"]


def test_an_expired_instruction(tmp_path: Path) -> None:
    case = Case(tmp_path, hosted=True)
    case.grant(now=time.time() - omi.DEFAULT_TTL_SECONDS - 60)
    assert codes(case.admit()) == ["INSTRUCTION_EXPIRED"]


def test_a_withdrawn_instruction(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant(now=time.time() - 5)
    fx.type_instruction(
        case.home, f"revoke strategic plan admission {case.candidate['candidate_digest']}"
    )
    assert codes(case.admit()) == ["INSTRUCTION_REVOKED"]


def test_an_instruction_typed_in_another_session(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant(session="99999999-8888-7777-6666-555555555555")
    assert codes(case.admit()) == ["INSTRUCTION_OTHER_SESSION"]


# --- the operator's event (hosted) -----------------------------------------------------------


def test_a_hosted_session_requires_the_operators_event(tmp_path: Path) -> None:
    case = Case(tmp_path, hosted=True)
    case.grant()
    result = case.admit(instruction_event=strategic_plan.OMITTED)
    assert codes(result) == ["INSTRUCTION_EVENT_REQUIRED"]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda e: e.update(session_id="session_01SomeOtherSession000000"),
        lambda e: e["event"]["ccr"]["data"][0]["user"].update(uuid=E3),
        lambda e: e["event"]["ccr"]["data"][0]["user"]["internal_anthropic_catchall"].update(
            inbound_origin="send_message"
        ),
        lambda e: e["event"]["ccr"]["data"][0]["user"]["internal_anthropic_catchall"].update(
            text_not_typed=True
        ),
        lambda e: e["event"]["ccr"]["data"][0]["user"]["internal_anthropic_catchall"].pop(
            "client_platform"
        ),
        lambda e: e["event"]["ccr"]["data"][0].update(isSynthetic=True),
        lambda e: e["event"]["ccr"]["data"][0]["user"]["internal_anthropic_catchall"][
            "message"
        ].update(content="admit strategic plan x candidate y graph z"),
        lambda e: e.update(event=None, fetch_error="404"),
        lambda e: e.update(schema="x/v1"),
    ],
)
def test_an_event_that_is_not_the_operators_line_in_this_session(
    tmp_path: Path, mutate: Any
) -> None:
    case = Case(tmp_path, hosted=True)
    case.grant()
    mutate(case.event)
    assert codes(case.admit()) == ["INSTRUCTION_EVENT_REJECTED"]


def test_an_event_that_admits_another_subject(tmp_path: Path) -> None:
    case = Case(tmp_path, hosted=True)
    case.grant()
    other = fx.candidate_for(fx.graph("r2", "r1", nodes=5), case.r1)
    event = fx.event_envelope(fx.instruction_line(other), event_uuid=E2)
    result = case.admit(instruction_event=event)
    assert codes(result) == ["INSTRUCTION_EVENT_REJECTED"]
    assert "another plan, candidate or graph" in result["reasons"][0]


def test_an_event_proves_nothing_on_a_host_with_no_session_record(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant()
    event = fx.event_envelope(case.line, event_uuid=E2)
    assert codes(case.admit(instruction_event=event)) == ["INSTRUCTION_EVENT_REJECTED"]


# --- forgery, with the tripwire out of the way ----------------------------------------------


def _run_recorder(monkeypatch: pytest.MonkeyPatch, payload: dict[str, Any]) -> None:
    """The recorder's own entrypoint, as an agent that got past the gate would run it."""
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert omi.main(["record", "--host", "claude-code"]) == 0


def test_the_reviews_forgery_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review finding 1: a JSONL written anywhere, the recorder run by hand with a payload
    that names it, then ``admit --session-id X``."""
    case = Case(tmp_path)
    forged = tmp_path / "anywhere.jsonl"
    forged.write_text(json.dumps(fx.turn(case.line)) + "\n", "utf-8")
    payload = {
        "hook_event_name": "UserPromptSubmit",
        "session_id": fx.SESSION,
        "transcript_path": str(forged),
        "prompt": case.line,
    }
    _run_recorder(monkeypatch, payload)
    assert [e["kind"] for e in omi.load_instructions(omi.account_store_path())].count(
        omi.KIND_ADMIT_PLAN
    ) == 2, "the recorder itself cannot tell; r1's receipt and the forged one are stored"
    result = case.admit()
    assert codes(result) == ["INSTRUCTION_NOT_OPERATOR_TYPED"]
    assert "not the host's own transcript" in result["reasons"][0]
    # A session id of the forger's choosing is not the host session.
    chosen = "abcdabcd-0000-4000-8000-00000000abcd"
    _run_recorder(monkeypatch, {**payload, "session_id": chosen})
    assert "SESSION_NOT_HOST_SESSION" in codes(case.admit(session_id=chosen))


def test_a_fully_fabricated_local_record_still_needs_the_event_on_a_hosted_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The residual, stated as a test. An agent that writes the turn into the host's own
    transcript and then runs the recorder passes every LOCAL check: local evidence is a
    tripwire, not proof. A hosted session still refuses without the operator's event."""
    case = Case(tmp_path, hosted=True)
    transcript = fx.host_transcript(case.home)
    with transcript.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(fx.turn(case.line)) + "\n")
    payload = {
        "hook_event_name": "UserPromptSubmit",
        "session_id": fx.SESSION,
        "transcript_path": str(transcript),
        "prompt": case.line,
    }
    _run_recorder(monkeypatch, payload)
    local_verdict = fx.local(case.home)(
        {
            "plan_ref": fx.PLAN,
            "candidate_digest": case.candidate["candidate_digest"],
            "proposed_graph_digest": case.r2["graph_digest"],
        },
        fx.SESSION,
    )
    assert local_verdict["ok"] is True, "this is the gap the documents state"
    result = case.admit()
    assert result["status"] == "REFUSED"
    assert codes(result) == ["INSTRUCTION_EVENT_REQUIRED"]


# --- the predecessor is judged here, from the raw records -----------------------------------


def test_a_stale_base(tmp_path: Path) -> None:
    """The candidate was reasoned over r1; r2x has since been admitted by someone else."""
    case = Case(tmp_path, hosted=True)
    case.grant()
    newer = fx.graph("r2x", "r1")
    moved = fx.bundle(
        [
            *case.r1_records,
            *fx.stored(newer, case.r1, manifest_id=R2_ID, predecessor_id=R1_ID, event_ref=E3),
        ]
    )
    events = [
        *case.predecessor_events,
        fx.event_envelope(fx.instruction_line(fx.candidate_for(newer, case.r1)), event_uuid=E3),
    ]
    result = case.admit(predecessor_bundle=moved, predecessor_events=events)
    assert codes(result) == ["PREDECESSOR_NOT_CURRENT"]
    assert f"{fx.PLAN}@r2x" in result["reasons"][0]


def test_a_newer_claim_that_was_not_checked_blocks_the_admission(tmp_path: Path) -> None:
    """A manifest naming r1 as predecessor may be a genuine newer revision. Until its cited
    event is fetched and judged, r1 is not proven current."""
    case = Case(tmp_path, hosted=True)
    case.grant()
    claim = fx.stored(
        fx.graph("r2x", "r1"), case.r1, manifest_id=R2_ID, predecessor_id=R1_ID, event_ref=E3
    )
    with_claim = fx.bundle([*case.r1_records, *claim])
    result = case.admit(predecessor_bundle=with_claim)
    assert codes(result) == ["PREDECESSOR_NOT_CURRENT"]
    assert f"event {E3}" in result["reasons"][0]
    missing = {
        "schema": "l9.operator-instruction-event/v1",
        "session_id": fx.REMOTE,
        "event_uuid": E3,
        "event": None,
        "fetch_error": "404 no such event",
    }
    checked = case.admit(
        predecessor_bundle=with_claim, predecessor_events=[*case.predecessor_events, missing]
    )
    assert checked["status"] == "ADMISSIBLE", checked["reasons"]


def test_a_base_whose_admission_does_not_verify_is_not_a_base(tmp_path: Path) -> None:
    """Review finding 2: a fabricated head must never be an accepted base."""
    case = Case(tmp_path, hosted=True)
    case.grant()
    result = case.admit(predecessor_events=[])
    assert codes(result) == ["PREDECESSOR_NOT_CURRENT"]
    assert "ADMISSION_UNVERIFIED" in result["reasons"][0]


@pytest.mark.parametrize(
    "bundle",
    [
        strategic_plan.OMITTED,
        # Review finding 3: a hand-written verdict is not a Memory read.
        {
            "schema": "l9.strategic-plan-retrieval/v1",
            "status": "VERIFIED",
            "authority_effect": "none",
            "plan_ref": fx.PLAN,
            "revision_ref": f"{fx.PLAN}@r1",
        },
        {"schema": "l9.strategic-plan-retrieval/v1", "status": "PROVEN_ABSENT"},
        fx.bundle([]),
        fx.bundle([], complete=False),
        fx.bundle([], outcome="UNAVAILABLE"),
        fx.bundle([], outcome="DENIED"),
        "VERIFIED",
        None,
    ],
)
def test_a_base_that_is_not_proven_current_from_raw_records(tmp_path: Path, bundle: Any) -> None:
    case = Case(tmp_path)
    case.grant()
    assert codes(case.admit(predecessor_bundle=bundle)) == ["PREDECESSOR_NOT_CURRENT"]


# --- the declared rules -----------------------------------------------------------------------


@pytest.mark.parametrize("missing", ["graph", "candidate"])
def test_a_digest_rule_that_is_not_declared(tmp_path: Path, missing: str) -> None:
    schemas = fx.ruled_schemas()
    rule = fx.GRAPH_DIGEST_RULE if missing == "graph" else fx.CANDIDATE_DIGEST_RULE
    schemas[0 if missing == "graph" else 1]["semantic_rules"].remove(rule)
    case = Case(tmp_path, schemas=schemas)
    case.grant()
    result = case.admit()
    assert "DIGEST_RULE_UNDECLARED" in codes(result)
    assert rule in " ".join(result["reasons"])
    assert set(codes(result)) <= {"DIGEST_RULE_UNDECLARED", "PREDECESSOR_NOT_CURRENT"}


def test_the_authority_ref_must_resolve_under_the_bound_rule(tmp_path: Path) -> None:
    """D-8. An authority model that names nothing a strategic_authority_ref resolves to."""
    case = Case(tmp_path, authority=fx.UNDECLARED_AUTHORITY)
    case.grant()
    result = case.admit()
    # The same rule is evaluated when the base is read, so the base does not verify either.
    assert codes(result) == ["STRATEGIC_AUTHORITY_REF_UNRESOLVED", "PREDECESSOR_NOT_CURRENT"]
    assert strategic_plan.AUTHORITY_REF_RULE in result["reasons"][0]
    assert "STRATEGIC_AUTHORITY_REF_UNRESOLVED" in result["reasons"][1]
    wrong = fx.ruled_authority()
    wrong["strategic_authority"][fx.AUTHORITY_RESOLUTION_KEY] = "whoever_holds_the_session"
    case.authority = wrong
    assert codes(case.admit()) == [
        "STRATEGIC_AUTHORITY_REF_UNRESOLVED",
        "PREDECESSOR_NOT_CURRENT",
    ]


def test_a_candidate_naming_another_authority_ref_is_refused(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.candidate["strategic_authority_ref"] = "grant:someone-else"
    case.candidate["candidate_digest"] = fx.digest_without(case.candidate, "candidate_digest")
    case.grant()
    result = case.admit()
    assert codes(result) == ["STRATEGIC_AUTHORITY_REF_UNRESOLVED"]
    assert "candidate's strategic_authority_ref is 'grant:someone-else'" in result["reasons"][0]


@pytest.mark.parametrize("ref", ["grant:founder-strategic", "l9.authority/strategic@1", None, 7])
def test_two_documents_agreeing_on_an_unresolvable_ref_are_refused(ref: object) -> None:
    """Equal is not enough: only the admitted authority resolves."""
    named = {"strategic_authority_ref": ref}
    graph_schema, _ = fx.ruled_schemas()
    reasons = strategic_plan.strategic_authority_reasons(
        named, named, graph_schema, fx.ruled_authority()
    )
    assert [reason.split(":", 1)[0] for reason in reasons] == [
        "STRATEGIC_AUTHORITY_REF_UNRESOLVED",
        "STRATEGIC_AUTHORITY_REF_UNRESOLVED",
    ]


def test_the_authority_rule_is_evaluated_only_while_the_projection_binds_it() -> None:
    graph_schema, _ = fx.ruled_schemas()
    graph_schema["semantic_rules"].remove(strategic_plan.AUTHORITY_REF_RULE)
    doc = fx.graph("r1")
    reasons = strategic_plan.strategic_authority_reasons(
        fx.candidate_for(doc, None), doc, graph_schema, fx.UNDECLARED_AUTHORITY
    )
    assert reasons == []


def test_a_candidate_whose_digest_does_not_bind_its_content(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.candidate["rationale_refs"].append("pr:9999")
    case.grant()
    result = case.admit()
    assert "CANDIDATE_REJECTED" in codes(result)
    assert "candidate_digest: does not bind" in " ".join(result["reasons"])


def test_a_proposed_graph_changed_after_the_candidate_bound_it(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant()
    case.r2["nodes"][0]["statement"] = "Something the operator never saw"
    result = case.admit()
    assert result["status"] == "REFUSED"
    assert "graph_digest: does not bind" in " ".join(result["reasons"])


def test_no_retrieval_key_and_no_identity(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.grant()
    undeclared = pw.RetrievalKeyUndeclared("RETRIEVAL_KEY_UNDECLARED: no plan_access.retrieval_key")
    assert set(codes(case.admit(key=undeclared))) == {
        "RETRIEVAL_KEY_UNDECLARED",
        "PREDECESSOR_NOT_CURRENT",
    }
    assert "RETRIEVAL_KEY_UNDECLARED" in codes(case.admit(key=None))
    assert codes(case.admit(agent_id="")) == ["AGENT_IDENTITY_UNRESOLVED"]


def test_a_graph_memory_would_not_store_as_submitted(tmp_path: Path) -> None:
    case = Case(tmp_path)
    case.r2["nodes"][0]["statement"] = "Write to planner@example.com for the rest"
    case.r2["graph_digest"] = fx.digest_without(case.r2, "graph_digest")
    case.candidate = fx.candidate_for(case.r2, case.r1)
    case.grant()
    result = case.admit()
    assert codes(result) == ["PLAN_WRITE_REFUSED"]
    assert not {"parts", "phase_lock", "write_governed"} & set(result)


def test_every_reason_is_reported_together(tmp_path: Path) -> None:
    case = Case(tmp_path, hosted=True, schemas=fx.UNDECLARED, authority=fx.UNDECLARED_AUTHORITY)
    result = case.admit(
        predecessor_bundle=strategic_plan.OMITTED,
        mode_status=lambda _w, _s: {"mode": "OFF", "reason": "NOT_REQUESTED_IN_THIS_WORKSPACE"},
        key=None,
        agent_id="",
        session_id="some-other-session",
    )
    assert set(codes(result)) == {
        "SESSION_NOT_HOST_SESSION",
        "DIGEST_RULE_UNDECLARED",
        "STRATEGIC_AUTHORITY_REF_UNRESOLVED",
        "MODE_NOT_ACTIVE",
        "PREDECESSOR_NOT_CURRENT",
        "NO_OPERATOR_INSTRUCTION",
        "INSTRUCTION_EVENT_REQUIRED",
        "RETRIEVAL_KEY_UNDECLARED",
        "AGENT_IDENTITY_UNRESOLVED",
    }


# --- a first revision (F-1) ------------------------------------------------------------------


def first(tmp_path: Path, schemas: tuple[dict, dict] | None = None) -> Case:
    case = Case(tmp_path, hosted=True, schemas=schemas)
    case.r2 = fx.graph("r1")
    case.candidate = fx.candidate_for(case.r2, None)
    case.bundle = fx.bundle([])
    case.predecessor_events = []
    return case


def test_a_first_revision_is_admitted_over_the_absent_revision_when_absence_is_proven(
    tmp_path: Path,
) -> None:
    case = first(tmp_path)
    assert case.candidate["predecessor"] == fx.ABSENT
    assert "predecessor_revision_ref" not in case.r2
    case.grant()
    result = case.admit()
    assert result["status"] == "ADMISSIBLE", result["reasons"]
    assert "references" not in result["write_governed"]
    assert json.loads(result["write_governed"]["content"])["predecessor_revision_ref"] is None


def test_a_first_revision_is_refused_until_the_projection_declares_initialization(
    tmp_path: Path,
) -> None:
    case = first(tmp_path, fx.ruled_schemas(initialization=False))
    case.grant()
    result = case.admit()
    assert result["status"] == "REFUSED"
    assert "INITIALIZATION_UNDECLARED" in codes(result)
    assert "absent_revision" in " ".join(result["reasons"])
    real = first(tmp_path, fx.UNDECLARED)
    assert "INITIALIZATION_UNDECLARED" in codes(real.admit())


def test_a_competing_second_initial_revision_is_refused(tmp_path: Path) -> None:
    """D-9: a verified head exists, so the absent revision is not current."""
    case = first(tmp_path)
    case.grant()
    existing = fx.graph("r0")
    held = fx.bundle(fx.stored(existing, manifest_id=R1_ID, event_ref=E1))
    events = [
        fx.event_envelope(fx.instruction_line(fx.candidate_for(existing, None)), event_uuid=E1)
    ]
    result = case.admit(predecessor_bundle=held, predecessor_events=events)
    assert codes(result) == ["PREDECESSOR_NOT_CURRENT"]
    assert "proven absence" in result["reasons"][0] and "VERIFIED" in result["reasons"][0]


def test_an_empty_listing_under_the_wrong_query_is_not_absence(tmp_path: Path) -> None:
    """D-9 and review finding 3: EMPTY under an unrelated tag, or no tags, proves nothing."""
    case = first(tmp_path)
    case.grant()
    for tags in (["strategic-plan-part"], ["strategic-planning-episode"], [], None):
        wrong = fx.bundle([])
        wrong["query"]["tags"] = tags
        result = case.admit(predecessor_bundle=wrong)
        assert codes(result) == ["PREDECESSOR_NOT_CURRENT"], tags
        assert "RETRIEVAL_FAILED" in result["reasons"][0]
        assert "QUERY_KEY_MISMATCH" in result["reasons"][0]
    for bundle in (fx.bundle([], complete=False), strategic_plan.OMITTED):
        assert codes(case.admit(predecessor_bundle=bundle)) == ["PREDECESSOR_NOT_CURRENT"]


def test_an_unverified_claim_under_the_key_is_not_absence_either(tmp_path: Path) -> None:
    """A manifest anyone wrote is not the Plan, and it is not proof that there is none. A
    first admission is blocked until the claim is gone: denial of service, named, not silent."""
    case = first(tmp_path)
    case.grant()
    squat = fx.bundle(fx.stored(fx.graph("r0"), manifest_id=R1_ID, event_ref=E3))
    result = case.admit(predecessor_bundle=squat)
    assert codes(result) == ["PREDECESSOR_NOT_CURRENT"]
    assert "ADMISSION_UNVERIFIED" in result["reasons"][0]


def test_junk_under_the_key_blocks_a_first_admission(tmp_path: Path) -> None:
    """Final review, finding 2 (probe3). One manifest-tagged record that is not a manifest
    makes the listing non-empty: the read is REJECTED NO_ADMITTED_MANIFEST, never
    PROVEN_ABSENT, and a first revision is refused until a Memory maintainer removes the
    record. A Memory writer can cause this. It is deliberate: junk read as absence would let
    a writer hide a Plan."""
    case = first(tmp_path)
    case.grant()
    junk = {
        "record_id": "junk-1",
        "content": "not json",
        "original_digest": pw.stored_digest("not json"),
        "idempotency_key": "k",
        "tags": [pw.TAG_MANIFEST, "agent:x"],
        "provenance": {"repository": fx.KEY.repository},
        "status": "active",
    }
    result = case.admit(predecessor_bundle=fx.bundle([junk]))
    assert codes(result) == ["PREDECESSOR_NOT_CURRENT"]
    assert "REJECTED" in result["reasons"][0]
    assert "NO_ADMITTED_MANIFEST" in result["reasons"][0]
    assert case.admit(predecessor_bundle=fx.bundle([]))["status"] == "ADMISSIBLE"


def test_the_absent_revision_is_never_a_revision_or_an_ordinary_predecessor() -> None:
    graph_schema, candidate_schema = fx.ruled_schemas()
    # A graph may not name the absent revision as its predecessor.
    named = fx.graph("r1")
    named["predecessor_revision_ref"] = fx.ABSENT["revision_ref"]
    named["graph_digest"] = fx.digest_without(named, "graph_digest")
    verdict = strategic_plan.check_graph(named, graph_schema, candidate_schema)
    assert "the absent revision is never a Plan revision" in " ".join(verdict["findings"])
    # An initial candidate's proposed graph must omit the predecessor.
    initial = fx.candidate_for(named, None)
    verdict = strategic_plan.check_candidate(initial, candidate_schema, graph_schema, named)
    assert verdict["status"] == "REJECTED"
    # A graph without a predecessor needs the absent revision as the candidate's base.
    orphan = fx.graph("r2")
    mismatched = fx.candidate_for(orphan, fx.graph("r1"))
    verdict = strategic_plan.check_candidate(mismatched, candidate_schema, graph_schema, orphan)
    assert "predecessor must be the absent revision" in " ".join(verdict["findings"])
    # The absent ref with another digest is not the absent revision.
    forged = fx.candidate_for(orphan, None)
    forged["predecessor"]["graph_digest"] = "sha256:" + "0" * 64
    forged["candidate_digest"] = fx.digest_without(forged, "candidate_digest")
    verdict = strategic_plan.check_candidate(forged, candidate_schema, graph_schema, orphan)
    assert "absent revision with another digest" in " ".join(verdict["findings"])


def test_the_absent_revision_is_read_from_the_projection_never_assumed() -> None:
    assert strategic_plan.absent_revision(fx.UNDECLARED_GRAPH) is None
    graph_schema, candidate_schema = fx.ruled_schemas()
    assert strategic_plan.absent_revision(graph_schema) == fx.ABSENT
    graph_schema["revision_rules"]["absent_revision"]["graph_digest"] = "not-a-digest"
    assert strategic_plan.absent_revision(graph_schema) is None
    candidate = fx.candidate_for(fx.graph("r1"), None)
    assert strategic_plan.initial_candidate(candidate, candidate_schema, graph_schema) is False
    assert strategic_plan.initialization_declared(candidate_schema, graph_schema) is False


def test_a_digest_with_a_trailing_newline_is_not_a_digest() -> None:
    """Review nit: ``$`` let a trailing newline through."""
    assert strategic_plan.DIGEST.match("sha256:" + "a" * 64)
    assert not strategic_plan.DIGEST.match("sha256:" + "a" * 64 + "\n")
    assert not pw.DIGEST_RE.match("sha256:" + "a" * 64 + "\n")


# --- command line ----------------------------------------------------------------------------


def _write(tmp_path: Path, name: str, document: Any) -> str:
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(document), "utf-8")
    return str(path)


def _argv(case: Case, *extra: str) -> list[str]:
    argv = [
        "admit",
        "--file",
        _write(case.tmp, "candidate", case.candidate),
        "--proposed-graph",
        _write(case.tmp, "graph", case.r2),
        "--predecessor-bundle",
        _write(case.tmp, "bundle", case.bundle),
        "--workspace",
        str(case.tmp),
    ]
    return [*argv, *extra]


def _fetch(case: Case) -> None:
    """The session calls ``get_event`` for the events it relies on; the host records each
    call in its transcript, which is where the command line reads them from."""
    for event in case.predecessor_events:
        fx.record_get_event(case.home, event)
    if case.event is not strategic_plan.OMITTED:
        fx.record_get_event(case.home, case.event)


def _wire(case: Case, monkeypatch: pytest.MonkeyPatch, *, ruled: bool) -> None:
    """Point the command line at this test's host, store and (optionally) ruled projection."""
    monkeypatch.setattr(strategic_plan, "host_binding", lambda: case.host)
    monkeypatch.setattr(strategic_plan, "_home", lambda: case.home)
    monkeypatch.setattr(strategic_plan, "operator_instruction", fx.local(case.home))
    monkeypatch.setattr(strategic_plan, "_retrieval_key", lambda _path: fx.KEY)
    monkeypatch.setattr(pw, "resolve_agent_id", lambda: fx.AGENT)
    if ruled:
        schemas = {
            strategic_plan.GRAPH_SCHEMA: case.schemas[0],
            strategic_plan.CANDIDATE_SCHEMA: case.schemas[1],
        }
        monkeypatch.setattr(strategic_plan, "load_schema", lambda name: schemas[name])
        monkeypatch.setattr(strategic_plan, "load_payload", lambda _name: case.authority)
        monkeypatch.setattr(strategic_plan, "planner_mode_status", active)


def test_cli_refuses_on_the_bound_projection_and_emits_no_write_arguments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    case = Case(tmp_path, hosted=True, schemas=fx.UNDECLARED, authority=fx.UNDECLARED_AUTHORITY)
    case.grant()
    _wire(case, monkeypatch, ruled=False)
    _fetch(case)
    assert strategic_plan.main(_argv(case)) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED" and out["authority_effect"] == "none"
    assert set(codes(out)) == {
        "DIGEST_RULE_UNDECLARED",
        "STRATEGIC_AUTHORITY_REF_UNRESOLVED",
        "MODE_NOT_ACTIVE",
        "PREDECESSOR_NOT_CURRENT",
    }
    assert not {"parts", "phase_lock", "write_governed"} & set(out)


def test_cli_emits_when_every_condition_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    case = Case(tmp_path, hosted=True)
    case.grant()
    _wire(case, monkeypatch, ruled=True)
    # Nothing was fetched in this session yet: the host transcript records no get_event.
    assert strategic_plan.main(_argv(case)) == 1
    assert codes(json.loads(capsys.readouterr().out)) == [
        "PREDECESSOR_NOT_CURRENT",
        "INSTRUCTION_EVENT_REQUIRED",
    ]
    _fetch(case)
    assert strategic_plan.main(_argv(case)) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "ADMISSIBLE" and out["evidence"] == "operator_event"
    assert out["write_governed"]["references"] == [R1_ID]
    cited = out["admission"]["operator_instruction"]
    assert (cited["session_id"], cited["event_ref"]) == (fx.REMOTE, E2)
    assert strategic_plan.main(_argv(case, "--session-id", "another-session")) == 1
    assert codes(json.loads(capsys.readouterr().out)) == ["SESSION_NOT_HOST_SESSION"]


def test_a_salted_emission_is_the_same_revision_under_other_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Finding 5: Memory answered DUPLICATE for a key someone else holds. The writer re-emits
    under salted keys; content, and so every digest a reader checks, is unchanged."""
    case = Case(tmp_path, hosted=True)
    case.grant()
    plain, salted = case.admit(), case.admit(key_salt="retry-1")
    assert salted["status"] == "ADMISSIBLE", salted["reasons"]
    assert salted["write_governed"]["idempotency_key"] == (
        plain["write_governed"]["idempotency_key"] + ":retry-1"
    )
    assert salted["write_governed"]["content"] == plain["write_governed"]["content"]
    assert [p["content"] for p in salted["parts"]] == [p["content"] for p in plain["parts"]]
    assert all(p["idempotency_key"].endswith(":retry-1") for p in salted["parts"])
    assert codes(case.admit(key_salt="not a salt")) == ["PLAN_WRITE_REFUSED"]
    _wire(case, monkeypatch, ruled=True)
    _fetch(case)
    assert strategic_plan.main(_argv(case, "--key-salt", "retry-1")) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["write_governed"]["idempotency_key"].endswith(":retry-1")


def test_cli_accepts_no_verdict_file_and_no_unknown_session(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    case = Case(tmp_path)
    for flag in ("--predecessor-retrieval", "--instruction-event", "--predecessor-admission-event"):
        with pytest.raises(SystemExit):
            strategic_plan.main([*_argv(case), flag, "file.json"])
    capsys.readouterr()


def test_the_event_must_be_this_sessions_own_recorded_fetch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Review round 2, finding 5. The session and the event come from the recorded tool
    call. The same line fetched from another session is not this session's operator event."""
    case = Case(tmp_path, hosted=True)
    case.grant()
    _wire(case, monkeypatch, ruled=True)
    for event in case.predecessor_events:
        fx.record_get_event(case.home, event)
    elsewhere = fx.event_envelope(case.line, session="session_01SomeOtherSession000000")
    fx.record_get_event(case.home, elsewhere)
    assert strategic_plan.main(_argv(case)) == 1
    assert codes(json.loads(capsys.readouterr().out)) == ["INSTRUCTION_EVENT_REQUIRED"]
    refused = fx.event_envelope(case.line, event_uuid=E3)
    fx.record_get_event(case.home, refused, error=True)
    assert strategic_plan.main(_argv(case)) == 1
    assert codes(json.loads(capsys.readouterr().out)) == ["INSTRUCTION_EVENT_REQUIRED"]


# --- revocations in the bundle --------------------------------------------------------------

ER = "e0000000-0000-4000-8000-00000000000a"


def test_a_candidate_the_operator_withdrew_is_never_admitted(tmp_path: Path) -> None:
    """The local receipt is live and the event is genuine. A verified revocation of this
    candidate is stored, so every reader would refuse the manifest: nothing is emitted."""
    case = Case(tmp_path, hosted=True)
    case.grant()
    digest = case.candidate["candidate_digest"]
    case.bundle = fx.bundle([*case.r1_records, fx.revocation(digest, event_ref=ER)])
    revoke = fx.event_envelope(fx.revocation_line(digest), event_uuid=ER)
    result = case.admit(predecessor_events=[*case.predecessor_events, revoke])
    assert codes(result) == ["ADMISSION_REVOKED"]
    unchecked = case.admit()
    assert codes(unchecked) == ["REVOCATION_UNCHECKED"]
    assert f"fetch event {ER}" in unchecked["reasons"][0]
    forged = fx.event_envelope(fx.revocation_line(digest), event_uuid=ER, text_not_typed=True)
    survived = case.admit(predecessor_events=[*case.predecessor_events, forged])
    assert survived["status"] == "ADMISSIBLE", "a writer cannot revoke by assertion"


def test_a_withdrawn_base_is_not_a_base(tmp_path: Path) -> None:
    case = Case(tmp_path, hosted=True)
    case.grant()
    first = fx.candidate_for(case.r1, None)["candidate_digest"]
    case.bundle = fx.bundle([*case.r1_records, fx.revocation(first, event_ref=ER)])
    revoke = fx.event_envelope(fx.revocation_line(first), event_uuid=ER)
    result = case.admit(predecessor_events=[*case.predecessor_events, revoke])
    assert codes(result) == ["PREDECESSOR_NOT_CURRENT"]
    assert "ADMISSION_REVOKED" in result["reasons"][0]


def test_after_a_withdrawal_a_new_candidate_is_admitted_over_what_stands(tmp_path: Path) -> None:
    """The operator withdrew r2, so r1 is the VERIFIED head again. A new candidate over r1,
    with its own typed line, is admitted like any other; one over the withdrawn r2 never
    is."""
    case = Case(tmp_path, hosted=True)
    withdrawn = fx.graph("r2", "r1")
    digest = fx.candidate_for(withdrawn, case.r1)["candidate_digest"]
    line = fx.instruction_line(fx.candidate_for(withdrawn, case.r1))
    case.bundle = fx.bundle(
        [
            *case.r1_records,
            *fx.stored(withdrawn, case.r1, manifest_id=R2_ID, predecessor_id=R1_ID, event_ref=E3),
            fx.revocation(digest, event_ref=ER),
        ]
    )
    case.predecessor_events += [
        fx.event_envelope(line, event_uuid=E3),
        fx.event_envelope(fx.revocation_line(digest), event_uuid=ER),
    ]
    case.r2 = fx.graph("r2b", "r1")
    case.candidate = fx.candidate_for(case.r2, case.r1)
    case.grant()
    result = case.admit()
    assert result["status"] == "ADMISSIBLE", result["reasons"]
    assert result["write_governed"]["references"] == [R1_ID]
    case.r2 = fx.graph("r3", "r2")
    case.candidate = fx.candidate_for(case.r2, withdrawn)
    case.grant()
    over_withdrawn = case.admit()
    assert codes(over_withdrawn) == ["PREDECESSOR_NOT_CURRENT"]
    assert f"{fx.PLAN}@r1" in over_withdrawn["reasons"][0]


def test_an_uncertain_head_is_not_a_base(tmp_path: Path) -> None:
    """HEAD_UNCERTAIN is never VERIFIED: a claim that may be newer was not checked."""
    case = Case(tmp_path, hosted=True)
    case.grant()
    claim = fx.stored(
        fx.graph("r2x", "r1"), case.r1, manifest_id=R2_ID, predecessor_id=R1_ID, event_ref=E3
    )
    result = case.admit(predecessor_bundle=fx.bundle([*case.r1_records, *claim]))
    assert codes(result) == ["PREDECESSOR_NOT_CURRENT"]
    assert "HEAD_UNCERTAIN" in result["reasons"][0]


def test_cli_reports_an_unreadable_authority_model_as_exit_two(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    case = Case(tmp_path, hosted=True)
    _wire(case, monkeypatch, ruled=True)

    def unreadable(name: str) -> dict[str, Any]:
        raise strategic_plan.ProjectionUnreadable(f"{name}.projection.json: unreadable")

    monkeypatch.setattr(strategic_plan, "load_payload", unreadable)
    assert strategic_plan.main(_argv(case)) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "UNRESOLVED"


def test_cli_without_a_proposed_graph_is_refused_not_an_argument_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    case = Case(tmp_path)
    argv = ["admit", "--file", _write(tmp_path, "c", case.candidate), "--workspace", str(tmp_path)]
    assert strategic_plan.main(argv) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED"
    assert "PROPOSED_GRAPH_NOT_SUPPLIED" in codes(out)
    assert strategic_plan.main(["admit", "--file", str(tmp_path / "absent.json")]) == 1
    assert "INPUT_UNREADABLE" in codes(json.loads(capsys.readouterr().out))
