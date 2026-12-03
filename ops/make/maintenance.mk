CLEAN_PYC_MODE ?= apply
CLEAN_MODE ?= apply
CLEAN_REMOTE ?= 1
# closeout-prune-*: dry run unless CLOSEOUT_APPLY=1 (ops/scripts/closeout_prune.py).
CLOSEOUT_APPLY ?= 0
CLOSEOUT_REASON ?=
L9_TARGETS += \
	sync \
	wiring-check \
	symlinks-check \
	symlinks-install \
	backup \
	push \
	clean \
	workspace-clean \
	clean-pyc \
	ff \
	ff-clone \
	ff-ssot \
	closeout-prune-receipt \
	closeout-prune-branches
# ---------------------------------------------------------------------------
# Repository / workspace maintenance
# ---------------------------------------------------------------------------
sync:
	bash ops/scripts/governance_sync.sh
wiring-check:
	bash ops/scripts/check_governance_wiring.sh "$(WS)"
symlinks-check:
	bash ops/scripts/validate_governance_symlinks.sh
symlinks-install:
	bash ops/scripts/setup_workspace_symlinks.sh
backup:
	bash ops/scripts/backup_to_github.sh
push: precommit-repo backup
clean workspace-clean:
	CLEAN_MODE="$(CLEAN_MODE)" \
	CLEAN_REMOTE="$(CLEAN_REMOTE)" \
	PR_BASE="$(PR_BASE)" \
	WS="$(WS)" \
		bash "$(CURDIR)/ops/scripts/run_workspace_clean.sh"
clean-pyc:
	CLEAN_PYC_MODE="$(CLEAN_PYC_MODE)" \
		bash "$(CURDIR)/ops/scripts/clean_pyc.sh" "$(WS)"
ff:
	CURSOR_GOVERNANCE_DIR="$(CURDIR)" \
		bash skills/l9-repo-sync/scripts/ff.sh
ff-clone:
	bash skills/l9-repo-sync/scripts/ff.sh --clone
ff-ssot:
	bash skills/l9-repo-sync/scripts/ff.sh --ssot
closeout-prune-receipt:
	python3 -I "$(CURDIR)/ops/scripts/closeout_prune.py" receipt --workspace "$(WS)" \
		$(if $(filter 1,$(CLOSEOUT_APPLY)),--apply) \
		$(if $(CLOSEOUT_REASON),--reason "$(CLOSEOUT_REASON)")
closeout-prune-branches:
	python3 -I "$(CURDIR)/ops/scripts/closeout_prune.py" branches --repo "$(WS)" \
		$(if $(filter 1,$(CLOSEOUT_APPLY)),--apply)
