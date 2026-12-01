"""branch-hygiene recognises squash-merged branches and only reports them.

The classify step lives inline in ``.github/workflows/branch-hygiene.yml``.
These tests run that exact script against a local origin with ``gh`` replaced
by a stub, so the workflow text is the subject under test (campaign
CG-GOV-FRICTION-2026-12-01-v1, lane G14, item C1). Deleting squash-merged
branches is decision D4 and is asserted absent.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "branch-hygiene.yml"
REPO = "Quantum-L9/example"


def _steps() -> dict[str, str]:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["branch-hygiene"]["steps"]
    return {step["name"]: step.get("run", "") for step in steps if "name" in step}


# Fixture commits carry a fixed past date. With STALE_DAYS=0 the workflow's
# cutoff is "now" and its test is a strict `ts < cutoff`, so a commit made in
# the same second as the run would otherwise read as fresh at random.
FIXTURE_DATE = "2026-11-01T00:00:00Z"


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
    """Build an origin with four branches, run the classify step, return its files."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.com")
    _git(work, "config", "user.name", "t")
    _commit(work, "base")
    _git(work, "push", "-q", "origin", "main")

    # Ancestry-merged: its commit is on main.
    _git(work, "checkout", "-q", "-b", "feat/ancestry")
    _commit(work, "ancestry")
    _git(work, "push", "-q", "origin", "feat/ancestry")
    _git(work, "checkout", "-q", "main")
    _git(work, "merge", "-q", "--ff-only", "feat/ancestry")

    # Squash-merged: main got a different commit; the merged PR's head is the tip.
    _git(work, "checkout", "-q", "-b", "feat/squashed", "main")
    squashed_tip = _commit(work, "squashed")
    _git(work, "push", "-q", "origin", "feat/squashed")

    # Pushed after merge: the merged PR's head is an older commit, not the tip.
    _git(work, "checkout", "-q", "-b", "feat/moved", "main")
    moved_old = _commit(work, "moved-1")
    _commit(work, "moved-2")
    _git(work, "push", "-q", "origin", "feat/moved")

    # Lookup fails: the API call for this branch errors.
    _git(work, "checkout", "-q", "-b", "feat/lookup-fails", "main")
    _commit(work, "lookup")
    _git(work, "push", "-q", "origin", "feat/lookup-fails")

    _git(work, "checkout", "-q", "main")
    _commit(work, "squash-merge-of-feat-squashed")
    _git(work, "push", "-q", "origin", "main")

    pulls = {
        "feat/squashed": [{"merged_at": "2026-12-01T00:00:00Z", "head": {"sha": squashed_tip}}],
        "feat/moved": [{"merged_at": "2026-12-01T00:00:00Z", "head": {"sha": moved_old}}],
    }
    pulls_file = tmp_path / "pulls.json"
    pulls_file.write_text(json.dumps(pulls), encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "gh"
    # Answers `gh api -X GET repos/$REPO/pulls -f head=owner:branch ... --jq ...`
    # with the merged heads, joined as the workflow's jq expression would.
    stub.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        "args = sys.argv[1:]\n"
        f"assert args[:4] == ['api', '-X', 'GET', 'repos/{REPO}/pulls'], args\n"
        "head = next(a.split('=', 1)[1] for a in args if a.startswith('head='))\n"
        f"assert head.startswith('{REPO.split('/')[0]}:'), head\n"
        "branch = head.split(':', 1)[1]\n"
        "if branch == 'feat/lookup-fails':\n"
        "    sys.exit('gh: HTTP 502')\n"
        f"pulls = json.load(open({str(pulls_file)!r})).get(branch, [])\n"
        "print(' '.join(p['head']['sha'] for p in pulls if p['merged_at']))\n",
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
        # Zero sends each unmerged fixture branch (dated FIXTURE_DATE) through
        # the stale check, so its classification is observable.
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
    }


def test_dry_run_report_lists_a_squash_merged_branch(report: dict[str, object]) -> None:
    assert report["squash"] == ["feat/squashed"]
    assert "| `feat/squashed` |" in str(report["summary"])
    assert "squash-merged (report only): 1" in str(report["summary"])


def test_ancestry_merge_is_still_merged(report: dict[str, object]) -> None:
    assert report["merged"] == ["feat/ancestry"]


def test_commits_after_the_merged_pr_are_not_squash_merged(report: dict[str, object]) -> None:
    assert "feat/moved" not in report["squash"]
    assert "feat/moved" not in report["merged"]
    assert "feat/moved" in report["unmerged"]


def test_a_failed_pr_lookup_is_reported_not_merged(report: dict[str, object]) -> None:
    assert report["lookup_failed"] == ["feat/lookup-fails"]
    assert "feat/lookup-fails" not in report["squash"]
    assert "feat/lookup-fails" not in report["merged"]
    assert "feat/lookup-fails" in report["unmerged"]


def test_squash_merged_branches_are_never_deleted() -> None:
    """Deletion reads the ancestry list only; deleting squash merges is D4."""
    delete = _steps()["Delete merged branches"]
    assert "< merged.txt" in delete
    assert "squash_merged" not in delete
