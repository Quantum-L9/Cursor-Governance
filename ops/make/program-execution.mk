PE_ROOT := environment/program-execution
AGENTS_TOOLS := environment/agents/tools
# Without Program Execution each target that starts it for an operator says so before it
# looks at any argument, exits non-zero and starts nothing, as ops/make/campaign.mk does.
PEC_RUNNER := $(wildcard $(PE_ROOT)/container/pec_container.py)
PEC_NOT_INSTALLED := echo "Program Execution is not installed: its container runner is absent; nothing was started" >&2; exit 2
L9_TARGETS += \
	campaign-architecture \
	campaign-architecture-check \
	campaign-stack-base \
	program-execution-core-validate \
	program-execution-adapters \
	program-execution-conformance \
	program-execution-probe \
	pe-smoke \
	agents-runtime-bindings-validate \
	peer-execution-validate \
	peer-execution-probe \
	peer-execution-conformance \
	agents-deployment-validate \
	agents-results-validate \
	agents-data-validate \
	agents-runtime-probe \
	program-execution-campaign-promotion \
	program-execution-campaign-schema \
	program-execution-campaign-compile \
	program-execution-campaign-brief \
	program-execution-controller-tests \
	pec-container \
	pec-publish \
	pec-retry
# ---------------------------------------------------------------------------
# Campaign entrypoints
# ---------------------------------------------------------------------------
# `campaign` and `campaign-check-input` are registered in the root graph
# from ops/make/campaign.mk (PROGRAM_EXECUTION_REGISTERED_STAGE_V1).
campaign-architecture:
ifeq (,$(PEC_RUNNER))
	@$(PEC_NOT_INSTALLED)
else
	@test -n "$(INTENT)" || ( \
		echo "INTENT= path to the architecture document is required" >&2; \
		exit 2 \
	)
	TARGET="$(TARGET)" \
		$(PYTHON) environment/program-execution/scripts/run_campaign.py \
			--intent "$(INTENT)" \
			--until "$(or $(CAMPAIGN_UNTIL),execute)" \
			$(if $(TARGET),--target "$(TARGET)") \
			$(if $(TARGET_CHECKOUT),--target-checkout "$(TARGET_CHECKOUT)") \
			$(CAMPAIGN_ARGS)
endif
campaign-architecture-check:
ifeq (,$(PEC_RUNNER))
	@$(PEC_NOT_INSTALLED)
else
	@test -n "$(INTENT)" || ( \
		echo "INTENT= path to the architecture document is required" >&2; \
		exit 2 \
	)
	$(PYTHON) \
		environment/program-execution/scripts/compile_architecture_intent.py \
			--intent "$(INTENT)" \
			--repo-root "$(CURDIR)" \
			$(if $(TARGET),--target "$(TARGET)") \
			$(if $(TARGET_CHECKOUT),--target-checkout "$(TARGET_CHECKOUT)") \
			$(ARCHITECTURE_ARGS)
endif
campaign-stack-base:
	@test -n "$(CAMPAIGN_ID)" || ( \
		echo "CAMPAIGN_ID= is required" >&2; \
		exit 2 \
	)
	$(PYTHON) ops/scripts/stack_pr.py \
		base \
		--stack \
		"$(or $(L9_ROOT),$(HOME)/.l9)/programs/$(CAMPAIGN_ID)/runtime/STACK.json"
# ---------------------------------------------------------------------------
# Program Execution validation
# ---------------------------------------------------------------------------
program-execution-core-validate:
	PYTHONDONTWRITEBYTECODE=1 \
		$(PYTHON) -B \
			$(PE_ROOT)/core/scripts/validate_pair.py \
			$(PE_ROOT)/core \
			--mode template
	$(MAKE) program-execution-campaign-schema
	$(MAKE) program-execution-campaign-compile
	$(MAKE) program-execution-campaign-promotion
program-execution-adapters:
	PYTHONDONTWRITEBYTECODE=1 \
		$(PYTHON) -B \
			$(PE_ROOT)/scripts/validate_execution_adapters.py
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONPATH=$(PE_ROOT) \
		$(PYTHON) -B \
			$(PE_ROOT)/scripts/validate_thin_providers.py
# Integrity deliberately runs after behavioral controller validation.
program-execution-conformance: autonomy-contracts-validate
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONPATH=$(PE_ROOT) \
		$(PYTHON) -B \
			$(PE_ROOT)/scripts/run_conformance.py
	$(MAKE) program-execution-controller-tests
	PYTHONDONTWRITEBYTECODE=1 \
		$(PYTHON) -B \
			$(PE_ROOT)/scripts/validate_manifest.py
program-execution-probe:
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONPATH=$(PE_ROOT) \
		$(PYTHON) -B \
			$(PE_ROOT)/scripts/probe_execution_adapters.py
pe-smoke:
	PYTHONDONTWRITEBYTECODE=1 \
		$(PYTHON) -B -m pytest -q \
			$(PE_ROOT)/scripts/tests/test_pe_smoke_campaign.py \
			$(PE_ROOT)/scripts/tests/test_launchability.py \
			$(PE_ROOT)/core/program-execution-controller-template/scripts/tests/test_verify_lifecycle.py \
			$(PE_ROOT)/core/program-execution-controller-template/scripts/tests/test_execution_recovery.py
# ---------------------------------------------------------------------------
# Executable peers / agents
# ---------------------------------------------------------------------------
agents-runtime-bindings-validate:
	$(PYTHON) -B \
		$(AGENTS_TOOLS)/validate_executable_peers.py \
		--schema-only
peer-execution-validate:
	$(PYTHON) -B \
		$(AGENTS_TOOLS)/validate_executable_peers.py
peer-execution-probe:
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONPATH=$(PE_ROOT) \
		$(PYTHON) -B \
			$(PE_ROOT)/scripts/probe_executable_peers.py
peer-execution-conformance:
	$(MAKE) agents-env
	$(MAKE) agents-runtime-bindings-validate
	$(MAKE) program-execution-adapters
	$(MAKE) program-execution-conformance
	$(MAKE) peer-execution-validate
	$(MAKE) peer-execution-probe
	$(MAKE) program-execution-core-validate
agents-deployment-validate:
	$(PYTHON) -m pytest \
		environment/agents/deployment/tests \
		-q
agents-results-validate:
	$(PYTHON) -m pytest \
		environment/agents/results/tests \
		environment/agents/lifecycle/tests \
		-q
agents-data-validate:
	$(PYTHON) -m pytest \
		environment/agents/generated-data/ingress/tests \
		-q
agents-runtime-probe:
	$(PYTHON) environment/agents/readiness/probe_runtime.py
# ---------------------------------------------------------------------------
# Campaign compiler / promotion
# ---------------------------------------------------------------------------
program-execution-campaign-promotion:
	PYTHONDONTWRITEBYTECODE=1 \
		$(PYTHON) -B \
			$(PE_ROOT)/scripts/validate_campaign_promotion.py
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONPATH=$(PE_ROOT) \
		$(PYTHON) -B -m unittest \
			$(PE_ROOT)/scripts/tests/test_validate_campaign_promotion.py
program-execution-campaign-schema:
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONPATH=$(PE_ROOT) \
		$(PYTHON) -B -m unittest \
			$(PE_ROOT)/conformance/test_campaign_source_schema.py
program-execution-campaign-compile:
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONPATH=$(PE_ROOT) \
		$(PYTHON) -B -m unittest \
			$(PE_ROOT)/scripts/tests/test_compile_campaign_source.py
program-execution-campaign-brief:
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONPATH=$(PE_ROOT) \
		$(PYTHON) -B -m unittest \
			$(PE_ROOT)/scripts/tests/test_run_campaign.py \
			$(PE_ROOT)/scripts/tests/test_replay_campaign.py
program-execution-controller-tests:
	cd $(PE_ROOT)/core/program-execution-controller-template && \
	find scripts/tests -maxdepth 1 -name 'test_*.py' -print0 \
		| sort -z \
		| PYTHONDONTWRITEBYTECODE=1 \
			xargs -0 \
				-P "$${PES_CONTROLLER_JOBS:-$$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)}" \
				-I{} \
				$(PYTHON) -B {}
# ---------------------------------------------------------------------------
# Program Execution container (lane L3-P2A): one governed entrypoint that runs
# a campaign in a container. Settings: environment/program-execution/container/
# pec-container.yaml (CONFIG= overrides). DRY_RUN=1 prints the docker command and
# the in-container steps without running them. Receipt, one per run:
# $(WS)/.l9/pec-container/runs/<run id>/receipt.json. This fragment stays uncomposed:
#   make -f ops/make/program-execution.mk PYTHON=.venv/bin/python pec-container \
#     CAMPAIGN=<campaign source> WS=<target checkout> [WORKERS=<n>] [CONFIG=<path>]
# ---------------------------------------------------------------------------
# CAMPAIGN and WS count only when given on the command line: an exported WS
# (make pr exports one) must never pick the checkout a container writes into.
pec-container:
ifeq (,$(PEC_RUNNER))
	@$(PEC_NOT_INSTALLED)
else
	@test -n "$(if $(filter command line,$(origin CAMPAIGN)),$(CAMPAIGN))" || ( \
		echo "CAMPAIGN= path to the campaign source is required on the command line" >&2; \
		exit 2 \
	)
	@test -n "$(if $(filter command line,$(origin WS)),$(WS))" || ( \
		echo "WS= path to the target repository checkout is required on the command line" >&2; \
		exit 2 \
	)
	$(or $(PYTHON),.venv/bin/python) $(PEC_RUNNER) run \
		--campaign "$(CAMPAIGN)" \
		--workspace "$(WS)" \
		$(if $(WORKERS),--workers "$(WORKERS)") \
		$(if $(CONFIG),--config "$(CONFIG)") \
		$(if $(filter 1,$(DRY_RUN)),--dry-run)
endif
# ---------------------------------------------------------------------------
# Program Execution publish entrypoint (lane P2-C, ledger C3/H2/H3). Publishes a
# campaign, or one task of it from its own campaign_sha, through the governance
# SSOT `make pr` and nothing else: run_campaign.py publish resolves
# $(L9_ROOT)/programs/<cid>/integration/campaign__<cid> itself, checks the
# integration branch still descends from its recorded source, and targets the
# recorded stack base's PR branch when the campaign was stacked (base_ref /
# STACK_ON at run time). Never merges.
#   make -f ops/make/program-execution.mk PYTHON=.venv/bin/python pec-publish \
#     CAMPAIGN=<campaign id> [TASK=<TASK-NNN>]
# ---------------------------------------------------------------------------
pec-publish:
ifeq (,$(PEC_RUNNER))
	@$(PEC_NOT_INSTALLED)
else
	@test -n "$(if $(filter command line,$(origin CAMPAIGN)),$(CAMPAIGN))" || ( \
		echo "CAMPAIGN= campaign id is required on the command line" >&2; \
		exit 2 \
	)
	$(or $(PYTHON),.venv/bin/python) $(PE_ROOT)/scripts/run_campaign.py publish \
		--campaign "$(CAMPAIGN)" \
		$(if $(TASK),--task "$(TASK)")
endif
# ---------------------------------------------------------------------------
# Program Execution retry-from-base entrypoint (issue #1452). Parks the
# campaign's programs/, primed/ and program-worktrees/ state under
# $(L9_ROOT)/parked/<cid>/<utc>/ with a sha256 receipt (PARK_RECEIPT.json), so
# the next `make campaign` for the same id rebuilds from base. Refuses while
# `pec status` reports a live execution attempt or origin carries
# campaign/<cid>. Never deletes.
#   make -f ops/make/program-execution.mk PYTHON=.venv/bin/python pec-retry \
#     CAMPAIGN=<campaign id>
# ---------------------------------------------------------------------------
pec-retry:
ifeq (,$(PEC_RUNNER))
	@$(PEC_NOT_INSTALLED)
else
	@test -n "$(if $(filter command line,$(origin CAMPAIGN)),$(CAMPAIGN))" || ( \
		echo "CAMPAIGN= campaign id is required on the command line" >&2; \
		exit 2 \
	)
	$(or $(PYTHON),.venv/bin/python) $(PE_ROOT)/scripts/run_campaign.py retry \
		--campaign "$(CAMPAIGN)" \
		--from-base
endif
