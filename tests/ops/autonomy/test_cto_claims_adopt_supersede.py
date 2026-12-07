"""T1: a reporting CTO adopts lanes of its master's claim; a superseded record is released.

Gaps from registry issue #1198 (campaign scu-2026-12):
1. a reporting CTO that already runs its own campaign had no path to take named lanes of its
   master's claim (``adopt`` needs ``cto_campaign.py adopt``, which refuses that CTO);
2. a claim record superseded by a renamed campaign of the same CTO session could not be
   released, because ``release`` demands each child's stood-down line.

Every test uses test_cto_claims.py's in-memory REST fake; nothing reaches GitHub.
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
import session_role  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
MASTER = "session_master"
REPORTING = "session_reporting"
OTHER = "session_other"
SCHEMA = json.loads(cto_claims.CLAIMS_SCHEMA_PATH.read_text(encoding="utf-8"))
STOOD = "CTO-STATUS: stood-down (nothing unpushed)"


def _fakes() -> Any:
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


def _now() -> str:
    return "2026-12-06T00:30:00Z"


@pytest.fixture
def rest() -> Any:
    return _fakes().FakeRest()


def _register(rest: Any, campaign: str, session: str, lane: str, paths: list[str], **kw: Any):
    return cto_claims.register(
        rest, repo=REPO, campaign=campaign, session=session, lane=lane, paths=paths, now=_now, **kw
    )


def _doc(rest: Any, campaign: str) -> dict[str, Any]:
    docs = [d for d in rest.docs() if d["campaign"] == campaign]
    assert len(docs) == 1, docs
    jsonschema.validate(docs[0], SCHEMA)
    return docs[0]


def _role(session: str = REPORTING, master: str = MASTER) -> dict[str, Any]:
    return {
        "schema": session_role.SCHEMA,
        "role": "cto",
        "session_id": session,
        "cto_session": master,
    }


def _campaign(campaign: str = "scu-2026-12-governance", session: str = REPORTING) -> dict:
    return {"campaign": campaign, "cto_session": session}


def _adopt(rest: Any, **kw: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "repo": REPO,
        "campaign": "scu-2026-12-governance",
        "session": REPORTING,
        "from_campaign": "scu-2026-12",
        "lanes": ["A1"],
        "role_record": _role(),
        "campaign_record": _campaign(),
        "now": _now,
    }
    args.update(kw)
    return cto_claims.adopt_lanes(rest, **args)


def _master_claim(rest: Any) -> None:
    _register(rest, "scu-2026-12", MASTER, "A1", ["ops/autonomy/architect_mode.py"], pr=1524)
    _register(rest, "scu-2026-12", MASTER, "X9", ["semantics/**"])


# --- adopt-lanes -----------------------------------------------------------------------------


def test_reporting_cto_adopts_named_lanes_of_its_masters_claim(rest: Any) -> None:
    _master_claim(rest)
    _register(rest, "scu-2026-12-governance", REPORTING, "P5", ["ops/autonomy/cto_mode.py"])
    result = _adopt(rest)
    assert result["grants_permission"] is False and result["advisory"] is True
    assert result["lanes"] == ["A1"] and result["from_campaign"] == "scu-2026-12"
    mine = _doc(rest, "scu-2026-12-governance")
    master = _doc(rest, "scu-2026-12")
    assert [row["lane"] for row in mine["lanes"]] == ["P5", "A1"]
    moved = next(row for row in mine["lanes"] if row["lane"] == "A1")
    assert moved == {
        "lane": "A1",
        "paths": ["ops/autonomy/architect_mode.py"],
        "pr": 1524,
        "state": "published",
    }
    assert [row["lane"] for row in master["lanes"]] == ["X9"]
    assert master["cto_session"] == MASTER and mine["cto_session"] == REPORTING
    entry = {"from": MASTER, "to": REPORTING, "time": _now()}
    assert mine["transfers"] == [entry] and master["transfers"] == [entry]
    assert "stood_down" not in moved


def test_adopt_creates_the_receiving_record_when_absent(rest: Any) -> None:
    _master_claim(rest)
    _adopt(rest)
    assert [row["lane"] for row in _doc(rest, "scu-2026-12-governance")["lanes"]] == ["A1"]


@pytest.mark.parametrize(
    ("kw", "reason"),
    [
        ({"role_record": _role(master=OTHER)}, "ADOPT_NOT_REPORTING_TO_HOLDER"),
        ({"role_record": None}, "ADOPT_NOT_A_REPORTING_CTO"),
        (
            {"role_record": {**_role(), "role": "swarm_child"}},
            "ADOPT_NOT_A_REPORTING_CTO",
        ),
        ({"role_record": _role(session=OTHER)}, "ADOPT_NOT_A_REPORTING_CTO"),
        ({"role_record": _role(master=REPORTING)}, "ADOPT_NOT_A_REPORTING_CTO"),
        ({"campaign_record": _campaign(session=OTHER)}, "campaign record names"),
        ({"lanes": ["NOPE"]}, "has no lane"),
        ({"lanes": []}, "distinct --lanes"),
        ({"from_campaign": "scu-2026-12-governance"}, "is this campaign"),
    ],
)
def test_adopt_is_refused_by_name_and_writes_nothing(rest: Any, kw: dict, reason: str) -> None:
    _master_claim(rest)
    before = json.dumps(rest.docs(), sort_keys=True)
    with pytest.raises(cto_claims.ClaimsError, match=reason):
        _adopt(rest, **kw)
    assert json.dumps(rest.docs(), sort_keys=True) == before


def test_adopt_refuses_a_released_lane_and_a_lane_name_clash(rest: Any) -> None:
    _master_claim(rest)
    cto_claims.release(
        rest, repo=REPO, campaign="scu-2026-12", session=MASTER, lane="A1",
        stood_down={"A1": STOOD}, now=_now,
    )  # fmt: skip
    with pytest.raises(cto_claims.ClaimsError, match="are released"):
        _adopt(rest)
    _register(rest, "scu-2026-12-governance", REPORTING, "X9", ["docs/x.md"])
    with pytest.raises(cto_claims.ClaimsError, match="already has lane"):
        _adopt(rest, lanes=["X9"])


def test_adopt_lanes_cli_reads_the_role_record_and_campaign(
    rest: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    _master_claim(rest)
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    session_role.register_cto(MASTER, session_id=REPORTING)
    cto_campaign.init_campaign(
        tmp_path,
        campaign="scu-2026-12-governance",
        cto_session=REPORTING,
        repos=[REPO],
        train=None,
        cadence_min=30,
        force=False,
    )
    argv = [
        "adopt-lanes", "--repo", REPO, "--campaign", "scu-2026-12-governance",
        "--cto-session", REPORTING, "--from-campaign", "scu-2026-12", "--lanes", "A1",
        "--workspace", str(tmp_path),
    ]  # fmt: skip
    assert cto_claims.main(argv, rest=rest) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["transfer"] == {"from": MASTER, "to": REPORTING, "time": out["transfer"]["time"]}
    # A CTO whose role record reports to someone else is refused through the CLI too.
    # A reparent now needs a recorded operator instruction (PR-P2 F2), so the fixture writes
    # the other reporting line as a fresh registration.
    session_role.record_path(REPORTING).unlink()
    session_role.register_cto(OTHER, session_id=REPORTING)
    argv[argv.index("A1")] = "X9"
    assert cto_claims.main(argv, rest=rest) == 2
    assert "ADOPT_NOT_REPORTING_TO_HOLDER" in json.loads(capsys.readouterr().out)["error"]


# --- release --superseded-by -----------------------------------------------------------------


def _superseded_pair(rest: Any) -> None:
    _register(rest, "scu-2026-12-gov", REPORTING, "A1", ["ops/autonomy/architect_mode.py"])
    _register(rest, "scu-2026-12-gov", REPORTING, "G1", ["governance/cto-mode/MODE.yaml"])
    _register(rest, "scu-2026-12-governance", REPORTING, "A1", ["ops/autonomy/architect_mode.py"])
    _register(rest, "scu-2026-12-governance", REPORTING, "G", ["governance/**"])


def _supersede(rest: Any, **kw: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "repo": REPO,
        "campaign": "scu-2026-12-gov",
        "session": REPORTING,
        "superseded_by": "scu-2026-12-governance",
        "reason": "renamed to scu-2026-12-governance; same lanes and paths",
        "now": _now,
    }
    args.update(kw)
    return cto_claims.release(rest, **args)


def test_superseded_record_is_released_without_a_stood_down_line(rest: Any) -> None:
    _superseded_pair(rest)
    result = _supersede(rest)
    assert result["released"] == ["A1", "G1"]
    assert result["superseded_by"]["campaign"] == "scu-2026-12-governance"
    assert result["superseded_by"]["cto_session"] == REPORTING
    assert result["superseded_by"]["reason"].startswith("renamed")
    old = _doc(rest, "scu-2026-12-gov")
    assert {row["state"] for row in old["lanes"]} == {"released"}
    assert not any("stood_down" in row for row in old["lanes"])
    assert {row["state"] for row in _doc(rest, "scu-2026-12-governance")["lanes"]} != {"released"}


@pytest.mark.parametrize(
    ("setup", "kw", "reason"),
    [
        (None, {"reason": ""}, "needs --reason"),
        (None, {"superseded_by": "scu-2026-12-gov"}, "another campaign"),
        (None, {"superseded_by": "absent"}, "has no claim"),
        (None, {"stood_down": {"A1": STOOD}}, "takes no --stood-down"),
        ("foreign", {"superseded_by": "foreign"}, "SUPERSEDING_CAMPAIGN_NOT_THIS_SESSION"),
        ("narrow", {"superseded_by": "narrow"}, "SUPERSEDING_CAMPAIGN_DOES_NOT_COVER"),
        ("released", {"superseded_by": "released"}, "SUPERSEDING_CAMPAIGN_DOES_NOT_COVER"),
    ],
)
def test_supersession_is_refused_by_name_and_writes_nothing(
    rest: Any, setup: str | None, kw: dict, reason: str
) -> None:
    _superseded_pair(rest)
    if setup == "foreign":
        _register(rest, "foreign", OTHER, "W", ["**"])
    elif setup == "narrow":
        _register(rest, "narrow", REPORTING, "A1", ["ops/autonomy/architect_mode.py"])
    elif setup == "released":
        _register(rest, "released", REPORTING, "W", ["**"])
        cto_claims.release(
            rest, repo=REPO, campaign="released", session=REPORTING, lane="W",
            stood_down={"W": STOOD}, now=_now,
        )  # fmt: skip
    before = json.dumps(rest.docs(), sort_keys=True)
    with pytest.raises(cto_claims.ClaimsError, match=reason):
        _supersede(rest, **kw)
    assert json.dumps(rest.docs(), sort_keys=True) == before


def test_plain_release_still_requires_each_stood_down_line(rest: Any) -> None:
    _superseded_pair(rest)
    with pytest.raises(cto_claims.ClaimsError, match="stood-down"):
        cto_claims.release(rest, repo=REPO, campaign="scu-2026-12-gov", session=REPORTING, now=_now)
    with pytest.raises(cto_claims.ClaimsError, match="only with --superseded-by"):
        cto_claims.release(
            rest, repo=REPO, campaign="scu-2026-12-gov", session=REPORTING,
            stood_down={"A1": STOOD, "G1": STOOD}, reason="x", now=_now,
        )  # fmt: skip


def test_release_cli_takes_superseded_by_and_reason(
    rest: Any, capsys: pytest.CaptureFixture
) -> None:
    _superseded_pair(rest)
    argv = [
        "release", "--repo", REPO, "--campaign", "scu-2026-12-gov",
        "--cto-session", REPORTING, "--superseded-by", "scu-2026-12-governance",
        "--reason", "renamed campaign",
    ]  # fmt: skip
    assert cto_claims.main(argv, rest=rest) == 0
    assert json.loads(capsys.readouterr().out)["superseded_by"]["reason"] == "renamed campaign"


@pytest.mark.parametrize(
    ("cover", "path", "expected"),
    [
        ("governance/**", "governance/cto-mode/MODE.yaml", True),
        ("governance/", "governance/cto-mode/**", True),
        ("governance/cto-mode/*.yaml", "governance/cto-mode/MODE.yaml", True),
        ("governance/cto-mode/*.yaml", "governance/**", False),
        ("ops/**", "governance/x.yaml", False),
        ("ops/a.py", "ops/a.py", True),
    ],
)
def test_coverage_is_conservative(cover: str, path: str, expected: bool) -> None:
    assert cto_claims._covers(cover, path) is expected
