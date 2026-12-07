"""Lane PR-G, addendum 1 (item 12): a stack parent in a repository that forbids merge commits.

Witness: EIE CTO session_01FYrDGXxmuAZbwsn2XV6M1m, ``eie-stack-merge-405`` (batched briefs
#1558, 02-governance-friction-handoff.md and 03-cto-protocol-brief.md section 2.6 and change
4). ``stack_safe_merge.py`` forced a merge commit for a PR whose head was another open PR's
base; EIE disallows merge commits, so merging #531 (base of #534) and #542 (base of #543)
returned HTTP 405 until the child was retargeted by hand with a REST PATCH.

``--run`` now retargets every open child onto the parent's own base and squashes, reporting
both; where a merge commit is allowed nothing changes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "ops" / "autonomy"))

import stack_safe_merge  # noqa: E402
from test_stack_safe_merge import SHA, SLUG, _grant_file, _probe  # noqa: E402

MERGE_COMMIT = "e" * 40


def _entry(**extra: object) -> dict:
    return {
        f"{SLUG}#53": {
            "head": "fix/parent",
            "children": [54, 55],
            "sha": SHA,
            "base": "main",
            "merged": True,
            "merge_commit_sha": MERGE_COMMIT,
            **extra,
        }
    }


def _run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, probe: dict, *, fail: str = ""
) -> tuple[int, list[list[str]]]:
    runs: list[list[str]] = []

    def run(argv: list[str]) -> int:
        runs.append(argv)
        return 1 if fail and fail in " ".join(argv) else 0

    monkeypatch.setenv("L9_STACK_PROBE_FILE", _probe(tmp_path, probe))
    monkeypatch.delenv("L9_STACK_SAFE_MERGE_DRY_RUN", raising=False)
    monkeypatch.setattr(stack_safe_merge, "_account_grant_path", lambda: _grant_file(tmp_path))
    monkeypatch.setattr(stack_safe_merge, "_run", run)
    code = stack_safe_merge.main(["--repo", SLUG, "--pr", "53", "--run", "--head-sha", SHA])
    return code, runs


def _retarget(child: int) -> list[str]:
    return stack_safe_merge.retarget_argv(SLUG, str(child), "main")


def test_children_are_retargeted_then_the_parent_is_squashed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, runs = _run(tmp_path, monkeypatch, _entry(allow_merge_commit=False))
    assert code == 0, capsys.readouterr().err
    assert runs[:2] == [_retarget(54), _retarget(55)]
    merge = runs[2]
    assert "merge_method=squash" in merge and f"sha={SHA}" in merge
    captured = capsys.readouterr()
    record = json.loads(captured.out)
    assert record["status"] == "MERGED" and record["method"] == "squash"
    assert record["retargeted"] == [54, 55]
    assert "retargeted onto 'main'" in captured.err


def test_the_head_is_deleted_once_no_child_bases_on_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _code, runs = _run(tmp_path, monkeypatch, _entry(allow_merge_commit=False))
    assert stack_safe_merge.delete_ref_argv(SLUG, "fix/parent") in runs


def test_a_failed_retarget_merges_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, runs = _run(tmp_path, monkeypatch, _entry(allow_merge_commit=False), fail="pulls/55")
    assert code == stack_safe_merge.MERGE_PENDING_EXIT
    assert not any("/merge" in " ".join(argv) for argv in runs), runs
    record = json.loads(capsys.readouterr().out)
    assert record["failed_retarget"] == _retarget(55)


def test_a_merge_commit_repository_keeps_the_merge_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, runs = _run(tmp_path, monkeypatch, _entry())
    assert code == 0
    assert len(runs) == 1 and "merge_method=merge" in runs[0]


def test_a_long_lived_head_is_never_squashed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = _entry(allow_merge_commit=False)
    probe[f"{SLUG}#53"]["head"] = "release/2026-12"
    code, runs = _run(tmp_path, monkeypatch, probe)
    assert code == stack_safe_merge.MERGE_PENDING_EXIT
    assert runs == []


def test_a_repository_without_merge_or_squash_merges_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, runs = _run(
        tmp_path, monkeypatch, _entry(allow_merge_commit=False, allow_squash_merge=False)
    )
    assert code == stack_safe_merge.MERGE_PENDING_EXIT
    assert runs == []


def test_a_contained_head_is_squashed_and_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    probe = _entry(allow_merge_commit=False, children=[], containers=[60])
    code, runs = _run(tmp_path, monkeypatch, probe)
    assert code == 0
    assert len(runs) >= 1 and "merge_method=squash" in runs[0]
    assert "contained in open PR(s) #60" in capsys.readouterr().err


def test_json_shows_the_plan_without_running_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("L9_STACK_PROBE_FILE", _probe(tmp_path, _entry(allow_merge_commit=False)))
    monkeypatch.setattr(stack_safe_merge, "_account_grant_path", lambda: _grant_file(tmp_path))
    ran: list[list[str]] = []
    monkeypatch.setattr(stack_safe_merge, "_run", lambda argv: ran.append(argv) or 0)
    assert stack_safe_merge.main(["--repo", SLUG, "--pr", "53", "--json"]) == 0
    plan = json.loads(capsys.readouterr().out)["merge_commit_plan"]
    assert plan["status"] == "SQUASH"
    assert plan["retarget"] == [_retarget(54), _retarget(55)]
    assert ran == []
