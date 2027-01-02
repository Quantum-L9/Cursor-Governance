"""REGISTRY-STATE: campaign records live in State; an issue gets a copy in a private repository.

The rules are numbered in ``docs/campaigns/12-31-26/autonomy/lanes/REGISTRY-STATE.md``. GitHub is
the in-memory registry of ``test_cto_claims.py``, one per repository, and State the double of
``test_cto_state_backend.py``. Nothing leaves the process.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest


def _load(name: str) -> Any:
    alias = f"_registry_state_{name}"
    spec = importlib.util.spec_from_file_location(alias, Path(__file__).with_name(f"{name}.py"))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    spec.loader.exec_module(module)
    return module


_drop = _load("test_cto_repo_drop")
_ledger = _load("test_cto_campaign_ledger")
_gates = _load("test_pr_g_gate_change")
cto_campaign, cto_claims, backend = _drop.cto_campaign, _drop.cto_claims, _drop.backend
import swarm_role_gate  # noqa: E402 - beside the modules the fixtures put on the path

# A running campaign on two repositories; D1 is mirrored to a record in each of them.
built, rest, campaign, state, ws, gh = (
    *(_drop.built, _drop.rest, _drop.campaign),
    *(_drop.state, _drop.ws, _drop.gh),
)
HOME, OTHER, OWNER = _drop.KEEP, _drop.DROP, _drop.OWNER
QUESTION, ANSWER = "Ship?", "the operator said go on friday"
CLAIM = ("--lane", "L1", "--paths", "ops/x.py")
NOTICE = ("--kind", "interface-change", "--paths", "ops/x.py", "--text", "changes")
DOWN = ("--lane", "L1", "--stood-down", "CTO-STATUS: stood-down")


@pytest.fixture(autouse=True)
def every_reader_uses_the_double(rest: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cto_claims, "GhRest", lambda: rest)
    monkeypatch.setattr(cto_claims, "_fleet_inventory", lambda _repo: [])


def _show(rest: Any, monkeypatch: pytest.MonkeyPatch, visibility: str) -> None:
    """Every repository answers so; ``unreadable`` is GitHub refusing the read."""
    fake = type(next(iter(rest.repos.values())))
    monkeypatch.setattr(
        rest, "visibility", None if visibility in ("unsaid", "unreadable") else visibility, False
    )
    real = type(rest)._fake

    def one(self: Any, path: str) -> Any:
        found = real(self, path)
        found.visibility = self.visibility
        return found

    monkeypatch.setattr(type(rest), "_fake", one)
    if visibility == "unreadable":
        get = fake.get

        def refuse(self: Any, path: str) -> Any:
            if len(path.partition("?")[0].split("/")) == 3:
                raise cto_claims.ClaimsError("HTTP 403")
            return get(self, path)

        monkeypatch.setattr(fake, "get", refuse)


def _bodies(rest: Any, repo: str) -> str:
    return "\n".join(c["body"] for c in rest.repos[repo].comments.values())


def _record(rest: Any, repo: str) -> dict[str, Any]:
    return next(d for d in rest.repos[repo].docs() if d["campaign"] == "c1")


def _in_state(state: Any, object_id: str = "campaign") -> dict[str, Any]:
    return state.objects[(backend.campaign_scope("c1"), object_id)][-1]["payload"]


def _gate(ws: Path) -> tuple[str, str]:
    verdict = swarm_role_gate.read_hold(ws)
    assert verdict is not None
    return verdict


def _answer(ws: Path) -> int:
    argv = ("--id", "D1", "--answer", "A", "--note", ANSWER)
    return _drop._cli(ws, "decide", "answer", *argv)


# --------------------------------------------------------------------------- 1: one place

CLOSED = ["public", "internal", "unsaid", "unreadable"]


def _adopt(ws: Path, rest: Any) -> int:
    argv = ("adopt", "--from", OWNER, "--cto-session", "session_next")
    assert _drop._cli(ws, *argv) == 0
    named = ["--repo", HOME, "--campaign", "c1", "--cto-session", "session_next"]
    return cto_claims.main(
        ["adopt", *named, "--from", OWNER, "--workspace", str(ws)],
        rest=rest,
    )


def _library(call: Callable[..., Any], *args: Any, **kwargs: Any) -> int:
    try:
        call(*args, **kwargs)
    except cto_claims.ClaimsError as exc:
        print(exc)
        return 2
    return 0


def _adopt_lanes(ws: Path, rest: Any) -> int:
    role = {"role": "cto", "session_id": "session_sub", "cto_session": OWNER}
    return _library(
        cto_claims.adopt_lanes,
        rest,
        repo=HOME,
        campaign="c2",
        session="session_sub",
        from_campaign="c1",
        lanes=["L0"],
        role_record=role,
        campaign_record={"campaign": "c2", "cto_session": "session_sub"},
    )


def _reclaim(ws: Path, rest: Any) -> int:
    dead, new = _ledger.DEAD, _ledger.NEW
    record = _ledger._adoption(**{"from": dead, "to": new, "campaign": "c9"})
    return _library(_ledger._reclaim, rest, repo=HOME, campaign="c9", adoption=record)


def _gate_change(ws: Path, rest: Any) -> int:
    snapshot = ws / "gates.json"
    grown = {f"{HOME}@main": ["check:lint"]}
    snapshot.write_text(json.dumps({"schema": cto_claims.GATES_SCHEMA, "repos": grown}))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cto_claims, "required_gates", lambda *_: ["check:lint", "check:new"])
        return _library(
            cto_claims.gate_change,
            rest,
            repo=HOME,
            campaign="c1",
            session=OWNER,
            base="main",
            state_path=snapshot,
        )


def _claims(command: str, *extra: str) -> Callable[[Path, Any], int]:
    return lambda _ws, rest: _drop._claims_cli(rest, command, HOME, *extra)


def _decide(*argv: str) -> Callable[[Path, Any], int]:
    return lambda ws, _rest: _drop._cli(ws, "decide", *argv)


WRITERS: dict[str, Callable[[Path, Any], int]] = {
    "register": _claims("register", *CLAIM),
    "release": _claims("release", "--lane", "L0", "--stood-down", "CTO-STATUS: stood-down"),
    "notice": _claims("notice", *NOTICE),
    "label": _claims("label", "--pr", "7"),
    "adopt": _adopt,
    "adopt-lanes": _adopt_lanes,
    "reclaim": _reclaim,
    "gate-change": _gate_change,
    "decide ask": lambda ws, _rest: _drop._ask(ws, "D2"),
    "decide answer": lambda ws, _rest: _answer(ws),
    "decide route": _decide("route", "--id", "D1", "--to", "the Founder"),
    "decide retract": _decide("retract", "--id", "D1", "--reason", "no longer asked"),
    "decide push": _decide("push"),
}


@pytest.mark.parametrize("visibility", ["private", *CLOSED])
@pytest.mark.parametrize("command", list(WRITERS))
def test_a_record_is_sent_to_a_private_repository_only(
    campaign: Path,
    rest: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: Any,
    command: str,
    visibility: str,
) -> None:
    assert _drop._register(rest, HOME, "L0") == 0
    cto_claims.register(
        rest, repo=HOME, campaign="c9", session=_ledger.DEAD, lane="L9", paths=["docs/x.md"]
    )
    before, bodies = _drop._all_writes(rest), _bodies(rest, HOME)
    _show(rest, monkeypatch, visibility)
    capsys.readouterr()
    code = WRITERS[command](campaign, rest)
    said = "".join(capsys.readouterr())
    if visibility == "private":
        assert code == 0 and _drop._all_writes(rest) != before
        return
    assert code != 0 and "REPO_NOT_PRIVATE" in said and backend.SWITCH_ENV in said
    assert (_drop._all_writes(rest), _bodies(rest, HOME)) == (before, bodies)


def test_no_issue_is_opened_in_a_repository_without_one(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _show(rest, monkeypatch, "public")
    assert _drop._claims_cli(rest, "register", "o/new", *CLAIM) == 2
    assert _drop._writes(rest, "o/new") == [] and rest.repos["o/new"].issues == {}


# --------------------------------------------------------------------------- 2: State first


@pytest.fixture
def fresh(
    tmp_path: Path, campaign: Path, rest: Any, state: Any, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """A new campaign with State on, on two public repositories that hold no record."""
    _show(rest, monkeypatch, "public")
    for fake in rest.repos.values():
        fake.issues.clear()
        fake.comments.clear()
        fake.calls.clear()
    made = tmp_path / "fresh"
    made.mkdir()
    monkeypatch.chdir(made)
    argv = ("init", "--campaign", "c1", "--cto-session", OWNER, "--repo", HOME, "--repo", OTHER)
    assert _drop._cli(made, *argv) == 0
    return made


def test_a_public_campaign_works_without_an_issue(
    fresh: Path, rest: Any, state: Any, capsys: Any
) -> None:
    assert _drop._register(rest, HOME) == 0
    assert "State has the claim; no copy in o/keep: it is public" in capsys.readouterr().out
    assert _drop._ask(fresh, "D1") == 0
    said = capsys.readouterr()
    assert QUESTION in said.out and "State has the ledger; no copy in o/keep" in said.err
    assert _answer(fresh) == 0
    assert (
        _drop._cli(fresh, "pool", "set", "--agent", "a", "--session", "s", "--state", "idle") == 0
    )
    assert _drop._cli(fresh, "decide", "push") == 0
    assert "ledger written to State\n" in capsys.readouterr().out
    assert _gate(fresh) == ("clear", "")
    assert _drop._claims_cli(rest, "release", HOME, *DOWN) == 0

    kept = _in_state(state)
    (decision,) = kept["decisions_record"]["decisions"]
    assert (decision["state"], decision["note"]) == ("answered", ANSWER)
    assert [entry["agent"] for entry in kept["campaign_record"]["pool"]] == ["a"]
    assert _in_state(state, backend.lane_object("L1"))["claim"]["state"] == "released"
    assert _drop._all_writes(rest) == {}


@pytest.mark.parametrize("command", ["notice", "label"])
def test_what_state_has_no_place_for_is_refused(
    fresh: Path, rest: Any, capsys: Any, command: str
) -> None:
    capsys.readouterr()
    assert WRITERS[command](fresh, rest) == 2
    said = capsys.readouterr().out
    assert "REPO_NOT_PRIVATE" in said and "to the other CTO as a message" in said
    assert _drop._all_writes(rest) == {}


def test_a_private_issue_gets_no_text_of_a_decision(
    campaign: Path, rest: Any, state: Any, capsys: Any
) -> None:
    assert QUESTION in _bodies(rest, HOME), "the record an earlier command wrote"
    assert _answer(campaign) == 0
    assert _drop._ask(campaign, "D2") == 0
    for repo in (HOME, OTHER):
        record = _record(rest, repo)
        assert [(d["id"], d["state"]) for d in record["decisions"]] == [
            ("D1", "answered"),
            ("D2", "pending"),
        ]
        assert all(set(d) == {"id", "state", "date"} and d["date"] for d in record["decisions"])
        assert record["obligations"] == ["decision D2 pending"]
        assert QUESTION not in _bodies(rest, repo) and ANSWER not in _bodies(rest, repo)
    kept = _in_state(state)["decisions_record"]["decisions"]
    assert (kept[0]["note"], kept[1]["question"]) == (ANSWER, QUESTION)


def test_a_private_issue_gets_no_line_of_a_long_question(
    campaign: Path, rest: Any, state: Any
) -> None:
    # A question may hold anything, a line that looks like a heading of the packet included.
    lines = ["Ship on friday?", "The client waits.", "OBLIGATIONS:", "  Price is 40.", "SENDS:"]
    for name in ("D2", "D3"):
        argv = ("--id", name, "--question", "\n".join(lines), "--option", "A:yes")
        assert _drop._cli(campaign, "decide", "ask", *argv) == 0
    assert (
        _drop._cli(campaign, "decide", "route", "--id", "D3", "--to", "the Founder\nby mail") == 0
    )
    for repo in (HOME, OTHER):
        assert _record(rest, repo)["obligations"] == [
            "decision D1 pending",
            "decision D2 pending",
            "decision D3 routed",
        ]
        body = _bodies(rest, repo)
        assert not [line for line in (*lines, "by mail", QUESTION) if line.strip() in body]
    kept = _in_state(state)["decisions_record"]["decisions"]
    assert kept[1]["question"] == "\n".join(lines)


def test_with_state_off_a_private_issue_keeps_the_whole_question(campaign: Path, rest: Any) -> None:
    argv = ("--id", "D2", "--question", "Ship?\n  On friday?", "--option", "A:yes")
    assert _drop._cli(campaign, "decide", "ask", *argv) == 0
    assert _record(rest, HOME)["obligations"] == [
        "decision D1 pending: Ship?",
        "decision D2 pending: Ship?",
        "On friday?",
    ]


def test_a_copy_that_fails_does_not_undo_what_state_has(
    campaign: Path, rest: Any, state: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    def refuse(*_args: Any) -> Any:
        assert _in_state(state)["decisions_record"]["decisions"][0]["state"] == "answered"
        raise cto_claims.ClaimsError("HTTP 502")

    monkeypatch.setattr(rest, "send", refuse)
    assert _answer(campaign) == 0
    assert "State has the ledger; " in (said := capsys.readouterr().err) and "HTTP 502" in said


def test_state_out_of_reach_stops_before_anything_is_written(
    campaign: Path, rest: Any, state: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", _drop._down)
    files, writes = _drop._files(campaign), _drop._all_writes(rest)
    assert _answer(campaign) == 1
    assert "STATE_REQUIRED" in capsys.readouterr().err
    assert (_drop._files(campaign), _drop._all_writes(rest)) == (files, writes)


def test_the_ledger_is_compared_with_and_restored_from_state(
    fresh: Path, rest: Any, capsys: Any
) -> None:
    assert _drop._ask(fresh, "D1") == 0
    capsys.readouterr()
    assert _drop._cli(fresh, "decide", "show", "--remote") == 0
    assert "local ledger matches State" in capsys.readouterr().out
    cto_campaign.decisions_path(fresh).unlink()
    assert _drop._ask(fresh, "D1") == 1, "its id is taken in State"
    assert "D1 already exists in State" in capsys.readouterr().err
    assert _drop._cli(fresh, "decide", "restore") == 0
    assert cto_campaign.load_decisions(fresh)["decisions"][0]["question"] == QUESTION


# --------------------------------------------------------------------------- 7: check


def _check(rest: Any, *extra: str) -> tuple[int, dict[str, Any]]:
    return cto_claims.main(["check", "--repo", HOME, "--paths", "ops/**", *extra], rest=rest)


def _checked(rest: Any, capsys: Any, *extra: str) -> tuple[int, list[tuple[Any, ...]], list[str]]:
    capsys.readouterr()
    code = _check(rest, *extra)
    result = json.loads(capsys.readouterr().out)
    rows = [(o["source"], o["campaign"], o["lane"], o["pr"]) for o in result["overlaps"]]
    return code, rows, result["unknown"]


def test_check_finds_a_claim_that_only_state_has(fresh: Path, rest: Any, capsys: Any) -> None:
    claim = (*CLAIM, "--pr", "7")
    assert _drop._claims_cli(rest, "register", HOME, *claim) == 0
    assert _checked(rest, capsys) == (1, [("claim", "c1", "L1", 7)], [])
    assert _checked(rest, capsys, "--campaign", "c1") == (0, [], []), "its own claim"


def test_check_names_a_claim_in_both_places_once(
    campaign: Path, rest: Any, state: Any, capsys: Any
) -> None:
    assert _drop._register(rest, HOME) == 0
    assert _checked(rest, capsys) == (1, [("claim", "c1", "L1", None)], [])


@pytest.fixture
def stale(campaign: Path, rest: Any, state: Any, monkeypatch: pytest.MonkeyPatch) -> Path:
    """L1 and L2 are live in the record of a repository that is public now; State moves on."""
    assert _drop._register(rest, HOME, "L1") == 0
    assert _drop._register(rest, HOME, "L2") == 0
    _show(rest, monkeypatch, "public")
    assert _drop._claims_cli(rest, "release", HOME, *DOWN) == 0
    assert [row["state"] for row in _record(rest, HOME)["lanes"]] == ["planned", "planned"]
    return campaign


def test_check_leaves_out_a_lane_that_state_has_released(
    stale: Path, rest: Any, capsys: Any
) -> None:
    assert _checked(rest, capsys) == (1, [("claim", "c1", "L2", None)], [])
    assert _drop._stand_down(rest, HOME, "L2") == 0
    assert _checked(rest, capsys) == (0, [], [])


def test_check_names_a_lane_that_was_registered_again(stale: Path, rest: Any, capsys: Any) -> None:
    assert _drop._register(rest, HOME, "L1") == 0
    code, rows, unknown = _checked(rest, capsys)
    assert (code, sorted(row[2] for row in rows), unknown) == (1, ["L1", "L2"], [])


@pytest.mark.parametrize("silent", ["lanes", "all"])
def test_check_keeps_an_old_lane_while_state_does_not_answer(
    stale: Path, rest: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any, silent: str
) -> None:
    if silent == "all":
        monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", _drop._down)
    else:
        resolve = cto_claims.claims_backend

        def backend_without_lanes(*args: Any) -> Any:
            choice = resolve(*args)
            read = choice.store.read

            def refuse(scope: str, object_id: str) -> Any:
                if object_id != backend.RESERVATIONS_OBJECT:
                    raise backend.StateUnavailable("no answer")
                return read(scope, object_id)

            monkeypatch.setattr(choice.store, "read", refuse)
            return choice

        monkeypatch.setattr(cto_claims, "claims_backend", backend_without_lanes)
    code, rows, unknown = _checked(rest, capsys)
    assert (code, rows) == (2, [("claim", "c1", "L1", None), ("claim", "c1", "L2", None)])
    assert len(unknown) == 1 and "claims in State unavailable" in unknown[0]


def test_check_knows_the_pull_requests_of_claims_in_state(
    fresh: Path, rest: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    assert _drop._claims_cli(rest, "register", HOME, *CLAIM, "--pr", "7") == 0
    prs = [{"number": 7, "headRefOid": "a" * 40, "files": ["ops/x.py"]}]
    monkeypatch.setattr(cto_claims, "_fleet_inventory", lambda _repo: prs)
    assert _checked(rest, capsys, "--campaign", "c1") == (0, [], [])
    code, rows, unknown = _checked(rest, capsys, "--campaign", "c2")
    assert (code, unknown) == (1, [])
    assert rows == [("claim", "c1", "L1", 7), ("open_pr", "c1", "L1", 7)]


def test_check_is_unknown_while_state_does_not_answer(
    fresh: Path, rest: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", _drop._down)
    code, rows, unknown = _checked(rest, capsys)
    assert (code, rows) == (2, [])
    assert len(unknown) == 1 and "claims in State unavailable" in unknown[0]


# --------------------------------------------------------------------------- HOLD, as it is now


def test_a_hold_edits_the_record_it_stands_in(
    campaign: Path, rest: Any, state: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _show(rest, monkeypatch, "public")
    before = {repo: _record(rest, repo) for repo in (HOME, OTHER)}
    assert _drop._cli(campaign, "hold") == 0
    assert _gate(campaign) == ("held", f"c1|{HOME}")
    for repo, record in before.items():
        changed = {k for k, v in _record(rest, repo).items() if record.get(k) != v}
        assert changed == {"hold", "updated_at"}, "no other text is written"
    assert _answer(campaign) == 0
    assert _drop._cli(campaign, "release", "--decision", "D1") == 0
    assert _gate(campaign) == ("clear", "")


@pytest.mark.parametrize("without", [HOME, OTHER], ids=["first", "later"])
def test_a_hold_reaches_every_record_that_exists(
    campaign: Path,
    rest: Any,
    state: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: Any,
    without: str,
) -> None:
    assert _drop._repos(campaign) == [HOME, OTHER]
    rest.repos.pop(without)
    _show(rest, monkeypatch, "public")
    (holds,) = {HOME, OTHER} - {without}
    capsys.readouterr()
    assert _drop._cli(campaign, "hold") == 0
    said = capsys.readouterr()
    assert said.out == f"HOLD recorded on {holds}\n"
    assert f"no registry record in {without}" in said.err and "there is none" not in said.err
    assert _gate(campaign) == ("held", f"c1|{holds}")
    assert _answer(campaign) == 0
    assert _drop._cli(campaign, "release", "--decision", "D1") == 0
    assert _gate(campaign) == ("clear", "")
    assert _record(rest, holds)["hold"]["released_by"] == "D1"
    assert _drop._writes(rest, without) == []


@pytest.mark.parametrize("command", ["hold", "release"])
def test_a_hold_that_fails_on_a_record_is_loud_and_the_others_get_it(
    campaign: Path,
    rest: Any,
    state: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: Any,
    command: str,
) -> None:
    assert _drop._cli(campaign, "hold") == 0
    assert _answer(campaign) == 0
    send = rest.send

    def refuse(method: str, path: str, body: dict[str, Any]) -> Any:
        if path.startswith(f"repos/{HOME}/"):
            raise cto_claims.ClaimsError("HTTP 502")
        return send(method, path, body)

    monkeypatch.setattr(rest, "send", refuse)
    before = len(_drop._writes(rest, OTHER))
    capsys.readouterr()
    argv = ("release", "--decision", "D1") if command == "release" else ("hold",)
    assert _drop._cli(campaign, *argv) == 1
    err = capsys.readouterr().err
    assert f"{command} not recorded on {HOME}: HTTP 502" in err
    assert f"already recorded on {OTHER}" in err and "there is none" not in err
    assert len(_drop._writes(rest, OTHER)) == before + 1
    assert _gate(campaign)[0] == "held"


def test_a_record_that_cannot_be_read_is_not_a_missing_one(
    campaign: Path, rest: Any, state: Any, capsys: Any
) -> None:
    (comment,) = rest.repos[HOME].comments.values()
    comment["body"] = comment["body"].replace('"cto_session"', '"somebody"')
    assert cto_claims.read_records(rest, repo=HOME, campaign="c1")["status"] == "unknown"
    capsys.readouterr()
    assert _drop._cli(campaign, "hold") == 1
    err = capsys.readouterr().err
    assert f"hold not recorded on {HOME}" in err and "there is none" not in err
    assert _record(rest, OTHER)["hold"]["held"] is True


def test_a_hold_without_a_record_says_what_to_do(fresh: Path, rest: Any, capsys: Any) -> None:
    assert _drop._cli(fresh, "hold") == 1
    assert "launch nothing and stop each child with a message" in capsys.readouterr().err
    assert _drop._all_writes(rest) == {}
