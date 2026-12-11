"""D10 merge precondition: audit verdict at the live head plus live required checks.

Lane spec ``lanes/MERGE_PRECONDITION_REPORT_MODE.md``. Builder-authored tests. Every GitHub
read goes through the injectable clients (``audit_verdict.VerdictClient`` and
``merge_policy.ChecksClient``); the stack_safe_merge seams ``_verdict_client`` and
``_checks_client`` are patched to return fakes, and the real client is tested at ``_gh_rest_json``.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import campaign_pack  # noqa: E402
import core_contract  # noqa: E402
import merge_policy  # noqa: E402
import stack_safe_merge as ssm  # noqa: E402

# The org-required Core check, read from Core's contract (never a literal here).
CORE_CHECK = core_contract.required_check_name()

REPO = "Quantum-L9/Cursor-Governance"
PR = 71
LIVE = "a" * 40
EARLIER = "b" * 40
CONTEXTS = [CORE_CHECK, "Lint and Type Check", "Test Suite"]


# G27: a verdict names a published lane spec. These fakes publish whatever they cite.
LANE_SPEC = f"{REPO}:docs/lanes/MERGE_PRECONDITION_REPORT_MODE.md@{LIVE}"


@pytest.fixture(autouse=True)
def _lane_spec_is_published(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        campaign_pack,
        "check",
        lambda repo, path, commit, client: campaign_pack.PackSpec(repo, path, commit),
    )


def _verdict(
    head: str,
    *,
    verdict: str = "PASS",
    ci: str | None = "3/3",
    comment_id: int = 10,
    ci_sha: str | None = None,
) -> dict[str, Any]:
    lines = [
        f"AUDIT {verdict} {REPO}#{PR}@{head}",
        "",
        "Auditor: auditor-1",
        f"Lane spec: {LANE_SPEC}",
    ]
    if ci is not None:
        lines.append(f"Required CI at {ci_sha or head}: {ci} success")
    return {
        "id": comment_id,
        "created_at": f"2026-12-02T12:{comment_id:02d}:00Z",
        "issue_url": f"https://api.github.com/repos/{REPO}/issues/{PR}",
        "body": "\n".join(lines),
    }


class FakeVerdicts:
    def __init__(self, comments: list[dict[str, Any]], heads: Sequence[str] = (LIVE,)) -> None:
        self.comments = comments
        self.heads = list(heads)
        self.calls = 0

    def pull_head(self, repo: str, pr: int) -> str:
        self.calls += 1
        return self.heads.pop(0) if len(self.heads) > 1 else self.heads[0]

    def issue_comments(self, repo: str, pr: int) -> Sequence[Mapping[str, Any]]:
        self.calls += 1
        return self.comments


class FakeChecks:
    def __init__(
        self,
        states: Mapping[str, str] | None = None,
        contexts: Sequence[str] = tuple(CONTEXTS),
        *,
        error: str = "",
    ) -> None:
        self.states = dict(states if states is not None else dict.fromkeys(CONTEXTS, "success"))
        self.contexts = list(contexts)
        self.error = error
        self.calls = 0

    def required_contexts(self, repo: str, pr: int) -> Sequence[str]:
        self.calls += 1
        if self.error:
            raise RuntimeError(self.error)
        return self.contexts

    def context_states(self, repo: str, sha: str) -> Mapping[str, str]:
        self.calls += 1
        return self.states


def _evaluate(verdicts: FakeVerdicts, checks: FakeChecks) -> merge_policy.Precondition:
    return merge_policy.evaluate(REPO, PR, LIVE, verdict_client=verdicts, checks_client=checks)


def _codes(result: merge_policy.Precondition) -> list[str]:
    return [finding.code for finding in result.findings]


# --- policy file ---------------------------------------------------------------------------


def test_shipped_policy_is_schema_valid_report_for_cg_off_elsewhere_and_never_enforce(
    monkeypatch,
) -> None:
    monkeypatch.delenv(merge_policy.POLICY_FILE_ENV, raising=False)
    shipped = json.loads(merge_policy.POLICY_FILE.read_text(encoding="utf-8"))
    schema = json.loads(
        (REPO_ROOT / "ops" / "config" / "merge-policy.schema.json").read_text(encoding="utf-8")
    )
    jsonschema.validate(shipped, schema)
    assert shipped["default"] == "off"
    assert shipped["repos"] == {REPO: "report"}
    assert "enforce" not in [shipped["default"], *shipped["repos"].values()]
    assert merge_policy.mode_for(REPO) == ("report", None)
    assert merge_policy.mode_for("quantum-l9/cursor-governance") == ("report", None)
    assert merge_policy.mode_for("Quantum-L9/EIE") == ("off", None)


def _policy(tmp_path: Path, monkeypatch, payload: Any) -> Path:
    path = tmp_path / "merge-policy.json"
    path.write_text(payload if isinstance(payload, str) else json.dumps(payload), "utf-8")
    monkeypatch.setenv(merge_policy.POLICY_FILE_ENV, str(path))
    return path


@pytest.mark.parametrize(
    "payload",
    [
        "{broken",
        {"schema": "l9.merge-policy.v1", "default": "on", "repos": {}},
        {"schema": "other", "default": "off", "repos": {}},
        {"schema": "l9.merge-policy.v1", "default": "off", "repos": {REPO: "loud"}},
        {"schema": "l9.merge-policy.v1", "default": "off", "repos": {"not-a-repo": "off"}},
        {"schema": "l9.merge-policy.v1", "default": "off", "repos": {}, "extra": 1},
        {
            "schema": "l9.merge-policy.v1",
            "default": "off",
            "repos": {REPO: "off", REPO.lower(): "report"},
        },
    ],
)
def test_unreadable_policy_evaluates_in_report_mode(tmp_path, monkeypatch, payload) -> None:
    _policy(tmp_path, monkeypatch, payload)
    mode, note = merge_policy.mode_for(REPO)
    assert mode == "report"
    assert note and "unreadable" in note


# --- evaluation ----------------------------------------------------------------------------


def test_pass_at_live_head_with_matching_live_checks_is_met() -> None:
    result = _evaluate(FakeVerdicts([_verdict(LIVE)]), FakeChecks())
    assert result.met, result.findings
    assert result.verdict_comment == 10
    assert (result.live_passed, result.live_total) == (3, 3)


def test_no_verdict_is_reported() -> None:
    result = _evaluate(FakeVerdicts([]), FakeChecks())
    assert _codes(result) == [merge_policy.VERDICT_MISSING]


def test_a_verdict_at_an_earlier_head_says_re_post_the_pass_at_the_live_head() -> None:
    result = _evaluate(FakeVerdicts([_verdict(EARLIER)]), FakeChecks())
    assert _codes(result) == [merge_policy.VERDICT_EARLIER_HEAD]
    assert "re-post the PASS at the live head" in result.findings[0].detail
    assert EARLIER in result.findings[0].detail


def test_a_head_that_moves_during_the_read_is_not_at_the_live_head() -> None:
    verdicts = FakeVerdicts([_verdict(LIVE)], heads=[LIVE, "c" * 40])
    result = _evaluate(verdicts, FakeChecks())
    assert _codes(result) == [merge_policy.VERDICT_NOT_AT_LIVE_HEAD]


@pytest.mark.parametrize(
    ("kwargs", "word"),
    [
        ({"ci": None}, "REQUIRED_CI_MISSING"),
        ({"ci_sha": EARLIER}, "REQUIRED_CI_SHA_MISMATCH"),
        ({"ci": "2/3"}, "REQUIRED_CI_NOT_GREEN"),
    ],
)
def test_a_missing_or_mismatched_required_ci_line_is_reported(kwargs, word) -> None:
    result = _evaluate(FakeVerdicts([_verdict(LIVE, **kwargs)]), FakeChecks())
    assert _codes(result) == [merge_policy.REQUIRED_CI_LINE]
    assert word in result.findings[0].detail


def test_the_tool_reads_live_checks_itself_and_compares_them_with_the_verdict_line() -> None:
    states = {**dict.fromkeys(CONTEXTS, "success"), "Test Suite": "failure"}
    result = _evaluate(FakeVerdicts([_verdict(LIVE, ci="3/3")]), FakeChecks(states))
    assert _codes(result) == [merge_policy.REQUIRED_CI_LINE, merge_policy.LIVE_CHECKS_NOT_GREEN]
    assert "2/3" in result.findings[0].detail
    assert "Test Suite: failure" in result.findings[1].detail


def test_a_live_required_context_absent_at_the_head_is_reported() -> None:
    states = {CORE_CHECK: "success", "Lint and Type Check": "success"}
    result = _evaluate(FakeVerdicts([_verdict(LIVE, ci="2/3")]), FakeChecks(states))
    assert merge_policy.LIVE_CHECKS_NOT_GREEN in _codes(result)
    assert "Test Suite: absent" in result.findings[-1].detail


def test_a_verdict_line_with_a_different_total_than_the_rules_is_reported() -> None:
    result = _evaluate(FakeVerdicts([_verdict(LIVE, ci="6/6")]), FakeChecks())
    assert _codes(result) == [merge_policy.REQUIRED_CI_LINE]
    assert "6/6" in result.findings[0].detail and "3/3" in result.findings[0].detail


def test_unreadable_live_checks_are_reported_never_passed() -> None:
    result = _evaluate(FakeVerdicts([_verdict(LIVE)]), FakeChecks(error="HTTP 502"))
    assert _codes(result) == [merge_policy.LIVE_CHECKS_UNREADABLE]
    assert not result.met


def test_no_required_checks_declared_is_not_a_pass() -> None:
    # AUD-FRICTION F6: the state is named explicitly (REQUIRED_CI_NONE_DECLARED), and the
    # verdict states it as "none declared (stack base)", never "0/0 success"; still not met.
    verdict = _verdict(LIVE, ci=None)
    verdict["body"] += f"\nRequired CI at {LIVE}: none declared (stack base)"
    result = _evaluate(FakeVerdicts([verdict]), FakeChecks({}, contexts=()))
    assert merge_policy.REQUIRED_CI_NONE_DECLARED in _codes(result)
    assert not result.met


def test_a_fail_verdict_is_a_verify_refusal() -> None:
    result = _evaluate(FakeVerdicts([_verdict(LIVE, verdict="FAIL", ci=None)]), FakeChecks())
    assert _codes(result) == [merge_policy.VERIFY_REFUSED]
    assert "VERDICT_FAIL" in result.findings[0].detail


# --- stack_safe_merge wiring ---------------------------------------------------------------


def _wire(monkeypatch, verdicts: FakeVerdicts, checks: FakeChecks) -> None:
    monkeypatch.setattr(ssm, "_verdict_client", lambda: verdicts)
    monkeypatch.setattr(ssm, "_checks_client", lambda: checks)


def _mode(tmp_path, monkeypatch, mode: str) -> None:
    _policy(
        tmp_path,
        monkeypatch,
        {"schema": "l9.merge-policy.v1", "default": "off", "repos": {REPO: mode}},
    )


def test_off_makes_no_read(tmp_path, monkeypatch, capsys) -> None:
    _mode(tmp_path, monkeypatch, "off")
    verdicts, checks = FakeVerdicts([]), FakeChecks()
    _wire(monkeypatch, verdicts, checks)
    assert ssm.merge_precondition(REPO, str(PR), LIVE) is None
    assert verdicts.calls == checks.calls == 0
    assert capsys.readouterr().err == ""


def test_report_prints_what_it_would_refuse_and_does_not_refuse(
    tmp_path, monkeypatch, capsys
) -> None:
    _mode(tmp_path, monkeypatch, "report")
    _wire(monkeypatch, FakeVerdicts([_verdict(EARLIER)]), FakeChecks())
    assert ssm.merge_precondition(REPO, str(PR), LIVE) is None
    err = capsys.readouterr().err
    assert "would refuse" in err and "VERDICT_EARLIER_HEAD" in err
    assert "re-post the PASS at the live head" in err
    assert "merges as before" in err


def test_report_states_a_met_precondition(tmp_path, monkeypatch, capsys) -> None:
    _mode(tmp_path, monkeypatch, "report")
    _wire(monkeypatch, FakeVerdicts([_verdict(LIVE)]), FakeChecks())
    assert ssm.merge_precondition(REPO, str(PR), LIVE) is None
    assert "met (verdict comment 10, required checks 3/3)" in capsys.readouterr().err


def test_enforce_returns_merge_pending_with_the_findings(tmp_path, monkeypatch) -> None:
    _mode(tmp_path, monkeypatch, "enforce")
    _wire(monkeypatch, FakeVerdicts([]), FakeChecks())
    record = ssm.merge_precondition(REPO, str(PR), LIVE)
    assert record is not None and record["status"] == "MERGE_PENDING"
    assert "VERDICT_MISSING" in record["reason"]
    assert record["precondition"]["met"] is False


def _run_seams(monkeypatch) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    monkeypatch.setenv("L9_STACK_SAFE_MERGE_DRY_RUN", "1")
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.setattr(ssm, "_stacked_children", lambda repo, pr: ("fix/leaf", []))
    monkeypatch.setattr(
        ssm, "long_lived_head", lambda repo, pr, head: {"long_lived": False, "reasons": []}
    )
    monkeypatch.setattr(ssm, "containing_prs", lambda repo, pr: [])
    monkeypatch.setattr(ssm, "dead_base", lambda repo, pr, long_lived_bases=(): None)
    monkeypatch.setattr(
        ssm,
        "authorization_status",
        lambda repo, pr, head: {"status": "AUTHORIZED", "head_sha": LIVE},
    )
    monkeypatch.setattr(ssm, "branch_rules_refusal", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": None)
    monkeypatch.setattr(ssm, "queue_drift", lambda repo, base, live: None)

    def _queue(repo, items, **_kw):
        seen["queued"] = items
        return [
            {"status": "QUEUED", "repo": repo, "pr": int(p), "granted_head": h} for p, h in items
        ]

    monkeypatch.setattr(ssm, "run_queue", _queue)
    return seen


def _main_run() -> int:
    return ssm.main(["--repo", REPO, "--pr", str(PR), "--run", "--head-sha", LIVE])


def test_run_in_report_mode_merges_exactly_as_off(tmp_path, monkeypatch, capsys) -> None:
    _run_seams(monkeypatch)
    _wire(monkeypatch, FakeVerdicts([]), FakeChecks())
    _mode(tmp_path, monkeypatch, "off")
    assert _main_run() == 0
    off = capsys.readouterr()
    _mode(tmp_path, monkeypatch, "report")
    assert _main_run() == 0
    report = capsys.readouterr()
    assert report.out == off.out, "report mode never changes the merge"
    assert "would refuse" in report.err and "VERDICT_MISSING" in report.err


def test_run_in_enforce_mode_refuses_before_any_merge(tmp_path, monkeypatch, capsys) -> None:
    _run_seams(monkeypatch)
    _wire(monkeypatch, FakeVerdicts([]), FakeChecks())
    _mode(tmp_path, monkeypatch, "enforce")
    assert _main_run() == ssm.MERGE_PENDING_EXIT
    out = capsys.readouterr().out
    record, _ = json.JSONDecoder().raw_decode(out.lstrip())
    assert record["status"] == "MERGE_PENDING"
    assert "merge precondition not met" in record["reason"]
    assert "gh api" not in out, "no merge command is printed"


def test_run_in_enforce_mode_with_the_precondition_met_merges(
    tmp_path, monkeypatch, capsys
) -> None:
    _run_seams(monkeypatch)
    _wire(monkeypatch, FakeVerdicts([_verdict(LIVE)]), FakeChecks())
    _mode(tmp_path, monkeypatch, "enforce")
    assert _main_run() == 0


def test_queue_in_enforce_mode_enqueues_nothing_when_one_item_fails(
    tmp_path, monkeypatch, capsys
) -> None:
    seen = _run_seams(monkeypatch)
    other = "d" * 40
    verdicts = FakeVerdicts([_verdict(LIVE)])
    _wire(monkeypatch, verdicts, FakeChecks())
    _mode(tmp_path, monkeypatch, "enforce")
    code = ssm.main(["--repo", REPO, "--queue", f"{PR}@{LIVE}", f"72@{other}"])
    assert code != 0
    assert "queued" not in seen
    err_out = capsys.readouterr()
    assert "REFUSED" in err_out.out + err_out.err


def test_queue_in_report_mode_enqueues_as_before(tmp_path, monkeypatch, capsys) -> None:
    seen = _run_seams(monkeypatch)
    _wire(monkeypatch, FakeVerdicts([]), FakeChecks())
    _mode(tmp_path, monkeypatch, "report")
    ssm.main(["--repo", REPO, "--queue", f"{PR}@{LIVE}"])
    assert seen["queued"] == [(str(PR), LIVE)]
    assert "would refuse" in capsys.readouterr().err


def test_live_required_checks_read_the_base_rules_and_the_live_sha(monkeypatch) -> None:
    """The real client: rules and classic protection at the PR's base, statuses at the live sha."""
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    seen: list[str] = []
    rules = [
        {
            "type": "required_status_checks",
            "parameters": {"required_status_checks": [{"context": c} for c in CONTEXTS]},
        }
    ]
    runs = {
        "check_runs": [
            {"id": i, "name": c, "status": "completed", "conclusion": "success"}
            for i, c in enumerate(CONTEXTS, 1)
        ]
    }

    def rest(path: str) -> Any:
        seen.append(path.split("?")[0])
        if path.startswith(f"repos/{REPO}/pulls/{PR}"):
            return {"base": {"ref": "main"}, "head": {"sha": LIVE}}
        if path.startswith(f"repos/{REPO}/rules/branches/main"):
            return rules
        if path.startswith(f"repos/{REPO}/branches/main/protection"):
            raise RuntimeError("gh: Branch not protected (HTTP 404)")
        if path.startswith(f"repos/{REPO}/commits/{LIVE}/check-runs"):
            return runs
        if path.startswith(f"repos/{REPO}/commits/{LIVE}/status"):
            return {"statuses": []}
        raise AssertionError(f"unexpected read {path}")

    monkeypatch.setattr(ssm, "_gh_rest_json", rest)
    client = ssm.LiveRequiredChecks()
    assert client.required_contexts(REPO, PR) == CONTEXTS
    assert set(client.context_states(REPO, LIVE).values()) == {"success"}
    assert f"repos/{REPO}/rules/branches/main" in seen
    assert f"repos/{REPO}/commits/{LIVE}/check-runs" in seen


# ---------------------------------------------------------------- PR-P B2: pure merge of the base
# A live head that only merges the base into an audited head carries that head's PASS, when the
# tool proves it. Witness: #1518 session_01FYrDGZqNxLcMEnYvoD6VhW 03 item 2 (every base merge
# forced a re-audit of unchanged code).
BASE_TIP = "c" * 40


class FakeMergeFacts:
    def __init__(
        self,
        *,
        parents: Sequence[str] = (EARLIER, BASE_TIP),
        on_base: bool = True,
        pr_side: set[str] | None = None,
        base_side: set[str] | None = None,
        error: str = "",
    ) -> None:
        self._parents = list(parents)
        self._on_base = on_base
        self.pr_side = {"docs/main-only.md"} if pr_side is None else pr_side
        self.base_side = {"ops/lane.py"} if base_side is None else base_side
        self.error = error

    def parents(self, repo: str, sha: str) -> Sequence[str]:
        if self.error:
            raise RuntimeError(self.error)
        return self._parents

    def on_base(self, repo: str, pr: int, sha: str) -> bool:
        return self._on_base and sha == BASE_TIP

    def changed_paths(self, repo: str, base: str, head: str) -> set[str]:
        return self.pr_side if base == EARLIER else self.base_side


def _evaluate_merge(facts: FakeMergeFacts, comments: list[dict[str, Any]] | None = None) -> Any:
    verdicts = FakeVerdicts(comments if comments is not None else [_verdict(EARLIER)])
    return merge_policy.evaluate(
        REPO, PR, LIVE, verdict_client=verdicts, checks_client=FakeChecks(), merge_facts=facts
    )


def test_pure_merge_of_the_base_carries_the_audited_pass() -> None:
    result = _evaluate_merge(FakeMergeFacts())
    assert result.met and result.verdict_comment == 10
    assert result.carried_from == f"pure merge of base {BASE_TIP} into audited head {EARLIER}"
    assert result.to_dict()["carried_from"] == result.carried_from
    assert "pure merge of base" in merge_policy.report_lines(result, "enforce")[0]


def test_without_merge_facts_the_earlier_head_still_refuses() -> None:
    result = merge_policy.evaluate(
        REPO, PR, LIVE, verdict_client=FakeVerdicts([_verdict(EARLIER)]), checks_client=FakeChecks()
    )
    assert _codes(result) == ["VERDICT_EARLIER_HEAD"] and result.carried_from is None


@pytest.mark.parametrize(
    "facts",
    [
        FakeMergeFacts(parents=(EARLIER,)),
        FakeMergeFacts(on_base=False),
        FakeMergeFacts(pr_side={"ops/lane.py"}, base_side={"ops/lane.py"}),
        FakeMergeFacts(error="gh api: 502"),
    ],
    ids=["not-a-merge", "other-parent-off-base", "merge-resolved-a-path", "unreadable"],
)
def test_an_unproven_pure_merge_carries_nothing(facts: FakeMergeFacts) -> None:
    result = _evaluate_merge(facts)
    assert _codes(result) == ["VERDICT_EARLIER_HEAD"] and result.carried_from is None


def test_a_fail_at_the_parent_carries_nothing() -> None:
    result = _evaluate_merge(FakeMergeFacts(), comments=[_verdict(EARLIER, verdict="FAIL")])
    assert not result.met and result.carried_from is None


def test_a_carried_pass_still_needs_green_live_checks() -> None:
    verdicts = FakeVerdicts([_verdict(EARLIER)])
    checks = FakeChecks({**dict.fromkeys(CONTEXTS, "success"), "Test Suite": "failure"})
    result = merge_policy.evaluate(
        REPO, PR, LIVE, verdict_client=verdicts, checks_client=checks, merge_facts=FakeMergeFacts()
    )
    assert "LIVE_CHECKS_NOT_GREEN" in _codes(result)


# ------------------------------------------- SAFE-MERGE-CHAIN: a chain of pure base merges
# #2014 took two pure base merges (5e82ce66, 31550a2a) after its audited head 30bc3d24 and the
# tool reported VERDICT_EARLIER_HEAD although the lane files were byte-identical. A chain of base
# merges carries the audited PASS when every link is proven; anything else refuses as before.
FORK = "f" * 40
MID = "d" * 40
BASE_ONE = "1" * 40
BASE_TWO = "2" * 40
LANE_FILE = "ops/lane.py"


class FakeChainFacts:
    """A commit graph: LIVE = merge(MID, BASE_TWO), MID = merge(EARLIER, BASE_ONE)."""

    def __init__(
        self,
        *,
        graph: Mapping[str, Sequence[str]] | None = None,
        on_base: set[str] | None = None,
        changed: Mapping[tuple[str, str], set[str]] | None = None,
        merge_base: str | None = FORK,
    ) -> None:
        self.graph = {
            LIVE: (MID, BASE_TWO),
            MID: (EARLIER, BASE_ONE),
            EARLIER: (FORK,),
            **(graph or {}),
        }
        self.base = {BASE_ONE, BASE_TWO, FORK} if on_base is None else on_base
        self.changed = {
            # The audited PR diff: the lane's own file.
            (FORK, EARLIER): {LANE_FILE},
            # Each merge brings in base-only files and leaves the lane file as the PR side has it.
            (EARLIER, MID): {"docs/base-one.md"},
            (BASE_ONE, MID): {LANE_FILE},
            (MID, LIVE): {"docs/base-two.md"},
            (BASE_TWO, LIVE): {LANE_FILE},
            (EARLIER, LIVE): {"docs/base-one.md", "docs/base-two.md"},
            **(changed or {}),
        }
        self._merge_base = merge_base

    def parents(self, repo: str, sha: str) -> Sequence[str]:
        return self.graph[sha]

    def on_base(self, repo: str, pr: int, sha: str) -> bool:
        return sha in self.base

    def changed_paths(self, repo: str, base: str, head: str) -> set[str]:
        return set(self.changed.get((base, head), set()))

    def merge_base(self, repo: str, pr: int, head: str) -> str:
        if self._merge_base is None:
            raise RuntimeError("no merge base")
        return self._merge_base


def test_a_chain_of_two_pure_base_merges_carries_the_audited_pass() -> None:
    result = _evaluate_merge(FakeChainFacts())  # type: ignore[arg-type]
    assert result.met and result.verdict_comment == 10
    assert result.carried_from == (
        f"chain of 2 pure base merges into audited head {EARLIER}; 1 lane file(s) unchanged"
    )


def test_a_chain_of_three_pure_base_merges_carries_the_audited_pass() -> None:
    top, base_three = "e" * 40, "3" * 40
    facts = FakeChainFacts(
        graph={top: (LIVE, base_three)},
        on_base={BASE_ONE, BASE_TWO, base_three, FORK},
        changed={
            (LIVE, top): {"docs/base-three.md"},
            (base_three, top): {LANE_FILE},
            (EARLIER, top): {"docs/base-one.md", "docs/base-two.md", "docs/base-three.md"},
        },
    )
    record, why = merge_policy.pure_merge_carry(
        REPO,
        PR,
        top,
        verdict_client=FakeVerdicts([_verdict(EARLIER)], heads=(top,)),
        merge_facts=facts,  # type: ignore[arg-type]
    )
    assert record is not None and record.head_sha == EARLIER
    assert why.startswith("chain of 3 pure base merges")


def test_a_chain_with_a_non_merge_commit_is_refused() -> None:
    # A plain commit between the base merges: MID has one parent.
    facts = FakeChainFacts(graph={MID: (EARLIER,)})
    result = _evaluate_merge(facts)  # type: ignore[arg-type]
    assert _codes(result) == ["VERDICT_EARLIER_HEAD"] and result.carried_from is None


def test_a_chain_merge_that_changes_a_lane_file_is_refused() -> None:
    # The base side changed the lane file, so the live head's lane file is not the audited one.
    facts = FakeChainFacts(
        changed={(EARLIER, LIVE): {"docs/base-one.md", "docs/base-two.md", LANE_FILE}}
    )
    record, why = merge_policy.pure_merge_carry(
        REPO,
        PR,
        LIVE,
        verdict_client=FakeVerdicts([_verdict(EARLIER)]),
        merge_facts=facts,  # type: ignore[arg-type]
    )
    assert record is None and "lane file(s) differ" in why and LANE_FILE in why
    assert _codes(_evaluate_merge(facts)) == ["VERDICT_EARLIER_HEAD"]  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "facts",
    [
        FakeChainFacts(on_base={BASE_ONE, FORK}),
        FakeChainFacts(changed={(MID, LIVE): {LANE_FILE}}),
        FakeChainFacts(merge_base=None),
        FakeChainFacts(changed={(FORK, EARLIER): set()}),
    ],
    ids=["second-parent-off-base", "link-resolved-a-path", "merge-base-unproven", "empty-lane"],
)
def test_an_unproven_chain_carries_nothing(facts: FakeChainFacts) -> None:
    result = _evaluate_merge(facts)  # type: ignore[arg-type]
    assert _codes(result) == ["VERDICT_EARLIER_HEAD"] and result.carried_from is None


def test_a_chain_longer_than_the_bound_carries_nothing() -> None:
    # Every first parent is another base merge with no PASS anywhere on the chain.
    loop = FakeChainFacts(graph={MID: (MID, BASE_ONE)})
    record, why = merge_policy.pure_merge_carry(
        REPO,
        PR,
        LIVE,
        verdict_client=FakeVerdicts([_verdict(EARLIER)]),
        merge_facts=loop,  # type: ignore[arg-type]
    )
    assert record is None
    assert f"no PASS within {merge_policy.MAX_BASE_MERGE_CHAIN} base merges" in why


def test_the_single_merge_reason_is_unchanged_when_one_merge_suffices() -> None:
    record, why = merge_policy.pure_merge_carry(
        REPO,
        PR,
        LIVE,
        verdict_client=FakeVerdicts([_verdict(EARLIER)]),
        merge_facts=FakeMergeFacts(),  # type: ignore[arg-type]
    )
    assert record is not None
    assert why == f"pure merge of base {BASE_TIP} into audited head {EARLIER}"
