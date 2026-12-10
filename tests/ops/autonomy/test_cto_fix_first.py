"""PROTO-FIXFIRST (campaign ci-core-analyze-01): fix-first is the default.

Spec: docs/campaigns/ci-core-analyze-01/lanes/PROTO-FIXFIRST.md.

Operator directive, verbatim, 2026-12-08: "fix-first is the default - update cto protocol and
fix l9-ci-core#444". A PR failing any check, including one that fails identically at base,
is fixed first as a lane; it is not offered for merge, nor routed to the operator as
merge-or-fix, until every check is green. Accepting a known failure is never offered; only
the operator may raise it, unprompted.
"""

from __future__ import annotations

import inspect
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
sys.path.insert(0, str(AUTONOMY))

import cto_campaign  # noqa: E402
import cto_mode  # noqa: E402
import merge_policy  # noqa: E402
import projection_mode  # noqa: E402

DIRECTIVE = "fix-first is the default - update cto protocol and fix l9-ci-core#444"
HEAD = "a" * 40
RULE = "FIX-FIRST (operator directive 2026-12-08)"
CTO = "session_cto_fix_first"


def _protocol() -> dict[str, Any]:
    return cto_mode.load_contract()["operating_protocol"]


# --- the directive is recorded --------------------------------------------------------------


def test_mode_yaml_cites_the_directive_and_its_date() -> None:
    raw = (REPO / "governance" / "cto-mode" / "MODE.yaml").read_text(encoding="utf-8")
    assert DIRECTIVE in raw
    invariant = _protocol()["invariants"]["fix_first"]
    assert "FIX-FIRST (operator directive 2026-12-08)" in invariant
    for phrase in ("fails identically at base", "becomes a lane in the same campaign"):
        assert phrase in invariant
    assert "never offers" in invariant and "Only the operator may raise it, unprompted" in invariant


def test_decisions_never_offer_a_known_failure_and_still_validate() -> None:
    decisions = cto_mode.check_decisions(_protocol()["decisions"])
    assert "never an option" in decisions["known_failure_never_offered"]
    assert "Only the operator may raise" in decisions["known_failure_never_offered"]


def test_merge_bar_texts_require_every_check_green() -> None:
    protocol = _protocol()
    assert "every check green there" in protocol["coordinator"]["converged"]["merge_bar"]
    assert "every check green" in cto_campaign.TRANSFER_MERGE_BAR
    assert "red at base is red" in cto_campaign.TRANSFER_MERGE_BAR


# --- the rendered prompts carry the rule ------------------------------------------------------


@pytest.mark.parametrize(
    "render",
    [
        projection_mode.render_child_prompt,
        projection_mode.render_auditor_prompt,
        projection_mode.render_reporting_cto_prompt,
    ],
    ids=["child", "auditor", "cto"],
)
def test_rendered_prompts_carry_fix_first(render: Any) -> None:
    prompt = render(cto_mode.load_contract(), CTO)
    assert RULE in prompt
    assert "red at base" in prompt or "fails identically at base" in prompt


def test_lcto_pec_prompt_and_commands_carry_fix_first() -> None:
    contract = yaml.safe_load(
        (REPO / "governance" / "lcto-pec-mode" / "MODE.yaml").read_text(encoding="utf-8")
    )
    assert RULE in cto_mode.render_lcto_pec_prompt(contract, CTO)
    assert "Fix first" in (REPO / "commands" / "lcto.md").read_text(encoding="utf-8")
    assert "Fix first" in (REPO / "commands" / "lcto-pec.md").read_text(encoding="utf-8")


def test_auditor_prompt_contract_still_holds() -> None:
    template = _protocol()["auditor_system_prompt"]
    projection_mode.check_auditor_system_prompt(template)
    for token in ("register-cto", "register-child", "send_message", "SendMessage"):
        assert token not in template


def test_proto_read_and_github_rules_unchanged() -> None:
    protocol = _protocol()
    assert "read_only_repository_access" in protocol["invariants"]
    child = projection_mode.render_child_prompt(cto_mode.load_contract(), CTO)
    assert (
        "Quantum-L9/.github is never cloned, branched, or pushed by you, and you never call "
        "add_repo for it." in child
    )


# --- ready-check refuses any failing check, base-red included ---------------------------------


class _Met:
    findings: list[Any] = []
    met = True
    verdict_comment = 99


@pytest.fixture
def audited_and_required_green(monkeypatch: pytest.MonkeyPatch) -> None:
    """AUDIT PASS at the head and every *required* check green: the old ready condition."""
    monkeypatch.setattr(merge_policy, "evaluate", lambda *a, **k: _Met())


def _ready(checks: list[dict[str, str]]) -> dict[str, Any]:
    return cto_campaign.ready_check(
        "o/r",
        7,
        fetch=lambda repo, pr: {"state": "open", "head": HEAD},
        verdict_client=object(),
        checks_client=object(),
        merge_facts=object(),
        all_checks=lambda repo, head: checks,
    )


@pytest.mark.usefixtures("audited_and_required_green")
def test_ready_when_every_check_is_green() -> None:
    verdict = _ready(
        [
            {"name": "Analyze", "kind": "check", "result": "success"},
            {"name": "issue", "kind": "check", "result": "skipped"},
            {"name": "ci/ext", "kind": "status", "result": "success"},
        ]
    )
    assert verdict["ready"] is True and verdict["findings"] == []


@pytest.mark.usefixtures("audited_and_required_green")
def test_a_non_required_check_red_at_base_still_refuses() -> None:
    # The base fails "Optional scanner" identically: there is no base-red exemption.
    verdict = _ready(
        [
            {"name": "Analyze", "kind": "check", "result": "success"},
            {"name": "Optional scanner", "kind": "check", "result": "failure"},
        ]
    )
    assert verdict["ready"] is False
    assert verdict["findings"] == [
        "FIX_FIRST_CHECK_RED: check Optional scanner is failure; fix it first as a lane in "
        "this campaign (red at base is still red)"
    ]


@pytest.mark.usefixtures("audited_and_required_green")
@pytest.mark.parametrize(
    "result", ["failure", "timed_out", "cancelled", "action_required", "startup_failure", "error"]
)
def test_every_failing_conclusion_refuses(result: str) -> None:
    verdict = _ready([{"name": "x", "kind": "check", "result": result}])
    assert verdict["ready"] is False and verdict["findings"][0].startswith("FIX_FIRST_CHECK_RED")


@pytest.mark.usefixtures("audited_and_required_green")
def test_a_pending_check_refuses_and_unreadable_checks_refuse() -> None:
    pending = _ready([{"name": "slow", "kind": "check", "result": "in_progress"}])
    assert pending["ready"] is False
    assert pending["findings"][0].startswith("FIX_FIRST_CHECK_PENDING")

    def boom(repo: str, head: str) -> list[dict[str, str]]:
        raise RuntimeError("REST unavailable")

    unreadable = cto_campaign.ready_check(
        "o/r",
        7,
        fetch=lambda repo, pr: {"state": "open", "head": HEAD},
        verdict_client=object(),
        checks_client=object(),
        merge_facts=object(),
        all_checks=boom,
    )
    assert unreadable["ready"] is False
    assert unreadable["findings"] == ["FIX_FIRST_CHECKS_UNREADABLE: REST unavailable"]


def test_ready_check_offers_no_accept_known_failure_bypass() -> None:
    params = set(inspect.signature(cto_campaign.ready_check).parameters)
    assert params == {
        "repo",
        "pr",
        "fetch",
        "verdict_client",
        "checks_client",
        "merge_facts",
        "all_checks",
    }
    help_text = subprocess.run(
        [sys.executable, str(AUTONOMY / "cto_campaign.py"), "ready-check", "--help"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.lower()
    for word in ("accept", "known", "allow-red", "ignore", "waive", "override", "skip"):
        assert word not in help_text, word


# --- auditor-contributed criteria (PROTO-FIXFIRST audit; session_01X2K62G6jmAuLWXbkvyD69v) ---
# AUDITOR-SECTION-BEGIN
# Spec: ready-check reads "every check run and commit status at the live head (REST, paged)".
# GitHub's combined-status endpoint returns 30 contexts per page unless asked for more, so a
# reader that takes only its first page misses a failing status past the 30th: fail open.


def _audit_paged_api(statuses: list[dict[str, str]]) -> Any:
    from urllib.parse import parse_qs, urlsplit

    def fake(path: str) -> Any:
        query = parse_qs(urlsplit(path).query)
        per_page = int(query.get("per_page", ["30"])[0])
        page = int(query.get("page", ["1"])[0])
        if "/check-runs" in path:
            return {"total_count": 0, "check_runs": []}
        if path.split("?")[0].endswith("/status"):
            chunk = statuses[(page - 1) * per_page : page * per_page]
            return {"state": "failure", "total_count": len(statuses), "statuses": chunk}
        raise AssertionError(path)

    return fake


def test_audit_a_failing_status_past_the_first_page_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    statuses = [{"context": f"ok/{n:02d}", "state": "success"} for n in range(30)]
    statuses.append({"context": "zz/external-scan", "state": "failure"})
    monkeypatch.setattr(cto_campaign, "_gh_api", _audit_paged_api(statuses))
    checks = cto_campaign.live_head_checks("o/r", HEAD)
    assert {"name": "zz/external-scan", "kind": "status", "result": "failure"} in checks
    findings = cto_campaign.fix_first_findings(checks)
    assert any("zz/external-scan" in f and f.startswith("FIX_FIRST_CHECK_RED") for f in findings)


# AUDITOR-SECTION-END


# AUDITOR-SECTION-2-BEGIN
# CTO ANSWER (2026-12-08): under fix-first ANY red check is red, required or not, so
# pr_board must not report MERGE while any check on the head is red (lane PROTO-FIXFIRST).

sys.path.insert(0, str(REPO / "ops" / "scripts"))
import core_contract  # noqa: E402

#: The org-required Core check, read from Core's contract (never a literal here).
_AUDIT_CORE_CHECK = core_contract.required_check_name()


def _audit_board_facts(rollup: list[dict[str, str]], merge_state: str) -> dict[str, Any]:
    return {
        "view": {
            "number": 1,
            "headRefName": "agent/example",
            "baseRefName": "main",
            "mergeable": "MERGEABLE",
            "mergeStateStatus": merge_state,
            "reviewDecision": "APPROVED",
            "statusCheckRollup": rollup,
            "reviewThreads": {"nodes": []},
        },
        "required": [_AUDIT_CORE_CHECK],
        "strict": False,
        "conflicted_paths": [],
    }


@pytest.mark.parametrize(
    "red",
    [
        {"name": "GitGuardian Security Checks", "conclusion": "FAILURE"},
        {"name": "Lint and Type Check", "conclusion": "TIMED_OUT"},
        {"context": "ext/scan", "state": "ERROR"},
    ],
)
def test_audit_pr_board_never_merges_over_a_red_non_required_check(red: dict[str, str]) -> None:
    import pr_board  # noqa: PLC0415

    rollup = [{"name": _AUDIT_CORE_CHECK, "conclusion": "SUCCESS"}, red]
    verdict = pr_board.decide(_audit_board_facts(rollup, "UNSTABLE"))
    assert verdict["board"] != pr_board.MERGE, verdict


def test_audit_pr_board_still_merges_when_every_check_is_green() -> None:
    import pr_board  # noqa: PLC0415

    rollup = [
        {"name": _AUDIT_CORE_CHECK, "conclusion": "SUCCESS"},
        {"name": "Scorecard", "conclusion": "NEUTRAL"},
        {"name": "Deep Sonar admission", "conclusion": "SKIPPED"},
    ]
    verdict = pr_board.decide(_audit_board_facts(rollup, "CLEAN"))
    assert verdict["board"] == pr_board.MERGE, verdict


# AUDITOR-SECTION-2-END


# AUDITOR-SECTION-3-BEGIN
# Round 3 (re-audit at 8e22c092). live_head_checks now keeps one run per check *name*, the
# newest. A name is not a check: two apps can report the same name, and a re-run that has
# not started yet has no started_at. Neither may hide a red or running check.


def _audit_runs_api(runs: list[dict[str, Any]]) -> Any:
    def fake(path: str) -> Any:
        if "/check-runs" in path:
            return {"total_count": len(runs), "check_runs": runs}
        return {"state": "success", "total_count": 0, "statuses": []}

    return fake


def test_audit3_a_red_check_of_another_app_is_not_hidden_by_a_same_named_green(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runs = [
        {
            "id": 1,
            "name": "Analyze",
            "app": {"id": 101, "slug": "scanner-a"},
            "conclusion": "failure",
            "started_at": "2026-12-08T08:00:00Z",
        },
        {
            "id": 2,
            "name": "Analyze",
            "app": {"id": 202, "slug": "scanner-b"},
            "conclusion": "success",
            "started_at": "2026-12-08T08:05:00Z",
        },
    ]
    monkeypatch.setattr(cto_campaign, "_gh_api", _audit_runs_api(runs))
    findings = cto_campaign.fix_first_findings(cto_campaign.live_head_checks("o/r", HEAD))
    assert any(f.startswith("FIX_FIRST_CHECK_RED") for f in findings), findings


def test_audit3_a_queued_rerun_of_a_green_check_is_pending(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runs = [
        {
            "id": 1,
            "name": "Lint",
            "app": {"id": 15368, "slug": "github-actions"},
            "status": "completed",
            "conclusion": "success",
            "started_at": "2026-12-08T08:00:00Z",
        },
        {
            "id": 2,
            "name": "Lint",
            "app": {"id": 15368, "slug": "github-actions"},
            "status": "queued",
            "conclusion": None,
            "started_at": None,
        },
    ]
    monkeypatch.setattr(cto_campaign, "_gh_api", _audit_runs_api(runs))
    findings = cto_campaign.fix_first_findings(cto_campaign.live_head_checks("o/r", HEAD))
    assert any(f.startswith("FIX_FIRST_CHECK_PENDING") for f in findings), findings


# AUDITOR-SECTION-3-END


# AUDITOR-SECTION-4-BEGIN
# Round 4 (CTO ANSWER 2026-12-08: fix-first, criterion on #1645). Two workflows of one app
# can report the same check name. A red run in workflow A and a newer green run of that name
# in workflow B are two checks, not one re-run: neither ready-check nor pr_board may merge.
# A check's workflow is reachable from its run: `check_suite.id`, and the Actions run in
# `details_url` (`actions/runs/<run id>`, whose `workflow_id` / `path` name the workflow).

_AUDIT4_WORKFLOWS = {
    # Actions run id -> (check suite id, workflow id, workflow path, workflow name)
    7001: (9001, 501, ".github/workflows/a.yml", "Workflow A"),
    7002: (9002, 502, ".github/workflows/b.yml", "Workflow B"),
}


def _audit4_api(runs: list[dict[str, Any]]) -> Any:
    from urllib.parse import parse_qs, urlsplit

    def fake(path: str) -> Any:
        split = urlsplit(path)
        if "/check-runs" in split.path:
            return {"total_count": len(runs), "check_runs": runs}
        if split.path.endswith("/status"):
            return {"state": "success", "total_count": 0, "statuses": []}
        for run_id, (suite, wid, wpath, wname) in _AUDIT4_WORKFLOWS.items():
            record = {
                "id": run_id,
                "check_suite_id": suite,
                "workflow_id": wid,
                "path": wpath,
                "name": wname,
            }
            if split.path.endswith(f"/actions/runs/{run_id}"):
                return record
            if split.path.endswith(f"/check-suites/{suite}"):
                return {"id": suite, "app": {"id": 15368, "slug": "github-actions"}}
            if split.path.endswith("/actions/runs") and parse_qs(split.query).get(
                "check_suite_id"
            ) == [str(suite)]:
                return {"total_count": 1, "workflow_runs": [record]}
        raise cto_campaign.CampaignError(f"unexpected path {path}")

    return fake


def _audit4_run(run_id: int, actions_run: int, conclusion: str, started: str) -> dict[str, Any]:
    suite = _AUDIT4_WORKFLOWS[actions_run][0]
    return {
        "id": run_id,
        "name": "Test Suite",
        "app": {"id": 15368, "slug": "github-actions"},
        "check_suite": {"id": suite},
        "details_url": f"https://github.com/o/r/actions/runs/{actions_run}/job/{run_id}",
        "status": "completed",
        "conclusion": conclusion,
        "started_at": started,
    }


def test_audit4_ready_check_keeps_a_red_run_of_another_workflow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runs = [
        _audit4_run(801, 7001, "failure", "2026-12-08T08:00:00Z"),
        _audit4_run(802, 7002, "success", "2026-12-08T08:05:00Z"),
    ]
    monkeypatch.setattr(cto_campaign, "_gh_api", _audit4_api(runs))
    try:
        checks = cto_campaign.live_head_checks("o/r", HEAD)
    except cto_campaign.CampaignError:
        return  # unreadable refuses the ready line: not a merge
    findings = cto_campaign.fix_first_findings(checks)
    assert any(f.startswith("FIX_FIRST_CHECK_RED") for f in findings), findings


def test_audit4_pr_board_keeps_a_red_run_of_another_workflow() -> None:
    import pr_board  # noqa: PLC0415

    rollup = [
        {"name": _AUDIT_CORE_CHECK, "conclusion": "SUCCESS", "workflowName": "Core"},
        {"name": "Test Suite", "conclusion": "FAILURE", "workflowName": "Workflow A"},
        {"name": "Test Suite", "conclusion": "SUCCESS", "workflowName": "Workflow B"},
    ]
    verdict = pr_board.decide(_audit_board_facts(rollup, "UNSTABLE"))
    assert verdict["board"] != pr_board.MERGE, verdict
    verdict = pr_board.decide(_audit_board_facts(rollup, "CLEAN"))
    assert verdict["board"] != pr_board.MERGE, verdict


# AUDITOR-SECTION-4-END


# AUDITOR-SECTION-5-BEGIN
# Round 5 (re-audit at 72a27977). pr_board now tells two workflows apart through
# `_rest_workflow_names`, the suite -> workflow map. That probe is best effort: when the
# `actions/runs` read fails it returns {}, every run's workflow becomes "", and a newer
# green run of workflow B hides a red run of workflow A again. ready-check refuses an
# unreadable workflow; pr_board must not report MERGE on the collapsed state either.


def test_audit5_pr_board_never_merges_when_the_workflow_map_is_unreadable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import pr_board  # noqa: PLC0415

    def fake_gh_json(args: list[str]) -> Any:
        path = args[-1]
        if "/actions/runs" in path:
            raise RuntimeError("actions/runs probe failed")
        if "/check-runs" in path:
            return {
                "check_runs": [
                    {
                        "id": 10,
                        "name": _AUDIT_CORE_CHECK,
                        "status": "completed",
                        "conclusion": "success",
                        "started_at": "2026-12-08T08:00:00Z",
                        "app": {"id": 15368},
                        "check_suite": {"id": 900},
                    },
                    {
                        "id": 11,
                        "name": "Test Suite",
                        "status": "completed",
                        "conclusion": "failure",
                        "started_at": "2026-12-08T08:00:00Z",
                        "app": {"id": 15368},
                        "check_suite": {"id": 901},
                    },
                    {
                        "id": 12,
                        "name": "Test Suite",
                        "status": "completed",
                        "conclusion": "success",
                        "started_at": "2026-12-08T08:05:00Z",
                        "app": {"id": 15368},
                        "check_suite": {"id": 902},
                    },
                ]
            }
        if path.endswith("/status"):
            return {"state": "success", "statuses": []}
        raise AssertionError(path)

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh_json)
    try:
        rollup = pr_board._rest_rollup("o/r", HEAD)
    except pr_board.BoardError:
        return  # unreadable telemetry is never a merge
    verdict = pr_board.decide(_audit_board_facts(rollup, "CLEAN"))
    assert verdict["board"] != pr_board.MERGE, verdict


# AUDITOR-SECTION-5-END


# AUDITOR-SECTION-6-BEGIN
# Round 6 (re-audit at 0abe57b4). The fix says "a suite the map does not name stays its own
# check", but it applies that only when the map is non-empty (`workflows and is_actions`).
# A readable `actions/runs` listing that names none of the head's suites (empty, or not yet
# consistent with the check runs) leaves every Actions run keyed on workflow "", and a
# newer green run of workflow B hides a red run of workflow A again.


def test_audit6_pr_board_never_merges_when_the_workflow_map_names_no_suite(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import pr_board  # noqa: PLC0415

    def run(run_id: int, name: str, conclusion: str, started: str, suite: int) -> dict:
        return {
            "id": run_id,
            "name": name,
            "status": "completed",
            "conclusion": conclusion,
            "started_at": started,
            "app": {"id": 15368, "slug": "github-actions"},
            "check_suite": {"id": suite},
        }

    def fake_gh_json(args: list[str]) -> Any:
        path = args[-1]
        if "/actions/runs" in path:
            return {"total_count": 0, "workflow_runs": []}
        if "/check-runs" in path:
            return {
                "check_runs": [
                    run(10, _AUDIT_CORE_CHECK, "success", "2026-12-08T08:00:00Z", 900),
                    run(11, "Test Suite", "failure", "2026-12-08T08:00:00Z", 901),
                    run(12, "Test Suite", "success", "2026-12-08T08:05:00Z", 902),
                ]
            }
        if path.endswith("/status"):
            return {"state": "success", "statuses": []}
        raise AssertionError(path)

    monkeypatch.setattr(pr_board, "_gh_json", fake_gh_json)
    try:
        rollup = pr_board._rest_rollup("o/r", HEAD)
    except pr_board.BoardError:
        return  # unreadable telemetry is never a merge
    verdict = pr_board.decide(_audit_board_facts(rollup, "CLEAN"))
    assert verdict["board"] != pr_board.MERGE, verdict


# AUDITOR-SECTION-6-END


# AUDITOR-SECTION-BEGIN (audit of #1838/#1841 @97078c86001e6b034b6a253d4f2d8f06cfee0877, auditor
# session_0144YsS4PAADzHenhW2ybtKn). Operator ruling relayed by the CTO (2026-12-10, about 01:10Z):
# ready-check excludes exactly the check named "SonarCloud Code Analysis" from
# FIX_FIRST_CHECK_RED, citing the ruling, and every other check still blocks. The pair under
# audit carries no such exclusion. These pin it, matching on the exact name only.

SONAR = "SonarCloud Code Analysis"


@pytest.mark.usefixtures("audited_and_required_green")
def test_audit_sonarcloud_alone_red_does_not_block() -> None:
    verdict = _ready(
        [
            {"name": "Analyze", "kind": "check", "result": "success"},
            {"name": SONAR, "kind": "check", "result": "failure"},
        ]
    )
    assert verdict["ready"] is True, verdict["findings"]


@pytest.mark.usefixtures("audited_and_required_green")
def test_audit_sonarcloud_red_with_another_red_still_blocks_on_the_other() -> None:
    verdict = _ready(
        [
            {"name": SONAR, "kind": "check", "result": "failure"},
            {"name": "Optional scanner", "kind": "check", "result": "failure"},
        ]
    )
    assert verdict["ready"] is False
    assert any("Optional scanner" in finding for finding in verdict["findings"])
    assert not any(SONAR in finding for finding in verdict["findings"])


@pytest.mark.usefixtures("audited_and_required_green")
@pytest.mark.parametrize(
    "name",
    ["SonarCloud Code Analysis (fork)", "sonarcloud code analysis", "SonarCloud", "SonarQube"],
)
def test_audit_a_near_name_still_blocks(name: str) -> None:
    verdict = _ready([{"name": name, "kind": "check", "result": "failure"}])
    assert verdict["ready"] is False
    assert verdict["findings"][0].startswith("FIX_FIRST_CHECK_RED")


# AUDITOR-SECTION-END
