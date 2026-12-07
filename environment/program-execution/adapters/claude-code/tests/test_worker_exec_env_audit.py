"""Independent audit of lane PEC-7 (Quantum-L9/Cursor-Governance#1547).

CTO criterion: outside a PEC container the worker environment is byte-identical to main. At
2cca668d, ``worker_exec_environment`` calls ``pec.exec_env.resolve_exec_env`` unconditionally.
With no PEC context (no ``L9_PE_PYTHON``, no ``PEC_*``, no ``VIRTUAL_ENV``) that resolution
still discovers an interpreter (a worktree or governance ``.venv``, else the running one) and
prepends its ``bin`` to ``PATH``. On an ordinary host, where that directory is not already
first on ``PATH``, the worker therefore gains ``PATH``/``VIRTUAL_ENV`` overrides main never set.
The PR's own byte-identity tests only cover an inherited environment already equal to the
resolution (``_inherited_already_resolved``), so they hold by construction.
"""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PE_ROOT = Path(__file__).resolve().parents[3]
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

PROVIDER = Path(__file__).resolve().parents[1] / "provider.py"


def _provider_module():
    spec = importlib.util.spec_from_file_location("claude_provider_pec7_audit", PROVIDER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _non_pec_environment() -> dict[str, str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"L9_PE_PYTHON", "VIRTUAL_ENV", "PYTHONPATH"} and not key.startswith("PEC_")
    }
    # An ordinary host PATH: no interpreter directory the resolution would choose comes first.
    env["PATH"] = os.pathsep.join(["/nonexistent-audit-first", "/usr/bin", "/bin"])
    return env


class AuditNonPecWorkerEnvironment(unittest.TestCase):
    def test_audit_no_pec_context_adds_no_interpreter_override(self) -> None:
        provider = _provider_module()
        with (
            tempfile.TemporaryDirectory() as raw,
            patch.dict(os.environ, _non_pec_environment(), clear=True),
        ):
            overrides = provider.worker_exec_environment(Path(raw))
        self.assertEqual(overrides, {}, "outside PEC the worker environment must equal main's")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
