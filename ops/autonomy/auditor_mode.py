#!/usr/bin/env python3
"""Auditor mode — opt-in, session-bound binding of the auditor execution and PR-audit projections.

Binds l9.projection/auditor-execution@2 (Quantum-L9/.github v3.55.0, ADR-046, successor of the
ADR-043 @1: the invariants, contracts and authority model that govern an independent audit,
including L9-AUDIT-001 and l9.contract/independent-audit@1) through
governance/authority-bindings/auditor-execution.yaml,
and l9.projection/pr-audit@1 through its existing binding
skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml. Each is judged by the
verifier its binding declares. It invokes no skill and grants no permission.

The contract's ``methodology`` block names the one audit methodology an ACTIVE session executes
through (skills/l9-pr-audit, profiles swarm-auditor and deep-audit). An ACTIVE status carries it
as ``methodology`` so the session reads it instead of guessing; the mode still invokes nothing,
and ACTIVE is not evidence that the methodology ran (ops/autonomy/audit_verdict.py
``evidence_class`` decides that from a cited, re-verified bundle).

Contract: governance/auditor-mode/MODE.yaml (`l9.cursor-governance.auditor-mode/v1`).
State: <workspace>/.l9/auditor-mode/session.json (`l9.auditor-mode-session/v1`).
Entrypoint: commands/auditor.md. The implementation is ops/autonomy/projection_mode.py.

The auditor-execution binding shares the coding-agent binding's schema, whose declared status
reader (ops/scripts/coding_projection_status.py) reads one fixed binding, the coding agent's.
Run through ``projection_mode.run_verifier`` it therefore returned the coding agent's verdict
for the auditor binding: a wrong auditor digest was still ADMITTED_AND_CURRENT (scu-2026-12
G1). ``verify`` below runs that same classifier pointed at the binding it is asked about, and a
verdict naming any other profile is BLOCKED. The rebind to @2 keeps that protection unchanged:
``held_to_its_profile`` compares against the binding's own ``upstream.profile_ref``, so a verdict
for @1, for the coding agent's profile or for any other ref is still BLOCKED.
projection_mode.py itself stays unchanged (its byte-identity is guarded by
test_projection_mode_reuse.py and test_lcto_pec_mode.py).

Commands: on | off | status. Exit codes: 0 ACTIVE or OFF, 3 BLOCKED, 1 REJECTED or STALE.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import projection_mode  # noqa: E402
from projection_mode import (  # noqa: E402
    ADMITTED,
    REPO,
    SESSION_ENVS,
    ContractError,
    ProjectionMode,
    resolve_session_id,
)


def _status_reader() -> Any:
    root = str(REPO)  # code always loads from this checkout; projection_mode.REPO is data
    if root not in sys.path:
        sys.path.insert(0, root)
    from ops.scripts import coding_projection_status

    return coding_projection_status


def _verifier_core() -> Any:
    """The one shared consumer verifier (l9-coding-agent's verify_canonical_binding.py)."""
    _status_reader()
    from tools.authority.verify_coding_projection import load_verifier

    return load_verifier(REPO)


def _bundle_verifier(reader: Any, spec: Any) -> Any:
    """``verify_bundle`` as the classifier calls it, run under *spec* instead of the coding agent's.

    The shared ``verify_profile_bundle`` does every check (lock, pin, profile class and digest,
    declared sources in order, producer role, each component's bytes, envelope, provenance,
    currency and receipt); only the coding agent's record-level ``invariants`` re-selection,
    which is specific to its profile, is not run.
    """
    core = _verifier_core()

    def verify_bundle(root: Path, bundle: Path, revision: str, _repo_root: Path) -> dict:
        try:
            verified = core.verify_profile_bundle(root, bundle, revision, spec)
        except core.Outcome as outcome:
            detail = f"{outcome.status} {outcome.reason}"
            if outcome.status == "BLOCKED":
                raise reader.Unobserved(detail) from outcome
            raise reader.Rejected(detail) from outcome
        invariants = verified["entries"].get("invariants")
        count = None
        if invariants is not None:
            payload = json.loads((bundle / invariants["path"]).read_text(encoding="utf-8"))
            count = len((payload.get("payload") or {}).get("invariants") or [])
        return {"components": verified["components"], "projected_invariant_count": count}

    return verify_bundle


def _classify(reader: Any, binding_rel: Path, doc: dict[str, Any], root: Path | None) -> dict:
    """The shared coding-projection classifier, judging *binding_rel* and its own bundle.

    The classifier reads its binding path, bundle path and bundle verification from three
    module names; they are pointed at this binding for the one call and restored.
    """
    upstream = doc.get("upstream") or {}
    core = _verifier_core()
    spec = core.ProfileSpec(
        ref=upstream.get("profile_ref"),
        profile_class=upstream.get("profile_class"),
        consumer=upstream.get("profile_consumer"),
    )
    names = ("BINDING_PATH", "BUNDLE_PATH", "verify_bundle")
    saved = {name: getattr(reader, name) for name in names}
    reader.BINDING_PATH = binding_rel
    reader.BUNDLE_PATH = Path(doc["bundle"]["path"])
    reader.verify_bundle = _bundle_verifier(reader, spec)
    try:
        return reader.classify(repo_root=projection_mode.REPO, authority_root=root)
    except Exception as exc:  # noqa: BLE001 - the reader's own CLI reports the same way
        return {"status": "BLOCKED", "detail": f"classifier error: {type(exc).__name__}: {exc}"}
    finally:
        for name, value in saved.items():
            setattr(reader, name, value)


def held_to_its_profile(report: dict[str, Any], expected_ref: str | None) -> dict[str, Any]:
    """A coding-shape verdict counts only for the profile it judged; any other is BLOCKED."""
    if report.get("profile_ref") != expected_ref:
        return {
            "status": "BLOCKED",
            "reason": (
                f"VERIFIER_JUDGED_ANOTHER_BINDING: expected {expected_ref}, "
                f"verifier judged {report.get('profile_ref')}"
            ),
        }
    return projection_mode.coding_verdict(report)


def verify(binding: Path, authority_root: Path | None) -> dict[str, Any]:
    """The binding's own verifier, admitted mode, judging this binding and no other."""
    doc = yaml.safe_load(binding.read_text(encoding="utf-8"))
    if doc.get("schema") != projection_mode.CODING_BINDING_SCHEMA:
        return projection_mode.run_verifier(binding, authority_root)
    ref = (doc.get("upstream") or {}).get("profile_ref")
    bundle = (doc.get("bundle") or {}).get("path")
    try:
        rel = binding.resolve().relative_to(projection_mode.REPO.resolve())
    except ValueError:
        return {"status": "BLOCKED", "reason": f"BINDING_OUTSIDE_REPOSITORY: {binding}"}
    if not isinstance(bundle, str) or not bundle:
        return {"status": "BLOCKED", "reason": f"BINDING_BUNDLE_UNDECLARED: {rel}"}
    for key in ("profile_class", "profile_consumer"):
        if not isinstance((doc.get("upstream") or {}).get(key), str):
            return {"status": "BLOCKED", "reason": f"BINDING_PROFILE_SPEC_UNDECLARED: {key}"}
    reader = _status_reader()
    with projection_mode.authority_main_checkout(authority_root) as pinned:
        report = _classify(reader, rel, doc, pinned)
    return held_to_its_profile(report, ref)


@dataclass(frozen=True, eq=False)
class AuditorMode(ProjectionMode):
    """ProjectionMode("auditor") with a binding-exact verifier and named malformed bindings."""

    def __eq__(self, other: object) -> bool:
        return isinstance(other, ProjectionMode) and other.name == self.name

    def __hash__(self) -> int:
        return hash(("ProjectionMode", self.name))

    def load_contract(self, path: Path | None = None) -> dict[str, Any]:
        path = path or self.contract
        try:
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError):
            doc = None  # the base reports MODE_CONTRACT_UNREADABLE
        selection = (doc.get("selection") or {}) if isinstance(doc, dict) else {}
        for entry in selection.get("projections") or []:
            rel = entry.get("binding") if isinstance(entry, dict) else None
            binding = projection_mode.REPO / rel if isinstance(rel, str) and rel else None
            if binding is None or not binding.is_file():
                continue  # the base reports SELECTION_ENTRY_MALFORMED or BINDING_ABSENT
            try:
                parsed = yaml.safe_load(binding.read_text(encoding="utf-8"))
            except (OSError, yaml.YAMLError) as exc:
                raise ContractError(f"BINDING_MALFORMED: {rel}") from exc
            if not isinstance(parsed, dict):
                raise ContractError(f"BINDING_MALFORMED: {rel}")
            if parsed.get("schema") == projection_mode.CODING_BINDING_SCHEMA:
                # The classifier's own required-field check, so a mapping that lacks a field
                # it needs is malformed here, never a verdict about some other binding.
                reader = _status_reader()
                try:
                    reader.load_binding(binding)
                except reader.Rejected as exc:
                    raise ContractError(f"BINDING_MALFORMED: {rel}: {exc}") from exc
        contract = super().load_contract(path)
        methodology(contract)  # a contract naming an absent methodology is rejected, not ACTIVE
        return contract

    def evaluate(self, workspace: Path, **kwargs: Any) -> dict[str, Any]:
        kwargs.setdefault("verify", verify)
        report = super().evaluate(workspace, **kwargs)
        for item in report.get("load") or []:
            item["digests"] = bundle_digests(item["ref"], kwargs.get("contract_path"), self)
        if report.get("mode") == "ACTIVE":
            contract = yaml.safe_load(
                (kwargs.get("contract_path") or self.contract).read_text(encoding="utf-8")
            )
            report["methodology"] = methodology(contract)
        return report


_PROFILE_KEYS = ("id", "consumer", "procedure", "runtime", "invoked_by")


def methodology(contract: dict[str, Any]) -> dict[str, Any] | None:
    """The audit methodology the contract names, with every path proven present; None when the
    contract declares none (a contract older than the block, or a test fixture).

    Naming only: nothing here runs, routes to or authorizes the skill. A block that names a
    file this checkout does not hold is a ContractError, so the mode is never ACTIVE while
    pointing an auditor at a methodology that is not there.
    """
    block = contract.get("methodology")
    if block is None:
        return None
    profiles = block.get("profiles") if isinstance(block, dict) else None
    if not isinstance(profiles, list) or not profiles:
        raise ContractError("METHODOLOGY_MALFORMED: profiles")
    if block.get("single_methodology") is not True:
        raise ContractError("METHODOLOGY_MALFORMED: single_methodology")
    paths = [block.get("contract"), (block.get("execution_evidence") or {}).get("verifier")]
    for profile in profiles:
        if not isinstance(profile, dict) or not all(
            isinstance(profile.get(key), str) and profile[key] for key in _PROFILE_KEYS
        ):
            raise ContractError("METHODOLOGY_MALFORMED: profile")
        paths += [profile["procedure"], profile["runtime"]]
    for rel in paths:
        if not isinstance(rel, str) or not rel or not (projection_mode.REPO / rel).is_file():
            raise ContractError(f"METHODOLOGY_ABSENT: {rel}")
    return {
        "skill": block.get("skill"),
        "contract": block["contract"],
        "profiles": [{key: profile[key] for key in _PROFILE_KEYS} for profile in profiles],
        "invoked_by_this_mode": False,
        "activation_is_execution_evidence": False,
        "execution_evidence": dict(block["execution_evidence"]),
    }


def bundle_digests(ref: str, contract_path: Path | None, mode: ProjectionMode) -> dict[str, Any]:
    """The digests an admitted bundle's lock records, for citation. Reporting only: by the time
    this runs the binding's verifier has already judged the bundle ADMITTED_AND_CURRENT.

    ``composition`` is None for a profile Quantum-L9/.github composes no view of (for example
    l9.projection/auditor-execution@2, which has no entry in semantics/composition_profiles.yaml).
    """
    contract = yaml.safe_load((contract_path or mode.contract).read_text(encoding="utf-8"))
    (entry,) = [p for p in contract["selection"]["projections"] if p["ref"] == ref]
    doc = yaml.safe_load((projection_mode.REPO / entry["binding"]).read_text(encoding="utf-8"))
    if doc.get("schema") == projection_mode.CODING_BINDING_SCHEMA:
        bundle = doc["bundle"]["path"]
    else:
        bundle = doc["input"]["bundle"]["path"]
    lock = json.loads((projection_mode.REPO / bundle / "bundle.lock.json").read_text("utf-8"))
    composed = lock.get("composed") or {}
    return {
        "bundle_revision": (lock.get("authority") or {}).get("revision"),
        "projection_profile": lock.get("projection_profile"),
        "components": {
            c.get("source_class"): c.get("projection_digest") for c in lock.get("components") or []
        },
        "composition": (
            {"profile": lock.get("composition_profile"), "digest": composed["composition_digest"]}
            if composed.get("composition_digest")
            else None
        ),
    }


MODE = AuditorMode("auditor")
MODE_CONTRACT = MODE.contract
STATE_REL = MODE.state_rel
load_contract = MODE.load_contract
evaluate = MODE.evaluate
request = MODE.request
release = MODE.release
state_path = MODE.state_path
main = MODE.main

__all__ = [
    "ADMITTED",
    "MODE",
    "MODE_CONTRACT",
    "REPO",
    "SESSION_ENVS",
    "STATE_REL",
    "AuditorMode",
    "ContractError",
    "evaluate",
    "held_to_its_profile",
    "load_contract",
    "main",
    "methodology",
    "release",
    "request",
    "resolve_session_id",
    "state_path",
    "verify",
]

if __name__ == "__main__":
    sys.exit(main())


# Qualification run; removed before this merges (see #2410).
