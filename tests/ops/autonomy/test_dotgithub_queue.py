"""DOTGITHUB-QUEUE: Quantum-L9/.github is enqueued only on the operator's explicit instruction.

Operator, 2026-12-08: "i said no agent can merge into
https://github.com/Quantum-L9/.github without explicit instructions which im' giving
don't tell me to merge them myself!" and "use the que do not merge these manually".

``stack_safe_merge.excluded_repository_refusal`` therefore:

* refuses ``--run`` and ``--train`` into Quantum-L9/.github always;
* refuses ``--queue`` there unless every queued pull request carries a live,
  corroborated operator instruction the host prompt hook recorded for that
  repository and that pull request;
* leaves every other repository as it was.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import operator_merge_instruction as omi  # noqa: E402
import stack_safe_merge  # noqa: E402

DOTGITHUB = "Quantum-L9/.github"
SESSION = "11111111-2222-3333-4444-555555555555"


def _record(store: Path, tmp: Path, prompt: str, *, origin: str = "human") -> list[dict]:
    """What the Claude Code UserPromptSubmit hook records when the operator types ``prompt``."""
    transcript = tmp / "transcript.jsonl"
    transcript.write_text(
        json.dumps(
            {
                "type": "user",
                "sessionId": SESSION,
                "turnOrigin": origin,
                "origin": {"kind": origin.replace("_", "-")},
                "message": {"role": "user", "content": prompt},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    provenance = {
        "hook_event_name": "UserPromptSubmit",
        "session_id": SESSION,
        "transcript_path": str(transcript),
        "cwd": None,
    }
    return omi.record_instructions(
        prompt,
        host="claude-code",
        session_id=SESSION,
        provenance=provenance,
        path=store,
        cwd_repo=None,
        open_pull_requests=lambda _repo: [],
    )


def _store(monkeypatch: pytest.MonkeyPatch, tmp: Path) -> Path:
    store = tmp / "operator-merge-instructions.json"
    monkeypatch.setattr(omi, "account_store_path", lambda: store)
    return store


def test_dotgithub_queue_without_an_instruction_is_refused(tmp_path, monkeypatch) -> None:
    _store(monkeypatch, tmp_path)
    refusal = stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["7"])
    assert refusal is not None and refusal["code"] == "MERGE_REPOSITORY_EXCLUDED"
    assert "no live operator instruction" in refusal["reason"]


def test_a_recorded_instruction_for_that_pr_lets_the_enqueue_through(tmp_path, monkeypatch) -> None:
    store = _store(monkeypatch, tmp_path)
    recorded = _record(store, tmp_path, f"merge {DOTGITHUB}#7 through the merge queue")
    assert [(e["repo"], e["pr"]) for e in recorded] == [(DOTGITHUB, 7)]
    assert stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["7"]) is None


def test_an_instruction_for_a_different_pr_is_refused(tmp_path, monkeypatch) -> None:
    store = _store(monkeypatch, tmp_path)
    _record(store, tmp_path, f"merge {DOTGITHUB}#7")
    refusal = stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["8"])
    assert refusal is not None and "#8" in refusal["reason"]
    both = stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["7", "8"])
    assert both is not None, "a queued set is admitted whole or not at all"


def test_a_relayed_instruction_does_not_count(tmp_path, monkeypatch) -> None:
    store = _store(monkeypatch, tmp_path)
    _record(store, tmp_path, f"merge {DOTGITHUB}#7", origin="task_notification")
    refusal = stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["7"])
    assert refusal is not None and "not corroborated" in refusal["reason"]


@pytest.mark.parametrize("mode", ["run", "train"])
def test_direct_merge_and_train_stay_refused_even_with_an_instruction(
    tmp_path, monkeypatch, mode
) -> None:
    store = _store(monkeypatch, tmp_path)
    _record(store, tmp_path, f"merge {DOTGITHUB}#7")
    refusal = stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode=mode, prs=["7"])
    assert refusal is not None and refusal["code"] == "MERGE_REPOSITORY_EXCLUDED"
    assert "--queue" in refusal["reason"]


@pytest.mark.parametrize("mode", ["run", "queue", "train"])
def test_other_repositories_are_unchanged(mode) -> None:
    for repo in ("Quantum-L9/Cursor-Governance", "Quantum-L9/SEO-Bot", "other/.github"):
        assert stack_safe_merge.excluded_repository_refusal(repo, mode=mode, prs=["7"]) is None


def test_the_instruction_store_is_the_accounts_never_an_env_override(tmp_path, monkeypatch) -> None:
    """An agent-named store (the #1615 lesson) does not count."""
    _store(monkeypatch, tmp_path / "account")
    forged = tmp_path / "forged.json"
    _record(forged, tmp_path, f"merge {DOTGITHUB}#7")
    monkeypatch.setenv("L9_OPERATOR_INSTRUCTION_FILE", str(forged))
    refusal = stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["7"])
    assert refusal is not None


# --- CTO ANSWER Q1 (A): the recorder records .github instructions while the switch is disabled ---


def _payload(tmp: Path, prompt: str) -> dict:
    transcript = tmp / "transcript.jsonl"
    transcript.write_text(
        json.dumps(
            {
                "type": "user",
                "sessionId": SESSION,
                "turnOrigin": "human",
                "origin": {"kind": "human"},
                "message": {"role": "user", "content": prompt},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return {
        "hook_event_name": "UserPromptSubmit",
        "session_id": SESSION,
        "transcript_path": str(transcript),
        "cwd": str(tmp),
        "prompt": prompt,
    }


def _disabled_hook_store(monkeypatch: pytest.MonkeyPatch, tmp: Path) -> Path:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "disabled")
    store = _store(monkeypatch, tmp)
    monkeypatch.setattr(omi, "default_store_path", lambda: store)
    monkeypatch.setattr(omi, "list_open_pull_requests", lambda _repo: [])
    return store


def test_disabled_switch_still_records_a_dotgithub_instruction(tmp_path, monkeypatch) -> None:
    """With enforcement disabled, the operator's typed instruction for .github#N is recorded,
    and the --queue enqueue for N is then allowed."""
    _disabled_hook_store(monkeypatch, tmp_path)
    result = omi.capture_from_payload(
        _payload(tmp_path, f"merge {DOTGITHUB}#7 through the merge queue"), "claude-code"
    )
    assert [(e["repo"], e["pr"]) for e in result["recorded"]] == [(DOTGITHUB, 7)]
    assert stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["7"]) is None


def test_disabled_switch_still_records_nothing_for_other_repositories(
    tmp_path, monkeypatch
) -> None:
    store = _disabled_hook_store(monkeypatch, tmp_path)
    result = omi.capture_from_payload(
        _payload(tmp_path, "merge Quantum-L9/Cursor-Governance#12"), "claude-code"
    )
    assert result["recorded"] == [] and result["notes"] == []
    assert not store.exists()


def test_disabled_switch_keeps_only_the_dotgithub_part_of_a_mixed_prompt(
    tmp_path, monkeypatch
) -> None:
    _disabled_hook_store(monkeypatch, tmp_path)
    result = omi.capture_from_payload(
        _payload(tmp_path, f"merge {DOTGITHUB}#7 and Quantum-L9/Cursor-Governance#12"),
        "claude-code",
    )
    assert [(e["repo"], e["pr"]) for e in result["recorded"]] == [(DOTGITHUB, 7)]
    assert result["notes"] == []
