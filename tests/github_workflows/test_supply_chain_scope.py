"""The license report and the SBOM run on a pull request only for the files they read.

They are two groups of one job (2026-12-29): each of the two jobs they were was billed a
whole minute for about fifteen seconds.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from itertools import pairwise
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


FOLDED = JOBS["license-and-sbom"]
#: "<old job name>: <old step name>" -> sha256 (first 16) of the step without its name, id
#: and condition, taken from the two jobs as they stood before they became one (3784bb945).
OLD_STEPS = {
    "License Compliance: Checkout Repository": "e4d50bc863b6f097",
    "License Compliance: Set up Python": "4a043e7bf1853706",
    "License Compliance: Install locked toolchain": "ddaecbaef7593379",
    "License Compliance: Check License Compliance": "8f7f1dc9a483a576",
    "License Compliance: Generate License Report": "c5560cb6d6eb8ca8",
    "License Compliance: Upload License Report": "08bafbc8233ba8ca",
    "CycloneDX SBOM (SOC 2 CC9.2): Checkout Repository": "96a80c3a04d0e6e1",
    "CycloneDX SBOM (SOC 2 CC9.2): Set up Python": "4a043e7bf1853706",
    "CycloneDX SBOM (SOC 2 CC9.2): Install locked toolchain + pinned cyclonedx-bom": (
        "8bc8e6c57190db0e"
    ),
    "CycloneDX SBOM (SOC 2 CC9.2): Generate CycloneDX SBOM": "565d51074ea39036",
    "CycloneDX SBOM (SOC 2 CC9.2): GPL/AGPL license audit (hard fail)": "15a620286da155e8",
    "CycloneDX SBOM (SOC 2 CC9.2): Upload SBOM artifact": "c66cee887be878ef",
}
ADDED = {"License Compliance: start", "CycloneDX SBOM (SOC 2 CC9.2): start", "Result of each group"}


def _digest(step: dict[str, object]) -> str:
    body = {key: value for key, value in step.items() if key not in ("name", "id", "if")}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]


def _group(prefix: str) -> list[dict[str, str]]:
    return [s for s in FOLDED["steps"] if s["name"].startswith(prefix) and s["name"] in OLD_STEPS]


def test_every_other_event_and_an_unknown_scope_run_them() -> None:
    assert set(JOBS) == {"dependency-review", "license-and-sbom"}
    assert FOLDED["needs"] == "dependency-review"
    condition = FOLDED["if"]
    # Dependency Review is skipped outside a pull request and may fail inside one.
    assert "!cancelled()" in condition
    assert "github.event_name != 'pull_request' ||" in condition
    assert "outputs.locked != 'unchanged'" in condition
    assert "schedule" in WORKFLOW[True]


def test_the_one_job_runs_every_step_of_the_two_it_replaced_unchanged_and_in_order() -> None:
    steps = FOLDED["steps"]
    kept = [step for step in steps if step["name"] not in ADDED]
    assert [step["name"] for step in kept] == list(OLD_STEPS)
    assert {step["name"]: _digest(step) for step in kept} == OLD_STEPS
    assert {step["name"] for step in steps} - set(OLD_STEPS) == ADDED
    # No step hides a failure: a failed step fails the job, as it failed its own job.
    assert not any("continue-on-error" in step for step in steps)
    assert "continue-on-error" not in FOLDED


def test_each_group_stops_at_its_own_failure_and_never_at_the_other_one() -> None:
    license_steps = _group("License Compliance: ")
    sbom = _group("CycloneDX SBOM (SOC 2 CC9.2): ")
    assert len(license_steps) == len(sbom) == 6
    # The first group is first in the job, so the default (every step before passed) is
    # what its own job did.
    start, *first = FOLDED["steps"][: 1 + len(license_steps)]
    assert start["name"] == "License Compliance: start" and first == license_steps
    assert not any("if" in step for step in [start, *first])
    # The second starts whatever the first did, then needs only its own previous step.
    marker = FOLDED["steps"][1 + len(license_steps)]
    assert marker["name"] == "CycloneDX SBOM (SOC 2 CC9.2): start"
    assert marker["if"] == sbom[0]["if"] == "${{ !cancelled() }}"
    for before, step in pairwise(sbom):
        assert step["if"] == f"${{{{ !cancelled() && steps.{before['id']}.outcome == 'success' }}}}"
    # Its own checkout cleans the tree the first group wrote into.
    assert sbom[0]["uses"].startswith("actions/checkout@") and "clean" not in sbom[0]["with"]


def test_the_one_job_holds_no_more_than_either_job_held() -> None:
    assert FOLDED["permissions"] == {"contents": "read", "actions": "read"}  # the SBOM job's
    rank = {"none": 0, "read": 1, "write": 2}
    inherited = WORKFLOW["permissions"]  # what the license job, declaring none, held
    for scope, level in FOLDED["permissions"].items():
        assert rank[level] <= rank[inherited.get(scope, "none")]
    text = json.dumps(FOLDED)
    assert "secrets." not in text and "github.token" not in text
    assert FOLDED["runs-on"] == "ubuntu-latest" and FOLDED["timeout-minutes"] == 10 + 15


def test_no_checkout_names_a_revision_and_the_trigger_is_not_the_privileged_one() -> None:
    assert "pull_request_target" not in WORKFLOW[True]
    checkouts = [
        step
        for job in JOBS.values()
        for step in job["steps"]
        if step.get("uses", "").startswith("actions/checkout@")
    ]
    assert len(checkouts) == 3
    for step in checkouts:
        assert not {"ref", "repository"} & set(step.get("with", {}))


def _result(tmp_path: Path, license_outcomes: str, sbom: str) -> subprocess.CompletedProcess[str]:
    step = FOLDED["steps"][-1]
    assert step["name"] == "Result of each group" and step["if"] == "${{ !cancelled() }}"
    for group in ("License Compliance: ", "CycloneDX SBOM (SOC 2 CC9.2): "):
        key = "LICENSE_OUTCOMES" if group.startswith("License") else "SBOM_OUTCOMES"
        named = [f"${{{{ steps.{s['id']}.outcome || 'skipped' }}}}" for s in _group(group)]
        assert step["env"][key] == " ".join(named)
    summary = tmp_path / "summary"
    environment = {
        "PATH": os.environ["PATH"],
        "GITHUB_STEP_SUMMARY": str(summary),
        "LICENSE_AT": "100",
        "SBOM_AT": "130",
        "LICENSE_OUTCOMES": license_outcomes,
        "SBOM_OUTCOMES": sbom,
    }
    done = subprocess.run(
        ["bash", "-c", step["run"]], env=environment, capture_output=True, text=True, check=False
    )
    assert summary.read_text() in done.stdout
    return done


PASSED = " ".join(["success"] * 6)


def test_the_last_step_reports_each_group(tmp_path: Path) -> None:
    done = _result(tmp_path, PASSED, PASSED)
    assert done.returncode == 0 and "::error::" not in done.stdout
    assert "| License Compliance | success | 30 |" in done.stdout
    assert "| CycloneDX SBOM (SOC 2 CC9.2) | success |" in done.stdout


@pytest.mark.parametrize(
    ("license_outcomes", "sbom", "named"),
    [
        (
            "success success success failure skipped skipped",
            PASSED,
            "failed group: License Compliance (failure)",
        ),
        (
            PASSED,
            "success success success success failure skipped",
            "failed group: CycloneDX SBOM (SOC 2 CC9.2) (failure)",
        ),
        (
            "failure skipped skipped skipped skipped skipped",
            "failure skipped skipped skipped skipped skipped",
            "failed group: License Compliance (failure), CycloneDX SBOM (SOC 2 CC9.2) (failure)",
        ),
    ],
)
def test_the_last_step_names_each_failed_group(
    tmp_path: Path, license_outcomes: str, sbom: str, named: str
) -> None:
    done = _result(tmp_path, license_outcomes, sbom)
    assert done.returncode == 1
    assert f"::error::{named}\n" in done.stdout
