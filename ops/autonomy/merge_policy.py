#!/usr/bin/env python3
"""Merge precondition policy: an audit verdict and live required checks before a merge (lane D10).

``ops/config/merge-policy.json`` (schema ``l9.merge-policy.v1``) names a mode per repository:

- ``off``: no precondition is evaluated; the merge path is unchanged.
- ``report``: the precondition is evaluated and every reason it would refuse is printed; the merge
  then proceeds exactly as without it.
- ``enforce``: any such reason refuses the merge (``stack_safe_merge.py`` reports MERGE_PENDING).

The precondition has two halves, both read by the tool itself:

1. ``audit_verdict.verify(repo, pr, live_head)`` must return a PASS record at the live head. A
   verdict at an earlier head is never carried forward: it is reported as such, with the advice to
   re-post the PASS at the live head.
2. The required checks at the live head, re-read here (the base branch's required contexts, then
   check runs and commit statuses at the live sha), must all pass, and their count must equal the
   verdict's ``Required CI at <sha>: <n>/<m> success`` line. The auditor's statement is a claim the
   tool checks, never the evidence.

Reads go through injectable clients so callers and tests need no network. Unknown is never a pass:
an unreadable read is a finding. An unreadable policy file evaluates in ``report`` mode, so it can
never silently switch a repository off and never blocks a merge.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import audit_verdict

SCHEMA = "l9.merge-policy.v1"
MODES = ("off", "report", "enforce")
REPO_ROOT = Path(__file__).resolve().parents[2]
POLICY_FILE = REPO_ROOT / "ops" / "config" / "merge-policy.json"
POLICY_FILE_ENV = "L9_MERGE_POLICY_FILE"
_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

#: Check-run conclusions and commit-status states that count as passing (G34's sets).
PASSING_CHECK_CONCLUSIONS = frozenset({"success", "skipped"})
PASSING_STATUS_STATES = frozenset({"success"})
PASSING = PASSING_CHECK_CONCLUSIONS | PASSING_STATUS_STATES

# Finding codes.
VERDICT_MISSING = "VERDICT_MISSING"
VERDICT_EARLIER_HEAD = "VERDICT_EARLIER_HEAD"
VERDICT_NOT_AT_LIVE_HEAD = "VERDICT_NOT_AT_LIVE_HEAD"
REQUIRED_CI_LINE = "REQUIRED_CI_LINE"
LIVE_CHECKS_NOT_GREEN = "LIVE_CHECKS_NOT_GREEN"
LIVE_CHECKS_UNREADABLE = "LIVE_CHECKS_UNREADABLE"
VERIFY_REFUSED = "VERIFY_REFUSED"
POLICY_UNREADABLE = "POLICY_UNREADABLE"

_REQUIRED_CI_REASONS = frozenset(
    {
        audit_verdict.REQUIRED_CI_MALFORMED,
        audit_verdict.REQUIRED_CI_MISSING,
        audit_verdict.REQUIRED_CI_SHA_MISMATCH,
        audit_verdict.REQUIRED_CI_NOT_GREEN,
    }
)


class PolicyUnreadable(RuntimeError):
    """The policy file cannot be read as ``l9.merge-policy.v1``."""


def policy_file() -> Path:
    override = os.environ.get(POLICY_FILE_ENV, "").strip()
    return Path(override).expanduser() if override else POLICY_FILE


def load_policy(path: Path | None = None) -> dict[str, Any]:
    """``{"default": mode, "repos": {repo lowercased: mode}}`` from the policy file.

    Raises PolicyUnreadable on any read, parse or shape error.
    """
    path = path or policy_file()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PolicyUnreadable(f"{path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise PolicyUnreadable(f"{path}: not a JSON object")
    extra = sorted(set(payload) - {"$schema", "schema", "default", "repos"})
    if extra:
        raise PolicyUnreadable(f"{path}: unknown keys {extra}")
    if payload.get("schema") != SCHEMA:
        raise PolicyUnreadable(f"{path}: schema is not {SCHEMA}")
    default = payload.get("default")
    if default not in MODES:
        raise PolicyUnreadable(f"{path}: default {default!r} is not one of {list(MODES)}")
    repos = payload.get("repos")
    if not isinstance(repos, dict):
        raise PolicyUnreadable(f"{path}: repos is not an object")
    found: dict[str, str] = {}
    for repo, mode in repos.items():
        if not isinstance(repo, str) or not _REPO.match(repo):
            raise PolicyUnreadable(f"{path}: {repo!r} is not owner/name")
        if mode not in MODES:
            raise PolicyUnreadable(f"{path}: {repo} mode {mode!r} is not one of {list(MODES)}")
        key = repo.lower()
        if key in found:
            raise PolicyUnreadable(f"{path}: {repo} is listed twice")
        found[key] = mode
    return {"default": default, "repos": found}


def mode_for(repo: str, path: Path | None = None) -> tuple[str, str | None]:
    """(mode, note) for ``repo``. An unreadable policy is ``report`` with the reason as the note."""
    try:
        policy = load_policy(path)
    except PolicyUnreadable as exc:
        return "report", f"merge policy unreadable ({exc}); evaluating in report mode"
    return policy["repos"].get(repo.lower(), policy["default"]), None


class ChecksClient(Protocol):
    """The reads the live required-check half needs. Any exception counts as unreadable."""

    def required_contexts(self, repo: str, pr: int) -> Sequence[str]:
        """Required status contexts on the PR's base branch (rulesets and classic protection)."""
        ...

    def context_states(self, repo: str, sha: str) -> Mapping[str, str]:
        """Latest state per context at ``sha`` (check-run conclusion or commit-status state)."""
        ...


@dataclass(frozen=True)
class Finding:
    """One reason the precondition is not met."""

    code: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "detail": self.detail}


@dataclass(frozen=True)
class Precondition:
    """What the tool found for one PR at its live head."""

    repo: str
    pr: int
    head_sha: str
    findings: tuple[Finding, ...] = field(default=())
    verdict_comment: int | None = None
    live_passed: int | None = None
    live_total: int | None = None

    @property
    def met(self) -> bool:
        return not self.findings

    def to_dict(self) -> dict[str, Any]:
        return {
            "repo": self.repo,
            "pr": self.pr,
            "head_sha": self.head_sha,
            "met": self.met,
            "findings": [finding.to_dict() for finding in self.findings],
            "verdict_comment": self.verdict_comment,
            "live_required_checks": (
                None
                if self.live_total is None
                else {"passed": self.live_passed, "total": self.live_total}
            ),
        }


def _live_checks(
    repo: str, pr: int, head_sha: str, checks: ChecksClient
) -> tuple[tuple[int, int] | None, list[Finding]]:
    try:
        contexts = list(dict.fromkeys(str(c) for c in checks.required_contexts(repo, pr)))
        states = dict(checks.context_states(repo, head_sha))
    except Exception as exc:  # noqa: BLE001 - any read failure is unreadable, never a pass
        return None, [Finding(LIVE_CHECKS_UNREADABLE, f"required checks at {head_sha}: {exc}")]
    failing = [
        f"{context}: {states.get(context, 'absent')}"
        for context in contexts
        if states.get(context) not in PASSING
    ]
    passed = len(contexts) - len(failing)
    findings: list[Finding] = []
    if not contexts:
        findings.append(
            Finding(LIVE_CHECKS_NOT_GREEN, f"no required checks are declared for {repo}#{pr}")
        )
    elif failing:
        findings.append(
            Finding(
                LIVE_CHECKS_NOT_GREEN,
                f"{passed}/{len(contexts)} required checks pass at {head_sha}; "
                + "; ".join(failing),
            )
        )
    return (passed, len(contexts)), findings


def _earlier_heads(
    repo: str, pr: int, head_sha: str, client: audit_verdict.VerdictClient
) -> list[audit_verdict.VerdictRecord]:
    try:
        comments: Iterable[Mapping[str, Any]] = list(client.issue_comments(repo, pr))
    except Exception:  # noqa: BLE001 - the VERDICT_MISSING finding already stands
        return []
    found = []
    for comment in comments:
        if not audit_verdict.is_verdict_comment(comment):
            continue
        parsed = audit_verdict.parse_comment(comment)
        if isinstance(parsed, audit_verdict.Refusal):
            continue
        if parsed.repo.lower() == repo.lower() and parsed.pr == pr and parsed.head_sha != head_sha:
            found.append(parsed)
    return found


def _verdict_findings(refusal: audit_verdict.Refusal, earlier: list[Any], head: str) -> Finding:
    if refusal.reason == audit_verdict.VERDICT_MISSING and earlier:
        latest = earlier[-1]
        return Finding(
            VERDICT_EARLIER_HEAD,
            f"the {latest.verdict} verdict (comment {latest.comment_id}) is at "
            f"{latest.head_sha}, not the live head {head}: re-post the PASS at the live head",
        )
    if refusal.reason == audit_verdict.VERDICT_MISSING:
        return Finding(VERDICT_MISSING, refusal.detail)
    if refusal.reason == audit_verdict.HEAD_NOT_LIVE:
        return Finding(VERDICT_NOT_AT_LIVE_HEAD, refusal.detail)
    if refusal.reason in _REQUIRED_CI_REASONS:
        return Finding(REQUIRED_CI_LINE, f"{refusal.reason}: {refusal.detail}")
    return Finding(VERIFY_REFUSED, f"{refusal.reason}: {refusal.detail}")


def evaluate(
    repo: str,
    pr: int,
    head_sha: str,
    *,
    verdict_client: audit_verdict.VerdictClient,
    checks_client: ChecksClient,
) -> Precondition:
    """Evaluate both halves of the precondition for ``repo#pr`` at its live head ``head_sha``."""
    live, findings = _live_checks(repo, pr, head_sha, checks_client)
    result = audit_verdict.verify(repo, pr, head_sha, verdict_client)
    comment: int | None = None
    if isinstance(result, audit_verdict.Refusal):
        earlier = (
            _earlier_heads(repo, pr, head_sha, verdict_client)
            if result.reason == audit_verdict.VERDICT_MISSING
            else []
        )
        findings.insert(0, _verdict_findings(result, earlier, head_sha))
    else:
        comment = result.comment_id
        stated = result.required_ci
        if stated is not None and live is not None and (stated.passed, stated.total) != live:
            findings.insert(
                0,
                Finding(
                    REQUIRED_CI_LINE,
                    f"the verdict states required CI {stated.passed}/{stated.total} at "
                    f"{stated.sha}; the tool reads {live[0]}/{live[1]} at {head_sha}",
                ),
            )
    return Precondition(
        repo=repo,
        pr=pr,
        head_sha=head_sha,
        findings=tuple(findings),
        verdict_comment=comment,
        live_passed=None if live is None else live[0],
        live_total=None if live is None else live[1],
    )


def report_lines(precondition: Precondition, mode: str, note: str | None = None) -> list[str]:
    """Human lines for a report or enforce evaluation (printed to stderr by the caller)."""
    target = f"{precondition.repo}#{precondition.pr}@{precondition.head_sha}"
    lines = [f"MERGE-PRECONDITION ({mode}): {note}"] if note else []
    if precondition.met:
        lines.append(
            f"MERGE-PRECONDITION ({mode}): {target} met (verdict comment "
            f"{precondition.verdict_comment}, required checks "
            f"{precondition.live_passed}/{precondition.live_total})"
        )
        return lines
    verb = "would refuse" if mode == "report" else "refuses"
    for finding in precondition.findings:
        lines.append(
            f"MERGE-PRECONDITION ({mode}): {verb} {target}: {finding.code}: {finding.detail}"
        )
    if mode == "report":
        lines.append(f"MERGE-PRECONDITION (report): {target} merges as before (report mode)")
    return lines


__all__ = [
    "MODES",
    "POLICY_FILE",
    "POLICY_FILE_ENV",
    "SCHEMA",
    "ChecksClient",
    "Finding",
    "PolicyUnreadable",
    "Precondition",
    "evaluate",
    "load_policy",
    "mode_for",
    "policy_file",
    "report_lines",
]
