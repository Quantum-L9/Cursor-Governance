"""The license report and the SBOM run on a pull request only for the files they read."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = yaml.safe_load(
    (ROOT / ".github" / "workflows" / "supply-chain.yml").read_text(encoding="utf-8")
)
JOBS = WORKFLOW["jobs"]


def _scope(repo: Path) -> str:
    (step,) = [s for s in JOBS["dependency-review"]["steps"] if s.get("id") == "scope"]
    output = repo / "output"
    output.write_text("")
    environment = {"PATH": os.environ["PATH"], "GITHUB_OUTPUT": str(output)}
    subprocess.run(["bash", "-c", step["run"]], cwd=repo, env=environment, check=True)
    return output.read_text().strip()


def _change(repo: Path, *names: str, base: bool = True) -> str:
    def git(*arguments: str) -> None:
        identity = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
        subprocess.run(["git", *identity, *arguments], cwd=repo, check=True, capture_output=True)

    git("init", "-q")
    if base:
        git("commit", "-q", "--allow-empty", "-m", "base")
    for name in names:
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text("x\n")
        git("add", name)
    git("commit", "-q", "--allow-empty", "-m", "change")
    return _scope(repo)


@pytest.mark.parametrize(
    "name",
    ["pyproject.toml", "uv.lock", "requirements.txt", ".github/workflows/supply-chain.yml"],
)
def test_a_dependency_change_runs_them(tmp_path: Path, name: str) -> None:
    assert (ROOT / name).is_file(), f"{name} moved; the scope would never match it"
    assert _change(tmp_path, "ops/a.py", name) == "locked=changed"


def test_any_other_change_does_not(tmp_path: Path) -> None:
    assert _change(tmp_path, "ops/a.py", "docs/uv.lock.md") == "locked=unchanged"


def test_an_undeterminable_change_runs_them(tmp_path: Path) -> None:
    assert _change(tmp_path, "ops/a.py", base=False) == "locked=changed"


@pytest.mark.parametrize("job", ["license-compliance", "cyclonedx-sbom"])
def test_every_other_event_and_an_unknown_scope_run_them(job: str) -> None:
    assert JOBS[job]["needs"] == "dependency-review"
    condition = JOBS[job]["if"]
    # Dependency Review is skipped outside a pull request and may fail inside one.
    assert "!cancelled()" in condition
    assert "github.event_name != 'pull_request' ||" in condition
    assert "outputs.locked != 'unchanged'" in condition
    assert {"push", "schedule"} <= set(WORKFLOW[True])
