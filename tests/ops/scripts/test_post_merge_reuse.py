"""A post-merge check is skipped only when its pull request passed it on that exact tree."""

from __future__ import annotations

import copy
import importlib.util
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github" / "workflows"
SPEC = importlib.util.spec_from_file_location(
    "post_merge_reuse", ROOT / "ops" / "scripts" / "post_merge_reuse.py"
)
assert SPEC and SPEC.loader
reuse = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reuse)

REPO = "Quantum-L9/Cursor-Governance"
LANDED, BASE, HEAD, MERGE = "a" * 40, "b" * 40, "c" * 40, "d" * 40
NAME = "governance-self-check"
SKIPPED = next(iter(reuse.NEVER_AT_MERGE[NAME]))
IDENTITY = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
#: A line only generate_rules_manifest.py knows it writes: no changed path maps to it.
HEADER = "# Cursor governance rules manifest"


def _world() -> dict[str, Any]:
    """GitHub's answers for a squash merge whose pull request passed on the same tree."""
    return {
        f"git/commits/{LANDED}": {"tree": {"sha": "tree"}, "parents": [{"sha": BASE}]},
        f"commits/{LANDED}/pulls": [
            {
                "number": 7,
                "merge_commit_sha": LANDED,
                "merged_at": "2026-12-23T00:00:00Z",
                "head": {"sha": HEAD, "repo": {"full_name": REPO}},
            }
        ],
        "runs": {"workflow_runs": [{"id": 1, "html_url": "https://run/1"}]},
        f"git/commits/{MERGE}": {
            "tree": {"sha": "tree"},
            "parents": [{"sha": BASE}, {"sha": HEAD}],
            "committer": {"email": "noreply@github.com"},
            "verification": {"verified": True},
        },
        "actions/runs/1/jobs?per_page=100": {
            "jobs": [
                {
                    "name": NAME,
                    "conclusion": "success",
                    "steps": [
                        {"name": f"Tested revision {MERGE}", "conclusion": "success"},
                        {"name": "gate", "conclusion": "success"},
                        {"name": SKIPPED, "conclusion": "skipped"},
                    ],
                }
            ]
        },
    }


def _decide(world: dict[str, Any], name: str = NAME) -> tuple[str, str]:
    asked: list[str] = []

    def api(path: str) -> Any:
        key = path.removeprefix(f"repos/{REPO}/")
        if key.startswith("actions/workflows/"):
            asked.append(key)
            assert f"head_sha={HEAD}" in key and "event=pull_request" in key
            assert "status=success" in key
            return copy.deepcopy(world["runs"])
        if key not in world:
            raise subprocess.CalledProcessError(1, ["gh", "api", path])
        return copy.deepcopy(world[key])

    decisions = reuse.decide(api, REPO, LANDED)
    assert set(decisions) == set(reuse.CHECKS)
    assert all(any(f"/{name}.yml/" in key for key in asked) for name in reuse.CHECKS) or not asked
    return decisions[name]


def test_a_tree_the_pull_request_passed_is_proven_and_names_the_evidence() -> None:
    what, why = _decide(_world())
    assert what == "proven"
    assert "pull request 7" in why and "https://run/1" in why


def _set(*path: Any, value: Any) -> Callable[[dict[str, Any]], None]:
    def change(world: dict[str, Any]) -> None:
        target: Any = world
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value

    return change


JOB = ("actions/runs/1/jobs?per_page=100", "jobs", 0)
M = f"git/commits/{MERGE}"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (_set(f"commits/{LANDED}/pulls", value=[]), "no pull request landed"),
        (_set(f"git/commits/{LANDED}", "tree", "sha", value="other"), "not the tested one"),
        (_set(M, "tree", "sha", value="other"), "not the tested one"),
        (_set(M, "parents", 0, "sha", value="e" * 40), "main moved"),
        (_set(M, "parents", 1, "sha", value="e" * 40), "main moved"),
        (_set(M, "verification", "verified", value=False), "not a merge GitHub made"),
        (_set(M, "committer", "email", value="x@example.invalid"), "not a merge GitHub made"),
        (_set(*JOB, "steps", 0, "name", value="x"), "does not name the revision"),
        (_set(*JOB, "steps", 1, "name", value=f"Tested revision {'e' * 40}"), "does not name"),
        (_set("runs", "workflow_runs", value=[]), "no successful run"),
        (_set(*JOB, "conclusion", value="skipped"), "was skipped"),
        (_set(*JOB, "steps", 1, "conclusion", value="skipped"), "was skipped"),
        (_set(*JOB, "steps", 2, "conclusion", value="failure"), "was failure"),
        (_set("actions/runs/1/jobs?per_page=100", "jobs", value=[]), "does not name"),
        (
            _set(f"commits/{LANDED}/pulls", 0, "head", "repo", "full_name", value="else/where"),
            "comes from a fork",
        ),
    ],
)
def test_anything_else_runs(change: Callable[[dict[str, Any]], None], reason: str) -> None:
    world = _world()
    change(world)
    what, why = _decide(world)
    assert (what, reason in why) == ("run", True), why


@pytest.mark.parametrize("answer", sorted(set(_world()) - {"runs"}))
def test_an_api_error_runs(answer: str) -> None:
    world = _world()
    del world[answer]
    assert _decide(world)[0] == "run"


@pytest.mark.parametrize("named", [False, True])
def test_a_run_whose_proof_job_was_skipped_proves_nothing(named: bool) -> None:
    """GitHub calls such a run successful: a Dependabot pull request without GH_TOKEN."""
    decided, proof = _load("state-client-install")["jobs"].values()
    steps = [{"name": step["name"], "conclusion": "success"} for step in decided["steps"]]
    if named:
        steps.append({"name": f"Tested revision {MERGE}", "conclusion": "success"})
    world = _world()
    world["actions/runs/1/jobs?per_page=100"]["jobs"] = [
        {"name": decided["name"], "conclusion": "success", "steps": steps},
        {"name": proof["name"], "conclusion": "skipped", "steps": []},
    ]
    what, why = _decide(world, "state-client-install")
    assert what == "run"
    assert ("was skipped" if named else "does not name the revision") in why


# --- the wiring ----------------------------------------------------------------------


def _load(name: str) -> dict[Any, Any]:
    document = yaml.safe_load((WORKFLOWS / f"{name}.yml").read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    return document


POST = _load("post-merge")


def test_each_check_runs_after_a_merge_unless_it_is_proven() -> None:
    assert POST[True] == {"push": {"branches": ["main"]}}
    jobs = dict(POST["jobs"])
    outputs = jobs.pop("decide")["outputs"]
    jobs.pop("generated-artifacts")
    assert set(jobs) == set(outputs) == set(reuse.CHECKS)
    for name, job in jobs.items():
        assert outputs[name] == f"${{{{ steps.reuse.outputs.{name} }}}}"
        assert job["uses"] == f"./.github/workflows/{name}.yml"
        # An empty output (decide failed) is not 'proven', so the check runs.
        assert job["if"] == f"${{{{ !cancelled() && needs.decide.outputs.{name} != 'proven' }}}}"


@pytest.mark.parametrize("name", reuse.CHECKS)
def test_a_called_check_names_what_it_tested_and_cannot_cancel_another(name: str) -> None:
    workflow = _load(name)
    named = [
        step
        for job in workflow["jobs"].values()
        for step in job["steps"]
        if step.get("name") == "Tested revision ${{ github.sha }}"
    ]
    assert len(named) == 1 and "if" not in named[0]
    # pr_board tells workflows apart by the run's name, which a run-name replaces.
    assert "run-name" not in workflow
    triggers = workflow[True]
    assert "workflow_call" in triggers and "pull_request" in triggers
    assert "push" not in triggers, "it would run twice on a merge"
    # github.workflow is the caller's in a called workflow, so the name is literal. And a
    # later push never cancels an earlier one's check, which it may not run itself.
    assert workflow["concurrency"] == {
        "group": name + "-${{ github.event.pull_request.number || github.run_id }}",
        "cancel-in-progress": "${{ github.event_name == 'pull_request' }}",
    }
    steps = {s.get("name") for job in workflow["jobs"].values() for s in job["steps"]}
    assert reuse.NEVER_AT_MERGE[name] <= steps, "a step it excuses was renamed"


@pytest.mark.parametrize("name", reuse.CHECKS)
def test_the_caller_grants_what_the_check_asks_for(name: str) -> None:
    """GitHub refuses the whole run when a called job asks for more than the caller has."""
    granted = POST["jobs"][name].get("permissions", POST["permissions"])
    workflow = _load(name)
    asked = [workflow.get("permissions", {})]
    asked += [job.get("permissions", {}) for job in workflow["jobs"].values()]
    rank = {"none": 0, "read": 1, "write": 2}
    for permissions in asked:
        for scope, level in permissions.items():
            assert rank[level] <= rank[granted.get(scope, "none")], f"{scope}: {level}"
    text = (WORKFLOWS / f"{name}.yml").read_text(encoding="utf-8")
    if "secrets.GH_TOKEN" in text:
        assert "GH_TOKEN" in POST["jobs"][name]["secrets"]


@pytest.mark.parametrize("name", reuse.CHECKS)
def test_a_step_that_reads_the_event_is_declared(name: str) -> None:
    """F-2323-1: a step that is narrower on a pull request passed as proof of the push."""
    reads_event = {
        step["name"]
        for job in _load(name)["jobs"].values()
        for step in job["steps"]
        if any(token in str(step) for token in ("github.event", "github.base_ref"))
        and step["name"] not in reuse.NEVER_AT_MERGE[name]
    }
    assert reads_event == set(reuse.DIFFERS_ON_A_PULL_REQUEST.get(name, {}))


def test_the_whole_generated_tree_is_checked_when_the_self_check_is_skipped(
    tmp_path: Path,
) -> None:
    job = POST["jobs"]["generated-artifacts"]
    wanted = "${{ !cancelled() && needs.decide.outputs.governance-self-check == 'proven' }}"
    assert job["if"] == wanted
    (step,) = [s for s in job["steps"] if s.get("name") == "Regenerate and compare"]

    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(ROOT), str(clone)], check=True)
    script = step["run"].replace("python3 -m pip install", ": pip install")

    def run() -> subprocess.CompletedProcess[str]:
        environment = {
            "PATH": f"{Path(sys.executable).parent}:{os.environ['PATH']}",
            "HOME": str(tmp_path),
        }
        return subprocess.run(
            ["bash", "-c", script], cwd=clone, env=environment, capture_output=True, text=True
        )

    assert run().returncode == 0
    generator = clone / "ops" / "scripts" / "generate_rules_manifest.py"
    text = generator.read_text(encoding="utf-8")
    assert HEADER in text
    generator.write_text(text.replace(HEADER, HEADER + " (edited)"), encoding="utf-8")
    subprocess.run(["git", "-C", str(clone), *IDENTITY, "commit", "-qam", "x"], check=True)
    stale = run()
    assert stale.returncode != 0
    assert "rules/RULES-MANIFEST.md" in stale.stdout


def test_the_whole_tree_self_check_still_runs_nightly() -> None:
    assert _load("governance-self-check")[True]["schedule"]
