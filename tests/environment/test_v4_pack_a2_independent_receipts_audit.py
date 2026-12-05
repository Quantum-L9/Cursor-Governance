"""Auditor finding for lane V4-RECONCILE (CI-CONSTELLATION v4, amendment A2), PR #1519.

Committed by the independent auditor. The builder must not edit, move or delete
this file; bind the receipt in campaign.json instead.

D23 and the A2 rule: PASS_INDEPENDENT needs a receipt from a non-implementer,
bound to something GitHub can show (an audit/verdict comment URL or a workflow
run id). A merge SHA proves only that the change landed, and a session
transcript is not a receipt. tools/verify_campaign.py admits PASS_INDEPENDENT
when any receipt names a revision and ``independent`` is non-empty, so a case
whose only receipt is its merge passes the structural check.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = (
    ROOT
    / "docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/campaign.json"
)
BOUND_REPEAT = re.compile(
    r"https://github\.com/[^/\s]+/[^/\s]+/(pull|issues)/\d+#issuecomment-\d+"
    r"|\brun \d{8,}\b"
)


def test_pass_independent_cases_bind_the_independent_repeat() -> None:
    cases = json.loads(CAMPAIGN.read_text(encoding="utf-8"))["acceptance"]
    unbound = sorted(
        case["id"]
        for case in cases
        if case.get("status") == "PASS_INDEPENDENT"
        and not any(BOUND_REPEAT.search(str(r)) for r in case.get("receipts") or [])
    )
    assert unbound == [], (
        "PASS_INDEPENDENT without a GitHub-bound independent repeat (an audit or "
        f"verdict comment URL, or a workflow run id): {unbound}"
    )
