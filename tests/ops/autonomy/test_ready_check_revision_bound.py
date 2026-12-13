"""Revision-bound verdicts (lane AUDITOR-CONVERGE, campaign FACTORY-RELIABILITY-01, item 4).

``cto_campaign.ready_check`` may let ``CTO-STATUS: ready-to-merge`` stand only on an
``AUDIT PASS`` naming the PR's live head. The existing ready-check tests stub
``merge_policy.evaluate``; these run the real reader chain (``merge_policy.evaluate`` ->
``audit_verdict.verify``) so a PASS at any other head is proven void end to end. Only the
GitHub reads are faked.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "scripts"))
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import audit_verdict as av  # noqa: E402
import campaign_pack  # noqa: E402
import core_contract  # noqa: E402
import cto_campaign  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
PR = 4711
LIVE = "a" * 40
EARLIER = "b" * 40
NEWER = "d" * 40
CONTEXTS = [core_contract.required_check_name(), "Lint and Type Check", "Test Suite"]
LANE_SPEC = f"{REPO}:docs/lanes/AUDITOR-CONVERGE.md@{LIVE}"


@pytest.fixture(autouse=True)
def _lane_spec_is_published(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        campaign_pack,
        "check",
        lambda repo, path, commit, client: campaign_pack.PackSpec(repo, path, commit),
    )


# --- verified skill evidence for accepted PASS fixtures (CTO REMEDIATE 1920) -------------------
# A PASS is accepted only with verified l9-pr-audit skill evidence. No genuine bundle can conclude
# NO_FINDINGS until the Bind coordinate F-AUD-DCB is admitted, so these PASS fixtures cite a
# marked synthetic NO_FINDINGS document. Only that marked document skips the skill's re-derivation;
# presence, digest, subject and outcome are still checked. Removal trigger: F-AUD-DCB admitted.
SYNTHETIC_MARK = "l9-test-synthetic-no-findings"
EVIDENCE_COMMIT = "9" * 40
EVIDENCE_DIGEST = "8" * 64
_SYNTHETIC_PATH = re.compile(r"evidence/pr-(?P<pr>[0-9]+)/(?P<head>[0-9a-f]{40})/swarm-audit\.json")


def _evidence_line(pr: int, head: str) -> str:
    return (
        f"Audit evidence: {REPO}:evidence/pr-{pr}/{head}/swarm-audit.json@{EVIDENCE_COMMIT} "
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


def _pass(head: str, *, pr: int = PR, comment_id: int = 10) -> dict[str, Any]:
    body = "\n".join(
        [
            f"AUDIT PASS {REPO}#{pr}@{head}",
            "",
            "Auditor: auditor-revbound",
            f"Lane spec: {LANE_SPEC}",
            f"Required CI at {head}: {len(CONTEXTS)}/{len(CONTEXTS)} success",
            _evidence_line(pr, head),
        ]
    )
    return {
        "id": comment_id,
        "created_at": f"2026-12-09T00:{comment_id:02d}:00Z",
        "issue_url": f"https://api.github.com/repos/{REPO}/issues/{PR}",
        "body": body,
    }


class Verdicts:
    """The PR's live head (successive reads pop) and its issue comments."""

    def __init__(self, comments: list[dict[str, Any]], heads: Sequence[str] = (LIVE,)) -> None:
        self.comments = comments
        self.heads = list(heads)

    def pull_head(self, repo: str, pr: int) -> str:
        return self.heads.pop(0) if len(self.heads) > 1 else self.heads[0]

    def issue_comments(self, repo: str, pr: int) -> Sequence[Mapping[str, Any]]:
        return self.comments


class GreenChecks:
    def required_contexts(self, repo: str, pr: int) -> Sequence[str]:
        return CONTEXTS

    def context_states(self, repo: str, sha: str) -> Mapping[str, str]:
        return dict.fromkeys(CONTEXTS, "success")


class NotAMerge:
    """Merge facts for an ordinary commit: the live head is no pure merge of the base."""

    def parents(self, repo: str, sha: str) -> Sequence[str]:
        return [EARLIER]

    def on_base(self, repo: str, pr: int, sha: str) -> bool:
        return False

    def changed_paths(self, repo: str, base: str, head: str) -> set[str]:
        return {"ops/lane.py"}


def _ready(verdicts: Verdicts, *, live: str = LIVE) -> dict[str, Any]:
    return cto_campaign.ready_check(
        REPO,
        PR,
        fetch=lambda repo, pr: {"state": "open", "head": live, "mergeable_state": "clean"},
        verdict_client=verdicts,
        checks_client=GreenChecks(),
        merge_facts=NotAMerge(),
        all_checks=lambda repo, head: [{"name": "Analyze", "kind": "check", "result": "success"}],
    )


def _codes(verdict: dict[str, Any]) -> list[str]:
    return [finding.split(":", 1)[0] for finding in verdict["findings"]]


def test_a_pass_at_the_live_head_is_ready() -> None:  # control
    verdict = _ready(Verdicts([_pass(LIVE)]))
    assert verdict["ready"] is True, verdict["findings"]
    assert verdict["verdict_comment"] == 10 and verdict["grants_permission"] is False


def test_a_pass_at_an_earlier_head_is_void_at_the_live_head() -> None:
    verdict = _ready(Verdicts([_pass(EARLIER)]))
    assert verdict["ready"] is False
    assert "VERDICT_EARLIER_HEAD" in _codes(verdict)
    assert verdict["verdict_comment"] is None


def test_a_pass_at_the_old_head_is_void_once_the_head_moves() -> None:
    # The PASS names the head ready-check read, but the PR moved before the verdict read:
    # the verdict is bound to a head that is no longer live.
    verdict = _ready(Verdicts([_pass(LIVE)], heads=(NEWER,)))
    assert verdict["ready"] is False
    assert verdict["verdict_comment"] is None


def test_a_pass_naming_another_pr_at_the_live_head_is_not_evidence() -> None:
    verdict = _ready(Verdicts([_pass(LIVE, pr=PR + 1)]))
    assert verdict["ready"] is False
    assert verdict["verdict_comment"] is None


def test_a_later_pass_at_the_live_head_is_ready_beside_a_stale_one() -> None:
    verdict = _ready(Verdicts([_pass(EARLIER, comment_id=10), _pass(LIVE, comment_id=11)]))
    assert verdict["ready"] is True, verdict["findings"]
    assert verdict["verdict_comment"] == 11


# --- CIR-L10 (operator CIR-D1 A): the audit bundle is evidence when provided, never required ----


def _bare_pass(head: str, *, auditor: str = "auditor-revbound", comment_id: int = 10) -> dict:
    """An AUDIT PASS with no ``Audit evidence:`` line: the auditor's judgment alone."""
    comment = _pass(head, comment_id=comment_id)
    comment["body"] = "\n".join(
        line.replace("auditor-revbound", auditor)
        for line in comment["body"].splitlines()
        if not line.startswith("Audit evidence:")
    )
    return comment


def test_a_bare_pass_at_the_live_head_is_ready_as_auditor_judgment() -> None:
    """Criterion 1: no bundle attached, green CI at the live head: ready, classed honestly."""
    verdict = _ready(Verdicts([_bare_pass(LIVE)]))
    assert verdict["ready"] is True, verdict["findings"]
    assert verdict["audit_evidence"] == "auditor-judgment (bundle not provided)"
    assert verdict["pending_bindings"] == ["bind:F-AUD-DCB"]


def test_a_pass_citing_a_verified_bundle_is_classed_verified() -> None:
    """Criterion 2: a cited bundle is re-verified; only then is the class 'verified'."""
    verdict = _ready(Verdicts([_pass(LIVE)]))
    assert verdict["ready"] is True, verdict["findings"]
    assert verdict["audit_evidence"] == "skill-bundle (verified)"


def test_a_pass_citing_a_bundle_that_does_not_verify_is_not_ready() -> None:
    """Criterion 2: a provided bad bundle is evidence against the PASS, not absent evidence."""
    comment = _pass(LIVE)
    comment["body"] = comment["body"].replace(EVIDENCE_DIGEST, "7" * 64)
    verdict = _ready(Verdicts([comment]))
    assert verdict["ready"] is False
    assert any("SKILL_EVIDENCE" in code for code in _codes(verdict)), verdict["findings"]


def test_the_evidence_class_comes_from_the_accepted_record_not_a_reread(monkeypatch) -> None:
    """Codex review on #2119: a comment edited after evaluation to add an unverified
    ``Audit evidence:`` line must never be labelled 'skill-bundle (verified)'. The class is the
    one merge_policy.evaluate took from the record it verified."""
    import merge_policy  # noqa: PLC0415

    accepted = merge_policy.Precondition(
        repo=REPO,
        pr=PR,
        head_sha=LIVE,
        verdict_comment=10,
        audit_evidence=av.EVIDENCE_CLASS_JUDGMENT,
    )
    monkeypatch.setattr(merge_policy, "evaluate", lambda *a, **k: accepted)
    edited = _pass(LIVE)  # the comment now carries an Audit evidence: line
    verdict = _ready(Verdicts([edited]))
    assert verdict["audit_evidence"] == "auditor-judgment (bundle not provided)"


def test_no_accepted_verdict_is_never_classed_verified() -> None:
    verdict = _ready(Verdicts([_pass(EARLIER)]))
    assert verdict["ready"] is False
    assert verdict["audit_evidence"] == "none"


def test_a_bare_pass_at_an_earlier_head_is_void() -> None:
    """Criterion 5, exact-head binding: unchanged for a PASS without a bundle."""
    verdict = _ready(Verdicts([_bare_pass(EARLIER)]))
    assert verdict["ready"] is False
    assert "VERDICT_EARLIER_HEAD" in _codes(verdict)


def test_a_bare_pass_never_stands_over_a_red_check() -> None:
    """Criterion 5, FIX-FIRST: every check at the head must be green, required or not."""
    verdict = cto_campaign.ready_check(
        REPO,
        PR,
        fetch=lambda repo, pr: {"state": "open", "head": LIVE, "mergeable_state": "clean"},
        verdict_client=Verdicts([_bare_pass(LIVE)]),
        checks_client=GreenChecks(),
        merge_facts=NotAMerge(),
        all_checks=lambda repo, head: [{"name": "Analyze", "kind": "check", "result": "failure"}],
    )
    assert verdict["ready"] is False
    assert verdict["audit_evidence"] == "auditor-judgment (bundle not provided)"


def test_a_bare_pass_by_an_unregistered_auditor_is_not_ready() -> None:
    """Criterion 5, auditor registration: the campaign gate still names its auditors."""
    token = cto_campaign.READY_GATE.set({"auditors": ["auditor-registered"], "hold": None})
    try:
        stranger = _ready(Verdicts([_bare_pass(LIVE, auditor="auditor-stranger")]))
        registered = _ready(Verdicts([_bare_pass(LIVE, auditor="auditor-registered")]))
    finally:
        cto_campaign.READY_GATE.reset(token)
    assert stranger["ready"] is False
    assert "CAMPAIGN_AUDITOR_PASS_MISSING" in _codes(stranger)
    assert registered["ready"] is True, registered["findings"]
