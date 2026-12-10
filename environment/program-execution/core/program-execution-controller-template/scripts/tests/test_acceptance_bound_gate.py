"""PE-HARDEN W1-3: a verdict cannot claim acceptance nothing proved.

Witness REL20-NOTES: run 9e62a5 completed 2/2 tasks and converged, yet its
outputs failed two of the spec's acceptance criteria -- the validation
commands passed, but none of them tested what acceptance required. When the
compiled lock binds validations to the acceptance obligations they prove
(``acceptance_ids``), ``acceptance_bound`` is PASS only if every obligation is
named by a command validation that passed; an unproven obligation is
INCOMPLETE, which the kernel verdict refuses. A lock compiled before the field
existed is unchanged (no gate).
"""

from __future__ import annotations

import sys
import unittest

from helpers import SCRIPTS

sys.path.insert(0, str(SCRIPTS))
from pec.controller import _acceptance_gate, _kernel_and_pec_verdict  # noqa: E402

DELTA = "test -f docs/release/v0.20.0/DELTA.md"
CLASS_COLUMN = "grep -q '| class |' docs/release/v0.20.0/DELTA.md"


def _validation(command: str, *acceptance: str, method: str = "command") -> dict:
    entry = {"id": f"VAL-{abs(hash(command)) % 1000}", "method": method}
    entry["command_or_inspection"] = command
    if acceptance or method == "inspection":
        entry["acceptance_ids"] = list(acceptance)
    return entry


def _ran(*passed: str, failed: tuple[str, ...] = ()) -> list[dict]:
    return [{"command": c, "status": "PASS"} for c in passed] + [
        {"command": c, "status": "FAIL"} for c in failed
    ]


class AcceptanceBoundGateTests(unittest.TestCase):
    def test_rel20_notes_shape_passing_commands_that_prove_no_acceptance_are_incomplete(
        self,
    ) -> None:
        lock = [_validation(DELTA, "ACC-EXISTS")]
        gate = _acceptance_gate(["ACC-EXISTS", "ACC-CLASS-COLUMN"], lock, _ran(DELTA))
        self.assertEqual(gate, "INCOMPLETE")
        _kernel, verdict = _kernel_and_pec_verdict({"validation": "PASS", "acceptance_bound": gate})
        self.assertNotEqual(verdict, "PASSED_LOCAL")

    def test_every_obligation_proven_by_a_passing_command_passes(self) -> None:
        lock = [_validation(DELTA, "ACC-EXISTS"), _validation(CLASS_COLUMN, "ACC-CLASS-COLUMN")]
        gate = _acceptance_gate(["ACC-EXISTS", "ACC-CLASS-COLUMN"], lock, _ran(DELTA, CLASS_COLUMN))
        self.assertEqual(gate, "PASS")

    def test_a_binding_command_that_did_not_pass_proves_nothing(self) -> None:
        lock = [_validation(DELTA, "ACC-EXISTS"), _validation(CLASS_COLUMN, "ACC-CLASS-COLUMN")]
        gate = _acceptance_gate(
            ["ACC-EXISTS", "ACC-CLASS-COLUMN"], lock, _ran(DELTA, failed=(CLASS_COLUMN,))
        )
        self.assertEqual(gate, "INCOMPLETE")

    def test_an_inspection_never_proves_acceptance_on_its_own(self) -> None:
        lock = [_validation("read DELTA.md", "ACC-CLASS-COLUMN", method="inspection")]
        gate = _acceptance_gate(["ACC-CLASS-COLUMN"], lock, _ran("read DELTA.md"))
        self.assertEqual(gate, "INCOMPLETE")

    def test_a_lock_compiled_without_bindings_gets_no_gate(self) -> None:
        lock = [{"id": "VAL-1", "method": "command", "command_or_inspection": DELTA}]
        self.assertIsNone(_acceptance_gate(["ACC-EXISTS"], lock, _ran(DELTA)))


if __name__ == "__main__":
    unittest.main()
