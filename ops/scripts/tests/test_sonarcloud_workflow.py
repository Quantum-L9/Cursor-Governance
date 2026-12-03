#!/usr/bin/env python3
"""SonarCloud is a dispatch-only deep entrypoint. It does not scan pull requests.

Heavy pytest and coverage run only for mode=apply after the SHA check, once.
Sonar consumes that coverage through Core's reusable Sonar step. A missing
SONAR_TOKEN does not skip that suite; the Core step reports it.
Waiting on Core apply: this file does not claim a nightly Sonar run occurred.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github" / "workflows" / "sonarcloud.yml"
PROPERTIES = ROOT / "sonar-project.properties"
SHA = re.compile(r"@[0-9a-f]{40}$")
# The reusable Core Sonar step, pinned at l9-ci-core #301's merge commit.
CORE_SONAR = (
    "Quantum-L9/l9-ci-core/.github/actions/run-sonar@4185d917cfd932d5c2a94f681afe4f78eaa73155"
)
DISPATCH_INPUTS = (
    "expected_sha",
    "utc_slot",
    "deep_contract",
    "dispatch_key",
    "mode",
)


def _triggers(doc: dict) -> dict:
    return doc[True] if True in doc else doc["on"]


def _properties() -> dict[str, str]:
    pairs = {}
    for line in PROPERTIES.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            pairs[key.strip()] = value.strip()
    return pairs


class SonarCloudWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.assertTrue(WORKFLOW.is_file(), f"{WORKFLOW} is required")
        self.text = WORKFLOW.read_text(encoding="utf-8")
        self.doc = yaml.safe_load(self.text)
        self.on = _triggers(self.doc)
        (self.job,) = self.doc["jobs"].values()
        self.steps = self.job["steps"]

    def test_dispatch_contract_has_no_pr_push_or_schedule(self) -> None:
        self.assertEqual(set(self.on), {"workflow_dispatch"})
        self.assertNotIn("pull_request", self.on)
        self.assertNotIn("push", self.on)
        self.assertNotIn("schedule", self.on)
        inputs = self.on["workflow_dispatch"]["inputs"]
        self.assertEqual(tuple(inputs), DISPATCH_INPUTS)
        for name in DISPATCH_INPUTS:
            self.assertIs(inputs[name]["required"], True)

    def test_records_that_sonar_waits_on_core_apply(self) -> None:
        self.assertIn("Waiting on Core apply", self.text)
        self.assertIn("No nightly Sonar run is claimed", self.text)
        self.assertNotIn("cron:", self.text)

    def test_repository_guard_replaces_the_fork_pull_request_guard(self) -> None:
        guard = self.job["if"]
        self.assertIn("github.repository == 'Quantum-L9/Cursor-Governance'", guard)
        self.assertIn("workflow_dispatch", guard)
        self.assertNotIn("pull_request", guard)
        self.assertEqual(self.doc["permissions"]["contents"], "read")
        self.assertNotIn("write", self.doc["permissions"].values())

    def test_sha_guard_and_plan_mode_precede_heavy_steps(self) -> None:
        admit = self.steps[0]
        self.assertEqual(admit["name"], "Admit dispatch before any heavy step")
        self.assertIn("STALE_SHA", admit["run"])
        self.assertIn("mode=plan", admit["run"])
        self.assertIn("wait on Core apply", admit["run"])
        suite_at = next(
            index
            for index, step in enumerate(self.steps)
            if "run_python_test_suites.py" in step.get("run", "")
        )
        self.assertGreater(suite_at, 0)
        self.assertIn("apply", self.steps[suite_at]["if"])

    def _scan(self) -> dict:
        (scan,) = [step for step in self.steps if step.get("uses", "") == CORE_SONAR]
        return scan

    def test_missing_sonar_token_does_not_gate_pytest(self) -> None:
        suite = next(
            step for step in self.steps if "run_python_test_suites.py" in step.get("run", "")
        )
        suite_at = self.steps.index(suite)
        self.assertEqual(suite["if"], "steps.admit.outputs.apply == 'true'")
        for step in self.steps[:suite_at]:
            self.assertNotIn("SONAR_TOKEN", str(step))
        scan = self._scan()
        self.assertGreater(self.steps.index(scan), suite_at)
        self.assertIn("steps.coverage.outcome == 'success'", scan["if"])
        self.assertNotIn("SONAR_TOKEN", suite["if"])

    def test_the_token_reaches_only_the_core_sonar_step(self) -> None:
        scan = self._scan()
        self.assertEqual(scan["with"]["sonar-token"], "${{ secrets.SONAR_TOKEN }}")
        holders = [step for step in self.steps if "SONAR_TOKEN" in str(step)]
        self.assertEqual([scan], holders)
        self.assertEqual(1, self.text.count("secrets.SONAR_TOKEN"))

    def test_scan_is_the_core_step_not_a_local_scanner(self) -> None:
        scan = self._scan()
        self.assertEqual(scan["with"]["coverage-reports"], "coverage.xml")
        self.assertEqual(scan["with"]["quality-gate"], "blocking")
        self.assertNotIn("SonarSource/sonarqube-scan-action", self.text)
        self.assertNotIn("Require SonarCloud analysis token", self.text)

    def test_every_external_action_is_sha_pinned(self) -> None:
        uses = [step["uses"] for step in self.steps if "uses" in step]
        self.assertIn(CORE_SONAR, uses)
        for ref in uses:
            self.assertRegex(ref, SHA)

    def test_checkout_pins_expected_sha_without_persisted_credentials(self) -> None:
        checkouts = [
            step for step in self.steps if step.get("uses", "").startswith("actions/checkout@")
        ]
        (checkout,) = checkouts
        self.assertEqual(checkout["with"]["ref"], "${{ inputs.expected_sha }}")
        self.assertEqual(checkout["with"]["fetch-depth"], 0)
        self.assertIs(checkout["with"]["persist-credentials"], False)
        self.assertIn("apply", checkout["if"])
        verify = next(step for step in self.steps if step["name"] == "Verify checked out SHA")
        self.assertIn("STALE_SHA", verify["run"])

    def test_one_suite_invocation_and_duplicate_dispatch_is_refused(self) -> None:
        invocations = [
            step
            for step in self.steps
            if "run_python_test_suites.py --profile ci" in step.get("run", "")
        ]
        self.assertEqual(len(invocations), 1)
        self.assertIn("apply", invocations[0]["if"])
        self.assertIn("DUPLICATE_DISPATCH", self.text)
        self.assertIn("cancel-in-progress: false", self.text)
        reject = next(
            step for step in self.steps if step["name"] == "Reject duplicate dispatch key"
        )
        checkout = next(
            step for step in self.steps if step.get("uses", "").startswith("actions/checkout@")
        )
        self.assertLess(self.steps.index(reject), self.steps.index(checkout))
        self.assertLess(self.steps.index(reject), self.steps.index(invocations[0]))
        self.assertEqual(reject["env"]["GH_REPO"], "${{ github.repository }}")
        self.assertIn("repos/${GH_REPO}/actions/workflows/sonarcloud.yml/runs", reject["run"])
        self.assertIn("gh api --paginate", reject["run"])
        self.assertNotIn("gh run list", reject["run"])
        self.assertNotIn("--limit", reject["run"])
        self.assertNotIn("gh run list", self.text)

    def test_scan_consumes_coverage_and_does_not_invoke_pytest(self) -> None:
        scan = self._scan()
        suite = next(
            step for step in self.steps if "run_python_test_suites.py" in step.get("run", "")
        )
        self.assertLess(self.steps.index(suite), self.steps.index(scan))
        self.assertIn("steps.coverage.outcome == 'success'", scan["if"])
        self.assertEqual("coverage.xml", scan["with"]["coverage-reports"])
        self.assertNotIn("run", scan)
        self.assertIn("test -s coverage.xml", suite["run"])

    def test_failed_suite_does_not_scan_and_preserves_the_report(self) -> None:
        preserve = next(step for step in self.steps if step["name"] == "Preserve failed coverage")
        self.assertIn("steps.coverage.outcome == 'failure'", preserve["if"])
        self.assertIn("coverage.xml", preserve["with"]["path"])

    def test_project_coordinates_come_from_sonar_project_properties(self) -> None:
        props = _properties()
        self.assertEqual(props["sonar.projectKey"], "Quantum-L9_Cursor-Governance")
        self.assertEqual(props["sonar.organization"], "quantum-l9")
        self.assertNotIn("-Dsonar.projectKey", self.text)
        self.assertNotIn("-Dsonar.organization", self.text)


class SonarSourcesExistTests(unittest.TestCase):
    """The scanner fails the whole analysis on a missing source folder (PR #998: 'hooks')."""

    def test_every_sonar_source_directory_exists(self) -> None:
        for name in ("sonar-project.properties", ".sonarcloud.properties"):
            text = (ROOT / name).read_text(encoding="utf-8")
            match = re.search(r"^sonar\.sources=(.+)$", text, re.MULTILINE)
            self.assertIsNotNone(match, name)
            assert match is not None
            for entry in match.group(1).split(","):
                with self.subTest(file=name, source=entry):
                    self.assertTrue((ROOT / entry.strip()).is_dir(), f"{name}: {entry} missing")


class SonarCoverageTests(unittest.TestCase):
    """Apply mode produces coverage before the scan. Plan mode does not."""

    def test_coverage_report_is_produced_before_the_scan_and_passed_to_it(self) -> None:
        text = WORKFLOW.read_text(encoding="utf-8")
        produce = text.index("run_python_test_suites.py --profile ci")
        scan = text.index(CORE_SONAR)
        self.assertLess(produce, scan)
        self.assertEqual(text.count("run_python_test_suites.py --profile ci"), 1)
        self.assertIn("coverage-reports: coverage.xml", text[scan:])
        self.assertIn("steps.admit.outputs.apply == 'true'", text)


_LIST_SHA = "a" * 40
_OTHER_SHA = "b" * 40
_LIST_KEY = "slot-key-9"
_LIST_REPO = "Quantum-L9/Cursor-Governance"


def _bash(script: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    child = os.environ.copy()
    child.update(env)
    return subprocess.run(
        ["bash", "-c", script],
        env=child,
        text=True,
        capture_output=True,
        check=False,
    )


def _dispatch_run(
    run_id: int,
    *,
    title: str,
    sha: str,
    status: str = "completed",
    conclusion: str | None = "success",
) -> dict[str, object]:
    return {
        "id": run_id,
        "event": "workflow_dispatch",
        "head_sha": sha,
        "status": status,
        "conclusion": conclusion,
        "display_title": title,
    }


def _pages(*groups: list[dict[str, object]], total: int) -> str:
    documents = []
    for group in groups:
        body = {"total_count": total, "workflow_runs": group}
        documents.append(json.dumps(body, separators=(",", ":")))
    return "\n".join(documents) + "\n"


def _same_key(sha: str = _LIST_SHA) -> str:
    return f"SonarCloud apply {_LIST_KEY} {sha}"


def _reject_script() -> str:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = next(iter(doc["jobs"].values()))["steps"]
    return next(step["run"] for step in steps if step["name"] == "Reject duplicate dispatch key")


def _run_reject(pages: str, *, current: str, gh_rc: int = 0) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        bin_dir = root / "bin"
        bin_dir.mkdir()
        fixture = root / "pages.json"
        fixture.write_text(pages, encoding="utf-8")
        gh = bin_dir / "gh"
        gh.write_text(
            textwrap.dedent(
                """\
                #!/bin/bash
                set -euo pipefail
                expected="repos/${GH_REPO}/actions/workflows/sonarcloud.yml/runs"
                query="?event=workflow_dispatch&head_sha=${EXPECTED_SHA}&per_page=100"
                if [[ "$1" != api || "$2" != --paginate || "${3-}" != "${expected}${query}" ]]; then
                  echo "unexpected gh invocation: $*" >&2
                  exit 2
                fi
                if [[ "${GH_RC}" != 0 ]]; then
                  echo "gh failed" >&2
                  exit "${GH_RC}"
                fi
                cat "${GH_FIXTURE}"
                """
            ),
            encoding="utf-8",
        )
        gh.chmod(0o755)
        child = os.environ.copy()
        child["PATH"] = f"{bin_dir}{os.pathsep}{child.get('PATH', '')}"
        child["GH_REPO"] = _LIST_REPO
        child["GH_RC"] = str(gh_rc)
        child["GH_FIXTURE"] = str(fixture)
        child["EXPECTED_SHA"] = _LIST_SHA
        child["DISPATCH_KEY"] = _LIST_KEY
        child["CURRENT_RUN"] = current
        script = root / "reject.sh"
        script.write_text(_reject_script(), encoding="utf-8")
        return subprocess.run(
            ["bash", str(script)],
            cwd=root,
            env=child,
            text=True,
            capture_output=True,
            check=False,
        )


class DuplicateDispatchListTests(unittest.TestCase):
    """The apply dedup must read every page. A capped window is not a proof."""

    def setUp(self) -> None:
        if shutil.which("jq") is None:
            self.fail("jq is required to prove the dispatch list is complete")

    def test_success_on_a_later_page_is_a_duplicate(self) -> None:
        pages = _pages(
            [_dispatch_run(11, title=f"SonarCloud apply other-key {_LIST_SHA}", sha=_LIST_SHA)],
            [_dispatch_run(22, title=_same_key(), sha=_LIST_SHA)],
            total=2,
        )
        result = _run_reject(pages, current="99")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("already ran", result.stdout)

    def test_retry_after_failure_ignores_self_other_keys_and_other_shas(self) -> None:
        pages = _pages(
            [
                _dispatch_run(11, title=_same_key(), sha=_LIST_SHA),
                _dispatch_run(22, title=_same_key(), sha=_LIST_SHA, conclusion="failure"),
            ],
            [
                _dispatch_run(33, title=f"SonarCloud apply other-key {_LIST_SHA}", sha=_LIST_SHA),
                _dispatch_run(44, title=_same_key(_OTHER_SHA), sha=_OTHER_SHA),
            ],
            total=4,
        )
        result = _run_reject(pages, current="11")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_in_progress_run_is_a_duplicate(self) -> None:
        pages = _pages(
            [
                _dispatch_run(
                    11,
                    title=_same_key(),
                    sha=_LIST_SHA,
                    status="in_progress",
                    conclusion=None,
                )
            ],
            total=1,
        )
        result = _run_reject(pages, current="99")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("already ran", result.stdout)

    def test_empty_complete_list_allows_apply(self) -> None:
        result = _run_reject(_pages([], total=0), current="99")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_truncated_list_refuses_apply(self) -> None:
        pages = _pages([_dispatch_run(11, title=_same_key(), sha=_LIST_SHA)], total=3)
        result = _run_reject(pages, current="99")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("truncated", result.stdout)

    def test_failed_page_fetch_refuses_apply(self) -> None:
        result = _run_reject(_pages([], total=0), current="99", gh_rc=1)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("incomplete", result.stdout)

    def test_unknown_run_id_refuses_apply(self) -> None:
        result = _run_reject(_pages([], total=0), current="not-a-run")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("current run id is unknown", result.stdout)


# --- SONAR-DEEP-CONTRACT: the admission step accepts the producer's identity ---
# l9-ci-core's nightly planner dispatches deep_contract=cursor-governance-deep/v1
# (.github/nightly/deep-entrypoints.json). The generic token regex rejects '/',
# so the admission matches the contract identity exactly instead.

_ADMIT_SHA = "a" * 40
_ADMITTED_CONTRACT = "cursor-governance-deep/v1"


def _admit_script() -> str:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = next(iter(doc["jobs"].values()))["steps"]
    return next(
        step["run"] for step in steps if step["name"] == "Admit dispatch before any heavy step"
    )


def _run_admit(**overrides: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        env = {
            "EVENT_NAME": "workflow_dispatch",
            "REPOSITORY": "Quantum-L9/Cursor-Governance",
            "REF": "refs/heads/main",
            "SHA": _ADMIT_SHA,
            "EXPECTED_SHA": _ADMIT_SHA,
            "UTC_SLOT": "2026-12-02",
            "DEEP_CONTRACT": _ADMITTED_CONTRACT,
            "DISPATCH_KEY": f"nd1-{_ADMIT_SHA}",
            "MODE": "plan",
            "GITHUB_OUTPUT": str(Path(tmp) / "output"),
        }
        env.update(overrides)
        return _bash(_admit_script(), env)


class DeepContractAdmissionTests(unittest.TestCase):
    def test_the_producers_contract_identity_is_admitted(self) -> None:
        for mode in ("plan", "apply"):
            result = _run_admit(MODE=mode)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn(f"Admitted mode={mode}", result.stdout)

    def test_another_contract_is_refused(self) -> None:
        for value in ("cursor-governance-deep/v2", "other-deep/v1", "cursor-governance-deep", ""):
            result = _run_admit(DEEP_CONTRACT=value)
            self.assertEqual(result.returncode, 1, value)
            self.assertIn("not this entrypoint's admitted contract", result.stdout)

    def test_an_injection_shaped_contract_is_refused(self) -> None:
        for value in (
            _ADMITTED_CONTRACT + "\nmode=apply",
            _ADMITTED_CONTRACT + " ",
            _ADMITTED_CONTRACT + ";true",
        ):
            result = _run_admit(DEEP_CONTRACT=value)
            self.assertEqual(result.returncode, 1, repr(value))
            # The refused value never reaches the log, so it cannot forge a
            # second workflow command (`::...::` line).
            self.assertNotIn("mode=apply", result.stdout + result.stderr)
            self.assertNotIn(";true", result.stdout + result.stderr)
            commands = [line for line in result.stdout.splitlines() if line.startswith("::")]
            self.assertEqual(len(commands), 1, result.stdout)

    def test_the_other_inputs_keep_the_token_regex(self) -> None:
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("^[A-Za-z0-9._:-]{1,200}$", workflow)
        self.assertIn('token_ok utc_slot "${UTC_SLOT}"', workflow)
        self.assertIn('token_ok dispatch_key "${DISPATCH_KEY}"', workflow)
        self.assertNotIn("token_ok deep_contract", workflow)
        for name, value in (("UTC_SLOT", "2026/12/02"), ("DISPATCH_KEY", "nd1/x")):
            result = _run_admit(**{name: value})
            self.assertEqual(result.returncode, 1, name)
            self.assertIn("not a canonical token", result.stdout)


if __name__ == "__main__":
    unittest.main()
