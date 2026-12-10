"""[M-90] DOTGITHUB-QUEUE-ACTIVATE: the committed queue file declares Quantum-L9/.github main.

The operator's directive routes every Quantum-L9/.github merge through its merge queue
(DOTGITHUB-QUEUE, #1663). ``stack_safe_merge.queue_drift`` refuses an enqueue onto a live
queue that ``ops/config/merge-queue.json`` does not declare (activation order: file first,
ruleset second), so without the entry ``--queue`` for .github could only return
MERGE_PENDING. Direct merge (``--run``) into .github stays refused either way.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import merge_gate  # noqa: E402
import stack_safe_merge  # noqa: E402

CONFIG = REPO / "ops" / "config" / "merge-queue.json"
DOTGITHUB = "Quantum-L9/.github"


@pytest.fixture
def shipped_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(merge_gate.MERGE_QUEUE_FILE_ENV, raising=False)


def test_shipped_file_declares_dotgithub_main() -> None:
    queues = merge_gate.load_merge_queues(CONFIG)
    assert (DOTGITHUB.lower(), "main") in queues


def test_live_dotgithub_queue_is_accepted_with_the_shipped_file(shipped_file) -> None:
    assert stack_safe_merge.queue_drift(DOTGITHUB, "main", live_queue=True) is None


def test_without_the_entry_the_enqueue_is_refused_by_activation_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    payload = json.loads(CONFIG.read_text(encoding="utf-8"))
    payload["queues"] = [q for q in payload["queues"] if q["repo"] != DOTGITHUB]
    path = tmp_path / "merge-queue.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setenv(merge_gate.MERGE_QUEUE_FILE_ENV, str(path))
    verdict = stack_safe_merge.queue_drift(DOTGITHUB, "main", live_queue=True)
    assert verdict is not None and verdict[0] == "refuse"
    assert (
        f"base 'main' has a live merge queue that merge-queue.json does not declare for "
        f"{DOTGITHUB}; add the file entry first (activation order)"
    ) in verdict[1]


@pytest.mark.parametrize("mode", ["run", "train"])
def test_direct_merge_into_dotgithub_stays_refused(mode: str) -> None:
    refusal = stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode=mode, prs=["335"])
    assert refusal is not None and refusal["code"] == "MERGE_REPOSITORY_EXCLUDED"
