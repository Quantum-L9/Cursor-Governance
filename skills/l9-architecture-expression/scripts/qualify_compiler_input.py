#!/usr/bin/env python3
"""Qualify a candidate expression pack as Semantic Compiler input.

  qualify PACK        judge the pack; exit 0 qualified, 2 repair here, 3 blocked on an owner
  requirements        print what the selected compiler and its pinned Foundation ask for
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
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True  # consumers identify the installed skill by its files
sys.path.insert(0, str(Path(__file__).resolve().parent))

import expression_fidelity as fidelity  # noqa: E402
import yaml  # noqa: E402
from expression_fidelity import (  # noqa: E402
    NATIVE,
    REPOSITORY,
    SEMANTIC,
    TOPOLOGY,
    WORKFLOW,
    Finding,
    Pack,
    public_operations,
)
from validate_expression import audit, external_evidence_path  # noqa: E402

REPORT = "l9.arch-expression.compiler-qualification-local/v1"
SKILL = Path(__file__).resolve().parents[1]
BRIDGE = SKILL / "scripts" / "native_compiler_bridge.py"
DONOR, AUTHORITY = "donor_fidelity", "canonical_authority"
COMPILER = "Quantum-L9/l9-semantic-compiler-engine"
FOUNDATION = "Quantum-L9/.github"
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
    "admission_authority_resolved": (TOPOLOGY, "/admission/authority_ref"),
    "conformance_requirements_resolved": (TOPOLOGY, "/conformance/required_classes"),
    "authority_boundaries_valid": (TOPOLOGY, "/boundary"),
    "state_boundary_resolved": (TOPOLOGY, "/state"),
    "repository_source_surfaces_resolved": (REPOSITORY, "/source_surfaces"),
    "repository_ledger_paths_resolved": (REPOSITORY, "/repository_structure"),
}
# Gates that restate another row: a derived AND, and the unknowns listed one by one.
RESTATED = {"source_product_topology_valid", "unresolved_hard_semantic_gaps_empty"}
# Declared roots hold no code before realization, so this gate cannot judge a specification.
AFTER_REALIZATION = "repository_structure_realized"
HARNESS_CODE_RULE = (
    "every_implementation_ref_names_existing_product_owned_code_and_is_verified_never_regenerated"
)
CONTRACT_GATES = {
    "capability_closure_resolved",
    "required_ports_resolved",
    "required_adapters_resolved",
}
# Residuals of native workflow lowering that a better specification removes. The others
# (pass bodies, guard truth, outcome choice) are code the realization must supply.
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
        self.ran: set[str] = set()
        self.evidence: dict[str, dict[str, Any]] = {}

    def add(self, code: str, stage: str, owner: str, detail: str, **more: Any) -> None:
        self.findings.append(Finding(code, (stage,), owner, detail, **more))

    def verified(self, stage: str) -> bool:
        return stage in self.ran and not any(stage in f.stages for f in self.findings)


def git(root: Path, *args: str) -> str | None:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None


def tree_digest(root: Path, pattern: str = "*") -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob(pattern) if p.is_file()):
        if "__pycache__" not in path.parts:
            name = path.relative_to(root).as_posix()
            digest.update(f"{name}\0{hashlib.sha256(path.read_bytes()).hexdigest()}\n".encode())
    return "sha256:" + digest.hexdigest()


def bridge(args: argparse.Namespace, copy: Path, *extra: str) -> dict[str, Any]:
    command = [sys.executable, "-B", str(BRIDGE), str(copy), "--compiler-root", args.compiler_root]
    for flag in ("authority_root", "target_binding", "conformance_root", "conformance_revision"):
        if getattr(args, flag, None):
            command += [f"--{flag.replace('_', '-')}", str(getattr(args, flag))]
    done = subprocess.run([*command, *extra], capture_output=True, text=True)
    if done.returncode != 0:
        lines = done.stderr.strip().splitlines()
        raise RuntimeError(f"the native checks did not run: {lines[-1] if lines else 'no output'}")
    facts: dict[str, Any] = json.loads(done.stdout)
    return facts


def select_compiler(args: argparse.Namespace) -> dict[str, Any] | None:
    """Identify the selected compiler exactly, or None when none was supplied."""
    if not args.compiler_root:
        return None
    root = Path(args.compiler_root).resolve()
    args.compiler_root = str(root)
    facts = bridge(args, root, "--describe")
    if Path(facts["loaded_from"]) != root / "src":
        raise RuntimeError(f"the compiler loaded from {facts['loaded_from']}, not {root}/src")
    revision = git(root, "rev-parse", "HEAD") if (root / ".git").exists() else None
    return {
        "repository": COMPILER,
        "revision": revision,
        "modified": bool(git(root, "status", "--porcelain", "--", "src")) if revision else None,
        "source_digest": tree_digest(root / "src", "*.py"),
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
    result.ran.add(DONOR)
    result.evidence[DONOR] = {
        "capture_status": report["status"],
        "source_sha256": report.get("source_sha256"),
        "source_reference_matched": bool(report.get("source_reference_matched")),
        "omission_inventory_reconciled": bool(
            report.get("independent_omission_inventory_reconciled")
        ),
    }


def judge_authority(
    result: Qualification, pack: Pack, args: argparse.Namespace, compiler: dict[str, Any] | None
) -> fidelity.Authority | None:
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
    canonical = pack.capture.get("canonical")
    canonical = canonical if isinstance(canonical, dict) else {}
    revision = str(canonical.get("revision") or "")
    exact = re.fullmatch(r"[0-9a-f]{40}", revision)
    bound = fidelity.Authority.read(root, revision) if exact else None
    pinned = compiler["authority_revision"] if compiler else revision
    selected = bound if pinned == revision else fidelity.Authority.read(root, pinned)
    result.ran.add(AUTHORITY)
    evidence = result.evidence[AUTHORITY] = {
        "repository": FOUNDATION,
        "capture_revision": revision or None,
        "compiler_revision": compiler["authority_revision"] if compiler else None,
        "checkout_head": git(root, "rev-parse", "HEAD"),
    }
    if canonical.get("resolution") != "resolved":
        fail("AUTHORITY_UNRESOLVED", "the capture does not resolve its authority", "resolve it")
    if bound is None:
        fail(
            "AUTHORITY_REVISION_UNAVAILABLE",
            f"{revision or 'no revision'} is not a commit in this checkout",
            "bind an exact 40-character commit, and fetch it into the authority checkout",
        )
        return selected
    by_artifact = {
        str(d.get("artifact_id")): p for p, d in bound.documents.items() if isinstance(d, dict)
    }
    cited: set[str] = set()
    for source in canonical.get("sources") or []:
        entry = source if isinstance(source, dict) else {"ref": source}
        ref = str(entry.get("ref"))
        path = ref if ref in bound.raw else by_artifact.get(ref)
        if path is None:
            fail("AUTHORITY_SOURCE_UNKNOWN", f"{ref} is no ledger at {revision[:12]}", "cite one")
            continue
        cited.add(path)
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
        moved = sorted(p for p in cited if bound.blobs.get(p) != selected.blobs.get(p))
        evidence["cited_ledgers_identical"] = bool(cited) and not moved
        if moved or not cited:
            fail(
                "STALE_AUTHORITY_BINDING",
                f"the capture binds {revision[:12]} and the compiler implements {pinned[:12]}; "
                f"cited ledgers that differ: {', '.join(moved) or 'none were cited'}",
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
            if done.returncode != 0:
                fail("ARCHITECTURE_DECISION_INVALID", (done.stdout + done.stderr).strip()[-300:])
        accepted = decision.get("status") == "ACCEPTED"
        body = decision.get("architecture") or {}
        stated = " ".join(" ".join(str(c.get("statement", "")).split()) for c in pack.claims)
        for constraint in body.get("constraints") or []:
            if " ".join(str(constraint).split()) not in stated:
                fail(
                    "ARCHITECTURE_CONSTRAINT_LOST",
                    f"no claim states GAR's constraint: {constraint}",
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
        payload = decision.get("payload") or {}
        accepted = (payload.get("convergence") or {}).get("status") == "CONVERGED"
    else:
        fail("ARCHITECTURE_DECISION_UNRECOGNIZED", f"{schema!r} is not a GAR document")
        return record
    record["accepted"] = accepted
    if not accepted:
        fail("ARCHITECTURE_NOT_ACCEPTED", "GAR has not accepted this architecture")
    return record


def judge_expression(
    result: Qualification,
    pack: Pack,
    args: argparse.Namespace,
    authority: fidelity.Authority | None,
) -> None:
    """State 3: what the compiler would read is what was decided, no more and no less."""
    baseline = Path(args.baseline).resolve() if args.baseline else None
    findings, review = fidelity.check_decisions(pack, authority, baseline)
    findings += fidelity.check_unknowns(pack)
    if pack.roots:
        findings += fidelity.check_requirements(pack)
    if baseline:
        findings += fidelity.check_baseline(pack, baseline)
    result.findings += findings
    result.ran.add(SEMANTIC)
    result.evidence[SEMANTIC] = {
        "compiler_visible_files": sorted(pack.visible),
        "exclusions_for_review": review,
    }


def judge_native(
    result: Qualification,
    pack: Pack,
    args: argparse.Namespace,
    compiler: dict[str, Any] | None,
    authority: fidelity.Authority | None,
) -> None:
    """State 4: the selected compiler accepts this input for the target it would build."""
    evidence = result.evidence.setdefault(NATIVE, {})
    result.findings += fidelity.check_behavior(pack)
    if authority:
        findings, unregistered = fidelity.check_references(pack, authority)
        result.findings += findings
        evidence["references_no_ledger_registers"] = unregistered
    if compiler is None or authority is None:
        result.add(
            "COMPILER_NOT_SUPPLIED" if compiler is None else "AUTHORITY_NOT_SUPPLIED",
            NATIVE,
            "operator",
            "the native checks did not run",
            step=9,
            repair="pass --compiler-root and --authority-root",
        )
        return
    with tempfile.TemporaryDirectory(prefix="l9-expression-") as scratch:
        copy = Path(scratch) / "source"
        shutil.copytree(args.pack / pack.source, copy, ignore=shutil.ignore_patterns(".git"))
        rows = bridge(args, copy)["checks"]
    result.ran.add(NATIVE)
    evidence["checks"] = [
        {k: row[k] for k in ("check", "root", "status", "code") if row.get(k)} for row in rows
    ]
    Attribution(result, pack, rows).run()


class Attribution:
    """Name the owner and the repair site of every native refusal."""

    def __init__(self, result: Qualification, pack: Pack, rows: list[dict[str, Any]]) -> None:
        self.result, self.pack, self.rows = result, pack, rows
        self.index_broken = any(
            r["check"] == "contract_index" and r["status"] == "refused" for r in rows
        )

    def fail(
        self, code: str, owner: str, detail: str, root: str = "", pointer: str = "", **more: Any
    ) -> None:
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

    def run(self) -> None:
        judged = {row["check"] for row in self.rows}
        stopped = any(row["status"] in ("refused", "crashed") for row in self.rows)
        needed = {"workflow_lowering"}
        if set(self.pack.roots) - {WORKFLOW}:
            needed |= {"product_build", "conformance_closure"}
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
        if status == "unavailable":
            self.fail(
                "COMPILER_CAPABILITY_GAP",
                "compiler",
                f"workflow behavior is unchecked: {detail}",
                root,
                step=9,
                repair=f"select a {COMPILER} revision that lowers workflows",
            )
        elif check == "implementation_lowering":
            return  # the closure row reports the same lowering, with its stage
        elif status == "crashed":
            self.fail(
                "NATIVE_CHECK_CRASHED",
                "expression",
                f"{check} raised {code}: {detail}",
                root,
                repair="correct the malformed value; the compiler has no typed refusal for it",
            )
        elif check == "conformance_closure":
            self.closure(row, code, detail)
        elif check == "target_binding":
            self.fail(
                "TARGET_BINDING_UNRESOLVED", "foundation", detail, TOPOLOGY, "/product/kind", step=4
            )
        elif code.endswith(("REVISION_MISMATCH", "lock_unverified")):
            self.fail("AUTHORITY_CHECKOUT_REJECTED", "operator", detail, step=4)
        else:
            field = (row.get("diagnostics") or {}).get("field") or row.get("coordinate") or ""
            pointer = "/" + str(field).replace(".", "/") if field and root else str(field)
            self.fail(code, "expression", detail, root or REPOSITORY, pointer)

    def passed(self, row: dict[str, Any]) -> None:
        if row["check"] == "product_build":
            for gate in row["failed_gates"]:
                self.gate(gate)
        elif row["check"] == "conformance_closure":
            if not (row["requirements"].get("conformance") or {}).get("required"):
                self.fail(
                    "ACCEPTANCE_NOT_REQUIRED",
                    "expression",
                    "no conformance is required, so the compiler checks no behavior",
                    TOPOLOGY,
                    "/conformance/final_conformance_required",
                    repair="declare the accepted acceptance requirement and its fixtures",
                )
        elif row["check"] == "workflow_lowering":
            for residual in row.get("residual_obligations") or []:
                self.residual(residual)

    def gate(self, gate: str) -> None:
        if gate == AFTER_REALIZATION:
            self.result.pending.append(
                {"obligation": gate, "detail": "declared roots hold no code yet"}
            )
        elif gate.startswith("conformance_profile"):
            self.fail(
                gate,
                "operator",
                "a declared conformance profile is not bound",
                TOPOLOGY,
                "/conformance/profile_refs",
                repair="pass --conformance-root and --conformance-revision",
            )
        elif gate not in RESTATED and not (self.index_broken and gate in CONTRACT_GATES):
            site, pointer = GATE_SITE.get(gate, (TOPOLOGY, "/"))
            self.fail(gate, "expression", "the native gate is false", site, pointer)

    def residual(self, residual: dict[str, Any]) -> None:
        kind = str(residual.get("kind"))
        parts = (f"{k}={v}" for k, v in sorted(residual.items()) if isinstance(v, str))
        detail = ", ".join(p for p in parts if not p.startswith("kind="))[:240]
        if kind in WORKFLOW_DEFECTS:
            self.fail(
                "WORKFLOW_NOT_EXECUTABLE",
                "expression",
                f"{WORKFLOW_DEFECTS[kind]}: {detail}",
                WORKFLOW,
                repair="state it as typed states, transitions and names",
            )
        else:
            self.result.pending.append({"obligation": kind, "detail": detail})

    def closure(self, row: dict[str, Any], code: str, detail: str) -> None:
        refusals = (row.get("diagnostics") or {}).get("refusals")
        if not refusals:
            self.fail(code, "expression", detail, TOPOLOGY, "/conformance")
        # When this compiler cannot realize the binding, its other complaints come from a path
        # it cannot finish. Acting on them would put false declarations into a sound pack.
        unsupported = any(str(r.get("field")).startswith("l9.binding/") for r in refusals or [])
        for refusal in refusals or []:
            code, field, detail = (str(refusal.get(k)) for k in ("code", "field", "detail"))
            if refusal.get("stage") == "product_gate":
                continue  # the product_build and contract_index rows carry these
            if self.awaits_code(code, field, detail):
                self.result.pending.append({"obligation": f"{code}:{field}", "detail": detail})
            elif unsupported:
                self.fail(
                    "COMPILER_CAPABILITY_GAP",
                    "compiler",
                    f"{field}: {detail}",
                    TOPOLOGY,
                    "/build",
                    step=9,
                    repair=f"select a {COMPILER} revision that realizes this binding",
                )
            else:
                self.fail(code, "expression", f"{field}: {detail}", TOPOLOGY, "/conformance")

    def awaits_code(self, code: str, field: str, detail: str) -> bool:
        """True only when a refusal is about declared code that is not written yet.

        Three native codes can mean that, and each is confirmed against the pack's own files:
        when the named file is present, or the code is any other, the refusal is a defect.
        """
        base = self.pack.root / self.pack.source
        if code == "driver_module_unresolved":
            repository = self.pack.roots.get(REPOSITORY) or {}
            structure = repository.get("repository_structure") or {}
            module = str(structure.get("conformance_driver")).split(":")[0]
            return not any(base.rglob(module.replace(".", "/") + ".py"))
        declared: dict[str, str] = {}
        for document in self.pack.visible.values():
            for entry in fidelity.mappings(document):
                for key in ("port_ref", "adapter_ref", "control_ref", "observation_ref"):
                    if isinstance(entry.get("implementation_ref"), str) and entry.get(key):
                        declared[str(entry[key])] = coordinate_path(entry)
        if code == HARNESS_CODE_RULE:
            named = set(detail.split()) & set(declared.values())
            return bool(named) and not any((base / path).exists() for path in named)
        if code != "implementation_not_realizable":
            return False
        topology = self.pack.roots.get(TOPOLOGY) or {}
        for operation in public_operations(topology):
            for port in (topology.get("ports") or {}).get("inbound") or []:
                if port.get("capability_ref") == operation.get("capability_ref"):
                    declared.setdefault(str(operation.get("id")), coordinate_path(port))
        return field in declared and not (base / declared[field]).exists()


def coordinate_path(entry: dict[str, Any]) -> str:
    return str(entry.get("implementation_ref")).split("::")[0]


def record_review(args: argparse.Namespace, digest: str) -> dict[str, Any]:
    """State 5: note a review bound to these bytes. Who reviewed cannot be proved here."""
    if not args.architecture_review:
        return {"recorded": False}
    path = external_evidence_path(args.pack, args.architecture_review)
    review = json.loads(path.read_text(encoding="utf-8"))
    return {
        "recorded": review.get("pack_digest") == digest and bool(review.get("reviewer")),
        "reviewer": review.get("reviewer"),
        "verdict": review.get("verdict"),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def qualify(args: argparse.Namespace) -> dict[str, Any]:
    args.pack = Path(args.pack).resolve()
    result = Qualification()
    compiler = select_compiler(args)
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
    return {
        "schema": REPORT,
        "skill": {"name": SKILL.name, "version": skill_version()},
        "outcome": outcome,
        "pack_digest": digest,
        "compiler": compiler,
        "architecture_decision": decision,
        "qualification": states,
        "findings": [f.record() for f in findings],
        "awaiting_realization": result.pending,
        "limits": "The states are separate and none proves another. This is not a compilation, "
        "conformance, admission or authority receipt, and it cannot prove that a donor or a "
        "reviewer is authentic.",
    }


def skill_version() -> str:
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    return str((yaml.safe_load(text.split("---")[1]).get("metadata") or {}).get("version"))


def requirements(args: argparse.Namespace) -> dict[str, Any]:
    """The live contracts a producer writes against, read from their owners every time."""
    compiler = select_compiler(args)
    if compiler is None or not args.authority_root:
        raise RuntimeError("requirements need --compiler-root and --authority-root")
    ledgers = fidelity.Authority.read(Path(args.authority_root), compiler["authority_revision"])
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
        "acceptance_fixtures": read["semantics/fixture_ir.schema.yaml"]["properties"],
        "harness_surface": read["semantics/harness_surface.schema.yaml"]["properties"],
    }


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
    check.add_argument("--out", help="write the report here, outside the pack")
    asks = commands.add_parser("requirements")
    asks.add_argument("--kind")
    for command in (check, asks):
        command.add_argument("--compiler-root", default=os.environ.get("L9_SEMANTIC_COMPILER_SRC"))
        command.add_argument("--authority-root", default=os.environ.get("L9_AUTHORITY_ROOT"))
    commands.add_parser("rebind").add_argument("pack")
    return parser


def main() -> int:
    args = arguments().parse_args()
    out = getattr(args, "out", None)
    try:
        if args.command == "rebind":
            document = fidelity.rebind(Path(args.pack).resolve())
        elif args.command == "requirements":
            document = requirements(args)
        elif out and Path(out).resolve().is_relative_to(Path(args.pack).resolve()):
            raise ValueError("--out must be outside the pack it describes")
        else:
            document = qualify(args)
    except (OSError, RuntimeError, ValueError, yaml.YAMLError) as exc:
        print(json.dumps({"outcome": "NOT_RUN", "reason": str(exc)}, indent=2))
        return 3
    text = json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False, default=str)
    if out:
        Path(out).write_text(text + "\n", encoding="utf-8")
    print(text)
    codes = {"REPAIR_REQUIRED": 2, "BLOCKED_ON_OWNER": 3}
    return codes.get(str(document.get("outcome")), 0)


if __name__ == "__main__":
    sys.exit(main())
