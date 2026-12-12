"""FAIL receipt parser, refuse message, and afterShellExecution payload."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
HELPER = ROOT / "ops" / "scripts" / "pr_gate_failure.py"
HOOK = ROOT / "ops" / "hooks" / "pr_gate_failure_shell.sh"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("pr_gate_failure", HELPER)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {HELPER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mod = _load()


def test_parse_dirty_paths_and_generated_heal_class() -> None:
    log = "\n".join(
        [
            "=== generated heal (serialized writer) ===",
            "WROTE:",
            "  ops/generated/skill-registry.json",
            "GENERATED_NEW_DIRTY:",
            "  ops/generated/skill-registry.json",
            "  environment/agents/adapters/claude-code/generated/skill-registry.json",
            "WARN: generated/scratch artifacts changed during generated-heal",
        ]
    )
    assert mod.parse_dirty_paths(log) == [
        "ops/generated/skill-registry.json",
        "environment/agents/adapters/claude-code/generated/skill-registry.json",
    ]
    assert (
        mod.classify_failure(
            nodes=[], hooks=[], dirty_paths=mod.parse_dirty_paths(log), log_text=log
        )
        == "generated_heal"
    )
    header_only = "=== generated heal (serialized writer) ===\nOK: skip generated heal"
    assert (
        mod.classify_failure(nodes=[], hooks=[], dirty_paths=[], log_text=header_only) == "unknown"
    )
    fail_line = "FAIL: generated heal exited 1"
    assert (
        mod.classify_failure(nodes=[], hooks=[], dirty_paths=[], log_text=fail_line)
        == "generated_heal"
    )


def test_refuse_names_generated_heal_not_pytest(tmp_path: Path) -> None:
    path = tmp_path / "gate-failure.json"
    digest = "abc 123 origin/main"
    path.write_text(
        json.dumps(
            {
                "schema": "l9.pr_gate_failure.v2",
                "paths_digest": "abc",
                "content_digest": "123",
                "pr_base": "origin/main",
                "failed_nodes": [],
                "failed_hooks": [],
                "dirty_paths": ["ops/generated/skill-registry.json"],
                "failure_class": "generated_heal",
                "recheck_command": "",
                "message": "STOP LOOPING: commit companions",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        ["python3", str(HELPER), "refuse", str(path), digest],
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert "generated:ops/generated/skill-registry.json" in proc.stdout
    assert "no named pytest nodes" not in proc.stdout


def test_write_classifies_source_dirty_after_heal(tmp_path: Path) -> None:
    log = tmp_path / "last-gate.log"
    log.write_text(
        "=== generated heal (serialized writer) ===\n"
        "NON_GENERATED_NEW_DIRTY:\n"
        "  tests/ops/scripts/test_pr_lifecycle.py\n"
        "FAIL: non-generated tracked files dirty after generated heal\n",
        encoding="utf-8",
    )
    receipt = tmp_path / "gate-failure.json"
    proc = subprocess.run(
        [
            "python3",
            str(HELPER),
            "write",
            str(receipt),
            "abc 123 origin/main",
            "--log",
            str(log),
            "--head-sha",
            "deadbeef",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    doc = json.loads(receipt.read_text(encoding="utf-8"))
    assert doc["failure_class"] == "source_dirty"
    assert doc["dirty_paths"] == ["tests/ops/scripts/test_pr_lifecycle.py"]
    refuse = subprocess.run(
        [
            "python3",
            str(HELPER),
            "refuse",
            str(receipt),
            "abc 123 origin/main",
            "--head-sha",
            "deadbeef",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert refuse.returncode == 2
    assert "path:tests/ops/scripts/test_pr_lifecycle.py" in refuse.stdout
    assert "no named pytest nodes" not in refuse.stdout
    assert "do not re-run pytest" not in refuse.stdout


def test_write_classifies_heal_log(tmp_path: Path) -> None:
    log = tmp_path / "last-gate.log"
    log.write_text(
        "=== generated heal (serialized writer) ===\n"
        "GENERATED_NEW_DIRTY:\n"
        "  ops/generated/skill-registry.json\n",
        encoding="utf-8",
    )
    receipt = tmp_path / "gate-failure.json"
    proc = subprocess.run(
        [
            "python3",
            str(HELPER),
            "write",
            str(receipt),
            "abc 123 origin/main",
            "--log",
            str(log),
            "--head-sha",
            "deadbeef",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    doc = json.loads(receipt.read_text(encoding="utf-8"))
    assert doc["failure_class"] == "generated_heal"
    assert doc["dirty_paths"] == ["ops/generated/skill-registry.json"]
    assert doc["failed_nodes"] == []
    assert doc["failed_hooks"] == []


def test_parse_failed_nodes_and_hooks() -> None:
    log = "\n".join(
        [
            "FAILED tests/test_run_campaign.py::T::test_until_activate_from_memo",
            "FAILED tests/test_validate.py::T::test_repository_promotion_is_valid",
            "- hook id: ruff-format",
            "- files were modified by this hook",
            "- hook id: ruff",
            "- exit code: 1",
        ]
    )
    nodes = mod.parse_failed_nodes(log)
    assert nodes[0].endswith("test_until_activate_from_memo")
    assert nodes[1].endswith("test_repository_promotion_is_valid")
    assert mod.parse_failed_hooks(log) == ["ruff"]


def test_refuse_prints_stop_looping(tmp_path: Path) -> None:
    path = tmp_path / "gate-failure.json"
    digest = "abc 123 origin/main"
    path.write_text(
        json.dumps(
            {
                "schema": "l9.pr_gate_failure.v2",
                "paths_digest": "abc",
                "content_digest": "123",
                "pr_base": "origin/main",
                "failed_nodes": ["tests/x.py::test_x"],
                "failed_hooks": [],
                "recheck_command": ".venv/bin/pytest tests/x.py::test_x",
                "message": "STOP LOOPING",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        ["python3", str(HELPER), "refuse", str(path), digest],
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert "STOP LOOPING" in proc.stdout
    assert "tests/x.py::test_x" in proc.stdout
    assert ".venv/bin/pytest tests/x.py::test_x" in proc.stdout


def test_refuse_miss_is_zero(tmp_path: Path) -> None:
    path = tmp_path / "gate-failure.json"
    path.write_text(
        json.dumps(
            {
                "schema": "l9.pr_gate_failure.v2",
                "paths_digest": "abc",
                "content_digest": "123",
                "pr_base": "origin/main",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        ["python3", str(HELPER), "refuse", str(path), "abc 999 origin/main"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
    assert proc.stdout == ""


def test_after_shell_emits_stop_looping(tmp_path: Path) -> None:
    receipt = tmp_path / ".l9" / "pr" / "gate-failure.json"
    receipt.parent.mkdir(parents=True)
    receipt.write_text(
        json.dumps(
            {
                "schema": "l9.pr_gate_failure.v2",
                "paths_digest": "h",
                "content_digest": "d",
                "pr_base": "origin/main",
                "failed_nodes": ["tests/x.py::test_x"],
                "failed_hooks": [],
                "recheck_command": ".venv/bin/pytest tests/x.py::test_x",
                "message": "STOP LOOPING",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    payload = json.dumps(
        {
            "command": "PR_REMEDIATE=0 make -C /tmp/gov pr WS=/tmp/ws",
            "cwd": str(tmp_path),
            "exitCode": 1,
        }
    )
    proc = subprocess.run(
        ["python3", str(HELPER), "after-shell"],
        check=False,
        capture_output=True,
        text=True,
        input=payload,
    )
    assert proc.returncode == 0, proc.stderr
    doc = json.loads(proc.stdout)
    assert "STOP LOOPING" in doc["additional_context"]
    assert "STOP LOOPING" in doc["agent_message"]
    assert "tests/x.py::test_x" in doc["additional_context"]
    assert "do not AwaitShell another make pr" in doc["agent_message"]


def test_after_shell_fail_open_without_receipt(tmp_path: Path) -> None:
    payload = json.dumps({"command": "make pr", "cwd": str(tmp_path), "exitCode": 1})
    proc = subprocess.run(
        ["python3", str(HELPER), "after-shell"],
        check=False,
        capture_output=True,
        text=True,
        input=payload,
    )
    assert proc.returncode == 0
    assert json.loads(proc.stdout) == {}


def test_hook_script_fail_open_without_receipt(tmp_path: Path) -> None:
    payload = json.dumps({"command": "make pr", "cwd": str(tmp_path), "exitCode": 2})
    proc = subprocess.run(
        ["bash", str(HOOK)],
        check=False,
        capture_output=True,
        text=True,
        input=payload,
    )
    assert proc.returncode == 0
    assert json.loads(proc.stdout) == {}


def _receipt(path: Path, *, head_sha: str | None) -> str:
    """A FAIL receipt naming a hook rewrite, as run_pr_gate.sh writes one."""

    doc = {
        "schema": "l9.pr_gate_failure.v2",
        "paths_digest": "abc",
        "content_digest": "123",
        "pr_base": "origin/main",
        "failed_nodes": [],
        "failed_hooks": ["end-of-file-fixer"],
        "recheck_command": "",
        "message": "STOP LOOPING",
    }
    if head_sha is not None:
        doc["head_sha"] = head_sha
    path.write_text(json.dumps(doc) + "\n", encoding="utf-8")
    return "abc 123 origin/main"


def _refuse(path: Path, digest: str, *, head_sha: str | None) -> subprocess.CompletedProcess[str]:
    argv = ["python3", str(HELPER), "refuse", str(path), digest]
    if head_sha is not None:
        argv += ["--head-sha", head_sha]
    return subprocess.run(argv, check=False, capture_output=True, text=True)


def test_refuse_still_blocks_when_head_is_unchanged(tmp_path: Path) -> None:
    """The loop-breaker must keep refusing a genuinely unchanged tree."""

    path = tmp_path / "gate-failure.json"
    digest = _receipt(path, head_sha="deadbeef")
    proc = _refuse(path, digest, head_sha="deadbeef")
    assert proc.returncode == 2
    assert "STOP LOOPING" in proc.stdout


def test_committing_a_hook_rewrite_releases_the_loop_breaker(tmp_path: Path) -> None:
    """Regression: the gate's own instruction must be reachable.

    A pre-commit hook rewrites a tracked file *before* the receipt is written,
    so the receipt already holds the rewritten bytes. The gate then says
    "commit the rewrite, then re-run". Committing moves HEAD but leaves the
    working tree byte-identical, so the content digest still matches. Without a
    recorded head sha the loop-breaker refused that instructed re-run forever,
    and the only escape was deleting the receipt by hand.
    """

    path = tmp_path / "gate-failure.json"
    digest = _receipt(path, head_sha="head-before-commit")
    proc = _refuse(path, digest, head_sha="head-after-commit")
    assert proc.returncode == 0, "committing the rewrite must release the loop-breaker"
    assert "STOP LOOPING" not in proc.stdout


def test_legacy_receipt_without_head_sha_keeps_digest_only_behavior(tmp_path: Path) -> None:
    """A receipt from before this change must be no weaker than it was."""

    path = tmp_path / "gate-failure.json"
    digest = _receipt(path, head_sha=None)
    assert _refuse(path, digest, head_sha="any-head").returncode == 2
    assert _refuse(path, digest, head_sha=None).returncode == 2


def test_content_change_still_releases_regardless_of_head(tmp_path: Path) -> None:
    path = tmp_path / "gate-failure.json"
    _receipt(path, head_sha="same-head")
    proc = _refuse(path, "different 456 origin/main", head_sha="same-head")
    assert proc.returncode == 0


_COMMITTED_THEN_OVERLAP = "\n".join(
    [
        "NON_GENERATED_NEW_DIRTY:",
        "  src/l9_semantic_compiler/cli.py",
        "  src/l9_semantic_compiler/io.py",
        "OK: committed 2 writer-rewrite path(s) — continuing this make pr",
        "BLOCK: PR overlap (non-generated files)",
        "FAIL: early overlap blocked publish (PR_OVERLAP=block)",
    ]
)


def test_dirt_the_gate_already_committed_is_not_source_dirty() -> None:
    """#734 defect 2: a later writer-rewrite commit line clears earlier dirt."""
    log = _COMMITTED_THEN_OVERLAP
    dirty = mod.parse_dirty_paths(log)
    assert dirty == []
    cls = mod.classify_failure(nodes=[], hooks=[], dirty_paths=dirty, log_text=log)
    assert cls != "source_dirty"


def test_dirt_after_the_writer_commit_is_still_source_dirty() -> None:
    log = _COMMITTED_THEN_OVERLAP + "\nNON_GENERATED_NEW_DIRTY:\n  src/late.py\n"
    dirty = mod.parse_dirty_paths(log)
    assert dirty == ["src/late.py"]
    cls = mod.classify_failure(nodes=[], hooks=[], dirty_paths=dirty, log_text=log)
    assert cls == "source_dirty"


# --- CIR-L9: real outcomes only, and no latch for an interrupted run ---------------------

#: What Core's passing tests print about the nested runs they exercise (CIR-L8 gate
#: logs, Night Two): node-id-shaped text and runner summaries, none a failure of
#: the run being gated.
_FIXTURE_TEXT = "\n".join(
    [
        "FAILED tests/test_x.py::test_y - assert 1 == 2",
        "FAILED tests/slow/test_slow.py::test_value_is_one 2",
        "FAILED test_suite.py::test_fails - assert False",
        "ERROR test_suite.py::test_errors",
        "FAILED (errors=1)",
        "FAILED (failures=3, errors=2, skipped=1, expected failures=1, unexpected successes=1)",
        "FAIL: test_one (tests.test_a.ATests.test_one)",
        "FAIL: test_subtests (tests.test_shapes.Shapes.test_subtests) (value=1)",
    ]
)


def _core_like_workspace(tmp_path: Path) -> Path:
    ws = tmp_path / "ws"
    (ws / "tests" / "release_engine").mkdir(parents=True)
    (ws / "tests" / "release_engine" / "test_build_phases.py").write_text("", encoding="utf-8")
    (ws / "tests" / "tools").mkdir(parents=True)
    (ws / "tests" / "tools" / "test_nightly_sink.py").write_text("", encoding="utf-8")
    return ws


def test_runner_summary_text_is_never_a_node() -> None:
    nodes = mod.parse_failed_nodes(
        "FAILED (errors=1)\nFAILED (failures=3,\nFAILED tests/x.py::test_x - boom\n"
    )
    assert nodes == ["tests/x.py::test_x"]


def test_fixture_text_a_passing_test_prints_is_not_a_failure(tmp_path: Path) -> None:
    ws = _core_like_workspace(tmp_path)
    assert mod.parse_failed_nodes(_FIXTURE_TEXT, ws) == []


def test_real_pytest_and_unittest_failures_are_the_nodes(tmp_path: Path) -> None:
    ws = _core_like_workspace(tmp_path)
    log = "\n".join(
        [
            _FIXTURE_TEXT,
            "ERROR: test_each_phase_is_its_own_make_invocation_in_order "
            "(tests.release_engine.test_build_phases.SeparatePhaseInvocationTests."
            "test_each_phase_is_its_own_make_invocation_in_order)",
            "FAIL: test_a_failing_phase_stops_later_phases_and_refuses "
            "(tests.release_engine.test_build_phases.SeparatePhaseInvocationTests."
            "test_a_failing_phase_stops_later_phases_and_refuses) (failing='check')",
            "FAIL: test_old_style (tests.tools.test_nightly_sink.WorkflowTests)",
            "FAILED tests/tools/test_nightly_sink.py::WorkflowTests::test_bandit - assert 0 == 2",
        ]
    )
    assert mod.parse_failed_nodes(log, ws) == [
        "tests/tools/test_nightly_sink.py::WorkflowTests::test_bandit",
        "tests/release_engine/test_build_phases.py::SeparatePhaseInvocationTests::"
        "test_each_phase_is_its_own_make_invocation_in_order",
        "tests/release_engine/test_build_phases.py::SeparatePhaseInvocationTests::"
        "test_a_failing_phase_stops_later_phases_and_refuses",
        "tests/tools/test_nightly_sink.py::WorkflowTests::test_old_style",
    ]


def test_the_nodes_command_prints_real_nodes_only(tmp_path: Path) -> None:
    ws = _core_like_workspace(tmp_path)
    log = tmp_path / "phase.log"
    log.write_text(
        _FIXTURE_TEXT + "\nFAILED tests/tools/test_nightly_sink.py::T::test_z - x\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        ["python3", str(HELPER), "nodes", str(log), "--workspace", str(ws)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines() == ["tests/tools/test_nightly_sink.py::T::test_z"]


GATE = ROOT / "ops" / "scripts" / "run_pr_gate.sh"


def _exit_path_script(tmp_path: Path, ws: Path, ending: str) -> str:
    """The gate's own latch block, exit trap and signal traps, then ``ending``."""
    text = GATE.read_text(encoding="utf-8")
    latch = text[text.index("# >>> gate-receipt-latch") : text.index("# <<< gate-receipt-latch")]
    start = text.index("_gate_on_exit() {")
    stop = text.index("exit 141' PIPE", start) + len("exit 141' PIPE")
    return "\n".join(
        [
            "set -euo pipefail",
            f'WS="{ws}"',
            f'_GATE_FAILURE_PY="{HELPER}"',
            f'_GATE_FAILURE="{tmp_path}/gate-failure.json"',
            f'_GATE_LOG="{tmp_path}/last-gate.log"',
            f'GOV_ROOT="{ROOT}"',
            "_gate_state_digest() { echo 'paths content origin/main'; }",
            "_gate_head_sha() { echo 0123456789abcdef0123456789abcdef01234567; }",
            "_write_gate_timing() { :; }",
            "repo_write_lock_release() { echo lock-released >&2; }",
            latch,
            text[start:stop],
            "_gate_failed=1",
            ending,
        ]
    )


def _default_child_signals() -> None:
    """A parent that ignores SIGINT leaves bash unable to trap it.

    The gate's pytest child can inherit that disposition, so the interruption
    case would exit 0 and latch a receipt. Restore the default before bash starts.
    """
    import signal

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGPIPE, signal.SIGHUP):
        signal.signal(sig, signal.SIG_DFL)


def _run_exit_path(tmp_path: Path, ending: str) -> subprocess.CompletedProcess[str]:
    ws = _core_like_workspace(tmp_path)
    (tmp_path / "last-gate.log").write_text(
        _FIXTURE_TEXT + "\nFAILED tests/tools/test_nightly_sink.py::WorkflowTests::test_bandit\n",
        encoding="utf-8",
    )
    return subprocess.run(
        ["bash", "-c", _exit_path_script(tmp_path, ws, ending)],
        check=False,
        capture_output=True,
        text=True,
        preexec_fn=_default_child_signals,
    )


def _latched(tmp_path: Path) -> int:
    return subprocess.run(
        [
            "python3",
            str(HELPER),
            "refuse",
            str(tmp_path / "gate-failure.json"),
            "paths content origin/main",
            "--head-sha",
            "0123456789abcdef0123456789abcdef01234567",
        ],
        check=False,
        capture_output=True,
        text=True,
    ).returncode


@pytest.mark.parametrize(
    ("ending", "code"),
    [("kill -PIPE $$", 141), ("kill -TERM $$", 143), ("kill -INT $$", 130), ("exit 141", 141)],
    ids=["sigpipe", "sigterm", "sigint", "exit-141"],
)
def test_a_run_ended_by_a_signal_writes_no_receipt(tmp_path: Path, ending: str, code: int) -> None:
    """CIR-L9: CIR-L8's `make pr | head` run was killed by SIGPIPE and latched a receipt."""
    proc = _run_exit_path(tmp_path, ending)
    assert proc.returncode == code, proc.stdout + proc.stderr
    assert not (tmp_path / "gate-failure.json").exists()
    assert "interrupted" in proc.stderr
    assert "lock-released" in proc.stderr  # cleanup still ran
    assert _latched(tmp_path) == 0  # the next make pr evaluates the tree again


def test_a_genuinely_red_tree_still_latches_its_real_node(tmp_path: Path) -> None:
    """The gate is not weakened: a red run still latches, naming only the real node."""
    proc = _run_exit_path(tmp_path, "exit 1")
    assert proc.returncode == 1, proc.stdout + proc.stderr
    doc = json.loads((tmp_path / "gate-failure.json").read_text(encoding="utf-8"))
    assert doc["failed_nodes"] == ["tests/tools/test_nightly_sink.py::WorkflowTests::test_bandit"]
    assert "tests/test_x.py" not in doc["recheck_command"]
    assert _latched(tmp_path) == 2


# --- CIR-L9: the expected-red per-file probe runs the contributed file alone --------------


def test_an_inherited_pytest_addopts_selection_never_joins_the_per_file_probe(
    tmp_path: Path,
) -> None:
    """Core's pr-test-scope sets PYTEST_ADDOPTS to an argsfile naming every selected
    repository test file by absolute path. Inherited by `_gate_expected_red`'s per-file
    probe, those files ran with the contributed one and decided its exit code (in CI the
    whole selection ran and timed out; a broken file here makes it 2)."""
    text = GATE.read_text(encoding="utf-8")
    match = re.search(r"^_gate_expected_red\(\) \{\n.*?^\}\n", text, re.M | re.S)
    assert match
    ws = tmp_path / "ws"
    (ws / "tests").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "lane", str(ws)], check=True)
    (ws / "tests" / "test_audit.py").write_text(
        "def test_defect():\n    assert 1 + 1 == 3\n", encoding="utf-8"
    )
    gov = tmp_path / "gov"
    (gov / "ops" / "autonomy").mkdir(parents=True)
    (gov / "ops" / "autonomy" / "first_publication_gate.py").write_text(
        "import json\n"
        "print(json.dumps({'admitted': True, 'contributed': ['tests/test_audit.py']}))\n",
        encoding="utf-8",
    )
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "run_python_test_suites.py").write_text(
        "import sys\nsys.exit(0)\n", encoding="utf-8"
    )
    other = tmp_path / "elsewhere" / "test_other.py"
    other.parent.mkdir()
    other.write_text("def test_broken(:\n", encoding="utf-8")
    script = "\n".join(
        [
            "set -euo pipefail",
            match.group(0),
            f'WS="{ws}"; GOV_ROOT="{gov}"; SCRIPT_DIR="{scripts}"',
            f'_pytest_py="{sys.executable}"; changed_file="{tmp_path}/changed.txt"',
            f'_EXPECTED_RED="{tmp_path}/expected-red.json"',
            "_pytest_repo_root_args=(); pytest_args=(-q)",
            "if _gate_expected_red; then echo RC=0; else echo RC=1; fi",
        ]
    )
    proc = subprocess.run(
        ["bash", "-c", script],
        cwd=ws,
        env={**os.environ, "PYTEST_ADDOPTS": str(other)},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    out = proc.stdout + proc.stderr
    assert "RC=0" in proc.stdout, out
    assert "EXPECTED-RED: tests/test_audit.py" in out
