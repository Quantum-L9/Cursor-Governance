"""Lane P1-E: owner decisions recorded with provenance; no forged acceptance (Refs #1440).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-E.md. Owner decision D1 = C: relayed and
direct owner statements both count, each labelled; agents set pending or rejected, never
accepted; ``set-decision --actor operator`` needs hook-receipt corroboration, which fails
closed until a decision receipt kind exists (CTO ANSWER Q-B, option b).

Both directions are tested: a valid owner statement is accepted and labelled end to end
(compiler -> Decision Register -> program lock -> controller -> claim record and worker
brief); a missing field, a digest mismatch, an agent actor and an uncorroborated operator are
refused or stay blocking.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
SOURCE = PE_ROOT / "campaigns/bounded-replanning-v1/CAMPAIGN_SOURCE.yaml"
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
PEC_SCRIPTS = PE_ROOT / "core/program-execution-controller-template/scripts"
PEC_CLI = PEC_SCRIPTS / "pec.py"
if str(PEC_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PEC_SCRIPTS))

from pec import contracts as pec_contracts  # noqa: E402
from pec import controller  # noqa: E402
from pec.common import ControllerError  # noqa: E402
from pec.runtime import open_runtime  # noqa: E402

STATEMENT = "FAKE-NOT-A-SECRET-1: DEC-001 option A, accepted as proposed."
RECORDED_BY = "session_master_fixture"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    # Registered before execution: dataclasses resolve their module through sys.modules.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def owner_evidence(statement: str = STATEMENT, **override: str) -> dict[str, str]:
    evidence = {
        "statement": statement,
        "statement_sha256": hashlib.sha256(statement.encode("utf-8")).hexdigest(),
        "said_at": "2026-12-03T22:20:00Z",
        "source": "relayed",
        "recorded_by": RECORDED_BY,
        "source_ref": "decisions.json#D1",
    }
    evidence.update(override)
    return evidence


campaign_input = _load("campaign_input_p1e", PE_ROOT / "scripts/campaign_input.py")


# --- the rule itself -------------------------------------------------------------------------


CASES: list[tuple[Any, bool]] = [
    (owner_evidence(), True),
    (owner_evidence(source="direct"), True),
    (None, False),
    ("a statement", False),
    ({k: v for k, v in owner_evidence().items() if k != "source_ref"}, False),
    (owner_evidence(said_at=""), False),
    (owner_evidence(source="agent"), False),
    (owner_evidence(statement_sha256="0" * 64), False),
    (owner_evidence(statement="FAKE-NOT-A-SECRET-2: a different statement"), True),
    ({**owner_evidence(), "statement": "FAKE-NOT-A-SECRET-3: edited after hashing"}, False),
]


class OwnerEvidenceRuleTests(unittest.TestCase):
    def test_controller_and_check_input_agree(self) -> None:
        for evidence, valid in CASES:
            with self.subTest(evidence=evidence):
                self.assertEqual(controller.owner_evidence_errors(evidence) == [], valid)
                self.assertEqual(campaign_input.owner_evidence_errors(evidence) == [], valid)

    def test_intake_actor_is_never_operator(self) -> None:
        evidence = owner_evidence()
        actor = controller.owner_statement_actor(evidence)
        self.assertEqual(actor, f"intake:owner_statement:relayed:{RECORDED_BY}")
        self.assertNotEqual(actor.lower(), controller.OPERATOR_ACTOR)

    def test_intake_keeps_only_a_proven_acceptance(self) -> None:
        base = {"id": "DEC-001", "status": "accepted", "evidence_ids": ["EVID-002"]}
        item, record, errors = controller._intake_decision(
            {**base, "owner_evidence": owner_evidence()}
        )
        self.assertEqual((item["status"], errors), ("accepted", []))
        assert record is not None
        self.assertEqual(record["kind"], "owner_statement")
        self.assertEqual(item["evidence_ids"], ["EVID-002", record["id"]])
        for broken in (None, owner_evidence(statement_sha256="f" * 64)):
            with self.subTest(evidence=broken):
                stored, none, why = controller._intake_decision(
                    {**base, "owner_evidence": broken} if broken else dict(base)
                )
                self.assertEqual(stored["status"], "pending")
                self.assertIsNone(none)
                self.assertTrue(why)
        pending, no_record, no_errors = controller._intake_decision(
            {"id": "DEC-009", "status": "pending", "evidence_ids": []}
        )
        self.assertEqual((pending["status"], no_record, no_errors), ("pending", None, []))


# --- check-input -------------------------------------------------------------------------------


class CheckInputTests(unittest.TestCase):
    def _classify(self, tmp: Path, decisions: list[dict[str, Any]]) -> Any:
        source = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
        authority = source["authorities"][0]["id"]
        for decision in decisions:
            decision.setdefault("authority_id", authority)
        source["decisions"] = decisions
        path = tmp / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
        return campaign_input.classify(path)

    def _decision(self, **extra: Any) -> dict[str, Any]:
        return {
            "id": "DEC-001",
            "question": "Which option?",
            "status": "pending",
            "options": [{"id": "A", "description": "Option A."}],
            "selected_option_id": None,
            "blocking_task_ids": [],
            **extra,
        }

    def _refused(self, decision: dict[str, Any], needle: str) -> None:
        with tempfile.TemporaryDirectory() as raw:
            found = self._classify(Path(raw), [decision])
            with self.assertRaises(campaign_input.CampaignInputRejected) as ctx:
                campaign_input.preflight(found)
            self.assertIn(needle, ctx.exception.reason)

    def test_accepted_without_owner_evidence_is_refused(self) -> None:
        self._refused(self._decision(status="accepted"), "accepted without valid owner evidence")

    def test_accepted_with_a_digest_mismatch_is_refused(self) -> None:
        bad = owner_evidence(statement_sha256="a" * 64)
        self._refused(
            self._decision(status="accepted", owner_evidence=bad), "does not match the statement"
        )

    def test_accepted_with_a_missing_field_is_refused(self) -> None:
        bad = {k: v for k, v in owner_evidence().items() if k != "recorded_by"}
        self._refused(
            self._decision(status="accepted", owner_evidence=bad), "recorded_by is missing"
        )

    def test_a_decision_with_no_options_is_still_refused(self) -> None:
        self._refused(self._decision(options=[]), "has no options")

    def test_accepted_with_valid_owner_evidence_passes_check_input(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            found = self._classify(
                Path(raw), [self._decision(status="accepted", owner_evidence=owner_evidence())]
            )
            campaign_input._require_owner_decisions(found)  # no refusal

    def test_a_pending_decision_without_owner_evidence_passes(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            campaign_input._require_owner_decisions(self._classify(Path(raw), [self._decision()]))


# --- end to end: compiler -> register -> lock -> controller -------------------------------------


FIXTURE_WRITABLE_PATHS = {
    f"TASK-00{n}": [f"docs/program-execution/notes/task-00{n}.md"] for n in range(1, 7)
}


def _pass_proof(path: Path) -> Path:
    path.write_text(
        json.dumps(
            {
                "schema": "l9.program-execution.stack-proof.v1",
                "campaign_id": "bounded-replanning-v1",
                "status": "pass",
                "tools": [],
                "fetched_at": "2026-08-16T00:00:00Z",
                "validator": {"ok": True, "errors": []},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return path


class EndToEndTests(unittest.TestCase):
    """A source decision with owner evidence, through compile, lock and controller intake."""

    def _bootstrap(self, tmp: Path, evidence: dict[str, str] | None) -> Path:
        source = yaml.safe_load(SOURCE.read_text(encoding="utf-8"))
        for task in source["tasks"]:
            declared = FIXTURE_WRITABLE_PATHS.get(str(task.get("id")))
            if declared and not task.get("paths") and not task.get("outputs"):
                task["paths"] = list(declared)
        decision = next(item for item in source["decisions"] if item["id"] == "DEC-001")
        decision["blocking_task_ids"] = ["TASK-001"]
        if evidence is not None:
            decision["owner_evidence"] = evidence
        task = next(item for item in source["tasks"] if item["id"] == "TASK-001")
        task["required_decision_ids"] = ["DEC-001"]
        path = tmp / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")

        compiler = _load(
            "compile_campaign_source_p1e", PE_ROOT / "scripts/compile_campaign_source.py"
        )
        target = tmp / "blueprint"
        compiler.compile_source(path, target, stack_proof=_pass_proof(tmp / "stack-proof.json"))
        register = yaml.safe_load((target / "DECISION_REGISTER.yaml").read_text(encoding="utf-8"))
        lowered = next(item for item in register["decisions"] if item["id"] == "DEC-001")
        self.assertEqual(lowered.get("owner_evidence"), evidence)

        launch = _load("launchability_p1e", PE_ROOT / "scripts/launchability.py")
        report = launch.check_tasks(launch.blueprint_tasks(target), tmp, infer=True)
        launch.apply_synthesized_validations(
            target, report.get("synthesized_validations") or {}, validate=False
        )
        collect = _load("collect_evidence_p1e", PE_ROOT / "scripts/collect_evidence.py")
        collect.collect_evidence(
            target,
            evidence_id="EVID-001",
            revision="rev-1",
            digest=None,
            notes="p1e",
            producer="test",
            expires_at=None,
        )
        accept = _load("accept_blueprint_p1e", PE_ROOT / "scripts/accept_blueprint.py")
        accept.accept_blueprint(target, actor="test", evidence_ids=["EVID-001"])
        workspace = tmp / "runtime"
        env = {**os.environ, "L9_ALLOW_PEC_DIRECT": "1"}
        result = subprocess.run(
            [
                sys.executable,
                str(PEC_CLI),
                "bootstrap",
                "--workspace",
                str(workspace),
                "--blueprint",
                str(target),
            ],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return workspace

    def _ledger(self, workspace: Path) -> list[dict[str, Any]]:
        lines = (workspace / "ledger" / "events.jsonl").read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def test_relayed_owner_statement_is_accepted_and_labelled(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            workspace = self._bootstrap(Path(raw), owner_evidence())
            db, _ledger = open_runtime(workspace)
            try:
                decision = db.decision("DEC-001")
                assert decision is not None
                self.assertEqual(decision["status"], "accepted")
                evidence_id = controller.owner_statement_evidence_id("DEC-001")
                self.assertIn(evidence_id, decision["evidence_ids"])
                record = db.evidence(evidence_id)
                assert record is not None
                self.assertEqual(record["kind"], "owner_statement")
                self.assertEqual(record["source"], "relayed")
                task = db.task("TASK-001")
                assert task is not None
                _ok, blockers = controller.task_readiness(db, task, workspace)
                self.assertNotIn("required_decision_not_accepted:DEC-001", blockers)
                labels = pec_contracts.decision_provenance(db, task)
                self.assertEqual(
                    [(x["decision_id"], x["source"], x["source_ref"]) for x in labels],
                    [("DEC-001", "relayed", "decisions.json#D1")],
                )
                brief = "\n".join(pec_contracts._provenance_lines(labels))
                self.assertIn("`DEC-001`: source: relayed; source_ref: decisions.json#D1", brief)
            finally:
                db.close()
            imported = [
                e
                for e in self._ledger(workspace)
                if e["type"] == "DECISION_OWNER_STATEMENT_IMPORTED"
            ]
            self.assertEqual(len(imported), 1)
            self.assertEqual(imported[0]["actor"], f"intake:owner_statement:relayed:{RECORDED_BY}")
            self.assertNotIn(
                "operator", [e["actor"] for e in self._ledger(workspace) if "DECISION" in e["type"]]
            )

    def test_digest_mismatch_stays_blocking(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            workspace = self._bootstrap(Path(raw), owner_evidence(statement_sha256="b" * 64))
            db, _ledger = open_runtime(workspace)
            try:
                decision = db.decision("DEC-001")
                assert decision is not None
                self.assertEqual(decision["status"], "pending")
                self.assertIsNone(db.evidence(controller.owner_statement_evidence_id("DEC-001")))
                task = db.task("TASK-001")
                assert task is not None
                ok, blockers = controller.task_readiness(db, task, workspace)
                self.assertFalse(ok)
                self.assertIn("required_decision_not_accepted:DEC-001", blockers)
                self.assertEqual(pec_contracts.decision_provenance(db, task), [])
            finally:
                db.close()
            unproven = [
                e for e in self._ledger(workspace) if e["type"] == "DECISION_ACCEPTANCE_UNPROVEN"
            ]
            self.assertIn("DEC-001", [e["payload"]["decision_id"] for e in unproven])

    def test_set_decision_acceptance_is_the_operators_alone(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            workspace = self._bootstrap(Path(raw), owner_evidence(statement_sha256="c" * 64))
            evidence = ["EVID-001"]
            for agent in ("claude-code", "controller", "intake:owner_statement:relayed:x"):
                with self.subTest(actor=agent), self.assertRaises(ControllerError) as ctx:
                    controller.set_decision(workspace, "DEC-001", "accepted", evidence, agent)
                self.assertEqual(ctx.exception.error_code, "DECISION_ACCEPTANCE_REQUIRES_OPERATOR")
            # Uncorroborated operator: no host-recorded "accept decision DEC-001"
            # receipt (#1499), so it fails closed.
            empty_store = Path(raw) / "operator-merge-instructions.json"
            recorder = controller._operator_recorder()
            assert recorder is not None
            with (
                mock.patch.object(controller, "_operator_recorder", return_value=recorder),
                mock.patch.object(recorder, "account_store_path", return_value=empty_store),
                self.assertRaises(ControllerError) as ctx,
            ):
                controller.set_decision(workspace, "DEC-001", "accepted", evidence, "operator")
            self.assertEqual(ctx.exception.error_code, "DECISION_OPERATOR_UNCORROBORATED")
            self.assertIn("NO_RECEIPT", str(ctx.exception))
            # Agents may still set pending or rejected.
            for status in ("rejected", "pending"):
                result = controller.set_decision(workspace, "DEC-001", status, [], "claude-code")
                self.assertEqual(result["status"], status)
            # A corroborated operator (injected verifier) is accepted, with the verdict recorded.
            verdict = {"ok": True, "reason": "human turn of session S in the host transcript"}
            with mock.patch.object(controller, "_operator_receipt_verdict", return_value=verdict):
                result = controller.set_decision(
                    workspace, "DEC-001", "accepted", evidence, "operator"
                )
            self.assertEqual(result["status"], "accepted")
            updates = [
                e for e in self._ledger(workspace) if e["type"] == "DECISION_PROJECTION_UPDATED"
            ]
            self.assertEqual(updates[-1]["actor"], "operator")
            self.assertEqual(updates[-1]["payload"]["operator_corroboration"], verdict)


if __name__ == "__main__":
    unittest.main()
