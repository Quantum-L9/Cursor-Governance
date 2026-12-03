"""closeout_prune.py: ledgered close-out deletions, exercised through its CLI.

Every case runs the real script (``python -I``) against real temporary git
repositories: a bare origin, a clone, branches merged and unmerged, clean and
dirty worktrees, and gate receipts of each shape. The PR-merged path uses a
stub ``gh`` on PATH that answers the REST pulls query.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "closeout_prune.py"

GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}


def _env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {**os.environ, **GIT_ENV}
    env.pop("WS", None)
    env.update(extra or {})
    return env


def git(repo: Path, *argv: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *argv],
        capture_output=True,
        text=True,
        env=_env(),
        check=True,
    )
    return proc.stdout.strip()


def run_cli(*argv: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPT), *argv],
        capture_output=True,
        text=True,
        env=_env(env),
        check=False,
    )


def ledger_lines(root: Path) -> list[dict]:
    path = root / ".l9" / "pr" / "closeout-ledger.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


# ---------------------------------------------------------------------------
# receipt
# ---------------------------------------------------------------------------


def _receipt(ws: Path, **fields: object) -> Path:
    doc = {
        "schema": "l9.pr_gate_failure.v2",
        "failed_nodes": [],
        "failed_hooks": [],
        "dirty_paths": [],
        "failure_class": "unknown",
        "message": "STOP LOOPING: do not re-run the full gate.",
    }
    doc.update(fields)
    path = ws / ".l9" / "pr" / "gate-failure.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def ws(tmp_path: Path) -> Path:
    root = tmp_path / "ws"
    root.mkdir()
    # A neighbour file the command must never touch.
    (root / ".l9" / "pr").mkdir(parents=True)
    (root / ".l9" / "pr" / "last-gate.log").write_text("log\n", encoding="utf-8")
    return root


def test_receipt_dry_run_removes_nothing(ws: Path) -> None:
    receipt = _receipt(ws)
    proc = run_cli("receipt", "--workspace", str(ws))
    assert proc.returncode == 0, proc.stderr
    assert "WOULD REMOVE" in proc.stdout and "DRY RUN" in proc.stdout
    assert receipt.is_file()
    assert ledger_lines(ws) == []


def test_receipt_environment_block_removed_and_ledgered(ws: Path) -> None:
    receipt = _receipt(ws)
    digest = hashlib.sha256(receipt.read_bytes()).hexdigest()
    proc = run_cli("receipt", "--workspace", str(ws), "--apply")
    assert proc.returncode == 0, proc.stderr
    assert not receipt.exists()
    assert (ws / ".l9" / "pr" / "last-gate.log").read_text(encoding="utf-8") == "log\n"
    [entry] = ledger_lines(ws)
    assert entry["action"] == "removed"
    assert entry["verdict"] == "environment"
    assert entry["sha256"] == digest
    assert "reason" not in entry


@pytest.mark.parametrize(
    "field,value",
    [
        ("failed_nodes", ["tests/test_x.py::test_y"]),
        ("failed_hooks", ["ruff"]),
        ("dirty_paths", ["ops/scripts/foo.py"]),
    ],
)
def test_receipt_red_is_refused_without_reason(ws: Path, field: str, value: list[str]) -> None:
    receipt = _receipt(ws, **{field: value})
    before = receipt.read_bytes()
    dry = run_cli("receipt", "--workspace", str(ws))
    assert dry.returncode == 0 and "KEEP" in dry.stdout
    proc = run_cli("receipt", "--workspace", str(ws), "--apply")
    assert proc.returncode == 1
    assert "REFUSED" in proc.stdout
    assert receipt.read_bytes() == before
    [entry] = ledger_lines(ws)
    assert entry["action"] == "refused"
    assert entry["verdict"] == "red"
    assert entry["sha256"] == hashlib.sha256(before).hexdigest()


def test_receipt_red_removed_with_reason_and_ledgered(ws: Path) -> None:
    receipt = _receipt(ws, failed_nodes=["tests/test_x.py::test_y"], failure_class="pytest")
    digest = hashlib.sha256(receipt.read_bytes()).hexdigest()
    reason = "test fixed in abc123; receipt describes a superseded tree"
    proc = run_cli("receipt", "--workspace", str(ws), "--apply", "--reason", reason)
    assert proc.returncode == 0, proc.stderr
    assert not receipt.exists()
    [entry] = ledger_lines(ws)
    assert entry["action"] == "removed"
    assert entry["verdict"] == "red"
    assert entry["reason"] == reason
    assert entry["sha256"] == digest


@pytest.mark.parametrize(
    "content",
    ["not json\n", "[]\n", json.dumps({"failed_hooks": [], "dirty_paths": []})],
)
def test_receipt_unknown_shape_is_refused(ws: Path, content: str) -> None:
    path = ws / ".l9" / "pr" / "gate-failure.json"
    path.write_text(content, encoding="utf-8")
    proc = run_cli("receipt", "--workspace", str(ws), "--apply")
    assert proc.returncode == 1
    assert path.read_text(encoding="utf-8") == content
    assert ledger_lines(ws)[0]["verdict"] == "unknown"


def test_receipt_empty_reason_is_rejected(ws: Path) -> None:
    receipt = _receipt(ws, failed_hooks=["ruff"])
    proc = run_cli("receipt", "--workspace", str(ws), "--apply", "--reason", "  ")
    assert proc.returncode == 2
    assert receipt.is_file()
    assert ledger_lines(ws) == []


def test_receipt_absent_is_a_no_op(ws: Path) -> None:
    proc = run_cli("receipt", "--workspace", str(ws), "--apply")
    assert proc.returncode == 0
    assert "no gate receipt" in proc.stdout
    assert ledger_lines(ws) == []


# ---------------------------------------------------------------------------
# branches
# ---------------------------------------------------------------------------


def _commit(repo: Path, name: str) -> str:
    (repo / name).write_text(f"{name}\n", encoding="utf-8")
    git(repo, "add", "--", name)
    git(repo, "commit", "-q", "-m", name)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    origin = tmp_path / "origin.git"
    subprocess.run(
        ["git", "init", "-q", "--bare", "-b", "main", str(origin)], env=_env(), check=True
    )
    repo = tmp_path / "repo"
    subprocess.run(["git", "clone", "-q", str(origin), str(repo)], env=_env(), check=True)
    git(repo, "checkout", "-q", "-b", "main")
    _commit(repo, "base.txt")
    git(repo, "push", "-q", "-u", "origin", "main")
    git(repo, "remote", "set-head", "origin", "main")
    return repo


def _merged_branch(repo: Path, name: str) -> str:
    git(repo, "branch", name, "main")
    git(repo, "switch", "-q", name)
    tip = _commit(repo, f"{name.replace('/', '_')}.txt")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", name)
    git(repo, "push", "-q", "origin", "main")
    return tip


def _unmerged_branch(repo: Path, name: str) -> str:
    git(repo, "branch", name, "main")
    git(repo, "switch", "-q", name)
    tip = _commit(repo, f"{name.replace('/', '_')}.txt")
    git(repo, "switch", "-q", "main")
    return tip


def _rows(proc: subprocess.CompletedProcess[str]) -> dict[str, dict]:
    assert proc.stdout, proc.stderr
    return {row["branch"]: row for row in json.loads(proc.stdout)["branches"]}


def _branches(repo: Path) -> set[str]:
    return set(git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").split())


def test_branches_dry_run_lists_and_removes_nothing(clone: Path, tmp_path: Path) -> None:
    _merged_branch(clone, "agent/a/done")
    wt = tmp_path / "wt-done"
    git(clone, "worktree", "add", "-q", str(wt), "agent/a/done")
    _unmerged_branch(clone, "agent/a/wip")
    proc = run_cli("branches", "--repo", str(clone), "--no-pr-lookup")
    assert proc.returncode == 0, proc.stderr
    assert "WOULD DELETE: agent/a/done" in proc.stdout
    assert f"WOULD REMOVE worktree: {wt}" in proc.stdout
    assert "KEEP: agent/a/wip" in proc.stdout
    assert "KEEP: main" in proc.stdout
    assert "DRY RUN" in proc.stdout
    assert _branches(clone) == {"main", "agent/a/done", "agent/a/wip"}
    assert wt.is_dir()
    assert ledger_lines(clone) == []


def test_branches_apply_deletes_only_merged_clean(clone: Path, tmp_path: Path) -> None:
    _merged_branch(clone, "agent/a/done")
    clean_wt = tmp_path / "wt-done"
    git(clone, "worktree", "add", "-q", str(clean_wt), "agent/a/done")

    _merged_branch(clone, "claude/dirty")
    dirty_wt = tmp_path / "wt-dirty"
    git(clone, "worktree", "add", "-q", str(dirty_wt), "claude/dirty")
    (dirty_wt / "scratch.txt").write_text("unsaved\n", encoding="utf-8")

    _merged_branch(clone, "claude/modified")
    mod_wt = tmp_path / "wt-mod"
    git(clone, "worktree", "add", "-q", str(mod_wt), "claude/modified")
    (mod_wt / "base.txt").write_text("edited\n", encoding="utf-8")

    _unmerged_branch(clone, "agent/a/wip")
    wip_wt = tmp_path / "wt-wip"
    git(clone, "worktree", "add", "-q", str(wip_wt), "agent/a/wip")

    proc = run_cli("branches", "--repo", str(clone), "--no-pr-lookup", "--apply", "--json")
    assert proc.returncode == 0, proc.stderr
    rows = _rows(proc)

    assert rows["agent/a/done"]["action"] == "deleted"
    assert not clean_wt.exists()

    assert rows["claude/dirty"]["action"] == "keep"
    assert "untracked" in rows["claude/dirty"]["reason"]
    assert (dirty_wt / "scratch.txt").is_file()

    assert rows["claude/modified"]["action"] == "keep"
    assert (mod_wt / "base.txt").read_text(encoding="utf-8") == "edited\n"

    assert rows["agent/a/wip"]["action"] == "keep"
    assert "not merged" in rows["agent/a/wip"]["reason"]
    assert wip_wt.is_dir()

    assert rows["main"]["action"] == "keep"
    assert "default branch" in rows["main"]["reason"]

    assert _branches(clone) == {"main", "claude/dirty", "claude/modified", "agent/a/wip"}

    ledger = ledger_lines(clone)
    assert [(e["kind"], e["action"], e.get("branch")) for e in ledger] == [
        ("worktree", "removed", "agent/a/done"),
        ("branch", "deleted", "agent/a/done"),
    ]
    assert ledger[0]["path"] == str(clean_wt)


def test_branches_keeps_current_branch(clone: Path) -> None:
    _merged_branch(clone, "agent/a/here")
    git(clone, "switch", "-q", "agent/a/here")
    proc = run_cli("branches", "--repo", str(clone), "--no-pr-lookup", "--apply", "--json")
    assert proc.returncode == 0, proc.stderr
    rows = _rows(proc)
    assert rows["agent/a/here"]["action"] == "keep"
    assert "current branch" in rows["agent/a/here"]["reason"]
    assert "agent/a/here" in _branches(clone)


def _stub_gh(tmp_path: Path, payload: object, *, exit_code: int = 0) -> dict[str, str]:
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    data = tmp_path / "gh-payload.json"
    data.write_text(json.dumps(payload), encoding="utf-8")
    calls = tmp_path / "gh-calls.txt"
    gh = bindir / "gh"
    gh.write_text(
        f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{calls}"\ncat "{data}"\nexit {exit_code}\n',
        encoding="utf-8",
    )
    gh.chmod(0o755)
    return {"PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}"}


def test_branches_pr_merged_at_tip_is_deleted(clone: Path, tmp_path: Path) -> None:
    # A squash-merged PR: the tip is not an ancestor of main, but the PR merged at
    # exactly this tip and the branch's upstream (its pushed head) holds it, so
    # `git branch -d` accepts it.
    tip = _unmerged_branch(clone, "claude/squashed")
    git(clone, "push", "-q", "-u", "origin", "claude/squashed")
    env = _stub_gh(
        tmp_path,
        [{"number": 7, "merged_at": "2026-12-01T00:00:00Z", "head": {"sha": tip}}],
    )
    proc = run_cli(
        "branches", "--repo", str(clone), "--github-repo", "acme/demo", "--apply", "--json", env=env
    )
    assert proc.returncode == 0, proc.stderr
    rows = _rows(proc)
    assert rows["claude/squashed"]["action"] == "deleted"
    assert "PR #7" in rows["claude/squashed"]["reason"]
    calls = (tmp_path / "gh-calls.txt").read_text(encoding="utf-8")
    assert "api -X GET repos/acme/demo/pulls" in calls
    assert "head=acme:claude/squashed" in calls
    assert "state=closed" in calls


def test_branches_pr_merged_but_git_d_would_refuse_is_kept(clone: Path, tmp_path: Path) -> None:
    tip = _unmerged_branch(clone, "claude/squashed-local")
    env = _stub_gh(
        tmp_path,
        [{"number": 8, "merged_at": "2026-12-01T00:00:00Z", "head": {"sha": tip}}],
    )
    proc = run_cli(
        "branches", "--repo", str(clone), "--github-repo", "acme/demo", "--apply", "--json", env=env
    )
    assert proc.returncode == 0, proc.stderr
    row = _rows(proc)["claude/squashed-local"]
    assert row["action"] == "keep"
    assert "git branch -d` would refuse" in row["reason"]
    assert "claude/squashed-local" in _branches(clone)


def test_branches_pr_merged_at_older_head_is_kept(clone: Path, tmp_path: Path) -> None:
    _unmerged_branch(clone, "claude/moved")
    env = _stub_gh(
        tmp_path,
        [{"number": 9, "merged_at": "2026-12-01T00:00:00Z", "head": {"sha": "0" * 40}}],
    )
    proc = run_cli(
        "branches", "--repo", str(clone), "--github-repo", "acme/demo", "--apply", "--json", env=env
    )
    row = _rows(proc)["claude/moved"]
    assert row["action"] == "keep"
    assert "commits beyond" in row["reason"]


def test_branches_gh_failure_is_unknown_and_kept(clone: Path, tmp_path: Path) -> None:
    _unmerged_branch(clone, "claude/unknown")
    env = _stub_gh(tmp_path, {"message": "boom"}, exit_code=1)
    proc = run_cli(
        "branches", "--repo", str(clone), "--github-repo", "acme/demo", "--apply", "--json", env=env
    )
    assert proc.returncode == 0, proc.stderr
    row = _rows(proc)["claude/unknown"]
    assert row["action"] == "keep"
    assert "UNKNOWN" in row["reason"]
    assert "claude/unknown" in _branches(clone)


def test_make_target_is_registered_in_maintenance_fragment() -> None:
    text = (ROOT / "ops" / "make" / "maintenance.mk").read_text(encoding="utf-8")
    for target in ("closeout-prune-receipt", "closeout-prune-branches"):
        assert f"\t{target}" in text, f"{target} missing from L9_TARGETS"
        assert f"\n{target}:\n" in text, f"{target} has no recipe"
    assert "closeout_prune.py" in text
