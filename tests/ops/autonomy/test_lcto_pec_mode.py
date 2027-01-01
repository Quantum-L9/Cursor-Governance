"""Lane L4-P0: /lcto-pec mode, its contract and its launch path.

Spec: docs/campaigns/pec-hardening-2026-12/lanes/L4-P0.md. /lcto-pec is a separate option
selected only by ``cto_mode.py --mode lcto-pec``; /lcto stays exactly as it is (CTO DIRECTIVE
2026-12-03). The interim worker restriction is enforced at launch-spec from the sub-CTO's own
receipt (CTO ANSWER 2026-12-03); swarm_role_gate.py and session_role.py are not touched.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import subprocess
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from unittest import mock

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
CTO_MODE = AUTONOMY / "cto_mode.py"
sys.path.insert(0, str(AUTONOMY))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

REFUSED_EXIT = 4
MASTER = "session_master_pec"
MODEL = "sub-cto-model-x"
# Fresh per run, never a committed literal: the value the tests prove never appears.
SECRET_SENTINEL = "sentinel-deepseek-value-must-never-appear-" + secrets.token_hex(8)

BUILDER = """# Lane X: an example builder lane
Brief-Kind: builder

## WRITE PATHS
- ops/autonomy/example.py

## SPEC
docs/campaigns/x/lanes/X_EXAMPLE.md
- launch-spec refuses an incomplete brief with exit 4

## PUBLISH
Finish with `PR_REMEDIATE=1 make pr`, then write CTO-STATUS: ready-to-merge.
"""

INCOMPLETE = "# Hand-written brief\n\nJust do the thing.\n"


def _env(**extra: str) -> dict[str, str]:
    env = dict(os.environ)
    env["L9_STUB_REVISION"] = projection_mode.launch_preflight({}, Path("/nonexistent"))[
        "stub_revision_expected"
    ]
    for name in (*projection_mode.SESSION_ENVS, "CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID"):
        env.pop(name, None)
    env.update(extra)
    return env


def _run(
    *argv: str, env: dict[str, str] | None = None, script: Path = CTO_MODE
) -> subprocess.CompletedProcess[str]:
    run_env = env or _env()
    if script != CTO_MODE:
        run_env = {**run_env, "PYTHONPATH": str(AUTONOMY)}
    return subprocess.run(
        [sys.executable, str(script), *argv],
        capture_output=True,
        text=True,
        env=run_env,
        timeout=120,
    )


#: Whether `on` can run here; it refuses without the optional consumer. Set for every test.
_ON = {"runs": True}


def _request(workspace: Path, env: dict[str, str]) -> None:
    """The receipt `on` leaves, written by the function `on` itself calls."""
    with mock.patch.dict(os.environ, env, clear=True):
        cto_mode.request_lcto_pec(workspace)


def _hold(workspace: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str] | None:
    """Make the session of ``env`` hold the receipt: by `on`, or without the consumer directly.

    A session can hold a receipt from before the consumer was removed, and root keeps the
    restriction. Both records must exist, so no test goes on without the receipt it is about.
    """
    result = None
    if _ON["runs"]:
        result = _run("on", "--mode", "lcto-pec", "--workspace", str(workspace), env=env)
    else:
        _request(workspace, env)
    session = env["CLAUDE_CODE_SESSION_ID"]
    for record in (
        workspace / cto_mode.LCTO_PEC_STATE_REL,
        cto_mode.lcto_pec_session_path(session),
    ):
        assert record.is_file(), (record, result)
        assert json.loads(record.read_text(encoding="utf-8"))["session_id"] == session
    return result


def _workspace(tmp_path: Path) -> Path:
    workspace = tmp_path / "ws"
    workspace.mkdir(exist_ok=True)
    return workspace


def _launch(tmp_path: Path, *extra: str, env: dict[str, str] | None = None):
    return _run(
        "launch-spec",
        "--cto-session",
        MASTER,
        "--lane-repo",
        "acme/lane",
        "--model",
        MODEL,
        "--workspace",
        str(_workspace(tmp_path)),
        *extra,
        env=env,
    )


def _brief(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "BRIEF.md"
    path.write_text(text, encoding="utf-8")
    return path


def _refused(result: subprocess.CompletedProcess[str], reason: str) -> None:
    assert result.returncode == REFUSED_EXIT, (result.returncode, result.stdout, result.stderr)
    verdict = json.loads(result.stdout)
    expected = {"mode": "REFUSED", "reason": reason}
    if reason in cto_mode.REFUSAL_EXPECTED:
        # SWARM-LAUNCH: a brief refusal also names the form that clears it.
        expected["expected"] = cto_mode.REFUSAL_EXPECTED[reason]
    assert verdict == expected, verdict
    assert "create_session" not in result.stdout


@pytest.fixture(autouse=True)
def _isolated_session_records(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    installed_only: Callable[[Iterable[str]], list[str]],
) -> None:
    """Session-keyed /lcto-pec records go to this test's directory, never the real home."""
    monkeypatch.setenv(cto_mode.LCTO_PEC_SESSION_DIR_ENV, str(tmp_path / "pec-sessions"))
    monkeypatch.setitem(_ON, "runs", bool(installed_only([cto_mode.LCTO_PEC_RUNNER_CONFIG])))


# --- contract -----------------------------------------------------------------------------


def test_contract_declares_the_mode() -> None:
    doc = cto_mode.load_lcto_pec_contract()
    assert doc["activation"]["default"] is False and doc["activation"]["always_enabled"] is False
    assert doc["grants_permission"] is False
    assert doc["launch"]["launched_by"] == "master_cto"
    assert doc["launch"]["sub_ctos_per_master_campaign"] == "decided_by_master"
    workers = doc["workers"]
    assert workers["exclusive"] is True
    assert workers["kind"] == "pec_container_coding_agent"
    assert workers["cloud_coding_agents"] == "forbidden"
    assert workers["runner"]["make_target"] == "pec-container"
    assert workers["runner"]["config"] == (
        "environment/program-execution/container/pec-container.yaml"
    )
    assert workers["worker_ceiling"] == 8
    assert workers["model"] == {
        "worker": "deepseek-v4-pro[1m]",
        "read_only_recon_subagents": "deepseek-flash[1m]",
    }
    assert workers["inference_route"]["credential_name"] == "DEEPSEEK_API_KEY"
    assert workers["budgets"]["registry"] == (
        "environment/program-execution/registry/EXECUTION_PROFILE_REGISTRY.yaml"
    )
    exclusions = " ".join(workers["write_exclusions"])
    for path in (
        "ops/autonomy/",
        "CANONICAL_LAW.md",
        "AGENTS.md",
        "governance/*/MODE.yaml",
        "environment/program-execution/",
        "environment/agents/adapters/manus/",
        "memory lane",
    ):
        assert path in exclusions, path
    assert doc["enforcement"]["no_cloud_coding_agents"].strip() == (
        "enforced at launch-spec and at swarm_role_gate"
    )
    assert "CTO-STATUS" in doc["reporting"]["route"]
    assert doc["merge"].startswith("only on a CTO DIRECTIVE from the master")


def _mutated(tmp_path: Path, mutate) -> Path:
    doc = yaml.safe_load(cto_mode.LCTO_PEC_CONTRACT.read_text(encoding="utf-8"))
    mutate(doc)
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda d: d["workers"].__setitem__("worker_ceiling", 10), "LCTO_PEC_CONTRACT_INCOMPLETE"),
        (lambda d: d["workers"].__setitem__("cloud_coding_agents", "allowed"), "INCOMPLETE"),
        (lambda d: d["activation"].__setitem__("default", True), "MODE_MUST_BE_OPT_IN"),
        (lambda d: d.__setitem__("grants_permission", True), "GRANTS_PERMISSION"),
        (
            lambda d: d.__setitem__(
                "sub_cto_system_prompt", d["sub_cto_system_prompt"] + " Use send_message."
            ),
            "LCTO_PEC_PROMPT_NAMES_SEND_TOOL",
        ),
        (
            lambda d: d.__setitem__(
                "sub_cto_system_prompt",
                d["sub_cto_system_prompt"].replace(cto_mode.LCTO_PEC_RUNNER_ENTRY, "run workers"),
            ),
            "LCTO_PEC_PROMPT_INCOMPLETE",
        ),
        (
            lambda d: d["workers"]["inference_route"].__setitem__(
                "note", "DEEPSEEK_API_KEY=" + SECRET_SENTINEL
            ),
            "LCTO_PEC_CONTRACT_CARRIES_SECRET_VALUE",
        ),
    ],
)
def test_contract_validation_fails_closed(tmp_path: Path, mutate, reason: str) -> None:
    with pytest.raises(cto_mode.ContractError, match=reason):
        cto_mode.load_lcto_pec_contract(_mutated(tmp_path, mutate))


# --- launch-spec --mode lcto-pec ------------------------------------------------------------


@pytest.mark.optional_consumer
def test_sub_cto_launch_spec_renders_the_lcto_pec_prompt(tmp_path: Path) -> None:
    result = _launch(tmp_path, "--role", "cto", "--mode", "lcto-pec")
    assert result.returncode == 0, (result.stdout, result.stderr)
    spec = json.loads(result.stdout)
    assert spec["role"] == "cto" and spec["mode"] == "lcto-pec"
    assert spec["grants_permission"] is False
    create = spec["create_session"]
    prompt = create["append_system_prompt"]
    assert prompt == cto_mode.render_lcto_pec_prompt(cto_mode.load_lcto_pec_contract(), MASTER)
    assert "{cto_session}" not in prompt and MASTER in prompt
    for token in (
        "make -f ops/make/program-execution.mk pec-container "
        "CAMPAIGN=<campaign source path> WS=<target checkout> [WORKERS=<n>] [CONFIG=<path>]",
        "pec-container is not a root Makefile target",
        "environment/program-execution/container/pec-container.yaml",
        "DEEPSEEK_API_KEY",
        "bound in-process from Infisical",
        "environment/program-execution/registry/EXECUTION_PROFILE_REGISTRY.yaml",
        "deepseek-v4-pro[1m]",
        "At most 8 workers per container",
        "Never call create_session for a coding agent",
        "only on a CTO DIRECTIVE from the master",
    ):
        assert token in prompt, token
    # It is not the /lcto reporting-CTO prompt, which launches cloud coding agents.
    assert prompt != projection_mode.render_reporting_cto_prompt(cto_mode.load_contract(), MASTER)
    assert create["source_url"] == "https://github.com/Quantum-L9/Cursor-Governance"
    assert create["model"] == MODEL
    assert create["tags"] == [f"cto:{MASTER}", "role:cto", "mode:lcto-pec"]
    assert spec["add_repo"] == [{"owner": "acme", "repo": "lane", "access": "push"}]


@pytest.mark.optional_consumer
def test_sub_cto_launch_spec_carries_no_secret_value(tmp_path: Path) -> None:
    env = _env(DEEPSEEK_API_KEY=SECRET_SENTINEL, ANTHROPIC_AUTH_TOKEN=SECRET_SENTINEL)
    result = _launch(tmp_path, "--role", "cto", "--mode", "lcto-pec", env=env)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert SECRET_SENTINEL not in result.stdout + result.stderr
    assert not cto_mode.SECRET_VALUE.search(result.stdout)
    prompt = _run("child-prompt", "--mode", "lcto-pec", "--cto-session", MASTER, env=env)
    assert prompt.returncode == 0, (prompt.stdout, prompt.stderr)
    assert SECRET_SENTINEL not in prompt.stdout
    assert not cto_mode.SECRET_VALUE.search(prompt.stdout)
    assert (
        prompt.stdout.rstrip("\n")
        == json.loads(result.stdout)["create_session"]["append_system_prompt"]
    )


def test_sub_cto_launch_spec_refuses_a_hand_written_brief(tmp_path: Path) -> None:
    for text in (INCOMPLETE, BUILDER):
        brief = _brief(tmp_path, text)
        _refused(
            _launch(tmp_path, "--role", "cto", "--mode", "lcto-pec", "--brief", str(brief)),
            "LCTO_PEC_HAND_WRITTEN_BRIEF",
        )


def test_default_launch_spec_still_refuses_an_incomplete_hand_written_brief(
    tmp_path: Path,
) -> None:
    brief = _brief(tmp_path, INCOMPLETE)
    _refused(_launch(tmp_path, "--brief", str(brief)), "BRIEF_SPEC_ACCEPTANCE_MISSING")


@pytest.mark.parametrize("with_brief", [False, True])
def test_lcto_pec_never_launches_a_cloud_coding_agent(tmp_path: Path, with_brief: bool) -> None:
    extra = ["--brief", str(_brief(tmp_path, BUILDER))] if with_brief else []
    _refused(
        _launch(tmp_path, "--role", "coding-agent", "--mode", "lcto-pec", *extra),
        "LCTO_PEC_NO_CLOUD_CODING_AGENTS",
    )
    _refused(_launch(tmp_path, "--mode", "lcto-pec", *extra), "LCTO_PEC_NO_CLOUD_CODING_AGENTS")


# --- interim worker restriction: the sub-CTO's own receipt ----------------------------------


def _on(tmp_path: Path, session: str) -> subprocess.CompletedProcess[str] | None:
    workspace = _workspace(tmp_path)
    subprocess.run(["git", "-C", str(workspace), "init", "-q"], check=True)
    return _hold(workspace, _env(CLAUDE_CODE_SESSION_ID=session))


@pytest.mark.optional_consumer
def test_on_records_the_receipt_and_launch_spec_refuses_the_sub_cto(tmp_path: Path) -> None:
    result = _on(tmp_path, "sub-cto-1")
    assert result is not None
    report = json.loads(result.stdout)
    receipt = report["lcto_pec"]["receipt"]
    assert receipt["schema"] == "l9.lcto-pec-mode-session/v1"
    assert receipt["session_id"] == "sub-cto-1"
    assert receipt["enforcement"] == ("enforced at launch-spec and at swarm_role_gate")
    assert (_workspace(tmp_path) / ".l9" / "lcto-pec-mode" / "session.json").is_file()
    env = _env(CLAUDE_CODE_SESSION_ID="sub-cto-1")
    brief = _brief(tmp_path, BUILDER)
    _refused(
        _launch(tmp_path, "--brief", str(brief), env=env), "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION"
    )
    _refused(_launch(tmp_path, "--role", "cto", env=env), "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION")
    _refused(
        _launch(tmp_path, "--role", "cto", "--mode", "lcto-pec", env=env),
        "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION",
    )


@pytest.mark.optional_consumer
@pytest.mark.parametrize("cloud", [False, True])
def test_on_leaves_exactly_the_records_its_function_writes(tmp_path: Path, cloud: bool) -> None:
    """What the tests of this file hold without the consumer is what `on` leaves with it."""
    env = _env(**CLOUD_ENV) if cloud else _env(CLAUDE_CODE_SESSION_ID="sub-cto-1")
    workspace = _workspace(tmp_path)
    subprocess.run(["git", "-C", str(workspace), "init", "-q"], check=True)
    records = (
        workspace / cto_mode.LCTO_PEC_STATE_REL,
        cto_mode.lcto_pec_session_path(env["CLAUDE_CODE_SESSION_ID"]),
    )
    _hold(workspace, env)
    by_on = [record.read_bytes() for record in records]
    for record in records:
        record.unlink()
    _request(workspace, env)
    assert [record.read_bytes() for record in records] == by_on


def test_receipt_of_another_session_does_not_refuse(tmp_path: Path) -> None:
    _on(tmp_path, "sub-cto-1")
    brief = _brief(tmp_path, BUILDER)
    result = _launch(tmp_path, "--brief", str(brief), env=_env(CLAUDE_CODE_SESSION_ID="other"))
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert json.loads(result.stdout)["role"] == "coding-agent"


@pytest.mark.parametrize("session", [None, "sub-cto-1"])
def test_unreadable_or_unresolved_receipt_fails_closed(tmp_path: Path, session: str | None) -> None:
    receipt = _workspace(tmp_path) / ".l9" / "lcto-pec-mode" / "session.json"
    receipt.parent.mkdir(parents=True)
    receipt.write_text("{not json", encoding="utf-8")
    env = _env(CLAUDE_CODE_SESSION_ID=session) if session else _env()
    _refused(
        _launch(tmp_path, "--brief", str(_brief(tmp_path, BUILDER)), env=env),
        "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION",
    )


def test_off_does_not_lift_the_restriction(tmp_path: Path) -> None:
    """L9-AUTH-001: the restricted session cannot widen itself by switching the mode off."""
    _on(tmp_path, "sub-cto-1")
    env = _env(CLAUDE_CODE_SESSION_ID="sub-cto-1")
    off = _run("off", "--mode", "lcto-pec", "--workspace", str(_workspace(tmp_path)), env=env)
    report = json.loads(off.stdout)
    assert report["mode"] == "OFF"
    assert report["lcto_pec"]["receipt"]["session_id"] == "sub-cto-1"
    _refused(
        _launch(tmp_path, "--brief", str(_brief(tmp_path, BUILDER)), env=env),
        "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION",
    )
    # Another session in the same workspace is never bound by it.
    other = _launch(
        tmp_path, "--brief", str(_brief(tmp_path, BUILDER)), env=_env(CLAUDE_CODE_SESSION_ID="o")
    )
    assert other.returncode == 0, (other.stdout, other.stderr)


def test_restriction_follows_the_session_to_another_workspace(tmp_path: Path) -> None:
    _on(tmp_path, "sub-cto-1")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    env = _env(CLAUDE_CODE_SESSION_ID="sub-cto-1")
    result = _run(
        "launch-spec",
        "--cto-session",
        MASTER,
        "--lane-repo",
        "acme/lane",
        "--model",
        MODEL,
        "--workspace",
        str(elsewhere),
        "--brief",
        str(_brief(tmp_path, BUILDER)),
        env=env,
    )
    _refused(result, "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION")


def test_unreadable_session_record_fails_closed(tmp_path: Path) -> None:
    record = cto_mode.lcto_pec_session_path("sub-cto-9")
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text("{not json", encoding="utf-8")
    _refused(
        _launch(
            tmp_path,
            "--brief",
            str(_brief(tmp_path, BUILDER)),
            env=_env(CLAUDE_CODE_SESSION_ID="sub-cto-9"),
        ),
        "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION",
    )


# --- /lcto unchanged ------------------------------------------------------------------------


def _lcto_invocations(tmp_path: Path) -> list[list[str]]:
    brief = _brief(tmp_path, BUILDER)
    common = ["--cto-session", MASTER, "--lane-repo", "acme/lane", "--model", MODEL]
    workspace = ["--workspace", str(_workspace(tmp_path))]
    return [
        ["launch-spec", *common, "--brief", str(brief), *workspace],
        ["launch-spec", *common, "--role", "cto", *workspace],
        ["launch-spec", *common, *workspace],
        ["child-prompt", "--cto-session", MASTER, *workspace],
    ]


def test_lcto_output_without_the_mode_is_the_contract_rendering(tmp_path: Path) -> None:
    contract = cto_mode.load_contract()
    child = _run("child-prompt", "--cto-session", MASTER)
    assert child.returncode == 0, child.stderr
    assert child.stdout == projection_mode.render_child_prompt(contract, MASTER) + "\n"
    cto = _launch(tmp_path, "--role", "cto")
    spec = json.loads(cto.stdout)
    expected = projection_mode.build_launch_spec(
        contract, MASTER, ["acme/lane"], model=MODEL, role="cto"
    )
    assert "mode" not in spec
    assert {k: v for k, v in spec.items() if k != "preflight"} == expected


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


def _refuses_remediation_on(result: subprocess.CompletedProcess[str]) -> bool:
    """True when a base cto_mode.py refused the brief for its PUBLISH form alone."""
    if result.returncode != REFUSED_EXIT:
        return False
    try:
        verdict = json.loads(result.stdout)
    except json.JSONDecodeError:
        return False
    return verdict.get("reason") == "BRIEF_PUBLISH_STEP_MISSING" and "PR_REMEDIATE=0" in str(
        verdict.get("expected", "")
    )


def test_lcto_output_is_byte_identical_to_origin_main(tmp_path: Path) -> None:
    base = _merge_base()
    if base is None:
        # Exact condition: the checkout has no origin/main ref (a depth-1 CI fetch of one
        # revision). test_lcto_output_without_the_mode_is_the_contract_rendering still runs
        # there; this comparison runs wherever origin/main exists (make pr, local, deep CI).
        pytest.skip("origin/main is not available in this checkout")
    # The comparison below runs origin/main's cto_mode.py and this branch's against the same
    # current contract (MODE.yaml) and renderer (projection_mode.py), so it proves exactly
    # what /lcto-pec promised: cto_mode.py's code does not change /lcto's output. A file-diff
    # precondition on MODE.yaml / commands/lcto.md used to sit here; it forbade every later
    # /lcto contract change, including the operator-directed CTO protocol changes (PR-P,
    # 2026-12-06), so it was dropped under the B9 rule that no acceptance criterion may
    # forbid the change it requires. test_lcto_output_without_the_mode_is_the_contract_rendering
    # still pins /lcto's output to the contract.
    base_dir = tmp_path / "base"
    base_dir.mkdir()
    base_script = base_dir / "cto_mode.py"
    base_script.write_bytes(
        subprocess.run(
            ["git", "-C", str(REPO), "show", f"{base}:ops/autonomy/cto_mode.py"],
            capture_output=True,
            check=True,
        ).stdout
    )
    for argv in _lcto_invocations(tmp_path):
        now = _run(*argv)
        then = _run(*argv, script=base_script)
        rebased_publish = False
        if "--brief" in argv and _refuses_remediation_on(then):
            # PUBLISH-REMEDIATE-ON (M-ANS-CG-63) changed the one PUBLISH form a brief
            # must name from PR_REMEDIATE=0 to PR_REMEDIATE=1. A base that predates it is run
            # on the same brief in the form it enforced, so the comparison still proves that
            # nothing else in /lcto's output moved.
            brief_path = Path(argv[argv.index("--brief") + 1])
            brief_text = brief_path.read_text(encoding="utf-8")
            brief_path.write_text(
                brief_text.replace("PR_REMEDIATE=1 ", "PR_REMEDIATE=0 "), encoding="utf-8"
            )
            try:
                then = _run(*argv, script=base_script)
            finally:
                brief_path.write_text(brief_text, encoding="utf-8")
            rebased_publish = True
        expected = then.stdout
        if "--brief" in argv and then.returncode == 0:
            # SWARM-LAUNCH (FACTORY-RELIABILITY-01) seeds a briefed launch with its brief:
            # create_session.prompt is exactly the brief text. Everything else is unchanged.
            spec = json.loads(then.stdout)
            brief_text = Path(argv[argv.index("--brief") + 1]).read_text(encoding="utf-8")
            spec["create_session"]["prompt"] = brief_text
            if rebased_publish:
                spec["brief"]["sha256"] = hashlib.sha256(brief_text.encode("utf-8")).hexdigest()
            expected = json.dumps(spec, indent=2, sort_keys=True) + "\n"
        assert (now.returncode, now.stdout) == (then.returncode, expected), argv
        # An unbriefed coding-agent launch is /lcto's BRIEF_REQUIRED refusal, identically.
        bare = argv[0] == "launch-spec" and "--brief" not in argv and "--role" not in argv
        assert now.returncode == (REFUSED_EXIT if bare else 0), (argv, now.stdout, now.stderr)


# --- registration ---------------------------------------------------------------------------


def test_lcto_pec_is_registered_beside_lcto() -> None:
    manifest = yaml.safe_load((REPO / "commands" / "COMMANDS_MANIFEST.yaml").read_text())
    entries = {entry["slash"]: entry for entry in manifest["commands"]}
    assert entries["/lcto"]["file"] == "commands/lcto.md"
    assert entries["/lcto-pec"] == {
        "slash": "/lcto-pec",
        "file": "commands/lcto-pec.md",
        "enabled": True,
        **{k: v for k, v in entries["/lcto-pec"].items() if k not in ("slash", "file", "enabled")},
    }
    assert "`/lcto-pec`" in (REPO / "commands" / "commands-index.md").read_text()
    validate = subprocess.run(
        [sys.executable, str(REPO / "ops" / "scripts" / "validate_commands_manifest.py")],
        capture_output=True,
        text=True,
        cwd=REPO,
        check=False,
    )
    assert validate.returncode == 0, validate.stdout + validate.stderr


# --- swarm_role_gate: the same restriction at PreToolUse ------------------------------------

CREATE = "mcp__claude-code-remote__create_session"


@pytest.fixture
def gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # The gate under test is this checkout's. Another module in the same run can load the
    # installed copy (the PreToolUse wrapper runs ~/.cursor-governance's and puts its
    # directory first on sys.path), so a cached module from elsewhere is dropped here.
    for name in ("swarm_role_gate", "session_role"):
        loaded = sys.modules.get(name)
        if loaded is not None and Path(loaded.__file__ or "").resolve().parent != AUTONOMY:
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.syspath_prepend(str(AUTONOMY))
    import session_role  # noqa: PLC0415
    import swarm_role_gate  # noqa: PLC0415

    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    for name in projection_mode.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    return swarm_role_gate, session_role


def _gate_event(workspace: Path, session: str, prompt: str, tool: str = CREATE) -> tuple:
    return tool, {
        "session_id": session,
        "cwd": str(workspace),
        "tool_input": {"append_system_prompt": prompt, "message": prompt, "session_id": "x"},
    }


def _receipt(workspace: Path, session: str | None, body: str | None = None) -> None:
    path = workspace / ".l9" / "lcto-pec-mode" / "session.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    state = {"schema": cto_mode.LCTO_PEC_STATE_SCHEMA, "mode": "lcto-pec", "session_id": session}
    path.write_text(body if body is not None else json.dumps(state), encoding="utf-8")


def _evaluate(swarm_role_gate, tool: str, event: dict) -> str | None:
    return swarm_role_gate.evaluate(tool, event, hold_reader=lambda _path: None)


def test_gate_receipt_path_matches_the_mode(gate) -> None:
    swarm_role_gate, _ = gate
    assert swarm_role_gate.LCTO_PEC_RECEIPT_REL == cto_mode.LCTO_PEC_STATE_REL
    assert swarm_role_gate.LCTO_PEC_SESSION_ENVS == projection_mode.SESSION_ENVS
    for session in ("sub-cto-1", "session_01ABC", " padded "):
        assert swarm_role_gate._lcto_pec_session_path(session) == (
            cto_mode.lcto_pec_session_path(session)
        )


def test_gate_restriction_follows_the_session_out_of_its_workspace(gate, tmp_path: Path) -> None:
    swarm_role_gate, _ = gate
    home = _workspace(tmp_path)
    _on(tmp_path, "sub-cto-1")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    prompt = projection_mode.render_child_prompt(cto_mode.load_contract(), "sub-cto-1")
    for cwd in (home, elsewhere):
        assert _evaluate(swarm_role_gate, *_gate_event(cwd, "sub-cto-1", prompt))
    assert _evaluate(swarm_role_gate, *_gate_event(elsewhere, "other-cto", prompt)) is None


@pytest.mark.parametrize("reporting", [False, True])
def test_gate_refuses_a_lcto_pec_sub_cto_launch(gate, tmp_path: Path, reporting: bool) -> None:
    swarm_role_gate, session_role = gate
    workspace = _workspace(tmp_path)
    if reporting:
        session_role.register_cto(MASTER, session_id="sub-cto-1")
    _receipt(workspace, "sub-cto-1")
    prompt = projection_mode.render_child_prompt(cto_mode.load_contract(), "sub-cto-1")
    denied = _evaluate(swarm_role_gate, *_gate_event(workspace, "sub-cto-1", prompt))
    assert denied and denied.startswith("denied: this session is a /lcto-pec sub-CTO")
    auditor = prompt.replace("register-child", "register-auditor")
    assert _evaluate(swarm_role_gate, *_gate_event(workspace, "sub-cto-1", auditor))


@pytest.mark.parametrize("reporting", [False, True])
def test_gate_is_unchanged_under_lcto(gate, tmp_path: Path, reporting: bool) -> None:
    swarm_role_gate, session_role = gate
    workspace = _workspace(tmp_path)
    if reporting:
        session_role.register_cto(MASTER, session_id="cto-1")
    prompt = projection_mode.render_child_prompt(cto_mode.load_contract(), "cto-1")
    assert _evaluate(swarm_role_gate, *_gate_event(workspace, "cto-1", prompt)) is None
    # The receipt of another session is not this session's.
    _receipt(workspace, "someone-else")
    assert _evaluate(swarm_role_gate, *_gate_event(workspace, "cto-1", prompt)) is None
    # /lcto's own refusals still hold: an unbriefed launch is denied as before.
    unbriefed = _evaluate(swarm_role_gate, *_gate_event(workspace, "cto-1", "do things"))
    assert unbriefed == swarm_role_gate.LAUNCH_REASON


def test_gate_fails_closed_on_an_unreadable_receipt(gate, tmp_path: Path) -> None:
    swarm_role_gate, _ = gate
    workspace = _workspace(tmp_path)
    _receipt(workspace, None, body="{not json")
    prompt = projection_mode.render_child_prompt(cto_mode.load_contract(), "cto-1")
    assert _evaluate(swarm_role_gate, *_gate_event(workspace, "cto-1", prompt))


def test_gate_restriction_is_launch_only(gate, tmp_path: Path) -> None:
    swarm_role_gate, _ = gate
    workspace = _workspace(tmp_path)
    _receipt(workspace, "sub-cto-1")
    tool = "mcp__claude-code-remote__send_message"
    event = _gate_event(workspace, "sub-cto-1", "CTO-STATUS: ready-to-merge 1 abc", tool)
    assert _evaluate(swarm_role_gate, *event) is None


# --- TWO AUDITORS PER CTO: the sub-CTO's auditor launches are admitted ----------------------
# governance/lcto-pec-mode/MODE.yaml sub_cto_system_prompt "ONE AUDITOR PER CTO" (operator
# 2026-12-08: "each cto should have 1 auditor agent"). Operator approval of this change, in
# chat: "approved: let /lcto-pec sub-CTOs launch their one auditor".
# Raised to at most two live auditors on 2026-12-31 (master CTO directive L-56).

SUB_CTO = "sub-cto-1"
AUDITOR_BRIEF = "# Audit lane P1\nBrief-Kind: auditor\n\n## SCOPE\nAudit PR #1 at its head.\n"


def _sub_cto_launch(
    tmp_path: Path, *extra: str, cto_session: str = SUB_CTO, session: str = SUB_CTO
) -> subprocess.CompletedProcess[str]:
    return _run(
        "launch-spec",
        "--cto-session",
        cto_session,
        "--lane-repo",
        "acme/lane",
        "--model",
        MODEL,
        "--workspace",
        str(_workspace(tmp_path)),
        *extra,
        env=_env(CLAUDE_CODE_SESSION_ID=session),
    )


def _auditor_args(tmp_path: Path, text: str = AUDITOR_BRIEF) -> list[str]:
    return ["--role", "auditor", "--brief", str(_brief(tmp_path, text))]


def test_receipt_holder_launches_its_auditor(tmp_path: Path) -> None:
    _on(tmp_path, SUB_CTO)
    result = _sub_cto_launch(tmp_path, *_auditor_args(tmp_path))
    assert result.returncode == 0, (result.stdout, result.stderr)
    spec = json.loads(result.stdout)
    assert spec["role"] == "auditor"
    assert spec["brief"]["kind"] == "auditor"
    prompt = spec["create_session"]["append_system_prompt"]
    assert prompt == cto_mode.auditor_launch_prompt(cto_mode.load_contract(), SUB_CTO)
    assert f"register-auditor --cto-session {SUB_CTO}" in prompt


def test_receipt_holder_auditor_still_needs_an_auditor_brief(tmp_path: Path) -> None:
    _on(tmp_path, SUB_CTO)
    _refused(
        _sub_cto_launch(tmp_path, *_auditor_args(tmp_path, BUILDER)),
        "AUDITOR_ROLE_BRIEF_KIND_MISMATCH",
    )
    _refused(_sub_cto_launch(tmp_path, "--role", "auditor"), "BRIEF_REQUIRED")


def test_receipt_holder_auditor_is_its_own_child_only(tmp_path: Path) -> None:
    _on(tmp_path, SUB_CTO)
    _refused(
        _sub_cto_launch(tmp_path, *_auditor_args(tmp_path), cto_session=MASTER),
        "LCTO_PEC_AUDITOR_NOT_OWN_CHILD",
    )


def test_receipt_holder_still_launches_no_coding_agent_and_no_cto(tmp_path: Path) -> None:
    _on(tmp_path, SUB_CTO)
    _refused(
        _sub_cto_launch(
            tmp_path, "--role", "coding-agent", "--brief", str(_brief(tmp_path, BUILDER))
        ),
        "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION",
    )
    _refused(_sub_cto_launch(tmp_path, "--role", "cto"), "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION")
    _refused(
        _sub_cto_launch(tmp_path, "--role", "cto", "--mode", "lcto-pec"),
        "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION",
    )


def test_unreadable_receipt_refuses_the_auditor_too(tmp_path: Path) -> None:
    receipt = _workspace(tmp_path) / ".l9" / "lcto-pec-mode" / "session.json"
    receipt.parent.mkdir(parents=True)
    receipt.write_text("{not json", encoding="utf-8")
    _refused(
        _sub_cto_launch(tmp_path, *_auditor_args(tmp_path)),
        "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION",
    )


@pytest.mark.parametrize("reporting", [False, True])
def test_gate_admits_two_sub_cto_auditors_and_g13_refuses_a_third(
    gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reporting: bool
) -> None:
    swarm_role_gate, session_role = gate
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    workspace = _workspace(tmp_path)
    if reporting:
        session_role.register_cto(MASTER, session_id=SUB_CTO)
    _receipt(workspace, SUB_CTO)
    auditor = cto_mode.auditor_launch_prompt(cto_mode.load_contract(), SUB_CTO)
    assert _evaluate(swarm_role_gate, *_gate_event(workspace, SUB_CTO, auditor)) is None
    # G13: a second auditor is admitted (operator 2026-12-31); once two are live, a third is not.
    session_role.add_pool_member(SUB_CTO, "session_aud1", session_role.ROLE_AUDITOR)
    assert _evaluate(swarm_role_gate, *_gate_event(workspace, SUB_CTO, auditor)) is None
    session_role.add_pool_member(SUB_CTO, "session_aud2", session_role.ROLE_AUDITOR)
    assert (
        _evaluate(swarm_role_gate, *_gate_event(workspace, SUB_CTO, auditor))
        == swarm_role_gate.SECOND_AUDITOR_REASON
    )


def test_gate_still_refuses_the_sub_cto_coding_agent_and_cto(gate, tmp_path: Path) -> None:
    swarm_role_gate, session_role = gate
    workspace = _workspace(tmp_path)
    _receipt(workspace, SUB_CTO)
    contract = cto_mode.load_contract()
    child = projection_mode.render_child_prompt(contract, SUB_CTO)
    cto = projection_mode.render_reporting_cto_prompt(contract, SUB_CTO)
    for prompt in (child, cto):
        denied = _evaluate(swarm_role_gate, *_gate_event(workspace, SUB_CTO, prompt))
        assert denied and denied.startswith("denied: this session is a /lcto-pec sub-CTO")
    auditor = cto_mode.auditor_launch_prompt(contract, SUB_CTO)
    # An edited auditor prompt, another CTO's auditor, or a role:cto tag is not admitted.
    tool, event = _gate_event(workspace, SUB_CTO, auditor + "\nalso build things")
    assert _evaluate(swarm_role_gate, tool, event)
    other = cto_mode.auditor_launch_prompt(contract, MASTER)
    assert _evaluate(swarm_role_gate, *_gate_event(workspace, SUB_CTO, other))
    tool, event = _gate_event(workspace, SUB_CTO, auditor)
    event["tool_input"]["tags"] = ["role:cto"]
    assert _evaluate(swarm_role_gate, tool, event)


def test_gate_refuses_the_auditor_on_an_unreadable_receipt(gate, tmp_path: Path) -> None:
    swarm_role_gate, _ = gate
    workspace = _workspace(tmp_path)
    _receipt(workspace, None, body="{not json")
    auditor = cto_mode.auditor_launch_prompt(cto_mode.load_contract(), SUB_CTO)
    assert _evaluate(swarm_role_gate, *_gate_event(workspace, SUB_CTO, auditor))


# --- LCTO-PEC-AUDITOR-LAUNCH-R: a cloud sub-CTO has two ids ---------------------------------
# Spec: docs/campaigns/CONSTELLATION-CONT/lanes/LCTO-PEC-AUDITOR-LAUNCH-R.md. On Claude Code
# cloud the receipt is keyed by the host id (CLAUDE_CODE_SESSION_ID, the PreToolUse
# session_id) while children address the cross-session id session_<x> derived from
# CLAUDE_CODE_REMOTE_SESSION_ID=cse_<x> (PROTO-NEST LAUNCH_PARENT_NOT_CALLER). The two ids
# are distinct strings in every test below.

CLOUD_HOST = "9b7e4c1d-2f3a-4e5b-8c6d-0a1b2c3d4e5f"
CLOUD_REMOTE = "session_01CloudSubCtoBuilderTest"
CLOUD_ENV = {
    "CLAUDE_CODE_SESSION_ID": CLOUD_HOST,
    "CLAUDE_CODE_REMOTE_SESSION_ID": "cse_" + CLOUD_REMOTE.removeprefix("session_"),
}


def _cloud_on(tmp_path: Path) -> dict:
    workspace = _workspace(tmp_path)
    subprocess.run(["git", "-C", str(workspace), "init", "-q"], check=True)
    # Like _on: the receipt is recorded whether or not the projection binds in this sandbox.
    _hold(workspace, _env(**CLOUD_ENV))
    receipt = workspace / ".l9" / "lcto-pec-mode" / "session.json"
    return json.loads(receipt.read_text(encoding="utf-8"))


def _cloud_launch(tmp_path: Path, cto_session: str, *extra: str):
    return _run(
        "launch-spec",
        "--cto-session",
        cto_session,
        "--lane-repo",
        "acme/lane",
        "--model",
        MODEL,
        "--workspace",
        str(_workspace(tmp_path)),
        *extra,
        env=_env(**CLOUD_ENV),
    )


def test_cloud_receipt_binds_both_identities(tmp_path: Path) -> None:
    state = _cloud_on(tmp_path)
    assert state["session_id"] == CLOUD_HOST
    assert state["remote_session_id"] == CLOUD_REMOTE
    record = cto_mode.lcto_pec_session_path(CLOUD_HOST)
    assert json.loads(record.read_text(encoding="utf-8"))["remote_session_id"] == CLOUD_REMOTE


def test_cloud_sub_cto_launches_its_auditor_addressed_to_its_cross_session_id(
    tmp_path: Path,
) -> None:
    _cloud_on(tmp_path)
    result = _cloud_launch(tmp_path, CLOUD_REMOTE, *_auditor_args(tmp_path))
    assert result.returncode == 0, (result.stdout, result.stderr)
    prompt = json.loads(result.stdout)["create_session"]["append_system_prompt"]
    assert prompt == cto_mode.auditor_launch_prompt(cto_mode.load_contract(), CLOUD_REMOTE)
    assert f"register-auditor --cto-session {CLOUD_REMOTE}" in prompt
    assert CLOUD_HOST not in prompt


def test_cloud_sub_cto_still_launches_no_coding_agent_and_no_cto(tmp_path: Path) -> None:
    _cloud_on(tmp_path)
    builder = ["--role", "coding-agent", "--brief", str(_brief(tmp_path, BUILDER))]
    for extra in (builder, ["--role", "cto"], ["--role", "cto", "--mode", "lcto-pec"]):
        _refused(
            _cloud_launch(tmp_path, CLOUD_REMOTE, *extra), "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION"
        )


@pytest.mark.parametrize("cto_session", [CLOUD_HOST, "session_someoneElse", MASTER])
def test_cloud_refusal_names_neither_id_but_its_address(cto_session: str) -> None:
    held = {"session_id": CLOUD_HOST, "remote_session_id": CLOUD_REMOTE}
    assert cto_mode.lcto_pec_launch_refusal(held, "auditor", cto_session, CLOUD_HOST) == (
        "LCTO_PEC_AUDITOR_NOT_OWN_CHILD"
    )
    assert cto_mode.lcto_pec_launch_refusal(held, "auditor", CLOUD_REMOTE, CLOUD_HOST) is None
    for role in ("coding-agent", "cto"):
        assert cto_mode.lcto_pec_launch_refusal(held, role, CLOUD_REMOTE, CLOUD_HOST) == (
            "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION"
        )


def test_cloud_address_fails_closed() -> None:
    assert cto_mode.lcto_pec_cto_address({"state": "UNREADABLE"}, CLOUD_HOST) is None
    assert cto_mode.lcto_pec_cto_address({"session_id": ""}, CLOUD_HOST) is None
    assert cto_mode.lcto_pec_cto_address({"remote_session_id": CLOUD_REMOTE}, CLOUD_HOST) is None


def test_legacy_receipt_resolves_the_live_cross_session_id_for_its_own_session_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", CLOUD_ENV["CLAUDE_CODE_REMOTE_SESSION_ID"])
    legacy = {"session_id": CLOUD_HOST}
    assert cto_mode.lcto_pec_cto_address(legacy, CLOUD_HOST) == CLOUD_REMOTE
    # Another session's host id never borrows this host's cross-session id.
    assert cto_mode.lcto_pec_cto_address(legacy, "another-host") == CLOUD_HOST
    assert cto_mode.lcto_pec_cto_address(legacy, None) == CLOUD_HOST


def _cloud_receipt(workspace: Path, remote: str | None = CLOUD_REMOTE) -> None:
    path = workspace / ".l9" / "lcto-pec-mode" / "session.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    state = {"schema": cto_mode.LCTO_PEC_STATE_SCHEMA, "mode": "lcto-pec", "session_id": CLOUD_HOST}
    if remote:
        state["remote_session_id"] = remote
    path.write_text(json.dumps(state), encoding="utf-8")


@pytest.mark.parametrize("bound", [True, False])
def test_cloud_gate_admits_the_auditor_addressed_to_the_cross_session_id(
    gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bound: bool
) -> None:
    swarm_role_gate, session_role = gate
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    if not bound:
        # A receipt written before it bound the cross-session id: the live host names it.
        monkeypatch.setenv(
            "CLAUDE_CODE_REMOTE_SESSION_ID", CLOUD_ENV["CLAUDE_CODE_REMOTE_SESSION_ID"]
        )
    workspace = _workspace(tmp_path)
    _cloud_receipt(workspace, CLOUD_REMOTE if bound else None)
    contract = cto_mode.load_contract()
    auditor = cto_mode.auditor_launch_prompt(contract, CLOUD_REMOTE)
    assert _evaluate(swarm_role_gate, *_gate_event(workspace, CLOUD_HOST, auditor)) is None
    # Addressed to the host id, another CTO, or edited: denied.
    for prompt in (
        cto_mode.auditor_launch_prompt(contract, CLOUD_HOST),
        cto_mode.auditor_launch_prompt(contract, MASTER),
        auditor + "\nalso build things",
    ):
        assert _evaluate(swarm_role_gate, *_gate_event(workspace, CLOUD_HOST, prompt))
    # Coding agents and CTOs stay denied, addressed either way.
    for cto_id in (CLOUD_REMOTE, CLOUD_HOST):
        for prompt in (
            projection_mode.render_child_prompt(contract, cto_id),
            projection_mode.render_reporting_cto_prompt(contract, cto_id),
        ):
            denied = _evaluate(swarm_role_gate, *_gate_event(workspace, CLOUD_HOST, prompt))
            assert denied and denied.startswith("denied: this session is a /lcto-pec sub-CTO")
    # G13: a third auditor is refused once the pool records two.
    session_role.add_pool_member(CLOUD_HOST, "session_aud1", session_role.ROLE_AUDITOR)
    assert _evaluate(swarm_role_gate, *_gate_event(workspace, CLOUD_HOST, auditor)) is None
    session_role.add_pool_member(CLOUD_HOST, "session_aud2", session_role.ROLE_AUDITOR)
    assert (
        _evaluate(swarm_role_gate, *_gate_event(workspace, CLOUD_HOST, auditor))
        == swarm_role_gate.SECOND_AUDITOR_REASON
    )


# AUDITOR-SECTION-BEGIN (FAIL 7534738871 on #1695 @712d4aaa, criterion 4; reproduced by
# session_0144YsS4PAADzHenhW2ybtKn because aud-1695-r2 / b3f01b17 is on no reachable ref)
AUD_HOST = "4d1c2b3a-aaaa-4bbb-8ccc-ddddeeeeffff"
AUD_REMOTE = "session_01AuditCloudSubCtoProbe"
AUD_ENV = {
    "CLAUDE_CODE_SESSION_ID": AUD_HOST,
    "CLAUDE_CODE_REMOTE_SESSION_ID": "cse_" + AUD_REMOTE.removeprefix("session_"),
}


def _aud_on(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    subprocess.run(["git", "-C", str(workspace), "init", "-q"], check=True)
    _hold(workspace, _env(**AUD_ENV))


def test_audit_cloud_sub_cto_launch_spec_admits_its_own_auditor(tmp_path: Path) -> None:
    _aud_on(tmp_path)
    result = _run(
        "launch-spec",
        "--cto-session",
        AUD_REMOTE,
        "--lane-repo",
        "acme/lane",
        "--model",
        MODEL,
        "--workspace",
        str(_workspace(tmp_path)),
        *_auditor_args(tmp_path),
        env=_env(**AUD_ENV),
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    prompt = json.loads(result.stdout)["create_session"]["append_system_prompt"]
    assert f"register-auditor --cto-session {AUD_REMOTE}" in prompt
    assert AUD_HOST not in prompt


def test_audit_cloud_sub_cto_has_some_admitted_auditor_launch() -> None:
    held = {"session_id": AUD_HOST, "remote_session_id": AUD_REMOTE}
    address = cto_mode.lcto_pec_cto_address(held, AUD_HOST)
    assert address == AUD_REMOTE
    assert cto_mode.lcto_pec_launch_refusal(held, "auditor", address, AUD_HOST) is None


def test_audit_cloud_gate_admits_the_correctly_addressed_auditor(
    gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    swarm_role_gate, _ = gate
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    workspace = _workspace(tmp_path)
    path = workspace / ".l9" / "lcto-pec-mode" / "session.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "schema": cto_mode.LCTO_PEC_STATE_SCHEMA,
                "mode": "lcto-pec",
                "session_id": AUD_HOST,
                "remote_session_id": AUD_REMOTE,
            }
        ),
        encoding="utf-8",
    )
    auditor = cto_mode.auditor_launch_prompt(cto_mode.load_contract(), AUD_REMOTE)
    assert _evaluate(swarm_role_gate, *_gate_event(workspace, AUD_HOST, auditor)) is None


# AUDITOR-SECTION-END
