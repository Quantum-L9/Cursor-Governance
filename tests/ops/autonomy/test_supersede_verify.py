"""SUPERSEDE-VERIFY: a later AUDIT PASS clears an earlier FAIL only when it is verified.

Witness: l9-state#14 @9acc6daa, where ready-check refused a legitimate later PASS with
SUPERSEDE_IDENTITY_UNVERIFIED because no verifier existed. The four conditions: the same
registered auditor, the live head, posted after the FAIL, a grant matching a recorded
decision. Everything else keeps refusing.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import audit_verdict as av  # noqa: E402
import campaign_pack  # noqa: E402
import merge_policy as mp  # noqa: E402
import supersede_verify as sv  # noqa: E402

REPO = "Quantum-L9/l9-state"
PR = 14
HEAD = "9" * 40
OLD_HEAD = "8" * 40
AUDITOR = "session_AUD1"
OTHER = "session_AUD2"
TEST_PATH = "tests/test_state_audit.py"
TEST_BYTES = b"def test_state():\n    assert True\n"
TEST_SHA = hashlib.sha256(TEST_BYTES).hexdigest()
FILES = {
    "Repo.mk": b"REPO_TEST_FAST_PATHS := \\\n\ttests\n",
    "pyproject.toml": (
        b'[tool.pytest.ini_options]\naddopts = "--import-mode=importlib"\ntestpaths = ["tests"]\n'
    ),
    TEST_PATH: TEST_BYTES,
}
DECISION = {
    "id": "CA-D20",
    "asked_at": "2026-12-09T20:00:00Z",
    "question": "May the scope-only finding be cleared?",
    "options": [{"key": "a", "text": "clear it"}, {"key": "b", "text": "keep the FAIL"}],
    "recommended": "a",
    "state": "answered",
    "answer": "a",
    "answered_at": "2026-12-09T21:00:00Z",
    "supersedes": None,
    "supersede_target": {"repo": REPO, "pr": PR, "fail_comment": 20, "clearing_option": "a"},
}


@pytest.fixture(autouse=True)
def _lane_spec_is_published(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        campaign_pack,
        "check",
        lambda repo, path, commit, client: campaign_pack.PackSpec(repo, path, commit),
    )


# --- CNV-25 fixture-only exception (CTO REMEDIATE 1920) ----------------------------------------
# A PASS is accepted only with verified l9-pr-audit skill evidence. No genuine bundle can conclude
# NO_FINDINGS until the Bind coordinate F-AUD-DCB is admitted, so PASS fixtures cite a marked
# synthetic NO_FINDINGS document. Only that marked document skips the skill's re-derivation;
# presence, digest, subject and outcome are still checked. Removal trigger: F-AUD-DCB admitted.
SYNTHETIC_MARK = "l9-test-synthetic-no-findings"
EVIDENCE_COMMIT = "7" * 40
EVIDENCE_DIGEST = "6" * 64
_SYNTHETIC_PATH = re.compile(r"evidence/pr-(?P<pr>[0-9]+)/(?P<head>[0-9a-f]{40})/swarm-audit\.json")


def _evidence_line(head: str) -> str:
    return (
        f"Audit evidence: {REPO}:evidence/pr-{PR}/{head}/swarm-audit.json@{EVIDENCE_COMMIT} "
        f"sha256:{EVIDENCE_DIGEST}"
    )


class _SyntheticOrigin:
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
    real_skill = av._swarm_audit()

    class Skill:
        @staticmethod
        def verify(root: Path) -> list[str]:
            doc = json.loads((root / "swarm-audit.json").read_text())
            return [] if doc.get("fixture") == SYNTHETIC_MARK else real_skill.verify(root)

    def reader_for(client: Any, reader: Any) -> Any:
        fallback = reader if reader is not None else client
        return _SyntheticOrigin(
            fallback if callable(getattr(fallback, "file_bytes", None)) else None
        )

    monkeypatch.setattr(av, "_reader_for", reader_for)
    monkeypatch.setattr(av, "_swarm_audit", lambda: Skill)


def _comment(
    verdict: str, comment_id: int, created_at: str, *, auditor: str = AUDITOR, head: str = HEAD
) -> dict[str, Any]:
    body = [
        f"AUDIT {verdict} {REPO}#{PR}@{head}",
        "",
        f"Auditor: {auditor}",
        f"Required CI at {head}: 1/1 success",
        f"Lane spec: {REPO}:docs/lane.md@{'f' * 40}",
    ]
    if verdict == "PASS":
        body += [_evidence_line(head), "", "Audit tests:", f"- {TEST_PATH} sha256:{TEST_SHA}"]
    return {
        "id": comment_id,
        "created_at": created_at,
        "issue_url": f"https://api.github.com/repos/{REPO}/issues/{PR}",
        "body": "\n".join(body),
    }


def _fail_then_pass(
    *,
    fail_at: str = "2026-12-09T22:00:00Z",
    pass_at: str = "2026-12-09T22:30:00Z",
    fail_auditor: str = AUDITOR,
    pass_auditor: str = AUDITOR,
    grant: str = "CA-D20",
) -> list[dict[str, Any]]:
    fail = _comment("FAIL", 20, fail_at, auditor=fail_auditor)
    granted = _comment("PASS", 21, pass_at, auditor=pass_auditor)
    granted["body"] += f"\nSupersedes: 20\nGrant: {grant} — the scope-only finding"
    return [fail, granted]


class Fakes:
    def __init__(self, comments: list[dict[str, Any]]) -> None:
        self.comments = comments

    def pull_head(self, repo: str, pr: int) -> str:
        return HEAD

    def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
        return self.comments

    def required_contexts(self, repo: str, pr: int) -> list[str]:
        return ["ci"]

    def context_states(self, repo: str, sha: str) -> dict[str, str]:
        return {"ci": "success"}

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        return FILES.get(path)


def _verifier(
    registered: set[str] | None = frozenset({AUDITOR}),  # type: ignore[assignment]
    decisions: list[dict[str, Any]] | None = None,
) -> sv.SupersedeVerifier:
    ledger = [DECISION] if decisions is None else decisions
    return sv.SupersedeVerifier(
        lambda: None if registered is None else set(registered), lambda: ledger
    )


def _evaluate(comments: list[dict[str, Any]], verifier: Any) -> mp.Precondition:
    fakes = Fakes(comments)
    return mp.evaluate(
        REPO,
        PR,
        HEAD,
        verdict_client=fakes,
        checks_client=fakes,
        tree_client=fakes,
        supersede_verifier=verifier,
    )


def _codes(result: mp.Precondition) -> list[str]:
    return [finding.code for finding in result.findings]


def _record(
    verdict: str, comment_id: int, issued_at: str, *, auditor: str = AUDITOR, head: str = HEAD
) -> av.VerdictRecord:
    return av.VerdictRecord(
        repo=REPO,
        pr=PR,
        head_sha=head,
        verdict=verdict,
        auditor=auditor,
        comment_id=comment_id,
        issued_at=issued_at,
        supersedes=20 if verdict == "PASS" else None,
        grant=av.Grant("CA-D20", "scope") if verdict == "PASS" else None,
    )


# ---------------------------------------------------------------- accepted


def test_a_verified_supersede_clears_the_fail() -> None:
    result = _evaluate(_fail_then_pass(), _verifier())
    assert result.met, result.findings
    assert result.verdict_comment == 21


def test_without_a_verifier_the_supersede_still_refuses() -> None:
    result = _evaluate(_fail_then_pass(), None)
    assert _codes(result) == [mp.SUPERSEDE_IDENTITY_UNVERIFIED]


# ---------------------------------------------------------------- refused


def test_a_different_auditor_is_refused() -> None:
    result = _evaluate(_fail_then_pass(pass_auditor=OTHER), _verifier({AUDITOR, OTHER}))
    assert not result.met
    why = _verifier({AUDITOR, OTHER})(
        REPO,
        PR,
        HEAD,
        _record("PASS", 21, "2026-12-09T22:30:00Z", auditor=OTHER),
        _record("FAIL", 20, "2026-12-09T22:00:00Z"),
    )
    assert why is not None and "only the same auditor" in why


def test_an_unregistered_poster_is_refused() -> None:
    result = _evaluate(_fail_then_pass(), _verifier({OTHER}))
    assert _codes(result) == [mp.SUPERSEDE_IDENTITY_UNVERIFIED]
    assert "not an auditor registered" in result.findings[0].detail


def test_a_stale_head_is_refused() -> None:
    why = _verifier()(
        REPO,
        PR,
        HEAD,
        _record("PASS", 21, "2026-12-09T22:30:00Z", head=OLD_HEAD),
        _record("FAIL", 20, "2026-12-09T22:00:00Z", head=OLD_HEAD),
    )
    assert why is not None and "not at the live head" in why


def test_a_pass_posted_before_the_fail_is_refused() -> None:
    result = _evaluate(
        _fail_then_pass(fail_at="2026-12-09T22:30:00Z", pass_at="2026-12-09T22:00:00Z"),
        _verifier(),
    )
    assert not result.met
    why = _verifier()(
        REPO,
        PR,
        HEAD,
        _record("PASS", 21, "2026-12-09T22:00:00Z"),
        _record("FAIL", 20, "2026-12-09T22:30:00Z"),
    )
    assert why is not None and "not after the FAIL" in why


@pytest.mark.parametrize("registry", ["none", "raises"])
def test_an_undeterminable_identity_is_refused(registry: str) -> None:
    if registry == "none":
        verifier = _verifier(None)
    else:

        def boom() -> set[str]:
            raise RuntimeError("git ls-tree timed out")

        verifier = sv.SupersedeVerifier(boom, lambda: [DECISION])
    result = _evaluate(_fail_then_pass(), verifier)
    assert _codes(result) == [mp.SUPERSEDE_IDENTITY_UNVERIFIED]
    assert "undeterminable" in result.findings[0].detail


@pytest.mark.parametrize(
    ("ledger", "fragment"),
    [
        ([], "not a recorded decision"),
        ([{**DECISION, "state": "pending", "answer": None}], "not answered"),
        ([{**DECISION, "state": "retracted"}], "not answered"),
        ([{**DECISION, "answered_at": "2026-12-09T23:00:00Z"}], "not before comment 21"),
        ([{**DECISION, "answer": "b"}], "not its clearing option 'a'"),
        (
            [{**DECISION, "supersede_target": {**DECISION["supersede_target"], "pr": PR + 1}}],
            f"not {REPO}#{PR} FAIL comment 20",
        ),
        (
            [
                {
                    **DECISION,
                    "supersede_target": {
                        **DECISION["supersede_target"],
                        "repo": "Quantum-L9/l9-other",
                    },
                }
            ],
            f"not {REPO}#{PR} FAIL comment 20",
        ),
        (
            [{**DECISION, "supersede_target": {**DECISION["supersede_target"], "fail_comment": 7}}],
            "FAIL comment 7, not",
        ),
        ([{k: v for k, v in DECISION.items() if k != "supersede_target"}], "no supersede_target"),
    ],
    ids=[
        "unrecorded",
        "pending",
        "retracted",
        "answered-after",
        "wrong-answer",
        "another-pr",
        "another-repo",
        "another-fail",
        "unbound",
    ],
)
def test_a_grant_not_matching_a_recorded_decision_is_refused(
    ledger: list[dict[str, Any]], fragment: str
) -> None:
    result = _evaluate(_fail_then_pass(), _verifier(decisions=ledger))
    assert _codes(result) == [mp.SUPERSEDE_IDENTITY_UNVERIFIED]
    assert fragment in result.findings[0].detail


def test_a_verifier_fault_is_refused() -> None:
    def broken(*_args: Any) -> str | None:
        raise RuntimeError("boom")

    result = _evaluate(_fail_then_pass(), broken)
    assert _codes(result) == [mp.SUPERSEDE_IDENTITY_UNVERIFIED]


# ---------------------------------------------------------------- the registry at a verified sha


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.email=t@example.invalid", "-c", "user.name=t", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def _grants(*sessions: str) -> str:
    return json.dumps(
        {
            "schema": "l9.cto-grants/v1",
            "campaign": "STATE-01",
            "grants": [],
            "auditors": [
                {
                    "session": session,
                    "cto_session": "session_CTO1",
                    "author": "Claude <noreply@anthropic.com>",
                    "brief_sha256": "a" * 64,
                }
                for session in sessions
            ],
        }
    )


def test_the_registry_names_cto_registered_auditors_only(tmp_path: Path) -> None:
    root = tmp_path / "gov"
    (root / "docs" / "campaigns" / "STATE-01").mkdir(parents=True)
    _git(tmp_path, "init", "-q", "-b", "main", str(root))
    grants = root / "docs" / "campaigns" / "STATE-01" / "cto-grants.json"
    grants.write_text(_grants(AUDITOR))
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "register auditor\n\nClaude-Session: https://x/session_CTO1")
    grants.write_text(_grants(AUDITOR, OTHER))
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "self-register\n\nL9-Session-Role: auditor")
    sha = _git(root, "rev-parse", "HEAD")
    assert sv.registered_auditor_sessions(root, sha) == {AUDITOR}
    assert sv.registered_auditor_sessions(root, "0" * 40) is None


def test_an_unverifiable_main_registers_no_one(tmp_path: Path) -> None:
    verifier = sv.SupersedeVerifier.for_governance(tmp_path, lambda: [DECISION])
    result = _evaluate(_fail_then_pass(), verifier)
    assert _codes(result) == [mp.SUPERSEDE_IDENTITY_UNVERIFIED]
    assert "undeterminable" in result.findings[0].detail


def test_evaluate_uses_the_active_verifier() -> None:
    token = sv.ACTIVE.set(_verifier())
    try:
        assert _evaluate(_fail_then_pass(), None).met
    finally:
        sv.ACTIVE.reset(token)
    assert sv.ACTIVE.get() is None
    assert _codes(_evaluate(_fail_then_pass(), None)) == [mp.SUPERSEDE_IDENTITY_UNVERIFIED]


def test_the_cto_cli_activates_a_governance_verifier_for_one_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import argparse

    import cto_campaign  # noqa: PLC0415 - sibling module

    seen: list[Any] = []
    monkeypatch.setattr(cto_campaign, "_run", lambda args: seen.append(sv.ACTIVE.get()) or 0)
    assert cto_campaign.run(argparse.Namespace(workspace=tmp_path)) == 0
    assert isinstance(seen[0], sv.SupersedeVerifier)
    assert sv.ACTIVE.get() is None


# ---------------------------------------------------------------- recording the binding


def _workspace(tmp_path: Path) -> Path:
    return tmp_path / "ws"


def test_decide_ask_records_the_supersede_target(tmp_path: Path) -> None:
    import cto_campaign  # noqa: PLC0415 - sibling module

    target = {"repo": REPO, "pr": PR, "fail_comment": 20, "clearing_option": "a"}
    decision = cto_campaign.decide_ask(
        _workspace(tmp_path),
        decision_id="CA-D21",
        question="Clear the scope-only FAIL on #14?",
        options=["a:clear it", "b:keep the FAIL"],
        recommended="a",
        supersedes=None,
        supersede_target=target,
    )
    assert decision["supersede_target"] == target
    stored = cto_campaign.load_decisions(_workspace(tmp_path))["decisions"]
    assert stored[0]["supersede_target"] == target


def test_decide_ask_refuses_a_clearing_option_that_is_not_an_option(tmp_path: Path) -> None:
    import cto_campaign  # noqa: PLC0415 - sibling module

    with pytest.raises(cto_campaign.CampaignError, match="clearing-option"):
        cto_campaign.decide_ask(
            _workspace(tmp_path),
            decision_id="CA-D22",
            question="Clear it?",
            options=["a:clear it"],
            recommended=None,
            supersedes=None,
            supersede_target={"repo": REPO, "pr": PR, "fail_comment": 20, "clearing_option": "z"},
        )


def test_the_four_binding_flags_go_together() -> None:
    import argparse

    import cto_campaign  # noqa: PLC0415 - sibling module

    def ns(**kw: Any) -> argparse.Namespace:
        base = dict.fromkeys(
            ("supersede_repo", "supersede_pr", "supersede_fail_comment", "clearing_option")
        )
        return argparse.Namespace(**{**base, **kw})

    assert cto_campaign._supersede_target(ns()) is None
    assert cto_campaign._supersede_target(
        ns(supersede_repo=REPO, supersede_pr=PR, supersede_fail_comment=20, clearing_option="a")
    ) == {"repo": REPO, "pr": PR, "fail_comment": 20, "clearing_option": "a"}
    with pytest.raises(cto_campaign.CampaignError, match="go together"):
        cto_campaign._supersede_target(ns(supersede_repo=REPO, supersede_pr=PR))


# AUDITOR-SECTION-BEGIN (audit of #1838 @1b0d8a1e4ed011d928d113494813b9000b186f62, auditor
# session_0144YsS4PAADzHenhW2ybtKn). Check (d) needs "a grant matching the recorded decision".
# The verifier checks only that the cited id is an answered decision answered before the
# verdict. It does not check what the decision answered or what it was about. A decision
# answered with the option that keeps the FAIL still clears it. A decision recorded for
# another pull request still clears a FAIL on this one, so one answered decision can clear any
# FAIL on any PR from then on.

TWO_WAY = {
    **DECISION,
    "question": f"May {REPO}#{PR}'s scope-only FAIL (comment 20) be cleared?",
    "options": [
        {"key": "a", "text": "clear it"},
        {"key": "b", "text": "keep the FAIL"},
    ],
}


def test_audit_a_decision_answered_to_keep_the_fail_does_not_clear_it() -> None:
    refused = {**TWO_WAY, "answer": "b"}
    result = _evaluate(_fail_then_pass(), _verifier(decisions=[refused]))
    assert _codes(result) == [mp.SUPERSEDE_IDENTITY_UNVERIFIED], result.findings


def test_audit_a_decision_recorded_for_another_pr_does_not_clear_this_fail() -> None:
    elsewhere = {
        **TWO_WAY,
        "question": f"May {REPO}#{PR + 85}'s scope-only FAIL (comment 7) be cleared?",
        "answer": "a",
        # #1841 binds a decision to its FAIL in supersede_target; say "another PR" there too.
        "supersede_target": {
            "repo": REPO,
            "pr": PR + 85,
            "fail_comment": 7,
            "clearing_option": "a",
        },
    }
    result = _evaluate(_fail_then_pass(), _verifier(decisions=[elsewhere]))
    assert _codes(result) == [mp.SUPERSEDE_IDENTITY_UNVERIFIED], result.findings


# AUDITOR-SECTION-END
