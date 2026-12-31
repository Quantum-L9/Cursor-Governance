"""Audit criteria for Quantum-L9/Cursor-Governance#2503 at 8fe6a5fb (lane P1-TESTS).

Two guards of root governance were asserted only by tests that need the optional consumer, so
uninstalling it silenced them (a Class B test: fix it so it runs without the consumer):

F2503-1: a directed dispatch is refused while its dependency is merged but not qualified. Only
``test_directed_and_autonomous_work_get_identical_admission`` said so.
F2503-2: ``L9_PE_WORKER=1`` alone never waives the session-debt gate. Only
``tests/environment/program-execution/test_pec_worker_environment.py`` said so.

Nothing here needs the consumer, so nothing here carries its marker.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
WRAP = ROOT / "environment/agents/adapters/claude-code/hooks/session_debt_wrap.py"

_SPEC = importlib.util.spec_from_file_location(
    "_cto_lane_admission_fixtures_audit", Path(__file__).with_name("test_cto_lane_admission.py")
)
assert _SPEC and _SPEC.loader
_admission = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_admission)

ws, gh, campaign = _admission.ws, _admission.gh, _admission.campaign


def test_f2503_1_directed_work_waits_for_a_qualified_dependency(campaign: Path, gh: Any) -> None:
    cto_campaign, lane_graph = _admission.cto_campaign, _admission.lane_graph
    matrix = campaign.parent / "LANE_MATRIX.md"

    cto_campaign.tick(campaign, lane_matrix=matrix)
    denial = _admission._directed(campaign)
    assert denial and "lane B1" in denial and "blocked by A1" in denial

    # Merged is integrated, not done: still refused.
    gh.pulls[1].update(state="merged", merge_commit="c" * 40, mergeable_state="unknown")
    result = cto_campaign.tick(campaign, lane_matrix=matrix)
    assert lane_graph.admission(result["lane_graph"], "B1")[0] is False
    denial = _admission._directed(campaign)
    assert denial and "blocked by A1 integrated" in denial

    cto_campaign.ledger_qualify(
        campaign, item_id="L-1", lane="A1", criteria=[("a.py serves", "run 1: test_a passed")]
    )
    result = cto_campaign.tick(campaign, lane_matrix=matrix)
    assert lane_graph.admission(result["lane_graph"], "B1") == (True, "ready")
    assert _admission._directed(campaign) is None


def test_f2503_2_a_worker_flag_alone_never_waives_the_session_debt_gate(tmp_path: Path) -> None:
    gate = tmp_path / "home/.cursor-governance/ops/autonomy/session_debt.py"
    gate.parent.mkdir(parents=True)
    gate.write_text(
        "import sys\nprint('session debt: unpushed work', file=sys.stderr)\nraise SystemExit(2)\n",
        encoding="utf-8",
    )
    done = subprocess.run(
        [sys.executable, str(WRAP)],
        input=json.dumps({"cwd": str(tmp_path)}),
        capture_output=True,
        text=True,
        env={"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), "L9_PE_WORKER": "1"},
        check=False,
        timeout=60,
    )
    assert done.returncode == 2, done.stderr
    assert "session debt: unpushed work" in done.stderr
