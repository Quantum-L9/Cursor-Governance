"""D10 merge precondition: audit verdict at the live head plus live required checks.

Lane spec ``lanes/MERGE_PRECONDITION_REPORT_MODE.md``. Builder-authored tests. Every GitHub
read goes through the injectable clients (``audit_verdict.VerdictClient`` and
``merge_policy.ChecksClient``); the stack_safe_merge seams ``_verdict_client`` and
``_checks_client`` are patched to return fakes, and the real client is tested at ``_gh_rest_json``.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import audit_verdict as av  # noqa: E402
import campaign_pack  # noqa: E402
import core_contract  # noqa: E402
import merge_policy  # noqa: E402
import stack_safe_merge as ssm  # noqa: E402

# --- verified skill evidence for accepted PASS fixtures (CTO REMEDIATE 1920) -------------------
# Operator ruling: a PASS is accepted only with verified l9-pr-audit skill evidence. A genuine
# bundle cannot conclude NO_FINDINGS until the Bind coordinate F-AUD-DCB is admitted (#1911), so a
# fixture PASS whose subject is not evidence rests on a marked synthetic NO_FINDINGS document. Only
# that marked document skips the skill's re-derivation. Presence, digest, subject and outcome are
# still checked by audit_verdict, and every real bundle still goes through the real
# swarm_audit.verify (the AUD-SUCC-VERDICT tests below). Removal trigger: F-AUD-DCB admitted and
# bound, after which fixtures cite genuine NO_FINDINGS bundles.
SYNTHETIC_MARK = "l9-test-synthetic-no-findings"
EVIDENCE_COMMIT = "9" * 40
EVIDENCE_DIGEST = "8" * 64
_SYNTHETIC_PATH = re.compile(r"evidence/pr-(?P<pr>[0-9]+)/(?P<head>[0-9a-f]{40})/swarm-audit\.json")


def evidence_line(repo: str, pr: int, head: str) -> str:
    return (
        f"Audit evidence: {repo}:evidence/pr-{pr}/{head}/swarm-audit.json@{EVIDENCE_COMMIT} "
        f"sha256:{EVIDENCE_DIGEST}"
    )


class _SyntheticOrigin:
    """Serves the synthetic document for its own paths; every other read goes to ``fallback``."""

    def __init__(self, fallback: Any) -> None:
        self.fallback = fallback

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        match = _SYNTHETIC_PATH.fullmatch(path)
        if sha == EVIDENCE_COMMIT and match:
            return json.dumps(
                {
                    "fixture": SYNTHETIC_MARK,
                    "repository": repo,
                    "pr_number": int(match["pr"]),
                    "head_sha": match["head"],
                    "evidence_binding": {"files": {}, "digest": EVIDENCE_DIGEST},
                    "conclusion": {"outcome": "NO_FINDINGS", "findings": [], "blockers": []},
                }
            ).encode()
        return None if self.fallback is None else self.fallback.file_bytes(repo, sha, path)


@pytest.fixture(autouse=True)
def _synthetic_skill_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    real_reader_for, real_skill = av._reader_for, av._swarm_audit()

    class Skill:
        @staticmethod
        def verify(root: Path) -> list[str]:
            doc = json.loads((root / "swarm-audit.json").read_text())
            return [] if doc.get("fixture") == SYNTHETIC_MARK else real_skill.verify(root)

    def reader_for(client: Any, reader: Any) -> Any:
        fallback = reader if reader is not None else client
        if not callable(getattr(fallback, "file_bytes", None)):
            fallback = None
        return _SyntheticOrigin(fallback)

    assert real_reader_for is not None
    monkeypatch.setattr(av, "_reader_for", reader_for)
    monkeypatch.setattr(av, "_swarm_audit", lambda: Skill)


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
    evidence: bool = True,
) -> dict[str, Any]:
    lines = [
        f"AUDIT {verdict} {REPO}#{PR}@{head}",
        "",
        "Auditor: auditor-1",
        f"Lane spec: {LANE_SPEC}",
    ]
    if ci is not None:
        lines.append(f"Required CI at {ci_sha or head}: {ci} success")
    # The default fixture cites (synthetic) skill evidence; ``evidence=False`` is a bare PASS,
    # accepted on the auditor's judgment since CIR-L10.
    if evidence and verdict == "PASS":
        lines.append(evidence_line(REPO, PR, head))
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


# Skill evidence at acceptance, amended by lane CIR-L10 (operator CIR-D1 A supersedes the CTO
# REMEDIATE 1920 requirement): the bundle is evidence when provided, never a universal hard
# dependency. The two enforce-mode tests run the real merge path
# (stack_safe_merge.merge_precondition) under a tmp enforce policy; the shipped policy files are
# not changed. The third pins the shipped ``report`` mode, where an evidence-less PASS is no
# finding.


def test_enforce_accepts_a_bare_pass_and_refuses_an_unverified_bundle(
    tmp_path, monkeypatch
) -> None:
    """CIR-L10 (operator CIR-D1 A supersedes CTO REMEDIATE 1920): on the real merge path a PASS
    citing no bundle rests on the auditor's judgment; a cited bundle that does not verify is
    evidence against the PASS and still refuses."""
    _mode(tmp_path, monkeypatch, "enforce")
    _wire(monkeypatch, FakeVerdicts([_verdict(LIVE, evidence=False)]), FakeChecks())
    assert ssm.merge_precondition(REPO, str(PR), LIVE) is None
    bad = _verdict(LIVE)
    bad["body"] = bad["body"].replace(EVIDENCE_DIGEST, "7" * 64)
    _wire(monkeypatch, FakeVerdicts([bad]), FakeChecks())
    record = ssm.merge_precondition(REPO, str(PR), LIVE)
    assert record is not None and record["status"] == "MERGE_PENDING"
    assert [f["code"] for f in record["precondition"]["findings"]] == ["SKILL_EVIDENCE_UNVERIFIED"]


def test_enforce_accepts_the_same_pass_with_verified_skill_evidence(tmp_path, monkeypatch) -> None:
    _mode(tmp_path, monkeypatch, "enforce")
    _wire(monkeypatch, FakeVerdicts([_verdict(LIVE)]), FakeChecks())
    assert ssm.merge_precondition(REPO, str(PR), LIVE) is None


def test_shipped_report_mode_has_nothing_to_report_for_an_evidence_less_pass(
    monkeypatch, capsys
) -> None:
    """The shipped merge-policy.json puts Cursor-Governance in ``report`` and
    merge-authority.json scopes no routine PR. Since CIR-L10 an evidence-less PASS is no
    finding at all, so report mode has nothing to report about it."""
    monkeypatch.delenv(merge_policy.POLICY_FILE_ENV, raising=False)
    assert merge_policy.mode_for(REPO) == ("report", None)
    assert not ssm.merge_authority_switch.routine(REPO, str(PR))
    _wire(monkeypatch, FakeVerdicts([_verdict(LIVE, evidence=False)]), FakeChecks())
    assert ssm.merge_precondition(REPO, str(PR), LIVE) is None
    err = capsys.readouterr().err
    assert "SKILL_EVIDENCE_MISSING" not in err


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
    # Every check at LIVE is green; the FIX-FIRST read is covered in
    # test_stack_safe_merge_fix_first.py, so the merge policy is what is judged here.
    monkeypatch.setattr(ssm, "fix_first_refusal", lambda repo, pr, head: None)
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


# --- verified skill evidence (lane AUD-SUCC-VERDICT, AUD:390-406) -----------------------------
# Bundles come from the l9-pr-audit skill itself (#1911). A docs-only snapshot leaves two owed
# items (probe:merged_tree, and probe:law_conformance since no --law-file is named); judging both
# PASS still concludes UNRESOLVED, because the Bind step is pending F-AUD-DCB.

SWARM = REPO_ROOT / "skills" / "l9-pr-audit" / "scripts" / "swarm_audit.py"
EVIDENCE_SHA = "e" * 40
EVIDENCE_DIR = "audit/pr-71"
CRITERION = "tests/ops/autonomy/test_audit_criterion.py"
CRITERION_SHA = "1" * 64


def _swarm(*args: object) -> None:
    import os  # noqa: PLC0415
    import subprocess  # noqa: PLC0415

    done = subprocess.run(
        [sys.executable, str(SWARM), *map(str, args)],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr


def _skill_bundle(tmp: Path, *, pr: int = PR, judge: bool = True) -> Path:
    snap = tmp / f"snapshot-{pr}.json"
    snap.write_text(
        json.dumps(
            {
                "repository": REPO,
                "pr_number": pr,
                "base_sha": EARLIER,
                "head_sha": LIVE,
                "intent": {"source_kind": "PR_BODY", "original_pr_prompt_available": False},
                "files": [
                    {
                        "path": "docs/guide.md",
                        "previous_path": None,
                        "status": "modified",
                        "additions": 1,
                        "deletions": 1,
                        "patch": "@@ -1,1 +1,1 @@\n-old\n+new\n",
                        "base_content": "old\n",
                        "head_content": "new\n",
                    }
                ],
                "ci_failures": [],
                "review_threads": [],
            }
        )
    )
    run = tmp / f"run-{pr}"
    _swarm("run", "--snapshot", snap, "--out", run)
    if not judge:
        return run
    judgment = tmp / f"judgment-{pr}.json"
    judgment.write_text(
        json.dumps(
            {
                "schema": "l9.pr-audit.swarm-judgment/v1",
                "repository": REPO,
                "pr_number": pr,
                "head_sha": LIVE,
                "dispositions": [
                    {
                        "item": "probe:merged_tree",
                        "disposition": "PASS",
                        "rationale": "no related PR",
                        "evidence": ["frozen PR set"],
                    },
                    {
                        "item": "probe:law_conformance",
                        "disposition": "PASS",
                        "rationale": "the repository law governs nothing docs/guide.md changes",
                        "evidence": ["AGENTS.md read against docs/guide.md"],
                    },
                ],
            }
        )
    )
    out = tmp / f"judged-{pr}"
    _swarm("conclude", "--bundle", run, "--judgment", judgment, "--out", out)
    return out


class FakeOrigin:
    """Serves one bundle under ``EVIDENCE_DIR`` at ``EVIDENCE_SHA``; any other read is absent."""

    def __init__(self, bundle: Path) -> None:
        self.files = {
            f"{EVIDENCE_DIR}/{p.relative_to(bundle).as_posix()}": p.read_bytes()
            for p in bundle.rglob("*")
            if p.is_file()
        }

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        return self.files.get(path) if sha == EVIDENCE_SHA else None


def _with_evidence(comment: dict[str, Any], bundle: Path, digest: str | None = None) -> None:
    digest = (
        digest
        or json.loads((bundle / "swarm-audit.json").read_text())["evidence_binding"]["digest"]
    )
    comment["body"] += (
        f"\nAudit evidence: {REPO}:{EVIDENCE_DIR}/swarm-audit.json@{EVIDENCE_SHA} sha256:{digest}"
    )


def _evaluate_with(comments: list[dict[str, Any]], tree: Any = None, **kw: Any):
    return merge_policy.evaluate(
        REPO,
        PR,
        LIVE,
        verdict_client=FakeVerdicts(comments),
        checks_client=FakeChecks(),
        tree_client=tree,
        **kw,
    )


def test_a_pass_resting_on_an_unresolved_bundle_is_not_met(tmp_path: Path) -> None:
    """CIR-L10: real undispositioned work in a cited bundle still blocks; the pending
    F-AUD-DCB Bind is not what blocks it."""
    bundle = _skill_bundle(tmp_path, judge=False)
    comment = _verdict(LIVE, evidence=False)
    _with_evidence(comment, bundle)
    result = _evaluate_with([comment], FakeOrigin(bundle))
    assert _codes(result)[0] == "SKILL_EVIDENCE_UNRESOLVED"
    assert "bind:F-AUD-DCB" not in result.findings[0].detail
    assert not result.met


def test_a_pass_resting_on_a_fully_judged_bundle_is_met_with_the_bind_pending(
    tmp_path: Path,
) -> None:
    """CIR-L10: a genuine bundle the real skill verifier accepts, judged clean, carries a PASS
    while F-AUD-DCB is still unadmitted."""
    bundle = _skill_bundle(tmp_path)
    comment = _verdict(LIVE, evidence=False)
    _with_evidence(comment, bundle)
    result = _evaluate_with([comment], FakeOrigin(bundle))
    assert result.met, result.findings
    assert av.pending_bindings() == ["bind:F-AUD-DCB"]


def test_a_pass_resting_on_another_prs_bundle_is_a_subject_mismatch(tmp_path: Path) -> None:
    bundle = _skill_bundle(tmp_path, pr=PR + 1)
    comment = _verdict(LIVE, evidence=False)
    _with_evidence(comment, bundle)
    result = _evaluate_with([comment], FakeOrigin(bundle))
    assert _codes(result)[0] == "SKILL_EVIDENCE_SUBJECT_MISMATCH"


def test_a_pass_citing_another_digest_is_unverified(tmp_path: Path) -> None:
    bundle = _skill_bundle(tmp_path)
    comment = _verdict(LIVE, evidence=False)
    _with_evidence(comment, bundle, digest="0" * 64)
    result = _evaluate_with([comment], FakeOrigin(bundle))
    assert _codes(result)[0] == "SKILL_EVIDENCE_UNVERIFIED"


def test_a_pass_whose_bundle_cannot_be_read_is_unverified(tmp_path: Path) -> None:
    bundle = _skill_bundle(tmp_path, judge=False)
    origin = FakeOrigin(bundle)
    origin.files = {k: v for k, v in origin.files.items() if "/ledgers/" not in k}
    comment = _verdict(LIVE, evidence=False)
    _with_evidence(comment, bundle)
    result = _evaluate_with([comment], origin)
    assert _codes(result)[0] == "SKILL_EVIDENCE_UNVERIFIED"
    assert "AUDIT_EVIDENCE_UNREADABLE" in result.findings[0].detail


def test_a_pass_without_a_bundle_is_met_as_auditor_judgment() -> None:
    """CIR-L10 (operator CIR-D1 A supersedes CTO REMEDIATE 1920): a PASS citing no bundle is
    met on the auditor's judgment and is never labelled verified. No flag was added for it."""
    comment = _verdict(LIVE, evidence=False)
    result = _evaluate_with([comment])
    assert result.met, result.findings
    record = av.verify(REPO, PR, LIVE, FakeVerdicts([comment]))
    assert isinstance(record, av.VerdictRecord), record
    assert av.evidence_class(record) == "auditor-judgment (bundle not provided)"
    assert "require_skill_evidence" not in merge_policy.evaluate.__code__.co_varnames


def test_the_same_pass_with_verified_evidence_is_met() -> None:
    assert _evaluate_with([_verdict(LIVE)]).met


def test_a_pure_merge_carries_a_parent_pass_with_or_without_a_bundle() -> None:
    """CIR-L10: pure_merge_carry accepts the parent's PASS through audit_verdict.verify, which
    (operator CIR-D1 A) accepts a PASS citing no bundle on the auditor's judgment; the carry
    stays bound to a pure merge of the base into the audited head."""
    audited, base_tip = EARLIER, "c" * 40

    class Facts:
        def parents(self, repo: str, sha: str) -> list[str]:
            return [audited, base_tip]

        def on_base(self, repo: str, pr: int, sha: str) -> bool:
            return sha == base_tip

        def changed_paths(self, repo: str, base: str, head: str) -> set[str]:
            return {"a.py"} if base == audited else {"b.py"}

    for evidence, carried in ((False, True), (True, True)):
        result = merge_policy.evaluate(
            REPO,
            PR,
            LIVE,
            verdict_client=FakeVerdicts([_verdict(audited, evidence=evidence)]),
            checks_client=FakeChecks(),
            merge_facts=Facts(),
        )
        assert (result.carried_from is not None) is carried, (evidence, result)
        assert result.met is carried, (evidence, result.findings)


def _fail_naming(head: str, sha: str, comment_id: int) -> dict[str, Any]:
    comment = _verdict(head, verdict="FAIL", comment_id=comment_id)
    comment["body"] += f"\nAudit tests:\n- {CRITERION} sha256:{sha} expect:fail"
    return comment


def _pass_naming(sha: str | None, comment_id: int = 30) -> dict[str, Any]:
    comment = _verdict(LIVE, comment_id=comment_id)
    if sha is not None:
        comment["body"] += f"\nAudit tests:\n- {CRITERION} sha256:{sha}"
    return comment


class Tree:
    """A tree that holds nothing: audit-test findings are not what these tests assert."""

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        return None


def test_a_pass_that_drops_an_established_criterion_is_not_met() -> None:
    result = _evaluate_with([_fail_naming(EARLIER, CRITERION_SHA, 20), _pass_naming(None)])
    assert "CRITERION_DROPPED" in _codes(result)
    assert CRITERION in next(f.detail for f in result.findings if f.code == "CRITERION_DROPPED")


def test_a_pass_that_changes_an_established_criterion_is_not_met() -> None:
    result = _evaluate_with(
        [_fail_naming(EARLIER, CRITERION_SHA, 20), _pass_naming("2" * 64)], Tree()
    )
    assert "CRITERION_CHANGED" in _codes(result)
    assert "CRITERION_DROPPED" not in _codes(result)


def test_a_criterion_refreshed_by_a_later_fail_is_kept() -> None:
    comments = [
        _fail_naming(EARLIER, CRITERION_SHA, 20),
        _fail_naming(EARLIER, "2" * 64, 21),
        _pass_naming("2" * 64),
    ]
    codes = _codes(_evaluate_with(comments, Tree()))
    assert "CRITERION_CHANGED" not in codes and "CRITERION_DROPPED" not in codes


def test_a_closure_witness_is_an_established_criterion() -> None:
    fail = _verdict(EARLIER, verdict="FAIL", comment_id=20)
    fail["body"] += (
        "\n\n**Finding F1: boundary**\n"
        f"- **Negative regression witness:** `{CRITERION}` sha256 `{CRITERION_SHA}`"
    )
    assert "CRITERION_DROPPED" in _codes(_evaluate_with([fail, _pass_naming(None)]))


def test_unreadable_earlier_verdicts_never_clear_the_criteria() -> None:
    class Flaky(FakeVerdicts):
        def issue_comments(self, repo: str, pr: int) -> Sequence[Mapping[str, Any]]:
            self.reads = getattr(self, "reads", 0) + 1
            if self.reads >= 3:  # verify, then the supersede check, then the criteria read
                raise RuntimeError("HTTP 502")
            return self.comments

    result = merge_policy.evaluate(
        REPO, PR, LIVE, verdict_client=Flaky([_verdict(LIVE)]), checks_client=FakeChecks()
    )
    assert "CRITERIA_UNREADABLE" in _codes(result)


def test_a_fail_at_an_intermediate_head_stops_the_chain() -> None:
    # PASS at EARLIER, then a base merge MID that received a FAIL, then another base merge: the
    # newer FAIL is an unresolved audit, so the older PASS is never carried past it (#2022 P1).
    verdicts = FakeVerdicts([_verdict(EARLIER), _verdict(MID, verdict="FAIL", comment_id=11)])
    record, why = merge_policy.pure_merge_carry(
        REPO,
        PR,
        LIVE,
        verdict_client=verdicts,
        merge_facts=FakeChainFacts(),  # type: ignore[arg-type]
    )
    assert record is None and f"intermediate head {MID} has an audit refusal" in why
    result = merge_policy.evaluate(
        REPO,
        PR,
        LIVE,
        verdict_client=verdicts,
        checks_client=FakeChecks(),
        merge_facts=FakeChainFacts(),  # type: ignore[arg-type]
    )
    assert not result.met and result.carried_from is None


def test_a_malformed_verdict_at_an_intermediate_head_stops_the_chain() -> None:
    # PR audit F01: PASS at EARLIER, then a base merge MID whose only verdict is MALFORMED (a
    # verdict line naming MID whose body does not parse), then another base merge. A malformed
    # verdict is an unresolved audit, not an absent one: the older PASS is never carried past it.
    malformed = _verdict(MID, comment_id=11)
    malformed["body"] += f"\nRequired CI at {MID}: 1/1 success"  # a second CI line: malformed
    verdicts = FakeVerdicts([_verdict(EARLIER), malformed])
    record, why = merge_policy.pure_merge_carry(
        REPO,
        PR,
        LIVE,
        verdict_client=verdicts,
        merge_facts=FakeChainFacts(),  # type: ignore[arg-type]
    )
    assert record is None
    assert f"intermediate head {MID} has an audit refusal" in why
    assert "VERDICT_MALFORMED_AT_HEAD" in why
    result = merge_policy.evaluate(
        REPO,
        PR,
        LIVE,
        verdict_client=verdicts,
        checks_client=FakeChecks(),
        merge_facts=FakeChainFacts(),  # type: ignore[arg-type]
    )
    assert not result.met and result.carried_from is None


def test_an_absent_intermediate_verdict_still_continues_the_chain() -> None:
    # The complement of F01: a malformed verdict about ANOTHER head does not stop the walk past
    # an intermediate head that has no verdict at all.
    other = _verdict(BASE_ONE, comment_id=12)
    other["body"] += f"\nRequired CI at {BASE_ONE}: 1/1 success"
    record, why = merge_policy.pure_merge_carry(
        REPO,
        PR,
        LIVE,
        verdict_client=FakeVerdicts([_verdict(EARLIER), other]),
        merge_facts=FakeChainFacts(),  # type: ignore[arg-type]
    )
    assert record is not None and record.head_sha == EARLIER, why


# --- CIR-L7: the SAFE-MERGE-CHAIN handlers name the read failures they tolerate ---------------
#
# Nightly sink 48954469846 counted a new L9-PYTHON-BROAD-EXCEPT finding (#2594) in this module
# from #2022's two `except Exception` handlers. Each now catches merge_policy._REMOTE_READ_FAULTS;
# these tests pin that every tolerated fault still yields the fail-closed outcome its comment
# states, and that a fault outside the set is not swallowed as "unreadable".

_TOLERATED = [
    RuntimeError("gh api: HTTP 502"),
    OSError("gh: not found"),
    merge_policy.subprocess.TimeoutExpired(["gh", "api"], 60),
    json.JSONDecodeError("Expecting value", "", 0),
    KeyError("parents"),
    TypeError("'NoneType' object is not iterable"),
    AttributeError("'list' object has no attribute 'get'"),
]
_TOLERATED_IDS = [type(fault).__name__ for fault in _TOLERATED]


class _FaultingChainFacts(FakeChainFacts):
    """The chain walk's first remote read (``parents``) fails with ``fault``."""

    def __init__(self, fault: BaseException) -> None:
        super().__init__()
        self.fault = fault

    def parents(self, repo: str, sha: str) -> Sequence[str]:
        raise self.fault


class _FaultingVerdicts(FakeVerdicts):
    """A verdict client whose comment read fails with ``fault``."""

    def __init__(self, fault: BaseException) -> None:
        super().__init__([])
        self.fault = fault

    def issue_comments(self, repo: str, pr: int) -> Sequence[Mapping[str, Any]]:
        raise self.fault


def test_the_tolerated_read_faults_are_exactly_the_named_set() -> None:
    assert set(merge_policy._REMOTE_READ_FAULTS) == {  # noqa: SLF001 - the contract under test
        RuntimeError,
        OSError,
        merge_policy.subprocess.SubprocessError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
    }
    assert Exception not in merge_policy._REMOTE_READ_FAULTS  # noqa: SLF001
    assert BaseException not in merge_policy._REMOTE_READ_FAULTS  # noqa: SLF001


@pytest.mark.parametrize("fault", _TOLERATED, ids=_TOLERATED_IDS)
def test_an_unreadable_chain_carries_nothing(fault: BaseException) -> None:
    # base_merge_chain_carry: "unproven is never an exemption".
    record, why = merge_policy.base_merge_chain_carry(
        REPO,
        PR,
        LIVE,
        verdict_client=FakeVerdicts([_verdict(EARLIER)]),
        merge_facts=_FaultingChainFacts(fault),  # type: ignore[arg-type]
    )
    assert record is None
    assert why.startswith(f"chain of base merges into {LIVE} unproven: ")


@pytest.mark.parametrize("fault", _TOLERATED, ids=_TOLERATED_IDS)
def test_an_unreadable_comment_list_counts_as_malformed(fault: BaseException) -> None:
    # _malformed_verdict_at: "unreadable is unresolved, never absent".
    assert merge_policy._malformed_verdict_at(  # noqa: SLF001 - the narrowed site under test
        _FaultingVerdicts(fault),  # type: ignore[arg-type]
        REPO,
        PR,
        EARLIER,
    )


def test_a_fault_outside_the_named_set_is_not_swallowed_as_unreadable() -> None:
    # A defect (here ArithmeticError) is not an unreadable fact: it propagates, and the merge
    # tool's evaluate() raises instead of carrying a PASS, which is also closed.
    with pytest.raises(ArithmeticError):
        merge_policy.base_merge_chain_carry(
            REPO,
            PR,
            LIVE,
            verdict_client=FakeVerdicts([_verdict(EARLIER)]),
            merge_facts=_FaultingChainFacts(ArithmeticError("defect")),  # type: ignore[arg-type]
        )
    with pytest.raises(ArithmeticError):
        merge_policy._malformed_verdict_at(  # noqa: SLF001
            _FaultingVerdicts(ArithmeticError("defect")),  # type: ignore[arg-type]
            REPO,
            PR,
            EARLIER,
        )
