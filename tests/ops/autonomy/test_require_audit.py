"""Same-head /l9-pr-audit bind for the remediator fleet."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "l9-pr-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import require_audit  # noqa: E402
from protocol import normalize_audit_findings  # noqa: E402

REPO_SLUG = "Quantum-L9/Cursor-Governance"
HEAD_A = "a" * 40
HEAD_B = "b" * 40


def _handoff(*, head: str = HEAD_A, eligible: bool = True, prs: list[int] | None = None) -> dict:
    numbers = prs or [1, 2]
    return {
        "schema_version": "l9.pr-audit.remediation-handoff.v2.0",
        "audit_id": "audit.test.v1",
        "repository_binding": {"repository": REPO_SLUG, "default_branch": "main"},
        "pr_bindings": [{"pr_number": n, "head_sha": head, "base_sha": "c" * 40} for n in numbers],
        "work_units": [
            {
                "finding_id": f"F-{n}",
                "mutation_eligible": eligible,
                "affected_prs": [n],
                "write_surfaces": [f"ops/{n}.py"],
                "observed_behavior": f"broken {n}",
            }
            for n in numbers
        ],
    }


def _fleet(heads: dict[int, str]) -> dict:
    return {
        "repo": REPO_SLUG,
        "prs": [
            {"number": n, "head": {"sha": sha, "ref": f"feat/{n}"}} for n, sha in heads.items()
        ],
    }


def _pr_fleet_receipt(heads: dict[int, str]) -> dict:
    """The shape ``ops/autonomy/pr_fleet.py plan`` writes to ``.l9/pr/fleet.json``."""
    return {
        "repo": REPO_SLUG,
        "prs": [
            {
                "baseRefName": "main",
                "board": "merge",
                "createdAt": "2026-10-23T00:00:00Z",
                "files": [f"ops/{n}.py"],
                "headRefName": f"agent/claude-code/{n}",
                "headRefOid": sha,
                "independent": False,
                "isDraft": False,
                "number": n,
                "title": f"PR {n}",
            }
            for n, sha in heads.items()
        ],
    }


def test_fleet_heads_reads_every_receipt_shape() -> None:
    assert require_audit.fleet_heads(_fleet({1: HEAD_A})) == {1: HEAD_A}
    assert require_audit.fleet_heads(_pr_fleet_receipt({1: HEAD_A})) == {1: HEAD_A}
    assert require_audit.fleet_heads({"prs": [{"number": 1, "head_sha": HEAD_A}]}) == {1: HEAD_A}


def test_pr_fleet_receipt_same_head_holds_merge(tmp_path: Path) -> None:
    """Regression: a pr_fleet ``headRefOid`` equal to the bound head is same-head, not stale."""
    path = tmp_path / ".l9" / "pr" / "topic" / "remediation-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(_handoff()), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_pr_fleet_receipt({1: HEAD_A, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["hold_merge"] is True
    assert receipt["eligible_prs"] == [1, 2]
    assert receipt["stale_prs"] == []
    assert receipt["reason"] == "same_head_mutation_eligible"


def test_missing_handoff_holds_merge(tmp_path: Path) -> None:
    receipt = require_audit.bind(repo=REPO_SLUG, fleet=_fleet({1: HEAD_A}), root=tmp_path)
    assert receipt["hold_merge"] is True
    assert receipt["eligible_prs"] == []
    assert receipt["reason"] == "no_handoff"


def test_explicit_no_audit_required_does_not_hold(tmp_path: Path) -> None:
    handoff = tmp_path / "handoff.json"
    handoff.write_text(json.dumps({"no_audit_required": True}), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG,
        fleet=_fleet({1: HEAD_A}),
        handoff_path=handoff,
        root=tmp_path,
    )
    assert receipt["hold_merge"] is False
    assert receipt["reason"] == "no_audit_required"


def test_same_head_eligible_units_hold_merge(tmp_path: Path) -> None:
    path = tmp_path / ".l9" / "pr" / "topic" / "remediation-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(_handoff()), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_A, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["hold_merge"] is True
    assert receipt["eligible_prs"] == [1, 2]
    assert receipt["reason"] == "same_head_mutation_eligible"
    assert receipt["path"] == str(path)


def test_stale_heads_hold_merge(tmp_path: Path) -> None:
    path = tmp_path / ".l9" / "pr" / "topic" / "remediation-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(_handoff(head=HEAD_A)), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_B, 2: HEAD_B}), root=tmp_path
    )
    assert receipt["hold_merge"] is True
    assert receipt["eligible_prs"] == []
    assert receipt["stale_prs"] == [1, 2]
    assert receipt["reason"] == "stale_heads"


def test_secret_shaped_handoff_paths_are_skipped(tmp_path: Path) -> None:
    path = tmp_path / ".l9" / "pr" / "topic" / "remediation-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(_handoff()), encoding="utf-8")
    assert require_audit._is_skipped(tmp_path / ".l9" / "pr" / "bot-credential.json", tmp_path)
    assert require_audit._is_skipped(tmp_path / ".l9" / "pr" / "deploy.pem", tmp_path)
    assert not require_audit._is_skipped(path, tmp_path)


def test_normalize_audit_findings_only_eligible_for_this_pr() -> None:
    findings = normalize_audit_findings(_handoff(), pr=1)
    assert [item["id"] for item in findings] == ["F-1"]
    assert findings[0]["source"] == "audit"
    assert findings[0]["file"] == "ops/1.py"
    skipped = normalize_audit_findings(_handoff(eligible=False), pr=1)
    assert skipped == []


def test_p10_invalid_schema_is_rejected(tmp_path: Path) -> None:
    handoff = tmp_path / "handoff.json"
    doc = _handoff(prs=[1])
    doc["schema_version"] = "l9.pr-audit.remediation-handoff.v1.0"
    handoff.write_text(json.dumps(doc), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG,
        fleet=_fleet({1: HEAD_A}),
        handoff_path=handoff,
        root=tmp_path,
    )
    assert receipt["reason"] == "invalid_schema"
    assert receipt["hold_merge"] is True
    assert receipt["eligible_prs"] == []


def test_p10_every_applicable_handoff_is_consumed(tmp_path: Path) -> None:
    first = tmp_path / ".l9" / "pr" / "one" / "remediation-handoff.json"
    second = tmp_path / ".l9" / "pr" / "two" / "remediation-handoff.json"
    first.parent.mkdir(parents=True)
    second.parent.mkdir(parents=True)
    first.write_text(json.dumps(_handoff(prs=[1])), encoding="utf-8")
    second.write_text(json.dumps(_handoff(prs=[2])), encoding="utf-8")
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_A, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["eligible_prs"] == [1, 2]
    assert {unit["finding_id"] for unit in receipt["eligible_units"]} == {"F-1", "F-2"}
    assert len(receipt["paths"]) == 2
    unit = next(item for item in receipt["eligible_units"] if item["pr"] == 1)
    assert unit["repository"] == REPO_SLUG
    assert unit["head_sha"] == HEAD_A
    assert unit["write_surfaces"] == ["ops/1.py"]


def test_cli_writes_receipt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    fleet_path = tmp_path / "fleet.json"
    fleet_path.write_text(json.dumps(_fleet({1: HEAD_A})), encoding="utf-8")
    handoff = tmp_path / "handoff.json"
    handoff.write_text(json.dumps(_handoff(prs=[1])), encoding="utf-8")
    out = tmp_path / "audit-bind.json"
    # The command reads the pull request; the network is not part of this test.
    monkeypatch.setattr(
        require_audit, "comment_findings", lambda repo, number: {"open": [], "resolved": []}
    )
    rc = require_audit.main(
        [
            "--repo",
            REPO_SLUG,
            "--fleet",
            str(fleet_path),
            "--handoff",
            str(handoff),
            "--output",
            str(out),
        ]
    )
    assert rc == 0
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["hold_merge"] is True
    assert doc["eligible_prs"] == [1]


def _write(tmp_path: Path, doc: dict) -> None:
    path = tmp_path / ".l9" / "pr" / "topic" / "remediation-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


def test_same_head_clean_audit_releases_its_hold(tmp_path: Path) -> None:
    """A completed audit with nothing merge-blocking left is not missing evidence."""
    doc = _handoff()
    doc["work_units"] = []
    _write(tmp_path, doc)
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_A, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["hold_merge"] is False
    assert receipt["reason"] == "audit_clean"
    assert receipt["cleared_prs"] == [1, 2]
    assert receipt["hold_all"] is False


def test_clean_audit_of_a_moved_head_does_not_release(tmp_path: Path) -> None:
    doc = _handoff(head=HEAD_A)
    doc["work_units"] = []
    _write(tmp_path, doc)
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_B, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["hold_merge"] is True
    assert receipt["stale_prs"] == [1]
    assert receipt["cleared_prs"] == [2]


def test_unmutatable_merge_blocker_holds_its_pr_by_name(tmp_path: Path) -> None:
    doc = _handoff(eligible=False)
    doc["work_units"][0]["merge_blocking"] = True
    doc["work_units"][1]["merge_blocking"] = False
    _write(tmp_path, doc)
    receipt = require_audit.bind(
        repo=REPO_SLUG, fleet=_fleet({1: HEAD_A, 2: HEAD_A}), root=tmp_path
    )
    assert receipt["hold_merge"] is True
    assert receipt["reason"] == "merge_blocking_findings"
    assert receipt["held_prs"] == [1]
    assert receipt["cleared_prs"] == [2]
    assert receipt["eligible_prs"] == []


def test_handoff_naming_no_open_pr_holds_everything(tmp_path: Path) -> None:
    _write(tmp_path, _handoff(prs=[7]))
    receipt = require_audit.bind(repo=REPO_SLUG, fleet=_fleet({1: HEAD_A}), root=tmp_path)
    assert receipt["hold_merge"] is True
    assert receipt["hold_all"] is True
    assert receipt["reason"] == "no_eligible_units"


def test_current_clean_audit_supersedes_a_stale_packet(tmp_path: Path) -> None:
    """Codex P2 on #2108: an old head-A packet must not hold a PR audited clean at B."""
    old = tmp_path / ".l9" / "pr" / "old" / "remediation-handoff.json"
    new = tmp_path / ".l9" / "pr" / "new" / "remediation-handoff.json"
    old.parent.mkdir(parents=True)
    new.parent.mkdir(parents=True)
    old.write_text(json.dumps(_handoff(head=HEAD_A, prs=[1])), encoding="utf-8")
    clean = _handoff(head=HEAD_B, prs=[1])
    clean["work_units"] = []
    new.write_text(json.dumps(clean), encoding="utf-8")
    receipt = require_audit.bind(repo=REPO_SLUG, fleet=_fleet({1: HEAD_B}), root=tmp_path)
    assert receipt["stale_prs"] == []
    assert receipt["cleared_prs"] == [1]
    assert receipt["hold_merge"] is False
    assert receipt["reason"] == "audit_clean"


def test_same_head_work_outranks_a_same_head_clean_packet(tmp_path: Path) -> None:
    first = tmp_path / ".l9" / "pr" / "a" / "remediation-handoff.json"
    second = tmp_path / ".l9" / "pr" / "b" / "remediation-handoff.json"
    first.parent.mkdir(parents=True)
    second.parent.mkdir(parents=True)
    first.write_text(json.dumps(_handoff(head=HEAD_B, prs=[1])), encoding="utf-8")
    clean = _handoff(head=HEAD_B, prs=[1])
    clean["work_units"] = []
    second.write_text(json.dumps(clean), encoding="utf-8")
    receipt = require_audit.bind(repo=REPO_SLUG, fleet=_fleet({1: HEAD_B}), root=tmp_path)
    assert receipt["eligible_prs"] == [1]
    assert receipt["cleared_prs"] == []
    assert receipt["hold_merge"] is True


# --- the pull request is read first (founder rule, 2026-12-24) -------------------------
# "the audit findings will usually appear as comments on open pr's ... if there's no comment -
# no audit file - then resolve ci failure - if there is none - mark it unaudited (not-blocking)"


def _finding(name: str, path: str | None = "ops/1.py") -> dict:
    return {"id": name, "p": "P1", "path": path}


def _said(*, opened: list[str] | None = None, resolved: list[str] | None = None) -> dict:
    return {
        "open": [_finding(n) for n in opened or []],
        "resolved": [_finding(n) for n in resolved or []],
    }


def _state(tmp_path: Path, said: dict, doc: dict | None = None, **kwargs: object) -> dict:
    if doc is not None:
        _write(tmp_path, doc)
    return require_audit.bind(
        repo=REPO_SLUG, heads={1: HEAD_A}, root=tmp_path, comments={1: said}, **kwargs
    )


def _clean(head: str = HEAD_A) -> dict:
    doc = _handoff(head=head, prs=[1])
    doc["work_units"] = []
    return doc


def test_an_open_audit_comment_holds_its_pr_and_enters_remediation_first(tmp_path: Path) -> None:
    receipt = _state(tmp_path, _said(opened=["F-1-1"], resolved=["F-1-2"]))
    assert receipt["states"]["1"] == {"state": "findings_open", "findings": ["F-1-1"]}
    assert (receipt["hold_merge"], receipt["hold_all"]) == (True, False)
    assert receipt["eligible_prs"] == [1]
    assert receipt["bound_heads"] == {"1": HEAD_A}
    assert receipt["eligible_units"][0]["write_surfaces"] == ["ops/1.py"]


def test_resolved_audit_comments_do_not_hold(tmp_path: Path) -> None:
    receipt = _state(tmp_path, _said(resolved=["F-1-1"]))
    assert receipt["states"]["1"]["state"] == "findings_resolved"
    assert receipt["hold_merge"] is False
    assert receipt["cleared_prs"] == [1]


def test_a_blocking_finding_only_in_the_file_holds(tmp_path: Path) -> None:
    doc = _handoff(prs=[1], eligible=False)
    receipt = _state(tmp_path, _said(), doc)
    assert receipt["states"]["1"] == {"state": "findings_open", "findings": ["F-1"]}
    assert receipt["hold_merge"] is True
    assert (receipt["held_prs"], receipt["eligible_prs"]) == ([1], [])


def test_a_resolved_comment_answers_the_same_finding_in_the_file(tmp_path: Path) -> None:
    receipt = _state(tmp_path, _said(resolved=["F-1"]), _handoff(prs=[1]))
    assert receipt["states"]["1"]["state"] == "findings_resolved"
    assert receipt["hold_merge"] is False


def test_a_finding_the_comments_do_not_answer_still_holds(tmp_path: Path) -> None:
    receipt = _state(tmp_path, _said(resolved=["F-9"]), _handoff(prs=[1]))
    assert receipt["states"]["1"] == {"state": "findings_open", "findings": ["F-1"]}
    assert receipt["eligible_prs"] == [1]


def test_a_clean_file_for_this_code_is_a_clean_audit(tmp_path: Path) -> None:
    receipt = _state(tmp_path, _said(), _clean())
    assert receipt["states"]["1"]["state"] == "audit_clean"
    assert receipt["hold_merge"] is False


def test_a_catch_up_does_not_make_an_audit_old(tmp_path: Path) -> None:
    receipt = _state(tmp_path, _said(), _clean(head=HEAD_B), same_code=lambda n, bound, live: True)
    assert receipt["states"]["1"]["state"] == "audit_clean"


def test_a_clean_audit_of_older_code_is_unaudited_and_does_not_hold(tmp_path: Path) -> None:
    receipt = _state(tmp_path, _said(), _clean(head=HEAD_B))
    assert receipt["states"]["1"]["state"] == "unaudited"
    assert receipt["hold_merge"] is False
    assert receipt["unaudited_prs"] == [1]
    assert receipt["cleared_prs"] == []


def test_a_blocking_finding_of_older_code_is_not_forgotten(tmp_path: Path) -> None:
    """Nobody answered it, so it holds; its head moved, so nothing is patched from it."""
    receipt = _state(tmp_path, _said(), _handoff(head=HEAD_B, prs=[1]))
    assert receipt["states"]["1"]["state"] == "findings_open"
    assert (receipt["held_prs"], receipt["eligible_prs"]) == ([1], [])


def test_no_comment_and_no_file_is_unaudited_not_blocking(tmp_path: Path) -> None:
    receipt = _state(tmp_path, _said())
    assert receipt["states"]["1"] == {"state": "unaudited", "findings": []}
    assert receipt["hold_merge"] is False and receipt["hold_all"] is False
    assert receipt["unaudited_prs"] == [1]
    assert receipt["reason"] == "unaudited"


@pytest.mark.parametrize("said", [{"error": "HTTP 502"}, None])
def test_unread_comments_hold_that_pr_and_no_other(tmp_path: Path, said: dict | None) -> None:
    comments = {2: _said()} if said is None else {1: said, 2: _said()}
    receipt = require_audit.bind(
        repo=REPO_SLUG, heads={1: HEAD_A, 2: HEAD_B}, root=tmp_path, comments=comments
    )
    assert receipt["states"]["1"]["state"] == "unknown" and receipt["states"]["1"]["why"]
    assert receipt["held_prs"] == [1]
    assert receipt["unaudited_prs"] == [2]
    assert (receipt["hold_merge"], receipt["hold_all"]) == (True, False)


def test_the_no_audit_declaration_never_outranks_a_finding(tmp_path: Path) -> None:
    handoff = tmp_path / "handoff.json"
    handoff.write_text(json.dumps({"no_audit_required": True}), encoding="utf-8")
    receipt = _state(tmp_path, _said(opened=["F-1-1"]), handoff_path=handoff)
    assert receipt["hold_merge"] is True and receipt["no_audit_required"] is False


def test_a_named_file_that_cannot_be_used_still_holds_everything(tmp_path: Path) -> None:
    handoff = tmp_path / "handoff.json"
    handoff.write_text("{no", encoding="utf-8")
    receipt = _state(tmp_path, _said(), handoff_path=handoff)
    assert receipt["reason"] == "unreadable_handoff" and receipt["hold_all"] is True


def _threads(monkeypatch: pytest.MonkeyPatch, nodes: list[dict], listed: int | None = None) -> None:
    import ingest_signals
    import pr_board

    count = len(nodes) if listed is None else listed
    monkeypatch.setattr(ingest_signals, "_paginate_threads", lambda owner, name, pr: nodes)
    monkeypatch.setattr(pr_board, "fetch_review_threads", lambda repo, pr: {"nodes": [{}] * count})


def _thread(finding: str, resolved: bool) -> dict:
    marker = f"<!-- l9-pr-audit:finding id={finding} p=P1 head={HEAD_A} audit=audit.x -->"
    body = f"### P1 · {finding} · non-blocking\n**x**\n\n{marker}"
    return {"isResolved": resolved, "comments": {"nodes": [{"path": "a.py", "body": body}]}}


def test_comment_findings_reads_only_marked_threads(monkeypatch: pytest.MonkeyPatch) -> None:
    human = {"isResolved": False, "comments": {"nodes": [{"path": "a.py", "body": "nit"}]}}
    _threads(monkeypatch, [_thread("F-1-1", False), _thread("F-1-2", True), human])
    found = require_audit.comment_findings(REPO_SLUG, 1)
    assert [f["id"] for f in found["open"]] == ["F-1-1"]
    assert [f["id"] for f in found["resolved"]] == ["F-1-2"]


def test_a_finding_open_in_one_thread_is_open(monkeypatch: pytest.MonkeyPatch) -> None:
    _threads(monkeypatch, [_thread("F-1-1", True), _thread("F-1-1", False)])
    found = require_audit.comment_findings(REPO_SLUG, 1)
    assert [f["id"] for f in found["open"]] == ["F-1-1"] and found["resolved"] == []


def test_a_listing_that_stopped_early_is_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    _threads(monkeypatch, [], listed=31)
    assert "read 0 of 31" in require_audit.comment_findings(REPO_SLUG, 1)["error"]


def test_a_reader_that_exits_is_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    import ingest_signals

    def stop(owner: str, name: str, pr: int) -> list[dict]:
        raise SystemExit("FAIL: gh api failed")

    monkeypatch.setattr(ingest_signals, "_paginate_threads", stop)
    assert "gh api failed" in require_audit.comment_findings(REPO_SLUG, 1)["error"]
