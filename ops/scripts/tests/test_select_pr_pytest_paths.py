"""Unit tests for local make pr pytest path selection (plan T3/T4)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

import pytest

SCRIPT_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from select_pr_pytest_paths import (  # noqa: E402
    _drop_unrunnable,
    root_addopts_ignores,
    root_collect_ignores,
    root_norecursedirs,
    select_pr_pytest_paths,
    skill_mirror_tests,
)

PE = "environment/program-execution/peer_execution/autonomy/tests"
GENERATED = "environment/agents/generated-data/tests"


def _registry(path: Path) -> Path:
    path.write_text(
        json.dumps(
            {
                "suites": [
                    {"id": "repo-root", "owned_paths": ["."]},
                    {"id": "claude-code-autonomy", "owned_paths": [PE]},
                    {"id": "generated-data", "owned_paths": [GENERATED]},
                ]
            }
        ),
        encoding="utf-8",
    )
    return path


LIVE_REGISTRY = SCRIPT_DIR.parent / "config" / "python-contract.json"


def _pytest_owner_id(path: str) -> str | None:
    """The one non-root pytest suite in the live registry that owns *path*, if any."""
    suites = json.loads(LIVE_REGISTRY.read_text(encoding="utf-8")).get("suites") or []
    owners = [
        str(suite.get("id"))
        for suite in suites
        if str(suite.get("kind") or "pytest") == "pytest"
        and "." not in (suite.get("owned_paths") or [])
        and any(
            path == str(root) or path.startswith(str(root).rstrip("/") + "/")
            for root in (suite.get("owned_paths") or [])
        )
    ]
    return owners[0] if len(owners) == 1 else None


class SelectPrPytestPathsTests(unittest.TestCase):
    def test_autonomy_only_change_excludes_pe_and_generated_data(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            registry = _registry(Path(raw) / "python-contract.json")
            selected = select_pr_pytest_paths(
                [
                    "ops/autonomy/merge_gate.py",
                    "tests/ops/autonomy/test_merge_gate.py",
                ],
                registry=registry,
            )
        self.assertIn("tests/ops/autonomy/test_merge_gate.py", selected)
        self.assertNotIn(".", selected)
        self.assertFalse(any(PE in item or item == PE for item in selected))
        self.assertFalse(any(GENERATED in item or item == GENERATED for item in selected))

    def test_a_directory_is_never_split_by_a_parent_directory_target(self) -> None:
        # pytest builds one `Dir` node per contiguous run of arguments; the
        # second `tests/ops/memory` node here lost the directory's conftest
        # fixtures (`fixture 'bound' not found`).
        changed = [
            "tests/ops/memory/test_secret_isolation.py",
            "tests/ops/test_precommit_helm_yaml_exclude.py",
            "tests/ops/memory/test_control_plane_client.py",
        ]
        with tempfile.TemporaryDirectory() as raw:
            registry = _registry(Path(raw) / "python-contract.json")
            selected = select_pr_pytest_paths(changed, registry=registry)
        self.assertEqual(sorted(changed), selected)
        parents = [str(Path(item).parent) for item in selected]
        runs = [parent for i, parent in enumerate(parents) if i == 0 or parents[i - 1] != parent]
        self.assertEqual(len(runs), len(set(runs)), f"a directory is split: {selected}")

    def test_never_emits_repo_root_dot(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            registry = _registry(Path(raw) / "python-contract.json")
            selected = select_pr_pytest_paths(
                ["ops/scripts/run_pr_gate.sh", "ops/scripts/select_pr_pytest_paths.py"],
                registry=registry,
            )
        self.assertNotIn(".", selected)

    def test_non_dot_owned_path_still_selects_that_suite(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            registry = _registry(Path(raw) / "python-contract.json")
            selected = select_pr_pytest_paths(
                [f"{PE}/test_worker.py"],
                registry=registry,
            )
        self.assertIn(f"{PE}/test_worker.py", selected)
        self.assertNotIn(".", selected)
        self.assertNotIn(GENERATED, selected)

    def test_unowned_impl_without_inferred_test_stays_in_its_tests_dir(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            registry = _registry(Path(raw) / "python-contract.json")
            selected = select_pr_pytest_paths(
                ["ops/scripts/no_such_helper_xyz.py"],
                registry=registry,
            )
        self.assertNotIn(".", selected)
        self.assertNotIn(PE, selected)
        self.assertNotIn(GENERATED, selected)
        # This module names the missing helper, so it is a named test — not
        # the whole sibling tests/ directory.
        self.assertEqual(
            ["ops/scripts/tests/test_select_pr_pytest_paths.py"],
            selected,
        )


class UncollectableTargetTests(unittest.TestCase):
    """A target the root conftest excludes is not a repo-root pytest target.

    Handing such a path to the repo-root suite as an explicit argument overrides
    `collect_ignore` and fails on import, which is what blocked `make pr` on any
    change under `peer_execution/`. These use the real registry and conftest
    because the behavior is about this repository's actual topology.
    """

    PEER_CORE = "environment/program-execution/peer_execution"

    def test_root_collect_ignores_names_the_peer_execution_tree(self) -> None:
        self.assertIn(self.PEER_CORE, root_collect_ignores())

    @pytest.mark.optional_consumer
    def test_peer_core_impl_change_emits_no_repo_root_target(self) -> None:
        selected = select_pr_pytest_paths([f"{self.PEER_CORE}/base.py"])
        targets = [item for item in selected if item.startswith(self.PEER_CORE)]
        # Its own suite collects them since 2026-12-23; the repo-root suite must not.
        self.assertEqual(
            {_pytest_owner_id(item) for item in targets},
            {"program-execution-packages"},
            msg=f"emitted an uncollectable peer_execution target: {selected}",
        )

    def test_changed_autonomy_test_is_kept_for_the_claude_code_autonomy_suite(self) -> None:
        """Root-ignored, but the registered claude-code-autonomy pytest suite collects it."""
        changed = f"{self.PEER_CORE}/autonomy/tests/test_scheduler.py"
        self.assertEqual(
            [_pytest_owner_id(changed)],
            ["claude-code-autonomy"],
        )
        self.assertIn(changed, select_pr_pytest_paths([changed]))

    @pytest.mark.optional_consumer
    def test_autonomy_source_change_selects_its_twin_test(self) -> None:
        selected = select_pr_pytest_paths([f"{self.PEER_CORE}/autonomy/scheduler.py"])
        self.assertIn(f"{self.PEER_CORE}/autonomy/tests/test_scheduler.py", selected)

    def test_root_conftest_change_is_not_a_collect_target(self) -> None:
        selected = select_pr_pytest_paths(["conftest.py"])
        self.assertNotIn("conftest.py", selected)


if __name__ == "__main__":
    unittest.main()


class NonPythonChangeTests(unittest.TestCase):
    """A shell or config change is not an untested change.

    `select_pr_pytest_paths` filtered the changed set to `.py`, so editing
    `ops/scripts/run_pr_gate.sh` selected nothing and went straight to CI — where
    `ops/scripts/tests/test_bootstrap_invariants.py` (which keys SWALLOW_BASELINE
    on that exact path) failed. Tests that name a file are the tests that assert
    about it.
    """

    CHANGED_SHELL = "ops/scripts/run_pr_gate.sh"

    def test_shell_change_selects_the_tests_that_name_it(self) -> None:
        selected = select_pr_pytest_paths([self.CHANGED_SHELL])
        self.assertIn("ops/scripts/tests/test_bootstrap_invariants.py", selected)

    def test_shell_change_selection_matches_a_name_scan(self) -> None:
        """The machine must find what a careful reader would find by hand."""

        repo_root = Path(__file__).resolve().parents[3]
        # Root pytest never collects what conftest / addopts ignore, so a
        # careful reader would not expect those either.
        ignored = root_collect_ignores() + root_addopts_ignores()
        expected = {
            rel
            for path in repo_root.rglob("test_*.py")
            if ".venv" not in path.parts
            and "fixtures" not in path.parts
            and self.CHANGED_SHELL in path.read_text(encoding="utf-8", errors="ignore")
            and not any(
                (rel := path.relative_to(repo_root).as_posix()) == root
                or rel.startswith(root.rstrip("/") + "/")
                for root in ignored
            )
        }
        selected = set(select_pr_pytest_paths([self.CHANGED_SHELL]))
        self.assertTrue(expected)
        self.assertTrue(
            expected <= selected,
            f"missed tests that name the file: {sorted(expected - selected)}",
        )

    def test_still_never_emits_repo_root_dot(self) -> None:
        selected = select_pr_pytest_paths([self.CHANGED_SHELL, "Makefile"])
        self.assertNotIn(".", selected)

    def test_unreferenced_non_python_file_selects_nothing(self) -> None:
        """No invented targets when nothing names the file.

        The path is assembled at run time on purpose: writing the literal here
        would make this very module name it, and the scan would then correctly
        select this file — a self-referential pass that proves nothing.
        """

        unreferenced = "/".join(["docs", "plans", uuid.uuid4().hex + ".plan.md"])
        selected = select_pr_pytest_paths([unreferenced])
        self.assertEqual([], selected)

    def test_mixed_change_set_keeps_both_kinds(self) -> None:
        selected = select_pr_pytest_paths([self.CHANGED_SHELL, "ops/scripts/pr_gate_failure.py"])
        self.assertIn("ops/scripts/tests/test_bootstrap_invariants.py", selected)
        self.assertIn("tests/ops/scripts/test_pr_gate_failure.py", selected)

    def test_generic_basename_does_not_union_the_catalog(self) -> None:
        makefile_only = set(select_pr_pytest_paths(["Makefile"]))
        shell = set(select_pr_pytest_paths([self.CHANGED_SHELL]))
        self.assertIn("ops/scripts/tests/test_bootstrap_invariants.py", shell)
        self.assertLess(len(makefile_only), 8, makefile_only)

    def test_wide_change_set_keeps_named_shell_tests_without_catalog_dump(self) -> None:
        wide = [
            self.CHANGED_SHELL,
            "Makefile",
            "LICENSE",
            "hooks.json",
            "pyproject.toml",
            "requirements.txt",
            "uv.lock",
            "ops/hooks/hooks.json.template",
            "AGENTS.md",
            "README.md",
        ]
        wide.extend([f"docs/plans/fake_{i}.plan.md" for i in range(60)])
        selected = select_pr_pytest_paths(wide)
        self.assertIn("ops/scripts/tests/test_bootstrap_invariants.py", selected)
        self.assertNotIn(".", selected)
        # Judged by what the other 69 files add. A limit on the total failed on main once enough
        # tests named the shell script, which is the selector working, not a catalog dump.
        named = set(select_pr_pytest_paths([self.CHANGED_SHELL]))
        self.assertLessEqual(named, set(selected))
        self.assertLess(len(set(selected) - named), 12, sorted(set(selected) - named))


class FixtureAndCampaignScopeTests(unittest.TestCase):
    """Fixture/MANIFEST basenames must not union the catalog.

    A compiler-only change must stay smaller than one that includes
    campaign_input.py, and must not pull test_run_campaign.py.
    """

    CAMPAIGN_TEST = "environment/program-execution/scripts/tests/test_run_campaign.py"
    COMPILER_SRC = "environment/program-execution/compiler/architecture_intent.py"
    CAMPAIGN_SRC = "environment/program-execution/scripts/campaign_input.py"
    FIXTURE = (
        "environment/program-execution/compiler/tests/conformance/"
        "fixtures/01_one_sentence_intent/expect.yaml"
    )

    def test_expect_yaml_basename_does_not_select_campaign_suite(self) -> None:
        selected = select_pr_pytest_paths([self.FIXTURE])
        self.assertNotIn(self.CAMPAIGN_TEST, selected)
        self.assertLess(len(selected), 8, selected)

    def test_manifest_basename_does_not_union_the_catalog(self) -> None:
        selected = select_pr_pytest_paths(["MANIFEST.yaml"])
        self.assertLess(len(selected), 8, selected)

    def test_compiler_only_change_excludes_campaign_runner(self) -> None:
        selected = select_pr_pytest_paths([self.COMPILER_SRC])
        self.assertNotIn(self.CAMPAIGN_TEST, selected)

    @pytest.mark.optional_consumer
    def test_pe_source_selects_the_suite_collectable_tests_that_name_it(self) -> None:
        """A PE source with no test twin selects the tests naming it that a suite collects."""
        autonomy = "environment/program-execution/peer_execution/autonomy"
        selected = select_pr_pytest_paths([f"{autonomy}/merge_coordinator.py"])
        self.assertIn(f"{autonomy}/tests/test_join_merge.py", selected)

    def test_pe_sources_select_only_tests_a_pytest_suite_can_collect(self) -> None:
        """A PE test no registered pytest suite owns is still dropped, never handed to root."""
        sources = (
            self.CAMPAIGN_SRC,
            self.COMPILER_SRC,
            "environment/program-execution/peer_execution/autonomy/merge_coordinator.py",
        )
        for source in sources:
            selected = select_pr_pytest_paths([source])
            orphaned = [
                item
                for item in selected
                if item.startswith("environment/program-execution/")
                and _pytest_owner_id(item) is None
            ]
            self.assertFalse(
                orphaned,
                msg=f"{source} selected PE tests no pytest suite collects: {selected}",
            )


class AddoptsIgnoreTests(unittest.TestCase):
    """A path ignored via pyproject addopts is as unrunnable as a conftest one.

    `--ignore` filters directory recursion; it does not survive the path being
    named as an explicit argument. So a selector that drops only
    `collect_ignore` paths hands pytest the very module the exclusion exists to
    keep out. `workflows/dags/test_pipeline_dag.py` is that case: a DAG module
    that merely matches `test_*.py`, whose import registers `test-pipeline-v1`
    and raises when `workflows.dags` already loaded it.
    """

    DAG_MODULE = "workflows/dags/test_pipeline_dag.py"

    def test_addopts_ignores_are_read_from_pyproject(self) -> None:
        self.assertIn(self.DAG_MODULE, root_addopts_ignores())

    def test_addopts_and_conftest_ignores_are_distinct_sources(self) -> None:
        # The bug was reading one and assuming it covered both.
        self.assertNotIn(self.DAG_MODULE, root_collect_ignores())

    def test_ignored_dag_module_is_not_selected_when_changed(self) -> None:
        self.assertNotIn(self.DAG_MODULE, select_pr_pytest_paths([self.DAG_MODULE]))

    def test_sibling_real_tests_still_selected_alongside_it(self) -> None:
        sibling = "tests/workflows/test_dag_authoring_alignment.py"
        selected = select_pr_pytest_paths([self.DAG_MODULE, sibling])
        self.assertIn(sibling, selected)
        self.assertNotIn(self.DAG_MODULE, selected)


class HookSettingsVelocityTests(unittest.TestCase):
    """Popular hook/settings basenames must not fan out; owners stay selected."""

    HOOK = "environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh"
    SESSION = "environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh"
    SETTINGS = "environment/agents/adapters/claude-code/settings.template.json"
    PE_SMOKE = "environment/program-execution/scripts/tests/test_pe_smoke_campaign.py"
    RARE_SHELL = "ops/scripts/run_pr_gate.sh"
    CONTRACT = SCRIPT_DIR.parent / "config" / "python-contract.json"

    def _owners(self, changed: str) -> list[str]:
        data = json.loads(self.CONTRACT.read_text(encoding="utf-8"))
        owners = data["local_pr_check"]["shell_owners"][changed]
        self.assertTrue(owners)
        return [str(item) for item in owners]

    def test_hook_change_does_not_select_pe_smoke(self) -> None:
        selected = select_pr_pytest_paths([self.HOOK])
        self.assertNotIn(self.PE_SMOKE, selected)

    def test_hook_change_selects_every_owner(self) -> None:
        selected = set(select_pr_pytest_paths([self.HOOK]))
        missing = set(self._owners(self.HOOK)) - selected
        self.assertFalse(missing, missing)

    def test_mapped_path_never_selects_empty(self) -> None:
        for path in (self.HOOK, self.SESSION, self.SETTINGS):
            selected = select_pr_pytest_paths([path])
            self.assertTrue(selected, f"empty-select on mapped path {path}")

    def test_session_start_selects_every_owner(self) -> None:
        selected = set(select_pr_pytest_paths([self.SESSION]))
        missing = set(self._owners(self.SESSION)) - selected
        self.assertFalse(missing, missing)

    def test_settings_template_selects_every_owner(self) -> None:
        selected = set(select_pr_pytest_paths([self.SETTINGS]))
        missing = set(self._owners(self.SETTINGS)) - selected
        self.assertFalse(missing, missing)

    def test_rare_shell_full_path_scan_intact(self) -> None:
        selected = select_pr_pytest_paths([self.RARE_SHELL])
        self.assertIn("ops/scripts/tests/test_bootstrap_invariants.py", selected)

    def test_makefile_generic_basename_unchanged(self) -> None:
        makefile_only = set(select_pr_pytest_paths(["Makefile"]))
        self.assertLess(len(makefile_only), 8, makefile_only)

    def test_contract_change_does_not_select_pe_controller_import_graph(self) -> None:
        selected = select_pr_pytest_paths(["ops/config/python-contract.json"])
        self.assertNotIn(
            "environment/program-execution/core/program-execution-controller-template"
            "/scripts/tests/test_import_graph.py",
            selected,
        )
        self.assertNotIn(self.PE_SMOKE, selected)

    def test_session_start_selects_portable_timeout_owner(self) -> None:
        selected = select_pr_pytest_paths([self.SESSION])
        self.assertIn("ops/scripts/tests/test_session_start_runtime_report.py", selected)

    def test_settings_template_selects_budget_parity_owner(self) -> None:
        selected = select_pr_pytest_paths([self.SETTINGS])
        self.assertIn(
            "environment/agents/adapters/claude-code/tests/test_session_start_partial_emit.py",
            selected,
        )


class ContractIngestStripTests(unittest.TestCase):
    """Padded contract entries must match after ingest, not keep the spaces."""

    def test_padded_generic_basename_and_exclude_are_stripped(self) -> None:
        from select_pr_pytest_paths import (
            _generic_basenames,
            _shell_owners,
            _velocity_exclude,
        )

        padded_exclude = " environment/program-execution/scripts/tests/test_pe_smoke_campaign.py "
        with tempfile.TemporaryDirectory() as raw:
            registry = Path(raw) / "python-contract.json"
            registry.write_text(
                json.dumps(
                    {
                        "suites": [{"id": "repo-root", "owned_paths": ["."]}],
                        "local_pr_check": {
                            "generic_basenames": [" settings.json "],
                            "shell_owners": {
                                " environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh ": [
                                    " tests/environment/adapters/test_l9_hook_exec_refresh.py "
                                ]
                            },
                            "velocity_exclude": [padded_exclude],
                        },
                    }
                ),
                encoding="utf-8",
            )
            self.assertIn("settings.json", _generic_basenames(registry))
            owners = _shell_owners(registry)
            self.assertEqual(
                owners["environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh"],
                ["tests/environment/adapters/test_l9_hook_exec_refresh.py"],
            )
            self.assertIn(
                "environment/program-execution/scripts/tests/test_pe_smoke_campaign.py",
                _velocity_exclude(registry),
            )


class CommandSuiteOwnershipTests(unittest.TestCase):
    """A root-ignored test owned only by a non-pytest suite is not a pytest target.

    The ``skill-contracts`` suite (``command_sequence``) owns ``skills``; its
    ownership used to keep the conftest-ignored ``skills/_archived/**`` tests in
    the repo-root scoped run, where the explicit argument overrode
    ``collect_ignore`` and collection failed on import.
    """

    ARCHIVED = "skills/_archived/l9-pe-campaign-activate/scripts/test_compile_activation_files.py"

    def test_archived_skill_test_is_root_ignored(self) -> None:
        self.assertIn(self.ARCHIVED, root_collect_ignores())

    def test_command_suite_ownership_does_not_keep_an_ignored_path(self) -> None:
        suites = [
            {"id": "repo-root", "kind": "pytest", "owned_paths": ["."]},
            {"id": "skill-contracts", "kind": "command_sequence", "owned_paths": ["skills"]},
        ]
        keep, dropped = _drop_unrunnable([self.ARCHIVED], suites)
        self.assertEqual((keep, dropped), ([], [self.ARCHIVED]))

    def test_a_pytest_suite_that_owns_the_path_still_keeps_it(self) -> None:
        suites = [
            {"id": "repo-root", "kind": "pytest", "owned_paths": ["."]},
            {"id": "skills-pytest", "kind": "pytest", "owned_paths": ["skills/_archived"]},
        ]
        keep, _ = _drop_unrunnable([self.ARCHIVED], suites)
        self.assertEqual(keep, [self.ARCHIVED])

    def test_live_registry_never_selects_the_archived_test(self) -> None:
        selected = select_pr_pytest_paths(["skills/AUTONOMY_MANIFEST.yaml", self.ARCHIVED])
        self.assertNotIn(self.ARCHIVED, selected)


class NorecursedirsTests(unittest.TestCase):
    """A test under a `norecursedirs` directory is never a scoped target.

    `skills/_archived/l9-idea-foundry/scripts/test_factory_qualification.py` is in
    no conftest `collect_ignore` list; only `norecursedirs = ["_archived", ...]`
    keeps root pytest out of it. A change to a file whose name this test mentions selected it,
    the explicit argument overrode `norecursedirs`, and collection failed on
    `import self_test`.
    """

    ARCHIVED = "skills/_archived/l9-idea-foundry/scripts/test_factory_qualification.py"
    ROOT_ONLY = [{"id": "repo-root", "kind": "pytest", "owned_paths": ["."]}]

    def test_norecursedirs_are_read_from_pyproject(self) -> None:
        self.assertIn("_archived", root_norecursedirs())

    def test_path_under_a_norecursedir_is_dropped(self) -> None:
        self.assertNotIn(self.ARCHIVED, root_collect_ignores())
        keep, dropped = _drop_unrunnable([self.ARCHIVED], self.ROOT_ONLY)
        self.assertEqual((keep, dropped), ([], [self.ARCHIVED]))

    def test_only_directory_components_match(self) -> None:
        live = "tests/ops/scripts/test_select_pr_pytest_paths.py"
        keep, dropped = _drop_unrunnable([live], self.ROOT_ONLY)
        self.assertEqual((keep, dropped), ([live], []))

    def test_live_registry_never_selects_it_for_a_name_match(self) -> None:
        # The archived test names `architecture.yaml`; selection is by name, so this
        # binding selected it before norecursedirs was honoured.
        selected = select_pr_pytest_paths(["governance/projection-bindings/architecture.yaml"])
        self.assertNotIn(self.ARCHIVED, selected)
        self.assertFalse(any("/_archived/" in item for item in selected))


class SkillMirrorTestsTests(unittest.TestCase):
    """A skill script change selects that skill's `tests/skills/<name>/` tree.

    `skills/l9-pr-remediation/scripts/protocol.py` used to select only the
    skill-contracts `skills` target, so PR #688 merged a publish-route constant
    that broke four tests in `tests/skills/l9_pr_remediation/` unseen. These use
    the real registry because the mirror tree is this repository's topology.
    """

    PROTOCOL = "skills/l9-pr-remediation/scripts/protocol.py"
    MIRROR = "tests/skills/l9_pr_remediation"

    def test_skill_script_change_selects_its_mirror_tests(self) -> None:
        self.assertIn(self.MIRROR, select_pr_pytest_paths([self.PROTOCOL]))

    def test_mirror_is_added_on_top_of_the_existing_selection(self) -> None:
        self.assertIn("skills", select_pr_pytest_paths([self.PROTOCOL]))

    def test_a_changed_mirror_test_collapses_into_the_directory(self) -> None:
        selected = select_pr_pytest_paths(
            [self.PROTOCOL, f"{self.MIRROR}/test_protocol.py"],
        )
        self.assertIn(self.MIRROR, selected)
        self.assertNotIn(f"{self.MIRROR}/test_protocol.py", selected)

    def test_skill_without_a_mirror_tree_selects_none(self) -> None:
        self.assertIsNone(skill_mirror_tests("skills/l9-ynp/scripts/no_such_module.py"))

    def test_only_skill_scripts_map_to_the_mirror(self) -> None:
        self.assertIsNone(skill_mirror_tests("skills/l9-pr-remediation/SKILL.md"))
        self.assertIsNone(skill_mirror_tests("skills/l9-pr-remediation/references/x.py"))
        self.assertIsNone(skill_mirror_tests("ops/scripts/protocol.py"))
        self.assertEqual(
            skill_mirror_tests("skills/l9-pr-remediation/scripts/lib/helper.py"),
            self.MIRROR,
        )
