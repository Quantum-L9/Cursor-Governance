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
def setup(tmp_path: Path):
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
        ws=ws, campaign=campaign, route=route, config=config, config_path=config_path, env=environ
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
    receipt = (setup.ws / pec.RECEIPT_RELATIVE).read_text(encoding="utf-8")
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
        ("L9_PE_OPERATOR_INVOCATION", "OPERATOR_INVOCATION_REQUIRED"),
    ],
)
def test_missing_identity_or_operator_words_is_blocked(setup, drop, code) -> None:
    environ = {k: v for k, v in setup.env.items() if k != drop}
    assert code in _codes(_plan(setup, environ=environ))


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
    receipt = json.loads((setup.ws / pec.RECEIPT_RELATIVE).read_text(encoding="utf-8"))
    assert receipt["status"] == "dry_run"
    assert receipt["container_id"] is None
    assert receipt["campaign"]["path"] == str(setup.campaign)


def test_blocked_run_never_calls_docker(setup, monkeypatch) -> None:
    setup.route.unlink()
    monkeypatch.setattr(pec.subprocess, "run", lambda *a, **k: pytest.fail("docker called"))
    monkeypatch.setattr(pec.shutil, "which", lambda *_a, **_k: "/usr/bin/docker")
    assert _run_main(setup, monkeypatch) == pec.EXIT_BLOCKED
    receipt = json.loads((setup.ws / pec.RECEIPT_RELATIVE).read_text(encoding="utf-8"))
    assert receipt["status"] == "blocked"


@pytest.mark.parametrize(("wait", "status", "code"), [("0", "succeeded", 0), ("3", "blocked", 3)])
def test_run_records_container_id_and_status(setup, monkeypatch, wait, status, code) -> None:
    calls: list[list[str]] = []

    def fake_run(argv, **_k):
        calls.append(argv)
        out = "c0ffee123\n" if argv[:2] == ["docker", "run"] else f"{wait}\n"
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
    receipt = json.loads((setup.ws / pec.RECEIPT_RELATIVE).read_text(encoding="utf-8"))
    assert receipt["container_id"] == "c0ffee123"
    assert receipt["status"] == status
    assert calls[0][:3] == ["docker", "run", "--detach"]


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


def _entry_sources() -> dict[str, str]:
    paths = [
        CONTAINER / "inner.sh",
        CONTAINER / "pec_container.py",
        CONTAINER / "route_preflight.py",
    ]
    sources = {p.name: p.read_text(encoding="utf-8") for p in paths}
    fragment = FRAGMENT.read_text(encoding="utf-8")
    sources["pec-container target"] = fragment[fragment.index("\npec-container:") :]
    return sources


def test_entry_scripts_edit_no_governance_file() -> None:
    for name, text in _entry_sources().items():
        hits = [m.group(0) for m in GOVERNANCE_EDIT.finditer(text)]
        assert hits == [], f"{name} edits governance in place: {hits}"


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
    assert GOVERNANCE_EDIT.search(planted)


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


def test_inner_script_blocks_when_bootstrap_fails(tmp_path: Path) -> None:
    bootstrap = tmp_path / "bootstrap.sh"
    bootstrap.write_text("exit 1\n", encoding="utf-8")
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path / "home"),
        "PEC_CAMPAIGN": "/x",
        "PEC_WORKSPACE": str(tmp_path),
        "PEC_UNTIL": "execute",
        "PEC_BOOTSTRAP": str(bootstrap),
        "PEC_ROUTE_PREFLIGHT": "/x",
        "PEC_ROUTE_PROVIDER": "claude-code-direct",
        "L9_PE_INFERENCE_ROUTE": "/x",
    }
    proc = subprocess.run(
        ["bash", str(CONTAINER / "inner.sh")], env=env, capture_output=True, text=True, check=False
    )
    assert proc.returncode == pec.EXIT_BLOCKED
    assert "PEC-STEP 1 bootstrap" in proc.stdout
    assert "PEC-STEP 5" not in proc.stdout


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
