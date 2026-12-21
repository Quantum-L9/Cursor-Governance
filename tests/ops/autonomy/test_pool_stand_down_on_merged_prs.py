"""A finished lane stands down on the evidence of its merged PRs (G27 friction, CC-39).

A lane whose spec lived only in its PR bodies was registered as a planned assignment
(``--brief-sha256``, CL8). Every one of its PRs merged, yet ``pool set --state stood-down``
was refused because the lane had no published pack spec, so State kept saying ``working``.
G27 guards launching work against an unpublished spec. Standing down launches nothing:

* it is admitted when every PR the entry holds is observed merged, and the merge commits
  are returned as the evidence. They are not stored: GitHub stays authoritative for the
  merges, and the pool entry schema, which State's catalog admits by digest, is unchanged;
* it is refused, naming each PR, while any PR is open, closed unmerged or unreadable, when
  a PR has no repository, or when the entry holds no PRs at all;
* launching a lane without a published spec is refused exactly as before.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"
BRIEF = hashlib.sha256(b"CTO ASSIGN SEC-FINDINGS-12-21").hexdigest()


@pytest.fixture
def ws(tmp_path: Path) -> Path:
    argv = ["--workspace", str(tmp_path), "init", "--campaign", "c1", "--cto-session", "cto"]
    assert cto_campaign.main([*argv, "--repo", GH]) == 0
    cto_campaign.pool_set(
        tmp_path,
        agent="a",
        session="session_a",
        lane="SEC-FINDINGS-12-21",
        state="working",
        prs=[11, 12, 13],
        repo=None,
        brief_sha256=BRIEF,
    )
    return tmp_path


def _observer(states: dict[int, str]) -> Any:
    def observe(repo: str, number: int) -> dict[str, Any]:
        assert repo == GH
        state = states[number]
        return {
            "state": state,
            "merge_commit": f"{number:040d}" if state == "merged" else "",
        }

    return observe


def _stand_down(ws: Path, states: dict[int, str]) -> dict[str, Any]:
    return cto_campaign.pool_set(
        ws,
        agent="a",
        session=None,
        lane=None,
        state="stood-down",
        prs=None,
        repo=None,
        observer=_observer(states),
    )


def test_a_finished_lane_stands_down_on_its_merged_prs(ws: Path) -> None:
    entry = _stand_down(ws, {11: "merged", 12: "merged", 13: "merged"})
    assert entry["state"] == "stood-down"
    assert "spec" not in entry
    assert [m["pr"] for m in entry["stood_down_on"]] == [f"{GH}#11", f"{GH}#12", f"{GH}#13"]
    assert entry["stood_down_on"][0]["merge_commit"] == f"{11:040d}"
    stored = next(e for e in cto_campaign.load_campaign(ws)["pool"] if e["agent"] == "a")
    assert stored["state"] == "stood-down" and "stood_down_on" not in stored
    assert stored["prs"] == [f"{GH}#11", f"{GH}#12", f"{GH}#13"]


@pytest.mark.parametrize(
    ("states", "named"),
    [
        ({11: "merged", 12: "open", 13: "merged"}, f"{GH}#12 is open, not merged"),
        ({11: "merged", 12: "merged", 13: "closed"}, f"{GH}#13 is closed, not merged"),
        ({11: "unknown", 12: "merged", 13: "merged"}, f"{GH}#11 is unknown, not merged"),
    ],
)
def test_an_unmerged_or_unreadable_pr_keeps_the_lane_up(
    ws: Path, states: dict[int, str], named: str
) -> None:
    with pytest.raises(cto_campaign.CampaignError, match="cannot stand down") as refused:
        _stand_down(ws, states)
    assert named in str(refused.value)
    stored = next(e for e in cto_campaign.load_campaign(ws)["pool"] if e["agent"] == "a")
    assert stored["state"] == "working" and "stood_down_on" not in stored


def test_no_prs_is_no_evidence(ws: Path) -> None:
    with pytest.raises(cto_campaign.CampaignError, match="no PRs to stand down on"):
        cto_campaign.pool_set(
            ws,
            agent="a",
            session=None,
            lane=None,
            state="stood-down",
            prs=[],
            repo=None,
            observer=_observer({}),
        )


def test_launching_without_a_published_spec_is_still_refused(ws: Path) -> None:
    with pytest.raises(cto_campaign.CampaignError, match="G27"):
        cto_campaign.pool_set(
            ws,
            agent="b",
            session="session_b",
            lane="OTHER",
            state="working",
            prs=None,
            repo=None,
        )
