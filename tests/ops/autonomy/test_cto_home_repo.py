"""HOME-REPO: a campaign's decisions, pool and HOLD have one place, its home repository.

Each numbered rule of ``docs/campaigns/12-31-26/autonomy/lanes/HOME-REPO.md`` is a test here.
GitHub is the in-memory registry of ``test_cto_registry_adopt.py``, one per repository; State is
the double of ``test_cto_state_backend.py``. Nothing leaves the process.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "_cto_repo_drop_fixtures_home", Path(__file__).with_name("test_cto_repo_drop.py")
)
assert _SPEC and _SPEC.loader
_drop = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _drop
_SPEC.loader.exec_module(_drop)

cto_campaign, cto_claims, backend = _drop.cto_campaign, _drop.cto_claims, _drop.backend
import swarm_role_gate  # noqa: E402 - beside the modules the fixtures put on the path

# The campaign of these fixtures already runs: an earlier release mirrored D1 to both.
built, rest, campaign, state, ws, gh = (
    *(_drop.built, _drop.rest, _drop.campaign),
    *(_drop.state, _drop.ws, _drop.gh),
)
HOME, OTHER, OWNER = _drop.KEEP, _drop.DROP, _drop.OWNER
WHY = "the work is there"


@pytest.fixture(autouse=True)
def gate_reads_the_double(rest: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cto_claims, "GhRest", lambda: rest)


@pytest.fixture
def fresh(tmp_path: Path, rest: Any, gh: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> Path:
    """A new campaign on two repositories, with no record anywhere."""
    monkeypatch.setattr(cto_campaign, "registry_rest", lambda: rest)
    _drop._as(monkeypatch, OWNER)
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    rest.repos.clear()
    made = tmp_path / "fresh"
    made.mkdir()
    monkeypatch.chdir(made)
    assert _init(made, "--repo", HOME, "--repo", OTHER) == 0
    return made


def _init(ws: Path, *argv: str) -> int:
    return _drop._cli(ws, "init", "--campaign", "c1", "--cto-session", OWNER, *argv)


def _gate(ws: Path) -> tuple[str, str]:
    """What the launch gate reads for HOLD."""
    verdict = swarm_role_gate.read_hold(ws)
    assert verdict is not None
    return verdict


def _earlier_gate(ws: Path, rest: Any) -> str:
    """What a session with the earlier code reads: a repository with no record counted as free."""
    document = cto_campaign.load_campaign(ws)
    for repo in document["repos"]:
        record = cto_claims.read_records(rest, repo=repo, campaign=document["campaign"])
        if record["status"] not in ("ok", "absent"):
            return "unknown"
        if record["status"] == "ok" and (record["hold"] or {}).get("held"):
            return "held"
    return "clear"


def _set_hold(rest: Any, repo: str, held: bool = True) -> None:
    cto_claims.set_hold(rest, repo=repo, campaign="c1", session=OWNER, held=held, released_by="D1")


def _forget(rest: Any, repo: str) -> None:
    rest.repos[repo].comments.clear()


def _unreadable(rest: Any, repo: str, monkeypatch: pytest.MonkeyPatch) -> None:
    real = rest.get

    def get(path: str) -> Any:
        if f"repos/{repo}/" in path:
            raise cto_claims.ClaimsError("HTTP 502")
        return real(path)

    monkeypatch.setattr(rest, "get", get)


def _decisions(rest: Any, repo: str) -> list[str]:
    docs = rest.repos[repo].docs() if repo in rest.repos else []
    return [d["id"] for doc in docs for d in doc["decisions"]]


def _ready_hold(ws: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The hold findings the ready check makes, through its own reader."""
    found: list[str] = []

    def check(_repo: str, _pr: int) -> dict[str, Any]:
        gate = cto_campaign.READY_GATE.get()
        found.extend(cto_campaign.hold_findings(gate["hold"]))
        return {"ready": not found, "findings": list(found), "head": "a" * 40}

    monkeypatch.setattr(cto_campaign, "ready_check", check)
    _drop._cli(ws, "ready-check", "--repo", OTHER, "--pr", "7")
    return found


# --------------------------------------------------------------------------- 1: one place


def test_every_writer_writes_to_the_home_repository_only(campaign: Path, rest: Any) -> None:
    before = _drop._writes(rest, OTHER)
    kept = len(_drop._writes(rest, HOME))
    assert _drop._ask(campaign, "D2") == 0
    assert _drop._cli(campaign, "decide", "answer", "--id", "D2", "--answer", "A") == 0
    assert _drop._cli(campaign, "hold") == 0
    assert _drop._cli(campaign, "release", "--decision", "D2") == 0
    assert len(_drop._writes(rest, HOME)) == kept + 4
    assert _drop._writes(rest, OTHER) == before


def test_every_reader_reads_the_home_record(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    """The other repository still has the earlier, by now outdated, copy."""
    assert _drop._ask(campaign, "D2") == 0
    assert _decisions(rest, HOME) == ["D1", "D2"] and _decisions(rest, OTHER) == ["D1"]
    capsys.readouterr()
    assert _drop._cli(campaign, "decide", "show", "--remote") == 0
    assert "matches" in capsys.readouterr().out
    cto_campaign.decisions_path(campaign).unlink()
    assert _drop._ask(campaign, "D2") == 1, "the id check knows D2 from the home record"
    assert _drop._cli(campaign, "decide", "restore") == 0
    assert [d["id"] for d in cto_campaign.load_decisions(campaign)["decisions"]] == ["D1", "D2"]
    assert _drop._cli(campaign, "hold") == 0
    assert _gate(campaign) == ("held", f"c1|{HOME}")
    assert _ready_hold(campaign, monkeypatch)[0].startswith("CAMPAIGN_HOLD:")
    assert _drop._cli(campaign, "tick") == 0


# --------------------------------------------------------------------------- 2: unknown


def test_a_new_campaign_launches_only_with_its_home_record(
    fresh: Path, rest: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    verdict, detail = _gate(fresh)
    assert verdict == "unknown"
    assert HOME in detail and "cto_campaign.py decide push" in detail
    assert _ready_hold(fresh, monkeypatch)[0].startswith("CAMPAIGN_HOLD_UNKNOWN")
    assert _drop._cli(fresh, "decide", "push") == 0
    assert _gate(fresh) == ("clear", "")
    assert _ready_hold(fresh, monkeypatch) == []
    assert _drop._writes(rest, OTHER) == []


def test_a_home_record_that_cannot_be_read_refuses(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _unreadable(rest, HOME, monkeypatch)
    verdict, detail = _gate(campaign)
    assert verdict == "unknown" and HOME in detail and "502" in detail
    assert _ready_hold(campaign, monkeypatch)[0].startswith("CAMPAIGN_HOLD_UNKNOWN")
    assert _drop._ask(campaign, "D2") == 1, "an id cannot be checked either"


def test_a_hold_can_be_set_before_there_is_a_record(fresh: Path, rest: Any) -> None:
    assert _drop._cli(fresh, "hold") == 0
    assert _gate(fresh) == ("held", f"c1|{HOME}")


# --------------------------------------------------------------------------- 3: no HOLD is lost


@pytest.mark.parametrize("home_record", ["there", "missing"])
def test_a_hold_that_stands_only_elsewhere_refuses_and_go_ends_it(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch, home_record: str
) -> None:
    _set_hold(rest, OTHER)
    if home_record == "missing":
        _forget(rest, HOME)
    assert _gate(campaign) == ("held", f"c1|{OTHER}")
    assert _ready_hold(campaign, monkeypatch)[0].startswith("CAMPAIGN_HOLD:")
    assert _drop._cli(campaign, "decide", "answer", "--id", "D1", "--answer", "A") == 0
    assert _drop._cli(campaign, "release", "--decision", "D1") == 0
    assert _gate(campaign) == ("clear", "")


def test_another_repository_that_cannot_be_read_may_hide_a_hold(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _unreadable(rest, OTHER, monkeypatch)
    assert _gate(campaign)[0] == "unknown"


def test_naming_another_home_takes_the_hold_along(campaign: Path, rest: Any) -> None:
    assert _drop._cli(campaign, "hold") == 0
    assert _drop._cli(campaign, "repo", "home", "--repo", OTHER, "--reason", WHY) == 0
    assert _gate(campaign) == ("held", f"c1|{OTHER}")


def test_a_repository_with_the_hold_is_not_removed(campaign: Path, rest: Any, capsys: Any) -> None:
    _set_hold(rest, OTHER)
    _drop._refused(campaign, rest, capsys, "REPO_HAS_HOLD")


# --------------------------------------------------------------------------- 4: no surprise issue

OPENERS: dict[str, tuple[str, ...]] = {
    "register": ("--lane", "L1", "--paths", "ops/x.py"),
    "notice": ("--kind", "base-change", "--paths", "ops/**", "--text", "t"),
}


@pytest.mark.parametrize("command", OPENERS)
def test_no_issue_is_opened_where_the_campaign_may_not_write(
    campaign: Path, rest: Any, capsys: Any, command: str
) -> None:
    capsys.readouterr()
    assert _drop._claims_cli(rest, command, "o/outside", *OPENERS[command]) == 2
    said = capsys.readouterr().out
    assert "REPO_NOT_LISTED" in said and "repo add --repo o/outside" in said
    assert _drop._writes(rest, "o/outside") == []
    cto_claims.ensure_registry(rest, "o/outside")
    assert _drop._claims_cli(rest, command, "o/outside", *OPENERS[command]) == 0


@pytest.mark.parametrize("who", ["a campaign without the repository", "nobody's campaign"])
def test_with_state_the_claim_is_kept_there_and_no_issue_is_opened(
    campaign: Path, rest: Any, state: Any, capsys: Any, who: str
) -> None:
    assert _drop._ask(campaign, "D2") == 0  # State holds c1 and its list
    argv = ["--cto-session", OWNER, "--lane", "L1"]
    name = "c1" if who.startswith("a campaign") else "nobody-1"
    target = ["--repo", "o/outside", "--campaign", name]
    capsys.readouterr()
    assert cto_claims.main(["register", *target, *argv, "--paths", "a.py"], rest=rest) == 0
    said = capsys.readouterr()
    assert len(said.err.splitlines()) == 1 and "The claim is recorded in State" in said.err
    assert json.loads(said.out)["fencing_token"] and "registry" not in json.loads(said.out)
    assert _drop._writes(rest, "o/outside") == []
    done = ["--stood-down", "CTO-STATUS: stood-down"]
    assert cto_claims.main(["release", *target, *argv, *done], rest=rest) == 0
    assert "registry_error" not in json.loads(capsys.readouterr().out)
    assert _drop._writes(rest, "o/outside") == []


def test_an_unreadable_registry_does_not_keep_a_claim_out_of_state(
    campaign: Path, rest: Any, state: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    _unreadable(rest, "o/outside", monkeypatch)
    capsys.readouterr()
    assert _drop._register(rest, "o/outside") == 0
    said = json.loads(capsys.readouterr().out)
    assert said["fencing_token"] and "502" in said["registry_error"]


def test_without_state_a_claim_of_nobodys_campaign_names_init(
    campaign: Path, rest: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    _drop._outside(tmp_path, monkeypatch)
    capsys.readouterr()
    assert _drop._register(rest, "o/outside") == 2
    assert "cto_campaign.py init" in capsys.readouterr().out
    assert _drop._writes(rest, "o/outside") == []
    cto_claims.ensure_registry(rest, "o/outside")
    assert _drop._register(rest, "o/outside") == 0, "an issue that is there is used"


@pytest.mark.parametrize("command", OPENERS)
def test_no_issue_is_opened_in_a_removed_repository(
    campaign: Path, rest: Any, command: str
) -> None:
    assert _drop._remove(campaign) == 0
    del rest.repos[OTHER]
    assert _drop._claims_cli(rest, command, OTHER, *OPENERS[command]) == 2
    assert _drop._writes(rest, OTHER) == []


@pytest.mark.parametrize("command", OPENERS)
def test_a_listed_repository_gets_its_issue_when_the_work_starts(
    fresh: Path, rest: Any, command: str
) -> None:
    assert _drop._claims_cli(rest, command, OTHER, *OPENERS[command]) == 0
    assert _drop._writes(rest, OTHER)


def test_no_issue_is_opened_while_the_list_cannot_be_read(
    campaign: Path, rest: Any, state: Any, tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    _drop._outside(tmp_path, monkeypatch)
    monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", _drop._down)
    capsys.readouterr()
    assert _drop._claims_cli(rest, "notice", "o/outside", *OPENERS["notice"]) == 2
    assert "REPO_LIST_UNKNOWN" in capsys.readouterr().out
    assert _drop._writes(rest, "o/outside") == []


# --------------------------------------------------------------------------- 5: which one


def test_the_first_is_the_default_and_the_tool_says_so(fresh: Path, capsys: Any) -> None:
    capsys.readouterr()
    assert _init(fresh, "--repo", HOME, "--repo", OTHER, "--force") == 0
    out = capsys.readouterr().out
    assert f"home repository: {HOME} (the first of 2" in out and "repo home" in out
    assert _drop._cli(fresh, "decide", "push") == 0
    assert f"ledger mirrored to {HOME}\n" in capsys.readouterr().out


def test_init_takes_an_explicit_home(fresh: Path, rest: Any, capsys: Any) -> None:
    named = ("--repo", HOME, "--repo", OTHER, "--home-repo", OTHER, "--force")
    assert _init(fresh, *named) == 0
    assert f"home repository: {OTHER}" in capsys.readouterr().out
    assert _drop._cli(fresh, "decide", "push") == 0
    assert _drop._writes(rest, HOME) == [] and _drop._writes(rest, OTHER)
    files = _drop._files(fresh)
    assert _init(fresh, "--repo", HOME, "--home-repo", "o/new", "--force") == 1
    assert _drop._files(fresh) == files


def test_a_carried_campaign_takes_an_explicit_home(
    campaign: Path, rest: Any, tmp_path: Path, capsys: Any
) -> None:
    successor = tmp_path / "carried"
    successor.mkdir()
    source = cto_campaign.campaign_path(campaign).parent
    carry = ("init", "--campaign", "c2", "--cto-session", OWNER, "--repo", HOME)
    carry += ("--carry-from", str(source), "--home-repo")
    assert _drop._cli(successor, *carry, "o/new") == 1
    assert not cto_campaign.campaign_path(successor).exists()
    capsys.readouterr()
    assert _drop._cli(successor, *carry, OTHER) == 0
    assert f"home repository: {OTHER}" in capsys.readouterr().out
    assert _drop._repos(successor) == [OTHER, HOME]


def test_a_running_campaign_names_another_home(campaign: Path, rest: Any, capsys: Any) -> None:
    assert _drop._ask(campaign, "D2") == 0
    before = _drop._writes(rest, HOME)
    capsys.readouterr()
    assert _drop._cli(campaign, "repo", "home", "--repo", OTHER.upper(), "--reason", WHY) == 0
    assert f"home repository of c1: {OTHER} (before: {HOME})" in capsys.readouterr().out
    assert _drop._repos(campaign) == [OTHER, HOME]
    assert _decisions(rest, OTHER) == ["D1", "D2", "repo-change-1"]
    assert _drop._changes(campaign) == [("repo-home", OTHER, WHY)]
    assert _drop._writes(rest, HOME) == before, "what the former home holds stays as it is"
    assert _gate(campaign) == ("clear", "")
    assert _drop._register(rest, OTHER) == 0


def test_a_new_campaign_names_another_home_before_it_has_a_record(fresh: Path, rest: Any) -> None:
    assert _drop._cli(fresh, "repo", "home", "--repo", OTHER, "--reason", WHY) == 0
    assert _drop._writes(rest, HOME) == [] and _gate(fresh) == ("clear", "")


def test_only_the_owner_names_a_listed_home(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    files, writes = _drop._files(campaign), _drop._all_writes(rest)
    assert _drop._cli(campaign, "repo", "home", "--repo", "o/new", "--reason", WHY) == 1
    assert "REPO_NOT_LISTED" in capsys.readouterr().err
    _drop._as(monkeypatch, "session_other")
    assert _drop._cli(campaign, "repo", "home", "--repo", OTHER, "--reason", WHY) == 1
    assert "NOT_CAMPAIGN_OWNER" in capsys.readouterr().err
    assert (_drop._files(campaign), _drop._all_writes(rest)) == (files, writes)


def test_an_unreadable_hold_stops_the_move(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    _unreadable(rest, OTHER, monkeypatch)
    files = _drop._files(campaign)
    assert _drop._cli(campaign, "repo", "home", "--repo", OTHER, "--reason", WHY) == 1
    assert "CAMPAIGN_HOLD_UNKNOWN" in capsys.readouterr().err
    assert _drop._files(campaign) == files


def test_the_home_repository_is_not_removed(campaign: Path, rest: Any, capsys: Any) -> None:
    assert f"repo home --repo {OTHER}" in _drop._refused(
        campaign, rest, capsys, "REPO_IS_HOME", HOME
    )


# --------------------------------------------------------------------------- 6 and the running ones


def test_a_running_campaign_finds_everything_without_a_step(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The records are the ones the earlier release wrote; the issues stay as they are."""
    bodies = json.dumps({r: f.comments for r, f in rest.repos.items()}, default=str)
    assert _gate(campaign) == ("clear", "")
    assert _ready_hold(campaign, monkeypatch) == []
    assert cto_campaign.ledger_mismatch(campaign)[0] == []
    assert json.dumps({r: f.comments for r, f in rest.repos.items()}, default=str) == bodies
    _set_hold(rest, HOME)
    _set_hold(rest, OTHER)
    assert _gate(campaign)[0] == "held"


@pytest.mark.parametrize("home_record", ["missing", "a claim only"])
def test_a_home_without_decisions_is_read_from_what_the_others_hold(
    campaign: Path, rest: Any, home_record: str
) -> None:
    """The earlier mirror to the first repository had failed."""
    _forget(rest, HOME)
    if home_record == "a claim only":
        assert _drop._register(rest, HOME) == 0
        assert _gate(campaign) == ("clear", "")
    else:
        verdict, detail = _gate(campaign)
        assert verdict == "unknown" and "cto_campaign.py decide push" in detail
    cto_campaign.decisions_path(campaign).unlink()
    assert _drop._ask(campaign, "D1") == 1, "its id is still taken"
    assert _drop._cli(campaign, "decide", "restore") == 0
    assert [d["id"] for d in cto_campaign.load_decisions(campaign)["decisions"]] == ["D1"]
    assert _drop._cli(campaign, "decide", "push") == 0
    assert _decisions(rest, HOME) == ["D1"]
    assert _gate(campaign) == ("clear", "")


def test_one_repository_behaves_as_before(
    tmp_path: Path, rest: Any, campaign: Path, capsys: Any
) -> None:
    alone = tmp_path / "alone"
    alone.mkdir()
    rest.repos.clear()
    capsys.readouterr()
    assert _init(alone, "--repo", HOME) == 0
    assert "names another" not in capsys.readouterr().out
    assert _drop._ask(alone, "D1") == 0
    assert _gate(alone) == ("clear", "")
    assert _drop._cli(alone, "hold") == 0
    assert _gate(alone) == ("held", f"c1|{HOME}")
    assert _drop._cli(alone, "decide", "answer", "--id", "D1", "--answer", "A") == 0
    assert _drop._cli(alone, "release", "--decision", "D1") == 0
    assert _gate(alone) == ("clear", "")
    assert set(rest.repos) == {HOME}


# --------------------------------------------------------------------------- earlier code beside it


def test_the_earlier_code_and_this_one_read_each_others_hold(campaign: Path, rest: Any) -> None:
    assert _drop._cli(campaign, "hold") == 0
    assert _earlier_gate(campaign, rest) == "held", "this code holds, the earlier one reads"
    assert _drop._cli(campaign, "decide", "answer", "--id", "D1", "--answer", "A") == 0
    assert _drop._cli(campaign, "release", "--decision", "D1") == 0
    assert _earlier_gate(campaign, rest) == "clear"

    for repo in (HOME, OTHER):  # the earlier ``hold`` and ``release`` wrote to every one
        _set_hold(rest, repo)
    assert _gate(campaign)[0] == "held", "the earlier code holds, this one reads"
    _set_hold(rest, HOME, held=False)
    assert _gate(campaign)[0] == "held", "its release reached one repository only"
    _set_hold(rest, OTHER, held=False)
    assert _gate(campaign) == ("clear", "")


# --------------------------------------------------------------------------- 7: where it lives


def test_the_home_survives_a_state_restore_and_no_schema_changes(
    campaign: Path, rest: Any, state: Any, tmp_path: Path
) -> None:
    assert _drop._cli(campaign, "repo", "home", "--repo", OTHER, "--reason", WHY) == 0
    successor = tmp_path / "successor"
    successor.mkdir()
    assert _drop._cli(successor, "state-restore", "--campaign", "c1") == 0
    assert cto_claims.home_repo(_drop._repos(successor)) == OTHER
    assert _drop._changes(successor) == [("repo-home", OTHER, WHY)]
    schema = _drop.REPO_ROOT / "governance/cto-mode/state/schemas/campaign-aggregate.schema.json"
    assert hashlib.sha256(schema.read_bytes()).hexdigest() == backend.schema_digest("campaign")


# --------------------------------------------------------------------------- 8: the record


@pytest.mark.parametrize("fails", ["save_decisions", "save_campaign"])
def test_a_removal_never_happens_without_its_record(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch, fails: str
) -> None:
    real, calls = getattr(cto_campaign, fails), []

    def broken(*args: Any) -> None:
        calls.append(args)
        if len(calls) == 1:
            raise cto_campaign.CampaignError("disk full")
        real(*args)

    monkeypatch.setattr(cto_campaign, fails, broken)
    assert _drop._remove(campaign) == 1
    assert (_drop._repos(campaign), _drop._changes(campaign)) == ([HOME, OTHER], [])
    assert _drop._remove(campaign) == 0
    assert _drop._repos(campaign) == [HOME]
    assert [change[0] for change in _drop._changes(campaign)] == ["repo-removed"]
