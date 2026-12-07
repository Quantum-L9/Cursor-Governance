"""Lane PR-G (B8): a Core rollout that tightens required checks emits a gate-change notice.

Witness: the PR-G brief and its acceptance list (CTO session_01FYrDGW2Q8cMDHfRpVvLxCH,
CTO REMEDIATE #1560): a rollout that tightened required checks reached each open lane only
as a red build. ``cto_claims.py gate-change`` compares the base branch's required gates
(status checks from rulesets and classic protection, and ruleset-required workflows) with
the workspace's last snapshot and, when they grew, records a ``gate-change`` notice whose
``CTO NOTICE`` texts reach every campaign with a live lane on the repository.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cto_claims  # noqa: E402
from test_cto_claims import REPO, FakeRest  # noqa: E402

RULES = f"repos/{REPO}/rules/branches/main"
CLASSIC = f"repos/{REPO}/branches/main/protection"
CORE_WORKFLOW = {"repository_id": 1285564308, "path": ".github/workflows/org-ci.yml"}


class GatesRest(FakeRest):
    """FakeRest plus the base branch's rules and classic protection."""

    def __init__(self) -> None:
        super().__init__()
        self.rules: list[Any] = []
        self.classic: Any = None  # None: GitHub's "Branch not protected" 404
        self.rules_error = ""

    def get(self, path: str) -> Any:
        route = path.partition("?")[0]
        if route == RULES:
            self.calls.append(("GET", path))
            if self.rules_error:
                raise cto_claims.ClaimsError(f"gh api {route}: {self.rules_error}")
            return self.rules if "page=1" in path else []
        if route == CLASSIC:
            self.calls.append(("GET", path))
            if self.classic is None:
                raise cto_claims.ClaimsError(f"gh api {route}: Branch not protected (HTTP 404)")
            if isinstance(self.classic, Exception):
                raise self.classic
            return self.classic
        return super().get(path)


def _status_rule(*contexts: str) -> dict[str, Any]:
    return {
        "type": "required_status_checks",
        "parameters": {"required_status_checks": [{"context": c} for c in contexts]},
    }


def _workflow_rule(*workflows: dict[str, Any]) -> dict[str, Any]:
    return {"type": "workflows", "parameters": {"workflows": list(workflows)}}


def _claim(rest: GatesRest, campaign: str, session: str, lane: str, paths: list[str]) -> None:
    cto_claims.register(
        rest,
        repo=REPO,
        campaign=campaign,
        session=session,
        lane=lane,
        paths=paths,
        state="active",
        base="main",
    )


def _run(rest: GatesRest, state: Path) -> dict[str, Any]:
    return cto_claims.gate_change(
        rest,
        repo=REPO,
        campaign="ci-core",
        session="session_core",
        base="main",
        state_path=state,
    )


@pytest.fixture
def rest() -> GatesRest:
    rest = GatesRest()
    rest.rules = [_status_rule("lint")]
    _claim(rest, "odoo-golive", "session_A", "lane-a", ["addons/x/**"])
    _claim(rest, "docs-sweep", "session_C", "docs", ["docs/**"])
    return rest


def test_required_gates_read_rulesets_workflows_and_classic(rest: GatesRest) -> None:
    rest.rules = [_status_rule("lint", "tests"), _workflow_rule(CORE_WORKFLOW)]
    rest.classic = {"required_status_checks": {"contexts": ["legacy"], "checks": []}}
    assert cto_claims.required_gates(rest, REPO, "main") == [
        "check:legacy",
        "check:lint",
        "check:tests",
        "workflow:1285564308/.github/workflows/org-ci.yml",
    ]


def test_the_first_run_records_a_baseline_and_no_notice(rest: GatesRest, tmp_path: Path) -> None:
    result = _run(rest, tmp_path / "gates.json")
    assert result["status"] == "baseline" and result["notice"] is None
    assert result["grants_permission"] is False and result["sent"] is False
    snapshot = json.loads((tmp_path / "gates.json").read_text(encoding="utf-8"))
    assert snapshot["repos"][f"{REPO}@main"] == ["check:lint"]


def test_a_core_rollout_that_adds_a_required_workflow_emits_a_gate_change_notice(
    rest: GatesRest, tmp_path: Path
) -> None:
    state = tmp_path / "gates.json"
    _run(rest, state)
    rest.rules = [_status_rule("lint"), _workflow_rule(CORE_WORKFLOW)]
    result = _run(rest, state)
    assert result["status"] == "tightened"
    assert result["added"] == ["workflow:1285564308/.github/workflows/org-ci.yml"]
    assert result["notice"]["kind"] == "gate-change"
    assert result["notice"]["paths"] == ["**"]
    assert {m["to"] for m in result["messages"]} == {"session_A", "session_C"}
    assert all(m["text"].startswith("CTO NOTICE gate-change") for m in result["messages"])
    # The notice is on the registry, where the master and peers read it.
    (doc,) = [d for d in rest.docs() if d["campaign"] == "ci-core"]
    assert doc["notices"][-1]["kind"] == "gate-change"
    assert (
        cto_claims.main(
            [
                "gate-change",
                "--repo",
                REPO,
                "--campaign",
                "ci-core",
                "--cto-session",
                "session_core",
                "--state",
                str(state),
            ],
            rest=rest,
        )
        == 0
    )  # unchanged since the tightening just recorded


def test_a_new_required_status_check_is_a_tightening_too(rest: GatesRest, tmp_path: Path) -> None:
    state = tmp_path / "gates.json"
    _run(rest, state)
    rest.rules = [_status_rule("lint", "Core analyze")]
    assert _run(rest, state)["added"] == ["check:Core analyze"]


@pytest.mark.parametrize(
    ("after", "status"),
    [([_status_rule("lint")], "unchanged"), ([], "loosened")],
)
def test_an_unchanged_or_loosened_set_emits_nothing(
    rest: GatesRest, tmp_path: Path, after: list[Any], status: str
) -> None:
    state = tmp_path / "gates.json"
    _run(rest, state)
    rest.rules = after
    result = _run(rest, state)
    assert result["status"] == status and result["notice"] is None
    assert not any(d["notices"] for d in rest.docs() if d["campaign"] == "ci-core")


def test_unreadable_rules_raise_and_keep_the_snapshot(rest: GatesRest, tmp_path: Path) -> None:
    state = tmp_path / "gates.json"
    _run(rest, state)
    before = state.read_bytes()
    rest.rules_error = "Resource not accessible by integration (HTTP 403)"
    with pytest.raises(cto_claims.ClaimsError, match="403"):
        _run(rest, state)
    assert state.read_bytes() == before


def test_an_unreadable_classic_protection_is_not_read_as_none(
    rest: GatesRest, tmp_path: Path
) -> None:
    rest.classic = cto_claims.ClaimsError("gh api x: Server Error (HTTP 502)")
    with pytest.raises(cto_claims.ClaimsError, match="502"):
        _run(rest, tmp_path / "gates.json")
    assert not (tmp_path / "gates.json").exists()


def test_the_cli_exits_one_when_it_has_notices_to_send(rest: GatesRest, tmp_path: Path) -> None:
    state = tmp_path / "gates.json"
    argv = [
        "gate-change",
        "--repo",
        REPO,
        "--campaign",
        "ci-core",
        "--cto-session",
        "session_core",
        "--state",
        str(state),
    ]
    assert cto_claims.main(argv, rest=rest) == 0  # baseline
    rest.rules = [_status_rule("lint", "tests")]
    assert cto_claims.main(argv, rest=rest) == 1
    rest.rules_error = "HTTP 403"
    assert cto_claims.main(argv, rest=rest) == 2
