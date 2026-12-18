#!/usr/bin/env python3
"""Regression contract for L9 Analysis SDK policy selection."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GOVERNANCE_ROOT = ROOT / ".github" / "governance"
QUALITY_THRESHOLDS = GOVERNANCE_ROOT / "quality-thresholds.yaml"
WORKFLOWS = ROOT / ".github" / "workflows"
L9_ANALYSIS = WORKFLOWS / "l9-analysis.yml"
CORE = "Quantum-L9/l9-ci-core/"

# No consumer edge into Core remains. The one sanctioned edge was the reusable Sonar step
# (l9-ci-core #301) called from the dispatch-only SonarCloud deep entrypoint; SonarCloud is
# retired org-wide (decision CL4=A, lane D3-SONAR), so that workflow is gone and any
# workflow reaching into Core is a repo-local caller. Analysis runs only as the
# org-required central check (#732 option B; l9-ci-sdk ADR 0016).


def core_analysis_callers(workflows: Path) -> list[str]:
    """Workflows that reach into Core at all."""
    return [
        path.name
        for path in sorted(workflows.glob("*.y*ml"))
        if CORE in path.read_text(encoding="utf-8")
    ]


class L9AnalysisGovernanceTests(unittest.TestCase):
    def test_sdk_policy_names_are_bare_and_resolvable(self) -> None:
        """Projection contract: local classification file remains resolvable."""
        document = json.loads(QUALITY_THRESHOLDS.read_text(encoding="utf-8"))
        self.assertTrue(document.get("projection"))
        self.assertEqual(
            document.get("source_path"),
            ".github/actions/resolve-governance/defaults/quality-thresholds.yaml",
        )
        profiles = document["profiles"]
        self.assertIsInstance(profiles, dict)
        self.assertTrue(profiles)

        for profile_name, profile in profiles.items():
            with self.subTest(profile=profile_name):
                policy = profile["sdk_policy"]
                candidate = Path(policy)
                self.assertFalse(candidate.is_absolute())
                self.assertEqual(candidate.name, policy)
                self.assertNotIn(policy, {".", ".."})
                self.assertTrue(
                    (GOVERNANCE_ROOT / policy).is_file(),
                    f"sdk policy for {profile_name} must exist under .github/governance",
                )
                classification = (GOVERNANCE_ROOT / policy).read_text(encoding="utf-8")
                self.assertIn("does not define organization policy", classification)

    def test_no_repo_local_core_analysis_caller(self) -> None:
        """#732 option B: analysis runs only as the org-required central check.

        Core's release plane forbids consumer workflow copies
        (``consumer.workflow_copy_allowed=false``) and consumer pin selection
        (``core_revision_selection_allowed=false``). The org ruleset's
        "Analyze (central Core)" check runs on every PR, so a repo-local
        caller is a second, drifting pin of the same analysis.
        """
        self.assertFalse(L9_ANALYSIS.exists(), f"{L9_ANALYSIS} is retired (#732)")
        self.assertEqual(core_analysis_callers(WORKFLOWS), [], "repo-local Core analysis callers")

    def test_sonarcloud_is_retired_and_no_edge_into_core_is_sanctioned(self) -> None:
        """CL4=A: no SonarCloud workflow or config, and no Core step is allowed back."""
        self.assertFalse((WORKFLOWS / "sonarcloud.yml").exists())
        for name in ("sonar-project.properties", ".sonarcloud.properties"):
            self.assertFalse((ROOT / name).exists(), name)
        edge = "      - uses: Quantum-L9/l9-ci-core/.github/actions/run-sonar@" + "a" * 40 + "\n"
        dispatch = "on:\n  workflow_dispatch: {}\njobs:\n  s:\n    steps:\n"
        cases = {
            "the retired Sonar edge": ("sonarcloud.yml", dispatch + edge, ["sonarcloud.yml"]),
            "any other file": ("ci.yml", dispatch + edge, ["ci.yml"]),
            "the central workflow": (
                "ci.yml",
                "on:\n  pull_request: {}\njobs:\n  a:\n    uses: "
                + CORE
                + ".github/workflows/org-ci.yml@"
                + "a" * 40
                + "\n",
                ["ci.yml"],
            ),
            "no Core reference": ("ci.yml", dispatch + "      - run: true\n", []),
        }
        for label, (name, body, expected) in cases.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / name).write_text(body, encoding="utf-8")
                self.assertEqual(core_analysis_callers(Path(tmp)), expected)


if __name__ == "__main__":
    unittest.main()
