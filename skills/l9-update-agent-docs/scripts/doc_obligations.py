"""Compile repository documentation topology into first-class obligation objects."""

from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path
from typing import Any

from doc_policy import (
    LLM_SURFACE_ID,
    OBLIGATION_SCHEMA,
    resolve_selectors,
    schema_errors,
    selector_paths,
)
from generate_module_readmes import discover_module_paths, load_config, spec_for_path

OBLIGATION_ID = "l9.repo-docs.obligation.v1"


def _hash(*parts: str, size: int = 16) -> str:
    payload = "\0".join(parts).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:size]


def _evidence_id(kind: str, value: str) -> str:
    return f"ev-{_hash(kind, value, size=12)}"


def _literal_selector(selectors: list[str]) -> str | None:
    return next((item for item in selectors if not any(char in item for char in "*?[")), None)


def source_changes_for_surface(
    policy: dict[str, Any], impact: dict[str, Any], surface: str
) -> tuple[list[str], list[str]]:
    rules: list[str] = []
    paths: set[str] = set()
    for name, changed in impact.get("matched_rules", {}).items():
        if surface in policy["impact_rules"][name]["surfaces"]:
            rules.append(name)
            paths.update(changed)
    return sorted(rules), sorted(paths)


def semantic_source_digest(
    root: Path,
    policy: dict[str, Any],
    impact: dict[str, Any],
    required_surfaces: list[str],
) -> tuple[str | None, list[str]]:
    active_rules: set[str] = set()
    for surface in required_surfaces:
        active_rules.update(policy["semantic_harvest"]["activation"].get(surface, []))
    paths = sorted(
        {path for rule in active_rules for path in impact.get("matched_rules", {}).get(rule, [])}
    )
    if not paths:
        return None, []
    digest = hashlib.sha256()
    for rel in paths:
        digest.update(rel.encode("utf-8") + b"\0")
        path = root / rel
        digest.update(path.read_bytes() if path.is_file() else b"<deleted>")
        digest.update(b"\0")
    return digest.hexdigest(), paths


def _module_targets(
    root: Path,
    policy: dict[str, Any],
    changed: list[str],
) -> list[dict[str, Any]]:
    del policy
    config = load_config(root)
    targets: dict[str, dict[str, Any]] = {}
    for prefix in discover_module_paths(root, config):
        spec = spec_for_path(prefix, config)
        if spec.get("skip"):
            continue
        hits = sorted(path for path in changed if path == prefix or path.startswith(prefix + "/"))
        if not hits:
            continue
        target = f"{prefix}/README.md"
        targets[target] = {
            "kind": "generated_file",
            "path": target,
            "selector": f"module:{prefix}",
            "present": (root / target).is_file(),
            "source_changes": hits,
        }
    return [targets[key] for key in sorted(targets)]


def _generic_targets(
    root: Path,
    surface: str,
    spec: dict[str, Any],
    *,
    llm_enabled: bool,
) -> list[dict[str, Any]]:
    paths = selector_paths(root, resolve_selectors(root, spec))
    if paths:
        kind = "external" if spec["create_policy"] == "external_only" else "file"
        return [{"kind": kind, "path": path, "selector": path, "present": True} for path in paths]
    if surface == LLM_SURFACE_ID and not llm_enabled:
        return [{"kind": "surface", "path": None, "selector": LLM_SURFACE_ID, "present": False}]
    if spec["requirement"] == "conditional" and spec["create_policy"] in {
        "never",
        "external_only",
    }:
        return [{"kind": "surface", "path": None, "selector": None, "present": False}]
    literal = _literal_selector(spec["selectors"])
    kind = "external" if spec["create_policy"] == "external_only" else "file"
    return [{"kind": kind, "path": literal, "selector": literal, "present": False}]


def _changed_external_targets(root: Path, changed: list[str]) -> list[dict[str, Any]]:
    """Preserve exact changed external-owner targets, including deletions.

    Selector discovery is intentionally current-worktree based.  An external
    contract removed in the evaluated delta therefore needs the change list as
    its durable target source; otherwise a deletion becomes invisible before
    the specialist owner can receive a handoff.
    """
    return [
        {
            "kind": "external",
            "path": path,
            "selector": path,
            "present": (root / path).is_file(),
        }
        for path in sorted(set(changed))
    ]


def _execution(spec: dict[str, Any], applicable: bool) -> tuple[str, str | None]:
    if not applicable:
        return "none", None
    if spec["create_policy"] == "generator_owned":
        return "generator", spec.get("generator")
    if spec["authority_class"] == "specialist":
        return "specialist", spec.get("generator")
    if spec["create_policy"] == "external_only" or spec["authority_class"] == "external":
        return "external", spec.get("generator")
    return "owner_native", spec.get("generator")


def _action(spec: dict[str, Any], target: dict[str, Any], applicable: bool) -> tuple[str, str]:
    if not applicable:
        return "NO_ACTION", "NONE"
    if spec["create_policy"] == "generator_owned":
        return "REGENERATE", "OWNER_NATIVE"
    if spec["create_policy"] == "external_only":
        return "HANDOFF", "EXTERNAL_OWNER"
    if not target["present"] and spec["create_policy"] in {"create_if_absent", "create_if_enabled"}:
        return "CREATE", "OWNER_NATIVE"
    return "REFRESH", "OWNER_NATIVE"


def _target_applicable(
    surface: str,
    spec: dict[str, Any],
    target: dict[str, Any],
    *,
    llm_enabled: bool,
) -> bool:
    if surface == LLM_SURFACE_ID and not llm_enabled:
        return False
    if target.get("path") is None:
        return False
    if (
        not target["present"]
        and spec["requirement"] == "conditional"
        and spec["create_policy"]
        in {
            "never",
            "external_only",
        }
    ):
        return False
    return True


def _validation_result(
    name: str,
    status: str,
    detail: str,
    evidence_ids: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "name": name,
        "status": status,
        "evidence_ids": sorted(set(evidence_ids or [])),
        "detail": detail,
    }


ADMISSION_EVIDENCE_SOURCE = "l9-update-agent-docs/doc_owned_write"


def _admission_evidence(admission: str, supports: str) -> dict[str, Any]:
    value = f"admission:{admission}"
    return {
        "id": _evidence_id("admission", value),
        "type": "validation",
        "source": ADMISSION_EVIDENCE_SOURCE,
        "locator": {"kind": "value", "value": value},
        "epistemic": "CONFIRMED",
        "supports": supports,
    }


def _byte_identity_evidence(evidence: list[dict[str, Any]]) -> list[str]:
    """Evidence ids proving the owner render was byte-identical to the target."""
    return [
        row["id"]
        for row in evidence
        if row["type"] == "validation"
        and row["source"] == ADMISSION_EVIDENCE_SOURCE
        and row["supports"] == "target_freshness"
    ]


def build_obligations(
    root: Path,
    policy: dict[str, Any],
    impact: dict[str, Any],
    revision: dict[str, Any],
    *,
    llm_enabled: bool,
    run_mutations: list[str],
    semantic_required: list[str],
    module_capability: dict[str, Any],
    owned_admissions: dict[str, str] | None = None,
    target_admissions: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Compile obligations. ``owned_admissions`` maps a skill-owned surface
    (llm_txt, filetree) to the owned-write admission observed this run:
    ``preserve`` (unowned target left in place) becomes a terminal PRESERVED
    obligation, as does ``compiled`` (the Semantic Compiler owns the target);
    ``unchanged`` (render byte-identical to the target) carries
    freshness evidence so validation can close it. Every other admission keeps
    strict refresh validation."""
    owned_admissions = dict(owned_admissions or {})
    target_admissions = dict(target_admissions or {})
    _ = run_mutations
    impacted = set(impact.get("impacted_surfaces", []))
    for surface, spec in policy["surfaces"].items():
        if spec["requirement"] == "required" and not selector_paths(
            root, resolve_selectors(root, spec)
        ):
            impacted.add(surface)
    obligations: list[dict[str, Any]] = []
    for surface in sorted(impacted):
        spec = policy["surfaces"][surface]
        rules, source_changes = source_changes_for_surface(policy, impact, surface)
        basis = "changed_files" if source_changes else "baseline"
        if surface == "module_readmes":
            module_changes = impact.get("matched_rules", {}).get("module_implementation_change", [])
            targets = _module_targets(root, policy, module_changes)
            if not targets:
                targets = [
                    {
                        "kind": "surface",
                        "path": None,
                        "selector": "no_configured_subsystem_target",
                        "present": False,
                        "source_changes": module_changes,
                    }
                ]
        else:
            targets = _generic_targets(root, surface, spec, llm_enabled=llm_enabled)
        if surface == "adrs" and source_changes:
            targets = _changed_external_targets(root, source_changes)
        for target in targets:
            local_sources = sorted(set(target.get("source_changes", source_changes)))
            applicable = _target_applicable(surface, spec, target, llm_enabled=llm_enabled)
            if surface == "module_readmes" and target.get("path") is None:
                applicable = False
            if surface == "adrs" and target.get("path") in source_changes:
                # An active deletion has no current-worktree file, but it is
                # still a real architecture decision change and must reach
                # the ADR owner as a handoff rather than becoming invisible.
                applicable = True
            execution_mode, executor = _execution(spec, applicable)
            action_type, action_mode = _action(spec, target, applicable)
            semantic = surface in semantic_required and applicable
            if semantic:
                action_mode = "SEMANTICALLY_QUALIFIED"
            evidence: list[dict[str, Any]] = []
            for rule in rules:
                value = f"impact_rules.{rule}"
                evidence.append(
                    {
                        "id": _evidence_id("rule", value),
                        "type": "topology",
                        "source": "skills/l9-update-agent-docs/references/doc-surface-policy.yaml",
                        "locator": {"kind": "rule", "value": value},
                        "epistemic": "CONFIRMED",
                        "supports": "trigger",
                    }
                )
            for path in local_sources:
                evidence.append(
                    {
                        "id": _evidence_id("change", path),
                        "type": "change",
                        "source": "git_diff",
                        "locator": {"kind": "path", "value": path},
                        "epistemic": "CONFIRMED",
                        "supports": "trigger",
                    }
                )
            target_value = target.get("path") or f"surface:{surface}"
            evidence.append(
                {
                    "id": _evidence_id("target", target_value),
                    "type": "target",
                    "source": "repository",
                    "locator": {
                        "kind": "path" if target.get("path") else "value",
                        "value": target_value,
                    },
                    "epistemic": "CONFIRMED",
                    "supports": "target_resolution",
                }
            )
            evidence.append(
                {
                    "id": _evidence_id("revision", revision["tested_revision_sha"]),
                    "type": "revision",
                    "source": "git",
                    "locator": {"kind": "sha", "value": revision["tested_revision_sha"]},
                    "epistemic": "CONFIRMED",
                    "supports": "source_revision",
                }
            )
            required_validation = ["target_freshness"] if applicable else []
            results: list[dict[str, Any]] = []
            if surface == "module_readmes" and applicable:
                required_validation.append("owner_capability")
                cap_status = module_capability["status"]
                cap_ev = _evidence_id("capability", cap_status)
                evidence.append(
                    {
                        "id": cap_ev,
                        "type": "capability",
                        "source": "l9-update-agent-docs",
                        "locator": {"kind": "value", "value": cap_status},
                        "epistemic": "CONFIRMED",
                        "supports": "owner_capability",
                    }
                )
                results.append(
                    _validation_result(
                        "owner_capability",
                        "PASS" if cap_status == "AVAILABLE" else "BLOCKED",
                        f"module README capability is {cap_status}",
                        [cap_ev],
                    )
                )
            if semantic:
                required_validation.append("semantic_qualification")
            path_admission = target_admissions.get(str(target.get("path") or ""))
            admission = (
                path_admission
                if path_admission is not None
                else owned_admissions.get(surface)
                if applicable and not semantic
                else None
            )
            qualification: dict[str, Any]
            if not applicable:
                lifecycle = {
                    "status": "NOT_APPLICABLE",
                    "reason": "surface has no applicable target for this change",
                    "terminal": True,
                }
                qualification = {
                    "kind": "deterministic",
                    "status": "NOT_REQUIRED",
                    "semantic_owner": None,
                    "harvest_target": None,
                    "harvest_request_id": None,
                    "concept_ids": [],
                }
            elif admission in {"preserve", "compiled"}:
                action_type = "PRESERVE"
                evidence.append(_admission_evidence(admission, "preservation"))
                lifecycle = {
                    "status": "PRESERVED",
                    "reason": (
                        "l9-semantic-compiler owns this document; change its declared source "
                        "and regenerate it"
                        if admission == "compiled"
                        else "existing target is unowned (no generator marker); "
                        "the skill preserved it instead of overwriting"
                    ),
                    "terminal": True,
                }
                qualification = {
                    "kind": "deterministic",
                    "status": "QUALIFIED",
                    "semantic_owner": None,
                    "harvest_target": None,
                    "harvest_request_id": None,
                    "concept_ids": [],
                }
            elif admission in {"create", "refresh", "unchanged"}:
                if admission == "create":
                    action_type = "CREATE"
                evidence.append(_admission_evidence(admission, "target_freshness"))
                reason = (
                    "owner render is byte-identical to the target at this revision"
                    if admission == "unchanged"
                    else f"owned-write admission {admission}"
                )
                lifecycle = {
                    "status": "SATISFIED",
                    "reason": reason,
                    "terminal": False,
                }
                qualification = {
                    "kind": "deterministic",
                    "status": "QUALIFIED",
                    "semantic_owner": None,
                    "harvest_target": None,
                    "harvest_request_id": None,
                    "concept_ids": [],
                }
            elif semantic:
                lifecycle = {
                    "status": "AWAITING_QUALIFICATION",
                    "reason": "semantic Harvest evidence required",
                    "terminal": False,
                }
                qualification = {
                    "kind": "semantic",
                    "status": "AWAITING",
                    "semantic_owner": policy["semantic_harvest"]["owner"],
                    "harvest_target": policy["semantic_harvest"]["destinations"].get(surface),
                    "harvest_request_id": None,
                    "concept_ids": [],
                }
            elif action_type == "HANDOFF":
                lifecycle = {
                    "status": "HANDOFF_REQUIRED",
                    "reason": "specialist or external owner action required",
                    "terminal": False,
                }
                qualification = {
                    "kind": "deterministic",
                    "status": "QUALIFIED",
                    "semantic_owner": None,
                    "harvest_target": None,
                    "harvest_request_id": None,
                    "concept_ids": [],
                }
            else:
                lifecycle = {
                    "status": "OPEN",
                    "reason": "owner target has not been refreshed in this change set",
                    "terminal": False,
                }
                qualification = {
                    "kind": "deterministic",
                    "status": "QUALIFIED",
                    "semantic_owner": None,
                    "harvest_target": None,
                    "harvest_request_id": None,
                    "concept_ids": [],
                }
            obligation = {
                "schema": OBLIGATION_ID,
                "obligation_id": "docobl-"
                + _hash(
                    surface, str(target.get("path")), *local_sources, revision["source_head_sha"]
                ),
                "surface": surface,
                "target": {
                    "kind": target["kind"],
                    "path": target.get("path"),
                    "selector": target.get("selector"),
                    "present": bool(target.get("present")),
                },
                "owner": {
                    "id": spec["owner"],
                    "authority_class": spec["authority_class"],
                    "execution_mode": execution_mode,
                    "executor": executor,
                },
                "trigger": {"rules": rules, "source_changes": local_sources, "basis": basis},
                "revision": dict(revision),
                "qualification": qualification,
                "required_action": {
                    "type": action_type,
                    "mode": action_mode,
                    "owner": spec["owner"],
                    "executor": executor,
                },
                "evidence": evidence,
                "lifecycle": lifecycle,
                "validation": {"required": sorted(set(required_validation)), "results": results},
                "blockers": [],
            }
            if (
                surface == "module_readmes"
                and applicable
                and module_capability["status"] in {"PARTIAL", "BLOCKED"}
            ):
                obligation["lifecycle"] = {
                    "status": "BLOCKED",
                    "reason": f"owner capability is {module_capability['status']}",
                    "terminal": False,
                }
                obligation["blockers"] = [
                    f"module README owner capability is {module_capability['status']}"
                ]
            errors = schema_errors(obligation, OBLIGATION_SCHEMA)
            if errors:
                raise ValueError("invalid compiled obligation: " + "; ".join(errors))
            obligations.append(obligation)
    return sorted(obligations, key=lambda row: (row["surface"], str(row["target"]["path"])))


def apply_semantic_resolutions(
    obligations: list[dict[str, Any]],
    semantic: dict[str, Any],
    *,
    changed_files: list[str],
    run_mutations: list[str],
) -> list[dict[str, Any]]:
    _ = (changed_files, run_mutations)
    by_surface = semantic.get("concepts_by_surface", {})
    request_id = (semantic.get("request") or {}).get("request_id")
    for obligation in obligations:
        if obligation["qualification"]["kind"] != "semantic":
            continue
        surface = obligation["surface"]
        if semantic.get("status") in {"BLOCKED", "FAIL"}:
            obligation["qualification"]["status"] = "BLOCKED"
            obligation["lifecycle"] = {
                "status": "BLOCKED",
                "reason": "semantic Harvest evidence failed admission",
                "terminal": False,
            }
            obligation["blockers"] = sorted(set(semantic.get("blockers", [])))
            continue
        concepts = by_surface.get(surface, [])
        if not concepts:
            continue
        obligation["qualification"]["status"] = "QUALIFIED"
        obligation["qualification"]["harvest_request_id"] = request_id
        obligation["qualification"]["concept_ids"] = sorted(
            {str(item["concept_id"]) for item in concepts}
        )
        actions = {item["action"] for item in concepts}
        for concept in concepts:
            for item in concept.get("evidence", []):
                locator = item.get("locator") or {}
                value = str(locator.get("value") or item.get("id") or concept["concept_id"])
                evidence = {
                    "id": f"harvest-{item.get('id') or _hash(value, size=10)}",
                    "type": "harvest",
                    "source": str(item.get("source") or "harvest.json"),
                    "locator": {
                        "kind": "path" if locator.get("kind") == "path_lines" else "value",
                        "value": value,
                    },
                    "epistemic": "CONFIRMED",
                    "supports": f"semantic_qualification:{concept['concept_id']}",
                }
                if evidence["id"] not in {row["id"] for row in obligation["evidence"]}:
                    obligation["evidence"].append(evidence)
        if actions == {"PRESERVE"}:
            obligation["required_action"]["type"] = "PRESERVE"
            obligation["lifecycle"] = {
                "status": "PRESERVED",
                "reason": "Harvest found beneficiary semantics stronger; no mutation required",
                "terminal": True,
            }
            continue
        if actions == {"HANDOFF"}:
            obligation["required_action"]["type"] = "HANDOFF"
            obligation["required_action"]["mode"] = "EXTERNAL_OWNER"
        elif "RECONCILE" in actions:
            obligation["required_action"]["type"] = "RECONCILE"
        elif obligation["required_action"]["type"] != "CREATE":
            obligation["required_action"]["type"] = "REFRESH"
        if obligation["required_action"]["type"] == "HANDOFF":
            obligation["lifecycle"] = {
                "status": "HANDOFF_REQUIRED",
                "reason": "Harvest qualified a specialist-owner handoff",
                "terminal": False,
            }
        else:
            obligation["lifecycle"] = {
                "status": "OPEN",
                "reason": "Harvest qualified the obligation; owner target still requires action",
                "terminal": False,
            }
    return obligations


def validate_and_close_obligations(
    obligations: list[dict[str, Any]],
    *,
    changed_files: list[str],
    run_mutations: list[str],
) -> list[dict[str, Any]]:
    touched = set(changed_files) | set(run_mutations)
    for obligation in obligations:
        lifecycle = obligation["lifecycle"]
        if lifecycle["status"] in {"NOT_APPLICABLE", "PRESERVED", "BLOCKED"}:
            continue
        existing = {row["name"]: row for row in obligation["validation"]["results"]}
        target = obligation["target"]["path"]
        if "target_freshness" in obligation["validation"]["required"]:
            identity_ids = _byte_identity_evidence(obligation["evidence"])
            if obligation["required_action"]["type"] in {"NO_ACTION", "PRESERVE"}:
                existing["target_freshness"] = _validation_result(
                    "target_freshness", "NotApplicable", "no target mutation required"
                )
            elif identity_ids:
                existing["target_freshness"] = _validation_result(
                    "target_freshness",
                    "PASS",
                    "owner render is byte-identical to the target",
                    identity_ids,
                )
            else:
                harvest_ids = [
                    row["id"] for row in obligation["evidence"] if row["type"] == "harvest"
                ]
                if obligation["qualification"]["status"] == "QUALIFIED" and harvest_ids:
                    existing["target_freshness"] = _validation_result(
                        "target_freshness",
                        "PASS",
                        "admitted Harvest resolution",
                        harvest_ids,
                    )
                else:
                    existing["target_freshness"] = _validation_result(
                        "target_freshness",
                        "UNKNOWN",
                        "no owned-write admission or admitted Harvest resolution",
                    )
        if "semantic_qualification" in obligation["validation"]["required"]:
            qualified = obligation["qualification"]["status"] == "QUALIFIED"
            harvest_ids = [row["id"] for row in obligation["evidence"] if row["type"] == "harvest"]
            existing["semantic_qualification"] = _validation_result(
                "semantic_qualification",
                "PASS" if qualified else "UNKNOWN",
                "qualified by admitted Harvest evidence"
                if qualified
                else "semantic qualification missing",
                harvest_ids,
            )
        obligation["validation"]["results"] = [existing[name] for name in sorted(existing)]
        statuses = {
            row["status"]
            for row in obligation["validation"]["results"]
            if row["name"] in obligation["validation"]["required"]
        }
        if "BLOCKED" in statuses or "FAIL" in statuses:
            obligation["lifecycle"] = {
                "status": "BLOCKED",
                "reason": "required validation blocked or failed",
                "terminal": False,
            }
            continue
        if obligation["required_action"]["type"] == "HANDOFF" and target not in touched:
            continue
        if statuses and statuses.issubset({"PASS", "NotApplicable"}):
            obligation["lifecycle"] = {
                "status": "CLOSED",
                "reason": "required owner action and validation are evidenced",
                "terminal": True,
            }
        elif lifecycle["status"] == "SATISFIED":
            obligation["lifecycle"] = {
                "status": "VALIDATED",
                "reason": "owner action observed but required validation remains incomplete",
                "terminal": False,
            }
        errors = schema_errors(obligation, OBLIGATION_SCHEMA)
        if errors:
            obligation["lifecycle"] = {
                "status": "BLOCKED",
                "reason": "obligation failed canonical schema validation",
                "terminal": False,
            }
            obligation["blockers"] = sorted(set(obligation["blockers"] + errors))
    return obligations


def summarize_obligations(obligations: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(row["lifecycle"]["status"] for row in obligations)
    terminal = sum(1 for row in obligations if row["lifecycle"]["terminal"])
    return {
        "total": len(obligations),
        "terminal": terminal,
        "open": len(obligations) - terminal,
        "blocked": counts.get("BLOCKED", 0),
        "awaiting_qualification": counts.get("AWAITING_QUALIFICATION", 0),
        "by_status": dict(sorted(counts.items())),
    }


def status_from_obligations(obligations: list[dict[str, Any]]) -> str:
    if any(row["lifecycle"]["status"] == "BLOCKED" for row in obligations):
        return "BLOCKED"
    if any(not row["lifecycle"]["terminal"] for row in obligations):
        return "PARTIAL"
    return "PASS"
