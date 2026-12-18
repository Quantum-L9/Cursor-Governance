"""G20: audit verdict record (parser and schema only; no merge-path wiring).

Every fixture below is synthesised: repositories, shas, ids, sessions and timestamps are made up
for these tests and are not copied from real comments or logs.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import audit_verdict as av  # noqa: E402

GH = "acme/widgets"
PR = 7
HEAD = "a" * 40
OLD = "b" * 40
OTHER = "c" * 40
AUDITOR = "session_auditorEXAMPLE01"
# G27: every verdict cites its lane spec, published on origin at a commit (fixture updated for
# G27, spec reference now required). FakeClient below answers as that origin.
LANE_SPEC_PATH = "docs/lanes/EXAMPLE.md"
LANE_SPEC_SHA = "f" * 40
LANE_SPEC_LINE = f"Lane spec: {GH}:{LANE_SPEC_PATH}@{LANE_SPEC_SHA}"


def _comment(
    body: str,
    *,
    cid: int = 101,
    at: str = "2030-01-01T00:00:00Z",
    issue: tuple[str, int] = (GH, PR),
) -> dict[str, Any]:
    return {
        "id": cid,
        "created_at": at,
        "issue_url": f"https://api.github.com/repos/{issue[0]}/issues/{issue[1]}",
        "body": body,
    }


def _verdict(
    verdict: str = "PASS",
    sha: str = HEAD,
    *,
    repo: str = GH,
    pr: int = PR,
    extra: str = "",
    ci: str | None = "",
) -> str:
    """A verdict body. ``ci=""`` states required CI 6/6 green at ``sha``; ``None`` omits it."""
    ci_line = f"Required CI at {sha}: 6/6 success\n" if ci == "" else (f"{ci}\n" if ci else "")
    return (
        f"AUDIT {verdict} {repo}#{pr}@{sha}\n\nAuditor: {AUDITOR}\n{LANE_SPEC_LINE}\n"
        f"{ci_line}{extra}"
    )


class FakeClient:
    def __init__(
        self,
        head: str = HEAD,
        comments: Sequence[Mapping[str, Any]] = (),
        *,
        head_error: Exception | None = None,
        comments_error: Exception | None = None,
    ) -> None:
        self.head = head
        self.comments = list(comments)
        self.head_error = head_error
        self.comments_error = comments_error

    def pull_head(self, repo: str, pr: int) -> str:
        if self.head_error:
            raise self.head_error
        return self.head

    def issue_comments(self, repo: str, pr: int) -> list[Mapping[str, Any]]:
        if self.comments_error:
            raise self.comments_error
        return self.comments

    # G27: the fixture origin holds the fixture lane spec (fixture updated for G27).
    def has_commit(self, repo: str, sha: str) -> bool:
        return repo == GH and sha == LANE_SPEC_SHA

    def has_path(self, repo: str, path: str, sha: str) -> bool:
        return self.has_commit(repo, sha) and path == LANE_SPEC_PATH


# --- verified skill evidence for accepted PASS fixtures (CTO REMEDIATE 1920) -------------------
# Operator ruling: a PASS is accepted only with verified l9-pr-audit skill evidence. A genuine
# bundle cannot conclude NO_FINDINGS until the Bind coordinate F-AUD-DCB is admitted (#1911), so a
# PASS fixture whose subject is not evidence appends ACCEPT, which cites a marked synthetic
# NO_FINDINGS document. Only that marked document skips the skill's re-derivation; presence,
# digest, subject and outcome are still checked, and the skill-evidence tests at the end of this
# file use real bundles and the real swarm_audit.verify. Removal trigger: F-AUD-DCB admitted.
SYNTHETIC_MARK = "l9-test-synthetic-no-findings"
SYNTHETIC_COMMIT = "9" * 40
SYNTHETIC_DIGEST = "8" * 64
SYNTHETIC_PATH = f"evidence/pr-{PR}/{HEAD}/swarm-audit.json"
ACCEPT = f"Audit evidence: {GH}:{SYNTHETIC_PATH}@{SYNTHETIC_COMMIT} sha256:{SYNTHETIC_DIGEST}\n"
_SYNTHETIC_DOC = json.dumps(
    {
        "fixture": SYNTHETIC_MARK,
        "repository": GH,
        "pr_number": PR,
        "head_sha": HEAD,
        "evidence_binding": {"files": {}, "digest": SYNTHETIC_DIGEST},
        "conclusion": {"outcome": "NO_FINDINGS", "findings": [], "blockers": []},
    }
).encode()


class _SyntheticOrigin:
    def __init__(self, fallback: Any) -> None:
        self.fallback = fallback

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        if sha == SYNTHETIC_COMMIT and path == SYNTHETIC_PATH:
            return _SYNTHETIC_DOC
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


def _refused(result: object, reason: str) -> None:
    assert isinstance(result, av.Refusal), result
    assert result.reason == reason, result


# --- parse_comment -----------------------------------------------------------------------


def test_a_pass_line_parses_into_a_schema_valid_record() -> None:
    record = av.parse_comment(_comment(_verdict()))
    assert isinstance(record, av.VerdictRecord), record
    assert record.to_dict() == {
        "schema": "l9.audit-verdict/v1",
        "repo": GH,
        "pr": PR,
        "head_sha": HEAD,
        "verdict": "PASS",
        "auditor": AUDITOR,
        "comment_id": 101,
        "issued_at": "2030-01-01T00:00:00Z",
        "members": [],
        "required_ci": {"sha": HEAD, "passed": 6, "total": 6},
        # G27: the record carries the cited lane spec.
        "lane_spec": {"repo": GH, "path": LANE_SPEC_PATH, "commit": LANE_SPEC_SHA},
    }
    av.validate_record(record.to_dict())


def test_a_fail_line_parses_too() -> None:
    record = av.parse_comment(_comment(_verdict("FAIL")))
    assert isinstance(record, av.VerdictRecord) and record.verdict == "FAIL"
    assert not record.passed


@pytest.mark.parametrize(
    "first_line",
    [
        "AUDIT OK acme/widgets#7@" + HEAD,
        "audit pass acme/widgets#7@" + HEAD,
        "AUDIT PASS acme/widgets#7",
        "AUDIT PASS acme/widgets@" + HEAD,
        "AUDIT PASS #7@" + HEAD,
        "AUDIT PASS acme/widgets#0@" + HEAD,
        "AUDIT PASS acme/widgets#7@" + HEAD + " trailing words",
        "The auditor says AUDIT PASS acme/widgets#7@" + HEAD,
        "",
    ],
)
def test_a_malformed_verdict_line_is_refused(first_line: str) -> None:
    body = f"{first_line}\nAuditor: {AUDITOR}\n"
    _refused(av.parse_comment(_comment(body)), "VERDICT_LINE_MALFORMED")


def test_the_verdict_line_must_be_the_first_line() -> None:
    body = "Audit notes follow.\n" + _verdict()
    _refused(av.parse_comment(_comment(body)), "VERDICT_LINE_MALFORMED")


@pytest.mark.parametrize("sha", ["a" * 7, "a" * 39, "a" * 41, "A" * 40, "g" * 40])
def test_a_sha_that_is_not_40_lowercase_hex_is_refused(sha: str) -> None:
    _refused(av.parse_comment(_comment(_verdict(sha=sha))), "HEAD_SHA_NOT_FULL")


@pytest.mark.parametrize(
    ("line_repo", "line_pr"),
    [("acme/gadgets", PR), (GH, PR + 1)],
    ids=["other-repo", "other-pr"],
)
def test_a_line_naming_another_issue_is_refused(line_repo: str, line_pr: int) -> None:
    body = _verdict(repo=line_repo, pr=line_pr)
    _refused(av.parse_comment(_comment(body)), "ISSUE_MISMATCH")


def test_repo_names_compare_case_insensitively() -> None:
    record = av.parse_comment(_comment(_verdict(repo="Acme/Widgets")))
    assert isinstance(record, av.VerdictRecord), record


def test_a_comment_without_an_issue_url_is_refused() -> None:
    comment = _comment(_verdict())
    del comment["issue_url"]
    _refused(av.parse_comment(comment), "ISSUE_MISMATCH")


@pytest.mark.parametrize("auditor_line", ["", "Auditor:", "Auditor: (the pool auditor)"])
def test_a_verdict_without_a_declared_auditor_is_refused(auditor_line: str) -> None:
    body = f"AUDIT PASS {GH}#{PR}@{HEAD}\n{auditor_line}\n"
    _refused(av.parse_comment(_comment(body)), "AUDITOR_MISSING")


def test_the_auditor_is_the_declared_line_not_the_github_author() -> None:
    comment = _comment(_verdict())
    comment["user"] = {"login": "operator-account"}
    record = av.parse_comment(comment)
    assert isinstance(record, av.VerdictRecord) and record.auditor == AUDITOR


def test_a_train_verdict_carries_its_members() -> None:
    extra = f"Member: #11@{OLD}\nMembers: acme/gadgets#12@{OTHER}, #13@{HEAD}\n"
    record = av.parse_comment(_comment(_verdict(extra=extra)))
    assert isinstance(record, av.VerdictRecord), record
    assert [m.to_dict() for m in record.members] == [
        {"repo": GH, "pr": 11, "head_sha": OLD},
        {"repo": "acme/gadgets", "pr": 12, "head_sha": OTHER},
        {"repo": GH, "pr": 13, "head_sha": HEAD},
    ]
    av.validate_record(record.to_dict())


@pytest.mark.parametrize("member", ["#11", "#11@abc1234", "11@" + OLD, "#11@" + OLD.upper(), ""])
def test_a_malformed_member_is_refused(member: str) -> None:
    body = _verdict(extra=f"Member: {member}\n")
    _refused(av.parse_comment(_comment(body)), "MEMBER_MALFORMED")


def test_a_comment_without_id_or_timestamp_is_refused() -> None:
    no_id = _comment(_verdict())
    no_id["id"] = None
    _refused(av.parse_comment(no_id), "COMMENT_MALFORMED")
    no_time = _comment(_verdict())
    no_time["created_at"] = ""
    _refused(av.parse_comment(no_time), "COMMENT_MALFORMED")


def test_the_schema_rejects_a_short_sha_and_unknown_fields() -> None:
    record = av.parse_comment(_comment(_verdict()))
    assert isinstance(record, av.VerdictRecord)
    document = record.to_dict()
    with pytest.raises(jsonschema.ValidationError):
        av.validate_record({**document, "head_sha": "a" * 7})
    with pytest.raises(jsonschema.ValidationError):
        av.validate_record({**document, "approved": True})
    with pytest.raises(jsonschema.ValidationError):
        av.validate_record({**document, "verdict": "MAYBE"})


def test_the_schema_file_is_the_declared_one() -> None:
    schema = json.loads(av.SCHEMA_PATH.read_text(encoding="utf-8"))
    assert schema["title"] == av.SCHEMA
    jsonschema.Draft202012Validator.check_schema(schema)


# --- verify --------------------------------------------------------------------------------


def test_a_pass_at_the_live_head_verifies() -> None:
    client = FakeClient(
        comments=[_comment("plain review chatter"), _comment(_verdict(extra=ACCEPT), cid=102)]
    )
    record = av.verify(GH, PR, HEAD, client)
    assert isinstance(record, av.VerdictRecord) and record.comment_id == 102


def test_a_head_that_moved_is_refused() -> None:
    client = FakeClient(head=OTHER, comments=[_comment(_verdict())])
    _refused(av.verify(GH, PR, HEAD, client), "HEAD_NOT_LIVE")


def test_a_requested_sha_that_is_not_full_is_refused_before_any_read() -> None:
    client = FakeClient(head_error=AssertionError("must not be read"))
    _refused(av.verify(GH, PR, "a" * 12, client), "HEAD_SHA_NOT_FULL")


def test_a_verdict_for_an_older_head_does_not_count() -> None:
    client = FakeClient(comments=[_comment(_verdict(sha=OLD))])
    _refused(av.verify(GH, PR, HEAD, client), "VERDICT_MISSING")


def test_no_verdict_is_refused() -> None:
    _refused(av.verify(GH, PR, HEAD, FakeClient()), "VERDICT_MISSING")


def test_a_malformed_verdict_never_counts() -> None:
    comments = [_comment(f"AUDIT PASS {GH}#{PR}@{HEAD}\n")]  # no Auditor line
    result = av.verify(GH, PR, HEAD, FakeClient(comments=comments))
    _refused(result, "VERDICT_MISSING")
    assert "1 malformed" in result.detail


def test_a_later_contradicting_verdict_at_the_same_head_is_refused() -> None:
    comments = [
        _comment(_verdict("PASS"), cid=101, at="2030-01-01T00:00:00Z"),
        _comment(_verdict("FAIL"), cid=102, at="2030-01-01T01:00:00Z"),
    ]
    _refused(av.verify(GH, PR, HEAD, FakeClient(comments=comments)), "VERDICT_CONTRADICTED")


def test_a_fail_at_an_old_head_then_a_pass_at_the_new_head_verifies() -> None:
    comments = [
        _comment(_verdict("FAIL", OLD), cid=101, at="2030-01-01T00:00:00Z"),
        _comment(_verdict("PASS", HEAD, extra=ACCEPT), cid=102, at="2030-01-01T01:00:00Z"),
    ]
    record = av.verify(GH, PR, HEAD, FakeClient(comments=comments))
    assert isinstance(record, av.VerdictRecord) and record.passed


def test_a_repeated_agreeing_verdict_returns_the_latest() -> None:
    comments = [
        _comment(_verdict(extra=ACCEPT), cid=102, at="2030-01-01T01:00:00Z"),
        _comment(_verdict(extra=ACCEPT), cid=101, at="2030-01-01T00:00:00Z"),
    ]
    record = av.verify(GH, PR, HEAD, FakeClient(comments=comments))
    assert isinstance(record, av.VerdictRecord) and record.comment_id == 102


def test_a_fail_at_the_head_is_refused_unless_asked_for() -> None:
    client = FakeClient(comments=[_comment(_verdict("FAIL"))])
    _refused(av.verify(GH, PR, HEAD, client), "VERDICT_FAIL")
    record = av.verify(GH, PR, HEAD, client, require_pass=False)
    assert isinstance(record, av.VerdictRecord) and record.verdict == "FAIL"


def test_a_verdict_posted_on_another_pr_does_not_count_here() -> None:
    misfiled = _comment(_verdict(), issue=(GH, PR + 1))
    _refused(av.verify(GH, PR, HEAD, FakeClient(comments=[misfiled])), "VERDICT_MISSING")


@pytest.mark.parametrize(
    ("client", "reason"),
    [
        (FakeClient(head_error=RuntimeError("HTTP 502")), "HEAD_UNREADABLE"),
        (FakeClient(comments_error=RuntimeError("HTTP 403")), "COMMENTS_UNREADABLE"),
    ],
    ids=["head", "comments"],
)
def test_a_client_failure_is_a_refusal_never_a_record(client: FakeClient, reason: str) -> None:
    _refused(av.verify(GH, PR, HEAD, client), reason)


def test_a_train_verdict_verifies_with_its_members() -> None:
    extra = f"Members: #11@{OLD}, #12@{OTHER}\n{ACCEPT}"
    client = FakeClient(comments=[_comment(_verdict(extra=extra))])
    record = av.verify(GH, PR, HEAD, client)
    assert isinstance(record, av.VerdictRecord)
    assert [(m.pr, m.head_sha) for m in record.members] == [(11, OLD), (12, OTHER)]


# --- the default REST client ---------------------------------------------------------------


def test_the_rest_client_pages_explicitly_and_reads_the_head() -> None:
    calls: list[list[str]] = []
    first = [_comment(_verdict(), cid=i) for i in range(1, 3)]
    second = [_comment(_verdict(), cid=3)]

    def run(args: list[str]) -> str:
        calls.append(args)
        path = args[1]
        if path == f"repos/{GH}/pulls/{PR}":
            return json.dumps({"head": {"sha": HEAD}})
        if path.endswith("page=1"):
            return json.dumps(first)
        if path.endswith("page=2"):
            return json.dumps(second)
        raise AssertionError(path)

    client = av.GhRestClient(run=run, per_page=2)
    assert client.pull_head(GH, PR) == HEAD
    assert [c["id"] for c in client.issue_comments(GH, PR)] == [1, 2, 3]
    assert all(args[0] == "api" and "--paginate" not in args for args in calls)
    assert all("graphql" not in " ".join(args) for args in calls)


def test_the_rest_client_fails_closed_on_a_missing_head() -> None:
    client = av.GhRestClient(run=lambda args: json.dumps({"head": {}}))
    _refused(av.verify(GH, PR, HEAD, client), "HEAD_UNREADABLE")


class MovingHeadClient(FakeClient):
    """The head moves after the first read, as if a push landed while comments were read."""

    def __init__(self, heads: Sequence[str], comments: Sequence[Mapping[str, Any]]) -> None:
        super().__init__(head=heads[0], comments=comments)
        self.heads = list(heads)

    def pull_head(self, repo: str, pr: int) -> str:
        return self.heads.pop(0) if len(self.heads) > 1 else self.heads[0]


def test_a_head_that_moves_while_comments_are_read_is_refused() -> None:
    # Review 4768400492 on #1364: the live head is re-read after the comments.
    client = MovingHeadClient([HEAD, OTHER], [_comment(_verdict(extra=ACCEPT))])
    _refused(av.verify(GH, PR, HEAD, client), "HEAD_NOT_LIVE")


def test_a_head_reread_failure_is_a_refusal() -> None:
    class FailsSecondRead(FakeClient):
        reads = 0

        def pull_head(self, repo: str, pr: int) -> str:
            self.reads += 1
            if self.reads > 1:
                raise RuntimeError("HTTP 502")
            return HEAD

    client = FailsSecondRead(comments=[_comment(_verdict(extra=ACCEPT))])
    _refused(av.verify(GH, PR, HEAD, client), "HEAD_UNREADABLE")


def test_a_malformed_verdict_naming_the_head_beside_a_pass_is_refused() -> None:
    # Audit 591706cc: an unparseable verdict at the head is unknown, and unknown is never PASS.
    comments = [
        _comment(_verdict("PASS"), cid=101, at="2030-01-01T00:00:00Z"),
        _comment(f"AUDIT PASS {GH}#{PR}@{HEAD}\n", cid=102, at="2030-01-01T01:00:00Z"),
    ]
    result = av.verify(GH, PR, HEAD, FakeClient(comments=comments))
    _refused(result, "VERDICT_MALFORMED_AT_HEAD")
    assert "comment 102" in result.detail


# --- required CI at the verdict's head (master ruling 2026-12-02 11:14Z) -------------------


@pytest.mark.parametrize(
    ("ci", "reason"),
    [
        (None, "REQUIRED_CI_MISSING"),
        (f"Required CI at {OLD}: 6/6 success", "REQUIRED_CI_SHA_MISMATCH"),
        (f"Required CI at {HEAD}: 5/6 success", "REQUIRED_CI_NOT_GREEN"),
        # AUD-FRICTION F6: a base with no required checks is stated explicitly, never as
        # "0/0 success" (now REQUIRED_CI_MALFORMED at parse), and is still never green.
        (f"Required CI at {HEAD}: none declared (stack base)", "REQUIRED_CI_NONE_DECLARED"),
    ],
    ids=["missing", "other-sha", "one-red", "no-checks"],
)
def test_a_pass_without_green_required_ci_at_its_head_is_refused(
    ci: str | None, reason: str
) -> None:
    client = FakeClient(comments=[_comment(_verdict("PASS", ci=ci))])
    _refused(av.verify(GH, PR, HEAD, client), reason)


@pytest.mark.parametrize(
    "ci",
    [
        "Required CI at abc1234: 6/6 success",
        "Required CI: all green",
        f"Required CI at {HEAD}: 7/6 success",
        f"Required CI at {HEAD}: 6/6 success\nRequired CI at {HEAD}: 6/6 success",
    ],
    ids=["short-sha", "no-counts", "more-passed-than-total", "twice"],
)
def test_a_malformed_required_ci_line_is_refused(ci: str) -> None:
    _refused(av.parse_comment(_comment(_verdict("PASS", ci=ci))), "REQUIRED_CI_MALFORMED")


@pytest.mark.parametrize(
    "ci", [None, f"Required CI at {OLD}: 2/6 success", f"Required CI at {HEAD}: 0/6 success"]
)
def test_a_fail_may_carry_any_ci_state(ci: str | None) -> None:
    client = FakeClient(comments=[_comment(_verdict("FAIL", ci=ci))])
    record = av.verify(GH, PR, HEAD, client, require_pass=False)
    assert isinstance(record, av.VerdictRecord) and record.verdict == "FAIL"
    av.validate_record(record.to_dict())


def test_the_record_carries_the_required_ci() -> None:
    record = av.verify(GH, PR, HEAD, FakeClient(comments=[_comment(_verdict(extra=ACCEPT))]))
    assert isinstance(record, av.VerdictRecord)
    assert record.to_dict()["required_ci"] == {"sha": HEAD, "passed": 6, "total": 6}
    assert record.required_ci is not None and record.required_ci.green


def test_a_record_without_required_ci_validates_as_null() -> None:
    record = av.parse_comment(_comment(_verdict("FAIL", ci=None)))
    assert isinstance(record, av.VerdictRecord) and record.to_dict()["required_ci"] is None
    av.validate_record(record.to_dict())


# --- re-audit e4f595ca: the structural head rule ----------------------------------------


def test_a_lower_case_audit_prefix_carrying_the_head_is_never_dropped() -> None:
    comments = [
        _comment(_verdict("PASS"), cid=101, at="2030-01-01T00:00:00Z"),
        _comment(f"audit FAIL {GH}#{PR}@{HEAD}\n", cid=102, at="2030-01-01T01:00:00Z"),
    ]
    _refused(av.verify(GH, PR, HEAD, FakeClient(comments=comments)), "VERDICT_MALFORMED_AT_HEAD")


# --- skill evidence (lane AUD-SUCC-VERDICT, AUD:379-386) --------------------------------------
# Bundles are produced by the l9-pr-audit skill itself (#1911): swarm_audit.py run, then conclude.
# A docs-only snapshot leaves two owed items: probe:merged_tree (no frozen PR set) and
# probe:law_conformance (no --law-file; a docs change can still break written law). The judgment
# of merged_tree makes the outcome FINDINGS on demand, law_conformance is always judged PASS, and
# an unjudged bundle is UNRESOLVED. The Bind step is pending
# F-AUD-DCB, so no genuine bundle is NO_FINDINGS.

SWARM = REPO / "skills" / "l9-pr-audit" / "scripts" / "swarm_audit.py"
EVIDENCE_SHA = "e" * 40
EVIDENCE_DIR = "audit/pr-7"
EVIDENCE_PATH = f"{EVIDENCE_DIR}/swarm-audit.json"
VERIFICATION_PR = 8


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


LAW_PASS = {
    "item": "probe:law_conformance",
    "disposition": "PASS",
    "rationale": "the auditor read the repository law; no rule governs docs/guide.md",
    "evidence": ["AGENTS.md read against docs/guide.md"],
}


def _bundle(tmp: Path, *, judgment: str | None, pr: int = PR, head: str = HEAD) -> Path:
    """A real swarm-auditor bundle for ``GH#pr@head``; ``judgment`` FINDING/PASS or None."""
    snapshot = {
        "repository": GH,
        "pr_number": pr,
        "base_sha": OTHER,
        "head_sha": head,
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
    snap = tmp / f"snapshot-{pr}.json"
    snap.write_text(json.dumps(snapshot))
    run = tmp / f"run-{pr}"
    _swarm("run", "--snapshot", snap, "--out", run)
    if judgment is None:
        return run
    entry: dict[str, Any] = {
        "item": "probe:merged_tree",
        "disposition": judgment,
        "rationale": "auditor judged the merged tree",
        "evidence": ["frozen PR set read by the auditor"],
    }
    if judgment == "FINDING":
        entry["requirement"] = {"statement": "the merged tree must pass", "authority": "law-1"}
    decided = tmp / f"judgment-{pr}.json"
    decided.write_text(
        json.dumps(
            {
                "schema": "l9.pr-audit.swarm-judgment/v1",
                "repository": GH,
                "pr_number": pr,
                "head_sha": head,
                "dispositions": [entry, LAW_PASS],
            }
        )
    )
    out = tmp / f"judged-{pr}"
    _swarm("conclude", "--bundle", run, "--judgment", decided, "--out", out)
    return out


class FakeEvidence:
    """An origin that holds one bundle's files under ``EVIDENCE_DIR`` at ``EVIDENCE_SHA``."""

    def __init__(self, bundle: Path | None = None, *, error: Exception | None = None) -> None:
        self.files: dict[str, bytes] = {}
        if bundle is not None:
            for path in bundle.rglob("*"):
                if path.is_file():
                    rel = path.relative_to(bundle).as_posix()
                    self.files[f"{EVIDENCE_DIR}/{rel}"] = path.read_bytes()
        self.error = error

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        if self.error:
            raise self.error
        if repo != GH or sha != EVIDENCE_SHA:
            return None
        return self.files.get(path)


def _digest(bundle: Path) -> str:
    return json.loads((bundle / "swarm-audit.json").read_text())["evidence_binding"]["digest"]


def _evidence_lines(digest: str, path: str = EVIDENCE_PATH) -> str:
    return (
        f"Verification PR: {GH}#{VERIFICATION_PR}\n"
        f"Audit evidence: {GH}:{path}@{EVIDENCE_SHA} sha256:{digest}\n"
    )


def _verify_with(bundle: Path | None, body: str, reader: FakeEvidence | None = None, **kw: Any):
    return av.verify(
        GH,
        PR,
        HEAD,
        FakeClient(comments=[_comment(body)]),
        evidence_reader=reader or FakeEvidence(bundle),
        **kw,
    )


def test_verification_pr_and_audit_evidence_lines_parse_into_the_record() -> None:
    digest = "d" * 64
    record = av.parse_comment(_comment(_verdict("FAIL", extra=_evidence_lines(digest))))
    assert isinstance(record, av.VerdictRecord), record
    data = record.to_dict()
    assert data["verification_pr"] == {"repo": GH, "pr": VERIFICATION_PR}
    assert data["audit_evidence"] == {
        "repo": GH,
        "path": EVIDENCE_PATH,
        "commit": EVIDENCE_SHA,
        "digest": digest,
    }
    av.validate_record(data)
    assert data["schema"] == "l9.audit-verdict/v1"


@pytest.mark.parametrize(
    ("extra", "reason"),
    [
        (f"Verification PR: {GH}#{PR}\n", "VERIFICATION_PR_MALFORMED"),
        ("Verification PR: #8\n", "VERIFICATION_PR_MALFORMED"),
        (
            f"Verification PR: {GH}#8\nVerification PR: {GH}#9\n",
            "VERIFICATION_PR_MALFORMED",
        ),
        (
            f"Audit evidence: {GH}:{EVIDENCE_DIR}/audit.json@{EVIDENCE_SHA} sha256:{'d' * 64}\n",
            "AUDIT_EVIDENCE_MALFORMED",
        ),
        (
            f"Audit evidence: {GH}:{EVIDENCE_PATH}@{EVIDENCE_SHA} sha256:{'d' * 12}\n",
            "AUDIT_EVIDENCE_MALFORMED",
        ),
        (
            f"Audit evidence: {GH}:{EVIDENCE_PATH}@eeee sha256:{'d' * 64}\n",
            "AUDIT_EVIDENCE_MALFORMED",
        ),
        (  # two Audit evidence lines
            f"Audit evidence: {GH}:{EVIDENCE_PATH}@{EVIDENCE_SHA} sha256:{'d' * 64}\n"
            f"Audit evidence: {GH}:{EVIDENCE_PATH}@{EVIDENCE_SHA} sha256:{'c' * 64}\n",
            "AUDIT_EVIDENCE_MALFORMED",
        ),
    ],
)
def test_malformed_verification_lines_are_refused_by_name(extra: str, reason: str) -> None:
    _refused(av.parse_comment(_comment(_verdict("FAIL", extra=extra))), reason)


def test_a_fail_resting_on_a_verified_finding_bundle_is_returned(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path, judgment="FINDING")
    result = _verify_with(
        bundle, _verdict("FAIL", extra=_evidence_lines(_digest(bundle))), require_pass=False
    )
    assert isinstance(result, av.VerdictRecord), result
    assert result.audit_evidence is not None
    assert result.audit_evidence.digest == _digest(bundle)


def test_a_fail_resting_on_an_unjudged_bundle_is_returned(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path, judgment=None)
    result = _verify_with(
        bundle, _verdict("FAIL", extra=_evidence_lines(_digest(bundle))), require_pass=False
    )
    assert isinstance(result, av.VerdictRecord), result


def test_a_pass_over_a_clean_bundle_stands_with_the_bind_pending(tmp_path: Path) -> None:
    """CIR-L10 criteria 2 and 3: a cited bundle is still re-verified by the real skill verifier;
    the pending F-AUD-DCB Bind alone no longer refuses the PASS, and stays reported by name."""
    bundle = _bundle(tmp_path, judgment="PASS")
    result = _verify_with(bundle, _verdict("PASS", extra=_evidence_lines(_digest(bundle))))
    assert isinstance(result, av.VerdictRecord), result
    assert av.evidence_class(result) == av.EVIDENCE_CLASS_BUNDLE
    assert av.pending_bindings() == ["bind:F-AUD-DCB"]


def test_a_pass_over_an_unjudged_bundle_is_still_unresolved(tmp_path: Path) -> None:
    """CIR-L10 criterion 3: real undispositioned work still blocks a PASS."""
    bundle = _bundle(tmp_path, judgment=None)
    result = _verify_with(bundle, _verdict("PASS", extra=_evidence_lines(_digest(bundle))))
    _refused(result, "AUDIT_EVIDENCE_UNRESOLVED")
    assert "bind:F-AUD-DCB" not in result.detail


def test_a_pass_over_a_pre_cir_l10_bind_only_bundle_stands(tmp_path: Path) -> None:
    """CIR-L10: a bundle concluded before this lane names the Bind as its only blocker; it still
    verifies and no longer refuses the PASS that cites it."""
    bundle = _bundle(tmp_path, judgment="PASS")
    path = bundle / "swarm-audit.json"
    doc = json.loads(path.read_text())
    doc["conclusion"] = {"outcome": "UNRESOLVED", "findings": [], "blockers": ["bind:F-AUD-DCB"]}
    doc["evidence_binding"] = av._swarm_module().bind_evidence(bundle, doc)
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
    result = _verify_with(bundle, _verdict("PASS", extra=_evidence_lines(_digest(bundle))))
    assert isinstance(result, av.VerdictRecord), result


def test_a_pass_over_a_findings_bundle_is_contradicted(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path, judgment="FINDING")
    result = _verify_with(bundle, _verdict("PASS", extra=_evidence_lines(_digest(bundle))))
    _refused(result, "AUDIT_EVIDENCE_CONTRADICTED")


def test_a_cited_digest_that_is_not_the_bundles_is_unverified(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path, judgment="FINDING")
    result = _verify_with(
        bundle, _verdict("FAIL", extra=_evidence_lines("0" * 64)), require_pass=False
    )
    _refused(result, "AUDIT_EVIDENCE_UNVERIFIED")


def test_a_tampered_bundle_file_is_unverified(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path, judgment="FINDING")
    reader = FakeEvidence(bundle)
    ledger = next(p for p in reader.files if p.startswith(f"{EVIDENCE_DIR}/ledgers/"))
    doc = json.loads(reader.files[ledger])
    doc["obligations"] = []
    reader.files[ledger] = (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode()
    result = _verify_with(
        bundle,
        _verdict("FAIL", extra=_evidence_lines(_digest(bundle))),
        reader=reader,
        require_pass=False,
    )
    _refused(result, "AUDIT_EVIDENCE_UNVERIFIED")


def test_a_hand_edited_conclusion_is_unverified(tmp_path: Path) -> None:
    """CIR-L10 criterion 2: a provided bundle that fails verification is evidence against."""
    bundle = _bundle(tmp_path, judgment=None)
    reader = FakeEvidence(bundle)
    doc = json.loads(reader.files[EVIDENCE_PATH])
    doc["conclusion"] = {"outcome": "NO_FINDINGS", "findings": [], "blockers": []}
    reader.files[EVIDENCE_PATH] = json.dumps(doc).encode()
    result = _verify_with(
        bundle, _verdict("PASS", extra=_evidence_lines(_digest(bundle))), reader=reader
    )
    _refused(result, "AUDIT_EVIDENCE_UNVERIFIED")


@pytest.mark.parametrize("missing", [EVIDENCE_PATH, "inputs/snapshot.json"])
def test_an_absent_bundle_file_is_unreadable(tmp_path: Path, missing: str) -> None:
    bundle = _bundle(tmp_path, judgment="FINDING")
    reader = FakeEvidence(bundle)
    reader.files.pop(missing if missing == EVIDENCE_PATH else f"{EVIDENCE_DIR}/{missing}")
    result = _verify_with(
        bundle,
        _verdict("FAIL", extra=_evidence_lines(_digest(bundle))),
        reader=reader,
        require_pass=False,
    )
    _refused(result, "AUDIT_EVIDENCE_UNREADABLE")


def test_an_unreadable_origin_is_unreadable_never_verified(tmp_path: Path) -> None:
    result = _verify_with(
        None,
        _verdict("FAIL", extra=_evidence_lines("d" * 64)),
        reader=FakeEvidence(error=RuntimeError("HTTP 502")),
        require_pass=False,
    )
    _refused(result, "AUDIT_EVIDENCE_UNREADABLE")


def test_a_bundle_for_another_pr_is_a_subject_mismatch(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path, judgment="FINDING", pr=PR + 1)
    result = _verify_with(
        bundle, _verdict("FAIL", extra=_evidence_lines(_digest(bundle))), require_pass=False
    )
    _refused(result, "AUDIT_EVIDENCE_SUBJECT_MISMATCH")


def test_a_bundle_for_another_head_is_a_subject_mismatch(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path, judgment="FINDING", head=OLD)
    result = _verify_with(
        bundle, _verdict("FAIL", extra=_evidence_lines(_digest(bundle))), require_pass=False
    )
    _refused(result, "AUDIT_EVIDENCE_SUBJECT_MISMATCH")


def test_a_fail_over_no_findings_is_contradicted(tmp_path: Path, monkeypatch) -> None:
    """NO_FINDINGS needs the Bind (F-AUD-DCB), so the skill verifier is stubbed to accept a
    bundle concluding it; the verdict-side rule is what is under test."""
    bundle = _bundle(tmp_path, judgment="PASS")
    reader = FakeEvidence(bundle)
    doc = json.loads(reader.files[EVIDENCE_PATH])
    doc["conclusion"] = {"outcome": "NO_FINDINGS", "findings": [], "blockers": []}
    reader.files[EVIDENCE_PATH] = json.dumps(doc).encode()

    class Accepting:
        @staticmethod
        def verify(_root: Path) -> list[str]:
            return []

    monkeypatch.setattr(av, "_swarm_audit", lambda: Accepting)
    result = _verify_with(
        bundle,
        _verdict("FAIL", extra=_evidence_lines(_digest(bundle))),
        reader=reader,
        require_pass=False,
    )
    _refused(result, "AUDIT_EVIDENCE_CONTRADICTED")
    passing = _verify_with(
        bundle, _verdict("PASS", extra=_evidence_lines(_digest(bundle))), reader=reader
    )
    assert isinstance(passing, av.VerdictRecord), passing


@pytest.mark.parametrize("bad", [".", "inputs/./snapshot.json", "inputs//x.json", "inputs"])
def test_a_bundle_binding_an_invalid_path_is_refused_not_raised(tmp_path: Path, bad: str) -> None:
    """Codex review on #1920: a directory or dot path in evidence_binding.files used to raise
    IsADirectoryError out of verify(); it must be a refusal."""
    bundle = _bundle(tmp_path, judgment="FINDING")
    reader = FakeEvidence(bundle)
    doc = json.loads(reader.files[EVIDENCE_PATH])
    doc["evidence_binding"]["files"][bad] = "0" * 64
    reader.files[EVIDENCE_PATH] = json.dumps(doc).encode()
    reader.files[f"{EVIDENCE_DIR}/{bad}"] = b"listing"
    result = _verify_with(
        bundle,
        _verdict("FAIL", extra=_evidence_lines(_digest(bundle))),
        reader=reader,
        require_pass=False,
    )
    _refused(result, "AUDIT_EVIDENCE_UNVERIFIED")


def test_a_pass_without_evidence_rests_on_auditor_judgment() -> None:
    """CIR-L10 criterion 1 (operator CIR-D1 A supersedes CTO REMEDIATE 1920): a well-formed PASS
    citing no bundle is accepted, classed as auditor judgment, never as verified."""
    result = av.verify(
        GH, PR, HEAD, FakeClient(comments=[_comment(_verdict())]), evidence_reader=FakeEvidence()
    )
    assert isinstance(result, av.VerdictRecord), result
    assert result.audit_evidence is None
    assert av.evidence_class(result) == "auditor-judgment (bundle not provided)"
    assert "verified" not in av.evidence_class(result)


def test_a_pass_without_evidence_keeps_exact_head_and_required_ci() -> None:
    """CIR-L10 criterion 5: dropping the bundle requirement drops nothing else. The verdict
    must still name the live head and state green required CI at it."""
    stale = av.verify(
        GH,
        PR,
        HEAD,
        FakeClient(head=OTHER, comments=[_comment(_verdict())]),
        evidence_reader=FakeEvidence(),
    )
    _refused(stale, "HEAD_NOT_LIVE")
    red = _verdict(ci=f"Required CI at {HEAD}: 5/6 success")
    refused = av.verify(
        GH, PR, HEAD, FakeClient(comments=[_comment(red)]), evidence_reader=FakeEvidence()
    )
    _refused(refused, "REQUIRED_CI_NOT_GREEN")


def test_citing_the_document_sha_instead_of_the_binding_digest_is_unverified(
    tmp_path: Path,
) -> None:
    """Skill branch (CTO REMEDIATE 1920): swarm-auditor-profile.md offered 'or the document's
    sha256' as an evidence reference. Only the binding digest is verified evidence."""
    bundle = _bundle(tmp_path, judgment="FINDING")
    document = json.loads((bundle / "swarm-audit.json").read_text())["evidence_binding"]["document"]
    result = _verify_with(
        bundle, _verdict("FAIL", extra=_evidence_lines(document)), require_pass=False
    )
    _refused(result, "AUDIT_EVIDENCE_UNVERIFIED")
    skill = (REPO / "skills/l9-pr-audit/SKILL.md").read_text()
    assert "**must** cite" in skill


def test_the_profile_offers_no_unverified_evidence_reference() -> None:
    """Skill branch 4, profile half (CTO REMEDIATE 1920): swarm-auditor-profile.md offered
    'or the document's sha256' as a verdict's evidence reference; only the binding digest on the
    Audit evidence: line is verified evidence. CIR-L10: that line is required only when the
    verdict rests on a bundle, and a bare PASS is never called verified."""
    profile = (REPO / "skills/l9-pr-audit/references/swarm-auditor-profile.md").read_text()
    assert "or the document's sha256" not in profile
    assert "**must** cite" in profile
    assert "required `Audit evidence:` line" not in profile
    assert "auditor-judgment (bundle not provided)" in profile


def test_a_fail_without_evidence_is_still_recorded() -> None:
    """A FAIL is never acceptance; requiring evidence on it would lose a red verdict."""
    result = av.verify(
        GH,
        PR,
        HEAD,
        FakeClient(comments=[_comment(_verdict("FAIL"))]),
        evidence_reader=FakeEvidence(),
        require_pass=False,
    )
    assert isinstance(result, av.VerdictRecord) and result.audit_evidence is None
