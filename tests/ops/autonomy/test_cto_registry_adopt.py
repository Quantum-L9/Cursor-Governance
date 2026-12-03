"""GV2-05: the registry mirror works for a new and for a successor CTO.

Every test uses test_cto_claims.py's in-memory REST client; nothing here
reaches GitHub, and the real registry issue is never written.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_claims  # noqa: E402

REPOS = ("Quantum-L9/Cursor-Governance", "Quantum-L9/other")
SCHEMA = json.loads(cto_claims.CLAIMS_SCHEMA_PATH.read_text(encoding="utf-8"))
CAMPAIGN_SCHEMA = json.loads(cto_claims.CAMPAIGN_SCHEMA_PATH.read_text(encoding="utf-8"))
OWNER_REFUSAL = "a CTO edits only its own claim"


def _fakes() -> Any:
    """test_cto_claims.py's FakeRest, loaded by path (one fake, not two)."""
    name = "_l9_cto_claims_fakes"
    module = sys.modules.get(name)
    if module is None:
        path = Path(__file__).resolve().parent / "test_cto_claims.py"
        spec = importlib.util.spec_from_file_location(name, path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return module


class Router:
    """One in-memory registry per repository; FakeRest itself ignores the repo."""

    def __init__(self) -> None:
        self.repos: dict[str, Any] = {}

    def _fake(self, path: str) -> Any:
        owner, name = path.split("/")[1:3]
        return self.repos.setdefault(f"{owner}/{name}", _fakes().FakeRest())

    def get(self, path: str) -> Any:
        return self._fake(path).get(path)

    def send(self, method: str, path: str, body: dict[str, Any]) -> Any:
        return self._fake(path).send(method, path, body)

    @property
    def comments(self) -> dict[tuple[str, int], dict[str, Any]]:
        return {(r, cid): c for r, f in self.repos.items() for cid, c in f.comments.items()}


@pytest.fixture
def rest(monkeypatch: pytest.MonkeyPatch) -> Router:
    fake = Router()
    monkeypatch.setattr(cto_campaign, "registry_rest", lambda: fake)
    return fake


@pytest.fixture
def ws(tmp_path: Path) -> Path:
    return tmp_path


def _campaign(ws: Path, *argv: str) -> int:
    return cto_campaign.main(["--workspace", str(ws), *argv])


def _init(ws: Path, session: str = "session_A") -> None:
    argv = ["init", "--campaign", "c1", "--cto-session", session]
    for repo in REPOS:
        argv += ["--repo", repo]
    assert _campaign(ws, *argv) == 0


def _ask(ws: Path, decision_id: str) -> int:
    return _campaign(
        ws, "decide", "ask", "--id", decision_id, "--question", "Ship?", "--option", "A:yes"
    )


def _doc(rest: Router, repo: str) -> dict[str, Any]:
    assert cto_claims.read_records(rest, repo=repo, campaign="c1")["status"] == "ok"
    (doc,) = [d for d in rest.repos[repo].docs() if d["campaign"] == "c1"]
    assert doc["repo"] == repo
    return doc


def _bodies(rest: Router) -> dict[tuple[str, int], str]:
    return {key: c["body"] for key, c in rest.comments.items()}


def _claims_adopt(rest: Any, ws: Path, repo: str, session: str, frm: str) -> int:
    return cto_claims.main(
        [
            "adopt",
            "--repo",
            repo,
            "--campaign",
            "c1",
            "--cto-session",
            session,
            "--from",
            frm,
            "--workspace",
            str(ws),
        ],
        rest=rest,
    )


def _claim(rest: Any, repo: str, session: str) -> None:
    cto_claims.register(
        rest, repo=repo, campaign="c1", session=session, lane="L1", paths=["ops/x.py"]
    )


# ------------------------------------------------------------ first mirror creates


def test_first_decision_creates_the_record_on_every_repository(ws: Path, rest: Any) -> None:
    _init(ws)
    assert _ask(ws, "D1") == 0
    assert cto_campaign.push_ledger(ws) == list(REPOS)
    local = cto_campaign.load_decisions(ws)["decisions"]
    for repo in REPOS:
        doc = _doc(rest, repo)
        assert doc["cto_session"] == "session_A"
        assert doc["lanes"] == []
        assert doc["decisions"] == local
        jsonschema.validate(doc, SCHEMA)


def test_created_record_is_not_duplicated_by_later_mirrors(ws: Path, rest: Any) -> None:
    _init(ws)
    assert _ask(ws, "D1") == 0
    assert _ask(ws, "D2") == 0
    for repo in REPOS:
        assert [d["id"] for d in _doc(rest, repo)["decisions"]] == ["D1", "D2"]
    assert len(rest.comments) == len(REPOS)


def test_mirror_still_refuses_a_record_owned_by_another_session(ws: Path, rest: Any) -> None:
    _init(ws)
    for repo in REPOS:
        _claim(rest, repo, "session_C")
    before = _bodies(rest)
    assert _ask(ws, "D1") == 4  # local answer kept, mirror refused
    assert [d["id"] for d in cto_campaign.load_decisions(ws)["decisions"]] == ["D1"]
    assert _bodies(rest) == before


def test_put_decisions_without_create_still_needs_a_claim(rest: Any) -> None:
    with pytest.raises(cto_claims.ClaimsError, match="has no claim"):
        cto_claims.put_decisions(
            rest, repo=REPOS[0], campaign="c1", session="session_A", decisions=[]
        )
    assert rest.comments == {}


# ------------------------------------------------------------ adoption


def test_campaign_adopt_records_the_handoff(ws: Path) -> None:
    _init(ws)
    assert _campaign(ws, "adopt", "--from", "session_A", "--cto-session", "session_B") == 0
    document = cto_campaign.load_campaign(ws)
    assert (document["cto_session"], document["adopted_from"]) == ("session_B", "session_A")
    jsonschema.validate(document, CAMPAIGN_SCHEMA)
    # the same adoption again is a no-op; adopting from anyone else is refused
    assert _campaign(ws, "adopt", "--from", "session_A", "--cto-session", "session_B") == 0
    assert _campaign(ws, "adopt", "--from", "session_X", "--cto-session", "session_Y") == 1
    assert cto_campaign.load_campaign(ws)["cto_session"] == "session_B"


def test_successor_adopts_each_claim_and_mirrors(ws: Path, rest: Any) -> None:
    _init(ws, "session_A")
    for repo in REPOS:
        _claim(rest, repo, "session_A")
    assert _ask(ws, "D1") == 0
    assert _campaign(ws, "adopt", "--from", "session_A", "--cto-session", "session_B") == 0
    assert _ask(ws, "D2") == 4  # B does not own the claims yet
    for repo in REPOS:
        assert _claims_adopt(rest, ws, repo, "session_B", "session_A") == 0
        doc = _doc(rest, repo)
        assert doc["cto_session"] == "session_B"
        assert len(doc["transfers"]) == 1
        (entry,) = doc["transfers"]
        assert (entry["from"], entry["to"]) == ("session_A", "session_B") and entry["time"]
        assert [row["lane"] for row in doc["lanes"]] == ["L1"]  # lanes travel with the claim
        jsonschema.validate(doc, SCHEMA)
    assert cto_campaign.push_ledger(ws) == list(REPOS)
    for repo in REPOS:
        assert [d["id"] for d in _doc(rest, repo)["decisions"]] == ["D1", "D2"]


def test_second_handoff_appends_to_the_history(ws: Path, rest: Any) -> None:
    _init(ws, "session_A")
    repo = REPOS[0]
    _claim(rest, repo, "session_A")
    assert _campaign(ws, "adopt", "--from", "session_A", "--cto-session", "session_B") == 0
    assert _claims_adopt(rest, ws, repo, "session_B", "session_A") == 0
    assert _campaign(ws, "adopt", "--from", "session_B", "--cto-session", "session_C") == 0
    assert _claims_adopt(rest, ws, repo, "session_C", "session_B") == 0
    transfers = _doc(rest, repo)["transfers"]
    assert [(t["from"], t["to"]) for t in transfers] == [
        ("session_A", "session_B"),
        ("session_B", "session_C"),
    ]


def _campaign_record(ws: Path, session: str, adopted_from: str | None) -> None:
    _init(ws, session)
    if adopted_from is not None:
        document = cto_campaign.load_campaign(ws)
        document["adopted_from"] = adopted_from
        cto_campaign.save_campaign(ws, document)


@pytest.mark.parametrize(
    ("adopted_from", "owner", "reason"),
    [
        (None, "session_A", "records no adoption"),
        ("session_X", "session_A", "records adopted_from session_X"),
        ("session_A", "session_C", "belongs to cto_session session_C"),
    ],
)
def test_adopt_is_refused_without_a_matching_handoff(
    ws: Path,
    rest: Any,
    capsys: pytest.CaptureFixture[str],
    adopted_from: str | None,
    owner: str,
    reason: str,
) -> None:
    repo = REPOS[0]
    _campaign_record(ws, "session_B", adopted_from)
    _claim(rest, repo, owner)
    before = _bodies(rest)
    capsys.readouterr()
    assert _claims_adopt(rest, ws, repo, "session_B", "session_A") == 2
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "error" and reason in result["error"]
    assert _bodies(rest) == before


def test_adopt_is_refused_when_the_campaign_record_names_another_cto(ws: Path, rest: Any) -> None:
    repo = REPOS[0]
    _campaign_record(ws, "session_Z", "session_A")
    _claim(rest, repo, "session_A")
    before = _bodies(rest)
    with pytest.raises(cto_claims.ClaimsError, match="not the calling session"):
        cto_claims.adopt(
            rest,
            repo=repo,
            campaign="c1",
            session="session_B",
            from_session="session_A",
            campaign_record=cto_campaign.load_campaign(ws),
        )
    assert _bodies(rest) == before


def test_adopt_without_a_campaign_file_is_refused(tmp_path: Path, rest: Any) -> None:
    _claim(rest, REPOS[0], "session_A")
    before = _bodies(rest)
    assert _claims_adopt(rest, tmp_path, REPOS[0], "session_B", "session_A") == 2
    assert _bodies(rest) == before


def test_non_owner_write_without_adoption_keeps_the_existing_refusal(rest: Any) -> None:
    repo = REPOS[0]
    _claim(rest, repo, "session_A")
    before = _bodies(rest)
    with pytest.raises(cto_claims.ClaimsError, match=OWNER_REFUSAL):
        cto_claims.put_decisions(
            rest, repo=repo, campaign="c1", session="session_B", decisions=[], create=True
        )
    with pytest.raises(cto_claims.ClaimsError, match=OWNER_REFUSAL):
        cto_claims.register(
            rest, repo=repo, campaign="c1", session="session_B", lane="L2", paths=["a.py"]
        )
    assert _bodies(rest) == before


# ------------------------------------------------------------ schema


def _record_with(transfers: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema": "l9.cto-claims/v2",
        "campaign": "c1",
        "cto_session": "session_B",
        "repo": REPOS[0],
        "base": "main",
        "lanes": [],
        "transfers": transfers,
        "updated_at": "2026-12-03T00:00:00Z",
    }


def test_schema_accepts_a_transfer_history() -> None:
    entry = {"from": "session_A", "to": "session_B", "time": "2026-12-03T00:00:00Z"}
    jsonschema.validate(_record_with([entry]), SCHEMA)


@pytest.mark.parametrize("missing", ["from", "to", "time"])
def test_schema_rejects_a_transfer_entry_missing_a_field(missing: str) -> None:
    entry = {"from": "session_A", "to": "session_B", "time": "2026-12-03T00:00:00Z"}
    del entry[missing]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(_record_with([entry]), SCHEMA)
