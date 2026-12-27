L9_TARGETS += \
	cc-status \
	cc-read \
	cc-export
# ---------------------------------------------------------------------------
# Command Center readers (ADR-0062, amended 2026-12-22). The application is its
# own service, Quantum-L9/l9-command-center; these three only read it, through
# ops/command_center_client.py. They need no MCP server and no local snapshot.
# ---------------------------------------------------------------------------
WINDOW ?= today
FORMAT ?= md
cc-status:
	@PYTHONPATH="$(CURDIR)" $(PYTHON) -m ops.command_center_client status \
		$(if $(filter file,$(origin WINDOW)),,--window "$(WINDOW)")
cc-read:
	@PYTHONPATH="$(CURDIR)" $(PYTHON) -m ops.command_center_client read --view "$(VIEW)" \
		$(if $(filter file,$(origin WINDOW)),,--window "$(WINDOW)") \
		$(if $(METRIC),--metric "$(METRIC)",) $(if $(REPOSITORY),--repository "$(REPOSITORY)",)
cc-export:
	@PYTHONPATH="$(CURDIR)" $(PYTHON) -m ops.command_center_client export --window "$(WINDOW)" --format "$(FORMAT)"
