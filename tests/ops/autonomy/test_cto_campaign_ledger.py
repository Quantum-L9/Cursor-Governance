"""CTO-CAMPAIGN-LEDGER (campaign cg-consolidation-12-11): three registry/ledger defects.

1. Session identity. An adopted CTO's campaign.json can hold its local id (``cse_<x>`` or the
   host's local session uuid) while its registry claim holds the cross-session form
   (``session_<x>``). Ownership compared raw strings, so the CTO's own ledger mirror was
   refused as "a CTO edits only its own claim" (witness: State CTO
   session_017xwbxyyxdFBGRCfEpUi5q3, SCE/conformance registry mirror). Ownership now
   compares one canonical identity, the cross-session form.
2. Orphaned claim. A claim held by a session that no longer exists could not be taken over
   by anyone (witness: Quantum-L9/.github registry comment 7595595496, held by the
   unreachable session_01X2K62JEPCnCdPGWqxz7JPJ). ``reclaim`` takes it over only with
   verbatim not-found evidence for the predecessor AND a master or operator adoption record
   (directive id plus digest), and records both in the claim.
3. Tick noise. ``tick`` reported UNACKED forever for sends to lanes whose PR had merged or
   whose builder was archived, and AWAITING_AUDIT / RELAY-DUE in campaigns where no auditor
   runs (the master audits).

Every fixture is synthesised; nothing reaches GitHub.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_claims  # noqa: E402


def _load(name: str, filename: str) -> Any:
    module = sys.modules.get(name)
    if module is None:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return module


_adopt = _load("_l9_cto_registry_adopt_fixtures", "test_cto_registry_adopt.py")
_fx = _load("_l9_cto_campaign_fixtures_ledger", "test_cto_campaign.py")
gh = _fx.gh
GH = _fx.GH

REPOS = _adopt.REPOS
SCHEMA = _adopt.SCHEMA
OWNER_REFUSAL = _adopt.OWNER_REFUSAL
LOCAL_UUID = "030a3e77-1549-598a-a016-f0c020abad0e"
SUFFIX = "017xwbxyyxdFBGRCfEpUi5q3"


@pytest.fixture
def rest(monkeypatch: pytest.MonkeyPatch) -> Any:
    fake = _adopt.Router()
    monkeypatch.setattr(cto_campaign, "registry_rest", lambda: fake)
    return fake


@pytest.fixture
def host(monkeypatch: pytest.MonkeyPatch) -> None:
    """This process is the cloud session whose local id is LOCAL_UUID and remote cse_SUFFIX."""
    for name in (
        "CURSOR_SESSION_ID",
        "CLAUDE_SESSION_ID",
        "CURSOR_CONVERSATION_ID",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", LOCAL_UUID)
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", f"cse_{SUFFIX}")


# ================================================================ 1. canonical identity


@pytest.mark.parametrize(
    ("raw", "canonical"),
    [
        (f"session_{SUFFIX}", f"session_{SUFFIX}"),
        (f"cse_{SUFFIX}", f"session_{SUFFIX}"),
        (f"  cse_{SUFFIX} ", f"session_{SUFFIX}"),
        (LOCAL_UUID, f"session_{SUFFIX}"),  # this session's own local id
        ("ffffffff-0000-0000-0000-000000000000", "ffffffff-0000-0000-0000-000000000000"),
        ("s_new", "s_new"),
        ("cse_", "cse_"),
    ],
)
def test_canonical_session_is_the_cross_session_form(host: None, raw: str, canonical: str) -> None:
    assert cto_claims.canonical_session(raw) == canonical
    assert cto_campaign.canonical_session_id(raw) == canonical


def test_another_sessions_local_id_is_never_guessed(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without this host's remote id a local uuid stays as it is (L9-UNKNOWN-001)."""
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", LOCAL_UUID)
    monkeypatch.delenv("CLAUDE_CODE_REMOTE_SESSION_ID", raising=False)
    assert cto_claims.canonical_session(LOCAL_UUID) == LOCAL_UUID
    assert not cto_claims.same_session(LOCAL_UUID, f"session_{SUFFIX}")


def _adopted_campaign(ws: Path, rest: Any, local_id: str) -> None:
    """A campaign run by session_A, adopted by this host under its local id, whose registry
    claims already moved to the cross-session form (cto_claims adopt --cto-session session_X)."""
    _adopt._init(ws, "session_A")
    assert _adopt._ask(ws, "D1") == 0  # mirrored to the home repository
    cto_claims.put_decisions(  # and, by an earlier release, to the other: session_A owns both
        rest,
        repo=REPOS[1],
        campaign="c1",
        session="session_A",
        decisions=cto_campaign.load_decisions(ws)["decisions"],
        create=True,
    )
    assert _adopt._campaign(ws, "adopt", "--from", "session_A", "--cto-session", local_id) == 0
    for repo in REPOS:
        cto_claims.adopt(
            rest,
            repo=repo,
            campaign="c1",
            session=f"session_{SUFFIX}",
            from_session="session_A",
            campaign_record={
                "campaign": "c1",
                "cto_session": f"session_{SUFFIX}",
                "adopted_from": "session_A",
            },
        )


@pytest.mark.parametrize("local_id", [f"cse_{SUFFIX}", LOCAL_UUID])
def test_an_adopted_cto_mirrors_under_its_local_id(
    tmp_path: Path, rest: Any, host: None, local_id: str
) -> None:
    """Reproduction (before: MirrorError "a CTO edits only its own claim")."""
    _adopted_campaign(tmp_path, rest, local_id)
    assert _adopt._ask(tmp_path, "D2") == 0
    assert cto_campaign.push_ledger(tmp_path) == [REPOS[0]]
    for repo, ids in ((REPOS[0], ["D1", "D2"]), (REPOS[1], ["D1"])):
        doc = _adopt._doc(rest, repo)
        assert doc["cto_session"] == f"session_{SUFFIX}"
        assert [d["id"] for d in doc["decisions"]] == ids
        jsonschema.validate(doc, SCHEMA)


def test_adoption_records_the_canonical_form(tmp_path: Path, rest: Any, host: None) -> None:
    _adopt._init(tmp_path, "session_A")
    argv = ("adopt", "--from", "session_A", "--cto-session", LOCAL_UUID)
    assert _adopt._campaign(tmp_path, *argv) == 0
    document = cto_campaign.load_campaign(tmp_path)
    assert document["cto_session"] == f"session_{SUFFIX}"
    # Re-running the same adoption under the other spelling is the same no-op.
    assert (
        _adopt._campaign(tmp_path, "adopt", "--from", "session_A", "--cto-session", f"cse_{SUFFIX}")
        == 0
    )


def test_a_different_session_is_still_refused(tmp_path: Path, rest: Any, host: None) -> None:
    """Control: normalisation never makes a foreign claim one's own."""
    _adopted_campaign(tmp_path, rest, f"cse_{SUFFIX}")
    for repo in REPOS:
        with pytest.raises(cto_claims.ClaimsError, match=OWNER_REFUSAL):
            cto_claims.put_decisions(
                rest, repo=repo, campaign="c1", session="session_OTHER", decisions=[]
            )


# ================================================================ 2. orphaned-claim re-claim

DEAD = "session_01X2K62JEPCnCdPGWqxz7JPJ"
NEW = "session_01NewFoundationCto0000000"
NOT_FOUND = f'get_session {{"session_id": "{DEAD}"}} -> Error: session not found (HTTP 404)'
DIRECTIVE = "CTO DIRECTIVE M-RECLAIM-1: take campaign c1's claim over from the dead session"


def _adoption(**overrides: Any) -> dict[str, Any]:
    record = {
        "schema": cto_claims.RECLAIM_ADOPTION_SCHEMA,
        "kind": "master",
        "directive_id": "M-RECLAIM-1",
        "digest": "sha256:" + hashlib.sha256(DIRECTIVE.encode()).hexdigest(),
        "campaign": "c1",
        "from": DEAD,
        "to": NEW,
    }
    record.update(overrides)
    return record


def _orphan(rest: Any) -> None:
    _adopt._claim(rest, REPOS[0], DEAD)


def _reclaim(rest: Any, **overrides: Any) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "repo": REPOS[0],
        "campaign": "c1",
        "session": NEW,
        "from_session": DEAD,
        "evidence": NOT_FOUND,
        "evidence_source": "get_session",
        "adoption": _adoption(),
    }
    kwargs.update(overrides)
    return cto_claims.reclaim(rest, **kwargs)


def test_orphaned_claim_cannot_be_taken_today(rest: Any) -> None:
    """Reproduction: neither the owner edit nor adopt reaches an orphaned claim."""
    _orphan(rest)
    with pytest.raises(cto_claims.ClaimsError, match=OWNER_REFUSAL):
        cto_claims.put_decisions(rest, repo=REPOS[0], campaign="c1", session=NEW, decisions=[])
    with pytest.raises(cto_claims.ClaimsError, match="records no adoption"):
        cto_claims.adopt(
            rest,
            repo=REPOS[0],
            campaign="c1",
            session=NEW,
            from_session=DEAD,
            campaign_record={"campaign": "c1", "cto_session": NEW},
        )


def test_reclaim_with_both_proofs_writes_an_explicit_record(rest: Any) -> None:
    _orphan(rest)
    result = _reclaim(rest)
    assert result["grants_permission"] is False
    (doc,) = rest.repos[REPOS[0]].docs()
    jsonschema.validate(doc, SCHEMA)
    assert doc["cto_session"] == NEW
    assert [lane["lane"] for lane in doc["lanes"]] == ["L1"]  # lanes untouched
    (entry,) = doc["reclaims"]
    assert entry["from"] == DEAD and entry["to"] == NEW
    assert entry["evidence"] == {
        "source": "get_session",
        "text": NOT_FOUND,
        "sha256": hashlib.sha256(NOT_FOUND.encode()).hexdigest(),
    }
    assert entry["adoption"] == {
        "kind": "master",
        "directive_id": "M-RECLAIM-1",
        "digest": _adoption()["digest"],
    }
    assert doc["transfers"][-1]["from"] == DEAD and doc["transfers"][-1]["to"] == NEW
    # The claimant now owns it: its own mirror writes go through.
    cto_claims.put_decisions(rest, repo=REPOS[0], campaign="c1", session=NEW, decisions=[])


def _unchanged(rest: Any, before: dict[Any, str]) -> None:
    assert _adopt._bodies(rest) == before


@pytest.mark.parametrize(
    ("overrides", "why"),
    [
        ({"evidence": ""}, "unreachable"),
        ({"evidence": "   "}, "unreachable"),
        ({"evidence": f"get_session {DEAD} -> status idle"}, "not-found"),
        ({"evidence": "get_session session_SOMEONE_ELSE -> not found"}, "does not name"),
        ({"evidence_source": "a hunch"}, "source"),
        ({"evidence": NOT_FOUND + "x" * 5000}, "too long"),
    ],
)
def test_reclaim_refuses_without_unreachability_evidence(
    rest: Any, overrides: dict[str, Any], why: str
) -> None:
    _orphan(rest)
    before = _adopt._bodies(rest)
    with pytest.raises(cto_claims.ClaimsError, match=why):
        _reclaim(rest, **overrides)
    _unchanged(rest, before)


@pytest.mark.parametrize(
    ("adoption", "why"),
    [
        (None, "adoption record"),
        ({}, "adoption record"),
        (_adoption(kind="self"), "master or operator"),
        (_adoption(directive_id=""), "directive_id"),
        (_adoption(digest="abc"), "digest"),
        (_adoption(digest="sha256:" + "g" * 64), "digest"),
        (_adoption(directive_text="something else"), "does not match"),
        (_adoption(campaign="c2"), "campaign"),
        (_adoption(**{"from": "session_X"}), "from"),
        (_adoption(to="session_Y"), "to"),
        (_adoption(schema="l9.other/v1"), "schema"),
    ],
)
def test_reclaim_refuses_without_an_adoption_record(rest: Any, adoption: Any, why: str) -> None:
    _orphan(rest)
    before = _adopt._bodies(rest)
    with pytest.raises(cto_claims.ClaimsError, match=why):
        _reclaim(rest, adoption=adoption)
    _unchanged(rest, before)


def test_reclaim_accepts_a_matching_directive_text(rest: Any) -> None:
    _orphan(rest)
    _reclaim(rest, adoption=_adoption(kind="operator", directive_text=DIRECTIVE))
    (doc,) = rest.repos[REPOS[0]].docs()
    assert doc["reclaims"][0]["adoption"]["kind"] == "operator"


def test_reclaim_refuses_a_claim_the_predecessor_does_not_hold(rest: Any) -> None:
    _adopt._claim(rest, REPOS[0], "session_LIVE")
    before = _adopt._bodies(rest)
    with pytest.raises(cto_claims.ClaimsError, match="not .*" + DEAD):
        _reclaim(rest)
    _unchanged(rest, before)


def test_reclaim_refuses_a_missing_claim_and_a_self_reclaim(rest: Any) -> None:
    with pytest.raises(cto_claims.ClaimsError, match="no claim"):
        _reclaim(rest)
    _orphan(rest)
    with pytest.raises(cto_claims.ClaimsError, match="calling session"):
        _reclaim(rest, session=DEAD, adoption=_adoption(to=DEAD))


def test_reclaim_cli_reads_both_proofs_from_files(rest: Any, tmp_path: Path) -> None:
    _orphan(rest)
    evidence = tmp_path / "not-found.txt"
    evidence.write_text(NOT_FOUND, encoding="utf-8")
    adoption = tmp_path / "adoption.json"
    adoption.write_text(json.dumps(_adoption()), encoding="utf-8")
    argv = [
        "reclaim",
        "--repo",
        REPOS[0],
        "--campaign",
        "c1",
        "--cto-session",
        NEW,
        "--from",
        DEAD,
        "--evidence-source",
        "get_session",
        "--unreachable-evidence",
        str(evidence),
        "--adoption-record",
        str(adoption),
    ]
    assert cto_claims.main(argv, rest=rest) == 0
    (doc,) = rest.repos[REPOS[0]].docs()
    assert doc["cto_session"] == NEW
    # Without the adoption record the CLI refuses and writes nothing.
    _adopt._claim(rest, REPOS[1], DEAD)
    before = _adopt._bodies(rest)
    no_adoption = [a if a != REPOS[0] else REPOS[1] for a in argv[:-2]]
    assert cto_claims.main(no_adoption, rest=rest) != 0
    _unchanged(rest, before)


def test_claims_schema_declares_reclaims() -> None:
    assert "reclaims" in SCHEMA["properties"]


# ================================================================ 3. tick noise

T0 = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)
HEAD = _fx.SHA_A
AUDITOR = "session_auditor01"


@pytest.fixture
def ws(tmp_path: Path) -> Path:
    return tmp_path


def _campaign_with(ws: Path, gh: Any) -> None:
    """Lane L1 (builder s_one) on PR 7, lane L2 (builder s_two) on PR 8."""
    _fx._init(ws)
    assert _fx._cli(ws, "pool", "set", "--agent", "a", "--session", "s_one", "--pr", "7") == 0
    assert _fx._cli(ws, "pool", "set", "--agent", "b", "--session", "s_two", "--pr", "8") == 0
    gh.open(7)
    gh.open(8)


def _send(ws: Path, send_id: str, to: str, *, at: datetime, pr: str | None = None) -> None:
    cto_campaign.record_send(ws, send_id=send_id, to=to, kind="DIRECTIVE", pr=pr)
    document = cto_campaign.load_sends(ws)
    for entry in document["sends"]:
        if entry["id"] == send_id:
            entry["sent_at_utc"] = at.isoformat().replace("+00:00", "Z")
    cto_campaign._write_json(cto_campaign.sends_path(ws), document)


def _tick(ws: Path, *, at: datetime, children: Any = None, **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("audit_reader", lambda repo, pr, head: "MISSING")
    kwargs.setdefault("auditors", [AUDITOR])
    kwargs.setdefault("mode_path", ws / "MODE-without-the-key.yaml")
    return cto_campaign.tick(ws, children=children, now=at, **kwargs)


def _unacked(result: dict[str, Any]) -> list[str]:
    return [line for line in result["liveness"] if line.startswith("UNACKED")]


def _merge(gh: Any, pr: int) -> None:
    gh.pulls[pr] = {**gh.pulls[pr], "state": "merged", "merge_commit": "c" * 40}


def test_unacked_ages_out_once_the_lane_pr_is_merged_or_closed(ws: Path, gh: Any) -> None:
    _campaign_with(ws, gh)
    _send(ws, "M-1", "s_one", at=T0)  # lane L1 via the pool
    _send(ws, "M-2", "s_two", at=T0, pr=f"{GH}#8")  # names its PR
    # Control: lane L3's PR stays open, so its send keeps reporting.
    assert _fx._cli(ws, "pool", "set", "--agent", "c", "--session", "s_three", "--pr", "9") == 0
    gh.open(9)
    _send(ws, "M-3", "s_three", at=T0)
    later = T0 + timedelta(hours=1)
    before = _unacked(_tick(ws, at=later))
    assert len(before) == 3  # reproduction: every send reported
    _merge(gh, 7)
    gh.pulls[8] = {**gh.pulls[8], "state": "closed"}
    after = _tick(ws, at=later + timedelta(minutes=1))
    assert [line.split()[1] for line in _unacked(after)] == ["M-3"]  # live item still reports
    aged = [line for line in after["liveness"] if line.startswith("AGED_OUT")]
    assert sorted(line.split()[1] for line in aged) == ["M-1", "M-2"]
    ledger = {s["id"]: s for s in cto_campaign.load_sends(ws)["sends"]}
    assert "merged" in ledger["M-1"]["aged_out"]["why"]
    assert "closed" in ledger["M-2"]["aged_out"]["why"]
    assert "aged_out" not in ledger["M-3"]
    # Aged out once: not reported again on the next tick.
    third = _tick(ws, at=later + timedelta(minutes=2))
    assert not [line for line in third["liveness"] if line.startswith("AGED_OUT")]
    assert [line.split()[1] for line in _unacked(third)] == ["M-3"]


def test_unacked_ages_out_once_the_builder_is_archived(ws: Path, gh: Any) -> None:
    _campaign_with(ws, gh)
    _send(ws, "M-1", "s_one", at=T0)
    _send(ws, "M-2", "s_two", at=T0)
    children = {
        "data": [
            {"id": "s_one", "session_status": "SESSION_STATUS_ARCHIVED"},
            {"id": "s_two", "session_status": "SESSION_STATUS_IDLE"},
        ]
    }
    result = _tick(ws, at=T0 + timedelta(hours=1), children=children)
    assert [line.split()[1] for line in _unacked(result)] == ["M-2"]
    ledger = {s["id"]: s for s in cto_campaign.load_sends(ws)["sends"]}
    assert "archived" in ledger["M-1"]["aged_out"]["why"]


def test_an_unknown_pr_state_never_ages_a_send_out(ws: Path, gh: Any) -> None:
    """L9-UNKNOWN-001: an unreadable PR is not a closed PR."""
    _campaign_with(ws, gh)
    _send(ws, "M-1", "s_one", at=T0)
    del gh.pulls[7]
    result = _tick(ws, at=T0 + timedelta(hours=1))
    assert [line.split()[1] for line in _unacked(result)] == ["M-1"]


def test_no_auditor_campaign_suppresses_awaiting_audit_and_relay_due(ws: Path, gh: Any) -> None:
    _campaign_with(ws, gh)
    idle = {"data": [{"id": AUDITOR, "status": "idle", "status_bucket": "completed"}]}
    _tick(ws, at=T0, children=idle)
    before = _tick(ws, at=T0 + timedelta(hours=1), children=idle)
    assert before["awaiting_audit"] and before["relay_due"]  # reproduction
    assert _fx._cli(ws, "auditor", "none", "--reason", "the master audits") == 0
    after = _tick(ws, at=T0 + timedelta(hours=2), children=idle)
    assert after["awaiting_audit"] == [] and after["relay_due"] == []
    assert after["relay_due_entries"] == []
    assert after["audit_by"] == "master"
    assert any(line.startswith("AUDIT_BY_MASTER") for line in after["liveness"])
    # Suppression is of the relay lines only: the heads are still recorded as unaudited.
    assert after["pending_audit"] and after["stoppable"] is False
    # The ready gate is unchanged: no campaign auditor is registered either way.
    assert cto_campaign.registered_auditors(ws) == []


def test_registering_an_auditor_again_restores_the_lines(ws: Path, gh: Any) -> None:
    """Control: live audit relay still reports when an auditor runs."""
    _campaign_with(ws, gh)
    idle = {"data": [{"id": AUDITOR, "status": "idle", "status_bucket": "completed"}]}
    assert _fx._cli(ws, "auditor", "none", "--reason", "the master audits") == 0
    assert _fx._cli(ws, "auditor", "set", "--session", AUDITOR) == 0
    _tick(ws, at=T0, children=idle)
    result = _tick(ws, at=T0 + timedelta(hours=1), children=idle)
    assert result["awaiting_audit"] and result["relay_due"]
    assert result["audit_by"] == "auditor"


def test_auditor_none_needs_a_reason(ws: Path, gh: Any) -> None:
    _campaign_with(ws, gh)
    with pytest.raises(cto_campaign.CampaignError, match="reason"):
        cto_campaign.set_no_auditor(ws, reason=" ")
