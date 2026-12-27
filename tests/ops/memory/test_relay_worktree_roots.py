"""Lane MEM-RELAY-WORKTREE: the Stop hook drains records queued in agent worktrees.

Every mutating agent publishes from a dedicated worktree (rules 49/96), so
a hook record it owes is queued in that worktree's relay outbox.
``memory_writeback._relay_roots`` read only the session's workspace roots and
the governance clone, so such a record was never drained (CG#1957, P6).

Witnesses, against real git repositories and worktrees:

(a) a due record in a linked worktree of the workspace is drained (switch on);
(b) with the switch off nothing drains (unchanged);
(c) a git failure falls back to the old roots;
(d) worktree roots are deduplicated and capped, one git call per repository.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from ops.memory import hosted_hook_transport as hht
from ops.memory import relay

ROOT = Path(__file__).resolve().parents[3]
SWITCH = "L9_MEMORY_PR_PUBLISH_WRITES"


def _stop_hook() -> Any:
    path = ROOT / "environment/agents/adapters/claude-code/hooks/memory_writeback.py"
    spec = importlib.util.spec_from_file_location("memory_writeback_worktree_test", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _repo_with_worktrees(base: Path, count: int) -> tuple[Path, list[Path]]:
    main = base / "repo"
    main.mkdir(parents=True)
    _git(main, "init", "-q", "-b", "main")
    ident = ("-c", "user.email=t@t", "-c", "user.name=t")
    _git(main, *ident, "commit", "-q", "--allow-empty", "-m", "i")
    trees = []
    for index in range(count):
        tree = base / "gov-worktrees" / f"agent__task-{index}"
        _git(main, "worktree", "add", "-q", "-b", f"agent/t/{index}", str(tree))
        trees.append(tree.resolve())
    return main.resolve(), trees


def _owe_due(root: Path, content: str) -> str:
    entry = relay.enqueue(
        root,
        surface="claude-governance-handoff",
        operation="write",
        arguments={"namespace": "cursor-governance", "content": content},
    )
    outbox = root / ".l9/memory/relay/outbox.jsonl"
    stamp = (datetime.now(UTC) - timedelta(seconds=hht.FLUSH_AGE_S + 1)).isoformat()

    rows = [json.loads(line) for line in outbox.read_text(encoding="utf-8").splitlines() if line]
    outbox.write_text(
        "".join(json.dumps({**row, "created_at": stamp}) + "\n" for row in rows), encoding="utf-8"
    )
    return str(entry["id"])


class _Result:
    def __init__(self) -> None:
        self.verdict = "ok"
        self.receipt_id = str(uuid.uuid4())
        self.reason = None
        self.status = "admitted"
        self.ok = True
        self.refused = False


class _Transport:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def call(self, operation: str, arguments: dict) -> _Result:
        self.calls.append((operation, dict(arguments)))
        return _Result()


@pytest.fixture
def hook(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Any:
    module = _stop_hook()
    gov = tmp_path / "governance"
    gov.mkdir()
    monkeypatch.setattr(module.mb, "find_governance_root", lambda: gov)
    return module


def _bind(hook: Any, monkeypatch: pytest.MonkeyPatch, main: Path) -> _Transport:
    transport = _Transport()
    monkeypatch.setattr(hook, "_shared_workspace_roots", lambda _ws, cap=64: [main])
    monkeypatch.setattr(hook, "_hosted_carrier_active", lambda: True)
    monkeypatch.setattr(hook, "_hosted_transport", lambda: transport)
    hht.reset_caches()
    return transport


def test_a_record_queued_in_a_linked_worktree_is_drained(
    hook: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """(a) The publish ran in an agent worktree; the session's root is the main clone."""
    monkeypatch.setenv(SWITCH, "1")
    main, (tree,) = _repo_with_worktrees(tmp_path, 1)
    ident = _owe_due(tree, "worktree publish")
    transport = _bind(hook, monkeypatch, main)
    hook._relay_gate(main)
    assert relay.pending(tree) == []
    assert ident in relay.acks(tree)
    assert len(transport.calls) == 1


def test_with_the_switch_off_nothing_drains(
    hook: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """(b) The switch explicitly off (``0``; default ON since MEMORY_ON_V1) means no drain."""
    monkeypatch.setenv(SWITCH, "0")
    main, (tree,) = _repo_with_worktrees(tmp_path, 1)
    ident = _owe_due(tree, "worktree publish")
    transport = _bind(hook, monkeypatch, main)
    hook._relay_gate(main)
    assert [row["id"] for row in relay.pending(tree)] == [ident]
    assert transport.calls == []


def test_a_git_failure_falls_back_to_the_old_roots(
    hook: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """(c) Fail-open: a git error, or a timeout, yields exactly the old roots."""
    main, _trees = _repo_with_worktrees(tmp_path, 2)
    _bind(hook, monkeypatch, main)
    gov = Path(hook.mb.find_governance_root()).resolve()

    def _fails(*_a: object, **_k: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args=[], returncode=128, stdout="", stderr="fatal")

    def _times_out(*_a: object, **_k: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(cmd="git", timeout=hook.RELAY_WORKTREE_GIT_TIMEOUT_S)

    for broken in (_fails, _times_out):
        monkeypatch.setattr(subprocess, "run", broken)
        assert hook._relay_roots(main) == [main, gov]


def test_worktree_roots_are_deduplicated_and_capped(
    hook: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """(d) Each root once; at most the cap of worktrees; one git call per repository."""
    main, trees = _repo_with_worktrees(tmp_path, 3)
    # The same repository reached twice: as the main clone and as one of its worktrees.
    monkeypatch.setattr(hook, "_shared_workspace_roots", lambda _ws, cap=64: [main, trees[0]])
    gov = Path(hook.mb.find_governance_root()).resolve()
    real_run = subprocess.run
    listings: list[str] = []

    def _counting(argv: list[str], *a: object, **k: object) -> Any:
        if "worktree" in argv:
            listings.append(argv[2])
        return real_run(argv, *a, **k)

    monkeypatch.setattr(subprocess, "run", _counting)
    roots = hook._relay_roots(main)
    assert roots == [main, trees[0], gov, trees[1], trees[2]]
    assert len(roots) == len(set(roots))
    # main lists every worktree; trees[0] is then known; gov is not a repository.
    assert listings == [str(main), str(gov)]

    monkeypatch.setattr(hook, "RELAY_WORKTREE_CAP", 1)
    capped = hook._relay_roots(main)
    assert capped == [main, trees[0], gov, trees[1]]
