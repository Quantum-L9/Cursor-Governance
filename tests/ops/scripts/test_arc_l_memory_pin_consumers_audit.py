"""Auditor test for ARC-L (PR #1562): every live memory-pin statement agrees.

ARC-L corrects the memory package pin fact (CANONICAL_LAW C7; rules 03 and 98)
to the bound version. Each other root-law statement that the checkout's
package "remains", "stays" or "still binds" an older version must be followed,
in the same file, by a structural correction that names the bound version.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
PIN = re.compile(r'"l9-graphite-memory==(\d+\.\d+\.\d+)"')
STALE = re.compile(
    r"(?:remains|stays|still binds)\s+(?:package\s+)?`?(?:l9-graphite-memory==)?(\d+\.\d+\.\d+)",
    re.IGNORECASE,
)
CORRECTION = re.compile(r"<!-- [A-Z_]*STRUCTURAL_CORRECTIONS_V1 -->")
LAW_FILES = [ROOT / "AGENTS.md", ROOT / "CANONICAL_LAW.md", *sorted((ROOT / "rules").glob("*.mdc"))]


def _bound_version() -> str:
    match = PIN.search((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert match, "pyproject.toml must pin l9-graphite-memory"
    return match.group(1)


@pytest.mark.parametrize("path", LAW_FILES, ids=lambda p: p.name)
def test_stale_pin_statements_are_corrected_later(path: Path) -> None:
    bound = _bound_version()
    text = path.read_text(encoding="utf-8")
    flat = re.sub(r"\s+", " ", text)
    stale = [m for m in STALE.finditer(flat) if m.group(1) != bound]
    if not stale:
        return
    last = max(m.end() for m in stale)
    tail = flat[last:]
    corrections = [c.end() for c in CORRECTION.finditer(tail)]
    assert corrections and f"l9-graphite-memory=={bound}" in tail[corrections[-1] - 60 :], (
        f"{path.name}: {[m.group(0) for m in stale]} with no later structural "
        f"correction naming l9-graphite-memory=={bound}"
    )
