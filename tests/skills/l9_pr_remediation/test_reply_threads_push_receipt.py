"""reply_threads --push-receipt: `Fixed in` replies post only after the one push landed.

Real repository with a real bare origin (the citation check reads it); only the gh
transport is faked, serving the live PR head and its commit list.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "skills" / "l9-pr-remediation" / "scripts"))

import protocol  # noqa: E402
import reply_threads  # noqa: E402

ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
}
SLUG = "o/r"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True, env=ENV
    ).stdout.strip()


@pytest.fixture()
def pushed(tmp_path: Path) -> dict[str, Any]:
    """A checkout whose remediation commit is on origin."""
    origin, work = tmp_path / "origin.git", tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    git(work, "remote", "add", "origin", str(origin))
    (work / "a.py").write_text("x = 1\n", encoding="utf-8")
    git(work, "add", "a.py")
    git(work, "commit", "-q", "-m", "fix: f1")
    git(work, "push", "-q", "origin", "main")
    return {"path": work, "sha": git(work, "rev-parse", "HEAD")}


def _commit(sha: str, message: str, parents: list[str]) -> dict[str, Any]:
    return {"sha": sha, "commit": {"message": message}, "parents": [{"sha": p} for p in parents]}


@pytest.fixture()
def live(monkeypatch: pytest.MonkeyPatch, pushed: dict[str, Any]) -> dict[str, Any]:
    trailer = protocol.cycle_trailer(SLUG, 7, 1)
    state: dict[str, Any] = {
        "head": pushed["sha"],
        "commits": [_commit(pushed["sha"], f"fix: f1\n\n{trailer}\n", ["0" * 40])],
        "calls": [],
        "bodies": [],
    }

    def fake(argv: list[str], *, input_text: str | None = None) -> str:
        state["calls"].append(argv)
        state["bodies"].append(input_text or "")
        joined = " ".join(argv)
        if "/pulls/7/commits" in joined:
            return json.dumps(state["commits"])
        if "/pulls/" in joined and "/comments" not in joined and "/resolve" not in joined:
            return json.dumps({"number": 7, "head": {"sha": state["head"]}})
        if joined.rstrip().endswith("/comments") or "/comments --paginate" in joined:
            return json.dumps([{"id": 1, "node_id": "PRRT_abc", "resolved": True}])
        if "/resolve" in joined:
            return json.dumps({"comment_ids": [1], "resolved": True})
        return "{}"

    monkeypatch.setattr(reply_threads, "_run_gh", fake)
    monkeypatch.setenv("GH_GRAPHQL_UNSUPPORTED", "1")
    return state


def _receipt(tmp_path: Path, sha: str, fix_ids: list[str]) -> Path:
    path = tmp_path / "cycle-7.json"
    path.write_text(
        json.dumps(
            {
                "schema": protocol.CYCLE_RECEIPT_SCHEMA,
                "repo": SLUG,
                "pr": 7,
                "cycle": 1,
                "branch": "feat",
                "head_before": "b" * 40,
                "commit_sha": sha,
                "fix_ids": fix_ids,
                "paths": ["a.py"],
                "publish": "make pr",
            }
        ),
        encoding="utf-8",
    )
    return path


def _ledger(tmp_path: Path, commit: str, finding: str = "f1") -> Path:
    path = tmp_path / "threads.json"
    thread = {
        "comment_id": 1,
        "inspected": True,
        "disposition": "fixed",
        "finding": finding,
        "body": "**Fixed** — wrapped the long line.",
        "path": "a.py",
    }
    path.write_text(
        json.dumps({"cycle": 1, "commit": commit, "prs": [{"number": 7, "threads": [thread]}]}),
        encoding="utf-8",
    )
    return path


def _run(ledger: Path, repo: Path, *extra: str) -> int:
    return reply_threads.main(
        ["--repo", SLUG, "--input", str(ledger), "--repo-path", str(repo), *extra]
    )


def _wrote(calls: list[list[str]]) -> bool:
    return any("/replies" in " ".join(a) or "/issues/" in " ".join(a) for a in calls)


def test_posts_when_the_one_push_landed(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any]
) -> None:
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    ledger = _ledger(tmp_path, pushed["sha"])
    assert _run(ledger, pushed["path"], "--push-receipt", str(receipt)) == 0
    assert _wrote(live["calls"])
    # 6.2.0: thread replies are the only output; no summary comment by default.
    assert not any("/issues/" in " ".join(argv) for argv in live["calls"])


def test_an_operator_summary_names_the_receipt_commit(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any]
) -> None:
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    ledger = _ledger(tmp_path, pushed["sha"])
    assert _run(ledger, pushed["path"], "--push-receipt", str(receipt), "--with-summary") == 0
    summaries = [
        body
        for argv, body in zip(live["calls"], live["bodies"], strict=True)
        if "/issues/" in " ".join(argv)
    ]
    assert summaries and pushed["sha"] in summaries[0]


def test_refuses_when_the_live_head_is_not_the_receipt_commit(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any], capsys: Any
) -> None:
    live["head"] = "e" * 40
    live["commits"].append(_commit("e" * 40, "fix: a second commit", [pushed["sha"]]))
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    with pytest.raises(SystemExit) as exc:
        _run(_ledger(tmp_path, pushed["sha"]), pushed["path"], "--push-receipt", str(receipt))
    assert exc.value.code == 1
    assert not _wrote(live["calls"])
    assert "live head" in capsys.readouterr().err


def test_accepts_the_gate_writer_rewrite_commit_on_top(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any]
) -> None:
    live["head"] = "d" * 40
    live["commits"].append(_commit("d" * 40, protocol.GATE_WRITER_SUBJECT, [pushed["sha"]]))
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    ledger = _ledger(tmp_path, pushed["sha"])
    assert _run(ledger, pushed["path"], "--push-receipt", str(receipt)) == 0


def test_refuses_a_fixed_thread_whose_finding_the_commit_did_not_fix(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any], capsys: Any
) -> None:
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    ledger = _ledger(tmp_path, pushed["sha"], finding="f9")
    with pytest.raises(SystemExit) as exc:
        _run(ledger, pushed["path"], "--push-receipt", str(receipt))
    assert exc.value.code == 1
    assert live["calls"] == [], "refused before any GitHub call"
    assert "did not fix" in capsys.readouterr().err


def test_refuses_a_claimed_commit_without_a_receipt(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any], capsys: Any
) -> None:
    with pytest.raises(SystemExit) as exc:
        _run(_ledger(tmp_path, pushed["sha"]), pushed["path"])
    assert exc.value.code == 1
    assert live["calls"] == []
    assert "--push-receipt" in capsys.readouterr().err


def test_refuses_a_receipt_for_another_repository(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any]
) -> None:
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    doc = json.loads(receipt.read_text(encoding="utf-8"))
    doc["repo"] = "other/repo"
    receipt.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(SystemExit):
        _run(_ledger(tmp_path, pushed["sha"]), pushed["path"], "--push-receipt", str(receipt))
    assert live["calls"] == []


# --- T9: a catch-up merged from the base after the push keeps the receipt valid ----
# #2198 shape: the cycle commit 0a85d8be, then update-branch merged main on top
# (head 3fb16aae). The base parent is not one of the PR's commits.
CYCLE_2198 = "0a85d8be" + "0" * 32
HEAD_2198 = "3fb16aae" + "0" * 32
BASE_2198 = "9b" * 20


def _shape_2198(extra: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    return [
        _commit("1" * 40, "feat: the PR's own work", ["5" * 40]),
        _commit(CYCLE_2198, "fix: cycle 1", ["1" * 40]),
        _commit(HEAD_2198, "Merge branch 'main' into feat", [CYCLE_2198, BASE_2198]),
        *(extra or []),
    ]


def test_base_merge_chain_names_the_catch_up_merge() -> None:
    assert protocol.base_merge_chain(CYCLE_2198, HEAD_2198, _shape_2198()) == [HEAD_2198]
    assert protocol.base_merge_chain(CYCLE_2198, CYCLE_2198, _shape_2198()) == []


def test_accepts_a_base_merge_whose_files_the_base_changed() -> None:
    evidence = {HEAD_2198: {"changed": ["b.py"], "base_changed": ["b.py", "c.py"]}}
    assert protocol.published_head_matches(CYCLE_2198, HEAD_2198, _shape_2198(), evidence)


def test_refuses_a_base_merge_without_file_evidence() -> None:
    assert not protocol.published_head_matches(CYCLE_2198, HEAD_2198, _shape_2198())


def test_refuses_a_merge_that_changes_a_file_the_base_did_not() -> None:
    evidence = {HEAD_2198: {"changed": ["a.py", "b.py"], "base_changed": ["b.py"]}}
    assert not protocol.published_head_matches(CYCLE_2198, HEAD_2198, _shape_2198(), evidence)


def test_refuses_a_merge_of_another_pr_commit() -> None:
    """A merge whose second parent is one of the PR's own commits is not from the base."""
    commits = _shape_2198()
    commits[2] = _commit(HEAD_2198, "Merge side branch", [CYCLE_2198, "1" * 40])
    evidence = {HEAD_2198: {"changed": [], "base_changed": []}}
    assert not protocol.published_head_matches(CYCLE_2198, HEAD_2198, commits, evidence)


def test_refuses_a_fix_commit_after_the_base_merge() -> None:
    later = "7" * 40
    commits = _shape_2198([_commit(later, "fix: second commit", [HEAD_2198])])
    evidence = {HEAD_2198: {"changed": ["b.py"], "base_changed": ["b.py"]}}
    assert not protocol.published_head_matches(CYCLE_2198, later, commits, evidence)


def test_accepts_a_base_merge_over_the_gate_writer_commit() -> None:
    writer = "d" * 40
    commits = [
        _commit(CYCLE_2198, "fix: cycle 1", ["1" * 40]),
        _commit(writer, protocol.GATE_WRITER_SUBJECT, [CYCLE_2198]),
        _commit(HEAD_2198, "Merge branch 'main'", [writer, BASE_2198]),
    ]
    evidence = {HEAD_2198: {"changed": ["b.py"], "base_changed": ["b.py"]}}
    assert protocol.published_head_matches(CYCLE_2198, HEAD_2198, commits, evidence)


def _serve_merge(
    monkeypatch: pytest.MonkeyPatch,
    live: dict[str, Any],
    changed: list[str] | dict[str, list[str]],
    base: list[str],
) -> None:
    """Serve REST commits/{sha} (per sha) and compare (the base delta) to reply_threads."""
    inner = reply_threads._run_gh
    by_sha = changed if isinstance(changed, dict) else {HEAD_2198: changed}

    def fake(argv: list[str], *, input_text: str | None = None) -> str:
        joined = " ".join(argv)
        if "/compare/" in joined:
            live["calls"].append(argv)
            live["bodies"].append("")
            return json.dumps({"files": [{"filename": f} for f in base]})
        for sha, files in by_sha.items():
            if f"/commits/{sha}" in joined:
                live["calls"].append(argv)
                live["bodies"].append("")
                return json.dumps({"sha": sha, "files": [{"filename": f} for f in files]})
        return inner(argv, input_text=input_text)

    monkeypatch.setattr(reply_threads, "_run_gh", fake)


def test_posts_after_update_branch_merged_the_base_on_top(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    live["head"] = HEAD_2198
    live["commits"].append(_commit(HEAD_2198, "Merge branch 'main'", [pushed["sha"], BASE_2198]))
    _serve_merge(monkeypatch, live, ["b.py"], ["b.py"])
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    assert (
        _run(_ledger(tmp_path, pushed["sha"]), pushed["path"], "--push-receipt", str(receipt)) == 0
    )
    assert _wrote(live["calls"])


def test_refuses_when_the_base_merge_carries_pr_edits(
    tmp_path: Path,
    pushed: dict[str, Any],
    live: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: Any,
) -> None:
    live["head"] = HEAD_2198
    live["commits"].append(_commit(HEAD_2198, "Merge branch 'main'", [pushed["sha"], BASE_2198]))
    _serve_merge(monkeypatch, live, ["a.py", "b.py"], ["b.py"])
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    with pytest.raises(SystemExit):
        _run(_ledger(tmp_path, pushed["sha"]), pushed["path"], "--push-receipt", str(receipt))
    assert not _wrote(live["calls"])
    assert "merges from the base" in capsys.readouterr().err


# --- T9b: the real #2198 graph, three merges -------------------------------------
# head_before da1db115 -> cycle 0a85d8be.
# 2a9339da = merge(da1db115, main)        update-branch pushed while the lane worked
# 0a0a6dbf = merge(0a85d8be, main)        the lane's local merge of origin/main
# 3fb16aae = merge(0a0a6dbf, 2a9339da)    make pr push recovery joining the remote
BEFORE_R = "da1db115" + "0" * 32
CYCLE_R = "0a85d8be" + "0" * 32
UPDATE_R = "2a9339da" + "0" * 32
LOCAL_R = "0a0a6dbf" + "0" * 32
HEAD_R = "3fb16aae" + "0" * 32
MAIN_R = "aec0a665" + "0" * 32


def _real_2198(cycle: str = CYCLE_R, before: str = BEFORE_R) -> list[dict[str, Any]]:
    return [
        _commit(before, "feat: the PR's own work", ["5" * 40]),
        _commit(cycle, "fix: cycle 1", [before]),
        _commit(UPDATE_R, "Merge branch 'main' into feat", [before, MAIN_R]),
        _commit(LOCAL_R, "Merge remote-tracking branch 'origin/main'", [cycle, MAIN_R]),
        _commit(HEAD_R, "Merge branch 'feat' of origin", [LOCAL_R, UPDATE_R]),
    ]


def _real_evidence(join_changed: list[str] | None = None) -> dict[str, dict[str, Any]]:
    return {
        HEAD_R: {"changed": join_changed or []},
        LOCAL_R: {"changed": ["b.py"], "base_changed": ["b.py", "c.py"]},
        UPDATE_R: {"changed": ["b.py", "c.py"], "base_changed": ["b.py", "c.py"]},
    }


def test_real_2198_plan_names_the_join_and_both_base_merges() -> None:
    plan = protocol.base_merge_plan(CYCLE_R, HEAD_R, _real_2198(), BEFORE_R)
    assert plan == [
        {"sha": HEAD_R, "kind": "join", "side": [UPDATE_R]},
        {"sha": UPDATE_R, "kind": "base", "side": []},
        {"sha": LOCAL_R, "kind": "base", "side": []},
    ]


def test_accepts_the_real_2198_three_merge_head() -> None:
    assert protocol.published_head_matches(
        CYCLE_R, HEAD_R, _real_2198(), _real_evidence(), BEFORE_R
    )


def test_refuses_the_join_without_head_before() -> None:
    """Without the receipt's head_before the side line cannot be proven base-only."""
    assert not protocol.published_head_matches(CYCLE_R, HEAD_R, _real_2198(), _real_evidence())


def test_refuses_a_join_whose_side_line_starts_elsewhere() -> None:
    assert not protocol.published_head_matches(
        CYCLE_R, HEAD_R, _real_2198(), _real_evidence(), "9" * 40
    )


def test_refuses_a_join_that_changes_a_pr_file() -> None:
    """The join may only bring in what the side line's base merges brought."""
    assert not protocol.published_head_matches(
        CYCLE_R, HEAD_R, _real_2198(), _real_evidence(["a.py"]), BEFORE_R
    )


def test_refuses_a_side_merge_that_changes_a_pr_file() -> None:
    evidence = _real_evidence()
    evidence[UPDATE_R] = {"changed": ["a.py", "b.py"], "base_changed": ["b.py"]}
    assert not protocol.published_head_matches(CYCLE_R, HEAD_R, _real_2198(), evidence, BEFORE_R)


def test_refuses_a_side_line_carrying_a_non_merge_commit() -> None:
    commits = _real_2198()
    commits[2] = _commit(UPDATE_R, "fix: edit on the remote branch", [BEFORE_R])
    assert not protocol.published_head_matches(CYCLE_R, HEAD_R, commits, _real_evidence(), BEFORE_R)


def test_validate_cycle_publish_passes_head_before_through() -> None:
    receipt = {
        "schema": protocol.CYCLE_RECEIPT_SCHEMA,
        "repo": SLUG,
        "pr": 7,
        "cycle": 1,
        "head_before": BEFORE_R,
        "commit_sha": CYCLE_R,
        "fix_ids": ["f1"],
        "publish": "make pr",
    }
    commits = _real_2198()
    commits[1] = _commit(
        CYCLE_R, f"fix: cycle 1\n\n{protocol.cycle_trailer(SLUG, 7, 1)}\n", [BEFORE_R]
    )
    assert (
        protocol.validate_cycle_publish(
            receipt, live_head=HEAD_R, pr_commits=commits, merge_files=_real_evidence()
        )
        == []
    )


def test_posts_on_the_real_2198_shape_end_to_end(
    tmp_path: Path, pushed: dict[str, Any], live: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    before = "b" * 40  # the receipt's head_before
    live["head"] = HEAD_R
    live["commits"] = [
        _commit(before, "feat: the PR's own work", ["5" * 40]),
        live["commits"][0],
        _commit(UPDATE_R, "Merge branch 'main' into feat", [before, MAIN_R]),
        _commit(LOCAL_R, "Merge origin/main", [pushed["sha"], MAIN_R]),
        _commit(HEAD_R, "Merge branch 'feat' of origin", [LOCAL_R, UPDATE_R]),
    ]
    _serve_merge(monkeypatch, live, {HEAD_R: [], LOCAL_R: ["b.py"], UPDATE_R: ["b.py"]}, ["b.py"])
    receipt = _receipt(tmp_path, pushed["sha"], ["f1"])
    assert (
        _run(_ledger(tmp_path, pushed["sha"]), pushed["path"], "--push-receipt", str(receipt)) == 0
    )
    assert _wrote(live["calls"])
