"""CG-ARC-01 D02-E: GitHub merge-authorization evidence (.github L9-ORG-007).

A governance-sensitive merge needs authorization from one authenticated human
with admin, maintain or write on the repository. An agent may execute the
merge but must never provide, fabricate or relay the authorization.

Agent comments posted through the claude GitHub App appear as the operator's
own login with ``type: User``; only ``performed_via_github_app`` tells them
apart, so a record carrying it is refused whoever the login is. The GitHub
record is the primary evidence channel; the operator's recorded prompt
instruction (a grant) is a convenience that never outranks it.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import github_merge_authorization as authz  # noqa: E402
import stack_safe_merge  # noqa: E402
from test_stack_safe_merge import (  # noqa: E402
    LEAF_MERGED,
    _grant_file,
    _merge_run,
)

SHA = "c" * 40
OTHER = "d" * 40
SLUG = "Quantum-L9/SEO-Bot"
OPERATOR = "cryptoxdog"
#: What GitHub reports on a comment the claude App posted for the operator.
CLAUDE_APP = {"id": 1, "slug": "claude", "name": "Claude"}


def _comment(login: str, permission: str, *, app: dict | None = None, head: str = SHA) -> dict:
    return {
        "user": {"login": login, "type": "User"},
        "author_association": "OWNER",
        "permission": permission,
        "performed_via_github_app": app,
        "body": authz.authorization_line(SLUG, 53, head),
    }


def _review(login: str, commit: str, *, permission: str = "write", body: str = "") -> dict:
    return {
        "user": {"login": login, "type": "User"},
        "state": "APPROVED",
        "commit_id": commit,
        "permission": permission,
        "body": body,
        "submitted_at": "2026-12-07T00:00:00Z",
    }


def _verdict(**evidence: object) -> dict:
    payload: dict = {"author": OPERATOR, "reviews": [], "comments": []}
    payload.update(evidence)
    return authz.evaluate_evidence(SLUG, 53, SHA, payload)


# 1. app-mediated comment from the operator's own login is refused
def test_app_mediated_comment_from_the_operators_own_login_is_refused() -> None:
    verdict = _verdict(comments=[_comment(OPERATOR, "admin", app=CLAUDE_APP)])
    assert verdict["authorized"] is False
    assert "performed_via_github_app" in verdict["reason"]


def test_any_app_marks_the_comment_app_mediated() -> None:
    other_app = {"id": 2, "slug": "some-integration"}
    verdict = _verdict(comments=[_comment(OPERATOR, "write", app=other_app)])
    assert verdict["authorized"] is False


# 2. a human comment from a write+ user is accepted
def test_human_comment_from_a_write_user_is_accepted() -> None:
    for permission in ("write", "maintain", "admin"):
        verdict = _verdict(comments=[_comment(OPERATOR, permission, app=None)])
        assert verdict["authorized"] is True, permission
        assert (verdict["channel"], verdict["authorizer"]) == ("authorization_line", OPERATOR)


def test_a_human_comment_still_authorizes_beside_an_app_comment() -> None:
    verdict = _verdict(
        comments=[
            _comment(OPERATOR, "admin", app=CLAUDE_APP),
            _comment(OPERATOR, "admin", app=None),
        ]
    )
    assert verdict["authorized"] is True


# 3. a comment from a read-only user is refused
def test_comment_from_a_read_only_user_is_refused() -> None:
    for permission in ("read", "triage", ""):
        verdict = _verdict(comments=[_comment("reader", permission, app=None)])
        assert verdict["authorized"] is False, permission


def test_permission_is_looked_up_from_the_collaborators_api(monkeypatch) -> None:
    calls: list[str] = []

    def fake_json(path: str) -> dict:
        calls.append(path)
        return {"permission": "read"}

    monkeypatch.setattr(authz, "_gh_json", fake_json)
    comment = _comment("reader", "", app=None)
    comment.pop("permission")
    authz._attach_permissions(SLUG, [comment])
    assert calls == [f"repos/{SLUG}/collaborators/reader/permission"]
    assert _verdict(comments=[comment])["authorized"] is False


# 4. an APPROVED review at the head is accepted; at another head it is refused
def test_approved_review_at_the_head_is_accepted() -> None:
    verdict = _verdict(reviews=[_review(OPERATOR, SHA)])
    assert verdict["authorized"] is True
    assert verdict["channel"] == "approved_review"


def test_approved_review_at_another_head_is_refused() -> None:
    verdict = _verdict(reviews=[_review(OPERATOR, OTHER)])
    assert verdict["authorized"] is False
    assert verdict["reason"] == "head changed after authorization"


def test_approved_review_marked_app_mediated_is_refused() -> None:
    review = _review(OPERATOR, SHA)
    review["performed_via_github_app"] = CLAUDE_APP
    assert _verdict(reviews=[review])["authorized"] is False


def test_authorization_line_in_a_review_body_is_not_evidence() -> None:
    # GitHub reports no app provenance on a review, so a line posted in a
    # COMMENTED review could be an agent's; only issue comments count.
    review = _review(OPERATOR, SHA, body=authz.authorization_line(SLUG, 53, SHA))
    review["state"] = "COMMENTED"
    assert _verdict(reviews=[review])["authorized"] is False


# 5. the GitHub record is the primary channel; the prompt grant never outranks it
def test_github_record_is_reported_before_the_prompt_grant(tmp_path: Path, monkeypatch, capsys):
    import json

    monkeypatch.setattr(
        stack_safe_merge,
        "_github_authorization",
        lambda repo, pr, sha: {
            "authorized": True,
            "reason": "human GitHub approved_review by operator matches the live head",
            "channel": "approved_review",
            "authorizer": OPERATOR,
        },
    )
    grant = _grant_file(tmp_path, provenance={"channel": "operator_prompt"})
    code, runs = _merge_run(tmp_path, monkeypatch, probe=LEAF_MERGED, grant=grant)
    assert code == 0 and runs
    auth = json.loads(capsys.readouterr().out)["authorization"]
    assert (auth["channel"], auth["authorizer"]) == ("approved_review", OPERATOR)


def test_prompt_grant_still_authorizes_when_github_has_no_record(
    tmp_path: Path, monkeypatch, capsys
):
    import json

    grant = _grant_file(tmp_path, provenance={"channel": "operator_prompt"})
    code, runs = _merge_run(tmp_path, monkeypatch, probe=LEAF_MERGED, grant=grant)
    assert code == 0 and runs
    auth = json.loads(capsys.readouterr().out)["authorization"]
    assert auth["channel"] == "operator_prompt"
