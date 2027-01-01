"""REPO-DROP: the owning CTO takes a repository off its campaign (``repo remove``).

Every rule of the lane document ``docs/campaigns/12-31-26/autonomy/lanes/REPO-DROP.md`` is a
test here. GitHub is the in-memory registry of ``test_cto_registry_adopt.py``, one per
repository, which records each write; State is the in-process double of
``test_cto_state_backend.py``. Nothing leaves the process.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_claims  # noqa: E402
import cto_state_backend as backend  # noqa: E402


def _load(name: str, alias: str) -> Any:
    spec = importlib.util.spec_from_file_location(alias, Path(__file__).with_name(name))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_fx = _load("test_cto_campaign.py", "_cto_campaign_fixtures_repo_drop")
_adopt = _load("test_cto_registry_adopt.py", "_cto_registry_adopt_fixtures_repo_drop")
_sb = _load("test_cto_state_backend.py", "_cto_state_backend_double_repo_drop")
ws = _fx.ws
gh = _fx.gh

KEEP, DROP = "o/keep", "o/drop"
OWNER = "session_cto"
WHY = "the operator never asked for this repository"


def earlier_release_mirrors(ws: Path, rest: Any) -> None:
    """What ``decide`` wrote before HOME-REPO: the ledger and the pool, to every repository."""
    document = cto_campaign.load_campaign(ws)
    for repo in document["repos"]:
        cto_claims.put_decisions(
            rest,
            repo=repo,
            campaign=document["campaign"],
            session=document["cto_session"],
            decisions=cto_campaign.load_decisions(ws)["decisions"],
            create=True,
            pool=document["pool"],
        )


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Any]:
    """An owned campaign on two repositories, one decision mirrored to both; built once."""
    ws, router = tmp_path_factory.mktemp("built"), _adopt.Router()
    argv = ["init", "--campaign", "c1", "--cto-session", OWNER, "--repo", KEEP, "--repo", DROP]
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv(backend.SWITCH_ENV, raising=False)
        patch.setattr(cto_campaign, "registry_rest", lambda: router)
        assert _cli(ws, *argv) == 0
        assert _ask(ws, "D1") == 0
        earlier_release_mirrors(ws, router)
    return ws, router


@pytest.fixture
def rest(monkeypatch: pytest.MonkeyPatch, gh: Any, built: tuple[Path, Any]) -> Any:
    """Its recording registries, one per repository, for every campaign tool (after ``gh``)."""
    router = copy.deepcopy(built[1])
    monkeypatch.setattr(cto_campaign, "registry_rest", lambda: router)
    return router


@pytest.fixture
def campaign(ws: Path, rest: Any, built: tuple[Path, Any], monkeypatch: pytest.MonkeyPatch) -> Path:
    """A copy of that campaign, and its CTO as the calling session."""
    _as(monkeypatch, OWNER)
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    monkeypatch.chdir(ws)
    shutil.copytree(built[0] / ".l9", ws / ".l9", dirs_exist_ok=True)
    return ws


def _as(monkeypatch: pytest.MonkeyPatch, session: str) -> None:
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", session)
    for name in ("CURSOR_SESSION_ID", "CLAUDE_CODE_REMOTE_SESSION_ID"):
        monkeypatch.delenv(name, raising=False)


def _cli(ws: Path, *argv: str) -> int:
    return cto_campaign.main(["--workspace", str(ws), *argv])


def _ask(ws: Path, decision_id: str) -> int:
    return _cli(
        ws, "decide", "ask", "--id", decision_id, "--question", "Ship?", "--option", "A:yes"
    )


def _remove(ws: Path, repo: str = DROP, *extra: str) -> int:
    return _cli(ws, "repo", "remove", "--repo", repo, "--reason", WHY, *extra)


def _claims_cli(rest: Any, command: str, repo: str, *extra: str) -> int:
    argv = [command, "--repo", repo, "--campaign", "c1", "--cto-session", OWNER, *extra]
    return cto_claims.main(argv, rest=rest)


def _register(rest: Any, repo: str, lane: str = "L1") -> int:
    return _claims_cli(rest, "register", repo, "--lane", lane, "--paths", "ops/x.py")


def _stand_down(rest: Any, repo: str, lane: str = "L1") -> int:
    line = "CTO-STATUS: stood-down"
    return _claims_cli(rest, "release", repo, "--lane", lane, "--stood-down", line)


def _writes(rest: Any, repo: str) -> list[tuple[str, str]]:
    calls = rest.repos[repo].calls if repo in rest.repos else []
    return [(method, path) for method, path in calls if method != "GET"]


def _all_writes(rest: Any) -> dict[str, list[tuple[str, str]]]:
    return {repo: _writes(rest, repo) for repo in rest.repos if _writes(rest, repo)}


def _files(ws: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in (ws / ".l9" / "cto-mode").glob("*") if p.is_file()}


def _repos(ws: Path) -> list[str]:
    return cto_campaign.load_campaign(ws)["repos"]


def _changes(ws: Path) -> list[tuple[str, str, str]]:
    return [
        (d["options"][0]["key"], d["options"][0]["text"], d["retracted_reason"])
        for d in cto_campaign.load_decisions(ws)["decisions"]
        if "repo-change-" in d["id"]
    ]


def _pool(ws: Path, *prs: int | str) -> None:
    document = cto_campaign.load_campaign(ws)
    document["pool"] = [
        {"agent": "a", "session": "s", "lane": "L1", "state": "working", "prs": list(prs)}
    ]
    cto_campaign.save_campaign(ws, document)


def _refused(ws: Path, rest: Any, capsys: Any, code: str, repo: str = DROP) -> str:
    """``repo remove`` refuses with ``code`` and changes neither a file nor a repository."""
    files, writes = _files(ws), _all_writes(rest)
    capsys.readouterr()
    assert _remove(ws, repo) == 1
    err = capsys.readouterr().err
    assert code in err
    assert _files(ws) == files
    assert _all_writes(rest) == writes
    return err


# ---------------------------------------------------------------- nothing is written there


def test_no_campaign_tool_writes_to_a_removed_repository(
    campaign: Path, rest: Any, gh: Any
) -> None:
    before = _writes(rest, DROP)
    assert before, "the campaign wrote there before it was removed"
    comments = json.dumps(rest.repos[DROP].comments)

    assert _remove(campaign) == 0
    assert _writes(rest, DROP) == before, "the command itself writes nothing there"

    kept = len(_writes(rest, KEEP))
    assert _ask(campaign, "D2") == 0
    assert _cli(campaign, "decide", "answer", "--id", "D2", "--answer", "A") == 0
    assert _ask(campaign, "D3") == 0
    assert _cli(campaign, "decide", "retract", "--id", "D3", "--reason", "withdrawn") == 0
    assert _cli(campaign, "decide", "push") == 0
    assert _cli(campaign, "hold") == 0
    assert _cli(campaign, "release", "--decision", "D2") == 0
    gh.open(7)
    _pool(campaign, f"{KEEP}#7")
    assert _cli(campaign, "tick") == 0

    assert len(_writes(rest, KEEP)) == kept + 7, "the same commands did write to the other one"
    assert _writes(rest, DROP) == before
    assert json.dumps(rest.repos[DROP].comments) == comments


def test_no_claims_command_writes_to_a_removed_repository(
    campaign: Path, rest: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _remove(campaign) == 0
    before = _writes(rest, DROP)
    evidence = tmp_path / "evidence.txt"
    evidence.write_text("not found", encoding="utf-8")
    calls: dict[str, tuple[str, ...]] = {
        "register": ("--lane", "L1", "--paths", "ops/x.py"),
        "release": ("--lane", "L1", "--stood-down", "CTO-STATUS: stood-down"),
        "label": ("--pr", "3"),
        "notice": ("--kind", "base-change", "--paths", "ops/**", "--text", "t"),
        "adopt": ("--from", "session_old"),
        "reclaim": (
            *("--from", "session_old", "--unreachable-evidence", str(evidence)),
            *("--evidence-source", list(cto_claims.RECLAIM_EVIDENCE_SOURCES)[0]),
        ),
        "adopt-lanes": ("--from-campaign", "m", "--lanes", "L1"),
        "gate-change": (),
    }
    commands = next(a for a in cto_claims._parser()._actions if a.dest == "command").choices
    assert set(calls) == set(commands or ()) - cto_claims.READING_COMMANDS, "judge a new one here"
    for command, extra in calls.items():
        capsys.readouterr()
        assert _claims_cli(rest, command, DROP, *extra) == 2, command
        assert "REPO_REMOVED" in capsys.readouterr().out, command
    assert _claims_cli(rest, "label", DROP.upper(), "--pr", "3") == 2, "GitHub ignores case"
    assert _writes(rest, DROP) == before and _writes(rest, DROP.upper()) == []
    assert _claims_cli(rest, "label", KEEP, "--pr", "3") == 0
    records = ["records", "--repo", DROP, "--campaign", "c1"]
    assert cto_claims.main(records, rest=rest) == 0, "reading stays possible"


# ---------------------------------------------------------------- what it says and records


def test_the_output_names_the_existing_issue(
    campaign: Path, rest: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    issue = cto_claims.find_registry(rest, DROP)
    capsys.readouterr()
    assert _remove(campaign, DROP, "--json") == 0
    out = json.loads(capsys.readouterr().out)
    assert out["registry_issue"] == issue
    assert out["registry_issue_url"] == f"https://github.com/{DROP}/issues/{issue}"
    assert out["repos"] == [KEEP] and out["grants_permission"] is False
    assert _changes(campaign) == [("repo-removed", DROP, WHY)]
    entry = cto_campaign.load_decisions(campaign)["decisions"][-1]
    assert entry["id"] == out["decision"] and OWNER in entry["note"]


def test_the_record_is_a_decision_nobody_answered(campaign: Path, rest: Any) -> None:
    """It is the CTO's act: no brief quotes it as the operator, and it releases no hold."""
    assert _remove(campaign) == 0
    assert DROP not in cto_campaign.brief_block(campaign)
    assert [d["id"] for d in cto_campaign.pending(campaign)] == ["D1"]
    assert _cli(campaign, "release", "--decision", "repo-change-1") == 1
    assert _cli(campaign, "decide", "answer", "--id", "repo-change-1", "--answer", "A") == 1


def test_the_record_is_mirrored_only_to_the_repositories_that_stay(
    campaign: Path, rest: Any
) -> None:
    assert _remove(campaign) == 0
    assert _cli(campaign, "decide", "push") == 0
    ids = {
        repo: [d["id"] for doc in rest.repos[repo].docs() for d in doc["decisions"]]
        for repo in (KEEP, DROP)
    }
    assert ids == {KEEP: ["D1", "repo-change-1"], DROP: ["D1"]}


def test_a_prefixed_campaign_keeps_its_prefix(campaign: Path, rest: Any) -> None:
    document = cto_campaign.load_campaign(campaign)
    document["decision_prefix"] = "MC-"
    cto_campaign.save_campaign(campaign, document)
    assert _remove(campaign) == 0
    assert cto_campaign.load_decisions(campaign)["decisions"][-1]["id"] == "MC-repo-change-1"
    assert _register(rest, DROP) == 2


def test_a_repository_without_an_issue_is_removed_and_said_so(
    campaign: Path, rest: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    rest.repos.pop(DROP)
    capsys.readouterr()
    assert _remove(campaign) == 0
    assert "no open registry issue" in capsys.readouterr().out
    assert _writes(rest, DROP) == []


def test_a_reason_is_required(campaign: Path) -> None:
    with pytest.raises(SystemExit):
        _cli(campaign, "repo", "remove", "--repo", DROP)
    assert _cli(campaign, "repo", "remove", "--repo", DROP, "--reason", "  ") == 1
    assert _repos(campaign) == [KEEP, DROP]


# ---------------------------------------------------------------- refusals change nothing


@pytest.mark.parametrize("caller", ["session_other", ""])
def test_only_the_owning_cto_removes(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any, caller: str
) -> None:
    _as(monkeypatch, caller)
    _refused(campaign, rest, capsys, "NOT_CAMPAIGN_OWNER")


def test_the_owner_is_recognised_by_its_cloud_spelling(
    campaign: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _as(monkeypatch, "local-id")
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", "cse_cto")
    assert _remove(campaign) == 0


def test_a_repository_not_on_the_list_is_refused(campaign: Path, rest: Any, capsys: Any) -> None:
    _refused(campaign, rest, capsys, "REPO_NOT_LISTED", "o/never")


def test_a_second_removal_and_the_last_repository_are_refused(
    campaign: Path, rest: Any, capsys: Any
) -> None:
    assert _remove(campaign) == 0
    _refused(campaign, rest, capsys, "REPO_NOT_LISTED")
    _refused(campaign, rest, capsys, "LAST_REPO", KEEP)


def test_an_open_pull_request_is_refused_until_it_is_closed(
    campaign: Path, rest: Any, gh: Any, capsys: Any
) -> None:
    _pool(campaign, f"{DROP}#7")
    _refused(campaign, rest, capsys, "failed: 404")  # unreadable is not closed
    gh.open(7)
    assert "#7 (open)" in _refused(campaign, rest, capsys, "REPO_HAS_OPEN_PR")
    gh.pulls[7]["state"] = "merged"
    assert _remove(campaign) == 0


def test_a_pull_request_in_no_known_repository_is_refused(
    campaign: Path, rest: Any, capsys: Any
) -> None:
    _pool(campaign, 7)
    _refused(campaign, rest, capsys, "no repository")


def test_an_active_claim_is_refused_until_it_is_released(
    campaign: Path, rest: Any, capsys: Any
) -> None:
    assert _register(rest, DROP) == 0
    assert "L1" in _refused(campaign, rest, capsys, "REPO_HAS_ACTIVE_CLAIM")
    assert _stand_down(rest, DROP) == 0
    assert _remove(campaign) == 0


def test_claims_that_cannot_be_read_are_refused(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    def down(path: str) -> Any:
        raise cto_claims.ClaimsError("HTTP 502")

    monkeypatch.setattr(rest.repos[DROP], "get", down)
    _refused(campaign, rest, capsys, "REPO_CLAIMS_UNKNOWN")


def test_spelling_does_not_hide_a_claim_a_pull_request_or_the_last_repository(
    campaign: Path, rest: Any, gh: Any, capsys: Any
) -> None:
    document = cto_campaign.load_campaign(campaign)
    document["repos"] = [KEEP, DROP, DROP.title()]
    cto_campaign.save_campaign(campaign, document)
    assert _register(rest, DROP.title()) == 0
    _refused(campaign, rest, capsys, "REPO_HAS_ACTIVE_CLAIM")
    assert _stand_down(rest, DROP.title()) == 0
    gh.open(7)
    _pool(campaign, f"{DROP.upper()}#7")
    _refused(campaign, rest, capsys, "REPO_HAS_OPEN_PR")
    _pool(campaign)
    assert _remove(campaign, DROP.upper()) == 0
    assert _repos(campaign) == [KEEP]
    document = cto_campaign.load_campaign(campaign)
    document["repos"] = [KEEP, KEEP.title()]
    cto_campaign.save_campaign(campaign, document)
    _refused(campaign, rest, capsys, "LAST_REPO", KEEP)
    add = ("repo", "add", "--repo", KEEP.upper(), "--reason", WHY)
    assert _cli(campaign, *add) == 1


# ---------------------------------------------------------------- it lasts (State on)


@pytest.fixture
def state(campaign: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    port = _sb.PublishedContractState()
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda _tenant: port)
    monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", lambda _tenant: port)
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    return port


def _down(_tenant: str) -> Any:
    raise backend.StateUnavailable("Gate client not configured: GATE_URL")


def test_a_state_restore_does_not_bring_the_repository_back(
    campaign: Path, rest: Any, state: Any, tmp_path: Path
) -> None:
    assert _ask(campaign, "D2") == 0  # State holds the campaign with both repositories
    assert _remove(campaign) == 0
    before = _writes(rest, DROP)

    successor = tmp_path / "successor"
    successor.mkdir()
    assert _cli(successor, "state-restore", "--campaign", "c1") == 0
    assert _repos(successor) == [KEEP]
    assert _ask(successor, "D3") == 0
    assert _cli(successor, "hold") == 0
    assert _writes(rest, DROP) == before


def test_a_claim_held_in_state_is_refused_even_when_the_issue_does_not_show_it(
    campaign: Path, rest: Any, state: Any, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    assert _register(rest, DROP) == 0
    rest.repos[DROP].comments.clear()  # the mirror failed; State still holds the lane
    assert "L1" in _refused(campaign, rest, capsys, "REPO_HAS_ACTIVE_CLAIM")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", _down)
    _refused(campaign, rest, capsys, "STATE_REQUIRED")


def test_a_lane_state_has_released_does_not_block(campaign: Path, rest: Any, state: Any) -> None:
    """``expire`` frees a dead lane in State only; the issue goes on showing it live."""
    assert _register(rest, DROP) == 0
    comments = rest.repos[DROP].comments
    shown = {number: dict(row) for number, row in comments.items()}
    assert _stand_down(rest, DROP) == 0
    comments.update(shown)
    assert _remove(campaign) == 0


# ---------------------------------------------------------------- the way back


def test_only_repo_add_brings_it_back(campaign: Path, rest: Any, capsys: Any) -> None:
    assert _remove(campaign) == 0
    before = _writes(rest, DROP)
    add = ("repo", "add", "--repo", DROP, "--reason", "the operator asked for it")
    assert _cli(campaign, *add) == 0
    assert _writes(rest, DROP) == before, "adding writes nothing there either"
    assert _repos(campaign) == [KEEP, DROP]
    assert _ask(campaign, "D2") == 0
    assert _register(rest, DROP) == 0
    assert len(_writes(rest, DROP)) == len(before) + 1, "the claim; decisions go home"
    assert [change[0] for change in _changes(campaign)] == ["repo-removed", "repo-added"]
    capsys.readouterr()
    assert _cli(campaign, *add) == 1
    assert "REPO_ALREADY_LISTED" in capsys.readouterr().err


def test_the_latest_record_decides(campaign: Path, rest: Any) -> None:
    """A repository that was added, then removed: its first record is an ``add``."""
    new = "o/new"
    assert _cli(campaign, "repo", "add", "--repo", new, "--reason", "asked for") == 0
    assert _remove(campaign, new) == 0
    assert _claims_cli(rest, "label", new, "--pr", "3") == 2
    assert _writes(rest, new) == []


def test_add_is_for_the_owner_and_takes_a_repository_name(
    campaign: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    files = _files(campaign)
    assert _cli(campaign, "repo", "add", "--repo", "no-owner", "--reason", WHY) == 1
    _as(monkeypatch, "session_other")
    assert _cli(campaign, "repo", "add", "--repo", "o/new", "--reason", WHY) == 1
    assert "NOT_CAMPAIGN_OWNER" in capsys.readouterr().err
    assert _files(campaign) == files


# ---------------------------------------------------------------- nothing removed, nothing new


def test_a_campaign_that_removed_nothing_is_not_judged(campaign: Path, rest: Any) -> None:
    """A claim in a repository outside the list stays possible where its issue exists."""
    cto_claims.ensure_registry(rest, "o/outside")
    assert _register(rest, "o/outside") == 0


def _outside(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A folder without the campaign's files."""
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)


def test_state_out_of_reach_leaves_a_claims_write_as_it_was(
    campaign: Path,
    rest: Any,
    state: Any,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: Any,
) -> None:
    """With no ledger here and none from State, the removal is unknown, and that is said."""
    _outside(tmp_path, monkeypatch)
    monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", _down)
    assert _claims_cli(rest, "label", KEEP, "--pr", "3") == 0
    warning = capsys.readouterr().err
    assert "UNKNOWN" in warning and "goes on" in warning


@pytest.mark.parametrize("breaks", ["at the login", "at the first read"])
@pytest.mark.parametrize("command", ["register", "release"])
def test_a_command_that_state_stops_is_not_said_to_go_on(
    campaign: Path,
    rest: Any,
    state: Any,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: Any,
    command: str,
    breaks: str,
) -> None:
    """Outside the campaign's folder, where only State could say whether the repository left."""
    _outside(tmp_path, monkeypatch)
    if breaks == "at the login":
        monkeypatch.setattr(cto_claims, "STATE_PORT_FACTORY", _down)
    else:
        monkeypatch.setattr(state, "call", lambda *_a: _down(""))
    before = _all_writes(rest)
    capsys.readouterr()
    assert (_register if command == "register" else _stand_down)(rest, KEEP) == 2
    said = capsys.readouterr()
    assert "STATE_REQUIRED" in said.out and "goes on" not in said.out + said.err
    assert _all_writes(rest) == before


def test_another_campaign_is_not_judged_by_this_ledger(campaign: Path, rest: Any) -> None:
    assert _remove(campaign) == 0
    other = ["--campaign", "c2", "--cto-session", "session_two", "--pr", "3"]
    assert cto_claims.main(["label", "--repo", DROP, *other], rest=rest) == 0


def test_a_broken_ledger_stops_every_write(campaign: Path, rest: Any, capsys: Any) -> None:
    (campaign / cto_claims.DECISIONS_REL).write_text("{", encoding="utf-8")
    before = _writes(rest, KEEP)
    assert _register(rest, KEEP) == 2
    assert _writes(rest, KEEP) == before
    _refused(campaign, rest, capsys, "decisions.json")
