"""Auditor tests for lane L1-P1A (campaign pec-hardening-2026-12, PR #1455).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/L1-P1A.md — "A bare-directory
scope entry (`tests/` or `tests`) is rejected at `run_campaign.py
--check-input` with a message naming the fix `tests/**`". These tests drive
that exact entry point as a subprocess, in both directions.

Auditor-authored: the builder fixes the code until these pass and never edits
this file.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = PE_ROOT.parents[1]
RUN_CAMPAIGN = PE_ROOT / "scripts/run_campaign.py"
FIXTURE_SOURCE = PE_ROOT / "campaigns/bounded-replanning-v1/CAMPAIGN_SOURCE.yaml"
PEC_SCRIPTS = PE_ROOT / "core/program-execution-controller-template/scripts"

if str(PEC_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PEC_SCRIPTS))
from pec.contracts import path_allowed  # noqa: E402


#: The validations the fixture's target (Quantum-L9/Cursor-Governance) owes for a
#: Python scope since lane PE-A registered its families
#: (registry/TARGET_VALIDATION_DEFAULTS.yaml). An accepted-scope case declares
#: them so the assertion stays about path anchoring, not about the families.
def _owed_python_validations(source: dict, target: str, *, exact: bool) -> None:
    commands = [f"ruff check --no-cache {target}"]
    if exact:
        commands.append(f"ruff format --check --no-cache {target}")
    commands += [
        "python3 ops/scripts/validate_python_contract.py",
        f"bandit -lll -q {target}",
    ]
    validation = source["tasks"][0].setdefault("validation", [])
    for index, command in enumerate(commands, len(validation) + 1):
        validation.append(
            {
                "id": f"VAL-PEA-{index:03d}",
                "method": "command",
                "command_or_inspection": command,
                "environment": "repo_local",
                "expected_result": "PASS",
            }
        )


def _source_with_scope(paths: list[str]) -> dict:
    source = yaml.safe_load(FIXTURE_SOURCE.read_text(encoding="utf-8"))
    for index, task in enumerate(source.get("tasks") or [], start=1):
        if not task.get("paths") and not task.get("outputs"):
            task["paths"] = [f"docs/program-execution/notes/task-{index:03d}.md"]
    source["tasks"][0]["paths"] = list(paths)
    # Owner decision D1 = C (lane P1-E): check-input refuses an `accepted` decision without
    # the owner's own statement. This fixture has none and no task here requires its
    # decisions, so they are pending; the path assertions are unchanged.
    for decision in source.get("decisions") or []:
        decision["status"] = "pending"
    return source


def _check_input(paths: list[str], mutate=None) -> tuple[int, str]:
    source = _source_with_scope(paths)
    if mutate is not None:
        mutate(source)
    with tempfile.TemporaryDirectory() as raw:
        path = Path(raw) / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(source, sort_keys=False), "utf-8")
        proc = subprocess.run(
            [sys.executable, str(RUN_CAMPAIGN), "--check-input", str(path)],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
            check=False,
        )
    return proc.returncode, proc.stdout + proc.stderr


class RunCampaignCheckInputTests(unittest.TestCase):
    def test_trailing_slash_directory_is_refused(self) -> None:
        code, output = _check_input(["tests/"])
        self.assertNotEqual(code, 0, output)
        self.assertIn("'tests/**'", output)

    def test_bare_directory_without_slash_is_refused(self) -> None:
        """Spec names `tests` as well as `tests/`. The fixture's target
        repository (Quantum-L9/Cursor-Governance) has a `tests/` directory, so
        `tests` names a directory and every write under it fails scope."""
        self.assertTrue((REPO_ROOT / "tests").is_dir())
        code, output = _check_input(["tests"])
        self.assertNotEqual(code, 0, output)
        self.assertIn("'tests/**'", output)

    def test_root_glob_scope_is_accepted(self) -> None:
        code, output = _check_input(
            ["tests/**"], lambda s: _owed_python_validations(s, "tests", exact=False)
        )
        self.assertEqual(code, 0, output)

    def test_exact_file_scope_is_accepted(self) -> None:
        code, output = _check_input(
            ["tests/ops/scripts/test_x.py"],
            lambda s: _owed_python_validations(s, "tests/ops/scripts/test_x.py", exact=True),
        )
        self.assertEqual(code, 0, output)

    def test_slash_less_extensionless_file_is_accepted(self) -> None:
        """The other direction of the directory refusal: `Makefile` is a file in
        the target tree, so the exact path is a valid scope."""
        self.assertTrue((REPO_ROOT / "Makefile").is_file())
        code, output = _check_input(["Makefile"])
        self.assertEqual(code, 0, output)

    def test_pinned_revision_the_checkout_lacks_is_refused(self) -> None:
        """Fail closed: when the revision that decides the entry is unreadable,
        the slash-less entry is not let through as if it named nothing."""

        def pin(source: dict) -> None:
            for target in source["targets"]:
                target["expected_revision"] = "0" * 40

        code, output = _check_input(["tests"], pin)
        self.assertNotEqual(code, 0, output)

    def test_undecidable_slash_less_entry_is_not_a_silent_pass(self) -> None:
        """No readable target tree (another repository, no --target-checkout):
        whether `tests` is a directory cannot be decided. Validation must not
        report SUPPORTED as if the entry were checked
        (l9.contract/validation-and-correctness@1: partial coverage is never
        reported as complete). It either refuses, or names the undecided
        entry in its output."""

        def other_repo(source: dict) -> None:
            for target in source["targets"]:
                target["repository_id"] = "Quantum-L9/Some-Other-Repo"
            source.setdefault("metadata", {})["intended_host"] = "Quantum-L9/Some-Other-Repo"

        code, output = _check_input(["tests"], other_repo)
        if code == 0:
            self.assertIn("'tests'", output)


class DoNotBuildBothDirections(unittest.TestCase):
    """CTO directive E2, through the function both controller gates call."""

    def test_root_github_entry_refuses_every_root_github_path(self) -> None:
        for path in (
            ".github/workflows/x.yml",
            ".github/ISSUE_TEMPLATE/a.md",
            ".github/PULL_REQUEST_TEMPLATE/b.md",
            ".github/ci.yml",
            ".github/README.md",
            ".github/CODEOWNERS",
        ):
            with self.subTest(path=path):
                self.assertTrue(path_allowed(path, [".github/**"]))

    def test_root_github_entry_does_not_refuse_nested_github(self) -> None:
        for path in (
            "authority/admitted/.github/x.yml",
            "a/.github/workflows/x.yml",
            "x.github/ci.yml",
        ):
            with self.subTest(path=path):
                self.assertFalse(path_allowed(path, [".github/**"]))


if __name__ == "__main__":
    unittest.main()
