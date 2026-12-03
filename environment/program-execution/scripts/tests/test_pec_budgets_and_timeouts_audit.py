"""Auditor tests for lane L2-P1C (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/L2-P1C.md plus the CTO's
criteria (A1-A4 ceilings, E6 fail loudly, DISPATCH_TIMEOUT to an existing
canonical code). Each protection is tested in both directions.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

from peer_execution.runner import DISPATCH_TIMEOUT, run_to_terminal  # noqa: E402

TEMPLATE_SOURCE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
INPUT_CHECKER = PE_ROOT / "scripts/campaign_input.py"
EXEC_ENV = PE_ROOT / "core/program-execution-controller-template/scripts/pec/exec_env.py"
ERROR_MAPPING = PE_ROOT / "registry/EXECUTION_ERROR_MAPPING.yaml"
ERROR_TAXONOMY = PE_ROOT / "core/shared/ERROR_TAXONOMY.yaml"


def _load(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _template() -> dict[str, Any]:
    return yaml.safe_load(TEMPLATE_SOURCE.read_text(encoding="utf-8"))


def _check_input(document: dict[str, Any]) -> tuple[int, str]:
    module = _load(INPUT_CHECKER, "campaign_input_l2p1c_audit")
    with tempfile.TemporaryDirectory() as raw:
        path = Path(raw) / "SOURCE.yaml"
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = module.main([str(path)])
    return code, buffer.getvalue()


def _loader() -> Any:
    from peer_execution.imports import pe_script

    return pe_script("provider_loader")


class CheckInputBudgetShapes(unittest.TestCase):
    """A declared budget is a positive integer within its ceiling, or refused."""

    def test_exact_ceiling_is_accepted_at_both_scopes(self) -> None:
        ceilings = _loader().budget_ceilings()
        for scope in ("program", "task"):
            with self.subTest(scope=scope):
                document = _template()
                target = document["program"] if scope == "program" else document["tasks"][0]
                target["budgets"] = dict(ceilings)
                code, output = _check_input(document)
                self.assertEqual(code, 0, output)

    def test_non_integer_budget_values_are_refused(self) -> None:
        for value in (True, "3600", 0, -5, 90.5):
            for scope in ("program", "task"):
                with self.subTest(value=value, scope=scope):
                    document = _template()
                    target = document["program"] if scope == "program" else document["tasks"][0]
                    target["budgets"] = {"dispatch_seconds": value}
                    code, output = _check_input(document)
                    self.assertNotEqual(code, 0, output)

    def test_patch_ledger_values_are_admitted(self) -> None:
        """CTO criterion A1-A4: task 90 min, validation 1500 s, dispatch 3600 s."""
        resolved = _loader().resolve_campaign_budgets(
            {
                "program": {
                    "budgets": {
                        "task_budget_minutes": 90,
                        "validation_timeout_seconds": 1500,
                        "dispatch_seconds": 3600,
                    }
                },
                "tasks": [],
            },
            defaults={"task_budget_minutes": 15, "validation_timeout_seconds": 300},
        )
        self.assertEqual(resolved["campaign"]["task_budget_minutes"], 90)
        self.assertEqual(resolved["campaign"]["validation_timeout_seconds"], 1500)
        self.assertEqual(resolved["campaign"]["dispatch_seconds"], 3600)


class ValidationBudgetFailsLoudly(unittest.TestCase):
    """E6: a declared validation budget the runtime cannot apply is refused."""

    def setUp(self) -> None:
        self.exec_env = _load(EXEC_ENV, "pec_exec_env_l2p1c_audit")

    def test_absent_declaration_keeps_the_default(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(self.exec_env.VALIDATION_TIMEOUT_ENV, None)
            self.assertEqual(
                self.exec_env.validation_timeout_s(), self.exec_env.DEFAULT_VALIDATION_TIMEOUT_S
            )

    def test_declared_value_is_applied(self) -> None:
        with patch.dict(os.environ, {self.exec_env.VALIDATION_TIMEOUT_ENV: "1500"}):
            self.assertEqual(self.exec_env.validation_timeout_s(), 1500)

    def test_unusable_declared_value_is_refused(self) -> None:
        for raw in ("abc", "0", "-1", "1.5"):
            with self.subTest(raw=raw):
                with patch.dict(os.environ, {self.exec_env.VALIDATION_TIMEOUT_ENV: raw}):
                    with self.assertRaises(ValueError):
                        self.exec_env.validation_timeout_s()


class DispatchTimeoutCode(unittest.TestCase):
    def test_dispatch_timeout_maps_to_an_existing_canonical_code(self) -> None:
        mapping = yaml.safe_load(ERROR_MAPPING.read_text(encoding="utf-8"))["mappings"]
        taxonomy = ERROR_TAXONOMY.read_text(encoding="utf-8")
        self.assertIn(DISPATCH_TIMEOUT, mapping)
        self.assertIn(mapping[DISPATCH_TIMEOUT], taxonomy)
        self.assertNotEqual(mapping[DISPATCH_TIMEOUT], "VALIDATION_FAILURE")

    def test_malformed_output_still_maps_as_before(self) -> None:
        mapping = yaml.safe_load(ERROR_MAPPING.read_text(encoding="utf-8"))["mappings"]
        self.assertEqual(mapping["MALFORMED_HOST_OUTPUT"], "VALIDATION_FAILURE")
        self.assertEqual(mapping["HOST_EXECUTION_FAILED"], "VALIDATION_FAILURE")


class _Runtime:
    def __init__(self, record: dict[str, Any]) -> None:
        self.record = record

    def load(self, dispatch_id: str) -> dict[str, Any]:
        return self.record


class _Adapter:
    execution_profile = {"timeout_budget": {"dispatch_seconds": 1800, "poll_seconds": 30}}

    def __init__(self, record: dict[str, Any]) -> None:
        self.runtime = _Runtime(record)


class SynchronousTimeoutNamesTheAppliedCap(unittest.TestCase):
    """The timeout report must name the cap that was applied: the campaign-declared
    dispatch_seconds on the dispatched request, not the profile default."""

    def _record(self, evidence: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "error_codes": {"adapter": DISPATCH_TIMEOUT},
            "evidence": evidence,
            "canonical_execution_request": {
                "timeout_budget": {"dispatch_seconds": 3600, "poll_seconds": 30}
            },
        }

    def test_fallback_without_provider_evidence_names_the_declared_cap(self) -> None:
        outcome = run_to_terminal(_Adapter(self._record([])), "dispatch-1", "FAIL")
        self.assertTrue(outcome.timed_out)
        self.assertIsNotNone(outcome.timeout)
        self.assertEqual(outcome.timeout["dispatch_seconds"], 3600)

    def test_provider_evidence_is_reported_as_recorded(self) -> None:
        recorded = {
            "type": "dispatch_timeout",
            "code": DISPATCH_TIMEOUT,
            "dispatch_seconds": 3600,
            "elapsed_seconds": 3600.4,
            "message": "DISPATCH_TIMEOUT: worker killed by its dispatch cap of 3600s after 3600.4s",
        }
        outcome = run_to_terminal(
            _Adapter(self._record([{"dispatch_timeout": recorded}])), "dispatch-1", "FAIL"
        )
        self.assertEqual(outcome.timeout, recorded)

    def test_ordinary_fail_is_not_a_timeout(self) -> None:
        record = {"error_codes": {"adapter": "HOST_EXECUTION_FAILED"}, "evidence": []}
        outcome = run_to_terminal(_Adapter(record), "dispatch-1", "FAIL")
        self.assertFalse(outcome.timed_out)
        self.assertIsNone(outcome.timeout)


if __name__ == "__main__":
    unittest.main()
