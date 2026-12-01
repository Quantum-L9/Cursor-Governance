"""MQ-e acceptance, item 2: branch-hygiene skips GitHub's merge-queue refs.

Auditor-first (lane-h, CG-GOV-FRICTION-2026-12-01-v1). The builder never edits this file.
Spec: docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/
MQe_QUEUE_AWARE_PUBLISH_AND_BOARD.md.

A merge queue creates ``gh-readonly-queue/<base>/pr-<n>-<sha>`` branches. They are GitHub's,
never a session's: the classify step must not report them (stale, merged or squash-merged),
must not look up a PR for them, and the delete step can never reach them. Every other branch
is classified exactly as before. Like ``test_branch_hygiene_squash_merged.py``, this runs the
workflow's own classify script against a local origin with ``gh`` replaced by a stub.
"""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "branch-hygiene.yml"
REPO = "Quantum-L9/example"
FIXTURE_DATE = "2026-11-01T00:00:00Z"
QUEUE_PREFIX = "gh-readonly-queue/"


def _steps() -> dict[str, str]:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["branch-hygiene"]["steps"]
    return {step["name"]: step.get("run", "") for step in steps if "name" in step}


def _git(cwd: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_DATE": FIXTURE_DATE, "GIT_COMMITTER_DATE": FIXTURE_DATE}
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True, env=env
    ).stdout.strip()


def _commit(work: Path, name: str) -> str:
    (work / name).write_text(name, encoding="utf-8")
    _git(work, "add", name)
    _git(work, "commit", "-q", "-m", name)
    return _git(work, "rev-parse", "HEAD")


@pytest.fixture
def report(tmp_path: Path) -> dict[str, object]:
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.com")
    _git(work, "config", "user.name", "t")
    _commit(work, "base")
    _git(work, "push", "-q", "origin", "main")

    # A queue ref whose merge group already landed on main (ancestry-merged).
    _git(work, "checkout", "-q", "-b", "group-landed", "main")
    landed = _commit(work, "group-landed")
    _git(work, "push", "-q", "origin", f"HEAD:refs/heads/{QUEUE_PREFIX}main/pr-13-{landed}")
    _git(work, "checkout", "-q", "main")
    _git(work, "merge", "-q", "--ff-only", "group-landed")

    # A queue ref still building (not on main, old enough to be "stale").
    _git(work, "checkout", "-q", "-b", "group-building", "main")
    building = _commit(work, "group-building")
    _git(work, "push", "-q", "origin", f"HEAD:refs/heads/{QUEUE_PREFIX}main/pr-14-{building}")

    # Ordinary branches keep today's classification.
    _git(work, "checkout", "-q", "-b", "feat/merged", "main")
    _commit(work, "merged")
    _git(work, "push", "-q", "origin", "feat/merged")
    _git(work, "checkout", "-q", "main")
    _git(work, "merge", "-q", "--ff-only", "feat/merged")
    _git(work, "checkout", "-q", "-b", "feat/stale", "main")
    _commit(work, "stale")
    _git(work, "push", "-q", "origin", "feat/stale")
    _git(work, "checkout", "-q", "main")
    _git(work, "push", "-q", "origin", "main")

    calls = tmp_path / "gh-calls.txt"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "gh"
    # Records the head= of every PR lookup and reports no merged PR for any branch.
    stub.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "head = next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('head=')), '')\n"
        f"open({str(calls)!r}, 'a').write(head + '\\n')\n"
        "print('')\n",
        encoding="utf-8",
    )
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)

    summary = tmp_path / "summary.md"
    summary.touch()
    env = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path),
        "GH_TOKEN": "stub-token",
        "REPO": REPO,
        "STALE_DAYS": "0",
        "GITHUB_STEP_SUMMARY": str(summary),
    }
    proc = subprocess.run(
        ["bash", "-e", "-c", _steps()["Classify branches"]],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr

    def rows(name: str) -> list[str]:
        return [line.split("|")[0] for line in (work / name).read_text().splitlines() if line]

    return {
        "merged": rows("merged.txt"),
        "squash": rows("squash_merged.txt"),
        "unmerged": rows("unmerged.txt"),
        "lookup_failed": rows("pr_lookup_failed.txt"),
        "summary": summary.read_text(encoding="utf-8"),
        "lookups": [line for line in calls.read_text().splitlines() if line]
        if calls.exists()
        else [],
    }


def test_queue_refs_are_in_no_list(report: dict[str, object]) -> None:
    for key in ("merged", "squash", "unmerged", "lookup_failed"):
        leaked = [b for b in report[key] if str(b).startswith(QUEUE_PREFIX)]  # type: ignore[union-attr]
        assert leaked == [], (key, leaked)


def test_queue_refs_are_not_in_the_report(report: dict[str, object]) -> None:
    assert QUEUE_PREFIX not in str(report["summary"])


def test_no_pr_lookup_for_a_queue_ref(report: dict[str, object]) -> None:
    assert not [h for h in report["lookups"] if QUEUE_PREFIX in h]  # type: ignore[union-attr]


def test_a_landed_queue_ref_can_never_be_deleted(report: dict[str, object]) -> None:
    """The delete step reads merged.txt only, and a landed group is ancestry-merged."""
    assert "< merged.txt" in _steps()["Delete merged branches"]
    assert not [b for b in report["merged"] if str(b).startswith(QUEUE_PREFIX)]  # type: ignore[union-attr]


def test_ordinary_branches_are_classified_as_before(report: dict[str, object]) -> None:
    assert report["merged"] == ["feat/merged"]
    assert report["unmerged"] == ["feat/stale"]
    assert report["squash"] == []
    assert report["lookup_failed"] == []
    assert report["lookups"] == ["Quantum-L9:feat/stale"]
    assert (
        "merged: 1, squash-merged (report only): 0, stale-unmerged: 1, pr-lookup-failed: 0"
        in str(report["summary"])
    )
