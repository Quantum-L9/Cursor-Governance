"""Auditor test, lane D02-E (CG-ARC-01): the law that states the GitHub record states the change.

D02-E changes what counts as GitHub merge authorization
(`ops/autonomy/github_merge_authorization.py`). The authorization line now counts
only in an issue comment, a line in a review body is no longer evidence, and a
record GitHub marks `performed_via_github_app` is refused whoever the login is.

Two higher rungs still state the old record:

* `CANONICAL_LAW.md` §6.2.13, item 2: "or a review or issue comment by such a
  human whose body contains the exact line";
* `AGENTS.md` §3: "or a review or comment whose body contains the exact line".

Neither names the app-mediated refusal. Both files are additive_only, so the
reconciliation is an appended dated section. This test requires that such a
statement exists and comes after the superseded sentence.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
APP_FIELD = "performed_via_github_app"

SUPERSEDED = {
    "CANONICAL_LAW.md": "or a review or issue comment by such a",
    "AGENTS.md": "or a review or comment whose body contains the exact line",
}


@pytest.mark.parametrize("rel", sorted(SUPERSEDED))
def test_law_consumer_states_the_d02e_github_record(rel: str) -> None:
    text = (ROOT / rel).read_text(encoding="utf-8")
    old = text.find(SUPERSEDED[rel])
    amendment = text.rfind(APP_FIELD)
    assert amendment >= 0, (
        f"{rel} states the GitHub merge-authorization record but never names the "
        f"{APP_FIELD} refusal or the issue-comment-only line (D02-E)"
    )
    if old >= 0:
        assert amendment > old, (
            f"{rel}: the superseded review-body wording follows its only D02-E statement"
        )
