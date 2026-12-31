"""Root pytest configuration.

Additive collection controls kept OUT of pyproject.toml, which is a protected
file (see ORG_INVARIANTS.yaml `protected_paths` and CODEOWNERS): it is only
appended to under governed change-control, never overwritten by tooling.

The Program Execution adapter layer
(`environment/program-execution/{adapters,integrations,conformance,tests}`) is
unittest-based and runs via its own loader `make program-execution-conformance`
(`scripts/run_conformance.py`) with `PYTHONPATH=environment/program-execution`.
Sibling adapters intentionally ship same-named test files (`test_driver.py`,
`test_provider.py`, `test_bridge.py`) with no package `__init__.py`, which
collide under root pytest's prepend import mode; and their
`from adapters.common...` imports require the subsystem PYTHONPATH, not repo
root. Keep the whole adapter-layer test surface out of root discovery. `core/`
tests use repo-root-compatible imports and remain in the default suite.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

# Tests drive the real installer, SessionStart hook and ensure_gov_python.sh
# against this checkout while xdist workers execute from its .venv. While any
# controller registered here is alive, ensure_uv_environment.sh only verifies
# this checkout's environment: no test can lock, mark, seal or re-sync it. One
# file per controller pid, so overlapping or nested sessions each hold their own
# registration and one exiting never lifts another's protection. Files, because
# those tests scrub their child environments.
_UV_PROTECTED = Path(__file__).resolve().parent / ".l9" / "uv-environment.protected.d"


def pytest_configure(config: pytest.Config) -> None:
    if hasattr(config, "workerinput"):  # xdist worker: the controller registers
        return
    try:
        _UV_PROTECTED.mkdir(parents=True, exist_ok=True)
        (_UV_PROTECTED / str(os.getpid())).touch()
    except OSError:
        # Best-effort: a read-only checkout cannot be protected, and failing
        # the whole session over it would be worse than running unprotected.
        pass


def pytest_unconfigure(config: pytest.Config) -> None:
    if hasattr(config, "workerinput"):
        return
    try:
        (_UV_PROTECTED / str(os.getpid())).unlink()
    except OSError:
        # Already gone, or never written: nothing to release. A file left
        # behind is harmless once this pid exits; the script ignores dead holders.
        pass


def _git_in(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def stacked_repo(tmp_path: Path) -> Path:
    """Provide a committed feature branch for all autonomy gate tests.

    This fixture must be root-visible. The scoped publication runner selects
    test files from multiple top-level roots; keeping it in one child
    ``conftest.py`` made the fixture unavailable in that legitimate composite
    selection even though each autonomy module passed in isolation.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    _git_in(repo, "init")
    _git_in(repo, "config", "user.email", "test@example.com")
    _git_in(repo, "config", "user.name", "test")
    (repo / "README.md").write_text("x\n", encoding="utf-8")
    _git_in(repo, "add", "README.md")
    _git_in(repo, "commit", "-m", "init")
    _git_in(repo, "branch", "-M", "main")
    _git_in(repo, "checkout", "-b", "feat/l4-stack")
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    _git_in(repo, "add", "a.txt")
    _git_in(repo, "commit", "-m", "local work")
    return repo


collect_ignore = [
    "environment/program-execution/peer_execution",
    # Owned Claude autonomy suite (python-contract.json claude-code-autonomy).
    "environment/agents/adapters/claude-code/autonomy",
    "environment/program-execution/adapters",
    "environment/program-execution/integrations",
    "environment/program-execution/conformance",
    "environment/program-execution/tests",
    # Program Execution is an eviction target (CANONICAL_LAW
    # PUBLISH_ASSURANCE_DECOUPLING_V1): the generic root suite collects none of
    # its tests. Remove with the eviction slice.
    # Correction 2026-12-29 (this file is append-only; the three lines above
    # stay as written and are superseded): Program Execution's own suites in
    # ops/config/python-contract.json own these tests, so a recursive root run
    # does not collect them a second time.
    # This is not an eviction: CANONICAL_LAW "Program Execution eviction
    # withdrawn (2026-11-13)" item 1, "No eviction is planned." The ignore does
    # not apply to a path named explicitly (CANONICAL_LAW "Program Execution
    # test roots run in the bounded PR selection (2026-12-03)" item 3).
    "environment/program-execution",
    "tests/environment/program_execution",
    # Local runtime / nested worktrees — never root-suite collection targets.
    ".l9",
    # Skill self-check scripts share basename `self_test.py` and collide under
    # pytest prepend import mode. They are invoked by skill tooling, not root CI.
    "skills/l9-repository-renovation/scripts/self_test.py",
    "skills/l9-structured-reasoning/scripts/self_test.py",
    "skills/l9-audit-plans/scripts/self_test.py",
    "skills/l9-plan/scripts/self_test.py",
    "skills/l9-code-maintenance/scripts/self_test.py",
    "skills/l9-pipeline-audit/scripts/self_test.py",
    "skills/l9-pipeline-audit/scripts/audit_plans_self_test.py",
    "skills/l9-repo-sync/scripts/self_test.py",
    "skills/l9-update-agent-docs/scripts/self_test.py",
    "skills/l9-pr-remediation/scripts/self_test.py",
    "skills/l9-skill-compiler/scripts/self_test.py",
    "skills/l9-dag-authoring/scripts/self_test.py",
    "skills/l9-issue-remediation/scripts/self_test.py",
    "skills/l9-ynp/scripts/self_test.py",
    "skills/l9-wire-into-repo/scripts/self_test.py",
    "skills/l9-idea-execute/scripts/self_test.py",
    "skills/l9-plan-simple/scripts/self_test.py",
    "skills/l9-intelligence-harvest/scripts/self_test.py",
    "skills/_archived/l9-pe-campaign-activate/scripts/test_compile_activation_files.py",
    "skills/_archived/l9-pe-campaign-activate/scripts/test_compile_brief.py",
    "skills/_archived/l9-pe-campaign-activate/scripts/test_skill_contract.py",
    "skills/_archived/l9-pe-nuggets/scripts/test_extract_nuggets.py",
    "skills/l9-pr-digest/scripts/self_test.py",
    "skills/l9-pr-audit/scripts/self_test.py",
    # Local PE/PR worktrees must never enter root discovery (import collisions).
    ".l9",
]


@pytest.fixture(autouse=True)
def _merge_authority_strict(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin the merge-authority switch to ``strict`` for every test.

    ``ops/config/merge-authority.json`` ships ``disabled`` (CANONICAL_LAW
    §6.2.16); the merge-gate, grant and recorder suites prove the strict system
    unchanged. Gate subprocesses inherit the override. Tests of the switch
    itself set their own mode.
    """
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "strict")


@pytest.fixture(autouse=True)
def _no_ambient_authority_or_role(
    monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Isolate every test from two machine-level stores SessionStart provisions.

    ``~/.l9/authority/.github`` (ops/scripts/ensure_authority_checkout.sh) is a real
    authority checkout the shared resolver tries before workspace guesses, so a test
    asserting "no authority checkout" saw one and went ACTIVE. ``~/.l9/cto/roles``
    (ops/autonomy/session_role.py) would let a developer's own registered role leak into
    gate tests. Both point at empty per-TEST directories (a SessionStart test provisions
    a real checkout into whatever root it inherits, so a shared root leaks into later
    tests); tests of those stores set their own paths. Gate subprocesses inherit the
    override.
    """
    isolated = tmp_path_factory.mktemp("isolated-machine-stores")
    monkeypatch.setenv("L9_AUTHORITY_MANAGED_ROOT", str(isolated / "authority" / ".github"))
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(isolated / "roles"))


@pytest.fixture(autouse=True)
def _hook_carrier_local(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin the memory hook carrier to ``local`` for every test.

    ``ops/memory/hook_carrier.py`` defaults to ``relay`` on a Claude Code cloud
    container (``CLAUDE_CODE_REMOTE=true``), so the same suite would test the
    local transport on CI and the relay outbox in a cloud session. A host
    marker must not choose what a test proves. Relay tests set
    ``L9_MEMORY_HOOK_CARRIER=relay`` themselves; hook subprocesses inherit the pin.
    """
    monkeypatch.setenv("L9_MEMORY_HOOK_CARRIER", "local")


#: Where friction intake goes under pytest: a repository that does not exist, so a
#: delivery that slips past the in-process guard 404s instead of filing an issue.
TEST_FRICTION_SINK = "l9-test-sink/no-such-intake"


@pytest.fixture(autouse=True)
def _no_live_handoff_delivery(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test delivers a handoff or friction report to the live GitHub tracker.

    The post-publish Stop hooks deliver through ``ops.reports.handoff_delivery``,
    whose default transport is the real ``gh``. A harness that did not stub it filed
    fixture friction (``Org/website-bot#42``, ``sess-state-machine``) as real
    ``[session-friction]`` issues in Cursor-Governance (#846-#855). Two layers:
    the intake points at a repository that does not exist (subprocesses inherit it),
    and the default ``GhApi`` refuses to resolve the real ``gh``. A test that wants a
    transport passes one, or a stub ``gh`` path, explicitly.
    """
    monkeypatch.setenv("L9_FRICTION_INTAKE_REPO", TEST_FRICTION_SINK)
    # nosemgrep: l9.baseline.python.broad-except -- no module, nothing to guard
    try:
        from ops.reports import handoff_delivery as hd
    except Exception:  # noqa: BLE001 - a tree without the module has nothing to guard
        return
    original = hd.GhApi.request

    def guarded(self: object, method: str, path: str, body: object = None) -> object:
        if getattr(self, "gh", None) is None and hd.shutil.which("gh"):
            raise hd.TransportError(
                f"{method} {path}: live GitHub delivery is disabled under pytest "
                "(conftest._no_live_handoff_delivery); pass a transport or a stub gh"
            )
        return original(self, method, path, body)  # type: ignore[arg-type]

    monkeypatch.setattr(hd.GhApi, "request", guarded)


# 2026-11-13 (CANONICAL_LAW PROGRAM_EXECUTION_EVICTION_WITHDRAWN_V1): the
# "Program Execution is an eviction target ... Remove with the eviction slice"
# comment above is superseded. Program Execution is registered (`make
# campaign`) and its tests are owned by the claude-code-autonomy and
# program-execution-controller suites in ops/config/python-contract.json. The
# collect_ignore entries stay: they keep root pytest from double-collecting or
# shadowing those suites' packages. They are not scheduled for removal.


#: Environment the organization's central Core sets on its scoped test phase
#: (Quantum-L9/l9-ci-core run-repository-verification/run.py, PR-TEST-SCOPE):
#: PYTEST_ADDOPTS carries the scope's argsfile (the selected test files), and
#: L9_ANALYZE_REPORT plus the l9_analyze_report entry of PYTEST_PLUGINS write the
#: phase's Analyze report. pytest reads them once, at startup.
_CORE_SCOPE_ENV = ("PYTEST_ADDOPTS", "L9_ANALYZE_REPORT")
_CORE_REPORT_PLUGIN = "l9_analyze_report"


@pytest.fixture(autouse=True)
def _no_inherited_core_test_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    """A nested pytest a test spawns never inherits Core's scope or report.

    Tests that run ``python -m pytest <file>`` in a subprocess inherited
    PYTEST_ADDOPTS, so the nested run also collected every file Core selected for
    the parent and ran them serially: test_auditor_contribution_publication and
    test_w1_commissioning hit the 300 s timeout in Core run 49135325579 (job
    151147644147) while passing in 1.5 s without the scope. The inherited
    PYTEST_PLUGINS and L9_ANALYZE_REPORT would also have the nested run write the
    parent phase's Analyze report. The parent consumed all three at startup, so
    removing them here changes only what subprocesses inherit; a test that wants
    them sets them itself.
    """
    for name in _CORE_SCOPE_ENV:
        monkeypatch.delenv(name, raising=False)
    plugins = os.environ.get("PYTEST_PLUGINS")
    if plugins is not None:
        kept = [p for p in plugins.split(",") if p.strip() and p.strip() != _CORE_REPORT_PLUGIN]
        if kept:
            monkeypatch.setenv("PYTEST_PLUGINS", ",".join(kept))
        else:
            monkeypatch.delenv("PYTEST_PLUGINS")


# --- tests of an optional consumer that is not installed (2026-12-31, lane P1-TESTS) ----
#
# Program Execution consumes this repository's governance and is optional to it. A test of
# its own code has nothing to test when it is not installed. This table is the one place
# that says which tests those are. It acts only while the whole folder is absent: a folder
# that is there but broken, a dangling link included, collects every test, and they fail.
# A test of root governance never belongs here; one that cannot run without Program
# Execution has found a real dependency.

from collections.abc import Callable, Iterable  # noqa: E402 - this file is append-only

_CONSUMER = "environment/program-execution"
#: Path -> the tests in it that test Program Execution's own code; empty means all of them.
_CONSUMER_TESTS: dict[str, tuple[str, ...]] = {
    "tests/environment/program-execution": (),
    "tests/environment/program_execution": (),
    "tests/ops/scripts/test_gen_class_pe_template_manifests.py": (),
    "tests/ops/scripts/test_scoped_program_execution_imports.py": (),
    "ops/scripts/tests/test_select_pr_pytest_paths.py": (
        # The selector picks tests that live in the Program Execution tree.
        "FixtureAndCampaignScopeTests::test_pe_source_selects_the_suite_collectable_tests_that_name_it",
        "UncollectableTargetTests::test_autonomy_source_change_selects_its_twin_test",
        "UncollectableTargetTests::test_peer_core_impl_change_emits_no_repo_root_target",
    ),
    "tests/ops/autonomy/test_cto_lane_admission.py": (
        # The container fill's half of the admission.
        "test_directed_and_autonomous_work_get_identical_admission",
        "test_the_queue_still_decides_outside_a_campaign_tick",
    ),
    "tests/ops/autonomy/test_pec_fill.py": (),
    "tests/ops/autonomy/test_operator_decision_acceptance.py": (
        "test_audit_controller_refuses_an_agent_named_receipt_store",  # imports `pec`
    ),
    "tests/ops/autonomy/test_publish_authority.py": (
        # Reads the branch map in run_campaign.py.
        "test_campaign_default_branch_map_agrees_with_registry",
    ),
    "tests/ops/memory/test_hook_envelope.py": (
        # The only agent-lane reader is Program Execution's context_reader.py.
        "test_agent_lane_readers_never_touch_the_hook_client",
    ),
    "tests/ops/scripts/test_controller_fast_guard.py": (
        "test_consistent_template_passes_without_running_the_suite",
        "test_digest_mismatch_fails_with_the_path",
    ),
    "tests/ops/scripts/test_fast_selection_nightly_coverage.py": (
        "test_live_program_execution_roots_are_owned_by_the_named_nightly_suite",
    ),
    "tests/ops/scripts/test_pr_g_pe_manifests_generated.py": (
        "test_the_named_generators_converge_in_the_named_order",
    ),
    "tests/ops/scripts/test_required_ci_collects_all_tests_audit.py": (
        # The required selection names Program Execution's test folders.
        "test_campaign_lane_test_roots_are_selected",
        "test_every_new_root_is_a_literal_selected_directory",
    ),
    "tests/ops/scripts/test_scoped_dedicated_suites.py": (
        # Program Execution's own suites, scoped to a test file in its tree.
        "test_controller_command_sequence_stays_unchanged",
        "test_scoped_fast_roots_runs_only_the_selected_file",
        "test_six_file_change_selects_the_allowlist_test_not_the_full_catalog",
    ),
    "tests/ops/scripts/test_validate_git_denial_residue.py": (
        # Reads the publication refusal in run_campaign.py.
        "test_a_denial_scoped_to_the_program_execution_runner_is_truthful",
    ),
    "tests/skills/test_l9_plan_campaign_source.py": (
        # Program Execution's verdict on a rendered campaign. What the renderer says
        # without it is tests/skills/l9_plan/test_not_installed.py.
        "test_a_declared_stack_predecessor_is_preserved",
        "test_a_matching_baseline_is_the_pinned_revision",
        "test_a_non_blocking_unknown_is_preserved_and_a_blocking_one_is_refused",
        "test_a_plan_md_without_frontmatter_is_refused",
        "test_a_python_write_receives_the_target_validation_defaults",
        "test_a_refused_rerender_keeps_the_admitted_source",
        "test_a_refused_stamp_restores_the_pipeline_latch",
        "test_a_refused_stamp_restores_the_previously_admitted_artifact_set",
        "test_a_stale_kernel_receipt_is_refused_and_the_plan_is_restored",
        "test_a_verified_gar_decision_survives_into_the_campaign",
        "test_a_verified_gar_plan_is_admitted_with_authority",
        "test_an_admitting_run_without_plan_md_is_refused",
        "test_an_inadmissible_validation_command_is_refused_by_program_execution",
        "test_declared_rollback_preflight_and_write_bounds_survive",
        "test_final_validations_already_bound_add_no_terminal_task",
        "test_missing_or_unknown_decision_authority_is_refused",
        "test_persisted_blueprint_keeps_each_validation_command",
        "test_skill_self_test_stamp_contract_is_executed",
        "test_the_fixture_plan_is_admitted_by_program_execution",
        "test_the_handoff_names_the_stamped_plan_only_after_the_stamp",
        "test_the_plans_own_ordering_scope_and_validation_survive",
        "test_the_projected_repository_identity_is_accepted",
        "test_the_stamp_records_the_blueprint_digest",
        "test_the_terminal_final_validation_task_is_executable",
    ),
}
#: Tests of root governance inside a folder or file the table names whole. They always run.
_ROOT_TESTS_AMONG_THEM: dict[str, tuple[str, ...]] = {
    "tests/environment/program-execution/test_campaign_mk_invocation.py": (
        "test_the_fragment_never_assigns_or_exports_the_invocation",
    ),
    "tests/environment/program-execution/test_pec_container_entrypoint_audit.py": (
        "test_pec_container_is_not_composed_into_the_root_graph",
    ),
    "tests/environment/program-execution/test_pec_worker_environment.py": (
        "test_a_misclassed_gate_lets_an_in_scope_write_proceed",
        "test_a_misclassed_gate_that_cannot_run_blocks_and_is_not_a_skip",
        "test_a_misclassed_gate_that_denies_still_denies",
    ),
    "tests/ops/autonomy/test_pec_fill.py": (
        # The subcommand and the /lcto-pec contract and prompt are root's.
        "test_contract_carries_the_directive_and_command_doc_quotes_it",
        "test_dropping_the_maximum_velocity_line_fails_the_contract",
        "test_dropping_the_rule_fails_the_contract",
        "test_pec_fill_subcommand_is_registered",
        "test_rendered_prompt_carries_proactive_dispatch_to_keep_eight_of_eight",
        "test_rendered_prompt_carries_the_maximum_velocity_directive_verbatim",
        "test_the_lcto_pec_contract_and_prompt_carry_the_work_conserving_rule",
    ),
}
_REPO = Path(__file__).resolve().parent


def _consumer_absent() -> bool:
    folder = _REPO / _CONSUMER
    return not folder.exists() and not folder.is_symlink()


def _consumer_entry(path: Path) -> tuple[str, ...] | None:
    """The table's entry for the file ``path`` or a folder above it, else None."""
    if not path.is_relative_to(_REPO):
        return None
    rel = path.relative_to(_REPO)
    entries = (_CONSUMER_TESTS.get(part.as_posix()) for part in (rel, *rel.parents))
    return next((names for names in entries if names is not None), None)


def _root_tests(path: Path) -> tuple[str, ...]:
    return _ROOT_TESTS_AMONG_THEM.get(path.relative_to(_REPO).as_posix(), ())


def _whole_file_tests_the_consumer(path: Path) -> bool:
    return _consumer_entry(path) == () and not _root_tests(path)


def _item_tests_the_consumer(item: pytest.Item) -> bool:
    names = _consumer_entry(item.path)
    if names is None:
        return False
    name = item.nodeid.partition("[")[0].partition("::")[2]
    return name in names if names else name not in _root_tests(item.path)


class _NotInstalledModule(pytest.Module):
    """A test file of an absent consumer: never imported, holds no test."""

    def collect(self) -> list[pytest.Item | pytest.Collector]:
        return []


def pytest_pycollect_makemodule(
    module_path: Path, parent: pytest.Collector
) -> pytest.Module | None:
    if _consumer_absent() and _whole_file_tests_the_consumer(module_path):
        return _NotInstalledModule.from_parent(parent, path=module_path)
    return None


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if not _consumer_absent():
        return
    kept: list[pytest.Item] = []
    dropped: list[pytest.Item] = []
    for item in items:
        (dropped if _item_tests_the_consumer(item) else kept).append(item)
    if dropped:
        items[:] = kept
        config.hook.pytest_deselected(items=dropped)


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter) -> None:
    """Say which tests an absent consumer leaves uncollected, and why."""
    if not _consumer_absent():
        return
    terminalreporter.section("Program Execution is not installed")
    terminalreporter.line(f"{_CONSUMER} is absent, so the tests of its own code are not collected:")
    for path, names in _CONSUMER_TESTS.items():
        for name in names or ("every test",):
            # No "::": tools that read --collect-only take such a line for a test id.
            terminalreporter.line(f"  {path}: {name.replace('::', '.')}")
    for path, names in _ROOT_TESTS_AMONG_THEM.items():
        for name in names:
            terminalreporter.line(f"  still collected, tests root: {path}: {name}")


@pytest.fixture
def installed_only() -> Callable[[Iterable[str]], list[str]]:
    """Drop the repository paths an absent consumer owns; keep every other path as given.

    For a test of root governance that walks a list naming a file of Program Execution.
    A path the consumer does not own stays in the list, and so does every path while the
    consumer's folder is there, so a missing file still fails the test.
    """

    def keep(paths: Iterable[str]) -> list[str]:
        absent = _consumer_absent()
        return [p for p in paths if not (absent and f"{p}/".startswith(f"{_CONSUMER}/"))]

    return keep
