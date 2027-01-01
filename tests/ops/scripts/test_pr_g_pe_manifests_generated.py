"""Lane PR-G, addendum 1 (item 14): the Program Execution digest manifests leave the conflict path.

Witness: PEC hardening CTO session_01FYrDGZjJbJujMWivKHEk5R,
``digest-manifests-serialize-all-pec-lanes`` (batched briefs #1558): every PE lane must
regenerate ``environment/program-execution/MANIFEST.json``, ``core/MANIFEST.yaml`` and
``core/program-execution-controller-template/MANIFEST.yaml``, so independent lanes
conflicted and wave 2 was stacked into one chain (#1502 <- #1503 <- #1504 <- #1506 <- #1507).

The three manifests are attributed ``merge=l9-generated`` in ``.gitattributes``: the existing
keep-ours driver resolves a merge of two lanes and records the regeneration obligation, and
``pr_overlap_check.declared_generated_paths`` exempts a path the base declares that way.
Program Execution keeps owning their regeneration (#696): the generic sync helper gains no
Program Execution surface (tests/ops/scripts/test_generated_self_check_scope.py).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "ops" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import pr_overlap_check  # noqa: E402

PE = "environment/program-execution"
MANIFESTS = [
    f"{PE}/MANIFEST.json",
    f"{PE}/core/MANIFEST.yaml",
    f"{PE}/core/program-execution-controller-template/MANIFEST.yaml",
]
DRIVER = SCRIPTS / "git_merge_driver_generated.sh"
#: (generator, the root it is given), in the order the .gitattributes comment names.
GENERATORS = [
    (
        f"{PE}/core/scripts/generate_manifest.py",
        f"{PE}/core/program-execution-controller-template",
    ),
    (f"{PE}/core/scripts/generate_manifest.py", f"{PE}/core"),
    (f"{PE}/scripts/generate_manifest.py", PE),
]


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=check
    )


@pytest.mark.parametrize("path", MANIFESTS)
def test_each_manifest_carries_the_generated_merge_driver(path: str) -> None:
    out = _git(REPO_ROOT, "check-attr", "merge", "--", path).stdout
    assert out.strip().endswith("merge: l9-generated"), out


@pytest.mark.parametrize(
    "path",
    [f"{PE}/scripts/run_campaign.py", f"{PE}/campaigns/pe-v3-hardening/blueprint/MANIFEST.yaml"],
)
def test_other_program_execution_files_keep_a_text_merge(path: str) -> None:
    out = _git(REPO_ROOT, "check-attr", "merge", "--", path).stdout
    assert out.strip().endswith("merge: unspecified"), out


def _repo_with_attributes(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    shutil.copy(REPO_ROOT / ".gitattributes", repo / ".gitattributes")
    for rel in MANIFESTS:
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('{"files": ["base"]}\n', encoding="utf-8")
    _git(repo, "add", ".gitattributes", PE)
    _git(repo, "commit", "-q", "-m", "base")
    return repo


def test_the_overlap_gate_exempts_them_once_the_base_declares_them(tmp_path: Path) -> None:
    repo = _repo_with_attributes(tmp_path)
    other = f"{PE}/scripts/run_campaign.py"
    exempt = pr_overlap_check.declared_generated_paths(repo, "main", [*MANIFESTS, other])
    assert exempt == set(MANIFESTS)


def test_two_lanes_regenerating_the_manifests_merge_cleanly(tmp_path: Path) -> None:
    repo = _repo_with_attributes(tmp_path)
    _git(repo, "config", "merge.l9-generated.driver", f"bash {DRIVER} %O %A %B %P")
    _git(repo, "branch", "lane-b")
    for rel in MANIFESTS:
        (repo / rel).write_text('{"files": ["lane-a"]}\n', encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "lane a")
    _git(repo, "checkout", "-q", "lane-b")
    for rel in MANIFESTS:
        (repo / rel).write_text('{"files": ["lane-b"]}\n', encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "lane b")
    result = _git(repo, "merge", "-q", "--no-edit", "main", check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    for rel in MANIFESTS:
        assert (repo / rel).read_text(encoding="utf-8") == '{"files": ["lane-b"]}\n'
    marker = (repo / ".l9" / "pr" / "regen-required.txt").read_text(encoding="utf-8")
    assert set(MANIFESTS) <= set(marker.split())


def test_without_the_attributes_the_same_merge_conflicts(tmp_path: Path) -> None:
    repo = _repo_with_attributes(tmp_path)
    (repo / ".gitattributes").write_text("* text=auto eol=lf\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "no attributes")
    _git(repo, "branch", "lane-b")
    (repo / MANIFESTS[0]).write_text('{"files": ["lane-a"]}\n', encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "lane a")
    _git(repo, "checkout", "-q", "lane-b")
    (repo / MANIFESTS[0]).write_text('{"files": ["lane-b"]}\n', encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "lane b")
    assert _git(repo, "merge", "-q", "--no-edit", "main", check=False).returncode != 0


@pytest.mark.optional_consumer
def test_the_named_generators_converge_in_the_named_order(tmp_path: Path) -> None:
    """Rerunning the regeneration the .gitattributes comment names changes nothing: the
    order is complete (no manifest depends on one regenerated after it)."""
    shutil.copytree(
        REPO_ROOT / PE,
        tmp_path / PE,
        ignore=shutil.ignore_patterns(
            "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "*.pyc"
        ),
    )

    def regenerate() -> dict[str, bytes]:
        for generator, root in GENERATORS:
            subprocess.run(
                [sys.executable, str(tmp_path / generator), str(tmp_path / root)],
                capture_output=True,
                check=True,
            )
        return {rel: (tmp_path / rel).read_bytes() for rel in MANIFESTS}

    first = regenerate()
    assert regenerate() == first
    validate = tmp_path / PE / "scripts" / "validate_manifest.py"
    proc = subprocess.run(
        [sys.executable, str(validate), str(tmp_path / PE)], capture_output=True, text=True
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_the_gitattributes_comment_names_those_generators() -> None:
    text = (REPO_ROOT / ".gitattributes").read_text(encoding="utf-8")
    for generator, _root in GENERATORS:
        assert generator in text
