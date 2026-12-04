"""Auditor tests for lane P1-E (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-E.md, owner decision D1 = C. A decision is
accepted only by the owner's own statement at intake or by a corroborated operator; no agent
signs as the operator. These tests drive the public front door (`run_campaign.py
--check-input`) in both directions and pin the controller so that no new code path can store
an accepted decision without the intake check.
"""

from __future__ import annotations

import ast
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = PE_ROOT.parents[1]
RUN_CAMPAIGN = PE_ROOT / "scripts/run_campaign.py"
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
CONTROLLER = PE_ROOT / "core/program-execution-controller-template/scripts/pec/controller.py"

STATEMENT = "FAKE-NOT-A-SECRET-1: the owner accepts option A."


def _evidence(**override: str) -> dict[str, str]:
    evidence = {
        "statement": STATEMENT,
        "statement_sha256": hashlib.sha256(STATEMENT.encode("utf-8")).hexdigest(),
        "said_at": "2026-12-03T22:20:00Z",
        "source": "relayed",
        "recorded_by": "session_master_fixture",
        "source_ref": "decisions.json#D1",
    }
    evidence.update(override)
    return evidence


def _source_with_decision(decision: dict[str, Any]) -> dict[str, Any]:
    source = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
    base = {
        "id": "DEC-001",
        "question": "Which option?",
        "status": "pending",
        "options": [{"id": "A", "description": "Option A."}],
        "selected_option_id": None,
        "blocking_task_ids": [],
        "authority_id": source["authorities"][0]["id"],
    }
    base.update(decision)
    source["decisions"] = [base]
    return source


def _check_input(source: dict[str, Any]) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as raw:
        path = Path(raw) / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(RUN_CAMPAIGN), "--check-input", str(path)],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
            check=False,
            timeout=180,
        )
    return proc.returncode, proc.stdout + proc.stderr


class FrontDoorBothDirections(unittest.TestCase):
    """`run_campaign.py --check-input`, the operator-facing entry, not the module alone."""

    def test_accepted_with_the_owners_statement_passes(self) -> None:
        for source in ("relayed", "direct"):
            with self.subTest(source=source):
                code, output = _check_input(
                    _source_with_decision(
                        {"status": "accepted", "owner_evidence": _evidence(source=source)}
                    )
                )
                self.assertEqual(code, 0, output)

    def test_accepted_without_a_valid_statement_is_refused(self) -> None:
        cases = {
            "no evidence": {"status": "accepted"},
            "digest mismatch": {
                "status": "accepted",
                "owner_evidence": _evidence(statement_sha256="0" * 64),
            },
            "agent source": {"status": "accepted", "owner_evidence": _evidence(source="agent")},
            "operator source": {
                "status": "accepted",
                "owner_evidence": _evidence(source="operator"),
            },
            "blank recorder": {"status": "accepted", "owner_evidence": _evidence(recorded_by=" ")},
        }
        for name, decision in cases.items():
            with self.subTest(case=name):
                code, output = _check_input(_source_with_decision(decision))
                self.assertNotEqual(code, 0, output)

    def test_a_pending_decision_without_evidence_still_passes(self) -> None:
        code, output = _check_input(_source_with_decision({"status": "pending"}))
        self.assertEqual(code, 0, output)


class NoUncheckedDecisionWriter(unittest.TestCase):
    """Only two controller functions may write a decision: `bootstrap` (through the
    owner-statement intake) and `set_decision` (agents never accept; the operator only when
    corroborated). A third writer would be a path around both, so it fails here."""

    def _writers(self) -> dict[str, set[str]]:
        tree = ast.parse(CONTROLLER.read_text(encoding="utf-8"))
        found: dict[str, set[str]] = {}
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef):
                continue
            for node in ast.walk(function):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr in {"upsert_decision", "set_decision"}
                ):
                    found.setdefault(node.func.attr, set()).add(function.name)
        return found

    def test_decisions_are_written_only_through_the_guarded_paths(self) -> None:
        self.assertEqual(
            self._writers(), {"upsert_decision": {"bootstrap"}, "set_decision": {"set_decision"}}
        )

    def test_bootstrap_stores_decisions_only_through_the_intake_check(self) -> None:
        source = CONTROLLER.read_text(encoding="utf-8")
        tree = ast.parse(source)
        bootstrap = next(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "bootstrap"
        )
        text = ast.get_source_segment(source, bootstrap) or ""
        self.assertIn("_intake_decision(", text)
        self.assertNotIn('lock["decisions"]:\n            db.upsert_decision', text)


if __name__ == "__main__":
    unittest.main()
