"""pr_watch.py is the bounded live observation owner for one waiting PR."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import pr_board  # noqa: E402
import pr_watch  # noqa: E402

TARGET = "Quantum-L9/Cursor-Governance"
HEAD = "a" * 40
REQUIRED = ["Lint and Type Check", "Test Suite"]


def _entry(
    *,
    rollup: list[dict],
    merge_state: str = "CLEAN",
    head: str = HEAD,
    state: str = "OPEN",
    merged: bool = False,
) -> dict:
    return {
        "pr": {
            "number": 504,
            "headRefName": "agent/cursor/example",
            "baseRefName": "main",
            "headRefOid": head,
            "mergeable": "MERGEABLE",
            "mergeStateStatus": merge_state,
            "reviewDecision": "APPROVED",
            "statusCheckRollup": rollup,
            "reviewThreads": {"nodes": []},
            "state": state,
            "merged": merged,
        },
        "required_checks": REQUIRED,
        "strict": False,
        "conflicted_paths": [],
    }


def _probe(tmp_path: Path, monkeypatch, entry: dict) -> None:
    path = tmp_path / "board-probe.json"
    path.write_text(json.dumps({f"{TARGET}#504": entry}), encoding="utf-8")
    monkeypatch.setenv("L9_PR_BOARD_PROBE_FILE", str(path))
    monkeypatch.chdir(tmp_path)


def _green() -> list[dict]:
    return [{"name": name, "conclusion": "SUCCESS"} for name in REQUIRED]


def test_watch_exits_on_board_merge(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, _entry(rollup=_green()))
    receipt = pr_watch.watch(TARGET, "504", HEAD, root=tmp_path, sleeper=lambda _s: None)
    assert receipt["terminal"] == pr_watch.TERMINAL_MERGE
    assert receipt["status"] == "completed"
    saved = json.loads((tmp_path / ".l9" / "pr" / "board-504.json").read_text(encoding="utf-8"))
    assert saved["source"] == pr_board.RECEIPT_SOURCE
    assert saved["head_sha"] == HEAD


def test_watch_exits_on_required_red(tmp_path: Path, monkeypatch) -> None:
    rollup = [
        {"name": REQUIRED[0], "conclusion": "FAILURE"},
        {"name": REQUIRED[1], "conclusion": "SUCCESS"},
    ]
    _probe(tmp_path, monkeypatch, _entry(rollup=rollup, merge_state="UNSTABLE"))
    receipt = pr_watch.watch(TARGET, "504", HEAD, root=tmp_path, sleeper=lambda _s: None)
    assert receipt["terminal"] == pr_watch.TERMINAL_RED
    assert receipt["status"] == "completed"


def test_watch_keeps_polling_while_no_check_is_listed(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, _entry(rollup=_green(), merge_state="UNSTABLE"))
    receipt = pr_watch.watch(
        TARGET, "504", HEAD, root=tmp_path, max_snapshots=2, sleeper=lambda _s: None
    )
    assert receipt["terminal"] != pr_watch.TERMINAL_RED
    assert receipt["snapshots"] == 2


def test_watch_exits_when_head_moves(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, _entry(rollup=_green(), head="b" * 40))
    receipt = pr_watch.watch(TARGET, "504", HEAD, root=tmp_path, sleeper=lambda _s: None)
    assert receipt["terminal"] == pr_watch.TERMINAL_HEAD
    assert receipt["status"] == "blocked"
    assert receipt["head_sha"] == "b" * 40


def test_watch_exits_when_pr_merged(tmp_path: Path, monkeypatch) -> None:
    _probe(tmp_path, monkeypatch, _entry(rollup=_green(), state="CLOSED", merged=True))
    receipt = pr_watch.watch(TARGET, "504", HEAD, root=tmp_path, sleeper=lambda _s: None)
    assert receipt["terminal"] == pr_watch.TERMINAL_CLOSED
    assert receipt["status"] == "completed"


def test_watch_blocks_immediately_when_probe_unavailable(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("L9_PR_BOARD_PROBE_FILE", raising=False)
    monkeypatch.setattr(
        pr_board,
        "collect",
        lambda *_a, **_k: (_ for _ in ()).throw(pr_board.BoardError("gh denied")),
    )
    monkeypatch.chdir(tmp_path)
    receipt = pr_watch.watch(
        TARGET, "504", HEAD, root=tmp_path, max_snapshots=3, sleeper=lambda _s: None
    )
    assert receipt["terminal"] == pr_watch.TERMINAL_BLOCKED
    assert receipt["status"] == "blocked"
    assert receipt["snapshots"] == 1


def test_watch_times_out_with_last_live_board(tmp_path: Path, monkeypatch) -> None:
    pending = [{"name": name, "status": "IN_PROGRESS"} for name in REQUIRED]
    _probe(tmp_path, monkeypatch, _entry(rollup=pending, merge_state="BLOCKED"))
    receipt = pr_watch.watch(
        TARGET,
        "504",
        HEAD,
        root=tmp_path,
        max_snapshots=2,
        backoff_seconds=0,
        sleeper=lambda _s: None,
    )
    assert receipt["terminal"] == pr_watch.TERMINAL_TIMEOUT
    assert receipt["status"] == "partial"
    assert receipt["snapshots"] == 2
    assert receipt["board"]["board"] == pr_board.WAIT


def test_watch_never_merges() -> None:
    source = (REPO / "ops" / "autonomy" / "pr_watch.py").read_text(encoding="utf-8")
    assert "gh pr merge" not in source
    assert "stack_safe_merge.py --run" not in source
