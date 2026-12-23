L9_TARGETS += \
	release
# ---------------------------------------------------------------------------
# Release — thin front door to Core's release engine (docs/L9_RELEASE.md).
#
# The engine (tools.l9_release, schema l9.release/v1) and the release runner
# live in Quantum-L9/l9-ci-core. Local stages run at the revision releases run at.
#
#   l9 release                 # engine `plan` (read-only)
#   l9 release DRY_RUN=1       # engine `plan` + `build`, locally; publishes nothing
#   l9 release DISPATCH=1      # dispatch the factory release schedule (calls Core's runner)
#   l9 release DISPATCH=1 WAIT=1   # ...and follow that run; non-zero unless it succeeds
#   l9 release DEPLOY_RESULT=v1.2.3 [WAIT=1] [DEPLOY_ENV=staging]
#                              # did its deploy run it on its host, unchanged since?
#                              # non-zero unless proven
#   make -C "$$HOME/.cursor-governance" release WS="$$(pwd)" [DRY_RUN=1] [DISPATCH=1]
#
# Cursor-Governance never tags or publishes: publication is Core's runner.
# ---------------------------------------------------------------------------
DRY_RUN ?= 0
DISPATCH ?= 0
WAIT ?= 0
DEPLOY_ENV ?= production
# DEPLOY_RESULT has no default: given but empty, it is refused instead of planning.
release:
	$(PYTHON) ops/scripts/l9_release.py \
		--workspace "$(WS)" \
		$(if $(filter 1,$(DRY_RUN)),--dry-run,) \
		$(if $(filter 1,$(DISPATCH)),--dispatch,) \
		$(if $(filter 1,$(WAIT)),--wait,) \
		$(if $(filter-out undefined,$(origin DEPLOY_RESULT)),--deploy-result "$(DEPLOY_RESULT)" --environment "$(DEPLOY_ENV)",)
