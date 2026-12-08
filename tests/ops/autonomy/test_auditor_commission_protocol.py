"""FR-M1 (master decision, campaign FACTORY-RELIABILITY-01): the MODE.yaml parent-event step.

CG#1708 adds the additive ``cto_mode.py launch-spec --commission-event`` flag and the auditor's
check of the parent's commissioning event. Without a protocol step no CTO passes the flag and
no auditor reads that event, so every launch would stay unattested in practice. These tests
pin the step in ``governance/cto-mode/MODE.yaml`` (append-only; spec:
docs/campaigns/ci-core-analyze-01/lanes/AUDITOR-ATTEST.md, "FR-M1 remediation").
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

CTO = "session_cto_commission_protocol"


def _protocol() -> dict[str, Any]:
    return cto_mode.load_contract()["operating_protocol"]


def _flat(text: str) -> str:
    return " ".join(str(text).split())


def test_every_cto_is_told_to_launch_its_auditor_with_its_commission_event() -> None:
    rule = _flat(_protocol()["invariants"]["auditor_commission_event"])
    assert "--commission-event" in rule
    assert "/lcto" in rule and "list_events" in rule
    assert "CTO-BLOCKER" in rule
    # Append-only: it names the launch line it supersedes instead of editing it.
    assert "supersedes" in rule and "one_auditor_per_cto" in rule
    # The closure scope of #1623 is stated where the rule lives.
    assert "commissioning half of #1623 only" in rule and "CA-Q7" in rule


def test_the_rendered_auditor_prompt_reads_the_parents_commission_event() -> None:
    prompt = _flat(projection_mode.render_auditor_prompt(cto_mode.load_contract(), CTO))
    step = prompt[prompt.index("COMMISSION CHECK") :]
    assert "get_event" in step and f"session_id={CTO}" in step
    assert 'session_role.py" launch-record --line' in step
    assert "event_uuid" in step and "CTO-BLOCKER" in step
    # The step comes after the role registration it depends on.
    assert prompt.index("FIRST ACTION, ROLE REGISTRATION") < prompt.index("COMMISSION CHECK")
    projection_mode.check_auditor_system_prompt(_protocol()["auditor_system_prompt"])
