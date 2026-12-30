"""DOTGITHUB-QUEUE: Quantum-L9/.github merges only through its queue, with no named instruction.

Operator, 2026-12-08: "use the que do not merge these manually". Operator, 2026-12-30:
"Green PRs merge autonomously." and "Confirm .github merges autonomously through its queue
without personal approval.", which supersedes the 2026-12-08 requirement of an explicit
instruction naming the pull request.

``stack_safe_merge.excluded_repository_refusal`` therefore:

* refuses ``--run``, ``--train`` and ``--batch`` into Quantum-L9/.github always;
* lets ``--queue`` through to the later gates with no recorded instruction, and refuses it
  only for a pull request whose merge the operator cancelled ("do not merge #n");
* leaves every other repository as it was.

The later gates (every check green, the exact live head, the board) are proven here through
``main --queue`` on Quantum-L9/.github, with the queue suite's own fake. The pull request
they queue touches no path L9-ORG-007 protects; test_dotgithub_protected_paths.py proves
the ones that do (CANONICAL_LAW §6.2.26).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import dotgithub_fake_gh  # noqa: E402
import operator_merge_instruction as omi  # noqa: E402
import stack_safe_merge  # noqa: E402
from test_stack_safe_merge_queue import FakeGitHub  # noqa: E402

DOTGITHUB = "Quantum-L9/.github"
SESSION = "11111111-2222-3333-4444-555555555555"
HEAD = "a" * 40
MOVED = "b" * 40
GREEN = {"conformance": "success", "admission": "success"}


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


def test_dotgithub_queue_needs_no_instruction(tmp_path, monkeypatch) -> None:
    store = _store(monkeypatch, tmp_path)
    assert not store.exists()
    assert (
        stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["7", "8"])
        is None
    )


def test_a_recorded_instruction_does_not_narrow_the_queue(tmp_path, monkeypatch) -> None:
    store = _store(monkeypatch, tmp_path)
    recorded = _record(store, tmp_path, f"merge {DOTGITHUB}#7 through the merge queue")
    assert [(e["repo"], e["pr"]) for e in recorded] == [(DOTGITHUB, 7)]
    for pr in ("7", "8"):
        assert (
            stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=[pr]) is None
        )


def test_the_operators_cancellation_still_stops_that_pr(tmp_path, monkeypatch) -> None:
    """A recorded "do not merge #7" stops #7 and a set that holds it, and nothing else."""
    store = _store(monkeypatch, tmp_path)
    [revoked] = _record(store, tmp_path, f"do not merge {DOTGITHUB}#7")
    assert revoked["kind"] == omi.KIND_REVOKE
    for prs in (["7"], ["8", "7"]):
        refusal = stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=prs)
        assert refusal is not None and refusal["code"] == "MERGE_REPOSITORY_EXCLUDED"
        assert "#7 revoked by operator instruction" in refusal["reason"]
    assert stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["8"]) is None


@pytest.mark.parametrize("mode", ["run", "train", "batch"])
def test_direct_merge_and_train_stay_refused_even_with_an_instruction(
    tmp_path, monkeypatch, mode
) -> None:
    store = _store(monkeypatch, tmp_path)
    _record(store, tmp_path, f"merge {DOTGITHUB}#7")
    refusal = stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode=mode, prs=["7"])
    assert refusal is not None and refusal["code"] == "MERGE_REPOSITORY_EXCLUDED"
    assert "--queue" in refusal["reason"] and "the only route" in refusal["reason"]
    assert "instruction" not in refusal["reason"], "no instruction opens a direct merge"


@pytest.mark.parametrize("mode", ["run", "queue", "train", "batch"])
def test_other_repositories_are_unchanged(mode) -> None:
    for repo in ("Quantum-L9/Cursor-Governance", "Quantum-L9/SEO-Bot", "other/.github"):
        assert stack_safe_merge.excluded_repository_refusal(repo, mode=mode, prs=["7"]) is None


def test_the_instruction_store_is_the_accounts_never_an_env_override(tmp_path, monkeypatch) -> None:
    """An agent-named store (the #1615 lesson) cannot hide the operator's cancellation."""
    store = _store(monkeypatch, tmp_path)
    _record(store, tmp_path, f"do not merge {DOTGITHUB}#7")
    monkeypatch.setenv("L9_OPERATOR_INSTRUCTION_FILE", str(tmp_path / "empty.json"))
    refusal = stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["7"])
    assert refusal is not None


# --- the later gates still decide a .github enqueue ----------------------------------------------


def _main(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    *,
    checks: dict[str, str] = GREEN,
    live: str = HEAD,
    board: str = "merge",
) -> tuple[int, dict, FakeGitHub]:
    """``main`` on .github with no instruction recorded; authorization runs for real."""
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "disabled")
    dotgithub_fake_gh.install(monkeypatch, tmp_path).set_pull(7, ["docs/README.md"])
    authorization = stack_safe_merge.authorization_status
    fake = FakeGitHub({"7": {"head": live, "board": board, "script": [{"merged": True}]}})
    fake.install(monkeypatch, tmp_path)
    monkeypatch.setattr(stack_safe_merge, "authorization_status", authorization)
    monkeypatch.setattr(stack_safe_merge, "find_grant", lambda *a, **k: None)
    monkeypatch.setattr(stack_safe_merge, "_check_identity_states", lambda repo, sha: checks)
    code = stack_safe_merge.main(["--repo", DOTGITHUB, *argv])
    out = capsys.readouterr().out
    return code, json.loads(out[: out.rindex("}") + 1]), fake


def test_a_green_dotgithub_pr_is_enqueued_and_merged_by_the_queue(
    monkeypatch, tmp_path, capsys
) -> None:
    code, report, fake = _main(monkeypatch, tmp_path, capsys, ["--queue", f"7@{HEAD}"])
    assert code == 0
    assert [o["status"] for o in report["queue"]] == ["MERGED"]
    assert fake.calls == [("enqueue", "7")]


@pytest.mark.parametrize(
    ("state", "reason"),
    [
        ({"checks": {**GREEN, "admission": "failure"}}, "admission"),
        ({"checks": {**GREEN, "admission": "in_progress"}}, "admission"),
        # A required check that never reported is absent from the head: the board holds it.
        ({"checks": {"conformance": "success"}, "board": "wait"}, "board is wait"),
        ({"live": MOVED}, "head moved"),
    ],
    ids=["red-check", "running-check", "missing-required-check", "moved-head"],
)
def test_the_later_gates_still_refuse_a_dotgithub_enqueue(
    monkeypatch, tmp_path, capsys, state, reason
) -> None:
    code, report, fake = _main(monkeypatch, tmp_path, capsys, ["--queue", f"7@{HEAD}"], **state)
    assert code == stack_safe_merge.MERGE_PENDING_EXIT
    [outcome] = report["queue"]
    assert outcome["status"] == "MERGE_PENDING" and reason in outcome["reason"]
    assert fake.calls == [], "nothing was enqueued"


@pytest.mark.parametrize(
    "argv",
    [["--pr", "7", "--head-sha", HEAD, "--run"], ["--train", "7"], ["--batch", f"7@{HEAD}"]],
    ids=["run", "train", "batch"],
)
def test_every_other_route_is_refused_even_when_green(monkeypatch, tmp_path, capsys, argv) -> None:
    code, report, fake = _main(monkeypatch, tmp_path, capsys, argv)
    assert code == stack_safe_merge.EXCLUDED_REPOSITORY_EXIT
    assert report["code"] == "MERGE_REPOSITORY_EXCLUDED"
    assert fake.calls == []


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
    """With enforcement disabled the operator's typed .github#N instruction is still recorded,
    so a later one can lift a recorded cancellation."""
    _disabled_hook_store(monkeypatch, tmp_path)
    result = omi.capture_from_payload(
        _payload(tmp_path, f"merge {DOTGITHUB}#7 through the merge queue"), "claude-code"
    )
    assert [(e["repo"], e["pr"]) for e in result["recorded"]] == [(DOTGITHUB, 7)]
    assert stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["7"]) is None


def test_disabled_switch_still_records_a_dotgithub_cancellation(tmp_path, monkeypatch) -> None:
    _disabled_hook_store(monkeypatch, tmp_path)
    result = omi.capture_from_payload(
        _payload(tmp_path, f"do not merge {DOTGITHUB}#7"), "claude-code"
    )
    assert [(e["kind"], e["pr"]) for e in result["recorded"]] == [(omi.KIND_REVOKE, 7)]
    refusal = stack_safe_merge.excluded_repository_refusal(DOTGITHUB, mode="queue", prs=["7"])
    assert refusal is not None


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
