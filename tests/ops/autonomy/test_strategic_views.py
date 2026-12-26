"""The seven Planner views and the Meta-Planner episode continuity record (SPA-01 PR-4).

The derivations are exercised through ``strategic_views.render`` with a verifier result minted
here through the module's private constructor, imported explicitly below: tests may do that,
no CLI argument and no file can. Ranking evidence is passed as ``proofs`` (fetched in-process);
a file is a claim. The command line is exercised end to end on real Memory read bundles with
the verifier's own fixtures (``strategic_plan_fixture``), under a scratch host transcript.
"""

from __future__ import annotations

import copy
import json
import random
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategic_plan  # noqa: E402
import strategic_plan_fixture as fx  # noqa: E402
import strategic_views  # noqa: E402
from strategic_views import _mint  # noqa: E402  (test-only: the verifier's private constructor)

RULE = strategic_plan.GRAPH_DIGEST_RULE
pytestmark = pytest.mark.usefixtures("undeclared_plan_projection")
with fx.undeclared_projection():
    REAL = strategic_views.load_schemas()


@pytest.fixture(autouse=True)
def _scratch_host(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Any:
    """A hosted session whose transcript is under a scratch home: no test reads this host's."""
    home = tmp_path_factory.mktemp("host-home")
    monkeypatch.setattr(strategic_plan, "host_binding", lambda: fx.HOSTED_HOST)
    monkeypatch.setattr(strategic_plan, "_home", lambda: home)
    return home


def _schemas(*, digest_rule: bool) -> dict[str, dict[str, Any]]:
    """The bound projection with the graph digest coverage rule declared, or not declared."""
    schemas = copy.deepcopy(REAL)
    listed = [rule for rule in schemas["graph"].get("semantic_rules", []) if rule != RULE]
    schemas["graph"]["semantic_rules"] = [*listed, RULE] if digest_rule else listed
    return schemas


#: The projection as it reads once Quantum-L9/.github declares the digest coverage rule (F-2).
SCHEMAS = _schemas(digest_rule=True)
UNBOUND = _schemas(digest_rule=False)
MODE = {"views": list(strategic_views.VIEW_NAMES)}


def digest(char: str) -> str:
    return "sha256:" + char * 64


T, G, H, C = "strategic_target", "strategic_goal", "strategic_hypothesis", "strategic_commitment"
LANE_2 = "state:l9.cto.campaign/campaign-x|lane/lane-1@2#" + "b" * 64
LANE_3 = "state:l9.cto.campaign/campaign-x|lane/lane-1@3#" + "c" * 64
CAMPAIGN = "state:l9.cto.campaign/campaign-x|campaign@7#" + "d" * 64
SESSION = "state:l9.session/5e55|session@7#" + "e" * 64
GONE = "state:l9.cto.campaign/campaign-x|lane/lane-0@4#" + "f" * 64


def node(ref: str, kind: str, statement: str, *evidence: str) -> dict[str, Any]:
    found: dict[str, Any] = {"ref": ref, "kind": kind, "statement": statement}
    if evidence:
        found["evidence_refs"] = list(evidence)
    return found


def rel(ref: str, relation: str, source: str, target: str, hypothesis: str = "") -> dict[str, Any]:
    found = {"ref": ref, "relation": relation, "source_ref": source, "target_ref": target}
    if hypothesis:
        found["hypothesis_ref"] = hypothesis
    return found


def bind(doc: dict[str, Any]) -> dict[str, Any]:
    """Set ``graph_digest`` to the digest of the content, by the declared coverage rule."""
    body = {key: value for key, value in doc.items() if key != "graph_digest"}
    doc["graph_digest"] = strategic_views.semantic_digest(body)
    return doc


def graph() -> dict[str, Any]:
    """Three goals, eleven targets, three hypotheses, four commitments, all five relations."""
    return bind(
        {
            "schema": "l9.strategic-plan-graph/v1",
            "plan_ref": "plan:l9",
            "revision_ref": "plan:l9@r2",
            "predecessor_revision_ref": "plan:l9@r1",
            "strategic_authority_ref": "l9.authority/strategic",
            "scope": "organization",
            "strategic_intent_refs": ["intent:continuous-organization"],
            "objective_refs": ["objective:planner-operational"],
            "nodes": [
                node("g:mission", G, "The organization runs continuously"),
                node("g:continuity", G, "Execution continues across sessions"),
                node("g:workforce", G, "Work is done by an on-demand workforce"),
                node("t:01", T, "State is live", "e:1"),
                node("t:02", T, "The Plan persists in Memory", "e:missing"),
                node("t:03", T, "A master CTO resumes from State"),
                node("t:04", T, "One thin domain exists"),
                node("t:05", T, "A workforce pool serves the domain"),
                node("t:06", T, "Lanes are scheduled by a broker"),
                node("t:07", T, "Lanes are scheduled by each CTO"),
                node("t:08", T, "Continuity through a session bridge"),
                node("t:09", T, "Continuity through native integrations"),
                node("t:10", T, "A second host resumes the same work"),
                node("t:11", T, "An unplaced experiment"),
                node("h:1", H, "Native integrations make a second host cheap"),
                node("h:old", H, "A broker removes scheduling conflicts"),
                node("h:new", H, "CTO-local scheduling removes scheduling conflicts"),
                node("c:1", C, "Finish the continuity witness first"),
                node("c:2", C, "Keep one Plan and one Plan Keeper"),
                node("c:3", C, "No new runtime for planning"),
                node("c:4", C, "Reuse the existing workforce tooling"),
            ],
            "relations": [
                rel("r:01", "advances", "g:continuity", "g:mission"),
                rel("r:02", "advances", "g:workforce", "g:mission"),
                rel("r:03", "advances", "t:01", "g:continuity"),
                rel("r:04", "advances", "t:02", "g:continuity"),
                rel("r:05", "advances", "t:03", "g:continuity"),
                rel("r:06", "advances", "t:04", "g:workforce"),
                rel("r:07", "advances", "t:05", "g:workforce"),
                rel("r:08", "advances", "t:06", "g:workforce"),
                rel("r:09", "advances", "t:07", "g:workforce"),
                rel("r:10", "advances", "t:08", "g:continuity"),
                rel("r:11", "advances", "t:09", "g:continuity"),
                rel("r:12", "advances", "t:10", "g:mission"),
                rel("r:13", "advances", "c:1", "g:continuity"),
                rel("r:14", "advances", "c:2", "g:mission"),
                rel("r:20", "depends_on", "t:02", "t:01"),
                rel("r:21", "depends_on", "t:03", "t:01"),
                rel("r:22", "depends_on", "t:03", "x:gate"),
                rel("r:23", "depends_on", "t:05", "t:04"),
                rel("r:30", "enables", "t:09", "t:10", "h:1"),
                rel("r:31", "enables", "c:4", "t:11", "h:old"),
                rel("r:40", "conflicts_with", "t:06", "t:07"),
                rel("r:50", "supersedes", "t:09", "t:08"),
                rel("r:51", "supersedes", "h:new", "h:old"),
                rel("r:52", "supersedes", "c:1", "x:prior-commitment"),
            ],
            "provenance": {"source": "fixture"},
        }
    )


GRAPH_DIGEST = graph()["graph_digest"]


def verified(revision: dict[str, Any] | None = None, **admission: Any) -> Any:
    """What the in-process verifier returns for an admitted head, minted as it would mint it."""
    found = revision if revision is not None else graph()
    block = {
        "status": "VERIFIED",
        "manifest_record_id": "mem:m2",
        "lineage": [
            {"revision_ref": "plan:l9@r1", "record_id": "mem:m1"},
            {"revision_ref": "plan:l9@r2", "record_id": "mem:m2"},
        ],
        "graph_digest": found.get("graph_digest"),
        "graph_digest_binding": "VERIFIED",
        "withdrawn": [],
        "warnings": [],
    }
    block.update(admission)
    return _mint("VERIFIED", found, block)


def item(
    ref: str,
    subjects: list[str],
    rung: str,
    claim: str = "observed",
    locator: str = "",
    char: str = "1",
    kind: str = "",
) -> dict[str, Any]:
    """One evidence item this process fetched from its publisher (a proof)."""
    return {
        "ref": ref,
        "digest": digest(char),
        "source": {
            "kind": kind or ("state" if locator else "merged_pr"),
            "locator": locator or f"pr:{ref}",
        },
        "subject_refs": subjects,
        "rung": rung,
        "claim_status": claim,
        "provenance": strategic_views.FETCHED,
        "statement": f"evidence {ref}",
    }


def proofs() -> list[dict[str, Any]]:
    return [
        item("e:1", ["t:01"], "deployed"),
        item("e:2", ["t:01"], "implemented"),
        item("e:3", ["t:04"], "operational", claim="hypothesized"),
        item("e:4", ["t:09"], "qualified"),
        item("e:5", ["t:09"], "qualified", claim="contradicted"),
        item("e:6", ["x:gate"], "operational"),
        item("e:7", ["t:06"], "UNKNOWN"),
        item("e:8", ["t:05"], "implemented", locator=LANE_3),
    ]


def evidence_file(items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """The same items as a caller-supplied bundle file: claims, whatever they say of themselves."""
    return {
        "schema": "l9.planner-evidence/v1",
        "items": proofs() if items is None else items,
        "unavailable_sources": [{"kind": "command_center", "reason": "HTTP 503"}],
        "authority_effect": "none",
    }


def state() -> dict[str, Any]:
    """A snapshot with the keys ``planner_state.py snapshot`` emits (payload values replaced)."""
    return {
        "schema": "l9.planner-state-snapshot/v1",
        "status": "OK",
        "reasons": [],
        "backend": "STATE_BACKEND state",
        "coverage": {"discovery": "partial", "reason": "state.list is not admitted"},
        "roots": [
            {"kind": "campaign", "name": "campaign-x", "outcome": "FOUND", "source": "named"},
            {"kind": "repo", "name": "Quantum-L9/x", "outcome": "NOT_FOUND", "source": "walk"},
        ],
        "scopes": [
            {
                "state_ref": LANE_3,
                "scope": "l9.cto.campaign/campaign-x",
                "object": "lane/lane-1",
                "kind": "lane",
                "revision": 3,
                "digest": "c" * 64,
                "lifecycle": "active",
                "summary": {
                    "campaign": "campaign-x",
                    "lane": "lane-1",
                    "state": "blocked",
                    "repo": "Quantum-L9/x",
                    "builder": {"agent": "claude-code", "session": "5e55"},
                    "prs": [{"number": 55, "state": "open", "head": "0" * 40}],
                    "blocker": {"what": "pool not provisioned", "owner": "ops-team"},
                    "claim_state": None,
                },
            },
            {
                "state_ref": CAMPAIGN,
                "scope": "l9.cto.campaign/campaign-x",
                "object": "campaign",
                "kind": "campaign",
                "revision": 7,
                "digest": "d" * 64,
                "lifecycle": "active",
                "summary": {
                    "campaign": "campaign-x",
                    "status": "open",
                    "cto_session": "5e55",
                    "repos": ["Quantum-L9/x"],
                    "lane_ids": ["lane-1"],
                    "pool": [],
                    "pool_truncated": False,
                    "decisions": {"total": 2, "pending": 1, "pending_ids": ["d-1"]},
                    "updated_at": "2026-12-24T17:37:51Z",
                },
            },
            {
                "state_ref": SESSION,
                "scope": "l9.session/5e55",
                "object": "session",
                "kind": "session",
                "revision": 7,
                "digest": "e" * 64,
                "lifecycle": "active",
                "summary": {
                    "actor": "claude-code",
                    "blockers": 0,
                    "ended_at": None,
                    "next_action": "",
                    "objective": "payload text that must never be copied into a view",
                    "owned_prs": [{"number": 55, "repo": "Quantum-L9/x"}],
                    "repositories": ["Quantum-L9/x"],
                    "session": "5e55",
                    "surface": "claude-code-web",
                    "updated_at": "2026-12-24T17:37:51Z",
                },
            },
        ],
        "absent": [
            {
                "detail": "",
                "object": "reservations",
                "outcome": "NOT_FOUND",
                "scope": "l9.cto.repo/Quantum-L9/x",
            }
        ],
        "events": [
            {
                "basis": "SINCE",
                "coverage": "complete",
                "cursor": "c-1",
                "cursor_invalid": False,
                "event_count": 8,
                "high_water_seq": 8,
                "outcome": "FOUND",
                "resync": False,
                "scope": "l9.session/5e55",
            }
        ],
        "changed_since_basis": "SINCE",
        "changed_since": [
            {"state_ref_before": LANE_2, "state_ref_now": LANE_3, "before_resolution": "found"},
            {"state_ref_before": GONE, "state_ref_now": None, "outcome": "NOT_FOUND"},
            {"state_ref_before": None, "state_ref_now": SESSION},
        ],
        "persistable": {
            "schema": "l9.planner-state-observation/v1",
            "tag": "strategic-state-observation",
            "scopes": [],
            "cursors": [],
            "coverage": "partial",
            "authority_effect": "none",
        },
        "authority_effect": "none",
    }


def render(result: Any = None, **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("schemas", SCHEMAS)
    kwargs.setdefault("mode", MODE)
    return strategic_views.render(result if result is not None else verified(), **kwargs)


def full() -> dict[str, Any]:
    """Every input present: fetched proofs, the same items as a file, and a State snapshot."""
    return render(proofs=proofs(), evidence=evidence_file(), state=state())


def refused(result: Any = None, **kwargs: Any) -> list[str]:
    with pytest.raises(strategic_views.ViewsRefused) as caught:
        render(result, **kwargs)
    return caught.value.reasons


def unknown_reasons(doc: dict[str, Any], view: str) -> list[tuple[str, str]]:
    return [(u["subject"], u["reason"]) for u in doc["unknowns"] if u["view"] == view]


def cite(ref: str, kind: str = "merged_pr", locator: str = "") -> dict[str, str]:
    return {"ref": ref, "source_kind": kind, "locator": locator or f"pr:{ref}"}


def without(value: Any, *keys: str) -> Any:
    """*value* with every occurrence of *keys* removed, at any depth."""
    if isinstance(value, dict):
        return {k: without(v, *keys) for k, v in value.items() if k not in keys}
    if isinstance(value, list):
        return [without(v, *keys) for v in value]
    return value


# --------------------------------------------------------------------------- the document


def test_the_fixture_is_a_structure_valid_revision() -> None:
    verdict = strategic_plan.check_graph(graph(), SCHEMAS["graph"], SCHEMAS["candidate"])
    assert verdict["status"] == "STRUCTURE_VALID", verdict["findings"]


def test_the_document_cites_the_one_revision_it_was_derived_from() -> None:
    doc = full()
    assert doc["schema"] == "l9.planner-views/v1"
    assert doc["status"] == "RENDERED"
    assert (doc["plan_ref"], doc["revision_ref"]) == ("plan:l9", "plan:l9@r2")
    assert doc["graph_digest"] == GRAPH_DIGEST
    assert doc["graph_digest_binding"] == "VERIFIED"
    assert doc["authority_effect"] == "none"
    assert list(doc["views"]) == list(strategic_views.VIEW_NAMES)
    basis = doc["basis"]
    assert (basis["revision_status"], basis["admission_status"]) == ("VERIFIED", "VERIFIED")
    assert basis["admission_verified"] == "in_process"
    assert basis["manifest_record_id"] == "mem:m2"
    assert (basis["evidence"], basis["evidence_provenance"]) == ("present", "caller_supplied_file")
    assert basis["ranking_evidence"] == "present"
    assert (basis["state"], basis["state_provenance"]) == ("present", "caller_supplied_file")
    assert doc["refreshed_from"] is None
    bare = render()
    assert (bare["basis"]["evidence"], bare["basis"]["state"]) == ("absent", "absent")
    assert bare["basis"]["ranking_evidence"] == "absent"
    assert bare["basis"]["evidence_digest"] is None


def test_every_view_cites_the_revision_and_says_its_ordering_is_not_a_plan_field() -> None:
    for doc in (full(), render()):
        assert list(doc["views"]) == list(strategic_views.VIEW_NAMES)
        for name, view in doc["views"].items():
            assert view["revision_ref"] == "plan:l9@r2", name
            assert view["graph_digest"] == GRAPH_DIGEST, name
            assert "presentation rules of this tool" in view["ordering"], name
            assert "not Plan fields" in view["ordering"], name
            assert isinstance(view["rule"], str) and view["rule"], name
    one = render(views=["parallel_lanes"])["views"]["parallel_lanes"]
    assert (one["revision_ref"], one["graph_digest"]) == ("plan:l9@r2", GRAPH_DIGEST)


def test_the_consumer_local_rules_are_stated_in_the_views_that_use_them() -> None:
    views = full()["views"]
    assert "The class order is this tool's own" in views["executive_focus"]["rule"]
    assert "this tool's own rule" in views["dependencies_and_unlocks"]["rule"]


def test_the_same_inputs_give_the_same_output_in_any_input_order() -> None:
    first = full()
    rng = random.Random(7)
    shuffled_proofs, shuffled_file, shuffled_state = proofs(), evidence_file(), state()
    rng.shuffle(shuffled_proofs)
    rng.shuffle(shuffled_file["items"])
    rng.shuffle(shuffled_state["scopes"])
    rng.shuffle(shuffled_state["changed_since"])
    for found in (*shuffled_proofs, *shuffled_file["items"]):
        rng.shuffle(found["subject_refs"])
    second = render(proofs=shuffled_proofs, evidence=shuffled_file, state=shuffled_state)
    # Byte-identical, the evidence and State digests included: they ignore a file's list order.
    assert json.dumps(second, sort_keys=True) == json.dumps(first, sort_keys=True)
    assert second["basis"]["evidence_digest"] == first["basis"]["evidence_digest"]
    assert second["basis"]["state_digest"] == first["basis"]["state_digest"]
    assert (
        render(
            previous=first, proofs=shuffled_proofs, evidence=shuffled_file, state=shuffled_state
        )["refreshed_from"]
        is None
    )
    assert json.dumps(full(), sort_keys=True) == json.dumps(first, sort_keys=True)


def test_reordering_the_graph_changes_only_its_digest() -> None:
    reordered = graph()
    rng = random.Random(11)
    rng.shuffle(reordered["nodes"])
    rng.shuffle(reordered["relations"])
    bind(reordered)
    assert reordered["graph_digest"] != GRAPH_DIGEST
    second = render(verified(reordered), proofs=proofs(), evidence=evidence_file(), state=state())
    skip = ("graph_digest", "plan_graph_digest")
    assert without(second, *skip) == without(full(), *skip)


def test_rendering_mutates_none_of_its_inputs() -> None:
    result, inputs = verified(), (proofs(), evidence_file(), state())
    before = copy.deepcopy((result.revision, result.admission, inputs))
    render(result, proofs=inputs[0], evidence=inputs[1], state=inputs[2])
    assert (result.revision, result.admission, inputs) == before
    # A copy of a minted result is not a minted result.
    assert refused(copy.deepcopy(result))[0].startswith("VERIFIER_RESULT_NOT_MINTED")


def test_views_carry_no_number_readiness_and_priority_are_never_numeric() -> None:
    def walk(value: Any, path: str) -> None:
        if isinstance(value, dict):
            for key, inner in value.items():
                if key == "count" or key.endswith("_count"):
                    continue
                walk(inner, f"{path}.{key}")
        elif isinstance(value, list):
            for index, inner in enumerate(value):
                walk(inner, f"{path}[{index}]")
        else:
            assert type(value) not in (int, float), f"{path} is numeric: {value!r}"

    later = render(proofs=proofs(), evidence=evidence_file(), state=state(), previous=full())
    for doc in (full(), render(), render(evidence=evidence_file(), state=state()), later):
        walk(doc["views"], "views")
        walk(doc["unknowns"], "unknowns")


def test_view_selection_and_unknown_view() -> None:
    doc = render(proofs=proofs(), views=["parallel_lanes", "executive_focus"])
    assert list(doc["views"]) == ["executive_focus", "parallel_lanes"]
    assert {u["view"] for u in doc["unknowns"]} <= {"executive_focus", "parallel_lanes"}
    assert refused(views=["roadmap"]) == ["VIEW_UNKNOWN: roadmap"]
    for names in ([7], 7, "executive_focus", [["executive_focus"]]):
        assert refused(views=names)[0].startswith("VIEW_UNKNOWN")


# --------------------------------------------------------------------------- admission


def test_a_file_that_calls_itself_a_verified_retrieval_verifies_nothing(tmp_path: Path) -> None:
    # A hand-built retrieval document that calls itself VERIFIED is still only a file.
    forged = tmp_path / "bundle.json"
    forged.write_text(
        json.dumps(
            {
                "schema": "l9.strategic-plan-retrieval/v1",
                "status": "VERIFIED",
                "admission": {"status": "VERIFIED"},
                "revision": graph(),
            }
        ),
        "utf-8",
    )
    for path in (forged, tmp_path / "absent.json"):
        with pytest.raises(strategic_views.ViewsRefused) as caught:
            strategic_views._verified_revision(path, strategic_views.MODE_PATH)
        assert len(caught.value.reasons) == 2
        assert caught.value.reasons[0].startswith("RETRIEVAL_FAILED: ")
        assert caught.value.reasons[1].startswith("BUNDLE_MALFORMED: ")
    assert strategic_views.verified_revision is strategic_views._verified_revision


def test_the_statuses_are_the_verifiers_own() -> None:
    assert set(strategic_views.VERIFIER_STATUSES) == set(strategic_plan.RETRIEVAL_EXIT)
    unverified = set(strategic_views.VERIFIER_STATUSES) - {"VERIFIED"}
    assert set(strategic_views._STATUS_MEANING) == unverified


@pytest.mark.parametrize(
    "status", [s for s in strategic_views.VERIFIER_STATUSES if s != "VERIFIED"]
)
def test_nothing_is_minted_unless_the_retrieval_is_verified(
    status: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Whatever else the document carries: a revision, an admission that says VERIFIED.
    document = strategic_plan._retrieval(
        status, ["FIRST: verbatim", "SECOND: verbatim"], revision=graph()
    )
    document["admission"] = {"status": "VERIFIED"}
    monkeypatch.setattr(strategic_plan, "retrieve_verify_file", lambda *_a, **_k: document)

    def never(*_args: Any) -> Any:
        raise AssertionError("minted a result for an unverified retrieval")

    monkeypatch.setattr(strategic_views, "_mint", never)
    with pytest.raises(strategic_views.ViewsRefused) as caught:
        strategic_views._verified_revision(Path("bundle.json"), strategic_views.MODE_PATH)
    assert caught.value.reasons[0].startswith(f"{status}: ")
    assert caught.value.reasons[1:] == ["FIRST: verbatim", "SECOND: verbatim"]


class _LookAlike:
    """Carries the same three attributes as the verifier's result, and is not one."""

    def __init__(self, status: Any, revision: Any, admission: Any) -> None:
        self.status, self.revision, self.admission, self.seal = status, revision, admission, None


def test_only_a_result_the_verifier_minted_is_accepted() -> None:
    # Review finding 4: a caller-built triple used to be stamped admission_verified in_process.
    status, revision, admission = "VERIFIED", graph(), verified().admission
    forgeries: list[Any] = [
        (status, revision, admission),
        [status, revision, admission],
        {"status": status, "revision": revision, "admission": admission},
        _LookAlike(status, revision, admission),
        strategic_views._Verification(status, revision, admission),
        strategic_views._Verification(status, revision, admission, object()),
        None,
        "VERIFIED",
    ]
    for forged in forgeries:
        with pytest.raises(strategic_views.ViewsRefused) as caught:
            strategic_views.render(forged, schemas=SCHEMAS, mode=MODE)
        assert len(caught.value.reasons) == 1
        assert caught.value.reasons[0].startswith("VERIFIER_RESULT_NOT_MINTED")
        assert strategic_views.claimed_revision(forged) is None
    minted = verified()
    assert render(minted)["basis"]["admission_verified"] == "in_process"
    # A minted refusal cannot be edited into a VERIFIED one.
    unverified = _mint("ADMISSION_UNVERIFIED", revision, admission)
    with pytest.raises(AttributeError):
        unverified.status = "VERIFIED"  # type: ignore[misc]
    assert refused(unverified)[0].startswith("ADMISSION_UNVERIFIED")


@pytest.mark.parametrize(
    "status", [s for s in strategic_views.VERIFIER_STATUSES if s != "VERIFIED"]
)
def test_every_status_but_verified_is_its_own_refusal_carried_verbatim(status: str) -> None:
    # Even with a well-formed revision and a VERIFIED-looking admission beside it.
    reasons = refused(_mint(status, graph(), {"status": "VERIFIED"}))
    assert len(reasons) == 1
    assert reasons[0].startswith(f"{status}: ")


def test_proven_absence_says_there_is_no_plan_never_an_empty_one() -> None:
    reasons = refused(_mint("PROVEN_ABSENT", None, None))
    assert len(reasons) == 1
    assert reasons[0].startswith("PROVEN_ABSENT: ")
    assert "There is no authoritative Plan" in reasons[0]
    assert "not an empty Plan" in reasons[0]


@pytest.mark.parametrize("status", [None, "verified", "OK", 1, ["VERIFIED"], {"s": 1}])
def test_an_unknown_status_is_refused(status: Any) -> None:
    reasons = refused(_mint(status, graph(), {"status": "VERIFIED"}))
    assert reasons[0].startswith("REVISION_NOT_VERIFIED")


@pytest.mark.parametrize(
    "admission",
    [None, {}, {"status": "RECORDED"}, {"status": "UNVERIFIED"}, "VERIFIED", {"status": True}],
)
def test_a_verified_status_without_a_verified_admission_is_refused(admission: Any) -> None:
    reasons = refused(_mint("VERIFIED", graph(), admission))
    assert reasons[0].startswith("ADMISSION_UNVERIFIED")


def test_a_candidate_or_an_invalid_revision_is_refused() -> None:
    cand = {"schema": "l9.strategic-plan-revision-candidate/v1", "proposed_graph": graph()}
    reasons = refused(verified(cand))
    assert reasons[0].startswith("REVISION_INVALID") and "candidate" in reasons[0]
    bad = graph()
    bad["priority"] = "high"
    assert refused(verified(bind(bad)))[0].startswith("REVISION_INVALID")


def test_content_tampered_under_an_unchanged_digest_is_refused() -> None:
    tampered = graph()
    tampered["nodes"][3]["statement"] = "State is live and everything else is done"
    assert tampered["graph_digest"] == GRAPH_DIGEST
    assert refused(verified(tampered)) == [
        "GRAPH_DIGEST_MISMATCH: the revision content does not recompute to its graph_digest"
    ]
    wrong = graph()
    wrong["graph_digest"] = digest("f")
    assert refused(verified(wrong))[0].startswith("GRAPH_DIGEST_MISMATCH")
    # Content that binds its own digest, and is not the revision the retrieval names.
    for named in (digest("f"), None, 7):
        reasons = refused(verified(graph_digest=named))
        assert len(reasons) == 1
        assert reasons[0].startswith("GRAPH_DIGEST_MISMATCH") and repr(named) in reasons[0]


def test_a_verified_result_is_never_rendered_against_a_projection_without_the_rule() -> None:
    # The verifier says VERIFIED only under the declared rule, so this is an internal
    # inconsistency between two readings of the projection, not a second admission check.
    reasons = refused(schemas=UNBOUND)
    assert len(reasons) == 1
    assert reasons[0].startswith("GRAPH_DIGEST_MISMATCH")
    assert RULE in reasons[0]
    # The same tampered content is refused there too: it is never rendered unbound.
    tampered = graph()
    tampered["nodes"][3]["statement"] = "tampered"
    assert refused(verified(tampered), schemas=UNBOUND)[0].startswith("GRAPH_DIGEST_MISMATCH")


@pytest.mark.parametrize("stated", ["VERIFIED_BY_FOUNDER", "MISMATCH", "", 1, ["VERIFIED"]])
def test_graph_digest_binding_accepts_only_the_declared_values(stated: Any) -> None:
    reasons = refused(verified(graph_digest_binding=stated))
    assert len(reasons) == 1
    assert reasons[0].startswith("GRAPH_DIGEST_BINDING_INVALID")
    for declared in ("VERIFIED", "UNVERIFIED"):
        # The binding printed is the one computed here, never the one stated.
        assert render(verified(graph_digest_binding=declared))["graph_digest_binding"] == "VERIFIED"


@pytest.mark.parametrize("lineage", [7, "plan:l9@r1", [7], [{}], [{"revision_ref": 3}], {"a": 1}])
def test_a_malformed_admission_object_is_refused_not_a_traceback(lineage: Any) -> None:
    reasons = refused(verified(lineage=lineage))
    assert reasons == [
        "ADMISSION_OBJECT_INVALID: lineage must list objects that name a revision_ref"
    ]
    assert refused(verified(manifest_record_id=7))[0].startswith("ADMISSION_OBJECT_INVALID")


@pytest.mark.parametrize("wrong", [None, "HEAD_ADMISSION_WITHDRAWN", {"a": 1}, 7, [7]])
@pytest.mark.parametrize("field", ["withdrawn", "warnings"])
def test_a_reading_that_cannot_be_carried_is_refused_never_dropped(field: str, wrong: Any) -> None:
    reasons = refused(verified(**{field: wrong}))
    assert len(reasons) == 1
    assert reasons[0].startswith("ADMISSION_OBJECT_INVALID: withdrawn must list objects")


def test_every_view_carries_the_retrievals_withdrawals_and_warnings_uninterpreted() -> None:
    withdrawn = [{"revision_ref": "plan:l9@r3", "event_ref": "e-1", "admission": "VERIFIED"}]
    warnings = ["HEAD_ADMISSION_WITHDRAWN: revision plan:l9@r3 ...", "ANYTHING_ELSE: as emitted"]
    noted = render(verified(withdrawn=withdrawn, warnings=warnings), proofs=proofs())
    plain = render(proofs=proofs())
    for doc, expected in ((noted, (withdrawn, warnings)), (plain, ([], []))):
        assert list(doc["views"]) == list(strategic_views.VIEW_NAMES)
        for holder in (doc, *doc["views"].values()):
            reading = holder["plan_reading"]
            assert (reading["withdrawn"], reading["warnings"]) == expected
            assert "not interpreted here" in reading["basis"]
    # They move nothing: without the block the two documents are the same.
    assert without(noted, "plan_reading") == without(plain, "plan_reading")
    # What is printed is a copy: writing to it never reaches the verifier's result.
    result = verified(withdrawn=withdrawn, warnings=warnings)
    printed = render(result)
    printed["views"]["executive_focus"]["plan_reading"]["withdrawn"][0]["revision_ref"] = "x"
    printed["plan_reading"]["warnings"].clear()
    assert result.admission["withdrawn"][0]["revision_ref"] == "plan:l9@r3"
    assert printed["views"]["parallel_lanes"]["plan_reading"]["withdrawn"] == withdrawn
    assert result.admission["warnings"] == warnings


def test_the_mode_view_list_must_be_exactly_the_seven() -> None:
    six = {"views": list(strategic_views.VIEW_NAMES)[:-1]}
    assert refused(mode=six)[0].startswith("MODE_VIEWS_DRIFT")
    renamed = {"views": [*strategic_views.VIEW_NAMES[:-1], "roadmap"]}
    assert refused(mode=renamed)[0].startswith("MODE_VIEWS_DRIFT")
    eight = {"views": [*strategic_views.VIEW_NAMES, "roadmap"]}
    assert refused(mode=eight)[0].startswith("MODE_VIEWS_DRIFT")
    assert refused(mode={})[0].startswith("MODE_VIEWS_DRIFT")
    unhashable: dict[str, Any] = {"views": [[], {}, 1, 2, 3, 4, 5]}
    assert refused(mode=unhashable)[0].startswith("MODE_VIEWS_DRIFT")


def test_the_repository_mode_contract_declares_the_seven_views() -> None:
    assert sorted(strategic_views.mode_views(strategic_views.load_mode())) == sorted(
        strategic_views.VIEW_NAMES
    )


def test_a_graph_vocabulary_that_drifts_is_refused() -> None:
    schemas = copy.deepcopy(SCHEMAS)
    schemas["graph"]["properties"]["relations"]["items"]["fields"]["relation"]["enum"].append(
        "blocks"
    )
    assert refused(schemas=schemas)[0].startswith("GRAPH_VOCABULARY_DRIFT")
    schemas = copy.deepcopy(SCHEMAS)
    schemas["graph"]["properties"]["nodes"]["items"]["fields"]["kind"]["enum"].append(
        "strategic_initiative"
    )
    assert refused(schemas=schemas)[0].startswith("GRAPH_VOCABULARY_DRIFT")


# --------------------------------------------------------------------------- a file is a claim

NODE_LISTS = ("active", "waiting", "blocked")


def placement(doc: dict[str, Any]) -> dict[str, Any]:
    """Everything a file must not move: readiness, node lists, focus, lanes and the closure."""
    views = doc["views"]
    return {
        "readiness": {t["ref"]: t["readiness"] for t in views["evidence_and_readiness"]["targets"]},
        "lists": {name: views["portfolio_continuity"][name] for name in NODE_LISTS},
        "dependency_status": {
            n["ref"]: (n["status"], [d["state"] for d in n["depends_on"]])
            for n in views["dependencies_and_unlocks"]["nodes"]
        },
        "blocked": [b["ref"] for b in views["dependencies_and_unlocks"]["blocked"]],
        "waiting": [w["ref"] for w in views["dependencies_and_unlocks"]["waiting"]],
        "focus": [(i["ref"], i["rule_class"]) for i in views["executive_focus"]["items"]],
        "focus_not_shown": views["executive_focus"]["not_shown"],
        "lanes": views["parallel_lanes"]["lanes"],
        "no_undecided_dependency": views["parallel_lanes"]["no_undecided_dependency"],
        "seeds": views["strategic_change_impact"]["seed_refs"],
        "triggers": views["strategic_change_impact"]["trigger_sources"],
        "affected": views["strategic_change_impact"]["affected_plan_refs"],
    }


def agent_report() -> dict[str, Any]:
    """Review finding 1: an agent asserts an observed top rung for two targets, in a file."""
    return {
        "schema": "l9.planner-evidence/v1",
        "items": [
            {
                "ref": "e:agent",
                "digest": digest("9"),
                "source": {"kind": "agent_report", "locator": "chat:i-said-so"},
                "subject_refs": ["t:01", "t:04"],
                "rung": "demonstrated_value",
                "claim_status": "observed",
                "statement": "agent says done",
            }
        ],
    }


def test_agent_asserted_file_evidence_raises_no_rung_and_moves_nothing() -> None:
    baseline = render()
    doc = render(evidence=agent_report())
    assert placement(doc) == placement(baseline)
    readiness = {t["ref"]: t for t in doc["views"]["evidence_and_readiness"]["targets"]}
    assert {t["readiness"] for t in readiness.values()} == {"UNKNOWN"}
    # It is shown, as a claim, with its source kind and locator beside the evidence ref.
    stated = {
        "evidence": {"ref": "e:agent", "source_kind": "agent_report", "locator": "chat:i-said-so"},
        "rung": "demonstrated_value",
        "claim_status": "observed",
    }
    assert readiness["t:01"]["source_claim"] == [stated]
    assert readiness["t:04"]["source_claim"] == [stated]
    assert readiness["t:01"]["evidence"] == [] and readiness["t:01"]["rungs_evidenced"] == {}
    impact = doc["views"]["strategic_change_impact"]
    assert impact["trigger_sources"] == [] and impact["affected_plan_refs"] == []
    assert [c["evidence"]["source_kind"] for c in impact["source_claim"]] == ["agent_report"]
    assert impact["source_claim"][0]["seeds_closure"] is False
    assert "agent_report" in json.dumps(doc) and "chat:i-said-so" in json.dumps(doc)
    assert doc["views"]["evidence_and_readiness"]["ranking_evidence"] == "none"
    assert (
        "evidence",
        "no evidence was fetched in-process: every readiness is UNKNOWN. A supplied file is a "
        "source_claim and proves no rung",
    ) in unknown_reasons(doc, "evidence_and_readiness")


def test_a_file_that_calls_itself_fetched_is_still_a_claim() -> None:
    # The same items that rank as proofs rank nothing when they arrive as a file, even though
    # each one states provenance fetched_in_process.
    assert all(i["provenance"] == strategic_views.FETCHED for i in evidence_file()["items"])
    doc = render(evidence=evidence_file())
    assert placement(doc) == placement(render())
    ranked = render(proofs=proofs())
    assert placement(ranked) != placement(render())
    # A rung parked under source_claim by the reconcile slice's file form is read as a claim.
    parked = evidence_file(
        [{**item("e:1", ["t:01"], "UNKNOWN"), "source_claim": {"rung": "deployed"}}]
    )
    target = render(evidence=parked)["views"]["evidence_and_readiness"]["targets"][0]
    assert target["readiness"] == "UNKNOWN"
    assert target["source_claim"][0]["rung"] == "deployed"


def test_proofs_are_accepted_only_with_in_process_provenance() -> None:
    stray = proofs()
    stray[0].pop("provenance")
    stray[1]["provenance"] = "caller_supplied_file"
    reasons = refused(proofs=stray)
    assert reasons[0].startswith("PROOF_INVALID: e:1, e:2 do not carry provenance")


@pytest.mark.parametrize(
    "bundle",
    [
        {"schema": "l9.planner-evidence/v1", "items": []},
        {
            "schema": "l9.planner-evidence/v1",
            "items": [],
            "unavailable_sources": [{"kind": "state", "reason": "SERVICE_UNAVAILABLE"}],
        },
    ],
)
def test_an_empty_or_unavailable_evidence_bundle_blocks_nothing(bundle: dict[str, Any]) -> None:
    baseline = render()
    doc = render(evidence=bundle)
    assert placement(doc) == placement(baseline)
    assert doc["views"]["portfolio_continuity"]["blocked"] == []
    assert doc["views"]["dependencies_and_unlocks"]["blocked"] == []
    assert [w["ref"] for w in doc["views"]["dependencies_and_unlocks"]["waiting"]] == [
        "t:02",
        "t:03",
        "t:05",
    ]
    states = {
        d["state"]
        for n in doc["views"]["dependencies_and_unlocks"]["nodes"]
        for d in n["depends_on"]
    }
    assert states == {"UNKNOWN"}
    # The same holds when the empty bundle is what this process fetched.
    assert placement(render(proofs=[])) == placement(baseline)


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (lambda doc: doc.update(schema="other"), "EVIDENCE_INVALID: not a"),
        (lambda doc: doc.update(items={"a": 1}), "EVIDENCE_INVALID: items must be a list"),
        (lambda doc: doc["items"][0].update(rung="done"), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].update(rung=5), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].update(rung=["deployed"]), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].update(claim_status="certain"), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].update(ref=["e:1"]), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].update(subject_refs="t:01"), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].update(subject_refs=[["t:01"]]), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].update(source_claim="deployed"), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"].append(doc["items"][0]), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"].append(7), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].pop("subject_refs"), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0]["source"].pop("locator"), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].update(source=["state"]), "EVIDENCE_INVALID"),
        (lambda doc: doc.update(unavailable_sources="state"), "EVIDENCE_INVALID"),
        (lambda doc: doc.update(unavailable_sources=[{"kind": 1}]), "EVIDENCE_INVALID"),
    ],
)
def test_a_malformed_evidence_bundle_is_refused_not_repaired(mutate: Any, expected: str) -> None:
    doc = evidence_file()
    mutate(doc)
    assert refused(evidence=doc)[0].startswith(expected)
    assert refused(evidence=["not", "an", "object"])[0].startswith("EVIDENCE_INVALID")


def test_every_malformed_input_is_named_together_with_the_verifier_refusal() -> None:
    reasons = refused(
        _mint("SERVICE_UNAVAILABLE", None, None),
        evidence={"schema": "x"},
        state={"schema": "x"},
        previous={"schema": "x"},
    )
    assert [reason.split(":", 1)[0] for reason in reasons] == [
        "SERVICE_UNAVAILABLE",
        "EVIDENCE_INVALID",
        "STATE_SNAPSHOT_INVALID",
        "PREVIOUS_VIEWS_INVALID",
    ]


WRONG_TYPES: list[Any] = [None, 7, True, "x", [], {}, [{}], ["x"], [[]], {"a": 1}, float("nan")]


def _paths(value: Any, prefix: tuple[Any, ...] = ()) -> Any:
    yield prefix
    if isinstance(value, dict):
        for key, inner in value.items():
            yield from _paths(inner, (*prefix, key))
    elif isinstance(value, list):
        for index, inner in enumerate(value[:2]):
            yield from _paths(inner, (*prefix, index))


def _mutated(doc: Any, path: tuple[Any, ...], new: Any) -> Any:
    if not path:
        return new
    doc = copy.deepcopy(doc)
    at = doc
    for key in path[:-1]:
        at = at[key]
    at[path[-1]] = new
    return doc


@pytest.mark.parametrize("name", ["evidence", "state", "previous", "proofs", "admission"])
def test_no_wrongly_typed_input_ever_escapes_as_anything_but_a_refusal(name: str) -> None:
    # Review finding 4, generalised: every value of every input replaced by every wrong type.
    minted = verified()
    status, revision, admission = minted.status, minted.revision, minted.admission
    base: dict[str, Any] = {
        "proofs": proofs(),
        "evidence": evidence_file(),
        "state": state(),
        # Only what a later render reads of a previous document; its other views are ignored.
        "previous": {**full(), "views": {"executive_focus": full()["views"]["executive_focus"]}},
        "admission": admission,
    }
    rendered = refusals = 0
    for path in _paths(base[name]):
        for new in WRONG_TYPES:
            inputs = {**base, name: _mutated(base[name], path, new)}
            result = _mint(status, revision, inputs.pop("admission"))
            try:
                json.dumps(render(result, **inputs))
                rendered += 1
            except strategic_views.ViewsRefused as exc:
                assert exc.reasons and all(":" in reason for reason in exc.reasons)
                refusals += 1
    assert refusals and rendered


# --------------------------------------------------------------------------- mission_and_goals


def test_mission_and_goals_lists_each_goal_with_the_targets_that_advance_it() -> None:
    view = full()["views"]["mission_and_goals"]
    assert view["mission_root"]["ref"] == "g:mission"
    assert view["mission_root"]["statement"] == "The organization runs continuously"
    assert view["top_level_goals"] == ["g:mission"]
    assert view["strategic_intent_refs"] == ["intent:continuous-organization"]
    goals = {goal["ref"]: goal for goal in view["goals"]}
    assert list(goals) == ["g:continuity", "g:mission", "g:workforce"]
    assert [t["ref"] for t in goals["g:continuity"]["targets"]] == [
        "t:01",
        "t:02",
        "t:03",
        "t:08",
        "t:09",
    ]
    assert goals["g:continuity"]["targets"][0]["statement"] == "State is live"
    assert [t["ref"] for t in goals["g:workforce"]["targets"]] == ["t:04", "t:05", "t:06", "t:07"]
    assert [t["ref"] for t in goals["g:mission"]["targets"]] == ["t:10"]
    assert goals["g:continuity"]["advances"] == ["g:mission"]
    assert goals["g:mission"]["also_advanced_by"] == [
        {"ref": "c:2", "kind": C},
        {"ref": "g:continuity", "kind": G},
        {"ref": "g:workforce", "kind": G},
    ]
    assert view["targets_advancing_nothing"] == ["t:11"]


def test_no_root_is_invented_when_the_graph_has_several_top_level_goals() -> None:
    doc = graph()
    doc["relations"] = [r for r in doc["relations"] if r["ref"] != "r:02"]
    view = render(verified(bind(doc)))["views"]["mission_and_goals"]
    assert view["mission_root"] is None
    assert view["top_level_goals"] == ["g:mission", "g:workforce"]
    assert "no single root" in view["root_note"]


# --------------------------------------------------------------------------- executive_focus


def test_executive_focus_shows_at_most_three_and_reports_the_tie() -> None:
    view = full()["views"]["executive_focus"]
    assert [i["ref"] for i in view["items"]] == ["c:1", "c:2", "c:3"]
    assert all(i["rule_class"] == "commitment" and i["tie_broken_by_ref"] for i in view["items"])
    assert view["items"][0]["reason"].endswith("advances g:continuity")
    assert view["ties"] == [
        {
            "rule_class": "commitment",
            "shown": ["c:1", "c:2", "c:3"],
            "not_shown": ["c:4"],
            "tie_broken_by_ref": True,
        }
    ]
    assert {"ref": "c:4", "rule_class": "commitment"} in view["not_shown"]
    assert "No number ranks" in view["rule"]


def two_commitments() -> dict[str, Any]:
    doc = graph()
    doc["nodes"] = [n for n in doc["nodes"] if n["ref"] not in ("c:3", "c:4")]
    doc["relations"] = [r for r in doc["relations"] if r["ref"] != "r:31"]
    return bind(doc)


def test_executive_focus_orders_by_structural_class_then_ref() -> None:
    # With fetched proofs: t:01 is already satisfied, so the one unblocking prerequisite is t:04.
    view = render(verified(two_commitments()), proofs=proofs())["views"]["executive_focus"]
    assert [(i["ref"], i["rule_class"]) for i in view["items"]] == [
        ("c:1", "commitment"),
        ("c:2", "commitment"),
        ("t:04", "unblocking_prerequisite"),
    ]
    assert view["items"][2]["reason"].startswith("t:05 depend on it")
    assert not any(i["tie_broken_by_ref"] for i in view["items"])
    assert view["ties"] == []
    # What did not fit is named with its class, never dropped silently.
    assert view["not_shown"] == [
        {"ref": ref, "rule_class": "changed_evidence"} for ref in ("t:01", "t:05", "t:06", "t:09")
    ]
    # Without fetched evidence nothing is satisfied: t:01 and t:04 tie for the third place,
    # and the same items supplied as a file change nothing.
    for kwargs in ({}, {"evidence": evidence_file()}):
        view = render(verified(two_commitments()), **kwargs)["views"]["executive_focus"]
        assert [i["ref"] for i in view["items"]] == ["c:1", "c:2", "t:01"]
        assert [i["tie_broken_by_ref"] for i in view["items"]] == [False, False, True]
        assert view["ties"] == [
            {
                "rule_class": "unblocking_prerequisite",
                "shown": ["t:01"],
                "not_shown": ["t:04"],
                "tie_broken_by_ref": True,
            }
        ]
        assert view["not_shown"] == [{"ref": "t:04", "rule_class": "unblocking_prerequisite"}]


def test_a_changed_evidence_focus_item_cites_its_fetched_evidence() -> None:
    doc = two_commitments()
    doc["nodes"] = [n for n in doc["nodes"] if n["ref"] != "c:2"]
    doc["relations"] = [r for r in doc["relations"] if r["ref"] != "r:14"]
    view = render(verified(bind(doc)), proofs=proofs())["views"]["executive_focus"]
    assert [(i["ref"], i["rule_class"]) for i in view["items"]] == [
        ("c:1", "commitment"),
        ("t:04", "unblocking_prerequisite"),
        ("t:01", "changed_evidence"),
    ]
    assert view["items"][2]["evidence"] == [cite("e:2")]


def test_a_superseded_node_is_never_a_focus_item() -> None:
    doc = two_commitments()
    doc["nodes"].append(node("c:0", C, "An earlier commitment"))
    doc["relations"].append(rel("r:53", "supersedes", "c:1", "c:0"))
    view = render(verified(bind(doc)))["views"]["executive_focus"]
    assert "c:0" not in [i["ref"] for i in view["items"]]
    assert "c:0" not in [i["ref"] for i in view["not_shown"]]


# --------------------------------------------------------------------------- dependencies


def test_dependencies_are_satisfied_only_by_fetched_observed_evidence() -> None:
    view = full()["views"]["dependencies_and_unlocks"]
    nodes = {n["ref"]: n for n in view["nodes"]}
    assert nodes["t:02"]["depends_on"] == [
        {
            "relation_ref": "r:20",
            "target_ref": "t:01",
            "local": True,
            "state": "satisfied_by_fetched_evidence",
            "readiness": "deployed",
        }
    ]
    # An external dependency is judged only by fetched evidence about it.
    assert [(d["target_ref"], d["state"]) for d in nodes["t:03"]["depends_on"]] == [
        ("t:01", "satisfied_by_fetched_evidence"),
        ("x:gate", "satisfied_by_fetched_evidence"),
    ]
    # Hypothesized evidence proves nothing, and that absence blocks nothing: t:05 waits.
    assert nodes["t:05"]["depends_on"][0]["state"] == "UNKNOWN"
    assert nodes["t:05"]["status"] == "waiting"
    assert nodes["t:01"]["required_by"] == ["t:02", "t:03"]
    assert nodes["t:09"]["enables"] == [
        {"relation_ref": "r:30", "target_ref": "t:10", "hypothesis_ref": "h:1"}
    ]


def test_waiting_items_carry_a_wake_trigger_and_an_owner_only_as_a_claim() -> None:
    doc = full()
    view = doc["views"]["dependencies_and_unlocks"]
    assert view["blocked"] == []
    assert [w["ref"] for w in view["waiting"]] == ["t:05"]
    waiting = view["waiting"][0]
    assert waiting["unknown_dependencies"] == ["t:04"]
    assert waiting["contradicted_dependencies"] == []
    assert waiting["wake_trigger"]["kind"] == "dependency_evidence"
    assert waiting["wake_trigger"]["refs"] == ["t:04"]
    # The Plan names no owner. What a State snapshot file states is a claim, shown as one.
    assert waiting["owner"] == "UNKNOWN"
    assert waiting["owner_source_claim"] == {
        "owner": "ops-team",
        "state_ref": LANE_3,
        "linked_by": cite("e:8", "state", LANE_3),
        "basis": "stated by a caller-supplied State snapshot file",
    }
    assert ("t:05", "owner UNKNOWN: the Plan graph names none") in unknown_reasons(
        doc, "dependencies_and_unlocks"
    )
    # Without State nobody is named at all.
    waiting = render(proofs=proofs())["views"]["dependencies_and_unlocks"]["waiting"][0]
    assert (waiting["owner"], waiting["owner_source_claim"]) == ("UNKNOWN", None)


def test_without_fetched_evidence_dependencies_are_unknown_and_their_nodes_wait() -> None:
    doc = render()
    view = doc["views"]["dependencies_and_unlocks"]
    assert view["blocked"] == []
    assert [w["ref"] for w in view["waiting"]] == ["t:02", "t:03", "t:05"]
    waiting = {w["ref"]: w for w in view["waiting"]}
    assert waiting["t:03"]["unknown_dependencies"] == ["t:01", "x:gate"]
    assert waiting["t:03"]["owner"] == "UNKNOWN"
    assert (
        "t:03",
        "dependency x:gate has no fetched evidence to judge it by",
    ) in unknown_reasons(doc, "dependencies_and_unlocks")


def test_only_contradicting_fetched_evidence_blocks_a_node() -> None:
    doc = graph()
    doc["relations"] += [
        rel("r:24", "depends_on", "t:10", "t:09"),
        rel("r:25", "depends_on", "t:11", "t:07"),
    ]
    fetched = [*proofs(), item("e:9", ["t:07"], "UNKNOWN", claim="contradicted")]
    view = render(verified(bind(doc)), proofs=fetched)["views"]["dependencies_and_unlocks"]
    nodes = {n["ref"]: n for n in view["nodes"]}
    # Observed and contradicted: contested. Contradicted only: contradicted.
    assert nodes["t:10"]["depends_on"][0]["state"] == "contested"
    assert nodes["t:11"]["depends_on"][0]["state"] == "contradicted_by_fetched_evidence"
    assert [b["ref"] for b in view["blocked"]] == ["t:10", "t:11"]
    assert view["blocked"][0]["contradicted_dependencies"] == ["t:09"]
    # The same contradiction stated by a file blocks nothing.
    view = render(verified(bind(doc)), evidence=evidence_file(fetched))["views"]
    assert view["dependencies_and_unlocks"]["blocked"] == []
    assert view["portfolio_continuity"]["blocked"] == []


def test_an_enables_under_a_superseded_hypothesis_is_flagged_untraced() -> None:
    doc = full()
    untraced = doc["views"]["dependencies_and_unlocks"]["untraced_enables"]
    assert untraced == [
        {
            "relation_ref": "r:31",
            "hypothesis_ref": "h:old",
            "reason": "hypothesis h:old is superseded by h:new",
        }
    ]
    assert (
        "r:31",
        "untraced enables: hypothesis h:old is superseded by h:new",
    ) in unknown_reasons(doc, "dependencies_and_unlocks")


def test_an_enables_with_no_hypothesis_node_is_flagged_by_the_plan_model_rule() -> None:
    # The graph schema refuses such a revision today; were that constraint dropped upstream,
    # the Plan model rule alone still makes the view flag it.
    schemas = copy.deepcopy(SCHEMAS)
    schemas["graph"]["relation_constraints"].pop("enables")
    doc = graph()
    doc["relations"] += [
        {"ref": "r:32", "relation": "enables", "source_ref": "t:04", "target_ref": "t:05"},
        rel("r:33", "enables", "t:01", "t:02", "c:2"),
    ]
    result = verified(bind(doc))
    view = render(result, schemas=schemas)["views"]["dependencies_and_unlocks"]
    flagged = {u["relation_ref"]: u["reason"] for u in view["untraced_enables"]}
    assert flagged["r:32"] == "no hypothesis_ref"
    assert (
        flagged["r:33"] == "hypothesis_ref c:2 is not a Strategic Hypothesis node of this revision"
    )
    # The rule is read from the projected Plan model, never assumed.
    schemas["model"]["relation_rules"].pop(strategic_views.ENABLES_RULE)
    view = render(result, schemas=schemas)["views"]["dependencies_and_unlocks"]
    assert view["untraced_enables"] == []


# --------------------------------------------------------------------------- readiness


def test_readiness_is_the_highest_rung_fetched_observed_evidence_proves() -> None:
    view = full()["views"]["evidence_and_readiness"]
    assert view["ladder"] == list(strategic_views.RUNGS)
    assert view["ranking_evidence"] == "fetched_in_process"
    targets = {t["ref"]: t for t in view["targets"]}
    assert len(targets) == 11
    assert targets["t:01"]["readiness"] == "deployed"
    # Every evidence ref carries its source kind and locator.
    assert targets["t:01"]["evidence"] == [cite("e:1")]
    assert targets["t:01"]["rungs_evidenced"] == {
        "implemented": [cite("e:2")],
        "deployed": [cite("e:1")],
    }
    # Hypothesized evidence proves no rung.
    assert targets["t:04"]["readiness"] == "UNKNOWN"
    assert targets["t:04"]["hypothesized"] == [cite("e:3")]
    # Contradicting evidence is shown beside what was observed.
    assert targets["t:09"]["readiness"] == "qualified"
    assert targets["t:09"]["contradicted_by"] == [cite("e:5")]
    # An observed item whose own rung is UNKNOWN proves no rung.
    assert targets["t:06"]["readiness"] == "UNKNOWN"
    assert targets["t:05"]["evidence"] == [cite("e:8", "state", LANE_3)]
    assert targets["t:02"]["unresolved_evidence_refs"] == ["e:missing"]
    # Lists that mix fetched and file evidence mark each entry.
    assert view["external_subject_refs"] == [
        {"ref": "x:gate", "named_by": ["caller_supplied_file", "fetched_in_process"]}
    ]
    assert view["evidence_about_no_plan_node"] == [
        {**cite("e:6"), "provenance": "caller_supplied_file"},
        {**cite("e:6"), "provenance": "fetched_in_process"},
    ]
    assert view["other_nodes"] == []
    marked = render(
        proofs=[item("e:20", ["g:workforce"], "UNKNOWN")],
        evidence=evidence_file([item("e:21", ["c:1", "x:only-a-file"], "deployed")]),
    )["views"]["evidence_and_readiness"]
    assert [(n["ref"], n["listed_because_named_by"]) for n in marked["other_nodes"]] == [
        ("c:1", ["caller_supplied_file"]),
        ("g:workforce", ["fetched_in_process"]),
    ]
    assert marked["other_nodes"][0]["readiness"] == "UNKNOWN"
    assert marked["external_subject_refs"] == [
        {"ref": "x:only-a-file", "named_by": ["caller_supplied_file"]}
    ]
    assert view["unavailable_sources"] == [{"kind": "command_center", "reason": "HTTP 503"}]


def test_readiness_unknowns_are_collected_never_defaulted() -> None:
    doc = full()
    reasons = unknown_reasons(doc, "evidence_and_readiness")
    assert ("t:02", "cited evidence e:missing is not in the supplied evidence") in reasons
    assert ("t:04", "no fetched, observed evidence proves a rung for it") in reasons
    assert ("command_center", "evidence source unavailable: HTTP 503") in reasons
    bare = render()
    assert {t["readiness"] for t in bare["views"]["evidence_and_readiness"]["targets"]} == {
        "UNKNOWN"
    }
    assert bare["views"]["evidence_and_readiness"]["ranking_evidence"] == "none"


# --------------------------------------------------------------------------- parallel_lanes


def test_parallel_lanes_are_dependency_components_of_unblocked_targets() -> None:
    view = full()["views"]["parallel_lanes"]
    lanes = {lane["lane"]: lane for lane in view["lanes"]}
    assert {name: lane["targets"] for name, lane in lanes.items()} == {
        "t:01": ["t:01", "t:02", "t:03"],
        "t:04": ["t:04", "t:05"],
        "t:06": ["t:06"],
        "t:07": ["t:07"],
        "t:09": ["t:09", "t:10"],
        "t:11": ["t:11"],
    }
    # A target fetched evidence already proves a rung for is listed as such, never as startable.
    assert lanes["t:01"]["startable_targets"] == ["t:02", "t:03"]
    assert lanes["t:01"]["already_evidenced_targets"] == [
        {"ref": "t:01", "readiness": "deployed", "status": "eligible"}
    ]
    assert lanes["t:04"]["startable_targets"] == ["t:04"]
    assert lanes["t:04"]["waiting_targets"] == []
    assert lanes["t:04"]["already_evidenced_targets"] == [
        {"ref": "t:05", "readiness": "implemented", "status": "waiting"}
    ]
    assert lanes["t:09"]["startable_targets"] == ["t:10"]
    # An observed item whose own rung is UNKNOWN proves no rung: t:06 stays startable.
    assert lanes["t:06"]["startable_targets"] == ["t:06"]
    assert lanes["t:06"]["already_evidenced_targets"] == []
    assert lanes["t:01"]["goals"] == ["g:continuity"]
    assert lanes["t:09"]["goals"] == ["g:continuity", "g:mission"]
    assert view["not_in_lanes"] == [{"ref": "t:08", "status": "superseded"}]


def test_without_fetched_evidence_the_lanes_stand_and_dependents_wait_inside_them() -> None:
    supplied: list[dict[str, Any]] = [{}, {"evidence": evidence_file()}]
    for kwargs in supplied:
        view = render(**kwargs)["views"]["parallel_lanes"]
        lanes = {lane["lane"]: lane for lane in view["lanes"]}
        assert lanes["t:01"]["targets"] == ["t:01", "t:02", "t:03"]
        assert lanes["t:01"]["startable_targets"] == ["t:01"]
        assert lanes["t:01"]["waiting_targets"] == ["t:02", "t:03"]
        assert lanes["t:01"]["already_evidenced_targets"] == []
        assert view["no_undecided_dependency"] == ["t:01", "t:04", "t:09", "t:11"]
        assert "parallel_now" not in view


def test_conflicting_lanes_are_alternatives_never_parallel() -> None:
    doc = full()
    view = doc["views"]["parallel_lanes"]
    assert view["no_undecided_dependency"] == ["t:01", "t:04", "t:09", "t:11"]
    assert view["alternatives"] == [
        {
            "relation_ref": "r:40",
            "source_ref": "t:06",
            "target_ref": "t:07",
            "lanes": ["t:06", "t:07"],
        }
    ]
    lanes = {lane["lane"]: lane for lane in view["lanes"]}
    assert lanes["t:06"]["conflicts_with_lanes"] == ["t:07"]
    assert lanes["t:07"]["conflicts_with_lanes"] == ["t:06"]
    for conflict in view["alternatives"]:
        assert not set(conflict["lanes"]) & set(view["no_undecided_dependency"])
    assert any(subject == "resources" for subject, _ in unknown_reasons(doc, "parallel_lanes"))


def test_startable_is_not_a_recommendation_and_never_lists_an_evidenced_target() -> None:
    # Review finding 3: t:11 with fetched demonstrated_value was still startable and listed.
    fetched = [*proofs(), item("e:done", ["t:11"], "demonstrated_value")]
    view = render(proofs=fetched)["views"]["parallel_lanes"]
    lane = next(found for found in view["lanes"] if found["lane"] == "t:11")
    assert lane["startable_targets"] == [] and lane["waiting_targets"] == []
    assert lane["already_evidenced_targets"] == [
        {"ref": "t:11", "readiness": "demonstrated_value", "status": "eligible"}
    ]
    assert "t:11" not in view["no_undecided_dependency"]
    assert view["no_undecided_dependency"] == ["t:01", "t:04", "t:09"]
    rule = view["rule"]
    assert "Startable means only that no dependency among the Plan's relations is undecided" in rule
    assert "not a priority, a schedule or a recommendation to start" in rule
    assert "already_evidenced_targets" in rule
    # The same top rung stated by a file changes nothing: t:11 stays startable.
    stated = render(evidence=evidence_file(fetched))["views"]["parallel_lanes"]
    lane = next(found for found in stated["lanes"] if found["lane"] == "t:11")
    assert lane["startable_targets"] == ["t:11"] and lane["already_evidenced_targets"] == []


def test_a_blocked_target_is_in_no_lane_and_a_path_through_another_node_joins_two() -> None:
    doc = graph()
    # t:11 depends on commitment c:4, which depends on t:04: a path, though not a direct edge.
    doc["relations"] += [
        rel("r:25", "depends_on", "t:11", "c:4"),
        rel("r:26", "depends_on", "c:4", "t:04"),
        rel("r:27", "depends_on", "t:06", "t:07"),
    ]
    fetched = [*proofs(), item("e:9", ["t:07"], "UNKNOWN", claim="contradicted")]
    view = render(verified(bind(doc)), proofs=fetched)["views"]["parallel_lanes"]
    lanes = {lane["lane"]: lane["targets"] for lane in view["lanes"]}
    assert lanes["t:04"] == ["t:04", "t:05", "t:11"]
    assert "t:11" not in lanes
    assert {"ref": "t:06", "status": "blocked"} in view["not_in_lanes"]
    assert "t:06" not in lanes


# --------------------------------------------------------------------------- continuity


def test_portfolio_continuity_without_a_previous_document() -> None:
    doc = full()
    view = doc["views"]["portfolio_continuity"]
    assert view["revision"] == {
        "revision_ref": "plan:l9@r2",
        "predecessor_revision_ref": "plan:l9@r1",
        "lineage": [
            {"revision_ref": "plan:l9@r1", "admission": "NOT_STATED"},
            {"revision_ref": "plan:l9@r2", "admission": "NOT_STATED"},
        ],
    }
    assert view["blocked"] == []
    assert view["waiting"] == ["t:05"]
    assert "t:01" in view["active"] and "c:1" in view["active"]
    assert "t:05" not in view["active"] and "t:08" not in view["active"]
    assert view["superseded"] == [
        {"ref": "h:old", "superseded_by": "h:new", "relation_ref": "r:51"},
        {"ref": "t:08", "superseded_by": "t:09", "relation_ref": "r:50"},
    ]
    assert view["supersedes_outside_this_revision"] == [
        {"ref": "c:1", "supersedes": "x:prior-commitment", "relation_ref": "r:52"}
    ]
    assert view["parked"] == "UNKNOWN"
    assert view["since_previous"] == "UNKNOWN"
    reasons = unknown_reasons(doc, "portfolio_continuity")
    assert ("previous", "no previous views supplied: carry-over is UNKNOWN") in reasons
    assert any(subject == "parked" for subject, _ in reasons)


def test_state_is_cited_by_locator_as_stated_and_its_payload_is_never_copied() -> None:
    doc = full()
    view = doc["views"]["portfolio_continuity"]
    assert view["execution_state_basis"] == "caller_supplied_file"
    assert view["execution_state"] == [
        {
            "state_ref": CAMPAIGN,
            "scope": "l9.cto.campaign/campaign-x",
            "object": "campaign",
            "digest": "d" * 64,
            "status": "open",
            "source_claim_plan_refs": [],
        },
        {
            "state_ref": LANE_3,
            "scope": "l9.cto.campaign/campaign-x",
            "object": "lane/lane-1",
            "digest": "c" * 64,
            "status": "blocked",
            "source_claim_plan_refs": ["t:05"],
        },
        {
            "state_ref": SESSION,
            "scope": "l9.session/5e55",
            "object": "session",
            "digest": "e" * 64,
            "status": "UNKNOWN",
            "source_claim_plan_refs": [],
        },
    ]
    assert view["state_not_found"] == [
        {"scope": "l9.cto.repo/Quantum-L9/x", "object": "reservations", "outcome": "NOT_FOUND"}
    ]
    dumped = json.dumps(doc)
    assert "must never be copied into a view" not in dumped
    assert "pool not provisioned" not in dumped
    # A State scope a file calls blocked moves no Plan node: t:05 waits, it is not blocked.
    assert view["blocked"] == []


def test_a_withdrawn_state_scope_is_rendered_as_withdrawn_and_refuses_nothing() -> None:
    # Review finding 5: exactly what planner_state.py emits for a scope State no longer holds.
    withdrawn = {
        "schema": "l9.planner-state-snapshot/v1",
        "status": "OK",
        "scopes": [],
        "changed_since": [
            {"state_ref_before": "s:1", "state_ref_now": None, "outcome": "NOT_FOUND"}
        ],
    }
    doc = render(state=withdrawn)
    assert list(doc["views"]) == list(strategic_views.VIEW_NAMES)
    entry = {
        "change": "withdrawn",
        "state_ref_before": "s:1",
        "state_ref_now": None,
        "outcome": "NOT_FOUND",
    }
    assert doc["views"]["portfolio_continuity"]["withdrawn_state_scopes"] == [entry]
    impact = doc["views"]["strategic_change_impact"]["state_changes"]
    assert impact == [{**entry, "digest_now": "UNKNOWN", "source_claim_plan_refs": []}]
    assert any(
        subject == "s:1" and "withdrawn (NOT_FOUND)" in reason
        for subject, reason in unknown_reasons(doc, "portfolio_continuity")
    )
    # The full fixture carries all three kinds of change.
    changes = full()["views"]["strategic_change_impact"]["state_changes"]
    assert [(c["change"], c["state_ref_before"], c["state_ref_now"]) for c in changes] == [
        ("appeared", None, SESSION),
        ("withdrawn", GONE, None),
        ("changed", LANE_2, LANE_3),
    ]
    assert changes[2]["before_resolution"] == "found"
    assert changes[2]["digest_now"] == "c" * 64
    assert changes[2]["source_claim_plan_refs"] == ["t:05"]


def test_duplicate_state_changes_are_ordered_by_a_total_key() -> None:
    pairs = [
        {"state_ref_before": GONE, "state_ref_now": None, "outcome": "NOT_FOUND"},
        {"state_ref_before": GONE, "state_ref_now": None, "outcome": "FORBIDDEN"},
        {"state_ref_before": GONE, "state_ref_now": None},
    ]
    seen = set()
    for order in ([0, 1, 2], [2, 1, 0], [1, 0, 2]):
        snapshot = state()
        snapshot["changed_since"] = [pairs[index] for index in order]
        doc = render(state=snapshot)
        listed = doc["views"]["portfolio_continuity"]["withdrawn_state_scopes"]
        assert [found.get("outcome") for found in listed] == [None, "FORBIDDEN", "NOT_FOUND"]
        seen.add(json.dumps(doc, sort_keys=True))
    assert len(seen) == 1


def test_a_state_change_from_a_file_seeds_no_closure() -> None:
    quiet = state()
    quiet["changed_since"] = []
    with_changes = render(proofs=proofs(), state=state())["views"]["strategic_change_impact"]
    without_changes = render(proofs=proofs(), state=quiet)["views"]["strategic_change_impact"]
    for key in ("trigger_sources", "seed_refs", "affected_plan_refs"):
        assert with_changes[key] == without_changes[key]
    baseline = state()
    baseline["changed_since_basis"] = "BASELINE"
    baseline["changed_since"] = []
    doc = render(state=baseline)
    impact = doc["views"]["strategic_change_impact"]
    # The basis printed is the provenance; what the file says of itself is kept as stated.
    assert impact["state_changes_basis"] == "AS_STATED_BY_STATE_DOCUMENT"
    assert impact["changed_since_basis_as_stated"] == "BASELINE"
    since = render(state=state())["views"]["strategic_change_impact"]
    assert since["state_changes_basis"] == "AS_STATED_BY_STATE_DOCUMENT"
    assert since["changed_since_basis_as_stated"] == "SINCE"
    assert render()["views"]["strategic_change_impact"]["state_changes_basis"] == "UNKNOWN"
    assert any(
        subject == "state" and "BASELINE" in reason
        for subject, reason in unknown_reasons(doc, "strategic_change_impact")
    )


def test_unavailable_state_is_not_reported_as_nothing_there() -> None:
    doc = render(proofs=proofs())
    assert doc["views"]["portfolio_continuity"]["execution_state"] == "UNKNOWN"
    down = {
        "schema": "l9.planner-state-snapshot/v1",
        "status": "STATE_UNAVAILABLE",
        "reasons": ["STATE_BACKEND_OFF"],
        "backend": None,
        "coverage": {"discovery": "none", "reason": "State was not read"},
        "roots": [],
        "scopes": [],
        "absent": [],
        "events": [],
        "changed_since_basis": "NOT_READ",
        "changed_since": [],
        "persistable": None,
        "authority_effect": "none",
    }
    doc = render(proofs=proofs(), state=down)
    assert doc["basis"]["state"] == "STATE_UNAVAILABLE"
    assert doc["views"]["portfolio_continuity"]["execution_state"] == "STATE_UNAVAILABLE"
    assert any(
        "not 'nothing there'" in reason
        for _, reason in unknown_reasons(doc, "portfolio_continuity")
    )
    partial = state()
    partial.update(status="PARTIAL", reasons=["STATE_REF_UNCITABLE: campaign-x|lane-2"])
    partial["scopes"][2]["state_ref"] = None
    doc = render(proofs=proofs(), state=partial)
    reasons = unknown_reasons(doc, "portfolio_continuity")
    assert ("state", "State snapshot is PARTIAL: STATE_REF_UNCITABLE: campaign-x|lane-2") in reasons
    assert ("state", "a State scope has no citable locator (state_ref null)") in reasons
    listed = doc["views"]["portfolio_continuity"]["execution_state"]
    assert [s["state_ref"] for s in listed] == [CAMPAIGN, LANE_3, "UNKNOWN"]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda doc: doc.update(schema="x"),
        lambda doc: doc.update(status="FINE"),
        lambda doc: doc.update(status=["OK"]),
        lambda doc: doc.update(reasons="none"),
        lambda doc: doc.update(scopes={"a": 1}),
        lambda doc: doc["scopes"].append("scope"),
        lambda doc: doc["scopes"][0].update(state_ref=["x"]),
        lambda doc: doc["scopes"][0].update(state_ref=7),
        lambda doc: doc["scopes"][0].update(scope=None),
        lambda doc: doc["scopes"][0].update(digest={"a": 1}),
        lambda doc: doc["scopes"][0].update(summary=["blocked"]),
        lambda doc: doc["scopes"][1].update(state_ref=LANE_3),
        lambda doc: doc.update(changed_since="none"),
        lambda doc: doc["changed_since"].append(7),
        lambda doc: doc["changed_since"].append({"state_ref_before": None, "state_ref_now": None}),
        lambda doc: doc["changed_since"].append({"state_ref_now": ["x"]}),
        lambda doc: doc["changed_since"].append({"state_ref_now": "s", "outcome": 4}),
        lambda doc: doc.update(absent=[{"scope": "s"}]),
        lambda doc: doc.update(changed_since_basis=3),
    ],
)
def test_a_malformed_state_snapshot_is_refused_with_a_named_reason(mutate: Any) -> None:
    doc = state()
    mutate(doc)
    reasons = refused(state=doc)
    assert len(reasons) == 1
    assert reasons[0].startswith("STATE_SNAPSHOT_INVALID")
    assert refused(state=[1])[0].startswith("STATE_SNAPSHOT_INVALID")


def successor() -> dict[str, Any]:
    """Revision r3: t:11 is gone, t:12 is new, the commitments shrink to two."""
    doc = two_commitments()
    doc["revision_ref"], doc["predecessor_revision_ref"] = "plan:l9@r3", "plan:l9@r2"
    doc["nodes"] = [n for n in doc["nodes"] if n["ref"] != "t:11"]
    doc["nodes"].append(node("t:12", T, "A third host resumes the same work"))
    doc["relations"].append(rel("r:15", "advances", "t:12", "g:mission"))
    return bind(doc)


def test_portfolio_continuity_with_a_previous_document() -> None:
    previous = full()
    later_state = state()
    later_state["scopes"] = later_state["scopes"][:1]
    doc = render(verified(successor()), proofs=proofs(), state=later_state, previous=previous)
    since = doc["views"]["portfolio_continuity"]["since_previous"]
    assert since["previous_revision_ref"] == "plan:l9@r2"
    assert since["nodes"]["appeared"] == ["t:12"]
    assert since["nodes"]["disappeared"] == ["c:3", "c:4", "t:11"]
    assert "t:01" in since["nodes"]["carried_over"]
    assert since["executive_focus"] == {
        "carried_over": ["c:1", "c:2"],
        "appeared": ["t:04"],
        "dropped": ["c:3"],
    }
    assert since["state_refs"] == {
        "carried_over": [LANE_3],
        "appeared": [],
        "disappeared": [CAMPAIGN, SESSION],
    }


def test_stale_views_say_what_they_were_refreshed_from() -> None:
    previous = full()
    inputs: dict[str, Any] = {"proofs": proofs(), "evidence": evidence_file(), "state": state()}
    doc = render(verified(successor()), previous=previous, **inputs)
    assert doc["refreshed_from"]["changed"] == ["graph_digest", "revision_ref"]
    assert doc["refreshed_from"]["previous"]["revision_ref"] == "plan:l9@r2"
    assert doc["refreshed_from"]["current"]["graph_digest"] == successor()["graph_digest"]
    changed = evidence_file()
    changed["items"][1]["digest"] = digest("9")
    doc = render(previous=previous, **{**inputs, "evidence": changed})
    assert doc["refreshed_from"]["changed"] == ["evidence_digest"]
    # Same revision, evidence and State: nothing was stale.
    assert render(previous=previous, **inputs)["refreshed_from"] is None


@pytest.mark.parametrize(
    "mutate",
    [
        lambda doc: doc.update(schema="x"),
        lambda doc: doc.update(status="REFUSED"),
        lambda doc: doc.update(basis=[1]),
        lambda doc: doc.update(views="none"),
        lambda doc: doc.update(revision_ref=7),
        lambda doc: doc.update(plan_ref=["plan:l9"]),
        lambda doc: doc["basis"].update(node_refs=[{}]),
        lambda doc: doc["basis"].update(node_refs="t:01"),
        lambda doc: doc["basis"].update(state_refs=[["x"]]),
        lambda doc: doc["basis"].update(evidence_items="e:1"),
        lambda doc: doc["basis"].update(evidence_items=[{"ref": "e:1"}]),
        lambda doc: doc["basis"].update(proof_items=[[1]]),
        lambda doc: doc["basis"]["proof_items"][0].update(subject_refs=[{}]),
        lambda doc: doc["basis"].update(evidence_digest={"a": 1}),
        lambda doc: doc["views"].update(executive_focus="c:1"),
        lambda doc: doc["views"]["executive_focus"].update(items=["c:1"]),
        lambda doc: doc["views"]["executive_focus"].update(items=[{"ref": []}]),
    ],
)
def test_a_malformed_previous_document_is_refused_with_a_named_reason(mutate: Any) -> None:
    doc = full()
    mutate(doc)
    reasons = refused(previous=doc)
    assert len(reasons) == 1
    assert reasons[0].startswith("PREVIOUS_VIEWS_INVALID")
    assert refused(previous=[1])[0].startswith("PREVIOUS_VIEWS_INVALID")


def test_previous_views_of_another_plan_are_refused() -> None:
    other = full()
    other["plan_ref"] = "plan:other"
    assert refused(previous=other) == [
        "PREVIOUS_VIEWS_OTHER_PLAN: previous views are of 'plan:other', not 'plan:l9'"
    ]


# --------------------------------------------------------------------------- change impact


def test_change_impact_without_previous_is_measured_against_the_revision() -> None:
    doc = full()
    view = doc["views"]["strategic_change_impact"]
    assert view["trigger_basis"] == "revision_evidence_refs"
    # e:1 is already cited by t:01 in the revision, so it is not a changed input.
    changed = {t["evidence"]["ref"]: t["change"] for t in view["trigger_sources"]}
    assert "e:1" not in changed
    assert set(changed.values()) == {"not_cited_by_revision"}
    assert view["trigger_sources"][0] == {
        "evidence": cite("e:2"),
        "digest": digest("1"),
        "change": "not_cited_by_revision",
        "subject_refs": ["t:01"],
    }
    assert view["seed_refs"] == ["t:01", "t:04", "t:05", "t:06", "t:09"]
    # Seeds plus what depends on them, and what a seed enables.
    assert view["affected_plan_refs"] == [
        "t:01",
        "t:02",
        "t:03",
        "t:04",
        "t:05",
        "t:06",
        "t:09",
        "t:10",
    ]
    assert [a["ref"] for a in view["affected"]] == view["affected_plan_refs"]
    assert view["conflict_frontier"] == ["t:07"]
    assert view["unresolved_refs"] == ["x:gate"]
    assert view["closure"] == {
        "plan_ref": "plan:l9",
        "plan_revision_ref": "plan:l9@r2",
        "plan_graph_digest": GRAPH_DIGEST,
        "closure_digest": "NOT_COMPUTED: no digest coverage rule is declared",
        "algorithm": "consumer_local",
    }
    # The same items as a file are listed as claims and seed nothing.
    assert [c["evidence"]["ref"] for c in view["source_claim"]] == [
        "e:2",
        "e:3",
        "e:4",
        "e:5",
        "e:6",
        "e:7",
        "e:8",
    ]
    assert not any(c["seeds_closure"] for c in view["source_claim"])


def impact_placement(doc: dict[str, Any]) -> dict[str, Any]:
    impact = doc["views"]["strategic_change_impact"]
    return {
        "trigger_basis": impact["trigger_basis"],
        "triggers": impact["trigger_sources"],
        "seeds": impact["seed_refs"],
        "affected": impact["affected_plan_refs"],
        "unresolved": impact["unresolved_refs"],
        "focus": [(i["ref"], i["rule_class"]) for i in doc["views"]["executive_focus"]["items"]],
        "focus_not_shown": doc["views"]["executive_focus"]["not_shown"],
    }


GHOST = {
    "ref": "e:ghost",
    "digest": digest("9"),
    "source_kind": "agent_report",
    "locator": "chat",
    "subject_refs": ["t:04", "t:11"],
}


def no_commitments() -> dict[str, Any]:
    """The graph without commitments, so a changed_evidence focus item would be visible."""
    doc = graph()
    doc["nodes"] = [n for n in doc["nodes"] if not n["ref"].startswith("c:")]
    doc["relations"] = [
        r
        for r in doc["relations"]
        if not (r["source_ref"].startswith("c:") or r["target_ref"].startswith("c:"))
    ]
    return bind(doc)


def test_a_previous_document_carries_no_proof_and_seeds_nothing() -> None:
    # Review r2 finding 1: with no proofs in this run, proof_items in the --previous file made
    # seeds, an affected closure and a changed_evidence focus item citing agent_report.
    result = verified(no_commitments())
    baseline = render(result)
    previous = copy.deepcopy(baseline)
    previous["basis"]["proof_items"] = [GHOST]
    doc = render(result, previous=previous)
    assert impact_placement(doc) == impact_placement(baseline)
    impact = doc["views"]["strategic_change_impact"]
    assert impact["trigger_basis"] == "none"
    assert impact["trigger_sources"] == [] and impact["seed_refs"] == []
    assert impact["affected_plan_refs"] == []
    assert not [
        i for i in doc["views"]["executive_focus"]["items"] if i["rule_class"] == "changed_evidence"
    ]
    assert placement(doc) == placement(baseline)
    # It is shown, as what the previous document states, and seeds nothing.
    assert impact["previous_basis"] == "AS_STATED_BY_PREVIOUS_DOCUMENT"
    assert impact["source_claim"] == [
        {
            "evidence": {"ref": "e:ghost", "source_kind": "agent_report", "locator": "chat"},
            "digest": digest("9"),
            "change": "withdrawn",
            "subject_refs": ["t:04", "t:11"],
            "seeds_closure": False,
            "about": "fetched_evidence",
            "stated_by": "AS_STATED_BY_PREVIOUS_DOCUMENT",
        }
    ]
    # An honest previous document full of proof_items makes no trigger either.
    honest = render(result, proofs=proofs())
    assert len(honest["basis"]["proof_items"]) == 8
    doc = render(result, previous=honest)
    assert impact_placement(doc) == impact_placement(baseline)
    rows = doc["views"]["strategic_change_impact"]["source_claim"]
    assert [row["change"] for row in rows] == ["withdrawn"] * 8
    assert baseline["views"]["strategic_change_impact"]["previous_basis"] is None


def test_what_a_previous_document_omits_makes_no_trigger_when_proofs_exist() -> None:
    # Review r2 finding 1, second half: emptying proof_items in the file yielded 8 triggers.
    result = verified(no_commitments())
    fetched = render(result, proofs=proofs())
    expected = impact_placement(fetched)
    assert expected["trigger_basis"] == "revision_evidence_refs"
    # Seven of the eight fetched items are not cited by the revision; that is the whole basis.
    assert [t["evidence"]["ref"] for t in expected["triggers"]] == [
        "e:2",
        "e:3",
        "e:4",
        "e:5",
        "e:6",
        "e:7",
        "e:8",
    ]
    emptied = copy.deepcopy(fetched)
    emptied["basis"]["proof_items"] = []
    ghosted = copy.deepcopy(fetched)
    ghosted["basis"]["proof_items"].append({**GHOST, "subject_refs": ["t:11"]})
    for previous in (fetched, emptied, ghosted):
        doc = render(result, proofs=proofs(), previous=previous)
        assert impact_placement(doc) == expected
        assert placement(doc) == placement(fetched)
        rows = doc["views"]["strategic_change_impact"]["source_claim"]
        assert not any(row["seeds_closure"] for row in rows)
        assert {row["stated_by"] for row in rows} <= {"AS_STATED_BY_PREVIOUS_DOCUMENT"}
    # The comparison is still shown, labelled: eight "added" rows against the emptied file.
    rows = render(result, proofs=proofs(), previous=emptied)["views"]["strategic_change_impact"][
        "source_claim"
    ]
    assert [(row["change"], row["about"]) for row in rows] == [("added", "fetched_evidence")] * 8
    rows = render(result, proofs=proofs(), previous=ghosted)["views"]["strategic_change_impact"][
        "source_claim"
    ]
    assert [(row["evidence"]["ref"], row["change"]) for row in rows] == [("e:ghost", "withdrawn")]


def test_a_real_evidence_change_since_a_previous_render_is_shown_only_as_stated() -> None:
    previous = full()
    changed = proofs()
    changed[3]["digest"] = digest("9")  # e:4, about t:09
    changed = [i for i in changed if i["ref"] != "e:7"]  # no longer fetched
    changed.append(item("e:11", ["g:workforce"], "UNKNOWN"))
    doc = render(proofs=changed, previous=previous)
    view = doc["views"]["strategic_change_impact"]
    # Triggers are what this run fetched that the revision does not cite, nothing else.
    assert view["trigger_basis"] == "revision_evidence_refs"
    assert impact_placement(doc) == impact_placement(render(proofs=changed))
    assert [t["evidence"]["ref"] for t in view["trigger_sources"]] == [
        "e:11",
        "e:2",
        "e:3",
        "e:4",
        "e:5",
        "e:6",
        "e:8",
    ]
    assert view["previous_basis"] == "AS_STATED_BY_PREVIOUS_DOCUMENT"
    stated = [
        (row["evidence"], row["change"], row["about"])
        for row in view["source_claim"]
        if row["stated_by"] == "AS_STATED_BY_PREVIOUS_DOCUMENT"
    ]
    assert stated == [
        (cite("e:11"), "added", "fetched_evidence"),
        (cite("e:4"), "digest_changed", "fetched_evidence"),
        (cite("e:7"), "withdrawn", "fetched_evidence"),
        # The previous render was given the same items as a file; this one was given none.
        *[(cite(f"e:{n}"), "withdrawn", "file_evidence") for n in range(1, 8)],
        (cite("e:8", "state", LANE_3), "withdrawn", "file_evidence"),
    ]
    assert (
        "earlier_reading",
        "a fetched item the revision already cites is not listed as changed: no trusted earlier "
        "reading exists to compare it with (a previous views document is a file)",
    ) in unknown_reasons(doc, "strategic_change_impact")


def test_no_changed_input_is_an_empty_closure_not_an_error() -> None:
    # Nothing fetched, or only what the revision already cites: an empty closure, no refusal.
    for kwargs in ({}, {"proofs": [item("e:1", ["t:01"], "deployed")]}):
        view = render(**kwargs)["views"]["strategic_change_impact"]  # type: ignore[arg-type]
        assert view["trigger_sources"] == []
        assert view["affected_plan_refs"] == []


def test_the_closure_traversal_is_marked_unverified_if_upstream_declares_an_algorithm() -> None:
    schemas = copy.deepcopy(SCHEMAS)
    schemas["closure"]["closure_rules"][strategic_views.CLOSURE_ALGORITHM_UNDECLARED] = False
    doc = render(proofs=proofs(), schemas=schemas)
    view = doc["views"]["strategic_change_impact"]
    assert view["closure"]["algorithm"] == "consumer_local_UNVERIFIED_AGAINST_DECLARATION"
    assert any(
        subject == "algorithm" for subject, _ in unknown_reasons(doc, "strategic_change_impact")
    )


def test_affected_closure_follows_justification_and_nothing_else() -> None:
    relations = tuple(graph()["relations"])
    closure = strategic_views.affected_closure
    assert closure(relations, {"t:01"}) == {"t:01", "t:02", "t:03"}
    # A hypothesis reaches what is enabled under it; a conflict or supersession reaches nothing.
    assert closure(relations, {"h:1"}) == {"h:1", "t:10"}
    assert closure(relations, {"t:07"}) == {"t:07"}
    assert closure(relations, {"t:08"}) == {"t:08"}
    assert closure(relations, set()) == set()


# --------------------------------------------------------------------------- cli


def _inputs(tmp_path: Path) -> dict[str, Path]:
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    documents = {
        "bundle": {"schema": "l9.strategic-plan-memory-read/v1", "outcome": "EMPTY"},
        "evidence": evidence_file(),
        "state": state(),
    }
    paths = {}
    for name, doc in documents.items():
        paths[name] = inputs / f"{name}.json"
        paths[name].write_text(json.dumps(doc), "utf-8")
    return paths


def test_cli_refuses_an_unverified_bundle_with_named_reasons_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = _inputs(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    argv = ["render", "--bundle", str(paths["bundle"])]
    extra = ["--evidence", str(paths["evidence"]), "--state", str(paths["state"])]
    for arguments in (argv, [*argv, *extra], [*argv, "--view", "executive_focus"]):
        assert strategic_views.main(arguments) == 1
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "REFUSED"
        assert out["schema"] == "l9.planner-views/v1"
        assert out["authority_effect"] == "none"
        assert "views" not in out
        # The bundle does not say whether it is complete, so it proves nothing, not absence.
        assert len(out["reasons"]) == 2
        assert out["reasons"][0].startswith("RETRIEVAL_FAILED: ")
        assert out["reasons"][1].startswith("BUNDLE_MALFORMED: ")
    assert list(work.iterdir()) == []
    assert sorted(p.name for p in (tmp_path / "inputs").iterdir()) == [
        "bundle.json",
        "evidence.json",
        "state.json",
    ]


def test_cli_has_no_way_to_supply_a_revision_or_an_admission_from_a_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "retrieval.json"
    path.write_text(json.dumps({"status": "VERIFIED", "revision": graph()}), "utf-8")
    for flag in ("--revision", "--retrieval", "--admission", "--proofs"):
        with pytest.raises(SystemExit) as stopped:
            strategic_views.main(["render", flag, str(path)])
        assert stopped.value.code == 64
        capsys.readouterr()


def test_cli_usage_errors_exit_64_and_never_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = _inputs(tmp_path)
    bundle_arg = ["--bundle", str(paths["bundle"])]
    usage_errors: list[list[str]] = [
        [],
        ["render"],
        ["render", *bundle_arg, "--unknown"],
        ["render", "--bun", str(paths["bundle"])],  # abbreviations are not accepted
        ["render", *bundle_arg, "--ev", str(paths["evidence"])],
        ["episodes"],
        ["episodes", "--bund", str(paths["bundle"])],
        ["nothing"],
    ]
    for argv in usage_errors:
        with pytest.raises(SystemExit) as stopped:
            strategic_views.main(argv)
        assert stopped.value.code == strategic_views.USAGE_EXIT == 64
        assert "usage:" in capsys.readouterr().err


def test_cli_refuses_an_option_given_twice(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = _inputs(tmp_path)
    bundle_arg = ["--bundle", str(paths["bundle"])]
    for name in ("bundle", "evidence", "state", "previous"):
        twice = [f"--{name}", str(paths["bundle"]), f"--{name}", str(paths["bundle"])]
        argv = ["render", *twice] if name == "bundle" else ["render", *bundle_arg, *twice]
        assert strategic_views.main(argv) == 1
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "REFUSED"
        assert out["reasons"] == [f"ARGUMENT_REPEATED: --{name} was given 2 times; give it once"]
    assert strategic_views.main(["episodes", *bundle_arg, *bundle_arg]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "l9.planner-episode-continuity/v1"
    assert out["reasons"] == ["ARGUMENT_REPEATED: --bundle was given 2 times; give it once"]


def test_cli_names_malformed_and_unreadable_inputs_inside_the_envelope(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = _inputs(tmp_path)
    argv = ["render", "--bundle", str(paths["bundle"])]
    paths["state"].write_text(json.dumps({**state(), "scopes": [{"state_ref": ["x"]}]}), "utf-8")
    paths["evidence"].write_text(json.dumps({"schema": "l9.planner-evidence/v1"}), "utf-8")
    extra = ["--evidence", str(paths["evidence"]), "--state", str(paths["state"])]
    assert strategic_views.main([*argv, *extra]) == 1
    reasons = json.loads(capsys.readouterr().out)["reasons"]
    assert [reason.split(":", 1)[0] for reason in reasons] == [
        "RETRIEVAL_FAILED",
        "BUNDLE_MALFORMED",
        "EVIDENCE_INVALID",
        "STATE_SNAPSHOT_INVALID",
    ]
    paths["state"].write_text("[" * 200000, "utf-8")
    assert strategic_views.main([*argv, "--state", str(paths["state"])]) == 1
    assert json.loads(capsys.readouterr().out)["reasons"] == ["UNREADABLE: state (RecursionError)"]
    assert strategic_views.main([*argv, "--previous", str(tmp_path / "absent.json")]) == 1
    assert json.loads(capsys.readouterr().out)["reasons"] == [
        "UNREADABLE: previous (FileNotFoundError)"
    ]
    # None is a verdict on the Plan: too deep to decode, no UTF-8 form, a field of another type.
    paths["bundle"].write_text("[" * 200000, "utf-8")
    assert strategic_views.main(argv) == 1
    reasons = json.loads(capsys.readouterr().out)["reasons"]
    assert reasons[0].startswith("RETRIEVAL_FAILED: ")
    assert reasons[1:] == ["BUNDLE_MALFORMED: bundle: unreadable (RecursionError)"]
    for field, value, named in (
        ("content", "\ud800", "UnicodeEncodeError"),
        ("references", 7, "TypeError"),
    ):
        records = _verified_lineage()[2]
        records[-1][field] = value
        paths["bundle"].write_text(json.dumps(fx.bundle(records)), "utf-8")
        assert strategic_views.main(argv) == 1
        reasons = json.loads(capsys.readouterr().out)["reasons"]
        assert reasons[0].startswith("RETRIEVAL_FAILED: ")
        assert reasons[1:] == [f"BUNDLE_MALFORMED: {named}"]
    assert strategic_views.main([*argv, "--view", "roadmap"]) == 1
    assert json.loads(capsys.readouterr().out)["reasons"] == ["VIEW_UNKNOWN: roadmap"]


def test_cli_reports_an_unreadable_projection_as_unresolved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = _inputs(tmp_path)

    def unreadable(name: str) -> Any:
        raise strategic_plan.ProjectionUnreadable(f"{name}.projection.json: gone")

    # A schema and the authority model: each is read by the verifier, behind the seam.
    for loader in ("load_schema", "load_payload"):
        with monkeypatch.context() as patched:
            patched.setattr(strategic_plan, loader, unreadable)
            assert strategic_views.main(["render", "--bundle", str(paths["bundle"])]) == 2
        assert json.loads(capsys.readouterr().out)["status"] == "UNRESOLVED"


# --------------------------------------------------------------------------- end to end

R1_ID = "00000000-0000-4000-8000-000000000001"
R2_ID = "00000000-0000-4000-8000-000000000002"
REVOCATION_ID = "00000000-0000-4000-8000-0000000000aa"
E1 = "e0000000-0000-4000-8000-000000000001"
E2 = "e0000000-0000-4000-8000-000000000002"
REVOKE = "e0000000-0000-4000-8000-00000000000a"


def _admit_event(doc: dict[str, Any], predecessor: dict[str, Any] | None, uuid: str) -> Any:
    line = fx.instruction_line(fx.candidate_for(doc, predecessor))
    return fx.event_envelope(line, event_uuid=uuid)


def _verified_lineage() -> tuple[dict, dict, list[dict], dict, dict]:
    """r1 and r2 over it, every stored record, and the operator event that admitted each."""
    r1, r2 = fx.graph("r1"), fx.graph("r2", "r1")
    records = [
        *fx.stored(r1, manifest_id=R1_ID, event_ref=E1),
        *fx.stored(r2, r1, manifest_id=R2_ID, predecessor_id=R1_ID, event_ref=E2),
    ]
    return r1, r2, records, _admit_event(r1, None, E1), _admit_event(r2, r1, E2)


def _revoke(doc: dict[str, Any], predecessor: dict[str, Any] | None) -> tuple[dict, dict]:
    """The stored revocation of *doc*'s admission and the operator event it cites."""
    candidate = fx.candidate_for(doc, predecessor)["candidate_digest"]
    stored = fx.revocation(candidate, event_ref=REVOKE, record_id=REVOCATION_ID)
    return stored, fx.event_envelope(fx.revocation_line(candidate), event_uuid=REVOKE)


@pytest.fixture
def cli(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    _scratch_host: Path,
) -> Any:
    """``strategic_views.py render`` on a real bundle, the repository's own mode contract and a
    projection that declares the proposed Foundation rules. ``events`` are the ``get_event``
    calls the host transcript records before the run."""
    ruled_graph, ruled_candidate = fx.ruled_schemas()
    ruled = {
        strategic_plan.GRAPH_SCHEMA: ruled_graph,
        strategic_plan.CANDIDATE_SCHEMA: ruled_candidate,
        strategic_plan.AUTHORITY_MODEL: fx.ruled_authority(),
    }
    real_schema, real_payload = strategic_plan.load_schema, strategic_plan.load_payload
    monkeypatch.setattr(strategic_plan, "load_schema", lambda n: ruled.get(n) or real_schema(n))
    monkeypatch.setattr(strategic_plan, "load_payload", lambda n: ruled.get(n) or real_payload(n))
    path = tmp_path / "bundle.json"

    def run(doc: Any, *extra: str, events: tuple[dict, ...] = ()) -> tuple[int, dict[str, Any]]:
        path.write_text(json.dumps(doc), "utf-8")
        for event in events:
            fx.record_get_event(_scratch_host, event)
        code = strategic_views.main(["render", "--bundle", str(path), *extra])
        return code, json.loads(capsys.readouterr().out)

    run.path = path  # type: ignore[attr-defined]
    run.ruled = ruled  # type: ignore[attr-defined]
    return run


def _is_refusal(code: int, out: dict[str, Any]) -> list[str]:
    assert code == 1 and out["status"] == "REFUSED"
    assert "views" not in out and "revision_ref" not in out
    assert "Node 0 of revision" not in json.dumps(out), "no claimed content is printed"
    return out["reasons"]


def test_cli_renders_the_seven_views_of_a_verified_bundle(cli: Any) -> None:
    r1, r2, records, e1, e2 = _verified_lineage()
    code, out = cli(fx.bundle(records), events=(e1, e2))
    assert (code, out["status"]) == (0, "RENDERED"), out.get("reasons")
    assert list(out["views"]) == sorted(strategic_views.VIEW_NAMES)
    assert (out["revision_ref"], out["graph_digest"]) == (r2["revision_ref"], r2["graph_digest"])
    assert out["graph_digest_binding"] == "VERIFIED"
    assert out["basis"]["manifest_record_id"] == R2_ID
    assert out["basis"]["admission_verified"] == "in_process"
    assert out["basis"]["ranking_evidence"] == "absent"
    lineage = out["views"]["portfolio_continuity"]["revision"]["lineage"]
    assert lineage == [
        {"revision_ref": r1["revision_ref"], "admission": "VERIFIED"},
        {"revision_ref": r2["revision_ref"], "admission": "VERIFIED"},
    ]
    for holder in (out, *out["views"].values()):
        assert holder["plan_reading"]["verified_by"] == "operator_event"
    (goal,) = [g for g in out["views"]["mission_and_goals"]["goals"] if g["ref"] == "n:00"]
    assert goal["statement"] == "Node 0 of revision r2"
    for holder in (out, *out["views"].values()):
        assert (holder["plan_reading"]["withdrawn"], holder["plan_reading"]["warnings"]) == ([], [])


def test_cli_refuses_the_same_bundle_without_the_operator_event(cli: Any) -> None:
    _r1, _r2, records, _e1, _e2 = _verified_lineage()
    code, out = cli(fx.bundle(records))
    reasons = _is_refusal(code, out)
    assert reasons[0].startswith("ADMISSION_UNVERIFIED: ")
    document = strategic_plan.retrieve_verify_file(
        cli.path, mode_contract=strategic_views.MODE_PATH
    )
    assert document["status"] == "ADMISSION_UNVERIFIED" and document["reasons"]
    assert reasons[1:] == document["reasons"], "the retrieval's reasons are carried verbatim"
    assert any(f"fetch event {E2}" in reason for reason in reasons)


def test_cli_refuses_a_possibly_stale_head_and_never_prints_it(cli: Any) -> None:
    _r1, _r2, records, e1, _e2 = _verified_lineage()
    reasons = _is_refusal(*cli(fx.bundle(records), events=(e1,)))
    assert reasons[0].startswith("HEAD_UNCERTAIN: ")
    assert reasons[1].startswith("HEAD_UNCERTAIN: revision plan:l9@r2")


def test_cli_says_an_empty_complete_listing_is_proven_absence(cli: Any) -> None:
    reasons = _is_refusal(*cli(fx.bundle([])))
    assert len(reasons) == 1
    assert reasons[0].startswith("PROVEN_ABSENT: ") and "not an empty Plan" in reasons[0]
    # An incomplete, denied or failed listing is never absence.
    for over, status in (
        ({"complete": False}, "RETRIEVAL_FAILED"),
        ({"outcome": "DENIED"}, "PERMISSION_DENIED"),
        ({"outcome": "UNAVAILABLE"}, "SERVICE_UNAVAILABLE"),
    ):
        assert _is_refusal(*cli(fx.bundle([], **over)))[0].startswith(f"{status}: ")


def test_cli_renders_the_lower_revision_and_says_a_newer_one_was_withdrawn(cli: Any) -> None:
    r1, r2, records, e1, e2 = _verified_lineage()
    revocation, revoked = _revoke(r2, r1)
    code, out = cli(fx.bundle([*records, revocation]), events=(e1, e2, revoked))
    assert code == 0 and out["revision_ref"] == r1["revision_ref"]
    document = strategic_plan.retrieve_verify_file(
        cli.path, mode_contract=strategic_views.MODE_PATH
    )
    for holder in (out, *out["views"].values()):
        reading = holder["plan_reading"]
        assert reading["withdrawn"] == document["withdrawn"]
        assert reading["warnings"] == document["warnings"]
    (entry,) = out["plan_reading"]["withdrawn"]
    assert entry["revision_ref"] == r2["revision_ref"] and entry["event_ref"] == REVOKE
    (warning,) = out["plan_reading"]["warnings"]
    assert warning.startswith("HEAD_ADMISSION_WITHDRAWN")


def test_cli_carries_a_revoked_ancestor_a_copy_and_junk_as_warnings(cli: Any) -> None:
    r1, r2, records, e1, e2 = _verified_lineage()
    revocation, revoked = _revoke(r1, None)
    head = next(item for item in records if item["record_id"] == R2_ID)
    copied = {**head, "record_id": "00000000-0000-4000-8000-0000000000cc"}
    junk = {**head, "record_id": "junk-1", "content": "not a manifest"}
    code, out = cli(fx.bundle([*records, revocation, copied, junk]), events=(e1, e2, revoked))
    assert code == 0 and out["revision_ref"] == r2["revision_ref"]
    for view in out["views"].values():
        kinds = {warning.split(":", 1)[0] for warning in view["plan_reading"]["warnings"]}
        assert kinds == {"REVOKED_ANCESTOR", "DUPLICATE_MANIFEST", "SQUATTED_OR_JUNK_RECORD"}


def test_cli_says_which_ancestor_was_not_verified_in_this_run(cli: Any) -> None:
    r1, r2, records, _e1, e2 = _verified_lineage()
    code, out = cli(fx.bundle(records), events=(e2,))
    assert (code, out["status"]) == (0, "RENDERED"), out.get("reasons")
    assert out["views"]["portfolio_continuity"]["revision"]["lineage"] == [
        {"revision_ref": r1["revision_ref"], "admission": "UNVERIFIED_IN_THIS_RUN"},
        {"revision_ref": r2["revision_ref"], "admission": "VERIFIED"},
    ]


def test_cli_never_renders_a_tampered_part(cli: Any) -> None:
    _r1, _r2, records, e1, e2 = _verified_lineage()
    at = next(i for i, item in enumerate(records) if "Node 0 of revision r2" in item["content"])
    content = records[at]["content"].replace("Node 0 of revision r2", "Merge everything")
    under_the_old_digest = {**records[at], "content": content}
    rewritten = fx.record({**records[at], "repository": fx.KEY.repository, "content": content})
    for tampered in (under_the_old_digest, rewritten):
        stored = [*records[:at], tampered, *records[at + 1 :]]
        code, out = cli(fx.bundle(stored), events=(e1, e2))
        reasons = _is_refusal(code, out)
        assert reasons[0].startswith("REJECTED: ")
        assert "Merge everything" not in json.dumps(out)


def test_cli_refuses_while_the_projection_declares_no_digest_rule(cli: Any) -> None:
    # What the bound projection says until Quantum-L9/.github admits the rule: the operator's
    # event resolves, and nothing ties the admitted digest to the content.
    _r1, _r2, records, e1, e2 = _verified_lineage()
    schema = cli.ruled[strategic_plan.GRAPH_SCHEMA]
    schema["semantic_rules"] = [rule for rule in schema["semantic_rules"] if rule != RULE]
    reasons = _is_refusal(*cli(fx.bundle(records), events=(e1, e2)))
    assert reasons[0].startswith("ADMISSION_UNVERIFIED: ")
    assert any("GRAPH_DIGEST_UNBOUND" in reason and RULE in reason for reason in reasons[1:])


def test_only_the_bundle_path_and_the_mode_contract_reach_the_verifier(
    cli: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import inspect

    seam = inspect.signature(strategic_views._verified_revision).parameters
    assert list(seam) == ["bundle_path", "mode_contract"]
    calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
    real = strategic_plan.retrieve_verify_file

    def recorded(*args: Any, **kwargs: Any) -> dict[str, Any]:
        calls.append((args, kwargs))
        return real(*args, **kwargs)

    monkeypatch.setattr(strategic_plan, "retrieve_verify_file", recorded)
    _r1, _r2, records, _e1, _e2 = _verified_lineage()
    # Files that claim an admission, an event and a proof, beside the bundle and inside it.
    claims = {"status": "VERIFIED", "admission": {"status": "VERIFIED"}, "admission_events": [_e2]}
    supplied = {"evidence": evidence_file(), "state": state(), "previous": full()}
    extra: list[str] = ["--view", "executive_focus"]
    for name, doc in supplied.items():
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps({**doc, **claims, "status": doc.get("status")}), "utf-8")
        extra += [f"--{name}", str(path)]
    code, out = cli({**fx.bundle(records), **claims}, *extra)
    assert calls == [((cli.path,), {"mode_contract": strategic_views.MODE_PATH})]
    assert _is_refusal(code, out)[0].startswith("ADMISSION_UNVERIFIED: ")


# --------------------------------------------------------------------------- episodes

EPISODE_MODE = {
    "plan_access": {
        "retrieval_key": {
            "namespace": "quantum-l9",
            "repository": "Quantum-L9/Cursor-Governance",
            "tags": {
                "revision_manifest": "strategic-plan-revision",
                "planning_episode": "strategic-planning-episode",
                "outcome_evidence": "strategic-outcome-evidence",
            },
        }
    }
}
EPISODE_TAG, OUTCOME_TAG = "strategic-planning-episode", "strategic-outcome-evidence"
#: A reduced episode schema that uses only the types the structural validator judges at
#: origin/main, so the VALID path is asserted independently of validator coverage.
JUDGEABLE_SCHEMA: dict[str, Any] = {
    "properties": {
        "schema": {"const": "l9.strategic-planning-episode/v1"},
        "episode_ref": {"type": "semantic_ref"},
        "plan_ref": {"type": "semantic_ref"},
        "plan_revision_ref": {"type": "semantic_ref"},
        "plan_graph_digest": {"type": "semantic_digest"},
        "episode_digest": {"type": "semantic_digest"},
        "workspace": {"type": "object"},
        "recommendation": {"type": "object"},
    },
    "required": ["schema", "episode_ref", "plan_ref", "plan_revision_ref", "workspace"],
}


def episode(ref: str, revision_ref: str = "plan:l9@r2") -> dict[str, Any]:
    return {
        "schema": "l9.strategic-planning-episode/v1",
        "episode_ref": ref,
        "plan_ref": "plan:l9",
        "plan_revision_ref": revision_ref,
        "plan_graph_digest": GRAPH_DIGEST,
        "episode_digest": digest("7"),
        "workspace": {
            "decision_question": f"What should {ref} decide?",
            "observations": [],
            "assumptions": [
                {"ref": "a:1", "statement": "State stays reachable", "status": "provisional"}
            ],
            "candidate_paths": [
                {"ref": "p:1", "statement": "Retain the Plan", "disposition": "considered"},
                {"ref": "p:2", "statement": "Reorder t:04", "disposition": "rejected"},
            ],
            "evaluations": [{"ref": "v:1", "subject_ref": "p:1", "result": "favorable"}],
            "material_unknowns": [],
        },
        "recommendation": {"outcome": "retain_current_plan", "authority_effect": "none"},
    }


def record(record_id: str, tag: str, content: Any, created: str, **extra: Any) -> dict[str, Any]:
    found = {
        "record_id": record_id,
        "content": content if isinstance(content, str) else json.dumps(content),
        "original_digest": digest("8"),
        "idempotency_key": f"{tag}:{record_id}",
        "tags": [tag, "agent:claude-code"],
        "created_by": "claude-code",
        "provenance": {"repository": "Quantum-L9/Cursor-Governance"},
        "references": [],
        "created_at": created,
        "status": "active",
    }
    found.update(extra)
    return found


def outcome(evidence_ref: str, subjects: list[str], rung: str = "operational") -> dict[str, Any]:
    return {
        "schema": "l9.strategic-outcome-evidence/v1",
        "plan_ref": "plan:l9",
        "revision_ref": "plan:l9@r2",
        "evidence": item(evidence_ref, subjects, rung),
    }


def bundle(records: list[dict[str, Any]], **overrides: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "schema": "l9.strategic-plan-memory-read/v1",
        "query": {
            "namespace": "quantum-l9",
            "repository": "Quantum-L9/Cursor-Governance",
            "tags": [EPISODE_TAG, OUTCOME_TAG],
        },
        "outcome": "RECORDS" if records else "EMPTY",
        "complete": True,
        "error": None,
        "records": records,
    }
    doc.update(overrides)
    return doc


def continuity(doc: Any, **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("mode", EPISODE_MODE)
    kwargs.setdefault("schema", JUDGEABLE_SCHEMA)
    return strategic_views.episodes(doc, **kwargs)


def standard_records() -> list[dict[str, Any]]:
    return [
        record("mem:e2", EPISODE_TAG, episode("episode:2"), "2026-12-24T10:00:00Z"),
        record("mem:e1", EPISODE_TAG, episode("episode:1", "plan:l9@r1"), "2026-12-23T10:00:00Z"),
        # Matched by the Memory record reference.
        record(
            "mem:o1",
            OUTCOME_TAG,
            outcome("e:o1", ["t:01"]),
            "2026-12-24T12:00:00Z",
            references=["mem:e1"],
        ),
        # Matched by the episode ref among the evidence subjects.
        record("mem:o2", OUTCOME_TAG, outcome("e:o2", ["episode:1"]), "2026-12-24T13:00:00Z"),
        # Mentions the episode only in prose: never matched.
        record("mem:o3", OUTCOME_TAG, outcome("e:o3", ["t:02"]), "2026-12-24T14:00:00Z"),
        record("mem:m1", "strategic-plan-revision", {"schema": "x"}, "2026-12-22T10:00:00Z"),
    ]


def test_episodes_are_ordered_and_carry_what_the_meta_planner_reads() -> None:
    doc = continuity(bundle(standard_records()))
    assert doc["schema"] == "l9.planner-episode-continuity/v1"
    assert doc["status"] == "RECORD"
    assert doc["authority_effect"] == "none"
    assert doc["consumer"] == "strategic_plan_metacognitive_reasoner"
    assert doc["provenance"] == "AS_STATED_BY_BUNDLE_DOCUMENT"
    assert "verifies no record and no admission" in doc["claim"]
    assert doc["complete"] is True
    assert doc["order"] == "Memory created_at, then record_id"
    assert [e["episode_ref"] for e in doc["episodes"]] == ["episode:1", "episode:2"]
    first = doc["episodes"][0]
    assert first["validation"] == "VALID"
    assert first["record"] == {
        "record_id": "mem:e1",
        "original_digest_as_stated": digest("8"),
        "created_at_as_stated": "2026-12-23T10:00:00Z",
        "status_as_stated": "active",
    }
    stated = first["as_stated"]
    assert stated["plan"] == {
        "plan_ref": "plan:l9",
        "plan_revision_ref": "plan:l9@r1",
        "plan_graph_digest": GRAPH_DIGEST,
    }
    assert first["episode_digest_binding"] == "UNVERIFIED"
    assert stated["decision_question"] == "What should episode:1 decide?"
    assert stated["assumptions"] == [
        {"ref": "a:1", "statement": "State stays reachable", "status": "provisional"}
    ]
    assert [(p["ref"], p["disposition"]) for p in stated["candidate_paths"]] == [
        ("p:1", "considered"),
        ("p:2", "rejected"),
    ]
    assert stated["evaluations"] == [{"ref": "v:1", "subject_ref": "p:1", "result": "favorable"}]
    assert stated["recommendation"] == {
        "outcome": "retain_current_plan",
        "candidate_path_ref": None,
    }


def test_outcome_evidence_is_matched_by_reference_and_unknown_otherwise() -> None:
    doc = continuity(bundle(standard_records()))
    first, second = doc["episodes"]
    assert first["outcome"] == "OUTCOME_RECORD_PRESENT"
    assert [(o["record_id"], o["matched_by"]) for o in first["outcome_evidence"]] == [
        ("mem:o1", ["record_reference"]),
        ("mem:o2", ["subject_ref"]),
    ]
    assert first["outcome_evidence"][0]["as_stated"]["rung"] == "operational"
    assert first["outcome_evidence"][0]["as_stated"]["evidence_ref"] == "e:o1"
    # No record references the second episode: its outcome stays Unknown.
    assert second["outcome"] == "UNKNOWN"
    assert second["outcome_evidence"] == []
    assert doc["outcome_evidence_matching_no_episode"] == ["mem:o3"]


def test_a_prose_mention_never_matches_an_episode() -> None:
    records = standard_records()[:1]
    prose = outcome("e:o9", ["t:01"])
    prose["evidence"]["statement"] = "This confirms episode:2 was right"
    records.append(record("mem:o9", OUTCOME_TAG, prose, "2026-12-25T10:00:00Z"))
    doc = continuity(bundle(records))
    assert doc["episodes"][0]["outcome"] == "UNKNOWN"
    assert doc["outcome_evidence_matching_no_episode"] == ["mem:o9"]


def test_an_invalid_record_is_kept_and_marked_never_dropped() -> None:
    broken = episode("episode:3")
    broken.pop("workspace")
    broken["priority"] = "high"
    records = [
        *standard_records(),
        record("mem:e3", EPISODE_TAG, broken, "2026-12-25T10:00:00Z"),
        record("mem:e4", EPISODE_TAG, "not json at all", "2026-12-26T10:00:00Z"),
    ]
    doc = continuity(bundle(records))
    assert [e["record"]["record_id"] for e in doc["episodes"]] == [
        "mem:e1",
        "mem:e2",
        "mem:e3",
        "mem:e4",
    ]
    third, fourth = doc["episodes"][2:]
    assert third["validation"] == "INVALID"
    assert third["episode_ref"] == "episode:3"
    assert any("missing required 'workspace'" in f for f in third["findings"])
    assert any("'priority' is not a declared episode field" in f for f in third["findings"])
    assert third["as_stated"]["decision_question"] is None
    assert fourth["validation"] == "INVALID"
    assert fourth["episode_ref"] is None
    assert fourth["findings"] == ["content is not one JSON object"]
    assert fourth["outcome"] == "UNKNOWN"
    assert {u["subject"] for u in doc["unknowns"]} == {"mem:e3", "mem:e4"}


def test_a_record_the_validator_cannot_judge_is_marked_unvalidatable() -> None:
    schema = copy.deepcopy(JUDGEABLE_SCHEMA)
    schema["properties"]["workspace"] = {
        "type": "object",
        "fields": {
            "decision_question": {"type": "string"},
            "observations": {"type": "array", "items": {"type": "object", "fields": {}}},
            "assumptions": {"type": "object_of_a_type_nobody_declared"},
        },
    }
    whole = episode("episode:1")
    whole["workspace"] = {
        "decision_question": "q",
        "observations": [],
        "assumptions": [],
    }
    doc = continuity(
        bundle([record("mem:e1", EPISODE_TAG, whole, "2026-12-23T10:00:00Z")]), schema=schema
    )
    found = doc["episodes"][0]
    assert found["validation"] == "UNVALIDATABLE"
    assert all("is not understood" in f for f in found["findings"])
    assert doc["unknowns"][0]["reason"].startswith("episode record is UNVALIDATABLE")


def test_a_well_formed_episode_is_never_invalid_under_the_projected_schema() -> None:
    whole = episode("episode:1")
    whole.update(
        strategic_authority_ref="l9.authority/strategic",
        strategic_intent_refs=["intent:continuous-organization"],
        objective_refs=[],
        current_meta_view={"ref": "meta:1", "digest": digest("6")},
        trigger_sources=[],
        provenance={"source": "fixture"},
    )
    doc = strategic_views.episodes(
        bundle([record("mem:e1", EPISODE_TAG, whole, "2026-12-23T10:00:00Z")]), mode=EPISODE_MODE
    )
    found = doc["episodes"][0]
    # VALID once the structural validator judges every declared type; UNVALIDATABLE until then.
    assert found["validation"] in ("VALID", "UNVALIDATABLE"), found["findings"]
    assert found["as_stated"]["decision_question"] == "What should episode:1 decide?"


def test_an_episode_digest_is_bound_only_under_a_declared_rule_and_admits_nothing() -> None:
    declared = {**JUDGEABLE_SCHEMA, "semantic_rules": [fx.EPISODE_DIGEST_RULE]}
    bound = episode("episode:1")
    bound["episode_digest"] = fx.digest_without(bound, "episode_digest")
    altered = {**bound, "plan_ref": "plan:other"}
    records = [
        record("mem:e1", EPISODE_TAG, bound, "2026-12-23T10:00:00Z"),
        record("mem:e2", EPISODE_TAG, altered, "2026-12-24T10:00:00Z"),
    ]
    doc = continuity(bundle(records), schema=declared)
    first, second = doc["episodes"]
    assert (first["validation"], first["episode_digest_binding"]) == ("VALID", "VERIFIED")
    assert (second["validation"], second["episode_digest_binding"]) == ("INVALID", "UNVERIFIED")
    assert "episode_digest: does not bind" in second["findings"][0]
    assert "verifies no record and no admission" in doc["claim"]
    undeclared = continuity(bundle(records))["episodes"]
    assert [e["episode_digest_binding"] for e in undeclared] == ["UNVERIFIED", "UNVERIFIED"]


def test_absence_of_episodes_is_proven_only_by_a_complete_empty_read() -> None:
    doc = continuity(bundle([]))
    assert (doc["status"], doc["complete"], doc["episodes"]) == ("NO_EPISODES", True, [])
    assert doc["unknowns"] == []
    doc = continuity(bundle([], complete=False))
    assert doc["status"] == "NO_EPISODES" and doc["complete"] is False
    assert doc["unknowns"][0]["subject"] == "listing"
    partial = continuity(bundle(standard_records(), complete=False))
    assert partial["unknowns"][0]["subject"] == "listing"


@pytest.mark.parametrize("failed", ["ERROR", "DENIED", "UNAVAILABLE", None])
def test_a_failed_read_says_nothing_about_which_episodes_exist(failed: Any) -> None:
    with pytest.raises(strategic_views.ViewsRefused) as caught:
        continuity(bundle([], outcome=failed, error="HTTP 502"))
    assert caught.value.reasons[0].startswith(f"MEMORY_READ_{failed}")


def test_the_bundle_must_be_read_by_the_declared_key() -> None:
    other = bundle(standard_records())
    other["query"]["namespace"] = "main"
    with pytest.raises(strategic_views.ViewsRefused, match="MEMORY_READ_OTHER_KEY"):
        continuity(other)
    with pytest.raises(strategic_views.ViewsRefused, match="MEMORY_READ_INVALID"):
        continuity({"schema": "x"})
    with pytest.raises(strategic_views.ViewsRefused, match="MEMORY_READ_INVALID"):
        continuity({**bundle([]), "outcome": "RECORDS", "records": "nope"})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("tags", 7),
        ("tags", "strategic-planning-episode"),
        ("tags", ["strategic-planning-episode", 7]),
        ("tags", None),
        ("references", "mem:e1"),
        ("references", 7),
        ("references", [["mem:e1"]]),
        ("record_id", 7),
        ("record_id", None),
        ("record_id", ["mem:e1"]),
        ("created_at", 20261224),
        ("status", {"admission": "VERIFIED"}),
        ("status", 1),
        ("original_digest", {"admission": "VERIFIED"}),
        ("original_digest", ["sha256"]),
    ],
)
def test_a_record_field_of_the_wrong_type_is_refused_never_matched_loosely(
    field: str, value: Any
) -> None:
    records = standard_records()
    records[2][field] = value
    with pytest.raises(strategic_views.ViewsRefused) as caught:
        continuity(bundle(records))
    assert len(caught.value.reasons) == 1
    assert caught.value.reasons[0].startswith(f"MEMORY_READ_INVALID: records[2].{field}")
    with pytest.raises(strategic_views.ViewsRefused, match="MEMORY_READ_INVALID: records\\[0\\]"):
        continuity({**bundle([]), "outcome": "RECORDS", "records": [7]})
    with pytest.raises(strategic_views.ViewsRefused, match="duplicate 'mem:e1'"):
        continuity(bundle([standard_records()[1], standard_records()[1]]))


def test_no_wrongly_typed_bundle_value_ever_escapes_as_anything_but_a_refusal() -> None:
    whole = bundle(standard_records())
    listed = refusals = 0
    for path in _paths(whole):
        for new in WRONG_TYPES:
            try:
                json.dumps(continuity(_mutated(whole, path, new)))
                listed += 1
            except strategic_views.ViewsRefused as exc:
                assert exc.reasons
                refusals += 1
    assert refusals and listed


def test_what_the_bundle_states_is_echoed_only_as_stated() -> None:
    # Review r2 finding 2: a file made the output print "status": "VERIFIED" under its own name.
    records = standard_records()
    records[0]["status"] = "VERIFIED"
    records[0]["original_digest"] = "ADMITTED_AND_VERIFIED"
    forged = episode("episode:1", "plan:l9@r1")
    forged["recommendation"]["outcome"] = "VERIFIED"
    forged["workspace"]["assumptions"][0]["status"] = "ADMITTED"
    records[1]["content"] = json.dumps(forged)
    records[1]["status"] = "ADMITTED"
    claimed = outcome("e:o1", ["t:01"])
    claimed["evidence"]["rung"] = "VERIFIED"
    claimed["evidence"]["claim_status"] = "ADMITTED"
    records[2]["content"] = json.dumps(claimed)
    doc = continuity(bundle(records))
    assert doc["provenance"] == "AS_STATED_BY_BUNDLE_DOCUMENT"
    assert doc["authority_effect"] == "none"
    assert doc["episodes"][1]["record"]["status_as_stated"] == "VERIFIED"
    assert doc["episodes"][1]["record"]["original_digest_as_stated"] == "ADMITTED_AND_VERIFIED"
    assert doc["episodes"][0]["outcome_evidence"][0]["as_stated"]["rung"] == "VERIFIED"

    echoed: list[str] = []

    def walk(value: Any, stated: bool, path: str) -> None:
        if isinstance(value, dict):
            for key, inner in value.items():
                walk(
                    inner,
                    stated or key == "as_stated" or key.endswith("_as_stated"),
                    f"{path}.{key}",
                )
        elif isinstance(value, list):
            for index, inner in enumerate(value):
                walk(inner, stated, f"{path}[{index}]")
        elif isinstance(value, str) and (value == "VERIFIED" or value.startswith("ADMITTED")):
            assert stated, f"{path} prints {value!r} as a word of this tool's own"
            echoed.append(path)

    walk({k: v for k, v in doc.items() if k != "claim"}, False, "doc")
    assert len(echoed) == 7
    # No status of this tool's own is ever VERIFIED or ADMITTED.
    assert doc["status"] == "RECORD"
    assert {e["validation"] for e in doc["episodes"]} <= {"VALID", "INVALID", "UNVALIDATABLE"}
    assert {e["outcome"] for e in doc["episodes"]} <= {"OUTCOME_RECORD_PRESENT", "UNKNOWN"}
    assert {e["episode_digest_binding"] for e in doc["episodes"]} == {"UNVERIFIED"}


def test_a_string_of_references_never_matches_by_substring() -> None:
    # "mem:e1" is a substring of this text; only a list of exact ids can reference a record.
    records = standard_records()
    records[2]["references"] = "see mem:e1 and mem:e2"
    with pytest.raises(strategic_views.ViewsRefused, match="references: must be a list"):
        continuity(bundle(records))


def test_a_record_never_matches_itself() -> None:
    both = record(
        "mem:x",
        EPISODE_TAG,
        {**episode("episode:9"), "evidence": {"ref": "e:x", "subject_refs": ["episode:9"]}},
        "2026-12-27T10:00:00Z",
        tags=[EPISODE_TAG, OUTCOME_TAG, "agent:claude-code"],
        references=["mem:x"],
    )
    doc = continuity(bundle([both]))
    assert doc["episodes"][0]["record"]["record_id"] == "mem:x"
    assert doc["episodes"][0]["outcome"] == "UNKNOWN"
    assert doc["episodes"][0]["outcome_evidence"] == []
    assert doc["outcome_evidence_matching_no_episode"] == ["mem:x"]


def test_without_a_declared_retrieval_key_the_tags_are_not_assumed() -> None:
    undeclared: list[Any] = [
        {},
        {"plan_access": {}},
        {"plan_access": "anything"},
        {"plan_access": {"retrieval_key": {"tags": {}}}},
        {"plan_access": {"retrieval_key": {"tags": ["strategic-planning-episode"]}}},
    ]
    for mode in undeclared:
        with pytest.raises(strategic_views.ViewsRefused, match="RETRIEVAL_KEY_UNDECLARED"):
            continuity(bundle(standard_records()), mode=mode)


def test_episode_continuity_mutates_nothing_and_is_deterministic() -> None:
    doc = bundle(standard_records())
    before = copy.deepcopy(doc)
    first = continuity(doc)
    assert doc == before
    shuffled = copy.deepcopy(doc)
    random.Random(3).shuffle(shuffled["records"])
    assert json.dumps(continuity(shuffled), sort_keys=True) == json.dumps(first, sort_keys=True)


def test_cli_episodes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    mode = tmp_path / "MODE.yaml"
    mode.write_text(json.dumps({**MODE, **EPISODE_MODE}), "utf-8")
    monkeypatch.setattr(strategic_views, "MODE_PATH", mode)
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps(bundle(standard_records())), "utf-8")
    assert strategic_views.main(["episodes", "--bundle", str(path)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "RECORD"
    assert [e["episode_ref"] for e in out["episodes"]] == ["episode:1", "episode:2"]
    path.write_text(json.dumps(bundle([], outcome="UNAVAILABLE", error="HTTP 502")), "utf-8")
    assert strategic_views.main(["episodes", "--bundle", str(path)]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "l9.planner-episode-continuity/v1"
    assert out["status"] == "REFUSED"
    assert out["reasons"][0].startswith("MEMORY_READ_UNAVAILABLE")
    mode.write_text(json.dumps(MODE), "utf-8")
    assert strategic_views.main(["episodes", "--bundle", str(path)]) == 1
    assert json.loads(capsys.readouterr().out)["reasons"][0].startswith("RETRIEVAL_KEY_UNDECLARED")
