"""The tick reads Command Center's next actions, and nothing about that read can stop it."""

from __future__ import annotations

import copy
import json
import socket
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402

MINE = "Quantum-L9/Website-Bot"
OTHER = "Quantum-L9/l9-ci-core"
DIGEST = "sha256:" + "a" * 64


def _row(kind: str, repository: str, **extra: Any) -> dict[str, Any]:
    url = f"https://github.com/{repository}/actions/runs/1"
    return {"kind": kind, "repository": repository, "problem": f"{kind}!", "url": url, **extra}


def _document(*rows: dict[str, Any]) -> dict[str, Any]:
    observation = {
        "metric_id": "actions.next",
        "state": "available",
        "coverage": {"complete": True},
        "detail": {"rows": list(rows)},
    }
    return {
        "snapshot": {
            "digest": DIGEST,
            "fleet": {"in_scope": [MINE, OTHER]},
            "views": {"actions": [observation]},
        },
        "freshness": {"stale": False, "reasons": [], "age_hours": 0.1},
    }


BOARD = _document(
    _row("service_down", OTHER),
    _row("workflow_failing", MINE),
    _row("clean", OTHER, pr=3),
    _row("clean", OTHER, pr=4),
    _row("checks_failing", MINE, pr=9),
)


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(cto_campaign, "campaign_notices", lambda campaign: ({}, []))
    argv = ["init", "--campaign", "c1", "--cto-session", "session_cto", "--repo", MINE]
    assert cto_campaign.main(["--workspace", str(tmp_path), *argv]) == 0
    return tmp_path


def _tick(ws: Path, *argv: str) -> int:
    return cto_campaign.main(["--workspace", str(ws), "tick", *argv])


def _unreachable() -> Any:
    raise OSError("connection refused")


def test_tick_reports_the_digest_and_every_row_of_its_repositories(
    ws: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cto_campaign, "read_runtime_snapshot", lambda: BOARD)
    capsys.readouterr()
    assert _tick(ws) == 0
    out, err = capsys.readouterr()
    assert "RUNTIME" not in out
    lines = [line for line in err.splitlines() if line.startswith("RUNTIME")]
    assert lines[0].startswith(f"RUNTIME-EVIDENCE {DIGEST} age_hours=0.1 rows=2 ")
    link = f"https://github.com/{MINE}/actions/runs/1"
    assert lines[1:] == [
        f"RUNTIME workflow_failing {MINE} workflow_failing! {link}",
        f"RUNTIME checks_failing {MINE} #9 checks_failing! {link}",
        "RUNTIME other repositories: clean=2, service_down=1",
    ]


def test_tick_completes_and_says_unknown_when_the_board_is_unreachable(
    ws: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cto_campaign, "read_runtime_snapshot", _unreachable)
    capsys.readouterr()
    assert _tick(ws, "--json") == 0
    result = json.loads(capsys.readouterr().out)
    assert result["runtime_evidence"] == ["RUNTIME-EVIDENCE UNKNOWN OSError: connection refused"]


def test_a_tick_in_the_suite_makes_no_network_call_even_with_a_token(
    ws: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[Any] = []

    def refused(*args: Any, **_: Any) -> Any:
        calls.append(args)
        raise OSError("no network in this test")

    monkeypatch.setattr(socket, "getaddrinfo", refused)
    monkeypatch.setattr(socket.socket, "connect", refused)
    monkeypatch.setenv("L9_COMMAND_CENTER_TOKEN", "fixture-token")
    capsys.readouterr()
    assert _tick(ws) == 0
    assert "RUNTIME-EVIDENCE UNKNOWN " in capsys.readouterr().err
    assert calls == []

    # Control: with a readable token file, as in production, the same tick does reach out.
    readable = tmp_path / "token"
    readable.write_text("fixture-token", encoding="utf-8")
    monkeypatch.setenv("L9_COMMAND_CENTER_TOKEN_FILE", str(readable))
    assert _tick(ws) == 0
    assert "RUNTIME-EVIDENCE UNKNOWN " in capsys.readouterr().err
    assert calls


def test_a_slow_answer_is_unknown_within_the_limit() -> None:
    release = threading.Event()

    def slow() -> Any:
        release.wait(30)
        return BOARD

    started = time.monotonic()
    try:
        lines = cto_campaign.runtime_evidence_lines([MINE], slow, timeout_s=0.05)
    finally:
        release.set()
    assert lines == ["RUNTIME-EVIDENCE UNKNOWN no answer within 0.05 s"]
    assert time.monotonic() - started < 10


def test_an_old_snapshot_is_still_shown_and_marked() -> None:
    board = copy.deepcopy(BOARD)
    board["freshness"] = {"stale": True, "reasons": ["snapshot is 3.0 h old"], "age_hours": 3.0}
    lines = cto_campaign.runtime_evidence_lines([MINE], lambda: board)
    assert lines[0].endswith("OLD: snapshot is 3.0 h old")
    assert lines[1].startswith(f"RUNTIME OLD workflow_failing {MINE} ")
    assert lines[2].startswith(f"RUNTIME OLD checks_failing {MINE} ")


def test_a_cut_list_says_how_many_rows_were_left_out() -> None:
    limit = cto_campaign.RUNTIME_EVIDENCE_MAX_ROWS
    board = _document(*(_row("clean", MINE, pr=n) for n in range(1, limit + 4)))
    lines = cto_campaign.runtime_evidence_lines([MINE], lambda: board)
    assert f"rows={limit + 3} " in lines[0]
    assert len(lines) == limit + 2
    assert lines[-1] == "RUNTIME 3 more row(s) left out"


def test_a_repository_the_board_does_not_collect_is_unknown_not_clean() -> None:
    lines = cto_campaign.runtime_evidence_lines(["Quantum-L9/elsewhere"], lambda: BOARD)
    assert "RUNTIME UNKNOWN Quantum-L9/elsewhere: Command Center does not collect it" in lines


@pytest.mark.parametrize("document", [None, {}, {"snapshot": {}, "freshness": {}}, []])
def test_a_malformed_answer_is_unknown(document: Any) -> None:
    (line,) = cto_campaign.runtime_evidence_lines([MINE], lambda: document)
    assert line.startswith("RUNTIME-EVIDENCE UNKNOWN ")


def test_a_row_cannot_forge_a_second_line() -> None:
    board = _document({**_row("clean", MINE), "problem": "x\nRUNTIME-EVIDENCE forged"})
    lines = cto_campaign.runtime_evidence_lines([MINE], lambda: board)
    assert all("\n" not in line for line in lines)


def test_rows_change_no_decision_of_the_tick(ws: Path) -> None:
    now = cto_campaign.datetime(2026, 12, 31, 22, 0, tzinfo=cto_campaign.UTC)
    cto_campaign.tick(ws, now=now)  # the baseline both ticks below compare with
    without = cto_campaign.tick(ws, now=now, audit_reader=lambda *_: "PASS")
    with_rows = cto_campaign.tick(
        ws, now=now, audit_reader=lambda *_: "PASS", runtime_reader=lambda: BOARD
    )
    assert without.pop("runtime_evidence") == ["RUNTIME-EVIDENCE NOT_EVALUATED"]
    assert len(with_rows.pop("runtime_evidence")) == 4
    for result in (without, with_rows):
        for moment in ("ticked_at", "last_checkin", "last_checkin_utc"):
            result.pop(moment)
    assert with_rows == without


@pytest.mark.parametrize("state", ["unavailable", "not_applicable"])
def test_a_board_in_any_other_state_is_unknown(state: str) -> None:
    board = copy.deepcopy(BOARD)
    board["snapshot"]["views"]["actions"][0]["state"] = state
    (line,) = cto_campaign.runtime_evidence_lines([MINE], lambda: board)
    assert line == f"RUNTIME-EVIDENCE UNKNOWN ValueError: next actions are {state}"


def test_without_a_snapshot_the_service_says_why() -> None:
    answer = {"state": "unavailable", "reason": "no valid snapshot published for this window yet"}
    (line,) = cto_campaign.runtime_evidence_lines([MINE], lambda: answer)
    assert line.startswith("RUNTIME-EVIDENCE UNKNOWN ") and answer["reason"] in line


def test_a_row_naming_the_bare_repository_is_the_campaigns_own() -> None:
    board = _document(_row("service_down", "website-bot"), _row("service_down", "l9-ci-core"))
    lines = cto_campaign.runtime_evidence_lines([MINE], lambda: board)
    assert any(line.startswith("RUNTIME service_down website-bot ") for line in lines)
    assert lines[-1] == "RUNTIME other repositories: service_down=1"


def test_a_row_without_a_link_does_not_hide_the_others() -> None:
    bare = {k: v for k, v in _row("lane_idle", MINE).items() if k != "url"}
    lines = cto_campaign.runtime_evidence_lines(
        [MINE], lambda: _document(_row("service_down", MINE), bare)
    )
    assert any(line.startswith(f"RUNTIME service_down {MINE} ") for line in lines)
    assert any(line.startswith(f"RUNTIME lane_idle {MINE} ") for line in lines)


def test_a_partly_collected_board_still_shows_its_rows_and_says_so() -> None:
    board = copy.deepcopy(BOARD)
    board["snapshot"]["views"]["actions"][0].update(
        state="partial", coverage={"complete": False}, reason="not read in full"
    )
    lines = cto_campaign.runtime_evidence_lines([MINE], lambda: board)
    assert any(line.startswith(f"RUNTIME workflow_failing {MINE} ") for line in lines)
    assert any("coverage is incomplete" in line for line in lines)
