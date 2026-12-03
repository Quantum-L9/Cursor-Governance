"""CI-parity Claude hooks: push detection, gate verdicts, Cursor invariance."""

from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

HOOKS = Path(__file__).resolve().parents[1] / "hooks"
REPO_ROOT = Path(__file__).resolve().parents[5]


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"{name}_test", HOOKS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> None:
    autonomy = str(REPO_ROOT / "ops" / "autonomy")
    if autonomy not in sys.path:
        sys.path.insert(0, autonomy)
    from surface_detect import scrub_cursor_host_markers

    scrub_cursor_host_markers(monkeypatch.delenv)
    monkeypatch.delenv("L9_CI_PARITY", raising=False)
    monkeypatch.setenv("L9_GOVERNANCE_SURFACE", "claude-code")


#: Every marker ``surface_detect`` reads as a live Claude runtime or an explicit
#: surface. A live runtime outranks a Cursor host marker (claude-vscode runs the
#: real CLI inside Cursor), so a Cursor test run from a Claude session must clear
#: all of them or the detector correctly reports Claude.
_CLAUDE_SURFACE_MARKERS = (
    "L9_GOVERNANCE_SURFACE",
    "CLAUDECODE",
    "CLAUDE_CODE_ENTRYPOINT",
    "CLAUDE_CODE_SESSION_ID",
    "CLAUDE_CODE_REMOTE",
)


@pytest.fixture
def cursor(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in _CLAUDE_SURFACE_MARKERS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("L9_CI_PARITY", raising=False)
    monkeypatch.setenv("CURSOR_AGENT", "1")


def _stub_runner(tmp_path: Path, rc: int, out: str) -> Path:
    stub = tmp_path / "runner.py"
    stub.write_text(f"import sys\nprint({out!r})\nsys.exit({rc})\n")
    return stub


def _run_main(module: ModuleType, event: dict, monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
    return module.main()


@pytest.mark.parametrize(
    "command, expected",
    [
        ("git push", "."),
        ("git push -u origin feat/x", "."),
        ("cd x && git -C sub push origin HEAD", "sub"),
        ("VAR=1 git -c core.x=y push", "."),
        ("git push --dry-run", None),
        ("git push origin --delete old", None),
        ("git status && echo push", None),
        ("gitk push", None),
        ("make pr", None),
    ],
)
def test_push_target(command: str, expected: str | None, tmp_path: Path) -> None:
    gate = _load("ci_parity_push_gate")
    got = gate.push_target(command, tmp_path)
    assert got == (
        None
        if expected is None
        else (tmp_path / expected).resolve()
        if expected != "."
        else tmp_path
    )


def test_push_hook_does_not_scan(
    claude: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    gate = _load("ci_parity_push_gate")
    rc = _run_main(
        gate,
        {"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": str(tmp_path)},
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 0 and captured.err == "" and captured.out == ""
    assert "--gate" not in (HOOKS / "ci_parity_push_gate.py").read_text()


def test_gate_ignores_non_push_commands(
    claude: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gate = _load("ci_parity_push_gate")
    rc = _run_main(
        gate,
        {"tool_name": "Bash", "tool_input": {"command": "git commit -m x"}, "cwd": str(tmp_path)},
        monkeypatch,
    )
    assert rc == 0


@pytest.mark.parametrize(
    "env", [{"CURSOR_AGENT": "1"}, {"L9_CI_PARITY": "0", "L9_GOVERNANCE_SURFACE": "claude-code"}]
)
def test_gate_is_silent_on_cursor_and_with_the_kill_switch(
    env: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    gate = _load("ci_parity_push_gate")
    rc = _run_main(
        gate,
        {"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": str(tmp_path)},
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 0 and captured.out == "" and captured.err == ""


def test_posttool_edit_returns_findings_as_context(
    claude: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    hook = _load("ci_parity_posttool")
    monkeypatch.setattr(
        hook,
        "RUNNER",
        _stub_runner(tmp_path, 0, "ci-parity (edited lines):\n  a.sh:3: [error] SC1000 — bad"),
    )
    target = tmp_path / "a.sh"
    target.write_text("x\n")
    rc = _run_main(
        hook, {"tool_name": "Edit", "tool_input": {"file_path": str(target)}}, monkeypatch
    )
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["hookSpecificOutput"]["hookEventName"] == "PostToolUse"
    assert "a.sh:3" in payload["hookSpecificOutput"]["additionalContext"]


def test_posttool_is_silent_on_cursor(
    cursor: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    hook = _load("ci_parity_posttool")
    monkeypatch.setattr(hook, "RUNNER", _stub_runner(tmp_path, 0, "findings"))
    target = tmp_path / "a.sh"
    target.write_text("x\n")
    assert (
        _run_main(
            hook, {"tool_name": "Edit", "tool_input": {"file_path": str(target)}}, monkeypatch
        )
        == 0
    )
    assert capsys.readouterr().out == ""


def test_push_gate_is_not_a_fail_closed_gate() -> None:
    # A fail-closed gate on every Bash call blocked the whole shell when the
    # governance clone lacked this file (observed while publishing this change).
    launcher = (HOOKS / "l9_hook_exec.sh").read_text()
    assert "ci_parity_push_gate.py" not in launcher


def test_settings_register_both_hooks_through_the_launcher() -> None:
    for path in (HOOKS.parent / "settings.template.json", REPO_ROOT / ".claude" / "settings.json"):
        hooks = json.loads(path.read_text())["hooks"]
        pre = json.dumps(hooks["PreToolUse"])
        post = json.dumps(hooks["PostToolUse"])
        assert "--class observer ci_parity_push_gate.py" in pre
        assert "--class gate ci_parity_push_gate.py" not in pre
        assert "--class observer ci_parity_posttool.py" in post


def test_absent_push_gate_fails_open_through_the_real_launcher(tmp_path: Path) -> None:
    """The lockout regression: governance clone without the hook file → allow, not block."""
    gov = tmp_path / ".cursor-governance"
    hooks_dir = gov / "environment" / "agents" / "adapters" / "claude-code" / "hooks"
    hooks_dir.mkdir(parents=True)
    (gov / "CANONICAL_LAW.md").write_text("stub\n")
    launcher = hooks_dir / "l9_hook_exec.sh"
    launcher.write_text((HOOKS / "l9_hook_exec.sh").read_text())
    env = {
        "HOME": str(tmp_path),
        "PATH": "/usr/bin:/bin",
        "L9_GOVERNANCE_SURFACE": "claude-code",
        "L9_HOOK_SKIP_LOG": str(tmp_path / "skips.log"),
    }
    proc = subprocess.run(
        ["bash", str(launcher), "--class", "observer", "ci_parity_push_gate.py"],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push"}}),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


def test_make_pr_runs_only_the_core_blocking_lanes() -> None:
    """Publish never waits on a full CI scan (ae2a454e), but it does run the two
    checks Analyze (central Core) blocks on, Biome and the SDK Semgrep gate
    (CI_PARITY_CORE_GATE_AT_PUBLISH_V1). CodeQL and the other lanes stay with
    CI and the commit-time hooks, and Cursor stays unchanged."""
    text = (REPO_ROOT / "ops" / "scripts" / "run_pr_gate.sh").read_text()
    assert "_gate_ci_parity_enabled" not in text
    assert "_wave_start ci-parity _gate_run_ci_parity" in text
    body = text.split("_gate_run_ci_parity() {", 1)[1].split("\n}\n", 1)[0]
    runs = [line for line in body.splitlines() if line.strip().startswith('"$py" "$pkg/run.py"')]
    assert len(runs) == 1 and "--gate HEAD" in runs[0]
    assert "--lanes biome,semgrep-l9 " in runs[0]
    assert "codeql" not in body
    assert body.index("is_cursor_host_surface") < body.index('"$pkg/run.py"')


def test_an_incomplete_ci_parity_verdict_is_an_environment_block_not_a_red_tree() -> None:
    """A lane that did not finish (2026-12-03: semgrep-l9 timed out under load)
    says nothing the diff failed. It must not write the STOP LOOPING receipt,
    which would pin a green tree; a NEW finding (exit 2) still does."""
    text = (REPO_ROOT / "ops" / "scripts" / "run_pr_gate.sh").read_text()
    body = text.split("_gate_run_ci_parity() {", 1)[1].split("\n}\n", 1)[0]
    incomplete = body.split('if [[ "$rc" -eq 3 ]]; then', 1)[1].split("\n  fi\n", 1)[0]
    assert 'ci-parity.env-block"' in incomplete
    blocking = body.split('if [[ "$rc" -eq 2 ]]; then', 1)[1].split("\n  fi\n", 1)[0]
    assert "env-block" not in blocking
    wave = text.split("_wave_env_only=1", 1)[1].split('rm -rf "$_wave_dir"', 1)[0]
    assert '.env-block" ]] || _wave_env_only=0' in wave
    after = text.split('echo "FAIL: reader wave had a failing job"', 1)[1].split("exit 1", 1)[0]
    assert '"$_wave_env_only" = "1"' in after and "_gate_env_block=1" in after
    proc = subprocess.run(
        ["bash", "-n", str(REPO_ROOT / "ops" / "scripts" / "run_pr_gate.sh")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


def test_codeql_is_not_a_local_lane_and_no_commit_waits_on_it() -> None:
    """Operator, 2026-12-03: a full-repository CodeQL database per commit held
    the snapshot lock past make pr's gate wait. CI's head-only CodeQL check is
    the one CodeQL verdict, so CI-parity has no codeql tool, lane or reminder."""
    post = _load("ci_parity_posttool")
    assert not hasattr(post, "_RECEIPT_REMINDER")
    assert not hasattr(post, "diff_is_security_relevant")
    sys.path.insert(0, str(REPO_ROOT / "ops" / "ci_parity"))
    import manifest  # noqa: PLC0415

    loaded = manifest.load()
    assert "codeql" not in loaded.lanes
    assert "codeql" not in loaded.tools
    run_py = (REPO_ROOT / "ops" / "ci_parity" / "run.py").read_text()
    assert "_lane_codeql" not in run_py


def test_a_commit_hook_off_claude_emits_nothing(
    cursor: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    post = _load("ci_parity_posttool")
    rc = _run_main(
        post,
        {"tool_name": "Bash", "cwd": str(tmp_path), "tool_input": {"command": "git commit"}},
        monkeypatch,
    )
    assert rc == 0
    assert capsys.readouterr().out == ""


def test_deps_hook_self_heals_and_fingerprints_package_lock_json() -> None:
    deps = (HOOKS / "session_deps_cloud.sh").read_text()
    assert '"$_CI_PARITY_INSTALL" --check' in deps and "setsid" in deps
    assert "package-lock.json" in deps and "package-lock.yaml" not in deps
    setup = (HOOKS.parent / "web" / "setup.sh").read_text()
    assert "ops/ci_parity/install.py" in setup and "SessionStart retries" in setup


# --- per-worktree commit marker (CIP-LIFECYCLE) -------------------------------


def _g(repo: Path, *args: str) -> str:
    return subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name + "\n")
    _g(repo, "add", name)
    _g(repo, "commit", "-q", "-m", name)
    return _g(repo, "rev-parse", "HEAD")


@pytest.fixture
def two_worktrees(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """One repository, two worktrees at different HEADs, and a recorded detach."""
    post = _load("ci_parity_posttool")
    main = tmp_path / "main"
    main.mkdir()
    _g(main, "init", "-q", "-b", "main")
    _g(main, "remote", "add", "origin", "https://github.com/acme/widget.git")
    _commit(main, "one.txt")
    other = tmp_path / "other"
    _g(main, "worktree", "add", "-q", "-b", "side", str(other))
    _commit(other, "two.txt")
    cache = tmp_path / "cache"
    import manifest  # the hook put ops/ci_parity on sys.path  # noqa: PLC0415

    monkeypatch.setattr(manifest, "load", lambda *_a, **_k: type("M", (), {"cache_root": cache})())
    started: list[list[str]] = []
    monkeypatch.setattr(post, "_detach", lambda argv, _log: started.append(argv))
    monkeypatch.setattr(post, "_emit", lambda _text: None)
    return {"post": post, "main": main, "other": other, "cache": cache, "started": started}


def _bash(world: dict, where: Path) -> None:
    world["post"].on_bash({"cwd": str(where), "tool_input": {"command": "ls"}})


def test_alternating_worktrees_start_no_scan(two_worktrees: dict) -> None:
    w = two_worktrees
    for _ in range(3):
        _bash(w, w["main"])
        _bash(w, w["other"])
    assert w["started"] == []  # each worktree's first HEAD is a baseline, never a scan
    slug_dir = w["cache"] / "acme__widget"
    markers = sorted((slug_dir / "worktrees").glob("*/last-head"))
    assert len(markers) == 2
    assert not (slug_dir / "last-head").exists()


def test_a_commit_in_one_worktree_scans_once(two_worktrees: dict) -> None:
    w = two_worktrees
    _bash(w, w["main"])
    _bash(w, w["other"])
    head = _commit(w["main"], "three.txt")
    _bash(w, w["main"])
    for _ in range(3):
        _bash(w, w["other"])
        _bash(w, w["main"])
    assert [argv[argv.index("--commit") + 1] for argv in w["started"]] == [head]


def test_no_scan_when_receipts_for_the_head_exist(two_worktrees: dict) -> None:
    w = two_worktrees
    _bash(w, w["main"])
    head = _commit(w["main"], "three.txt")
    base = _g(w["main"], "rev-parse", "HEAD^")
    import run  # noqa: PLC0415

    receipts = run.receipt_dir(w["cache"] / "acme__widget", head, base)
    receipts.mkdir(parents=True)
    (receipts / "semgrep-l9.json").write_text("{}")
    _bash(w, w["main"])
    assert w["started"] == []
    marker = w["post"].worktree_marker(w["cache"] / "acme__widget", str(w["main"]))
    assert marker.read_text().strip() == head  # the HEAD still counts as seen
