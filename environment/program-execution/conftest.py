"""Every Program Execution test finds the subsystem's packages, whatever else is selected.

``adapters``, ``peer_execution`` and ``conformance`` are importable only when
``environment/program-execution`` is on ``sys.path``. The registry suites
(``ops/config/python-contract.json``) put it on ``PYTHONPATH``. ``make test-fast`` does
not, and relied on some module in ``scripts/tests`` appending it first. When a pull
request selected ``conformance/test_failure_mapping.py`` without such a module, pytest
stopped on ``No module named 'peer_execution'`` (Core run 52575551521).

This is the grant ``compiler/tests/conftest.py`` and
``peer_execution/autonomy/tests/conftest.py`` already make for their own trees.
"""

from __future__ import annotations

import sys
from pathlib import Path

PE_ROOT = Path(__file__).resolve().parent
# APPEND, never insert(0): `scripts` and `tests` are names this tree shares with the
# repository root, which must keep them. See peer_execution.imports.pe_script.
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))
