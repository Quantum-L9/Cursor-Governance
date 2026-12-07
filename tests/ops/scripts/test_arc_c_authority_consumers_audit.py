"""Auditor test for ARC-C (PR #1564): no consumer ranks CG law above org policy.

CF-05 places Quantum-L9/.github global semantics and org policy above every
rung of Cursor-Governance's chain (rules/01, CLAUDE.md, AGENTS.md O4,
CANONICAL_LAW.md ORG_AUTHORITY_ABOVE_CG_LAW_V1). A document that still draws
an authority chain with CANONICAL_LAW.md above the organization policy states
the inverse ordering.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
CHAIN_DOCS = [ROOT / "governance/POLICY_MODEL.md"]
ORG_MARKERS = ("Quantum-L9/.github", "ORG_INVARIANTS.yaml", "org policy")


def _chain_block(text: str) -> str:
    match = re.search(r"authority chain is:\s*```text\n(.*?)```", text, re.S | re.I)
    assert match, "authority-chain block not found"
    return match.group(1)


@pytest.mark.parametrize("path", CHAIN_DOCS, ids=lambda p: str(p.relative_to(ROOT)))
def test_org_policy_ranks_above_cg_law(path: Path) -> None:
    block = _chain_block(path.read_text(encoding="utf-8"))
    law = block.find("CANONICAL_LAW.md")
    org = min((i for i in (block.find(m) for m in ORG_MARKERS) if i >= 0), default=-1)
    assert org >= 0, f"{path.name}: authority chain names no org rung"
    assert law < 0 or org < law, (
        f"{path.name}: CANONICAL_LAW.md is drawn above the organization policy, "
        "inverting CF-05 (ORG_AUTHORITY_ABOVE_CG_LAW_V1)"
    )
