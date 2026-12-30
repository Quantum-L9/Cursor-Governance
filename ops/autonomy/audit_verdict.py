#!/usr/bin/env python3
"""Audit verdict record: one auditor verdict bound to one pull request head (lane G20).

An auditor posts its verdict as a PR issue comment whose first line is::

    AUDIT PASS|FAIL <owner>/<repo>#<n>@<40-hex sha>

and whose body declares, on lines of their own::

    Auditor: <session id or agent id>                  (required)
    Member: [<owner>/<repo>]#<n>@<40-hex sha>          (train verdicts; repeatable)
    Members: #<n>@<sha>, <owner>/<repo>#<n>@<sha>      (the same, comma-separated)
    Required CI at <40-hex sha>: <n>/<m> success       (required on a PASS)
    Required CI at <40-hex sha>: none declared (stack base)   (instead, when the base
                                                        declares no required checks; F6)
    Lane spec: <owner>/<repo>:<path>@<40-hex commit>   (required; G27, published on origin)

and, optionally (lane A4, CA-D12, amended in place; a verdict without them is unchanged)::

    **Finding F<n>: <title>**                           (a closure record, repeatable)
    - **Exact failing subject:** <text>                 (any of the closure fields below,
    - **Negative regression witness:** `<path>` sha256 `<64-hex>` ...   with indented
                                                          continuation lines)
    Audit tests:                                        (auditor-contributed tests the PASS
    - <path> sha256:<64-hex> [expect:fail]               rests on; or 'Audit tests: none')
    Obligation <name>: PASS|FAIL|UNKNOWN|NOT_APPLICABLE [— <note>]   (composition obligations)
    Supersedes: <comment id of an earlier verdict>      (M-A4-3: only with a Grant line; same
    Grant: <decision id> — <the scope it cleared>        head, same auditor, never over a red
                                                          criterion)

A PASS that names an ``expect:fail`` audit test (an intentionally failing criterion) or an
obligation that is FAIL or UNKNOWN is refused: a green verdict never stands on an unmet or unknown
criterion. ``merge_policy`` re-reads every named audit test at the live head.

and (lane AUD-SUCC-VERDICT, AUD:379-386; amended in place: a FAIL without them still parses and is
recorded, but a PASS is accepted only with a verified ``Audit evidence:`` line, operator ruling via
CTO REMEDIATE 1920)::

    Verification PR: <owner>/<repo>#<n>                 (the Auditor's own verification PR;
                                                          never the audited PR)
    Audit evidence: <owner>/<repo>:<path>/swarm-audit.json@<40-hex commit> sha256:<64-hex digest>

The evidence line points at the l9-pr-audit swarm-auditor bundle (``l9.pr-audit.swarm-audit/v2``,
skills/l9-pr-audit) and its ``evidence_binding.digest``. ``verify`` reads the bundle's files at that
commit, re-verifies them with the skill's own ``swarm_audit.verify`` (no second verifier), and
refuses a verdict whose bundle does not verify, binds another digest or subject, or concludes
against the verdict: a PASS needs the outcome ``NO_FINDINGS`` (or a pre-CIR-L10 ``UNRESOLVED``
whose only blocker is the pending Bind, ``bind:F-AUD-DCB``), and a FAIL may not rest on
``NO_FINDINGS``. A self-reported claim that the skill ran is not proof that it ran (AUD:370).

Lane CIR-L10 (operator CIR-D1 A, 2026-12-12; supersedes the CTO REMEDIATE 1920 ruling that every
PASS must cite a bundle): the bundle is evidence when provided, never a universal hard dependency.
A well-formed PASS that cites no bundle is accepted on the auditor's judgment, and
``evidence_class`` names it ``auditor-judgment (bundle not provided)``, never verified. A cited
bundle is re-verified exactly as before, and one that does not verify or concludes FINDINGS still
refuses: a provided bad bundle is evidence against the PASS, not absent evidence. The pending
F-AUD-DCB binding is reported by ``pending_bindings`` and never blocks by itself. Exact-head
binding, required CI, lane spec and every other check here are unchanged. No separately governing
contract that mandates a bundle exists today (CIR-L10 spec, criterion 4); none is invented here.

The exact grammar of the two lines verdicts most often get wrong (lane AUD-FRICTION, F2).
The parser is strict: a refused line names the expected form, and
``audit_verdict.py check <file>`` reports the refusal before the comment is posted.

    AUDIT PASS|FAIL <owner>/<repo>#<n>@<40-hex head sha>     (first line)
    Auditor: <session or agent id>
    Required CI at <40-hex sha>: <n>/<m> success
        <n> of <m> required checks succeeded at that exact sha; <m> > 0; nothing may
        follow 'success' on the line (put notes on a line of their own).
    Required CI at <40-hex sha>: none declared (stack base)
        instead, when the PR's base declares no required checks (a stack base):
        never '0/0 success'. A PASS stating it is recorded, never green.
    Lane spec: <owner>/<repo>:<path>@<40-hex commit>
        one reference, no prose, no URL, no short sha, e.g.
        Lane spec: Quantum-L9/Cursor-Governance:docs/campaigns/<campaign>/lanes/<LANE>.md@<40-hex>

``parse_comment`` turns one REST issue-comment object into a ``VerdictRecord``
(schema ``l9.audit-verdict/v1``, governance/cto-mode/schemas/audit_verdict.schema.json)
or a ``Refusal`` with a machine reason. ``verify(repo, pr, head_sha, client)``
returns the record of the verdict at that head, or a refusal: the sha must be
the PR's live head, and two verdicts at the same head must not disagree.

The auditor identity is the declared ``Auditor:`` line, never the comment's
GitHub author: on this surface builder, auditor and CTO all post as the
operator's account (docs/DEGRADED_MODE_CONTRACT.md), so authorship carries no
identity. The record proves a well-formed verdict for one exact head naming a
declared auditor; it cannot prove which session typed the comment.

This module reads only. It merges nothing and is not wired into any merge path:
using a verdict as a merge precondition is D10, a separate lane. The client is
injectable so callers and tests need no network; ``GhRestClient`` reads GitHub
REST through ``gh api`` with explicit pages. Unknown is never PASS.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Protocol

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import campaign_pack  # noqa: E402 - sibling module (G27)

SCHEMA = "l9.audit-verdict/v1"
REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = REPO_ROOT / "governance" / "cto-mode" / "schemas" / "audit_verdict.schema.json"

#: Refusal reasons (one per failure; the spec lists them).
VERDICT_LINE_MALFORMED = "VERDICT_LINE_MALFORMED"
HEAD_SHA_NOT_FULL = "HEAD_SHA_NOT_FULL"
AUDITOR_MISSING = "AUDITOR_MISSING"
MEMBER_MALFORMED = "MEMBER_MALFORMED"
ISSUE_MISMATCH = "ISSUE_MISMATCH"
COMMENT_MALFORMED = "COMMENT_MALFORMED"
RECORD_INVALID = "RECORD_INVALID"
HEAD_NOT_LIVE = "HEAD_NOT_LIVE"
HEAD_UNREADABLE = "HEAD_UNREADABLE"
COMMENTS_UNREADABLE = "COMMENTS_UNREADABLE"
VERDICT_MISSING = "VERDICT_MISSING"
VERDICT_CONTRADICTED = "VERDICT_CONTRADICTED"
VERDICT_MALFORMED_AT_HEAD = "VERDICT_MALFORMED_AT_HEAD"
REQUIRED_CI_MALFORMED = "REQUIRED_CI_MALFORMED"
REQUIRED_CI_MISSING = "REQUIRED_CI_MISSING"
REQUIRED_CI_SHA_MISMATCH = "REQUIRED_CI_SHA_MISMATCH"
REQUIRED_CI_NOT_GREEN = "REQUIRED_CI_NOT_GREEN"
#: AUD-FRICTION F6: the verdict states that the base declares no required checks (a stack
#: base). Recorded explicitly, and never green: required CI is judged at the default branch.
REQUIRED_CI_NONE_DECLARED = "REQUIRED_CI_NONE_DECLARED"
LANE_SPEC_MALFORMED = "LANE_SPEC_MALFORMED"
LANE_SPEC_MISSING = "LANE_SPEC_MISSING"
LANE_SPEC_UNPUBLISHED = "LANE_SPEC_UNPUBLISHED"
VERDICT_FAIL = "VERDICT_FAIL"
AUDIT_TESTS_MALFORMED = "AUDIT_TESTS_MALFORMED"
OBLIGATION_MALFORMED = "OBLIGATION_MALFORMED"
OBLIGATION_NOT_CLOSED = "OBLIGATION_NOT_CLOSED"
PASS_WITH_FAILING_CRITERION = "PASS_WITH_FAILING_CRITERION"
NATIVE_CONSUMER_EVIDENCE_MISSING = "NATIVE_CONSUMER_EVIDENCE_MISSING"
SUPERSEDE_MALFORMED = "SUPERSEDE_MALFORMED"
SUPERSEDE_REFUSED = "SUPERSEDE_REFUSED"
#: Lane AUD-SUCC-VERDICT (AUD:379-386): the verification-PR and audit-evidence lines.
VERIFICATION_PR_MALFORMED = "VERIFICATION_PR_MALFORMED"
AUDIT_EVIDENCE_MALFORMED = "AUDIT_EVIDENCE_MALFORMED"
#: A PASS that cites no skill evidence. Since CIR-L10 (operator CIR-D1 A) ``verify`` no longer
#: refuses it: the code stays defined for readers that map it (merge_policy) and for a separately
#: governing contract that mandates a bundle, should one ever be declared.
AUDIT_EVIDENCE_MISSING = "AUDIT_EVIDENCE_MISSING"
#: How an accepted verdict's audit evidence is classed (CIR-L10). Unavailable evidence is never
#: reported as verified (L9-UNKNOWN-001, l9.contract/assurance-and-verification@1).
EVIDENCE_CLASS_BUNDLE = "skill-bundle (verified)"
EVIDENCE_CLASS_JUDGMENT = "auditor-judgment (bundle not provided)"
#: The bundle's files cannot be read at the cited commit (unreadable is never verified).
AUDIT_EVIDENCE_UNREADABLE = "AUDIT_EVIDENCE_UNREADABLE"
#: The bundle does not verify, or binds another digest than the verdict cites.
AUDIT_EVIDENCE_UNVERIFIED = "AUDIT_EVIDENCE_UNVERIFIED"
#: The bundle audits another repository, PR or head than the verdict names (AUD:405).
AUDIT_EVIDENCE_SUBJECT_MISMATCH = "AUDIT_EVIDENCE_SUBJECT_MISMATCH"
#: A PASS whose bundle still holds blockers: Unknown or undispositioned work (AUD:403). The
#: pending Bind alone is no longer one (CIR-L10). Unknown is never PASS.
AUDIT_EVIDENCE_UNRESOLVED = "AUDIT_EVIDENCE_UNRESOLVED"
#: The bundle's conclusion contradicts the verdict: a PASS over findings, a FAIL over none.
AUDIT_EVIDENCE_CONTRADICTED = "AUDIT_EVIDENCE_CONTRADICTED"
AUDIT_EVIDENCE_REASONS = frozenset(
    {
        AUDIT_EVIDENCE_MISSING,
        AUDIT_EVIDENCE_UNREADABLE,
        AUDIT_EVIDENCE_UNVERIFIED,
        AUDIT_EVIDENCE_SUBJECT_MISMATCH,
        AUDIT_EVIDENCE_UNRESOLVED,
        AUDIT_EVIDENCE_CONTRADICTED,
    }
)
#: The skill's own bundle verifier (#1911); this module adds no second one.
SWARM_AUDIT = REPO_ROOT / "skills" / "l9-pr-audit" / "scripts" / "swarm_audit.py"
SWARM_AUDIT_DOC = "swarm-audit.json"

#: Composition obligations (master directive, folded into A4; the names of the swarm-auditor
#: profile's composition obligations in skills/l9-pr-audit).
OBLIGATIONS = (
    "admitted_subjects_verifiable",
    "owner_authority",
    "predecessor_identity",
    "classification_preserved",
    "native_consumer_resolution",
    "integrated_subject_review",
)
OBLIGATION_STATES = ("PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE")
#: The native-consumer obligation (lane W1, CTO ANSWER M-W1-2). Every other obligation stated PASS
#: is a registration, admission or registration-style claim; a PASS making one must also state
#: this obligation, or it is refused NATIVE_CONSUMER_EVIDENCE_MISSING (registration passing is not
#: proof the native consumer accepts the subject). A PASS stating no such claim is unchanged.
NATIVE_CONSUMER_OBLIGATION = "native_consumer_resolution"
#: M-W1-3 (CA-D23) part 2: obligations that never make a registration-style claim: the native
#: line itself, and integrated_subject_review (the CTO combined-proof review).
_NOT_REGISTRATION_CLAIMS = frozenset({NATIVE_CONSUMER_OBLIGATION, "integrated_subject_review"})
#: M-W1-3 (CA-D23) part 1: ``native_consumer_resolution: NOT_APPLICABLE`` closes a
#: registration-style claim only when the verdict's Consumer census states zero consumers.
#: Fail-closed (L9-UNKNOWN-001): the whole census must be one of these plain statements (an
#: optional final period aside), every census the verdict states must be one, and at least one
#: must be stated. "None of the consumers were checked" or "0 consumers in CG; another repo
#: consumes it" is not a zero census.
_ZERO_CONSUMERS = re.compile(r"(?:none|(?:zero|0)(?:\s+consumers?)?|no\s+consumers?)\.?", re.I)
#: Closure-record fields: (record key, the label an auditor writes).
CLOSURE_FIELDS = (
    ("exact_failing_subject", "Exact failing subject"),
    ("causal_mechanism", "Causal mechanism"),
    ("owner", "Owner"),
    ("minimum_fix", "Minimum fix"),
    ("negative_regression_witness", "Negative regression witness"),
    ("independent_verification", "Independent verification"),
    ("consumer_census", "Consumer census"),
    ("live_recovery_evidence", "Live recovery evidence"),
    ("prevention_opportunity", "Prevention opportunity"),
    ("unknowns", "UNKNOWNs"),
)
_CLOSURE_LABELS = {label.lower(): key for key, label in CLOSURE_FIELDS} | {"unknown": "unknowns"}
_CLOSURE_LABEL_OF = dict(CLOSURE_FIELDS)

_REPO = r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"
_PR = r"[1-9][0-9]*"
#: The verdict line. The sha is captured loosely so a short or upper-case sha is reported as
#: HEAD_SHA_NOT_FULL rather than as a malformed line.
_VERDICT_LINE = re.compile(
    rf"^AUDIT (?P<verdict>PASS|FAIL) (?P<repo>{_REPO})#(?P<pr>{_PR})@(?P<sha>\S+)$"
)
_FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
_AUDITOR_LINE = re.compile(r"^[ \t]*auditor[ \t]*:[ \t]*(?P<value>.*?)[ \t]*$", re.I | re.M)
_AUDITOR_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
_MEMBER_LINE = re.compile(r"^[ \t]*members?[ \t]*:[ \t]*(?P<value>.*?)[ \t]*$", re.I | re.M)
_MEMBER = re.compile(rf"^(?:(?P<repo>{_REPO}))?#(?P<pr>{_PR})@(?P<sha>[0-9a-f]{{40}})$")
#: ``Required CI at <40-hex sha>: <n>/<m> success`` (master ruling 2026-12-02 11:14Z).
_REQUIRED_CI_LEAD = re.compile(r"^[ \t]*required[ \t]+ci\b", re.I)
_REQUIRED_CI = re.compile(
    r"^[ \t]*Required CI at (?P<sha>[0-9a-f]{40}): "
    r"(?P<passed>[0-9]+)/(?P<total>[0-9]+) success[ \t]*$"
)
#: The same line with text after ``success``: still refused, with a message saying so (F2).
_REQUIRED_CI_TRAILING = re.compile(
    r"^[ \t]*Required CI at [0-9a-f]{40}: [0-9]+/[0-9]+ success\S*[ \t]*\S"
)
#: AUD-FRICTION F6: the explicit statement for a base with no required checks (a stack base).
_REQUIRED_CI_NONE_DECLARED = re.compile(
    r"^[ \t]*Required CI at (?P<sha>[0-9a-f]{40}): none declared \(stack base\)[ \t]*$"
)
_SHA_IN_LINE = re.compile(r"(?<![0-9a-f])[0-9a-f]{40}(?![0-9a-f])")
REQUIRED_CI_FORM = "Required CI at <40-hex sha>: <n>/<m> success"
REQUIRED_CI_NONE_FORM = "Required CI at <40-hex sha>: none declared (stack base)"
LANE_SPEC_FORM = "Lane spec: <owner>/<repo>:<path>@<40-hex commit>"
LANE_SPEC_EXAMPLE = (
    "Lane spec: Quantum-L9/Cursor-Governance:docs/campaigns/<campaign>/lanes/<LANE>.md@<40-hex>"
)
#: The grammar as auditors read it: in this docstring, ``--help`` and the auditor prompt (F2).
VERDICT_GRAMMAR = f"""\
    AUDIT PASS|FAIL <owner>/<repo>#<n>@<40-hex head sha>     (first line)
    Auditor: <session or agent id>
    {REQUIRED_CI_FORM}
        <n> of <m> required checks succeeded at that exact sha; <m> > 0; nothing may
        follow 'success' on the line (put notes on a line of their own).
    {REQUIRED_CI_NONE_FORM}
        instead, when the PR's base declares no required checks (a stack base):
        never '0/0 success'. A PASS stating it is recorded, never green.
    {LANE_SPEC_FORM}
        one reference, no prose, no URL, no short sha, e.g.
        {LANE_SPEC_EXAMPLE}
"""
_AUDIT_TESTS_LEAD = re.compile(r"^[ \t]*audit[ \t]+tests[ \t]*:(?P<rest>.*)$", re.I)
_BULLET = re.compile(r"^[ \t]*[-*][ \t]+")
_AUDIT_TEST = re.compile(
    r"^[ \t]*[-*][ \t]+`?(?P<path>[^\s`]+)`?[ \t]+sha256[: ][ \t]*`?(?P<sha>[0-9a-f]{64})`?"
    r"(?:[ \t]+expect:(?P<expect>pass|fail))?[ \t]*$"
)
_OBLIGATION_LEAD = re.compile(r"^[ \t]*obligation[ \t]+[a-z_]+[ \t]*:", re.I)
_OBLIGATION = re.compile(
    r"^[ \t]*Obligation (?P<name>[a-z_]+): (?P<state>PASS|FAIL|UNKNOWN|NOT_APPLICABLE)"
    r"(?:[ \t]+(?:—|-)[ \t]+(?P<note>\S.*?))?[ \t]*$"
)
_FINDING = re.compile(r"^(?:\*\*)?Finding (?P<id>F[0-9]+)\b(?P<title>.*?)(?:\*\*)?[ \t]*$")
_CLOSURE_FIELD = re.compile(
    r"^-[ \t]+(?:\*\*(?P<bold>[^*]+?):\*\*|(?P<plain>[A-Za-z][A-Za-z ]*?):)[ \t]*(?P<value>.*)$"
)
_WITNESS_TEST = re.compile(
    r"`?(?P<path>[A-Za-z0-9_./-]+\.py)`?[^\n]*?sha256[: ]?[ \t]*`?(?P<sha>[0-9a-f]{64})`?"
)
_SUPERSEDES_LEAD = re.compile(r"^[ \t]*supersedes[ \t]*:", re.I)
_SUPERSEDES = re.compile(r"^[ \t]*Supersedes: (?P<id>[1-9][0-9]*)[ \t]*$")
_GRANT_LEAD = re.compile(r"^[ \t]*grant[ \t]*:", re.I)
_GRANT = re.compile(
    r"^[ \t]*Grant: (?P<id>[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+)[ \t]+(?:—|-)[ \t]+(?P<scope>\S.*?)[ \t]*$"
)
_ISSUE_URL = re.compile(rf"/repos/(?P<repo>{_REPO})/issues/(?P<pr>{_PR})/?$")
_VERIFICATION_PR_LEAD = re.compile(r"^[ \t]*verification[ \t]+pr[ \t]*:", re.I)
_VERIFICATION_PR = re.compile(rf"^[ \t]*Verification PR: (?P<repo>{_REPO})#(?P<pr>{_PR})[ \t]*$")
VERIFICATION_PR_FORM = "Verification PR: <owner>/<repo>#<n>"
_AUDIT_EVIDENCE_LEAD = re.compile(r"^[ \t]*audit[ \t]+evidence[ \t]*:", re.I)
_AUDIT_EVIDENCE = re.compile(
    r"^[ \t]*Audit evidence: (?P<ref>\S+) sha256:(?P<digest>[0-9a-f]{64})[ \t]*$"
)
AUDIT_EVIDENCE_FORM = (
    "Audit evidence: <owner>/<repo>:<path>/swarm-audit.json@<40-hex commit> sha256:<64-hex>"
)


@dataclass(frozen=True)
class Refusal:
    """Why no record: a machine reason and a human detail."""

    reason: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {"refused": self.reason, "detail": self.detail}


@dataclass(frozen=True)
class Member:
    repo: str
    pr: int
    head_sha: str

    def to_dict(self) -> dict[str, Any]:
        return {"repo": self.repo, "pr": self.pr, "head_sha": self.head_sha}


@dataclass(frozen=True)
class RequiredCi:
    """The required-check result the auditor states at a sha: ``passed`` of ``total`` succeeded."""

    sha: str
    passed: int
    total: int
    #: AUD-FRICTION F6: the base declares no required checks (``none declared (stack base)``).
    none_declared: bool = False

    @property
    def green(self) -> bool:
        return not self.none_declared and self.total > 0 and self.passed == self.total

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"sha": self.sha, "passed": self.passed, "total": self.total}
        if self.none_declared:
            out["none_declared"] = True
        return out


@dataclass(frozen=True)
class LaneSpec:
    """The lane spec a verdict was audited against: ``repo:path@commit`` (G27)."""

    repo: str
    path: str
    commit: str

    def to_dict(self) -> dict[str, str]:
        return {"repo": self.repo, "path": self.path, "commit": self.commit}


@dataclass(frozen=True)
class AuditTest:
    """An auditor-contributed test a verdict names, bound to its exact bytes."""

    path: str
    sha256: str
    expect: str = "pass"

    def to_dict(self) -> dict[str, str]:
        return {"path": self.path, "sha256": self.sha256, "expect": self.expect}


@dataclass(frozen=True)
class Obligation:
    """One composition obligation and its state."""

    name: str
    state: str
    note: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "state": self.state, "note": self.note}


@dataclass(frozen=True)
class Closure:
    """The closure record of one finding: the fields its auditor stated, in order."""

    finding: str
    title: str = ""
    fields: tuple[tuple[str, str], ...] = ()

    @property
    def witness_tests(self) -> tuple[tuple[str, str], ...]:
        """(path, sha256) pairs the negative regression witness names with a full digest."""
        text = dict(self.fields).get("negative_regression_witness", "")
        return tuple((m["path"], m["sha"]) for m in _WITNESS_TEST.finditer(text))

    def to_dict(self) -> dict[str, Any]:
        return {
            "finding": self.finding,
            "title": self.title,
            "fields": dict(self.fields),
            "witness_tests": [{"path": p, "sha256": h} for p, h in self.witness_tests],
        }


@dataclass(frozen=True)
class Grant:
    """The clearing grant a superseding verdict cites: a decision id and the scope it cleared."""

    decision: str
    scope: str

    def to_dict(self) -> dict[str, str]:
        return {"decision": self.decision, "scope": self.scope}


@dataclass(frozen=True)
class VerificationPr:
    """The Auditor's own verification PR a verdict names (AUD:380)."""

    repo: str
    pr: int

    def to_dict(self) -> dict[str, Any]:
        return {"repo": self.repo, "pr": self.pr}


@dataclass(frozen=True)
class AuditEvidence:
    """The swarm-auditor bundle a verdict rests on: ``repo:path@commit`` and its binding digest."""

    repo: str
    path: str
    commit: str
    digest: str

    @property
    def directory(self) -> str:
        """The bundle root: the directory that holds ``swarm-audit.json``."""
        return self.path.rpartition("/")[0]

    def to_dict(self) -> dict[str, str]:
        return {"repo": self.repo, "path": self.path, "commit": self.commit, "digest": self.digest}


@dataclass(frozen=True)
class VerdictRecord:
    """One verdict, schema ``l9.audit-verdict/v1``."""

    repo: str
    pr: int
    head_sha: str
    verdict: str
    auditor: str
    comment_id: int
    issued_at: str
    members: tuple[Member, ...] = field(default=())
    required_ci: RequiredCi | None = None
    lane_spec: LaneSpec | None = None
    closures: tuple[Closure, ...] = field(default=())
    audit_tests: tuple[AuditTest, ...] | None = None
    obligations: tuple[Obligation, ...] = field(default=())
    supersedes: int | None = None
    grant: Grant | None = None
    verification_pr: VerificationPr | None = None
    audit_evidence: AuditEvidence | None = None
    #: The Bind coordinates the cited bundle leaves pending, set by ``verify`` once the bundle
    #: re-verified. None when no bundle was read. Not part of the published record.
    bundle_pending: tuple[str, ...] | None = None

    @property
    def passed(self) -> bool:
        return self.verdict == "PASS"

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "repo": self.repo,
            "pr": self.pr,
            "head_sha": self.head_sha,
            "verdict": self.verdict,
            "auditor": self.auditor,
            "comment_id": self.comment_id,
            "issued_at": self.issued_at,
            "members": [member.to_dict() for member in self.members],
            "required_ci": self.required_ci.to_dict() if self.required_ci else None,
            "lane_spec": self.lane_spec.to_dict() if self.lane_spec else None,
        } | self._amendments()

    def _amendments(self) -> dict[str, Any]:
        """The A4 fields, present only when the comment states them (older records unchanged)."""
        extra: dict[str, Any] = {}
        if self.closures:
            extra["closures"] = [closure.to_dict() for closure in self.closures]
        if self.audit_tests is not None:
            extra["audit_tests"] = [test.to_dict() for test in self.audit_tests]
        if self.obligations:
            extra["obligations"] = [ob.to_dict() for ob in self.obligations]
        if self.supersedes is not None:
            extra["supersedes"] = self.supersedes
        if self.grant is not None:
            extra["grant"] = self.grant.to_dict()
        if self.verification_pr is not None:
            extra["verification_pr"] = self.verification_pr.to_dict()
        if self.audit_evidence is not None:
            extra["audit_evidence"] = self.audit_evidence.to_dict()
        return extra


class VerdictClient(Protocol):
    """The two reads ``verify`` needs. Any exception counts as unreadable."""

    def pull_head(self, repo: str, pr: int) -> str:
        """The PR's live head sha."""
        ...

    def issue_comments(self, repo: str, pr: int) -> Sequence[Mapping[str, Any]]:
        """Every issue comment on the PR, as GitHub REST returns them."""
        ...


def _first_line(body: str) -> str:
    lines = body.splitlines()
    return lines[0].strip() if lines else ""


def is_verdict_comment(comment: Mapping[str, Any]) -> bool:
    """True when the comment's first line starts like a verdict (``AUDIT ``)."""
    return _first_line(str(comment.get("body") or "")).upper().startswith("AUDIT ")


def _comment_issue(comment: Mapping[str, Any]) -> tuple[str, int] | None:
    match = _ISSUE_URL.search(str(comment.get("issue_url") or ""))
    if not match:
        return None
    return match.group("repo"), int(match.group("pr"))


def _members(body: str, default_repo: str) -> list[Member] | Refusal:
    members: list[Member] = []
    for line in _MEMBER_LINE.finditer(body):
        tokens = [token for token in re.split(r"[,\s]+", line.group("value")) if token]
        if not tokens:
            return Refusal(MEMBER_MALFORMED, "a Member line names no member")
        for token in tokens:
            match = _MEMBER.match(token)
            if not match:
                return Refusal(
                    MEMBER_MALFORMED,
                    f"member {token!r} is not [<owner>/<repo>]#<n>@<40-hex sha>",
                )
            members.append(
                Member(match.group("repo") or default_repo, int(match.group("pr")), match["sha"])
            )
    return members


_LANE_SPEC_LEAD = re.compile(r"^[ \t]*lane[ \t]+spec[ \t]*:", re.I)


def _lane_spec(body: str) -> LaneSpec | Refusal | None:
    lines = [line for line in body.splitlines() if _LANE_SPEC_LEAD.match(line)]
    if not lines:
        return None
    if len(lines) > 1:
        return Refusal(LANE_SPEC_MALFORMED, "more than one 'Lane spec' line")
    value = lines[0].split(":", 1)[1].strip().strip("`").strip()
    parsed = campaign_pack.parse_ref(value)
    if parsed is None:
        return Refusal(
            LANE_SPEC_MALFORMED,
            f"{value[:120]!r} is not a lane-spec reference; write exactly '{LANE_SPEC_FORM}' "
            f"(one reference, no prose, no URL, no short sha), e.g. '{LANE_SPEC_EXAMPLE}'",
        )
    return LaneSpec(*parsed)


def _required_ci(body: str) -> RequiredCi | Refusal | None:
    lines = [line for line in body.splitlines() if _REQUIRED_CI_LEAD.match(line)]
    if not lines:
        return None
    if len(lines) > 1:
        return Refusal(REQUIRED_CI_MALFORMED, "more than one 'Required CI' line")
    none = _REQUIRED_CI_NONE_DECLARED.match(lines[0])
    if none:
        return RequiredCi(none.group("sha"), 0, 0, none_declared=True)
    match = _REQUIRED_CI.match(lines[0])
    if not match:
        trailing = (
            "nothing may follow 'success' on the line (put notes on a line of their own); "
            if _REQUIRED_CI_TRAILING.match(lines[0])
            else ""
        )
        named = _SHA_IN_LINE.search(lines[0])
        sha = named.group(0) if named else "<40-hex sha>"
        return Refusal(
            REQUIRED_CI_MALFORMED,
            f"{lines[0].strip()[:120]!r} is not a required-CI line; {trailing}write exactly "
            f"'Required CI at {sha}: <n>/<m> success', or 'Required CI at {sha}: none "
            "declared (stack base)' when the base declares no required checks",
        )
    passed, total = int(match.group("passed")), int(match.group("total"))
    if passed > total:
        return Refusal(REQUIRED_CI_MALFORMED, f"{passed}/{total}: more successes than checks")
    if total == 0:
        return Refusal(
            REQUIRED_CI_MALFORMED,
            f"{passed}/{total} states no check at all; when the base declares no required "
            f"checks write exactly '{REQUIRED_CI_NONE_FORM}'",
        )
    return RequiredCi(match.group("sha"), passed, total)


def _audit_tests(body: str) -> tuple[AuditTest, ...] | Refusal | None:
    lines = body.splitlines()
    leads = [index for index, line in enumerate(lines) if _AUDIT_TESTS_LEAD.match(line)]
    if not leads:
        return None
    if len(leads) > 1:
        return Refusal(AUDIT_TESTS_MALFORMED, "more than one 'Audit tests' block")
    rest = _AUDIT_TESTS_LEAD.match(lines[leads[0]])["rest"].strip().strip("`").strip()  # type: ignore[index]
    bullets: list[str] = []
    for line in lines[leads[0] + 1 :]:
        if not _BULLET.match(line):
            break
        bullets.append(line)
    if rest.lower() == "none":
        if bullets:
            return Refusal(AUDIT_TESTS_MALFORMED, "'Audit tests: none' is followed by entries")
        return ()
    if rest:
        return Refusal(
            AUDIT_TESTS_MALFORMED, f"'Audit tests:' carries {rest[:80]!r}; list entries below it"
        )
    if not bullets:
        return Refusal(AUDIT_TESTS_MALFORMED, "'Audit tests:' names no test (write 'none')")
    tests: list[AuditTest] = []
    for line in bullets:
        match = _AUDIT_TEST.match(line)
        if not match:
            return Refusal(
                AUDIT_TESTS_MALFORMED,
                f"{line.strip()[:120]!r} is not '- <path> sha256:<64-hex> [expect:fail]'",
            )
        path = match["path"]
        if path.startswith("/") or ".." in path.split("/") or "\\" in path:
            return Refusal(AUDIT_TESTS_MALFORMED, f"{path!r} is not a repository-relative path")
        if any(test.path == path for test in tests):
            return Refusal(AUDIT_TESTS_MALFORMED, f"{path} is named twice")
        tests.append(AuditTest(path, match["sha"], match["expect"] or "pass"))
    return tuple(tests)


def _obligations(body: str) -> tuple[Obligation, ...] | Refusal:
    found: list[Obligation] = []
    for line in body.splitlines():
        if not _OBLIGATION_LEAD.match(line):
            continue
        match = _OBLIGATION.match(line)
        if not match or match["name"] not in OBLIGATIONS:
            return Refusal(
                OBLIGATION_MALFORMED,
                f"{line.strip()[:120]!r} is not 'Obligation <name>: "
                f"{'|'.join(OBLIGATION_STATES)}' with <name> one of {list(OBLIGATIONS)}",
            )
        if any(ob.name == match["name"] for ob in found):
            return Refusal(OBLIGATION_MALFORMED, f"obligation {match['name']} is stated twice")
        found.append(Obligation(match["name"], match["state"], match["note"] or ""))
    return tuple(found)


def _supersede(body: str) -> tuple[int, Grant] | Refusal | None:
    """The ``Supersedes:`` and ``Grant:`` pair, which only travel together (M-A4-3)."""
    leads = [line for line in body.splitlines() if _SUPERSEDES_LEAD.match(line)]
    grants = [line for line in body.splitlines() if _GRANT_LEAD.match(line)]
    if not leads and not grants:
        return None
    if len(leads) != 1 or len(grants) != 1:
        return Refusal(
            SUPERSEDE_MALFORMED,
            "a superseding verdict carries exactly one 'Supersedes: <comment id>' line and "
            "exactly one 'Grant: <decision id> — <scope>' line",
        )
    target = _SUPERSEDES.match(leads[0])
    if not target:
        return Refusal(
            SUPERSEDE_MALFORMED, f"{leads[0].strip()[:120]!r} is not 'Supersedes: <comment id>'"
        )
    grant = _GRANT.match(grants[0])
    if not grant:
        return Refusal(
            SUPERSEDE_MALFORMED,
            f"{grants[0].strip()[:120]!r} is not 'Grant: <decision id> — <scope it cleared>'",
        )
    return int(target["id"]), Grant(grant["id"], grant["scope"])


def _verification_pr(body: str, repo: str, pr: int) -> VerificationPr | Refusal | None:
    """The ``Verification PR:`` line (AUD:380): at most one, never the audited PR itself."""
    lines = [line for line in body.splitlines() if _VERIFICATION_PR_LEAD.match(line)]
    if not lines:
        return None
    if len(lines) > 1:
        return Refusal(VERIFICATION_PR_MALFORMED, "more than one 'Verification PR' line")
    match = _VERIFICATION_PR.match(lines[0].replace("`", ""))
    if not match:
        return Refusal(
            VERIFICATION_PR_MALFORMED,
            f"{lines[0].strip()[:120]!r} is not '{VERIFICATION_PR_FORM}'",
        )
    named = VerificationPr(match["repo"], int(match["pr"]))
    if named.repo.lower() == repo.lower() and named.pr == pr:
        return Refusal(
            VERIFICATION_PR_MALFORMED,
            f"the verification PR is the audited PR {repo}#{pr}; it must be the Auditor's own",
        )
    return named


def _audit_evidence(body: str) -> AuditEvidence | Refusal | None:
    """The ``Audit evidence:`` line (AUD:381): one swarm-audit.json reference and its digest."""
    lines = [line for line in body.splitlines() if _AUDIT_EVIDENCE_LEAD.match(line)]
    if not lines:
        return None
    if len(lines) > 1:
        return Refusal(AUDIT_EVIDENCE_MALFORMED, "more than one 'Audit evidence' line")
    match = _AUDIT_EVIDENCE.match(lines[0].replace("`", ""))
    parsed = campaign_pack.parse_ref(match["ref"]) if match else None
    if parsed is None or not parsed[1].split("/")[-1] == SWARM_AUDIT_DOC:
        return Refusal(
            AUDIT_EVIDENCE_MALFORMED,
            f"{lines[0].strip()[:160]!r} is not '{AUDIT_EVIDENCE_FORM}'",
        )
    return AuditEvidence(parsed[0], parsed[1], parsed[2], match["digest"])  # type: ignore[index]


#: Witness texts that state there is no executable criterion (closures stay prose-lenient).
_NO_WITNESS = re.compile(r"^(?:none|n/?a)\b", re.I)


def _red_criteria(record: VerdictRecord) -> list[str]:
    """Executable failing criteria a verdict names: expect:fail audit tests, closure witnesses.

    A closure whose negative regression witness is stated but names no test this parser can
    extract still counts (M-A4-4 F1): the criterion is unknown, and unknown is never cleared.
    Only an empty witness or one that says ``none`` / ``n/a`` names no criterion.
    """
    red = [test.path for test in record.audit_tests or () if test.expect == "fail"]
    for closure in record.closures:
        extracted = [path for path, _ in closure.witness_tests]
        if extracted:
            red += extracted
            continue
        witness = dict(closure.fields).get("negative_regression_witness", "")
        stated = witness.strip().strip("`*_ ").strip()
        if stated and not _NO_WITNESS.match(stated):
            red.append(f"{closure.finding}: an unextracted negative regression witness")
    return sorted(set(red))


def _apply_supersedes(
    at_head: list[VerdictRecord], by_id: Mapping[int, VerdictRecord]
) -> list[VerdictRecord] | Refusal:
    """The verdicts at the head that no valid ``Supersedes:`` replaces.

    A supersede holds only for an earlier verdict on the same PR at the same head by the same
    auditor. One by another auditor is ignored, so the two still contradict. One pointing at no
    verdict, at another head or PR, or at a FAIL that names an executable failing criterion is
    refused: at the same head that criterion is still red, and a grant clears scope, never a red
    criterion.
    """
    superseded: set[int] = set()
    for record in at_head:
        if record.supersedes is None:
            continue
        target = by_id.get(record.supersedes)
        if target is None:
            return Refusal(
                SUPERSEDE_REFUSED,
                f"comment {record.comment_id} supersedes {record.supersedes}, "
                "which is no verdict on this PR",
            )
        if (
            target.repo.lower() != record.repo.lower()
            or target.pr != record.pr
            or target.head_sha != record.head_sha
        ):
            return Refusal(
                SUPERSEDE_REFUSED,
                f"comment {record.comment_id} supersedes {target.comment_id}, a verdict at "
                f"{target.repo}#{target.pr}@{target.head_sha}, not at this head",
            )
        if _order_key(target) >= _order_key(record):
            return Refusal(
                SUPERSEDE_REFUSED,
                f"comment {record.comment_id} supersedes {target.comment_id}, which is not earlier",
            )
        if target.auditor != record.auditor:
            continue  # another auditor's verdict stands; the contradiction check decides
        red = _red_criteria(target) if not target.passed else []
        if red:
            return Refusal(
                SUPERSEDE_REFUSED,
                f"comment {record.comment_id} supersedes FAIL {target.comment_id}, whose "
                f"executable criterion is still red at {record.head_sha}: {', '.join(red)}; "
                "a grant clears scope, never a red criterion",
            )
        superseded.add(target.comment_id)
    return [record for record in at_head if record.comment_id not in superseded]


def _states_zero_consumers(closures: Sequence[Closure]) -> bool:
    """True when the verdict states a Consumer census and every one it states says zero."""
    censuses = [dict(closure.fields).get("consumer_census") for closure in closures]
    stated = [text.strip().strip("`*_ ").strip() for text in censuses if text is not None]
    stated = [text for text in stated if text]
    return bool(stated) and all(_ZERO_CONSUMERS.fullmatch(text) for text in stated)


def _order_key(record: VerdictRecord) -> tuple[str, int]:
    return record.issued_at, record.comment_id


def _closures(body: str) -> tuple[Closure, ...]:
    """Closure records of the findings a comment describes. Lenient: prose is never refused."""
    closures: list[Closure] = []
    current: dict[str, Any] | None = None
    last: str | None = None

    def flush() -> None:
        if current is not None:
            closures.append(
                Closure(current["id"], current["title"], tuple(current["fields"].items()))
            )

    for raw in body.splitlines():
        header = _FINDING.match(raw.strip())
        if header and not raw.startswith((" ", "\t")):
            flush()
            title = header["title"].strip().rstrip("*").strip().lstrip(":").strip()
            current, last = {"id": header["id"], "title": title, "fields": {}}, None
            continue
        if current is None:
            continue
        field_line = _CLOSURE_FIELD.match(raw)
        if field_line:
            label = (field_line["bold"] or field_line["plain"]).strip().lower()
            key = _CLOSURE_LABELS.get(label)
            if key is not None and key not in current["fields"]:
                current["fields"][key] = field_line["value"].strip()
                last = key
            else:
                last = None
            continue
        if raw.startswith((" ", "\t")) and raw.strip() and last is not None:
            value = current["fields"][last]
            current["fields"][last] = f"{value}\n{raw.strip()}" if value else raw.strip()
            continue
        if raw.strip():
            # Any other unindented text ends the finding's closure block.
            flush()
            current, last = None, None
    flush()
    return tuple(closures)


def render_closure(closure: Closure) -> str:
    """The comment text of one closure record; ``_closures`` parses it back to the same record."""
    head = (
        f"**Finding {closure.finding}: {closure.title}**"
        if closure.title
        else (f"**Finding {closure.finding}**")
    )
    lines = [head]
    for key, value in closure.fields:
        first, *rest = value.split("\n") if value else [""]
        lines.append(f"- **{_CLOSURE_LABEL_OF[key]}:** {first}".rstrip())
        lines += [f"  {line}" for line in rest]
    return "\n".join(lines)


def render_audit_tests(tests: Sequence[AuditTest]) -> str:
    if not tests:
        return "Audit tests: none"
    return "\n".join(
        ["Audit tests:"]
        + [
            f"- {t.path} sha256:{t.sha256}" + (" expect:fail" if t.expect == "fail" else "")
            for t in tests
        ]
    )


def render_obligations(obligations: Sequence[Obligation]) -> str:
    return "\n".join(
        f"Obligation {ob.name}: {ob.state}" + (f" — {ob.note}" if ob.note else "")
        for ob in obligations
    )


def validate_record(document: Mapping[str, Any]) -> None:
    """Raise ``jsonschema.ValidationError`` unless the document is a valid record."""
    import jsonschema  # noqa: PLC0415 - governance venv dependency

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.validate(dict(document), schema)


def parse_comment(comment: Mapping[str, Any]) -> VerdictRecord | Refusal:
    """One REST issue-comment object as a verdict record, or why it is not one."""
    body = str(comment.get("body") or "")
    first = _first_line(body)
    line = _VERDICT_LINE.match(first)
    if not line:
        return Refusal(
            VERDICT_LINE_MALFORMED,
            "the first line is not 'AUDIT PASS|FAIL <owner>/<repo>#<n>@<40-hex sha>': "
            f"{first[:120]!r}",
        )
    sha = line.group("sha")
    if not _FULL_SHA.match(sha):
        return Refusal(HEAD_SHA_NOT_FULL, f"{sha!r} is not a 40-character lower-case hex sha")
    repo, pr = line.group("repo"), int(line.group("pr"))

    issue = _comment_issue(comment)
    if issue is None:
        return Refusal(ISSUE_MISMATCH, "the comment carries no readable issue_url")
    if issue[0].lower() != repo.lower() or issue[1] != pr:
        return Refusal(
            ISSUE_MISMATCH,
            f"the line names {repo}#{pr} but the comment is on {issue[0]}#{issue[1]}",
        )

    declared = _AUDITOR_LINE.search(body)
    auditor = declared.group("value") if declared else ""
    if not _AUDITOR_ID.match(auditor):
        return Refusal(
            AUDITOR_MISSING,
            "no 'Auditor: <session or agent id>' line; GitHub authorship is not an identity here",
        )

    members = _members(body, repo)
    if isinstance(members, Refusal):
        return members
    required_ci = _required_ci(body)
    if isinstance(required_ci, Refusal):
        return required_ci
    lane_spec = _lane_spec(body)
    if isinstance(lane_spec, Refusal):
        return lane_spec
    audit_tests = _audit_tests(body)
    if isinstance(audit_tests, Refusal):
        return audit_tests
    obligations = _obligations(body)
    if isinstance(obligations, Refusal):
        return obligations
    supersede = _supersede(body)
    if isinstance(supersede, Refusal):
        return supersede
    verification_pr = _verification_pr(body, repo, pr)
    if isinstance(verification_pr, Refusal):
        return verification_pr
    audit_evidence = _audit_evidence(body)
    if isinstance(audit_evidence, Refusal):
        return audit_evidence
    if line.group("verdict") == "PASS":
        failing = [t.path for t in audit_tests or () if t.expect == "fail"]
        if failing:
            return Refusal(
                PASS_WITH_FAILING_CRITERION,
                f"a PASS names intentionally failing audit test(s): {', '.join(failing)}",
            )
        open_obligations = [
            f"{ob.name}={ob.state}" for ob in obligations if ob.state in ("FAIL", "UNKNOWN")
        ]
        if open_obligations:
            return Refusal(
                OBLIGATION_NOT_CLOSED,
                f"a PASS lists obligation(s) not closed: {', '.join(open_obligations)}",
            )
        claims = [
            ob.name
            for ob in obligations
            if ob.state == "PASS" and ob.name not in _NOT_REGISTRATION_CLAIMS
        ]
        native = [ob for ob in obligations if ob.name == NATIVE_CONSUMER_OBLIGATION]
        if claims and not native:
            return Refusal(
                NATIVE_CONSUMER_EVIDENCE_MISSING,
                f"a PASS claims {', '.join(claims)} but states no "
                f"'Obligation {NATIVE_CONSUMER_OBLIGATION}:' line; a registration-style pass "
                "needs native consumer evidence",
            )
        if (
            claims
            and all(ob.state == "NOT_APPLICABLE" for ob in native)
            and not _states_zero_consumers(_closures(body))
        ):
            return Refusal(
                NATIVE_CONSUMER_EVIDENCE_MISSING,
                f"a PASS claims {', '.join(claims)} and escapes native consumer evidence with "
                f"'Obligation {NATIVE_CONSUMER_OBLIGATION}: NOT_APPLICABLE', but no Consumer "
                "census states zero consumers; NOT_APPLICABLE closes a registration-style pass "
                "only beside a zero-consumer census",
            )

    comment_id = comment.get("id")
    issued_at = comment.get("created_at")
    if not isinstance(comment_id, int) or isinstance(comment_id, bool) or comment_id < 1:
        return Refusal(COMMENT_MALFORMED, f"comment id {comment_id!r} is not a positive integer")
    if not isinstance(issued_at, str) or not issued_at:
        return Refusal(COMMENT_MALFORMED, "the comment has no created_at")

    record = VerdictRecord(
        repo=repo,
        pr=pr,
        head_sha=sha,
        verdict=line.group("verdict"),
        auditor=auditor,
        comment_id=comment_id,
        issued_at=issued_at,
        members=tuple(members),
        required_ci=required_ci,
        lane_spec=lane_spec,
        closures=_closures(body),
        audit_tests=audit_tests,
        obligations=obligations,
        supersedes=supersede[0] if supersede else None,
        grant=supersede[1] if supersede else None,
        verification_pr=verification_pr,
        audit_evidence=audit_evidence,
    )
    import jsonschema  # noqa: PLC0415 - governance venv dependency

    try:
        validate_record(record.to_dict())
    except jsonschema.ValidationError as exc:
        return Refusal(RECORD_INVALID, f"the record does not match {SCHEMA}: {exc.message}")
    return record


def _names_head(comment: Mapping[str, Any], repo: str, pr: int, head_sha: str) -> bool:
    """True when the comment's first line starts with ``AUDIT`` and carries ``head_sha``.

    Structural, not a list of spellings: any ``AUDIT`` line that contains the full head being
    verified speaks about that head, whatever else it gets wrong (case, spacing, trailing text).
    A strict verdict line naming another repository or PR at that sha does not.
    """
    first = _first_line(str(comment.get("body") or ""))
    if not first.upper().startswith("AUDIT ") or head_sha not in first.lower():
        return False
    line = _VERDICT_LINE.match(first)
    if line and (line.group("repo").lower() != repo.lower() or int(line.group("pr")) != pr):
        return False
    return True


def _order(comment: Mapping[str, Any]) -> tuple[str, int]:
    comment_id = comment.get("id")
    return str(comment.get("created_at") or ""), comment_id if isinstance(comment_id, int) else 0


def _origin_for(
    client: VerdictClient, origin: campaign_pack.OriginClient | None
) -> campaign_pack.OriginClient:
    """The origin client: the one given, else ``client`` when it can answer, else REST."""
    if origin is not None:
        return origin
    if callable(getattr(client, "has_commit", None)) and callable(
        getattr(client, "has_path", None)
    ):
        return client  # type: ignore[return-value]
    return campaign_pack.GhRestOrigin()


class EvidenceReader(Protocol):
    """Reads one file at a commit. ``None`` means absent there; any exception is unreadable."""

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None: ...


@dataclass(frozen=True)
class GhRestFiles:
    """``EvidenceReader`` over GitHub REST (``gh api`` contents, raw media type)."""

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        done = subprocess.run(
            [
                "gh",
                "api",
                "-H",
                "Accept: application/vnd.github.raw",
                f"repos/{repo}/contents/{path}?ref={sha}",
            ],
            capture_output=True,
            check=False,
            timeout=60,
        )
        if done.returncode == 0:
            return done.stdout
        error = done.stderr.decode("utf-8", "replace")
        if "HTTP 404" in error:
            return None
        raise RuntimeError(f"contents {path}@{sha}: {error.strip()[:300]}")


def _reader_for(client: Any, reader: EvidenceReader | None) -> EvidenceReader:
    """The evidence reader: the one given, else ``client`` when it reads files, else REST."""
    if reader is not None:
        return reader
    if callable(getattr(client, "file_bytes", None)):
        return client  # type: ignore[no-any-return]
    return GhRestFiles()


_SWARM_MODULE: Any = None


def _swarm_audit() -> Any:
    """The skill's own bundle verifier (``skills/l9-pr-audit/scripts/swarm_audit.py``)."""
    return _swarm_module()


def _swarm_module() -> Any:
    """The skill module itself: its Bind record (``pending_bindings``) is read here, not through
    the verifier seam ``_swarm_audit``, so a substituted verifier never hides a pending binding."""
    global _SWARM_MODULE  # noqa: PLW0603 - one load per process
    if _SWARM_MODULE is None:
        spec = importlib.util.spec_from_file_location("_l9_swarm_audit_verdict", SWARM_AUDIT)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"{SWARM_AUDIT} cannot be loaded")
        module = importlib.util.module_from_spec(spec)
        previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
        try:
            spec.loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = previous
        _SWARM_MODULE = module
    return _SWARM_MODULE


def _safe_relative(path: str) -> bool:
    """A plain relative file path: no absolute root, no empty, ``.`` or ``..`` segment."""
    parts = path.split("/")
    return (
        bool(path)
        and not path.startswith("/")
        and "\\" not in path
        and all(part not in ("", ".", "..") for part in parts)
    )


def verify_skill_evidence(
    record: VerdictRecord, reader: EvidenceReader
) -> Refusal | tuple[str, ...] | None:
    """Why ``record``'s cited swarm-auditor bundle does not support it.

    Otherwise the Bind coordinates that bundle leaves pending, or None when no bundle is cited.
    Reads ``swarm-audit.json`` and every file its ``evidence_binding`` names, at the cited commit,
    into a scratch directory, and re-verifies them with the skill's own ``swarm_audit.verify``
    (#1911): census, probes, judgment, conclusion and the binding are re-derived there. Then the
    cited digest, the audited subject and the conclusion must match the verdict. Unreadable or
    unverifiable evidence is never accepted (L9-UNKNOWN-001).
    """
    evidence = record.audit_evidence
    if evidence is None:
        # Operator CIR-D1 A (2026-12-12, lane CIR-L10) supersedes CTO REMEDIATE 1920: a bundle is
        # evidence when provided, never a universal hard dependency. A PASS citing none rests on
        # the auditor's judgment; ``evidence_class`` reports that, never "verified".
        return None
    where = f"{evidence.repo}:{evidence.path}@{evidence.commit}"
    try:
        raw = reader.file_bytes(evidence.repo, evidence.commit, evidence.path)
    except Exception as exc:  # noqa: BLE001 - unreadable is never verified
        return Refusal(AUDIT_EVIDENCE_UNREADABLE, f"{where}: {exc}")
    if raw is None:
        return Refusal(AUDIT_EVIDENCE_UNREADABLE, f"{where} is absent at that commit")
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        return Refusal(AUDIT_EVIDENCE_UNVERIFIED, f"{where} is not JSON: {exc}")
    binding = document.get("evidence_binding") if isinstance(document, dict) else None
    files = binding.get("files") if isinstance(binding, dict) else None
    if not isinstance(files, dict) or not all(isinstance(k, str) for k in files):
        return Refusal(AUDIT_EVIDENCE_UNVERIFIED, f"{where} carries no evidence_binding.files")
    bound = binding.get("digest")  # type: ignore[union-attr]
    if bound != evidence.digest:
        return Refusal(
            AUDIT_EVIDENCE_UNVERIFIED,
            f"the verdict cites digest {evidence.digest}; {where} binds {bound!r}",
        )
    unsafe = sorted(rel for rel in files if not _safe_relative(rel) or rel == SWARM_AUDIT_DOC)
    if unsafe:
        return Refusal(AUDIT_EVIDENCE_UNVERIFIED, f"{where} binds unsafe paths: {unsafe[:3]}")
    with tempfile.TemporaryDirectory(prefix="l9-audit-evidence-") as scratch:
        root = Path(scratch)
        (root / SWARM_AUDIT_DOC).write_bytes(raw)
        prefix = f"{evidence.directory}/" if evidence.directory else ""
        for rel in sorted(files):
            try:
                data = reader.file_bytes(evidence.repo, evidence.commit, prefix + rel)
            except Exception as exc:  # noqa: BLE001 - unreadable is never verified
                return Refusal(AUDIT_EVIDENCE_UNREADABLE, f"{prefix}{rel}@{evidence.commit}: {exc}")
            if data is None:
                return Refusal(
                    AUDIT_EVIDENCE_UNREADABLE,
                    f"{prefix}{rel} is absent at {evidence.commit}; the bundle binds it",
                )
            target = root / rel
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            except OSError as exc:  # a file/directory collision is malformed evidence
                return Refusal(
                    AUDIT_EVIDENCE_UNVERIFIED, f"{where} binds a path it cannot hold: {rel} ({exc})"
                )
        try:
            errors = _swarm_audit().verify(root)
        except Exception as exc:  # noqa: BLE001 - a verifier fault verifies nothing
            errors = [f"the skill verifier failed: {exc}"]
    if errors:
        return Refusal(
            AUDIT_EVIDENCE_UNVERIFIED,
            f"{where} does not verify: {'; '.join(str(e) for e in errors[:3])}",
        )
    audited = (str(document["repository"]), int(document["pr_number"]), document["head_sha"])
    if (audited[0].lower(), audited[1], audited[2].lower()) != (
        record.repo.lower(),
        record.pr,
        record.head_sha,
    ):
        return Refusal(
            AUDIT_EVIDENCE_SUBJECT_MISMATCH,
            f"{where} audits {audited[0]}#{audited[1]}@{audited[2]}; the verdict names "
            f"{record.repo}#{record.pr}@{record.head_sha}",
        )
    conclusion = document["conclusion"]
    outcome = conclusion["outcome"]
    if record.passed and outcome == "FINDINGS":
        return Refusal(
            AUDIT_EVIDENCE_CONTRADICTED,
            f"a PASS rests on {where}, which concludes FINDINGS: {conclusion['findings']}",
        )
    # The pending Bind is reported, never a blocker by itself (CIR-L10); a bundle concluded
    # before CIR-L10 lists it among its blockers, so it is set aside here, and only here.
    if record.passed and outcome != "NO_FINDINGS":
        pending = pending_bindings() if outcome == "UNRESOLVED" else []
        blocking = [b for b in conclusion["blockers"] if b not in pending]
        if outcome != "UNRESOLVED" or blocking or not conclusion["blockers"]:
            return Refusal(
                AUDIT_EVIDENCE_UNRESOLVED,
                f"a PASS rests on {where}, which concludes {outcome} with blockers "
                f"{blocking or conclusion['blockers']}; Unknown is never PASS",
            )
    if not record.passed and outcome == "NO_FINDINGS":
        return Refusal(
            AUDIT_EVIDENCE_CONTRADICTED,
            f"a FAIL rests on {where}, which concludes NO_FINDINGS",
        )
    return tuple(_swarm_module().pending_bindings(document.get("bind")))


def evidence_class(record: VerdictRecord) -> str:
    """The audit-evidence class of a record ``verify`` accepted (CIR-L10).

    ``verify`` returns a record that cites a bundle only after that bundle re-verified, so a cited
    bundle is ``skill-bundle (verified)``. A record citing none rests on the auditor's judgment
    and is never called verified. Only meaningful for a record ``verify`` returned.
    """
    if record.audit_evidence is None:
        return EVIDENCE_CLASS_JUDGMENT
    return EVIDENCE_CLASS_BUNDLE


def pending_bindings(record: VerdictRecord | None = None) -> list[str]:
    """The swarm-auditor Bind coordinates a verdict leaves pending (``bind:F-AUD-DCB``).

    For a record ``verify`` returned with a re-verified bundle, that bundle's own Bind. Without
    one nothing shows that canonical authority was bound, so it is pending. Reported by name
    beside a verdict, never a blocker by itself (operator CIR-D1 A); read from the skill's own
    Bind record, so this module declares no second one.
    """
    if record is not None and record.bundle_pending is not None:
        return list(record.bundle_pending)
    return list(_swarm_module().pending_bindings())


def verify(
    repo: str,
    pr: int,
    head_sha: str,
    client: VerdictClient,
    *,
    require_pass: bool = True,
    origin: campaign_pack.OriginClient | None = None,
    evidence_reader: EvidenceReader | None = None,
) -> VerdictRecord | Refusal:
    """The verdict recorded for ``repo#pr`` at ``head_sha``, or why there is none.

    ``head_sha`` must be the PR's live head. Only well-formed verdict comments on that PR naming
    that exact head count; two of them that disagree are a contradiction. A verdict line naming
    that exact head whose body does not parse is an unknown verdict at the head: beside a
    well-formed verdict it is refused ``VERDICT_MALFORMED_AT_HEAD``, never dropped; alone, there
    is no verdict (``VERDICT_MISSING``). The verdict must cite its lane spec on a ``Lane spec:``
    line that resolves to a published ``path@commit`` on origin (G27): ``origin`` answers that,
    else ``client`` when it has ``has_commit``/``has_path``, else GitHub REST. With ``require_pass``
    (the default) a FAIL verdict is refused ``VERDICT_FAIL``; otherwise its record is returned.
    A PASS citing ``Audit evidence:`` is returned only when that bundle verifies
    (``verify_skill_evidence``); a PASS citing none is returned on the auditor's judgment
    (CIR-L10; ``evidence_class`` names it, never verified). A FAIL citing evidence is returned
    only when its bundle verifies too. The bundle is read through
    ``evidence_reader``, else ``client`` when it reads files, else GitHub REST.
    """
    if not _FULL_SHA.match(head_sha or ""):
        return Refusal(HEAD_SHA_NOT_FULL, f"{head_sha!r} is not a 40-character lower-case hex sha")
    try:
        live = client.pull_head(repo, pr)
    except Exception as exc:  # noqa: BLE001 - any read failure is unreadable, never PASS
        return Refusal(HEAD_UNREADABLE, f"cannot read {repo}#{pr}'s head: {exc}")
    if live != head_sha:
        return Refusal(HEAD_NOT_LIVE, f"{head_sha} is not {repo}#{pr}'s live head {live}")
    try:
        comments = list(client.issue_comments(repo, pr))
    except Exception as exc:  # noqa: BLE001 - any read failure is unreadable, never PASS
        return Refusal(COMMENTS_UNREADABLE, f"cannot read {repo}#{pr}'s comments: {exc}")

    at_head: list[VerdictRecord] = []
    by_id: dict[int, VerdictRecord] = {}
    malformed_at_head: list[str] = []
    skipped = 0
    for comment in sorted(comments, key=_order):
        if not is_verdict_comment(comment):
            continue
        parsed = parse_comment(comment)
        if isinstance(parsed, Refusal):
            skipped += 1
            if _names_head(comment, repo, pr, head_sha):
                malformed_at_head.append(f"comment {comment.get('id')}: {parsed.reason}")
            continue
        by_id[parsed.comment_id] = parsed
        if parsed.repo.lower() == repo.lower() and parsed.pr == pr and parsed.head_sha == head_sha:
            at_head.append(parsed)
    if not at_head:
        note = f" ({skipped} malformed verdict comment(s) ignored)" if skipped else ""
        return Refusal(VERDICT_MISSING, f"no verdict for {repo}#{pr}@{head_sha}{note}")
    if malformed_at_head:
        # A verdict line for this exact head whose body does not parse is an unknown verdict at
        # the head. Unknown is never PASS, so it cannot be dropped beside a well-formed one.
        return Refusal(
            VERDICT_MALFORMED_AT_HEAD,
            f"a verdict at {head_sha} does not parse ({'; '.join(malformed_at_head)})",
        )
    standing = _apply_supersedes(at_head, by_id)
    if isinstance(standing, Refusal):
        return standing
    at_head = standing
    if len({record.verdict for record in at_head}) > 1:
        sequence = ", ".join(f"{r.verdict} (comment {r.comment_id})" for r in at_head)
        return Refusal(VERDICT_CONTRADICTED, f"verdicts at {head_sha} disagree: {sequence}")
    latest = at_head[-1]
    spec = latest.lane_spec
    if spec is None:
        return Refusal(
            LANE_SPEC_MISSING,
            f"the verdict at {head_sha} (comment {latest.comment_id}) cites no lane spec",
        )
    published = campaign_pack.check(spec.repo, spec.path, spec.commit, _origin_for(client, origin))
    if isinstance(published, campaign_pack.Unpublished):
        return Refusal(
            LANE_SPEC_UNPUBLISHED,
            f"the verdict's lane spec {spec.repo}:{spec.path}@{spec.commit} is not published: "
            f"{published.reason} ({published.detail})",
        )
    if latest.passed:
        ci = latest.required_ci
        if ci is None:
            return Refusal(
                REQUIRED_CI_MISSING,
                f"the PASS at {head_sha} (comment {latest.comment_id}) states no required CI",
            )
        if ci.sha != latest.head_sha:
            return Refusal(
                REQUIRED_CI_SHA_MISMATCH,
                f"the PASS at {head_sha} states required CI at {ci.sha}",
            )
        if ci.none_declared:
            return Refusal(
                REQUIRED_CI_NONE_DECLARED,
                f"the PASS at {head_sha} states required CI: none declared (stack base); "
                "required CI is judged once the PR targets the default branch",
            )
        if not ci.green:
            return Refusal(
                REQUIRED_CI_NOT_GREEN,
                f"the PASS at {head_sha} states required CI {ci.passed}/{ci.total} success",
            )
    pending = verify_skill_evidence(latest, _reader_for(client, evidence_reader))
    if isinstance(pending, Refusal):
        return pending
    latest = replace(latest, bundle_pending=pending)
    # Re-read the head after the comments: a push while they were read must not let an old
    # verdict through as if its sha were still live.
    try:
        live_again = client.pull_head(repo, pr)
    except Exception as exc:  # noqa: BLE001 - any read failure is unreadable, never PASS
        return Refusal(HEAD_UNREADABLE, f"cannot re-read {repo}#{pr}'s head: {exc}")
    if live_again != head_sha:
        return Refusal(
            HEAD_NOT_LIVE, f"{repo}#{pr}'s head moved to {live_again} while verdicts were read"
        )
    if require_pass and not latest.passed:
        return Refusal(
            VERDICT_FAIL, f"the verdict at {head_sha} is FAIL (comment {latest.comment_id})"
        )
    return latest


Runner = Callable[[list[str]], str]


def _gh(args: list[str]) -> str:
    done = subprocess.run(["gh", *args], capture_output=True, text=True, check=False, timeout=60)
    if done.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)} failed: {done.stderr.strip()[:300]}")
    return done.stdout


@dataclass(frozen=True)
class GhRestClient:
    """``VerdictClient`` over GitHub REST (``gh api``), paged explicitly (no ``--paginate``)."""

    run: Runner = _gh
    per_page: int = 100
    max_pages: int = 50

    def pull_head(self, repo: str, pr: int) -> str:
        pull = json.loads(self.run(["api", f"repos/{repo}/pulls/{pr}"]))
        sha = (pull.get("head") or {}).get("sha")
        if not isinstance(sha, str) or not sha:
            raise RuntimeError(f"{repo}#{pr} has no head sha")
        return sha

    def issue_comments(self, repo: str, pr: int) -> list[Mapping[str, Any]]:
        comments: list[Mapping[str, Any]] = []
        for page in range(1, self.max_pages + 1):
            path = f"repos/{repo}/issues/{pr}/comments?per_page={self.per_page}&page={page}"
            batch = json.loads(self.run(["api", path]))
            if not isinstance(batch, list):
                raise RuntimeError(f"{path} did not return a list")
            comments.extend(batch)
            if len(batch) < self.per_page:
                return comments
        raise RuntimeError(f"{repo}#{pr} has more than {self.max_pages} pages of comments")


def main(argv: Sequence[str] | None = None) -> int:
    """``--help`` prints the verdict grammar; ``check FILE`` parses a verdict body locally."""
    import argparse  # noqa: PLC0415

    parser = argparse.ArgumentParser(
        prog="audit_verdict.py",
        description="Audit verdict record (lane G20): check a verdict body before posting it.",
        epilog="Verdict grammar:\n" + VERDICT_GRAMMAR,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")
    check = sub.add_parser("check", help="parse a verdict body (a file, or - for stdin)")
    check.add_argument("file")
    args = parser.parse_args(argv)
    if args.command != "check":
        parser.print_help()
        return 0
    body = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
    line = _VERDICT_LINE.match(_first_line(body))
    repo, pr = (line.group("repo"), int(line.group("pr"))) if line else ("owner/repo", 1)
    result = parse_comment(
        {
            "id": 1,
            "created_at": "1970-01-01T00:00:00Z",
            "issue_url": f"https://api.github.com/repos/{repo}/issues/{pr}",
            "body": body,
        }
    )
    if isinstance(result, Refusal):
        print(json.dumps({"ok": False, "reason": result.reason, "detail": result.detail}))
        return 1
    print(json.dumps({"ok": True, "record": result.to_dict()}, sort_keys=True))
    return 0


__all__ = [
    "OBLIGATIONS",
    "SCHEMA",
    "SCHEMA_PATH",
    "AUDIT_EVIDENCE_REASONS",
    "AuditEvidence",
    "AuditTest",
    "Closure",
    "EvidenceReader",
    "GhRestClient",
    "GhRestFiles",
    "VerificationPr",
    "verify_skill_evidence",
    "Member",
    "Obligation",
    "Refusal",
    "VerdictClient",
    "VerdictRecord",
    "is_verdict_comment",
    "parse_comment",
    "render_audit_tests",
    "render_closure",
    "render_obligations",
    "validate_record",
    "verify",
]


if __name__ == "__main__":
    raise SystemExit(main())
