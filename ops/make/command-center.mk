L9_TARGETS += \
	cc-refresh \
	cc-verify \
	cc-export \
	cc-status \
	cc-read \
	cc-permissions \
	cc-serve
# ---------------------------------------------------------------------------
# Founder command center (ADR-0062): a non-authoritative read model.
# GET-only GitHub reads, validated snapshots published atomically under
# .l9/command-center/, a localhost-only dashboard and the brief export seam.
# No CI workflow, cron or dispatch calls any of these targets. The hosted
# collector runs inside the C2 container (ops/container/entrypoint.sh; ADR-0062
# amendment 2026-12-20), never as CI.
# ---------------------------------------------------------------------------
WINDOW ?= today
FORMAT ?= md
CC_PORT ?= 8765
cc-refresh:
	PYTHONPATH="$(CURDIR)" $(PYTHON) -m ops.command_center refresh --window "$(WINDOW)" \
		$(if $(REPOS),--repos "$(REPOS)",) \
		$(if $(SCOPE),--scope "$(SCOPE)",) \
		$(if $(JOB_BUDGET),--job-budget "$(JOB_BUDGET)",) \
		$(if $(PR_READINESS),--pr-readiness "$(PR_READINESS)",)
cc-verify:
	PYTHONPATH="$(CURDIR)" $(PYTHON) -m ops.command_center verify --window "$(WINDOW)"
# The hosted service (Quantum-L9/l9-command-center) answers these three.
cc-export:
	PYTHONPATH="$(CURDIR)" $(PYTHON) -m ops.command_center_client export --window "$(WINDOW)" --format "$(FORMAT)"
cc-status:
	@PYTHONPATH="$(CURDIR)" $(PYTHON) -m ops.command_center_client status --window "$(if $(filter file,$(origin WINDOW)),1h,$(WINDOW))"
cc-read:
	@PYTHONPATH="$(CURDIR)" $(PYTHON) -m ops.command_center_client read --view "$(VIEW)" \
		--window "$(if $(filter file,$(origin WINDOW)),1h,$(WINDOW))" \
		$(if $(METRIC),--metric "$(METRIC)",) $(if $(REPOSITORY),--repository "$(REPOSITORY)",)
cc-permissions:
	PYTHONPATH="$(CURDIR)" $(PYTHON) -m ops.command_center permissions $(if $(REPOS),--repos "$(REPOS)",)
cc-serve:
	PYTHONPATH="$(CURDIR)" $(PYTHON) -m ops.command_center serve --port "$(CC_PORT)"
