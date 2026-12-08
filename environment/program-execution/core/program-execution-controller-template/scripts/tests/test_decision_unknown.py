from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from helpers import CONTROLLER_ROOT, SCRIPTS, bootstrap_repo, register_contract, run_cli

sys.path.insert(0, str(SCRIPTS))

from pec import controller  # noqa: E402
from pec.common import ControllerError  # noqa: E402

SESSION = "11111111-2222-3333-4444-555555555555"
PROMPT = "accept decision DEC-001"


def _recorder():
    """The host prompt-hook recorder the Controller verifies against (#1499)."""
    for root in (CONTROLLER_ROOT.parents[3], Path.home() / ".cursor-governance"):
        source = root / "ops" / "autonomy" / "operator_merge_instruction.py"
        if source.is_file():
            spec = importlib.util.spec_from_file_location("test_operator_recorder", source)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            if hasattr(module, "capture_decision_acceptances"):
                return module
    raise unittest.SkipTest("ops/autonomy/operator_merge_instruction.py is not reachable")


def _record_operator_acceptance(temp: Path, store: Path, prompt: str = PROMPT) -> dict:
    """What the Claude Code UserPromptSubmit hook records when the operator types
    ``prompt``: a human turn in the host transcript and a receipt bound to it."""
    transcript = temp / "transcript.jsonl"
    with transcript.open("a", encoding="utf-8") as handle:
        record = {
            "type": "user",
            "sessionId": SESSION,
            "turnOrigin": "human",
            "origin": {"kind": "human"},
            "message": {"role": "user", "content": prompt},
        }
        handle.write(json.dumps(record) + "\n")
    provenance = {
        "hook_event_name": "UserPromptSubmit",
        "session_id": SESSION,
        "transcript_path": str(transcript),
        "cwd": None,
    }
    captured = _recorder().capture_decision_acceptances(
        prompt,
        host="claude-code",
        session_id=SESSION,
        provenance=provenance,
        path=store,
        programs_root=temp,
    )
    return captured


class DecisionUnknownTest(unittest.TestCase):
    def test_blockers_require_evidence_bound_resolution(self):
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            _, _, workspace = bootstrap_repo(temp, with_decision_unknown=True)
            register_contract(temp, workspace)
            view = run_cli("next", "--workspace", str(workspace))
            joined = json.dumps(view)
            self.assertIn("required_decision_not_accepted:DEC-001", joined)
            self.assertIn("blocking_unknown:UNK-001", joined)
            # These are genuine blockers (ADR-0023): the task is blocked, not
            # merely waiting, and both reasons survive in the blockers output.
            blocked = next(item for item in view["blocked"] if item["id"] == "TASK-001")
            self.assertIn("required_decision_not_accepted:DEC-001", blocked["blockers"])
            self.assertIn("blocking_unknown:UNK-001", blocked["blockers"])
            self.assertNotIn("TASK-001", [item["id"] for item in view["waiting"]])
            store = temp / "operator-merge-instructions.json"
            recorder = _recorder()

            def accept() -> dict:
                return controller.set_decision(
                    workspace, "DEC-001", "accepted", ["EVID-PLAN"], "operator"
                )

            # The Controller reads only the account's receipt store; this test
            # stands that store in for the account's, in process (account_home.py).
            with (
                mock.patch.object(controller, "_operator_recorder", return_value=recorder),
                mock.patch.object(recorder, "account_store_path", return_value=store),
            ):
                # No operator statement yet: the acceptance is refused.
                with self.assertRaises(ControllerError) as refused:
                    accept()
                self.assertEqual(refused.exception.error_code, "DECISION_OPERATOR_UNCORROBORATED")
                self.assertIn("NO_RECEIPT", str(refused.exception))
                # The operator types "accept decision DEC-001"; the hook records it.
                captured = _record_operator_acceptance(temp, store)
                self.assertEqual([e["decision_id"] for e in captured["recorded"]], ["DEC-001"])
                self.assertEqual(accept()["status"], "accepted")
                # The receipt is spent: it cannot accept the decision a second time.
                controller.set_decision(workspace, "DEC-001", "pending", [], "agent")
                with self.assertRaises(ControllerError) as replay:
                    accept()
                self.assertIn("REPLAY", str(replay.exception))
                # Repeating the same prompt does not launder the spent receipt.
                self.assertEqual(_record_operator_acceptance(temp, store)["recorded"], [])
                # A new operator statement is a new receipt and accepts it again.
                captured = _record_operator_acceptance(temp, store, f"Please {PROMPT}.")
                self.assertEqual(len(captured["recorded"]), 1)
                self.assertEqual(accept()["status"], "accepted")
            run_cli(
                "set-unknown",
                "UNK-001",
                "resolved",
                "--workspace",
                str(workspace),
                "--evidence-id",
                "EVID-PLAN",
                "--actor",
                "operator",
            )
            self.assertEqual(
                [x["id"] for x in run_cli("next", "--workspace", str(workspace))["ready"]],
                ["TASK-001"],
            )


if __name__ == "__main__":
    unittest.main()
