"""Independent audit of the scu-2026-12 P4 census (Quantum-L9/Cursor-Governance#1525).

Criterion (a) of the CTO brief: every hard-coded projection ref / binding / membership site in
Cursor-Governance is listed with file:line@sha and the evidence command used to find it. The
census subject is main 2ff6c4a, and its own reproduction command R4
(``^(PROFILE(_REF)?|...|BINDING_(REL|PATH|SCHEMA)|...|CODING_BINDING_SCHEMA) *=``) finds the
constants below at that sha, none of which the census names. Each pins a projection binding
schema or binding path:

* environment/program-execution/scripts/campaign_authority.py:54 ``CODING_BINDING_SCHEMA``.
  Lines 330-339 also run the binding's status reader with ``--format json`` and no
  ``--binding``. That is the F1 mechanism: the reader judges its hard-coded coding binding
  while campaign_authority reports the declared binding's profile_ref. The census nevertheless
  calls F1 "the only path found where an incompatible successor could be loaded without
  verification".
* tools/assurance/check_canonical_identity_projection.py:12 ``BINDING_PATH`` (identity
  projection binding).
* ops/autonomy/org_policy_binding.py:25 ``BINDING_REL`` (org-invariants projection binding).

These tests read only the census text, so they hold on any later base.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
CENSUS = REPO / "docs/campaigns/scu-2026-12/P4-census.md"


def _census() -> str:
    return CENSUS.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "site",
    [
        "environment/program-execution/scripts/campaign_authority.py",
        "tools/assurance/check_canonical_identity_projection.py",
        "ops/autonomy/org_policy_binding.py",
    ],
)
def test_census_lists_every_site_its_own_r4_command_finds(site: str) -> None:
    assert site in _census(), f"R4 at 2ff6c4a finds a binding constant in {site}; not listed"


def test_f1_covers_every_status_reader_call_without_binding() -> None:
    text = _census()
    f1 = re.search(r"^### F1\b.*?(?=^### F2\b)", text, re.M | re.S)
    assert f1, "census has no F1 section"
    assert "campaign_authority.py" in f1.group(0), (
        "campaign_authority.py runs the coding status reader without --binding (F1 mechanism)"
    )
