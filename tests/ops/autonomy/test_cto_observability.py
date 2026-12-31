"""CAMPAIGN-STATE-CONVERGENCE C6: what a fresh reader sees is not stale or ambiguous.

Dogfood findings this proves fixed (memory d82282ec, 8e74aacf):

* a decision a later one replaced (FO-10 after FO-11, asked without --supersedes) still read
  as answered; ``decide supersede`` marks it, the tick lists it, and it reaches State;
* pool PR lists were bare numbers; a PR is now stored as owner/name#n whenever its
  repository is known, and every reader (tick, lane graph, State lane aggregate, memory
  snapshot) reads that form and the older bare form alike;
* CTO tooling ran from a governance clone behind origin/main and nothing said so.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_memory_snapshot  # noqa: E402
import cto_state_backend as backend  # noqa: E402
import lane_graph  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"


def _load(name: str, alias: str) -> Any:
    spec = importlib.util.spec_from_file_location(alias, Path(__file__).with_name(name))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_fx = _load("test_cto_campaign.py", "_c6_campaign_fixtures")
ws = _fx.ws
gh = _fx.gh


def _ask(ws: Path, did: str, *extra: str) -> None:
    argv = ["decide", "ask", "--question", f"{did}?", "--id", did, "--option", "A:yes"]
    assert _fx._cli(ws, *argv, *extra) == 0
    assert _fx._cli(ws, "decide", "answer", "--id", did, "--answer", "A") == 0


def test_a_replaced_decision_is_marked_superseded_after_the_fact(ws: Path, gh: Any) -> None:
    _fx._init(ws)
    _ask(ws, "FO-10")
    _ask(ws, "FO-11")  # the replacement, asked without --supersedes (the dogfood case)
    states = {d["id"]: d["state"] for d in cto_campaign.load_decisions(ws)["decisions"]}
    assert states == {"FO-10": "answered", "FO-11": "answered"}

    argv = ["decide", "supersede", "--id", "FO-10", "--by", "FO-11", "--reason", "founder FO-11"]
    assert _fx._cli(ws, *argv) == 0
    by_id = {d["id"]: d for d in cto_campaign.load_decisions(ws)["decisions"]}
    assert by_id["FO-10"]["state"] == "superseded"
    assert by_id["FO-10"]["superseded_by"] == "FO-11"
    assert "superseded by FO-11: founder FO-11" in by_id["FO-10"]["note"]
    assert by_id["FO-11"]["supersedes"] == "FO-10"
    assert cto_campaign.tick(ws)["superseded"] == [
        "SUPERSEDED FO-10 by FO-11 (no longer authorises work)"
    ]
    # Twice is refused: a superseded decision is not superseded again.
    assert _fx._cli(ws, *argv) == 1


def test_a_supersession_reaches_the_state_campaign_record(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = _load("test_cto_state_backend.py", "_c6_double").PublishedContractState()
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    _fx._init(ws)
    _ask(ws, "FO-10")
    _ask(ws, "FO-11")
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda _tenant: state)
    argv = ["decide", "supersede", "--id", "FO-10", "--by", "FO-11", "--reason", "FO-11 replaces"]
    assert _fx._cli(ws, *argv) == 0
    record = state.objects[(backend.campaign_scope("c1"), "campaign")][-1]["payload"]
    by_id = {d["id"]: d for d in record["decisions_record"]["decisions"]}
    assert by_id["FO-10"]["state"] == "superseded" and by_id["FO-11"]["supersedes"] == "FO-10"


@pytest.mark.parametrize(
    ("first", "by", "message"),
    [("FO-10", "FO-10", "itself"), ("FO-10", "FO-99", "no decision FO-99")],
)
def test_supersede_refuses_a_bad_link(ws: Path, gh: Any, first: str, by: str, message: str) -> None:
    _fx._init(ws)
    _ask(ws, "FO-10")
    with pytest.raises(cto_campaign.CampaignError, match=message):
        cto_campaign.decide_supersede(ws, decision_id=first, by=by, reason="r")


def test_a_pool_pr_is_stored_with_its_repository_and_every_reader_reads_it(
    ws: Path, gh: Any
) -> None:
    _fx._init(ws)
    argv = ["pool", "set", "--agent", "a", "--session", "session_a", "--lane", "A1"]
    assert _fx._cli(ws, *argv, "--spec", _fx.LANE_SPEC, "--state", "working", "--pr", "7") == 0
    campaign = cto_campaign.load_campaign(ws)
    assert campaign["pool"][0]["prs"] == [f"{GH}#7"]
    gh.open(7)
    gh.pulls[7].update(state="merged", merge_commit="c" * 40)
    observations = cto_campaign.tick(ws)["observations"]
    assert set(observations) == {f"{GH}#7"}

    lanes = lane_graph.parse_matrix("| Lane | Depends on |\n|---|---|\n| A1 | none |\n")
    graph = lane_graph.build(lanes, pool=campaign["pool"], observations=observations, repo=None)
    assert graph["lanes"][0]["state"] == "integrated" and graph["lanes"][0]["prs"] == [7]

    aggregate = backend.lane_aggregates(campaign, observations)["A1"]
    assert aggregate["prs"] == [
        {"number": 7, "state": "merged", "head": observations[f"{GH}#7"]["head"]}
    ]
    assert cto_memory_snapshot._pr_key(GH, f"{GH}#7") == f"{GH}#7"
    assert cto_memory_snapshot._pr_key(GH, 7) == f"{GH}#7"


def test_an_older_bare_number_is_still_read(ws: Path, gh: Any) -> None:
    pool = [{"agent": "a", "session": "s", "lane": "A1", "state": "working", "prs": [7]}]
    lanes = lane_graph.parse_matrix("| Lane | Depends on |\n|---|---|\n| A1 | none |\n")
    graph = lane_graph.build(lanes, pool=pool, observations={f"{GH}#7": {"state": "open"}}, repo=GH)
    assert graph["lanes"][0]["stage"] == "implemented"


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def test_a_governance_clone_behind_its_origin_main_is_named(tmp_path: Path) -> None:
    origin, clone = tmp_path / "origin", tmp_path / "clone"
    _git(tmp_path, "init", "-q", "-b", "main", str(origin))
    for root in (origin,):
        _git(root, "config", "user.email", "f@example.invalid")
        _git(root, "config", "user.name", "f")
        _git(root, "commit", "-q", "--allow-empty", "-m", "one")
    _git(tmp_path, "clone", "-q", str(origin), str(clone))
    assert cto_campaign.governance_clone_lines(clone) == []
    _git(origin, "commit", "-q", "--allow-empty", "-m", "two")
    _git(clone, "fetch", "-q", "origin")
    (line,) = cto_campaign.governance_clone_lines(clone)
    assert line.startswith(f"GOVERNANCE_CLONE_BEHIND {clone} is 1 commit(s) behind")
    # Unknown (no origin/main) is silent, never reported as current or behind.
    assert cto_campaign.governance_clone_lines(tmp_path / "missing") == []


# ---------------------------------------------------------------- CC-14

_ledger_fx = _load("test_cto_campaign_ledger.py", "_c6_ledger_fixtures")


def _owner_lines(ws: Path, monkeypatch: pytest.MonkeyPatch, tree: dict[str, Any]) -> list[str]:
    import cto_mode

    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "session_cto")
    cto_mode.request(ws, session_id="session_cto")
    _fx._init(ws)
    cto_campaign.ledger_add(ws, kind="request", request="lane", source_quote="go")
    cto_campaign.ledger_dispatch(
        ws, item_id="L-1", to="session_child", send_id="M-1", kind="ASSIGN"
    )
    result = cto_campaign.tick(ws, tree=tree)
    return [line for line in result["sweep_lines"] if line.startswith("LEDGER-OWNER")]


def test_an_owner_absent_from_the_dump_is_unverified_not_gone(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CC-14: a live cloud child missing from the local session dump is not gone."""
    tree = {"data": [{"id": "session_cto", "parent_session_id": "", "status": "idle"}]}
    assert _owner_lines(ws, monkeypatch, tree) == [
        "LEDGER-OWNER-UNVERIFIED L-1 session_child: not in the session dump; "
        "confirm with get_session session_child"
    ]


def test_an_owner_the_dump_shows_ended_is_gone(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = {
        "data": [
            {"id": "session_cto", "parent_session_id": "", "status": "idle"},
            {"id": "session_child", "parent_session_id": "session_cto", "status": "archived"},
        ]
    }
    assert _owner_lines(ws, monkeypatch, tree) == ["LEDGER-OWNER-GONE L-1 session_child (archived)"]


def test_the_audit_relay_is_inert_while_the_auditor_hold_stands(
    tmp_path: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CC-14 / FO-8: the hold suppresses AWAITING_AUDIT and RELAY-DUE like `auditor none`;
    the heads stay unaudited (the master audits) and nothing pages a missing auditor."""
    import session_role

    ws = tmp_path / "ws"
    ws.mkdir()
    fx = _ledger_fx
    fx._campaign_with(ws, gh)
    idle = {"data": [{"id": fx.AUDITOR, "status": "idle", "status_bucket": "completed"}]}
    fx._tick(ws, at=fx.T0, children=idle)
    before = fx._tick(ws, at=fx.T0 + timedelta(hours=1), children=idle)
    assert before["awaiting_audit"] and before["relay_due"]  # reproduction
    monkeypatch.setattr(session_role, "auditor_hold_active", lambda: True, raising=False)
    after = fx._tick(ws, at=fx.T0 + timedelta(hours=2), children=idle)
    assert after["awaiting_audit"] == [] and after["relay_due"] == []
    assert after["audit_by"] == "master"
    assert any("AUDITOR HOLD" in line for line in after["liveness"])
    assert after["pending_audit"]  # still unaudited: the master audits them
    monkeypatch.setattr(session_role, "auditor_hold_active", lambda: False, raising=False)
    again = fx._tick(ws, at=fx.T0 + timedelta(hours=3), children=idle)
    assert again["awaiting_audit"]  # hold lifted: the relay pages again


# --- two auditors: a pull request keeps the one that audited it (lane AUD-RELAY) ---------------
# test_cto_relay_due.py holds an auditor's test, so a builder adds nothing there; these read
# its fixtures.

_relay = _load("test_cto_relay_due.py", "_aud_relay_fixtures")
HEAD, AUDITOR, T0 = _relay.HEAD, _relay.AUDITOR, _relay.T0
FIRST, SECOND, THIRD = "session_auditorA", "session_auditorB", "session_auditorC"
LATER = T0 + timedelta(minutes=_relay.CADENCE + 1)
BUSY = {"status": "RUNNING", "bucket": "WORKING"}


def _host_row(session: str, status: str = "IDLE", bucket: str = "COMPLETED") -> dict[str, Any]:
    """One auditor as the host's list_sessions spells it."""
    return {
        "id": session,
        "session_status": f"SESSION_STATUS_{status}",
        "status_bucket": f"SESSION_STATUS_BUCKET_{bucket}",
        "connection_status": "connected",
        "tags": ["role:auditor"],
    }


def _relay_tick(ws: Path, gh: Any, prs: tuple[int, ...], rows: list[dict], **earlier: Any) -> dict:
    """The tick at which ``prs`` have waited past the threshold; ``pr7=[...]`` names who
    audited #7 before (None: could not be read)."""
    _relay._open_campaign(ws, gh, *prs)
    known = {int(name[2:]): value for name, value in earlier.items()}
    kwargs = {
        "children": {"data": rows},
        "auditors": [],
        "earlier_auditors": lambda repo, pr: known.get(pr, []),
    }
    assert _relay._tick(ws, at=T0, **kwargs)["relay_due"] == []
    return _relay._tick(ws, at=LATER, **kwargs)


def _due_to(result: dict[str, Any]) -> dict[int, str]:
    return {int(e["pr"].rpartition("#")[2]): e["auditor"] for e in result["relay_due_entries"]}


def test_a_pull_request_returns_to_the_auditor_that_audited_it(ws: Path, gh: Any) -> None:
    result = _relay_tick(ws, gh, (7,), [_host_row(FIRST), _host_row(SECOND)], pr7=[SECOND])
    assert _due_to(result) == {7: SECOND}
    (line,) = result["relay_due"]
    assert f"auditor {SECOND} waited 11m" in line and f"re-send CTO AUDIT 7 {HEAD}" in line
    assert FIRST not in line


def test_a_busy_earlier_auditor_is_said_and_nobody_else_is_named(ws: Path, gh: Any) -> None:
    rows = [_host_row(FIRST), _host_row(SECOND, **BUSY)]
    result = _relay_tick(ws, gh, (7,), rows, pr7=[SECOND])
    (line,) = result["relay_due"]
    assert f"auditor {SECOND} " in line and "is busy" in line
    assert FIRST not in line and "re-send" not in line
    assert result["relay_due_entries"][0]["auditor_state"] == "busy"


@pytest.mark.parametrize(
    ("row", "why"),
    [
        (_host_row(SECOND, bucket="FAILED"), "has failed"),
        ({**_host_row(SECOND), "connection_status": "disconnected"}, "has failed"),
        (_host_row(SECOND, status="ARCHIVED"), "is archived"),
        (None, "is not in the --children dump"),
    ],
    ids=["failed", "disconnected", "archived", "unlisted"],
)
def test_a_gone_earlier_auditor_is_said_and_replaced(
    ws: Path, gh: Any, row: dict | None, why: str
) -> None:
    rows = [_host_row(FIRST), *([row] if row else [])]
    result = _relay_tick(ws, gh, (7,), rows, pr7=[SECOND])
    assert _due_to(result) == {7: FIRST}
    (line,) = result["relay_due"]
    assert f"replaces {SECOND}, which audited it before and {why}" in line
    assert f"re-send CTO AUDIT 7 {HEAD}" in line


def test_a_gone_earlier_auditor_is_said_when_nobody_is_idle(ws: Path, gh: Any) -> None:
    rows = [_host_row(FIRST, **BUSY), _host_row(SECOND, status="ARCHIVED")]
    result = _relay_tick(ws, gh, (7,), rows, pr7=[SECOND])
    (line,) = result["relay_due"]
    assert f"auditor {SECOND} " in line and "is archived and no other auditor is idle" in line
    assert FIRST not in line


def test_a_replacement_keeps_the_pull_request_after_its_own_verdict(ws: Path, gh: Any) -> None:
    rows = [_host_row(FIRST), _host_row(THIRD), _host_row(SECOND, status="ARCHIVED")]
    result = _relay_tick(ws, gh, (7,), rows, pr7=[SECOND, THIRD])
    assert _due_to(result) == {7: THIRD}
    assert "replaces" not in result["relay_due"][0]


def test_new_pull_requests_are_spread_over_the_idle_auditors(ws: Path, gh: Any) -> None:
    result = _relay_tick(ws, gh, (7, 8, 9), [_host_row(FIRST), _host_row(SECOND)])
    assert _due_to(result) == {7: FIRST, 8: SECOND, 9: FIRST}


def test_a_new_pull_request_avoids_the_auditor_that_gets_a_returning_one(ws: Path, gh: Any) -> None:
    result = _relay_tick(ws, gh, (7, 8), [_host_row(FIRST), _host_row(SECOND)], pr8=[FIRST])
    assert _due_to(result) == {7: SECOND, 8: FIRST}


def test_a_new_pull_request_goes_only_to_an_idle_auditor(ws: Path, gh: Any) -> None:
    result = _relay_tick(ws, gh, (7, 8), [_host_row(FIRST, **BUSY), _host_row(SECOND)])
    assert _due_to(result) == {7: SECOND, 8: SECOND}


def _assert_unknown(result: dict[str, Any], why: str) -> None:
    """The line and the entry give the reason and name no session."""
    (line,), (entry,) = result["relay_due"], result["relay_due_entries"]
    assert line.startswith("RELAY-DUE-UNKNOWN ") and why in line and why in entry["reason"]
    assert entry["auditor"] is None and entry["auditor_state"] == "unknown"
    assert "session_" not in line + json.dumps(entry) and "re-send" not in line


def test_an_unread_history_is_said_not_taken_for_a_new_pull_request(ws: Path, gh: Any) -> None:
    result = _relay_tick(ws, gh, (7,), [_host_row(FIRST), _host_row(SECOND)], pr7=None)
    _assert_unknown(result, "who audited it before could not be read")


@pytest.mark.parametrize("known", [[SECOND], [SECOND, FIRST], None], ids=["one", "then", "unread"])
@pytest.mark.parametrize("more", [{"has_more": True}, {"next_page": "p2"}, {"cursor": "c"}])
def test_a_list_with_more_pages_shows_nobody_gone(
    ws: Path, gh: Any, known: list[str] | None, more: dict
) -> None:
    """The only auditor on this page is not taken for the only one there is."""
    _relay._seed(ws, gh)
    result = _relay._tick(
        ws,
        at=LATER,
        children={"ccr": {"data": [_host_row(FIRST)], **more}},
        auditors=[],
        earlier_auditors=lambda repo, pr: known,
    )
    _assert_unknown(result, "could not be read" if known is None else "not the whole list")


@pytest.mark.parametrize("known", [None, [FIRST]], ids=["unread", "its own"])
@pytest.mark.parametrize("live", [{}, BUSY], ids=["idle", "busy"])
def test_an_archived_auditor_in_the_list_is_not_a_second_one(
    ws: Path, gh: Any, known: list[str] | None, live: dict
) -> None:
    rows = [_host_row(FIRST, **live), _host_row(SECOND, status="ARCHIVED")]
    result = _relay_tick(ws, gh, (7,), rows, pr7=known)
    assert _due_to(result) == ({} if live else {7: FIRST})
    assert all(line.endswith(f"re-send CTO AUDIT 7 {HEAD}") for line in result["relay_due"])


@pytest.mark.parametrize("live", [{}, BUSY], ids=["idle", "busy"])
def test_a_verdict_that_names_another_kind_of_session_is_not_followed(
    ws: Path, gh: Any, live: dict
) -> None:
    """An ``Auditor:`` line is text in a comment: a listed builder is never sent an audit."""
    builder = {**_host_row("session_builder", **live), "tags": []}
    rows = [_host_row(FIRST), _host_row(SECOND), builder]
    result = _relay_tick(
        ws, gh, (7, 8), rows, pr7=["session_builder"], pr8=["session_builder", FIRST]
    )
    assert _due_to(result) == {7: SECOND, 8: FIRST}
    assert "session_builder" not in "".join(result["relay_due"])


@pytest.mark.parametrize("known", [None, [], [AUDITOR]], ids=["unread", "none", "its own"])
@pytest.mark.parametrize(
    "row",
    [{}, {"status": "running", "bucket": "working"}, {"bucket": "failed"}],
    ids=["idle", "busy", "failed"],
)
def test_with_one_auditor_an_earlier_verdict_changes_nothing(
    ws: Path, gh: Any, known: list[str] | None, row: dict
) -> None:
    _relay._seed(ws, gh)
    children = _relay._children(**row)
    before = _relay._tick(ws, at=LATER, children=children)
    after = _relay._tick(ws, at=LATER, children=children, earlier_auditors=lambda repo, pr: known)
    for key in ("relay_due", "relay_due_entries"):
        assert after[key] == before[key]
    assert bool(before["relay_due"]) is (row == {})


def test_who_audited_before_comes_from_the_read_the_tick_already_makes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Any head and either verdict counts, oldest first; other text and other PRs do not."""
    import audit_verdict

    old = "b" * 40

    def comment(number: int, body: str) -> dict[str, Any]:
        return {"id": number, "created_at": f"2030-01-01T00:0{number}:00Z", "body": body}

    comments = [
        comment(5, f"AUDIT PASS {GH}#7@{old}\n\nAuditor: {FIRST}\n"),
        comment(1, f"AUDIT FAIL {GH.upper()}#7@{'c' * 40}\n\nAuditor: {SECOND}\n"),
        comment(2, f"AUDIT PASS {GH}#8@{old}\n\nAuditor: session_otherpr\n"),
        comment(3, f"see AUDIT PASS {GH}#7@{old}\nAuditor: session_quoted\n"),
        comment(4, f"AUDIT PASS {GH}#7@{old}\n\nno auditor line\n"),
    ]
    reads: list[int] = []

    def issue_comments(self: Any, repo: str, pr: int) -> list[dict[str, Any]]:
        reads.append(pr)
        if pr == 9:
            raise RuntimeError("unreadable")
        return comments

    monkeypatch.setattr(audit_verdict.GhRestClient, "pull_head", lambda self, repo, pr: HEAD)
    monkeypatch.setattr(audit_verdict.GhRestClient, "issue_comments", issue_comments)
    state, earlier = cto_campaign.verdict_reader()
    assert earlier(GH, 7) is None  # nothing was read yet: unknown, not "no verdict"
    assert state(GH, 7, HEAD) == "MISSING"
    assert earlier(GH, 7) == [SECOND, FIRST]
    assert state(GH, 9, HEAD) == "UNREADABLE" and earlier(GH, 9) is None
    assert reads == [7, 9], "one comment read per head, none for the earlier auditor"


def test_the_tick_command_names_the_earlier_auditor(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    _relay._open_campaign(ws, gh, 7)
    monkeypatch.setattr(
        cto_campaign, "verdict_reader", lambda: (_relay._reader({}), lambda repo, pr: [SECOND])
    )
    monkeypatch.setattr(cto_campaign, "relay_due_threshold_min", lambda *a, **k: 0)
    children = ws / "children.json"
    children.write_text(json.dumps({"data": [_host_row(FIRST), _host_row(SECOND)]}), "utf-8")
    capsys.readouterr()
    assert _fx._cli(ws, "tick", "--json", "--children", str(children)) == 0
    assert _due_to(json.loads(capsys.readouterr().out)) == {7: SECOND}
