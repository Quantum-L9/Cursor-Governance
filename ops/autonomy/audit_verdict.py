#!/usr/bin/env python3
"""Audit verdict record: one auditor verdict bound to one pull request head (lane G20).

An auditor posts its verdict as a PR issue comment whose first line is::

    AUDIT PASS|FAIL <owner>/<repo>#<n>@<40-hex sha>

and whose body declares, on lines of their own::

    Auditor: <session id or agent id>                  (required)
    Member: [<owner>/<repo>]#<n>@<40-hex sha>          (train verdicts; repeatable)
    Members: #<n>@<sha>, <owner>/<repo>#<n>@<sha>      (the same, comma-separated)
    Required CI at <40-hex sha>: <n>/<m> success       (required on a PASS)
    Lane spec: <owner>/<repo>:<path>@<40-hex commit>   (required; G27, published on origin)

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

import json
import re
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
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
LANE_SPEC_MALFORMED = "LANE_SPEC_MALFORMED"
LANE_SPEC_MISSING = "LANE_SPEC_MISSING"
LANE_SPEC_UNPUBLISHED = "LANE_SPEC_UNPUBLISHED"
VERDICT_FAIL = "VERDICT_FAIL"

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
_ISSUE_URL = re.compile(rf"/repos/(?P<repo>{_REPO})/issues/(?P<pr>{_PR})/?$")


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

    @property
    def green(self) -> bool:
        return self.total > 0 and self.passed == self.total

    def to_dict(self) -> dict[str, Any]:
        return {"sha": self.sha, "passed": self.passed, "total": self.total}


@dataclass(frozen=True)
class LaneSpec:
    """The lane spec a verdict was audited against: ``repo:path@commit`` (G27)."""

    repo: str
    path: str
    commit: str

    def to_dict(self) -> dict[str, str]:
        return {"repo": self.repo, "path": self.path, "commit": self.commit}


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
        }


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
            f"{value[:120]!r} is not '<owner>/<repo>:<path>@<40-hex commit>'",
        )
    return LaneSpec(*parsed)


def _required_ci(body: str) -> RequiredCi | Refusal | None:
    lines = [line for line in body.splitlines() if _REQUIRED_CI_LEAD.match(line)]
    if not lines:
        return None
    if len(lines) > 1:
        return Refusal(REQUIRED_CI_MALFORMED, "more than one 'Required CI' line")
    match = _REQUIRED_CI.match(lines[0])
    if not match:
        return Refusal(
            REQUIRED_CI_MALFORMED,
            f"{lines[0].strip()[:120]!r} is not 'Required CI at <40-hex sha>: <n>/<m> success'",
        )
    passed, total = int(match.group("passed")), int(match.group("total"))
    if passed > total:
        return Refusal(REQUIRED_CI_MALFORMED, f"{passed}/{total}: more successes than checks")
    return RequiredCi(match.group("sha"), passed, total)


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


def verify(
    repo: str,
    pr: int,
    head_sha: str,
    client: VerdictClient,
    *,
    require_pass: bool = True,
    origin: campaign_pack.OriginClient | None = None,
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
        if not ci.green:
            return Refusal(
                REQUIRED_CI_NOT_GREEN,
                f"the PASS at {head_sha} states required CI {ci.passed}/{ci.total} success",
            )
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


__all__ = [
    "SCHEMA",
    "SCHEMA_PATH",
    "GhRestClient",
    "Member",
    "Refusal",
    "VerdictClient",
    "VerdictRecord",
    "is_verdict_comment",
    "parse_comment",
    "validate_record",
    "verify",
]
