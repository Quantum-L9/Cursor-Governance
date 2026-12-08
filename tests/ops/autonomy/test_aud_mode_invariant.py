"""AUD-MODE: the CTO protocol states the AUD-PATCH-ROUTE (#1647) in MODE.yaml.

The route was documented in commands/lcto.md and its lane spec while MODE.yaml had another
writer (#1645). It is now an operating-protocol invariant of its own, beside the pinned
one_pr_per_lane sentence, and it names the same trust anchor the gate reads.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import cto_mode  # noqa: E402


def _invariant() -> str:
    return cto_mode.load_contract()["operating_protocol"]["invariants"]["auditor_patch_route"]


def test_the_route_is_an_operating_protocol_invariant() -> None:
    text = _invariant()
    for phrase in (
        "git format-patch",
        "git am",
        "auditors field",
        "docs/campaigns/<campaign>/cto-grants.json at origin/main",
        "never by the auditor itself",
        "test paths only",
        "new auditor baseline",
        "A builder never writes the auditor trailer itself",
        "enters HEAD's history",
    ):
        assert phrase in text, phrase


def test_the_invariant_names_the_anchor_the_gate_reads() -> None:
    assert gate.GRANTS_REF in _invariant()
    assert gate.CTO_GRANTS_FILE.format(campaign="<campaign>") in _invariant()


def test_lcto_and_mode_yaml_describe_the_same_route() -> None:
    lcto = " ".join((REPO / "commands" / "lcto.md").read_text(encoding="utf-8").split())
    assert "AUD-PATCH-ROUTE" in lcto and "cto-grants.json" in lcto
