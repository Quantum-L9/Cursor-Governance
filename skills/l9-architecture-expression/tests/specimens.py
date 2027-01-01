"""Disposable packs for the qualification tests: a node, a dependency, a workflow, a concept
and a change to an existing product. None describes a real or planned L9 product.

Each pack is complete: a donor in which the user decides every value, claims that trace
every value to that donor, and digests bound by the skill's own ``rebind``.

Run it to write one to disk, as a worked example or for a consumer's own tests:

  specimens.py {node,dependency,dependency-with-behavior,workflow,concept} DIRECTORY AUTHORITY_ROOT [AUTHORITY_REVISION]

Name the revision the selected compiler pins; without one, the checkout's HEAD is bound.
"""

from __future__ import annotations

import copy
import functools
import hashlib
import json
import re
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import expression_fidelity as fidelity  # noqa: E402
from validate_expression import leaf_pointers, load_yaml, pointer_get  # noqa: E402

NODE = SKILL / "tests" / "fixtures" / "node"
LENDING = SKILL / "tests" / "fixtures" / "lending"
OUTBOX = SKILL / "references" / "contract-examples" / "outbox-record.yaml"
SOURCE = "product"
Edit = Callable[[dict[str, Any]], None]


@functools.cache
def fixture() -> dict[str, Any]:
    paths = sorted(p for p in NODE.rglob("*.yaml"))
    return {p.relative_to(NODE).as_posix(): load_yaml(p) for p in paths}


def documents() -> dict[str, Any]:
    return copy.deepcopy(fixture())


def as_dependency(files: dict[str, Any]) -> dict[str, Any]:
    """The same tally, consumed by local composition instead of through Gate."""
    topology, repository = files["product-topology.yaml"], files["repository-spec.yaml"]
    topology["product"].update(
        kind="dependency", archetype_ref="l9.dependency-archetype/semantic-subsystem@1"
    )
    for dimension in ("runtime", "constellation"):
        del topology["identity"]["dimensions"][dimension]
    topology["consumption"].update(model="local_composition", public_entry_modes=["python_api"])
    topology["deployment"]["model"] = "consumer_bound_artifact"
    topology["architecture"]["required_pattern_refs"] = [
        "l9.pattern/dependency-package@1",
        "l9.pattern/reference-model-conformance@1",
        "l9.pattern/incremental-semantic-recompilation@1",
    ]
    action = topology["interfaces"]["actions"][0]
    topology["interfaces"] = {
        "actions": [],
        "public_programmatic_surfaces": [
            {k: action[k] for k in ("id", "capability_ref", "contract_ref")}
        ],
    }
    topology["interfaces"]["public_programmatic_surfaces"][0]["id"] = "tally"
    topology["adapters"] = {"inbound": [], "outbound": []}
    topology["communication"]["constellation_boundary_required"] = False
    topology["technology"] = {"language_constraints": ["python"]}
    topology["build"] = {"target_binding_refs": ["l9.binding/python-dependency-package@1"]}
    topology["conformance"]["required_classes"] = ["core"]
    del topology["conformance"]["harness_surface_ref"]
    repository["packaging"]["runtime_dependencies"] = []
    del repository["packaging"]["node_distribution"]
    structure = repository["repository_structure"]
    del structure["conformance_driver"], structure["conformance_harness_roots"]
    surfaces = repository["source_surfaces"]["authoritative"]
    surfaces["conformance"] = [
        s for s in surfaces["conformance"] if "harness" not in s["semantic_role"]
    ]
    del files["conformance/harness-surface.yaml"]
    cases = files["conformance/fixture-cases.yaml"]
    del cases["interface_surface"]
    cases["local_call_surfaces"] = {"tally": "disposable_tally.api:tally"}
    for case in cases["fixture_cases"]:
        case["when"]["steps"][0]["operation"] = "tally"
    return files


def with_behavior(files: dict[str, Any]) -> dict[str, Any]:
    """The dependency again, as one whose operations are generated from behavior contracts.

    It records a loan in a store its consumer supplies. Functions of its own suite prove its laws,
    because a declarative case has no way to supply a port.
    """
    files = json.loads(
        re.sub("tally(-node)?", "lending", json.dumps(files).replace("Tally", "Lending"))
    )
    for name in [n for n in files if n.startswith("contracts/")]:
        del files[name]
    added = {p.relative_to(LENDING).as_posix(): load_yaml(p) for p in LENDING.rglob("*.yaml")}
    text = OUTBOX.read_text(encoding="utf-8")
    for example, own in {
        "example.contract/record-loan@1": "urn:disposable:lending:RecordLoan:1.0",
        "example.port/loans": "urn:disposable:lending:port:LoanStore:1.0",
        "example.behavior/": "disposable.lending.behavior/",
        "example/library.md": "disposable.lending/source",
        "example/library": "disposable.lending",
    }.items():
        text = text.replace(example, own)
    added["behavior/record-loan.yaml"] = yaml.safe_load(text)
    files.update(added)
    record, back, store = (
        f"urn:disposable:lending:{name}:1.0" for name in ("RecordLoan", "ReadBackLoan", "LoanStore")
    )
    capability = "disposable.lending.capability/loan-records"
    topology, repository = files["product-topology.yaml"], files["repository-spec.yaml"]
    topology["identity"]["semantic_scope"] = "loan_records"
    topology["purpose"] = {
        "statement": "Record a loan once within the limit, with the notice about it.",
        "capability_refs": [capability],
    }
    topology["boundary"].update(owns=["loan_records"], does_not_own=["members", "sending_notices"])
    topology["requirements"]["hard_constraints"] = [
        "A record and its notice are written in one commit or not at all."
    ]
    topology["capabilities"]["provides"] = [
        {"capability_ref": capability, "contract_refs": [record, back]}
    ]
    topology["consumption"]["invocation_contract_refs"] = [record, back]
    topology["contracts"].update(public=[record, back], required=[store])
    topology["contracts"]["behavior"] = [
        {"ref": document["contract"]["ref"], "digest": "sha256:0"}
        for name, document in files.items()
        if name.startswith("behavior/")
    ]
    topology["architecture"]["required_pattern_refs"] = ["l9.pattern/dependency-package@1"]
    topology["interfaces"]["public_programmatic_surfaces"] = [
        {
            "id": name.replace("-", "_"),
            "capability_ref": capability,
            "contract_ref": contract,
            "behavior_contract_ref": f"disposable.lending.behavior/{name}@1",
        }
        for name, contract in (("record-loan", record), ("read-back-loan", back))
    ]
    topology["ports"] = {
        "inbound": [
            {
                "port_ref": "urn:disposable:lending:port:Lending:1.0",
                "capability_ref": capability,
                "contract_refs": [record, back],
            }
        ],
        "outbound": [
            {
                "port_ref": "urn:disposable:lending:port:LoanStore:1.0",
                "contract_refs": [store],
            }
        ],
    }
    # Only an interface action may be named under consequential_operations, and there is none.
    topology["effects"]["effect_classes"] = ["store_read", "store_commit"]
    topology["build"] = {"target_binding_refs": ["l9.binding/python-dependency-package@2"]}
    surfaces = repository["source_surfaces"]["authoritative"]
    surfaces["domain"] = [e for e in surfaces["domain"] if "contracts/" not in e["path"]]
    for path, document in added.items():
        if path.startswith(("contracts/", "behavior/")):
            surfaces["domain"].append(
                {
                    "path": path,
                    "semantic_role": path.partition("/")[0],
                    "coordinate": document.get("id") or document["contract"]["ref"],
                }
            )
    repository["repository_structure"].update(
        semantic_roots=["contracts/", "behavior/"],
        conformance_harness_roots=["proof"],
        conformance_witnesses="witnesses:WITNESSES",
    )
    laws = added["conformance/invariants.yaml"]
    cases = files["conformance/fixture-cases.yaml"]
    del cases["local_call_surfaces"]
    source = {**cases["law_index"][0]["source"], "digest": "sha256:0"}
    cases["law_index"] = [
        {
            "law_ref": law["id"],
            "law_kind": "product_invariant",
            "statement": law["statement"],
            "verification_class": law["verification_class"],
            "source": source,
        }
        for law in laws["invariants"]
    ]
    cases["fixture_cases"] = []
    named = ("loan.over_the_limit", "loan.recorded_once", "loan.undecided_then_read_back")
    cases["witnesses"] = [
        {"id": name, "cites": [law["id"]]}
        for name, law in zip(named, laws["invariants"], strict=True)
    ]
    workflow = files["workflow-spec.yaml"]
    text = json.dumps(workflow)
    for old, new in {
        "LendingRequest": "RecordLoan",
        "LendingResult": "RecordLoan",
        "check_every_entry_is_a_whole_number": "check_the_limit",
        "sum_admitted_entries": "commit_the_loan_and_its_notice",
        "store_entries": "send_a_notice",
        "check_entries": "check_limit",
        "sum_entries": "record_loan",
        "admitted_entries": "admitted_loan",
        "entry_not_a_whole_number": "limit_reached",
        "lending_result": "loan_record",
        "summed": "recorded",
        "lending-sum": "record-loan",
    }.items():
        text = text.replace(old, new)
    workflow = files["workflow-spec.yaml"] = json.loads(text)
    workflow["workflow"]["id"] = "disposable.lending.workflow/record"
    workflow["purpose"]["statement"] = "Check the limit, then record the loan and its notice."
    workflow["preconditions"] = ["the consumer supplies the loan store"]
    workflow["failure_semantics"]["outcomes"] = {
        "recorded": {"when": "the loan and its notice were written, now or before"},
        "rejected": {"when": "one more loan would be over the limit"},
    }
    workflow["recovery"]["rule"] = "An undecided commit is settled by read_back_loan."
    workflow["validation"]["acceptance"] = [law["id"] for law in laws["invariants"]]
    return files


class Specimen:
    """One pack under construction. Edits run before the capture record is written."""

    def __init__(self, base: Path, revision: str, ledgers: Path | None = None) -> None:
        self.base, self.pack = base, base / "pack"
        self.revision, self.ledgers = revision, ledgers
        self.files: dict[str, Any] = {}
        self.code: dict[str, str] = {}
        self.source = SOURCE
        self.capture_extra: dict[str, Any] = {}
        self.unknowns: list[dict[str, Any]] = []
        self.untraced: dict[tuple[str, str], str] = {}

    def edit(self, name: str, change: Edit) -> Specimen:
        change(self.files[name])
        return self

    def write(self, tamper: Edit | None = None) -> Specimen:
        """Write roots, donor and capture, then bind digests. ``tamper`` edits the capture."""
        root = self.pack / self.source
        for name, document in self.files.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            as_json = target.suffix == ".json"
            text = json.dumps(document) if as_json else yaml.safe_dump(document, sort_keys=False)
            target.write_text(text, encoding="utf-8")
        for name, text in self.code.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, encoding="utf-8")
        capture = self.capture()
        if tamper is not None:
            tamper(capture)
        self.save(capture)
        fidelity.rebind(self.pack)
        return self

    def save(self, capture: dict[str, Any]) -> None:
        text = yaml.safe_dump(capture, sort_keys=False)
        (self.pack / "capture.yaml").write_text(text, encoding="utf-8")

    def load(self) -> dict[str, Any]:
        return load_yaml(self.pack / "capture.yaml")

    @property
    def donor(self) -> Path:
        return self.base / "original-donor.jsonl"

    def capture(self) -> dict[str, Any]:
        """One user decision per top-level section, each tracing every value it holds."""
        rows, claims, coverage, artifacts = [], [], [], []
        for name, document in self.files.items():
            path = f"{self.source}/{name}" if self.source else name
            excluded = [
                {"pointer": p, "reason": self.reason(name, p, pointer_get(document, p))}
                for p in leaf_pointers(document)
                if self.reason(name, p, pointer_get(document, p))
            ]
            artifacts.append(
                {
                    "path": path,
                    "sha256": "0" * 64,
                    "authority_class": "candidate",
                    "non_semantic_pointers": excluded,
                }
            )
            skip = {"/schema", *(e["pointer"] for e in excluded)}
            for section in document:
                pointers = [
                    p
                    for p in leaf_pointers(document)
                    if p.split("/")[1] == section and p not in skip
                ]
                if not pointers:
                    continue
                number = len(rows) + 1
                quote = f"I decide {name} {section} exactly as written."
                rows.append({"id": f"m{number}", "role": "user", "content": quote})
                kind = name == "product-topology.yaml" and section == "product"
                claims.append(
                    {
                        "id": f"C{number}",
                        "semantic_key": "product.kind.selection" if kind else f"{name}#{section}",
                        "statement": quote,
                        "disposition": "converged",
                        "material": True,
                        "decision_basis": "user_decision",
                        "evidence": [{"message_id": f"m{number}", "quote": quote}],
                        "semantic_owner": "disposable.tally-node",
                        "expression": [{"path": path, "pointer": p} for p in pointers],
                        "superseded_by": None,
                    }
                )
                if name == "product-topology.yaml" and section == "boundary":
                    claims[-1]["realized_by"] = self.realized_by(document)
                coverage.append(
                    {
                        "message_id": f"m{number}",
                        "assessment": "material",
                        "note": "a decision",
                        "claim_ids": [f"C{number}"],
                    }
                )
        donor = "".join(json.dumps(r) + "\n" for r in rows).encode()
        self.donor.write_bytes(donor)
        (self.pack / "sources").mkdir(parents=True, exist_ok=True)
        (self.pack / "sources/conversation.jsonl").write_bytes(donor)
        ledger = "semantics/product_kinds.yaml"
        authority = fidelity.Authority.read(self.ledgers, self.revision) if self.ledgers else None
        digest = hashlib.sha256(authority.raw[ledger]).hexdigest() if authority else "1" * 64
        return {
            "schema": "l9.arch-expression.capture-local/v1",
            "subject": {"ref": "disposable", "scope": "complete", "semantic_owner": "disposable"},
            "source": {
                "path": "sources/conversation.jsonl",
                "sha256": hashlib.sha256(donor).hexdigest(),
                "completeness": "full_declared",
                "accessibility": "bundled",
                "independent_access_ref": "fixture://original",
            },
            "canonical": {
                "repository": "Quantum-L9/.github",
                "revision": self.revision,
                "resolution": "resolved",
                "receipt_ref": None,
                "sources": [{"ref": ledger, "digest": digest}],
            },
            "message_coverage": coverage,
            "claims": claims,
            "artifacts": artifacts,
            "unknowns": self.unknowns,
            "coverage": {
                "material_claim_ids": [c["id"] for c in claims],
                "reviewed_full_source": True,
                "external_omission_review": "not_run",
            },
            "independent_reconstruction": {"status": "not_run", "comparison_ref": None},
            **self.capture_extra,
        }

    def realized_by(self, topology: dict[str, Any]) -> list[dict[str, Any]]:
        """Every owned capability of these products is carried by every operation they declare."""
        offered = fidelity.public_operations(topology)
        owned = (topology.get("boundary") or {}).get("owns") or []
        return [
            {"what": f"/boundary/owns/{index}", "operations": [o["id"] for o in offered]}
            for index in range(len(owned))
            if offered
        ]

    def reason(self, name: str, pointer: str, value: Any) -> str | None:
        if (name, pointer) in self.untraced:
            return self.untraced[(name, pointer)]
        if isinstance(value, str) and value.startswith("sha256:"):
            return "derived: digest of a pack file"
        if pointer.startswith("/unknowns/"):
            return "unknown: stated open question"
        return None


def node(base: Path, revision: str, ledgers: Path | None = None) -> Specimen:
    made = Specimen(base, revision, ledgers)
    made.files = documents()
    return made


def dependency(base: Path, revision: str, ledgers: Path | None = None) -> Specimen:
    made = Specimen(base, revision, ledgers)
    made.files = as_dependency(documents())
    return made


def dependency_with_behavior(base: Path, revision: str, ledgers: Path | None = None) -> Specimen:
    made = Specimen(base, revision, ledgers)
    made.files = with_behavior(as_dependency(documents()))
    for path in sorted(LENDING.rglob("*.py")):
        made.code[path.relative_to(LENDING).as_posix()] = path.read_text(encoding="utf-8")
    return made


def workflow(base: Path, revision: str, ledgers: Path | None = None) -> Specimen:
    """A governed workflow that belongs to no product: one root, no topology."""
    made = Specimen(base, revision, ledgers)
    made.files = {"workflow-spec.yaml": documents()["workflow-spec.yaml"]}
    return made


def concept(base: Path, revision: str, ledgers: Path | None = None) -> Specimen:
    """A decided idea with no software in it."""
    made = Specimen(base, revision, ledgers)
    made.source = "semantics"
    made.files = {
        "stewardship.yaml": {
            "schema": "disposable.concept/v1",
            "meaning": "A steward answers for what they are trusted with.",
            "constraints": ["Trust is given for a stated purpose and ends with it."],
        }
    }
    return made


def change(base: Path, revision: str, ledgers: Path | None = None) -> tuple[Specimen, Path]:
    """The node again, with one accepted addition to what it already means."""
    baseline = base / "current"
    before = node(base / "before", revision, ledgers).write()
    shutil.copytree(before.pack / SOURCE, baseline)
    made = node(base, revision, ledgers)
    topology = made.files["product-topology.yaml"]
    original = copy.deepcopy(topology)
    topology["requirements"]["hard_constraints"].append("An empty request totals zero.")
    new = "disposable.tally-node/product-topology@2"
    topology["provenance"]["current_revision"] = new
    made.files["repository-spec.yaml"]["product_binding"]["topology"]["revision_ref"] = new
    made.files["repository-spec.yaml"]["provenance"]["current_revision"] = (
        "disposable.tally-node/repository-spec@2"
    )
    for pointer in leaf_pointers(original):
        unchanged = pointer_get(original, pointer) == pointer_get(topology, pointer)
        section = pointer.split("/")[1]
        if unchanged and section not in ("schema", "product", "requirements", "conformance"):
            made.untraced[("product-topology.yaml", pointer)] = "baseline: unchanged"
    return made, baseline


if __name__ == "__main__":
    kind, directory, ledgers_root, *given = sys.argv[1:]
    head = fidelity.git(Path(ledgers_root), "rev-parse", "HEAD") or b""
    commit = given[0] if given else head.decode().strip()
    build = {
        "node": node,
        "dependency": dependency,
        "dependency-with-behavior": dependency_with_behavior,
        "workflow": workflow,
        "concept": concept,
    }[kind]
    written = build(Path(directory), commit, Path(ledgers_root)).write()
    print(json.dumps({"pack": str(written.pack), "reference_donor": str(written.donor)}))
