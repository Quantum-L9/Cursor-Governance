"""Capability utilization evidence and obligations (L9-SCU-OPERATIONAL-CONSUMPTION-01).

The witnesses here are the boundaries the lane closes: a credential request with no
vault check, a new source file with no reuse discovery, a claim of unavailability
with no availability evidence. Each is paired with the case that must stay allowed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import capability_evidence as ce  # noqa: E402

SESSION = "sess-scu-1"
NAMES = frozenset({"GITHUB_TOKEN", "CONTEXT7_API_KEY", "SONAR_TOKEN"})
HOSTS = {"api.github.com": ("GH_TOKEN", "GITHUB_TOKEN"), "mcp.context7.com": ("CONTEXT7_API_KEY",)}


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("L9_PE_WORKER", raising=False)
    monkeypatch.delenv("L9_PROGRAM_TASK_ID", raising=False)
    monkeypatch.delenv("L9_CAPABILITY_STOP_ENFORCE", raising=False)
    monkeypatch.setattr(ce, "inventory", lambda root=None: (NAMES, HOSTS))
    return tmp_path


def _assistant(*blocks, session=SESSION, sidechain=False):
    return {
        "type": "assistant",
        "sessionId": session,
        "isSidechain": sidechain,
        "message": {"role": "assistant", "content": list(blocks)},
    }


def _bash(tool_id, command):
    return {"type": "tool_use", "id": tool_id, "name": "Bash", "input": {"command": command}}


def _result(tool_id, text, *, error=False, session=SESSION):
    return {
        "type": "user",
        "sessionId": session,
        "toolUseResult": {"stdout": text},
        "message": {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": tool_id, "content": text, "is_error": error}
            ],
        },
    }


def _human(text, session=SESSION):
    return {"type": "user", "sessionId": session, "message": {"role": "user", "content": text}}


def _text(text):
    return {"type": "text", "text": text}


def _transcript(tmp_path, *records):
    path = tmp_path / "transcript.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return str(path)


def _ask(question, transcript="", **extra):
    return {
        "hook_event_name": "PreToolUse",
        "tool_name": "AskUserQuestion",
        "session_id": SESSION,
        "transcript_path": transcript,
        "cwd": "/work",
        "tool_input": {"questions": [{"question": question, "header": "Credential"}]},
        **extra,
    }


# --- classification ---------------------------------------------------------


def test_classifies_vault_and_topology_calls_inside_compound_commands():
    calls = ce.classify_command(
        'cd x && "$PY" ops/secrets/capability_bind.py --check GITHUB_TOKEN SONAR_TOKEN 2>&1 | tail;'
        ' python3 ~/.cursor-governance/ops/scripts/topology_query.py find "skill router" --limit 5'
    )
    assert [(c["capability"], c["action"], c["subject"]) for c in calls] == [
        ("vault", "check", "GITHUB_TOKEN"),
        ("vault", "check", "SONAR_TOKEN"),
        ("topology", "find", "skill router"),
    ]


def test_for_host_and_list_are_classified():
    calls = ce.classify_command("python3 capability_bind.py --for-host api.github.com")
    assert [(c["action"], c["subject"]) for c in calls] == [("for-host", "api.github.com")]
    assert ce.classify_command("python3 capability_bind.py --list")[0]["action"] == "list"


def test_reading_or_searching_the_tool_is_not_a_call():
    assert ce.classify_command("grep -n check ops/secrets/capability_bind.py") == []
    assert ce.classify_command("cat ops/scripts/topology_query.py | head") == []


GRAPH = '"$HOME/.cursor-governance/.venv/bin/python" ops/autonomy/topology_ceg.py'


def test_live_graph_reads_are_classified_apart_from_packet_reads():
    calls = ce.classify_command(
        f"{GRAPH} dependents example-org/widget-lib 2>&1 | tail -40;"
        f" {GRAPH} ask workflow; python3 topology_query.py find widget"
    )
    assert [(c["capability"], c["action"], c["subject"]) for c in calls] == [
        ("graph", "dependents", "example-org/widget-lib"),
        ("graph", "ask", "workflow"),
        ("topology", "find", "widget"),
    ]


def test_loading_or_reading_the_graph_tool_is_not_a_graph_read():
    for command in (
        f"{GRAPH} index --out /tmp/run",
        f"{GRAPH} send --run /tmp/run --live",
        f"{GRAPH} verify --run /tmp/run",
        f"{GRAPH} feed --ceg /src/ceg --work /tmp/work",
        f"{GRAPH} --help",
        "grep -n dependents ops/autonomy/topology_ceg.py",
        "pytest tests/ops/autonomy/test_topology_ceg.py -k dependents",
    ):
        assert ce.classify_command(command) == [], command


def test_graph_outcome_is_the_status_the_reader_printed():
    asked = {"capability": "graph", "action": "dependents", "subject": "example-org/widget-lib"}

    def printed(status):
        return json.dumps({"schema": "x", "status": status, "gate": "GATE_URL"}, indent=2)

    assert ce.outcome_of(asked, printed("OK"), False) == "succeeded"
    # An empty answer exits 0. It is kept apart from a success: it is not "none".
    assert ce.outcome_of(asked, printed("NOT_OBSERVED"), False) == "not_observed"
    assert ce.outcome_of(asked, printed("UNKNOWN_REPOSITORY"), True) == "unknown_repository"
    assert ce.outcome_of(asked, printed("CEG_UNAVAILABLE"), True) == "unavailable"
    assert ce.outcome_of(asked, printed("REFUSED"), True) == "refused"
    assert ce.outcome_of(asked, printed("FORBIDDEN"), True) == "refused"
    assert ce.outcome_of(asked, printed("INCOMPLETE"), True) == "failed"
    assert ce.outcome_of(asked, "Traceback (most recent call last)", True) == "failed"
    assert ce.outcome_of(asked, "", False) == "unknown"
    assert ce.outcome_of(asked, None, False) == "attempted"
    denied = "PreToolUse:Bash hook error: GATE_WRAPPER_UNPARSEABLE: the gate refuses"
    assert ce.outcome_of(asked, denied, True) == "blocked"


def test_harvest_records_a_graph_read_under_its_own_capability(tmp_path):
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", f"{GRAPH} dependents example-org/widget-lib")),
        _result("t1", json.dumps({"status": "NOT_OBSERVED", "dependents": []})),
        _assistant(_bash("t2", f"{GRAPH} feed --ceg /src/ceg --work /tmp/work")),
        _result("t2", json.dumps({"status": "OK"})),
    )
    ce.harvest({"session_id": SESSION, "transcript_path": path})
    rows = [r for r in ce.session_records(SESSION) if r["event"] == "capability_invocation"]
    assert [(r["capability"], r["action"], r["subject"], r["outcome"]) for r in rows] == [
        ("graph", "dependents", "example-org/widget-lib", "not_observed")
    ]


def test_outcome_is_read_from_the_result_not_from_the_attempt():
    check = {"capability": "vault", "action": "check", "subject": "GITHUB_TOKEN"}
    assert ce.outcome_of(check, "GITHUB_TOKEN: bound source=env", False) == "succeeded"
    assert (
        ce.outcome_of(
            check, "GITHUB_TOKEN: infisical-machine-absent source=infisical-machine-absent", True
        )
        == "unavailable"
    )
    assert ce.outcome_of(check, "GITHUB_TOKEN: refused source=refused", True) == "refused"
    assert ce.outcome_of(check, "Traceback (most recent call last)", True) == "failed"
    assert ce.outcome_of(check, "<not-in-inventory>: refused source=refused", True) == "refused"
    assert ce.outcome_of(check, "<not-in-inventory>: unbound source=unbound", True) == "unavailable"
    assert ce.outcome_of(check, None, False) == "attempted"
    find = {"capability": "topology", "action": "find", "subject": "x"}
    assert ce.outcome_of(find, "Quantum-L9/a @ abc: 2 match(es)\nsearched: a", False) == "succeeded"
    assert ce.outcome_of(find, "gh: Not Found (HTTP 404)", True) == "unavailable"


def test_a_command_another_gate_refused_never_ran_and_is_not_evidence(tmp_path):
    denied = "PreToolUse:Bash hook error: GATE_WRAPPER_UNPARSEABLE: the gate refuses (fail closed)"
    check = {"capability": "vault", "action": "check", "subject": "GITHUB_TOKEN"}
    http = {"capability": "vault", "action": "http", "subject": "api.github.com"}
    assert ce.outcome_of(check, denied, True) == "blocked"
    assert ce.outcome_of(http, denied, True) == "blocked"
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", "python3 capability_bind.py --check GITHUB_TOKEN")),
        _result("t1", denied, error=True),
    )
    assert ce.pretool_decision(_ask("Please provide GITHUB_TOKEN", path))[0] == "deny"


# --- transcript evidence ----------------------------------------------------


def test_transcript_calls_pair_a_command_with_its_result(tmp_path):
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", "python3 capability_bind.py --check GITHUB_TOKEN")),
        _result("t1", "GITHUB_TOKEN: bound source=env"),
        _assistant(_bash("t2", "python3 capability_bind.py --check SONAR_TOKEN")),
        _result("t2", "SONAR_TOKEN: unbound source=unbound", error=True),
        _assistant(_bash("t9", "python3 topology_query.py find x"), sidechain=True),
        _assistant(_bash("t8", "python3 topology_query.py find y"), session="other"),
    )
    calls = ce.transcript_calls(path, SESSION)
    assert [(c["subject"], c["outcome"]) for c in calls] == [
        ("GITHUB_TOKEN", "succeeded"),
        ("SONAR_TOKEN", "unavailable"),
    ]


def test_harvest_records_each_call_once_with_its_outcome(tmp_path):
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", "python3 capability_bind.py --check GITHUB_TOKEN")),
        _result("t1", "GITHUB_TOKEN: bound source=env"),
    )
    payload = {"session_id": SESSION, "transcript_path": path}
    ce.harvest(payload)
    ce.harvest(payload)
    rows = [r for r in ce.session_records(SESSION) if r["event"] == "capability_invocation"]
    assert len(rows) == 1
    assert rows[0]["outcome"] == "succeeded" and rows[0]["subject"] == "GITHUB_TOKEN"
    assert rows[0]["ts"]


def test_session_records_survive_a_malformed_line(tmp_path):
    ce.append_record(
        {"event": "capability_invocation", "session_id": SESSION, "capability": "vault"}
    )
    with ce.log_path().open("a", encoding="utf-8") as handle:
        handle.write("{not json\n")
    ce.append_record(
        {"event": "capability_invocation", "session_id": SESSION, "capability": "topology"}
    )
    assert len(ce.session_records(SESSION)) == 2


# --- structured credential request ------------------------------------------


def test_credential_ask_without_a_vault_check_is_denied_with_the_exact_route():
    decision = ce.pretool_decision(
        _ask("Please provide the GITHUB_TOKEN value so I can call the API")
    )
    assert decision is not None and decision[0] == "deny"
    assert "capability_bind.py --check GITHUB_TOKEN" in decision[1]


def test_credential_ask_after_a_check_is_allowed_whatever_the_check_said(tmp_path):
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", "python3 capability_bind.py --check GITHUB_TOKEN")),
        _result(
            "t1",
            "GITHUB_TOKEN: infisical-machine-absent source=infisical-machine-absent",
            error=True,
        ),
    )
    assert ce.pretool_decision(_ask("Please provide GITHUB_TOKEN", path)) is None


def test_a_host_check_covers_the_names_registered_for_that_host(tmp_path):
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", "python3 capability_bind.py --for-host api.github.com")),
        _result("t1", "api.github.com GITHUB_TOKEN: bound source=env"),
    )
    assert ce.pretool_decision(_ask("Please paste the GITHUB_TOKEN", path)) is None


def test_listing_names_is_not_a_bind_check(tmp_path):
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", "python3 capability_bind.py --list")),
        _result("t1", "GITHUB_TOKEN\nSONAR_TOKEN"),
    )
    assert ce.pretool_decision(_ask("Please provide GITHUB_TOKEN", path))[0] == "deny"


def test_denial_is_bounded_and_then_released():
    ask = _ask("Please provide the SONAR_TOKEN")
    assert ce.pretool_decision(ask)[0] == "deny"
    assert ce.pretool_decision(ask)[0] == "deny"
    assert ce.pretool_decision(ask) is None
    decisions = [
        r["decision"] for r in ce.session_records(SESSION) if r["event"] == "enforcement_decision"
    ]
    assert decisions == ["deny", "deny", "released"]


def test_a_question_that_asks_for_no_credential_is_not_touched():
    assert ce.pretool_decision(_ask("Which approach should I take for the router?")) is None
    assert (
        ce.pretool_decision(_ask("Should the workflow read GITHUB_TOKEN or the App token?")) is None
    )
    assert ce.session_records(SESSION) == []


def test_program_execution_workers_keep_their_isolation(monkeypatch):
    monkeypatch.setenv("L9_PE_WORKER", "1")
    assert ce.pretool_decision(_ask("Please provide the GITHUB_TOKEN")) is None
    monkeypatch.delenv("L9_PE_WORKER")
    payload = _ask("Please provide the GITHUB_TOKEN", cwd="/r/.l9/programs/p/worktrees/TASK-1")
    assert ce.pretool_decision(payload) is None


# --- new implementation -----------------------------------------------------


def _write(path, transcript=""):
    return {
        "hook_event_name": "PreToolUse",
        "tool_name": "Write",
        "session_id": SESSION,
        "transcript_path": transcript,
        "cwd": str(Path(path).parent),
        "tool_input": {"file_path": str(path), "content": "x = 1\n"},
    }


@pytest.fixture()
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    (root / "ops").mkdir()
    (root / "tests").mkdir()
    (root / "docs").mkdir()
    return root


def test_first_new_source_file_needs_reuse_discovery(repo):
    decision = ce.pretool_decision(_write(repo / "ops" / "widget_router.py"))
    assert decision[0] == "deny"
    assert 'topology_query.py find "widget_router"' in decision[1]


def test_reuse_gate_fires_once_per_session(repo):
    assert ce.pretool_decision(_write(repo / "ops" / "a.py"))[0] == "deny"
    assert ce.pretool_decision(_write(repo / "ops" / "a.py")) is None
    assert ce.pretool_decision(_write(repo / "ops" / "b.py")) is None


def test_discovery_in_the_session_satisfies_it_even_when_topology_was_unavailable(repo, tmp_path):
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", 'python3 topology_query.py find "widget"')),
        _result("t1", "gh: Not Found (HTTP 404)", error=True),
    )
    assert ce.pretool_decision(_write(repo / "ops" / "widget.py", path)) is None
    rows = [r for r in ce.session_records(SESSION) if r["event"] == "enforcement_decision"]
    assert [(r["obligation"], r["decision"]) for r in rows] == [("reuse_discovery", "satisfied")]


def test_a_live_graph_read_is_organization_discovery_too(repo, tmp_path):
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", f"{GRAPH} ask workflow")),
        _result("t1", json.dumps({"status": "CEG_UNAVAILABLE", "detail": "timeout"}), error=True),
    )
    assert ce.pretool_decision(_write(repo / "ops" / "widget.py", path)) is None
    rows = [r for r in ce.session_records(SESSION) if r["event"] == "enforcement_decision"]
    assert [(r["obligation"], r["decision"]) for r in rows] == [("reuse_discovery", "satisfied")]


def test_loading_the_graph_is_not_reuse_discovery(repo, tmp_path):
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", f"{GRAPH} feed --ceg /src/ceg --work /tmp/work")),
        _result("t1", json.dumps({"status": "OK"})),
    )
    assert ce.pretool_decision(_write(repo / "ops" / "widget.py", path))[0] == "deny"


def test_reuse_gate_ignores_what_is_not_new_implementation(repo, tmp_path):
    existing = repo / "ops" / "existing.py"
    existing.write_text("x = 1\n", encoding="utf-8")
    for path in (
        existing,
        repo / "tests" / "test_new.py",
        repo / "ops" / "test_inline.py",
        repo / "docs" / "notes.md",
        repo / "ops" / "config.json",
        repo / "ops" / "__init__.py",
        tmp_path / "scratch" / "probe.py",
    ):
        assert ce.pretool_decision(_write(path)) is None, path
    assert ce.session_records(SESSION) == []


def test_a_read_made_for_other_work_before_the_last_prompt_does_not_settle_reuse(repo, tmp_path):
    path = _transcript(
        tmp_path,
        _human("look at the billing export"),
        _assistant(_bash("t1", 'python3 topology_query.py find "billing_export"')),
        _result("t1", "no match"),
        _human("now add a widget router"),
    )
    decision = ce.pretool_decision(_write(repo / "ops" / "widget_router.py", path))
    assert decision[0] == "deny"
    assert "were for other work" in decision[1]


def test_an_earlier_read_that_names_the_file_or_its_repository_settles_reuse(repo, tmp_path):
    for index, subject in enumerate(("widget_router", "example-org/repo")):
        path = _transcript(
            tmp_path,
            _assistant(_bash("t1", f'python3 topology_query.py find "{subject}"')),
            _result("t1", "no match"),
            _human("go on"),
        )
        payload = _write(repo / "ops" / "widget_router.py", path)
        payload["session_id"] = f"{SESSION}-{index}"
        Path(path).write_text(
            Path(path).read_text().replace(SESSION, payload["session_id"]), encoding="utf-8"
        )
        assert ce.pretool_decision(payload) is None, subject


def test_a_read_since_the_last_prompt_settles_reuse_whatever_its_subject(repo, tmp_path):
    path = _transcript(
        tmp_path,
        _human("add a widget router"),
        _assistant(_bash("t1", 'python3 topology_query.py find "request dispatch"')),
        _result("t1", "no match"),
    )
    assert ce.pretool_decision(_write(repo / "ops" / "widget_router.py", path)) is None


def test_each_area_of_a_repository_is_asked_once_and_the_session_is_bounded(repo):
    areas = ["ops", "svc", "api", "cli", "web"]
    for area in areas:
        (repo / area).mkdir(exist_ok=True)
    verdicts = [ce.pretool_decision(_write(repo / area / "thing.py")) is not None for area in areas]
    assert verdicts == [True, True, True, False, False]
    assert ce.pretool_decision(_write(repo / "ops" / "other.py")) is None
    rows = [r for r in ce.session_records(SESSION) if r["event"] == "enforcement_decision"]
    assert [r["decision"] for r in rows].count("deny") == ce.REUSE_SESSION_DENY_LIMIT
    assert [r["decision"] for r in rows].count("released") == 3


def test_the_planner_frontier_is_a_graph_read_and_not_reuse_discovery(repo, tmp_path):
    calls = ce.classify_command("python planner_ceg.py frontier --bundle /private/plan.json")
    assert calls == [{"capability": "graph", "action": "frontier", "subject": "strategic-plan"}]
    assert (
        ce.outcome_of(
            calls[0], json.dumps({"projection": {"status": "DRIFTED"}, "status": "PARTIAL"}), True
        )
        == "partial"
    )
    assert ce.classify_command("python planner_ceg.py project --bundle plan.json") == []
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", "python planner_ceg.py frontier --bundle plan.json")),
        _result("t1", json.dumps({"status": "OK"})),
    )
    assert ce.pretool_decision(_write(repo / "ops" / "widget.py", path))[0] == "deny"


def test_text_that_names_a_tool_without_running_it_is_not_a_call(tmp_path):
    body = "print('run topology_ceg.py ask KIND and planner_ceg.py frontier')"
    written = f"python3 - <<'EOF'\n{body}\nEOF\n"
    assert ce.classify_command(written) == []
    after = written + f"{GRAPH} ask command"
    assert [(c["action"], c["subject"]) for c in ce.classify_command(after)] == [("ask", "command")]
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", "grep -c x notes.md  # see topology_ceg.py dependents OWNER/NAME")),
        _result("t1", "3"),
        _assistant(_bash("t2", f"{GRAPH} dependents example-org/widget-lib")),
        _result("t2", json.dumps({"status": "OK"})),
    )
    calls = ce.transcript_calls(path, SESSION)
    assert [(c["subject"], c["outcome"]) for c in calls] == [
        ("example-org/widget-lib", "succeeded")
    ]


@pytest.mark.parametrize(
    "first_line",
    [
        'grep -c a <<< "abc"',
        "cat <<<abc",
        "x=$((1 << n))",
        'grep "<<EOF" notes.md',
        "echo '<<EOF'",
    ],
)
def test_what_only_looks_like_a_here_document_hides_no_later_call(first_line):
    command = f"{first_line}\n{GRAPH} ask command\npython3 capability_bind.py --check SONAR_TOKEN"
    found = [(c["capability"], c["action"]) for c in ce.classify_command(command)]
    assert found == [("graph", "ask"), ("vault", "check")]


def test_a_here_document_that_never_closes_is_kept():
    command = f"cat <<EOF\n{GRAPH} ask command\n"
    assert [(c["action"]) for c in ce.classify_command(command)] == ["ask"]


def test_a_here_document_fed_to_a_shell_runs_and_is_kept():
    for shell in ("bash", "sh -e", "zsh", "/bin/bash -s"):
        command = f"{shell} <<'EOF'\n{GRAPH} dependents example-org/widget-lib\nEOF"
        assert [c["action"] for c in ce.classify_command(command)] == ["dependents"], shell
    piped = f"cat <<EOF | bash\n{GRAPH} dependents example-org/widget-lib\nEOF"
    assert [c["action"] for c in ce.classify_command(piped)] == ["dependents"]
    text = f"python3 - <<'EOF'\nprint('{GRAPH} dependents example-org/widget-lib')\nEOF"
    assert ce.classify_command(text) == []


def test_several_here_documents_on_one_line_close_in_order():
    command = (
        f"cat <<ONE <<-'TWO'\n{GRAPH} ask command\nONE\n\t{GRAPH} ask workflow\n\tTWO\n"
        f"{GRAPH} ask http-route"
    )
    assert [c["subject"] for c in ce.classify_command(command)] == ["http-route"]


@pytest.fixture()
def reader_session(monkeypatch):
    monkeypatch.setenv(ce.SESSION_ENV, SESSION)
    monkeypatch.setenv(ce.READ_RECORD_ENV, "1")


def test_a_reader_records_its_own_read_with_the_status_it_answered(reader_session):
    ce.record_read("graph", "dependents", "example-org/widget-lib", "NOT_OBSERVED")
    ce.record_read("topology", "find", "widget", "OK")
    rows = ce.session_records(SESSION)
    assert [(r["capability"], r["action"], r["outcome"], r["source"]) for r in rows] == [
        ("graph", "dependents", "not_observed", "reader"),
        ("topology", "find", "succeeded", "reader"),
    ]


def test_a_reader_outside_a_session_or_inside_a_test_run_records_nothing(monkeypatch):
    monkeypatch.delenv(ce.SESSION_ENV, raising=False)
    ce.record_read("graph", "ask", "command", "OK")
    monkeypatch.setenv(ce.SESSION_ENV, SESSION)
    monkeypatch.delenv(ce.READ_RECORD_ENV, raising=False)
    ce.record_read("graph", "ask", "command", "OK")
    assert ce.session_records(SESSION) == []


def test_a_read_the_reader_recorded_is_not_recorded_again_from_the_transcript(
    reader_session, tmp_path
):
    ce.record_read("graph", "dependents", "example-org/widget-lib", "OK")
    path = _transcript(
        tmp_path,
        _assistant(_bash("t1", f"{GRAPH} dependents example-org/widget-lib")),
        _result("t1", json.dumps({"status": "OK"})),
        _assistant(_bash("t2", f"{GRAPH} ask command")),
        _result("t2", json.dumps({"status": "OK"})),
    )
    payload = {"session_id": SESSION, "transcript_path": path, "cwd": "/w"}
    ce.harvest(payload)
    ce.harvest(payload)
    rows = [r for r in ce.session_records(SESSION) if r["event"] == "capability_invocation"]
    assert [(r["action"], r.get("source", "transcript")) for r in rows] == [
        ("dependents", "reader"),
        ("ask", "transcript"),
    ]


def test_a_read_seen_only_by_its_reader_settles_reuse_when_it_names_the_work(
    reader_session, repo, tmp_path
):
    """A read through a wrapper script leaves no call in the transcript (D2, D6)."""
    path = _transcript(tmp_path, _assistant(_bash("t1", "python3 sweep.py")), _result("t1", "9"))
    ce.record_read("graph", "dependents", "example-org/other-thing", "OK")
    assert ce.pretool_decision(_write(repo / "ops" / "widget_router.py", path))[0] == "deny"
    ce.record_read("topology", "find", "widget_router", "OK")
    assert ce.pretool_decision(_write(repo / "svc" / "widget_router.py", path)) is None


def _mcp(tool_id, name, **tool_input):
    return {"type": "tool_use", "id": tool_id, "name": name, "input": tool_input}


def test_hosted_graph_tools_are_the_same_reads_over_another_transport(repo, tmp_path):
    path = _transcript(
        tmp_path,
        _assistant(
            _mcp("m1", "mcp__l9-ops__graph_find_references", repository="example-org/widget-lib"),
            _mcp("m2", "mcp__claude_ai_L9-Ops__graph_find_providers", capability_kind="command"),
            _mcp("m3", "mcp__l9-ops__state_read", key="x"),
        ),
        _result("m1", json.dumps({"result": {"observed": False, "dependents": []}})),
        _result("m2", json.dumps({"code": "forbidden", "message": "scope"}), error=True),
    )
    calls = ce.transcript_calls(path, SESSION)
    assert [(c["action"], c["subject"], c["transport"], c["outcome"]) for c in calls] == [
        ("dependents", "example-org/widget-lib", "mcp", "not_observed"),
        ("ask", "command", "mcp", "refused"),
    ]
    ce.harvest({"session_id": SESSION, "transcript_path": path, "cwd": "/w"})
    logged = [r for r in ce.session_records(SESSION) if r["event"] == "capability_invocation"]
    assert {r["transport"] for r in logged} == {"mcp"}
    assert ce.pretool_decision(_write(repo / "ops" / "widget.py", path)) is None


# --- plain-text path at Stop ------------------------------------------------


def _stop(transcript, **extra):
    return {
        "hook_event_name": "Stop",
        "session_id": SESSION,
        "transcript_path": transcript,
        "cwd": "/work",
        **extra,
    }


def test_stop_only_records_when_blocking_is_switched_off(tmp_path, monkeypatch):
    monkeypatch.setenv("L9_CAPABILITY_STOP_ENFORCE", "0")
    path = _transcript(
        tmp_path,
        _human("deploy it"),
        _assistant(_text("I am blocked. Please provide the SONAR_TOKEN so I can continue.")),
    )
    assert ce.stop_decision(_stop(path)) is None
    rows = [r for r in ce.session_records(SESSION) if r["event"] == "enforcement_decision"]
    assert [(r["obligation"], r["decision"], r["key"]) for r in rows] == [
        ("credential_request", "unchecked", "credential:SONAR_TOKEN")
    ]


def test_stop_blocks_once_per_obligation(tmp_path, monkeypatch):
    path = _transcript(
        tmp_path,
        _human("deploy it"),
        _assistant(_text("Could you paste the SONAR_TOKEN here?")),
    )
    decision = ce.stop_decision(_stop(path))
    assert decision["decision"] == "block"
    assert "capability_bind.py --check SONAR_TOKEN" in decision["reason"]
    assert ce.stop_decision(_stop(path)) is None


def test_stop_defers_to_the_post_publish_handoff_block(tmp_path):
    work = tmp_path / "work"
    (work / ".l9" / "pr").mkdir(parents=True)
    (work / ".l9" / "pr" / "pr-summary.json").write_text("{}", encoding="utf-8")
    path = _transcript(tmp_path, _human("go"), _assistant(_text("Please provide the SONAR_TOKEN.")))
    assert ce.stop_decision(_stop(path, cwd=str(work))) is None
    rows = [r for r in ce.session_records(SESSION) if r["event"] == "enforcement_decision"]
    assert [r["decision"] for r in rows] == ["deferred"]


def test_stop_block_budget_is_two_a_session(tmp_path):
    for name in ("SONAR_TOKEN", "GITHUB_TOKEN", "CONTEXT7_API_KEY"):
        path = _transcript(tmp_path, _human("go"), _assistant(_text(f"Please provide the {name}.")))
        decision = ce.stop_decision(_stop(path, stop_hook_active=True))
        assert (decision is None) == (name == "CONTEXT7_API_KEY")


def test_stop_flags_an_unavailability_claim_made_without_evidence(tmp_path, monkeypatch):
    path = _transcript(
        tmp_path,
        _human("go"),
        _assistant(_text("I do not have access to Infisical in this session.")),
    )
    decision = ce.stop_decision(_stop(path))
    assert decision["decision"] == "block" and "capability_bind.py --list" in decision["reason"]


def test_a_graph_read_is_not_evidence_that_the_packets_are_unavailable(tmp_path):
    path = _transcript(
        tmp_path,
        _human("go"),
        _assistant(_bash("t1", f"{GRAPH} dependents example-org/widget-lib")),
        _result("t1", json.dumps({"status": "CEG_UNAVAILABLE"}), error=True),
        _assistant(_text("Topology is unavailable in this session.")),
    )
    decision = ce.stop_decision(_stop(path))
    assert decision["decision"] == "block" and "topology_query.py status" in decision["reason"]


def test_stop_accepts_a_claim_backed_by_a_check_in_the_session(tmp_path, monkeypatch):
    path = _transcript(
        tmp_path,
        _human("go"),
        _assistant(_bash("t1", "python3 capability_bind.py --check SONAR_TOKEN")),
        _result(
            "t1",
            "SONAR_TOKEN: infisical-machine-absent source=infisical-machine-absent",
            error=True,
        ),
        _assistant(_text("Infisical is unavailable here: please provide the SONAR_TOKEN.")),
    )
    assert ce.stop_decision(_stop(path)) is None
    rows = [r for r in ce.session_records(SESSION) if r["event"] == "capability_invocation"]
    assert [(r["subject"], r["outcome"]) for r in rows] == [("SONAR_TOKEN", "unavailable")]


def test_stop_reads_only_the_closing_turn_and_skips_subagents(tmp_path, monkeypatch):
    path = _transcript(
        tmp_path,
        _human("earlier"),
        _assistant(_text("Please provide the SONAR_TOKEN.")),
        _human("never mind, summarize the repo"),
        _assistant(_text("The repository has three packages.")),
    )
    assert ce.stop_decision(_stop(path)) is None
    asking = _transcript(
        tmp_path, _human("go"), _assistant(_text("Please provide the SONAR_TOKEN."))
    )
    assert ce.stop_decision(_stop(asking, agent_id="agent-7")) is None


def test_ordinary_reporting_about_a_credential_is_not_a_request(tmp_path, monkeypatch):
    path = _transcript(
        tmp_path,
        _human("go"),
        _assistant(
            _text("The workflow reads GITHUB_TOKEN from the environment. Topology found 3 matches.")
        ),
    )
    assert ce.stop_decision(_stop(path)) is None
    assert [r for r in ce.session_records(SESSION) if r["event"] == "enforcement_decision"] == []
