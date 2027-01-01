"""A1 (conformance-auditor-2026-12-08): the auditor is a first-class launch role.

Spec: docs/campaigns/12-08-26/conformance-auditor/A1-auditor-launch-role.md.

- ``cto_mode.py launch-spec --role auditor --brief <Brief-Kind: auditor>`` renders the auditor
  prompt from governance/cto-mode/MODE.yaml (``operating_protocol.auditor_system_prompt``).
  Its first action is ``session_role.py register-auditor``, then ``/auditor`` mode, and it holds
  every audit until that mode reports ACTIVE. The audit-verdict grammar is appended to it.
- ``--role auditor`` with a builder or docs brief is refused ``AUDITOR_ROLE_BRIEF_KIND_MISMATCH``.
- ``--role coding-agent`` with ``Brief-Kind: auditor`` keeps its behaviour.
- coding-agent and cto launch specs stay byte-identical to origin/main for the same inputs.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
CTO_MODE = AUTONOMY / "cto_mode.py"
sys.path.insert(0, str(AUTONOMY))
sys.path.insert(0, str(REPO / "environment" / "agents" / "adapters" / "claude-code" / "hooks"))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402
import session_role  # noqa: E402
import swarm_pool_posttool  # noqa: E402
import swarm_role_gate  # noqa: E402

REFUSED_EXIT = 4
MODEL = "claude-opus-5-5"
CTO = "session_cto_a1"

AUDITOR_BRIEF = "# Audit lane A1\nBrief-Kind: auditor\n\n## SCOPE\nAudit PR #1 at its head.\n"
BUILDER_BRIEF = """# Lane X
Brief-Kind: builder

## WRITE PATHS
- ops/autonomy/example.py

## SPEC
docs/campaigns/x/lanes/X_EXAMPLE.md
- launch-spec refuses an incomplete brief with exit 4

## PUBLISH
Finish with `PR_REMEDIATE=1 make pr`.
"""
DOCS_BRIEF = "# Docs lane\nBrief-Kind: docs\n\n## WRITE PATHS\n- docs/campaigns/x/SPEC.md\n"


def _env() -> dict[str, str]:
    env = dict(os.environ)
    env["L9_STUB_REVISION"] = projection_mode.launch_preflight({}, Path("/nonexistent"))[
        "stub_revision_expected"
    ]
    for name in (*projection_mode.SESSION_ENVS, "CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID"):
        env.pop(name, None)
    return env


def _brief(tmp_path: Path, text: str, name: str = "BRIEF.md") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def _launch(tmp_path: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    workspace = tmp_path / "ws"
    workspace.mkdir(exist_ok=True)
    argv = [
        sys.executable,
        str(CTO_MODE),
        "launch-spec",
        "--cto-session",
        CTO,
        "--lane-repo",
        "Quantum-L9/Cursor-Governance",
        "--model",
        MODEL,
        "--workspace",
        str(workspace),
        *extra,
    ]
    return subprocess.run(argv, capture_output=True, text=True, env=_env(), timeout=120)


def _spec(result: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
    return json.loads(result.stdout)


def _refused(result: subprocess.CompletedProcess[str], reason: str) -> None:
    assert result.returncode == REFUSED_EXIT, (result.returncode, result.stdout, result.stderr)
    verdict = json.loads(result.stdout)
    assert verdict == {"mode": "REFUSED", "reason": reason}, verdict
    assert "create_session" not in result.stdout


def _auditor_spec(tmp_path: Path) -> dict[str, Any]:
    brief = _brief(tmp_path, AUDITOR_BRIEF)
    return _spec(_launch(tmp_path, "--role", "auditor", "--brief", str(brief)))


# --- the role exists ----------------------------------------------------------------------


def test_role_selector_and_cli_choices_list_auditor() -> None:
    assert projection_mode.ROLE_AUDITOR == "auditor"
    assert projection_mode.LAUNCH_ROLES == ("coding-agent", "cto", "auditor")
    parser = cto_mode.MODE._parser()
    (role,) = [a for a in parser._actions if a.dest == "role"]
    assert tuple(role.choices) == projection_mode.LAUNCH_ROLES
    assert role.default == "coding-agent"


# --- the auditor prompt comes from the contract -------------------------------------------


def test_auditor_prompt_is_the_contract_rendering() -> None:
    contract = cto_mode.load_contract()
    template = contract["operating_protocol"]["auditor_system_prompt"]
    projection_mode.check_auditor_system_prompt(template)
    rendered = projection_mode.render_auditor_prompt(contract, CTO)
    assert rendered == template.replace("{cto_session}", CTO)
    assert "{cto_session}" not in rendered


def test_auditor_prompt_binds_auditor_mode_first_and_holds_until_active() -> None:
    prompt = projection_mode.render_auditor_prompt(cto_mode.load_contract(), CTO)
    register = prompt.index(f'session_role.py" register-auditor --cto-session {CTO}')
    mode_on = prompt.index('auditor_mode.py" on')
    assert register < mode_on
    assert "FIRST ACTION" in prompt[:register]
    assert "ACTIVE" in prompt[mode_on:]
    for absent in ("register-cto", "register-child", 'coding_agent_mode.py" on'):
        assert absent not in prompt, absent
    for forbidden in (*projection_mode.CHILD_PROMPT_FORBIDDEN, "l9-materialize-governance"):
        assert forbidden not in prompt, forbidden


@pytest.mark.parametrize("token", projection_mode.AUDITOR_PROMPT_REQUIRED)
def test_auditor_prompt_check_fails_closed_on_each_missing_token(token: str) -> None:
    template = cto_mode.load_contract()["operating_protocol"]["auditor_system_prompt"]
    with pytest.raises(projection_mode.ContractError, match="AUDITOR_SYSTEM_PROMPT_INCOMPLETE"):
        projection_mode.check_auditor_system_prompt(template.replace(token, ""))


@pytest.mark.parametrize(
    ("injected", "code"),
    [
        ("send_message", "AUDITOR_SYSTEM_PROMPT_NAMES_SEND_TOOL"),
        ('web/setup.sh" ', "AUDITOR_SYSTEM_PROMPT_SECOND_BOOTSTRAP"),
        ("register-cto", "AUDITOR_SYSTEM_PROMPT_WRONG_ROLE"),
        ("register-child", "AUDITOR_SYSTEM_PROMPT_WRONG_ROLE"),
    ],
)
def test_auditor_prompt_check_refuses_foreign_content(injected: str, code: str) -> None:
    template = cto_mode.load_contract()["operating_protocol"]["auditor_system_prompt"]
    with pytest.raises(projection_mode.ContractError, match=code):
        projection_mode.check_auditor_system_prompt(template + "\n" + injected)


def test_undeclared_auditor_prompt_is_refused() -> None:
    contract = cto_mode.load_contract()
    protocol = dict(contract["operating_protocol"])
    protocol.pop("auditor_system_prompt")
    with pytest.raises(projection_mode.ContractError, match="AUDITOR_SYSTEM_PROMPT_UNDECLARED"):
        projection_mode.render_auditor_prompt({**contract, "operating_protocol": protocol}, CTO)


# --- launch-spec --role auditor -----------------------------------------------------------


def test_auditor_launch_spec(tmp_path: Path) -> None:
    spec = _auditor_spec(tmp_path)
    contract = cto_mode.load_contract()
    assert spec["role"] == "auditor"
    assert spec["grants_permission"] is False
    assert spec["brief"]["kind"] == "auditor"
    assert spec["audit_verdict_template"] == cto_mode.AUDIT_VERDICT_TEMPLATE
    create = spec["create_session"]
    assert create["model"] == MODEL
    assert create["append_system_prompt"] == (
        projection_mode.render_auditor_prompt(contract, CTO).rstrip("\n")
        + "\n"
        + cto_mode.AUDIT_VERDICT_INSTRUCTION
    )
    assert create["tags"][:2] == [f"cto:{CTO}", "role:auditor"]
    assert create["source_url"] == "https://github.com/Quantum-L9/Cursor-Governance"
    assert spec["add_repo"] == []  # Cursor-Governance is the session source: attach nothing


def test_auditor_launch_is_an_auditor_to_the_gate_and_the_pool(tmp_path: Path) -> None:
    create = _auditor_spec(tmp_path)["create_session"]
    assert swarm_role_gate._is_auditor_launch(create)
    assert swarm_pool_posttool.launched_role(create, session_role) == session_role.ROLE_AUDITOR


def test_auditor_launch_without_a_brief_is_refused(tmp_path: Path) -> None:
    _refused(_launch(tmp_path, "--role", "auditor"), "BRIEF_REQUIRED")


@pytest.mark.parametrize("text", [BUILDER_BRIEF, DOCS_BRIEF, "# Lane\nno kind line\n"])
def test_auditor_role_refuses_a_non_auditor_brief(tmp_path: Path, text: str) -> None:
    brief = _brief(tmp_path, text)
    _refused(
        _launch(tmp_path, "--role", "auditor", "--brief", str(brief)),
        "AUDITOR_ROLE_BRIEF_KIND_MISMATCH",
    )


def test_auditor_role_refusal_is_not_overridden_by_stub_drift(tmp_path: Path) -> None:
    brief = _brief(tmp_path, BUILDER_BRIEF)
    _refused(
        _launch(tmp_path, "--role", "auditor", "--brief", str(brief), "--allow-stub-drift", "x"),
        "AUDITOR_ROLE_BRIEF_KIND_MISMATCH",
    )


# --- existing behaviour is kept -----------------------------------------------------------


def test_coding_agent_with_auditor_brief_keeps_todays_behaviour(tmp_path: Path) -> None:
    brief = _brief(tmp_path, AUDITOR_BRIEF)
    spec = _spec(_launch(tmp_path, "--brief", str(brief)))
    contract = cto_mode.load_contract()
    assert spec["role"] == "coding-agent"
    assert spec["create_session"]["append_system_prompt"] == (
        projection_mode.render_child_prompt(contract, CTO).rstrip("\n")
        + "\n"
        + cto_mode.AUDIT_VERDICT_INSTRUCTION
    )
    assert "role:auditor" not in spec["create_session"]["tags"]


def _merge_base() -> str | None:
    probe = subprocess.run(
        ["git", "-C", str(REPO), "rev-parse", "--verify", "--quiet", "origin/main"],
        capture_output=True,
        text=True,
        check=False,
    )
    if probe.returncode != 0:
        return None
    base = subprocess.run(
        ["git", "-C", str(REPO), "merge-base", "HEAD", "origin/main"],
        capture_output=True,
        text=True,
        check=False,
    )
    return base.stdout.strip() or None


def _base_projection_mode(base: str, tmp_path: Path) -> Any:
    source = subprocess.run(
        ["git", "-C", str(REPO), "show", f"{base}:ops/autonomy/projection_mode.py"],
        capture_output=True,
        check=True,
    ).stdout
    path = tmp_path / "base_projection_mode.py"
    path.write_bytes(source)
    spec = importlib.util.spec_from_file_location("_a1_base_projection_mode", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Dataclass definitions resolve their module through sys.modules while it executes.
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


def test_coding_agent_and_cto_specs_are_byte_identical_to_origin_main(tmp_path: Path) -> None:
    base = _merge_base()
    if base is None:
        # Exact condition: no origin/main ref (a depth-1 CI fetch of one revision). The CLI-level
        # comparison in test_lcto_pec_mode.py and the contract renderings above still run.
        pytest.skip("origin/main is not available in this checkout")
    old = _base_projection_mode(base, tmp_path)
    contract = cto_mode.load_contract()
    lanes = ["Quantum-L9/Cursor-Governance", "acme/lane"]
    for role in ("coding-agent", "cto"):
        for kwargs in ({}, {"title": "T", "tags": ["x", "role:cto"]}):
            now = projection_mode.build_launch_spec(
                contract, CTO, lanes, model=MODEL, role=role, **kwargs
            )
            then = old.build_launch_spec(contract, CTO, lanes, model=MODEL, role=role, **kwargs)
            if role == "cto":
                # WIRE-LAUNCH: a CTO launch gains exactly these two values; the rest is pinned.
                seed = projection_mode.reporting_cto_seed(
                    projection_mode.render_reporting_cto_prompt(contract, CTO), CTO
                )
                assert now["create_session"].pop("prompt") == seed
                assert now.pop("assignment") == projection_mode.REPORTING_CTO_ASSIGNMENT_NOTE
                then["create_session"].pop("prompt", None)  # absent until the base has the lane
                then.pop("assignment", None)
            assert json.dumps(now, sort_keys=True) == json.dumps(then, sort_keys=True), role
    assert projection_mode.render_child_prompt(contract, CTO) == old.render_child_prompt(
        contract, CTO
    )
    assert projection_mode.render_reporting_cto_prompt(
        contract, CTO
    ) == old.render_reporting_cto_prompt(contract, CTO)


# --- M-A1-2: the gate admits the launch-spec auditor output -------------------------------

PREFIX = "mcp__claude-code-remote__"


@pytest.fixture
def gate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", CTO)
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    return tmp_path


def _gate(create: dict[str, Any]) -> str | None:
    event = {"session_id": CTO, "cwd": "/nonexistent-workspace", "tool_input": create}
    return swarm_role_gate.evaluate(PREFIX + "create_session", event, hold_reader=lambda _ws: None)


@pytest.mark.parametrize("reporting", [True, False], ids=["reporting-cto", "root-cto"])
def test_gate_admits_the_launch_spec_auditor_output(
    gate_env: Path, tmp_path: Path, reporting: bool
) -> None:
    if reporting:
        session_role.register_cto("session_master", session_id=CTO)
    create = _auditor_spec(tmp_path)["create_session"]
    assert _gate(create) is None
    # The pool observer records each as the CTO's auditor: the second is admitted, a third is not.
    role = swarm_pool_posttool.launched_role(create, session_role)
    session_role.add_pool_member(CTO, "session_aud1", role)
    assert _gate(create) is None
    session_role.add_pool_member(CTO, "session_aud2", role)
    assert _gate(create) == swarm_role_gate.SECOND_AUDITOR_REASON


def test_gate_still_denies_a_coding_agent_prompt_carrying_the_verdict_block(
    gate_env: Path, tmp_path: Path
) -> None:
    # The witness of 2026-12-08: the canonical child prompt plus the AUDIT VERDICT block is not
    # the canonical child prompt and not an auditor launch, so a reporting CTO is denied it.
    session_role.register_cto("session_master", session_id=CTO)
    brief = _brief(tmp_path, AUDITOR_BRIEF)
    create = _spec(_launch(tmp_path, "--brief", str(brief)))["create_session"]
    assert cto_mode.AUDIT_VERDICT_INSTRUCTION in create["append_system_prompt"]
    assert _gate(create) == swarm_role_gate.CTO_TIER_REASON


# --- AUD-SUCC-COMMISSION-WIRE: the auditor verifies a delegated commission hop by hop -------


def _flat(text: str) -> str:
    return " ".join(str(text).split())


def test_the_auditor_prompt_verifies_every_delegation_hop(tmp_path: Path) -> None:
    prompt = _flat(_auditor_spec(tmp_path)["create_session"]["append_system_prompt"])
    step = prompt[prompt.index("COMMISSION CHECK") :]
    assert "delegation list" in step
    assert "mcp__claude-code-remote__get_session (session_id=<recipient>)" in step
    assert "server parent must be the issuer" in step
    assert "get_event (session_id=<issuer>, event_uuid=<that hop's event_uuid>)" in step
    assert "the last hop's event must be the operator's typed /lcto" in step
    # Still an auditor prompt: no other role's registration slips in with the chain text.
    projection_mode.check_auditor_system_prompt(
        cto_mode.load_contract()["operating_protocol"]["auditor_system_prompt"]
    )


def test_a_reporting_cto_is_told_to_launch_with_its_delegation_event() -> None:
    rule = _flat(
        cto_mode.load_contract()["operating_protocol"]["invariants"]["auditor_commission_event"]
    )
    assert "--delegation-event" in rule
    assert "stays unattested until chain verification exists" not in rule
    assert "LAUNCH_RECORD_DELEGATION_" in rule and "CTO-BLOCKER" in rule


def test_launch_spec_accepts_the_delegation_event_flag() -> None:
    parser = cto_mode.MODE._parser()
    assert any(a.dest == "delegation_event" for a in parser._actions)
