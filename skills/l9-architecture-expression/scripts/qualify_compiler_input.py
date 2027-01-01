#!/usr/bin/env python3
"""Qualify a candidate expression pack as Semantic Compiler input.

  qualify PACK        judge the pack; exit 0 qualified, 2 repair here, 3 blocked on an owner
  requirements        print what the selected compiler and its pinned Foundation ask for;
                      with --kind also every field it refuses to do without
  check-contract FILE the compiler's verdict on one behavior or structural contract
  rebind PACK         recompute the digests the pack derives from its own files

The capture validator proves fidelity to the donor. It does not read meaning, so a
ProductTopology holding two keys passes it. This stage asks the selected compiler, on a
disposable copy, and names the owner of every failure. It writes nothing into the pack or
into the skill, issues no receipt, and never reports one state as proof of another.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True  # consumers identify the installed skill by its files
sys.path.insert(0, str(Path(__file__).resolve().parent))

import expression_fidelity as fidelity  # noqa: E402
import law_chain  # noqa: E402
import yaml  # noqa: E402
from birth_questions import open_questions  # noqa: E402
from evidence_groups import SHOWN, TestData, grouped  # noqa: E402
from executable_closure import Closure  # noqa: E402
from expression_fidelity import (  # noqa: E402
    NATIVE,
    REPOSITORY,
    SEMANTIC,
    TOPOLOGY,
    WORKFLOW,
    Authority,
    Finding,
    Pack,
    Review,
    Source,
    entries,
    git,
    table,
)
from validate_expression import audit, external_evidence_path  # noqa: E402

REPORT = "l9.arch-expression.compiler-qualification-local/v1"
SKILL = Path(__file__).resolve().parents[1]
BRIDGE = SKILL / "scripts" / "native_compiler_bridge.py"
ASKS = SKILL / "scripts" / "native_requirements.py"
DONOR, AUTHORITY = "donor_fidelity", "canonical_authority"
# Verdicts asked for beside the build: a refusal there stops no later check.
ASIDE = {
    "behavior_contracts",
    "behavior_contract",
    "structural_contract",
    "port_realization",
}
COMPILER = "Quantum-L9/l9-semantic-compiler-engine"
STANDS_FOR_THE_COMPILER = re.compile(rf"(^|[/:]){re.escape(COMPILER)}(\.git)?/?$", re.I)
FOUNDATION = "Quantum-L9/.github"
INSTALL_METADATA = re.compile(r"(\?\?|!!) src/[^/]+\.egg-info/$")
# Where a failed native gate is repaired. The compiler decides the gate; this only routes it.
GATE_SITE = {
    "product_topology_schema_valid": (TOPOLOGY, "/"),
    "product_topology_exact_binding_current": (REPOSITORY, "/product_binding"),
    "self_host_current_root_revisions_resolved": (TOPOLOGY, "/provenance/current_revision"),
    "product_kind_resolved": (TOPOLOGY, "/product/kind"),
    "product_archetype_resolved": (TOPOLOGY, "/product/archetype_ref"),
    "dependency_identity_dimensions_resolved": (TOPOLOGY, "/identity/dimensions"),
    "governance_profile_separate_from_identity": (TOPOLOGY, "/identity/dimensions"),
    "identity_resolution_contract_resolved": (TOPOLOGY, "/identity/resolution"),
    "identity_topology_resolved": (TOPOLOGY, "/identity"),
    "hard_requirements_resolved": (TOPOLOGY, "/requirements/hard_constraints"),
    "capability_closure_resolved": (TOPOLOGY, "/capabilities"),
    "architecture_obligations_resolved": (TOPOLOGY, "/architecture/required_pattern_refs"),
    "required_ports_resolved": (TOPOLOGY, "/ports"),
    "required_adapters_resolved": (TOPOLOGY, "/adapters"),
    "product_relationships_resolved": (TOPOLOGY, "/relationships/products"),
    "provider_bindings_admissible": (TOPOLOGY, "/providers"),
    "admission_requirements_resolved": (TOPOLOGY, "/admission"),
    "admission_authority_resolved": (TOPOLOGY, "/admission"),
    "conformance_requirements_resolved": (TOPOLOGY, "/conformance/required_classes"),
    "authority_boundaries_valid": (TOPOLOGY, "/boundary"),
    "state_boundary_resolved": (TOPOLOGY, "/state"),
    "repository_source_surfaces_resolved": (REPOSITORY, "/source_surfaces"),
    "repository_ledger_paths_resolved": (REPOSITORY, "/repository_structure"),
    "repository_structure_realized": (REPOSITORY, "/repository_structure"),
}
# Gates that restate another row: a derived AND, and the unknowns listed one by one.
RESTATED = {"source_product_topology_valid", "unresolved_hard_semantic_gaps_empty"}
# A closure refusal at one of these stages is a summary of the named check's own error.
DETAILED = {
    "implementation": "implementation_lowering",
    "node": "node_build",
    "package": "package_build",
}
# The whole products the skill's own specimens can write: of a kind, and of one whose target
# generates its operations from behavior contracts.
BUILT_HERE = {"node": "node", "dependency": "dependency"}
BUILT_WITH_BEHAVIOR = {"dependency": "dependency-with-behavior"}
CONTRACT_GATES = {
    "capability_closure_resolved",
    "required_ports_resolved",
    "required_adapters_resolved",
}
# Residuals of native workflow lowering that a better specification removes. The others
# (pass bodies, named guards, outcome choice) are code the realization must supply.
WORKFLOW_DEFECTS = {
    "transition_rule": "a transition is prose, not {from, to, guard}",
    "signal_routing": "a declared failure or block signal leads nowhere",
    "input_binding": "a pass consumes a name nothing produces",
    "pass_state_binding": "a pass names no from_state or to_state",
}


class Qualification:
    """Findings and evidence for one pack, and the states they support."""

    def __init__(self) -> None:
        self.findings: list[Finding] = []
        self.pending: list[dict[str, Any]] = []
        self.review = Review()
        self.ran: set[str] = set()
        self.evidence: dict[str, dict[str, Any]] = {}
        self.closure: Closure | None = None
        self.composition: dict[str, Any] | None = None
        self.birth: dict[str, Any] = {"asked": False, "questions": []}
        self.weakened: dict[str, Any] | None = None
        self.blind_review: dict[str, Any] | None = None
        self.bound_files: dict[str, str] = {}

    def add(self, code: str, stage: str, owner: str, detail: str, **more: Any) -> None:
        self.findings.append(Finding(code, (stage,), owner, detail, **more))

    def verified(self, stage: str) -> bool:
        return stage in self.ran and not any(stage in f.stages for f in self.findings)


def tree_digest(root: Path, *, caches: bool = True) -> str:
    """Identify a tree by every file in it. Only the compiler's own bytecode is ever left out."""
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        if caches or "__pycache__" not in path.parts:
            name = path.relative_to(root).as_posix()
            digest.update(f"{name}\0{hashlib.sha256(path.read_bytes()).hexdigest()}\n".encode())
    return "sha256:" + digest.hexdigest()


def bridge(args: argparse.Namespace, copy: Path, *extra: str) -> dict[str, Any]:
    return native(args, BRIDGE, str(copy), *extra)


def native(args: argparse.Namespace, script: Path, *asked: str) -> dict[str, Any]:
    """One process of its own per question: it imports the compiler, this one never does."""
    command = [sys.executable, "-B", str(script), *asked, "--compiler-root", args.compiler_root]
    # Without a revision the checkout is there to judge a receipt, and binds no profile.
    receipt_only = getattr(args, "conformance_receipt", None) and not args.conformance_revision
    for flag in ("authority_root", "target_binding", "conformance_root", "conformance_revision"):
        if getattr(args, flag, None) and not (receipt_only and flag == "conformance_root"):
            command += [f"--{flag.replace('_', '-')}", str(getattr(args, flag))]
    for package in getattr(args, "consumed_package", None) or []:
        command += ["--consumed-package", package]
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    done = subprocess.run(command, capture_output=True, text=True, env=env)
    if done.returncode != 0:
        lines = done.stderr.strip().splitlines()
        raise RuntimeError(f"the native checks did not run: {lines[-1] if lines else 'no output'}")
    facts: dict[str, Any] = json.loads(done.stdout)
    return facts


def line(root: Path, *args: str) -> str | None:
    answer = git(root, *args)
    return answer.decode().strip() if answer is not None else None


def edited_paths(root: Path) -> list[str] | None:
    """Every path under src that is not the commit's own, or None when git cannot tell.

    An editable install leaves setuptools metadata in src/*.egg-info. Python cannot import from
    a folder of that name, so a wholly untracked one is no edit. Git ends its entry with a slash.
    """
    flags = ("--porcelain", "-z", "--no-renames", "--untracked-files=normal", "--ignored")
    answer = git(root, "status", *flags, "--", "src")
    if answer is None:
        return None
    return [
        entry[3:]
        for entry in answer.decode(errors="replace").split("\0")
        if entry and "__pycache__" not in entry and not INSTALL_METADATA.match(entry)
    ]


def select_compiler(args: argparse.Namespace) -> dict[str, Any] | None:
    """Identify the selected compiler exactly, or None when none was supplied."""
    if not args.compiler_root:
        return None
    root = Path(args.compiler_root).resolve()
    args.compiler_root = str(root)
    args.described = facts = bridge(args, root, "--describe")
    if Path(facts["loaded_from"]) != root / "src":
        raise RuntimeError(f"the compiler loaded from {facts['loaded_from']}, not {root}/src")
    checkout = (root / ".git").exists()
    edited = edited_paths(root) if checkout else None
    # A local commit hides an edit from git status, but no branch of the compiler's own
    # repository contains it. A fork added as a second remote does not publish it either.
    published = checkout and bool(
        line(root, "for-each-ref", "--count=1", "--contains", "HEAD", "refs/remotes/origin")
    )
    return {
        "repository": COMPILER,
        "origin_matches": checkout
        and bool(STANDS_FOR_THE_COMPILER.search(line(root, "remote", "get-url", "origin") or "")),
        "revision": line(root, "rev-parse", "HEAD") if checkout else None,
        "published": published,
        "modified": None if edited is None else bool(edited),
        "modified_paths": edited or [],
        "source_digest": facts.get("compiler_source") or tree_digest(root / "src", caches=False),
        "version": facts["compiler_version"],
        "authority_revision": facts["authority_revision"],
    }


def judge_donor(result: Qualification, args: argparse.Namespace) -> None:
    """State 1, from the capture validator exactly as it stands."""
    report = audit(args.pack, args.reference_donor, args.omission_review)
    warnings = {w["code"] for w in report.get("warnings", [])}
    for error in report.get("errors", []):
        result.add(
            error["code"],
            DONOR,
            "expression",
            error["message"],
            artifact="capture.yaml",
            step=7,
            repair="correct the capture record against the donor",
            basis="capture validator",
        )
    if report["status"] != "INVALID" and not report.get("source_reference_matched"):
        result.add(
            "REFERENCE_DONOR_NOT_MATCHED",
            DONOR,
            "operator",
            "no independently held original donor was matched",
            step=1,
            repair="supply the original with --reference-donor",
        )
    for code in sorted(warnings & {"DONOR_INCOMPLETE", "SOURCE_REVIEW"}):
        result.add(
            code,
            DONOR,
            "operator",
            "the donor's coverage is not declared complete and reviewed",
            artifact="capture.yaml",
            step=1,
            repair="obtain the complete original and review it, or keep the gap stated",
        )
    result.blind_review = blind_review(report, args)
    for point in result.blind_review["unresolved"]:
        result.review.add("blind_review_points_unresolved", point)
    result.ran.add(DONOR)
    result.evidence[DONOR] = {
        "capture_status": report["status"],
        "source_sha256": report.get("source_sha256"),
        "source_reference_matched": bool(report.get("source_reference_matched")),
        "omission_inventory_reconciled": bool(
            report.get("independent_omission_inventory_reconciled")
        ),
    }


def blind_review(report: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    """What became of each point of a blind review. None is dropped, and silence is no agreement."""
    points = report.get("blind_review_points") or []
    unresolved = [p for p in points if p["state"] != "reconciled"]
    if not points and "OMISSION_REVIEW_UNVERIFIED" in {w["code"] for w in report["warnings"]}:
        reason = (
            "the pack says that a blind review was completed, and its points were not read here"
        )
        unresolved = [{"state": "unresolved", "reason": reason}]
    return {
        "given": bool(args.omission_review),
        "points": len(points),
        "reconciled": len(points) - len([p for p in unresolved if "message_id" in p]),
        "unresolved": unresolved,
    }


def judge_authority(
    result: Qualification, pack: Pack, args: argparse.Namespace, compiler: dict[str, Any] | None
) -> Authority | None:
    """State 2: the capture's coordinates are real, exact, and what the compiler implements."""

    def fail(code: str, detail: str, repair: str, owner: str = "expression") -> None:
        result.add(
            code,
            AUTHORITY,
            owner,
            detail,
            artifact="capture.yaml",
            pointer="/canonical",
            step=4,
            repair=repair,
            basis="authority",
        )

    if not args.authority_root:
        fail(
            "AUTHORITY_NOT_SUPPLIED",
            f"no {FOUNDATION} checkout was given",
            "pass --authority-root",
            "operator",
        )
        return None
    root = Path(args.authority_root).resolve()
    args.authority_root = str(root)
    canonical = table(pack.capture, "canonical")
    revision = str(canonical.get("revision") or "")
    exact = re.fullmatch(r"[0-9a-f]{40}", revision)
    bound = Authority.read(root, revision) if exact else None
    pinned = compiler["authority_revision"] if compiler else revision
    selected = bound if pinned == revision else Authority.read(root, pinned)
    result.ran.add(AUTHORITY)
    evidence = result.evidence[AUTHORITY] = {
        "repository": FOUNDATION,
        "capture_revision": revision or None,
        "compiler_revision": compiler["authority_revision"] if compiler else None,
        "checkout_head": line(root, "rev-parse", "HEAD"),
    }
    if canonical.get("repository") != FOUNDATION:
        fail(
            "AUTHORITY_REPOSITORY_UNKNOWN",
            f"the capture names {canonical.get('repository')!r}; the authority is {FOUNDATION}",
            f"resolve the closure from {FOUNDATION}",
        )
    if canonical.get("resolution") != "resolved":
        fail("AUTHORITY_UNRESOLVED", "the capture does not resolve its authority", "resolve it")
    if not exact:
        fail(
            "AUTHORITY_REVISION_INEXACT",
            f"{revision or 'nothing'} is not an exact commit",
            "bind a full 40-character commit",
        )
        return selected
    if bound is None:
        fail(
            "AUTHORITY_REVISION_UNAVAILABLE",
            f"{revision} is not a commit with ledgers in this checkout",
            "fetch it into the authority checkout, or correct the capture if it does not exist",
            "operator",
        )
        return selected
    by_artifact = {
        str(d.get("artifact_id")): p for p, d in bound.documents.items() if isinstance(d, dict)
    }
    for source in canonical.get("sources") or []:
        entry = source if isinstance(source, dict) else {"ref": source}
        ref = str(entry.get("ref"))
        path = ref if ref in bound.raw else by_artifact.get(ref)
        if path is None:
            fail("AUTHORITY_SOURCE_UNKNOWN", f"{ref} is no ledger at {revision[:12]}", "cite one")
            continue
        stated = str(entry.get("digest") or entry.get("sha256") or "").removeprefix("sha256:")
        if stated != hashlib.sha256(bound.raw[path]).hexdigest():
            fail(
                "AUTHORITY_SOURCE_MISMATCH",
                f"the stated digest is not that of {path} at {revision[:12]}",
                "hash the ledger's raw bytes at that commit",
            )
    if selected is None:
        fail(
            "AUTHORITY_REVISION_UNAVAILABLE",
            f"the compiler implements {pinned[:12]}, which this checkout lacks",
            "fetch that commit into the authority checkout",
            "operator",
        )
    elif selected is not bound:
        # Any ledger can change what a value means, so only an identical set is the same law.
        names = bound.blobs.keys() | selected.blobs.keys()
        moved = sorted(n for n in names if bound.blobs.get(n) != selected.blobs.get(n))
        evidence["ledgers_identical"] = not moved
        if moved:
            fail(
                "STALE_AUTHORITY_BINDING",
                f"the capture binds {revision[:12]} and the compiler implements {pinned[:12]}; "
                f"{len(moved)} ledgers differ, first {', '.join(moved[:3])}",
                f"re-resolve the closure at {pinned}",
            )
    return selected


def judge_architecture(
    result: Qualification, pack: Pack, args: argparse.Namespace
) -> dict[str, Any]:
    """Consume GAR's decision as GAR wrote it. This skill neither makes nor amends one."""
    if not args.architecture_decision:
        return {"supplied": False}
    path = external_evidence_path(args.pack, args.architecture_decision)
    raw = path.read_bytes()
    decision = yaml.safe_load(raw)
    record: dict[str, Any] = {"supplied": True, "sha256": hashlib.sha256(raw).hexdigest()}

    def fail(code: str, detail: str, owner: str = "architecture", **more: Any) -> None:
        result.add(code, SEMANTIC, owner, detail, step=3, basis="GAR", **more)

    schema = decision.get("schema") if isinstance(decision, dict) else None
    record.update(schema=schema, owner_validation="not_available")
    if schema == "l9.gar.product-architecture-decision/v3":
        script = "l9-global-architect/scripts/validate_product_architecture_decision.py"
        validator = SKILL.parent / script
        if validator.is_file():
            command = [sys.executable, "-B", str(validator), str(path)]
            done = subprocess.run(command, capture_output=True, text=True)
            record["owner_validation"] = "passed" if done.returncode == 0 else "refused"
            # GAR can also check a decision against its brief. This stage never sees the brief.
            record["owner_validation_scope"] = "decision_document_only"
            if done.returncode != 0:
                fail("ARCHITECTURE_DECISION_INVALID", (done.stdout + done.stderr).strip()[-300:])
        accepted = decision.get("status") == "ACCEPTED"
        body = table(decision, "architecture")
        kept = [c for c in pack.claims if c.get("disposition") == "converged"]
        stated = " ".join(" ".join(str(c.get("statement", "")).split()) for c in kept)
        for constraint in body.get("constraints") or []:
            if " ".join(str(constraint).split()) not in stated:
                fail(
                    "ARCHITECTURE_CONSTRAINT_LOST",
                    f"no accepted claim states GAR's constraint: {constraint}",
                    "expression",
                    artifact="capture.yaml",
                    repair="capture the constraint in GAR's words and express it",
                )
        if body.get("topology") == "EXISTING_SYSTEM_CAMPAIGN" and not args.baseline:
            fail(
                "BASELINE_NOT_SUPPLIED",
                "GAR decided a change to an existing system",
                "operator",
                repair="pass that system's current source root with --baseline",
            )
    elif schema == "l9.gar.receipt/v2":
        # Its validator ships only with the GAR package that emitted it.
        accepted = table(decision, "payload", "convergence").get("status") == "CONVERGED"
    else:
        fail("ARCHITECTURE_DECISION_UNRECOGNIZED", f"{schema!r} is not a GAR document")
        return record
    record["states_acceptance"] = accepted
    if not accepted:
        fail("ARCHITECTURE_NOT_ACCEPTED", "GAR has not accepted this architecture")
    return record


def judge_expression(
    result: Qualification, pack: Pack, args: argparse.Namespace, authority: Authority | None
) -> None:
    """State 3: what the compiler would read is what was decided, no more and no less."""
    baseline = None
    if args.baseline:
        root = Path(args.baseline).resolve()
        if root.is_relative_to(args.pack) or args.pack.is_relative_to(root):
            raise ValueError("--baseline must be the existing product's root, outside the pack")
        baseline = Source(root)
    result.findings += fidelity.check_inputs(pack, baseline, result.review)
    result.findings += fidelity.check_decisions(pack, authority, baseline, result.review)
    result.findings += fidelity.check_unknowns(pack, authority, result.review)
    if pack.roots:
        result.findings += fidelity.check_requirements(pack, result.review)
        result.closure = Closure(pack, result.review)
        result.findings += result.closure.trace()
    if baseline:
        result.findings += fidelity.check_baseline(pack, baseline)
    result.ran.add(SEMANTIC)
    result.evidence[SEMANTIC] = {"compiler_visible_files": sorted(pack.visible)}


def judge_native(
    result: Qualification,
    pack: Pack,
    args: argparse.Namespace,
    compiler: dict[str, Any] | None,
    authority: Authority | None,
) -> None:
    """State 4: the selected compiler accepts this input for the target it would build."""

    evidence = result.evidence.setdefault(NATIVE, {})
    result.findings += fidelity.check_behavior(pack, result.review)
    facts = native_facts(result, pack, args, compiler, authority)
    if authority:
        consumed = {p["product_ref"]: set(p["names"]) for p in facts.get("packages") or []}
        awaited = awaited_names(pack, facts.get("checks") or [])
        result.findings += fidelity.check_references(
            pack, authority, result.review, consumed, awaited
        )
    if not facts or authority is None:
        return
    result.ran.add(NATIVE)
    evidence["target_binding"] = args.target_binding
    kept = ("check", "root", "coordinate", "product_ref", "status", "code")
    evidence["checks"] = [{k: row[k] for k in kept if row.get(k)} for row in facts["checks"]]
    result.pending += [
        {"obligation": f"write {entry['coordinate']}", "detail": "declared, not in the pack"}
        for entry in facts["stand_ins"]
    ]
    for block in facts["unread"]:
        result.review.add("blocks_the_compiler_never_reads", block)
    if facts.get("packages") or facts.get("required_capabilities"):
        result.composition = composition(pack, facts, result.review)
    result.bound_files = next(
        (r["bound_files"] for r in facts["checks"] if r.get("bound_files")), {}
    )
    if facts.get("birth"):
        result.birth = open_questions(facts["birth"])
    result.weakened = facts.get("weakened_rules")
    for row in table(result.weakened).get("operations") or []:
        for change in row.get("not_noticed") or []:
            item = {"operation": row["operation"], **change}
            result.review.add("weaker_rules_no_call_notices", item)
    Attribution(result, pack, facts["checks"], args.described["gate_rules"]).run()
    result.findings = said_once(result.findings)
    if result.closure:
        schema = authority.documents.get("semantics/product_topology.schema.yaml")
        result.findings += result.closure.consume(facts, schema)


def awaited_names(pack: Pack, rows: list[dict[str, Any]]) -> set[str]:
    """What the product requires of others, while a package that should state it does not fit."""
    if not any(r["check"] == "consumed_package" and r["status"] == "refused" for r in rows):
        return set()
    required = [
        table(pack.topology, "capabilities").get("requires"),
        table(pack.topology, "relationships").get("products"),
    ]
    return {value for _, value in fidelity.leaves(required) if isinstance(value, str)}


def composition(pack: Pack, facts: dict[str, Any], review: Review) -> dict[str, Any]:
    """What the consumed packages offer, what of it is required, and what is stated twice."""
    packages = facts.get("packages") or []
    offers = [{"product_ref": p["product_ref"], **offer} for p in packages for offer in p["offers"]]
    needs = {
        n.get("capability_ref"): n.get("contract_refs") or []
        for n in entries(table(pack.topology, "capabilities").get("requires"))
    }
    required = [
        {
            **row,
            "contracts": [
                {
                    "contract_ref": ref,
                    "surface": offer["surface"],
                    "product_ref": offer["product_ref"],
                }
                for ref in needs.get(row["capability_ref"], [])
                for offer in offers
                if offer["contract_ref"] == ref and offer["capability_ref"] == row["capability_ref"]
            ],
        }
        for row in facts.get("required_capabilities") or []
    ]
    own = {
        value
        for operation in fidelity.public_operations(pack.topology)
        for key, value in operation.items()
        if key.endswith("_ref") and isinstance(value, str)
    }
    for offer in offers:
        again = sorted({v for k, v in offer.items() if k.endswith("_ref") and v} & own)
        if again:
            item = {
                "product_ref": offer["product_ref"],
                "surface": offer["surface"],
                "again": again,
            }
            review.add("meaning_a_consumed_package_already_offers", item)
    unprovided = [row["capability_ref"] for row in required if row.get("provided_by") is None]
    given = {p["product_ref"] for p in packages}
    for entry in entries(table(pack.topology, "relationships").get("products")):
        if (
            entry.get("relation") == "integrate"
            and unprovided
            and entry["product_ref"] not in given
        ):
            item = {
                "product_ref": entry["product_ref"],
                "relation": "integrate",
                "owner": "foundation",
                "question": "does this relation mean that a package of the product is consumed?",
                "capabilities_without_a_provider": unprovided,
            }
            review.add("relations_the_foundation_leaves_open", item)
    kept = ("product_ref", "manifest_digest", "pin", "offers", "compiled_against")
    return {"required": required, "packages": [{k: p[k] for k in kept} for p in packages]}


def said_once(findings: list[Finding]) -> list[Finding]:
    """A case that runs an unknown operation is the compiler's refusal, where it refuses it."""
    native = [f.detail for f in findings if f.basis == "native"]

    def repeated(finding: Finding) -> bool:
        parts = re.match(r"witness (\S+) runs (.+), which no interface entry", finding.detail)
        if finding.code != "WITNESS_OPERATION_UNKNOWN" or not parts:
            return False
        names = [parts[1], *parts[2].split(", ")]
        return any(all(name in detail for name in names) for detail in native)

    return [f for f in findings if not repeated(f)]


def native_facts(
    result: Qualification,
    pack: Pack,
    args: argparse.Namespace,
    compiler: dict[str, Any] | None,
    authority: Authority | None,
) -> dict[str, Any]:
    """What the selected compiler says about a disposable copy, or nothing when it was not asked."""

    def stop(code: str, detail: str, repair: str) -> None:
        result.add(code, NATIVE, "operator", detail, step=9, repair=repair)

    if compiler is None or authority is None:
        stop(
            "COMPILER_NOT_SUPPLIED" if compiler is None else "AUTHORITY_NOT_SUPPLIED",
            "the native checks did not run",
            "pass --compiler-root and --authority-root",
        )
        return {}
    proven = compiler["origin_matches"] and compiler["published"]
    if not proven or compiler["modified"] is not False:
        paths = compiler.get("modified_paths") or []
        more = f" and {len(paths) - 5} more" if len(paths) > 5 else ""
        differing = f"; not in that commit: {', '.join(paths[:5])}{more}" if paths else ""
        stop(
            "COMPILER_IDENTITY_UNPROVEN",
            f"--compiler-root is not an unmodified checkout of a commit {COMPILER} published, so "
            f"its answers prove nothing about that compiler{differing}",
            "clone the compiler, or fetch the branch that contains this commit, and pass that "
            "checkout unchanged",
        )
    declared = table(pack.topology, "build").get("target_binding_refs")
    declared = declared if isinstance(declared, list) else []
    if args.target_binding and args.target_binding not in authority.ids:
        stop(
            "TARGET_BINDING_UNKNOWN",
            f"--target-binding {args.target_binding} is not registered",
            "name a binding the requirements command lists",
        )
        return {}
    if args.target_binding and declared and args.target_binding not in declared:
        stop(
            "TARGET_BINDING_CONTRADICTED",
            f"--target-binding {args.target_binding} is not one the topology declares: {declared}",
            "drop the flag, or have the declared target changed by an accepted decision",
        )
        return {}
    if len(declared) == 1:
        args.target_binding = str(declared[0])
    if any(path.is_symlink() for path in (args.pack / pack.source).rglob("*")):
        return {}  # already a finding; the copy must never lead a write back to a real file
    with tempfile.TemporaryDirectory(prefix="l9-expression-") as scratch:
        copy = Path(scratch) / "source"
        ignore = shutil.ignore_patterns(".git")
        shutil.copytree(args.pack / pack.source, copy, ignore=ignore, symlinks=True)
        return bridge(args, copy)


class Attribution:
    """Name the owner and the repair site of every native refusal."""

    def __init__(
        self,
        result: Qualification,
        pack: Pack,
        rows: list[dict[str, Any]],
        rules: dict[str, dict[str, Any]],
    ) -> None:
        self.result, self.pack, self.rows, self.rules = result, pack, rows, rules
        self.refusing = {r["check"] for r in rows if r["status"] == "refused"}
        self.gates = [g for r in rows for g in r.get("failed_gates") or []]
        self.undecided = bool(fidelity.open_pointers(pack))

    def fail(
        self, code: str, owner: str, detail: str, root: str = "", pointer: str = "", **more: Any
    ) -> None:
        if owner == "expression" and self.undecided and re.search(r"\bUnknown\b", detail):
            # The compiler refuses the value an open question left; only a decision repairs it.
            owner, more["step"] = "architecture", 3
        self.result.add(
            code,
            NATIVE,
            owner,
            detail,
            artifact=self.pack.rel(root) if root else None,
            pointer=pointer or None,
            basis="native",
            **{"step": 5, **more},
        )

    def gap(self, detail: str, root: str = "", pointer: str = "") -> None:
        self.fail(
            "COMPILER_CAPABILITY_GAP",
            "compiler",
            detail,
            root,
            pointer,
            step=9,
            repair=f"select a {COMPILER} revision that supports this; do not change the pack",
        )

    def run(self) -> None:
        judged = {row["check"] for row in self.rows}
        stopped = any(
            row["status"] in ("refused", "crashed") or entries(row.get("blockers"))
            for row in self.rows
            if row["check"] not in ASIDE
        )
        needed = {"workflow_lowering"}
        if set(self.pack.roots) - {WORKFLOW}:
            node = table(self.pack.topology, "product").get("kind") == "node"
            needed |= {"product_build", "conformance_closure"}
            needed.add("node_build" if node else "package_build")
        if needed - judged and not stopped:
            self.fail(
                "NATIVE_CHECKS_INCOMPLETE",
                "compiler",
                f"no result and no refusal for {', '.join(sorted(needed - judged))}",
                step=9,
            )
        for row in self.rows:
            if row["status"] == "passed":
                self.passed(row)
            else:
                self.refused(row)

    def refused(self, row: dict[str, Any]) -> None:
        check, status = row["check"], row["status"]
        code, detail = str(row.get("code") or check), str(row.get("detail") or "")
        named = {"topology": TOPOLOGY, "repository": REPOSITORY, "workflow": WORKFLOW}
        root = named.get(str(row.get("root")), WORKFLOW if check == "workflow_lowering" else "")
        diagnostics = table(row.get("diagnostics"))
        failed = [str(f) for f in diagnostics.get("failed") or []]
        if failed and all(f.startswith("unknown_blocks_stage:") for f in failed):
            return  # the open questions are findings of their own, owned by whoever decides
        if status == "unavailable":
            named = "workflow behavior" if check == "workflow_lowering" else check
            self.gap(f"{named} is unchecked: {detail}", root)
        elif check == "behavior_contract":
            self.behavior(row, detail)
        elif check == "structural_contract" and status == "refused":
            self.contract("STRUCTURAL_CONTRACT_REFUSED", row, f"{detail} {shown(diagnostics)}")
        elif status == "crashed":
            self.fail(
                "NATIVE_CHECK_CRASHED",
                "expression",
                f"{check} raised {code}: {detail} at {row.get('at')}",
                root,
                repair="correct the malformed or missing value the quoted line reads; the "
                "compiler has no typed refusal for it",
            )
        elif check == "consumed_package":
            self.package(row, f"{code}: {detail} {shown(diagnostics)}".strip())
        elif check == "conformance_closure":
            self.closure(diagnostics.get("refusals") or [], code, detail)
        elif code.endswith("LOWERING_UNAVAILABLE"):
            self.gap(f"{check}: {detail} {shown(diagnostics)}", root)
        elif check == "target_binding":
            self.fail(
                "TARGET_BINDING_UNRESOLVED", "foundation", detail, TOPOLOGY, "/product/kind", step=4
            )
        elif code.endswith(("REVISION_MISMATCH", "lock_unverified")):
            self.fail("AUTHORITY_CHECKOUT_REJECTED", "operator", detail, step=4)
        else:
            unresolved = [e.get("field") for e in entries(diagnostics.get("unresolved"))]
            fields = (diagnostics.get("field"), *unresolved, row.get("coordinate"))
            field = next((str(f) for f in fields if f), "")
            dotted = "." in field and ":" not in field and not field.startswith("/")
            pointer = "/" + field.replace(".", "/") if dotted or (field and root) else field
            if check == "implementation_lowering":
                root = TOPOLOGY
            detail = f"{detail} {shown(diagnostics)}".strip()
            self.fail(code, "expression", detail, root or REPOSITORY, pointer)

    def package(self, row: dict[str, Any], reason: str) -> None:
        """A package that does not fit is no error of the pack's text: whoever supplies it decides."""
        name = row.get("product_ref") or row.get("package") or "a package"
        missing = row.get("code") == "package_not_given"
        self.fail(
            "CONSUMED_PACKAGE_MISSING" if missing else "CONSUMED_PACKAGE_REFUSED",
            "operator",
            f"{name}: {reason}",
            TOPOLOGY,
            "/relationships/products",
            step=4,
            repair="pass the package-build output of that product with --consumed-package"
            if missing
            else "supply the package this product declares, compiled again where it is stale; change "
            "the declaration only by an accepted decision",
        )

    def behavior(self, row: dict[str, Any], detail: str) -> None:
        """The compiler's own verdict on one behavior contract, with the rules it says are broken."""
        broken = entries(row.get("violations"))
        document = table(self.pack.declared.get(self.pack.rel(str(row.get("path")))))
        if not broken and row.get("result") == "unresolved":
            if document.get("unresolved"):
                return  # the open questions are findings of their own
            if table(document, "contract").get("status") == "candidate":
                more = {"step": 3, "repair": "have its owner accept it"}
                self.contract("BEHAVIOR_CONTRACT_REFUSED", row, detail, "architecture", **more)
                return
        if broken:
            # The compiler marks a violation that goes away with the one it follows from.
            broken = [v for v in broken if not v.get("follows_from")] or broken
            listed = [f"{v.get('path')}: {v.get('detail')} [{v.get('rule')}]" for v in broken]
            more_than = f"; and {len(listed) - 5} more" if len(listed) > 5 else ""
            detail = "; ".join(listed[:5]) + more_than
        self.contract("BEHAVIOR_CONTRACT_REFUSED", row, detail)

    def contract(
        self, code: str, row: dict[str, Any], detail: str, owner: str = "expression", **more: Any
    ) -> None:
        detail = f"the compiler refuses {row.get('coordinate')}: {detail}".strip()
        repair = "correct the contract from the accepted decision, by the rule the compiler names"
        self.fail(
            code, owner, detail, str(row.get("path") or TOPOLOGY), **{"repair": repair, **more}
        )

    def passed(self, row: dict[str, Any]) -> None:
        if row["check"] == "product_build":
            for failure in row["root_failures"]:
                reason, _, declared = failure.partition(":")
                self.fail(
                    "DECLARED_ROOT_UNREALIZABLE",
                    "expression",
                    f"{declared}: {reason}",
                    REPOSITORY,
                    "/repository_structure",
                    repair="declare roots the product will really have, inside its repository",
                )
            for gate in row["failed_gates"]:
                self.gate(gate, bool(row["root_failures"]))
        elif row["check"] == "conformance_closure":
            open_cases = table(row["requirements"], "conformance", "declared_witnesses")
            for witness in entries(open_cases.get("unresolved")):
                self.fail(
                    "WITNESS_NOT_BOUND",
                    "expression",
                    f"no case carries witness {witness.get('witness_ref')}: "
                    f"{', '.join(map(str, witness.get('reasons') or []))}",
                    WORKFLOW,
                    "/validation/witnesses",
                    repair="give the witness a case that states what it runs and expects",
                )
            if not table(row["requirements"], "conformance").get("required"):
                self.fail(
                    "ACCEPTANCE_NOT_REQUIRED",
                    "expression",
                    "no conformance is required, so the compiler checks no behavior",
                    TOPOLOGY,
                    "/conformance/final_conformance_required",
                    repair="declare the accepted acceptance requirement and its fixtures",
                )
        elif row["check"] == "implementation_lowering":
            self.blocked(entries(row.get("blockers")))
        elif row["check"] == "workflow_lowering":
            for residual in row.get("residual_obligations") or []:
                self.residual(residual)

    def gate(self, gate: str, roots_reported: bool) -> None:
        if gate.startswith("conformance_profile"):
            self.fail(
                gate,
                "operator",
                "a declared conformance profile is not bound",
                TOPOLOGY,
                "/conformance/profile_refs",
                repair="pass --conformance-root and --conformance-revision",
            )
        elif gate in RESTATED or (gate == "repository_structure_realized" and roots_reported):
            return
        elif not ("contract_index" in self.refusing and gate in CONTRACT_GATES):
            site, pointer = GATE_SITE.get(gate, (TOPOLOGY, "/"))
            rule = self.rules.get(gate)
            self.fail(
                gate,
                "expression",
                "the native gate is false",
                site,
                pointer,
                rule=rule,
                repair=f"satisfy the quoted rule ({rule['source']}) with accepted decisions; it may "
                "read other fields than this pointer"
                if rule
                else "read this gate in the compiler's source",
            )

    def residual(self, residual: dict[str, Any]) -> None:
        kind = str(residual.get("kind"))
        parts = (f"{k}={v}" for k, v in sorted(residual.items()) if isinstance(v, str))
        detail = ", ".join(p for p in parts if not p.startswith("kind="))[:240]
        guard = residual.get("text") or str(residual.get("subject_ref")).partition("#")[2]
        prose = kind == "guard_predicate" and re.search(r"\s", str(guard).strip())
        if kind in WORKFLOW_DEFECTS or prose:
            reason = WORKFLOW_DEFECTS.get(kind, "a guard is a sentence, not a named condition")
            self.fail(
                "WORKFLOW_NOT_EXECUTABLE",
                "expression",
                f"{reason}: {detail}",
                WORKFLOW,
                repair="state it as typed states, transitions and names",
            )
        else:
            self.result.pending.append({"obligation": kind, "detail": detail})

    def blocked(self, blockers: list[dict[str, Any]]) -> None:
        """Blockers the lowering returned instead of refusing, unless the closure names them."""
        closures = [r for r in self.rows if r["check"] == "conformance_closure"]
        listed = [e for r in closures for e in entries(table(r, "diagnostics").get("refusals"))]
        named = {str(refusal.get("field")) for refusal in listed}
        refs = [str(b.get("obligation_ref")) for b in blockers]
        code = "implementation_not_realizable"
        left = [
            {"stage": "implementation", "code": code, "field": ref, "detail": "not realizable"}
            for ref in refs
            if ref not in named
        ]
        if left:
            self.closure(left, code, "")

    def closure(self, refusals: list[dict[str, Any]], code: str, detail: str) -> None:
        if not refusals and not self.gates:
            self.fail(code, "expression", detail, TOPOLOGY, "/conformance")
        # When this compiler cannot realize the binding, its other complaints come from a path
        # it cannot finish. Acting on them would put false declarations into a sound pack.
        unsupported = any(str(r.get("field")).startswith("l9.binding/") for r in refusals)
        blockers = [b for row in self.rows for b in entries(row.get("blockers"))]
        reasons = {str(b.get("obligation_ref")): str(b.get("reason")) for b in blockers}
        same: dict[tuple[str, str], list[str]] = {}
        for refusal in refusals:
            stage, code, field, detail = (
                str(refusal.get(k)) for k in ("stage", "code", "field", "detail")
            )
            if field.startswith("--consumed-package"):
                named = field.removeprefix("--consumed-package").strip()
                self.package({"product_ref": named}, f"{code}: {detail}")
                continue
            restated = self.gates and code.endswith("UNSATISFIED_PRECONDITION")
            if stage == "product_gate" or restated or DETAILED.get(stage) in self.refusing:
                continue  # those rows carry the same refusal with more detail
            detail = reasons.get(field, detail)
            package = table(self.pack.repository, "packaging").get("import_package")
            if code == "local_call_callable_not_defined" and detail.startswith(f"{package}:"):
                self.fail(
                    "PACKAGE_ROOT_CALLABLE_UNSUPPORTED",
                    "foundation",
                    f"{field}: the compiler generates the root module of a dependency package and "
                    "no admitted contract says which callable it exports",
                    step=9,
                    repair="report it; or ask whether callers may import from a named module",
                )
                continue
            if unsupported or code.endswith("LOWERING_UNAVAILABLE"):
                self.gap(f"{field}: {detail}", TOPOLOGY, "/build")
            else:
                same.setdefault((code, detail), []).append(field)
        for (code, detail), fields in same.items():
            self.fail(
                code, "expression", f"{', '.join(fields)}: {detail}", TOPOLOGY, "/conformance"
            )


def shown(diagnostics: dict[str, Any]) -> str:
    return json.dumps(diagnostics, sort_keys=True)[:600] if diagnostics else ""


def judge_receipt(
    result: Qualification, pack: Pack, args: argparse.Namespace, laws: law_chain.Laws
) -> dict[str, Any]:
    """Whether the witnesses ran: only a receipt its owner accepts, made for this pack, says so."""
    supplied = getattr(args, "conformance_receipt", None)
    if not supplied:
        return {"supplied": False}
    path = external_evidence_path(args.pack, supplied)
    raw = path.read_bytes()
    said: dict[str, Any] = {"supplied": True, "sha256": hashlib.sha256(raw).hexdigest()}
    problem, answer = "--conformance-root names no l9-conformance checkout to ask", {}
    if args.conformance_root:
        root = str(Path(args.conformance_root).resolve())
        command = [sys.executable, "-B", str(Path(law_chain.__file__)), root, str(path)]
        done = subprocess.run(command, capture_output=True, text=True)
        answer = json.loads(done.stdout) if done.returncode == 0 else {}
        lines = done.stderr.strip().splitlines()
        problem = answer.get("reason") or (lines[-1] if lines else "")
        said["validator_revision"] = line(Path(root), "rev-parse", "HEAD")
    said["valid"] = answer.get("valid") is True
    if said["valid"]:
        receipt = table(yaml.safe_load(raw))
        product = table(pack.topology, "product").get("id")
        problem = law_chain.bound(receipt, product, result.bound_files) or ""
        if not problem:
            laws.executed(law_chain.verdicts(receipt))
            implementation = table(receipt, "exact_subject_ref", "implementation")
            said["ran_on"] = implementation.get("source_revision")
    said["about_this_pack"] = said["valid"] and not problem
    if problem:
        said["problem"] = problem
        result.add(
            "RECEIPT_NOT_USABLE",
            NATIVE,
            "operator",
            f"the conformance receipt proves nothing about this pack: {problem}",
            step=9,
            repair="supply the receipt of a run on this pack's closure, or none",
        )
    return said


def record_review(args: argparse.Namespace, digest: str) -> dict[str, Any]:
    """State 5: note a review bound to these bytes. Who reviewed cannot be proved here."""
    if not args.architecture_review:
        return {"recorded": False}
    path = external_evidence_path(args.pack, args.architecture_review)
    review = table(json.loads(path.read_text(encoding="utf-8")))
    return {
        "recorded": review.get("pack_digest") == digest and bool(review.get("reviewer")),
        "reviewer": review.get("reviewer"),
        "verdict": review.get("verdict"),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def qualify(args: argparse.Namespace) -> dict[str, Any]:
    args.pack = Path(args.pack).resolve()
    given = getattr(args, "consumed_package", None) or []
    packages = [str(external_folder(args.pack, path)) for path in given]
    result = Qualification()
    args.consumed_package = []  # identifying the compiler needs no package
    compiler = select_compiler(args)
    args.consumed_package = packages
    judge_donor(result, args)
    pack = fidelity.open_pack(args.pack)
    authority = judge_authority(result, pack, args, compiler)
    decision = judge_architecture(result, pack, args)
    judge_expression(result, pack, args, authority)
    intent = pack.realization.get("intent")
    # The compiler builds products. A workflow alone gets its own native checks, not a target.
    product = bool(set(pack.roots) - {WORKFLOW}) or intent == "software"
    if pack.roots:
        if intent == "none":
            result.add(
                "INTENT_CONTRADICTED",
                NATIVE,
                "expression",
                "the pack holds native roots but declares that it intends no software",
                artifact="capture.yaml",
                pointer="/realization/intent",
            )
        judge_native(result, pack, args, compiler, authority)
    elif product:
        result.add(
            "NATIVE_ROOTS_MISSING",
            NATIVE,
            "expression",
            "software is intended but the pack holds no native root",
            artifact="capture.yaml",
            repair="emit the roots the requirements command describes",
        )
    args.rows = group_rows(pack, result.review)
    laws = pack.laws()
    chain = laws.record(judge_receipt(result, pack, args, laws))
    digest = tree_digest(args.pack)
    findings = sorted(result.findings, key=lambda f: (f.step, f.artifact or "", f.pointer or ""))
    states: dict[str, dict[str, Any]] = {
        name: {"verified": result.verified(name), **result.evidence.get(name, {})}
        for name in (DONOR, AUTHORITY, SEMANTIC, NATIVE)
    }
    if not product:
        states[NATIVE].update(verified=False, applicable=False)
    states["independent_architectural_review"] = {"verified": False, **record_review(args, digest)}
    states["downstream_compilation_and_conformance"] = {"verified": False, "performed": False}
    needed = [s for s in (DONOR, AUTHORITY, SEMANTIC, NATIVE) if product or s != NATIVE]
    if any(f.owner == "expression" for f in findings):
        outcome = "REPAIR_REQUIRED"
    elif findings or not all(states[s]["verified"] for s in needed):
        outcome = "BLOCKED_ON_OWNER"
    else:
        outcome = "QUALIFIED_FOR_COMPILATION" if product else "EXPRESSION_ONLY"
    executed = result.closure.record(states[DONOR]) if result.closure else None
    return {
        "schema": REPORT,
        "skill": {"name": SKILL.name, "version": skill_version()},
        "outcome": outcome,
        "pack_digest": digest,
        "compiler": compiler,
        "architecture_decision": decision,
        "qualification": states,
        "findings": [f.record() for f in findings],
        "for_review": {topic: items for topic, items in result.review.items.items() if items},
        "awaiting_realization": result.pending,
        "birth": result.birth,
        "weakened_rules": result.weakened,
        "blind_review": result.blind_review,
        "executable_closure": executed,
        "composition": result.composition,
        "law_chain": chain if chain["laws"] else None,
        "limits": "The states are separate and none proves another. This is not a compilation, "
        "conformance, admission or authority receipt. It checks that each value traces to an "
        "accepted claim, not that the claim's words mean that value: a reviewer must read "
        "for_review and the claims, and must add what a claim says and no realized_by lists. It cannot "
        "prove that a donor, a GAR document or a reviewer "
        "is authentic, or that unwritten code will do what it is declared to do.",
    }


def group_rows(pack: Pack, review: Review) -> list[dict[str, Any]]:
    """Add the groups of the values no evidence says, and give every row with its group."""
    operations = {str(o.get("id")) for o in fidelity.public_operations(pack.topology)}
    rows = review.items["values_absent_from_their_evidence"]
    groups, lines = grouped(rows, TestData(pack.visible, operations))
    review.items["values_to_compare_with_their_claims"] = groups
    return lines


def external_folder(pack: Path, given: str) -> Path:
    folder = Path(given).resolve()
    if folder.is_relative_to(pack) or pack.is_relative_to(folder):
        raise ValueError("--consumed-package must be a compiled package outside the pack")
    return folder


def skill_version() -> str:
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    return str((yaml.safe_load(text.split("---")[1]).get("metadata") or {}).get("version"))


def requirements(args: argparse.Namespace) -> dict[str, Any]:
    """The live contracts a producer writes against, read from their owners every time."""
    compiler = select_compiler(args)
    if compiler is None or not args.authority_root:
        raise RuntimeError("requirements need --compiler-root and --authority-root")
    refused = [
        f"{row.get('product_ref') or row.get('package')}: {row.get('detail')} "
        f"{shown(table(row.get('diagnostics')))}".strip()
        for row in args.described.get("checks") or []
        if row["check"] == "consumed_package" and row["status"] != "passed"
    ]
    if refused:
        # Without it every answer about what is offered would be wrong.
        raise RuntimeError(f"a given package is refused: {'; '.join(refused)}")
    ledgers = Authority.read(Path(args.authority_root), compiler["authority_revision"])
    if ledgers is None:
        raise RuntimeError(f"{args.authority_root} lacks {compiler['authority_revision']}")
    read = ledgers.documents
    kinds = read["semantics/product_kinds.yaml"]["kinds"]
    if args.kind and args.kind not in kinds:
        raise RuntimeError(f"{args.kind} is not an admitted product kind: {sorted(kinds)}")
    described = {}
    for kind in [args.kind] if args.kind else kinds:
        catalog = read.get(f"semantics/{kinds[kind].get('archetype_catalog')}") or {}
        described[kind] = {
            "law": kinds[kind],
            "archetypes": catalog.get("archetypes"),
            "target_bindings": [
                b
                for b in read["semantics/binding_catalog.yaml"]["bindings"]
                if b.get("class") == "target"
                and (b.get("applies_to") or {}).get("product_kind") == kind
            ],
        }
    schemas = {}
    for name in ("product_topology", "repository_spec", "workflow_spec"):
        schema = read[f"semantics/{name}.schema.yaml"]
        wanted = ("required", "properties", "entry_shapes", "semantic_rules")
        schemas[schema["artifact_id"]] = {k: schema[k] for k in wanted if k in schema}
    return {
        "compiler": compiler,
        "source_files": list(fidelity.ROOT_SCHEMAS.values()),
        "product_kinds": described,
        "schemas": schemas,
        "workflow_calculus": read["semantics/workflow_calculus.yaml"],
        "capture_canonical": capture_canonical(ledgers, kinds, args.kind),
        **native(args, ASKS, "contracts"),
        "required_by_the_compiler": required(args, ledgers) if args.kind else None,
        "acceptance_schemas": {
            document["artifact_id"]: {
                k: document[k] for k in ("properties", "semantic_rules") if k in document
            }
            for path, document in sorted(read.items())
            if path.startswith(("semantics/fixture_ir", "semantics/harness_surface"))
        },
        "compiler_notes": args.described["input_notes"],
        "stages_an_unknown_can_block": args.described["stages_an_unknown_can_block"],
        "product_gates": args.described["gate_rules"],
        "worked_examples": worked_examples(args, ledgers.revision),
        "consumed_packages": [
            {k: p[k] for k in ("product_ref", "pin", "manifest_digest", "offers")}
            for p in args.described.get("packages") or []
        ],
        "needs": [
            answered(need, args.described.get("packages") or []) for need in args.needs or []
        ],
    }


def capture_canonical(ledgers: Authority, kinds: dict[str, Any], kind: str | None) -> Any:
    """The capture's ``canonical`` block for this compiler, with the digests it is checked by."""
    named = ["product_kinds.yaml", "binding_catalog.yaml", "product_topology.schema.yaml"]
    named += ["repository_spec.schema.yaml", "workflow_spec.schema.yaml"]
    catalog = kinds[kind].get("archetype_catalog") if kind else None
    paths = [f"semantics/{name}" for name in [*named, *([catalog] if catalog else [])]]
    return {
        "repository": FOUNDATION,
        "revision": ledgers.revision,
        "resolution": "resolved",
        "receipt_ref": None,
        "sources": [
            {"ref": path, "digest": hashlib.sha256(ledgers.raw[path]).hexdigest()}
            for path in paths
            if path in ledgers.raw
        ],
    }


def required(args: argparse.Namespace, ledgers: Authority) -> dict[str, Any]:
    """What the compiler refuses to do without, found by asking it about a complete example.

    It is asked, not derived: a field is listed when the compiler refuses the example without it.
    """
    builder = SKILL / "tests" / "specimens.py"  # absent from a packaged copy
    bindings = ledgers.documents["semantics/binding_catalog.yaml"]["bindings"]
    target = next((b for b in bindings if b.get("id") == args.target_binding), {})
    generates = "generated_behavior" in table(target, "maps")
    example = (generates and BUILT_WITH_BEHAVIOR.get(args.kind)) or BUILT_HERE.get(args.kind)
    with tempfile.TemporaryDirectory(prefix="l9-example-") as scratch:
        if args.example:
            root = Path(args.example).resolve()
            document = yaml.load((root / TOPOLOGY).read_bytes(), Loader=fidelity.FAST_LOADER)
            kind = table(document, "product").get("kind")
            if kind != args.kind:
                raise RuntimeError(f"--example is a {kind}, and --kind asks for a {args.kind}")
        elif builder.is_file() and example:
            command = [sys.executable, "-B", str(builder), example, scratch]
            done = subprocess.run(
                [*command, args.authority_root, ledgers.revision], capture_output=True, text=True
            )
            if done.returncode != 0:
                raise RuntimeError(f"the example was not written: {done.stderr.strip()[-300:]}")
            root = Path(json.loads(done.stdout)["pack"]) / "product"
        else:
            why = f"there is no complete example of a {args.kind} here"
            repair = "pass --example with the source root of one this compiler accepts"
            return {"asked": False, "why": why, "repair": repair}
        facts = native(args, ASKS, "missing", str(root))
    found = {k: v for k, v in facts.items() if k != "birth"}
    found["example"] = str(root) if args.example else f"the synthetic {example} of this skill"
    if facts.get("birth"):
        found["birth"] = open_questions(facts["birth"])
    if facts["asked"]:
        found["refused_when_missing"] = {
            name: {pointer: reasons(said) for pointer, said in fields.items()}
            for name, fields in facts["refused_when_missing"].items()
        }
    found["limits"] = (
        "Each field was left out alone, and of a list only its first entry was asked about. A "
        "field listed here can depend on another choice of this example, and a field under "
        "accepted_without can still be needed by a choice this example does not make. Without a "
        "field under residual_when_missing the compiler accepts the input and leaves the named "
        f"work to somebody; qualify calls {', '.join(sorted(WORKFLOW_DEFECTS))} a defect. A gate "
        "is quoted under product_gates."
    )
    if generates and not args.example and example not in BUILT_WITH_BEHAVIOR.values():
        found["limits"] += (
            " This example generates no action, so the list does not say that the request of each "
            "generated action needs a structural contract with nothing under unresolved."
        )
    return found


def reasons(said: list[str]) -> list[str]:
    """The causes, not what restates them, each short enough to read in a list."""
    causes = [s for s in said if s.removeprefix("gate ") not in RESTATED] or said
    return [s if len(s) <= 240 else s[:240] + "…" for s in causes[:3]]


def answered(need: str, packages: list[dict[str, Any]]) -> dict[str, Any]:
    """Whether a package already offers a capability under this very contract."""
    capability, _, contract = need.partition("=")
    held = [
        {"product_ref": p["product_ref"], "pin": p["pin"], "surface": o["surface"]}
        for p in packages
        for o in p["offers"]
        if o["capability_ref"] == capability and o["contract_ref"] == contract
    ]
    return {"capability_ref": capability, "contract_ref": contract, "offered_by": held}


def worked_examples(args: argparse.Namespace, revision: str) -> list[dict[str, Any]]:
    """Complete source roots to learn shape from, the asked kind first. Never copy decisions."""
    found = []
    for path in sorted(Path(args.compiler_root, "tests", "specimens").glob(f"*/{TOPOLOGY}")):
        product = table(yaml.load(path.read_bytes(), Loader=fidelity.FAST_LOADER), "product")
        found.append({"kind": product.get("kind"), "path": str(path.parent)})
    builder = SKILL / "tests" / "specimens.py"  # absent from a packaged copy
    written = [*BUILT_HERE.items(), *BUILT_WITH_BEHAVIOR.items()]
    for kind, made in written if builder.is_file() else ():
        command = f"{builder} {made} <new directory> {args.authority_root} {revision}"
        found.append({"kind": kind, "writes": made, "command": command})
    return sorted(found, key=lambda example: example["kind"] != args.kind)


def check_contract(args: argparse.Namespace) -> dict[str, Any]:
    """One draft contract, judged before there is a pack around it."""
    if not args.compiler_root or not args.authority_root:
        raise RuntimeError("check-contract needs --compiler-root and --authority-root")
    return native(args, ASKS, "contract", str(Path(args.file).resolve()))


def arguments() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("qualify")
    check.add_argument("pack")
    check.add_argument("--reference-donor", help="original donor, held outside the pack")
    check.add_argument("--omission-review", help="blind review inventory, outside the pack")
    check.add_argument("--architecture-decision", help="GAR decision or receipt, outside the pack")
    check.add_argument("--architecture-review", help="independent review bound to pack_digest")
    check.add_argument("--baseline", help="current source root of the product being changed")
    check.add_argument("--target-binding", help="needed only when the catalog offers several")
    check.add_argument("--conformance-root", help="l9-conformance checkout for declared profiles")
    check.add_argument("--conformance-revision")
    check.add_argument("--conformance-receipt", help="receipt of a run, outside the pack")
    check.add_argument(
        "--out",
        help="write the report here, outside the pack, and its exact rows beside it (.rows.jsonl)",
    )
    check.add_argument(
        "--readable", action="store_true", help="with --out: print the report without those rows"
    )
    asks = commands.add_parser("requirements")
    asks.add_argument("--kind")
    asks.add_argument(
        "--needs", action="append", help="CAPABILITY_REF=CONTRACT_REF; does a package offer it?"
    )
    asks.add_argument("--target-binding", help="the target to ask about, with --kind")
    asks.add_argument("--example", help="source root of a complete product of --kind to ask about")
    draft = commands.add_parser("check-contract")
    draft.add_argument("file")
    for command in (check, asks):
        command.add_argument(
            "--consumed-package", action="append", help="package-build output this product consumes"
        )
    for command in (check, asks, draft):
        command.add_argument("--compiler-root", default=os.environ.get("L9_SEMANTIC_COMPILER_SRC"))
        command.add_argument("--authority-root", default=os.environ.get("L9_AUTHORITY_ROOT"))
    commands.add_parser("rebind").add_argument("pack")
    return parser


def readable(document: dict[str, Any], report: Path, rows: Path) -> dict[str, Any]:
    """The report without what grows with the test calls. The file keeps the whole report."""
    document = json.loads(json.dumps(document, default=str))
    review = document["for_review"]
    review.pop("values_absent_from_their_evidence", None)
    if "empty_declarations" in review:
        review["empty_declarations"] = alike(
            review["empty_declarations"],
            lambda e: (e["artifact"], re.sub(r"/\d+(?=/|$)", "/*", e["pointer"])),
            lambda e: e["pointer"],
            ("artifact", "pointer"),
        )
    for law in (document["law_chain"] or {}).get("laws") or []:
        kept = ("kind", "operations", "uses_product", "not_certain", "execution")
        law["witnesses"] = alike(
            law["witnesses"],
            lambda w: tuple(w.get(k) for k in kept),
            lambda w: w["witness"],
            kept,
        )
    shown = {
        "whole_report": str(report),
        "rows_of_each_group": f"{rows}: one JSON object in each line, with group and row",
    }
    return {**shown, **document}


def alike(
    items: list[dict[str, Any]],
    key: Callable[[dict[str, Any]], tuple[Any, ...]],
    name: Callable[[dict[str, Any]], str],
    fields: tuple[str, ...],
) -> list[dict[str, Any]]:
    """Items that say the same, once, with their number and the first few names."""
    held: dict[str, dict[str, Any]] = {}
    for item in items:
        said = key(item)
        entry = {k: v for k, v in zip(fields, said, strict=True) if v is not None}
        group = held.setdefault(json.dumps(said), {**entry, "count": 0, "first": []})
        group["count"] += 1
        group["first"] += [name(item)] if len(group["first"]) < SHOWN else []
    return list(held.values())


def main() -> int:
    args = arguments().parse_args()
    out = getattr(args, "out", None)
    if getattr(args, "readable", False) and not out:
        print("--readable needs --out, which keeps what it leaves out", file=sys.stderr)
        return 3
    if out and any(
        Path(out).resolve().is_relative_to(p) for p in (SKILL, Path(args.pack).resolve())
    ):
        print("--out must be outside the pack and the installed skill", file=sys.stderr)
        return 3
    try:
        if args.command == "rebind":
            document = fidelity.rebind(Path(args.pack).resolve())
        elif args.command == "requirements":
            document = requirements(args)
        elif args.command == "check-contract":
            document = check_contract(args)
        else:
            document = qualify(args)
    except Exception as exc:  # whatever stops this stage, it must never read as qualified
        reason = f"{type(exc).__name__}: {exc}"
        document = {"schema": REPORT, "outcome": "NOT_RUN", "reason": reason}
    text = json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False, default=str)
    if out:
        Path(out).write_text(text + "\n", encoding="utf-8")
        rows = Path(out).with_suffix(".rows.jsonl")
        lines = [json.dumps(r, sort_keys=True, default=str) for r in getattr(args, "rows", [])]
        rows.write_text("".join(f"{one}\n" for one in lines), encoding="utf-8")
        if args.readable and "for_review" in document:
            text = json.dumps(readable(document, Path(out), rows), indent=2, ensure_ascii=False)
    print(text)
    codes = {"REPAIR_REQUIRED": 2, "BLOCKED_ON_OWNER": 3, "NOT_RUN": 3}
    if document.get("accepted", True) is not True:
        return 2 if document["accepted"] is False else 3
    return codes.get(str(document.get("outcome")), 0)


if __name__ == "__main__":
    sys.exit(main())
