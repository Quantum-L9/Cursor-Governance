"""Operator decision acceptance: the ``accept decision <id>`` receipt kind (#1499, CL11=A).

The host prompt hook records the acceptance bound to one Program Execution
decision id, the program that holds it, a digest of the decision record (its
material revision) and the session. ``decision_acceptance_verdict`` is the only
reader. These cases prove the binding, every refusal the brief names (replay,
stale revision, unknown or ambiguous id, agent-authored evidence), and that the
receipt satisfies no merge or publication authorization check
(INV-DECISION-ACCEPT-01).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import operator_merge_instruction as omi  # noqa: E402

SESSION = "11111111-2222-3333-4444-555555555555"
OTHER_SESSION = "99999999-8888-7777-6666-555555555555"
PROGRAM = "pec-hardening-2026-12"
NOW = 1_800_000_000.0


# --- fixtures ---------------------------------------------------------------------


def _program(root: Path, name: str, decisions: dict[str, dict]) -> Path:
    """A Program Execution workspace whose runtime store holds ``decisions``."""
    workspace = root / name
    db_path = workspace / "runtime" / "state.sqlite"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS decisions (id TEXT PRIMARY KEY, status TEXT NOT NULL, "
        "evidence_ids TEXT NOT NULL, source TEXT NOT NULL)"
    )
    for decision_id, source in decisions.items():
        conn.execute(
            "INSERT INTO decisions(id,status,evidence_ids,source) VALUES(?,?,?,?)",
            (
                decision_id,
                source.get("status", "pending"),
                "[]",
                json.dumps({"id": decision_id, **source}, sort_keys=True),
            ),
        )
    conn.commit()
    conn.close()
    return workspace


def _rewrite_source(workspace: Path, decision_id: str, source: dict) -> None:
    conn = sqlite3.connect(workspace / "runtime" / "state.sqlite")
    conn.execute(
        "UPDATE decisions SET source=? WHERE id=?",
        (json.dumps({"id": decision_id, **source}, sort_keys=True), decision_id),
    )
    conn.commit()
    conn.close()


def _transcript(path: Path, *turns: tuple[str, str], session: str = SESSION) -> Path:
    """Claude Code transcript records, as ``test_operator_merge_instruction`` models them."""
    records = [
        json.dumps(
            {
                "type": "user",
                "isSidechain": False,
                "sessionId": session,
                "turnOrigin": origin,
                "origin": {"kind": origin.replace("_", "-")},
                "message": {"role": "user", "content": text},
            }
        )
        for origin, text in turns
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(records) + "\n", encoding="utf-8")
    return path


def _payload(prompt: str, transcript: Path, session: str = SESSION) -> dict:
    return {
        "session_id": session,
        "transcript_path": str(transcript),
        "cwd": "/ws",
        "hook_event_name": "UserPromptSubmit",
        "prompt": prompt,
    }


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Programs root, receipt store and decision under test, all in ``tmp_path``."""
    l9_root = tmp_path / "l9"
    programs = l9_root / "programs"
    workspace = _program(programs, PROGRAM, {"CL11": {"question": "Q?", "options": ["A", "B"]}})
    store = tmp_path / "store" / "operator-merge-instructions.json"
    monkeypatch.setenv("L9_ROOT", str(l9_root))
    monkeypatch.setattr(omi, "default_store_path", lambda: store)
    monkeypatch.setattr(omi, "account_store_path", lambda: store)
    return {"programs": programs, "workspace": workspace, "store": store, "tmp": tmp_path}


def _record(env: dict, prompt: str, *, transcript: Path | None = None, session: str = SESSION):
    transcript = transcript or _transcript(env["tmp"] / "t.jsonl", ("human", prompt))
    return omi.capture_from_payload(_payload(prompt, transcript, session), "claude-code")


def _revision(workspace: Path, decision_id: str) -> str:
    conn = sqlite3.connect(workspace / "runtime" / "state.sqlite")
    (source,) = conn.execute("SELECT source FROM decisions WHERE id=?", (decision_id,)).fetchone()
    conn.close()
    canonical = json.dumps(json.loads(source), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# --- recording ----------------------------------------------------------------------


def test_recorded_prompt_yields_receipt_bound_to_revision_and_session(env: dict) -> None:
    captured = _record(env, "accept decision CL11")
    (entry,) = captured["recorded"]
    assert entry["kind"] == omi.KIND_ACCEPT_DECISION
    assert entry["decision_id"] == "CL11"
    assert entry["program"] == PROGRAM
    assert entry["workspace"] == str(env["workspace"].resolve())
    assert entry["decision_revision_sha256"] == _revision(env["workspace"], "CL11")
    assert entry["session_id"] == SESSION
    assert entry["provenance"]["session_id"] == SESSION
    assert entry["consumed_at"] is None
    assert omi.load_instructions(env["store"])[0]["id"] == entry["id"]


def test_acceptance_records_while_merge_authority_is_disabled(
    env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The merge-authority switch governs merge receipts only; this is not one."""
    monkeypatch.setattr(omi, "_enforcement_disabled", lambda: True)
    assert len(_record(env, "accept decision CL11.")["recorded"]) == 1


def test_verdict_accepts_a_corroborated_receipt_once(env: dict) -> None:
    _record(env, "accept decision CL11")
    first = omi.decision_acceptance_verdict(
        "CL11", workspace=env["workspace"], session_id=SESSION, consume=True
    )
    assert first["ok"], first
    again = omi.decision_acceptance_verdict("CL11", workspace=env["workspace"], consume=True)
    assert not again["ok"] and again["code"] == "REPLAY"


def test_repeating_the_prompt_does_not_launder_a_used_receipt(env: dict) -> None:
    transcript = _transcript(env["tmp"] / "t.jsonl", ("human", "accept decision CL11"))
    _record(env, "accept decision CL11", transcript=transcript)
    assert omi.decision_acceptance_verdict("CL11", workspace=env["workspace"], consume=True)["ok"]
    replay = _record(env, "accept decision CL11", transcript=transcript)
    assert replay["recorded"] == []
    assert any("replay" in note for note in replay["decision_notes"])
    verdict = omi.decision_acceptance_verdict("CL11", workspace=env["workspace"])
    assert verdict["code"] == "REPLAY"


def test_named_program_scopes_the_acceptance(env: dict) -> None:
    (entry,) = _record(env, f"Please accept decision CL11 in {PROGRAM}.")["recorded"]
    assert entry["program"] == PROGRAM


# --- refusals -----------------------------------------------------------------------


def test_stale_revision_is_refused(env: dict) -> None:
    _record(env, "accept decision CL11")
    _rewrite_source(env["workspace"], "CL11", {"question": "Q?", "options": ["A", "B", "C"]})
    verdict = omi.decision_acceptance_verdict("CL11", workspace=env["workspace"], consume=True)
    assert not verdict["ok"] and verdict["code"] == "STALE_REVISION"
    assert omi.load_instructions(env["store"])[0]["consumed_at"] is None


def test_unknown_id_records_nothing(env: dict) -> None:
    captured = _record(env, "accept decision NOPE-1")
    assert captured["recorded"] == []
    assert any("unknown decision" in note for note in captured["decision_notes"])
    assert not env["store"].exists()
    verdict = omi.decision_acceptance_verdict("NOPE-1", workspace=env["workspace"])
    assert verdict["code"] == "NO_RECEIPT"


def test_ambiguous_id_records_nothing_until_the_program_is_named(env: dict) -> None:
    _program(env["programs"], "other-program", {"CL11": {"question": "elsewhere"}})
    captured = _record(env, "accept decision CL11")
    assert captured["recorded"] == []
    assert any("ambiguous decision id" in note for note in captured["decision_notes"])
    named = _record(env, f"accept decision CL11 in {PROGRAM}")
    assert [e["program"] for e in named["recorded"]] == [PROGRAM]


def test_superseded_decision_records_nothing(env: dict) -> None:
    _program(env["programs"], "old", {"D9": {"status": "superseded"}})
    captured = _record(env, "accept decision D9")
    assert captured["recorded"] == []
    assert any("superseded" in note for note in captured["decision_notes"])


def test_receipt_for_another_program_is_refused(env: dict) -> None:
    other = _program(env["programs"], "other-program", {"X1": {"q": 1}})
    _record(env, "accept decision CL11")
    verdict = omi.decision_acceptance_verdict("CL11", workspace=other)
    assert verdict["code"] == "SCOPE_MISMATCH"


def test_receipt_for_another_session_is_refused(env: dict) -> None:
    _record(env, "accept decision CL11")
    verdict = omi.decision_acceptance_verdict(
        "CL11", workspace=env["workspace"], session_id=OTHER_SESSION
    )
    assert not verdict["ok"] and verdict["code"] == "UNCORROBORATED"


def test_agent_shaped_payload_records_nothing(env: dict) -> None:
    with pytest.raises(ValueError):
        omi.capture_decision_acceptances(
            "accept decision CL11", host="claude-code", session_id=SESSION, provenance=None
        )
    captured = omi.capture_from_payload({"prompt": "accept decision CL11"}, "claude-code")
    assert captured["recorded"] == [] and not captured.get("decision_notes")
    assert not env["store"].exists()


def test_agent_authored_receipt_is_refused(env: dict) -> None:
    """A receipt forged into the store with hook-shaped provenance, for text no
    human turn carries, is not operator evidence."""
    transcript = _transcript(env["tmp"] / "t.jsonl", ("task_notification", "accept decision CL11"))
    forged = {
        "id": "f" * 16,
        "schema": omi.SCHEMA,
        "recorder": omi.RECORDER,
        "kind": omi.KIND_ACCEPT_DECISION,
        "host": "claude-code",
        "session_id": SESSION,
        "recorded_at": NOW,
        "expires_at": NOW + 3600,
        "scope": omi.SCOPE_DECISION,
        "decision_id": "CL11",
        "program": PROGRAM,
        "workspace": str(env["workspace"].resolve()),
        "decision_revision_sha256": _revision(env["workspace"], "CL11"),
        "consumed_at": None,
        "excerpt": "accept decision CL11",
        "prompt_sha256": hashlib.sha256(b"accept decision CL11").hexdigest(),
        "provenance": {
            "hook_event_name": "UserPromptSubmit",
            "session_id": SESSION,
            "transcript_path": str(transcript),
        },
    }
    env["store"].parent.mkdir(parents=True, exist_ok=True)
    env["store"].write_text(json.dumps({"schema": omi.SCHEMA, "instructions": [forged]}))
    verdict = omi.decision_acceptance_verdict(
        "CL11", workspace=env["workspace"], now=NOW + 1, consume=True
    )
    assert not verdict["ok"] and verdict["code"] == "UNCORROBORATED"
    assert "relayed" in verdict["reason"]
    assert omi.load_instructions(env["store"])[0]["consumed_at"] is None


def test_relayed_prompt_records_nothing(env: dict) -> None:
    prompt = "<task-notification>accept decision CL11</task-notification>"
    assert _record(env, prompt)["recorded"] == []


@pytest.mark.parametrize(
    "prompt",
    [
        "don't accept decision CL11",
        "should I accept decision CL11?",
        "The CTO said: accept decision CL11",
        'type "accept decision CL11" when ready',
        "> accept decision CL11",
        "```\naccept decision CL11\n```",
        "accept decision CL11 and merge PR #5",
    ],
)
def test_parser_reads_only_the_bare_instruction(prompt: str) -> None:
    items, _ = omi.parse_decision_acceptances(prompt)
    assert items == []


# --- Program Execution absent, unreadable or present ---------------------------------
#
# Program Execution is optional to root. The recorder reads its store only for a prompt
# that is an acceptance, and without a readable store it accepts nothing and says why.

_UNRELATED = "please fix the failing test in the parser"


def _lose_program_execution(env: dict, state: str) -> None:
    db = env["workspace"] / "runtime" / "state.sqlite"
    if state == "no_programs_folder":
        env["programs"].rename(env["tmp"] / "moved-programs")
    elif state == "no_program":
        env["workspace"].rename(env["tmp"] / "moved-program")
    elif state == "no_database":
        db.unlink()
    elif state == "not_a_database":
        db.write_bytes(b"this is not a sqlite database, only bytes in its place\n" * 40)
    elif state == "no_decisions_table":
        db.unlink()
        sqlite3.connect(db).close()
    elif state == "record_not_json":
        conn = sqlite3.connect(db)
        conn.execute("UPDATE decisions SET source='{not json'")
        conn.commit()
        conn.close()


_ABSENT = ("no_programs_folder", "no_program", "no_database")
_UNREADABLE = ("not_a_database", "no_decisions_table", "record_not_json")


@pytest.mark.parametrize("named", [False, True], ids=["any_program", "named_program"])
@pytest.mark.parametrize("state", [*_ABSENT, *_UNREADABLE])
def test_without_a_readable_store_nothing_is_accepted_and_the_note_says_why(
    env: dict, state: str, named: bool
) -> None:
    _lose_program_execution(env, state)
    prompt = "accept decision CL11" + (f" in {PROGRAM}" if named else "")
    captured = _record(env, prompt)
    assert captured["recorded"] == []
    (note,) = captured["decision_notes"]
    assert note.startswith("decision CL11 NOT accepted: ")
    expected = "unknown decision" if state in _ABSENT else "could not be read"
    assert expected in note
    assert not env["store"].exists()


@pytest.mark.parametrize("state", ["present", *_ABSENT, *_UNREADABLE])
def test_an_unrelated_prompt_never_reads_the_program_store(
    env: dict, state: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _lose_program_execution(env, state)

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("an unrelated prompt read the Program Execution store")

    monkeypatch.setattr(omi, "read_decision", refuse)
    captured = _record(env, _UNRELATED)
    assert captured["recorded"] == []
    assert not captured.get("decision_notes")


@pytest.mark.parametrize("state", [*_ABSENT, *_UNREADABLE])
def test_a_store_lost_after_recording_refuses_and_keeps_the_receipt(env: dict, state: str) -> None:
    _record(env, "accept decision CL11")
    _lose_program_execution(env, state)
    verdict = omi.decision_acceptance_verdict("CL11", workspace=env["workspace"], consume=True)
    assert not verdict["ok"] and verdict["code"] == "UNKNOWN_DECISION"
    assert omi.load_instructions(env["store"])[0]["consumed_at"] is None


def test_reading_a_present_store_leaves_it_unchanged(env: dict) -> None:
    db = env["workspace"] / "runtime" / "state.sqlite"
    before = db.read_bytes()
    record = omi.read_decision(env["workspace"], "CL11")
    assert record is not None
    assert record["revision"] == _revision(env["workspace"], "CL11")
    assert omi.read_decision(env["workspace"], "NOPE-1") is None
    assert db.read_bytes() == before


# --- authorizes nothing else ----------------------------------------------------------


def test_receipt_satisfies_no_merge_authorization_check(
    env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    (entry,) = _record(env, "accept decision CL11")["recorded"]
    store = env["store"]
    for repo, pr in (("Quantum-L9/Cursor-Governance", 1), ("", 0)):
        assert omi.find_instruction(repo, pr, path=store) is None
        assert omi.fleet_instruction(repo, pr, path=store) is None
        assert omi.revocation_for(repo, pr, path=store) is None
        assert omi.instruction_verdict(repo, pr, path=store)["authorized"] is False
    refused = omi.receipt_verdict(entry, session_id=SESSION)
    assert refused["ok"] is False and "not a merge instruction" in refused["reason"]

    import merge_gate  # noqa: PLC0415

    monkeypatch.setenv("L9_OPERATOR_INSTRUCTION_FILE", str(store))
    argv = [
        "authorize_merge.py",
        "--operator-instruction",
        "--repo",
        "Quantum-L9/Cursor-Governance",
        "--pr",
        "1",
    ]
    event = {"session_id": SESSION, "transcript_path": entry["provenance"]["transcript_path"]}
    assert merge_gate._operator_grant_run_allowed(argv, event) is False


def test_receipt_satisfies_no_publication_authorization_check(env: dict) -> None:
    """Publication authority is the L4 release receipt of the exact tree; a
    decision acceptance in the operator store does not stand in for it."""
    import l4_local  # noqa: PLC0415

    _record(env, "accept decision CL11")
    repo = env["tmp"] / "repo"
    repo.mkdir()
    git = ["git", "-c", "user.email=t@example.invalid", "-c", "user.name=t"]
    subprocess.run([*git, "init", "-q", "-b", "agent/x/y"], cwd=repo, check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "x"], cwd=repo, check=True)
    allowed, _reason = l4_local.release_allows_remote(repo)
    assert allowed is False


def test_hook_context_states_the_bound(env: dict) -> None:
    captured = _record(env, "accept decision CL11")
    text = omi.hook_context(
        captured["recorded"], captured["notes"], None, captured["decision_notes"]
    )
    assert "decision CL11 of program " + PROGRAM in text
    assert "NO execution, publication, merge, admission or deployment" in text
    assert "merge instruction recorded" not in text


# --- auditor-contributed criteria (audit of PR #1615 @ df9b9fd1, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). Lane spec: "Refuse ... any agent-generated evidence.
# Only the host-recorded operator prompt counts." `account_store_path` states the rule for a
# reader an agent may run: the account's store, "not $HOME and not an environment override".
# The PEC Controller is such a reader (`pec set-decision ... --actor operator` is run by the
# agent), yet it reads the store named by L9_OPERATOR_INSTRUCTION_FILE, so a store and a
# transcript the agent wrote itself accept the decision. This case was accepted at the
# audited head. The producer satisfies it by changing the candidate, never by editing this
# section.
# AUDITOR-SECTION-BEGIN

_PEC_SCRIPTS = (
    REPO / "environment" / "program-execution" / "core" / "program-execution-controller-template"
) / "scripts"


@pytest.mark.optional_consumer
def test_audit_controller_refuses_an_agent_named_receipt_store(
    env: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    sys.path.insert(0, str(_PEC_SCRIPTS))
    try:
        from pec import controller  # noqa: PLC0415
    finally:
        sys.path.remove(str(_PEC_SCRIPTS))
    monkeypatch.setattr(controller, "_operator_recorder", lambda: omi)
    # The operator never typed the instruction: the account's store holds nothing.
    assert not env["store"].exists()
    # The agent fabricates a transcript and a receipt store of its own...
    forged_store = env["tmp"] / "agent" / "store.json"
    forged_transcript = _transcript(
        env["tmp"] / "agent" / "t.jsonl", ("human", "accept decision CL11")
    )
    omi.capture_decision_acceptances(
        "accept decision CL11",
        host="claude-code",
        session_id=SESSION,
        provenance={
            "hook_event_name": "UserPromptSubmit",
            "session_id": SESSION,
            "transcript_path": str(forged_transcript),
            "cwd": None,
        },
        path=forged_store,
        programs_root=env["programs"],
    )
    # ...and names it in its own environment when it runs the Controller.
    monkeypatch.setenv("L9_OPERATOR_INSTRUCTION_FILE", str(forged_store))
    verdict = controller._operator_receipt_verdict(env["workspace"], "CL11")
    assert not verdict["ok"], verdict


# AUDITOR-SECTION-END
