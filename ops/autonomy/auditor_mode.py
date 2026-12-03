Auditor mode — opt-in, session-bound binding of the auditor execution and PR-audit projections.

Binds l9.projection/auditor-execution@1 (Quantum-L9/.github v3.46.0, ADR-043: the invariants,
contracts and authority model that govern an independent audit, including L9-AUDIT-001 and
l9.contract/independent-audit@1) through governance/authority-bindings/auditor-execution.yaml,
and l9.projection/pr-audit@1 through its existing binding
skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml. Each is judged by the
verifier its binding declares. It invokes no skill and grants no permission.

Contract: governance/auditor-mode/MODE.yaml (`l9.cursor-governance.auditor-mode/v1`).
State: <workspace>/.l9/auditor-mode/session.json (`l9.auditor-mode-session/v1`).
Entrypoint: commands/auditor.md. The implementation is ops/autonomy/projection_mode.py.

Commands: on | off | status. Exit codes: 0 ACTIVE or OFF, 3 BLOCKED, 1 REJECTED or STALE.
#!/usr/bin/env python3
"""Auditor mode — opt-in, session-bound binding of the auditor execution and PR-audit projections.

Binds l9.projection/coding-agent-execution@1 (execution invariants, contracts, authority
model) through its existing admitted binding,
governance/authority-bindings/coding-agent-execution.yaml, judged by the same classifier
SessionStart uses. It does not invoke or require the l9-coding-agent skill. The operating
plane is not selected here: SessionStart binds it in every session.

Contract: governance/coding-agent-mode/MODE.yaml (`l9.cursor-governance.coding-agent-mode/v1`).
State: <workspace>/.l9/coding-agent-mode/session.json (`l9.coding-agent-mode-session/v1`).
Entrypoint: commands/coding-agent.md. The implementation is ops/autonomy/projection_mode.py.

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

MODE = ProjectionMode("auditor")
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
