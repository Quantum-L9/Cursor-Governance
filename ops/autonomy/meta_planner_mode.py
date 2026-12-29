#!/usr/bin/env python3
"""Meta-planner mode — opt-in, session-bound binding of the strategic-metacognition projections.

Binds the role projection of the admitted Quantum-L9/.github semantic role
strategic_plan_metacognitive_reasoner, l9.projection/strategic-metacognition@2 (v3.35.0,
ADR-032), with the meta_planner view's declared global profiles (strategic-value@1,
governance@1, evidence-provenance@1) and, read-only, the Plan Keeper context
strategic-planning-context@2 for the planning-episode schemas. A sibling of planner mode; its
output is advisory analysis for the Plan Keeper and never confers Strategic Authority.

Contract: governance/meta-planner-mode/MODE.yaml (`l9.cursor-governance.meta-planner-mode/v1`).
State: <workspace>/.l9/meta-planner-mode/session.json (`l9.meta-planner-mode-session/v1`).
Entrypoint: commands/meta-planner.md. The implementation is ops/autonomy/projection_mode.py.

Commands: on | off | status. Exit codes: 0 ACTIVE or OFF, 3 BLOCKED, 1 REJECTED or STALE.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from projection_mode import (  # noqa: E402
    ADMITTED,
    REPO,
    SESSION_ENVS,
    ContractError,
    ProjectionMode,
    resolve_session_id,
)

MODE = ProjectionMode("meta-planner")
MODE_CONTRACT = MODE.contract
STATE_REL = MODE.state_rel
load_contract = MODE.load_contract
evaluate = MODE.evaluate
request = MODE.request
release = MODE.release
state_path = MODE.state_path
main = MODE.main

__all__ = [
    "ADMITTED",
    "MODE",
    "MODE_CONTRACT",
    "REPO",
    "SESSION_ENVS",
    "STATE_REL",
    "ContractError",
    "evaluate",
    "load_contract",
    "main",
    "release",
    "request",
    "resolve_session_id",
    "state_path",
]

if __name__ == "__main__":
    sys.exit(main())


# Qualification run; removed before this merges (see #2410).
