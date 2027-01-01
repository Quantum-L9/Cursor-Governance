# Cursor-Governance repository-owned Make implementation (Repo.mk).
#
# REPOSITORY-OWNED: hand-maintained, never generated. The root Makefile is the
# generated make-v1 facade of l9-ci-core Repository Execution V2
# (.l9/repo-workflow.json): it includes this file and routes setup / validate /
# check / test to the repo-* leaves at the end. Everything the root Makefile
# used to own lives here unchanged.
#
# Ownership:
#   - shared variables and locked toolchain
#   - domain-fragment composition
#   - complete target registry
#   - single CONSUMER_SAFE classification authority
#   - help / introspection
#
# ops/make/*.mk owns domain composition.
# Scripts and Python modules own implementation.
# ---------------------------------------------------------------------------
# Workspace
# ---------------------------------------------------------------------------
# Workspace a WS-aware capability acts on.
# Consumer:
#   make -C "$$HOME/.cursor-governance" <target> WS="$$(pwd)"
WS ?= $(CURDIR)
# ---------------------------------------------------------------------------
# Publication policy
# ---------------------------------------------------------------------------
PR_MYPY_STRICT ?= 0
PR_SECURITY_ADVISORY ?= 0
# Comparison ref for changed-file resolution.
PR_BASE ?= origin/main
# Publish against PR_BASE by default. Stacking is an explicit opt-in
# (`PR_STACK=auto make pr`) because ambiguous sibling chains block.
# Do not export globally; gate code controls propagation into tests.
PR_STACK ?=
# OPEN_PR=0 make pr = governed gate-only diagnosis.
OPEN_PR ?= 1
# After publication, emit the remediation handoff unless explicitly disabled.
PR_REMEDIATE ?= 1
# make improve IMPROVE_RECORD=1 records observed kernel results.
IMPROVE_RECORD ?= 0
# ---------------------------------------------------------------------------
# Locked governance toolchain
# ---------------------------------------------------------------------------
PYTHON := $(CURDIR)/.venv/bin/python
RUFF := $(CURDIR)/.venv/bin/ruff
MYPY := $(CURDIR)/.venv/bin/mypy
# One runtime root; accept the established alternate spelling.
L9_ROOT ?= $(or $(L9_RUNTIME_ROOT),$(HOME)/.l9)
export PYTHON
# ---------------------------------------------------------------------------
# Mechanical capability registry
#
# L9_TARGETS is inventory, not policy.
# Domain fragments append every capability they own.
# ---------------------------------------------------------------------------
L9_TARGETS := \
	capabilities \
	repo-setup \
	repo-validate \
	repo-check \
	repo-test \
	targets \
	consumer-targets \
	l9-consumer-safe-list
MAKE_FRAGMENTS := \
	ops/make/core.mk \
	ops/make/quality.mk \
	ops/make/publish.mk \
	ops/make/adapters.mk \
	ops/make/security.mk \
	ops/make/memory.mk \
	ops/make/maintenance.mk \
	ops/make/internal.mk
_MISSING_MAKE_FRAGMENTS := \
	$(filter-out $(wildcard $(MAKE_FRAGMENTS)),$(MAKE_FRAGMENTS))
ifneq ($(strip $(_MISSING_MAKE_FRAGMENTS)),)
$(error missing required Make fragments: $(_MISSING_MAKE_FRAGMENTS))
endif
include $(MAKE_FRAGMENTS)
# ---------------------------------------------------------------------------
# Dispatcher classification authority
#
# This remains the ONE CONSUMER_SAFE registry queried by the thin `l9`
# dispatcher. Domain fragments do not duplicate or extend this policy.
#
# There is deliberately no gate-only secondary target. Diagnose publication
# through:
#
#   OPEN_PR=0 make pr
#   OPEN_PR=0 l9 pr
# ---------------------------------------------------------------------------
L9_CONSUMER_SAFE_TARGETS := \
	start \
	pr \
	pr-security \
	issue \
	improve \
	wiring-check \
	claude-projection \
	claude-projection-check \
	claude-skills \
	claude-settings \
	claude-settings-check \
	claude-install \
	claude-install-check \
	claude-plugins \
	claude-env \
	manus-start \
	manus-session-start \
	ide-profile \
	l4-status \
	l4-begin \
	l4-authorize \
	clean \
	workspace-clean
# Every registered capability is command-like.
.PHONY: $(sort $(L9_TARGETS))
# ---------------------------------------------------------------------------
# Locked-interpreter prerequisite
#
# Every registered capability except help / venv / gov-python passes the
# governance interpreter probe.
#
# Deriving this from L9_TARGETS rather than MAKECMDGOALS matters: an unknown
# user goal must remain unknown and must not become an implicit Make rule merely
# because the interpreter probe was attached to it.
# ---------------------------------------------------------------------------
_GOV_PYTHON_FREE := capabilities repo-setup venv gov-python
_GOV_PYTHON_GATED_TARGETS := \
	$(filter-out $(_GOV_PYTHON_FREE),$(L9_TARGETS))
$(sort $(_GOV_PYTHON_GATED_TARGETS)): gov-python
# ---------------------------------------------------------------------------
# Introspection
# ---------------------------------------------------------------------------
capabilities: ## List the Cursor-Governance capability graph
	@echo "Cursor-Governance capability graph"
	@echo
	@echo "Targets:"
	@printf '  %s\n' $(sort $(filter-out capabilities targets consumer-targets l9-consumer-safe-list,$(L9_TARGETS)))
	@echo
	@echo "CONSUMER_SAFE:"
	@printf '  %s\n' $(L9_CONSUMER_SAFE_TARGETS)
	@echo
	@echo 'Consumer:  make -C "$$HOME/.cursor-governance" <target> WS="$$(pwd)"'
	@echo 'Dispatcher: l9 <consumer-safe-target> [VAR=value ...]'
	@echo 'Diagnose:   OPEN_PR=0 make pr'
targets:
	@printf '%s\n' $(sort $(L9_TARGETS))
consumer-targets:
	@printf '%s\n' $(L9_CONSUMER_SAFE_TARGETS)
# Machine-facing dispatcher contract. Keep whitespace-delimited on one line.
l9-consumer-safe-list:
	@echo $(L9_CONSUMER_SAFE_TARGETS)
# ---------------------------------------------------------------------------
# make-v1 ABI leaves (l9-ci-core Repository Execution V2)
#
# The generated root Makefile maps each phase to exactly one leaf here. Each
# reuses a capability this graph already owns and CI already runs green; none
# adds a second implementation.
# ---------------------------------------------------------------------------
.PHONY: repo-setup repo-validate repo-check repo-test
# uv is the locked-toolchain installer (pinned as in .github/workflows/l9-lint-test.yml).
repo-setup: ## Establish the locked governance environment (uv + .venv)
	@command -v uv >/dev/null 2>&1 || python3 -m pip install --only-binary=:all: uv==0.12.1
	$(MAKE) --no-print-directory venv
repo-validate: uv-lock-check rules-validate ## Validate the lockfile and the rules manifests
repo-check: lint-ruff-full ## Run ruff check and ruff format --check over the repository
# pull_request scope failures exit nonzero in pytest-suites. Unknown scope does
# not expand repo-test to the full suite.
repo-test: pytest-suites ## Run the registry-driven pytest suites
# ---------------------------------------------------------------------------
# Program Execution registered stage (CANONICAL_LAW
# PROGRAM_EXECUTION_REGISTERED_STAGE_V1, 2026-11-13). Appended because Repo.mk is
# additive_only: MAKE_FRAGMENTS above is not rewritten. Only `campaign` and
# `campaign-check-input` join the graph; Program Execution's own fragment
# stays uncomposed.
# ---------------------------------------------------------------------------
include ops/make/campaign.mk
# ---------------------------------------------------------------------------
# Release front door to Core's release engine (docs/L9_RELEASE.md). Appended
# because Repo.mk is additive_only: the fragment list and the CONSUMER_SAFE list
# above are not rewritten. `release` is consumer-safe so `l9 release` reaches it
# from any L9 repository.
# ---------------------------------------------------------------------------
include ops/make/release.mk
L9_CONSUMER_SAFE_TARGETS += release
# ---------------------------------------------------------------------------
# make-v2 test-fast leaf (2026-11-23, issue #1162). Appended because Repo.mk is
# additive_only: the header above still says make-v1, and AGENTS.md
# REPO_EXECUTION_V2_FACADE_V2 records the move. The root Makefile is now Core's
# make-v2 facade: `make test-fast` -> repo-test-fast here, and `make test` ->
# repo-test (the whole registry suite) is unchanged.
#
# Core's required check runs test-fast on pull_request, merge_group and push,
# after its expense judge proves the selection BOUNDED: every pytest call takes
# a literal list of existing test paths. Keep REPO_TEST_FAST_PATHS literal and
# defined above the rule (the judge expands variables in file order). Never add
# `.`, `tests`, a $VAR selection, an @argfile or the registry runner here.
#
# Selection: the autonomy core (merge, publication, L4, worktree and execution
# gates), the ops/scripts publication and gate scripts, and the two suites
# governance-self-check.yml already runs. Measured 2026-11-23 on 4 workers:
# 3117 passed, 2 skipped in 150s; line coverage of `.` 57%. The threshold below
# sits 2 points under that measurement so an environment-skipped test cannot
# fail the gate, and is this run's own: no other threshold changes.
# G30 (2026-12-01): adds tests/ops/memory, the Manus adapter tests and the four
# root projection tests, so every collected file runs on some pull request or
# sits on the shrink-only ops/config/pr-test-coverage-baseline.json. Measured on
# 4 workers: 5675 passed, 2 skipped, 110 subtests in 222s; coverage of `.` 71%.
# ---------------------------------------------------------------------------
# A new test file needs no entry below (2026-12-23). No pull request into main runs
# this selection since TEST-NIGHTLY, so an entry no longer means "runs on some pull
# request". The rule is that every test file runs nightly, proved by
# tests/ops/scripts/test_every_test_runs_nightly.py.
# test-fast stays: make-v2 requires the phase, and a pull request into another base
# runs it.
REPO_TEST_FAST_PATHS := \
	tests/ops/autonomy \
	tests/ops/memory \
	tests/test_canonical_identity_projection.py \
	tests/test_coding_projection.py \
	tests/test_extract_bundle_data.py \
	tests/test_operating_plane_v2_projection.py \
	environment/agents/adapters/manus/tests \
	environment/agents/tools \
	tests/ops/scripts \
	ops/skill_routing/tests \
	environment/agents/adapters/cursor/tests
REPO_TEST_FAST_PATHS += \
	tests/test_coding_projection_evaluator_unavailable_audit.py \
	skills/l9-coding-agent/tests/test_selection_currency.py
# W4-DOG (#1511): the selection-partition test and the baseline-count audit ran in
# no required pull-request check; collect them here, never on the allowlist.
REPO_TEST_FAST_PATHS += \
	skills/l9-coding-agent/tests/test_selection_partition.py \
	tests/ops/audit
REPO_TEST_FAST_PATHS += ops/scripts/tests/test_pr_overlap_declared_generated.py
# CIR (2026-12-12): tests/github_workflows ran in no required pull-request check;
# #2047 added the scheduled-concurrency guard there and the coverage guards
# failed on main. Collect the directory here, never on the baseline.
REPO_TEST_FAST_PATHS += tests/github_workflows
# LSP-PREVENTION-ACTIVATION (2026-12-21): tests/ops/ci_parity ran in no required
# pull-request check; #2270 adds a test file there and the coverage guards fail.
# Collect the directory here, never on the baseline. 70 passed in about 4s locally.
REPO_TEST_FAST_PATHS += tests/ops/ci_parity
# FO-31 (2026-12-22): #2287 added tests/adapters/claude_code/test_cto_wakeup_state.py
# in no required pull-request check, so the full suite's coverage guard
# (test_pr_ci_test_coverage) failed Core's 4.0.0 release build (run 50957512085).
# Collect the file here, never on the baseline.
REPO_TEST_FAST_PATHS += tests/adapters/claude_code/test_cto_wakeup_state.py
# DEPLOY-ROUTES (2026-12-23): #2326 added this file in no required pull-request
# check, so the coverage guard would have failed the next release's full suite.
# Collect the file here, never on the baseline.
REPO_TEST_FAST_PATHS += tests/skills/l9_release_publication/test_deploy_routes.py
# CIR-L6 (2026-12-12): ops/graphiti/hydration ran in no required pull-request
# check; #2033 (MEM-ON) broke two of its tests and merged with Test Suite
# cancelled, found only by the scheduled run 48943740846. Literal directory:
# 48 passed in about 1s locally.
REPO_TEST_FAST_PATHS += ops/graphiti/hydration
# CG-RELEASE-C2 (2026-12-18): the governance MCP container entrypoint and the
# release/deployment declaration tests. Literal directory; 13 passed in about 1s.
REPO_TEST_FAST_PATHS += tests/ops/container
# A5 (conformance-auditor-2026-12-08): the PR-audit skill suite ran in no required
# pull-request check, so its swarm-auditor tests never ran on a lane's head.
REPO_TEST_FAST_PATHS += tests/skills/l9_pr_audit
# CIA-PRIVATE-PKG-DISTRIBUTION (2026-12-12, #2046): the State client binding and
# install-provenance tests run on their own pull request. Literal directory.
REPO_TEST_FAST_PATHS += tests/ops/state
# #2287 added this file to a directory no pull-request job collects.
REPO_TEST_FAST_PATHS += tests/adapters/claude_code/test_cto_wakeup_state.py
# P-CI (2026-12-03, campaign pec-hardening-2026-12): the Program Execution,
# autonomy and environment test roots ran in no required pull-request check, so
# a lane's tests and its auditor's tests never ran on its own head. Literal
# directories only. Measured on 4 workers with the whole selection: 8716
# passed, 2 skipped, 15 xfailed, 306 subtests in 367s (was 222s at G30);
# coverage of `.` 77.70%, so the threshold below is unchanged.
REPO_TEST_FAST_PATHS += \
	environment/program-execution/scripts/tests \
	environment/program-execution/tests \
	environment/program-execution/conformance \
	autonomy/tests \
	tests/environment
# CU-HARVEST-12-17 (2026-12-17, #2184): the campaign ledger contract test runs on
# its own pull request. Scoped to the one test file this campaign owns, so
# another campaign's tests are not swept in; a later lane test file adds its own
# literal entry. Never on the pinned baseline.
REPO_TEST_FAST_PATHS += tests/campaigns/test_cu_harvest_ledgers.py
# AUD-L1 (#2189): the auditor's L1 criteria run on a required pull-request check.
# Literal file, never on the pinned baseline.
REPO_TEST_FAST_PATHS += tests/campaigns/cu_harvest_12_17/L1/test_audit_l1.py
# Manifest contract tests are collect_ignored under tests/environment, so a
# change that selects them is otherwise reported as not collected. Naming the
# directory collects it; Core's pull-request scope still deselects the rest.
REPO_TEST_FAST_PATHS += tests/environment/program_execution
# scu-2026-12 (#1563): the campaign handoff audit runs on its own pull request.
# Literal file only; tests/governance/policy stays on the pinned baseline.
REPO_TEST_FAST_PATHS += tests/governance/test_scu_2026_12_handoff_audit.py
REPO_TEST_FAST_PATHS += tests/governance/test_authorized_independent_verification_contributions_audit.py
# CG-ARC-01 ARC-G (2026-12-07): tests/org_policy (the org-policy validator,
# the D5 grammar-identity witnesses and the auditor's digest-binding tests) ran
# only in validate-org-policy, which is not a required check. Literal path.
REPO_TEST_FAST_PATHS += tests/org_policy
# COMPOSER-INTENT (2026-12-07): the intent-written Problem replacement tests
# run on their own pull request. Literal file only.
REPO_TEST_FAST_PATHS += ops/scripts/tests/test_compose_pr_problem_intent.py
# COMPOSER-INTENT audit F1: the auditor's in-place-edit test, literal file only.
REPO_TEST_FAST_PATHS += ops/scripts/tests/test_compose_pr_problem_intent_audit.py
# ADM-CANONICAL-FORM (2026-12-11, #1959): the admission canonical-form tests
# added a new test directory that no required check collected. Literal path.
REPO_TEST_FAST_PATHS += tests/skills/l9_coding_agent
# PE-D (#1473, 2026-12-08): the reply_threads cited-commit gate tests run on
# their own pull request. Literal file only; the rest of
# tests/skills/l9_pr_remediation stays on the pinned baseline.
REPO_TEST_FAST_PATHS += tests/skills/l9_pr_remediation/test_reply_threads_cited_commits.py
REPO_TEST_FAST_PATHS += ops/scripts/tests/test_pr_threads_cited_commits.py
REPO_TEST_FAST_PATHS += tests/skills/l9_pr_remediation/test_reply_threads_live_origin.py
# The rest of tests/skills/l9_pr_remediation (transport, protocol, Sonar revision
# binding) ran in no required pull-request check. Literal directory; the pinned
# baseline shrinks.
REPO_TEST_FAST_PATHS += tests/skills/l9_pr_remediation
# MAIN-RED (2026-12-08): the PEC-HOST-PUBLISH campaign-source tests (#1669) ran
# in no required pull-request check. Literal file only; tests/governance/policy
# stays on the pinned baseline.
REPO_TEST_FAST_PATHS += tests/governance/test_ci_core_pec_campaign_sources.py
# CI-MAIN (FACTORY-RELIABILITY-01, 2026-12-08): tests/governance runs whole, so
# tests/governance/policy leaves the shrink-only baseline: it ran in no required
# pull-request check. The literal tests/governance files above stay; pytest
# collects each test once. Literal directory; 38 tests, under a second.
REPO_TEST_FAST_PATHS += tests/governance
# CI-MAIN (FACTORY-RELIABILITY-01, 2026-12-09): #1749 added tests/ops/secrets/
# test_vault_access.py while #1721 made every collected test directory a
# required-check obligation; tests/ops/secrets ran in no required check, so main
# went red. Literal directory.
REPO_TEST_FAST_PATHS += tests/ops/secrets
# NIGHTLY-TEST-COLLECT (cg-consolidation-12-11): #2047 added the nightly-concurrency
# workflow test under tests/github_workflows, which no required pull-request check
# collected; collect it here, never on the baseline.
REPO_TEST_FAST_PATHS += tests/github_workflows/test_lint_test_nightly_concurrency.py
# CU-HARVEST-12-17 lane L3 (#2200, F-2200-1/F-2200-4): the lane regressions and the
# auditor's L3 criteria run on a required pull-request check. Literal files, so
# another lane's tests are not swept in; never on the pinned baseline.
REPO_TEST_FAST_PATHS += tests/campaigns/cu_harvest_12_17/L3/test_l3_regressions.py
REPO_TEST_FAST_PATHS += tests/campaigns/cu_harvest_12_17/L3/test_audit_l3.py
# Issue remediation behavior tests ran in no required pull-request check.
# Literal directory; never add the new file to the pinned baseline.
REPO_TEST_FAST_PATHS += tests/skills/l9_issue_remediation
# CICV-D1 (CI-CONVERGENCE-2026-12-13): behaviour test proving the Slack result
# notification is logged, never silent (the drain tests sit under the
# tests/environment fast path). Literal file; never on the pinned baseline.
REPO_TEST_FAST_PATHS += tests/tools/agent_ui_control/test_notify_fail_soft.py
# CU-HARVEST-12-17 lane L2 (#2198): the lane ledger regressions and the auditor's
# L2 regressions run on their own pull request. Literal files, so another lane's or
# campaign's tests are not swept in; never on the pinned baseline.
REPO_TEST_FAST_PATHS += tests/campaigns/cu_harvest_12_17/L2/test_l2_ledger.py
REPO_TEST_FAST_PATHS += tests/campaigns/cu_harvest_12_17/audit/test_audit_L2.py
REPO_TEST_FAST_COV_FAIL_UNDER := 55
# TEST-FAST-QUICK (2026-12-27): what every pull request finishes, whatever it changes:
# the merge, publication and destructive-command gates and the test-selection guards.
# It must finish in under a minute on 4 workers. A new entry needs a measured time and,
# past the count tests/ops/scripts/test_fast_quick_set.py holds, an entry taken out.
# Every path here is also collected by REPO_TEST_FAST_PATHS, so the nightly runs it.
REPO_TEST_QUICK_PATHS := \
	tests/ops/autonomy/test_authorize_merge.py \
	tests/ops/autonomy/test_coding_agent_binding_gate.py \
	tests/ops/autonomy/test_command_parse.py \
	tests/ops/autonomy/test_command_unwrap.py \
	tests/ops/autonomy/test_gate_fail_closed.py \
	tests/ops/autonomy/test_gate_full_pytest.py \
	tests/ops/autonomy/test_git_guardrails.py \
	tests/ops/autonomy/test_l4_local.py \
	tests/ops/autonomy/test_merge_authority_switch.py \
	tests/ops/autonomy/test_merge_gate.py \
	tests/ops/autonomy/test_merge_gate_enqueue.py \
	tests/ops/autonomy/test_merge_policy.py \
	tests/ops/autonomy/test_pr_board.py \
	tests/ops/autonomy/test_pr_g_force_push.py \
	tests/ops/autonomy/test_pr_g_publication_gate.py \
	tests/ops/autonomy/test_publish_authority.py \
	tests/ops/autonomy/test_publish_path_gate.py \
	tests/ops/autonomy/test_receipt_binding.py \
	tests/ops/autonomy/test_session_role.py \
	tests/ops/autonomy/test_stack_safe_merge.py \
	tests/ops/autonomy/test_swarm_role_gate_launch.py \
	tests/ops/autonomy/test_verification_bypass_gate.py \
	tests/ops/autonomy/test_worktree_isolation_gate.py \
	tests/ops/scripts/test_ci_pr_scope.py \
	tests/ops/scripts/test_every_test_runs_nightly.py \
	tests/ops/scripts/test_fast_quick_set.py \
	tests/ops/scripts/test_makefile_capability_graph.py \
	tests/ops/scripts/test_multi_agent_main_bound.py \
	tests/ops/scripts/test_pr_gate_core_phases.py \
	tests/ops/scripts/test_pr_gate_failure.py \
	tests/ops/scripts/test_pr_overlap_pagination.py \
	tests/ops/scripts/test_repo_test_fast_pythonpath.py \
	tests/ops/scripts/test_required_ci_collects_all_tests.py \
	tests/ops/ci_parity \
	tests/github_workflows \
	tests/org_policy
L9_TARGETS += \
	repo-test-fast
.PHONY: repo-test-fast
repo-test-fast: venv ## Run the bounded pull-request test selection (literal paths)
# TEST-BUDGET (2026-12-30): Core stops this phase at 120 s. Both calls load two plugins that
# change neither the selection nor an outcome: pytest_ignore_once resolves Core's hundreds of
# --ignore options once, not once per visited path in each of 4 workers (#2471 spent about a
# quarter of the phase on that), and pytest_cutoff_report names what a cut-off run did not prove.
# TEST-FAST-QUICK (2026-12-27): the quick set first and always, so a pull request gets a
# finished answer. PYTEST_ADDOPTS is cleared for it: Core's scope would deselect it.
	TESTING=true PYTHONPATH="$(CURDIR)$${PYTHONPATH:+:$$PYTHONPATH}" PYTEST_ADDOPTS= $(PYTHON) -m pytest $(REPO_TEST_QUICK_PATHS) \
		-p ops.scripts.pytest_ignore_once -p ops.scripts.pytest_cutoff_report \
		-n auto --dist=loadgroup --timeout=60 --tb=short -q -p no:cacheprovider
# Then the tests the change affects, which Core names in an @argsfile. With none, the
# whole selection never finished inside Core's 120 s: the nightly runs it.
ifneq (,$(findstring @,$(PYTEST_ADDOPTS)))
	TESTING=true PYTHONPATH="$(CURDIR)$${PYTHONPATH:+:$$PYTHONPATH}" $(PYTHON) -m pytest $(REPO_TEST_FAST_PATHS) \
		-p ops.scripts.pytest_ignore_once -p ops.scripts.pytest_cutoff_report \
		-n auto --dist=loadgroup --timeout=300 --tb=short -q -p no:cacheprovider \
		--cov=. --cov-report=xml --cov-report=term \
		--cov-fail-under=$(REPO_TEST_FAST_COV_FAIL_UNDER)
endif
# ---------------------------------------------------------------------------
# Founder command center (ADR-0062, 2026-12-16). Appended because Repo.mk is
# additive_only: MAKE_FRAGMENTS above is not rewritten.
# ---------------------------------------------------------------------------
include ops/make/command-center.mk
# Command center acceptance suite (ADR-0062) joins the pull-request fast path.
REPO_TEST_FAST_PATHS += tests/ops/command_center
# #2306 added these tests in a directory no pull-request job collects.
REPO_TEST_FAST_PATHS += skills/l9-update-agent-docs/tests
# Expression capture and compiler-input qualification suites join the pull-request fast path.
REPO_TEST_FAST_PATHS += skills/l9-architecture-expression/tests
# TEST-FAST-SMOKE (2026-12-27): the quick set is now a smoke baseline of seconds, so a
# pull request spends its time on the tests its own change reaches. Core bounds that
# selection before it runs (l9-ci-core docs/pr-test-scope.md), so what left this list
# runs when its code changes, and every night. Reset here: the list above is additive_only.
REPO_TEST_QUICK_PATHS := \
	tests/ops/autonomy/test_authorize_merge.py \
	tests/ops/autonomy/test_command_parse.py \
	tests/ops/autonomy/test_command_unwrap.py \
	tests/ops/autonomy/test_gate_fail_closed.py \
	tests/ops/autonomy/test_gate_full_pytest.py \
	tests/ops/autonomy/test_git_guardrails.py \
	tests/ops/autonomy/test_pr_g_force_push.py \
	tests/ops/autonomy/test_verification_bypass_gate.py \
	tests/ops/autonomy/test_worktree_isolation_gate.py \
	tests/ops/scripts/test_every_test_runs_nightly.py \
	tests/ops/scripts/test_fast_quick_set.py \
	tests/ops/scripts/test_makefile_capability_graph.py \
	tests/ops/scripts/test_required_ci_collects_all_tests.py
# GUARD-QUICK (2027-01-01): test_root_pe_boundary.py reads every root file, so any change can
# change its result, and it runs on every pull request. The set is capped, so
# test_command_unwrap.py left: it reads command_parse.py alone, runs when that changes, and
# every night. Reset here as above: this file is additive_only.
REPO_TEST_QUICK_PATHS := \
	tests/ops/autonomy/test_authorize_merge.py \
	tests/ops/autonomy/test_command_parse.py \
	tests/ops/autonomy/test_gate_fail_closed.py \
	tests/ops/autonomy/test_gate_full_pytest.py \
	tests/ops/autonomy/test_git_guardrails.py \
	tests/ops/autonomy/test_pr_g_force_push.py \
	tests/ops/autonomy/test_root_pe_boundary.py \
	tests/ops/autonomy/test_verification_bypass_gate.py \
	tests/ops/autonomy/test_worktree_isolation_gate.py \
	tests/ops/scripts/test_every_test_runs_nightly.py \
	tests/ops/scripts/test_fast_quick_set.py \
	tests/ops/scripts/test_makefile_capability_graph.py \
	tests/ops/scripts/test_required_ci_collects_all_tests.py
# P1-CI (CG-AUTONOMY-DISENTANGLE-CONVERGE-01): Program Execution is an optional
# consumer. With its folder absent, the fast selection drops the paths its suites own
# (ops/config/python-contract.json optional_consumer_root); pytest exits 4 on a path that
# does not exist. With the folder present nothing is dropped, so a missing listed path
# still fails. $(eval) because the readers of this file (merge_policy.py, the capability
# graph test) take every plain assignment to the variable as a list of literal paths.
ifeq (,$(wildcard environment/program-execution))
$(eval REPO_TEST_FAST_PATHS := $(filter-out environment/program-execution/% tests/environment/program_execution,$(REPO_TEST_FAST_PATHS)))
endif
