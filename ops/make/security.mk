REF ?= openclaw-igorbot/github#token
L9_TARGETS += \
	secrets-sync \
	secrets-check \
	secrets-aws-sync \
	secrets-aws-check \
	capability-contract-validate
# ---------------------------------------------------------------------------
# Secrets / capability security
# ---------------------------------------------------------------------------
# Infisical is the secret store (ADR-0053): secrets-check binds-and-checks the
# Infisical name (NAME=GITHUB_TOKEN) or a legacy ref (REF=openclaw-igorbot/...).
secrets-check:
	@$(MAKE) venv
	$(PYTHON) ops/secrets/capability_bind.py --check "$(or $(NAME),$(REF))"
# AWS tools — Cursor's bootstrap (in place of a .env) and operators; never an agent path.
secrets-aws-sync:
	@$(MAKE) venv
	$(PYTHON) ops/secrets/sync_secrets_registry.py
secrets-aws-check:
	@$(MAKE) venv
	$(PYTHON) ops/secrets/resolve_secret.py \
		--ref "$(REF)" \
		--check
secrets-sync: secrets-aws-sync
capability-contract-validate:
	$(PYTHON) ops/secrets/validate_capability_contract.py
