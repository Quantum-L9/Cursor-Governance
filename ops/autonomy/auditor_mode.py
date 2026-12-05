#!/usr/bin/env python3
"""Auditor mode — opt-in, session-bound binding of the auditor execution and PR-audit projections.

Binds l9.projection/auditor-execution@1 (Quantum-L9/.github v3.46.0, ADR-043: the invariants,
contracts and authority model that govern an independent audit, including L9-AUDIT-001 and
l9.contract/independent-audit@1) through governance/authority-bindings/auditor-execution.yaml,
and l9.projection/pr-audit@1 through its existing binding
skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml. Each is judged by the
verifier its binding declares. It invokes no skill and grants no permission.

Contract: governance/auditor-mode/MODE.yaml (`l9.cursor-governance.auditor-mode/v1`).
State: <workspace>/.l9/auditor-mode/session.json (`l9.auditor-mode-session/v1`).
Entrypoint: commands/auditor.md. The implementation is ops/autonomy/projection_mode.py.

The auditor-execution binding shares the coding-agent binding's schema, whose declared status
reader (ops/scripts/coding_projection_status.py) reads one fixed binding, the coding agent's.
Run through ``projection_mode.run_verifier`` it therefore returned the coding agent's verdict
for the auditor binding: a wrong auditor digest was still ADMITTED_AND_CURRENT (scu-2026-12
G1). ``verify`` below runs that same classifier pointed at the binding it is asked about, and a
verdict naming any other profile is BLOCKED. projection_mode.py itself stays unchanged (its
byte-identity is guarded by test_projection_mode_reuse.py and test_lcto_pec_mode.py).

Commands: on | off | status. Exit codes: 0 ACTIVE or OFF, 3 BLOCKED, 1 REJECTED or STALE.
"""

from __future__ import annotations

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
    root = str(projection_mode.REPO)
    if root not in sys.path:
        sys.path.insert(0, root)
    from ops.scripts import coding_projection_status

    return coding_projection_status


def _classify(reader: Any, binding_rel: Path, bundle_rel: Path, root: Path | None) -> dict:
    """The shared coding-projection classifier, judging *binding_rel* and its bundle.

    The classifier reads its binding and bundle paths from two module constants; they are
    pointed at this binding for the one call and restored. No check is added or removed.
    """
    saved = (reader.BINDING_PATH, reader.BUNDLE_PATH)
    reader.BINDING_PATH, reader.BUNDLE_PATH = binding_rel, bundle_rel
    try:
        return reader.classify(repo_root=projection_mode.REPO, authority_root=root)
    except Exception as exc:  # noqa: BLE001 - the reader's own CLI reports the same way
        return {"status": "BLOCKED", "detail": f"classifier error: {type(exc).__name__}: {exc}"}
    finally:
        reader.BINDING_PATH, reader.BUNDLE_PATH = saved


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
    reader = _status_reader()
    with projection_mode.authority_main_checkout(authority_root) as pinned:
        report = _classify(reader, rel, Path(bundle), pinned)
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
        return super().load_contract(path)

    def evaluate(self, workspace: Path, **kwargs: Any) -> dict[str, Any]:
        kwargs.setdefault("verify", verify)
        return super().evaluate(workspace, **kwargs)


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
    "release",
    "request",
    "resolve_session_id",
    "state_path",
    "verify",
]

if __name__ == "__main__":
    sys.exit(main())
