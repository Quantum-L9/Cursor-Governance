#!/usr/bin/env python3
"""Regression contract for L9 Analysis SDK policy selection."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import yaml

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
#
# One release edge is sanctioned (CTO ANSWER, CG-RELEASE-C2, option 1; ADR-0061): the
# governance MCP release workflow calls Core's release surfaces exactly as
# Constellation.Gate's l9-release.yml does, through the `core` core-ref binding in
# .l9/bindings.yaml, which the binding engine moves to the revision Core qualified (never
# hand-pinned). The exception is that one file and those two jobs only: job `analysis`
# calls the reusable analyze-semgrep.yml, and job `release` uses the container-release
# action. Any other Core reference in that file, or either surface anywhere else, is still
# a repo-local caller.
RELEASE_EDGE_WORKFLOW = "l9-release.yml"
RELEASE_EDGE_SURFACES = {
    "analysis": CORE + ".github/workflows/analyze-semgrep.yml@",
    "release": CORE + ".github/actions/container-release@",
}


def _is_sanctioned_release_edge(path: Path, text: str) -> bool:
    """True only when every Core reference in ``path`` is the sanctioned release edge."""
    if path.name != RELEASE_EDGE_WORKFLOW:
        return False
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError:
        return False
    jobs = document.get("jobs") if isinstance(document, dict) else None
    if not isinstance(jobs, dict):
        return False
    sanctioned: list[str] = []
    analysis = jobs.get("analysis")
    if isinstance(analysis, dict) and str(analysis.get("uses", "")).startswith(
        RELEASE_EDGE_SURFACES["analysis"]
    ):
        sanctioned.append(str(analysis["uses"]))
    release = jobs.get("release")
    steps = release.get("steps") if isinstance(release, dict) else None
    for step in steps if isinstance(steps, list) else []:
        uses = str(step.get("uses", "")) if isinstance(step, dict) else ""
        if uses.startswith(RELEASE_EDGE_SURFACES["release"]):
            sanctioned.append(uses)
    if len(sanctioned) != len(RELEASE_EDGE_SURFACES):
        return False
    # Every Core path in the file must be one of those located references: the count of
    # occurrences equals the count of sanctioned locations, so a sanctioned pin string
    # reused in another job is still a caller (audit F-2218-3).
    return text.count(CORE) == len(sanctioned)


def core_analysis_callers(workflows: Path) -> list[str]:
    """Workflows that reach into Core, less the one sanctioned release edge."""
    callers = []
    for path in sorted(workflows.glob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        if CORE in text and not _is_sanctioned_release_edge(path, text):
            callers.append(path.name)
    return callers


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

    def test_the_release_edge_is_the_only_sanctioned_core_reference(self) -> None:
        """CG-RELEASE-C2 option 1: l9-release.yml's two jobs, and nothing else."""
        pin = "@" + "a" * 40
        analysis = (
            "  analysis:\n    uses: " + CORE + ".github/workflows/analyze-semgrep.yml" + pin + "\n"
        )
        release = (
            "  release:\n    runs-on: ubuntu-latest\n    steps:\n"
            "      - uses: " + CORE + ".github/actions/container-release" + pin + "\n"
        )
        head = "on:\n  push:\n    tags: ['v*.*.*']\njobs:\n"
        extra = "  extra:\n    uses: " + CORE + ".github/workflows/org-ci.yml" + pin + "\n"
        swapped = (
            "  analysis:\n    runs-on: ubuntu-latest\n    steps:\n"
            "      - uses: " + CORE + ".github/actions/container-release" + pin + "\n"
            "  release:\n    uses: " + CORE + ".github/workflows/analyze-semgrep.yml" + pin + "\n"
        )
        cases = {
            "the sanctioned edge": ("l9-release.yml", head + analysis + release, []),
            "the edge in another file": ("ci.yml", head + analysis + release, ["ci.yml"]),
            "an extra Core reference": (
                "l9-release.yml",
                head + analysis + release + extra,
                ["l9-release.yml"],
            ),
            "only one surface": ("l9-release.yml", head + analysis, ["l9-release.yml"]),
            # F-2218-3: the identical sanctioned pin reused in a third job is a caller.
            "a sanctioned pin reused in another job": (
                "l9-release.yml",
                head + analysis + release + release.replace("  release:", "  second_publish:", 1),
                ["l9-release.yml"],
            ),
            "a second sanctioned step in the release job": (
                "l9-release.yml",
                head
                + analysis
                + release
                + "      - uses: "
                + CORE
                + ".github/actions/container-release"
                + pin
                + "\n",
                ["l9-release.yml"],
            ),
            "surfaces in the wrong jobs": ("l9-release.yml", head + swapped, ["l9-release.yml"]),
            "a Core reference in a comment": (
                "l9-release.yml",
                head + analysis + release + "# see " + CORE + "x\n",
                ["l9-release.yml"],
            ),
        }
        for label, (name, body, expected) in cases.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / name).write_text(body, encoding="utf-8")
                self.assertEqual(core_analysis_callers(Path(tmp)), expected)

    def test_the_release_edge_is_bound_for_the_engine_to_move(self) -> None:
        """The sanctioned pins are never hand-pinned: a core-ref binding names the file."""
        bindings = yaml.safe_load((ROOT / ".l9" / "bindings.yaml").read_text(encoding="utf-8"))
        core_refs = [
            binding
            for binding in bindings["bindings"]
            if binding.get("class") == "core-ref"
            and binding.get("file") == ".github/workflows/" + RELEASE_EDGE_WORKFLOW
        ]
        self.assertEqual(len(core_refs), 1)
        self.assertEqual(core_refs[0]["producer"], "Quantum-L9/l9-ci-core")
        self.assertEqual(core_refs[0]["version_source"], {"kind": "core-qualified"})
        # The engine merges its own green proposal here (founder decision 2026-12-24,
        # l9-ci-core AGENTS.md section 91), which replaces F-2218-5's merge by a person.
        self.assertIs(core_refs[0]["policy"]["auto_merge"], True)


if __name__ == "__main__":
    unittest.main()
