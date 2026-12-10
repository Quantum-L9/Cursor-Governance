"""ARCHIVE-CHECK (campaign ci-core-analyze-01): archive on a real branch inventory.

Spec: docs/campaigns/ci-core-analyze-01/lanes/ARCHIVE-CHECK.md.

The CTO archive sweep trusted the host ``unpushed_work`` flag, which counts a merged local
branch whose remote was deleted as unpushed (confirmed on session_01X2K62GCmude1UGE8b6cdPV).
``ops/autonomy/branch_inventory.py`` inventories every local branch and worktree against a
fresh mirror of origin, and ``cto_campaign.py pool reconcile --inventory`` gates on it.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
AUTONOMY = ROOT / "ops" / "autonomy"
SCRIPT = AUTONOMY / "branch_inventory.py"
sys.path.insert(0, str(AUTONOMY))

import branch_inventory  # noqa: E402
import cto_campaign  # noqa: E402

IDENTITY = ("-c", "user.email=t@example.com", "-c", "user.name=t", "-c", "init.defaultBranch=main")


def git(cwd: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", *IDENTITY, *args], cwd=cwd, capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def commit(repo: Path, name: str, text: str = "x\n") -> str:
    (repo / name).write_text(text, encoding="utf-8")
    git(repo, "add", "--", name)
    git(repo, "commit", "-q", "-m", f"add {name}")
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A clone of a bare origin with one commit on main, pushed."""
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", str(origin))
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(origin), str(clone))
    commit(clone, "README.md")
    git(clone, "push", "-q", "origin", "HEAD:main")
    git(clone, "branch", "--set-upstream-to=origin/main")
    return clone


def _branch(report: dict[str, Any], name: str) -> dict[str, Any]:
    (entry,) = [b for b in report["branches"] if b["branch"] == name]
    return entry


def _merged_branch_with_remote_deleted(repo: Path) -> None:
    """The false-positive shape: pushed, merged into main with a merge commit, remote
    branch deleted, local branch kept with its upstream config pointing at nothing."""
    git(repo, "switch", "-q", "-c", "agent/a/L1")
    commit(repo, "lane.txt")
    git(repo, "push", "-q", "-u", "origin", "agent/a/L1")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge L1", "agent/a/L1")
    git(repo, "push", "-q", "origin", "main")
    git(repo, "push", "-q", "origin", "--delete", "agent/a/L1")


def test_merged_branch_with_its_remote_deleted_is_clean(repo: Path) -> None:
    _merged_branch_with_remote_deleted(repo)
    report = branch_inventory.inventory(repo)
    lane = _branch(report, "agent/a/L1")
    assert lane["upstream"] == "gone"
    assert lane["status"] == "CLEAN" and lane["unpushed_commits"] == []
    assert report["clean"] is True and report["blocking"] == []


def test_branch_with_commits_on_no_origin_ref_is_unpushed(repo: Path) -> None:
    git(repo, "switch", "-q", "-c", "agent/a/L2")
    sha = commit(repo, "work.txt")
    report = branch_inventory.inventory(repo)
    lane = _branch(report, "agent/a/L2")
    assert lane["status"] == "UNPUSHED"
    assert lane["unpushed_commits"] == [sha]
    assert report["clean"] is False
    assert "branch agent/a/L2: UNPUSHED" in report["blocking"]


def test_upstream_gone_and_unmerged_is_unpushed(repo: Path) -> None:
    git(repo, "switch", "-q", "-c", "agent/a/L3")
    commit(repo, "lane3.txt")
    git(repo, "push", "-q", "-u", "origin", "agent/a/L3")
    git(repo, "push", "-q", "origin", "--delete", "agent/a/L3")
    lane = _branch(branch_inventory.inventory(repo), "agent/a/L3")
    assert lane["upstream"] == "gone" and lane["status"] == "UNPUSHED"


def test_branch_carried_by_another_origin_ref_is_clean(repo: Path) -> None:
    git(repo, "switch", "-q", "-c", "agent/a/L4")
    commit(repo, "lane4.txt")
    git(repo, "push", "-q", "origin", "agent/a/L4:refs/heads/elsewhere")
    assert _branch(branch_inventory.inventory(repo), "agent/a/L4")["status"] == "CLEAN"


def test_uncommitted_tracked_change_is_dirty(repo: Path) -> None:
    (repo / "README.md").write_text("changed\n", encoding="utf-8")
    report = branch_inventory.inventory(repo)
    (tree,) = report["worktrees"]
    assert tree["status"] == "DIRTY" and tree["dirty"] == ["README.md"]
    assert report["clean"] is False


def test_untracked_scratch_is_listed_and_does_not_block(repo: Path) -> None:
    (repo / "scratch").mkdir()
    (repo / "scratch" / "notes.txt").write_text("n\n", encoding="utf-8")
    report = branch_inventory.inventory(repo)
    (tree,) = report["worktrees"]
    assert tree["untracked"] == ["scratch/notes.txt"]
    assert tree["status"] == "CLEAN" and report["clean"] is True


def test_detached_worktree_with_an_unpushed_commit_is_unpushed(repo: Path) -> None:
    other = repo.parent / "wt"
    git(repo, "worktree", "add", "-q", "--detach", str(other))
    sha = commit(other, "detached.txt")
    report = branch_inventory.inventory(repo)
    (tree,) = [t for t in report["worktrees"] if t["path"] == str(other.resolve())]
    assert tree["branch"] is None and tree["status"] == "UNPUSHED"
    assert tree["unpushed_commits"] == [sha]


def test_unreachable_origin_fails_closed(repo: Path) -> None:
    git(repo, "remote", "set-url", "origin", str(repo.parent / "absent.git"))
    report = branch_inventory.inventory(repo)
    assert report["origin"]["status"] == "UNKNOWN"
    assert report["clean"] is False and "origin: UNKNOWN" in report["blocking"]


def test_report_is_machine_readable_and_deterministic(repo: Path) -> None:
    _merged_branch_with_remote_deleted(repo)
    git(repo, "switch", "-q", "-c", "agent/a/L2")
    commit(repo, "work.txt")
    (repo / "zz.txt").write_text("u\n", encoding="utf-8")
    (repo / "aa.txt").write_text("u\n", encoding="utf-8")

    def run() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(repo)], capture_output=True, text=True, check=False
        )

    first, second = run(), run()
    assert first.stdout == second.stdout
    assert first.returncode == second.returncode == 1
    payload = json.loads(first.stdout)
    assert payload["schema"] == "l9.branch-inventory/v1"
    names = [b["branch"] for b in payload["branches"]]
    assert names == sorted(names)
    assert payload["worktrees"][0]["untracked"] == ["aa.txt", "zz.txt"]
    assert first.stdout == json.dumps(payload, indent=2, sort_keys=True) + "\n"


def test_cli_exit_codes(repo: Path, tmp_path: Path) -> None:
    clean = subprocess.run([sys.executable, str(SCRIPT), str(repo)], capture_output=True)
    assert clean.returncode == 0
    not_repo = tmp_path / "plain"
    not_repo.mkdir()
    broken = subprocess.run(
        [sys.executable, str(SCRIPT), str(not_repo)], capture_output=True, text=True
    )
    assert broken.returncode == 2 and "error" in json.loads(broken.stdout)


# --- the CTO's archive gate: reconcile on the inventory, the host flag advisory --------------


@pytest.fixture
def ws(tmp_path: Path) -> Path:
    workspace = tmp_path / "campaign"
    workspace.mkdir()
    cto_campaign.init_campaign(
        workspace,
        campaign="c1",
        cto_session="session_cto",
        repos=["Quantum-L9/Cursor-Governance"],
        train=None,
        cadence_min=10,
        force=False,
        decision_prefix="C1-",
    )
    cto_campaign.pool_set(
        workspace, agent="a", session="s_a", lane=None, state="idle", prs=None, repo=None
    )
    return workspace


def test_reconcile_clears_a_host_false_positive_on_a_clean_inventory(ws: Path, repo: Path) -> None:
    _merged_branch_with_remote_deleted(repo)
    report = branch_inventory.inventory(repo)
    outcome = cto_campaign.reconcile_stand_down(
        ws,
        agent="a",
        final_line="CTO-STATUS: stood-down",
        unpushed=["agent/a/L1"],
        inventory=report,
    )
    assert outcome["reconciled"] and outcome["gaps"] == []
    assert outcome["host_unpushed_cleared_by_inventory"] == ["agent/a/L1"]
    assert cto_campaign.load_campaign(ws)["pool"][0]["state"] == "stood-down"


def test_reconcile_refuses_an_unclean_inventory_whatever_the_host_says(
    ws: Path, repo: Path
) -> None:
    git(repo, "switch", "-q", "-c", "agent/a/L2")
    commit(repo, "work.txt")
    outcome = cto_campaign.reconcile_stand_down(
        ws,
        agent="a",
        final_line="CTO-STATUS: stood-down",
        unpushed=[],
        inventory=branch_inventory.inventory(repo),
    )
    assert not outcome["reconciled"]
    assert "branch agent/a/L2: UNPUSHED" in outcome["gaps"][0]
    assert cto_campaign.load_campaign(ws)["pool"][0]["state"] == "idle"


def test_reconcile_cli_takes_the_inventory_file(ws: Path, repo: Path, tmp_path: Path) -> None:
    _merged_branch_with_remote_deleted(repo)
    report_path = tmp_path / "inventory.json"
    report_path.write_text(json.dumps(branch_inventory.inventory(repo)), encoding="utf-8")
    done = subprocess.run(
        [
            sys.executable,
            str(AUTONOMY / "cto_campaign.py"),
            "--workspace",
            str(ws),
            "pool",
            "reconcile",
            "--agent",
            "a",
            "--final-line",
            "CTO-STATUS: stood-down",
            "--unpushed",
            "agent/a/L1",
            "--inventory",
            str(report_path),
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, (done.stdout, done.stderr)


def test_cto_protocol_archives_only_on_a_clean_inventory() -> None:
    import yaml  # noqa: PLC0415

    doc = yaml.safe_load((ROOT / "governance" / "cto-mode" / "MODE.yaml").read_text("utf-8"))
    protocol = doc["operating_protocol"]
    rule = protocol["invariants"]["pool_legibility"]
    assert "archives only on a clean branch inventory" in rule
    assert "branch_inventory.py" in rule and "pool reconcile --inventory" in rule
    assert "unpushed_work flag is advisory only" in rule
    assert any(
        "only on a clean branch_inventory.py report" in step
        for step in protocol["check_in"]
        if isinstance(step, str)
    )


# --- auditor-contributed criteria (audit of PR #1642 @ adf70d4e, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). Lane task 2: "commits reachable from no origin ref are
# UNPUSHED", and the archive rule archives only on a clean report. A stash entry and a
# commit carried only by a local tag are commits on no origin ref, yet the inventory reports
# the clone clean, so archiving it discards that work. Each case passed as clean at the
# audited head. The producer satisfies these by changing the candidate, never by editing this
# section.
# AUDITOR-SECTION-BEGIN


def test_audit_a_stash_entry_is_not_clean(repo: Path) -> None:
    (repo / "README.md").write_text("unpushed edit\n", encoding="utf-8")
    git(repo, "stash", "-q")
    assert git(repo, "stash", "list")
    report = branch_inventory.inventory(repo)
    assert report["clean"] is False, report


def test_audit_a_commit_carried_only_by_a_local_tag_is_not_clean(repo: Path) -> None:
    commit(repo, "local_only.py", "y = 1\n")
    git(repo, "tag", "local-only")
    git(repo, "reset", "-q", "--hard", "HEAD~1")
    report = branch_inventory.inventory(repo)
    assert report["clean"] is False, report


def test_audit_a_pushed_tag_does_not_block(repo: Path) -> None:
    git(repo, "tag", "released")
    git(repo, "push", "-q", "origin", "released")
    assert branch_inventory.inventory(repo)["clean"] is True


# AUDITOR-SECTION-END


# --- auditor-contributed criteria, round 2 (re-audit of PR #1642 @ 414ee8d1, auditor
# session session_01X2K62G6jmAuLWXbkvyD69v). Lane task 2: commits reachable from no origin
# ref are UNPUSHED. Rule 49's SessionEnd preserve keeps a session's unpushed authored work
# on refs/l9/preserved/session/<id>; a commit held only there is reported clean at
# 414ee8d1, so an archive on that report discards exactly the work the preserve exists to
# keep. The producer satisfies this by changing the candidate, never by editing this
# section.
# AUDITOR-SECTION-2-BEGIN


def test_audit2_work_held_only_by_a_preserved_session_ref_is_not_clean(repo: Path) -> None:
    sha = commit(repo, "preserved.py", "z = 1\n")
    git(repo, "update-ref", "refs/l9/preserved/session/s-1", sha)
    git(repo, "reset", "-q", "--hard", "HEAD~1")
    report = branch_inventory.inventory(repo)
    assert report["clean"] is False, report


def test_audit2_a_preserved_ref_already_on_origin_does_not_block(repo: Path) -> None:
    git(repo, "update-ref", "refs/l9/preserved/session/s-2", "HEAD")
    assert branch_inventory.inventory(repo)["clean"] is True


# AUDITOR-SECTION-2-END
