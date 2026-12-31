L9_TARGETS += \
	campaign \
	campaign-check-input
# ---------------------------------------------------------------------------
# Program Execution, registered stage (CANONICAL_LAW
# PROGRAM_EXECUTION_REGISTERED_STAGE_V1). The only two Program Execution
# targets in the root graph; the rest of ops/make/program-execution.mk stays
# uncomposed. A rendered plan runs while that operator's session has
# /coding-agent on in WS; the runner refuses otherwise. It finishes with the
# governance SSOT make pr (PROGRAM_EXECUTION_MAKE_PR_FINISH_V1).
#
#   make campaign <plan.md>
#
# The plan path names the campaign. Who invokes is not a gate (CL16,
# CANONICAL_LAW PROGRAM_EXECUTION_INVOCATION_UNRESTRICTED_V1): any agent
# instructed to use Program Execution may run this target. The requesting
# instruction, when given in L9_PE_INVOCATION_INSTRUCTION, is audit text only;
# this target never writes one.
# Make reads the plan path from MAKECMDGOALS and gives that extra goal an empty
# recipe so an existing file is not a second target. INTENT= remains for a campaign input that is not a rendered
# .plan.md. CAMPAIGN_UNTIL=execute stops at verified local commits; nothing
# runs past pr.
# ---------------------------------------------------------------------------
CAMPAIGN_PLAN_PATH :=
ifneq ($(filter campaign,$(MAKECMDGOALS)),)
CAMPAIGN_PLAN_PATH := $(filter-out campaign,$(MAKECMDGOALS))
endif
ifeq ($(words $(CAMPAIGN_PLAN_PATH)),0)
CAMPAIGN_INTENT := $(if $(INTENT),$(abspath $(if $(filter /%,$(INTENT)),$(INTENT),$(WS)/$(INTENT))),)
else ifeq ($(words $(CAMPAIGN_PLAN_PATH)),1)
CAMPAIGN_INTENT := $(abspath $(CAMPAIGN_PLAN_PATH))
else
$(error make campaign accepts one plan path)
endif
ifeq ($(words $(CAMPAIGN_PLAN_PATH)),1)
.PHONY: $(CAMPAIGN_PLAN_PATH)
$(CAMPAIGN_PLAN_PATH):
	@:
endif
# Program Execution is an optional consumer of this repository: with its folder absent
# both targets say so, exit non-zero and start nothing.
ifeq (,$(wildcard environment/program-execution))
campaign campaign-check-input:
	@echo "Program Execution is not installed: environment/program-execution is absent; nothing was started" >&2; exit 2
else
campaign:
	@if [ -z "$(CAMPAIGN_INTENT)" ]; then \
		echo "usage: make campaign <plan.md>" >&2; \
		exit 2; \
	fi; \
	L9_PE_MODE_WORKSPACE="$(WS)" \
	TARGET="$(TARGET)" \
		$(PYTHON) environment/program-execution/scripts/run_campaign.py \
			--intent "$(CAMPAIGN_INTENT)" \
			--until "$(or $(CAMPAIGN_UNTIL),pr)" \
			$(if $(TARGET),--target "$(TARGET)") \
			$(if $(TARGET_CHECKOUT),--target-checkout "$(TARGET_CHECKOUT)") \
			$(CAMPAIGN_ARGS)
campaign-check-input:
	@test -n "$(INTENT)" || ( \
		echo "INTENT= path to classify is required" >&2; \
		exit 2 \
	)
	$(PYTHON) environment/program-execution/scripts/run_campaign.py \
		--check-input "$(CAMPAIGN_INTENT)"
endif
