"""W1: commissioning of the conformance-auditor seam (campaign conformance-auditor-2026-12-08).

SPEC and record: docs/campaigns/12-08-26/conformance-auditor/W1-commissioning.md.

These tests exercise merged code paths end to end; they restate no spec. Only the GitHub REST
reads (the open PR's number and file list) are stubbed. Everything else is real: git, the bare
remote, the host observer, the A3b decision, the raw-push verdict, the publisher CLI, the A4
parser and ``verify``, the A5 composition evaluator, and the GitHub merge-authorization rule.

1. Placeholder-first is the operating path. The A3/A3b admission path is INERT (CA-Q7 option A):
   with the real host-attestation capability it refuses an assigned auditor's contribution with
   HOST_ATTESTATION_UNAVAILABLE, while the auditor's fill of the builder's placeholder lands. The
   admission path is UNKNOWN (not live) until #1623; nothing here makes it admit.
2. The A4 verdict (l9.audit-verdict/v1) carries the 10-point closure record; a PASS missing
   required evidence is refused, and a supersede of a red criterion fails closed.
3. Upstream-first §10 negative witnesses, each a failing input that is REJECTED:
   a. agent-generated approval accepted as human approval;
   b. absent scanner output treated as "fixed" (live instance: l9-ci-core
      ``nightly_sink.retired()``, SINK-RETIRE-Q1, owned by the CG CTO; witnessed here only in
      Cursor-Governance's own verdict path);
   c. registration passes but the consumer rejects.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import audit_verdict as av  # noqa: E402
import first_publication_gate as fpg  # noqa: E402
import github_merge_authorization as gma  # noqa: E402
import session_role  # noqa: E402
from launch_record_fixture import (  # noqa: E402
    commission_input,
    commission_response,
    launched_seed,
)


def _swarm_module() -> Any:
    spec = importlib.util.spec_from_file_location(
        "w1_swarm_audit", ROOT / "skills" / "l9-pr-audit" / "scripts" / "swarm_audit.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # Load without writing bytecode: the skill self-test rejects __pycache__ in the pack.
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


swarm = _swarm_module()

# --------------------------------------------------------------------------------------------
# 1. Placeholder-first, end to end, with the admission path INERT
# --------------------------------------------------------------------------------------------

HOST = "w1-host-session"
REMOTE = "session_w1_auditor"
CTO = "session_w1_cto"
OWNER_REPO = "Quantum-L9/Cursor-Governance"
PR_NUMBER = 4343
LANE_PR = f"{OWNER_REPO}#{PR_NUMBER}"
BRANCH = "agent/builder/lane-w1"
AUDIT_BRANCH = "audit/lane-w1"
SEED_UUID = "2fa0df67-0000-4000-8000-0000000000a1"
PLACEHOLDER = "tests/ops/autonomy/test_lane_w1_audit.py"
EXTRA = "tests/ops/autonomy/test_lane_w1_extra_audit.py"
IMPL = "pkg/impl.py"
RED = b'"""Audit criterion for lane W1."""\n\n\ndef test_defect():\n    assert 1 + 1 == 3\n'


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _show(repo: Path, rev: str, path: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(repo), "show", f"{rev}:{path}"], check=True, capture_output=True
    ).stdout


@pytest.fixture
def lane(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The builder's lane PR on a bare remote: an implementation change plus an EMPTY
    placeholder at the auditor test path, in the PR's first push (AGENTS.md placeholder-first).

    The host-attestation capability is NOT patched: ``session_role.host_attestation`` is the
    real, merged one (CA-Q7 = INERT).
    """
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("L9_SESSION_ROLE_DIR", raising=False)
    monkeypatch.delenv("L9_SESSION_ASSIGNMENT_DIR", raising=False)
    monkeypatch.setattr(session_role, "_account_home", lambda: home)
    for name in session_role.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", HOST)
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", "cse_w1_auditor")
    monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    repo = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    (repo / "pkg").mkdir()
    (repo / IMPL).write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "remote", "add", "origin", str(bare))
    _git(repo, "push", "-q", "origin", "main")
    _git(repo, "fetch", "-q", "origin")
    _git(repo, "switch", "-q", "-c", BRANCH)
    (repo / IMPL).write_text("VALUE = 2\n", encoding="utf-8")
    placeholder = repo / PLACEHOLDER
    placeholder.parent.mkdir(parents=True)
    placeholder.write_bytes(b"")
    _git(repo, "add", "--", IMPL, PLACEHOLDER)
    _git(repo, "commit", "-q", "-m", "builder: lane W1 + empty auditor placeholder")
    _git(repo, "push", "-q", "-u", "origin", BRANCH)
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    monkeypatch.setattr(
        fpg, "_open_pr_files", lambda root, branch, remote="origin": {IMPL, PLACEHOLDER}
    )
    monkeypatch.setattr(
        fpg, "_open_pr_number", lambda root, branch, remote="origin": (OWNER_REPO, PR_NUMBER)
    )
    # AUD-SUCC-RETIRE: the decision reads the lane PR the receipt names (REST, stubbed); the
    # auditor's own branch has no PR yet (a first publication).
    monkeypatch.setattr(
        fpg,
        "_lane_pull",
        lambda root, lane_pr, remote="origin": (
            {"head_ref": BRANCH, "state": "open"} if lane_pr == LANE_PR else None
        ),
    )
    real_number = fpg._open_pr_number
    monkeypatch.setattr(
        fpg,
        "_open_pr_number",
        lambda root, branch, remote="origin": (
            None if branch == AUDIT_BRANCH else real_number(root, branch, remote)
        ),
    )
    return repo


def _assign(home: Path) -> None:
    """Assign this session as the lane's auditor through the real host observer, from its own
    ``get_session`` / ``get_event`` tool calls in the host transcript (A3 SPEC §2.4)."""
    session_role.register_auditor(CTO)
    transcript = home / ".claude" / "projects" / "-work" / f"{HOST}.jsonl"
    transcript.parent.mkdir(parents=True, exist_ok=True)
    seed = launched_seed(  # CG#1623: the commissioned CTO's launch record
        f"CTO ASSIGN W1 [M-W1].\n\nBrief-Kind: auditor\nLane-PR: {LANE_PR}\n# Lane W1 audit\n",
        CTO,
    )
    calls = [
        (
            session_role.SESSION_TOOL,
            {},
            json.dumps({"ccr": {"id": REMOTE, "parent_session_id": CTO}}),
        ),
        # CG#1623: the parent's commissioning event, read from the server.
        (session_role.ASSIGNMENT_TOOL, commission_input(CTO), commission_response()),
        (
            session_role.ASSIGNMENT_TOOL,
            {"session_id": REMOTE, "event_uuid": SEED_UUID},
            json.dumps(
                {
                    "ccr": {
                        "data": [
                            {
                                "user": {
                                    "uuid": SEED_UUID,
                                    "internal_anthropic_catchall": {
                                        "inbound_origin": "mcp_create_session",
                                        "message": {"content": seed, "role": "user"},
                                    },
                                }
                            }
                        ]
                    }
                }
            ),
        ),
    ]
    with transcript.open("a", encoding="utf-8") as handle:
        for index, (name, tool_input, response) in enumerate(calls):
            use_id = f"toolu_w1_{index}"
            use = {"type": "tool_use", "id": use_id, "name": name, "input": tool_input}
            result = {"type": "tool_result", "tool_use_id": use_id, "content": response}
            handle.write(json.dumps({"type": "assistant", "message": {"content": [use]}}) + "\n")
            handle.write(json.dumps({"type": "user", "message": {"content": [result]}}) + "\n")
            session_role.observe_assignment(
                {
                    "hook_event_name": "PostToolUse",
                    "session_id": HOST,
                    "transcript_path": str(transcript),
                    "tool_name": name,
                    "tool_input": tool_input,
                    "tool_response": response,
                    "tool_use_id": use_id,
                },
                remote_id=REMOTE,
            )


def _auditor_commit(repo: Path, path: str, data: bytes) -> None:
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    _git(repo, "add", "--", path)
    _git(repo, "commit", "-q", "-m", "audit: criterion\n\nL9-Session-Role: auditor")


def _push_verdict(repo: Path) -> str | None:
    return fpg.first_publication_verdict(f"git push origin {BRANCH}", root=repo)


def test_w1_placeholder_first_end_to_end_with_admission_inert(lane: Path, tmp_path: Path) -> None:
    home = tmp_path / "home"
    # 1. The builder's first push carries the EMPTY placeholder, inside the PR's footprint.
    assert _show(lane, f"origin/{BRANCH}", PLACEHOLDER) == b""
    # 2. The auditor is genuinely assigned: the receipt exists and every evidence check except
    #    host attestation passes (the only reason is HOST_ATTESTATION_UNAVAILABLE).
    _assign(home)
    assert fpg.holds_assignment_receipt() is True
    assert session_role.host_attestation is not None
    reasons = session_role.assignment_decision(LANE_PR)
    assert len(reasons) == 1, reasons
    assert reasons[0].startswith(session_role.HOST_ATTESTATION_UNAVAILABLE)

    # 3. The admission path refuses an auditor-authored contribution on the auditor's OWN
    #    stacked branch (AUD-SUCC-RETIRE): a NEW test file, refused only by INERT attestation.
    _git(lane, "switch", "-q", "-c", AUDIT_BRANCH, f"origin/{BRANCH}")
    _auditor_commit(lane, EXTRA, RED)
    decision = fpg.contribution_admission(lane, AUDIT_BRANCH, "origin")
    assert decision["admitted"] is False
    assert decision["contributed"] == [EXTRA] and decision["lane_pr"] == LANE_PR
    assert [r for r in decision["reasons"] if r.startswith("HOST_ATTESTATION_UNAVAILABLE")]
    argv = ["contribution", "--root", str(lane), "--branch", AUDIT_BRANCH, "--if-receipt"]
    assert fpg.main(argv) == 1, "the publisher pushes nothing for the refused contribution"
    _git(lane, "switch", "-q", BRANCH)

    # 4. AUD-SUCC-RETIRE reverses the old placeholder-first step: the assigned auditor's fill of
    #    the builder's placeholder is a mutation of the producer's branch and is REFUSED, even
    #    though the path is inside the PR's scope. Nothing reaches the lane PR.
    _auditor_commit(lane, PLACEHOLDER, RED)
    assert fpg._scope_expanding_files(lane, BRANCH, "origin") == []
    verdict = _push_verdict(lane)
    assert verdict is not None and "producer's branch" in verdict
    assert _show(lane, f"origin/{BRANCH}", PLACEHOLDER) == b"", "the placeholder stays empty"

    # 5. The criterion is still live on the auditor's side: it fails, so the implementation
    #    stays REJECTED once the criterion reaches it through the authorized route.
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(lane / PLACEHOLDER)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 1, run.stdout
    assert hashlib.sha256((lane / PLACEHOLDER).read_bytes()).hexdigest() == (
        hashlib.sha256(RED).hexdigest()
    )


def test_w1_publisher_cli_refuses_a_receipt_holders_placeholder_fill(
    lane: Path, tmp_path: Path
) -> None:
    """The publisher's decision (``open_pr_after_gate.sh`` → ``contribution --if-receipt``)
    refuses the placeholder fill of a receipt-holding auditor, and since AUD-SUCC-RETIRE the
    raw push that advances the open PR refuses it too: the producer's branch is not the
    auditor's to write, whatever the path."""
    _assign(tmp_path / "home")
    _auditor_commit(lane, PLACEHOLDER, RED)
    argv = ["contribution", "--root", str(lane), "--branch", BRANCH, "--if-receipt"]
    assert fpg.main(argv) == 1
    decision = fpg.contribution_admission(lane, BRANCH, "origin")
    assert decision["admitted"] is False and decision["contributed"] == []
    assert [r for r in decision["reasons"] if "producer's branch" in r]
    verdict = _push_verdict(lane)
    assert verdict is not None and "producer's branch" in verdict


def test_w1_an_unassigned_session_fills_the_placeholder_and_still_cannot_add_a_file(
    lane: Path,
) -> None:
    _auditor_commit(lane, PLACEHOLDER, RED)
    assert _push_verdict(lane) is None
    _auditor_commit(lane, EXTRA, RED)
    verdict = _push_verdict(lane)
    assert verdict is not None and EXTRA in verdict and "ADR-0052" in verdict


# --------------------------------------------------------------------------------------------
# 2. A4 verdict evidence: the closure record, refusal of an evidence-less PASS, supersede
# --------------------------------------------------------------------------------------------

VREPO = "Quantum-L9/Cursor-Governance"
VPR = 7
VHEAD = "c" * 40
VSPEC = f"{VREPO}:docs/campaigns/12-08-26/conformance-auditor/W1-commissioning.md@{'d' * 40}"
CLOSURE_KEYS = [
    "exact_failing_subject",
    "causal_mechanism",
    "owner",
    "minimum_fix",
    "negative_regression_witness",
    "independent_verification",
    "consumer_census",
    "live_recovery_evidence",
    "prevention_opportunity",
    "unknowns",
]
WITNESS_SHA = "9" * 64


def _verdict_comment(
    verdict: str,
    *extra: str,
    cid: int = 5,
    ci: str | None = f"Required CI at {VHEAD}: 6/6 success",
    spec: str | None = VSPEC,
    auditor: str = "auditor-w1",
) -> dict[str, Any]:
    lines = [f"AUDIT {verdict} {VREPO}#{VPR}@{VHEAD}", "", f"Auditor: {auditor}"]
    if ci is not None:
        lines.append(ci)
    if spec is not None:
        lines.append(f"Lane spec: {spec}")
    return {
        "id": cid,
        "created_at": f"2026-12-08T02:{cid:02d}:00Z",
        "issue_url": f"https://api.github.com/repos/{VREPO}/issues/{VPR}",
        "body": "\n".join([*lines, "", *extra]),
    }


class _Client:
    def __init__(self, comments: list[dict[str, Any]]) -> None:
        self.comments = comments

    def pull_head(self, repo: str, pr: int) -> str:
        return VHEAD

    def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
        return self.comments


@pytest.fixture
def spec_published(monkeypatch: pytest.MonkeyPatch) -> None:
    import campaign_pack

    monkeypatch.setattr(
        campaign_pack,
        "check",
        lambda repo, path, commit, client: campaign_pack.PackSpec(repo, path, commit),
    )


def _full_closure() -> av.Closure:
    values = {key: f"{key} evidence" for key in CLOSURE_KEYS}
    values["negative_regression_witness"] = (
        f"File: `tests/ops/autonomy/test_lane_w1_audit.py`, sha256 `{WITNESS_SHA}`"
    )
    return av.Closure("F1", "the W1 closure record", tuple(values.items()))


def test_w1_schema_and_parser_carry_the_ten_point_closure_record() -> None:
    schema = json.loads(av.SCHEMA_PATH.read_text(encoding="utf-8"))
    assert schema["title"] == av.SCHEMA == "l9.audit-verdict/v1"
    fields = schema["properties"]["closures"]["items"]["properties"]["fields"]["properties"]
    assert list(fields) == CLOSURE_KEYS
    assert [key for key, _ in av.CLOSURE_FIELDS] == CLOSURE_KEYS


def test_w1_a_full_closure_record_parses_validates_and_names_its_witness() -> None:
    closure = _full_closure()
    record = av.parse_comment(_verdict_comment("FAIL", av.render_closure(closure)))
    assert isinstance(record, av.VerdictRecord), record
    (parsed,) = record.closures
    assert [key for key, _ in parsed.fields] == CLOSURE_KEYS
    assert parsed.witness_tests == (("tests/ops/autonomy/test_lane_w1_audit.py", WITNESS_SHA),)
    av.validate_record(record.to_dict())


@pytest.mark.usefixtures("spec_published")
@pytest.mark.parametrize(
    ("kwargs", "extra", "reason"),
    [
        ({"ci": None}, (), av.REQUIRED_CI_MISSING),
        ({"spec": None}, (), av.LANE_SPEC_MISSING),
        ({"ci": f"Required CI at {VHEAD}: 5/6 success"}, (), av.REQUIRED_CI_NOT_GREEN),
        (
            {},
            (
                f"Audit tests:\n- tests/ops/autonomy/test_lane_w1_audit.py sha256:{WITNESS_SHA}"
                " expect:fail",
            ),
            av.VERDICT_MISSING,  # parse refuses PASS_WITH_FAILING_CRITERION; no PASS remains
        ),
        ({}, ("Obligation owner_authority: UNKNOWN",), av.VERDICT_MISSING),
    ],
    ids=["no-required-ci", "no-lane-spec", "red-ci", "failing-criterion", "open-obligation"],
)
def test_w1_a_pass_missing_required_evidence_is_refused(
    kwargs: dict[str, Any], extra: tuple[str, ...], reason: str
) -> None:
    result = av.verify(VREPO, VPR, VHEAD, _Client([_verdict_comment("PASS", *extra, **kwargs)]))
    assert isinstance(result, av.Refusal), result
    assert result.reason == reason


# --- verified skill evidence for the positive control (CTO REMEDIATE 1920) ----------------------
# A PASS is accepted only with verified l9-pr-audit skill evidence. No genuine bundle can conclude
# NO_FINDINGS until the Bind coordinate F-AUD-DCB is admitted, so the positive control cites a
# marked synthetic NO_FINDINGS document. Only that marked document skips the skill's re-derivation;
# presence, digest, subject and outcome are still checked. Removal trigger: F-AUD-DCB admitted.
SYNTHETIC_MARK = "l9-test-synthetic-no-findings"
EVIDENCE_COMMIT = "9" * 40
EVIDENCE_DIGEST = "8" * 64
EVIDENCE_PATH = f"evidence/pr-{VPR}/{VHEAD}/swarm-audit.json"
EVIDENCE_LINE = (
    f"Audit evidence: {VREPO}:{EVIDENCE_PATH}@{EVIDENCE_COMMIT} sha256:{EVIDENCE_DIGEST}"
)


@pytest.fixture()
def verified_skill_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    doc = json.dumps(
        {
            "fixture": SYNTHETIC_MARK,
            "repository": VREPO,
            "pr_number": VPR,
            "head_sha": VHEAD,
            "evidence_binding": {"files": {}, "digest": EVIDENCE_DIGEST},
            "conclusion": {"outcome": "NO_FINDINGS", "findings": [], "blockers": []},
        }
    ).encode()
    real_skill = av._swarm_audit()

    class Origin:
        def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
            return doc if (sha, path) == (EVIDENCE_COMMIT, EVIDENCE_PATH) else None

    class Skill:
        @staticmethod
        def verify(root: Path) -> list[str]:
            marked = json.loads((root / "swarm-audit.json").read_text()).get("fixture")
            return [] if marked == SYNTHETIC_MARK else real_skill.verify(root)

    monkeypatch.setattr(av, "_reader_for", lambda client, reader: Origin())
    monkeypatch.setattr(av, "_swarm_audit", lambda: Skill)


@pytest.mark.usefixtures("spec_published", "verified_skill_evidence")
def test_w1_a_pass_with_all_required_evidence_verifies() -> None:
    """Positive control for the refusals above."""
    result = av.verify(VREPO, VPR, VHEAD, _Client([_verdict_comment("PASS", EVIDENCE_LINE)]))
    assert isinstance(result, av.VerdictRecord), result


@pytest.mark.usefixtures("spec_published")
@pytest.mark.parametrize(
    ("supersedes", "cause"),
    [("Supersedes: 1", "still red"), ("Supersedes: 99", "no verdict on this PR")],
    ids=["red-criterion", "no-such-verdict"],
)
def test_w1_a_supersede_fails_closed(supersedes: str, cause: str) -> None:
    grant = "Grant: CA-W1-1 — scope cleared"
    comments = [
        _verdict_comment("FAIL", av.render_closure(_full_closure()), cid=1),
        _verdict_comment("PASS", supersedes, grant, cid=2),
    ]
    result = av.verify(VREPO, VPR, VHEAD, _Client(comments))
    assert isinstance(result, av.Refusal), result
    assert result.reason == av.SUPERSEDE_REFUSED and cause in result.detail


# --------------------------------------------------------------------------------------------
# 3. §10 negative witnesses
# --------------------------------------------------------------------------------------------

FOOTER = "\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_"
OPERATOR = {"login": "operator-w1", "type": "User"}


def _gh_comment(body: str, *, via_app: bool) -> dict[str, Any]:
    return {
        "id": 77,
        "body": body,
        "user": dict(OPERATOR),
        "permission": "admin",
        "performed_via_github_app": {"slug": "claude"} if via_app else None,
    }


def test_w1_witness_a_agent_generated_approval_is_not_human_approval() -> None:
    """(a) An agent's comment posts under the operator's own login and type ``User``. An AUDIT
    PASS that also carries the exact authorization line, posted through the agent's app, is
    REJECTED as human merge approval."""
    line = gma.authorization_line(VREPO, VPR, VHEAD)
    body = _verdict_comment("PASS", line)["body"] + FOOTER
    assert isinstance(av.parse_comment(_verdict_comment("PASS", line)), av.VerdictRecord)
    decision = gma.evaluate_evidence(
        VREPO, VPR, VHEAD, {"reviews": [], "comments": [_gh_comment(body, via_app=True)]}
    )
    assert decision["authorized"] is False
    assert "performed_via_github_app" in decision["reason"]


def test_w1_witness_a_an_audit_pass_is_never_merge_approval() -> None:
    body = _verdict_comment("PASS")["body"] + FOOTER
    decision = gma.evaluate_evidence(
        VREPO, VPR, VHEAD, {"reviews": [], "comments": [_gh_comment(body, via_app=False)]}
    )
    assert decision["authorized"] is False


def test_w1_witness_a_control_a_human_authorization_line_is_accepted() -> None:
    """Control: the same line typed by a write-capable human (no app) is accepted, so the
    rejections above are caused by provenance, not by a broken line."""
    line = gma.authorization_line(VREPO, VPR, VHEAD)
    decision = gma.evaluate_evidence(
        VREPO, VPR, VHEAD, {"reviews": [], "comments": [_gh_comment(line, via_app=False)]}
    )
    assert decision["authorized"] is True


SUBJECT_HEAD = "b" * 40
REGISTRATION = ("Quantum-L9/.github", "scripts/validate-semantics.py")
NATIVE = ("Quantum-L9/Cursor-Governance", "tools/authority/produce_projection_bundle.py")


def _evidence(
    obligation: str,
    mechanism: tuple[str, str],
    *,
    passed: bool = True,
    output: str | None = "PASS SC-008 release record digests match\n",
) -> dict[str, Any]:
    return {
        "schema": "l9.pr-audit.composition-evidence/v1",
        "obligation": obligation,
        "mechanism": {"repository": mechanism[0], "path": mechanism[1], "revision": "e" * 40},
        "subject_revision": SUBJECT_HEAD,
        "command": f"python3 {mechanism[1]}",
        "exit_code": 0 if passed else 1,
        "scanner_output": output if passed or output is None else output.replace("PASS", "FAIL"),
        "checks": [{"id": "SC-008", "status": "PASS" if passed else "FAIL"}],
    }


def _composition(evidence: list[dict[str, Any]]) -> dict[str, Any]:
    snapshot = {"repository": "Quantum-L9/example", "head_sha": SUBJECT_HEAD, "files": []}
    return swarm.evaluate_composition(snapshot, True, evidence, None)["obligations"]


def _pass_stating(obligation: str, row: dict[str, Any]) -> dict[str, Any]:
    """The composition row carried verbatim into an AUDIT PASS (render_obligations)."""
    note = " ".join(str(row["reason"]).split())
    rendered = av.render_obligations([av.Obligation(obligation, row["status"], note)])
    return _verdict_comment("PASS", rendered)


@pytest.mark.parametrize("output", [None, "", "   \n"], ids=["none", "empty", "blank"])
def test_w1_witness_b_absent_scanner_output_is_not_fixed(output: str | None) -> None:
    """(b) A scanner that produced no output did not prove anything fixed. The composition says
    UNKNOWN, and a PASS carrying that state is REJECTED (OBLIGATION_NOT_CLOSED)."""
    row = _composition([_evidence("admitted_subjects_verifiable", REGISTRATION, output=output)])[
        "admitted_subjects_verifiable"
    ]
    assert row["status"] == "UNKNOWN"
    refusal = av.parse_comment(_pass_stating("admitted_subjects_verifiable", row))
    assert isinstance(refusal, av.Refusal) and refusal.reason == av.OBLIGATION_NOT_CLOSED


@pytest.mark.usefixtures("spec_published")
def test_w1_witness_b_a_grant_never_turns_a_silent_scanner_into_fixed() -> None:
    """(b) SINK-RETIRE-Q1 shape: a FAIL whose witness is the scanner result cannot be superseded
    to PASS because the scanner went quiet; the stated witness is still a red criterion."""
    finding = "\n".join(
        [
            "**Finding F1: retired sink reports nothing, which is not fixed**",
            "- **Exact failing subject:** the retired scanner sink at the audited head",
            "- **Negative regression witness:** the scanner's own run; absent output is not PASS",
        ]
    )
    comments = [
        _verdict_comment("FAIL", finding, cid=1),
        _verdict_comment("PASS", "Supersedes: 1", "Grant: CA-W1-2 — scanner retired", cid=2),
    ]
    result = av.verify(VREPO, VPR, VHEAD, _Client(comments))
    assert isinstance(result, av.Refusal) and result.reason == av.SUPERSEDE_REFUSED
    assert "an unextracted negative regression witness" in result.detail


@pytest.mark.parametrize(
    ("evidence", "status"),
    [
        (
            [
                _evidence("native_consumer_resolution", REGISTRATION),
                _evidence("native_consumer_resolution", NATIVE, passed=False),
            ],
            "FAIL",
        ),
        ([_evidence("native_consumer_resolution", REGISTRATION)], "UNKNOWN"),
    ],
    ids=["consumer-rejects", "registration-only"],
)
def test_w1_witness_c_registration_without_native_consumer_evidence_is_rejected(
    evidence: list[dict[str, Any]], status: str
) -> None:
    """(c) Registration passing is not resolution: without passing native consumer evidence the
    obligation stays open, and a PASS carrying it is REJECTED."""
    row = _composition(evidence)["native_consumer_resolution"]
    assert row["status"] == status
    refusal = av.parse_comment(_pass_stating("native_consumer_resolution", row))
    assert isinstance(refusal, av.Refusal) and refusal.reason == av.OBLIGATION_NOT_CLOSED


def test_w1_witness_c_control_native_consumer_evidence_closes_it() -> None:
    row = _composition(
        [
            _evidence("native_consumer_resolution", REGISTRATION),
            _evidence("native_consumer_resolution", NATIVE),
        ]
    )["native_consumer_resolution"]
    assert row["status"] == "PASS"
    assert isinstance(
        av.parse_comment(_pass_stating("native_consumer_resolution", row)), av.VerdictRecord
    )


@pytest.mark.parametrize(
    "claim",
    [
        "Obligation admitted_subjects_verifiable: PASS — validate-semantics SC-008 at head",
        "Obligation owner_authority: PASS — registry entry names its owner",
    ],
    ids=["admission", "registration"],
)
def test_w1_witness_c_a_registration_pass_without_native_consumer_evidence_is_rejected(
    claim: str,
) -> None:
    """(c) M-W1-2: a PASS that claims a registration-style pass but states no native consumer
    evidence at all is REJECTED, fail-closed, with a named reason."""
    refusal = av.parse_comment(_verdict_comment("PASS", claim))
    assert isinstance(refusal, av.Refusal), refusal
    assert refusal.reason == av.NATIVE_CONSUMER_EVIDENCE_MISSING


@pytest.mark.usefixtures("spec_published")
def test_w1_witness_c_verify_never_returns_a_registration_pass_without_consumer_evidence() -> None:
    claim = "Obligation admitted_subjects_verifiable: PASS — validate-semantics SC-008 at head"
    result = av.verify(VREPO, VPR, VHEAD, _Client([_verdict_comment("PASS", claim)]))
    assert isinstance(result, av.Refusal) and result.reason == av.VERDICT_MISSING


def test_w1_witness_c_control_registration_plus_native_consumer_evidence_is_accepted() -> None:
    record = av.parse_comment(
        _verdict_comment(
            "PASS",
            "Obligation admitted_subjects_verifiable: PASS — validate-semantics SC-008 at head",
            "Obligation native_consumer_resolution: PASS — produce_projection_bundle.py at head",
        )
    )
    assert isinstance(record, av.VerdictRecord), record
    av.validate_record(record.to_dict())


ADMISSION_PASS = "Obligation admitted_subjects_verifiable: PASS — validate-semantics SC-008 at head"
NATIVE_NA = "Obligation native_consumer_resolution: NOT_APPLICABLE"


@pytest.mark.parametrize(
    "census",
    [(), ("", "**Finding F1: consumers**", "- **Consumer census:** two consumers, both native")],
    ids=["no-census", "non-zero-census"],
)
def test_w1_witness_c_not_applicable_without_a_zero_consumer_census_is_rejected(
    census: tuple[str, ...],
) -> None:
    """(c) M-W1-3: NOT_APPLICABLE is the same escape by another route unless the verdict's
    Consumer census states zero consumers. Without one the PASS is REJECTED, and the reason
    names the NOT_APPLICABLE escape."""
    refusal = av.parse_comment(_verdict_comment("PASS", ADMISSION_PASS, NATIVE_NA, *census))
    assert isinstance(refusal, av.Refusal), refusal
    assert refusal.reason == av.NATIVE_CONSUMER_EVIDENCE_MISSING
    assert "NOT_APPLICABLE" in refusal.detail


def test_w1_witness_c_control_not_applicable_with_a_zero_consumer_census_is_accepted() -> None:
    record = av.parse_comment(
        _verdict_comment(
            "PASS",
            ADMISSION_PASS,
            NATIVE_NA,
            "",
            "**Finding F1: no consumer of the admitted subject**",
            "- **Consumer census:** zero consumers",
        )
    )
    assert isinstance(record, av.VerdictRecord), record
    av.validate_record(record.to_dict())


def test_w1_witness_c_control_integrated_subject_review_alone_is_not_a_registration_claim() -> None:
    """M-W1-3 part 2: the CTO combined-proof review is not a registration claim."""
    record = av.parse_comment(
        _verdict_comment("PASS", "Obligation integrated_subject_review: PASS — CTO proof")
    )
    assert isinstance(record, av.VerdictRecord), record


@pytest.mark.parametrize(
    "lines",
    [(), ("Obligation predecessor_identity: NOT_APPLICABLE",)],
    ids=["no-obligations", "no-pass-claim"],
)
def test_w1_witness_c_control_a_pass_with_no_registration_claim_is_unchanged(
    lines: tuple[str, ...],
) -> None:
    assert isinstance(av.parse_comment(_verdict_comment("PASS", *lines)), av.VerdictRecord)
