"""Plan reconciliation (FP-1 S6): verified evidence in, nothing authoritative out."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategic_plan_fixture as fx  # noqa: E402
import strategic_reconcile  # noqa: E402

from ops.memory import plan_write as pw  # noqa: E402

PROJECTION = (
    REPO
    / "generated/governance/strategic_planning_context/projections"
    / "strategic_planning_episode_schema.projection.json"
)
MERGE = "6067eef5147649605b66a5136b0318c84c37e1d2"
HEAD = "4df554dde8db14876af7ce7cfb26f8db3ad8ba92"


def pull(**overrides: Any) -> dict[str, Any]:
    """The fields GET /repos/{o}/{r}/pulls/{n} returned for Cursor-Governance#2122."""
    record: dict[str, Any] = {
        "number": 2122,
        "merged": True,
        "merged_at": "2026-12-14T12:51:11Z",
        "merge_commit_sha": MERGE,
        "head": {"sha": HEAD},
        "base": {"ref": "main"},
    }
    record.update(overrides)
    return record


def test_merged_pr_becomes_a_schema_shaped_trigger_source() -> None:
    out = strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")
    source = out["trigger_source"]
    assert source["ref"] == f"pr:Quantum-L9/Cursor-Governance#2122@{HEAD}"
    assert source["change_ref"] == f"commit:Quantum-L9/Cursor-Governance@{MERGE}"
    fields = json.loads(PROJECTION.read_text("utf-8"))["payload"]["properties"]["trigger_sources"]
    item = fields["items"]
    assert set(item["required"]) <= set(source)
    assert set(source) <= set(item["fields"])


def test_digest_is_reproducible_from_the_printed_evidence() -> None:
    """The org semantic_digest, written out: UTF-8 text is kept, not escaped."""
    for branch in ("main", "versión"):
        out = strategic_reconcile.trigger_source(
            pull(base={"ref": branch}), "Quantum-L9/Cursor-Governance"
        )
        assert out["trigger_source"]["digest"] == _sha(out["evidence"])
        assert strategic_reconcile.trigger_is_valid(out)
        assert "grants no authority" in out["claim"]


@pytest.mark.parametrize("value", [float("nan"), "\ud800"])
def test_evidence_canonical_json_cannot_carry_is_no_trigger_and_no_crash(value: Any) -> None:
    out = strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")
    out["evidence"]["merged_at"] = value
    assert strategic_reconcile.trigger_is_valid(out) is False


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"merged": False}, "NOT_MERGED"),
        ({"merged": None}, "NOT_MERGED"),
        ({"merge_commit_sha": None}, "MERGE_SHA_INVALID"),
        ({"merge_commit_sha": "abc"}, "MERGE_SHA_INVALID"),
        ({"head": {"sha": "short"}}, "HEAD_SHA_INVALID"),
        ({"head": None}, "HEAD_SHA_INVALID"),
        ({"number": True}, "PR_NUMBER_INVALID"),
        ({"number": 0}, "PR_NUMBER_INVALID"),
    ],
)
def test_unverified_outcomes_are_refused(overrides: dict[str, Any], reason: str) -> None:
    with pytest.raises(strategic_reconcile.Refused, match=reason):
        strategic_reconcile.trigger_source(pull(**overrides), "Quantum-L9/Cursor-Governance")


def test_bad_repo_or_non_object_evidence_is_refused() -> None:
    with pytest.raises(strategic_reconcile.Refused, match="REPO_INVALID"):
        strategic_reconcile.trigger_source(pull(), "not a repo")
    with pytest.raises(strategic_reconcile.Refused, match="EVIDENCE_NOT_AN_OBJECT"):
        strategic_reconcile.trigger_source(None, "Quantum-L9/Cursor-Governance")


def test_episode_refuses_and_names_every_missing_input(monkeypatch: pytest.MonkeyPatch) -> None:
    declare(monkeypatch, {})
    verdict = strategic_reconcile.episode_refusal(None, [])
    assert verdict["status"] == "REFUSED"
    assert verdict["authority_effect"] == "none"
    assert verdict["reasons"] == [
        "NO_TRIGGER_SOURCES",
        "PLAN_REVISION_ABSENT",
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]


def test_only_a_minted_retrieval_verdict_clears_the_plan_revision_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A document clears nothing, whatever it says: only the in-process verifier's verdict does."""
    declare(monkeypatch, {})
    for document in ({"schema": "x"}, retrieval_document()):
        verdict = strategic_reconcile.episode_refusal(document, [{"trigger_source": {}}])
        assert verdict["status"] == "REFUSED"
        assert "PLAN_REVISION_NOT_VERIFIED" in verdict["reasons"]
        assert verdict["details"]["PLAN_REVISION_NOT_VERIFIED"] == NOT_VERIFIED_HERE
        assert "plan_reading" not in verdict  # nothing was read in this process
    for status in set(strategic_plan.RETRIEVAL_EXIT) - {"VERIFIED"}:
        refused = retrieval(status=status, reasons=["why one", "why two"])
        verdict = strategic_reconcile.episode_refusal(refused, [])
        # Only a proven absence is "no Plan"; a failed or doubtful read never is.
        code = "ABSENT" if status == "PROVEN_ABSENT" else "NOT_VERIFIED"
        assert f"PLAN_REVISION_{code}" in verdict["reasons"], status
        detail = verdict["details"][f"PLAN_REVISION_{code}"]
        assert detail.startswith(f"{status}: why one; why two"), detail
        assert verdict["plan_reading"]["status"] == status
        assert verdict["plan_reading"]["reasons"] == ["why one", "why two"]
    verdict = strategic_reconcile.episode_refusal(retrieval(), [{"trigger_source": {}}])
    assert verdict["status"] == "REFUSED"
    assert verdict["reasons"] == [
        "NO_TRIGGER_SOURCES",
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]


def test_episode_counts_only_valid_trigger_outputs() -> None:
    valid = strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")
    verdict = strategic_reconcile.episode_refusal(None, [valid, {"not": "a trigger"}, [1, 2]])
    assert verdict["trigger_sources_accepted"] == 1
    assert "NO_TRIGGER_SOURCES" not in verdict["reasons"]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda t: t["trigger_source"].__setitem__("digest", "sha256:" + "0" * 64),
        lambda t: t["trigger_source"].__setitem__("ref", "pr:Other/repo#1@" + "a" * 40),
        lambda t: t["trigger_source"].__setitem__("change_ref", "commit:x@" + "b" * 40),
        lambda t: t["evidence"].__setitem__("merged", False),
        lambda t: t.pop("evidence"),
    ],
)
def test_episode_does_not_count_a_tampered_or_partial_trigger(mutate: Any) -> None:
    trigger = json.loads(
        json.dumps(strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance"))
    )
    mutate(trigger)
    verdict = strategic_reconcile.episode_refusal(None, [trigger])
    assert verdict["trigger_sources_accepted"] == 0
    assert "NO_TRIGGER_SOURCES" in verdict["reasons"]


def test_episode_schema_still_requires_what_the_refusal_names() -> None:
    """If Foundation declares these sources, this test tells the refusal to change."""
    required = json.loads(PROJECTION.read_text("utf-8"))["payload"]["required"]
    for field in ("plan_revision_ref", "current_meta_view", "episode_digest"):
        assert field in required


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    evidence = tmp_path / "pr.json"
    evidence.write_text(json.dumps(pull()), "utf-8")
    assert (
        strategic_reconcile.main(
            ["trigger", "--repo", "Quantum-L9/Cursor-Governance", "--evidence", str(evidence)]
        )
        == 0
    )
    trigger = tmp_path / "trigger.json"
    trigger.write_text(capsys.readouterr().out, "utf-8")
    assert strategic_reconcile.main(["episode", "--trigger", str(trigger)]) == 1
    assert "PLAN_REVISION_ABSENT" in json.loads(capsys.readouterr().out)["reasons"]
    evidence.write_text(json.dumps(pull(merged=False)), "utf-8")
    assert (
        strategic_reconcile.main(
            ["trigger", "--repo", "Quantum-L9/Cursor-Governance", "--evidence", str(evidence)]
        )
        == 1
    )
    capsys.readouterr()


# =========================================================================== PR-3 fixtures

strategic_plan = strategic_reconcile.strategic_plan
NOT_VERIFIED_HERE = strategic_reconcile.NOT_VERIFIED_HERE
PLAN = "plan:l9"
REVISION = "plan:l9@r7"
TRIGGER_REF = f"pr:Quantum-L9/Cursor-Governance#2122@{HEAD}"
#: Text that exists only inside State payload fields of the fixture snapshot.
STATE_PAYLOAD = "STATE-PAYLOAD-must-stay-in-State"


def _sha(value: Any) -> str:
    """sha256 of the org canonical JSON, written out here so tests do not lean on the module."""
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def trigger() -> dict[str, Any]:
    return strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")


def graph(**evidence_refs: list[str]) -> dict[str, Any]:
    """One STRUCTURE_VALID revision: a goal, a target, a hypothesis and six commitments."""
    cited = {"C1": [TRIGGER_REF], **evidence_refs}

    def node(ref: str, kind: str) -> dict[str, Any]:
        base = {"ref": ref, "kind": f"strategic_{kind}", "statement": f"{ref} statement"}
        return {**base, "evidence_refs": cited[ref]} if ref in cited else base

    def rel(ref: str, relation: str, source: str, target: str, **extra: Any) -> dict[str, Any]:
        return {
            "ref": ref,
            "relation": relation,
            "source_ref": source,
            "target_ref": target,
            **extra,
        }

    document = {
        "schema": "l9.strategic-plan-graph/v1",
        "plan_ref": PLAN,
        "revision_ref": REVISION,
        "strategic_authority_ref": "l9.authority/strategic",
        "scope": "quantum-l9",
        "strategic_intent_refs": ["intent:autonomous-engineering"],
        "objective_refs": ["objective:continuity"],
        "nodes": [
            node("G1", "goal"),
            node("T1", "target"),
            node("H1", "hypothesis"),
            *[node(f"C{n}", "commitment") for n in range(1, 7)],
        ],
        "relations": [
            rel("r1", "advances", "T1", "G1"),
            rel("r2", "advances", "C1", "T1"),
            rel("r3", "depends_on", "C2", "C1"),
            rel("r4", "enables", "C1", "T1", hypothesis_ref="H1"),
            rel("r5", "supersedes", "C3", "C2"),
            rel("r6", "depends_on", "C2", "capability:x"),
            rel("r7", "depends_on", "initiative:external", "C1"),
            rel("r8", "advances", "C4", "C2"),
            rel("r9", "depends_on", "C5", "C1"),
            rel("r10", "depends_on", "C6", "capability:y"),
        ],
        "provenance": {"source": "fixture"},
    }
    return sealed(document)


def sealed(document: dict[str, Any]) -> dict[str, Any]:
    """*document* with the graph digest its own content has."""
    body = {key: value for key, value in document.items() if key != "graph_digest"}
    return {**body, "graph_digest": _sha(body)}


GRAPH_DIGEST = graph()["graph_digest"]


def minted(document: dict[str, Any]) -> Any:
    """What the seam returns when the verifier answers ``document``: a verdict or a refusal.

    Production's verifier is ``strategic_plan.retrieve_verify_file``; here it is replaced for
    this one call, so the seam itself decides what is minted. The verifier's own judgment is
    exercised end to end at the bottom of this file.
    """
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(strategic_plan, "retrieve_verify_file", lambda _path, **_kw: document)
        return strategic_reconcile._verified_revision(Path("memory-read.json"), None)


def retrieval(status: str = "VERIFIED", **overrides: Any) -> Any:
    """The seam's answer for :func:`retrieval_document`."""
    return minted(retrieval_document(status, **overrides))


def retrieval_document(status: str = "VERIFIED", **overrides: Any) -> dict[str, Any]:
    """A document of the reader's own shape (``strategic_plan._retrieval``)."""
    if status in ("VERIFIED", "HEAD_UNCERTAIN"):
        fields: dict[str, Any] = {
            "plan_ref": PLAN,
            "revision_ref": REVISION,
            "graph_digest": overrides.get("revision", graph())["graph_digest"],
            "graph_digest_binding": "VERIFIED",
            "manifest_record": {
                "record_id": "mem-1",
                "original_digest": "d",
                "idempotency_key": "k",
            },
            "admission": {"status": "VERIFIED", "verified_by": "operator_event"},
            "revision": graph(),
        }
    else:
        fields = {}  # absence is key-wide, so it names no plan
    return strategic_plan._retrieval(status, **{"reasons": [], **fields, **overrides})


def state_snapshot(**overrides: Any) -> dict[str, Any]:
    """The shape ``planner_state.py snapshot`` prints; every payload text carries the marker."""

    def scope(scope_ref: str, object_id: str, kind: str, summary: dict[str, Any]) -> dict[str, Any]:
        digest = hashlib.sha256(f"{scope_ref}|{object_id}".encode()).hexdigest()
        return {
            "state_ref": f"state:{scope_ref}|{object_id}@4#{digest}",
            "scope": scope_ref,
            "object": object_id,
            "kind": kind,
            "revision": 4,
            "digest": digest,
            "summary": summary,
        }

    campaign = "l9.cto.campaign/c1"
    document: dict[str, Any] = {
        "schema": "l9.planner-state-snapshot/v1",
        "status": "OK",
        "reasons": [],
        "scopes": [
            scope(
                campaign,
                "lane.L1",
                "lane",
                {
                    "campaign": "c1",
                    "lane": "L1",
                    "state": f"merged, deployed and operational {STATE_PAYLOAD}",
                    "prs": [{"number": 7, "state": "merged", "head": "b" * 40}],
                    "blocker": {"what": f"waiting on {STATE_PAYLOAD}", "owner": STATE_PAYLOAD},
                    "claim_state": "merged",
                    "readiness": {"rung": "operational", "basis_ref": "receipt:agent-said-so"},
                },
            ),
            scope(
                campaign,
                "ledger",
                "ledger",
                {
                    "campaign": "c1",
                    "open_count": 1,
                    "closed_count": 0,
                    "open": [{"id": "L-1", "title": f"obligation {STATE_PAYLOAD}"}],
                },
            ),
            scope(
                campaign,
                "campaign",
                "campaign",
                {"campaign": "c1", "status": "open", "decisions": {"pending": 0}},
            ),
            scope(
                "l9.session/session_a",
                "session",
                "session",
                {"session": "session_a", "objective": f"finish {STATE_PAYLOAD}"},
            ),
            scope(
                "l9.cto.repo/Quantum-L9/Cursor-Governance",
                "reservations",
                "reservations",
                {"repo": "Quantum-L9/Cursor-Governance", "reservation_count": 2},
            ),
        ],
        "absent": [],
        "authority_effect": "none",
    }
    document.update(overrides)
    return document


def observation(metric: str, state: str = "available", **extra: Any) -> dict[str, Any]:
    """One observation in the service's own shape (l9-command-center model.py Observation)."""
    record: dict[str, Any] = {
        "metric_id": metric,
        "label": f"{metric} is deployed and operational in production",
        "state": state,
        "measure_kind": "point_in_time",
        "value": None if state == "unavailable" else 1,
        "unit": "",
        "source_locator": f"GitHub REST (GET) {metric}",
        "observed_at": "2026-12-24T10:00:00Z",
        "subject": {},
        "coverage": None,
        "limitations": [],
        "links": [],
    }
    if state != "available":
        record["reason"] = f"{metric} {state}"
    record.update(extra)
    return record


GOVERNANCE_REPO = "Quantum-L9/Cursor-Governance"
LATER = "d" * 40  # a commit deployed after the merge commit


def deployment(project: str, outcome: str = "success", **extra: Any) -> dict[str, Any]:
    """A ``health.deployments`` row (l9-command-center current_source.read_deployments)."""
    return {
        "project": project,
        "environment": "production",
        "version": "v0.1.0",
        "commit": MERGE,
        "repository": GOVERNANCE_REPO,
        "outcome": outcome,
        "at": "2026-12-21T09:00:00Z",
        "url": f"https://github.com/Quantum-L9/l9-deploy/actions/runs/{len(project)}",
        **extra,
    }


def receipt(product: str, **extra: Any) -> dict[str, Any]:
    """An ``exec.conformance`` row (l9-command-center receipts_source._conformance_item)."""
    return {
        "product": product,
        "receipt_digest": "sha256:" + hashlib.sha256(product.encode()).hexdigest(),
        "overall_verdict": "pass",
        "evidence_grade": "canonical",
        "verification": "verified",
        "emitted_at": "2026-12-20T00:00:00Z",
        "source_revision": "e" * 40,
        "link": f"https://github.com/Quantum-L9/l9-conformance/blob/main/receipts/{product}/r.json",
        **extra,
    }


def cc_snapshot(
    views: dict[str, list[dict[str, Any]]], kind: str = "now", **overrides: Any
) -> dict[str, Any]:
    """A snapshot sealed by the service's rule (l9-command-center snapshot.py:71-85, seal)."""
    snapshot: dict[str, Any] = {
        "schema": "l9.command-center-snapshot.v1",
        "authority": "derived",
        "derivation_version": "9",
        "generated_at": "2026-12-24T10:00:00Z",
        "window": {
            "kind": kind,
            "start_utc": "2026-12-24T00:00:00Z",
            "end_utc": "2026-12-25T00:00:00Z",
            "tz_label": "UTC",
        },
        "fleet": {"state": "available", "in_scope": [], "source_locator": "x", "observed_at": "y"},
        "permissions": {},
        "collection": {},
        "views": views,
        "comparison": {},
    }
    snapshot.update(overrides)
    snapshot["digest"] = _sha({k: v for k, v in snapshot.items() if k != "generated_at"})
    snapshot["integrity"] = _sha(snapshot)
    return snapshot


def cc_export(snapshot: dict[str, Any]) -> dict[str, Any]:
    """What ``make cc-export FORMAT=json`` prints (l9-command-center export_brief.export_json)."""
    return {
        "export": "l9.command-center-export.v1",
        "digest": snapshot["digest"],
        "generated_at": snapshot["generated_at"],
        "window": snapshot["window"],
        "freshness": {"stale": False, "reasons": []},
        "fleet": {k: snapshot["fleet"].get(k) for k in ("state", "source_locator", "observed_at")},
        "views": snapshot["views"],
        "comparison": snapshot.get("comparison"),
    }


PULL_PATH = "repos/Quantum-L9/Cursor-Governance/pulls/2122"
REPO_PATH = "repos/Quantum-L9/Cursor-Governance"
FETCHED_WITH = "/stub/bin/gh api --hostname github.com"
FETCHED_AT = "2026-12-24T10:05:00Z"


def live(
    pulls: dict[str, Any] | None = None,
    snapshots: dict[str, Any] | None = None,
    compare: dict[str, str] | None = None,
    failing: tuple[str, ...] = (),
    now: str = FETCHED_AT,
    calls: list[str] | None = None,
    repositories: dict[str, Any] | None = None,
) -> Any:
    """Stubbed publishers: what GitHub and the Command Center would answer. No network."""
    answers = {PULL_PATH: pull()} if pulls is None else pulls
    repos = {REPO_PATH: {"default_branch": "main"}} if repositories is None else repositories

    def github(path: str) -> Any:
        if calls is not None:
            calls.append(path)
        if path in failing or any(path.startswith(prefix) for prefix in failing):
            raise strategic_reconcile.FetchFailed("gh api exited 1")
        if "/compare/" in path:
            return {"status": (compare or {}).get(path.rpartition("...")[2], "diverged")}
        if path in repos:
            return repos[path]
        if path not in answers:
            raise strategic_reconcile.FetchFailed("gh api exited 1")
        return answers[path]

    def command_center(window: str) -> Any:
        if calls is not None:
            calls.append(f"cc:{window}")
        answer = (snapshots or {})[window]
        if isinstance(answer, Exception):
            raise answer
        return answer

    return strategic_reconcile.LiveFetchers(
        github=github,
        command_center=command_center,
        now=lambda: datetime.fromisoformat(now.replace("Z", "+00:00")).astimezone(UTC),
        cc_windows=tuple(snapshots or ()),
        github_fetched_with=FETCHED_WITH,
    )


def bundle(**kwargs: Any) -> dict[str, Any]:
    """Files only unless ``live=`` is given: the default run fetches nothing."""
    kwargs.setdefault("triggers", [("trigger.json", trigger())])
    kwargs.setdefault("intel", False)
    return strategic_reconcile.evidence_bundle(**kwargs)


def proven(**kwargs: Any) -> dict[str, Any]:
    """A bundle whose trigger GitHub (stubbed) confirms: the trigger item is ``implemented``."""
    kwargs.setdefault("live", live())
    return bundle(**kwargs)


def by_ref(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["ref"]: item for item in document["items"]}


def by_tail(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["ref"].partition("#")[2]: item for item in document["items"]}


def test_the_fixture_revision_is_structure_valid() -> None:
    verdict = strategic_plan.check_graph(
        graph(),
        strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA),
        strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA),
    )
    assert verdict["findings"] == []


def test_the_digests_are_the_one_shared_implementation() -> None:
    assert strategic_reconcile.semantic_digest is pw.semantic_digest
    assert strategic_reconcile.canonical_json is pw.canonical_json


# =========================================================================== evidence


ITEM_KEYS = {
    "ref",
    "digest",
    "source",
    "subject_refs",
    "context_refs",
    "rung",
    "source_claim",
    "provenance",
    "claim_status",
    "statement",
}


def test_a_trigger_file_is_a_claim_and_proves_no_rung() -> None:
    document = bundle()
    assert document["schema"] == "l9.planner-evidence/v1"
    assert document["mode"] == "files_only"
    assert document["authority_effect"] == "none"
    (item,) = document["items"]
    source = trigger()["trigger_source"]
    assert (item["ref"], item["digest"]) == (source["ref"], source["digest"])
    assert item["source"] == {"kind": "merged_pull_request", "locator": source["change_ref"]}
    assert item["rung"] == "UNKNOWN"
    assert item["source_claim"]["rung"] == "implemented"
    assert item["provenance"] == "caller_supplied_file"
    assert item["claim_status"] == "observed"
    assert item["subject_refs"] == []  # the repository is context, never a subject
    assert item["context_refs"] == ["repo:Quantum-L9/Cursor-Governance"]
    assert set(item) == ITEM_KEYS


def test_implemented_is_proved_only_by_github_answering_what_the_file_says() -> None:
    calls: list[str] = []
    document = bundle(live=live(calls=calls))
    assert document["mode"] == "live"
    assert calls == [PULL_PATH, REPO_PATH]
    (item,) = document["items"]
    assert item["rung"] == "implemented"
    assert item["provenance"] == "fetched_in_process"
    assert item["fetched_at"] == FETCHED_AT
    assert item["publisher"] == {
        "source": "GitHub REST",
        "fetched_with": FETCHED_WITH,
        "request": f"GET {PULL_PATH}",
        "repository": "Quantum-L9/Cursor-Governance",
        "pull_request": 2122,
        "head_sha": HEAD,
        "merge_commit_sha": MERGE,
        "base_ref": "main",
        "merged_at": "2026-12-14T12:51:11Z",
        "default_branch": "main",
    }
    assert "live_check" not in item and "rung_reason" not in item
    assert document["unavailable_sources"] == []


@pytest.mark.parametrize(
    ("answer", "fields"),
    [
        (pull(merged=False), ["merged"]),
        (pull(head={"sha": "a" * 40}), ["head_sha"]),
        (pull(merge_commit_sha="b" * 40), ["merge_commit_sha"]),
        (
            pull(merged=False, head=None, merge_commit_sha=None),
            ["merged", "head_sha", "merge_commit_sha"],
        ),
    ],
)
def test_a_trigger_file_github_does_not_confirm_is_contradicted(
    answer: dict[str, Any], fields: list[str]
) -> None:
    (item,) = bundle(live=live(pulls={PULL_PATH: answer}))["items"]
    assert (item["rung"], item["claim_status"]) == ("UNKNOWN", "contradicted")
    assert item["provenance"] == "caller_supplied_file"
    assert item["rung_reason"] == "FILE_DISAGREES_WITH_PUBLISHER"
    assert item["live_check"]["outcome"] == "FILE_DISAGREES_WITH_PUBLISHER"
    assert item["live_check"]["fields"] == fields
    assert item["live_check"]["publisher"]["fetched_with"] == FETCHED_WITH
    assert "publisher" not in item


def test_a_pull_merged_into_another_branch_is_not_implemented() -> None:
    """GitHub's own base and default branch decide: a merge into a side branch ships nothing."""
    side = pull(base={"ref": "release/9"})
    # The file says the same as GitHub: nothing disagrees, and still no rung.
    filed = strategic_reconcile.trigger_source(side, GOVERNANCE_REPO)
    (item,) = bundle(triggers=[("t.json", filed)], live=live(pulls={PULL_PATH: side}))["items"]
    assert (item["rung"], item["rung_reason"]) == ("UNKNOWN", "MERGED_TO_NON_DEFAULT_BASE")
    assert (item["claim_status"], item["provenance"]) == ("observed", "caller_supplied_file")
    assert item["live_check"]["outcome"] == "MERGED_TO_NON_DEFAULT_BASE"
    assert item["live_check"]["publisher"]["base_ref"] == "release/9"
    assert item["live_check"]["publisher"]["default_branch"] == "main"
    assert "publisher" not in item and "fetched_at" not in item
    # The file claims main; GitHub says the side branch. GitHub's value is the one used.
    (lying,) = bundle(live=live(pulls={PULL_PATH: side}))["items"]
    assert (lying["rung"], lying["rung_reason"]) == ("UNKNOWN", "MERGED_TO_NON_DEFAULT_BASE")
    assert lying["live_check"]["outcome"] == "FILE_DISAGREES_WITH_PUBLISHER"
    assert lying["live_check"]["fields"] == ["base_ref"]
    # The default branch is whatever the repository answer names, not a literal "main".
    trunk = live(pulls={PULL_PATH: side}, repositories={REPO_PATH: {"default_branch": "release/9"}})
    (shipped,) = bundle(triggers=[("t.json", filed)], live=trunk)["items"]
    assert shipped["rung"] == "implemented"
    assert shipped["publisher"]["default_branch"] == "release/9"
    # Such an item seeds no closure either.
    result = closure(evidence=bundle(live=live(pulls={PULL_PATH: side})))
    assert result["status"] == "REFUSED"
    assert result["reasons"] == [
        f"TRIGGER_NOT_PROVEN: {TRIGGER_REF}: MERGED_TO_NON_DEFAULT_BASE",
        "NO_TRIGGER_SOURCES",
    ]


def test_a_file_that_disagrees_with_github_is_reported_and_githubs_value_wins() -> None:
    """The base ref and the merge time compared are the fetched ones, never the file's."""
    filed = strategic_reconcile.trigger_source(
        pull(base={"ref": "release/9"}, merged_at="2020-01-01T00:00:00Z"), GOVERNANCE_REPO
    )
    assert strategic_reconcile.trigger_is_valid(filed)
    (item,) = bundle(triggers=[("t.json", filed)], live=live())["items"]
    assert item["rung"] == "implemented"  # GitHub: merged into main, the default branch
    assert item["claim_status"] == "observed"
    assert item["live_check"]["outcome"] == "FILE_DISAGREES_WITH_PUBLISHER"
    assert item["live_check"]["fields"] == ["base_ref", "merged_at"]
    assert (item["publisher"]["base_ref"], item["publisher"]["merged_at"]) == (
        "main",
        "2026-12-14T12:51:11Z",
    )


@pytest.mark.parametrize(
    "repositories",
    [{}, {REPO_PATH: {"name": "Cursor-Governance"}}, {REPO_PATH: ["not", "an", "object"]}],
)
def test_without_githubs_default_branch_nothing_is_implemented(repositories: Any) -> None:
    document = bundle(live=live(repositories=repositories))
    (item,) = document["items"]
    assert (item["rung"], item["provenance"]) == ("UNKNOWN", "caller_supplied_file")
    (row,) = document["unavailable_sources"]
    assert row["reason"].startswith("LIVE_FETCH_FAILED")


def test_a_failed_fetch_leaves_the_claim_unproved_and_says_so() -> None:
    for fetchers in (live(failing=(PULL_PATH,)), live(pulls={PULL_PATH: ["not", "an", "object"]})):
        document = bundle(live=fetchers)
        (item,) = document["items"]
        assert (item["rung"], item["claim_status"]) == ("UNKNOWN", "observed")
        (missing,) = document["unavailable_sources"]
        assert missing["kind"] == "merged_pull_request"
        assert missing["locator"] == TRIGGER_REF
        assert missing["reason"].startswith("LIVE_FETCH_FAILED")


def test_a_file_that_is_not_a_trigger_is_an_unavailable_source_not_an_item() -> None:
    tampered = trigger()
    tampered["evidence"]["merged"] = False
    document = bundle(triggers=[("bad.json", tampered), ("gone.json", None)])
    assert document["items"] == []
    assert document["unavailable_sources"] == [
        {"kind": "merged_pull_request", "locator": "bad.json", "reason": "TRIGGER_INVALID"},
        {"kind": "merged_pull_request", "locator": "gone.json", "reason": "TRIGGER_INVALID"},
    ]


def test_state_is_cited_by_locator_with_a_fixed_statement_and_never_raises_a_rung() -> None:
    """Agent-reported progress (lane state, PR state, even a readiness claim) is not a rung."""
    document = bundle(triggers=[], state=state_snapshot())
    statements = {
        item["ref"].partition("|")[2].partition("@")[0]: item for item in document["items"]
    }
    assert {key: item["statement"] for key, item in statements.items()} == {
        "lane.L1": "State holds a lane record; it reports a blocker.",
        "ledger": "State holds a ledger record with open items.",
        "campaign": "State holds a campaign record with no pending decisions.",
        "session": "State holds a session record.",
        "reservations": "State holds a reservations record with live reservations.",
    }
    for item in document["items"]:
        assert item["ref"] == item["source"]["locator"]
        assert item["ref"].startswith("state:")
        assert item["source"]["kind"] == "state_revision"
        assert (item["rung"], item["claim_status"]) == ("UNKNOWN", "observed")
        assert (item["source_claim"], item["subject_refs"]) == (None, [])
    # Context comes from the locator's own scope and object id, not from the payload.
    assert statements["lane.L1"]["context_refs"] == ["campaign:c1", "lane:c1/L1"]
    assert statements["session"]["context_refs"] == ["session:session_a"]
    assert statements["reservations"]["context_refs"] == ["repo:Quantum-L9/Cursor-Governance"]


def test_no_state_payload_text_reaches_the_bundle_or_its_persistable_form() -> None:
    snapshot = state_snapshot(
        status="PARTIAL",
        reasons=[f"a reason that quotes {STATE_PAYLOAD}"],
    )
    assert STATE_PAYLOAD in json.dumps(snapshot)
    document = bundle(state=snapshot)
    assert len(document["items"]) == 6
    assert STATE_PAYLOAD not in json.dumps(document)
    assert "deployed and operational" not in json.dumps(document)


def test_the_persistable_bundle_carries_refs_digests_sources_rungs_and_no_free_text() -> None:
    health = cc_snapshot({"health": [_deployments(deployment("l9-state"))]})
    document = bundle(
        state=state_snapshot(),
        cc_snapshots=[("gone.md", None)],
        live=live(snapshots={"now": health}),
    )
    persistable = document["persistable"]
    assert persistable["schema"] == "l9.planner-evidence-record/v1"
    assert persistable["authority_effect"] == "none"
    assert len(persistable["items"]) == len(document["items"])
    allowed = (ITEM_KEYS - {"statement"}) | {"fetched_at", "publisher"}
    for row in persistable["items"]:
        assert set(row) <= allowed
        assert {"ref", "digest", "source", "rung", "source_claim", "provenance"} <= set(row)
    assert "statement" not in json.dumps(persistable)
    assert [row["reason"] for row in persistable["unavailable_sources"]] == ["EXPORT_UNREADABLE"]
    assert {row["rung"] for row in persistable["items"]} == {"implemented", "deployed", "UNKNOWN"}


def test_a_partial_or_unavailable_state_snapshot_is_recorded_as_unavailable() -> None:
    partial = state_snapshot(
        status="PARTIAL",
        reasons=["FORBIDDEN: l9.cto.repo/o/r|reservations (state:SCOPE_FORBIDDEN)"],
        absent=[
            {
                "scope": "l9.cto.repo/o/r",
                "object": "reservations",
                "outcome": "FORBIDDEN",
                "detail": "state:SCOPE_FORBIDDEN",
            },
            {"scope": "l9.session/s", "object": "session", "outcome": "NOT_FOUND", "detail": ""},
        ],
    )
    document = bundle(triggers=[], state=partial)
    kinds = [(row["kind"], row["reason"][:9]) for row in document["unavailable_sources"]]
    assert kinds == [("state", "PARTIAL: "), ("state_revision", "FORBIDDEN")]
    assert len(document["items"]) == 5  # what was read is still cited
    down = bundle(
        triggers=[], state={"schema": "l9.planner-state-snapshot/v1", "status": "STATE_UNAVAILABLE"}
    )
    assert down["items"] == []
    assert down["unavailable_sources"][0]["reason"].startswith("STATE_UNAVAILABLE")
    wrong = bundle(triggers=[], state={"schema": "something/else"})
    assert wrong["unavailable_sources"][0]["reason"].startswith("NOT_A_STATE_SNAPSHOT")


def _deployments(*rows: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return observation("health.deployments", detail={"rows": list(rows)}, **extra)


def _receipts(*rows: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return observation("exec.conformance", detail={"receipts": list(rows)}, **extra)


def _health_views() -> dict[str, list[dict[str, Any]]]:
    return {
        "health": [
            _deployments(
                deployment("merge-commit"),
                deployment("contains-it", commit=LATER),
                deployment("behind-it", commit="b" * 40),
                deployment("staging", environment="staging"),
                deployment("other-repo", repository="Quantum-L9/l9-state"),
                deployment("failed", outcome="failure"),
                deployment("", outcome="success"),
            ),
            observation("health.services", readiness={"rung": "operational", "basis_ref": "x:1"}),
            observation("health.security", state="unavailable"),
            observation("health.workflows", state="not_applicable", value=None),
        ]
    }


def _executive_views() -> dict[str, list[dict[str, Any]]]:
    return {
        "executive": [
            _receipts(
                receipt("l9.state", source_revision=MERGE),
                receipt("l9.later", source_revision=LATER),
                receipt("l9.unbound"),
                receipt("l9.unstated", source_revision=None),
                receipt(
                    "l9.gate",
                    source_revision=MERGE,
                    verification="not verified (read over GitHub)",
                ),
                receipt(
                    "l9.memory",
                    source_revision=MERGE,
                    evidence_grade="candidate_authority_rehearsal",
                ),
                receipt("l9.deploy", source_revision=MERGE, overall_verdict="unresolved"),
                state="partial",
            )
        ]
    }


def _cc_views() -> dict[str, list[dict[str, Any]]]:
    return {**_health_views(), **_executive_views()}


def _fetched(**kwargs: Any) -> dict[str, Any]:
    """Live mode over stubbed publishers: the pull request, and both Command Center windows."""
    kwargs.setdefault(
        "snapshots",
        {
            "now": {"snapshot": cc_snapshot(_health_views()), "freshness": {"stale": True}},
            "today": cc_snapshot(_executive_views(), kind="today"),
        },
    )
    kwargs.setdefault("compare", {LATER: "ahead", "b" * 40: "behind"})
    return bundle(live=live(**kwargs))


def test_a_command_center_file_states_claims_and_proves_no_rung() -> None:
    """Sealed and real-shaped, and still a file: every rung stays UNKNOWN."""
    document = bundle(triggers=[], cc_snapshots=[("snapshot.json", cc_snapshot(_cc_views()))])
    assert {item["rung"] for item in document["items"]} == {"UNKNOWN"}
    assert {item["provenance"] for item in document["items"]} == {"caller_supplied_file"}
    claims = {tail: item["source_claim"] for tail, item in by_tail(document).items()}
    deployed = {tail for tail, claim in claims.items() if claim and claim["rung"] == "deployed"}
    assert deployed == {
        f"health/health.deployments/{name}/production"
        for name in ("merge-commit", "contains-it", "behind-it", "other-repo")
    }
    qualified = [tail for tail, claim in claims.items() if claim and claim["rung"] == "qualified"]
    assert sorted(tail.split("/")[2] for tail in qualified) == [
        "l9.later",
        "l9.state",
        "l9.unbound",
        "l9.unstated",
    ]
    assert claims["health/health.services"] is None  # an invented field is not a claim either
    reasons = sorted((row["kind"], row["reason"][:11]) for row in document["unavailable_sources"])
    assert reasons == [
        ("command_center_observation", "unavailable"),
        ("command_center_record", "RECORD_UNRE"),
    ]


def test_deployed_is_proved_only_by_a_fetched_production_row_that_contains_the_merge() -> None:
    calls: list[str] = []
    items = by_tail(_fetched(calls=calls))
    row = items["health/health.deployments/merge-commit/production"]
    assert (row["rung"], row["provenance"]) == ("deployed", "fetched_in_process")
    assert row["fetched_at"] == FETCHED_AT
    assert row["subject_refs"] == sorted([TRIGGER_REF, trigger()["trigger_source"]["change_ref"]])
    assert row["context_refs"] == ["deployment:merge-commit/production", f"repo:{GOVERNANCE_REPO}"]
    assert row["publisher"]["linkage"] == [
        {"pull_request": TRIGGER_REF, "basis": "its commit is the merge commit"}
    ]
    assert row["publisher"]["commit"] == MERGE
    assert row["publisher"]["linkage_fetched_with"] == FETCHED_WITH
    contains = items["health/health.deployments/contains-it/production"]
    assert contains["rung"] == "deployed"
    assert "ahead of the merge commit" in contains["publisher"]["linkage"][0]["basis"]
    # A later deployment of the same repository that does not contain the merge commit, a
    # staging deployment, another repository's and a failed run prove nothing.
    for name, env in (
        ("behind-it", "production"),
        ("staging", "staging"),
        ("other-repo", "production"),
        ("failed", "production"),
    ):
        other = items[f"health/health.deployments/{name}/{env}"]
        assert other["rung"] == "UNKNOWN", name
        assert other["subject_refs"] == [], name
        assert "publisher" not in other, name
    behind = items["health/health.deployments/behind-it/production"]
    assert behind["rung_reason"] == "DEPLOYMENT_ROW_NOT_BOUND_TO_SUBJECT"
    assert "rung_reason" not in items["health/health.deployments/failed/production"]
    assert items["health/health.deployments/staging/staging"]["source_claim"] is None
    assert (
        items["health/health.deployments/behind-it/production"]["source_claim"]["rung"]
        == "deployed"
    )
    compared = [call for call in calls[: calls.index("cc:today")] if "/compare/" in call]
    assert compared == [
        f"repos/{GOVERNANCE_REPO}/compare/{MERGE}...{LATER}",
        f"repos/{GOVERNANCE_REPO}/compare/{MERGE}...{'b' * 40}",
    ]  # never for another repository's row
    assert "cc:now" in calls and "cc:today" in calls


def _receipt_row(items: dict[str, dict[str, Any]], product: str) -> dict[str, Any]:
    (row,) = [i for t, i in items.items() if t.startswith(f"executive/exec.conformance/{product}/")]
    return row


def test_qualified_is_proved_only_by_a_verified_pass_bound_to_the_merge() -> None:
    """A verified canonical pass qualifies the change only when its source revision is, or by
    GitHub's compare contains, the merge commit GitHub confirmed."""
    calls: list[str] = []
    items = by_tail(_fetched(calls=calls))
    qualified = [tail for tail, item in items.items() if item["rung"] == "qualified"]
    assert sorted(tail.split("/")[2] for tail in qualified) == ["l9.later", "l9.state"]
    subject = sorted([TRIGGER_REF, trigger()["trigger_source"]["change_ref"]])
    row = _receipt_row(items, "l9.state")
    assert row["provenance"] == "fetched_in_process"
    assert row["publisher"]["product"] == "l9.state"
    assert row["publisher"]["source_revision"] == MERGE
    assert row["subject_refs"] == subject
    assert row["publisher"]["linkage"] == [
        {"pull_request": TRIGGER_REF, "basis": "its commit is the merge commit"}
    ]
    later = _receipt_row(items, "l9.later")
    assert later["subject_refs"] == subject
    assert "ahead of the merge commit" in later["publisher"]["linkage"][0]["basis"]
    # A verified canonical pass of some other revision says nothing about this change.
    for product in ("l9.unbound", "l9.unstated"):
        unbound = _receipt_row(items, product)
        assert unbound["rung"] == "UNKNOWN", product
        assert unbound["rung_reason"] == "CONFORMANCE_ROW_NOT_BOUND_TO_SUBJECT", product
        assert unbound["source_claim"]["rung"] == "qualified", product
        assert unbound["subject_refs"] == [] and "publisher" not in unbound, product
    # A row the publisher does not mark verified, canonical and passing states nothing,
    # even at the merge commit itself.
    for product in ("l9.gate", "l9.memory", "l9.deploy"):
        other = _receipt_row(items, product)
        assert other["rung"] == "UNKNOWN", product
        assert other["source_claim"] is None and "rung_reason" not in other, product
    compared = [call for call in calls[calls.index("cc:today") :] if "/compare/" in call]
    assert compared == [
        f"repos/{GOVERNANCE_REPO}/compare/{MERGE}...{LATER}",
        f"repos/{GOVERNANCE_REPO}/compare/{MERGE}...{'e' * 40}",
    ]  # the unverified rows and the row with no revision are never compared
    for tail in (
        "health/health.deployments",
        "health/health.services",
        "executive/exec.conformance",
    ):
        assert items[tail]["rung"] == "UNKNOWN"  # observations and their text prove nothing


def test_a_conformance_row_is_never_qualified_without_a_confirmed_merge() -> None:
    for fetchers in ({"pulls": {PULL_PATH: pull(merged=False)}}, {"failing": (PULL_PATH,)}):
        row = _receipt_row(by_tail(_fetched(**fetchers)), "l9.state")
        assert (row["rung"], row["rung_reason"]) == (
            "UNKNOWN",
            "CONFORMANCE_ROW_NOT_BOUND_TO_SUBJECT",
        )


def test_the_same_repository_is_not_the_same_change() -> None:
    """Without a pull request GitHub confirmed, no deployment row is tied to anything."""
    for fetchers in (
        {"pulls": {PULL_PATH: pull(merged=False)}},
        {"failing": (PULL_PATH,)},
        {"failing": (f"repos/{GOVERNANCE_REPO}/compare/",), "pulls": None},
    ):
        items = by_tail(_fetched(**fetchers))
        rungs = {
            t: i["rung"] for t, i in items.items() if t.startswith("health/health.deployments/")
        }
        expected = {tail: "UNKNOWN" for tail in rungs}
        if "pulls" in fetchers and fetchers["pulls"] is None:
            expected["health/health.deployments/merge-commit/production"] = "deployed"
        assert rungs == expected
    document = _fetched(failing=(f"repos/{GOVERNANCE_REPO}/compare/",))
    reasons = [row["reason"].partition(":")[0] for row in document["unavailable_sources"]]
    assert reasons.count("LINKAGE_FETCH_FAILED") == 4  # two deployment rows, two receipts
    untriggered = bundle(triggers=[], live=live(snapshots={"now": cc_snapshot(_health_views())}))
    assert {item["rung"] for item in untriggered["items"]} == {"UNKNOWN"}


def test_staleness_is_read_from_the_sealed_generated_at_never_from_a_wrapper() -> None:
    sealed = cc_snapshot(_health_views())  # generated 10:00; "now" is stale after 35 minutes
    lying = {"snapshot": sealed, "freshness": {"stale": False, "reasons": []}}
    document = bundle(live=live(snapshots={"now": lying}, now="2026-12-24T11:00:00Z"))
    (stale,) = [row for row in document["unavailable_sources"] if row["kind"] == "command_center"]
    assert (stale["kind"], stale["locator"], stale["reason"]) == (
        "command_center",
        "now",
        "SNAPSHOT_STALE",
    )
    assert "not one of that client's named readers" in stale["note"]
    assert "obligation for the client's owner" in stale["note"]
    row = by_tail(document)["health/health.deployments/merge-commit/production"]
    assert (row["rung"], row["claim_status"]) == ("UNKNOWN", "hypothesized")
    fresh = {"snapshot": sealed, "freshness": {"stale": True, "reasons": ["a wrapper says so"]}}
    row = by_tail(bundle(live=live(snapshots={"now": fresh})))[
        "health/health.deployments/merge-commit/production"
    ]
    assert row["rung"] == "deployed"
    undated = cc_snapshot(_health_views(), generated_at="soon")
    document = bundle(live=live(snapshots={"now": undated}))
    assert {item["rung"] for item in document["items"]} == {"implemented", "UNKNOWN"}


def test_a_fetch_that_fails_or_answers_something_else_is_recorded_and_proves_nothing() -> None:
    sealed = cc_snapshot(_health_views())
    forged = json.loads(json.dumps(sealed))
    forged["views"]["health"][0]["detail"]["rows"].append(deployment("invented"))
    broken = cc_snapshot({"health": [observation("health.security", state="unavailable", value=3)]})
    answers = {
        "now": strategic_reconcile.FetchFailed("Unavailable: Command Center is unreachable"),
        "1h": strategic_reconcile.FetchFailed(strategic_reconcile.SNAPSHOT_FETCH_NOT_AVAILABLE),
        "today": sealed,  # sealed, but the "now" window: not what was asked for
        "7d": forged,
        "30d": cc_snapshot_export(sealed),
    }
    document = bundle(live=live(snapshots=answers))
    assert [item["rung"] for item in document["items"]] == ["implemented"]
    reasons = {row["locator"]: row["reason"] for row in document["unavailable_sources"]}
    assert reasons["now"].startswith("LIVE_FETCH_FAILED: Unavailable")
    assert reasons["1h"] == "SNAPSHOT_FETCH_NOT_AVAILABLE_IN_CLIENT"
    assert reasons["today"] == "EXPORT_UNVERIFIABLE: not the window that was asked for"
    assert reasons["7d"] == "EXPORT_UNVERIFIABLE: digest or integrity does not recompute"
    assert reasons["30d"].startswith("EXPORT_UNVERIFIABLE")
    assert {row["kind"] for row in document["unavailable_sources"]} == {"command_center"}
    document = bundle(live=live(snapshots={"now": broken}))
    assert document["unavailable_sources"][0]["reason"].endswith(
        "breaks the service's content rules"
    )


def test_operational_consumed_and_value_are_unreachable_from_every_source() -> None:
    rungs = bundle()["rungs"]
    assert sorted(rungs["reachable_only_live"]) == ["deployed", "implemented", "qualified"]
    assert rungs["unreachable"] == ["operational", "consumed", "demonstrated_value"]
    everything = _fetched()
    assert {item["rung"] for item in everything["items"]} == {
        "implemented",
        "deployed",
        "qualified",
        "UNKNOWN",
    }


def _forged_snapshot() -> dict[str, Any]:
    """The reviewer's forgery: hand-written, self-consistent, sealed with two unkeyed sha256."""
    snapshot: dict[str, Any] = {
        "schema": "l9.command-center-snapshot.v1",
        "generated_at": "2020-01-01T00:00:00Z",
        "window": {"kind": "now"},
        "views": {
            "health": [_deployments(deployment("anything", url="https://example.invalid/run/1"))],
            "executive": [_receipts(receipt("anything"))],
        },
    }
    snapshot["digest"] = _sha({k: v for k, v in snapshot.items() if k != "generated_at"})
    snapshot["integrity"] = _sha(snapshot)
    return snapshot


def _handwritten_trigger() -> dict[str, Any]:
    """A trigger nobody fetched: valid by its own digest, about a pull request that never merged."""
    return strategic_reconcile.trigger_source(pull(number=424242), GOVERNANCE_REPO)


def test_a_forged_snapshot_and_a_hand_written_trigger_rank_nothing() -> None:
    """Files are claims. Neither raises a rung, and nothing becomes newly eligible from them."""
    forged, written = _forged_snapshot(), _handwritten_trigger()
    assert strategic_reconcile.cc_snapshot_sealed(forged)  # self-consistent is not authentic
    evidence = bundle(
        triggers=[("trigger.json", trigger()), ("written.json", written)],
        cc_snapshots=[("forged.json", forged)],
    )
    assert {item["rung"] for item in evidence["items"]} == {"UNKNOWN"}
    claimed = {item["source_claim"]["rung"] for item in evidence["items"] if item["source_claim"]}
    assert claimed == {"implemented", "deployed", "qualified"}
    record = by_tail(evidence)["health/health.deployments/anything/production"]
    cited = graph(C1=[TRIGGER_REF, record["ref"], written["trigger_source"]["ref"]])
    for rung in ("implemented", "deployed", "qualified"):
        for refs in ([], [record["ref"]]):
            result = closure(
                retrieval=retrieval(revision=cited),
                evidence=evidence,
                satisfied_at=rung,
                trigger_refs=refs,
            )
            # A claim seeds no closure at all: nothing is affected, eligible or unnecessary.
            assert result["status"] == "REFUSED", (rung, refs)
            assert any(r.startswith("TRIGGER_IS_A_CLAIM") for r in result["reasons"])
            assert not {"closure", "newly_eligible", "possibly_unnecessary"} & set(result)
    # In live mode GitHub does not know the hand-written pull request: still nothing.
    checked = bundle(triggers=[("written.json", written)], live=live())
    assert [item["rung"] for item in checked["items"]] == ["UNKNOWN"]
    assert closure(evidence=checked)["status"] == "REFUSED"


def test_a_bundle_read_back_from_a_file_is_claims_only() -> None:
    fetched = proven()
    assert closure(evidence=fetched)["newly_eligible"][0]["ref"] == "C5"
    read_back = strategic_reconcile.claims_only(json.loads(json.dumps(fetched)))
    (item,) = read_back["items"]
    assert (item["rung"], item["provenance"]) == ("UNKNOWN", "caller_supplied_file")
    assert item["claim_status"] == "hypothesized"
    assert item["source_claim"] == {
        "rung": "implemented",
        "claim_status": "observed",
        "basis": "stated by an evidence bundle file",
    }
    assert not {"publisher", "fetched_at", "live_check", "rung_reason"} & set(item)
    assert closure(evidence=read_back)["status"] == "REFUSED"
    # Editing a file so that it says "fetched" changes nothing, with or without claims_only:
    # a bundle this process did not build is demoted before anything reads it.
    edited = json.loads(json.dumps(fetched))
    edited["items"][0].update(rung="demonstrated_value", provenance="fetched_in_process")
    for evidence in (edited, strategic_reconcile.claims_only(edited)):
        result = closure(evidence=evidence, satisfied_at="implemented")
        assert result["status"] == "REFUSED"
        assert result["reasons"] == [
            f"TRIGGER_IS_A_CLAIM: {TRIGGER_REF} was not fetched in this process (--live)",
            "NO_TRIGGER_SOURCES",
        ]


def _handwritten_item(ref: str, claim_status: str, subject_refs: list[str]) -> dict[str, Any]:
    """An item nobody fetched, dressed as if a live check had produced it."""
    return {
        "ref": ref,
        "digest": "sha256:" + "9" * 64,
        "source": {"kind": "command_center_observation", "locator": ref},
        "subject_refs": subject_refs,
        "context_refs": [],
        "rung": "deployed",
        "source_claim": None,
        "provenance": "fetched_in_process",
        "claim_status": claim_status,
        "statement": "written by hand",
        "live_check": {"outcome": "FILE_DISAGREES_WITH_PUBLISHER", "fields": ["merged"]},
        "fetched_at": FETCHED_AT,
        "publisher": {"source": "GitHub REST"},
    }


def test_a_hand_written_contradiction_in_a_bundle_file_moves_nothing() -> None:
    """Review reproduction: ``claim_status: contradicted, subject_refs: [G1, C4]`` in a bundle
    file once printed G1 and C4 as possibly unnecessary."""
    written = json.loads(json.dumps(proven()))
    written["items"].append(_handwritten_item("cc:hand#written", "contradicted", ["G1", "C4"]))
    demoted = strategic_reconcile.claims_only(written)
    assert [item["claim_status"] for item in demoted["items"]] == ["hypothesized"] * 2
    assert demoted["items"][1]["source_claim"]["claim_status"] == "contradicted"
    assert not {"live_check", "publisher", "fetched_at"} & set(demoted["items"][1])
    for evidence in (written, demoted):
        result = closure(evidence=evidence)
        assert result["status"] == "REFUSED"
        assert "possibly_unnecessary" not in result and "closure" not in result
    # Beside a trigger GitHub confirmed in this process, a contradiction that no in-process
    # check made (a file's own word) is a row labelled as a claim: it marks nothing.
    conflict = observation("exec.assurance", state="conflicting", conflicts=[{"source": "a"}])
    sealed = cc_snapshot({"executive": [conflict]})
    ref = f"cc:{sealed['digest']}#executive/exec.assurance"
    filed = proven(cc_snapshots=[("s.json", sealed)])
    assert by_ref(filed)[ref]["claim_status"] == "contradicted"
    assert by_ref(filed)[ref]["provenance"] == "caller_supplied_file"
    result = closure(
        retrieval=retrieval(revision=graph(T1=[ref], G1=[ref], C4=[ref])), evidence=filed
    )
    assert result["status"] in ("DERIVED", "DERIVED_DIGEST_UNBOUND")
    reasons = {row["ref"]: row["reason"] for row in result["possibly_unnecessary"]}
    assert "contradicting_evidence" not in reasons.values()
    assert [row["ref"] for row in result["newly_eligible"]] == ["C5"]  # unchanged by the claim


def test_a_hand_written_observed_item_named_as_a_trigger_seeds_no_closure() -> None:
    """Review reproduction: such an item named by ``--trigger-ref`` once gave ``affected: [C6]``."""
    written = json.loads(json.dumps(proven()))
    written["items"].append(_handwritten_item("cc:hand#written", "observed", ["C6"]))
    for evidence in (written, strategic_reconcile.claims_only(written)):
        result = closure(evidence=evidence, trigger_refs=["cc:hand#written"])
        assert result["status"] == "REFUSED"
        assert result["reasons"] == [
            "TRIGGER_IS_A_CLAIM: cc:hand#written was not fetched in this process (--live)",
            "NO_TRIGGER_SOURCES",
        ]
        assert "closure" not in result
    # A file claim carried in a bundle this process built is no trigger either.
    sealed = cc_snapshot(_health_views())
    filed = proven(cc_snapshots=[("s.json", sealed)])
    row = by_tail(filed)["health/health.deployments/merge-commit/production"]
    assert (row["claim_status"], row["provenance"]) == ("observed", "caller_supplied_file")
    result = closure(evidence=filed, trigger_refs=[row["ref"]])
    assert result["status"] == "REFUSED"
    assert result["reasons"][0].startswith(f"TRIGGER_IS_A_CLAIM: {row['ref']}")


def test_a_contradiction_github_itself_made_in_this_process_does_count() -> None:
    """The other side of the rule: a live check that contradicts a file is evidence."""
    denied = strategic_reconcile.trigger_source(pull(number=7), GOVERNANCE_REPO)
    ref = denied["trigger_source"]["ref"]
    fetchers = live(
        pulls={PULL_PATH: pull(), f"repos/{GOVERNANCE_REPO}/pulls/7": pull(number=7, merged=False)}
    )
    evidence = bundle(triggers=[("t.json", trigger()), ("denied.json", denied)], live=fetchers)
    item = by_ref(evidence)[ref]
    assert (item["claim_status"], item["provenance"]) == ("contradicted", "caller_supplied_file")
    assert item["live_check"]["outcome"] == "FILE_DISAGREES_WITH_PUBLISHER"
    revision = retrieval(revision=graph(T1=[ref]))
    # Named by default it is no trigger, and the refusal says what GitHub answered.
    refused = closure(retrieval=revision, evidence=evidence)
    assert refused["reasons"] == [f"TRIGGER_REF_NOT_OBSERVED: {ref} is contradicted"]
    result = closure(retrieval=revision, evidence=evidence, trigger_refs=[TRIGGER_REF])
    unnecessary = {row["ref"]: row["reason"] for row in result["possibly_unnecessary"]}
    assert unnecessary["T1"] == "contradicting_evidence"
    # The same rows read back from a file are claims again and mark nothing.
    read_back = closure(
        retrieval=revision, evidence=json.loads(json.dumps(evidence)), trigger_refs=[TRIGGER_REF]
    )
    assert read_back["status"] == "REFUSED" and "possibly_unnecessary" not in read_back


def _forged_triggers() -> dict[str, tuple[dict[str, Any], dict[str, Any], str]]:
    """The reviewer's two files (N1): what each says, what GitHub answers, and where."""
    six = pull(number=6, merged=False, merge_commit_sha=None, head={"sha": "3" * 40})
    return {
        # Gives a real merge commit to a pull request that never merged.
        "another pull request on a real merge commit": (
            strategic_reconcile.trigger_source(
                pull(number=6, head={"sha": "2" * 40}), GOVERNANCE_REPO
            ),
            six,
            f"repos/{GOVERNANCE_REPO}/pulls/6",
        ),
        "the right pull request with a wrong merge commit": (
            strategic_reconcile.trigger_source(pull(merge_commit_sha="9" * 40), GOVERNANCE_REPO),
            pull(),
            PULL_PATH,
        ),
    }


@pytest.mark.parametrize("name", [*_forged_triggers()])
@pytest.mark.parametrize("cited", [TRIGGER_REF, f"commit:{GOVERNANCE_REPO}@{MERGE}"])
def test_a_forged_trigger_file_contradicts_no_plan_node(name: str, cited: str) -> None:
    """C1 rests on the pull request GitHub confirms; a second, wrong file changes nothing."""
    forged, answer, path = _forged_triggers()[name]
    fetchers = live(pulls={PULL_PATH: pull(), path: answer})
    revision = retrieval(revision=graph(C1=[cited]))
    alone = closure(retrieval=revision, evidence=bundle(live=fetchers))
    assert [row["ref"] for row in alone["newly_eligible"]] == ["C5"]
    good, bad = ("good.json", trigger()), ("forged.json", forged)
    for triggers in ([good, bad], [bad, good]):  # whatever order the files come in
        evidence = bundle(triggers=triggers, live=fetchers)
        result = closure(retrieval=revision, evidence=evidence, trigger_refs=[TRIGGER_REF])
        for key in ("closure", "possibly_unnecessary", "newly_eligible", "superseded"):
            assert result[key] == alone[key], key
        assert "contradicting_evidence" not in json.dumps(result)


def test_an_unmerged_pull_request_contradicts_only_what_github_ties_to_it() -> None:
    """GitHub answers: pull request 6 is not merged, its head is 3…, its merge commit is null."""
    forged, answer, path = _forged_triggers()["another pull request on a real merge commit"]
    evidence = bundle(
        triggers=[("good.json", trigger()), ("forged.json", forged)],
        live=live(pulls={PULL_PATH: pull(), path: answer}),
    )
    for cited, counts in (
        (f"pr:{GOVERNANCE_REPO}#6@{'3' * 40}", True),  # the pull request GitHub answered about
        (f"commit:{GOVERNANCE_REPO}@{'3' * 40}", True),  # the head GitHub gave for it
        (f"commit:{GOVERNANCE_REPO}@{'2' * 40}", False),  # the head only the file gave
        (f"commit:{GOVERNANCE_REPO}@{MERGE}", False),  # the merge commit only the file gave
        (f"pr:{GOVERNANCE_REPO}#66@{'3' * 40}", False),  # another number
    ):
        result = closure(
            retrieval=retrieval(revision=graph(T1=[cited])),
            evidence=evidence,
            trigger_refs=[TRIGGER_REF],
        )
        named = {row["ref"]: row["reason"] for row in result["possibly_unnecessary"]}
        assert (named.get("T1") == "contradicting_evidence") is counts, cited


def test_a_subclass_of_a_minted_type_is_a_claim() -> None:
    """A subclass can skip the token, so exactly the minted types count (review, SR:459)."""

    class Verdict(strategic_reconcile._Retrieval):
        def __init__(self, document: dict[str, Any]) -> None:
            self.document = document

    class Absence(strategic_reconcile.RevisionRefused):
        def __init__(self, document: dict[str, Any]) -> None:
            self.document = document

    class Evidence(strategic_reconcile._InProcessEvidence):
        def __init__(self, document: dict[str, Any]) -> None:
            dict.__init__(self, document)

    for forged in (Verdict(retrieval_document()), Absence(retrieval_document("PROVEN_ABSENT"))):
        assert strategic_reconcile.verified_revision(forged) == (None, NOT_VERIFIED_HERE)
        verdict = strategic_reconcile.episode_refusal(forged, [trigger()])
        assert "PLAN_REVISION_NOT_VERIFIED" in verdict["reasons"]
        assert "plan_reading" not in verdict
    refused = closure(evidence=Evidence(dict(proven())))
    assert refused["reasons"][0].startswith("TRIGGER_IS_A_CLAIM")


def test_only_this_modules_own_bundle_builder_mints_in_process_evidence() -> None:
    assert isinstance(proven(), strategic_reconcile._InProcessEvidence)
    with pytest.raises(TypeError, match="only evidence_bundle mints"):
        strategic_reconcile._InProcessEvidence(dict(proven()), "fetched_in_process")
    with pytest.raises(TypeError, match="only _verified_revision mints"):
        strategic_reconcile._Retrieval(retrieval_document(), "VERIFIED")
    with pytest.raises(TypeError, match="only _verified_revision mints"):
        strategic_reconcile.RevisionRefused(retrieval_document("PROVEN_ABSENT"), "VERIFIED")
    # A copy is a plain mapping again, and ranks nothing.
    assert closure(evidence=dict(proven()))["status"] == "REFUSED"


def test_a_hand_written_file_with_a_wrong_digest_is_not_even_a_claim() -> None:
    sealed = cc_snapshot(_cc_views())
    forged = json.loads(json.dumps(sealed))
    forged["views"]["health"][0]["detail"]["rows"].append(deployment("l9-invented"))
    redated = {**sealed, "generated_at": "2026-12-25T10:00:00Z"}  # integrity covers the date
    unsealed = {k: v for k, v in sealed.items() if k not in ("digest", "integrity")}
    named = [("forged.json", forged), ("redated.json", redated), ("unsealed.json", unsealed)]
    document = bundle(triggers=[], cc_snapshots=named)
    assert document["items"] == []
    assert [row["locator"] for row in document["unavailable_sources"]] == [n for n, _ in named]
    for row in document["unavailable_sources"]:
        assert row["kind"] == "command_center_snapshot"
        assert row["reason"].startswith("EXPORT_UNVERIFIABLE")


def cc_snapshot_export(snapshot: dict[str, Any]) -> dict[str, Any]:
    return cc_export(snapshot)


def test_the_cc_export_hand_off_cannot_be_verified_so_it_is_not_even_a_claim() -> None:
    """``make cc-export`` quotes the snapshot digest but not the fields that digest covers."""
    export = cc_export(cc_snapshot(_cc_views()))
    document = bundle(triggers=[], cc_snapshots=[("export.json", export), ("export.md", None)])
    assert document["items"] == []
    reasons = [row["reason"].partition(":")[0] for row in document["unavailable_sources"]]
    assert reasons == ["EXPORT_UNVERIFIABLE", "EXPORT_UNREADABLE"]


def test_github_is_asked_over_rest_only_on_github_com_and_only_for_three_paths(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import subprocess

    seen: list[list[str]] = []
    environments: list[dict[str, str]] = []

    def run(argv: list[str], **kwargs: Any) -> Any:
        seen.append(argv)
        environments.append(kwargs["env"])
        return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(pull()), stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(strategic_reconcile.shutil, "which", lambda name: f"/resolved/bin/{name}")
    # Whatever this machine's gh is pointed at, the child is asked for github.com only.
    for name in strategic_reconcile.GH_HOST_OVERRIDES:
        monkeypatch.setenv(name, "ghe.example.invalid")
    monkeypatch.setenv("L9_UNRELATED_SETTING", "kept")
    assert set(strategic_reconcile.GH_HOST_OVERRIDES) >= {
        "GH_HOST",
        "GH_ENTERPRISE_TOKEN",
        "GITHUB_ENTERPRISE_TOKEN",
    }
    assert strategic_reconcile.github_rest(PULL_PATH)["number"] == 2122
    compare = f"repos/{GOVERNANCE_REPO}/compare/{MERGE}...{LATER}"
    strategic_reconcile.github_rest(compare)
    strategic_reconcile.github_rest(REPO_PATH)
    prefix = ["/resolved/bin/gh", "api", "--hostname", "github.com", "--method", "GET"]
    assert seen == [[*prefix, PULL_PATH], [*prefix, compare], [*prefix, REPO_PATH]]
    for environment in environments:
        assert not set(strategic_reconcile.GH_HOST_OVERRIDES) & set(environment)
        assert environment["L9_UNRELATED_SETTING"] == "kept"
    # The binary that answered is recorded beside the publisher of every GitHub answer.
    fetchers = strategic_reconcile.LiveFetchers()
    assert fetchers.github_fetched_with == "/resolved/bin/gh api --hostname github.com"
    for refused in (
        "graphql",
        "repos/o/r/pulls/1/merge",
        "repos/o/r/issues/1",
        "repos/o/r/",
        "repos/o",
        "user",
        "-X POST",
        "--hostname=evil.invalid",
    ):
        with pytest.raises(strategic_reconcile.FetchFailed, match="REST_PATH_REFUSED"):
            strategic_reconcile.github_rest(refused)
    assert len(seen) == 3  # a refused path starts no process
    monkeypatch.setattr(
        subprocess, "run", lambda argv, **_k: subprocess.CompletedProcess(argv, 1, "", "HTTP 404")
    )
    with pytest.raises(strategic_reconcile.FetchFailed, match="gh api exited 1"):
        strategic_reconcile.github_rest(PULL_PATH)
    monkeypatch.setattr(strategic_reconcile.shutil, "which", lambda _name: None)
    with pytest.raises(strategic_reconcile.FetchFailed, match="gh is not installed"):
        strategic_reconcile.github_rest(PULL_PATH)
    assert seen[3:] == []
    assert "gh (not found)" in strategic_reconcile.LiveFetchers().github_fetched_with


def test_the_command_center_is_reached_only_through_the_existing_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = strategic_reconcile._cc_client()  # loading the client opens no connection
    assert callable(real.fetch)  # the existing GET the live path relies on
    sealed = cc_snapshot(_health_views())
    asked: list[tuple[str, dict[str, Any]]] = []

    class Client:
        Unavailable = real.Unavailable
        RequestRefused = real.RequestRefused

        @staticmethod
        def fetch(path: str, arguments: dict[str, Any]) -> bytes:
            asked.append((path, arguments))
            if arguments["window"] == "7d":
                raise real.Unavailable("L9_COMMAND_CENTER_TOKEN is not bound on this surface")
            return json.dumps({"snapshot": sealed, "freshness": {"stale": False}}).encode()

    monkeypatch.setattr(strategic_reconcile, "_cc_client", lambda: Client)
    assert strategic_reconcile.command_center_snapshot("now")["snapshot"] == sealed
    assert asked == [("/api/snapshot", {"window": "now"})]
    with pytest.raises(strategic_reconcile.FetchFailed, match="Unavailable"):
        strategic_reconcile.command_center_snapshot("7d")
    monkeypatch.setattr(strategic_reconcile, "_cc_client", lambda: object())
    with pytest.raises(
        strategic_reconcile.FetchFailed, match="SNAPSHOT_FETCH_NOT_AVAILABLE_IN_CLIENT"
    ):
        strategic_reconcile.command_center_snapshot("now")


def _intel_index(tmp_path: Path) -> Path:
    def entry(date: str, findings: list[dict[str, str]]) -> dict[str, Any]:
        return {
            "date": date,
            "kind": "delta",
            "path": f"docs/progress-reports/{date}/cto-delta.yaml",
            "blob_sha": "e" * 40,
            "sections": ["signals"],
            "finding_ids": "stable",
            "findings": findings,
        }

    index = {
        "schema": "l9.intelligence-index/v1",
        "status": "advisory_non_admitted",
        "grants_permission": False,
        "entries": [
            entry("2026-12-20", [{"id": "OLD-1", "classification": "risk", "summary": "old"}]),
            entry(
                "2026-12-23",
                [{"id": "SIG-9", "classification": "opportunity", "summary": "State is deployed"}],
            ),
        ],
    }
    path = tmp_path / "intelligence-index.json"
    path.write_text(json.dumps(index), "utf-8")
    return path


INTEL_FINDING = "intel-finding:SIG-9@" + "e" * 40


def test_the_brief_index_is_read_through_its_own_reader_as_hypotheses(tmp_path: Path) -> None:
    document = bundle(triggers=[], intel=True, intel_index=_intel_index(tmp_path))
    refs = sorted(by_ref(document))
    assert refs == [
        INTEL_FINDING,
        "intel:docs/progress-reports/2026-12-23/cto-delta.yaml@" + "e" * 40,
    ]  # the newest brief only, as intelligence_index.latest selects it
    for item in document["items"]:
        assert (item["rung"], item["claim_status"]) == ("UNKNOWN", "hypothesized")
        assert item["source"]["kind"] == "executive_intelligence_brief"
    assert document["unavailable_sources"] == []


def test_an_unreadable_brief_index_is_recorded_never_dropped(tmp_path: Path) -> None:
    document = bundle(triggers=[], intel=True, intel_index=tmp_path / "absent.json")
    assert document["unavailable_sources"] == [
        {"kind": "executive_intelligence_brief", "reason": "INDEX_UNREADABLE: FileNotFoundError"}
    ]
    wrong = tmp_path / "index.json"
    wrong.write_text(json.dumps({"schema": "other"}), "utf-8")
    document = bundle(triggers=[], intel=True, intel_index=wrong)
    assert document["unavailable_sources"][0]["reason"] == "INDEX_UNREADABLE: ValueError"


def test_a_source_nobody_supplied_is_named_so_absence_is_not_read_as_empty() -> None:
    document = bundle(triggers=[])
    assert document["sources_not_supplied"] == [
        "merged_pull_request",
        "state_revision",
        "ceg_strategic_frontier",
        "executive_intelligence_brief",
        "command_center_snapshot",
    ]
    assert bundle(state=state_snapshot())["sources_not_supplied"] == [
        "ceg_strategic_frontier",
        "executive_intelligence_brief",
        "command_center_snapshot",
    ]


# --------------------------------------------------------------------------- CEG evidence


def ceg_reading(revision_ref: str | None = None, **overrides: Any) -> dict[str, Any]:
    """What ``planner_ceg.py frontier`` prints for a projection that matches the Plan."""
    document: dict[str, Any] = {
        "schema": "l9.planner-ceg-frontier/v1",
        "status": "OK",
        "tenant": "l9-ops",
        "match_direction": "strategic_frontier",
        "source": {"plan_revision_ref": revision_ref or graph()["revision_ref"]},
        "projection": {"status": "CURRENT"},
        "nodes": [
            {
                "node_ref": "T1",
                "score": 0.4,
                "dimensions": {"plan_leverage": 0.5, "capability_support": None},
            }
        ],
    }
    document.update(overrides)
    document["frontier_digest"] = pw.semantic_digest(
        {key: document[key] for key in ("source", "nodes", "projection")}
    )
    return document


def test_a_ceg_reading_gives_one_claim_per_node_and_never_a_rung() -> None:
    reading = ceg_reading()
    document = bundle(triggers=[], ceg=reading)
    (item,) = document["items"]
    revision, digest = graph()["revision_ref"], reading["frontier_digest"]
    assert item["ref"] == f"ceg:{revision}#T1@{digest}"
    assert item["source"] == {
        "kind": "ceg_strategic_frontier",
        "locator": f"ceg:l9-ops/strategic_frontier@{digest}",
    }
    assert (item["subject_refs"], item["context_refs"]) == (["T1"], [revision])
    assert (item["rung"], item["claim_status"]) == ("UNKNOWN", "hypothesized")
    assert "plan_leverage 0.5" in item["statement"]
    assert "capability_support not recorded" in item["statement"]
    assert "ceg_strategic_frontier" not in document["sources_not_supplied"]
    assert strategic_reconcile.evidence_problems(json.loads(json.dumps(document))) == []


@pytest.mark.parametrize(
    ("reading", "reason"),
    [
        ({"schema": "unreadable"}, "NOT_A_CEG_FRONTIER"),
        (ceg_reading(status="PARTIAL", projection={"status": "DRIFTED"}), "PARTIAL"),
        (ceg_reading(status="PARTIAL", projection={"status": "INCOMPLETE"}), "PARTIAL"),
        (ceg_reading(status="CEG_UNAVAILABLE", projection=None), "CEG_UNAVAILABLE"),
        (ceg_reading(status="FORBIDDEN", projection=None), "FORBIDDEN"),
        ({**ceg_reading(), "frontier_digest": "sha256:" + "0" * 64}, "CEG_FRONTIER_DIGEST"),
        ({**ceg_reading(), "nodes": []}, "CEG_FRONTIER_DIGEST"),
    ],
)
def test_a_ceg_reading_that_is_not_current_is_named_and_gives_nothing(
    reading: dict[str, Any], reason: str
) -> None:
    document = bundle(triggers=[], ceg=reading)
    assert document["items"] == []
    (row,) = document["unavailable_sources"]
    assert row["kind"] == "ceg_strategic_frontier" and row["reason"].startswith(reason)


def test_an_episode_may_cite_ceg_and_state_together(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    evidence = bundle(state=state_snapshot(), ceg=ceg_reading())
    cited = next(item["ref"] for item in evidence["items"] if item["ref"].startswith("ceg:"))
    observed = [
        {"ref": "o1", "statement": "T1 unblocks one node.", "source_refs": [cited, STATE_LOCATOR]}
    ]
    result = assemble(ws, evidence=evidence, reasoning=reasoning(observations=observed))
    assert result["status"] == "ASSEMBLED", result
    # A citation that no supplied source carries is still refused.
    result = assemble(ws, reasoning=reasoning(observations=observed))
    assert result["reasons"] == [f"OBSERVATION_SOURCE_UNKNOWN: o1 cites {cited}"]


def test_an_episode_refuses_what_ceg_computed_over_another_revision(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    evidence = bundle(ceg=ceg_reading("plan:l9@another"))
    result = assemble(ws, evidence=evidence)
    assert result["status"] == "REFUSED"
    assert result["reasons"] == ["CEG_FRONTIER_NOT_THIS_REVISION: plan:l9@another"]


def test_cli_evidence_reads_a_ceg_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "frontier.json"
    path.write_text(json.dumps(ceg_reading()), "utf-8")
    assert strategic_reconcile.main(["evidence", "--no-intel", "--ceg", str(path)]) == 0
    assert len(json.loads(capsys.readouterr().out)["items"]) == 1
    path.write_text("{", "utf-8")
    assert strategic_reconcile.main(["evidence", "--no-intel", "--ceg", str(path)]) == 0
    (row,) = json.loads(capsys.readouterr().out)["unavailable_sources"]
    assert row["reason"].startswith("NOT_A_CEG_FRONTIER")


def test_a_state_record_names_the_plan_node_its_campaign_recorded() -> None:
    snapshot = state_snapshot()
    served = {"plan_revision_ref": "plan:l9@r1", "node_ref": "T1", "graph_digest": "sha256:0"}
    snapshot["scopes"][0]["summary"]["plan_refs"] = [served]
    items = by_ref(bundle(triggers=[], state=snapshot))
    item = items[snapshot["scopes"][0]["state_ref"]]
    assert "plan:l9@r1#T1" in item["context_refs"]
    assert item["rung"] == "UNKNOWN", "an association is not progress"
    assert "T1" not in item["subject_refs"]


def test_two_records_with_one_ref_and_different_content_are_not_both_used() -> None:
    views = {"health": [observation("health.services"), observation("health.services", value=2)]}
    document = bundle(triggers=[], cc_snapshots=[("s.json", cc_snapshot(views))])
    assert len(document["items"]) == 1
    assert document["unavailable_sources"][0]["reason"].startswith("CONFLICTING_DUPLICATE_REF")


# =========================================================================== declared rules

#: The absent revision the Foundation candidate declares; here it is fixture data that the
#: code must READ from the projection, never a value the code knows.
ABSENT = {
    "meaning": "no_revision_of_the_plan_lineage_has_been_admitted",
    "revision_ref": "l9.strategic-plan-revision/absent@1",
    "graph_digest": "sha256:74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b",
}
EPISODE = "strategic_planning_episode_schema"
CLOSURE = "affected_strategic_closure_schema"
GRAPH = "strategic_plan_graph_schema"


def declare(
    monkeypatch: pytest.MonkeyPatch,
    rules: dict[str, list[str]],
    absent_revision: dict[str, Any] | None = None,
) -> None:
    """A test-only projection: the bound payloads declaring exactly *rules* of the F-1, F-2 and
    F-3 groups, so a refusal is exercised whether or not the bound projection lifts it."""
    real = strategic_plan.load_schema
    ruled = {
        EPISODE: {
            strategic_plan.EPISODE_DIGEST_RULE,
            strategic_reconcile.INAUGURAL_EPISODE_RULE,
            *strategic_reconcile.META_VIEW_RULES,
        },
        CLOSURE: {strategic_plan.CLOSURE_DIGEST_RULE},
        GRAPH: {strategic_plan.GRAPH_DIGEST_RULE},
    }

    def loader(name: str) -> dict[str, Any]:
        payload = json.loads(json.dumps(real(name)))
        kept = [r for r in payload.get("semantic_rules", []) if r not in ruled.get(name, ())]
        payload["semantic_rules"] = [*kept, *rules.get(name, [])]
        if name == GRAPH:
            payload["revision_rules"].pop("absent_revision", None)
        if name == GRAPH and absent_revision is not None:
            payload["revision_rules"]["absent_revision"] = absent_revision
        return payload

    monkeypatch.setattr(strategic_plan, "load_schema", loader)


def declare_all(monkeypatch: pytest.MonkeyPatch) -> None:
    """F-1, F-2 and F-3 as Foundation words them."""
    declare(
        monkeypatch,
        {
            EPISODE: [
                strategic_plan.EPISODE_DIGEST_RULE,
                strategic_reconcile.INAUGURAL_EPISODE_RULE,
                *strategic_reconcile.META_VIEW_RULES,
            ],
            CLOSURE: [strategic_plan.CLOSURE_DIGEST_RULE],
        },
        absent_revision=ABSENT,
    )


def test_the_rule_ids_are_the_foundation_candidates_exact_strings() -> None:
    assert strategic_plan.EPISODE_DIGEST_RULE == (
        "episode_digest_is_semantic_digest_of_this_document_without_its_episode_digest_field"
    )
    assert strategic_plan.CLOSURE_DIGEST_RULE == (
        "closure_digest_is_semantic_digest_of_this_document_without_its_closure_digest_field"
    )
    assert strategic_reconcile.INAUGURAL_EPISODE_RULE == (
        "episode_over_plan_lineage_without_admitted_revision_binds_absent_revision_as_"
        "plan_revision_ref_and_plan_graph_digest"
    )
    assert strategic_reconcile.META_VIEW_RULES == (
        "current_meta_view_ref_is_the_composition_profile_ref_of_one_composed_projection_and_"
        "its_digest_is_that_composition_digest",
        "current_meta_view_is_never_a_strategic_plan_metacognitive_analysis_and_requires_no_"
        "metacognitive_reasoner",
        "episode_without_one_resolvable_composed_projection_as_current_meta_view_is_not_"
        "expressible",
    )


def test_every_rule_is_in_the_bound_projection() -> None:
    """Quantum-L9/.github v3.64.0 declares F-1, F-2 and F-3. If this fails, the projection was
    rebound to a Foundation without them and the real path refuses again."""
    episode = strategic_plan.load_schema(EPISODE)["semantic_rules"]
    assert strategic_plan.EPISODE_DIGEST_RULE in episode
    assert strategic_reconcile.INAUGURAL_EPISODE_RULE in episode
    assert set(strategic_reconcile.META_VIEW_RULES) <= set(episode)
    assert (
        strategic_plan.CLOSURE_DIGEST_RULE in strategic_plan.load_schema(CLOSURE)["semantic_rules"]
    )
    absent = strategic_plan.absent_revision(strategic_plan.load_schema(GRAPH))
    assert absent == {key: ABSENT[key] for key in ("revision_ref", "graph_digest")}


# =========================================================================== closure

MISSING_DIGEST = "closure: missing required 'closure_digest'"


def closure(**kwargs: Any) -> dict[str, Any]:
    evidence = kwargs.pop("evidence", None) or proven()  # GitHub (stubbed) confirmed the trigger
    kwargs.setdefault("satisfied_at", "implemented")  # each test states the mark it asks for
    return strategic_reconcile.derive_closure(
        kwargs.pop("retrieval", retrieval()), evidence, **kwargs
    )


def test_closure_is_the_plan_claims_reachable_from_what_cites_the_trigger() -> None:
    result = closure()
    document = result["closure"]
    assert document["schema"] == "l9.affected-strategic-closure/v1"
    assert (document["plan_ref"], document["plan_revision_ref"]) == (PLAN, REVISION)
    assert document["plan_graph_digest"] == GRAPH_DIGEST
    source = trigger()["trigger_source"]
    assert document["trigger_sources"] == [source]
    # C1 cites the trigger; C2 and C5 depend on C1; T1 is enabled by C1; C4 advances C2.
    assert document["affected_plan_refs"] == ["C1", "C2", "C4", "C5", "T1"]
    assert "G1" not in document["affected_plan_refs"]  # nothing above T1 depends on it
    assert document["unresolved_refs"] == ["initiative:external"]  # externally owned: Unknown
    provenance = document["provenance"]
    assert provenance["closure_algorithm_declared_by_projection"] is False
    assert provenance["anchors"] == [
        {"plan_ref": "C1", "basis": "plan_node_cites_trigger", "trigger_ref": TRIGGER_REF}
    ]
    assert {row["plan_ref"]: row["via_relation_ref"] for row in provenance["reached"]} == {
        "C2": "r3",
        "T1": "r4",
        "C5": "r9",
        "C4": "r8",
    }
    assert result["authority_effect"] == "none"


def test_closure_digest_stays_unbound_until_the_projection_declares_the_rule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With F-2 undeclared the closure is derived but not citable."""
    declare(monkeypatch, {})
    result = closure()
    assert result["status"] == "DERIVED_DIGEST_UNBOUND"
    assert result["closure_digest_binding"] == "UNBOUND"
    assert "closure_digest" not in result["closure"]
    assert "CLOSURE_DIGEST_RULE_UNDECLARED" in result["reasons"]
    assert result["findings"] == [MISSING_DIGEST]  # reported, and the only departure


def test_closure_digest_is_bound_once_the_rule_is_declared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare(monkeypatch, {CLOSURE: [strategic_plan.CLOSURE_DIGEST_RULE]})
    result = closure()
    assert result["status"] == "DERIVED"
    assert result["findings"] == []
    document = result["closure"]
    rest = {key: value for key, value in document.items() if key != "closure_digest"}
    assert document["closure_digest"] == _sha(rest)
    required = strategic_plan.load_schema(CLOSURE)["required"]
    assert set(required) <= set(document)


def test_another_schemas_digest_rule_does_not_bind_the_closure_digest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare(monkeypatch, {CLOSURE: [strategic_plan.EPISODE_DIGEST_RULE, "something_new"]})
    result = closure()
    assert result["status"] == "DERIVED_DIGEST_UNBOUND"
    assert "CLOSURE_DIGEST_RULE_UNDECLARED" in result["reasons"]


def test_the_default_closure_ref_names_the_triggers_and_the_declared_dependencies() -> None:
    plain = closure()["closure"]["closure_ref"]
    assert plain == closure()["closure"]["closure_ref"]  # deterministic
    declared = closure(affects=[(TRIGGER_REF, "H1")])["closure"]["closure_ref"]
    assert declared != plain
    other_digest = proven()
    other_digest["items"][0]["digest"] = "sha256:" + "1" * 64
    assert closure(evidence=other_digest)["closure"]["closure_ref"] != plain
    assert closure(closure_ref="closure:named")["closure"]["closure_ref"] == "closure:named"


def _contradicted() -> tuple[dict[str, Any], dict[str, Any]]:
    """A revision whose T1 cites a Command Center observation the service reports conflicting."""
    conflict = observation(
        "exec.assurance",
        state="conflicting",
        conflicts=[{"source": "a", "value": 1}, {"source": "b", "value": 2}],
    )
    sealed = cc_snapshot({"executive": [conflict]}, kind="today")
    ref = f"cc:{sealed['digest']}#executive/exec.assurance"
    # Fetched in this process: only then does the service's "conflicting" count.
    return retrieval(revision=graph(T1=[ref])), proven(live=live(snapshots={"today": sealed}))


def test_the_three_derived_lists_follow_relations_and_evidence_only() -> None:
    revision, evidence = _contradicted()
    result = closure(retrieval=revision, evidence=evidence)
    assert result["superseded"] == [
        {"ref": "C2", "superseded_by": "C3", "relation_ref": "r5", "target_is_local": True}
    ]
    unnecessary = {row["ref"]: row["reason"] for row in result["possibly_unnecessary"]}
    assert unnecessary == {"T1": "contradicting_evidence", "C4": "advances_only_superseded"}
    # C5 depends only on C1, which the merged pull request satisfies. C2 also depends on
    # capability:x, for which there is no evidence: Unknown stays Unknown.
    (eligible,) = result["newly_eligible"]
    assert eligible["ref"] == "C5"
    assert eligible["satisfied_dependencies"] == [
        {"target_ref": "C1", "evidence_ref": TRIGGER_REF, "rung": "implemented"}
    ]
    assert result["satisfied_at"] == "implemented"


def test_the_caller_states_the_rung_that_satisfies_a_dependency() -> None:
    assert closure(satisfied_at="deployed")["newly_eligible"] == []
    with pytest.raises(TypeError):
        strategic_reconcile.derive_closure(retrieval(), proven())  # no pass mark is assumed
    assert closure(satisfied_at="shipped")["reasons"] == ["RUNG_UNKNOWN: 'shipped'"]


def test_a_fetched_deployment_of_the_merge_satisfies_a_dependency_at_deployed() -> None:
    """C5 depends on C1, which cites the pull request; the deployed row is about that change."""
    evidence = _fetched()
    assert (
        closure(evidence=evidence, satisfied_at="implemented")["newly_eligible"][0]["ref"] == "C5"
    )
    (eligible,) = closure(evidence=evidence, satisfied_at="deployed")["newly_eligible"]
    assert eligible["ref"] == "C5"
    (met,) = eligible["satisfied_dependencies"]
    assert met["rung"] == "deployed"
    assert met["evidence_ref"].endswith("/production")
    assert closure(evidence=evidence, satisfied_at="operational")["newly_eligible"] == []


def test_a_repository_named_as_a_dependency_is_not_satisfied_by_a_deployment_in_it() -> None:
    """Review finding 3: ``repo:`` equality alone ties nothing to anything."""
    wide = graph()
    for relation in wide["relations"]:
        if relation["ref"] == "r10":
            relation["target_ref"] = f"repo:{GOVERNANCE_REPO}"
    result = closure(
        retrieval=retrieval(revision=sealed(wide)), evidence=_fetched(), satisfied_at="deployed"
    )
    assert [row["ref"] for row in result["newly_eligible"]] == ["C5"]  # never C6


@pytest.mark.parametrize(
    "item",
    [
        {"ref": "r", "digest": "sha256:" + "0" * 64, "source": "str", "claim_status": "observed"},
        {"ref": ["a"], "digest": "sha256:" + "0" * 64, "source": {}},
        {"ref": "r", "digest": "d", "source": {}, "subject_refs": 5},
        {"ref": "r", "digest": "d", "source": {}, "subject_refs": [["x"]]},
        "not an object",
    ],
)
def test_a_malformed_bundle_is_a_refusal_never_a_crash(item: Any) -> None:
    evidence = {**proven(), "items": [item]}
    for refs in ([], ["x"]):
        result = closure(evidence=evidence, trigger_refs=refs)
        assert result["status"] == "REFUSED"
        assert result["reasons"][0].startswith("EVIDENCE_INVALID: item 0")
    assert closure(evidence={**proven(), "items": "x"})["reasons"][0] == (
        "EVIDENCE_INVALID: items is not a list"
    )


def test_a_planner_declared_dependency_is_recorded_as_declared() -> None:
    result = closure(affects=[(TRIGGER_REF, "H1"), (TRIGGER_REF, "node:not-in-plan")])
    document = result["closure"]
    assert "H1" in document["affected_plan_refs"]
    assert "node:not-in-plan" in document["unresolved_refs"]
    assert {
        "plan_ref": "H1",
        "basis": "planner_declared",
        "trigger_ref": TRIGGER_REF,
    } in document["provenance"]["anchors"]


def test_an_empty_closure_is_not_presented_as_proof_of_no_dependence() -> None:
    result = closure(retrieval=retrieval(revision=graph(C1=[])))
    assert result["closure"]["affected_plan_refs"] == []
    assert any(reason.startswith("EMPTY_CLOSURE_UNPROVEN") for reason in result["reasons"])


def test_only_an_observed_item_may_be_named_a_trigger(tmp_path: Path) -> None:
    evidence = proven(intel=True, intel_index=_intel_index(tmp_path))
    result = closure(evidence=evidence, trigger_refs=[INTEL_FINDING])
    assert result["status"] == "REFUSED"
    assert result["reasons"] == [
        f"TRIGGER_IS_A_CLAIM: {INTEL_FINDING} was not fetched in this process (--live)",
        "NO_TRIGGER_SOURCES",
    ]
    # Fetched, and what was fetched is a conflict: not a change to reconcile against.
    _revision, conflicting = _contradicted()
    (conflict,) = [i for i in conflicting["items"] if i["claim_status"] == "contradicted"]
    result = closure(evidence=conflicting, trigger_refs=[conflict["ref"]])
    assert result["reasons"] == [
        f"TRIGGER_REF_NOT_OBSERVED: {conflict['ref']} is contradicted",
        "NO_TRIGGER_SOURCES",
    ]
    named = closure(evidence=evidence, trigger_refs=[TRIGGER_REF])
    assert named["closure"]["trigger_sources"] == [trigger()["trigger_source"]]


@pytest.mark.parametrize(
    ("kwargs", "reason"),
    [
        ({"retrieval": retrieval(status="PROVEN_ABSENT")}, "PLAN_REVISION_ABSENT"),
        ({"retrieval": {"schema": "x"}}, "PLAN_REVISION_NOT_VERIFIED"),
        ({"retrieval": retrieval(graph_digest="sha256:" + "0" * 64)}, "PLAN_REVISION_NOT_VERIFIED"),
        ({"retrieval": retrieval(graph_digest_binding="UNVERIFIED")}, "PLAN_REVISION_NOT_VERIFIED"),
        ({"retrieval": retrieval(admission={"status": "REJECTED"})}, "PLAN_REVISION_NOT_VERIFIED"),
        ({"retrieval": retrieval(status="HEAD_UNCERTAIN")}, "PLAN_REVISION_NOT_VERIFIED"),
        ({"retrieval": retrieval(status="SERVICE_UNAVAILABLE")}, "PLAN_REVISION_NOT_VERIFIED"),
        ({"retrieval": retrieval(revision={**graph(), "nodes": []})}, "REVISION_INVALID"),
        ({"evidence": {"schema": "x"}}, "EVIDENCE_INVALID"),
        ({"evidence": bundle(triggers=[])}, "NO_TRIGGER_SOURCES"),
        ({"affects": [("pr:unknown", "C1")]}, "AFFECTS_UNKNOWN_TRIGGER"),
        ({"trigger_refs": ["cc:nothing"]}, "TRIGGER_REF_UNKNOWN"),
    ],
)
def test_closure_refuses_without_a_verified_revision_evidence_or_triggers(
    kwargs: dict[str, Any], reason: str
) -> None:
    result = closure(**kwargs)
    assert result["status"] == "REFUSED"
    assert any(r.startswith(reason) for r in result["reasons"]), result["reasons"]
    assert "closure" not in result


# =========================================================================== retrieval


@pytest.mark.parametrize(
    ("overrides", "why"),
    [
        ({"graph_digest_binding": "UNVERIFIED"}, "graph_digest_binding is 'UNVERIFIED'"),
        ({"graph_digest_binding": None}, "graph_digest_binding is None"),
        ({"admission": {"status": "REJECTED"}}, "admission status is 'REJECTED'"),
        ({"admission": None}, "admission status is None"),
        ({"admission": {"status": "RECORDED"}}, "admission status is 'RECORDED'"),
        ({"plan_ref": "plan:other"}, "retrieval plan_ref does not match"),
        ({"authority_effect": "admit"}, "authority_effect: none"),
    ],
)
def test_a_document_that_merely_says_verified_is_not_accepted(
    overrides: dict[str, Any], why: str
) -> None:
    graph_found, reason = strategic_reconcile.verified_revision(retrieval(**overrides))
    assert graph_found is None
    assert why in reason


def test_no_argument_loosens_what_counts_as_verified() -> None:
    """The reader's VERIFIED is the only admission there is; no caller may accept less."""
    import inspect

    assert set(inspect.signature(strategic_reconcile.verified_revision).parameters) == {"retrieval"}
    for name in ("derive_closure", "classify", "assemble_episode", "episode_refusal"):
        parameters = inspect.signature(getattr(strategic_reconcile, name)).parameters
        assert not [p for p in parameters if "admission" in p or "accept" in p], name


# =========================================================================== classify

DISCIPLINE = strategic_reconcile.load_scope_discipline()
ADVANCING = {
    "item": "Wire the State snapshot into the planner default screen",
    "advances_goal_ref": "G1",
    "supported_by_ref": "C1",
    "next_proof": "planner_state.py snapshot returns OK against campaign c1",
    "displaces": "the manual rehydration checklist",
    "requires_material_change_in": [],
    "lacks": [],
}
PARKING = {
    "item": "x",
    "requires_material_change_in": [],
    "lacks": ["authorization"],
    "hypothesis": "h",
    "wake_condition": "w",
}
ESCALATING = {"item": "x", "requires_material_change_in": ["authority"], "lacks": []}


def _mode_labels() -> dict[str, str]:
    import yaml

    contract = yaml.safe_load((REPO / "governance/planner-mode/MODE.yaml").read_text("utf-8"))
    labels = contract["scope_discipline"]["labels"]
    return {label: " ".join(text.split()) for label, text in labels.items()}


def test_the_definitions_are_read_from_the_mode_contract() -> None:
    declared = _mode_labels()
    for label, item in (("ADVANCE", ADVANCING), ("PARK", PARKING), ("ESCALATE", ESCALATING)):
        verdict = strategic_reconcile.classify(item, DISCIPLINE)
        assert (verdict["status"], verdict["label"]) == ("CLASSIFIED", label)
        assert verdict["definition"] == declared[label]
        assert verdict["labels_are_mode_local"] is True
        assert verdict["plan_node_kind"] is None
        assert verdict["scoring"] == "none"
        assert verdict["authority_effect"] == "none"
        numbers = [v for v in verdict.values() if isinstance(v, (int, float))]
        assert all(isinstance(v, bool) for v in numbers)  # no score, weight or rank


def _named_in(text: str, start: str, end: str) -> set[str]:
    """The things a MODE definition enumerates between ``start`` and ``end``."""
    listed = text.partition(start)[2].partition(end)[0]
    parts = [part for chunk in listed.split(",") for part in chunk.split(" or ")]
    return {"_".join(part.lower().split()) for part in parts if part.strip()}


def test_the_subject_lists_are_exactly_what_the_mode_definitions_enumerate() -> None:
    """Drift guard: the two lists restate MODE prose, so MODE changing must fail here."""
    declared = _mode_labels()
    escalate = _named_in(declared["ESCALATE"], "material change in ", ".")
    assert escalate == set(strategic_reconcile.ESCALATION_SUBJECTS)
    park = _named_in(declared["PARK"], "lacks a ", ";")
    assert park == set(strategic_reconcile.PARK_LACKS)


def test_advance_names_goal_support_next_proof_and_displacement() -> None:
    verdict = strategic_reconcile.classify(ADVANCING, DISCIPLINE)
    assert verdict["basis"]["advances_goal_ref"] == "G1"
    assert verdict["basis"]["displaces"] == "the manual rehydration checklist"
    assert verdict["basis"]["plan_resolution"]["status"] == "NOT_CHECKED"
    assert "name the goal it advances" in verdict["promotion_rule"]


def test_an_unknown_key_is_a_refusal_that_names_it_never_dropped() -> None:
    verdict = strategic_reconcile.classify(
        {**ADVANCING, "priority": "p0", "advances_goal": "G1"}, DISCIPLINE
    )
    assert verdict["status"] == "REFUSED"
    assert verdict["reasons"] == ["ITEM_FIELD_UNKNOWN: advances_goal, priority"]
    for item in (ADVANCING, PARKING, ESCALATING):
        assert set(item) <= strategic_reconcile._CLASSIFY_FIELDS
        assert strategic_reconcile.classify(item, DISCIPLINE)["status"] == "CLASSIFIED"


@pytest.mark.parametrize(
    ("missing", "reason"),
    [
        ("advances_goal_ref", "GOAL_NOT_NAMED"),
        ("supported_by_ref", "SUPPORT_NOT_NAMED"),
        ("next_proof", "NEXT_PROOF_NOT_NAMED"),
        ("displaces", "DISPLACEMENT_NOT_NAMED"),
        ("item", "ITEM_NOT_STATED"),
        ("requires_material_change_in", "MATERIAL_CHANGE_NOT_STATED"),
        ("lacks", "LACKS_NOT_STATED"),
    ],
)
def test_a_missing_input_is_a_refusal_that_names_it(missing: str, reason: str) -> None:
    item = {key: value for key, value in ADVANCING.items() if key != missing}
    verdict = strategic_reconcile.classify(item, DISCIPLINE)
    assert verdict["status"] == "REFUSED"
    assert "label" not in verdict
    assert [r.partition(":")[0] for r in verdict["reasons"]] == [reason]


def test_four_names_and_nothing_else_is_not_an_advance() -> None:
    """Omitting both questions used to default to "no" and label the item ADVANCE."""
    item = {k: ADVANCING[k] for k in ("item", "advances_goal_ref", "supported_by_ref")}
    item |= {"next_proof": ADVANCING["next_proof"], "displaces": ADVANCING["displaces"]}
    verdict = strategic_reconcile.classify(item, DISCIPLINE)
    assert verdict["status"] == "REFUSED"
    assert [r.partition(":")[0] for r in verdict["reasons"]] == [
        "MATERIAL_CHANGE_NOT_STATED",
        "LACKS_NOT_STATED",
    ]


def test_every_missing_name_is_reported_at_once() -> None:
    idea = {"item": "just an idea", "requires_material_change_in": [], "lacks": []}
    verdict = strategic_reconcile.classify(idea, DISCIPLINE)
    assert [r.partition(":")[0] for r in verdict["reasons"]] == [
        "GOAL_NOT_NAMED",
        "SUPPORT_NOT_NAMED",
        "NEXT_PROOF_NOT_NAMED",
        "DISPLACEMENT_NOT_NAMED",
    ]


def test_park_records_the_hypothesis_and_the_wake_condition() -> None:
    item = {
        "item": "Topology packets as planner evidence",
        "requires_material_change_in": [],
        "lacks": ["current_dependency"],
        "hypothesis": "A packet reader would prove deployed rungs without a snapshot",
        "wake_condition": "l9-constellation-topology publishes a consumer contract",
    }
    verdict = strategic_reconcile.classify(item, DISCIPLINE)
    assert verdict["label"] == "PARK"
    assert verdict["park"] == {
        "hypothesis": item["hypothesis"],
        "wake_condition": item["wake_condition"],
    }
    for dropped, reason in (
        ("hypothesis", "PARK_HYPOTHESIS_MISSING"),
        ("wake_condition", "PARK_WAKE_CONDITION_MISSING"),
    ):
        partial = {key: value for key, value in item.items() if key != dropped}
        refused = strategic_reconcile.classify(partial, DISCIPLINE)
        assert refused["status"] == "REFUSED"
        assert refused["reasons"][0].startswith(reason)


def test_a_material_change_escalates_even_when_everything_else_is_named() -> None:
    item = {**ADVANCING, "requires_material_change_in": ["strategic_intent"]}
    verdict = strategic_reconcile.classify(item, DISCIPLINE)
    assert verdict["label"] == "ESCALATE"
    assert verdict["basis"]["requires_material_change_in"] == ["strategic_intent"]
    assert set(verdict["basis"]) == {"requires_material_change_in", "plan_resolution"}


def test_an_unknown_subject_is_refused_not_guessed() -> None:
    for key, reason in (
        ("requires_material_change_in", "ESCALATION_SUBJECT_UNKNOWN"),
        ("lacks", "PARK_LACK_UNKNOWN"),
    ):
        verdict = strategic_reconcile.classify({**ADVANCING, key: ["vibes"]}, DISCIPLINE)
        assert verdict["status"] == "REFUSED"
        assert verdict["reasons"][0].startswith(reason)
        verdict = strategic_reconcile.classify({**ADVANCING, key: None}, DISCIPLINE)
        assert verdict["reasons"][0].startswith(reason)
    assert strategic_reconcile.classify(["not", "an", "object"], DISCIPLINE)["reasons"] == [
        "ITEM_NOT_AN_OBJECT"
    ]


def test_with_a_verified_revision_the_named_goal_must_be_a_goal_of_it() -> None:
    ok = strategic_reconcile.classify(ADVANCING, DISCIPLINE, retrieval())
    assert ok["label"] == "ADVANCE"
    checked = {"status": "CHECKED", "advances_goal_ref": "RESOLVED"}
    assert ok["basis"]["plan_resolution"] == {**checked, "supported_by_ref": "RESOLVED"}
    external = strategic_reconcile.classify(
        {**ADVANCING, "supported_by_ref": "ledger:c1/L-3"}, DISCIPLINE, retrieval()
    )
    # A mandatory obligation may live outside the Plan: said, not refused and not vouched for.
    assert external["basis"]["plan_resolution"] == {
        **checked,
        "supported_by_ref": "EXTERNAL_NOT_CHECKED",
    }
    for change, reason in (
        ({"advances_goal_ref": "C1"}, "GOAL_REF_NOT_A_PLAN_GOAL"),
        ({"advances_goal_ref": "nowhere"}, "GOAL_REF_NOT_A_PLAN_GOAL"),
        ({"supported_by_ref": "T1"}, "SUPPORT_REF_NOT_A_COMMITMENT"),
    ):
        verdict = strategic_reconcile.classify({**ADVANCING, **change}, DISCIPLINE, retrieval())
        assert verdict["reasons"][0].startswith(reason)
    # Asked of a Plan that did not verify, no label is given, not even one that names no goal.
    for item in (ADVANCING, PARKING, ESCALATING):
        verdict = strategic_reconcile.classify(item, DISCIPLINE, retrieval(status="REJECTED"))
        assert verdict["status"] == "REFUSED" and "label" not in verdict
        assert verdict["reasons"] == ["PLAN_REVISION_NOT_VERIFIED: REJECTED"]
        assert verdict["plan_reading"]["status"] == "REJECTED"


@pytest.mark.parametrize("item", [ADVANCING, PARKING, ESCALATING])
def test_every_label_says_whether_the_plan_was_checked(item: dict[str, Any]) -> None:
    """Review N3: PARK and ESCALATE said nothing, and passed an unresolvable goal unremarked."""
    bare = strategic_reconcile.classify(item, DISCIPLINE)["basis"]["plan_resolution"]
    assert bare["status"] == "NOT_CHECKED" and "--bundle" in bare["reason"]
    verdict = strategic_reconcile.classify(item, DISCIPLINE, retrieval())
    resolution = verdict["basis"]["plan_resolution"]
    for key in ("advances_goal_ref", "supported_by_ref"):
        expected = ("NOT_CHECKED", "RESOLVED") if key in item else ("NOT_NAMED", "NOT_NAMED")
        assert (bare[key], resolution[key]) == expected
    for change, reason in (
        ({"advances_goal_ref": "NOPE"}, "GOAL_REF_NOT_A_PLAN_GOAL"),
        ({"supported_by_ref": "T1"}, "SUPPORT_REF_NOT_A_COMMITMENT"),
        ({"supported_by_ref": 5}, "PLAN_REF_INVALID" if item is not ADVANCING else "SUPPORT_NOT"),
    ):
        refused = strategic_reconcile.classify({**item, **change}, DISCIPLINE, retrieval())
        assert refused["status"] == "REFUSED" and "label" not in refused
        assert refused["reasons"][0].startswith(reason)


def test_a_mode_contract_without_the_three_labels_cannot_classify(tmp_path: Path) -> None:
    contract = tmp_path / "MODE.yaml"
    contract.write_text("scope_discipline:\n  labels: {ADVANCE: a}\n", "utf-8")
    with pytest.raises(strategic_reconcile.ModeUnreadable):
        strategic_reconcile.load_scope_discipline(contract)
    with pytest.raises(strategic_reconcile.ModeUnreadable):
        strategic_reconcile.load_scope_discipline(tmp_path / "absent.yaml")


# =========================================================================== episode

GOVERNANCE = REPO / "generated/governance"
CONTEXT_VIEW = GOVERNANCE / "strategic_planning_context/composed.json"
VALUE_VIEW = GOVERNANCE / "domain_strategic_value/composed.json"


def consumed(path: Path, ref: str, **overrides: Any) -> dict[str, Any]:
    """One receipt entry for a committed composed view, as ``planner_mode.py consume`` records it.

    The recorded path is another clone's: the code must find the view in its own checkout.
    """
    data = path.read_bytes()
    entry = {
        "ref": ref,
        "composed_view": "/root/.cursor-governance/" + str(path.relative_to(REPO)),
        "composition_digest": json.loads(data)["composition_digest"],
        "file_sha256": "sha256:" + hashlib.sha256(data).hexdigest(),
    }
    return {**entry, **overrides}


CONTEXT_ENTRY = consumed(CONTEXT_VIEW, "l9.projection/strategic-planning-context@2")
VALUE_ENTRY = consumed(VALUE_VIEW, "l9.projection/strategic-value@1")
CONTEXT_META = {
    "ref": "l9.compose/strategic-planning-context@2",
    "digest": CONTEXT_ENTRY["composition_digest"],
}


def workspace(root: Path, *entries: dict[str, Any], mode: str = "ACTIVE") -> Path:
    """A workspace holding the consumption receipt ``planner_mode.py consume`` writes."""
    receipt_path = root / ".l9/planner-mode/consumption.json"
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    document = {
        "schema": "l9.planner-mode-consumption/v1",
        "mode": mode,
        "session_id": "session_planner",
        "contract_digest": "sha256:" + "3" * 64,
        "consumed_at": "2026-12-24T10:00:00Z",
        "views": list(entries),
        "claim": "fixture",
    }
    receipt_path.write_text(json.dumps(document), "utf-8")
    return root


@pytest.fixture
def ws(tmp_path: Path) -> Path:
    return workspace(tmp_path / "ws", CONTEXT_ENTRY)


STATE_LOCATOR = state_snapshot()["scopes"][0]["state_ref"]


def reasoning(**overrides: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "episode_ref": "episode:2026-12-24/1",
        "decision_question": "Does the merge of #2122 change what C2 should do next?",
        "observations": [
            {"ref": "o1", "statement": "#2122 merged.", "source_refs": [TRIGGER_REF]},
            {"ref": "o2", "statement": "Lane L1 is recorded.", "source_refs": [STATE_LOCATOR]},
        ],
        "assumptions": [{"ref": "a1", "statement": "C1 is done.", "status": "provisional"}],
        "candidate_paths": [
            {"ref": "p1", "statement": "Keep the Plan as it is.", "disposition": "considered"},
            {"ref": "p2", "statement": "Drop C2.", "disposition": "rejected"},
        ],
        "evaluations": [{"ref": "e1", "subject_ref": "p1", "result": "favorable"}],
        "material_unknowns": [{"ref": "u1", "statement": "Whether capability:x exists."}],
        "recommendation": {"outcome": "retain_current_plan", "rationale_refs": ["e1"]},
    }
    document.update(overrides)
    return document


def assemble(ws: Path | None, **overrides: Any) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "revision": retrieval(),
        "triggers": [trigger()],
        "reasoning": reasoning(),
        "workspace": ws,
        "evidence": bundle(state=state_snapshot()),
        "state": state_snapshot(),
        "live": live(),  # GitHub (stubbed) confirms the trigger, so a closure can be cited
    }
    kwargs.update(overrides)
    return strategic_reconcile.assemble_episode(**kwargs)


def test_on_the_bound_projection_a_complete_episode_is_assembled(ws: Path) -> None:
    """Nothing patched but the inputs: the projection this repository binds allows it."""
    result = assemble(ws)
    assert result["status"] == "ASSEMBLED", result
    assert result["authority_effect"] == "none"


def test_without_the_rules_a_complete_episode_still_refuses_for_what_is_undeclared(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verified revision, valid trigger, reasoning and a consumed Meta View: two reasons remain."""
    declare(monkeypatch, {})
    result = assemble(ws)
    assert result["status"] == "REFUSED"
    assert result["reasons"] == ["META_VIEW_SOURCE_UNDECLARED", "EPISODE_DIGEST_RULE_UNDECLARED"]
    assert result["authority_effect"] == "none"
    assert result["trigger_sources_accepted"] == 1
    assert "episode" not in result


def test_without_the_rules_an_absent_plan_names_the_undeclared_inaugural_case(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare(monkeypatch, {})
    result = assemble(ws, revision=retrieval(status="PROVEN_ABSENT"))
    assert result["reasons"] == [
        "PLAN_REVISION_ABSENT",
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]
    assert "does not declare the inaugural case" in result["details"]["PLAN_REVISION_ABSENT"]


def test_with_the_rules_declared_a_schema_valid_episode_is_assembled(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    result = assemble(ws)
    assert result["status"] == "ASSEMBLED", result
    assert result["writes"] == "none"
    assert result["authority_effect"] == "none"
    episode = result["episode"]
    schema = strategic_plan.load_schema(EPISODE)
    assert set(schema["required"]) <= set(episode)
    assert set(episode) <= set(schema["properties"])
    judged = strategic_plan.check_episode(episode, schema)  # the shipped checker, unpatched
    assert (judged["status"], judged["findings"]) == ("STRUCTURE_VALID", [])
    assert judged["episode_digest_binding"] == "VERIFIED"
    assert episode["schema"] == "l9.strategic-planning-episode/v1"
    assert (episode["plan_ref"], episode["plan_revision_ref"]) == (PLAN, REVISION)
    assert episode["plan_graph_digest"] == GRAPH_DIGEST
    assert episode["strategic_authority_ref"] == "l9.authority/strategic"
    assert episode["current_meta_view"] == CONTEXT_META
    assert episode["trigger_sources"] == [trigger()["trigger_source"]]
    assert episode["recommendation"] == {
        "outcome": "retain_current_plan",
        "rationale_refs": ["e1"],
        "authority_effect": "none",
    }
    assert episode["workspace"]["material_unknowns"] == reasoning()["material_unknowns"]
    assert STATE_LOCATOR in episode["provenance"]["state_refs"]
    assert episode["provenance"]["plan"] == {
        "manifest_record": retrieval_document()["manifest_record"],
        "graph_digest_binding": "VERIFIED",
        "admission_status": "VERIFIED",
    }
    rest = {key: value for key, value in episode.items() if key != "episode_digest"}
    assert episode["episode_digest"] == _sha(rest)
    assert result["revision_candidate"] is None


def test_an_episode_is_bound_to_an_admitted_revision_not_to_a_document_that_says_verified(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    for overrides in (
        {"graph_digest_binding": "UNVERIFIED"},
        {"admission": {"status": "REJECTED"}},
        {"admission": {"status": "RECORDED"}},
        {"status": "HEAD_UNCERTAIN"},
    ):
        result = assemble(ws, revision=retrieval(**overrides))
        assert result["reasons"] == ["PLAN_REVISION_NOT_VERIFIED"], overrides


def test_expected_outcomes_and_hypotheses_ride_as_assumptions_because_the_schema_has_no_field(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    result = assemble(
        ws,
        reasoning=reasoning(
            expected_outcomes=[{"ref": "x1", "statement": "C5 starts within a week."}],
            hypotheses=[{"ref": "h9", "statement": "C1 unblocks C5.", "basis_refs": ["o1"]}],
        ),
    )
    assert result["status"] == "ASSEMBLED", result
    episode = result["episode"]
    assert "expected_outcomes" not in episode and "expected_outcomes" not in episode["workspace"]
    carried = {a["ref"]: a for a in episode["workspace"]["assumptions"]}
    assert carried["x1"] == {
        "ref": "x1",
        "statement": "Expected outcome: C5 starts within a week.",
        "status": "provisional",
    }
    assert carried["h9"]["statement"] == "Hypothesis: C1 unblocks C5."
    assert carried["h9"]["basis_refs"] == ["o1"]
    assert episode["provenance"]["carried_as_assumptions"] == {
        "hypotheses": ["h9"],
        "expected_outcomes": ["x1"],
    }
    assert len(result["schema_gaps"]) == 2


def proposing(*recommended: str, chosen: str | None = "p2") -> dict[str, Any]:
    paths = [
        {
            "ref": ref,
            "statement": f"path {ref}",
            "disposition": "recommended_for_candidate" if ref in recommended else "considered",
        }
        for ref in ("p1", "p2", "p3")
    ]
    recommendation: dict[str, Any] = {"outcome": "propose_revision"}
    if chosen is not None:
        recommendation["candidate_path_ref"] = chosen
    return reasoning(candidate_paths=paths, recommendation=recommendation)


def test_an_episode_recommends_at_most_one_path_for_a_revision_candidate(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    one = assemble(ws, reasoning=proposing("p2"))
    assert one["status"] == "ASSEMBLED", one
    assert one["episode"]["recommendation"]["candidate_path_ref"] == "p2"
    assert "one separate revision candidate" in one["revision_candidate"]
    two = assemble(ws, reasoning=proposing("p2", "p3"))
    assert two["status"] == "REFUSED"
    assert two["reasons"][0].startswith("MULTIPLE_REVISION_CANDIDATES")
    for bad in (proposing("p2", chosen="p1"), proposing("p2", chosen=None), proposing()):
        refused = assemble(ws, reasoning=bad)
        assert refused["reasons"][0].startswith("RECOMMENDATION_INCONSISTENT"), refused
    retained = reasoning(candidate_paths=proposing("p2")["candidate_paths"])
    refused = assemble(ws, reasoning=retained)
    assert refused["reasons"][0].startswith("RECOMMENDATION_INCONSISTENT")


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"episode_ref": ""}, "EPISODE_REF_MISSING"),
        ({"decision_question": None}, "DECISION_QUESTION_MISSING"),
        ({"material_unknowns": None}, "WORKSPACE_FIELD_MISSING: material_unknowns"),
        ({"observations": "none"}, "WORKSPACE_FIELD_MISSING: observations"),
        ({"recommendation": {"outcome": "ship_it"}}, "RECOMMENDATION_OUTCOME_INVALID"),
        (
            {"recommendation": {"outcome": "unresolved", "authority_effect": "admit"}},
            "RECOMMENDATION_AUTHORITY_EFFECT",
        ),
        ({"expected_outcomes": [{"statement": "no ref"}]}, "WORKSPACE_FIELD_INVALID"),
        (
            {"observations": [{"ref": "o9", "statement": "s", "source_refs": ["memory:made-up"]}]},
            "OBSERVATION_SOURCE_UNKNOWN: o9 cites memory:made-up",
        ),
        ({"next_steps": ["ship"]}, "REASONING_FIELD_UNKNOWN: next_steps"),
        (
            {"recommendation": {"outcome": "unresolved", "priority": 1}},
            "REASONING_FIELD_UNKNOWN: recommendation.priority",
        ),
    ],
)
def test_the_reasoning_is_carried_as_supplied_or_refused_never_repaired_or_trimmed(
    ws: Path, monkeypatch: pytest.MonkeyPatch, change: dict[str, Any], reason: str
) -> None:
    declare_all(monkeypatch)
    result = assemble(ws, reasoning=reasoning(**change))
    assert result["status"] == "REFUSED"
    assert any(r.startswith(reason) for r in result["reasons"]), result["reasons"]
    assert "episode" not in result


def test_without_reasoning_the_open_gate_still_assembles_nothing(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    assert assemble(ws, reasoning=None)["reasons"][0].startswith("REASONING_ABSENT")
    gate = strategic_reconcile.episode_refusal(retrieval(), [trigger()], workspace=ws)
    assert (gate["status"], gate["reasons"]) == ("INPUTS_ACCEPTED", [])


def test_the_meta_view_is_an_entry_of_the_workspaces_own_receipt_and_the_committed_view(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Declared, the value must resolve from the workspace. There is no absent value."""
    declare_all(monkeypatch)
    outside = tmp_path / "composed.json"
    outside.write_bytes(CONTEXT_VIEW.read_bytes())
    traversal = "/x/generated/governance/../../governance/planner-mode/MODE.yaml"
    cases: list[tuple[Path | None, str | None, str]] = [
        (None, None, "no workspace was named"),
        (tmp_path / "empty", None, "holds no readable"),
        (workspace(tmp_path / "a", CONTEXT_ENTRY, mode="BLOCKED"), None, "ACTIVE session"),
        (workspace(tmp_path / "b"), None, "lists 0 views"),
        (workspace(tmp_path / "c", CONTEXT_ENTRY, VALUE_ENTRY), None, "lists 2 views"),
        (workspace(tmp_path / "d", CONTEXT_ENTRY), "l9.compose/unknown@1", "no view named"),
        (
            workspace(
                tmp_path / "e", {**CONTEXT_ENTRY, "composition_digest": "sha256:" + "0" * 64}
            ),
            None,
            "not the one the receipt recorded",
        ),
        (
            workspace(tmp_path / "f", {**CONTEXT_ENTRY, "file_sha256": "sha256:" + "0" * 64}),
            None,
            "not the one the receipt recorded",
        ),
        (
            workspace(tmp_path / "g", {**CONTEXT_ENTRY, "composed_view": str(outside)}),
            None,
            "no composed view under generated/governance/",
        ),
        (
            workspace(tmp_path / "h", {**CONTEXT_ENTRY, "composed_view": traversal}),
            None,
            "no composed view under generated/governance/",
        ),
    ]
    for root, view_ref, why in cases:
        result = assemble(root, meta_view_ref=view_ref)
        assert result["status"] == "REFUSED", why
        assert result["reasons"] == ["META_VIEW_NOT_RESOLVED"], why
        assert why in result["details"]["META_VIEW_NOT_RESOLVED"], why
    both = workspace(tmp_path / "both", CONTEXT_ENTRY, VALUE_ENTRY)
    by_projection = assemble(both, meta_view_ref="l9.projection/strategic-planning-context@2")
    assert by_projection["episode"]["current_meta_view"] == CONTEXT_META
    by_profile = assemble(both, meta_view_ref="l9.compose/strategic-value@1")
    assert by_profile["status"] == "ASSEMBLED", by_profile
    assert by_profile["episode"]["current_meta_view"] == {
        "ref": "l9.compose/strategic-value@1",
        "digest": VALUE_ENTRY["composition_digest"],
    }


def test_the_digest_rule_alone_leaves_the_meta_view_refusal(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare(monkeypatch, {EPISODE: [strategic_plan.EPISODE_DIGEST_RULE]})
    assert assemble(ws)["reasons"] == ["META_VIEW_SOURCE_UNDECLARED"]


def test_two_of_the_three_meta_view_rules_open_nothing(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare(monkeypatch, {EPISODE: list(strategic_reconcile.META_VIEW_RULES[:2])})
    assert assemble(ws)["reasons"] == [
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]


HEADER = {
    "plan_ref": PLAN,
    "strategic_authority_ref": "l9.authority/strategic",
    "strategic_intent_refs": ["intent:autonomous-engineering"],
    "objective_refs": [],
}


def test_an_inaugural_episode_binds_the_absent_revision_the_graph_schema_declares(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    absent = retrieval(status="PROVEN_ABSENT")
    missing = assemble(ws, revision=absent)
    assert missing["reasons"][0].startswith("INAUGURAL_HEADER_MISSING")
    result = assemble(ws, revision=absent, inaugural=HEADER)
    assert result["status"] == "ASSEMBLED", result
    episode = result["episode"]
    assert episode["plan_ref"] == PLAN
    assert episode["plan_revision_ref"] == ABSENT["revision_ref"]
    assert episode["plan_graph_digest"] == ABSENT["graph_digest"]
    assert episode["provenance"]["plan"] == {
        "initialization": "absent_revision",
        "plan_revision": "PROVEN_ABSENT",
    }
    # Only PROVEN_ABSENT is an absent Plan: a failed retrieval is not.
    failed = assemble(ws, revision=retrieval(status="RETRIEVAL_FAILED"), inaugural=HEADER)
    assert failed["reasons"] == ["PLAN_REVISION_NOT_VERIFIED"]


def test_an_inaugural_episode_accepts_key_wide_absence_and_refuses_another_plans(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    key_wide = retrieval(status="PROVEN_ABSENT")
    assert key_wide.document["plan_ref"] is None  # the Memory lane's shape: no plan is named
    assert assemble(ws, revision=key_wide, inaugural=HEADER)["status"] == "ASSEMBLED"
    same = retrieval(status="PROVEN_ABSENT", plan_ref=PLAN)
    assert assemble(ws, revision=same, inaugural=HEADER)["status"] == "ASSEMBLED"
    other = retrieval(status="PROVEN_ABSENT", plan_ref="plan:A")
    result = assemble(ws, revision=other, inaugural=HEADER)
    assert result["status"] == "REFUSED"
    assert result["reasons"][0].startswith("PLAN_REF_MISMATCH")


def test_an_absence_document_must_say_it_has_no_authority_effect(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    bare = retrieval_document(status="PROVEN_ABSENT", plan_ref=PLAN)
    del bare["authority_effect"]
    for verdict in (minted(bare), retrieval(status="PROVEN_ABSENT", authority_effect="admit")):
        result = assemble(ws, revision=verdict, inaugural=HEADER)
        assert result["reasons"] == ["PLAN_REVISION_ABSENT"]
        assert "authority_effect: none" in result["details"]["PLAN_REVISION_ABSENT"]
    # An absence document nobody verified in this process proves no absence.
    for document in (bare, retrieval_document(status="PROVEN_ABSENT")):
        result = assemble(ws, revision=document, inaugural=HEADER)
        assert result["reasons"] == ["PLAN_REVISION_NOT_VERIFIED"]
        assert result["details"]["PLAN_REVISION_NOT_VERIFIED"] == NOT_VERIFIED_HERE


def test_the_absent_revision_is_read_from_the_projection_never_assumed(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The inaugural rule without a declared absent revision opens nothing."""
    assert ABSENT["revision_ref"] not in (REPO / "ops/autonomy/strategic_reconcile.py").read_text()
    declare(
        monkeypatch,
        {
            EPISODE: [
                strategic_plan.EPISODE_DIGEST_RULE,
                strategic_reconcile.INAUGURAL_EPISODE_RULE,
                *strategic_reconcile.META_VIEW_RULES,
            ]
        },
    )
    result = assemble(ws, revision=retrieval(status="PROVEN_ABSENT"))
    assert result["reasons"] == ["PLAN_REVISION_ABSENT"]
    assert "declares no revision_rules.absent_revision" in result["details"]["PLAN_REVISION_ABSENT"]


def _closure_for_another_trigger() -> dict[str, Any]:
    """A closure of the same revision, derived for a pull request the episode does not cite."""
    other = strategic_reconcile.trigger_source(pull(number=9999), "Quantum-L9/other-repo")
    confirmed = live(
        pulls={"repos/Quantum-L9/other-repo/pulls/9999": pull(number=9999)},
        repositories={"repos/Quantum-L9/other-repo": {"default_branch": "main"}},
    )
    return closure(evidence=bundle(triggers=[("other.json", other)], live=confirmed))


def test_the_episode_derives_its_own_closure_and_cites_that(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    derived = closure()
    assert derived["status"] == "DERIVED"
    cited = {
        "ref": derived["closure"]["closure_ref"],
        "digest": derived["closure"]["closure_digest"],
    }
    # No file supplied: the in-process closure is cited. The same file supplied: a cross-check.
    assert assemble(ws)["episode"]["affected_closure"] == cited
    assert assemble(ws, closure=derived)["episode"]["affected_closure"] == cited
    # It is the same document whatever else the evidence bundle held when ``closure`` ran.
    fuller = closure(evidence=_fetched())
    assert fuller["closure"] == derived["closure"]
    # Declared dependencies and a chosen ref must be given to the episode as they were to closure.
    declared = closure(affects=[(TRIGGER_REF, "H1")], closure_ref="closure:named")
    result = assemble(
        ws, closure=declared, affects=[(TRIGGER_REF, "H1")], closure_ref="closure:named"
    )
    assert result["status"] == "ASSEMBLED", result
    assert result["episode"]["affected_closure"]["ref"] == "closure:named"
    refused = assemble(ws, closure=declared)
    assert refused["reasons"][0].startswith("CLOSURE_NOT_BOUND")


def test_an_episode_cites_a_closure_only_for_triggers_github_confirmed_in_this_run(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Trigger files are claims and seed no closure: without a live confirmation none is cited."""
    declare_all(monkeypatch)
    result = assemble(ws, live=None)
    assert result["status"] == "ASSEMBLED", result
    assert "affected_closure" not in result["episode"]
    refused = assemble(ws, live=None, closure=closure())
    assert refused["status"] == "REFUSED"
    assert refused["reasons"][0].startswith("CLOSURE_NOT_BOUND")
    calls: list[str] = []
    assert "affected_closure" in assemble(ws, live=live(calls=calls))["episode"]
    assert calls == [PULL_PATH, REPO_PATH]  # the pull request and its repository; nothing else


@pytest.mark.parametrize(
    ("answer", "fields"),
    [
        (pull(merged=False), "merged"),
        (pull(merge_commit_sha="b" * 40), "merge_commit_sha"),
        (pull(head={"sha": "a" * 40}), "head_sha"),
    ],
)
def test_a_live_episode_refuses_a_trigger_github_contradicts(
    ws: Path, monkeypatch: pytest.MonkeyPatch, answer: dict[str, Any], fields: str
) -> None:
    """Review N2. This used to be ASSEMBLED with the trigger counted and no word about it."""
    declare_all(monkeypatch)
    result = assemble(ws, live=live(pulls={PULL_PATH: answer}))
    assert result["status"] == "REFUSED" and "episode" not in result
    assert result["reasons"][0] == (
        f"TRIGGER_CONTRADICTED: {TRIGGER_REF}: FILE_DISAGREES_WITH_PUBLISHER: GitHub's answer "
        f"differs in {fields}"
    )
    assert result["trigger_sources_accepted"] == 0


def test_a_live_episode_lists_a_trigger_it_could_not_confirm_and_never_counts_it(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    side = pull(base={"ref": "release/9"})
    for fetchers, reason in (
        (live(failing=(PULL_PATH,)), "LIVE_FETCH_FAILED: gh api exited 1"),
        (live(pulls={PULL_PATH: side}), "MERGED_TO_NON_DEFAULT_BASE"),
    ):
        # The only trigger: nothing is left to make an episode of, and the reason is said.
        result = assemble(ws, live=fetchers)
        assert (result["status"], result["reasons"]) == ("REFUSED", ["NO_TRIGGER_SOURCES"])
        assert result["details"]["NO_TRIGGER_SOURCES"] == f"{TRIGGER_REF}: {reason}"
        assert result["trigger_sources_accepted"] == 0
        assert result["unconfirmed_triggers"] == [
            {"ref": TRIGGER_REF, "status": "claim", "reason": reason}
        ]
    # Beside a confirmed one, it is listed in the output and in the record, and cited nowhere.
    seven = f"repos/{GOVERNANCE_REPO}/pulls/7"
    other = strategic_reconcile.trigger_source(pull(number=7), GOVERNANCE_REPO)
    ref = other["trigger_source"]["ref"]
    result = assemble(ws, triggers=[other, trigger()], live=live(failing=(seven,)))
    assert result["status"] == "ASSEMBLED", result
    assert result["trigger_sources_accepted"] == 1
    assert result["episode"]["trigger_sources"] == [trigger()["trigger_source"]]
    (row,) = result["unconfirmed_triggers"]
    assert (row["ref"], row["status"]) == (ref, "claim")
    assert result["episode"]["provenance"]["unconfirmed_triggers"] == [row]
    assert "affected_closure" in result["episode"]
    citing = reasoning(observations=[{"ref": "o1", "statement": "s", "source_refs": [ref]}])
    refused = assemble(
        ws, triggers=[other, trigger()], live=live(failing=(seven,)), reasoning=citing
    )
    assert refused["reasons"] == [f"OBSERVATION_SOURCE_UNKNOWN: o1 cites {ref}"]


def test_a_wrong_file_cannot_pass_as_the_confirmed_trigger_whose_ref_it_repeats(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    wrong = strategic_reconcile.trigger_source(pull(merge_commit_sha="9" * 40), GOVERNANCE_REPO)
    assert wrong["trigger_source"]["ref"] == TRIGGER_REF
    for triggers in ([trigger(), wrong], [wrong, trigger()]):
        result = assemble(ws, triggers=triggers)
        assert result["status"] == "REFUSED"
        assert result["reasons"][0].startswith(f"TRIGGER_CONTRADICTED: {TRIGGER_REF}")


def test_a_supplied_closure_file_is_only_a_cross_check_never_the_source(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as undeclared:
        declare(undeclared, {})
        unbound = closure()  # derived, digest unbound
    declare_all(monkeypatch)
    bound = closure()

    def edited(**changes: Any) -> dict[str, Any]:
        return {**bound, "closure": {**bound["closure"], **changes}}

    # The reviewer's probe: edit the affected refs by hand, then recompute the digest by the
    # declared rule. Self-consistent, and not what this episode derives.
    forged = edited(affected_plan_refs=["G1"])
    forged["closure"]["closure_digest"] = strategic_reconcile.bound_digest(
        forged["closure"], "closure_digest"
    )
    assert forged["closure"]["closure_digest"] == _sha(
        {k: v for k, v in forged["closure"].items() if k != "closure_digest"}
    )
    other_revision = closure(
        retrieval=retrieval(
            revision_ref="plan:l9@r8", revision=sealed({**graph(), "revision_ref": "plan:l9@r8"})
        )
    )
    cases = [
        (forged, "differs in affected_plan_refs, closure_digest"),
        (unbound, "differs in closure_digest"),  # no closure_digest at all
        (edited(closure_digest="sha256:" + "0" * 64), "differs in closure_digest"),
        (edited(affected_plan_refs=["G1"]), "differs in affected_plan_refs"),
        (edited(plan_graph_digest="sha256:" + "0" * 64), "differs in plan_graph_digest"),
        (other_revision, "plan_revision_ref"),
        (_closure_for_another_trigger(), "trigger_sources"),
        (edited(invented_field=1), "differs in invented_field"),
        ({"status": "DERIVED", "closure": "hand-written"}, "not a closure result"),
        ([1, 2], "not a closure result"),
    ]
    for document, why in cases:
        refused = assemble(ws, closure=document)
        assert refused["status"] == "REFUSED", why
        assert refused["reasons"][0].startswith("CLOSURE_NOT_BOUND"), refused["reasons"]
        assert why in refused["reasons"][0], refused["reasons"]
        assert "episode" not in refused


def test_without_a_closure_digest_rule_no_closure_is_cited(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare(
        monkeypatch,
        {
            EPISODE: [
                strategic_plan.EPISODE_DIGEST_RULE,
                *strategic_reconcile.META_VIEW_RULES,
            ]
        },
    )
    result = assemble(ws)
    assert result["status"] == "ASSEMBLED", result
    assert "affected_closure" not in result["episode"]
    refused = assemble(ws, closure=closure())
    assert refused["reasons"][0].startswith("CLOSURE_NOT_BOUND: no closure digest rule")


def test_an_inaugural_episode_has_no_closure_to_cite(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bound_elsewhere = closure()
    declare_all(monkeypatch)
    absent = retrieval(status="PROVEN_ABSENT")
    result = assemble(ws, revision=absent, inaugural=HEADER)
    assert "affected_closure" not in result["episode"]
    refused = assemble(ws, revision=absent, inaugural=HEADER, closure=bound_elsewhere)
    assert refused["reasons"][0].startswith("CLOSURE_NOT_BOUND: no Plan revision exists")


def test_an_episode_over_a_revision_the_checker_rejects_is_refused(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    broken = retrieval(revision={**graph(), "nodes": []})
    for fetchers in (live(), None):
        result = assemble(ws, revision=broken, live=fetchers)
        assert result["status"] == "REFUSED"
        assert result["reasons"][0].startswith("REVISION_INVALID")


def test_an_unreadable_projection_is_a_named_refusal_not_a_crash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unreadable(name: str) -> dict[str, Any]:
        raise strategic_plan.ProjectionUnreadable(name)

    monkeypatch.setattr(strategic_plan, "load_schema", unreadable)
    assert strategic_reconcile.episode_refusal(None, [])["reasons"] == ["PROJECTION_UNRESOLVED"]


# =========================================================================== CLI


def _write(path: Path, document: Any) -> str:
    path.write_text(json.dumps(document), "utf-8")
    return str(path)


def _cli_files(tmp_path: Path) -> dict[str, str]:
    return {
        "trigger": _write(tmp_path / "trigger.json", trigger()),
        "state": _write(tmp_path / "state.json", state_snapshot()),
        "snapshot": _write(tmp_path / "snapshot.json", cc_snapshot(_cc_views())),
        "export": _write(tmp_path / "export.json", cc_export(cc_snapshot(_cc_views()))),
        "bundle": _write(tmp_path / "bundle.json", retrieval_document()),
        "item": _write(tmp_path / "item.json", ADVANCING),
        "reasoning": _write(tmp_path / "reasoning.json", reasoning()),
        "intel": str(_intel_index(tmp_path)),
        "workspace": str(workspace(tmp_path / "ws", CONTEXT_ENTRY)),
    }


def stand_in_for_the_verifier(monkeypatch: pytest.MonkeyPatch) -> None:
    """The verifier answers the retrieval document the ``--bundle`` file holds.

    For tests about what happens AFTER a verdict. The seam is the real one. The tests under
    "end to end" run the real verifier on real Memory records.
    """

    def verifier(bundle_path: Path, **_kwargs: Any) -> Any:
        return json.loads(bundle_path.read_text("utf-8"))

    monkeypatch.setattr(strategic_plan, "retrieve_verify_file", verifier)


def _run_every_subcommand(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    main, files, out = strategic_reconcile.main, _cli_files(tmp_path), {}
    args = ["evidence", "--trigger", files["trigger"], "--state", files["state"]]
    args += ["--cc-snapshot", files["snapshot"], "--cc-export", files["export"]]
    args += ["--cc-snapshot", str(tmp_path / "absent.json"), "--intel-index", files["intel"]]
    assert main(args) == 0
    out["evidence"] = json.loads(capsys.readouterr().out)
    files["evidence"] = _write(tmp_path / "evidence.json", out["evidence"])
    args = ["closure", "--bundle", files["bundle"], "--evidence", files["evidence"]]
    out["closure_exit"] = main([*args, "--satisfied-at", "implemented"])
    out["closure"] = json.loads(capsys.readouterr().out)
    assert main([*args, "--satisfied-at", "implemented", "--affects", "x"]) == 1
    assert "AFFECTS_INVALID" in json.loads(capsys.readouterr().out)["reason"]
    with pytest.raises(SystemExit):
        main(args)  # no --satisfied-at: no pass mark is assumed
    capsys.readouterr()
    out["classify_exit"] = main(["classify", "--file", files["item"]])
    out["classify"] = json.loads(capsys.readouterr().out)
    args = ["classify", "--file", files["item"], "--bundle", files["bundle"]]
    out["classify_plan_exit"] = main(args)
    out["classify_plan"] = json.loads(capsys.readouterr().out)
    idea = _write(tmp_path / "idea.json", {"item": "idea"})
    assert main(["classify", "--file", idea]) == 1
    capsys.readouterr()
    args = ["episode", "--trigger", files["trigger"], "--bundle", files["bundle"]]
    args += ["--reasoning", files["reasoning"], "--workspace", files["workspace"]]
    args += ["--evidence", files["evidence"], "--state", files["state"]]
    out["episode_exit"] = main(args)
    out["episode"] = json.loads(capsys.readouterr().out)
    assert main(["episode", "--trigger", str(tmp_path / "absent.json")]) == 1
    assert json.loads(capsys.readouterr().out)["reason"].startswith("UNREADABLE")
    return out


#: What the reader says of a file that is not a Memory read bundle, whatever it claims.
NOT_A_BUNDLE = (
    "PLAN_REVISION_NOT_VERIFIED: RETRIEVAL_FAILED: BUNDLE_MALFORMED: schema is not "
    "l9.strategic-plan-memory-read/v1"
)


def test_the_seam_mints_a_revision_for_verified_and_a_refusal_for_every_other_status() -> None:
    assert strategic_reconcile._verified_revision(None, None) is None  # no --bundle: not asked
    for status in strategic_plan.RETRIEVAL_EXIT:
        verdict = retrieval(status=status, reasons=["as the reader said it"])
        expected = "_Retrieval" if status == "VERIFIED" else "RevisionRefused"
        assert type(verdict).__name__ == expected, status
        found, why = strategic_reconcile.verified_revision(verdict)
        if status == "VERIFIED":
            assert found is not None
        else:
            assert (found, why) == (None, f"{status}: as the reader said it")
    source = (REPO / "ops/autonomy/strategic_reconcile.py").read_text("utf-8")
    assert source.count("return _Retrieval(") == 1  # the seam, and nothing else, mints one
    assert source.count("return RevisionRefused(") == 1
    assert source.count("strategic_plan.retrieve_verify_file(") == 1


def test_nothing_but_the_bundle_path_and_the_mode_contract_reaches_the_seam(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every flag a command has is given; the verifier is handed two paths and nothing else."""
    import inspect

    parameters = set(inspect.signature(strategic_reconcile._verified_revision).parameters)
    assert parameters == {"bundle_path", "mode_contract"}
    handed: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    def verifier(*args: Any, **kwargs: Any) -> dict[str, Any]:
        handed.append((args, kwargs))
        return retrieval_document()

    declare_all(monkeypatch)
    monkeypatch.setattr(strategic_plan, "retrieve_verify_file", verifier)
    monkeypatch.setattr(strategic_reconcile, "_live", lambda _args: live())
    files, main = _cli_files(tmp_path), strategic_reconcile.main
    evidence = _write(tmp_path / "evidence.json", bundle(state=state_snapshot()))
    declared = ["--affects", f"{TRIGGER_REF}=H1", "--closure-ref", "closure:named"]
    commands = [
        ["closure", "--bundle", files["bundle"], "--satisfied-at", "implemented", "--live"]
        + ["--trigger", files["trigger"], "--trigger-ref", TRIGGER_REF, "--cc-window", "now"]
        + declared,
        ["classify", "--bundle", files["bundle"], "--file", files["item"]],
        ["episode", "--bundle", files["bundle"], "--trigger", files["trigger"], "--live"]
        + ["--reasoning", files["reasoning"], "--workspace", files["workspace"]]
        + ["--meta-view-ref", CONTEXT_META["ref"], "--evidence", evidence]
        + ["--state", files["state"], "--inaugural", _write(tmp_path / "h.json", HEADER)]
        + ["--closure", str(tmp_path / "closure.json"), *declared],
    ]
    for command in commands:
        assert main(command) == 0, command[0]
        printed = capsys.readouterr().out
        (tmp_path / f"{command[0]}.json").write_text(printed, "utf-8")
    expected = ((Path(files["bundle"]),), {"mode_contract": strategic_reconcile.MODE_PATH})
    assert handed == [expected] * 3
    assert strategic_reconcile.MODE_PATH == REPO / "governance/planner-mode/MODE.yaml"


def test_cli_no_subcommand_runs_on_a_hand_written_verified_retrieval_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The file says VERIFIED everywhere. Nothing downstream runs on it, or repeats it."""
    declare(monkeypatch, {})
    out = _run_every_subcommand(tmp_path, capsys)
    assert out["evidence"]["mode"] == "files_only"
    assert {item["rung"] for item in out["evidence"]["items"]} == {"UNKNOWN"}  # files are claims
    claimed = {i["source_claim"]["rung"] for i in out["evidence"]["items"] if i["source_claim"]}
    assert claimed == {"implemented", "deployed", "qualified"}
    reasons = [row["reason"].partition(":")[0] for row in out["evidence"]["unavailable_sources"]]
    assert reasons.count("EXPORT_UNVERIFIABLE") == 1
    assert reasons.count("EXPORT_UNREADABLE") == 1
    assert (out["closure_exit"], out["closure"]["status"]) == (1, "REFUSED")
    assert out["closure"]["reasons"][0].startswith(NOT_A_BUNDLE)
    assert any(r.startswith("TRIGGER_IS_A_CLAIM") for r in out["closure"]["reasons"])
    assert (out["classify_exit"], out["classify"]["label"]) == (0, "ADVANCE")  # no revision asked
    assert (out["classify_plan_exit"], out["classify_plan"]["status"]) == (1, "REFUSED")
    assert out["classify_plan"]["reasons"][0].startswith(NOT_A_BUNDLE)
    assert out["episode_exit"] == 1
    assert out["episode"]["reasons"] == [
        "PLAN_REVISION_NOT_VERIFIED",
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]
    detail = out["episode"]["details"]["PLAN_REVISION_NOT_VERIFIED"]
    assert f"PLAN_REVISION_NOT_VERIFIED: {detail}" == NOT_A_BUNDLE
    for name in ("closure", "classify_plan", "episode"):
        printed = json.dumps(out[name])
        assert '"VERIFIED"' not in printed and "plan_graph_digest_binding" not in printed, name


def test_cli_declared_rules_do_not_open_the_seam(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    declare_all(monkeypatch)
    out = _run_every_subcommand(tmp_path, capsys)
    assert (out["closure_exit"], out["closure"]["status"]) == (1, "REFUSED")
    assert (out["episode_exit"], out["episode"]["reasons"]) == (
        1,
        ["PLAN_REVISION_NOT_VERIFIED"],
    )


def test_cli_assembles_once_the_rules_are_declared_and_the_verifier_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    declare_all(monkeypatch)
    stand_in_for_the_verifier(monkeypatch)
    calls: list[str] = []
    monkeypatch.setattr(strategic_reconcile, "_live", lambda _args: live(calls=calls))
    out = _run_every_subcommand(tmp_path, capsys)
    # A bundle file is claims whatever the revision: it seeds no closure.
    assert (out["closure_exit"], out["closure"]["status"]) == (1, "REFUSED")
    assert all(
        r.startswith(("TRIGGER_IS_A_CLAIM", "NO_TRIGGER")) for r in out["closure"]["reasons"]
    )
    assert (out["classify_plan_exit"], out["classify_plan"]["label"]) == (0, "ADVANCE")
    assert (out["episode_exit"], out["episode"]["status"]) == (0, "ASSEMBLED")
    assert out["episode"]["episode"]["current_meta_view"] == CONTEXT_META
    assert "affected_closure" not in out["episode"]["episode"]  # no --live: no closure cited
    assert calls == []
    files = _cli_files(tmp_path)
    args = ["episode", "--trigger", files["trigger"], "--bundle", files["bundle"]]
    args += ["--reasoning", files["reasoning"], "--workspace", files["workspace"], "--live"]
    args += ["--evidence", str(tmp_path / "evidence.json"), "--state", files["state"]]
    assert strategic_reconcile.main(args) == 0
    assembled = json.loads(capsys.readouterr().out)
    assert assembled["episode"]["affected_closure"]["digest"].startswith("sha256:")
    assert calls == [PULL_PATH, REPO_PATH]


def test_cli_live_mode_fetches_in_process_and_only_then_ranks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    files = _cli_files(tmp_path)
    main = strategic_reconcile.main
    calls: list[str] = []
    stub = live(
        snapshots={"now": cc_snapshot(_health_views())}, compare={LATER: "ahead"}, calls=calls
    )
    monkeypatch.setattr(strategic_reconcile, "_live", lambda _args: stub)
    assert main(["evidence", "--trigger", files["trigger"], "--no-intel", "--live"]) == 0
    evidence = json.loads(capsys.readouterr().out)
    assert evidence["mode"] == "live"
    assert {item["rung"] for item in evidence["items"]} == {"implemented", "deployed", "UNKNOWN"}
    assert calls[0] == PULL_PATH

    base = ["closure", "--bundle", files["bundle"], "--satisfied-at", "deployed"]
    # Live evidence alone is not enough: the revision still has to come from the verifier.
    assert main([*base, "--live", "--trigger", files["trigger"]]) == 1
    assert json.loads(capsys.readouterr().out)["reasons"] == [NOT_A_BUNDLE]
    stand_in_for_the_verifier(monkeypatch)
    assert main([*base, "--live", "--trigger", files["trigger"]]) == 0
    fetched = json.loads(capsys.readouterr().out)
    assert [row["ref"] for row in fetched["newly_eligible"]] == ["C5"]
    # The same evidence written to a file and read back is claims only.
    saved = _write(tmp_path / "live-evidence.json", evidence)
    assert main([*base, "--evidence", saved]) == 1
    read_back = json.loads(capsys.readouterr().out)
    assert read_back["status"] == "REFUSED" and "newly_eligible" not in read_back
    assert read_back["reasons"][0].startswith("TRIGGER_IS_A_CLAIM")
    for wrong in (
        base,
        [*base, "--live", "--trigger", files["trigger"], "--evidence", saved],
        [*base, "--evidence", saved, "--trigger", files["trigger"]],
    ):
        assert main(wrong) == 1
        assert json.loads(capsys.readouterr().out)["reason"].startswith("EVIDENCE_SOURCE")


def test_cli_prints_a_refusal_for_a_malformed_bundle_never_a_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = _cli_files(tmp_path)
    good = bundle()
    base = ["closure", "--bundle", files["bundle"], "--satisfied-at", "implemented"]
    for name, items in (
        ("source", [{"ref": "r", "digest": "sha256:" + "0" * 64, "source": "str"}]),
        ("subjects", [{**good["items"][0], "subject_refs": 5}]),
        ("unhashable", [{**good["items"][0], "ref": ["a"]}]),
    ):
        path = _write(tmp_path / f"{name}.json", {**good, "items": items})
        for extra in ([], ["--trigger-ref", "x"]):
            assert strategic_reconcile.main([*base, "--evidence", path, *extra]) == 1
            printed = json.loads(capsys.readouterr().out)
            assert printed["status"] == "REFUSED"
            assert any(r.startswith("EVIDENCE_INVALID: item 0") for r in printed["reasons"])
    for document in ([1], "text", {"schema": "l9.planner-evidence/v1", "items": {"a": 1}}):
        path = _write(tmp_path / "odd.json", document)
        assert strategic_reconcile.main([*base, "--evidence", path]) == 1
        assert json.loads(capsys.readouterr().out)["status"] == "REFUSED"


def test_cli_reports_an_unreadable_projection_with_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    real = strategic_plan.load_schema
    monkeypatch.setattr(strategic_plan, "load_schema", lambda name: real(name, tmp_path))
    trig = _write(tmp_path / "trigger.json", trigger())
    assert strategic_reconcile.main(["episode", "--trigger", trig]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "UNRESOLVED"


def test_no_subcommand_opens_a_socket_starts_a_process_or_writes_a_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Behavioural: every subcommand runs with the network, subprocesses and writes trapped."""
    import socket
    import subprocess

    calls: list[str] = []

    def trap(name: str) -> Any:
        def refuse(*_args: Any, **_kwargs: Any) -> Any:
            calls.append(name)
            raise AssertionError(f"{name} was called")

        return refuse

    declare_all(monkeypatch)
    (tmp_path / "in").mkdir()
    _cli_files(tmp_path / "in")  # inputs are written before the traps are set
    for module, names in (
        (socket, ("socket", "create_connection", "getaddrinfo")),
        (subprocess, ("Popen", "run", "check_output", "call")),
    ):
        for name in names:
            monkeypatch.setattr(module, name, trap(f"{module.__name__}.{name}"))
    for name in ("write_text", "write_bytes", "mkdir", "unlink", "rename", "replace", "touch"):
        monkeypatch.setattr(Path, name, trap(f"Path.{name}"))
    main = strategic_reconcile.main
    base = tmp_path / "in"
    args = [
        "evidence",
        "--trigger",
        str(base / "trigger.json"),
        "--state",
        str(base / "state.json"),
    ]
    args += ["--cc-snapshot", str(base / "snapshot.json")]
    assert main(args) == 0  # the default brief index is read through its own reader
    evidence = capsys.readouterr().out
    assert main(["trigger", "--repo", "o/r", "--evidence", str(base / "trigger.json")]) == 1
    assert main(["classify", "--file", str(base / "item.json")]) == 0
    capsys.readouterr()
    monkeypatch.undo()
    declare_all(monkeypatch)
    stand_in_for_the_verifier(monkeypatch)
    bundle_path = _write(tmp_path / "evidence.json", json.loads(evidence))
    for module, names in (
        (socket, ("socket", "create_connection", "getaddrinfo")),
        (subprocess, ("Popen", "run", "check_output", "call")),
    ):
        for name in names:
            monkeypatch.setattr(module, name, trap(f"{module.__name__}.{name}"))
    for name in ("write_text", "write_bytes", "mkdir", "unlink", "rename", "replace", "touch"):
        monkeypatch.setattr(Path, name, trap(f"Path.{name}"))
    args = ["closure", "--bundle", str(base / "bundle.json"), "--evidence", bundle_path]
    assert main([*args, "--satisfied-at", "implemented"]) == 1  # a bundle file is claims
    assert json.loads(capsys.readouterr().out)["status"] == "REFUSED"
    args = ["episode", "--trigger", str(base / "trigger.json")]
    args += ["--bundle", str(base / "bundle.json"), "--reasoning", str(base / "reasoning.json")]
    args += ["--workspace", str(base / "ws"), "--evidence", bundle_path]
    args += ["--state", str(base / "state.json")]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ASSEMBLED"
    assert calls == []


# =========================================================================== final review


_OTHER_TYPES: tuple[Any, ...] = (None, 5, "x", [1], {"k": 1}, True)


def _paths(document: Any, prefix: tuple[Any, ...] = (), skip: tuple[str, ...] = ()) -> Any:
    """Every key and index path of a JSON document, not descending below a ``skip`` key."""
    if isinstance(document, dict):
        for key, value in document.items():
            yield (*prefix, key)
            if key not in skip:
                yield from _paths(value, (*prefix, key), skip)
    elif isinstance(document, list):
        for index, value in enumerate(document):
            yield (*prefix, index)
            yield from _paths(value, (*prefix, index), skip)


def _malformed(document: Any, valid_as_null: tuple[str, ...], skip: tuple[str, ...] = ()) -> Any:
    """Malformed copies: each key deleted, and each value replaced by one of another JSON type."""
    for path in _paths(document, skip=skip):
        parent = copied = json.loads(json.dumps(document))
        for step in path[:-1]:
            parent = parent[step]
        original = parent[path[-1]]
        for value in _OTHER_TYPES:
            if type(value) is type(original) or (value is None and path[-1] in valid_as_null):
                continue
            parent[path[-1]] = value
            yield path, value, json.loads(json.dumps(copied))
        if isinstance(parent, dict):  # a list one row shorter is another valid document
            del parent[path[-1]]
            yield path, "<deleted>", copied


def test_a_mutated_evidence_or_state_bundle_is_refused_never_assembled(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review reproduction: 1407 of 1428 mutated bundles once gave ASSEMBLED. Now none does."""
    declare_all(monkeypatch)
    unreadable = [("trigger.json", trigger()), ("broken.json", {"not": "a trigger"})]
    evidence = json.loads(json.dumps(bundle(triggers=unreadable, state=state_snapshot())))
    assert evidence["unavailable_sources"] and len(evidence["items"]) > 1
    assert strategic_reconcile.evidence_problems(evidence) == []
    assert strategic_reconcile.state_snapshot_problems(state_snapshot()) == []
    assert assemble(ws, evidence=evidence)["status"] == "ASSEMBLED"
    counts = {"evidence": 0, "state": 0}
    for name, document, code, nullable, skip in (
        ("evidence", evidence, "EVIDENCE_INVALID", ("source_claim",), ()),
        ("state", state_snapshot(), "STATE_SNAPSHOT_INVALID", ("state_ref",), ("summary",)),
    ):
        for path, value, mutated in _malformed(document, nullable, skip):
            result = assemble(ws, **{name: mutated})
            assert result["status"] == "REFUSED", (name, path, value)
            assert "episode" not in result
            assert all(reason.startswith(code) for reason in result["reasons"]), (path, value)
            counts[name] += 1
    assert counts["evidence"] > 700 and counts["state"] > 100, counts


def test_evidence_and_state_bundles_as_their_tools_print_them_are_accepted() -> None:
    for document in (bundle(), proven(), _fetched(), bundle(triggers=[], state=state_snapshot())):
        assert strategic_reconcile.evidence_problems(json.loads(json.dumps(document))) == []
    for bad, why in (
        ([1], "the bundle is not an object"),
        ({**bundle(), "extra": 1}, "the bundle has an unknown field 'extra'"),
        ({**bundle(), "mode": "offline"}, "the bundle has an unknown mode"),
    ):
        assert strategic_reconcile.evidence_problems(bad)[0] == why
    moved = state_snapshot()
    moved["scopes"][0]["revision"] += 1  # the locator no longer names this revision
    assert strategic_reconcile.state_snapshot_problems(moved) == [
        "scope 0.state_ref is not the locator of its own revision"
    ]


def test_cli_a_mutated_bundle_is_refused_through_the_command_line_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    declare_all(monkeypatch)
    stand_in_for_the_verifier(monkeypatch)
    files = _cli_files(tmp_path)
    base = ["episode", "--trigger", files["trigger"], "--bundle", files["bundle"]]
    base += ["--reasoning", files["reasoning"], "--workspace", files["workspace"]]
    good = json.loads(json.dumps(bundle(state=state_snapshot())))
    evidence = _write(tmp_path / "evidence.json", good)
    assert strategic_reconcile.main([*base, "--evidence", evidence, "--state", files["state"]]) == 0
    capsys.readouterr()
    good["items"][0]["rung"] = "implemented and then some"
    broken_state = {**state_snapshot(), "scopes": [{"state_ref": STATE_LOCATOR}]}
    for flag, document, code in (
        ("--evidence", good, "EVIDENCE_INVALID: item 0.rung is not a rung"),
        ("--state", broken_state, "STATE_SNAPSHOT_INVALID: scope 0 has no scope"),
    ):
        args = [*base, "--evidence", evidence, "--state", files["state"]]
        args[args.index(flag) + 1] = _write(tmp_path / "mutated.json", document)
        assert strategic_reconcile.main(args) == 1
        assert json.loads(capsys.readouterr().out)["reasons"][0] == code


def test_cli_a_json_document_too_deep_to_read_is_a_refusal_not_a_recursion_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    deep = tmp_path / "deep.json"
    deep.write_text("[" * 100_000 + "]" * 100_000, "utf-8")
    files = _cli_files(tmp_path)
    main = strategic_reconcile.main
    for args in (
        ["trigger", "--repo", "o/r", "--evidence", str(deep)],
        ["classify", "--file", str(deep)],
        ["episode", "--trigger", str(deep)],
        ["episode", "--trigger", files["trigger"], "--reasoning", str(deep)],
    ):
        assert main(args) == 1, args
        assert json.loads(capsys.readouterr().out) == {
            "status": "REFUSED",
            "reason": "UNREADABLE: ValueError",
        }
    # What was read of the Plan is still said when another input is unreadable.
    for args in (
        ["closure", "--satisfied-at", "deployed", "--evidence", str(deep)],
        ["classify", "--file", str(deep)],
        ["episode", "--trigger", files["trigger"], "--reasoning", str(tmp_path / "gone.json")],
        ["closure", "--satisfied-at", "deployed"],
    ):
        assert main([*args, "--bundle", files["bundle"]]) == 1, args
        printed = json.loads(capsys.readouterr().out)
        assert printed["status"] == "REFUSED"
        assert printed["plan_reading"]["status"] == "RETRIEVAL_FAILED"
    # As the Memory read bundle itself it is refused, by the reader or here, never a traceback.
    assert main(["classify", "--file", files["item"], "--bundle", str(deep)]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "REFUSED"
    # As an evidence source it is recorded as unreadable, like any other unreadable source.
    assert main(["evidence", "--no-intel", "--trigger", str(deep), "--state", str(deep)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["items"] == [] and len(printed["unavailable_sources"]) == 2


def test_cli_an_input_no_reader_expected_is_malformed_input_never_a_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A brief index whose entry lists ``sections: 5`` breaks its own reader with a TypeError."""
    index = json.loads(_intel_index(tmp_path).read_text("utf-8"))
    index["entries"][1]["sections"] = 5
    path = _write(tmp_path / "odd-index.json", index)
    assert strategic_reconcile.main(["evidence", "--intel-index", path]) == 1
    assert json.loads(capsys.readouterr().out) == {
        "status": "REFUSED",
        "reason": "MALFORMED_INPUT: TypeError",
    }


def test_a_command_center_row_without_its_identifiers_is_record_unreadable() -> None:
    """A fetched row that lacks the fields its record is read from is named, never guessed."""
    views = {
        "health": [_deployments(deployment("ok"), deployment("no-commit", commit=None))],
        "executive": [_receipts(receipt("l9.state", receipt_digest="not-a-digest"))],
    }
    for document in (
        bundle(triggers=[], cc_snapshots=[("s.json", cc_snapshot(views))]),
        _fetched(snapshots={"now": cc_snapshot(views)}),
    ):
        rows = [r for r in document["unavailable_sources"] if r["reason"] == "RECORD_UNREADABLE"]
        assert [(r["kind"], r["locator"].partition("#")[2]) for r in rows] == [
            ("command_center_record", "executive/exec.conformance"),
            ("command_center_record", "health/health.deployments"),
        ]
        tails = set(by_tail(document))
        assert "health/health.deployments/ok/production" in tails
        assert not any("no-commit" in tail or "l9.state" in tail for tail in tails)


def test_an_episode_refuses_when_the_projected_enums_drop_the_values_it_writes(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    declared = strategic_plan.load_schema

    def renamed(name: str) -> dict[str, Any]:
        schema = json.loads(json.dumps(declared(name)))
        if name == EPISODE:
            outcomes = schema["properties"]["recommendation"]["fields"]["outcome"]
            outcomes["enum"] = [
                "propose_a_revision" if value == "propose_revision" else value
                for value in outcomes["enum"]
            ]
        return schema

    assert assemble(ws)["status"] == "ASSEMBLED"
    monkeypatch.setattr(strategic_plan, "load_schema", renamed)
    result = assemble(ws)
    assert result["status"] == "REFUSED"
    assert result["reasons"][0] == (
        "SCHEMA_VOCABULARY_CHANGED: the projected enums no longer carry these values"
    )


# =========================================================================== end to end
#
# This module's CLI with the shipped verifier: real Memory records, the operator's events read
# from a scratch host transcript, and the proposed Foundation rules added to the projection.

R1_ID, R2_ID = "00000000-0000-4000-8000-000000000001", "00000000-0000-4000-8000-000000000002"
REVOCATION_ID = "00000000-0000-4000-8000-0000000000aa"
E1, E2, E_REVOKE = (f"e0000000-0000-4000-8000-00000000000{n}" for n in (1, 2, 3))
R1, R2 = fx.graph("r1"), fx.graph("r2", "r1")
#: A goal and a commitment of both fixture revisions, and the commitment the trigger affects.
PLAN_ITEM = {**ADVANCING, "advances_goal_ref": "n:00", "supported_by_ref": "n:02"}


def _admitted(doc: dict[str, Any], base: dict[str, Any] | None, event: str) -> dict[str, Any]:
    """The operator's event whose typed line admitted ``doc`` over ``base``."""
    return fx.event_envelope(fx.instruction_line(fx.candidate_for(doc, base)), event_uuid=event)


ADMIT_R1, ADMIT_R2 = _admitted(R1, None, E1), _admitted(R2, R1, E2)
STORED_R1 = fx.stored(R1, manifest_id=R1_ID, event_ref=E1)
STORED_R2 = fx.stored(R2, R1, manifest_id=R2_ID, predecessor_id=R1_ID, event_ref=E2)
R2_CANDIDATE = fx.candidate_for(R2, R1)["candidate_digest"]
WITHDRAWN_R2 = [
    *STORED_R1,
    *STORED_R2,
    fx.revocation(R2_CANDIDATE, event_ref=E_REVOKE, record_id=REVOCATION_ID),
]
REVOKE_R2 = fx.event_envelope(fx.revocation_line(R2_CANDIDATE), event_uuid=E_REVOKE)


@pytest.fixture
def hosted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Any:
    """``run(document, events)``: every ``--bundle`` command over one file, in a hosted session
    whose transcript holds the given ``get_event`` calls. ``{command: (exit code, output)}``."""
    home = tmp_path / "home"
    monkeypatch.setattr(strategic_plan, "host_binding", lambda: fx.HOSTED_HOST)
    monkeypatch.setattr(strategic_plan, "_home", lambda: home)
    monkeypatch.setattr(strategic_reconcile, "_live", lambda _args: live())
    files = _cli_files(tmp_path)
    item = _write(tmp_path / "plan-item.json", PLAN_ITEM)

    def run(document: Any, *events: dict[str, Any], episode_args: tuple[str, ...] = ()) -> Any:
        path = _write(tmp_path / "memory-read.json", document)
        for event in events:
            fx.record_get_event(home, event)
        trigger_args = ["--live", "--trigger", files["trigger"], "--affects"]
        trigger_args += [f"{TRIGGER_REF}=n:02"]
        out: dict[str, tuple[int, dict[str, Any]]] = {}
        for command, args in {
            "classify": ["--file", item],
            "closure": [*trigger_args, "--satisfied-at", "implemented"],
            "episode": [
                *[*trigger_args, "--reasoning", files["reasoning"], "--state", files["state"]],
                *["--workspace", files["workspace"], *episode_args],
            ],
        }.items():
            code = strategic_reconcile.main([command, "--bundle", path, *args])
            out[command] = (code, json.loads(capsys.readouterr().out))
        return out

    run.path = tmp_path / "memory-read.json"  # type: ignore[attr-defined]
    run.header = _write(  # type: ignore[attr-defined]
        tmp_path / "header.json", {**HEADER, "plan_ref": fx.PLAN}
    )
    return run


@pytest.fixture
def ruled(monkeypatch: pytest.MonkeyPatch) -> None:
    """The bound projection, declaring exactly the F-1, F-2, F-3 and F-6 rules."""
    declare_all(monkeypatch)
    declared = strategic_plan.load_schema
    schemas = dict(zip((GRAPH, strategic_plan.CANDIDATE_SCHEMA), fx.ruled_schemas(), strict=True))
    monkeypatch.setattr(
        strategic_plan, "load_schema", lambda name: schemas.get(name) or declared(name)
    )
    monkeypatch.setattr(strategic_plan, "load_payload", lambda _name: fx.ruled_authority())


def _refused_everywhere(out: Any, code: str, status: str) -> None:
    for command, (exit_code, printed) in out.items():
        assert (exit_code, printed["status"]) == (1, "REFUSED"), command
        assert printed["reasons"][0].partition(":")[0] == code, printed["reasons"]
        assert printed["plan_reading"]["status"] == status
        said = printed.get("details", {}).get(code) or printed["reasons"][0]
        for reason in printed["plan_reading"]["reasons"]:
            assert reason in said, "the reader's reasons are carried verbatim"
        assert not {"label", "closure", "episode"} & set(printed), command


def test_a_revision_the_operator_admitted_runs_every_command(hosted: Any, ruled: None) -> None:
    out = hosted(fx.bundle(STORED_R1), ADMIT_R1)
    assert {name: code for name, (code, _printed) in out.items()} == {
        "classify": 0,
        "closure": 0,
        "episode": 0,
    }, out
    classified, closed, assembled = (out[name][1] for name in ("classify", "closure", "episode"))
    assert classified["label"] == "ADVANCE"
    assert classified["basis"]["plan_resolution"] == {
        "status": "CHECKED",
        "advances_goal_ref": "RESOLVED",
        "supported_by_ref": "RESOLVED",
    }
    assert closed["status"] == "DERIVED"
    assert closed["closure"]["plan_revision_ref"] == R1["revision_ref"]
    assert closed["closure"]["plan_graph_digest"] == R1["graph_digest"]
    assert closed["closure"]["affected_plan_refs"] == ["n:00", "n:02"]
    episode = assembled["episode"]
    assert episode["plan_revision_ref"] == R1["revision_ref"]
    assert episode["provenance"]["plan"]["manifest_record"]["record_id"] == R1_ID
    assert episode["affected_closure"]["digest"] == closed["closure"]["closure_digest"]
    for printed in (classified, closed, assembled):
        assert printed["plan_reading"] == {
            "status": "VERIFIED",
            "reasons": [],
            "revision_ref": R1["revision_ref"],
            "withdrawn": [],
            "warnings": [],
        }
    # The one builder of Memory arguments takes the assembled document as it is.
    arguments = pw.episode_arguments(episode, key=fx.KEY, agent_id=fx.AGENT)
    assert json.loads(arguments["content"]) == episode
    assert assembled["writes"] == "none" and "arguments" not in assembled


def test_the_same_bundle_without_the_operators_event_is_refused(hosted: Any, ruled: None) -> None:
    out = hosted(fx.bundle(STORED_R1))
    _refused_everywhere(out, "PLAN_REVISION_NOT_VERIFIED", "ADMISSION_UNVERIFIED")
    assert f"fetch event {E1} of session {fx.REMOTE}" in out["classify"][1]["reasons"][0]


def test_an_empty_complete_listing_is_a_proven_absence_and_no_plan(
    hosted: Any, ruled: None
) -> None:
    out = hosted(fx.bundle([]))
    # The inaugural case is declared here, so the episode asks for its header and refuses.
    assert out["episode"][0] == 1
    assert out["episode"][1]["reasons"][0].startswith("INAUGURAL_HEADER_MISSING")
    assert out["episode"][1]["plan_reading"]["status"] == "PROVEN_ABSENT"
    del out["episode"]
    _refused_everywhere(out, "PLAN_REVISION_ABSENT", "PROVEN_ABSENT")
    inaugural = hosted(fx.bundle([]), episode_args=("--inaugural", hosted.header))["episode"]
    assert (inaugural[0], inaugural[1]["status"]) == (0, "ASSEMBLED"), inaugural
    assert inaugural[1]["episode"]["plan_revision_ref"] == ABSENT["revision_ref"]
    # An incomplete empty listing proves nothing, so it opens no inaugural episode either.
    partial = fx.bundle([], complete=False)
    out = hosted(partial, episode_args=("--inaugural", hosted.header))
    _refused_everywhere(out, "PLAN_REVISION_NOT_VERIFIED", "RETRIEVAL_FAILED")


def test_a_withdrawn_head_runs_on_the_revision_beneath_and_every_output_says_so(
    hosted: Any, ruled: None
) -> None:
    out = hosted(fx.bundle(WITHDRAWN_R2), ADMIT_R1, ADMIT_R2, REVOKE_R2)
    read = strategic_plan.retrieve_verify_file(hosted.path)
    for command, (code, printed) in out.items():
        assert code == 0, (command, printed)
        reading = printed["plan_reading"]
        assert reading["revision_ref"] == R1["revision_ref"]
        assert [row["revision_ref"] for row in reading["withdrawn"]] == [R2["revision_ref"]]
        assert [w.partition(":")[0] for w in reading["warnings"]] == ["HEAD_ADMISSION_WITHDRAWN"]
        assert reading == {key: read[key] for key in reading}  # the reader's words, unchanged
    assert out["closure"][1]["closure"]["plan_revision_ref"] == R1["revision_ref"]
    episode = out["episode"][1]["episode"]
    assert episode["plan_revision_ref"] == R1["revision_ref"]
    # The record itself says it, not only what was printed around it, and Memory takes it.
    assert episode["provenance"]["plan_reading"] == out["episode"][1]["plan_reading"]
    arguments = pw.episode_arguments(episode, key=fx.KEY, agent_id=fx.AGENT)
    assert json.loads(arguments["content"]) == episode


def test_an_odd_error_text_keeps_the_readers_status_and_is_printed_escaped(hosted: Any) -> None:
    """Review N4: a lone surrogate in the bundle's error lost PERMISSION_DENIED, or crashed."""
    for outcome, status in (
        ("DENIED", "PERMISSION_DENIED"),
        ("UNAVAILABLE", "SERVICE_UNAVAILABLE"),
        ("ERROR", "RETRIEVAL_FAILED"),
    ):
        out = hosted(fx.bundle([], outcome=outcome, error="no \ud800 grant"))
        _refused_everywhere(out, "PLAN_REVISION_NOT_VERIFIED", status)
        assert "no \ud800 grant" in out["episode"][1]["plan_reading"]["reasons"][0]


def test_a_revoked_ancestor_and_a_duplicate_manifest_are_carried_as_warnings(
    hosted: Any, ruled: None
) -> None:
    withdrawn = fx.candidate_for(R1, None)["candidate_digest"]
    records = [
        *STORED_R1,
        *STORED_R2,
        {**STORED_R2[-1], "record_id": REVOCATION_ID[:-1] + "b"},
        fx.revocation(withdrawn, event_ref=E_REVOKE, record_id=REVOCATION_ID),
    ]
    revoke = fx.event_envelope(fx.revocation_line(withdrawn), event_uuid=E_REVOKE)
    for command, (code, printed) in hosted(fx.bundle(records), ADMIT_R1, ADMIT_R2, revoke).items():
        assert code == 0, (command, printed)
        assert printed["plan_reading"]["revision_ref"] == R2["revision_ref"]
        named = {w.partition(":")[0] for w in printed["plan_reading"]["warnings"]}
        assert named == {"REVOKED_ANCESTOR", "DUPLICATE_MANIFEST"}


def test_a_head_that_may_be_stale_or_was_revoked_is_no_revision(hosted: Any, ruled: None) -> None:
    out = hosted(fx.bundle([*STORED_R1, *STORED_R2]), ADMIT_R1)
    _refused_everywhere(out, "PLAN_REVISION_NOT_VERIFIED", "HEAD_UNCERTAIN")
    first = fx.candidate_for(R1, None)["candidate_digest"]
    records = [*STORED_R1, fx.revocation(first, event_ref=E_REVOKE, record_id=REVOCATION_ID)]
    out = hosted(
        fx.bundle(records), fx.event_envelope(fx.revocation_line(first), event_uuid=E_REVOKE)
    )
    _refused_everywhere(out, "PLAN_REVISION_NOT_VERIFIED", "ADMISSION_REVOKED")
    assert out["closure"][1]["plan_reading"]["withdrawn"][0]["revision_ref"] == R1["revision_ref"]


def test_a_retrieval_document_or_a_bare_revision_is_not_a_memory_read(
    hosted: Any, ruled: None
) -> None:
    """Even the reader's own VERIFIED document, saved and handed back, is a claim."""
    hosted(fx.bundle(STORED_R1), ADMIT_R1)
    verified = strategic_plan.retrieve_verify_file(hosted.path)
    assert verified["status"] == "VERIFIED"
    for document in (verified, R1, {**verified, "schema": strategic_plan.READ_SCHEMA}, [], None):
        out = hosted(document)
        _refused_everywhere(out, "PLAN_REVISION_NOT_VERIFIED", "RETRIEVAL_FAILED")


def test_on_the_bound_projection_an_admitted_plan_reads_verified(hosted: Any) -> None:
    """The operator's event is there, the content is whole and the bound rules are declared."""
    out = hosted(fx.bundle(STORED_R1), ADMIT_R1)
    assert "PLAN_REVISION_NOT_VERIFIED" not in json.dumps(out)


def test_without_the_rules_nothing_reads_verified(
    hosted: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The operator's event is there and the content is whole; the rules are not declared."""
    unruled = dict(zip((GRAPH, strategic_plan.CANDIDATE_SCHEMA), fx.UNRULED, strict=True))
    bound = strategic_plan.load_schema
    monkeypatch.setattr(
        strategic_plan, "load_schema", lambda name: unruled.get(name) or bound(name)
    )
    monkeypatch.setattr(strategic_plan, "load_payload", lambda _name: fx.UNRULED_AUTHORITY)
    out = hosted(fx.bundle(STORED_R1), ADMIT_R1)
    _refused_everywhere(out, "PLAN_REVISION_NOT_VERIFIED", "ADMISSION_UNVERIFIED")
    assert "GRAPH_DIGEST_UNBOUND" in out["closure"][1]["reasons"][0]
    _refused_everywhere(hosted(fx.bundle([])), "PLAN_REVISION_ABSENT", "PROVEN_ABSENT")


def test_reading_the_plan_opens_no_socket_starts_no_process_and_writes_nothing(
    hosted: Any, ruled: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import socket
    import subprocess

    hosted(fx.bundle(STORED_R1), ADMIT_R1)  # writes the inputs and the transcript
    calls: list[str] = []

    def trap(name: str) -> Any:
        def refuse(*_args: Any, **_kwargs: Any) -> Any:
            calls.append(name)
            raise AssertionError(f"{name} was called")

        return refuse

    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    for name in ("socket", "create_connection", "getaddrinfo"):
        monkeypatch.setattr(socket, name, trap(f"socket.{name}"))
    for name in ("Popen", "run", "check_output", "call"):
        monkeypatch.setattr(subprocess, name, trap(f"subprocess.{name}"))
    for name in ("write_text", "write_bytes", "mkdir", "unlink", "rename", "replace", "touch"):
        monkeypatch.setattr(Path, name, trap(f"Path.{name}"))
    verdict = strategic_reconcile._verified_revision(hosted.path, strategic_reconcile.MODE_PATH)
    assert strategic_reconcile.verified_revision(verdict)[0] == R1
    assert calls == []
    assert before == {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}


def test_cli_an_unreadable_projection_while_reading_the_plan_is_exit_2(
    hosted: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    real = strategic_plan.load_payload
    monkeypatch.setattr(strategic_plan, "load_payload", lambda name: real(name, tmp_path))
    item = _write(tmp_path / "i.json", PLAN_ITEM)
    path = _write(tmp_path / "read.json", fx.bundle(STORED_R1))
    assert strategic_reconcile.main(["classify", "--file", item, "--bundle", path]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "UNRESOLVED"
