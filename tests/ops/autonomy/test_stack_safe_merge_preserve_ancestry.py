"""#1420: ``--preserve-ancestry`` forces a merge commit for --run and --queue.

A release PR whose commit must stay an ancestor of the default branch is a leaf
with no stacked child, so the automatic selection squashes it. The operator
names the requirement explicitly; the selection JSON records it, the direct path
never falls back to a squash, and a queue that would squash refuses it.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
HELPER = ROOT / "ops" / "autonomy" / "stack_safe_merge.py"
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import merge_gate  # noqa: E402
import stack_safe_merge as ssm  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
PR = "77"
HEAD = "e" * 40
LEAF = {f"{REPO}#{PR}": {"head": "feat/cut-v9", "children": [], "containers": []}}


def _probe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, entry: dict | None = None) -> None:
    path = tmp_path / "stack-probe.json"
    path.write_text(json.dumps(entry or LEAF), encoding="utf-8")
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(path))


def test_leaf_without_the_flag_still_squashes(tmp_path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch)
    chosen = ssm.select_merge_method(REPO, PR)
    assert chosen["method"] == ssm.UNSTACKED
    assert chosen["preserve_ancestry"] is False


def test_preserve_ancestry_forces_a_merge_commit_and_is_recorded(tmp_path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch)
    chosen = ssm.select_merge_method(REPO, PR, preserve_ancestry=True)
    assert chosen["method"] == ssm.ANCESTRY_SAFE
    assert chosen["preserve_ancestry"] is True
    assert "--preserve-ancestry" in chosen["reason"]
    argv = ssm.merge_argv(REPO, PR, selection=chosen)
    assert "--merge" in argv and "--squash" not in argv


def test_cli_print_honours_the_flag(tmp_path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch)
    proc = subprocess.run(
        [sys.executable, str(HELPER), "--repo", REPO, "--pr", PR, "--print", "--preserve-ancestry"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "--merge" in proc.stdout and "--squash" not in proc.stdout


def test_no_squash_fallback_when_merge_commits_are_forbidden(tmp_path, monkeypatch) -> None:
    entry = {f"{REPO}#{PR}": {**LEAF[f"{REPO}#{PR}"], "allow_merge_commit": False}}
    _probe(tmp_path, monkeypatch, entry)
    chosen = ssm.select_merge_method(REPO, PR, preserve_ancestry=True)
    plan = ssm.merge_commit_plan(REPO, PR, chosen)
    assert plan is not None
    assert plan["status"] == "MERGE_PENDING"
    assert "--preserve-ancestry" in plan["reason"]


@pytest.mark.parametrize("queue_method", ["SQUASH", "REBASE", ""])
def test_queue_that_would_not_merge_commit_refuses(tmp_path, monkeypatch, queue_method) -> None:
    _probe(tmp_path, monkeypatch)
    rule = {"type": "merge_queue", "parameters": {"merge_method": queue_method}}
    refusal = ssm._queue_method_refusal(REPO, PR, HEAD, rule, preserve_ancestry=True)
    assert refusal is not None
    assert refusal["status"] == "MERGE_PENDING"
    assert "--preserve-ancestry" in refusal["reason"]
    # Without the flag the same leaf is admitted, exactly as before.
    assert ssm._queue_method_refusal(REPO, PR, HEAD, rule) is None


def test_merge_queue_admits_with_the_flag(tmp_path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch)
    rule = {"type": "merge_queue", "parameters": {"merge_method": "MERGE"}}
    assert ssm._queue_method_refusal(REPO, PR, HEAD, rule, preserve_ancestry=True) is None


def test_main_queue_with_the_flag_refuses_a_squash_queue(tmp_path, monkeypatch) -> None:
    """End to end through run_queue: the CLI flag reaches queue admission."""
    _probe(tmp_path, monkeypatch)
    monkeypatch.setattr(ssm, "_PRESERVE_ANCESTRY", False)  # restored after the test
    monkeypatch.setattr(ssm, "merge_precondition", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "unbound_blockers", lambda repo, **_: [])
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(
        ssm,
        "queue_rule",
        lambda repo, base, pr="": {"type": "merge_queue", "parameters": {"merge_method": "SQUASH"}},
    )
    monkeypatch.setattr(ssm, "queue_drift", lambda repo, base, live: None)
    monkeypatch.setattr(
        ssm, "enqueue_one", lambda *a, **k: pytest.fail("enqueued into a squash queue")
    )
    rc = ssm.main(["--repo", REPO, "--queue", f"{PR}@{HEAD}", "--preserve-ancestry"])
    assert rc == ssm.MERGE_PENDING_EXIT
    assert ssm._PRESERVE_ANCESTRY is True


@pytest.mark.parametrize(
    "command",
    [
        f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --pr {PR} "
        f"--head-sha {HEAD} --run --preserve-ancestry",
        f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --queue {PR}@{HEAD} "
        "--preserve-ancestry",
    ],
)
def test_merge_gate_still_recognises_the_invocation(command: str) -> None:
    argvs = merge_gate._script_argvs(command, "stack_safe_merge.py")
    assert argvs, "merge_gate no longer sees the merge tool"
    argv = argvs[0]
    if "--queue" in argv:
        assert merge_gate._queue_items(argv) == [(PR, HEAD)]
    else:
        assert "--run" in argv
        assert merge_gate._argv_value(argv, "--head-sha") == HEAD
