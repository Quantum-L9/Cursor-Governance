"""PROTO-PERSIST item m: every audit verdict and every builder question is acted on.

Operator directive, verbatim, 2026-12-08: "Make this a permanent part of cto protocol — after
every audit verdict, act in the same turn, either sending me the PR to merge or passing the fix
back. No builder waits on a CTO answer."

The check-in tick (the RELAY-DUE tick of #1653) now names, detection only:

- ``VERDICT_UNACTED <pr> head <sha>`` for an audit verdict (PASS or FAIL) at a live head that is
  older than one check-in cadence with no CTO action after it. An action is a send recorded
  after the verdict was first seen, either naming the PR (``send record --pr``, for example
  ``--kind READY`` when the PR went to merge) or addressed to the PR's builder session
  (a REMEDIATE passing the fix back, an ANSWER or a DIRECTIVE).
- ``QUESTION_UNANSWERED <session>`` for a builder's CTO-QUESTION older than one cadence with no
  ANSWER, DIRECTIVE, REMEDIATE or ASSIGN to that session after it.
- ``READY_HEAD_MISMATCH`` when a ready-to-merge line names a head other than the live head, and
  ``READY_UNAUDITED`` when it names the live head but no AUDIT PASS is at that head
  (corollary 1: the audited head must equal the live head).

Every fixture is synthesised; the tick sends nothing.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "_cto_campaign_fixtures_m", Path(__file__).with_name("test_cto_campaign.py")
)
assert _spec and _spec.loader
_fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fx)
ws = _fx.ws
gh = _fx.gh
GH = _fx.GH

HEAD = _fx.SHA_A
OLD = _fx.SHA_B
BUILDER = "s"  # the pool session _open_campaign assigns PR 7 to
CADENCE = 10  # the fixture campaign's check-in cadence, in minutes
T0 = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)


def _z(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


def _reader(state: str, head: str = HEAD) -> Any:
    return lambda repo, pr, at: state if (pr, at) == (7, head) else "MISSING"


def _open_campaign(ws: Path, gh: Any) -> None:
    _fx._init(ws)
    gh.open(7)
    assert _fx._cli(ws, "pool", "set", "--agent", "a", "--session", BUILDER, "--pr", "7") == 0


def _sends(ws: Path, *sends: dict[str, Any]) -> None:
    path = cto_campaign.sends_path(ws)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"schema": cto_campaign.SENDS_SCHEMA, "sends": list(sends)}), encoding="utf-8"
    )


def _send(send_id: str, to: str, kind: str, at: datetime, pr: str | None = None) -> dict:
    entry = {"id": send_id, "to": to, "kind": kind, "sent_at_utc": _z(at), "acked": None}
    if pr is not None:
        entry["pr"] = pr
    return entry


def _events(*items: tuple[str, datetime, str]) -> dict[str, Any]:
    dump: dict[str, Any] = {}
    for session, at, text in items:
        dump.setdefault(session, {"data": []})["data"].append(
            {"created_at": _z(at), "data": {"assistant": {"text": text}}}
        )
    return dump


def _tick(ws: Path, at: datetime, reader: Any, **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("mode_path", ws / "MODE-without-the-key.yaml")
    return cto_campaign.tick(ws, audit_reader=reader, now=at, **kwargs)


# --- VERDICT_UNACTED ------------------------------------------------------------------------


@pytest.mark.parametrize("verdict", ["PASS", "FAIL"])
def test_a_verdict_older_than_one_checkin_with_no_action_is_unacted(
    ws: Path, gh: Any, verdict: str
) -> None:
    _open_campaign(ws, gh)
    first = _tick(ws, T0, _reader(verdict))
    assert first["verdict_unacted"] == []  # just seen: not yet one check-in old
    later = _tick(ws, T0 + timedelta(minutes=CADENCE), _reader(verdict))
    assert len(later["verdict_unacted"]) == 1
    line = later["verdict_unacted"][0]
    assert line.startswith(f"VERDICT_UNACTED {GH}#7 head {HEAD[:7]} verdict {verdict}")


def test_a_verdict_under_one_checkin_stays_quiet(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    _tick(ws, T0, _reader("PASS"))
    assert _tick(ws, T0 + timedelta(minutes=CADENCE - 1), _reader("PASS"))["verdict_unacted"] == []


def test_a_pass_sent_to_merge_after_the_verdict_is_acted(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    _tick(ws, T0, _reader("PASS"))
    _sends(ws, _send("R1", "master", "READY", T0 + timedelta(minutes=1), pr=f"{GH}#7"))
    assert _tick(ws, T0 + timedelta(minutes=CADENCE), _reader("PASS"))["verdict_unacted"] == []


def test_a_fail_passed_back_to_the_builder_after_the_verdict_is_acted(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    _tick(ws, T0, _reader("FAIL"))
    _sends(ws, _send("F1", BUILDER, "REMEDIATE", T0 + timedelta(minutes=1)))
    assert _tick(ws, T0 + timedelta(minutes=CADENCE), _reader("FAIL"))["verdict_unacted"] == []


def test_an_action_before_the_verdict_does_not_count(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    _tick(ws, T0, _reader("PASS"))
    _sends(ws, _send("R0", "master", "READY", T0 - timedelta(minutes=1), pr=f"{GH}#7"))
    assert len(_tick(ws, T0 + timedelta(minutes=CADENCE), _reader("PASS"))["verdict_unacted"]) == 1


def test_a_send_to_another_session_about_another_pr_does_not_count(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    _tick(ws, T0, _reader("PASS"))
    _sends(ws, _send("X1", "other", "ANSWER", T0 + timedelta(minutes=1), pr=f"{GH}#8"))
    assert len(_tick(ws, T0 + timedelta(minutes=CADENCE), _reader("PASS"))["verdict_unacted"]) == 1


def test_no_verdict_means_nothing_unacted(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    _tick(ws, T0, _reader("MISSING"))
    assert _tick(ws, T0 + timedelta(hours=2), _reader("MISSING"))["verdict_unacted"] == []


def test_record_send_carries_the_pr_and_the_ready_kind(ws: Path) -> None:
    _fx._init(ws)
    assert "READY" in cto_campaign.SEND_KINDS
    entry = cto_campaign.record_send(ws, send_id="R9", to="master", kind="READY", pr=f"{GH}#7")
    assert entry["pr"] == f"{GH}#7"
    assert (
        _fx._cli(ws, "send", "record", "--id", "R10", "--to", "m", "--kind", "READY", "--pr", "7")
        == 0
    )
    assert cto_campaign.load_sends(ws)["sends"][-1]["pr"] == "7"


# --- QUESTION_UNANSWERED --------------------------------------------------------------------


def test_a_builder_question_older_than_one_checkin_is_unanswered(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    events = _events((BUILDER, T0, "CTO-QUESTION: may L1 touch the schema?"))
    quiet = _tick(ws, T0 + timedelta(minutes=CADENCE - 1), _reader("MISSING"), events=events)
    assert quiet["question_unanswered"] == []
    loud = _tick(ws, T0 + timedelta(minutes=CADENCE), _reader("MISSING"), events=events)
    assert len(loud["question_unanswered"]) == 1
    assert loud["question_unanswered"][0].startswith(f"QUESTION_UNANSWERED {BUILDER} ")


def test_an_answered_builder_question_stays_quiet(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    _sends(ws, _send("A1", BUILDER, "ANSWER", T0 + timedelta(minutes=2)))
    events = _events((BUILDER, T0, "CTO-QUESTION: may L1 touch the schema?"))
    result = _tick(ws, T0 + timedelta(hours=1), _reader("MISSING"), events=events)
    assert result["question_unanswered"] == []


def test_a_question_from_a_session_outside_the_pool_is_not_a_builder_question(
    ws: Path, gh: Any
) -> None:
    _open_campaign(ws, gh)
    events = _events(("stranger", T0, "CTO-QUESTION: who are you?"))
    result = _tick(ws, T0 + timedelta(hours=1), _reader("MISSING"), events=events)
    assert result["question_unanswered"] == []


# --- corollary 1: the audited head equals the live head ------------------------------------


def test_a_ready_line_naming_a_stale_head_is_flagged(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    events = _events((BUILDER, T0, f"CTO-STATUS: ready-to-merge 7 {OLD}"))
    result = _tick(ws, T0, _reader("PASS", head=OLD), events=events)
    assert len(result["ready_head"]) == 1
    assert result["ready_head"][0].startswith(
        f"READY_HEAD_MISMATCH {GH}#7 ready at {OLD[:7]} live {HEAD[:7]}"
    )


def test_a_ready_line_at_the_live_head_without_audit_pass_is_flagged(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    events = _events((BUILDER, T0, f"CTO-STATUS: ready-to-merge 7 {HEAD}"))
    result = _tick(ws, T0, _reader("FAIL"), events=events)
    assert result["ready_head"] == [f"READY_UNAUDITED {GH}#7 head {HEAD[:7]} verdict FAIL"]


def test_a_ready_line_at_the_audited_live_head_stays_quiet(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    events = _events(
        (BUILDER, T0, f"CTO-STATUS: ready-to-merge 7 {OLD}"),
        (BUILDER, T0 + timedelta(minutes=5), f"CTO-STATUS: ready-to-merge {GH}#7 {HEAD[:8]}"),
    )
    result = _tick(ws, T0 + timedelta(minutes=6), _reader("PASS"), events=events)
    assert result["ready_head"] == []  # only the latest ready line per PR is judged


def test_cli_tick_prints_the_new_lines(ws: Path, gh: Any, capsys: Any, monkeypatch: Any) -> None:
    _open_campaign(ws, gh)
    events = ws / "events.json"
    events.write_text(
        json.dumps(_events((BUILDER, T0, f"CTO-STATUS: ready-to-merge 7 {OLD}"))),
        encoding="utf-8",
    )
    capsys.readouterr()
    assert _fx._cli(ws, "tick", "--events", str(events)) == 0
    assert "READY_HEAD_MISMATCH" in capsys.readouterr().out


# --- auditor finding on #1670: date the verdict, not the tick that saw it ---------------------


def test_without_an_audited_line_an_action_after_the_previous_tick_counts(
    ws: Path, gh: Any
) -> None:
    """No events dump: the verdict was posted after the last tick that did not see it."""
    _open_campaign(ws, gh)
    assert _tick(ws, T0, _reader("MISSING"))["verdict_unacted"] == []
    _sends(ws, _send("R1", "master", "READY", T0 + timedelta(minutes=2), pr=f"{GH}#7"))
    _tick(ws, T0 + timedelta(minutes=5), _reader("PASS"))  # first sees the verdict
    later = _tick(ws, T0 + timedelta(minutes=5 + CADENCE), _reader("PASS"))
    assert later["verdict_unacted"] == []


def test_an_action_before_the_previous_tick_still_does_not_count(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh)
    _sends(ws, _send("R0", "master", "READY", T0 - timedelta(minutes=1), pr=f"{GH}#7"))
    _tick(ws, T0, _reader("MISSING"))
    _tick(ws, T0 + timedelta(minutes=5), _reader("PASS"))
    later = _tick(ws, T0 + timedelta(minutes=5 + CADENCE), _reader("PASS"))
    assert len(later["verdict_unacted"]) == 1


def test_the_auditors_line_dates_the_verdict(ws: Path, gh: Any) -> None:
    """An action between the audited line and the first tick that saw the verdict counts,
    and one before the audited line does not."""
    _open_campaign(ws, gh)
    posted = T0 + timedelta(minutes=3)
    events = _events(("auditor", posted, f"CTO-STATUS: audited {GH}#7 {HEAD[:9]} FAIL"))
    _sends(ws, _send("F0", BUILDER, "REMEDIATE", posted - timedelta(minutes=1)))
    _tick(ws, T0 + timedelta(minutes=5), _reader("FAIL"), events=events)
    late = _tick(ws, T0 + timedelta(minutes=5 + CADENCE), _reader("FAIL"), events=events)
    assert len(late["verdict_unacted"]) == 1
    _sends(
        ws,
        _send("F0", BUILDER, "REMEDIATE", posted - timedelta(minutes=1)),
        _send("F1", BUILDER, "REMEDIATE", posted + timedelta(minutes=1)),
    )
    acted = _tick(ws, T0 + timedelta(minutes=6 + CADENCE), _reader("FAIL"), events=events)
    assert acted["verdict_unacted"] == []


def test_a_ready_send_without_its_pr_is_refused(ws: Path) -> None:
    _fx._init(ws)
    with pytest.raises(cto_campaign.CampaignError, match="names the PR"):
        cto_campaign.record_send(ws, send_id="R11", to="master", kind="READY")
