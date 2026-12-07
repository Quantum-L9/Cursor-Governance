"""Auditor test, lane AUTH-ORDER-HOOK (CG-ARC-01): the generated root docs rank org law first.

Spec acceptance 1 and 3 (docs/campaigns/CG-ARC-01/lanes/AUTH-ORDER-HOOK.md): every
emitter of the authority chain names rung 0, `Quantum-L9/.github` org global semantics
and org policy, before `CANONICAL_LAW.md`. The census lists E1-E7 and R1-R3, and the
sweep reads `.md`/`.sh` surfaces for a `>`/`→` chain.

`skills/l9-update-agent-docs/scripts/doc_root.py` is an emitter the census does not
list and the sweep cannot see. It is a Python generator, and it writes the chain as a
numbered list. `render_claude` and `render_agents` compile the `CLAUDE.md` and
`AGENTS.md` a repository receives when it has none. Both rank `CANONICAL_LAW.md` as
rung 1 and mention the org tree only afterwards, as "cite only". That is the pre-CF-05
order this lane removes from every other emitter.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills" / "l9-update-agent-docs" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.append(str(SCRIPTS))

import doc_root  # noqa: E402

RUNG_0 = "Quantum-L9/.github"
LAW = "CANONICAL_LAW.md"


def _section(text: str, heading: str) -> str:
    start = text.index(heading)
    end = text.find("\n## ", start + len(heading))
    return text[start:] if end < 0 else text[start:end]


@pytest.mark.parametrize(
    ("render", "heading"),
    [
        (lambda root: doc_root.render_claude(root, {}), "## Authority chain"),
        (lambda root: doc_root.render_agents(root, {}), "## Authority"),
    ],
    ids=["render_claude", "render_agents"],
)
def test_generated_authority_chain_ranks_rung_0_before_canonical_law(
    tmp_path: Path, render, heading: str
) -> None:
    (tmp_path / LAW).write_text("# law\n", encoding="utf-8")
    section = _section(render(tmp_path), heading)
    assert LAW in section, f"{heading} no longer names {LAW}"
    org = section.find(RUNG_0)
    assert org >= 0, f"{heading} names {LAW} without rung 0 ({RUNG_0})"
    assert org < section.find(LAW), (
        f"{heading} ranks {LAW} above rung 0 ({RUNG_0}): {section!r}"
    )
