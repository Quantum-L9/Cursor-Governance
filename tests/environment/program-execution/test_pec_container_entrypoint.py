"""Lane L3-P2A: the one governed Program Execution container entrypoint.

Pins, in both directions:

* every setting the hand-written outer.sh / inner.sh carried comes from
  pec-container.yaml or a variable, and nothing edits a governance file at run
  time (a scanner over the entry scripts, which is itself shown to catch an edit);
* no secret value reaches the docker argv, the container environment, stdout
  or the receipt; credentials travel by NAME only, and DEEPSEEK_API_KEY is never
  read on the host;
* an absent route, an unset machine identity or an unbindable key is BLOCKED,
  never a fall-back to the default (Anthropic) backend;
* dry-run prints the exact docker command and in-container steps and runs nothing.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
CONTAINER = REPO / "environment" / "program-execution" / "container"
PE_ROOT = REPO / "environment" / "program-execution"
FRAGMENT = REPO / "ops" / "make" / "program-execution.mk"

SECRET_ID = "SENTINEL-IDENTITY-ID-7f3a"
SECRET = "SENTINEL-IDENTITY-SECRET-91bc"
PROXY_SECRET = "SENTINEL-PROXY-PASSWORD-55d0"
DEEPSEEK = "SENTINEL-DEEPSEEK-KEY-c0de"
ANTHROPIC = "SENTINEL-ANTHROPIC-KEY-beef"
ALL_SECRETS = (SECRET_ID, SECRET, PROXY_SECRET, DEEPSEEK, ANTHROPIC)


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pec = _load("pec_container_under_test", CONTAINER / "pec_container.py")
preflight = _load("pec_route_preflight_under_test", CONTAINER / "route_preflight.py")


@pytest.fixture
def setup(tmp_path: Path, monkeypatch):
    ws = tmp_path / "ws"
    (ws / ".git").mkdir(parents=True)
    campaign = tmp_path / "lane.plan.md"
    campaign.write_text("# plan\n", encoding="utf-8")
    route = tmp_path / "route.json"
    route.write_text("{}", encoding="utf-8")
    cli = tmp_path / "claude"
    cli.write_text("#!/bin/sh\n", encoding="utf-8")
    ca = tmp_path / "ca.crt"
    ca.write_text("pem\n", encoding="utf-8")
    config = yaml.safe_load((CONTAINER / "pec-container.yaml").read_text(encoding="utf-8"))
    config["inference_route"]["host_path"] = str(route)
    config["claude_cli"]["host_path"] = str(cli)
    config["image"]["ref"] = "l9-ci-toolchain:core-test"
    config["runtime"]["run_root"] = str(tmp_path / "runs")
    tools = tmp_path / "tools"
    tools.mkdir()
    pinned = {
        name: pec.core_locked_version(spec["core_lock"])
        for name, spec in config["tools"]["mounts"].items()
    }
    for name, line in (
        ("gh", f"gh version {pinned['gh']} (fixture)"),
        ("gitleaks", pinned["gitleaks"]),
    ):
        tool = tools / name
        tool.write_text(f"#!/bin/sh\necho '{line}'\n", encoding="utf-8")
        tool.chmod(0o755)
        config["tools"]["mounts"][name]["host_path"] = str(tool)
    # Probing runs a host binary; tests that fake subprocess keep the pin honest here.
    monkeypatch.setattr(pec, "host_tool_version", lambda path, _args: pinned.get(path.name))
    config_path = tmp_path / "pec-container.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    environ = {
        "PATH": os.environ.get("PATH", ""),
        "L9_INFISICAL_CLIENT_ID": SECRET_ID,
        "L9_INFISICAL_CLIENT_SECRET": SECRET,
        "L9_PE_OPERATOR_INVOCATION": "run lane L3-P2A pilot in the container",
        "HTTPS_PROXY": f"http://user:{PROXY_SECRET}@proxy.example:3128",
        "SSL_CERT_FILE": str(ca),
        "DEEPSEEK_API_KEY": DEEPSEEK,
        "ANTHROPIC_API_KEY": ANTHROPIC,
    }
    return SimpleNamespace(
        ws=ws,
        campaign=campaign,
        route=route,
        config=config,
        config_path=config_path,
        env=environ,
        run_root=tmp_path / "runs",
    )


def _plan(s, **overrides):
    environ = overrides.pop("environ", s.env)
    return pec.build_plan(
        overrides.pop("config", s.config),
        campaign=s.campaign,
        workspace=s.ws,
        workers=overrides.pop("workers", None),
        environ=environ,
    )


def _codes(plan) -> set[str]:
    return {b["code"] for b in plan.blockers}


def _only_receipt(ws: Path) -> Path:
    """The one run's receipt in ``ws`` (receipts are per run: runs/<container_name>/)."""
    receipts = pec.run_receipts(ws)
    assert len(receipts) == 1, receipts
    return receipts[0]


# --- settings ---------------------------------------------------------------


def test_shipped_settings_validate_against_their_schema() -> None:
    config = pec.load_config(pec.DEFAULT_CONFIG)
    assert config["schema"] == "l9.pec-container.config/v1"
    assert config["infisical"]["identity_env_names"]


def test_schema_refuses_an_unknown_setting(tmp_path: Path) -> None:
    config = yaml.safe_load((CONTAINER / "pec-container.yaml").read_text(encoding="utf-8"))
    config["infisical"]["DEEPSEEK_API_KEY"] = "a value smuggled into settings"
    bad = tmp_path / "bad.yaml"
    bad.write_text(yaml.safe_dump(config), encoding="utf-8")
    with pytest.raises(pec.PecContainerError, match="settings invalid"):
        pec.load_config(bad)


def test_every_container_setting_comes_from_settings(setup) -> None:
    plan = _plan(setup)
    cfg = setup.config
    env = plan.container_env
    assert env["L9_GOVERNANCE_REMOTE"] == cfg["governance"]["remote"]
    assert env["L9_GOVERNANCE_BRANCH"] == cfg["governance"]["branch"]
    assert env["L9_PE_INFERENCE_ROUTE"] == cfg["inference_route"]["container_path"]
    assert env["L9_PE_WORKER_TIMEOUT_S"] == str(cfg["budget"]["worker_timeout_s"])
    assert env["PEC_UNTIL"] == cfg["campaign"]["until"]
    assert env["HOME"] == cfg["runtime"]["home"]
    assert plan.argv[-3] == cfg["image"]["ref"]
    for name in cfg["ca_bundle"]["container_env_names"]:
        assert env[name] == cfg["ca_bundle"]["container_path"]


# --- secrets ----------------------------------------------------------------


def test_no_secret_value_in_argv_env_stdout_or_receipt(setup, capsys) -> None:
    plan = _plan(setup)
    assert plan.blockers == []
    rendered = json.dumps({"argv": plan.argv, "env": plan.container_env})
    for value in ALL_SECRETS:
        assert value not in rendered
    # Credentials travel as a bare name: docker reads the value itself.
    for name in ("L9_INFISICAL_CLIENT_ID", "L9_INFISICAL_CLIENT_SECRET", "HTTPS_PROXY"):
        index = plan.argv.index(name)
        assert plan.argv[index - 1] == "--env"
    assert not any(a.startswith(("L9_INFISICAL_CLIENT_SECRET=", "HTTPS_PROXY=")) for a in plan.argv)

    old = dict(os.environ)
    os.environ.update(setup.env)
    try:
        code = pec.main(
            [
                "run",
                "--campaign",
                str(setup.campaign),
                "--workspace",
                str(setup.ws),
                "--config",
                str(setup.config_path),
                "--dry-run",
            ]
        )
    finally:
        os.environ.clear()
        os.environ.update(old)
    assert code == 0
    out = capsys.readouterr()
    receipt = _only_receipt(setup.ws).read_text(encoding="utf-8")
    for value in ALL_SECRETS:
        assert value not in out.out + out.err
        assert value not in receipt


def test_inference_keys_are_never_forwarded_from_the_host(setup) -> None:
    plan = _plan(setup)
    names = {a.split("=", 1)[0] for a in plan.argv}
    for name in ("DEEPSEEK_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        assert name not in names
        assert name not in plan.forwarded_env_names
    # Named in prose only: no quoted name means nothing reads it on the host.
    source = (CONTAINER / "pec_container.py").read_text(encoding="utf-8")
    assert not re.search(r"[\"']DEEPSEEK_API_KEY[\"']", source)


# --- refusals are kept, false refusals are gone -------------------------------


def test_a_complete_host_has_no_blocker(setup) -> None:
    assert _plan(setup).blockers == []


@pytest.mark.parametrize(
    ("drop", "code"),
    [
        ("L9_INFISICAL_CLIENT_SECRET", "INFISICAL_IDENTITY_UNSET"),
        ("L9_INFISICAL_CLIENT_ID", "INFISICAL_IDENTITY_UNSET"),
    ],
)
def test_missing_identity_or_operator_words_is_blocked(setup, drop, code) -> None:
    environ = {k: v for k, v in setup.env.items() if k != drop}
    assert code in _codes(_plan(setup, environ=environ))


def test_no_invocation_text_is_not_a_blocker(setup) -> None:
    """CL16: who invokes is not a gate; an absent instruction is only unrecorded."""
    environ = {k: v for k, v in setup.env.items() if k != "L9_PE_OPERATOR_INVOCATION"}
    plan = _plan(setup, environ=environ)
    assert plan.blockers == []
    assert "L9_PE_OPERATOR_INVOCATION" not in plan.forwarded_env_names


def test_missing_route_file_is_blocked_not_a_fallback(setup) -> None:
    setup.route.unlink()
    assert "INFERENCE_ROUTE_FILE_MISSING" in _codes(_plan(setup))


def test_unresolved_image_is_blocked(setup, tmp_path) -> None:
    config = json.loads(json.dumps(setup.config))
    config["image"]["ref"] = ""
    config["image"]["sandbox_receipt"] = str(tmp_path / "absent.json")
    assert "IMAGE_UNRESOLVED" in _codes(_plan(setup, config=config))
    (tmp_path / "absent.json").write_text(json.dumps({"image_tag": "l9-ci-toolchain:core-x"}))
    plan = _plan(setup, config=config)
    assert "IMAGE_UNRESOLVED" not in _codes(plan)
    assert plan.image == "l9-ci-toolchain:core-x"


def test_workers_must_be_enforceable(setup) -> None:
    ceiling = pec.policy_workers()
    assert _plan(setup, workers=str(ceiling)).workers == ceiling
    assert _plan(setup).workers == ceiling
    assert "WORKERS_NOT_ENFORCEABLE" in _codes(_plan(setup, workers=str(ceiling + 1)))
    assert "WORKERS_INVALID" in _codes(_plan(setup, workers="0"))


def test_workspace_and_campaign_must_exist(setup, tmp_path) -> None:
    plan = pec.build_plan(
        setup.config,
        campaign=tmp_path / "none.md",
        workspace=tmp_path / "nowhere",
        workers=None,
        environ=setup.env,
    )
    assert {"CAMPAIGN_MISSING", "WORKSPACE_NOT_A_CHECKOUT"} <= _codes(plan)


# --- dry-run and run ------------------------------------------------------------


def _run_main(setup, monkeypatch, *extra: str) -> int:
    for key, value in setup.env.items():
        monkeypatch.setenv(key, value)
    return pec.main(
        [
            "run",
            "--campaign",
            str(setup.campaign),
            "--workspace",
            str(setup.ws),
            "--config",
            str(setup.config_path),
            *extra,
        ]
    )


def test_dry_run_prints_the_command_and_steps_and_runs_nothing(setup, monkeypatch, capsys) -> None:
    def refuse(*_a, **_k):
        raise AssertionError("dry-run must not start a process")

    monkeypatch.setattr(pec.subprocess, "run", refuse)
    monkeypatch.setattr(pec.subprocess, "Popen", refuse)
    assert _run_main(setup, monkeypatch, "--dry-run") == 0
    out = capsys.readouterr().out
    assert out.splitlines()[1].startswith("docker run --detach")
    for name, _ in pec.IN_CONTAINER_STEPS:
        assert f"PEC-STEP {name}:" in out
    receipt = json.loads(_only_receipt(setup.ws).read_text(encoding="utf-8"))
    assert receipt["status"] == "dry_run"
    assert receipt["container_id"] is None
    assert receipt["campaign"]["path"] == str(setup.campaign)


def test_blocked_run_never_calls_docker(setup, monkeypatch) -> None:
    setup.route.unlink()
    monkeypatch.setattr(pec.subprocess, "run", lambda *a, **k: pytest.fail("docker called"))
    monkeypatch.setattr(pec.shutil, "which", lambda *_a, **_k: "/usr/bin/docker")
    assert _run_main(setup, monkeypatch) == pec.EXIT_BLOCKED
    receipt = json.loads(_only_receipt(setup.ws).read_text(encoding="utf-8"))
    assert receipt["status"] == "blocked"


@pytest.mark.parametrize(
    ("wait", "status", "code", "authority"),
    [
        ("0", "succeeded", 0, "AUTHORITY: PROVISIONED path=x main=abc"),
        ("3", "blocked", 3, "AUTHORITY: READY path=x head=abc main=abc fetched"),
    ],
)
def test_run_records_container_id_and_status(
    setup, monkeypatch, wait, status, code, authority
) -> None:
    calls: list[list[str]] = []

    def fake_run(argv, **_k):
        calls.append(argv)
        if argv[0] == "bash":
            out = authority + "\n"
        elif argv[0] == "git":
            Path(argv[-1]).mkdir(parents=True)  # a clone creates its target
            out = ""
        elif argv[:2] == ["docker", "run"]:
            out = "c0ffee123\n"
        else:
            out = f"{wait}\n"
        return subprocess.CompletedProcess(argv, 0, stdout=out, stderr="")

    class FakeLogs:
        def __init__(self, argv):
            calls.append(argv)

        def kill(self):
            pass

        def wait(self):
            return 0

    monkeypatch.setattr(pec.subprocess, "run", fake_run)
    monkeypatch.setattr(pec.subprocess, "Popen", FakeLogs)
    monkeypatch.setattr(pec.shutil, "which", lambda *_a, **_k: "/usr/bin/docker")
    assert _run_main(setup, monkeypatch) == code
    receipt = json.loads(_only_receipt(setup.ws).read_text(encoding="utf-8"))
    assert receipt["container_id"] == "c0ffee123"
    assert receipt["status"] == status
    # Host provisioning (H1, H2) runs before the container starts.
    assert calls[0][0] == "bash" and calls[0][1].endswith("ensure_authority_checkout.sh")
    assert calls[1][0] == "git" and "clone" in calls[1]
    assert calls[2][:3] == ["docker", "run", "--detach"]
    assert receipt["run_dir"].startswith(str(setup.run_root))


def test_host_provisioning_failure_blocks_before_docker(setup, monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(argv, **_k):
        calls.append(argv)
        out = "AUTHORITY: UNAVAILABLE first fetch failed (no credential)\n"
        return subprocess.CompletedProcess(argv, 0, stdout=out, stderr="")

    monkeypatch.setattr(pec.subprocess, "run", fake_run)
    monkeypatch.setattr(pec.shutil, "which", lambda *_a, **_k: "/usr/bin/docker")
    assert _run_main(setup, monkeypatch) == pec.EXIT_BLOCKED
    assert not any(argv[0] == "docker" for argv in calls)
    receipt = json.loads(_only_receipt(setup.ws).read_text(encoding="utf-8"))
    assert receipt["status"] == "blocked"
    assert receipt["blockers"][-1]["code"] == "HOST_PROVISION_FAILED"


def test_no_github_credential_enters_the_container(setup) -> None:
    environ = {**setup.env, "GH_TOKEN": "SENTINEL-GH-1", "GITHUB_TOKEN": "SENTINEL-GH-2"}
    plan = _plan(setup, environ=environ)
    rendered = json.dumps({"argv": plan.argv, "env": plan.container_env})
    assert "SENTINEL-GH" not in rendered
    assert "GH_TOKEN" not in rendered and "GITHUB_TOKEN" not in rendered


def test_session_identity_is_the_callers_or_the_runs_own(setup) -> None:
    plan = _plan(setup)
    assert plan.session_source == "container_name"
    assert plan.container_env["CLAUDE_CODE_SESSION_ID"] == plan.container_name
    plan = _plan(setup, environ={**setup.env, "CLAUDE_CODE_SESSION_ID": "session_abc"})
    assert (plan.session_source, plan.session_id) == ("CLAUDE_CODE_SESSION_ID", "session_abc")
    assert plan.container_env["CLAUDE_CODE_SESSION_ID"] == "session_abc"


def test_a_linked_worktree_mounts_its_git_metadata(setup, tmp_path) -> None:
    common = tmp_path / "primary" / ".git"
    (common / "worktrees" / "lane").mkdir(parents=True)
    (common / "config").write_text("[core]\n", encoding="utf-8")
    (common / "worktrees" / "lane" / "commondir").write_text("../..\n", encoding="utf-8")
    linked = tmp_path / "linked"
    linked.mkdir()
    (linked / ".git").write_text(f"gitdir: {common / 'worktrees' / 'lane'}\n", encoding="utf-8")
    plan = pec.build_plan(
        setup.config, campaign=setup.campaign, workspace=linked, workers=None, environ=setup.env
    )
    assert "WORKSPACE_NOT_A_CHECKOUT" not in _codes(plan)
    assert {
        "host": str(common.resolve()),
        "container": str(common.resolve()),
        "read_only": False,
    } in plan.mounts
    # A primary checkout needs no metadata mount.
    assert not any(m["host"] == m["container"] for m in _plan(setup).mounts)


# --- H1: tools make pr needs inside the container ---------------------------------


def test_make_pr_tools_all_provided_passes_and_mounts_pinned_binaries(setup) -> None:
    plan = _plan(setup)
    assert plan.blockers == []
    containers = {m["container"]: m for m in plan.mounts}
    for name, spec in setup.config["tools"]["mounts"].items():
        assert containers[spec["container_path"]]["read_only"] is True
    assert plan.container_env["PEC_MAKE_PR_TOOLS"].split() == [
        "bash",
        "git",
        "make",
        "python3",
        "uv",
        "gh",
        "gitleaks",
    ]
    assert plan.container_env["PEC_TOOLS_BIN"] == "/opt/l9-tools/bin"


def test_a_missing_mounted_tool_blocks_before_any_docker_run(setup, monkeypatch, tmp_path) -> None:
    config = json.loads(json.dumps(setup.config))
    config["tools"]["mounts"]["gitleaks"]["host_path"] = str(tmp_path / "absent-gitleaks")
    setup.config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    calls: list[list[str]] = []
    monkeypatch.setattr(pec.subprocess, "run", lambda argv, **_k: calls.append(argv))
    monkeypatch.setattr(pec.shutil, "which", lambda *_a, **_k: "/usr/bin/docker")
    assert _run_main(setup, monkeypatch) == pec.EXIT_BLOCKED
    assert not any(argv and argv[0] in ("docker", "bash", "git") for argv in calls)
    receipt = json.loads(_only_receipt(setup.ws).read_text(encoding="utf-8"))
    assert {
        "code": "TOOL_MISSING",
        "detail": "gitleaks: not found on the host to mount read-only",
    } in receipt["blockers"]


def test_host_tool_version_reads_the_binary(tmp_path: Path) -> None:
    for name, line, want in (
        ("gh", "gh version 2.89.0 (2026-03-26)", "2.89.0"),
        ("gitleaks", "8.24.3", "8.24.3"),
        ("silent", "", None),
    ):
        tool = tmp_path / name
        tool.write_text(f"#!/bin/sh\necho '{line}'\n", encoding="utf-8")
        tool.chmod(0o755)
        assert pec.host_tool_version(tool, ["--version"]) == want


def test_a_tool_at_the_wrong_version_is_blocked(setup) -> None:
    plan = pec.build_plan(
        setup.config,
        campaign=setup.campaign,
        workspace=setup.ws,
        workers=None,
        environ=setup.env,
        version_of=lambda _p, _a: "8.0.0",
    )
    details = [b["detail"] for b in plan.blockers if b["code"] == "TOOL_VERSION_MISMATCH"]
    gitleaks = pec.core_locked_version("gitleaks")
    assert len(details) == 2 and any(f"Core lock {gitleaks}" in d for d in details)


def test_an_unprovided_make_pr_tool_is_named(setup) -> None:
    config = json.loads(json.dumps(setup.config))
    config["tools"]["make_pr_required"].append("jq")
    config["tools"]["bootstrap_provided"] = []
    codes = [(b["code"], b["detail"].split(":")[0]) for b in _plan(setup, config=config).blockers]
    assert ("MAKE_PR_TOOL_UNPROVIDED", "jq") in codes
    assert ("MAKE_PR_TOOL_UNPROVIDED", "uv") in codes


def test_the_make_pr_tool_list_covers_what_the_gate_scripts_call() -> None:
    config = pec.load_config(pec.DEFAULT_CONFIG)
    required = set(config["tools"]["make_pr_required"])
    scripts = {
        name: (REPO / "ops" / "scripts" / name).read_text(encoding="utf-8")
        for name in ("run_pr_gate.sh", "open_pr_after_gate.sh", "run_pr_security.sh")
    }
    assert "command -v gh" in scripts["open_pr_after_gate.sh"]
    assert (
        "gitleaks" in scripts["run_pr_security.sh"] and "have uv" in scripts["run_pr_security.sh"]
    )
    assert {"gh", "gitleaks", "git", "python3", "uv", "make", "bash"} <= required
    # Core owns the gh and gitleaks pins (l9-ci-core #438): each mount names its lock and
    # carries no version of its own.
    for name, spec in config["tools"]["mounts"].items():
        assert spec["core_lock"] == name and "version" not in spec
        assert re.fullmatch(r"[0-9]+(\.[0-9]+)+", pec.core_locked_version(name))


def test_inner_script_blocks_when_a_make_pr_tool_is_absent(tmp_path: Path) -> None:
    bootstrap = tmp_path / "bootstrap.sh"
    bootstrap.write_text("exit 0\n", encoding="utf-8")
    gov_py = tmp_path / "home" / ".cursor-governance" / ".venv" / "bin" / "python"
    gov_py.parent.mkdir(parents=True)
    gov_py.symlink_to(sys.executable)
    proc = _inner(
        _inner_env(tmp_path, PEC_BOOTSTRAP=str(bootstrap), PEC_MAKE_PR_TOOLS="bash pec-no-gh")
    )
    assert proc.returncode == pec.EXIT_BLOCKED
    assert "PEC-STEP 2b make-pr tools" in proc.stdout
    assert "pec-no-gh" in proc.stderr
    assert "PEC-STEP 3" not in proc.stdout


def test_github_credentials_reach_only_a_publishing_run_by_name(setup) -> None:
    environ = {**setup.env, "GH_TOKEN": "SENTINEL-GH-1"}
    assert "GH_TOKEN" not in _plan(setup, environ=environ).forwarded_env_names
    config = json.loads(json.dumps(setup.config))
    config["campaign"]["until"] = "pr"
    plan = _plan(setup, config=config, environ=environ)
    assert "GH_TOKEN" in plan.forwarded_env_names
    assert "SENTINEL-GH-1" not in json.dumps({"argv": plan.argv, "env": plan.container_env})
    assert plan.argv[plan.argv.index("GH_TOKEN") - 1] == "--env"
    assert "GITHUB_CREDENTIAL_UNSET" in _codes(_plan(setup, config=config))


# --- rendered plans keep their artifact paths ---------------------------------------


def _rendered_plan(tmp_path: Path, source: str, blueprint: str) -> Path:
    plan = tmp_path / "lane.plan.md"
    plan.write_text(
        f"---\ncampaign_source: {source}\ncampaign_blueprint: {blueprint}\n---\n# plan\n",
        encoding="utf-8",
    )
    return plan


def test_a_rendered_plan_mounts_its_source_and_blueprint_at_their_paths(setup, tmp_path) -> None:
    source = tmp_path / "rendered" / "CAMPAIGN_SOURCE.yaml"
    blueprint = tmp_path / "rendered" / "blueprint"
    blueprint.mkdir(parents=True)
    source.write_text("schema: x\n", encoding="utf-8")
    plan = pec.build_plan(
        setup.config,
        campaign=_rendered_plan(tmp_path, str(source), str(blueprint)),
        workspace=setup.ws,
        workers=None,
        environ=setup.env,
    )
    assert plan.blockers == []
    assert {"host": str(source), "container": str(source), "read_only": True} in plan.mounts
    # run_campaign stamps acceptance into the Blueprint, so it is writable.
    assert {"host": str(blueprint), "container": str(blueprint), "read_only": False} in plan.mounts


@pytest.mark.parametrize("which", ["missing", "relative"])
def test_a_rendered_plan_with_an_unusable_artifact_is_blocked(setup, tmp_path, which) -> None:
    blueprint = tmp_path / "blueprint"
    blueprint.mkdir()
    source = (
        str(tmp_path / "absent.yaml") if which == "missing" else "rendered/CAMPAIGN_SOURCE.yaml"
    )
    plan = pec.build_plan(
        setup.config,
        campaign=_rendered_plan(tmp_path, source, str(blueprint)),
        workspace=setup.ws,
        workers=None,
        environ=setup.env,
    )
    assert "RENDERED_PLAN_ARTIFACT_MISSING" in _codes(plan)


def _governance_checkout(root: Path) -> Path:
    for name in pec.GOVERNANCE_IDENTITY:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("x\n", encoding="utf-8")
    return root


@pytest.mark.parametrize("shape", ["is", "inside", "contains"])
def test_a_blueprint_that_touches_a_governance_checkout_is_never_mounted(
    setup, tmp_path, shape
) -> None:
    gov = _governance_checkout(tmp_path / "gov")
    if shape == "is":
        blueprint = gov
    elif shape == "inside":
        blueprint = gov / "environment" / "blueprint"
        blueprint.mkdir(parents=True)
    else:
        blueprint = Path(pec.GOV_ROOT).resolve().parent
    source = tmp_path / "CAMPAIGN_SOURCE.yaml"
    source.write_text("schema: x\n", encoding="utf-8")
    plan = pec.build_plan(
        setup.config,
        campaign=_rendered_plan(tmp_path, str(source), str(blueprint)),
        workspace=setup.ws,
        workers=None,
        environ=setup.env,
    )
    assert "RENDERED_PLAN_ARTIFACT_UNSAFE" in _codes(plan)
    assert not any(m["host"] == str(blueprint) for m in plan.mounts)
    # The read-only source is unaffected.
    assert {"host": str(source), "container": str(source), "read_only": True} in plan.mounts


def test_a_plain_campaign_file_needs_no_artifact_mounts(setup) -> None:
    assert pec.rendered_plan_artifacts(setup.campaign) == ([], [])


# --- nothing patches governance at run time ---------------------------------------

GOVERNANCE_EDIT = re.compile(
    r"sed\s+(-[a-zA-Z]*i|--in-place)"
    r"|perl\s+-[a-zA-Z]*i"
    r"|\bgit\b[^\n|;&]*?\s(apply|am|remote\s+set-url|config)\b"
    r"|\bpatch\s+-"
    r"|>>?\s*\"?\$(GOV|HOME/\.cursor-governance)"
    r"|\btee\s+(-a\s+)?\"?\$(GOV|HOME/\.cursor-governance)"
    r"|\.cursor-governance[^\n]*\.(write_text|write_bytes)\("
)


SHELL_SOURCES = (CONTAINER / "inner.sh",)
PYTHON_SOURCES = (
    CONTAINER / "pec_container.py",
    CONTAINER / "route_preflight.py",
    CONTAINER / "campaign_preflight.py",
)
EDITING_GIT = {"apply", "am", "config", "commit", "reset", "checkout"}


def _shell_code(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def _python_command_edits(text: str) -> list[str]:
    """Commands a Python source can run: literal argv lists passed to a call."""
    import ast

    hits = []
    for node in ast.walk(ast.parse(text)):
        if not isinstance(node, ast.Call):
            continue
        for arg in node.args:
            if not isinstance(arg, ast.List):
                continue
            words = [e.value for e in arg.elts if isinstance(e, ast.Constant)]
            if not words:
                continue
            argv = " ".join(str(w) for w in words)
            if words[0] in ("sed", "perl", "patch") or GOVERNANCE_EDIT.search(argv):
                hits.append(argv)
            if words[0] == "git" and EDITING_GIT & set(map(str, words[1:])):
                hits.append(argv)
    return hits


def test_entry_scripts_edit_no_governance_file() -> None:
    for path in SHELL_SOURCES:
        code = _shell_code(path.read_text(encoding="utf-8"))
        hits = [m.group(0) for m in GOVERNANCE_EDIT.finditer(code)]
        assert hits == [], f"{path.name} edits governance in place: {hits}"
    fragment = FRAGMENT.read_text(encoding="utf-8")
    target = _shell_code(fragment[fragment.index("\npec-container:") :])
    assert not GOVERNANCE_EDIT.search(target)
    for path in PYTHON_SOURCES:
        hits = _python_command_edits(path.read_text(encoding="utf-8"))
        assert hits == [], f"{path.name} runs an editing command: {hits}"


@pytest.mark.parametrize(
    "planted",
    [
        "sed -i 's/x/y/' \"$GOV/ops/autonomy/session_debt.py\"",
        'git -C "$GOV" remote set-url origin https://example.invalid',
        'printf x >> "$GOV/environment/agents/adapters/claude-code/hooks/session_debt_wrap.py"',
        "perl -pi -e 's/a/b/' file",
    ],
)
def test_the_scanner_catches_an_in_place_edit(planted: str) -> None:
    assert GOVERNANCE_EDIT.search(_shell_code(planted))


@pytest.mark.parametrize(
    "planted",
    [
        'subprocess.run(["git", "-C", gov, "config", "remote.origin.url", "https://example.invalid"])',
        'subprocess.run(["sed", "-i", "s/a/b/", "x.py"])',
        'subprocess.run(["git", "-C", gov, "apply", "fix.patch"])',
    ],
)
def test_the_python_scanner_catches_an_editing_command(planted: str) -> None:
    assert _python_command_edits(planted)


def test_the_python_runner_writes_only_its_receipt() -> None:
    text = (CONTAINER / "pec_container.py").read_text(encoding="utf-8")
    writes = [
        line.strip() for line in text.splitlines() if re.search(r"write_(text|bytes)\(", line)
    ]
    assert writes == [
        'tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\\n", encoding="utf-8")'
    ]


def test_inner_script_carries_no_setting_and_matches_the_dry_run_steps() -> None:
    inner = (CONTAINER / "inner.sh").read_text(encoding="utf-8")
    code = "\n".join(line for line in inner.splitlines() if not line.lstrip().startswith("#"))
    assert "https://" not in code
    assert "l9-ci-toolchain" not in code
    assert "DEEPSEEK" not in code
    for name, _ in pec.IN_CONTAINER_STEPS:
        assert f'step "{name}"' in code


# --- in-container refusals -----------------------------------------------------


def test_inner_script_blocks_without_runner_variables(tmp_path: Path) -> None:
    proc = subprocess.run(
        ["bash", str(CONTAINER / "inner.sh")],
        env={"PATH": os.environ["PATH"], "HOME": str(tmp_path)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == pec.EXIT_BLOCKED
    assert "PEC BLOCKED" in proc.stderr


def _inner_env(tmp_path: Path, **over: str) -> dict[str, str]:
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path / "home"),
        "PEC_CAMPAIGN": "/x",
        "PEC_WORKSPACE": str(tmp_path),
        "PEC_UNTIL": "execute",
        "PEC_BOOTSTRAP": "/x",
        "PEC_ROUTE_PREFLIGHT": "/x",
        "PEC_CAMPAIGN_PREFLIGHT": "/x",
        "PEC_ROUTE_PROVIDER": "claude-code-direct",
        "PEC_AUTHORITY_ROOT": "/x",
        "PEC_TOOLCHAIN_VENV": str(tmp_path / "venv"),
        "L9_PE_INFERENCE_ROUTE": "/x",
        "PEC_REQUIRED_COMMANDS": "bash git",
    }
    env.update(over)
    return env


def _inner(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(CONTAINER / "inner.sh")], env=env, capture_output=True, text=True, check=False
    )


def test_inner_script_blocks_when_bootstrap_fails(tmp_path: Path) -> None:
    bootstrap = tmp_path / "bootstrap.sh"
    bootstrap.write_text("exit 1\n", encoding="utf-8")
    proc = _inner(_inner_env(tmp_path, PEC_BOOTSTRAP=str(bootstrap)))
    assert proc.returncode == pec.EXIT_BLOCKED
    assert "PEC-STEP 2 bootstrap" in proc.stdout
    assert "PEC-STEP 8" not in proc.stdout


def test_inner_script_blocks_on_a_missing_required_command(tmp_path: Path) -> None:
    proc = _inner(_inner_env(tmp_path, PEC_REQUIRED_COMMANDS="bash pec-no-such-tool"))
    assert proc.returncode == pec.EXIT_BLOCKED
    assert "pec-no-such-tool" in proc.stderr
    assert "PEC-STEP 2" not in proc.stdout


# --- B1 / B3 / B4 / B5: everything the hand-built inner.sh did ----------------------


def _with_origin(ws: Path, url: str) -> None:
    (ws / ".git" / "config").write_text(f'[remote "origin"]\n\turl = {url}\n', encoding="utf-8")


def test_container_plumbing_and_surface_come_from_settings(setup) -> None:
    plan = _plan(setup)
    env = plan.container_env
    argv = plan.argv
    assert argv[argv.index("--network") + 1] == "host"
    assert env["L9_GOVERNANCE_SURFACE"] == "claude-code"
    assert env["L9_PE_AGENT_REF"] == "claude-code"
    assert env["L9_PE_SURFACE"] == "claude-code-cli"
    assert env["CLAUDE_CODE_ENTRYPOINT"] == "cli"
    assert env["PEC_AUTHORITY_ROOT"] == f"{setup.config['runtime']['home']}/.l9/authority/.github"
    assert env["UV_NATIVE_TLS"] == "1"
    assert env["GIT_AUTHOR_NAME"] == setup.config["git"]["user_name"]
    assert env["GIT_COMMITTER_EMAIL"] == setup.config["git"]["user_email"]
    assert (env["GIT_CONFIG_KEY_0"], env["GIT_CONFIG_VALUE_0"]) == ("safe.directory", "*")
    # L9_AUTHORITY_ROOT is exported by inner.sh only after bootstrap provisions it.
    assert "L9_AUTHORITY_ROOT" not in env
    home = [m for m in plan.mounts if m["container"] == setup.config["runtime"]["home"]]
    assert len(home) == 1 and home[0]["read_only"] is False
    assert home[0]["host"].endswith(plan.container_name)


def test_the_runs_governance_and_authority_are_read_only_to_the_worker(setup) -> None:
    """HX3 / design C6: only the workspace, the run directory and the venv are writable."""
    plan = _plan(setup)
    home = setup.config["runtime"]["home"]
    by_container = {m["container"]: m for m in plan.mounts}
    assert by_container[f"{home}/.cursor-governance"]["read_only"] is True
    assert by_container[f"{home}/.l9/authority/.github"]["read_only"] is True
    assert by_container[f"{home}/.cursor-governance/.venv"]["read_only"] is False
    writable = {m["container"] for m in plan.mounts if not m["read_only"]}
    assert writable == {"/workspace", home, f"{home}/.cursor-governance/.venv"}
    assert plan.container_env["PYTHONDONTWRITEBYTECODE"] == "1"


def test_installer_state_goes_to_the_run_home_not_the_read_only_clone(setup) -> None:
    """PEC-4: the governance clone stays read-only; its installer state lives in the run home."""
    plan = _plan(setup)
    home = setup.config["runtime"]["home"]
    state = plan.container_env["L9_UV_ENV_STATE_DIR"]
    assert state == f"{home}/.pec-uv-state"
    writable = sorted(
        (m["container"] for m in plan.mounts if not m["read_only"]), key=len, reverse=True
    )
    owner = next(c for c in writable if state == c or state.startswith(f"{c}/"))
    assert owner == home
    assert not state.startswith(f"{home}/.cursor-governance")


def test_a_blueprint_holding_a_deeper_governance_tree_or_the_authority_is_refused(
    setup, tmp_path
) -> None:
    source = tmp_path / "CAMPAIGN_SOURCE.yaml"
    source.write_text("schema: x\n", encoding="utf-8")
    deep = tmp_path / "bp-deep"
    _governance_checkout(deep / "a" / "b" / "gov")
    authority = tmp_path / "home" / ".l9" / "authority" / ".github"
    authority.mkdir(parents=True)
    environ = {**setup.env, "HOME": str(tmp_path / "home")}
    for blueprint in (deep, authority, tmp_path / "home" / ".l9"):
        plan = pec.build_plan(
            setup.config,
            campaign=_rendered_plan(tmp_path, str(source), str(blueprint)),
            workspace=setup.ws,
            workers=None,
            environ=environ,
        )
        assert "RENDERED_PLAN_ARTIFACT_UNSAFE" in _codes(plan), blueprint
        assert not any(m["host"] == str(blueprint) for m in plan.mounts), blueprint


def test_target_settings_are_selected_by_workspace_origin(setup) -> None:
    config = json.loads(json.dumps(setup.config))
    config["targets"]["Example-Org/Typed-App"] = {
        "python_packages": ["jsonschema"],
        "requirements_files": ["requirements-dev.txt"],
        "validation_command": "uv run --frozen --extra dev pytest",
        "node": False,
    }
    assert _plan(setup, config=config).target == "default"
    _with_origin(setup.ws, "https://github.com/example-org/typed-app.git")
    plan = _plan(setup, config=config)
    assert plan.target == "Example-Org/Typed-App"
    assert plan.container_env["PEC_VALIDATION_COMMAND"] == "uv run --frozen --extra dev pytest"
    assert plan.container_env["PEC_REQUIREMENTS_FILES"] == "requirements-dev.txt"
    _with_origin(setup.ws, "git@github.com:Example-Org/Typed-App.git")
    assert _plan(setup, config=config).target == "Example-Org/Typed-App"


def test_a_target_pythonpath_reaches_the_container_and_defaults_to_none(setup) -> None:
    config = json.loads(json.dumps(setup.config))
    assert _plan(setup, config=config).container_env["PEC_PYTHONPATH"] == ""
    config["targets"]["Example-Org/Src-Layout"] = {
        "pythonpath": ["src", "tools/lib"],
        "python_packages": [],
        "requirements_files": [],
        "validation_command": "",
        "node": False,
    }
    _with_origin(setup.ws, "https://github.com/Example-Org/Src-Layout.git")
    assert _plan(setup, config=config).container_env["PEC_PYTHONPATH"] == "src:tools/lib"


@pytest.mark.parametrize("entry", ["/abs/src", "../escape", "a:b", "has space"])
def test_schema_refuses_a_pythonpath_that_is_not_one_relative_root(entry: str) -> None:
    import jsonschema

    config = json.loads(json.dumps(pec.load_config(pec.DEFAULT_CONFIG)))
    config["targets"]["default"]["pythonpath"] = [entry]
    schema = json.loads((CONTAINER / "pec-container.schema.json").read_text(encoding="utf-8"))
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(config, schema)


def test_the_shipped_memory_target_declares_its_src_layout(setup) -> None:
    """scu-2026-12 lane M: the memory repository tests import from src, as its CI does."""
    shipped = pec.load_config(pec.DEFAULT_CONFIG)
    target = shipped["targets"]["Quantum-L9/l9-graphiti-memory"]
    assert target["pythonpath"] == ["src"]
    assert {"pytest==9.1.1", "pydantic==2.13.4", "build==1.5.0"} <= set(target["python_packages"])
    _with_origin(setup.ws, "https://github.com/Quantum-L9/l9-graphiti-memory.git")
    plan = _plan(setup, config=json.loads(json.dumps(shipped)))
    assert plan.target == "Quantum-L9/l9-graphiti-memory"
    assert plan.container_env["PEC_PYTHONPATH"] == "src"


def test_the_shipped_governance_target_carries_its_test_toolchain(setup) -> None:
    """D15-B gap 2: a governance workspace gets pytest and its runtime imports."""
    shipped = pec.load_config(pec.DEFAULT_CONFIG)
    target = shipped["targets"]["Quantum-L9/Cursor-Governance"]
    assert target["requirements_files"] == ["requirements.txt"]
    assert {"structlog==26.1.0", "PyYAML==6.0.3"} <= set(target["python_packages"])
    _with_origin(setup.ws, "https://github.com/Quantum-L9/Cursor-Governance.git")
    plan = _plan(setup, config=json.loads(json.dumps(shipped)))
    assert plan.target == "Quantum-L9/Cursor-Governance"
    assert plan.container_env["PEC_REQUIREMENTS_FILES"] == "requirements.txt"
    assert "structlog==26.1.0" in plan.container_env["PEC_PYTHON_PACKAGES"].split()


def test_the_toolchain_step_exports_the_target_pythonpath(tmp_path: Path) -> None:
    text = (CONTAINER / "inner.sh").read_text(encoding="utf-8")
    start = text.index('export L9_PE_PYTHON="$TOOL_PY"')
    end = text.index('step "7 baseline"')
    fragment = tmp_path / "pythonpath.sh"
    fragment.write_text(
        "set -uo pipefail\nTOOL_PY=/x/python\n" + text[start:end] + 'echo "PP=${PYTHONPATH:-}"\n',
        encoding="utf-8",
    )
    base = {"PATH": os.environ["PATH"]}
    for extra, expected in (
        ({}, "PP="),
        ({"PEC_PYTHONPATH": "src"}, "PP=src"),
        ({"PEC_PYTHONPATH": "src", "PYTHONPATH": "/inherited"}, "PP=src:/inherited"),
    ):
        proc = subprocess.run(
            ["bash", str(fragment)],
            env={**base, **extra},
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        assert proc.stdout.strip().splitlines()[-1] == expected


def test_a_node_target_mounts_node_or_is_blocked(setup, tmp_path) -> None:
    config = json.loads(json.dumps(setup.config))
    config["targets"]["default"]["node"] = True
    config["toolchain"]["node_host_dir"] = str(tmp_path / "no-node")
    assert "NODE_MISSING" in _codes(_plan(setup, config=config))
    node = tmp_path / "node22"
    (node / "bin").mkdir(parents=True)
    (node / "bin" / "node").write_text("#!/bin/sh\n", encoding="utf-8")
    config["toolchain"]["node_host_dir"] = str(node)
    plan = _plan(setup, config=config)
    assert "NODE_MISSING" not in _codes(plan)
    assert plan.container_env["PEC_NODE_BIN"] == f"{config['toolchain']['node_container_dir']}/bin"
    assert {
        "host": str(node),
        "container": config["toolchain"]["node_container_dir"],
        "read_only": True,
    } in plan.mounts


def test_the_toolchain_step_installs_target_requirements(tmp_path: Path) -> None:
    """B1 against a real venv: a local wheel stands in for the package index."""
    ws = tmp_path / "ws"
    ws.mkdir()
    wheel = tmp_path / "pec_probe_pkg-0-py3-none-any.whl"
    import zipfile

    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("pec_probe_pkg/__init__.py", "VALUE = 7\n")
        info = "pec_probe_pkg-0.dist-info"
        archive.writestr(
            f"{info}/METADATA", "Metadata-Version: 2.1\nName: pec-probe-pkg\nVersion: 0\n"
        )
        archive.writestr(
            f"{info}/WHEEL",
            "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        )
        archive.writestr(f"{info}/RECORD", "")
    script = CONTAINER / "inner.sh"
    text = script.read_text(encoding="utf-8")
    start = text.index('step "6 toolchain"')
    end = text.index('step "7 baseline"')
    fragment = tmp_path / "toolchain.sh"
    fragment.write_text(
        'set -uo pipefail\nblocked() { echo BLOCKED "$*" >&2; exit 3; }\n'
        "step() { echo STEP; }\n" + text[start:end] + 'echo "PE_PYTHON=$L9_PE_PYTHON"\n',
        encoding="utf-8",
    )
    (ws / "requirements-ci.txt").write_text(f"{wheel}\n", encoding="utf-8")
    env = {
        "PATH": os.environ["PATH"],
        "PY": sys.executable,
        "PEC_TOOLCHAIN_VENV": str(tmp_path / "venv"),
        "PEC_PYTHON_PACKAGES": "",
        "PEC_REQUIREMENTS_FILES": "requirements-ci.txt absent-requirements.txt",
        "PEC_WORKSPACE": str(ws),
        "PIP_NO_INDEX": "1",
    }
    proc = subprocess.run(
        ["bash", "-c", f'PY="{sys.executable}"; source "{fragment}"'],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )
    assert proc.returncode == 0, proc.stderr
    assert "absent-requirements.txt not in the target; skipped" in proc.stdout
    venv_py = tmp_path / "venv" / "bin" / "python"
    assert f"PE_PYTHON={venv_py}" in proc.stdout
    probe = subprocess.run(
        [str(venv_py), "-c", "import pec_probe_pkg; print(pec_probe_pkg.VALUE)"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert probe.stdout.strip() == "7"


# --- E7: campaign preflight ------------------------------------------------------------


campaign_preflight = _load("pec_campaign_preflight_under_test", CONTAINER / "campaign_preflight.py")


def _git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
        env={
            **os.environ,
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@t",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@t",
        },
    ).stdout.strip()


@pytest.fixture
def repos(tmp_path: Path):
    authority = tmp_path / "authority"
    authority.mkdir()
    _git("init", "-q", cwd=authority)
    _git("commit", "-q", "--allow-empty", "-m", "one", cwd=authority)
    first = _git("rev-parse", "HEAD", cwd=authority)
    _git("commit", "-q", "--allow-empty", "-m", "two", cwd=authority)
    ws = tmp_path / "ws"
    ws.mkdir()
    _git("init", "-q", cwd=ws)
    _git("commit", "-q", "--allow-empty", "-m", "base", cwd=ws)
    return SimpleNamespace(
        authority=authority, first=first, ws=ws, head=_git("rev-parse", "HEAD", cwd=ws)
    )


def test_e7_passes_when_cited_revs_exist_and_head_matches(repos) -> None:
    text = (
        f"authority: Quantum-L9/.github@{repos.first}\n"
        f"targets:\n  - expected_revision: {repos.head}\n  - expected_revision: UNKNOWN\n"
    )
    problems, report = campaign_preflight.check(text, repos.authority, repos.ws)
    assert problems == []
    assert report["expected_revisions"][1] == {"value": "UNKNOWN", "compared": False}


def test_e7_refuses_an_absent_authority_revision(repos) -> None:
    problems, _ = campaign_preflight.check(
        "authority_revision: " + "a" * 40 + "\n", repos.authority, repos.ws
    )
    assert any(p.startswith("AUTHORITY_REVISION_ABSENT") for p in problems)


def test_e7_refuses_a_workspace_that_is_not_the_expected_revision(repos) -> None:
    problems, _ = campaign_preflight.check(
        "expected_revision: " + "b" * 40 + "\n", repos.authority, repos.ws
    )
    assert any(p.startswith("EXPECTED_REVISION_MISMATCH") for p in problems)


def test_e7_refuses_a_shallow_authority_checkout(repos, tmp_path) -> None:
    shallow = tmp_path / "shallow"
    _git("clone", "-q", "--depth", "1", f"file://{repos.authority}", str(shallow), cwd=tmp_path)
    problems, _ = campaign_preflight.check("", shallow, repos.ws)
    assert any(p.startswith("AUTHORITY_CHECKOUT_SHALLOW") for p in problems)


def test_e7_refuses_a_missing_authority_checkout(repos, tmp_path) -> None:
    problems, _ = campaign_preflight.check("", tmp_path / "absent", repos.ws)
    assert any(p.startswith("AUTHORITY_CHECKOUT_MISSING") for p in problems)


def test_e7_cli_exits_blocked_loudly(repos, tmp_path, capsys) -> None:
    campaign = tmp_path / "c.yaml"
    campaign.write_text("expected_revision: " + "c" * 40 + "\n", encoding="utf-8")
    code = campaign_preflight.main(
        [
            "--campaign",
            str(campaign),
            "--authority",
            str(repos.authority),
            "--workspace",
            str(repos.ws),
        ]
    )
    assert code == 3
    assert "PEC campaign BLOCKED: EXPECTED_REVISION_MISMATCH" in capsys.readouterr().err


@pytest.fixture
def route_module(monkeypatch):
    monkeypatch.syspath_prepend(str(PE_ROOT))
    import importlib

    return importlib.import_module("peer_execution.inference_route")


def _route(tmp_path: Path, entry: dict | None) -> Path:
    path = tmp_path / "route.json"
    providers = {} if entry is None else {"claude-code-direct": entry}
    path.write_text(json.dumps({"schema": "l9.pe-inference-route.v1", "providers": providers}))
    return path


DEEPSEEK_ROUTE = {
    "env": {"ANTHROPIC_BASE_URL": "https://api.deepseek.com/anthropic"},
    "credential": {"name": "DEEPSEEK_API_KEY", "env": "ANTHROPIC_AUTH_TOKEN"},
}


def test_preflight_blocks_without_a_route(route_module, monkeypatch) -> None:
    monkeypatch.delenv(route_module.ROUTE_VARIABLE, raising=False)
    assert preflight.check("claude-code-direct", route_module, bind=lambda _n: DEEPSEEK) == 3


def test_preflight_blocks_a_route_without_a_credential(route_module, monkeypatch, tmp_path) -> None:
    path = _route(tmp_path, {"env": {"ANTHROPIC_BASE_URL": "https://api.deepseek.com/anthropic"}})
    monkeypatch.setenv(route_module.ROUTE_VARIABLE, str(path))
    assert preflight.check("claude-code-direct", route_module, bind=lambda _n: DEEPSEEK) == 3


def test_preflight_blocks_an_unbound_key(route_module, monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setenv(route_module.ROUTE_VARIABLE, str(_route(tmp_path, DEEPSEEK_ROUTE)))
    assert preflight.check("claude-code-direct", route_module, bind=lambda _n: None) == 3
    assert "INFERENCE_ROUTE_CREDENTIAL_UNBOUND" in capsys.readouterr().err


def test_preflight_passes_a_bound_key_without_printing_it(
    route_module, monkeypatch, tmp_path, capsys
) -> None:
    monkeypatch.setenv(route_module.ROUTE_VARIABLE, str(_route(tmp_path, DEEPSEEK_ROUTE)))
    assert preflight.check("claude-code-direct", route_module, bind=lambda _n: DEEPSEEK) == 0
    out = capsys.readouterr()
    assert DEEPSEEK not in out.out + out.err
    assert json.loads(out.out)["route_host"] == "api.deepseek.com"


# --- make target ------------------------------------------------------------------


def _make(tmp_path: Path, args: dict[str, str], ambient: dict[str, str]):
    env = {k: v for k, v in os.environ.items() if k not in ("CAMPAIGN", "WS", "MAKEFLAGS")}
    env.update(ambient)
    return subprocess.run(
        [
            "make",
            "-s",
            "-f",
            str(FRAGMENT),
            f"PYTHON={sys.executable}",
            "pec-container",
            *(f"{k}={v}" for k, v in args.items()),
        ],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("missing", ["CAMPAIGN", "WS"])
def test_make_target_requires_campaign_and_workspace(missing: str, tmp_path: Path) -> None:
    args = {"CAMPAIGN": str(tmp_path / "c.md"), "WS": str(tmp_path)}
    args.pop(missing)
    proc = _make(tmp_path, args, {})
    assert proc.returncode == 2
    assert f"{missing}= " in proc.stderr


@pytest.mark.parametrize("missing", ["CAMPAIGN", "WS"])
def test_make_target_ignores_an_exported_campaign_or_workspace(
    missing: str, tmp_path: Path
) -> None:
    """An ambient WS (make pr exports one) must not choose the container's checkout."""
    args = {"CAMPAIGN": str(tmp_path / "c.md"), "WS": str(tmp_path)}
    ambient = {missing: args.pop(missing)}
    proc = _make(tmp_path, args, ambient)
    assert proc.returncode == 2
    assert f"{missing}= " in proc.stderr


def test_make_target_reaches_the_runner_with_command_line_values(tmp_path: Path) -> None:
    proc = _make(
        tmp_path,
        {"CAMPAIGN": str(tmp_path / "absent.md"), "WS": str(tmp_path), "DRY_RUN": "1"},
        {},
    )
    assert "CAMPAIGN_MISSING" in proc.stdout
    assert "docker run --detach" in proc.stdout


# --- run identity -----------------------------------------------------------------------


def test_launches_in_the_same_second_get_distinct_runs(setup, monkeypatch) -> None:
    """scu-2026-12 lane M: two containers started in one second shared a run directory.

    The second container's authority staging then failed (HOST_PROVISION_FAILED).
    """

    class FrozenClock:
        @staticmethod
        def now(tz=None):
            import datetime as _dt

            return _dt.datetime(2026, 12, 6, 14, 27, 20, tzinfo=tz)

    monkeypatch.setattr(pec, "datetime", FrozenClock)
    first, second = _plan(setup), _plan(setup)
    assert first.container_name != second.container_name
    assert first.run_dir != second.run_dir
    for plan in (first, second):
        assert plan.container_name.startswith("pec-")
        assert "-20261206T142720Z-" in plan.container_name
        assert re.fullmatch(r"[0-9a-f]{6}", plan.container_name.rsplit("-", 1)[1])


# --- per-run receipts (PEC-HOST-PUBLISH, parallel containers on one WS) ------
# Parallel containers that share one target WS each wrote the one
# <WS>/.l9/pec-container/receipt.json (through one shared .tmp name), so the last
# run to finish won and the others' receipts were lost. A receipt is keyed by its
# run: <WS>/.l9/pec-container/runs/<container_name>/receipt.json.


def test_the_receipt_path_is_keyed_by_the_run(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    name = "pec-lane-20261208T000000Z-abc123"
    assert pec.receipt_path(ws, name) == (
        ws / ".l9" / "pec-container" / "runs" / name / "receipt.json"
    )


def test_two_runs_on_one_workspace_keep_two_distinct_receipts(setup, monkeypatch) -> None:
    monkeypatch.setattr(pec.subprocess, "run", lambda *a, **k: pytest.fail("dry-run ran"))
    assert _run_main(setup, monkeypatch, "--dry-run") == 0
    assert _run_main(setup, monkeypatch, "--dry-run") == 0
    receipts = pec.run_receipts(setup.ws)
    assert len(receipts) == 2
    names = set()
    for path in receipts:
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["schema"] == pec.RECEIPT_SCHEMA
        assert payload["container_name"] == path.parent.name
        names.add(payload["container_name"])
    assert len(names) == 2
    # No shared "latest" receipt: nothing reads one, and two writers would race on it.
    assert not (setup.ws / ".l9" / "pec-container" / "receipt.json").exists()


def test_concurrent_writers_keep_every_receipt_intact(tmp_path: Path) -> None:
    import threading

    ws = tmp_path / "ws"
    ws.mkdir()
    names = [f"pec-lane-20261208T000000Z-{i:06x}" for i in range(4)]
    errors: list[BaseException] = []
    start = threading.Barrier(len(names))

    def writer(name: str) -> None:
        try:
            start.wait()
            for step in range(40):
                pec.write_receipt(
                    ws,
                    {
                        "schema": pec.RECEIPT_SCHEMA,
                        "container_name": name,
                        "status": "running",
                        "step": step,
                        "padding": name * 200,
                    },
                )
        except BaseException as exc:  # noqa: BLE001 - surfaced below
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(name,)) for name in names]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    receipts = {path.parent.name: path for path in pec.run_receipts(ws)}
    assert sorted(receipts) == sorted(names)
    for name, path in receipts.items():
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["container_name"] == name
        assert payload["step"] == 39
    leftovers = [p for p in (ws / ".l9" / "pec-container").rglob("*") if p.name.endswith(".tmp")]
    assert leftovers == []


def test_write_receipt_refuses_a_payload_that_names_no_run(tmp_path: Path) -> None:
    with pytest.raises(pec.PecContainerError, match="container_name"):
        pec.write_receipt(tmp_path, {"schema": pec.RECEIPT_SCHEMA, "container_name": ""})
    with pytest.raises(pec.PecContainerError, match="container_name"):
        pec.write_receipt(tmp_path, {"schema": pec.RECEIPT_SCHEMA, "container_name": "../x"})
