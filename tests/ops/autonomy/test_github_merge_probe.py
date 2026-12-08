"""github_merge_probe: merge as GitHub merges, never through the local keep-ours driver.

Witness (2026-12-07, Cursor-Governance merge queue): #1573 and #1585 each regenerated
environment/program-execution/core/MANIFEST.yaml. With the l9-generated driver registered
in the clone, `git merge-tree` called the pair clean; GitHub, which runs no custom
driver, could not build their merge group and ejected them twice each.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(ROOT / "ops" / "scripts"))

import github_merge_probe as probe_mod  # noqa: E402
import pr_board  # noqa: E402

MANIFEST = "pe/MANIFEST.yaml"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def _commit(repo: Path, branch: str, base: str, path: str, old: str, new: str) -> str:
    _git(repo, "switch", "-q", "-c", branch, base)
    file = repo / path
    file.write_text(file.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    _git(repo, "commit", "-qam", branch)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    (repo / ".gitattributes").write_text(f"{MANIFEST} merge=l9-generated\n", encoding="utf-8")
    (repo / "pe").mkdir()
    (repo / MANIFEST).write_text(
        "files:\n- a: 1\n- b: 1\n- c: 1\n- d: 1\n- e: 1\n- f: 1\nsummary: 6\n", encoding="utf-8"
    )
    (repo / "code.py").write_text("x = 1\n\n\n\n\ny = 1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "base")
    # The clone-local keep-ours driver, as ensure_git_merge_drivers.sh registers it.
    _git(repo, "config", "merge.l9-generated.driver", "true")
    return repo


def test_local_driver_hides_a_conflict_github_sees(repo: Path) -> None:
    a = _commit(repo, "a", "main", MANIFEST, "summary: 6", "summary: 7")
    b = _commit(repo, "b", "main", MANIFEST, "summary: 6", "summary: 8")
    local = subprocess.run(
        ["git", "-C", str(repo), "merge-tree", "--write-tree", a, b], capture_output=True
    )
    assert local.returncode == 0, "precondition: the registered driver resolves it locally"
    result = probe_mod.probe(repo, a, b)
    assert result.conflicts == [MANIFEST]
    assert result.generated == [MANIFEST]
    assert result.generated_only


def test_disjoint_hunks_stay_clean(repo: Path) -> None:
    a = _commit(repo, "a", "main", MANIFEST, "- a: 1", "- a: 2")
    b = _commit(repo, "b", "main", MANIFEST, "- f: 1", "- f: 2")
    assert probe_mod.probe(repo, a, b).clean


def test_clean_on_base_conflicts_on_the_queue_tip(repo: Path) -> None:
    ahead = _commit(repo, "ahead", "main", MANIFEST, "summary: 6", "summary: 7")
    head = _commit(repo, "head", "main", MANIFEST, "summary: 6", "summary: 9")
    other = _commit(repo, "other", "main", "code.py", "y = 1", "y = 2")
    assert probe_mod.probe(repo, "main", head).clean
    result = probe_mod.probe(repo, "main", head, ahead=[other, ahead])
    assert result.against == "tip"
    assert result.conflicts == [MANIFEST]
    assert result.blockers == [ahead], "only the entry that collides is named"
    assert result.generated_only


def test_real_conflict_is_not_generated_only(repo: Path) -> None:
    a = _commit(repo, "a", "main", "code.py", "x = 1", "x = 2")
    b = _commit(repo, "b", "main", "code.py", "x = 1", "x = 3")
    result = probe_mod.probe(repo, a, b)
    assert result.conflicts == ["code.py"]
    assert result.generated == []
    assert not result.generated_only


def test_unbuildable_entry_ahead_is_skipped(repo: Path) -> None:
    first = _commit(repo, "first", "main", "code.py", "x = 1", "x = 2")
    broken = _commit(repo, "broken", "main", "code.py", "x = 1", "x = 3")
    head = _commit(repo, "head", "main", MANIFEST, "- c: 1", "- c: 2")
    result = probe_mod.probe(repo, "main", head, ahead=[first, broken])
    assert result.unbuildable_ahead == [broken]
    assert result.clean


def test_branch_cannot_declare_its_own_conflict_generated(repo: Path) -> None:
    """The generated set comes from the BASE tree's attributes, not the head's."""
    _git(repo, "switch", "-q", "-c", "sneaky", "main")
    (repo / ".gitattributes").write_text(
        f"{MANIFEST} merge=l9-generated\ncode.py merge=l9-generated\n", encoding="utf-8"
    )
    _git(repo, "commit", "-qam", "declare code.py generated")
    head = _commit(repo, "head", "sneaky", "code.py", "x = 1", "x = 2")
    other = _commit(repo, "other", "main", "code.py", "x = 1", "x = 3")
    result = probe_mod.probe(repo, other, head)
    assert "code.py" in result.conflicts
    assert "code.py" not in probe_mod.generated_subset(repo, "main", result.conflicts)


def test_unresolvable_revision_is_an_error_not_clean(repo: Path) -> None:
    with pytest.raises(probe_mod.ProbeError):
        probe_mod.probe(repo, "main", "no-such-ref")


def test_cli_exit_codes(repo: Path) -> None:
    a = _commit(repo, "a", "main", MANIFEST, "summary: 6", "summary: 7")
    b = _commit(repo, "b", "main", MANIFEST, "summary: 6", "summary: 8")
    assert probe_mod.main(["--repo", str(repo), "--base", a, "--head", b]) == 1
    assert probe_mod.main(["--repo", str(repo), "--base", "main", "--head", a]) == 0
    assert probe_mod.main(["--repo", str(repo), "--base", "main", "--head", "nope"]) == 2


def test_board_names_a_declared_generated_conflict_as_work() -> None:
    """pr_board takes the base-declared generated set, not only the prefix list."""
    facts = {
        "view": {
            "number": 1,
            "headRefName": "x",
            "baseRefName": "main",
            "mergeable": "CONFLICTING",
            "mergeStateStatus": "DIRTY",
            "statusCheckRollup": [],
            "reviewThreads": {"nodes": []},
        },
        "required": [],
        "strict": False,
        "conflicted_paths": ["environment/program-execution/core/MANIFEST.yaml"],
        "generated_conflicts": ["environment/program-execution/core/MANIFEST.yaml"],
    }
    verdict = pr_board.decide(facts)
    assert verdict["board"] == pr_board.FIX
    assert verdict["generated_only_conflict"] is True
    facts["generated_conflicts"] = []
    assert pr_board.decide(facts)["generated_only_conflict"] is False


def test_board_probe_uses_github_semantics(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    a = _commit(repo, "a", "main", MANIFEST, "summary: 6", "summary: 7")
    b = _commit(repo, "b", "main", MANIFEST, "summary: 6", "summary: 8")
    monkeypatch.chdir(repo)
    conflicts, generated = pr_board.conflict_facts(a, b)
    assert conflicts == [MANIFEST]
    assert generated == [MANIFEST]


def test_a_shallow_clone_is_deepened_until_the_merge_base_exists(
    repo: Path, tmp_path: Path
) -> None:
    """2026-12-07: a shallow governance clone had no merge base for #1599 and main; git then
    merges as if the sides were unrelated, so the probe must deepen first or refuse."""
    for n in range(5):
        (repo / "code.py").write_text(f"x = {n}\n\n\n\n\ny = 1\n", encoding="utf-8")
        _git(repo, "commit", "-qam", f"main {n}")
    a = _commit(repo, "a", "main~4", MANIFEST, "summary: 6", "summary: 7")
    _git(repo, "branch", "-f", "main", "main")
    shallow = tmp_path / "shallow"
    subprocess.run(
        [
            "git",
            "clone",
            "-q",
            "--depth",
            "1",
            "--no-single-branch",
            f"file://{repo}",
            str(shallow),
        ],
        check=True,
    )
    assert _git(shallow, "rev-parse", "--is-shallow-repository") == "true"
    no_base = subprocess.run(
        ["git", "-C", str(shallow), "merge-base", "origin/main", "origin/a"], capture_output=True
    )
    assert no_base.returncode != 0, "precondition: the shallow clone lacks the merge base"
    result = probe_mod.probe(shallow, "origin/main", "origin/a")
    assert result.clean, result
    assert probe_mod.ensure_merge_base(shallow, "origin/main", "origin/a") == _git(
        repo, "merge-base", "main", a
    )


def test_unrelated_histories_are_refused_not_answered(repo: Path, tmp_path: Path) -> None:
    other = tmp_path / "other"
    other.mkdir()
    _git(other, "init", "-q", "-b", "main")
    _git(other, "config", "user.email", "t@example.com")
    _git(other, "config", "user.name", "t")
    (other / "z.txt").write_text("z\n", encoding="utf-8")
    _git(other, "add", ".")
    _git(other, "commit", "-qm", "root")
    _git(repo, "fetch", "-q", str(other), "main:refs/heads/unrelated")
    with pytest.raises(probe_mod.ProbeError, match="no merge base"):
        probe_mod.probe(repo, "main", "unrelated")
