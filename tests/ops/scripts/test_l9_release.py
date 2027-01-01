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
import shlex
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
    if stage == "plan" and "FAKE_ENGINE_PLANS" in os.environ:
        decided = "configured=true\\ncommit=" + os.environ["FAKE_ENGINE_PLANS"] + "\\n"
        Path(os.environ["GITHUB_OUTPUT"]).write_text(decided)
    sys.exit(int(os.environ.get(f"FAKE_ENGINE_EXIT_{stage.upper()}", "0")))
    """
)

#: Seconds between two looks. Subprocesses sleep too, but far shorter.
POLL = 30.0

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
        path = args[3] + ("#2" if "page=2" in args else "")
        turns = answers.get(path, [{{}}] if path.endswith("#2") else [404])
        answer = turns.pop(0) if len(turns) > 1 else turns[0]
        served.write_text(json.dumps(answers))
        if path.endswith("/jobs") and "filter=all" not in args:
            # Unless it is asked for all, GitHub lists the jobs of the last attempt only.
            last = max((job["run_attempt"] for job in answer["jobs"]), default=0)
            answer = {{"jobs": [j for j in answer["jobs"] if j["run_attempt"] == last]}}
        if isinstance(answer, int):
            answer = {{"refused": f"unavailable (HTTP {{answer}})"}}
        if "refused" in answer:
            print("gh: " + answer["refused"], file=sys.stderr)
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
        if os.environ.get("FAKE_GH_DENY_RUN"):
            print("gh: Not Found (HTTP 404)", file=sys.stderr)
            sys.exit(1)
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
    github = tmp_path / "github.git"
    (core / "tools" / "l9_release").mkdir(parents=True)
    (core / "tools" / "l9_release" / "__init__.py").write_text("")
    (core / "tools" / "l9_release" / "__main__.py").write_text(FAKE_ENGINE)
    gitconfig = tmp_path / "gitconfig"
    gitconfig.write_text(
        "[user]\n\tname = T\n\temail = t@example.invalid\n"
        f'[url "{core}"]\n\tinsteadOf = https://github.com/{CORE_SLUG}\n'
        f'[url "{factory}"]\n\tinsteadOf = https://github.com/{FACTORY_SLUG}\n'
        f'[url "{github}"]\n\tinsteadOf = {CONSUMER_URL}\n'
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
    _git(tmp_path, "clone", "-q", "--bare", str(workspace), str(github))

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
        "github": github,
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


def test_a_trial_builds_the_commit_the_release_is_made_from(
    env: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    head = _git(env["workspace"], "rev-parse", "HEAD")
    tagged = "a" * 40  # an interrupted publication is finished where its tag is
    for planned, built in ((None, head), (tagged, tagged)):
        env["log"].unlink(missing_ok=True)
        if planned:
            monkeypatch.setenv("FAKE_ENGINE_PLANS", planned)
        assert _run(env, "--dry-run") == 0
        plan, build = (call["argv"] for call in _engine_calls(env["log"]))
        assert plan[plan.index("--commit") + 1] == "HEAD"
        assert build[build.index("--commit") + 1] == built
        assert Path(build[build.index("--out") + 1]).parent.name == built


# ---------------------------------------------------------------------------
# The main branch a trial compares with
# ---------------------------------------------------------------------------
def _commit(cwd: Path, subject: str) -> str:
    _git(cwd, "commit", "-q", "--allow-empty", "-m", subject)
    return _git(cwd, "rev-parse", "HEAD")


def _merge_on_github(env: dict[str, Path], tmp_path: Path) -> str:
    """Someone else's change lands on GitHub's main; the checkout does not know it."""
    other = tmp_path / "other"
    _git(tmp_path, "clone", "-q", str(env["github"]), str(other))
    merged = _commit(other, "merged by someone else")
    _git(other, "push", "-q", "origin", "main")
    return merged


def _refused_trial(env: dict[str, Path], capsys, code: int) -> str:
    """The refusal's text; it came before any engine call and moved no branch."""
    branches = _git(env["workspace"], "for-each-ref")
    capsys.readouterr()
    assert _run(env, "--dry-run") == code
    assert not _engine_calls(env["log"])
    assert not (env["cache"] / "l9-release").exists()
    assert _git(env["workspace"], "for-each-ref") == branches
    return capsys.readouterr().err


def _repair(said: str) -> None:
    subprocess.run(shlex.split(said.rsplit(": ", 1)[1]), check=True, capture_output=True)


def test_a_trial_starts_when_its_main_is_the_one_on_github(env: dict[str, Path]) -> None:
    _git(env["workspace"], "switch", "-q", "-c", "release")
    _commit(env["workspace"], "bump")
    started = time.monotonic()
    l9_release.require_current_main(env["workspace"], "acme/widget")
    assert time.monotonic() - started < 5
    assert _run(env, "--dry-run") == 0
    assert len(_engine_calls(env["log"])) == 2


@pytest.mark.parametrize(
    "main_is", ["checked out here", "checked out elsewhere", "not checked out"]
)
def test_a_trial_refuses_an_older_main_and_names_the_repair(
    env: dict[str, Path], tmp_path: Path, capsys, main_is: str
) -> None:
    workspace = env["workspace"]
    old = _git(workspace, "rev-parse", "main")
    if main_is != "checked out here":
        _git(workspace, "switch", "-q", "-c", "release")
    if main_is == "checked out elsewhere":
        _git(workspace, "worktree", "add", "-q", str(tmp_path / "a b"), "main")
    new = _merge_on_github(env, tmp_path)
    said = _refused_trial(env, capsys, l9_release.EXIT_REFUSED)
    assert old in said and new in said
    _repair(said)
    assert _git(workspace, "rev-parse", "main") == new


@pytest.mark.parametrize("main_is", ["ahead", "diverged"])
def test_a_trial_sends_a_main_with_its_own_commits_to_a_fresh_clone(
    env: dict[str, Path], tmp_path: Path, capsys, main_is: str
) -> None:
    """No pull repairs such a main, and a command that did would throw commits away."""
    own = _commit(env["workspace"], "only here")
    if main_is == "diverged":
        _merge_on_github(env, tmp_path)
    said = _refused_trial(env, capsys, l9_release.EXIT_REFUSED)
    assert own in said and _git(env["github"], "rev-parse", "main") in said
    assert "run the trial in a fresh clone of acme/widget" in said
    assert "git -C" not in said
    assert _git(env["workspace"], "rev-parse", "HEAD") == own
    assert not _git(env["workspace"], "status", "--porcelain")


def test_a_trial_refuses_a_checkout_without_main(env: dict[str, Path], capsys) -> None:
    _git(env["workspace"], "branch", "-m", "main", "release")
    said = _refused_trial(env, capsys, l9_release.EXIT_REFUSED)
    assert "missing" in said and _git(env["github"], "rev-parse", "main") in said
    _repair(said)
    assert _run(env, "--dry-run") == 0


@pytest.mark.parametrize("github", ["unreachable", "without main"])
def test_a_trial_does_not_guess_a_main_it_cannot_read(
    env: dict[str, Path], capsys, github: str
) -> None:
    if github == "unreachable":
        shutil.rmtree(env["github"])
    else:
        _git(env["github"], "branch", "-m", "main", "trunk")
    said = _refused_trial(env, capsys, l9_release.EXIT_TRANSPORT)
    assert "cannot read main of acme/widget" in said


def test_a_trial_refuses_a_head_that_lacks_main(
    env: dict[str, Path], tmp_path: Path, capsys
) -> None:
    workspace = env["workspace"]
    _git(workspace, "switch", "-q", "-c", "release")
    head = _commit(workspace, "bump")
    new = _merge_on_github(env, tmp_path)
    _git(workspace, "fetch", "-q", "origin", "main:main")
    said = _refused_trial(env, capsys, l9_release.EXIT_REFUSED)
    assert head in said and new in said and "take main in first" in said


def test_only_a_trial_checks_main(env: dict[str, Path]) -> None:
    shutil.rmtree(env["github"])
    assert _run(env) == 0
    assert _run(env, "--dispatch") == 0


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


def test_dispatch_refuses_a_repository_released_by_its_own_receipt(
    env: dict[str, Path], monkeypatch, capsys
) -> None:
    monkeypatch.setitem(l9_release.RECEIPT_GATED, "acme/widget", ".github/workflows/release.yml")
    assert _run(env, "--dispatch") == l9_release.EXIT_REFUSED
    assert "its merged release receipt" in capsys.readouterr().err
    assert not (env["state"] / "calls.log").exists(), "nothing is asked of GitHub"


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


def test_wait_ends_when_github_refuses_to_show_the_run(
    env: dict[str, Path], monkeypatch, capsys
) -> None:
    waits: list[float] = []
    monkeypatch.setattr(l9_release.time, "sleep", waits.append)
    monkeypatch.setenv("L9_RELEASE_WAIT_S", "5")
    monkeypatch.setenv("FAKE_GH_DENY_RUN", "1")
    assert _run(env, "--dispatch", "--wait") == l9_release.EXIT_TRANSPORT
    assert POLL not in waits
    assert "cannot follow the run https://github.com/" in capsys.readouterr().err


def test_wait_without_dispatch_is_refused(env: dict[str, Path]) -> None:
    assert _run(env, "--wait") == l9_release.EXIT_REFUSED


# ---------------------------------------------------------------------------
# Deploy result: the deploy's own receipt, never the release run's colour
# ---------------------------------------------------------------------------
DEPLOY = "Quantum-L9/l9-deploy"
DEPLOY_RUNS = f"repos/{DEPLOY}/actions/workflows/deploy-dispatch.yml/runs"
ROLLBACK_RUNS = f"repos/{DEPLOY}/actions/workflows/rollback.yml/runs"
TAG_REF = "repos/acme/widget/git/ref/tags/v1.2.3"
TAG_RUNS = "repos/acme/widget/actions/runs"
CONTRACT = "repos/acme/widget/contents/.l9/deployment.yaml"
COMMIT = "c" * 40
IMAGE = "ghcr.io/acme/widget@sha256:" + "d" * 64
#: What l9-deploy's deploy-dispatch.yml `run-name` renders for this release.
DEPLOY_TITLE = "deploy: acme/widget refs/tags/v1.2.3 to production"
NEXT_TITLE = DEPLOY_TITLE.replace("v1.2.3", "v1.2.4")
STAGING_TITLE = DEPLOY_TITLE.replace("production", "staging")
#: The title of a deploy run from before l9-deploy named its runs.
UNTITLED = "l9.release.requested.v2"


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
        "project_id": "widget",
        "environment": "production",
        "source_commit_sha": COMMIT,
        "image_ref": IMAGE,
        "completed_at": "2026-12-01T05:00:00Z",
        "steps": [
            {"step_id": "configure", "details": configure},
            {"step_id": "health", "details": health},
        ],
        **changes,
    }


def _failed_receipt(error: str, **outcome: Any) -> dict[str, Any]:
    steps = [
        {"step_id": "configure", "details": {"target": "10.0.0.2:22"}},
        {"step_id": "transaction-failure", "details": {"error": error, **outcome}},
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


def _deploy_run(
    run_id: int = 7,
    *receipts: dict[str, Any] | str,
    hour: int = 5,
    job: dict[str, Any] | None = None,
    again: dict[str, Any] | None = None,
    **changes: Any,
) -> dict[str, Any]:
    """One l9-deploy run whose work on its host ended at ``hour``, with what it left.

    ``again`` is how its host job differs in a second attempt.
    """
    passed = _receipt(completed_at=f"2026-12-01T{hour:02d}:00:00Z")
    host_job = {
        "name": "deploy",
        "conclusion": "success",
        "started_at": f"2026-12-01T{hour - 1:02d}:50:00Z",
        **(job or {}),
    }
    attempts = [host_job] if again is None else [host_job, {**host_job, **again}]
    return {
        "id": run_id,
        "display_title": DEPLOY_TITLE,
        "status": "completed",
        "conclusion": "success",
        "updated_at": f"2026-12-01T{hour:02d}:01:00Z",
        "html_url": f"https://github.com/{DEPLOY}/actions/runs/{run_id}",
        "receipts": receipts or (passed,),
        "attempts": attempts,
        **changes,
    }


def _rollback(title: str = "Rollback", **changes: Any) -> dict[str, Any]:
    job = {"name": "rollback", **changes.pop("job", {})}
    return _deploy_run(8, display_title=title, job=job, **{"hour": 6, **changes}) | {"receipts": ()}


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
    env: dict[str, Path], *deploys: Any, rollbacks: tuple[Any, ...] = (), **answers: Any
) -> None:
    """GitHub for acme/widget v1.2.3 and l9-deploy's runs. A list of answers is given in turn."""
    served: dict[str, list[Any]] = {
        TAG_REF: [{"object": {"type": "commit", "sha": COMMIT}}],
        CONTRACT: [{"type": "file"}],
        TAG_RUNS: [{"workflow_runs": [_tag_run()]}],
        DEPLOY_RUNS: [{"workflow_runs": list(deploys)}],
        ROLLBACK_RUNS: [{"workflow_runs": list(rollbacks)}],
    }
    for run in (*deploys, *rollbacks):
        path = f"repos/{DEPLOY}/actions/runs/{run['id']}"
        jobs = [
            {**job, "run_attempt": attempt}
            for attempt, host_job in enumerate(run["attempts"], 1)
            for job in ({"name": "validate", "conclusion": "success"}, host_job)
        ]
        served[f"{path}/jobs"] = [{"jobs": jobs}]
        artifacts = []
        for index, receipt in enumerate(run["receipts"]):
            artifact = {
                "id": f"{run['id']}{index}",
                "name": f"deployment-receipts-{run['id']}",
                "created_at": f"2026-12-01T0{index}:00:00Z",
            }
            packed = receipt if isinstance(receipt, str) else _artifact(receipt)
            served[f"repos/{DEPLOY}/actions/artifacts/{artifact['id']}/zip"] = [packed]
            artifacts.append(artifact)
        served[f"{path}/artifacts"] = [{"artifacts": artifacts}]
    (env["state"] / "served.json").write_text(json.dumps({**served, **answers}), encoding="utf-8")


def _deploy_result(env: dict[str, Path], capsys, *flags: str) -> tuple[int, str]:
    code = _run(env, "--deploy-result", "v1.2.3", *flags)
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def test_deploy_result_reports_the_release_its_host_runs(env: dict[str, Path], capsys) -> None:
    tag_object = "7" * 40
    _serve(
        env,
        _deploy_run(),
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
        "  checked  2026-12-01T05:00:00Z",
        f"  run      https://github.com/{DEPLOY}/actions/runs/7",
    ]
    assert not _engine_calls(env["log"])
    calls = [json.loads(line) for line in (env["state"] / "calls.log").read_text().splitlines()]
    assert all(call[:3] == ["api", "--method", "GET"] for call in calls), "it only reads"


def test_a_repeated_deploy_still_names_its_host(env: dict[str, Path], capsys) -> None:
    repeated = {"step_id": "already-promoted", "details": {"target": "10.0.0.2:22"}}
    _serve(env, _deploy_run(7, _receipt(steps=[repeated, _receipt()["steps"][-1]])))
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_OK, said
    assert "  host     10.0.0.2:22\n" in said


def test_deploy_result_says_when_a_product_reports_no_version(env: dict[str, Path], capsys) -> None:
    unnamed = {"status": "NOT_COMPARED", "reason": "the contract names no version_field"}
    _serve(env, _deploy_run(7, _receipt(health={"version": None, "version_check": unnamed})))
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
            _receipt(image_ref=None, health={"container": {"image": None, "state": "running"}}),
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
    _serve(env, _deploy_run(7, receipt))
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_RUN_FAILED
    assert "DEPLOY NOT VERIFIED: acme/widget v1.2.3 to production" in said and reason in said


def test_a_failed_deploy_says_what_it_left_on_the_host(env: dict[str, Path], capsys) -> None:
    kept = {"status": "KEPT", "reason": "the target did not answer"}
    not_restored = {"status": "FAIL", "error": "ansible exited 2"}
    restored = {"status": "PASS", "restored_image_ref": "old@sha256:1"}
    for outcome, line in (
        ({"rollback": restored}, "  rollback PASS\n"),
        ({"rollback": not_restored}, "  rollback FAIL (ansible exited 2)\n"),
        ({"rollback": None, "candidate_container": kept}, "KEPT (the target did not answer)\n"),
    ):
        _serve(env, _deploy_run(7, _failed_receipt("HTTP Error 502", **outcome)))
        code, said = _deploy_result(env, capsys)
        assert code == l9_release.EXIT_RUN_FAILED and "HTTP Error 502" in said
        assert line in said and ("rollback" in said) == bool(outcome["rollback"]), said


@pytest.mark.parametrize(
    ("run", "reason"),
    [
        (
            _deploy_run(conclusion="failure"),
            "the deploy run ended in failure, although its receipt passed",
        ),
        (
            _deploy_run(conclusion="failure", job={"conclusion": "skipped"}),
            "never reached the host",
        ),
        # Its jobs have other names, so nothing says that it left its host alone.
        (_deploy_run(conclusion="failure", job={"name": "release"}), "has no receipt to judge"),
        (
            _deploy_run(conclusion="cancelled", job={"conclusion": "cancelled", "steps": []}),
            "never reached the host",
        ),
        # It is over, but the attempt that failed later casts doubt on the one that passed.
        (
            _deploy_run(conclusion="failure", again={"conclusion": "skipped"}),
            "the deploy run ended in failure, although its receipt passed",
        ),
        (
            _deploy_run(conclusion="failure", again={"started_at": "2026-12-01T06:00:00Z"}),
            "has no receipt to judge it by, so what its host runs is unknown",
        ),
        (
            _deploy_run(conclusion="cancelled", receipts=()),
            "ended in cancelled and has no receipt to judge it by, so what its host runs",
        ),
        # The last attempt left no receipt. The one there is from the attempt before it.
        (
            _deploy_run(conclusion="failure", job={"started_at": "2026-12-01T06:00:00Z"}),
            "has no receipt to judge it by, so what its host runs is unknown",
        ),
    ],
)
def test_a_run_that_did_not_finish_its_work_is_not_a_success(
    env: dict[str, Path], capsys, run: dict[str, Any], reason: str
) -> None:
    _serve(env, run)
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_RUN_FAILED
    assert reason in said and "/actions/runs/7" in said


def test_a_rerun_is_judged_by_its_newest_receipt(env: dict[str, Path], capsys) -> None:
    failed, passed = _failed_receipt("ssh timed out"), _receipt()
    _serve(env, _deploy_run(7, failed, passed))
    assert _deploy_result(env, capsys)[0] == l9_release.EXIT_OK
    _serve(env, _deploy_run(7, passed, failed))
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_RUN_FAILED and "ssh timed out" in said


def test_a_second_request_that_never_reached_the_host_changes_nothing(
    env: dict[str, Path], capsys
) -> None:
    refused = _deploy_run(9, hour=6, conclusion="failure", job={"conclusion": "skipped"})
    _serve(env, refused, _deploy_run())
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_OK and "/actions/runs/7" in said


def test_a_receipt_that_does_not_match_its_digest_is_refused(env: dict[str, Path], capsys) -> None:
    _serve(env, _deploy_run(7, _artifact(_failed_receipt("ssh timed out"), tampered=True)))
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_RUN_FAILED
    assert "its digest does not match its content" in said


_LATER = _receipt(completed_at="2026-12-01T06:00:00Z")
_EARLIER = _receipt(completed_at="2026-12-01T04:00:00Z")
_NEXT = {"display_title": NEXT_TITLE, "hour": 6}
_OLD = {"display_title": UNTITLED, "hour": 6}
#: Every job was run again, and the run stopped before it got to its host this time.
_STOPPED = {"conclusion": "failure", "again": {"conclusion": "skipped"}}


@pytest.mark.parametrize(
    ("other", "verdict"),
    [
        (_deploy_run(9, **_NEXT), "failed"),
        # It was requested first and reached the host last.
        (_deploy_run(3, **_NEXT), "failed"),
        (_deploy_run(9, **_NEXT, status="in_progress", conclusion=None), "pending"),
        (_deploy_run(9, **{**_NEXT, "hour": 4}), "deployed"),
        (_deploy_run(9, **_NEXT, conclusion="failure", job={"conclusion": "skipped"}), "deployed"),
        (_deploy_run(9, **_NEXT, conclusion="failure", receipts=()), "failed"),
        (_deploy_run(9, _LATER | {"status": "FAIL"}, **_NEXT, **_STOPPED), "failed"),
        (_deploy_run(9, **_NEXT, **_STOPPED, receipts=()), "failed"),
        (_deploy_run(3, _LATER, **_OLD, **_STOPPED), "failed"),
        (_deploy_run(9, **_NEXT, conclusion="failure", job={"name": "release"}), "failed"),
        (
            _deploy_run(
                9, **_NEXT, conclusion="cancelled", job={"conclusion": "cancelled", "steps": []}
            ),
            "deployed",
        ),
        (
            _deploy_run(
                9, **_NEXT, conclusion="cancelled", job={"conclusion": "cancelled", "steps": [{}]}
            ),
            "failed",
        ),
        # GitHub lists no job at all only for a run that never started one.
        (_deploy_run(9, **_NEXT, conclusion="startup_failure", attempts=[]), "deployed"),
        (_deploy_run(9, **_NEXT, conclusion="cancelled", attempts=[]), "deployed"),
        (_deploy_run(9, **_NEXT, conclusion="failure", attempts=[]), "failed"),
        # Its last attempt left no receipt; the one there is from before ours.
        (_deploy_run(9, _EARLIER, **_NEXT, conclusion="failure"), "failed"),
        # It left the host before ours and only its later jobs ended after.
        (
            _deploy_run(9, _EARLIER, **_NEXT, job={"started_at": "2026-12-01T03:50:00Z"}),
            "deployed",
        ),
        (_deploy_run(9, display_title=NEXT_TITLE.replace("widget", "two"), hour=6), "deployed"),
        (_deploy_run(9, display_title=NEXT_TITLE.replace("production", "s"), hour=6), "deployed"),
        # An older, untitled run that was started again is known only by its receipt.
        (_deploy_run(3, _LATER, **_OLD), "failed"),
        (_deploy_run(3, _LATER | {"project_id": "two"}, **_OLD), "deployed"),
        (_deploy_run(3, _LATER | {"environment": "staging"}, **_OLD), "deployed"),
        (_deploy_run(3, **_OLD, receipts=()), "failed"),
        (_deploy_run(3, **_OLD, status="queued", conclusion=None), "pending"),
        # A rollback, before and after l9-deploy names the deploy it undoes.
        (_rollback(), "failed"),
        (_rollback("rollback: deploy run 7 in production"), "failed"),
        (_rollback("rollback: deploy run 77 in production"), "deployed"),
        (_rollback(status="in_progress", conclusion=None), "pending"),
        (_rollback(**_STOPPED), "failed"),
        (_rollback("rollback: deploy run 7 in production", **_STOPPED), "failed"),
        (_rollback(hour=4), "deployed"),
        (_rollback(conclusion="failure", job={"conclusion": "skipped"}), "deployed"),
    ],
)
def test_a_release_is_running_only_if_nothing_changed_its_host_since(
    env: dict[str, Path], capsys, other: dict[str, Any], verdict: str
) -> None:
    if "rollback" in other["display_title"].lower():
        _serve(env, _deploy_run(), rollbacks=(other,))
    else:
        _serve(env, _deploy_run(), other)
    code, said = _deploy_result(env, capsys)
    expected = {
        "deployed": l9_release.EXIT_OK,
        "pending": l9_release.EXIT_RUN_PENDING,
        "failed": l9_release.EXIT_RUN_FAILED,
    }[verdict]
    assert code == expected, said
    assert (other["html_url"] in said) == (verdict != "deployed")


def test_a_run_is_found_wherever_github_lists_it(env: dict[str, Path], capsys) -> None:
    """A run that is started again keeps the place of its first request."""
    ours, older = _deploy_run(), _deploy_run(3, **_NEXT)
    elsewhere = {"display_title": "deploy: acme/two refs/tags/v9.0.0 to production"}
    _serve(env, ours, older)
    served = json.loads((env["state"] / "served.json").read_text())
    for listed, expected in (
        (([elsewhere] * 100, [ours]), l9_release.EXIT_OK),
        (([ours, *[elsewhere] * 99], [older]), l9_release.EXIT_RUN_FAILED),
    ):
        served[DEPLOY_RUNS], served[f"{DEPLOY_RUNS}#2"] = ([{"workflow_runs": p}] for p in listed)
        (env["state"] / "served.json").write_text(json.dumps(served))
        code, said = _deploy_result(env, capsys)
        assert code == expected, said


#: Stands for the moment the test runs. A clock read inside parametrize is read at
#: collection, and a full suite reaches the test after the grace it checks has passed.
JUST_NOW = "just now"


def _dated(run: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(UTC).isoformat()
    return {key: now if value == JUST_NOW else value for key, value in run.items()}


@pytest.mark.parametrize(
    ("tag_runs", "code", "reason"),
    [
        ([_tag_run(status="in_progress", conclusion=None)], "pending", "still running"),
        ([], "pending", "no deploy requested yet"),
        (
            [_tag_run(updated_at=JUST_NOW)],
            "pending",
            "no deploy requested yet",
        ),
        ([_tag_run(conclusion="failure")], "failed", "Release on the tag ended in failure"),
        ([_tag_run()], "failed", f"no {DEPLOY} run names it"),
        # A failed run that was started again and passed no longer speaks for its workflow.
        ([_tag_run(), _tag_run(conclusion="failure")], "failed", "run names it"),
    ],
)
def test_a_release_with_no_deploy_run_says_what_its_tag_did(
    env: dict[str, Path], capsys, tag_runs: list[dict[str, Any]], code: str, reason: str
) -> None:
    served = [{"workflow_runs": [_dated(run) for run in tag_runs]}]
    _serve(env, _deploy_run(display_title=UNTITLED), **{TAG_RUNS: served})
    expected = {"pending": l9_release.EXIT_RUN_PENDING, "failed": l9_release.EXIT_RUN_FAILED}[code]
    got, said = _deploy_result(env, capsys)
    assert (got, reason in said) == (expected, True), said


@pytest.mark.parametrize(
    ("staging", "code", "reason"),
    [
        ({"status": "in_progress", "conclusion": None}, "pending", "staging deploy is still"),
        ({"updated_at": JUST_NOW}, "pending", "no promotion yet"),
        ({}, "failed", "nothing promoted it"),
        ({"conclusion": "failure"}, "failed", "its staging run ended in failure"),
    ],
)
def test_a_product_that_starts_in_staging_is_followed_through_it(
    env: dict[str, Path], capsys, staging: dict[str, Any], code: str, reason: str
) -> None:
    """Its tag's workflows are long finished while staging runs, so they do not decide."""
    run = _deploy_run(6, display_title=STAGING_TITLE, **_dated(staging))
    _serve(env, run)
    expected = {"pending": l9_release.EXIT_RUN_PENDING, "failed": l9_release.EXIT_RUN_FAILED}[code]
    got, said = _deploy_result(env, capsys)
    assert (got, reason in said, run["html_url"] in said) == (expected, True, True), said
    _serve(env, run, _deploy_run())
    assert _deploy_result(env, capsys)[0] == l9_release.EXIT_OK


def test_waiting_follows_a_release_until_its_deploy_is_proven(
    env: dict[str, Path], monkeypatch, capsys
) -> None:
    monkeypatch.setattr(l9_release.time, "sleep", lambda seconds: None)
    _serve(
        env,
        _deploy_run(),
        **{
            DEPLOY_RUNS: [
                {"workflow_runs": []},  # the image is still building
                502,  # one read is lost
                {"workflow_runs": [_deploy_run(status="in_progress", conclusion=None)]},
                502,  # and later two more
                502,
                {"workflow_runs": [_deploy_run()]},
            ],
            TAG_RUNS: [{"workflow_runs": [_tag_run(status="in_progress", conclusion=None)]}],
        },
    )
    code, said = _deploy_result(env, capsys, "--wait")
    assert code == l9_release.EXIT_OK, said
    assert said.count("unavailable (HTTP 502); looking again") == 2


@pytest.mark.parametrize(
    ("refused", "code"),
    [
        ("Resource not accessible (HTTP 403)", l9_release.EXIT_TRANSPORT),
        ("Not Found (HTTP 404)", l9_release.EXIT_TRANSPORT),
        ("Bad credentials (HTTP 401)", l9_release.EXIT_TRANSPORT),
        # These pass, so the wait goes on until GitHub answers again.
        ("API rate limit exceeded (HTTP 403)", l9_release.EXIT_OK),
        ("Bad Gateway (HTTP 502)", l9_release.EXIT_OK),
    ],
)
def test_waiting_ends_when_github_refuses_the_read(
    env: dict[str, Path], monkeypatch, capsys, refused: str, code: int
) -> None:
    waits: list[float] = []
    monkeypatch.setattr(l9_release.time, "sleep", waits.append)
    # GitHub's rate limit texts carry a request ID, so no two are the same.
    answers = [{"refused": f"request {n}: {refused}"} for n in range(3)]
    _serve(env, _deploy_run(), **{DEPLOY_RUNS: [*answers, {"workflow_runs": [_deploy_run()]}]})
    got, said = _deploy_result(env, capsys, "--wait")
    assert (got, waits.count(POLL)) == (code, 3 if code == l9_release.EXIT_OK else 0)
    # Said once, however often it is asked again.
    assert said.count(refused) == 1


def test_an_expired_receipt_is_gone_not_a_deploy_that_did_nothing(
    env: dict[str, Path], capsys
) -> None:
    gone = {"id": 70, "name": "deployment-receipts-7", "expired": True}
    _serve(
        env,
        _deploy_run(),
        **{f"repos/{DEPLOY}/actions/runs/7/artifacts": [{"artifacts": [gone]}]},
    )
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_RUN_FAILED
    assert "GitHub no longer keeps the receipt of run 7" in said and "/actions/runs/7" in said


def test_a_deploy_that_outlasts_the_wait_is_pending_not_a_success(
    env: dict[str, Path], monkeypatch, capsys
) -> None:
    monkeypatch.setenv("L9_RELEASE_WAIT_S", "0")
    _serve(env, _deploy_run(status="in_progress", conclusion=None))
    code, said = _deploy_result(env, capsys, "--wait")
    assert code == l9_release.EXIT_RUN_PENDING
    assert "DEPLOY PENDING: acme/widget v1.2.3 to production" in said


def test_an_unreadable_deploy_is_a_transport_failure_not_a_verdict(
    env: dict[str, Path], capsys
) -> None:
    run = f"repos/{DEPLOY}/actions/runs/7"
    receipt = f"repos/{DEPLOY}/actions/artifacts/70/zip"
    everything = (DEPLOY_RUNS, ROLLBACK_RUNS, CONTRACT, TAG_REF)
    for unreadable in (*everything, f"{run}/jobs", f"{run}/artifacts", receipt):
        _serve(env, _deploy_run(), **{unreadable: [502]})
        code, said = _deploy_result(env, capsys)
        assert code == l9_release.EXIT_TRANSPORT, unreadable
        assert "VERIFIED" not in said and "DEPLOYED" not in said
    _serve(env, _deploy_run(updated_at=None))
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_TRANSPORT and "/actions/runs/7 has no updated_at" in said


def test_only_a_released_product_with_a_declared_host_has_a_deploy_result(
    env: dict[str, Path], capsys
) -> None:
    _serve(env, _deploy_run(), **{CONTRACT: [404]})
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_REFUSED and "declares no host" in said
    _serve(env, _deploy_run(), **{TAG_REF: [404]})
    code, said = _deploy_result(env, capsys)
    assert code == l9_release.EXIT_REFUSED and "acme/widget has no tag v1.2.3" in said
    for flags in (
        ("--deploy-result", ""),
        ("--deploy-result", "", "--wait"),
        ("--deploy-result", "", "--dispatch"),
        ("--deploy-result", "main"),
        ("--deploy-result", "v1.2.3/../x"),
        ("--deploy-result", "v1.2.3", "--environment", "c1"),
        ("--deploy-result", "v1.2.3", "--dispatch"),
    ):
        assert _run(env, *flags) == l9_release.EXIT_REFUSED, flags
    assert not _engine_calls(env["log"]), "an empty tag is not a plan"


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
        # Given but empty, it is refused by the front door instead of running a plan.
        (("DEPLOY_RESULT=",), ['--deploy-result "" --environment "production"']),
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
