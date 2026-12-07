"""Lane GEN-CLASS: every manifest the core generator writes is classed generated.

`environment/program-execution/core/scripts/generate_manifest.py` writes the
`MANIFEST.yaml` of the Program Execution core and of each template under it. PR-G
(tests/ops/scripts/test_pr_g_pe_manifests_generated.py) attributed the core and
controller-template manifests `merge=l9-generated`, but not the blueprint-template
manifest, so the overlap gate treated that regenerated digest file as hand-written and
blocked a lane whose only conflict with another was that file.

Program Execution manifests are classed generated in one place by design:
`.gitattributes`, which `pr_overlap_check.declared_generated_paths` reads from the base
tree. They are deliberately absent from `GENERATED_PATH_PREFIXES`, because the generic
sync helper has no Program Execution surface (#696;
tests/ops/scripts/test_generated_self_check_scope.py). This test enumerates the
generator's outputs from the tree, so a template added later is held to the same rule.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "ops" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.append(str(SCRIPTS))

import pr_overlap_check  # noqa: E402
import sync_generated_artifacts  # noqa: E402

PE_CORE = "environment/program-execution/core"


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    )


def _generator_outputs() -> list[str]:
    """Every MANIFEST.yaml the core generator writes: the core and each template root."""
    tracked = _git(
        REPO_ROOT, "ls-files", "--", f"{PE_CORE}/MANIFEST.yaml", f"{PE_CORE}/*/MANIFEST.yaml"
    )
    outputs = sorted(line for line in tracked.stdout.splitlines() if line)
    assert outputs, "no core-generated manifest found"
    return outputs


OUTPUTS = _generator_outputs()


def test_the_blueprint_template_manifest_is_among_the_generator_outputs() -> None:
    assert f"{PE_CORE}/program-execution-blueprint-template/MANIFEST.yaml" in OUTPUTS
    assert f"{PE_CORE}/program-execution-controller-template/MANIFEST.yaml" in OUTPUTS
    assert f"{PE_CORE}/MANIFEST.yaml" in OUTPUTS


@pytest.mark.parametrize("path", OUTPUTS)
def test_each_generator_output_carries_the_generated_merge_driver(path: str) -> None:
    out = _git(REPO_ROOT, "check-attr", "merge", "--", path).stdout
    assert out.strip().endswith("merge: l9-generated"), out


def test_the_overlap_gate_exempts_every_generator_output(tmp_path: Path) -> None:
    """Read the way the gate reads it: from a committed base tree, not the working tree."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    shutil.copy(REPO_ROOT / ".gitattributes", repo / ".gitattributes")
    for rel in OUTPUTS:
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("files: []\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    exempt = pr_overlap_check.declared_generated_paths(repo, "main", OUTPUTS)
    assert exempt == set(OUTPUTS), sorted(set(OUTPUTS) - exempt)


def test_generator_outputs_stay_out_of_the_generic_prefix_list() -> None:
    """The other half of the design: .gitattributes is the one classification for them."""
    for path in OUTPUTS:
        assert not sync_generated_artifacts.is_generated_path(path), path
