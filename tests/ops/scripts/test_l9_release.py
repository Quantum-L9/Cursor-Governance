"""``make release`` front door: pin, Core resolution, engine invocation, dispatch, deploy result.

Core and the factory are local repositories served at their GitHub URLs through
``url.insteadOf`` in an isolated global git config. Core's ``tools.l9_release`` is a
stand-in that records the argv, cwd and environment it was run with, so these tests
prove the front door's contract without copying or re-testing Core's engine. ``gh`` is
stubbed at the transport boundary.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import textwrap
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "scripts"))

import l9_release  # noqa: E402

CORE_SLUG = "Quantum-L9/l9-ci-core"
FACTORY_SLUG = "Quantum-L9/l9-repo-template"
CONSUMER_URL = "https://github.com/acme/widget"
#: The recorded fallback: a Core commit no repository here carries.
STALE_REVISION = "5" * 40

FAKE_ENGINE = textwrap.dedent(
    """\
    import json, os, sys
    from pathlib import Path
    record = Path(os.environ["FAKE_ENGINE_LOG"])
    with record.open("a") as stream:
        stream.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd(),
                                 "env": dict(os.environ)}) + "\\n")
    stage = next(a for a in sys.argv[1:] if a in ("plan", "build", "publish", "verify"))
    sys.exit(int(os.environ.get(f"FAKE_ENGINE_EXIT_{stage.upper()}", "0")))
    """
)

FAKE_GH = textwrap.dedent(
    """\
    #!{python}
    import json, os, sys
    from pathlib import Path
    state = Path(os.environ["FAKE_GH_STATE"])
    args = sys.argv[1:]
    with (state / "calls.log").open("a") as stream:
        stream.write(json.dumps(args) + "\\n")
    if os.environ.get("FAKE_GH_DENY"):
        print("HTTP 403: Resource not accessible", file=sys.stderr)
        sys.exit(1)
    served = state / "served.json"
    if served.exists():  # GitHub as one test describes it: path -> its answers, in turn
        answers = json.loads(served.read_text())
        turns = answers.get(args[3], [404])
        if "page=2" in args:
            turns = [{{}}]
        answer = turns.pop(0) if len(turns) > 1 else turns[0]
        served.write_text(json.dumps(answers))
        if isinstance(answer, int):
            print(f"gh: unavailable (HTTP {{answer}})", file=sys.stderr)
            sys.exit(1)
        if isinstance(answer, str):
            sys.stdout.buffer.write(bytes.fromhex(answer))
        else:
            print(json.dumps(answer))
        sys.exit(0)
    if "POST" in args and args[3].endswith("/dispatches"):
        sys.exit(0)
    if "GET" in args and args[3].endswith("/runs"):
        now = os.environ["FAKE_GH_NOW"]
        runs = [{{"html_url": "https://github.com/x/old", "created_at": "2020-01-01T00:00:00Z",
                 "head_branch": "main"}}]
        if os.environ.get("FAKE_GH_FOREIGN_RUN"):
            runs.append({{"html_url": "https://github.com/{core}/actions/runs/41", "id": 41,
                         "created_at": now, "head_branch": "main",
                         "display_title": "release: acme/other"}})
        runs.append({{"html_url": "https://github.com/{core}/actions/runs/42", "id": 42,
                     "created_at": now, "head_branch": "main",
                     "display_title": os.environ.get("FAKE_GH_TITLE", "Release schedule")}})
        print(json.dumps({{"workflow_runs": runs}}))
        sys.exit(0)
    if "GET" in args and args[3].endswith("/actions/runs/42"):
        print(json.dumps({{"status": "completed",
                          "conclusion": os.environ.get("FAKE_GH_CONCLUSION", "success")}}))
        sys.exit(0)
    sys.exit(2)
    """
)


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    core, factory = tmp_path / "core", tmp_path / "factory"
    (core / "tools" / "l9_release").mkdir(parents=True)
    (core / "tools" / "l9_release" / "__init__.py").write_text("")
    (core / "tools" / "l9_release" / "__main__.py").write_text(FAKE_ENGINE)
    gitconfig = tmp_path / "gitconfig"
    gitconfig.write_text(
        "[user]\n\tname = T\n\temail = t@example.invalid\n"
        f'[url "{core}"]\n\tinsteadOf = https://github.com/{CORE_SLUG}\n'
        f'[url "{factory}"]\n\tinsteadOf = https://github.com/{FACTORY_SLUG}\n'
        "[init]\n\tdefaultBranch = main\n[commit]\n\tgpgSign = false\n"
        "[uploadpack]\n\tallowAnySHA1InWant = true\n"
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(gitconfig))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    _git(core, "init", "-q")
    _git(core, "add", "-A")
    _git(core, "commit", "-q", "-m", "core")
    revision = _git(core, "rev-parse", "HEAD")
    factory.mkdir()
    _git(factory, "init", "-q")

    pin = tmp_path / "release-core.json"
    pin.write_text(
        json.dumps(
            {
                "schema": "l9.release-core-pin/v1",
                "repository": CORE_SLUG,
                "revision": STALE_REVISION,
                "engine_module": "tools.l9_release",
                "runner_repository": FACTORY_SLUG,
                "runner_workflow": "release-schedule.yml",
                "runner_ref": "main",
                "runner_input": "repo",
            }
        )
    )
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _git(workspace, "init", "-q")
    _git(workspace, "remote", "add", "origin", CONSUMER_URL)
    (workspace / "README.md").write_text("x\n")
    _git(workspace, "add", "-A")
    _git(workspace, "commit", "-q", "-m", "init")

    state = tmp_path / "gh-state"
    state.mkdir()
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "gh").write_text(FAKE_GH.format(python=sys.executable, core=FACTORY_SLUG))
    (bindir / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_GH_STATE", str(state))
    monkeypatch.setenv("FAKE_GH_NOW", datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
    monkeypatch.setenv("FAKE_ENGINE_LOG", str(tmp_path / "engine.log"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    _releases_run_at(factory, revision)
    return {
        "core": core,
        "factory": factory,
        "pin": pin,
        "workspace": workspace,
        "state": state,
        "log": tmp_path / "engine.log",
        "cache": tmp_path / "cache",
        "revision": Path(revision),
    }


def _releases_run_at(factory: Path, *revisions: str) -> None:
    """The factory's release schedule calls Core's runner at these commits."""
    workflow = factory / ".github" / "workflows" / "release-schedule.yml"
    workflow.parent.mkdir(parents=True, exist_ok=True)
    jobs = "".join(
        f"  release{index}:\n"
        f"    uses: {CORE_SLUG}/.github/workflows/release-runner.yml@{revision}\n"
        for index, revision in enumerate(revisions)
    )
    workflow.write_text(f"name: Release schedule\njobs:\n{jobs}", encoding="utf-8")
    _git(factory, "add", "-A")
    _git(factory, "commit", "-q", "-m", "schedule")


def _engine_calls(log: Path) -> list[dict]:
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def _run(env: dict[str, Path], *flags: str) -> int:
    return l9_release.main(["--workspace", str(env["workspace"]), "--pin", str(env["pin"]), *flags])


# ---------------------------------------------------------------------------
# Pin
# ---------------------------------------------------------------------------
def test_shipped_pin_names_a_core_commit() -> None:
    pin = l9_release.load_pin()
    assert pin["repository"] == CORE_SLUG
    assert len(pin["revision"]) == 40
    assert pin["engine_module"] == "tools.l9_release"
    # DISPATCH=1 goes to the factory caller, never to Core (workflow_call only).
    assert pin["runner_repository"] == FACTORY_SLUG
    assert pin["runner_workflow"] == "release-schedule.yml"
    assert pin["runner_input"] == "repo"
    assert pin["runner_ref"] == "main"


def test_pin_without_a_runner_repository_is_refused(tmp_path: Path) -> None:
    pin = json.loads(l9_release.PIN_PATH.read_text(encoding="utf-8"))
    del pin["runner_repository"]
    bad = tmp_path / "pin.json"
    bad.write_text(json.dumps(pin))
    with pytest.raises(l9_release.Refused, match="runner_repository"):
        l9_release.load_pin(bad)


def test_malformed_pin_is_refused(tmp_path: Path) -> None:
    bad = tmp_path / "pin.json"
    bad.write_text(json.dumps({"schema": "l9.release-core-pin/v1", "revision": "main"}))
    with pytest.raises(l9_release.Refused, match="40-hex"):
        l9_release.load_pin(bad)


# ---------------------------------------------------------------------------
# Engine invocation
# ---------------------------------------------------------------------------
def test_default_runs_only_the_read_only_plan(env: dict[str, Path]) -> None:
    assert _run(env) == 0
    calls = _engine_calls(env["log"])
    assert len(calls) == 1
    argv = calls[0]["argv"]
    assert argv[-1] == "plan"
    assert argv[argv.index("--repository") + 1] == "acme/widget"
    assert argv[argv.index("--workspace") + 1] == str(env["workspace"])


def test_dry_run_plans_then_builds_from_the_pinned_core(
    env: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    for leaked in ("MAKEFLAGS", "PYTHON", "UV_PROJECT", "UV_PROJECT_ENVIRONMENT", "PYTHONPATH"):
        monkeypatch.setenv(leaked, "/governance")
    assert _run(env, "--dry-run") == 0
    plan, build = _engine_calls(env["log"])
    assert plan["argv"][-1] == "plan"
    stage = build["argv"][build["argv"].index("build") :]
    assert stage[stage.index("--phases") + 1] == "run"
    assert Path(stage[stage.index("--out") + 1]).parent.parent.parent == (
        env["cache"] / "l9-release" / "build"
    )
    core = env["cache"] / "l9-release" / "core" / str(env["revision"])
    assert Path(build["cwd"]) == core
    assert _git(core, "rev-parse", "HEAD") == str(env["revision"])
    for leaked in ("MAKEFLAGS", "PYTHON", "UV_PROJECT", "UV_PROJECT_ENVIRONMENT", "PYTHONPATH"):
        assert leaked not in build["env"], leaked


def test_failed_plan_stops_before_build(env: dict[str, Path], monkeypatch) -> None:
    monkeypatch.setenv("FAKE_ENGINE_EXIT_PLAN", "1")
    assert _run(env, "--dry-run") == 1
    assert [c["argv"][-1] for c in _engine_calls(env["log"])] == ["plan"]


def test_engine_exit_code_is_propagated(env: dict[str, Path], monkeypatch) -> None:
    monkeypatch.setenv("FAKE_ENGINE_EXIT_BUILD", "2")
    assert _run(env, "--dry-run") == 2


def test_the_front_door_never_publishes(env: dict[str, Path]) -> None:
    _run(env, "--dry-run")
    stages = {c["argv"][c["argv"].index("--repository") + 2] for c in _engine_calls(env["log"])}
    assert stages == {"plan", "build"}
    source = (ROOT / "ops" / "scripts" / "l9_release.py").read_text()
    assert '"publish"' not in source and '"tag"' not in source


def test_core_cache_is_reused(env: dict[str, Path]) -> None:
    assert _run(env) == 0
    marker = env["cache"] / "l9-release" / "core" / str(env["revision"]) / "marker"
    marker.write_text("kept")
    assert _run(env) == 0
    assert marker.read_text() == "kept"


def test_core_revision_without_the_engine_is_refused(env: dict[str, Path]) -> None:
    core = env["core"]
    _git(core, "rm", "-q", "-r", "tools")
    _git(core, "commit", "-q", "-m", "drop engine")
    _releases_run_at(env["factory"], _git(core, "rev-parse", "HEAD"))
    assert _run(env) == l9_release.EXIT_REFUSED
    assert not _engine_calls(env["log"])


def test_unfetchable_core_is_a_transport_failure(env: dict[str, Path]) -> None:
    _releases_run_at(env["factory"], "0" * 40)
    assert _run(env) == l9_release.EXIT_TRANSPORT


def test_stalled_core_fetch_is_a_bounded_transport_failure(
    env: dict[str, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A git fetch that never returns is stopped by the timeout and classified, not hung."""
    real_git = shutil.which("git")
    assert real_git
    stall = tmp_path / "stall-bin"
    stall.mkdir()
    wrapper = stall / "git"
    wrapper.write_text(
        f"#!/bin/sh\n"
        f'for a in "$@"; do [ "$a" = fetch ] && exec sleep 30; done\n'
        f'exec "{real_git}" "$@"\n',
        encoding="utf-8",
    )
    wrapper.chmod(0o755)
    monkeypatch.setenv("PATH", f"{stall}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("L9_RELEASE_GIT_TIMEOUT_S", "1")
    pin = l9_release.load_pin(env["pin"])
    started = time.monotonic()
    with pytest.raises(l9_release.Refused) as refused:
        l9_release.materialize_core(pin)
    assert time.monotonic() - started < 20
    assert refused.value.code == l9_release.EXIT_TRANSPORT
    message = str(refused.value)
    assert "git fetch" in message
    assert "timed out after 1s" in message
    assert not (env["cache"] / "l9-release" / "core" / str(env["revision"])).exists()


def test_git_never_asks_for_a_credential_at_the_terminal(tmp_path: Path) -> None:
    """The factory is private: without a credential the read must fail, not wait for one."""
    asked = l9_release._git(tmp_path, "-c", "alias.p=!echo $GIT_TERMINAL_PROMPT", "p")
    assert (asked.returncode, asked.stdout.strip()) == (0, "0")


def test_git_timeout_override_and_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("L9_RELEASE_GIT_TIMEOUT_S", raising=False)
    assert l9_release.git_timeout() == l9_release.GIT_TIMEOUT_S
    for bad in ("0", "-3", "soon"):
        monkeypatch.setenv("L9_RELEASE_GIT_TIMEOUT_S", bad)
        assert l9_release.git_timeout() == l9_release.GIT_TIMEOUT_S
    monkeypatch.setenv("L9_RELEASE_GIT_TIMEOUT_S", "7.5")
    assert l9_release.git_timeout() == 7.5


def test_plans_run_at_the_revision_releases_run_at(env: dict[str, Path], capsys) -> None:
    assert _run(env) == 0
    core = env["cache"] / "l9-release" / "core" / str(env["revision"])
    assert Path(_engine_calls(env["log"])[0]["cwd"]) == core
    assert l9_release.main(["--pin", str(env["pin"]), "--core-revision"]) == 0
    captured = capsys.readouterr()
    assert captured.out.splitlines()[-1] == str(env["revision"])
    assert "fallback" not in captured.err


@pytest.mark.parametrize("schedule", ["absent", "ambiguous", "another core"])
def test_an_unreadable_schedule_falls_back_to_the_recorded_revision_and_says_so(
    env: dict[str, Path], schedule: str, capsys
) -> None:
    factory = env["factory"]
    if schedule == "absent":
        shutil.rmtree(factory)
    elif schedule == "ambiguous":
        _releases_run_at(factory, "1" * 40, "2" * 40)
    else:
        workflow = factory / ".github" / "workflows" / "release-schedule.yml"
        workflow.write_text(workflow.read_text().replace(CORE_SLUG, "acme/l9-ci-core"))
        _git(factory, "commit", "-q", "-a", "-m", "call another core")
    assert l9_release.main(["--pin", str(env["pin"]), "--core-revision"]) == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == STALE_REVISION
    assert "using the recorded fallback 555555555555, which may plan differently" in captured.err


def test_non_github_origin_is_refused(env: dict[str, Path]) -> None:
    _git(env["workspace"], "remote", "set-url", "origin", "/srv/repo.git")
    assert _run(env) == l9_release.EXIT_REFUSED


def test_dry_run_and_dispatch_are_exclusive(env: dict[str, Path]) -> None:
    assert _run(env, "--dry-run", "--dispatch") == l9_release.EXIT_REFUSED
    assert not _engine_calls(env["log"])


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------
def test_dispatch_triggers_the_factory_release_schedule(env: dict[str, Path], capsys) -> None:
    assert _run(env, "--dispatch") == 0
    calls = [json.loads(line) for line in (env["state"] / "calls.log").read_text().splitlines()]
    post = calls[0]
    assert post[:4] == [
        "api",
        "--method",
        "POST",
        f"repos/{FACTORY_SLUG}/actions/workflows/release-schedule.yml/dispatches",
    ]
    assert "ref=main" in post and "inputs[repo]=acme/widget" in post
    assert not any(CORE_SLUG in arg for call in calls for arg in call), "never Core directly"
    assert f"https://github.com/{FACTORY_SLUG}/actions/runs/42" in capsys.readouterr().out
    assert not _engine_calls(env["log"]), "dispatch runs no local engine stage"


def test_dispatch_refusal_is_reported(env: dict[str, Path], monkeypatch) -> None:
    monkeypatch.setenv("FAKE_GH_DENY", "1")
    assert _run(env, "--dispatch") == l9_release.EXIT_TRANSPORT


def test_dispatch_skips_a_run_named_for_another_repository(
    env: dict[str, Path], monkeypatch, capsys
) -> None:
    monkeypatch.setenv("FAKE_GH_FOREIGN_RUN", "1")
    monkeypatch.setenv("FAKE_GH_TITLE", "release: acme/widget")
    assert _run(env, "--dispatch") == 0
    out = capsys.readouterr().out
    assert "/actions/runs/42" in out and "/actions/runs/41" not in out


def test_wait_follows_the_dispatched_run_to_success(env: dict[str, Path], capsys) -> None:
    assert _run(env, "--dispatch", "--wait") == l9_release.EXIT_OK
    assert "run succeeded" in capsys.readouterr().out


def test_wait_reports_a_failed_run_as_failure(env: dict[str, Path], monkeypatch) -> None:
    monkeypatch.setenv("FAKE_GH_CONCLUSION", "failure")
    assert _run(env, "--dispatch", "--wait") == l9_release.EXIT_RUN_FAILED


def test_wait_without_dispatch_is_refused(env: dict[str, Path]) -> None:
    assert _run(env, "--wait") == l9_release.EXIT_REFUSED


# ---------------------------------------------------------------------------
# Deploy result: the deploy's own receipt, never the release run's colour
# ---------------------------------------------------------------------------
DEPLOY = "Quantum-L9/l9-deploy"
DEPLOY_RUNS = f"repos/{DEPLOY}/actions/workflows/deploy-dispatch.yml/runs"
TAG_REF = "repos/acme/widget/git/ref/tags/v1.2.3"
TAG_RUNS = "repos/acme/widget/actions/runs"
CONTRACT = "repos/acme/widget/contents/.l9/deployment.yaml"
COMMIT = "c" * 40
IMAGE = "ghcr.io/acme/widget@sha256:" + "d" * 64
#: What l9-deploy's deploy-dispatch.yml `run-name` renders for this release.
DEPLOY_TITLE = "deploy: acme/widget refs/tags/v1.2.3 to production"


def _receipt(**changes: Any) -> dict[str, Any]:
    """The part of l9-deploy's l9.deployment-receipt/v1 that the front door reads."""
    health = {
        "version": "1.2.3",
        "container": {"id": "f00", "name": "widget-app-1", "image": IMAGE, "state": "running"},
        "version_check": {"status": "PASS", "release_tag": "v1.2.3"},
        **changes.pop("health", {}),
    }
    site = {"hostname": "widget.example.test", "upstream": "127.0.0.1:18090"}
    configure = {"target": "10.0.0.2:22", "variables": {"l9_caddy_sites": [site]}}
    return {
        "schema": "l9.deployment-receipt/v1",
        "status": "PASS",
        "environment": "production",
        "source_commit_sha": COMMIT,
        "image_ref": IMAGE,
        "completed_at": "2026-12-23T01:00:00Z",
        "steps": [
            {"step_id": "configure", "details": configure},
            {"step_id": "health", "details": health},
        ],
        **changes,
    }


def _failed_receipt(error: str) -> dict[str, Any]:
    steps = [
        {"step_id": "configure", "details": {"target": "10.0.0.2:22"}},
        {"step_id": "transaction-failure", "details": {"error": error}},
    ]
    return _receipt(status="FAIL", steps=steps)


def _artifact(receipt: dict[str, Any], *, tampered: bool = False) -> str:
    """The receipts artifact of one deploy run, as the hex of its zip."""
    canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()
    ledger = f"ledger/deployment-receipt-v1/2026/12/{digest[7:]}.json"
    if tampered:
        receipt = {**receipt, "status": "PASS"}
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        pointer = {"canonical_path": f"receipts/{ledger}", "receipt_digest": digest}
        archive.writestr("latest/deployment.json", json.dumps(pointer))
        archive.writestr(ledger, json.dumps({**receipt, "receipt_digest": digest}))
    return packed.getvalue().hex()


def _deploy_run(run_id: int = 7, **changes: Any) -> dict[str, Any]:
    return {
        "id": run_id,
        "display_title": DEPLOY_TITLE,
        "status": "completed",
        "conclusion": "success",
        "run_started_at": f"2026-12-23T00:{run_id:02d}:00Z",
        "html_url": f"https://github.com/{DEPLOY}/actions/runs/{run_id}",
        **changes,
    }


def _tag_run(**changes: Any) -> dict[str, Any]:
    long_ago = datetime.now(UTC) - 2 * l9_release.DEPLOY_REQUEST_GRACE
    return {
        "workflow_id": 1,
        "name": "Release",
        "head_branch": "v1.2.3",
        "status": "completed",
        "conclusion": "success",
        "updated_at": long_ago.isoformat(),
        "html_url": "https://github.com/acme/widget/actions/runs/3",
        **changes,
    }


def _serve(
    env: dict[str, Path],
    *,
    runs: list[Any] | None = None,
    receipts: list[str] | None = None,
    **answers: Any,
) -> None:
    """GitHub for one deploy of acme/widget v1.2.3. A list of answers is given in turn."""
    listed = runs if runs is not None else [_deploy_run()]
    kept = receipts if receipts is not None else [_artifact(_receipt())]
    artifacts = [
        {"id": index, "name": "deployment-receipts-7", "created_at": f"2026-12-23T0{index}:00:00Z"}
        for index in range(len(kept))
    ]
    served = {
        TAG_REF: [{"object": {"type": "commit", "sha": COMMIT}}],
        CONTRACT: [{"type": "file"}],
        DEPLOY_RUNS: [{"workflow_runs": listed}],
        TAG_RUNS: [{"workflow_runs": [_tag_run()]}],
        f"repos/{DEPLOY}/actions/runs/7/artifacts": [{"artifacts": artifacts}],
        **{
            f"repos/{DEPLOY}/actions/artifacts/{index}/zip": [content]
            for index, content in enumerate(kept)
        },
        **answers,
    }
    (env["state"] / "served.json").write_text(json.dumps(served), encoding="utf-8")


def _deploy_result(env: dict[str, Path], capsys, *flags: str) -> tuple[int, str]:
    code = _run(env, "--deploy-result", "v1.2.3", *flags)
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def test_deploy_result_reports_the_release_its_host_runs(env: dict[str, Path], capsys) -> None:
    tag_object = "7" * 40
    _serve(
        env,
        **{
            TAG_REF: [{"object": {"type": "tag", "sha": tag_object}}],
            f"repos/acme/widget/git/tags/{tag_object}": [
                {"object": {"type": "commit", "sha": COMMIT}}
            ],
        },
    )
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_OK, said
    assert said.splitlines() == [
        "l9 release: DEPLOYED: acme/widget v1.2.3 to production",
        "  host     10.0.0.2:22 (widget.example.test)",
        "  version  1.2.3",
        f"  image    {IMAGE}",
        "  checked  2026-12-23T01:00:00Z",
        f"  run      https://github.com/{DEPLOY}/actions/runs/7",
    ]
    assert not _engine_calls(env["log"])
    calls = [json.loads(line) for line in (env["state"] / "calls.log").read_text().splitlines()]
    assert all(call[:3] == ["api", "--method", "GET"] for call in calls), "it only reads"


def test_deploy_result_says_when_a_product_reports_no_version(env: dict[str, Path], capsys) -> None:
    unnamed = {"status": "NOT_COMPARED", "reason": "the contract names no version_field"}
    _serve(env, receipts=[_artifact(_receipt(health={"version": None, "version_check": unnamed}))])
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_OK
    assert "version  not reported (not compared: the contract names no version_field)" in said


@pytest.mark.parametrize(
    ("receipt", "reason"),
    [
        (_receipt(source_commit_sha="e" * 40), "the receipt is for commit eeeeeee"),
        (_receipt(environment="staging"), "the receipt is for staging"),
        (
            _receipt(health={"container": {"image": "other@sha256:0", "state": "running"}}),
            "the receipt does not show the released image running",
        ),
        (
            _receipt(health={"container": {"image": IMAGE, "state": "restarting"}}),
            "the receipt does not show the released image running",
        ),
        (
            _receipt(health={"container": None, "version_check": None}),
            "the receipt does not show the released image running",
        ),
        (
            _receipt(health={"version_check": {"status": "FAIL"}}),
            "the receipt does not show the version check",
        ),
        (_failed_receipt("startup health probe failed"), "startup health probe failed"),
        (_receipt(status="FAIL", steps=[]), "the receipt says FAIL"),
    ],
)
def test_a_receipt_that_does_not_prove_the_release_is_not_a_success(
    env: dict[str, Path], capsys, receipt: dict[str, Any], reason: str
) -> None:
    _serve(env, receipts=[_artifact(receipt)])
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_RUN_FAILED
    assert "DEPLOY NOT VERIFIED: acme/widget v1.2.3 to production" in said and reason in said


def test_a_green_run_with_a_failed_receipt_and_a_red_run_with_a_passed_one_both_fail(
    env: dict[str, Path], capsys
) -> None:
    _serve(env, runs=[_deploy_run(conclusion="failure")])
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_RUN_FAILED and "the deploy run ended in failure" in said
    _serve(env, receipts=[])
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_RUN_FAILED and "before it reached the host" in said


def test_a_rerun_is_judged_by_its_newest_receipt(env: dict[str, Path], capsys) -> None:
    failed, passed = _artifact(_failed_receipt("ssh timed out")), _artifact(_receipt())
    _serve(env, receipts=[failed, passed])
    assert _deploy_result(env, capsys)[0] == l9_release.EXIT_OK
    _serve(env, receipts=[passed, failed])
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_RUN_FAILED and "ssh timed out" in said


def test_a_receipt_that_does_not_match_its_digest_is_refused(env: dict[str, Path], capsys) -> None:
    _serve(env, receipts=[_artifact(_failed_receipt("ssh timed out"), tampered=True)])
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_RUN_FAILED
    assert "its digest does not match its content" in said


def test_a_release_replaced_on_its_host_is_not_reported_as_running(
    env: dict[str, Path], capsys
) -> None:
    later = _deploy_run(9, display_title="deploy: acme/widget refs/tags/v1.2.4 to production")
    elsewhere = [
        _deploy_run(10, display_title="deploy: acme/widget refs/tags/v1.2.4 to staging"),
        _deploy_run(11, display_title="deploy: acme/widget-two refs/tags/v9.0.0 to production"),
    ]
    _serve(env, runs=[*elsewhere, _deploy_run()])
    assert _deploy_result(env, capsys)[0] == l9_release.EXIT_OK
    _serve(env, runs=[*elsewhere, later, _deploy_run()])
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_RUN_FAILED
    assert "a later deploy was started after it" in said and "/actions/runs/9" in said
    # An older run that was started again put its release back on the host.
    restarted = _deploy_run(
        3,
        display_title="deploy: acme/widget refs/tags/v1.2.2 to production",
        run_started_at="2026-12-23T00:59:00Z",
    )
    _serve(env, runs=[_deploy_run(), restarted])
    assert _deploy_result(env, capsys)[0] == l9_release.EXIT_RUN_FAILED


@pytest.mark.parametrize(
    ("tag_runs", "code", "reason"),
    [
        ([_tag_run(status="in_progress", conclusion=None)], "pending", "still running"),
        ([], "pending", "no deploy requested yet"),
        (
            [_tag_run(updated_at=datetime.now(UTC).isoformat())],
            "pending",
            "no deploy requested yet",
        ),
        ([_tag_run(conclusion="failure")], "failed", "Release on the tag ended in failure"),
        ([_tag_run()], "failed", f"no {DEPLOY} run is titled for it"),
        # A failed run that was started again and passed no longer speaks for its workflow.
        ([_tag_run(), _tag_run(conclusion="failure")], "failed", "run is titled for it"),
    ],
)
def test_a_release_with_no_deploy_run_says_what_its_tag_did(
    env: dict[str, Path], capsys, tag_runs: list[dict[str, Any]], code: str, reason: str
) -> None:
    untitled = _deploy_run(display_title="l9.release.requested.v2")
    _serve(env, runs=[untitled], **{TAG_RUNS: [{"workflow_runs": tag_runs}]})
    expected = {"pending": l9_release.EXIT_RUN_PENDING, "failed": l9_release.EXIT_RUN_FAILED}[code]
    got, said = _deploy_result(env, capsys)
    assert (got, reason in said) == (expected, True), said


def test_waiting_follows_a_release_until_its_deploy_is_proven(
    env: dict[str, Path], monkeypatch, capsys
) -> None:
    monkeypatch.setattr(l9_release.time, "sleep", lambda seconds: None)
    _serve(
        env,
        **{
            DEPLOY_RUNS: [
                {"workflow_runs": []},  # the image is still building
                502,  # one read is lost
                {"workflow_runs": [_deploy_run(status="in_progress", conclusion=None)]},
                {"workflow_runs": [_deploy_run()]},
            ],
            TAG_RUNS: [{"workflow_runs": [_tag_run(status="in_progress", conclusion=None)]}],
        },
    )
    code, said = _deploy_result(env, capsys, "--wait")
    assert code == l9_release.EXIT_OK, said


def test_a_deploy_that_outlasts_the_wait_is_pending_not_a_success(
    env: dict[str, Path], monkeypatch, capsys
) -> None:
    monkeypatch.setenv("L9_RELEASE_WAIT_S", "0")
    _serve(env, runs=[_deploy_run(status="in_progress", conclusion=None)])
    code, said = _deploy_result(env, capsys, "--wait")
    assert code == l9_release.EXIT_RUN_PENDING
    assert "DEPLOY PENDING: acme/widget v1.2.3 to production" in said


def test_an_unreadable_deploy_is_a_transport_failure_not_a_verdict(
    env: dict[str, Path], capsys
) -> None:
    for unreadable in (DEPLOY_RUNS, CONTRACT, TAG_REF, f"repos/{DEPLOY}/actions/artifacts/0/zip"):
        _serve(env, **{unreadable: [502]})
        code, said = _deploy_result(env, capsys)
        assert code == l9_release.EXIT_TRANSPORT, unreadable
        assert "VERIFIED" not in said and "DEPLOYED" not in said


def test_only_a_released_product_with_a_declared_host_has_a_deploy_result(
    env: dict[str, Path], capsys
) -> None:
    _serve(env, **{CONTRACT: [404]})
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_REFUSED and "declares no host" in said
    _serve(env, **{TAG_REF: [404]})
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_REFUSED and "acme/widget has no tag v1.2.3" in said
    for flags in (
        ("--deploy-result", "main"),
        ("--deploy-result", "v1.2.3/../x"),
        ("--deploy-result", "v1.2.3", "--environment", "c1"),
        ("--deploy-result", "v1.2.3", "--dispatch"),
    ):
        assert _run(env, *flags) == l9_release.EXIT_REFUSED, flags


# ---------------------------------------------------------------------------
# Make wiring
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("args", "flags"),
    [
        ((), []),
        (("DRY_RUN=1",), ["--dry-run"]),
        (("DISPATCH=1",), ["--dispatch"]),
        (("DISPATCH=1", "WAIT=1"), ["--dispatch", "--wait"]),
        (
            ("DEPLOY_RESULT=v1.2.3", "WAIT=1"),
            ['--deploy-result "v1.2.3" --environment "production"', "--wait"],
        ),
        (
            ("DEPLOY_RESULT=v1.2.3", "DEPLOY_ENV=staging"),
            ['--deploy-result "v1.2.3" --environment "staging"'],
        ),
    ],
)
def test_make_target_routes_to_the_front_door(args: tuple[str, ...], flags: list[str]) -> None:
    dry = subprocess.run(
        ["make", "--no-print-directory", "-n", "release", "WS=/r", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    line = " ".join(dry.replace("\\\n", " ").split())
    assert 'ops/scripts/l9_release.py --workspace "/r"' in line
    for flag in ("--dry-run", "--dispatch", "--wait", "--deploy-result", "--environment"):
        assert (flag in line) == any(flag in given for given in flags)
    assert all(given in line for given in flags)


def test_release_is_consumer_safe() -> None:
    safe = subprocess.run(
        ["make", "--no-print-directory", "l9-consumer-safe-list"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert "release" in safe
