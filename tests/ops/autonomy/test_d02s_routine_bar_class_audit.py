"""Auditor test, lane D02-S (CG-ARC-01 D-02 R1): the routine bar's enforcers are sensitive.

Scoped mode makes a PR that touches no governance class routine, so it merges
with no human through `stack_safe_merge.py`. The routine bar is an audit PASS
plus green required CI at the head. `merge_precondition` enforces that bar
through `merge_policy.evaluate`, which reads the verdict through
`audit_verdict`. `ops/autonomy/surface_profile.yaml` is the standing authority
that declares who may merge.

None of these is in `governance_classes`. A PR that changes only
`merge_policy.py` or `audit_verdict.py` is classed routine, so it could weaken
the bar it is judged by, and merge with no human under that weakened bar. Those
files are validators in L9-ORG-007's sense: they decide whether a merge is
admissible, exactly like `merge_gate.py` and `stack_safe_merge.py`, which the
map does list. `surface_profile.yaml` is canonical policy, rung 2 of this
repository's chain. `merge-policy.json` sets the policy mode the merge tools
read, so it is bypass configuration.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
if str(AUTONOMY) not in sys.path:
    sys.path.append(str(AUTONOMY))

import merge_authority_switch as switch  # noqa: E402

ROUTINE_BAR_SURFACES = [
    "ops/autonomy/merge_policy.py",
    "ops/autonomy/audit_verdict.py",
    "ops/config/merge-policy.json",
    "ops/autonomy/surface_profile.yaml",
]


@pytest.fixture
def scoped_switch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.delenv(switch.ENV_OVERRIDE, raising=False)
    payload = json.loads(switch.SWITCH_FILE.read_text(encoding="utf-8"))
    payload["enforcement"] = switch.SCOPED
    path = tmp_path / "merge-authority.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.mark.parametrize("changed", ROUTINE_BAR_SURFACES)
def test_a_pr_changing_the_routine_bar_needs_a_human(scoped_switch: Path, changed: str) -> None:
    assert (REPO / changed).is_file(), changed
    decision = switch.human_required(
        "Quantum-L9/Cursor-Governance",
        1,
        path=scoped_switch,
        files_reader=lambda _repo, _pr: [changed],
    )
    assert decision.human_required, f"{changed} is classed routine: {decision.reason}"


def test_a_docs_only_pr_stays_routine(scoped_switch: Path) -> None:
    decision = switch.human_required(
        "Quantum-L9/Cursor-Governance",
        1,
        path=scoped_switch,
        files_reader=lambda _repo, _pr: ["docs/README.md"],
    )
    assert not decision.human_required, decision.reason
