"""ADR-0065: modes and host bindings keep working while bundles wait to be rebuilt.

The verifier is a stand-in that reports STALE at the real authority root and a chosen verdict
at the earlier snapshot; ``judge_at_prior_release`` hands it that snapshot. The walk itself is
covered in tests/tools/authority/test_prior_release.py.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO), str(REPO / "ops" / "autonomy")]

import host_binding  # noqa: E402
import planner_mode  # noqa: E402
import projection_mode as pm  # noqa: E402

from ops.scripts import operating_plane_v2_projection as plane  # noqa: E402
from tools.authority import prior_release  # noqa: E402
from tools.authority.verify_coding_projection import Unobserved  # noqa: E402

ROOT, SNAPSHOT = Path("/authority-now"), Path("/authority-before")
SID = "prior-release-session"
PRIOR = prior_release.PriorRelease("v1.0.0", "a" * 40, ("v1.1.0",))
MODES = ["architect", "auditor", "coding-agent", "cto", "meta-planner", "planner"]
CONTRACTS = {name: pm.ProjectionMode(name).load_contract() for name in MODES}


def _earlier(behind: str, at_prior: str, calls: list[str] | None = None) -> pm.Verify:
    """STALE now and *at_prior* before, for the binding file *behind*; all others admitted."""

    def verify(binding: Path, root: Path | None) -> dict[str, Any]:
        if calls is not None:
            calls.append(binding.name)
        if binding.name != behind:
            return {"status": pm.ADMITTED, "reason": "ADMITTED"}
        status = at_prior if root == SNAPSHOT else "STALE"
        return {"status": status, "reason": f"{status} here"}

    return verify


@pytest.fixture(autouse=True)
def snapshot(monkeypatch: pytest.MonkeyPatch) -> None:
    def judge_at_prior_release(root: Path | None, *, judge: Any, **_: Any) -> Any:
        assert root == ROOT
        outcome, verdict = judge(SNAPSHOT)
        return (PRIOR, verdict) if outcome == "admitted" else None

    monkeypatch.setattr(prior_release, "judge_at_prior_release", judge_at_prior_release)
    monkeypatch.setattr(plane, "judge_at_prior_release", judge_at_prior_release)
    monkeypatch.setattr(pm, "resolve_authority", lambda *_: ROOT)
    monkeypatch.setattr(host_binding, "resolve_authority", lambda *_: ROOT)


def _mode(name: str, workspace: Path, verify: pm.Verify) -> dict[str, Any]:
    mode = pm.ProjectionMode(name)
    mode.request(workspace, session_id=SID)
    return mode.evaluate(workspace, verify=verify, session_id=SID)


def _first(name: str) -> tuple[str, str]:
    entry = CONTRACTS[name]["selection"]["projections"][0]
    return entry["ref"], Path(entry["binding"]).name


@pytest.mark.parametrize("name", MODES)
def test_every_mode_stays_active_and_says_what_it_is_behind(name: str, tmp_path: Path) -> None:
    ref, binding = _first(name)
    report = _mode(name, tmp_path, _earlier(binding, pm.ADMITTED))
    assert (report["mode"], report["blockers"]) == ("ACTIVE", [])
    assert [item["ref"] for item in report["rebind_pending"]] == [ref]
    assert report["rebind_pending"][0]["admitted_release"] == "v1.0.0"
    assert report["rebind_pending"][0]["newer_releases"] == ["v1.1.0"]
    loaded = {item["ref"]: item for item in report["load"]}
    assert len(loaded) == len(CONTRACTS[name]["selection"]["projections"])
    assert [r for r, item in loaded.items() if item.get("rebind_pending")] == [ref]
    status = {item["ref"]: item["status"] for item in report["projections"]}
    assert status[ref] == pm.ADMITTED_PRIOR_RELEASE


@pytest.mark.parametrize("name", MODES)
@pytest.mark.parametrize("at_prior", ["STALE", "REJECTED", "BLOCKED", "NOT_ADMITTED"])
def test_a_bundle_the_earlier_release_does_not_admit_still_blocks(
    name: str, at_prior: str, tmp_path: Path
) -> None:
    ref, binding = _first(name)
    report = _mode(name, tmp_path, _earlier(binding, at_prior))
    assert (report["mode"], report["load"]) == ("BLOCKED", [])
    assert [(b["ref"], b["status"]) for b in report["blockers"]] == [(ref, "STALE")]
    assert "rebind_pending" not in report


@pytest.mark.parametrize("status", ["REJECTED", "BLOCKED", "BUNDLE_VERIFIED", "NOT_ADMITTED"])
def test_only_a_stale_verdict_is_asked_again(status: str) -> None:
    calls: list[Path | None] = []

    def verify(_binding: Path, root: Path | None) -> dict[str, Any]:
        calls.append(root)
        return {"status": status, "reason": status}

    binding = REPO / CONTRACTS["cto"]["selection"]["projections"][0]["binding"]
    assert pm.loadable_verdict(binding, ROOT, verify)["status"] == status
    assert calls == [ROOT]


def test_a_current_mode_reports_nothing_pending(tmp_path: Path) -> None:
    report = _mode("cto", tmp_path, _earlier("none", pm.ADMITTED))
    assert report["mode"] == "ACTIVE"
    assert "rebind_pending" not in report


def test_an_authority_that_cannot_be_read_blocks_and_says_why(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unreadable(*_: Any, **__: Any) -> None:
        raise Unobserved("resolver unavailable")

    monkeypatch.setattr(prior_release, "judge_at_prior_release", unreadable)
    report = _mode("cto", tmp_path, _earlier(_first("cto")[1], pm.ADMITTED))
    assert report["mode"] == "BLOCKED"
    assert "earlier release not checked: resolver unavailable" in report["blockers"][0]["reason"]


def test_a_planner_conditional_projection_loads_at_the_release_before(tmp_path: Path) -> None:
    entry = planner_mode.check_conditional(planner_mode.MODE.load_contract())[0]
    planner_mode.MODE.request(tmp_path, session_id=SID)
    report = planner_mode.conditional_load(
        tmp_path,
        entry["ref"],
        "a stated need",
        session_id=SID,
        verify=_earlier(Path(entry["binding"]).name, pm.ADMITTED),
    )
    assert report["status"] == "LOADED"
    assert report["load"]["rebind_pending"]["admitted_release"] == "v1.0.0"


# --- the default binding every session gets -------------------------------------------------


def _base(pending: bool) -> host_binding.VerifyBase:
    def verify_base(_base: Any, _ws: Any, _root: Any) -> dict[str, Any]:
        result = {"status": "CURRENT", "reason": "r", "authority_main": "b" * 40}
        return {**result, **({"rebind_pending": PRIOR.as_dict()} if pending else {})}

    return verify_base


def test_a_session_is_bound_with_one_note_per_projection_behind() -> None:
    contract = host_binding.load_contract(host_binding.contract_path("claude-code"))
    domain = next(d for d in contract["domains"] if d["activation"] == "always")
    report = host_binding.evaluate(
        "claude-code",
        verify=_earlier(Path(domain["binding"]).name, pm.ADMITTED),
        verify_base=_base(pending=True),
    )
    assert (report["status"], report["blockers"]) == ("BOUND", [])
    text = host_binding.line(report)
    assert text.count("NOTE:") == 2
    assert text.count("is read at v1.0.0, behind v1.1.0") == 2
    # The read command the session is given must accept what the binding accepted.
    assert "--allow-prior-release" in report["default"]["read"]


def test_a_current_session_is_not_offered_an_earlier_release() -> None:
    report = host_binding.evaluate(
        "claude-code", verify=_earlier("none", pm.ADMITTED), verify_base=_base(pending=False)
    )
    assert "NOTE:" not in host_binding.line(report)
    assert "--allow-prior-release" not in report["default"]["read"]


# --- the operating plane adapter ------------------------------------------------------------


@pytest.fixture
def adapter(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    seen = {"prior": "CURRENT"}

    def classify(*, authority_root: Path | None = None, **_: Any) -> dict[str, Any]:
        if authority_root == SNAPSHOT:
            return plane._status(seen["prior"], "x", projection={"law": "one"})
        return plane._status("REJECTED", "STALE NOT_CURRENT_AT_ADMITTED_HEAD")

    monkeypatch.setattr(plane, "classify", classify)
    monkeypatch.setattr(plane, "_authority", lambda *_: (ROOT, []))
    return seen


def test_the_adapter_reads_the_earlier_release_only_when_asked(
    adapter: dict[str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    # CI runs the adapter without the option and must keep failing on a bundle left behind.
    assert plane.main(["--mode", "admitted"]) == plane.EXIT["REJECTED"]
    assert "rebind_pending" not in json.loads(capsys.readouterr().out)
    assert plane.main(["--mode", "admitted", "--allow-prior-release"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["projection"] == {"law": "one"}
    assert report["rebind_pending"]["newer_releases"] == ["v1.1.0"]


@pytest.mark.parametrize("prior", ["REJECTED", "BLOCKED", "UNVERIFIED", "BOUND"])
def test_the_adapter_still_refuses_what_the_earlier_release_refuses(
    adapter: dict[str, str], prior: str, capsys: pytest.CaptureFixture[str]
) -> None:
    adapter["prior"] = prior
    assert plane.main(["--allow-prior-release"]) == plane.EXIT["REJECTED"]
    assert "projection" not in json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("extra", [["--expect-main", "c" * 40], ["--mode", "candidate"]])
def test_the_adapter_option_cannot_be_combined_with_a_ci_pin(extra: list[str]) -> None:
    with pytest.raises(SystemExit) as refused:
        plane.main(["--allow-prior-release", *extra])
    assert refused.value.code == 2


def test_no_workflow_or_make_target_accepts_an_earlier_release() -> None:
    files = [*(REPO / ".github").rglob("*.y*ml"), *(REPO / "ops/make").glob("*.mk")]
    files += [REPO / "Repo.mk", REPO / "Makefile"]
    using = [str(p) for p in files if p.is_file() and "allow-prior-release" in p.read_text()]
    assert using == []


def test_every_mode_contract_states_the_rule() -> None:
    for name in MODES:
        doc = yaml.safe_load(pm.ProjectionMode(name).contract.read_text(encoding="utf-8"))
        rule = doc["role_activation"]["projection_behind_a_newer_release"]
        assert "ADR-0065" in rule and pm.ADMITTED_PRIOR_RELEASE in rule
