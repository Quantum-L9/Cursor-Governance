"""The Claude Code adapter suite runs on a pull request only when it can be affected.

Operator, 2026-12-03: the suite took about 3 minutes on every pull request. The
`adapter_scope` step of governance-self-check.yml now skips it on a pull request
that touches none of the paths it exercises, and every other event (merge group,
push to main, dispatch) runs it whole. These tests run that step's own script
against real diffs.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github" / "workflows" / "governance-self-check.yml"
ADAPTER_TESTS = ROOT / "environment" / "agents" / "adapters" / "claude-code" / "tests"


def _steps() -> list[dict]:
    jobs = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    return jobs["governance-self-check"]["steps"]


def _scope_step() -> dict:
    [step] = [s for s in _steps() if s.get("id") == "adapter_scope"]
    return step


def _git(root: Path, *args: str) -> str:
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(root),
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True, env=env
    ).stdout.strip()


def _commit(root: Path, path: str) -> str:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"{path}\n", encoding="utf-8")
    _git(root, "add", "--", path)
    _git(root, "commit", "-q", "-m", path)
    return _git(root, "rev-parse", "HEAD")


def _scope(tmp_path: Path, changed: str | None, event: str = "pull_request") -> str:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    base = _commit(root, "README.md")
    head = _commit(root, changed) if changed else base
    output = tmp_path / "output"
    output.touch()
    completed = subprocess.run(
        ["bash", "-c", _scope_step()["run"]],
        cwd=root,
        env={
            "PATH": os.environ["PATH"],
            "GITHUB_OUTPUT": str(output),
            "EVENT_NAME": event,
            "BASE_SHA": base,
            "HEAD_SHA": head,
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    [line] = output.read_text(encoding="utf-8").splitlines()
    return line


@pytest.mark.parametrize(
    "changed",
    [
        "environment/agents/adapters/claude-code/hooks/memory_prefetch.py",
        "ops/scripts/ensure_gov_python.sh",
        "ops/autonomy/swarm_role_gate.py",
        "ops/hooks/before_submit_skill_router.py",
        "skills/l9-pr-remediation/SKILL.md",
        "uv.lock",
        ".github/workflows/governance-self-check.yml",
    ],
)
def test_a_change_to_what_the_suite_exercises_runs_it(tmp_path: Path, changed: str) -> None:
    assert _scope(tmp_path, changed) == "run=true"


@pytest.mark.parametrize(
    "changed",
    ["docs/ci/CI-DEDUP-CG.md", "rules/00-global.mdc", "tests/ops/memory/test_x.py"],
)
def test_a_change_touching_none_of_its_paths_skips_it(tmp_path: Path, changed: str) -> None:
    assert _scope(tmp_path, changed) == "run=false"


@pytest.mark.parametrize("event", ["merge_group", "push", "workflow_dispatch"])
def test_every_other_event_runs_it_whole(tmp_path: Path, event: str) -> None:
    assert _scope(tmp_path, "docs/x.md", event=event) == "run=true"


def test_the_suite_step_is_gated_on_the_scope_and_runs_in_parallel() -> None:
    [suite] = [s for s in _steps() if s.get("name") == "Claude Code adapter suite"]
    assert suite["if"] == "steps.adapter_scope.outputs.run == 'true'"
    assert "-n auto --dist=loadgroup" in suite["run"]
    names = [s.get("name") for s in _steps()]
    assert names.index("Scope the Claude Code adapter suite") < names.index(
        "Claude Code adapter suite"
    )


def test_the_scope_covers_every_tree_the_suite_reads() -> None:
    """Each top-level tree the adapter tests reach is in the scope pattern."""
    pattern = _scope_step()["run"]
    for tree in (
        "environment/agents/",
        "ops/scripts/",
        "ops/autonomy/",
        "ops/hooks/",
        "ops/secrets/",
        "ops/generated/",
        "environment/generated/",
        "environment/skill-adapters/",
        "skills/",
    ):
        assert tree in pattern, tree
    assert ADAPTER_TESTS.is_dir()
