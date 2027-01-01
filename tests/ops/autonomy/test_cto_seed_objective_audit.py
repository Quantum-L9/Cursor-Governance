"""Audit criterion F2494-1 (Quantum-L9/Cursor-Governance#2494 at 896dcf91).

A session's State record keeps one objective, read once from its first prompt by
``session_state.objective_of``; ``session_succession.py list`` and a continued session show
that objective as what the work is. A launched CTO's first prompt is its seed followed by the
master's assignment. The seed's registration command must not take the assignment's place:
before the seed existed a launched CTO was recorded as, for example, "CTO ASSIGN L-54
[AD-SUBCTO-4]", and every launched CTO must stay told apart from the others.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402
import session_role  # noqa: E402
import session_state  # noqa: E402

MASTER = "session_01AuditMaster"
ASSIGNMENTS = {
    "assign-line": ("CTO ASSIGN L-54 [AD-SUBCTO-4]\n\nOwn acme/lane.\n", "CTO ASSIGN L-54"),
    "binding-lines": (
        "Campaign: C-1\nLane: L-1\n\nCoordinate acme/lane until main is green.\n",
        "Coordinate acme/lane until main is green.",
    ),
}


def _seed(mode: str) -> str:
    if mode == "lcto":
        spec = projection_mode.build_launch_spec(
            cto_mode.load_contract(), MASTER, ["acme/lane"], model="m", role="cto"
        )
    else:
        spec = cto_mode.build_lcto_pec_launch_spec(
            cto_mode.load_lcto_pec_contract(), MASTER, ["acme/lane"], model="m"
        )
    return spec["create_session"]["prompt"]


@pytest.mark.parametrize("mode", ["lcto", "launched-sub-cto"])
@pytest.mark.parametrize("name", sorted(ASSIGNMENTS))
def test_a_launched_ctos_recorded_objective_is_its_assignment(mode: str, name: str) -> None:
    assignment, expected = ASSIGNMENTS[name]
    prompt = _seed(mode) + assignment
    # The seed still does its own job: the auditor's commission check reads this command.
    assert {m.group("master") for m in session_role._REPORTS_TO.finditer(prompt)} == {MASTER}
    assert expected in session_state.objective_of(prompt)
