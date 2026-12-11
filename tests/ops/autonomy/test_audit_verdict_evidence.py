"""Lane A4: the evidence-bound l9.audit-verdict/v1, amended in place (CA-D12).

Spec: docs/campaigns/12-08-26/conformance-auditor/A4-evidence-bound-verdict.md. These tests hold:

* every real verdict comment of this campaign (CG #1611, #1612, #1613) still parses, with the
  same verdict, and a record without the new blocks is byte-identical to the old shape;
* the per-finding closure record, the ``Audit tests:`` block and the obligation lines parse and
  round-trip through ``render_*``;
* a PASS naming an intentionally failing audit test, or listing a FAIL or UNKNOWN obligation, is
  refused.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import audit_verdict as av  # noqa: E402

FIXTURE = Path(__file__).with_name("a4_campaign_verdicts.json")
REPO = "Quantum-L9/Cursor-Governance"
PR = 7
HEAD = "c" * 40
SPEC = f"{REPO}:docs/campaigns/x.md@{'d' * 40}"
SHA_A = "1" * 64
SHA_B = "2" * 64
OLD_KEYS = {
    "schema",
    "repo",
    "pr",
    "head_sha",
    "verdict",
    "auditor",
    "comment_id",
    "issued_at",
    "members",
    "required_ci",
    "lane_spec",
}


def _comment(verdict: str, *extra: str) -> dict[str, Any]:
    body = [
        f"AUDIT {verdict} {REPO}#{PR}@{HEAD}",
        "",
        "Auditor: auditor-1",
        f"Required CI at {HEAD}: 6/6 success",
        f"Lane spec: {SPEC}",
        "",
        *extra,
    ]
    return {
        "id": 5,
        "created_at": "2026-12-08T01:00:00Z",
        "issue_url": f"https://api.github.com/repos/{REPO}/issues/{PR}",
        "body": "\n".join(body),
    }


def _real() -> list[dict[str, Any]]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["comments"]


# ------------------------------------------------- backward compatibility


@pytest.mark.parametrize("comment", _real(), ids=lambda c: str(c["id"]))
def test_every_campaign_verdict_still_parses(comment: dict[str, Any]) -> None:
    record = av.parse_comment(comment)
    assert isinstance(record, av.VerdictRecord), record
    assert record.verdict == comment["body"].split()[1]
    assert record.audit_tests is None and record.obligations == ()
    av.validate_record(record.to_dict())


def test_campaign_findings_become_closure_records() -> None:
    by_id = {c["id"]: av.parse_comment(c) for c in _real()}
    f1 = by_id[7501361799].closures  # CG#1613 FAIL F1
    assert [c.finding for c in f1] == ["F1"]
    fields = dict(f1[0].fields)
    assert fields["exact_failing_subject"].startswith("the `CANONICAL_LAW.md`")
    assert "\n" in fields["causal_mechanism"]  # nested bullets are kept as continuation lines
    assert f1[0].witness_tests == (
        (
            "tests/governance/test_authorized_independent_verification_contributions_audit.py",
            "6d77be720abd1239e7184c6b8fccfa2404fec1c639da9e00bda0e0a4ee45d2de",
        ),
    )
    passes = [r for r in by_id.values() if r.passed]
    assert passes and all(r.closures == () for r in passes)


def test_a_record_without_the_new_blocks_keeps_the_old_shape() -> None:
    record = av.parse_comment(_comment("PASS"))
    assert isinstance(record, av.VerdictRecord)
    assert set(record.to_dict()) == OLD_KEYS


# ------------------------------------------------- the amended grammar


def test_audit_tests_block_parses() -> None:
    record = av.parse_comment(
        _comment(
            "FAIL",
            "Audit tests:",
            f"- tests/ops/autonomy/test_x_audit.py sha256:{SHA_A}",
            f"- `tests/ops/autonomy/test_y_audit.py` sha256 `{SHA_B}` expect:fail",
            "",
            "prose after the block",
        )
    )
    assert isinstance(record, av.VerdictRecord), record
    assert record.audit_tests == (
        av.AuditTest("tests/ops/autonomy/test_x_audit.py", SHA_A),
        av.AuditTest("tests/ops/autonomy/test_y_audit.py", SHA_B, "fail"),
    )
    av.validate_record(record.to_dict())


def test_audit_tests_none_is_an_empty_list() -> None:
    record = av.parse_comment(_comment("PASS", "Audit tests: none"))
    assert isinstance(record, av.VerdictRecord)
    assert record.audit_tests == ()
    assert record.to_dict()["audit_tests"] == []


@pytest.mark.parametrize(
    "lines",
    [
        ["Audit tests:"],
        ["Audit tests: tests/x.py"],
        ["Audit tests: none", f"- tests/test_x.py sha256:{SHA_A}"],
        ["Audit tests:", "- tests/test_x.py sha256:abc"],
        ["Audit tests:", f"- ../escape/test_x.py sha256:{SHA_A}"],
        ["Audit tests:", f"- /abs/test_x.py sha256:{SHA_A}"],
        ["Audit tests:", f"- tests/test_x.py sha256:{SHA_A}", f"- tests/test_x.py sha256:{SHA_B}"],
        ["Audit tests: none", "", "Audit tests: none"],
    ],
)
def test_malformed_audit_tests_are_refused(lines: list[str]) -> None:
    refusal = av.parse_comment(_comment("FAIL", *lines))
    assert isinstance(refusal, av.Refusal)
    assert refusal.reason == av.AUDIT_TESTS_MALFORMED


def test_obligation_lines_parse() -> None:
    record = av.parse_comment(
        _comment(
            "PASS",
            "Obligation admitted_subjects_verifiable: PASS — validate-semantics SC-008 at head",
            "Obligation native_consumer_resolution: NOT_APPLICABLE",
            "",
            # CA-D23 (M-W1-3): NOT_APPLICABLE closes the claim only beside a zero-consumer census.
            "**Finding F1: no consumer of the admitted subject**",
            "- **Consumer census:** zero consumers",
        )
    )
    assert isinstance(record, av.VerdictRecord), record
    assert record.obligations == (
        av.Obligation("admitted_subjects_verifiable", "PASS", "validate-semantics SC-008 at head"),
        av.Obligation("native_consumer_resolution", "NOT_APPLICABLE"),
    )
    av.validate_record(record.to_dict())


@pytest.mark.parametrize(
    "line",
    [
        "Obligation made_up: PASS",
        "Obligation owner_authority: MAYBE",
        "Obligation owner_authority:",
    ],
)
def test_malformed_obligations_are_refused(line: str) -> None:
    refusal = av.parse_comment(_comment("FAIL", line))
    assert isinstance(refusal, av.Refusal)
    assert refusal.reason == av.OBLIGATION_MALFORMED


def test_an_obligation_stated_twice_is_refused() -> None:
    refusal = av.parse_comment(
        _comment("FAIL", "Obligation owner_authority: PASS", "Obligation owner_authority: FAIL")
    )
    assert isinstance(refusal, av.Refusal)
    assert refusal.reason == av.OBLIGATION_MALFORMED


# ------------------------------------------------- a PASS never rests on an unmet criterion


@pytest.mark.parametrize("state", ["UNKNOWN", "FAIL"])
def test_a_pass_listing_an_open_obligation_is_refused(state: str) -> None:
    refusal = av.parse_comment(
        _comment("PASS", f"Obligation integrated_subject_review: {state} — no combined proof")
    )
    assert isinstance(refusal, av.Refusal)
    assert refusal.reason == av.OBLIGATION_NOT_CLOSED


def test_a_fail_may_list_an_open_obligation() -> None:
    record = av.parse_comment(_comment("FAIL", "Obligation owner_authority: UNKNOWN"))
    assert isinstance(record, av.VerdictRecord)


def test_a_pass_naming_an_intentionally_failing_audit_test_is_refused() -> None:
    refusal = av.parse_comment(
        _comment(
            "PASS",
            "Audit tests:",
            f"- tests/ops/autonomy/test_x_audit.py sha256:{SHA_A} expect:fail",
        )
    )
    assert isinstance(refusal, av.Refusal)
    assert refusal.reason == av.PASS_WITH_FAILING_CRITERION


def test_an_open_obligation_pass_never_verifies(monkeypatch: pytest.MonkeyPatch) -> None:
    """verify() treats the refused PASS as a malformed verdict, never as a PASS."""

    class Client:
        def pull_head(self, repo: str, pr: int) -> str:
            return HEAD

        def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
            return [_comment("PASS", "Obligation owner_authority: UNKNOWN")]

    result = av.verify(REPO, PR, HEAD, Client())
    assert isinstance(result, av.Refusal)
    assert result.reason == av.VERDICT_MISSING


# ------------------------------------------------- round trips


def test_closure_round_trips() -> None:
    closure = av.Closure(
        "F3",
        "the gate admits an unbound receipt",
        (
            ("exact_failing_subject", "`ops/autonomy/x.py:42`"),
            ("causal_mechanism", "first line\n- nested one\n- nested two"),
            ("owner", "the lane builder"),
            ("minimum_fix", "bind the receipt"),
            (
                "negative_regression_witness",
                f"`tests/ops/autonomy/test_x_audit.py` sha256 `{SHA_A}`",
            ),
            ("independent_verification", "reproduced"),
            ("consumer_census", "ready-check only"),
            ("live_recovery_evidence", "n/a"),
            ("prevention_opportunity", "a validator"),
            ("unknowns", "none"),
        ),
    )
    text = av.render_closure(closure)
    record = av.parse_comment(_comment("FAIL", text))
    assert isinstance(record, av.VerdictRecord), record
    assert record.closures == (closure,)
    assert closure.witness_tests == (("tests/ops/autonomy/test_x_audit.py", SHA_A),)
    av.validate_record(record.to_dict())


def test_audit_tests_and_obligations_round_trip() -> None:
    tests = (
        av.AuditTest("tests/ops/autonomy/test_x_audit.py", SHA_A),
        av.AuditTest("tests/ops/autonomy/test_y_audit.py", SHA_B, "fail"),
    )
    obligations = (
        av.Obligation("owner_authority", "PASS", "registry entry names its owner"),
        av.Obligation("predecessor_identity", "NOT_APPLICABLE"),
    )
    record = av.parse_comment(
        _comment("FAIL", av.render_audit_tests(tests), "", av.render_obligations(obligations))
    )
    assert isinstance(record, av.VerdictRecord), record
    assert record.audit_tests == tests
    assert record.obligations == obligations
    assert av.parse_comment(_comment("PASS", av.render_audit_tests(()))).audit_tests == ()  # type: ignore[union-attr]


# ------------------------------------------------- narrow supersede (directive M-A4-3)

OTHER_HEAD = "9" * 40
GRANT = "Grant: CA-D15 — Repo.mk is admitted to the lane's write paths"


def _at(
    verdict: str, comment_id: int, *extra: str, auditor: str = "auditor-1", head: str = HEAD
) -> dict[str, Any]:
    comment = _comment(verdict, *extra)
    comment["id"] = comment_id
    comment["created_at"] = f"2026-12-08T01:{comment_id:02d}:00Z"
    comment["body"] = (
        comment["body"]
        .replace(f"@{HEAD}", f"@{head}")
        .replace("Auditor: auditor-1", f"Auditor: {auditor}")
    )
    return comment


class _Client:
    def __init__(self, comments: list[dict[str, Any]]) -> None:
        self.comments = comments

    def pull_head(self, repo: str, pr: int) -> str:
        return HEAD

    def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
        return self.comments


@pytest.fixture()
def published(monkeypatch: pytest.MonkeyPatch) -> None:
    import campaign_pack

    monkeypatch.setattr(
        campaign_pack,
        "check",
        lambda repo, path, commit, client: campaign_pack.PackSpec(repo, path, commit),
    )


SCOPE_FAIL = "**Finding F1: the lane edits Repo.mk outside its write paths**"

# --- verified skill evidence for accepted PASS fixtures (CTO REMEDIATE 1920) -------------------
# A PASS is accepted only with verified l9-pr-audit skill evidence. No genuine bundle can conclude
# NO_FINDINGS until the Bind coordinate F-AUD-DCB is admitted, so an accepted PASS fixture cites a
# marked synthetic NO_FINDINGS document. Only that marked document skips the skill's re-derivation;
# presence, digest, subject and outcome are still checked. Removal trigger: F-AUD-DCB admitted.
SYNTHETIC_MARK = "l9-test-synthetic-no-findings"
EVIDENCE_COMMIT = "9" * 40
EVIDENCE_DIGEST = "8" * 64
EVIDENCE_PATH = f"evidence/pr-{PR}/{HEAD}/swarm-audit.json"
EVIDENCE = f"Audit evidence: {REPO}:{EVIDENCE_PATH}@{EVIDENCE_COMMIT} sha256:{EVIDENCE_DIGEST}"


@pytest.fixture()
def verified_skill_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    doc = json.dumps(
        {
            "fixture": SYNTHETIC_MARK,
            "repository": REPO,
            "pr_number": PR,
            "head_sha": HEAD,
            "evidence_binding": {"files": {}, "digest": EVIDENCE_DIGEST},
            "conclusion": {"outcome": "NO_FINDINGS", "findings": [], "blockers": []},
        }
    ).encode()

    class Origin:
        def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
            return doc if (sha, path) == (EVIDENCE_COMMIT, EVIDENCE_PATH) else None

    real_skill = av._swarm_audit()

    class Skill:
        @staticmethod
        def verify(root: Path) -> list[str]:
            marked = json.loads((root / "swarm-audit.json").read_text()).get("fixture")
            return [] if marked == SYNTHETIC_MARK else real_skill.verify(root)

    monkeypatch.setattr(av, "_reader_for", lambda client, reader: Origin())
    monkeypatch.setattr(av, "_swarm_audit", lambda: Skill)


@pytest.mark.usefixtures("published", "verified_skill_evidence")
def test_a_granted_supersede_by_the_same_auditor_stands() -> None:
    comments = [_at("FAIL", 1, SCOPE_FAIL), _at("PASS", 2, "Supersedes: 1", GRANT, EVIDENCE)]
    record = av.verify(REPO, PR, HEAD, _Client(comments))
    assert isinstance(record, av.VerdictRecord), record
    assert (record.comment_id, record.supersedes) == (2, 1)
    assert record.grant == av.Grant("CA-D15", "Repo.mk is admitted to the lane's write paths")
    av.validate_record(record.to_dict())


@pytest.mark.usefixtures("published")
def test_a_supersede_by_another_auditor_still_contradicts() -> None:
    comments = [
        _at("FAIL", 1, SCOPE_FAIL),
        _at("PASS", 2, "Supersedes: 1", GRANT, auditor="auditor-2"),
    ]
    result = av.verify(REPO, PR, HEAD, _Client(comments))
    assert isinstance(result, av.Refusal)
    assert result.reason == av.VERDICT_CONTRADICTED


@pytest.mark.usefixtures("published")
def test_no_supersedes_line_still_contradicts() -> None:
    result = av.verify(REPO, PR, HEAD, _Client([_at("FAIL", 1, SCOPE_FAIL), _at("PASS", 2)]))
    assert isinstance(result, av.Refusal)
    assert result.reason == av.VERDICT_CONTRADICTED


@pytest.mark.usefixtures("published")
@pytest.mark.parametrize(
    "comments",
    [
        # the target is a verdict at another head of this PR
        [_at("FAIL", 1, SCOPE_FAIL, head=OTHER_HEAD), _at("PASS", 2, "Supersedes: 1", GRANT)],
        # the target is no verdict on this PR (another PR's comment, or none at all)
        [_at("FAIL", 1, SCOPE_FAIL), _at("PASS", 2, "Supersedes: 99", GRANT)],
        # the target is not earlier
        [_at("PASS", 2, "Supersedes: 3", GRANT), _at("PASS", 3)],
    ],
)
def test_a_supersede_of_the_wrong_verdict_is_refused(comments: list[dict[str, Any]]) -> None:
    result = av.verify(REPO, PR, HEAD, _Client(comments))
    assert isinstance(result, av.Refusal)
    assert result.reason == av.SUPERSEDE_REFUSED


@pytest.mark.usefixtures("published")
@pytest.mark.parametrize(
    "red",
    [
        ("Audit tests:", f"- tests/ops/autonomy/test_x_audit.py sha256:{SHA_A} expect:fail"),
        (
            SCOPE_FAIL,
            "- **Negative regression witness:** "
            f"`tests/ops/autonomy/test_x_audit.py` sha256 `{SHA_A}`",
        ),
    ],
)
def test_a_grant_never_supersedes_a_red_criterion(red: tuple[str, str]) -> None:
    comments = [_at("FAIL", 1, *red), _at("PASS", 2, "Supersedes: 1", GRANT)]
    result = av.verify(REPO, PR, HEAD, _Client(comments))
    assert isinstance(result, av.Refusal)
    assert result.reason == av.SUPERSEDE_REFUSED
    assert "never a red criterion" in result.detail


@pytest.mark.parametrize(
    "lines",
    [
        ["Supersedes: 1"],
        [GRANT],
        ["Supersedes: one", GRANT],
        ["Supersedes: 1", "Grant: CA-D15"],
        ["Supersedes: 1", "Grant: lowercase — scope"],
        ["Supersedes: 1", "Supersedes: 2", GRANT],
    ],
)
def test_a_malformed_supersede_is_refused(lines: list[str]) -> None:
    refusal = av.parse_comment(_comment("PASS", *lines))
    assert isinstance(refusal, av.Refusal)
    assert refusal.reason == av.SUPERSEDE_MALFORMED


# ------------------------------------------------- an unextracted witness is red (M-A4-4 F1)


@pytest.mark.usefixtures("published")
def test_a_witness_the_parser_cannot_extract_is_still_red() -> None:
    witness = (
        "- **Negative regression witness:** the existing guards. `test_pr_ci_test_coverage.py` "
        "has sha256 `63723f17…51cf`."
    )
    comments = [_at("FAIL", 1, SCOPE_FAIL, witness), _at("PASS", 2, "Supersedes: 1", GRANT)]
    result = av.verify(REPO, PR, HEAD, _Client(comments))
    assert isinstance(result, av.Refusal)
    assert result.reason == av.SUPERSEDE_REFUSED
    assert "unextracted negative regression witness" in result.detail


@pytest.mark.parametrize("stated", ["n/a (docs)", "none", "None.", "`n/a`", ""])
def test_a_witness_stating_none_names_no_criterion(stated: str) -> None:
    record = av.parse_comment(
        _comment("FAIL", SCOPE_FAIL, f"- **Negative regression witness:** {stated}")
    )
    assert isinstance(record, av.VerdictRecord)
    assert av._red_criteria(record) == []


def test_every_real_campaign_fail_names_a_red_criterion() -> None:
    """The FAILs of this campaign that describe a finding all name a criterion still red."""
    for comment in _real():
        record = av.parse_comment(comment)
        assert isinstance(record, av.VerdictRecord)
        if not record.passed and record.closures:
            assert av._red_criteria(record), comment["id"]
