"""stack_safe_merge --queue: probe the queue tip before enqueuing, and say why an entry left.

Witness (2026-12-07, Cursor-Governance): #1573 and #1585 merged cleanly onto `main`, were
enqueued, and were ejected twice each. Each conflicted with a PR queued ahead of it on a
regenerated manifest, and GitHub (no custom merge driver) could not build the merge group.
The tool had looked only at `main`, and on ejection said only "remediate, then re-enqueue".
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import stack_safe_merge as ssm  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
MANIFEST = "pe/MANIFEST.yaml"


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


class Origin:
    """A bare 'GitHub' with main, PR heads under refs/pull/N/head and merge-group refs."""

    def __init__(self, tmp_path: Path) -> None:
        self.bare = tmp_path / "Quantum-L9" / "Cursor-Governance.git"
        self.bare.parent.mkdir(parents=True)
        _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(self.bare))
        self.work = tmp_path / "author"
        _git(tmp_path, "clone", "-q", str(self.bare), str(self.work))
        _git(self.work, "config", "user.email", "t@example.com")
        _git(self.work, "config", "user.name", "t")
        (self.work / ".gitattributes").write_text(
            f"{MANIFEST} merge=l9-generated\n", encoding="utf-8"
        )
        (self.work / "pe").mkdir()
        (self.work / MANIFEST).write_text("files: 3\nsummary: 6\n", encoding="utf-8")
        (self.work / "code.py").write_text("x = 1\n\n\n\ny = 1\n", encoding="utf-8")
        _git(self.work, "add", ".")
        _git(self.work, "commit", "-qm", "base")
        _git(self.work, "push", "-q", "origin", "HEAD:refs/heads/main")
        self.clone = tmp_path / "clone"
        _git(tmp_path, "clone", "-q", str(self.bare), str(self.clone))
        # The keep-ours driver every governance clone registers: it must not be trusted.
        _git(self.clone, "config", "merge.l9-generated.driver", "true")

    def pr(self, number: int, path: str, old: str, new: str) -> str:
        _git(self.work, "switch", "-q", "-C", f"pr{number}", "origin/main")
        file = self.work / path
        file.write_text(file.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
        _git(self.work, "commit", "-qam", f"pr {number}")
        sha = _git(self.work, "rev-parse", "HEAD")
        _git(self.work, "push", "-q", "origin", f"HEAD:refs/pull/{number}/head")
        return sha

    def group(self, number: int, head: str) -> tuple[str, str, str]:
        """A merge-group commit for ``head`` on main, as GitHub builds it."""
        _git(self.work, "fetch", "-q", "origin", "main")
        _git(self.work, "switch", "-q", "-C", f"group{number}", "origin/main")
        _git(self.work, "merge", "-q", "--no-edit", head)
        sha = _git(self.work, "rev-parse", "HEAD")
        ref = f"refs/heads/gh-readonly-queue/main/pr-{number}-{'0' * 40}"
        _git(self.work, "push", "-q", "origin", f"HEAD:{ref}")
        return (str(number), ref, sha)


@pytest.fixture
def origin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Origin:
    made = Origin(tmp_path)
    monkeypatch.chdir(made.clone)
    monkeypatch.delenv(ssm.QUEUE_REPO_PATH_ENV, raising=False)
    return made


def test_a_pr_clean_on_main_but_not_on_the_tip_is_held(origin, monkeypatch) -> None:
    ahead = origin.pr(5, MANIFEST, "summary: 6", "summary: 7")
    head = origin.pr(7, MANIFEST, "summary: 6", "summary: 9")
    groups = [origin.group(5, ahead)]
    monkeypatch.setattr(ssm, "queue_groups", lambda repo, base: groups)
    refusal = ssm.queue_tip_refusal(REPO, "7", head, "main", [])
    assert refusal is not None and refusal["status"] == "MERGE_PENDING", refusal
    assert refusal["held"] is True
    conflict = refusal["queue_conflict"]
    assert conflict["blocking_prs"] == ["5"]
    assert conflict["conflicts"] == [MANIFEST]
    assert conflict["generated_only"] is True
    assert "#5" in refusal["reason"] and "regen_refresh" in refusal["reason"]


def test_a_collision_with_an_earlier_item_of_the_same_run_is_held(origin, monkeypatch) -> None:
    first = origin.pr(5, "code.py", "x = 1", "x = 2")
    second = origin.pr(7, "code.py", "x = 1", "x = 3")
    monkeypatch.setattr(ssm, "queue_groups", lambda repo, base: [])
    refusal = ssm.queue_tip_refusal(REPO, "7", second, "main", [("5", first)])
    assert refusal is not None and refusal["queue_conflict"]["blocking_prs"] == ["5"]
    assert refusal["queue_conflict"]["generated_only"] is False
    assert "textual" in refusal["reason"]


def test_a_pr_that_merges_onto_the_tip_is_admitted(origin, monkeypatch) -> None:
    ahead = origin.pr(5, "code.py", "x = 1", "x = 2")
    head = origin.pr(7, "code.py", "y = 1", "y = 2")
    monkeypatch.setattr(ssm, "queue_groups", lambda repo, base: [origin.group(5, ahead)])
    assert ssm.queue_tip_refusal(REPO, "7", head, "main", []) is None


def test_no_clone_of_the_repo_fails_closed(tmp_path, monkeypatch) -> None:
    elsewhere = tmp_path / "not-a-clone"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.delenv(ssm.QUEUE_REPO_PATH_ENV, raising=False)
    refusal = ssm.queue_tip_refusal(REPO, "7", "a" * 40, "main", [])
    assert refusal is not None and refusal["queue_tip"] == "unprobed"
    assert ssm.QUEUE_REPO_PATH_ENV in refusal["reason"]


def test_the_env_names_a_clone_from_another_cwd(origin, tmp_path, monkeypatch) -> None:
    head = origin.pr(7, "code.py", "y = 1", "y = 2")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(ssm.QUEUE_REPO_PATH_ENV, str(origin.clone))
    monkeypatch.setattr(ssm, "queue_groups", lambda repo, base: [])
    assert ssm.queue_tip_refusal(REPO, "7", head, "main", []) is None


def test_stale_group_refs_of_closed_prs_are_ignored(monkeypatch) -> None:
    listing = [
        {
            "ref": "refs/heads/gh-readonly-queue/main/pr-1140-" + "1" * 40,
            "object": {"sha": "a" * 40},
        },
        {
            "ref": "refs/heads/gh-readonly-queue/main/pr-1588-" + "2" * 40,
            "object": {"sha": "b" * 40},
        },
        {"ref": "refs/heads/gh-readonly-queue/other/pr-9-" + "3" * 40, "object": {"sha": "c" * 40}},
    ]
    paths: list[str] = []

    def rest(path: str) -> Any:
        paths.append(path)
        return listing

    monkeypatch.setattr(ssm, "_gh_rest_json", rest)
    monkeypatch.setattr(
        ssm, "_pull", lambda repo, n: {"state": "open" if n == "1588" else "closed"}
    )
    groups = ssm.queue_groups(REPO, "main")
    assert groups == [("1588", listing[1]["ref"], "b" * 40)]
    assert not paths[0].endswith("/"), "GitHub answers HTTP 400 to a trailing slash"


# --- eject_cause ---------------------------------------------------------------------------


def test_eject_after_the_base_moved_is_a_conflict(origin, monkeypatch) -> None:
    head = origin.pr(7, MANIFEST, "summary: 6", "summary: 9")
    landed = origin.pr(5, MANIFEST, "summary: 6", "summary: 7")
    _git(origin.work, "push", "-q", "origin", f"{landed}:refs/heads/main")
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    cause = ssm.eject_cause(REPO, "7", head)
    assert cause["eject_cause"] == "conflict" and cause["retryable"] is False
    assert cause["generated_only"] is True and cause["conflicted_paths"] == [MANIFEST]


def test_eject_with_a_red_group_check_names_it(origin, monkeypatch) -> None:
    head = origin.pr(7, "code.py", "y = 1", "y = 2")
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    runs = {
        "workflow_runs": [
            {
                "head_branch": "gh-readonly-queue/main/pr-7-x",
                "head_sha": "g1",
                "name": "Old",
                "conclusion": "failure",
                "created_at": "2026-12-07T15:00:00Z",
            },
            {
                "head_branch": "gh-readonly-queue/main/pr-7-y",
                "head_sha": "g2",
                "name": "Test Suite",
                "conclusion": "failure",
                "created_at": "2026-12-07T16:00:00Z",
            },
            {
                "head_branch": "gh-readonly-queue/main/pr-7-y",
                "head_sha": "g2",
                "name": "Lint",
                "conclusion": "success",
                "created_at": "2026-12-07T16:00:00Z",
            },
            {
                "head_branch": "gh-readonly-queue/main/pr-77-z",
                "head_sha": "g3",
                "name": "Other",
                "conclusion": "failure",
                "created_at": "2026-12-07T16:30:00Z",
            },
        ]
    }
    monkeypatch.setattr(ssm, "_gh_rest_json", lambda path: runs)
    cause = ssm.eject_cause(REPO, "7", head)
    assert cause["eject_cause"] == "check_failed"
    assert cause["failed_checks"] == ["Test Suite"], "latest group of this PR only"


def test_eject_with_no_visible_cause_is_retryable(origin, monkeypatch) -> None:
    head = origin.pr(7, "code.py", "y = 1", "y = 2")
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "_gh_rest_json", lambda path: {"workflow_runs": []})
    cause = ssm.eject_cause(REPO, "7", head)
    assert cause["eject_cause"] == "no_visible_cause" and cause["retryable"] is True, cause


def test_an_unreadable_cause_is_never_retried(monkeypatch) -> None:
    def broken(repo: str, pr: str) -> str:
        raise RuntimeError("HTTP 502")

    monkeypatch.setattr(ssm, "pr_base", broken)
    cause = ssm.eject_cause(REPO, "7", "a" * 40)
    assert cause == {"eject_cause": "undetermined", "retryable": False, "eject_detail": "HTTP 502"}


# --- run_queue: hold, diagnose, requeue ----------------------------------------------------


def _wire(monkeypatch, *, watch: list[dict[str, Any]], cause: dict[str, Any], tip=None):
    calls: list[str] = []
    monkeypatch.setattr(ssm, "unbound_blockers", lambda repo: [])
    monkeypatch.setattr(ssm, "admit_for_queue", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "queue_tip_refusal", tip or (lambda *a, **k: None))

    def enqueue(repo: str, pr: str, head: str) -> dict[str, Any]:
        calls.append(f"enqueue {pr}")
        return {"status": "QUEUED", "repo": repo, "pr": int(pr), "head_sha": head}

    monkeypatch.setattr(ssm, "enqueue_one", enqueue)
    monkeypatch.setattr(ssm, "watch_step", lambda repo, pr, head: dict(watch.pop(0)))
    monkeypatch.setattr(ssm, "eject_cause", lambda repo, pr, head: dict(cause))
    return calls


EJECTED = {"status": "EJECTED", "pr": 7, "reason": "removed from the queue without merging"}
MERGED = {"status": "MERGED", "pr": 7}


def test_requeue_recovers_an_eject_with_no_visible_cause(monkeypatch) -> None:
    calls = _wire(
        monkeypatch,
        watch=[EJECTED, MERGED],
        cause={"eject_cause": "no_visible_cause", "retryable": True, "eject_detail": "rebuilt"},
    )
    [outcome] = ssm.run_queue(REPO, [("7", "a" * 40)], poll=0, sleep=lambda _: None, requeue=1)
    assert outcome["status"] == "MERGED" and outcome["requeued"] == 1
    assert calls == ["enqueue 7", "enqueue 7"]


def test_requeue_is_bounded(monkeypatch) -> None:
    calls = _wire(
        monkeypatch,
        watch=[EJECTED, EJECTED],
        cause={"eject_cause": "no_visible_cause", "retryable": True, "eject_detail": "rebuilt"},
    )
    [outcome] = ssm.run_queue(REPO, [("7", "a" * 40)], poll=0, sleep=lambda _: None, requeue=1)
    assert outcome["status"] == "EJECTED" and outcome["requeued"] == 1
    assert calls.count("enqueue 7") == 2


def test_a_conflict_eject_is_reported_with_its_cause_and_not_requeued(monkeypatch) -> None:
    calls = _wire(
        monkeypatch,
        watch=[EJECTED],
        cause={
            "eject_cause": "conflict",
            "retryable": False,
            "eject_detail": f"conflicts with main on {MANIFEST}",
        },
    )
    [outcome] = ssm.run_queue(REPO, [("7", "a" * 40)], poll=0, sleep=lambda _: None, requeue=3)
    assert outcome["status"] == "EJECTED" and outcome["eject_cause"] == "conflict"
    assert MANIFEST in outcome["reason"]
    assert calls == ["enqueue 7"]


def test_requeue_defaults_off(monkeypatch) -> None:
    calls = _wire(
        monkeypatch,
        watch=[EJECTED],
        cause={"eject_cause": "no_visible_cause", "retryable": True, "eject_detail": "rebuilt"},
    )
    [outcome] = ssm.run_queue(REPO, [("7", "a" * 40)], poll=0, sleep=lambda _: None)
    assert outcome["status"] == "EJECTED" and calls == ["enqueue 7"]


def test_a_held_item_is_not_enqueued_and_later_items_see_earlier_ones(monkeypatch) -> None:
    seen: list[list[tuple[str, str]]] = []

    def tip(repo, pr, head, base, ahead):
        seen.append(list(ahead))
        if pr == "8":
            return ssm._pending(repo, pr, head, "held: would conflict", held=True)
        return None

    calls = _wire(monkeypatch, watch=[MERGED, MERGED], cause={}, tip=tip)
    outcomes = ssm.run_queue(
        REPO,
        [("7", "a" * 40), ("8", "b" * 40), ("9", "c" * 40)],
        poll=0,
        sleep=lambda _: None,
    )
    assert [o["status"] for o in outcomes] == ["MERGED", "MERGE_PENDING", "MERGED"]
    assert outcomes[1]["held"] is True
    assert calls == ["enqueue 7", "enqueue 9"]
    assert seen == [[], [("7", "a" * 40)], [("7", "a" * 40)]]
