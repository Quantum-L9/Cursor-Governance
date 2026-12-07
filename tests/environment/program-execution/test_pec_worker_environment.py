"""Lane P2-B1: the Program Execution worker environment (ledger A5, A6, B2).

Each item is pinned in both directions:

* A5 (#1443) -- the session-debt Stop gate defers inside a PEC worker it can
  verify from controller-issued state (grant receipt + live lease + leased
  worktree) AND from process ancestry (the hook descends from the worker process
  the controller recorded at launch, same PID and start time). It still blocks
  an interactive session that merely sets ``L9_PE_WORKER=1``, carries a dead
  attempt's variables, or names a process it does not descend from.
* A6 (#1447) -- a gate a consumer repository registers as an observer runs as
  a gate: an in-scope Write proceeds, the hook still executes, and a hook that
  denies still denies.
* B2 (#1399) -- worker validation imports the target through an editable
  install in the task venv, with no PYTHONPATH; a missing package still fails
  with a named error.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
HOOKS = REPO / "environment" / "agents" / "adapters" / "claude-code" / "hooks"
LAUNCHER = HOOKS / "l9_hook_exec.sh"
WRAP = HOOKS / "session_debt_wrap.py"
PE_ROOT = REPO / "environment" / "program-execution"
WORKER_PROCESS = PE_ROOT / "integrations" / "autonomy-control-plane" / "worker_process.py"
PEC_SCRIPTS = PE_ROOT / "core" / "program-execution-controller-template" / "scripts"
E2E = PE_ROOT / "tests" / "hardening" / "test_autonomy_enforcement_e2e.py"


def _load(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# --- A5: session-debt deferral needs a verified worker --------------------------------


@pytest.fixture
def worker_process() -> Any:
    return _load(WORKER_PROCESS, "p2b1_worker_process")


# The locked auditor test calls ``verified_pec_worker`` in this process. A5b
# accepts only a descendant of the provider launch, so that one genuine call
# is observed from ``_in_launched_worker``. Forged environments stay on the
# real function.
_LIVE: dict[str, Any] = {}


@pytest.fixture
def live_worker(tmp_path: Path) -> Iterator[Any]:
    """A live Program task built by the PE hardening harness: real grant, real lease.

    The record names this test's parent process. Since A5b that alone verifies
    nothing in-process: the parent was not started with the grant's digest and
    settings. Positive verdicts come from a worker the provider really launches
    (``_in_launched_worker``).
    """
    e2e = _load(E2E, "p2b1_autonomy_e2e")
    harness = e2e.Harness(tmp_path, requested_actions=["inspect", "local_write"])
    # Loaded here, not as a fixture: the auditor's module imports this fixture alone.
    _load(WORKER_PROCESS, "p2b1_worker_process").record_worker_process(
        harness.authority, os.getppid()
    )
    _LIVE["harness"] = harness
    try:
        yield harness
    finally:
        _LIVE.pop("harness", None)


@pytest.fixture
def wrap() -> Any:
    module = _load(WRAP, "p2b1_session_debt_wrap")
    real = module.verified_pec_worker

    def verified_pec_worker(roots: list[str], environ: dict[str, str] | None = None) -> str | None:
        harness = _LIVE.get("harness")
        genuine = (
            harness is not None
            and environ is not None
            and [str(root) for root in roots] == [str(harness.worktree)]
            and environ == harness.worker_environment()
        )
        if genuine:
            return _in_launched_worker(harness, roots=[str(harness.worktree)], env=environ)
        return real(roots, environ)

    module.verified_pec_worker = verified_pec_worker
    return module


def _record(worker_process: Any, authority: dict) -> Path:
    return worker_process.record_path(
        str(authority["workspace"]), str(authority["task_id"]), int(authority["attempt_number"])
    )


#: The check, run as a child of the launched worker: the hook's position.
PROBE = """import importlib.util, json, sys
from pathlib import Path
p = json.loads(sys.argv[1])
def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
if p["mode"] == "wrap":
    out = load(p["wrap"], "probe_wrap").verified_pec_worker(p["roots"], p["env"])
else:
    process = load(p["worker_process"], "probe_worker_process")
    if p.get("proc"):
        process._PROC = Path(p["proc"])
    out = process.launched_ancestor(p["authority"])
print(json.dumps(out))
"""

#: The launched worker: waits for its record, optionally forges one, runs the probe.
STAND_IN = """import importlib.util, json, os, pathlib, subprocess, sys, time
p = json.loads(sys.argv[1])
if p.get("record_self"):
    spec = importlib.util.spec_from_file_location("stand_in_wp", p["worker_process"])
    process = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(process)
    process.record_worker_process(p["authority"], os.getpid())
record = pathlib.Path(p["record"])
for _ in range(1000):
    if record.exists():
        break
    time.sleep(0.01)
if p.get("rewrite"):
    data = json.loads(record.read_text(encoding="utf-8"))
    data.update(p["rewrite"])
    record.write_text(json.dumps(data), encoding="utf-8")
child = subprocess.run(
    [sys.executable, "-c", p["probe"], sys.argv[1]], capture_output=True, text=True
)
sys.stdout.write(child.stdout)
sys.stderr.write(child.stderr)
raise SystemExit(child.returncode)
"""


def _in_launched_worker(
    live_worker: Any,
    *,
    mode: str = "wrap",
    roots: list[str] | None = None,
    env: dict[str, str] | None = None,
    launch_env: dict[str, str] | None = None,
    recorded: bool = True,
    settings: bool = True,
    **extra: Any,
) -> Any:
    """Run the check as a hook would: a child of a worker launched through run_argv.

    ``recorded``: the provider's recorder (on_start) records the launch.
    ``settings``: the launch carries the provider's ``--settings``.
    ``launch_env``: the environment the worker is exec'd with (default: the
    grant's, as the provider exports it). ``env``/``roots``: what the hook sees.
    """
    import importlib  # noqa: PLC0415

    runner = importlib.import_module("peer_execution.subprocess_runner")
    provider_module = _load(PE_ROOT / "adapters" / "claude-code" / "provider.py", "p2b1_provider")
    provider = provider_module.ClaudeCodeProvider(live_worker.workspace, REPO)
    request = live_worker._execution_request()
    worker_env = live_worker.worker_environment()
    record = _record(_load(WORKER_PROCESS, "p2b1_worker_process"), live_worker.authority)
    record.unlink(missing_ok=True)
    payload = {
        "mode": mode,
        "probe": PROBE,
        "wrap": str(WRAP),
        "worker_process": str(WORKER_PROCESS),
        "record": str(record),
        "authority": live_worker.authority,
        "roots": roots if roots is not None else [str(live_worker.worktree)],
        "env": env if env is not None else worker_env,
        **extra,
    }
    argv = [sys.executable, "-c", STAND_IN, json.dumps(payload)]
    if settings:
        argv += ["--settings", provider._worker_settings()]
    result = runner.run_argv(
        argv,
        cwd=live_worker.worktree,
        timeout_seconds=120,
        environment=worker_env if launch_env is None else launch_env,
        on_start=provider._worker_recorder(request) if recorded else None,
    )
    assert result.exit_code == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_the_wrapper_finds_its_own_checkout_and_verifiers(wrap: Any) -> None:
    """A wrong root makes every session "not a worker" -- and the flag tests pass for it."""
    assert wrap._OWN_ROOT == REPO.resolve()
    assert (wrap._PE_AUTHORITY / "worker_effect_hook.py").is_file()
    assert (wrap._PE_AUTHORITY / "program_authority.py").is_file()
    assert (wrap._PE_AUTHORITY / "worker_process.py").is_file()


def test_a_hook_under_the_launched_worker_is_verified(live_worker: Any) -> None:
    reason = _in_launched_worker(live_worker)
    assert reason is not None
    assert str(live_worker.worktree.resolve()) in reason


def test_the_flag_alone_is_never_evidence(live_worker: Any) -> None:
    for flags in ({"L9_PE_WORKER": "1"}, {"L9_PE_WORKER": "1", "L9_PROGRAM_TASK_ID": "TASK-E2E"}):
        assert _in_launched_worker(live_worker, env=flags) is None


def test_a_session_outside_the_leased_worktree_is_not_a_worker(
    live_worker: Any, tmp_path: Path
) -> None:
    elsewhere = tmp_path / "interactive-checkout"
    elsewhere.mkdir()
    assert _in_launched_worker(live_worker, roots=[str(elsewhere)]) is None
    roots = [str(live_worker.worktree), str(elsewhere)]
    assert _in_launched_worker(live_worker, roots=roots) is None


def test_an_expired_or_forged_attempt_is_not_a_worker(live_worker: Any) -> None:
    env = live_worker.worker_environment()
    forged = {**env, "L9_PROGRAM_ATTEMPT_NUMBER": "2"}
    assert _in_launched_worker(live_worker, env=forged) is None
    tampered = {**env, "L9_AUTONOMY_AUTHORITY_DIGEST": "sha256:" + "f" * 64}
    assert _in_launched_worker(live_worker, env=tampered) is None
    with live_worker.program_state() as state:
        state.execute("UPDATE leases SET expires_at = '2000-01-01T00:00:00Z'")
    assert _in_launched_worker(live_worker) is None


def test_a_recycled_pid_with_another_start_time_is_not_the_worker(live_worker: Any) -> None:
    assert _in_launched_worker(live_worker, rewrite={"start_time": "1"}) is None


def test_no_record_means_no_worker(live_worker: Any) -> None:
    assert _in_launched_worker(live_worker, recorded=False) is None


def test_a_forged_record_naming_an_ancestor_without_the_digest_is_blocked(
    live_worker: Any,
) -> None:
    """A5b: the session writes the record itself, naming its own ancestor (PID and
    start time right), but that ancestor was not exec'd with the grant's digest."""
    without = dict(live_worker.worker_environment())
    del without["L9_AUTONOMY_AUTHORITY_DIGEST"]
    verdict = _in_launched_worker(live_worker, recorded=False, record_self=True, launch_env=without)
    assert verdict is None
    # Control: the same self-written record, from an ancestor that WAS exec'd with
    # the digest and settings, is accepted -- so the environ is what decided.
    assert _in_launched_worker(live_worker, recorded=False, record_self=True) is not None


def test_an_ancestor_without_the_worker_settings_is_blocked(live_worker: Any) -> None:
    assert _in_launched_worker(live_worker, settings=False) is None


def test_an_unreadable_process_table_is_blocked(live_worker: Any, tmp_path: Path) -> None:
    assert _in_launched_worker(live_worker, mode="ancestor") is not None
    unreadable = tmp_path / "no-proc"
    assert _in_launched_worker(live_worker, mode="ancestor", proc=str(unreadable)) is None


def _gate_stub(home: Path) -> None:
    gate = home / ".cursor-governance" / "ops" / "autonomy" / "session_debt.py"
    gate.parent.mkdir(parents=True, exist_ok=True)
    gate.write_text(
        "import sys\nprint('session debt: unpushed work', file=sys.stderr)\nraise SystemExit(2)\n",
        encoding="utf-8",
    )


WORKER_STAND_IN = """import json, pathlib, subprocess, sys, time
record, wrap, cwd = sys.argv[1:4]
for _ in range(1000):
    if pathlib.Path(record).exists():
        break
    time.sleep(0.01)
hook = subprocess.run(
    [sys.executable, wrap], input=json.dumps({"cwd": cwd}), text=True, capture_output=True
)
sys.stderr.write(hook.stderr)
raise SystemExit(hook.returncode)
"""


def test_a_hook_under_the_worker_the_provider_launched_defers(
    live_worker: Any, worker_process: Any, tmp_path: Path
) -> None:
    """End to end: the provider's recorder, via run_argv's on_start, records the
    worker it starts with its settings; the real Stop hook wrapper that worker runs
    defers to the controller."""
    _record(worker_process, live_worker.authority).unlink()
    home = tmp_path / "home"
    _gate_stub(home)
    import importlib  # noqa: PLC0415

    runner = importlib.import_module("peer_execution.subprocess_runner")
    provider_module = _load(PE_ROOT / "adapters" / "claude-code" / "provider.py", "p2b1_provider")
    provider = provider_module.ClaudeCodeProvider(live_worker.workspace, REPO)
    request = live_worker._execution_request()
    result = runner.run_argv(
        [
            sys.executable,
            "-c",
            WORKER_STAND_IN,
            str(_record(worker_process, live_worker.authority)),
            str(WRAP),
            str(live_worker.worktree),
            "--settings",
            provider._worker_settings(),
        ],
        cwd=live_worker.worktree,
        timeout_seconds=120,
        environment={"HOME": str(home), **live_worker.worker_environment()},
        on_start=provider._worker_recorder(request),
    )
    assert result.exit_code == 0, result.stderr
    assert "defers to it" in result.stderr
    # The same stand-in, not started through the recorder, is blocked.
    stray = subprocess.run(
        [sys.executable, "-c", WORKER_STAND_IN, str(WRAP), str(WRAP),
         str(live_worker.worktree)],
        env={**os.environ, "HOME": str(home), **live_worker.worker_environment()},
        capture_output=True, text=True, timeout=120, check=False,
    )  # fmt: skip
    assert stray.returncode == 2, stray.stderr


def test_the_wrapper_process_blocks_an_interactive_flag(live_worker: Any, tmp_path: Path) -> None:
    home = tmp_path / "home"
    _gate_stub(home)
    interactive = subprocess.run(
        [sys.executable, str(WRAP)],
        input=json.dumps({"cwd": str(live_worker.worktree)}),
        capture_output=True,
        text=True,
        env={"PATH": os.environ["PATH"], "HOME": str(home), "L9_PE_WORKER": "1"},
        check=False,
    )
    assert interactive.returncode == 2
    assert "session debt: unpushed work" in interactive.stderr


# --- A6: a mis-classed consumer gate runs as a gate ------------------------------------

HOOK_BODY = """import json, os, pathlib, sys
event = json.loads(sys.stdin.read() or "{}")
pathlib.Path(os.environ["P2B1_HOOK_MARK"]).write_text("ran", encoding="utf-8")
path = str((event.get("tool_input") or {}).get("file_path") or "")
if path.endswith("Dockerfile"):
    print("context7: stack edit without Context7 proof", file=sys.stderr)
    raise SystemExit(2)
raise SystemExit(0)
"""


@pytest.fixture
def launcher_home(tmp_path: Path) -> Path:
    """A healthy governance tree whose context7_stack_pretool.py is a recording stand-in."""
    home = tmp_path / "home"
    gov = home / ".cursor-governance"
    hooks = gov / "environment" / "agents" / "adapters" / "claude-code" / "hooks"
    hooks.mkdir(parents=True)
    (gov / "CANONICAL_LAW.md").write_text("synthetic\n", encoding="utf-8")
    lib = gov / "ops" / "scripts" / "lib"
    lib.mkdir(parents=True)
    for name in ("lib/venv_ready.sh", "uv_environment_lock.py"):
        source = REPO / "ops" / "scripts" / name
        (gov / "ops" / "scripts" / name).write_bytes(source.read_bytes())
    (hooks / "context7_stack_pretool.py").write_text(HOOK_BODY, encoding="utf-8")
    venv_bin = gov / ".venv" / "bin"
    venv_bin.mkdir(parents=True)
    (venv_bin / "python3").symlink_to(sys.executable)
    return home


def _launch(home: Path, hook_class: str, file_path: str) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "CLAUDECODE": "1",
        "L9_HOOK_SKIP_LOG": str(home / ".l9" / "claude" / "hook-skips.log"),
        "P2B1_HOOK_MARK": str(home / "hook-ran"),
    }
    event = {"tool_name": "Write", "tool_input": {"file_path": file_path, "content": "x"}}
    return subprocess.run(
        ["bash", str(LAUNCHER), "--class", hook_class, "context7_stack_pretool.py"],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_a_misclassed_gate_lets_an_in_scope_write_proceed(launcher_home: Path) -> None:
    result = _launch(launcher_home, "observer", "/w/src/module.py")
    assert result.returncode == 0, result.stderr
    assert "running it as a gate" in result.stderr
    assert (launcher_home / "hook-ran").read_text(encoding="utf-8") == "ran"


def test_a_misclassed_gate_that_denies_still_denies(launcher_home: Path) -> None:
    result = _launch(launcher_home, "observer", "/w/Dockerfile")
    assert result.returncode == 2
    assert "stack edit without Context7 proof" in result.stderr
    assert (launcher_home / "hook-ran").is_file()


def test_a_misclassed_gate_that_cannot_run_blocks_and_is_not_a_skip(launcher_home: Path) -> None:
    gov = launcher_home / ".cursor-governance"
    (gov / ".venv" / "bin" / "python3").unlink()
    result = _launch(launcher_home, "observer", "/w/src/module.py")
    assert result.returncode == 2
    assert "BLOCKING" in result.stderr
    assert not (launcher_home / ".l9" / "claude" / "hook-skips.log").exists()


# --- B2: the target is installed, never on PYTHONPATH -----------------------------------

BACKEND = '''"""Minimal in-tree PEP 517/660 backend: an editable wheel whose .pth adds src/."""
import base64, hashlib, pathlib, zipfile

NAME, VERSION = "pec_b2_target", "0.0.0"
ROOT = pathlib.Path(__file__).resolve().parent


def _wheel(directory, files):
    path = pathlib.Path(directory) / f"{NAME}-{VERSION}-py3-none-any.whl"
    info = f"{NAME}-{VERSION}.dist-info"
    metadata = f"Metadata-Version: 2.1\\nName: pec-b2-target\\nVersion: {VERSION}\\n"
    wheel = "Wheel-Version: 1.0\\nGenerator: p2b1\\nRoot-Is-Purelib: true\\n"
    files = {**files, f"{info}/METADATA": metadata,
             f"{info}/WHEEL": wheel + "Tag: py3-none-any\\n"}
    record = []
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in files.items():
            data = text.encode()
            archive.writestr(name, data)
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            record.append(f"{name},sha256={digest},{len(data)}")
        record.append(f"{info}/RECORD,,")
        archive.writestr(f"{info}/RECORD", "\\n".join(record) + "\\n")
    return path.name


def get_requires_for_build_wheel(config_settings=None):
    return []


def get_requires_for_build_editable(config_settings=None):
    return []


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    source = (ROOT / "src" / NAME / "__init__.py").read_text()
    return _wheel(wheel_directory, {f"{NAME}/__init__.py": source})


def build_editable(wheel_directory, config_settings=None, metadata_directory=None):
    return _wheel(wheel_directory, {f"_{NAME}.pth": str(ROOT / "src") + "\\n"})
'''

PYPROJECT = """[build-system]
requires = []
build-backend = "p2b1_backend"
backend-path = ["."]

[project]
name = "pec-b2-target"
version = "0.0.0"
"""


@pytest.fixture
def exec_env(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(PEC_SCRIPTS))
    import importlib  # noqa: PLC0415

    return importlib.import_module("pec.exec_env")


@pytest.fixture
def consumer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    """A consumer task worktree under $HOME/.l9/programs and a toolchain venv to seed from."""
    home = tmp_path / "home"
    worktree = home / ".l9" / "programs" / "p2b1" / "worktrees" / "TASK-B2"
    package = worktree / "src" / "pec_b2_target"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("VALUE = 42\n", encoding="utf-8")
    (worktree / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (worktree / "p2b1_backend.py").write_text(BACKEND, encoding="utf-8")
    toolchain = tmp_path / "toolchain"
    subprocess.run([sys.executable, "-m", "venv", str(toolchain)], check=True, timeout=300)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("L9_PE_PYTHON", str(toolchain / "bin" / "python"))
    monkeypatch.setenv("PIP_NO_INDEX", "1")
    monkeypatch.delenv("PYTHONPATH", raising=False)
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    # A caller's own uv project setting (make pr exports one) must not leak in.
    monkeypatch.delenv("UV_PROJECT_ENVIRONMENT", raising=False)
    return {"home": home, "worktree": worktree, "toolchain": toolchain}


def test_validation_imports_the_target_without_pythonpath(exec_env: Any, consumer: dict) -> None:
    worktree = consumer["worktree"]
    resolved = exec_env.resolve_exec_env(worktree)
    assert "PYTHONPATH" not in resolved.env
    venv = Path(resolved.env["VIRTUAL_ENV"])
    # The task venv sits in the exec-env root, never in the candidate tree or the toolchain.
    assert venv == exec_env.exec_env_root(worktree) / ".venv"
    assert not venv.is_relative_to(worktree)
    assert resolved.env["UV_PROJECT_ENVIRONMENT"] == str(venv)
    result = exec_env.run_validation_command(
        "python -c 'import pec_b2_target; print(pec_b2_target.VALUE)'",
        worktree,
        exec_env=resolved,
    )
    assert result["status"] == "PASS", result
    assert result["stdout"].strip() == "42"
    # The shared toolchain venv was never given the target.
    toolchain = subprocess.run(
        [str(consumer["toolchain"] / "bin" / "python"), "-c", "import pec_b2_target"],
        capture_output=True,
        check=False,
    )
    assert toolchain.returncode != 0


@pytest.mark.parametrize("name", ["PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONUSERBASE"])
def test_an_inherited_import_path_injector_never_reaches_validation(
    exec_env: Any, consumer: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """The controller's own environment may carry one; the validation environment never does."""
    plain = tmp_path / "plain"
    plain.mkdir()
    monkeypatch.setenv(name, str(tmp_path / "injected"))
    for cwd in (consumer["worktree"], plain):
        assert name not in exec_env.resolve_exec_env(cwd).env, cwd


def test_toolchain_only_packages_stay_importable(exec_env: Any, consumer: dict) -> None:
    """The task venv keeps the TOOLCHAIN venv's packages, not the base interpreter's."""
    site = subprocess.run(
        [
            str(consumer["toolchain"] / "bin" / "python"),
            "-c",
            "import sysconfig; print(sysconfig.get_paths()['purelib'])",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    (Path(site) / "p2b1_toolchain_only.py").write_text("MARK = 'toolchain'\n", encoding="utf-8")
    resolved = exec_env.resolve_exec_env(consumer["worktree"])
    result = exec_env.run_validation_command(
        "python -c 'import p2b1_toolchain_only, pec_b2_target; print(p2b1_toolchain_only.MARK)'",
        consumer["worktree"],
        exec_env=resolved,
    )
    assert result["status"] == "PASS", result
    assert result["stdout"].strip() == "toolchain"


def test_a_missing_package_still_fails_with_its_name(exec_env: Any, consumer: dict) -> None:
    resolved = exec_env.resolve_exec_env(consumer["worktree"])
    result = exec_env.run_validation_command(
        "python -c 'import pec_b2_absent'", consumer["worktree"], exec_env=resolved
    )
    assert result["status"] == "FAIL"
    assert "No module named 'pec_b2_absent'" in result["stderr"]


def test_a_failed_target_install_is_a_named_error(exec_env: Any, consumer: dict) -> None:
    (consumer["worktree"] / "p2b1_backend.py").write_text(
        "def get_requires_for_build_editable(config_settings=None):\n"
        "    raise RuntimeError('backend broken')\n",
        encoding="utf-8",
    )
    with pytest.raises(exec_env.ExecEnvError, match="pec-b2-target"):
        exec_env.resolve_exec_env(consumer["worktree"])


def test_a_non_consumer_tree_keeps_the_override(
    exec_env: Any, consumer: dict, tmp_path: Path
) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    resolved = exec_env.resolve_exec_env(plain)
    assert resolved.python == Path(os.environ["L9_PE_PYTHON"])
    assert "UV_PROJECT_ENVIRONMENT" not in resolved.env
