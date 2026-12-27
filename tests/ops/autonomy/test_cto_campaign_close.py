"""``cto_campaign.py close`` needs the combined proof and a settled campaign ledger.

Finished lanes are not an integrated campaign. Before this, ``close`` looked only at who owned
each open PR: a campaign closed with no integration receipt and with ledger work outstanding,
and a ledger nobody could read was not mentioned at all.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_state_backend as backend  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "_cto_campaign_fixtures_close", Path(__file__).with_name("test_cto_campaign.py")
)
assert _spec and _spec.loader
_fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fx)
ws = _fx.ws
gh = _fx.gh
GH, SHA_A, SHA_B, OTHER = _fx.GH, _fx.SHA_A, _fx.SHA_B, "Quantum-L9/l9-state"


def _merged(ws: Path, gh: Any, *prs: int) -> None:
    _fx._tracked(ws, *prs)
    for pr in prs:
        gh.open(pr)
        gh.pulls[pr]["state"] = "merged"


def _close(ws: Path, capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str]:
    capsys.readouterr()
    code = _fx._cli(ws, "close", *argv)
    closed = "closed" in cto_campaign.load_campaign(ws)
    assert closed is (code == 0), "a campaign is recorded closed exactly when close succeeds"
    return code, capsys.readouterr().err


def test_merged_prs_without_a_receipt_do_not_close(ws: Path, gh: Any, capsys: Any) -> None:
    _merged(ws, gh, 7, 8)
    code, err = _close(ws, capsys)
    assert code == 1
    assert f"{GH}: no usable campaign_close receipt for PR(s) 7, 8" in err


def test_a_receipt_naming_exactly_the_merged_heads_closes(ws: Path, gh: Any, capsys: Any) -> None:
    _merged(ws, gh, 7, 8)
    receipt = _fx._close_receipt(ws, {"7": SHA_A, "8": SHA_A})
    assert _close(ws, capsys, "--receipt", receipt)[0] == 0


@pytest.mark.parametrize(
    ("heads", "fields", "why"),
    [
        ({"7": SHA_A}, {}, "PR 8 is not in the receipt"),
        ({"7": SHA_A, "8": SHA_B}, {}, f"PR 8: receipt head {SHA_B} != {SHA_A}"),
        ({"7": SHA_A, "8": SHA_A, "9": SHA_A}, {}, "receipt includes PR 9"),
        ({"7": SHA_A, "8": SHA_A}, {"verdict": "fail"}, "verdict is fail"),
        ({"7": SHA_A, "8": SHA_A}, {"purpose": "diagnosis"}, "not campaign_close"),
        ({"7": SHA_A, "8": SHA_A}, {"purpose": "release_admission"}, "not campaign_close"),
        ({"7": SHA_A, "8": SHA_A}, {"campaign": "c2"}, "receipt is for campaign c2"),
        ({"7": SHA_A, "8": SHA_A}, {"repo": OTHER}, f"no merged PR of this campaign is in {OTHER}"),
        ({"7": SHA_A, "8": SHA_A}, {"tree_sha": "short"}, "tree_sha"),
    ],
)
def test_a_receipt_that_does_not_prove_the_campaign_is_refused(
    ws: Path, gh: Any, capsys: Any, heads: dict[str, str], fields: dict[str, Any], why: str
) -> None:
    _merged(ws, gh, 7, 8)
    code, err = _close(ws, capsys, "--receipt", _fx._close_receipt(ws, heads, **fields))
    assert code == 1
    assert why in err


@pytest.mark.parametrize("content", [None, "{not json", "[]"])
def test_an_unusable_receipt_file_is_refused(
    ws: Path, gh: Any, capsys: Any, content: str | None
) -> None:
    _merged(ws, gh, 7)
    if content is not None:
        (ws / "r.json").write_text(content, encoding="utf-8")
    code, err = _close(ws, capsys, "--receipt", "r.json")
    assert code == 1
    assert "receipt r.json" in err


def test_the_closing_trains_receipt_is_the_default(ws: Path, gh: Any, capsys: Any) -> None:
    _merged(ws, gh, 7)
    train = {
        "schema": cto_campaign.TRAIN_SCHEMA,
        "campaign": "c1",
        "repo": GH,
        "base": "origin/main",
        "prs": [{"number": 7}],
        "order": [7],
        "integration_receipt": _fx._close_receipt(ws, {"7": SHA_A}),
    }
    path = cto_campaign.default_train_path(ws)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(train), encoding="utf-8")
    assert _close(ws, capsys)[0] == 0


def test_a_handed_over_pr_may_be_in_the_receipt_only_at_its_live_head(
    ws: Path, gh: Any, capsys: Any
) -> None:
    _merged(ws, gh, 7, 8)
    gh.open(8, head=SHA_B)
    stale = _fx._close_receipt(ws, {"7": SHA_A, "8": SHA_A})
    code, err = _close(ws, capsys, "--owner", "8=s_next", "--receipt", stale)
    assert code == 1
    assert "PR 8: receipt head" in err
    live = _fx._close_receipt(ws, {"7": SHA_A, "8": SHA_B})
    assert _close(ws, capsys, "--owner", "8=s_next", "--receipt", live)[0] == 0


def test_every_repository_with_a_merged_pr_owes_its_own_receipt(
    ws: Path, gh: Any, capsys: Any
) -> None:
    _fx._init(ws, repos=(GH, OTHER))
    argv = ["pool", "set", "--agent", "a", "--session", "s", "--lane", "E"]
    argv += ["--spec", _fx.LANE_SPEC, "--pr", f"{GH}#7", "--pr", f"{OTHER}#8"]
    assert _fx._cli(ws, *argv) == 0
    for pr in (7, 8):
        gh.open(pr)
        gh.pulls[pr]["state"] = "merged"
    first = _fx._close_receipt(ws, {"7": SHA_A})
    code, err = _close(ws, capsys, "--receipt", first)
    assert code == 1
    assert f"{OTHER}: no usable campaign_close receipt for PR(s) 8" in err
    second = _fx._close_receipt(ws, {"8": SHA_A}, repo=OTHER)
    assert _close(ws, capsys, "--receipt", first, "--receipt", second)[0] == 0


def test_a_campaign_that_merged_nothing_owes_no_combined_proof(
    ws: Path, gh: Any, capsys: Any
) -> None:
    _fx._tracked(ws, 7)
    gh.open(7)
    gh.pulls[7]["state"] = "closed"
    assert _close(ws, capsys)[0] == 0


def test_an_open_ledger_item_blocks_the_close_until_it_is_settled(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    _fx._root_cto(ws, monkeypatch)
    cto_campaign.ledger_add(ws, kind="plan", request="ship it", source_quote="ship it")
    code, err = _close(ws, capsys)
    assert code == 1
    assert "campaign ledger item(s) still open: L-1 (recorded)" in err
    cto_campaign.ledger_set(ws, item_id="L-1", state="deferred", reason="founder: later")
    code, err = _close(ws, capsys)
    assert code == 1, "deferred is postponed work, not finished work"
    assert "L-1 (deferred)" in err
    cto_campaign.ledger_set(ws, item_id="L-1", state="canceled", reason="founder: drop it")
    assert _close(ws, capsys)[0] == 0


def test_an_unreadable_ledger_is_undetermined_not_empty(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    _fx._root_cto(ws, monkeypatch)
    cto_campaign.ledger_add(ws, kind="plan", request="ship it", source_quote="ship it")
    cto_campaign.ledger_path(ws).write_text("{broken", encoding="utf-8")
    code, err = _close(ws, capsys)
    assert code == 3
    assert "campaign ledger is unreadable (run `ledger recover`)" in err


@pytest.mark.parametrize("status", ["missing", "unknown", "uncommitted", "unavailable"])
def test_every_ledger_status_that_is_not_a_read_ledger_is_undetermined(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any, status: str
) -> None:
    _fx._tracked(ws)
    monkeypatch.setattr(cto_campaign, "campaign_ledger_status", lambda _ws: {"status": status})
    code, err = _close(ws, capsys)
    assert code == 3
    assert f"campaign ledger is {status}" in err


def test_state_unavailable_never_closes_a_campaign(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    def down(_tenant: str) -> Any:
        raise backend.StateUnavailable("Gate client not configured: GATE_URL")

    _fx._tracked(ws)
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", down)
    assert _close(ws, capsys)[0] != 0
