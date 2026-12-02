"""PR CI Test Suite uses the same changed-file selector as local make pr."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "ops" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import run_python_test_suites as suite_runner  # noqa: E402
import select_pr_pytest_paths as selector  # noqa: E402
from run_python_test_suites import (  # noqa: E402
    _load_json,
    _suite_env,
    _suite_intersects,
    strip_ceremony_knobs,
    validate_registry,
)
from select_pr_pytest_paths import (  # noqa: E402
    REGISTRY_PATH,
    classify_pr_scope,
    infer_test_path,
    select_pr_pytest_paths,
)
from select_pr_pytest_paths import tests_naming_path as naming_path  # noqa: E402

WORKFLOW = ROOT / ".github" / "workflows" / "l9-lint-test.yml"
RULE_48 = ROOT / "rules" / "48-make-pr-remediation.mdc"
SURFACE = ROOT / "ops" / "autonomy" / "surface_profile.yaml"
REMEDIATOR_SKILL = ROOT / "skills" / "l9-pr-remediation" / "SKILL.md"


STACKED = "github.event.pull_request.base.ref != github.event.repository.default_branch"
BOUNDED_IF = (
    "github.event_name != 'merge_group' && (github.event_name == 'push'"
    f" || (github.event_name == 'pull_request' && {STACKED}))"
)
FULL_IF = "github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'"
# CI-DEDUP-CG: on pull_request and merge_group Core's required "Analyze (central
# Core)" owns `make test-fast`; Test Suite runs the stdlib contract check there.
PR_IF = "github.event_name == 'pull_request' || github.event_name == 'merge_group'"
NOT_PR_IF = (
    f"github.event_name != 'merge_group' && (github.event_name != 'pull_request' || {STACKED})"
)


def _test_suite_steps() -> dict[str, dict]:
    import yaml

    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    job = workflow["jobs"]["test"]
    assert job["name"] == "Test Suite"
    return {step.get("name", ""): step for step in job["steps"]}


def test_test_suite_is_bounded_on_judged_events_and_full_only_nightly() -> None:
    """Issue #1162: Core's required expense judge reads every pull_request,
    merge_group and push step. Push, and a pull request whose base is not the
    default branch (a stacked PR: Core's ruleset does not run there), run `make
    test-fast` (a literal, BOUNDED selection); a default-branch pull_request and
    merge_group run no pytest, because Core's required check owns test-fast there
    (CI-DEDUP-CG); the runtime-selected
    registry suite runs only on schedule and workflow_dispatch, so the whole
    suite still runs nightly."""
    import yaml

    text = WORKFLOW.read_text(encoding="utf-8")
    triggers = yaml.safe_load(text)[True]
    assert triggers["schedule"] and triggers["schedule"][0]["cron"].strip()
    assert {"pull_request", "merge_group", "push", "workflow_dispatch"} <= set(triggers)
    assert "name: Lint and Type Check" in text

    steps = _test_suite_steps()
    bounded = steps["pytest bounded selection (make test-fast)"]
    assert bounded["if"] == BOUNDED_IF
    assert bounded["run"].strip() == "make --no-print-directory test-fast"
    full = steps["pytest full suite with coverage (nightly and on demand)"]
    assert full["if"] == FULL_IF
    assert full["run"].strip() == (
        ".venv/bin/python ops/scripts/run_python_test_suites.py --profile ci"
    )
    topology = steps["Test topology contract (pull_request and merge_group)"]
    assert topology["if"] == PR_IF
    assert topology["run"].strip() == "python3 ops/scripts/validate_python_contract.py"
    assert steps["Install test tools"]["if"] == NOT_PR_IF
    for name, step in steps.items():
        run = str(step.get("run", ""))
        assert 'gh api "repos/' not in run, name
        assert "--changed-file" not in run, f"{name}: a runtime-selected PR scope"
        invokes = ("run_python_test_suites.py", "-m pytest", "test-fast", "make test")
        if any(token in run for token in invokes):
            assert step.get("if") in (BOUNDED_IF, FULL_IF), f"{name}: unguarded test step"
    active = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
    assert sum(line.count("run_python_test_suites.py") for line in active) == 1


def test_test_suite_environment_is_owned_by_ensure_gov_python() -> None:
    """The Test Suite venv is materialized by the repository's own owner, once.

    Regression (PR #696 CI): a raw ``uv sync`` built ``.venv`` without the
    readiness state ``ensure_uv_environment.sh`` owns (``.l9-uv-fingerprint``,
    the memory artifact seal). The first repository test to reach
    ``run_pr_gate.sh`` → ``ensure_gov_python.sh`` then re-entered sync + seal
    under live xdist workers and ``.venv/bin/python3`` vanished mid-run. The
    wrapper must run before pytest, and nothing else may sync that venv.
    """
    text = WORKFLOW.read_text(encoding="utf-8")
    test_block = text.split("name: Test Suite", 1)[1]
    active = [line for line in test_block.splitlines() if not line.lstrip().startswith("#")]
    active_text = "\n".join(active)
    assert 'bash ops/scripts/ensure_gov_python.sh "$PWD"' in active_text
    assert "uv sync" not in active_text, "one environment owner: no raw uv sync in Test Suite"
    for pytest_entry in ("make --no-print-directory test-fast", "run_python_test_suites.py"):
        assert active_text.index("ensure_gov_python.sh") < active_text.index(pytest_entry), (
            "the environment must be complete before pytest-xdist starts"
        )
    assert sum(line.count("run_python_test_suites.py") for line in active) == 1
    # `uv run --frozen` re-syncs the venv and reinstalls the pip-sealed memory
    # wheel from the lock's path source, erasing the PEP 610 seal the owner
    # just wrote; the first gate call under xdist would then force-reinstall
    # it again. The runner is invoked with the verified locked interpreter,
    # exactly as run_pr_gate.sh does locally.
    assert "uv run" not in active_text, "no uv run in Test Suite: it undoes the memory seal"
    assert ".venv/bin/python ops/scripts/run_python_test_suites.py" in active_text
    assert 'gh api "repos/' not in active_text


def test_required_check_names_stay() -> None:
    assert "name: Test Suite" in WORKFLOW.read_text(encoding="utf-8")
    assert "name: Lint and Type Check" in WORKFLOW.read_text(encoding="utf-8")
    assert "name: Root-file append-only gate" in (
        ROOT / ".github" / "workflows" / "root-file-protection.yml"
    ).read_text(encoding="utf-8")
    governance = (ROOT / ".github" / "workflows" / "governance-self-check.yml").read_text(
        encoding="utf-8"
    )
    hygiene = (ROOT / ".github" / "workflows" / "repo-hygiene.yml").read_text(encoding="utf-8")
    assert "name: governance-self-check" in governance
    assert "name: repo-hygiene" in hygiene


def test_runner_help_names_local_and_pull_request() -> None:
    help_text = (SCRIPTS / "run_python_test_suites.py").read_text(encoding="utf-8")
    assert "changed-file selector for local make pr and pull_request CI" in help_text
    assert "Local pr-check only" not in help_text


def test_standing_remediate_zero_string_gone_from_live_surfaces() -> None:
    """Ceremony publish stays ``PR_REMEDIATE=0 make pr``.

    Rule 48 and surface_profile.yaml teach that ceremony. Remediator
    SKILL.md verifies with ``make precommit-repo``. An in-scope fix
    publishes with ``git push``. A fix that touches a file outside the
    PR publishes a stacked child with ``PR_STACK=auto PR_REMEDIATE=0 make pr``
    (ADR-0052).
    """
    assert "PR_REMEDIATE=0 make pr" in RULE_48.read_text(encoding="utf-8")
    assert "PR_REMEDIATE=0 make pr" in SURFACE.read_text(encoding="utf-8")
    skill = REMEDIATOR_SKILL.read_text(encoding="utf-8")
    assert "make precommit-repo" in skill
    assert "git push" in skill
    assert "PR_STACK=auto PR_REMEDIATE=0 make pr" in skill


def test_foo_py_maps_to_named_test_not_dot(tmp_path: Path) -> None:
    (tmp_path / "ops" / "scripts").mkdir(parents=True)
    (tmp_path / "tests" / "ops" / "scripts").mkdir(parents=True)
    (tmp_path / "ops" / "scripts" / "foo.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "tests" / "ops" / "scripts" / "test_foo.py").write_text(
        "def test_foo() -> None:\n    assert True\n", encoding="utf-8"
    )
    assert infer_test_path("ops/scripts/foo.py", repo_root=tmp_path) == (
        "tests/ops/scripts/test_foo.py"
    )


def test_live_ops_script_change_skips_non_owner_suites() -> None:
    changed = ["ops/scripts/select_pr_pytest_paths.py"]
    selected = select_pr_pytest_paths(changed)
    assert "." not in selected
    assert any("test_select_pr_pytest_paths.py" in item for item in selected)
    suites = validate_registry(_load_json(REGISTRY_PATH))
    by_id = {suite["id"]: suite for suite in suites}
    assert _suite_intersects(by_id["repo-root"], selected, changed, selector)
    for suite_id in (
        "skill-contracts",
        "subagent-generated-data-wave3",
    ):
        assert not _suite_intersects(by_id[suite_id], selected, changed, selector), suite_id


def test_changed_or_new_skill_self_test_selects_skill_contracts() -> None:
    suites = validate_registry(_load_json(REGISTRY_PATH))
    by_id = {suite["id"]: suite for suite in suites}
    for changed in (
        ["skills/l9-wire-into-repo/scripts/self_test.py"],
        ["skills/l9-future-skill/scripts/self_test.py"],
    ):
        selected = select_pr_pytest_paths(changed)
        assert _suite_intersects(by_id["skill-contracts"], selected, changed, selector)


def test_directory_path_selects_non_generic_basename_mentions(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_full.py").write_text('assert "ops/scripts/run_pr_gate.sh"\n', encoding="utf-8")
    (tests / "test_base.py").write_text('assert "run_pr_gate.sh"\n', encoding="utf-8")
    (tests / "test_make.py").write_text('assert "Makefile"\n', encoding="utf-8")
    selected = naming_path("ops/scripts/run_pr_gate.sh", repo_root=tmp_path)
    assert selected == ["tests/test_full.py", "tests/test_base.py"]
    generic = naming_path("ops/scripts/Makefile", repo_root=tmp_path)
    assert generic == []


def test_run_pr_gate_selects_lifecycle_and_failure_suites() -> None:
    selected = naming_path("ops/scripts/run_pr_gate.sh")
    assert "tests/ops/scripts/test_pr_lifecycle.py" in selected
    assert "tests/ops/scripts/test_pr_gate_failure.py" in selected
    assert naming_path("README.md") == []


def test_selected_skill_test_does_not_run_skill_self_tests() -> None:
    suites = validate_registry(_load_json(REGISTRY_PATH))
    by_id = {suite["id"]: suite for suite in suites}
    changed = ["ops/scripts/run_pr_gate.sh"]
    selected = ["skills/l9-update-agent-docs/tests/test_consumer_contracts.py"]
    assert not _suite_intersects(by_id["skill-contracts"], selected, changed, selector)


def test_markdown_only_file_list_is_empty_mapped_set() -> None:
    assert select_pr_pytest_paths(["README.md", "docs/plans/x.plan.md"]) == []


def test_profile_ci_and_full_suite_override_are_refused_on_pull_request(monkeypatch) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.delenv("L9_CI_FULL_SUITE", raising=False)
    assert suite_runner.main(["--profile", "ci"]) == 2
    monkeypatch.setenv("L9_CI_FULL_SUITE", "1")
    assert suite_runner.main(["--profile", "local"]) == 2


def test_empty_pull_request_scope_exits_nonzero(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.delenv("L9_CI_FULL_SUITE", raising=False)
    changed = tmp_path / "changed.txt"
    changed.write_text("", encoding="utf-8")
    assert suite_runner.main(["--profile", "local", "--changed-file", str(changed)]) == 2


def test_deletion_only_pull_request_is_a_scope_not_unknown() -> None:
    """A PR that only deletes files still has a scope (#1108).

    The workflow used to drop every path that no longer exists, so a
    deletion-only PR reached the runner as an empty list and failed closed as
    PR_SCOPE_UNKNOWN. Deleted paths now reach the selector, and the selector
    never emits a target that is gone.
    """
    text = WORKFLOW.read_text(encoding="utf-8")
    test_block = text.split("name: Test Suite", 1)[1]
    assert 'if [ -e "${path}" ]' not in test_block
    deleted = ["commands/_archived/workflow-executors/gone_executor.py"]
    status, paths = classify_pr_scope(deleted)
    assert status == "SELECTED"
    assert "." not in paths
    assert all((ROOT / item).exists() for item in paths)


def test_a_deleted_test_file_is_not_a_pytest_target() -> None:
    gone = "tests/ops/scripts/test_this_file_was_deleted.py"
    assert gone in select_pr_pytest_paths([gone])  # the selector's own mapping
    status, paths = classify_pr_scope([gone])
    assert status == "SELECTED"
    assert gone not in paths


def test_scope_classification_never_selects_the_full_suite() -> None:
    status, paths = classify_pr_scope(["README.md"])
    assert status == "CRITICAL_ONLY"
    assert paths == []
    status, paths = classify_pr_scope(["ops/scripts/select_pr_pytest_paths.py"])
    assert status == "SELECTED"
    assert paths
    assert "." not in paths
    status, paths = classify_pr_scope([])
    assert status == "UNKNOWN"
    assert paths == []
    status, paths = classify_pr_scope(["-k=all"])
    assert status == "UNKNOWN"
    assert paths == []
    status, paths = classify_pr_scope(["../outside.py"])
    assert status == "UNKNOWN"
    assert paths == []


def test_suite_env_strips_inherited_ceremony_knobs(monkeypatch) -> None:
    monkeypatch.setenv("PR_OVERLAP", "ignore")
    monkeypatch.setenv("PR_OVERLAP_TELEMETRY", "open")
    monkeypatch.setenv("PR_STACK", "auto")
    monkeypatch.setenv("PR_REMEDIATE", "1")
    stripped = strip_ceremony_knobs(
        dict(
            **{
                k: "ignore"
                for k in (
                    "PR_OVERLAP",
                    "PR_OVERLAP_TELEMETRY",
                    "PR_STACK",
                    "PR_REMEDIATE",
                )
            }
        )
    )
    assert "PR_OVERLAP" not in stripped
    env = _suite_env({"env": {}}, {})
    assert "PR_OVERLAP" not in env
    assert "PR_STACK" not in env
    assert "PR_REMEDIATE" not in env
