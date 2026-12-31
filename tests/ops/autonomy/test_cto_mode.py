"""CTO mode: opt-in activation that binds only admitted, verified projections."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_mode  # noqa: E402

TC = "l9.projection/technical-coordination@3"
AUTONOMY = "l9.projection/autonomy@1"
SID = "session-a"
MODEL = "child-model-x"


def _stub_env(revision: str | None = None) -> dict[str, str]:
    """A child process environment whose recorded Setup stub revision is `revision`
    (default: the repository stub's own, so the launch preflight passes)."""
    env = dict(os.environ)
    env["L9_STUB_REVISION"] = (
        revision
        or projection_mode.launch_preflight({}, Path("/nonexistent"))["stub_revision_expected"]
    )
    return env


@pytest.fixture(autouse=True)
def _no_ambient_session(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in cto_mode.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)


def _verify(status_by_ref: dict[str, str]):
    def verify(binding: Path, _root: Path | None) -> dict:
        ref = yaml.safe_load(binding.read_text())["input"]["authority"]["projection_profile_ref"]
        status = status_by_ref.get(ref, "BLOCKED")
        return {"status": status, "reason": "ADMITTED" if status == cto_mode.ADMITTED else "X"}

    return verify


def _contract(tmp_path: Path, **overrides) -> Path:
    doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
    for key, value in overrides.items():
        doc[key] = value
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    return path


def test_contract_is_opt_in_and_selects_technical_coordination() -> None:
    doc = cto_mode.load_contract()
    assert doc["activation"]["default"] is False
    assert doc["activation"]["always_enabled"] is False
    assert doc["activation"]["repository_presence_alone_activates"] is False
    refs = [p["ref"] for p in doc["selection"]["projections"]]
    assert refs[0] == TC


CTO_SELECTION = [
    TC,
    AUTONOMY,
    "l9.projection/governance@1",
    "l9.projection/evidence-provenance@1",
    "l9.projection/contracts-conformance@2",
    "l9.projection/capabilities-dependencies@1",
    "l9.projection/identity-attribution@1",
]


ALL_ADMITTED = dict.fromkeys(CTO_SELECTION, cto_mode.ADMITTED)


def test_selection_is_the_owner_confirmed_set_all_required() -> None:
    doc = cto_mode.load_contract()
    projections = doc["selection"]["projections"]
    assert [p["ref"] for p in projections] == CTO_SELECTION
    assert all(p["required"] is True for p in projections)
    assert doc["selection"]["status"] == "complete"


@pytest.mark.parametrize(
    "ref",
    CTO_SELECTION,
)
def test_each_selected_binding_names_cto_mode_and_pins_its_bundle(ref: str) -> None:
    entry = next(p for p in cto_mode.load_contract()["selection"]["projections"] if p["ref"] == ref)
    binding = yaml.safe_load((REPO / entry["binding"]).read_text())
    assert "cto_mode_active" in binding["load_condition"]["when"]
    assert binding["load_condition"]["repository_presence_alone_loads"] is False
    pins = binding["input"]["authority"]
    lock = json.loads((REPO / binding["input"]["bundle"]["path"] / "bundle.lock.json").read_text())
    assert lock["projection_profile"] == {"ref": ref, "digest": pins["projection_profile_digest"]}
    decided = {
        (d["candidate_ref"], d["candidate_digest"]) for d in binding["admission"]["decisions"]
    }
    assert (ref, pins["projection_profile_digest"]) in decided


def test_off_by_default(tmp_path: Path) -> None:
    report = cto_mode.evaluate(tmp_path, verify=_verify({TC: cto_mode.ADMITTED}), session_id=SID)
    assert report["mode"] == "OFF"
    assert "load" not in report


def test_requested_and_admitted_is_active_with_composed_view(tmp_path: Path) -> None:
    cto_mode.request(tmp_path, session_id=SID)
    report = cto_mode.evaluate(tmp_path, verify=_verify(ALL_ADMITTED), session_id=SID)
    assert report["mode"] == "ACTIVE"
    assert [item["ref"] for item in report["load"]] == CTO_SELECTION
    composed = str(REPO / "generated/governance/technical_coordination/composed.json")
    assert report["load"][0] == {
        "ref": TC,
        "composed_view": composed,
        "views": [composed],
        "provenance": None,
    }
    assert all(Path(item["composed_view"]).is_file() for item in report["load"])


@pytest.mark.parametrize("status", ["BUNDLE_VERIFIED", "BLOCKED", "REJECTED", "STALE"])
def test_required_projection_not_admitted_blocks_and_loads_nothing(
    tmp_path: Path, status: str
) -> None:
    cto_mode.request(tmp_path, session_id=SID)
    report = cto_mode.evaluate(
        tmp_path, verify=_verify({**ALL_ADMITTED, TC: status}), session_id=SID
    )
    assert report["mode"] == "BLOCKED"
    assert report["load"] == []
    assert [b["ref"] for b in report["blockers"]] == [TC]


def test_optional_projection_unavailable_does_not_block(tmp_path: Path) -> None:
    doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
    doc["selection"]["projections"][0]["required"] = False
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    cto_mode.request(tmp_path, contract_path=path, session_id=SID)
    report = cto_mode.evaluate(
        tmp_path,
        contract_path=path,
        verify=_verify({**ALL_ADMITTED, TC: "BLOCKED"}),
        session_id=SID,
    )
    assert report["mode"] == "ACTIVE"
    assert [item["ref"] for item in report["load"]] == CTO_SELECTION[1:]
    assert report["projections"][0]["status"] == "BLOCKED"


def test_contract_change_after_request_is_stale(tmp_path: Path) -> None:
    path = _contract(tmp_path)
    cto_mode.request(tmp_path, contract_path=path, session_id=SID)
    path.write_text(path.read_text() + "# widened\n")
    report = cto_mode.evaluate(
        tmp_path, contract_path=path, verify=_verify({TC: cto_mode.ADMITTED}), session_id=SID
    )
    assert report["mode"] == "STALE"


@pytest.mark.parametrize(
    "mutation, reason",
    [
        ({"activation": {"default": True, "always_enabled": False}}, "MODE_MUST_BE_OPT_IN"),
        ({"activation": {"default": False, "always_enabled": True}}, "MODE_MUST_BE_OPT_IN"),
        ({"selection": {"projections": []}}, "SELECTION_EMPTY"),
        (
            {"selection": {"projections": [{"ref": TC, "binding": "nope.yaml", "required": True}]}},
            "BINDING_ABSENT",
        ),
        (
            {
                "selection": {
                    "projections": [
                        {
                            "ref": "l9.projection/other@1",
                            "binding": "governance/projection-bindings/technical-coordination.yaml",
                            "required": True,
                        }
                    ]
                }
            },
            "BINDING_REF_MISMATCH",
        ),
    ],
)
def test_malformed_contract_fails_closed(tmp_path: Path, mutation: dict, reason: str) -> None:
    path = _contract(tmp_path, **mutation)
    with pytest.raises(cto_mode.ContractError, match=reason):
        cto_mode.load_contract(path)
    (tmp_path / cto_mode.STATE_REL).parent.mkdir(parents=True)
    (tmp_path / cto_mode.STATE_REL).write_text("{}")
    report = cto_mode.evaluate(
        tmp_path, contract_path=path, verify=_verify({TC: cto_mode.ADMITTED}), session_id=SID
    )
    assert report["mode"] == "REJECTED"


def test_corrupt_state_is_rejected(tmp_path: Path) -> None:
    (tmp_path / cto_mode.STATE_REL).parent.mkdir(parents=True)
    (tmp_path / cto_mode.STATE_REL).write_text('{"schema": "other"}')
    assert cto_mode.evaluate(tmp_path, verify=_verify({}), session_id=SID)["mode"] == "REJECTED"


def test_cli_on_blocks_without_admitted_bundle_then_off_removes_only_state(tmp_path: Path) -> None:
    keep = tmp_path / ".l9" / "keep.txt"
    keep.parent.mkdir(parents=True)
    keep.write_text("unrelated")
    script = REPO / "ops/autonomy/cto_mode.py"
    on = subprocess.run(
        [sys.executable, str(script), "on", "--workspace", str(tmp_path), "--session-id", SID],
        capture_output=True,
        text=True,
        check=False,
    )
    report = json.loads(on.stdout)
    # Admission is resolved against an authority checkout; without one nothing is loaded.
    assert on.returncode == 3, on.stdout + on.stderr
    assert report["mode"] == "BLOCKED"
    assert report["load"] == []
    off = subprocess.run(
        [sys.executable, str(script), "off", "--workspace", str(tmp_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(off.stdout) == {"mode": "OFF", "state_removed": True}
    assert not (tmp_path / cto_mode.STATE_REL).exists()
    assert keep.read_text() == "unrelated"


def test_request_from_another_session_does_not_carry_over(tmp_path: Path) -> None:
    cto_mode.request(tmp_path, session_id=SID)
    report = cto_mode.evaluate(
        tmp_path, verify=_verify({TC: cto_mode.ADMITTED}), session_id="session-b"
    )
    assert report["mode"] == "OFF"
    assert report["reason"] == "REQUESTED_IN_ANOTHER_SESSION"
    assert "load" not in report


def _clear_host_session(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in cto_mode.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)


def test_unresolvable_session_never_activates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_host_session(monkeypatch)
    with pytest.raises(cto_mode.ContractError, match="SESSION_UNRESOLVED"):
        cto_mode.request(tmp_path)
    cto_mode.request(tmp_path, session_id=SID)
    report = cto_mode.evaluate(tmp_path, verify=_verify({TC: cto_mode.ADMITTED}))
    assert report["mode"] == "OFF"
    assert report["reason"] == "SESSION_UNRESOLVED"


def test_session_resolves_from_host_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_host_session(monkeypatch)
    assert cto_mode.resolve_session_id() is None
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "default")
    assert cto_mode.resolve_session_id() is None
    monkeypatch.setenv("CURSOR_CONVERSATION_ID", "conv-1")
    assert cto_mode.resolve_session_id() == "conv-1"
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", "cse-1")
    assert cto_mode.resolve_session_id() == "conv-1"
    monkeypatch.delenv("CURSOR_CONVERSATION_ID")
    assert cto_mode.resolve_session_id() == "cse-1"
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc-1")
    assert cto_mode.resolve_session_id() == "cc-1"
    monkeypatch.setenv("CURSOR_SESSION_ID", "cur-1")
    assert cto_mode.resolve_session_id() == "cur-1"
    assert cto_mode.resolve_session_id("explicit") == "explicit"


@pytest.mark.parametrize(
    "script",
    ["cto_mode.py", "architect_mode.py", "coding_agent_mode.py"],
)
def test_cli_on_binds_the_host_conversation_without_a_session_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: str
) -> None:
    monkeypatch.setenv("CURSOR_CONVERSATION_ID", "conv-auto")
    on = subprocess.run(
        [
            sys.executable,
            str(REPO / "ops/autonomy" / script),
            "on",
            "--workspace",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    report = json.loads(on.stdout)
    assert on.returncode == 3, on.stdout + on.stderr
    assert report["mode"] == "BLOCKED"
    assert "SESSION_UNRESOLVED" not in on.stdout
    state = json.loads(next(tmp_path.glob(".l9/*-mode/session.json")).read_text())
    assert state["session_id"] == "conv-auto"


# --- operating protocol: the CTO swarm invariants (operator-directed 2026-11-13) ---

SWARM_INVARIANTS = {
    "minimal_operator_pings",
    "swarm_never_pings_operator",
    "frictionless_cto_swarm_channel",
    "operator_approves_merges_only",
    "publisher_owns_its_pr",
    "cto_integrates_never_remediates",
    "fixed_reusable_pool",
    "repositories_attached_at_launch",
    "every_launched_session_reports_by_transcript",
    "scope_corrections_interrupt",
}


def test_child_launch_puts_reporting_in_the_system_prompt_and_never_a_send_tool() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    rules = " ".join(protocol["child_launch_rules"])
    assert "launch system prompt" in rules
    assert "never instructs" in rules
    briefs = " ".join(protocol["child_brief_must_include"])
    assert "never ask the operator to approve publishing" in briefs


def test_contract_carries_the_swarm_invariants_and_grants_no_permission() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    assert protocol["grants_permission"] is False
    assert SWARM_INVARIANTS <= set(protocol["invariants"])
    assert "cannot be delegated" in protocol["roles"]["cto"]
    briefs = " ".join(protocol["child_brief_must_include"])
    assert "coding-agent mode" in briefs.lower()
    assert "non-shallow" in briefs
    assert "never a cross-session send tool" in briefs
    claude = protocol["transport"]["claude-code"]
    assert claude["cto_to_swarm"] == "mcp__claude-code-remote__send_message"
    assert "list_events" in claude["swarm_to_cto"]
    # Safety notifications are never suppressed by the minimal-ping invariant.
    assert "never suppressed" in protocol["invariants"]["minimal_operator_pings"]


@pytest.mark.parametrize("statuses", ["admitted", "blocked"])
def test_operating_protocol_is_emitted_when_active_or_blocked(
    tmp_path: Path, statuses: str
) -> None:
    cto_mode.request(tmp_path, session_id=SID)
    by_ref = ALL_ADMITTED if statuses == "admitted" else {**ALL_ADMITTED, TC: "BLOCKED"}
    report = cto_mode.evaluate(tmp_path, verify=_verify(by_ref), session_id=SID)
    assert report["mode"] == ("ACTIVE" if statuses == "admitted" else "BLOCKED")
    assert report["operating_protocol"] == cto_mode.load_contract()["operating_protocol"]


def test_operating_protocol_is_not_emitted_when_off(tmp_path: Path) -> None:
    report = cto_mode.evaluate(tmp_path, verify=_verify(ALL_ADMITTED), session_id=SID)
    assert report["mode"] == "OFF"
    assert "operating_protocol" not in report


@pytest.mark.parametrize(
    ("protocol", "reason"),
    [
        ("text", "OPERATING_PROTOCOL_MALFORMED"),
        ({"grants_permission": True, "invariants": {"x": "y"}}, "MUST_GRANT_NO_PERMISSION"),
        ({"invariants": {"x": "y"}}, "MUST_GRANT_NO_PERMISSION"),
        ({"grants_permission": False, "invariants": {}}, "INVARIANTS_EMPTY"),
        ({"grants_permission": False, "invariants": {"x": " "}}, "INVARIANT_MALFORMED"),
    ],
)
def test_malformed_operating_protocol_fails_closed(
    tmp_path: Path, protocol: object, reason: str
) -> None:
    path = _contract(tmp_path, operating_protocol=protocol)
    with pytest.raises(cto_mode.ContractError, match=reason):
        cto_mode.load_contract(path)


# --- canonical child launch prompt (rendered, never hand-written) ---

import projection_mode  # noqa: E402


def test_child_prompt_renders_the_reporting_route_and_names_no_send_tool() -> None:
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "session_cto_x")
    assert "session_cto_x" in text
    assert "{cto_session}" not in text
    for prefix in ("CTO-STATUS:", "CTO-QUESTION:", "CTO-BLOCKER:"):
        assert prefix in text
    assert "send_message" not in text
    assert "never call a cross-session messaging tool" in text
    assert "Never ask the operator to approve publishing" in text
    assert "a shallow checkout gives a false ADMITTED_REVISION_NOT_INTEGRATED" in text


def test_child_prompt_cli_prints_plain_text(tmp_path: Path) -> None:
    out = subprocess.run(
        [
            sys.executable,
            str(REPO / "ops/autonomy/cto_mode.py"),
            "child-prompt",
            "--cto-session",
            "session_cto_y",
            "--workspace",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=True,
        env=_stub_env(),
    ).stdout
    assert out.startswith("ROLE: CODING AGENT")
    assert "session_cto_y" in out


def test_child_prompt_requires_a_cto_session() -> None:
    with pytest.raises(cto_mode.ContractError, match="CTO_SESSION_UNRESOLVED"):
        projection_mode.render_child_prompt(cto_mode.load_contract(), " ")


def test_child_prompt_carrying_a_second_bootstrap_fails_closed(tmp_path: Path) -> None:
    doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
    doc["operating_protocol"]["child_system_prompt"] += (
        ' Then run bash "$HOME/.l9/bin/l9-materialize-governance" <clone>.'
    )
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    with pytest.raises(cto_mode.ContractError, match="CHILD_SYSTEM_PROMPT_SECOND_BOOTSTRAP"):
        cto_mode.load_contract(path)


@pytest.mark.parametrize(
    ("template", "reason"),
    [
        ("", "CHILD_SYSTEM_PROMPT_MALFORMED"),
        ("CTO-STATUS: CTO-QUESTION: CTO-BLOCKER: only", "CHILD_SYSTEM_PROMPT_INCOMPLETE"),
        (
            "{cto_session} CTO-STATUS: CTO-QUESTION: CTO-BLOCKER: Never invoke the "
            'l9-coding-agent skill; coding_agent_mode.py" on ACTIVE; CTO-STATUS: ready-to-merge; '
            "CTO-STATUS: idle; CTO ASSIGN; there is one bootstrap path and no other; "
            "never clone governance or Quantum-L9/.github yourself; "
            "CTO TRANSFER <new session id>; You own every PR you published until it merges; "
            'session_role.py" register-child --cto-session {cto_session} PR_REMEDIATE=1 make pr; '
            "report via send_message",
            "CHILD_SYSTEM_PROMPT_NAMES_SEND_TOOL",
        ),
    ],
)
def test_malformed_child_prompt_fails_closed(tmp_path: Path, template: str, reason: str) -> None:
    doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
    doc["operating_protocol"]["child_system_prompt"] = template
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    with pytest.raises(cto_mode.ContractError, match=reason):
        cto_mode.load_contract(path)


def test_child_prompt_deploys_agents_with_coding_agent_mode_enabled() -> None:
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "session_cto_z")
    assert 'ops/autonomy/coding_agent_mode.py" on --workspace' in text
    assert "Make NO code change until it reports ACTIVE" in text
    assert "rev-parse --is-shallow-repository prints false" in text
    assert "HEAD must equal its origin/main" in text
    protocol = cto_mode.load_contract()["operating_protocol"]
    assert "not counted as deployed until" in " ".join(protocol["child_launch_rules"])
    assert "coding-agent mode is ACTIVE" in " ".join(protocol["check_in"])


def test_child_prompt_without_coding_agent_mode_fails_closed(tmp_path: Path) -> None:
    doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
    doc["operating_protocol"]["child_system_prompt"] = (
        "{cto_session} CTO-STATUS: CTO-QUESTION: CTO-BLOCKER: ACTIVE, start coding now."
    )
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    with pytest.raises(cto_mode.ContractError, match="CHILD_SYSTEM_PROMPT_INCOMPLETE"):
        cto_mode.load_contract(path)


# --- complete-protocol validation and per-host continuation (Codex review on #968) ---


@pytest.mark.parametrize(
    "section", ["roles", "pre_launch", "child_brief_must_include", "child_launch_rules", "check_in"]
)
def test_missing_or_mistyped_protocol_section_fails_closed(tmp_path: Path, section: str) -> None:
    for broken in (None, "text", [] if section != "roles" else {}):
        doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
        if broken is None:
            del doc["operating_protocol"][section]
        else:
            doc["operating_protocol"][section] = broken
        path = tmp_path / "MODE.yaml"
        path.write_text(yaml.safe_dump(doc, sort_keys=False))
        with pytest.raises(cto_mode.ContractError, match=f"SECTION_MALFORMED: {section}"):
            cto_mode.load_contract(path)


@pytest.mark.parametrize("host", ["claude-code", "cursor"])
def test_every_host_transport_declares_how_a_stopped_child_is_continued(
    tmp_path: Path, host: str
) -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    assert protocol["transport"][host]["continuation"].strip()
    doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
    del doc["operating_protocol"]["transport"][host]["continuation"]
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    with pytest.raises(cto_mode.ContractError, match=f"TRANSPORT_INCOMPLETE: {host}"):
        cto_mode.load_contract(path)


def test_cursor_registers_from_the_local_checkout_without_add_repo() -> None:
    """Copilot on #1020: the shared prompt must not require Claude cloud attachment."""
    protocol = cto_mode.load_contract()["operating_protocol"]
    invariant = protocol["invariants"]["repositories_attached_at_launch"]
    assert "On Cursor" in invariant
    assert "does not call add_repo" in invariant
    brief = " ".join(protocol["child_brief_must_include"])
    assert "skip add_repo and register_repo_root" in brief
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "s")
    assert "On Cursor the workspace is already a local checkout" in text
    assert "do not call add_repo or register_repo_root" in text
    assert text.index("L9_AUTHORITY_ROOT") < text.index("L9_AUTHORITY_MANAGED_ROOT")


def test_cursor_continuation_is_re_dispatch_not_wakeup() -> None:
    cursor = cto_mode.load_contract()["operating_protocol"]["transport"]["cursor"]
    assert "re-dispatching the same lane" in cursor["continuation"]
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "s")
    assert "re-dispatching your lane" in text


def test_swarm_uses_the_coding_agent_mode_and_projection_never_the_skill() -> None:
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "s")
    assert "l9.projection/coding-agent-execution@1" in text
    assert "Never invoke the l9-coding-agent skill" in text
    briefs = " ".join(cto_mode.load_contract()["operating_protocol"]["child_brief_must_include"])
    assert "never the l9-coding-agent skill" in briefs


# --- protocol v2: fixed pool, publisher-owned PRs, CTO never remediates (2026-11-16) ---


def test_publisher_owns_its_pr_and_the_cto_never_remediates() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    assert protocol["version"] == 9
    invariants = protocol["invariants"]
    owner = invariants["publisher_owns_its_pr"]
    assert "ready to merge" in owner
    assert "never merges" in owner.lower()
    assert "never adds scope to a running lane" in owner
    cto = invariants["cto_integrates_never_remediates"]
    assert "never through a subagent" in cto
    assert "never pushes to a lane's branch" in cto
    assert "never remediates" in cto
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "s")
    assert "OWN YOUR PR" in text
    assert "CTO-STATUS: ready-to-merge" in text
    assert "CTO-STATUS: idle" in text
    assert "never rebase or force-push" in text
    assert "Do not subscribe to" not in text
    # CTO-DEDUP: the brief points at the child prompt's OWN YOUR PR, which owns the method.
    briefs = " ".join(protocol["child_brief_must_include"])
    assert "owned by child_system_prompt OWN YOUR PR" in briefs
    assert "Subscribe to your PR's activity at publication" in text
    check_in = " ".join(protocol["check_in"])
    assert "CTO REMEDIATE" in check_in
    assert "Never push to a lane's branch" in check_in
    assert "yourself, surgically" not in check_in


# --- protocol v6: CI is the per-merge proof; audit runs alongside CI (D30, 2026-12-01) ---


def test_per_merge_proof_is_ci_at_the_live_head_not_a_local_candidate() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    cto = protocol["invariants"]["cto_integrates_never_remediates"]
    assert "required CI green on the PR's live head" in cto
    assert "builds no local" in cto and "integration candidate per merge" in cto
    assert "only for diagnosing a red CI" in cto
    assert "runs integration testing itself" not in cto
    check_in = " ".join(protocol["check_in"])
    assert "build no local candidate per merge" in check_in
    assert "before any merge or" not in check_in
    integration = " ".join(protocol["campaign_tooling"]["integration"])
    assert "No merge before integration" not in integration
    assert "No local integration candidate is built per merge" in integration
    assert "--purpose diagnosis" in integration
    assert "never merge or completion evidence" in integration


#: The per-merge rule, verbatim (master correction on #1315). Mode law also covers
#: repositories without a strict up-to-date rule, so "behind" is GitHub's judgement
#: (mergeable_state), never a commit count.
_PER_MERGE_RULE = (
    "required CI green on the PR's live head, and the head not behind its base where the "
    "base branch's rules require it to be up to date (GitHub mergeable_state neither "
    "`behind` nor `blocked`); under a merge queue the queue's merge-group run is the proof"
)


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_per_merge_rule_is_stated_identically_in_every_place() -> None:
    contract = cto_mode.load_contract()
    protocol = contract["operating_protocol"]
    places = {
        "cto_integrates_never_remediates": protocol["invariants"][
            "cto_integrates_never_remediates"
        ],
        "integration_agent": protocol["roles"]["integration_agent"],
        "MERGE": projection_mode.render_reporting_cto_prompt(contract, "s"),
        "check_in": " ".join(protocol["check_in"]),
        "campaign_tooling.integration": " ".join(protocol["campaign_tooling"]["integration"]),
    }
    lcto = _flat((REPO / "commands" / "lcto.md").read_text(encoding="utf-8"))
    for name, text in {**places, "lcto.md": lcto}.items():
        flat = _flat(text)
        assert "0 commits behind" not in flat, name
        assert "0 behind" not in flat, name
        if name != "lcto.md":
            assert _PER_MERGE_RULE in flat, name
    assert "neither `behind` nor `blocked`" in lcto
    assert "merge-group run is the proof" in lcto
    # The per-merge reader is GitHub over REST, not a named board or train tool.
    for name in ("cto_integrates_never_remediates", "integration_agent", "check_in"):
        assert "mergeable_state and the required contexts over REST" in _flat(places[name])
    integration = places["campaign_tooling.integration"]
    per_merge = next(s for s in protocol["campaign_tooling"]["integration"] if "Per merge" in s)
    assert "pr_board" not in per_merge and "cto_train" not in per_merge, integration
    assert "mergeable_state and the required contexts over REST" in per_merge


def test_non_strict_behind_mergeable_is_merge_and_strict_behind_is_not() -> None:
    """Non-strict base: a head behind the base by commits is still mergeable (GitHub
    reports CLEAN, never BEHIND), so the board says merge. A strict base reports BEHIND,
    which is not mergeable. This is the executable form of _PER_MERGE_RULE."""
    import pr_board

    required = ["Lint and Type Check", "Test Suite"]
    green = [{"name": name, "conclusion": "SUCCESS"} for name in required]

    def facts(merge_state: str, strict: bool) -> dict[str, Any]:
        return {
            "view": {
                "number": 1,
                "headRefName": "agent/x/lane",
                "baseRefName": "main",
                "mergeable": "MERGEABLE",
                "mergeStateStatus": merge_state,
                "reviewDecision": "APPROVED",
                "statusCheckRollup": green,
                "reviewThreads": {"nodes": []},
            },
            "required": required,
            "strict": strict,
            "conflicted_paths": [],
        }

    assert pr_board.decide(facts("CLEAN", strict=False))["board"] == pr_board.MERGE
    assert pr_board.decide(facts("BEHIND", strict=True))["board"] != pr_board.MERGE
    assert pr_board.decide(facts("BLOCKED", strict=False))["board"] != pr_board.MERGE


def test_combined_proof_is_still_owed_at_close_release_and_seams() -> None:
    contract = cto_mode.load_contract()
    must_not = contract["behavioral_scope"]["must_not"]
    assert "claim_integrated_completion_from_individual_green_results" in must_not
    protocol = contract["operating_protocol"]
    for text in (
        protocol["invariants"]["cto_integrates_never_remediates"],
        " ".join(protocol["check_in"]),
        " ".join(protocol["campaign_tooling"]["integration"]),
        protocol["roles"]["integration_agent"],
    ):
        assert "campaign close" in text, text
        assert "release admission" in text, text
        assert "cross-repository seam" in text, text
    assert "never through a subagent" in protocol["invariants"]["cto_integrates_never_remediates"]
    lcto = " ".join((REPO / "commands" / "lcto.md").read_text(encoding="utf-8").split())
    assert "Integrate before merging" not in lcto
    assert "**Combined proof** at campaign close, at release admission" in lcto
    assert "never claims integrated completion from individually green results" in lcto


def test_reporting_cto_reports_each_ready_pr_at_once() -> None:
    text = projection_mode.render_reporting_cto_prompt(cto_mode.load_contract(), "s")
    assert "ready-to-merge <pr> <head> at once, never held for a check-in" in text
    assert "audit PASS at that same head" in text
    assert "when a lane set is ready to merge" not in text
    assert "only on a CTO DIRECTIVE from the master" in text


#: The D30 tokens REPORTING_CTO_PROMPT_REQUIRED pins (ops/autonomy/projection_mode.py).
_D30_REPORTING_TOKENS = (
    "the head not behind its base where the base branch's rules require it to be up to date",
    "under a merge queue the queue's merge-group run is the proof",
    "ready-to-merge <pr> <head> at once, never held for a check-in",
    "owed at campaign close and at release admission",
)


@pytest.mark.parametrize("token", _D30_REPORTING_TOKENS)
def test_reporting_prompt_without_a_d30_token_fails_closed(token: str) -> None:
    assert token in projection_mode.REPORTING_CTO_PROMPT_REQUIRED
    template = cto_mode.load_contract()["operating_protocol"]["reporting_cto_system_prompt"]
    assert token in template
    projection_mode.check_reporting_cto_system_prompt(template)
    with pytest.raises(
        cto_mode.ContractError, match="REPORTING_CTO_SYSTEM_PROMPT_INCOMPLETE"
    ) as excinfo:
        projection_mode.check_reporting_cto_system_prompt(template.replace(token, ""))
    assert token in str(excinfo.value)


def test_audit_runs_alongside_ci_and_ready_is_reported_on_arrival() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    audit = protocol["invariants"]["audit_runs_alongside_ci"]
    assert "in parallel with CI" in audit
    # The auditor never schedules itself; the CTO's check-in relays heads (≤7 min).
    assert "The auditor never schedules itself" in audit
    assert "Send Later is never used for PR watching" in audit
    assert "at most seven minutes" in audit
    assert "CTO AUDIT <pr> <head>" in audit
    assert "over REST" in audit
    # The auditor is the independent reviewer: it audits itself and delegates nothing
    # (operator ruling 2026-12-02).
    assert "audits every relayed head itself, in its own session" in audit
    assert "never\n" not in audit
    assert "never launches a review subagent" in " ".join(audit.split())
    assert "fans out" not in audit
    assert (
        "never launch a subagent or another session to review for you"
        in (protocol["child_system_prompt"])
    )
    # A pure merge of the base carries the verdict only when the proof holds; CTO-DEDUP: the
    # proof is merge_policy.py's and the auditor's method is its launch prompt's, by reference.
    assert "ops/autonomy/merge_policy.py (PR-P B2) owns what proves a" in audit
    assert "AUDIT_VERDICT_INSTRUCTION" in audit
    assert "never against the CTO's relay" in cto_mode.AUDIT_VERDICT_INSTRUCTION
    assert "without re-auditing" in audit
    assert "Any other new head is audited again" in audit
    assert "never held for a check-in or batched" in audit
    assert "Coding agents still never call a cross-session tool" in audit
    claude = protocol["transport"]["claude-code"]
    assert "auditor_wakeup" not in claude
    assert "never schedules itself and never calls send_later" in claude["audit_relay"]
    assert "CTO AUDIT <pr> <head>" in claude["audit_relay"]
    assert "about every 20 minutes" in claude["cto_wakeup"]
    assert "at most every 7 minutes while a campaign PR head awaits audit" in claude["cto_wakeup"]
    check_in = " ".join(protocol["check_in"])
    assert "at most every seven minutes" in check_in
    assert "relay every new head to the auditor" in check_in
    assert "needs no re-audit" in check_in
    assert "never batch it for a check-in" in check_in
    # The coding-agent role contract is unchanged: still no cross-session tool.
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "s")
    assert "never call a cross-session messaging tool" in text


def test_pool_legibility_touches_only_the_ctos_own_sessions() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    rule = protocol["invariants"]["pool_legibility"]
    assert "lane merged or closed and for which no further lane is planned" in rule
    assert "<lane> — <state>" in rule
    assert "blocked-by:<pr>" in rule
    assert "only for sessions it launched, never for the master" in rule
    pool = protocol["invariants"]["fixed_reusable_pool"]
    assert "archived only when the campaign closes" not in pool
    assert "earlier under pool_legibility" in pool
    assert "own pool sessions only" in protocol["transport"]["claude-code"]["pool_legibility"]


def test_pool_is_capped_at_five_and_reused_never_relaunched() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    pool = protocol["invariants"]["fixed_reusable_pool"]
    assert "at most five" in pool
    assert "no session is launched after bootstrap" in pool
    assert "at most five" in protocol["roles"]["swarm"]
    assert "launch nothing" in " ".join(protocol["check_in"])
    assert any("at most five" in rule for rule in protocol["child_launch_rules"])
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "s")
    # ASSIGN is the only widening verb, and only for an idle agent.
    assert "CTO ASSIGN <lane-id>" in text
    assert "valid only while you are idle" in text
    assert "They narrow or clarify scope; they never widen it" in text


def test_children_bootstrap_on_the_one_path_the_cto_uses() -> None:
    """Operator decision 2026-11-20: one bootstrap path, no child-only bootstrap."""
    protocol = cto_mode.load_contract()["operating_protocol"]
    launch = protocol["transport"]["claude-code"]["child_launch"]
    assert "source_url = Quantum-L9/Cursor-Governance for every lane" in launch
    assert "never Cursor-Governance" in launch
    assert "Quantum-L9/.github" not in launch
    assert "source_revision" not in launch
    invariant = protocol["invariants"]["repositories_attached_at_launch"]
    assert "One bootstrap path" in invariant
    assert "no" in invariant and "child-only bootstrap" in invariant
    assert "never mid-campaign" in invariant
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "s")
    assert "there is one bootstrap path and no other" in text
    assert "never mid-lane" in text
    assert "never work around it" in text
    for gone in (
        "l9-materialize-governance",
        "DEGRADED",
        'ff.sh" --ssot',
        "Quantum-L9/Cursor-Governance (access",
    ):
        assert gone not in text, gone


def test_every_launched_session_gets_the_rendered_prompt() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    rule = protocol["invariants"]["every_launched_session_reports_by_transcript"]
    assert "operator drives directly" in rule
    assert "never asks for, or invites, a reply" in rule
    assert any("including one the operator will drive" in r for r in protocol["child_launch_rules"])


def test_scope_corrections_interrupt_and_handoff_keeps_the_pool() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    assert protocol["transport"]["claude-code"]["scope_correction_priority"] == "now"
    assert "before it publishes" in protocol["invariants"]["scope_corrections_interrupt"]
    handoff = " ".join(protocol["handoff"])
    assert "adopts the pool" in handoff
    assert "nothing is relaunched" in handoff


def test_cursor_slots_continue_by_re_dispatch_within_the_five_slot_cap() -> None:
    """Copilot on #1004: a Cursor Task ends, so reuse is per logical slot, not per session."""
    pool = cto_mode.load_contract()["operating_protocol"]["invariants"]["fixed_reusable_pool"]
    assert "five logical pool" in pool
    assert "re-dispatching it as a new Task" in pool
    assert "not a new pool member" in pool


def test_owner_keeps_a_repair_path_after_taking_another_lane() -> None:
    """Copilot on #1004: a late finding on a ready lane goes back to its owner."""
    protocol = cto_mode.load_contract()["operating_protocol"]
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "s")
    assert "You own every PR you published until it merges" in text
    assert "CTO REMEDIATE <pr> restores that PR's lane scope" in text
    assert "ready to merge but not yet merged does not make you non-idle" in text
    assert "after that agent has taken another lane" in " ".join(protocol["check_in"])


def test_coordinator_transfer_is_explicit_and_re_registers_the_role() -> None:
    """Copilot on #1004: a successor CTO needs a defined way to take the pool."""
    protocol = cto_mode.load_contract()["operating_protocol"]
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "s_old")
    assert "until it sends CTO TRANSFER <new session id>" in text
    assert "re-run the ROLE REGISTRATION command below with --cto-session <new session id>" in text
    assert "a TRANSFER from any other session is ignored" in text
    handoff = " ".join(protocol["handoff"])
    assert "CTO TRANSFER" in handoff
    assert "register-child --cto-session" in handoff
    assert "never changes who the coordinator is" in handoff


def test_missing_handoff_section_fails_closed(tmp_path: Path) -> None:
    doc = yaml.safe_load(cto_mode.MODE_CONTRACT.read_text())
    del doc["operating_protocol"]["handoff"]
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    with pytest.raises(cto_mode.ContractError, match="SECTION_MALFORMED: handoff"):
        cto_mode.load_contract(path)


def test_cto_to_swarm_transport_is_pre_approved_in_the_claude_settings_template() -> None:
    """Invariant frictionless_cto_swarm_channel: the CTO's send tool never waits on the operator.

    The tool the contract names for CTO -> swarm messages on Claude Code must be
    allowed outright in the settings every Claude Code session is projected from,
    and never routed back to a prompt by an ask or deny rule.
    """
    protocol = cto_mode.load_contract()["operating_protocol"]
    tool = protocol["transport"]["claude-code"]["cto_to_swarm"]
    template = json.loads(
        (REPO / "environment/agents/adapters/claude-code/settings.template.json").read_text()
    )
    permissions = template["permissions"]
    assert tool in permissions["allow"]
    assert tool not in permissions.get("ask", [])
    assert tool not in permissions.get("deny", [])


# --- child launch: one bootstrap path from the lane repository (2026-11-20) ---

FROZEN_PREFIXES = (
    '"$HOME/.cursor-governance/.venv/bin/python" '
    '"$HOME/.cursor-governance/ops/autonomy/session_role.py" register-child',
    '"$HOME/.cursor-governance/.venv/bin/python" '
    '"$HOME/.cursor-governance/ops/autonomy/coding_agent_mode.py" on',
)


def test_child_launch_source_is_cursor_governance_for_every_lane() -> None:
    """Operator ruling 2026-11-20: children start with Cursor-Governance as source."""
    protocol = cto_mode.load_contract()["operating_protocol"]
    claude = protocol["transport"]["claude-code"]
    child = claude["child_session"]
    assert child["source"] == projection_mode.CHILD_SOURCE_GOVERNANCE
    assert child["source_repository"] == "Quantum-L9/Cursor-Governance"
    assert child["effort"] == "medium"
    assert child["permission_mode"] == "auto"
    assert "model" not in child  # the contract pins no model id; launch-spec takes --model
    rules = " ".join(protocol["child_launch_rules"])
    assert "Quantum-L9/Cursor-Governance" in rules
    assert "A lane repository is never" in rules
    assert "There is no child-only" in rules
    assert "ff.sh --ssot" not in rules
    assert "launch-spec" in rules


def test_dot_github_lane_is_attached_with_push_as_the_child_prompt_says() -> None:
    """DOTGITHUB-ATTACH: launch-spec's add_repo list attaches a .github lane with push, so the
    child prompt must permit that attach for a .github lane (and only for it)."""
    lanes = projection_mode._lane_coordinates(["Quantum-L9/.github"])
    assert projection_mode._attachment_list(lanes) == [
        {"owner": "Quantum-L9", "repo": ".github", "access": "push"}
    ]
    assert (
        projection_mode._attachment_list(
            projection_mode._lane_coordinates(["Quantum-L9/Cursor-Governance"])
        )
        == []
    )


def test_child_prompt_never_clones_dot_github_and_keeps_the_frozen_prefixes() -> None:
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "session_cto_f")
    assert "clone Quantum-L9/.github" not in text
    assert "WITHOUT --depth" not in text
    assert "never clone governance or Quantum-L9/.github yourself" in text
    assert "governance is never cloned by you" in text
    # DOTGITHUB-ATTACH: the non-lane prohibition stands; a .github lane attaches it.
    assert (
        "Quantum-L9/.github is never cloned, branched, or pushed by you, and you never call "
        "add_repo for it. The one exception is a lane whose repository is Quantum-L9/.github:"
        in text
    )
    assert "attach it like any lane repository (add_repo push, clone, register_repo_root)" in text
    assert "its merges stay operator-only" in text
    assert "only through its merge queue" in text
    for prefix in FROZEN_PREFIXES:
        assert prefix in text
    assert "--authority-root <resolved>" in text
    assert "L9_AUTHORITY_ROOT" in text
    assert "L9_AUTHORITY_MANAGED_ROOT" in text
    assert "coding_projection_status.py" in text
    assert "missing default path is not by itself a CTO-BLOCKER" in text
    assert "ensure_authority_checkout.sh" in text
    # Attaching repositories precedes role registration.
    assert text.index("REPOSITORIES (precondition of role registration") < text.index(
        "FIRST ACTION, ROLE REGISTRATION"
    )
    # One bootstrap path: the prompt carries no bootstrap step of its own.
    assert "l9-materialize-governance" not in text
    assert 'ff.sh" --ssot' not in text
    template = cto_mode.load_contract()["operating_protocol"]["child_system_prompt"]
    assert template.count("{") == template.count("{cto_session}")


def test_launch_spec_shape() -> None:
    spec = projection_mode.build_launch_spec(
        cto_mode.load_contract(),
        "session_cto_l",
        ["acme/lane", "ACME/lane"],
        model=MODEL,
        title="Lane A",
        tags=["lane:a"],
    )
    assert spec["schema"] == "l9.cto-child-launch-spec/v1"
    assert spec["grants_permission"] is False
    create = spec["create_session"]
    assert create["source_url"] == "https://github.com/Quantum-L9/Cursor-Governance"
    assert create["model"] == MODEL
    assert create["effort"] == "medium"
    assert create["permission_mode"] == "auto"
    assert create["tags"] == ["cto:session_cto_l", "lane:a"]
    assert create["title"] == "Lane A"
    assert create["append_system_prompt"] == projection_mode.render_child_prompt(
        cto_mode.load_contract(), "session_cto_l"
    )
    assert "send_message" not in json.dumps(spec)
    # The lane repository is attached, never the session source.
    assert spec["add_repo"] == [{"owner": "acme", "repo": "lane", "access": "push"}]


@pytest.mark.parametrize(
    "lanes",
    [
        ["acme/lane"],
        ["acme/primary", "acme/second"],
        ["Quantum-L9/Cursor-Governance"],
        ["quantum-l9/cursor-governance", "acme/x"],
        ["acme/x", "Quantum-L9/Cursor-Governance"],
    ],
)
def test_launch_spec_source_is_cursor_governance_for_every_lane(lanes: list[str]) -> None:
    spec = projection_mode.build_launch_spec(cto_mode.load_contract(), "s", lanes, model=MODEL)
    assert spec["create_session"]["source_url"] == "https://github.com/Quantum-L9/Cursor-Governance"
    attached = [f"{a['owner']}/{a['repo']}".lower() for a in spec["add_repo"]]
    expected = [lane.lower() for lane in lanes if lane.lower() != "quantum-l9/cursor-governance"]
    assert attached == expected
    assert all(a["access"] == "push" for a in spec["add_repo"])


def test_launch_spec_further_lane_repos_are_push_attachments() -> None:
    spec = projection_mode.build_launch_spec(
        cto_mode.load_contract(),
        "s",
        ["acme/primary", "acme/second", "ACME/second"],
        model=MODEL,
    )
    assert spec["add_repo"] == [
        {"owner": "acme", "repo": "primary", "access": "push"},
        {"owner": "acme", "repo": "second", "access": "push"},
    ]
    assert "title" not in spec["create_session"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("source", "lane_primary_repository"),
        ("source", "https://github.com/Quantum-L9/.github"),
        ("source_repository", "acme/lane"),
        ("source_repository", "Quantum-L9/.github"),
    ],
)
def test_launch_spec_refuses_a_lane_repository_source(field: str, value: str) -> None:
    contract = cto_mode.load_contract()
    contract["operating_protocol"]["transport"]["claude-code"]["child_session"][field] = value
    with pytest.raises(cto_mode.ContractError, match="CHILD_SESSION_SOURCE_UNSUPPORTED"):
        projection_mode.build_launch_spec(contract, "s", ["acme/lane"], model=MODEL)


def test_launch_spec_requires_a_model() -> None:
    with pytest.raises(cto_mode.ContractError, match="CHILD_MODEL_REQUIRED"):
        projection_mode.build_launch_spec(cto_mode.load_contract(), "s", ["acme/lane"], model=" ")


@pytest.mark.parametrize(
    ("lanes", "reason"),
    [
        ([], "LANE_REPO_REQUIRED"),
        (["no-slash"], "LANE_REPO_MALFORMED"),
        (["a/b/c"], "LANE_REPO_MALFORMED"),
    ],
)
def test_launch_spec_rejects_bad_lane_repos(lanes: list[str], reason: str) -> None:
    with pytest.raises(cto_mode.ContractError, match=reason):
        projection_mode.build_launch_spec(cto_mode.load_contract(), "s", lanes, model=MODEL)


def test_launch_spec_without_declared_child_session_fails_closed() -> None:
    contract = cto_mode.load_contract()
    del contract["operating_protocol"]["transport"]["claude-code"]["child_session"]
    with pytest.raises(cto_mode.ContractError, match="CHILD_SESSION_UNDECLARED"):
        projection_mode.build_launch_spec(contract, "s", ["acme/lane"], model=MODEL)


_BUILDER_BRIEF = """# Lane X
Brief-Kind: builder

## SPEC
SPEC.md
- tests/ops/autonomy/test_x.py::test_y passes

## AUDITOR ACCEPTANCE
- tests/ops/autonomy/test_x.py::test_y is red before the change and green after

## PUBLISH
Finish with `PR_REMEDIATE=1 make pr`.
"""


def _builder_brief(directory: Path) -> str:
    """A complete builder brief: E3 refuses a coding-agent launch without one."""
    path = directory / "BRIEF.md"
    path.write_text(_BUILDER_BRIEF, encoding="utf-8")
    return str(path)


def test_launch_spec_cli_prints_json(tmp_path: Path) -> None:
    out = subprocess.run(
        [
            sys.executable,
            str(REPO / "ops/autonomy/cto_mode.py"),
            "launch-spec",
            "--cto-session",
            "session_cto_c",
            "--lane-repo",
            "acme/lane",
            "--model",
            MODEL,
            "--tag",
            "lane:x",
            "--workspace",
            str(tmp_path),
            "--brief",
            _builder_brief(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=True,
        env=_stub_env(),
    ).stdout
    spec = json.loads(out)
    assert spec["create_session"]["source_url"] == "https://github.com/Quantum-L9/Cursor-Governance"
    assert spec["create_session"]["model"] == MODEL
    assert spec["add_repo"] == [{"owner": "acme", "repo": "lane", "access": "push"}]
    assert spec["preflight"]["ok"] is True
    assert "cto:session_cto_c" in spec["create_session"]["tags"]
    assert not (tmp_path / ".l9").exists()


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["--cto-session", "s"],
        ["--lane-repo", "a/b"],
        ["--cto-session", "s", "--lane-repo", "a/b"],
    ],
)
def test_launch_spec_cli_requires_session_and_lane(argv: list[str]) -> None:
    result = subprocess.run(
        [sys.executable, str(REPO / "ops/autonomy/cto_mode.py"), "launch-spec", *argv],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2


@pytest.mark.parametrize("module", ["architect_mode.py", "coding_agent_mode.py"])
def test_launch_spec_is_cto_only(module: str) -> None:
    result = subprocess.run(
        [sys.executable, str(REPO / "ops/autonomy" / module), "launch-spec"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "invalid choice: 'launch-spec'" in result.stderr


def _cli(command: str, tmp_path: Path, env: dict[str, str], *extra: str):
    argv = [sys.executable, str(REPO / "ops/autonomy/cto_mode.py"), command, "--cto-session", "s"]
    if command == "launch-spec":
        argv += ["--lane-repo", "acme/lane", "--model", MODEL, "--brief", _builder_brief(tmp_path)]
    return subprocess.run(
        [*argv, "--workspace", str(tmp_path), *extra],
        capture_output=True,
        text=True,
        env=env,
    )


def test_launch_preflight_reuses_the_account_env_revision_logic() -> None:
    verifier = projection_mode._account_env_verifier()
    expected = verifier.stub_revision_expected()
    assert expected
    ok = projection_mode.launch_preflight({"L9_STUB_REVISION": expected}, Path("/nonexistent"))
    assert ok["ok"] is True and ok["direction"] == "same"
    behind = projection_mode.launch_preflight(
        {"L9_STUB_REVISION": "2000-01-01.1"}, Path("/nonexistent")
    )
    assert behind["ok"] is False and behind["direction"] == "behind"
    unknown = projection_mode.launch_preflight({}, Path("/nonexistent"))
    assert unknown["ok"] is False and unknown["stub_revision_actual"] is None


@pytest.mark.parametrize("command", ["child-prompt", "launch-spec"])
def test_launch_preflight_match_proceeds(command: str, tmp_path: Path) -> None:
    result = _cli(command, tmp_path, _stub_env())
    assert result.returncode == 0, result.stdout + result.stderr
    assert "OVERRIDDEN" not in result.stderr
    assert not (tmp_path / ".l9").exists()


@pytest.mark.parametrize("command", ["child-prompt", "launch-spec"])
@pytest.mark.parametrize("revision", ["2000-01-01.1", "2999-12-31.9", "garbage"])
def test_launch_preflight_mismatch_is_refused(command: str, revision: str, tmp_path: Path) -> None:
    result = _cli(command, tmp_path, _stub_env(revision))
    assert result.returncode == projection_mode.EXIT_PREFLIGHT_REFUSED == 4
    verdict = json.loads(result.stdout)
    assert verdict["reason"] == "LAUNCH_PREFLIGHT_STUB_REVISION_DRIFT"
    assert verdict["preflight"]["stub_revision_actual"] == revision
    assert "ROLE: CODING AGENT" not in result.stdout


@pytest.mark.parametrize("command", ["child-prompt", "launch-spec"])
def test_launch_preflight_operator_override_is_logged(command: str, tmp_path: Path) -> None:
    result = _cli(
        command, tmp_path, _stub_env("2000-01-01.1"), "--allow-stub-drift", "operator says go"
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "L9 launch preflight OVERRIDDEN" in result.stderr
    log = tmp_path / projection_mode.PREFLIGHT_OVERRIDE_LOG
    entry = json.loads(log.read_text().splitlines()[-1])
    assert entry["command"] == command
    assert entry["reason"] == "operator says go"
    assert entry["preflight"]["stub_revision_actual"] == "2000-01-01.1"
    if command == "launch-spec":
        assert json.loads(result.stdout)["preflight"]["override"]["reason"] == "operator says go"
    else:
        assert result.stdout.startswith("ROLE: CODING AGENT")


def test_launch_preflight_blank_override_does_not_override(tmp_path: Path) -> None:
    result = _cli("launch-spec", tmp_path, _stub_env("2000-01-01.1"), "--allow-stub-drift", " ")
    assert result.returncode == 4


# --- protocol v4: campaign tooling (cto-workflow-v1, 2026-11-23) ---

_TOOL_PATH = re.compile(r"(?<![\w./-])(?:ops|governance)/[\w./-]+\.(?:py|sh|json|yaml)\b")
_TOOL_NAME = re.compile(
    r"`((?:cto_\w+|ci_triage|stack_safe_merge)\.py|ensure_git_merge_drivers\.sh)\b"
)
_CAMPAIGN_STEPS = (
    "campaign_start",
    "decisions",
    "check_in",
    "integration",
    "merge",
    "cross_cto",
    "handoff",
)


def _protocol_text(node: Any) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [t for value in node.values() for t in _protocol_text(value)]
    if isinstance(node, list):
        return [t for value in node for t in _protocol_text(value)]
    return []


def test_campaign_tooling_steps_are_present_and_non_empty() -> None:
    tooling = cto_mode.load_contract()["operating_protocol"]["campaign_tooling"]
    for step in _CAMPAIGN_STEPS:
        items = tooling[step]
        assert isinstance(items, list) and items, step
        assert all(isinstance(i, str) and i.strip() for i in items), step


def test_every_tool_path_named_in_operating_protocol_exists() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    declared = set(protocol["campaign_tooling"]["tools"].values())
    named = {m for text in _protocol_text(protocol) for m in _TOOL_PATH.findall(text)}
    assert declared <= named
    missing = sorted(p for p in named if not (REPO / p).exists())
    assert not missing, f"operating_protocol names paths that do not exist: {missing}"


def test_every_tool_cited_by_name_is_declared() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    declared = {Path(p).name for p in protocol["campaign_tooling"]["tools"].values()}
    tooling = protocol["campaign_tooling"]
    cited = {m for text in _protocol_text(tooling) for m in _TOOL_NAME.findall(text)}
    assert cited, "campaign tooling cites no tool by command"
    assert cited <= declared, sorted(cited - declared)


def test_campaign_tooling_check_in_routes_red_checks_through_triage() -> None:
    tooling = cto_mode.load_contract()["operating_protocol"]["campaign_tooling"]
    check_in = " ".join(tooling["check_in"])
    assert "tick --checkin-text" in check_in
    assert "ci_triage.py classify" in check_in
    merge = " ".join(tooling["merge"])
    assert "never hand-merges a stack" in merge
    assert "stack_safe_merge.py --run --head-sha" in merge


def test_lcto_links_campaign_tooling_instead_of_duplicating_it() -> None:
    text = (REPO / "commands" / "lcto.md").read_text(encoding="utf-8")
    assert "operating_protocol.campaign_tooling" in text
    assert "governance/cto-mode/MODE.yaml" in text


# --- one bootstrap only (operator ruling restated 2026-11-23) ---

# Concrete artifacts of a second bootstrap: a child-only setup script, a governance
# materializer, a DEGRADED child start, or a child cloning/fetching governance itself.
# The existing one-bootstrap sentences name some of these only to forbid them, so the
# guard matches the artifacts and the affirmative forms, never the prohibitions.
_SECOND_BOOTSTRAP = re.compile(
    r"l9-materialize-governance|materialize_governance|setup\.bootstrap\.sh"
    r"|child[-_ ]setup\.sh|start(?:s|ed)? (?:in )?DEGRADED|DEGRADED (?:child )?start(?!,)"
    r"|--degraded|git clone [^\n]*(?:Cursor-Governance|cursor-governance)"
    r"|git (?:-C \S+ )?fetch [^\n]*(?:Cursor-Governance|cursor-governance)"
    r"|ff\.sh\"? --ssot",
    re.IGNORECASE,
)
_ONE_BOOTSTRAP_MODE = (
    "There is no child-only bootstrap, materializer or DEGRADED start",
    "There is no child-only bootstrap; never add one, and never put a bootstrap step in a"
    " child's brief.",
)
_ONE_BOOTSTRAP_LCTO = (
    "SessionStart are its whole bootstrap, with no child-only bootstrap step",
    "there is no child-only bootstrap",
)


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_one_bootstrap_statements_survive_the_campaign_tooling_wiring() -> None:
    mode = _flat(cto_mode.MODE_CONTRACT.read_text(encoding="utf-8"))
    for sentence in _ONE_BOOTSTRAP_MODE:
        assert sentence in mode, sentence
    lcto = _flat((REPO / "commands" / "lcto.md").read_text(encoding="utf-8"))
    for sentence in _ONE_BOOTSTRAP_LCTO:
        assert sentence in lcto, sentence


def test_protocol_and_lcto_name_no_second_bootstrap() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    texts = {"operating_protocol": "\n".join(_protocol_text(protocol))}
    texts["commands/lcto.md"] = (REPO / "commands" / "lcto.md").read_text(encoding="utf-8")
    for where, text in texts.items():
        hits = sorted({m.group(0) for m in _SECOND_BOOTSTRAP.finditer(text)})
        assert not hits, f"{where} names a second bootstrap: {hits}"


@pytest.mark.parametrize(
    "smuggled",
    [
        'run bash "$HOME/.l9/bin/l9-materialize-governance" <clone>',
        "children start DEGRADED until governance is materialized",
        "git clone https://github.com/Quantum-L9/Cursor-Governance ~/.cursor-governance",
        "run environment/agents/adapters/claude-code/setup.bootstrap.sh in the child",
    ],
)
def test_second_bootstrap_guard_catches_a_smuggled_step(smuggled: str) -> None:
    assert _SECOND_BOOTSTRAP.search(smuggled), smuggled


def test_campaign_tooling_is_cto_side_and_adds_no_child_bootstrap_step() -> None:
    tooling = cto_mode.load_contract()["operating_protocol"]["campaign_tooling"]
    assert "The CTO session only" in tooling["runs_in"]
    assert "None of these tools runs at child bootstrap" in tooling["runs_in"]
    steps = " ".join(
        t for k, v in tooling.items() if k not in {"runs_in", "ledger"} for t in _protocol_text(v)
    )
    for word in ("bootstrap", "SessionStart", "setup.sh", "materializ", "DEGRADED"):
        assert word not in steps, word


def test_launch_spec_child_prompt_keeps_the_one_bootstrap_path() -> None:
    spec = projection_mode.build_launch_spec(
        cto_mode.load_contract(), "session_cto_b", ["acme/lane"], model=MODEL
    )
    prompt = spec["create_session"]["append_system_prompt"]
    assert "one bootstrap path and no other" in prompt
    assert not _SECOND_BOOTSTRAP.search(prompt)


# --- protocol v7: one pull request per lane; the auditor commits to it (2026-12-01) ---
# Operator decisions, verbatim (relayed by the master CTO, 2026-12-01 ~23:20Z and ~23:25Z):
# "have auditor commit the test to the pr being audited instead so agent can remediate the
# same pr" and "Make this workflow permanent have it added to Cursor-Governance into the
# swarm protocol somewhere optimal and upstream".

#: The approved one_pr_per_lane sentence (decisions AUDIT-FLOW and SPEC-IN-PR, which supersede
#: D-ONEPR-2 and Q-1334-RED). Owner, 2026-12-02, verbatim excerpts: "Coding agent codes to
#: spec from cto. Auditor audits code in pr and adds tests plural to open pr instead of audit
#: findings. Coding agent fixes pr so tests pass." and "Coding agent should include the spec
#: with the code so auditor has both". This is the approved text, pinned exactly.
_ONE_PR_PER_LANE_APPROVED = (
    "The builder codes to the CTO's spec and publishes the lane's single pull request carrying "
    "both the spec and the code; the auditor audits the code against that spec in the pull "
    "request and delivers its findings as failing tests committed to that same pull request, "
    "never as a separate pull request and never as prose alone; the builder fixes the code "
    "until they pass; at audit the auditor proves its test files are byte-identical to its own "
    "commit, and any builder edit to them fails the audit."
)
#: The CTO protocol text that follows the sentence in the invariant.
_ONE_PR_PER_LANE_PROTOCOL = (
    "One writer at a time: each hand-off names the head sha, and the next writer fetches and "
    "merges before writing (never force, never rebase). Every audit verdict records the "
    "byte-identity check of each auditor-authored test file at the audited head. Enforcement is"
    " procedural: this protocol and the audit verdict; no mechanical check exists yet."
)
_ONE_PR_PER_LANE = f"{_ONE_PR_PER_LANE_APPROVED} {_ONE_PR_PER_LANE_PROTOCOL}"
_BUILDER_SENTENCE = "never edit, move or delete a test the auditor committed to your PR"
_AUDITOR_SENTENCE = (
    "commit your failing tests on the audited head in your own clone and deliver each commit "
    "with ops/autonomy/audit_patch.py export for the lane's builder to apply "
    "(invariants.auditor_patch_route); never push to the lane's PR branch and never open a PR "
    "of your own, and record the byte-identity check in every verdict"
)
_SPEC_AND_CODE_SENTENCES = (
    "As the builder, publish the lane's single pull request carrying both the CTO's spec and "
    "your code.",
    "As the auditor, audit the code against that spec and deliver your findings as failing tests "
    "on that pull request, never as prose alone.",
)


def test_operating_protocol_is_version_seven() -> None:
    assert cto_mode.load_contract()["operating_protocol"]["version"] == 9


def test_one_pr_per_lane_invariant_is_the_approved_sentence_then_the_protocol() -> None:
    invariants = cto_mode.load_contract()["operating_protocol"]["invariants"]
    assert "one_pr_per_lane" in invariants
    assert invariants["one_pr_per_lane"] == _ONE_PR_PER_LANE
    assert invariants["one_pr_per_lane"].startswith(_ONE_PR_PER_LANE_APPROVED)


def test_the_lane_pr_carries_the_spec_and_the_code_and_findings_are_tests() -> None:
    contract = cto_mode.load_contract()
    invariant = contract["operating_protocol"]["invariants"]["one_pr_per_lane"]
    for rejected in ("red-test branch", "spec alone", "first publication"):
        assert rejected not in invariant
    assert "carrying both the spec and the code" in invariant
    assert "never as prose alone" in invariant
    prompt = projection_mode.render_child_prompt(contract, "s")
    for sentence in _SPEC_AND_CODE_SENTENCES:
        assert sentence in prompt
    assert "spec alone" not in prompt and "red-test branch" not in prompt
    lcto = " ".join((REPO / "commands" / "lcto.md").read_text(encoding="utf-8").split())
    assert "red-test branch" not in lcto and "spec alone" not in lcto
    assert "carrying both the CTO's spec and the code" in lcto
    assert "failing tests committed onto that pull request (never as prose alone)" in lcto


def test_publisher_owns_its_pr_admits_only_auditor_test_commits() -> None:
    owner = cto_mode.load_contract()["operating_protocol"]["invariants"]["publisher_owns_its_pr"]
    assert "the auditor's test-only commits reach a lane PR it did not open" in owner
    assert "the auditor pushes nothing" in owner
    assert "remediation and the ready line stay with the builder" in owner


def test_child_prompt_carries_the_builder_and_auditor_test_sentences() -> None:
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "s")
    assert _BUILDER_SENTENCE in text
    assert _AUDITOR_SENTENCE in text


_SEPARATE_TEST_PR = re.compile(
    r"separate\s+(?:acceptance\s+|test\s+|tests\s+|red[- ]test\s+)?(?:PR|pull request)"
    r"|(?:acceptance|test|red[- ]test)\s+(?:PR|pull request)s?\b(?!\s+branch)",
    re.IGNORECASE,
)


def test_lcto_describes_no_separate_acceptance_pr() -> None:
    text = (REPO / "commands" / "lcto.md").read_text(encoding="utf-8")
    scanned = text.replace('D-5, 2026-12-18, quoted: "PEC too, separate PR (Recommended)"', "")
    assert not _SEPARATE_TEST_PR.search(scanned), _SEPARATE_TEST_PR.search(scanned)
    assert "one_pr_per_lane" in text


# --- Item 18: decide downstream (operator requirement relayed 2026-12-06) -----------------


def test_mode_carries_the_three_condition_escalation_test() -> None:
    decisions = cto_mode.load_contract()["operating_protocol"]["decisions"]
    assert [c["id"] for c in decisions["escalate_only_when"]] == [
        "authority_exceeded",
        "context_held_by_master",
        "operator_decision",
    ]
    tests = " ".join(c["test"] for c in decisions["escalate_only_when"])
    for needle in ("protected path", "only the master holds", "credentials", "production action"):
        assert needle in tests
    assert "never escalates it for confirmation" in decisions["settled_downstream"]
    assert decisions["upward_question_states"][:2] == ["condition", "why_the_cto_cannot_close_it"]
    assert "decision ledger" in decisions["precedent"]
    assert "OPERATOR-ESCALATION" in decisions["two_way_liveness"]


def test_child_prompt_carries_the_downstream_first_rule() -> None:
    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "s")
    assert "Decide downstream" in text
    assert "the CTO answers it in the same check-in" in text
    assert "you keep working every lane that does not depend on it" in text


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda d: d["escalate_only_when"].pop(), "DECISIONS_ESCALATION_CONDITIONS"),
        (lambda d: d["upward_question_states"].remove("counterexample"), "UPWARD_QUESTION_STATES"),
        (lambda d: d.pop("precedent"), "DECISIONS_INCOMPLETE"),
        (lambda d: d.update(two_way_liveness="answer soon"), "DECISIONS_TWO_WAY_LIVENESS"),
    ],
)
def test_malformed_decisions_section_fails_closed(mutate, code: str) -> None:  # type: ignore[no-untyped-def]
    import copy

    decisions = copy.deepcopy(cto_mode.load_contract()["operating_protocol"]["decisions"])
    mutate(decisions)
    with pytest.raises(projection_mode.ContractError, match=code):
        cto_mode.check_decisions(decisions)


# Item 15 / B7: assign-spec sends a CTO ASSIGN with the brief inline (or its committed ref),
# never a container-local path.
_ASSIGN_BRIEF = """# Lane Y
Brief-Kind: builder

## SPEC
docs/campaigns/y/lanes/Y.md
- tick prints the new line

## PUBLISH
Finish with `PR_REMEDIATE=1 make pr`.
"""


def _assign(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, dict[str, Any]]:
    code = cto_mode.main(["assign-spec", *argv])
    return code, json.loads(capsys.readouterr().out)


def test_assign_spec_inlines_a_container_local_brief(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    brief = tmp_path / "Y.md"
    brief.write_text(_ASSIGN_BRIEF, encoding="utf-8")
    code, spec = _assign(["--session", "s_pool", "--brief", str(brief), "--lane", "Y"], capsys)
    assert code == 0
    message = spec["send_message"]["message"]
    assert spec["send_message"]["session_id"] == "s_pool"
    assert message.startswith("CTO ASSIGN Y\n\n") and "## SPEC" in message
    assert str(tmp_path) not in message
    assert spec["brief_delivery"] == {"mode": "inline", "container_local_path_sent": False}
    assert spec["brief"]["kind"] == "builder" and spec["grants_permission"] is False


def test_assign_spec_cites_a_committed_pushed_brief(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def git(*args: str, cwd: Path = tmp_path) -> str:
        return subprocess.run(
            ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
        ).stdout.strip()

    origin = tmp_path / "origin.git"
    git("init", "-q", "--bare", str(origin))
    work = tmp_path / "work"
    git("init", "-q", str(work))
    for key, value in (("user.email", "f@example.invalid"), ("user.name", "f")):
        git("config", key, value, cwd=work)
    (work / "Y.md").write_text(_ASSIGN_BRIEF, encoding="utf-8")
    git("add", "Y.md", cwd=work)
    git("commit", "-q", "-m", "brief", cwd=work)
    git("remote", "add", "origin", str(origin), cwd=work)
    git("push", "-q", "origin", "HEAD:refs/heads/main", cwd=work)
    git("fetch", "-q", "origin", cwd=work)
    sha = git("rev-parse", "HEAD", cwd=work)
    code, spec = _assign(["--session", "s_pool", "--brief", str(work / "Y.md")], capsys)
    assert code == 0
    assert spec["brief_delivery"]["mode"] == "committed"
    assert spec["brief_delivery"]["ref"] == f"Y.md@{sha}"
    assert f"Y.md@{sha}" in spec["send_message"]["message"]


def test_assign_spec_judges_the_brief_like_launch_spec(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    brief = tmp_path / "bad.md"
    brief.write_text("# Lane\nBrief-Kind: builder\n", encoding="utf-8")
    code, out = _assign(["--session", "s_pool", "--brief", str(brief)], capsys)
    assert code == cto_mode.BRIEF_REFUSED_EXIT and out["mode"] == "REFUSED"


# WORKTREE-PER-LANE (2026-12-11): every lane starts in a fresh worktree. The sentence is in
# both launch prompts of the contract and is prepended to every CTO ASSIGN, outside the brief.
_WORKTREE_SENTENCE = (
    "START EVERY LANE, including one received by CTO ASSIGN, in its own fresh worktree "
    "branched from fetched origin/main via bash "
    '"$HOME/.cursor-governance/ops/scripts/agent_worktree_start.sh" '
    "--agent-id <id> --task-id <lane>, run from the lane repository; never reuse a previous "
    "lane's checkout; when make pr or the L4 check refuses on dirt, commit your own paths, "
    "regenerate generated churn, park your own scratch with "
    '"$HOME/.cursor-governance/.venv/bin/python" '
    '"$HOME/.cursor-governance/ops/scripts/scratch_hold.py", and move your commits to a fresh '
    "worktree by cherry-pick when the dirt is foreign; never stash, reset, delete dirty files "
    "or bypass hooks."
)


@pytest.mark.parametrize("prompt", ["child_system_prompt", "auditor_system_prompt"])
def test_launch_prompts_start_every_lane_in_a_fresh_worktree(prompt: str) -> None:
    template = cto_mode.load_contract()["operating_protocol"][prompt]
    lines = template.splitlines()
    assert _WORKTREE_SENTENCE in lines
    # It follows the CONCURRENT JOBS paragraph directly.
    at = lines.index(_WORKTREE_SENTENCE)
    assert lines[at - 1].startswith("CONCURRENT JOBS (AUD-FRICTION F8):")
    assert cto_mode.LANE_WORKTREE_START == _WORKTREE_SENTENCE


def test_assign_spec_prepends_the_fresh_worktree_sentence(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    brief = tmp_path / "Y.md"
    brief.write_text(_ASSIGN_BRIEF, encoding="utf-8")
    code, spec = _assign(["--session", "s_pool", "--brief", str(brief), "--lane", "Y"], capsys)
    assert code == 0
    message = spec["send_message"]["message"]
    assert message.startswith(f"CTO ASSIGN Y\n\n{_WORKTREE_SENTENCE}\n\n")
    assert message.count(_WORKTREE_SENTENCE) == 1
    assert message.endswith(_ASSIGN_BRIEF)


def test_assign_spec_brief_sha_excludes_the_worktree_sentence(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    brief = tmp_path / "Y.md"
    raw = _ASSIGN_BRIEF.encode("utf-8")
    brief.write_bytes(raw)
    code, spec = _assign(["--session", "s_pool", "--brief", str(brief), "--lane", "Y"], capsys)
    assert code == 0
    assert spec["brief"]["sha256"] == hashlib.sha256(raw).hexdigest()
    assert _WORKTREE_SENTENCE.encode("utf-8") not in raw


def test_assign_spec_auditor_brief_carries_the_verdict_instruction(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    brief = tmp_path / "A.md"
    brief.write_text("# Audit\nBrief-Kind: auditor\n\nAudit PR #1.\n", encoding="utf-8")
    code, spec = _assign(["--session", "s_aud", "--brief", str(brief)], capsys)
    assert code == 0
    assert cto_mode.AUDIT_VERDICT_INSTRUCTION in spec["send_message"]["message"]


def test_commit_b_wording_markers_are_in_the_contract_and_command() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    pings = protocol["invariants"]["minimal_operator_pings"]
    assert "confirmed still open from that session's latest events" in pings
    assert "copy-ready block" in pings
    assert "https://claude.ai/code/<session id>" in pings
    blockers = next(
        s["content"] for s in protocol["operator_reporting"]["sections"] if s["name"] == "BLOCKERS"
    )
    assert "Every ledger item awaiting the operator's approval" in blockers
    assert "a deferred item is not" in blockers
    assert "CAMPAIGN LEDGER" in protocol["invariants"]["campaign_ledger"]
    assert "do NOT PUSH IT TO GITHUB" in protocol["invariants"]["campaign_ledger"]
    check_in = " ".join(protocol["check_in"])
    assert "Sweep, every check-in" in check_in
    assert "tick --children <dump> --tree <dump>" in check_in
    assert "FINDING-UNACTED" in check_in
    assert "STAND-DOWN-CANDIDATE" in protocol["invariants"]["idle_stand_down_then_fresh_relaunch"]
    assert "ledger export" in " ".join(protocol["handoff"])
    assert protocol["campaign_tooling"]["ledger"]
    text = (REPO / "commands" / "lcto.md").read_text(encoding="utf-8")
    assert "projected_operating_protocol.autonomy" in text
    assert "campaign_ledger" in text
    assert "Protocol changes persisted (2026-12-18)" in text
    assert "OPERATOR ACTIONS" in text
    assert "CAMPAIGN LEDGER" in text
    assert "SWEEP" in text
    assert "CAPS" in text
    assert "AUDITOR HOLD" in text
    assert "at most five coding agents" in protocol["invariants"]["cto_reports_to_master"]
    assert "AUDITOR HOLD LIFTED (2026-12-23)" in text
    assert "AUDITOR HOLD" not in protocol["invariants"]["one_auditor_per_cto"]
    auditors = protocol["invariants"]["one_auditor_per_cto"]
    assert "has at most two live auditors" in auditors
    assert "never a third live auditor" in auditors
    assert "Tell every sub cto to add a second auditor so work" in auditors
    assert "through the master CTO, directive L-56" in auditors
    assert protocol["version"] == 9
    meta = (REPO / "governance" / "cto-mode" / "MODE.yaml").read_text(encoding="utf-8")
    assert "version: 1.12.0" in meta
    assert 'version: "1.10.0"' in text
    assert 'D-2, 2026-12-18, quoted: "Cloud checkout (Recommended)"' in text
    assert 'D-1, 2026-12-18, quoted: "10 CTOs, or 5 + 10 own"' in text
    assert 'D-7, 2026-12-18, quoted: "Five (Recommended)"' in text
    assert 'D-4, 2026-12-18, quoted: "Auditor suspended (Recommended)"' in text
