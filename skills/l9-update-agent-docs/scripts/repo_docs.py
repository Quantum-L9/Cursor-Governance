#!/usr/bin/env python3
"""Machine-first Repository Documentation Obligation Compiler."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import yaml
from adr_compile import compile_adr_catalog
from adr_compile import format_findings as format_adr_findings
from compile_semantic_obligations import compile_harvest_evidence
from compiled_docs import compiled_document_state
from consumer_snapshot import build_consumer_snapshot
from doc_change import (
    automatic_changed_scope,
    changed_files_since,
    classify_impact_files,
    impact_analysis,
    probe_module_readme_capability,
    semantic_harvest_required,
    validate_managed_regions,
)
from doc_filetree import FILETREE_SURFACE_ID, FiletreeInventory, build_filetree_state
from doc_llm import (
    LEGACY_FILENAME,
    LLM_MARKER,
    PROJECTION_FILENAME,
    llm_base_url,
    llm_enabled,
    render_llm_txt,
    retire_legacy_llms_txt,
    snapshot_with_compiled_readmes,
    validate_llm_txt,
    write_llm_txt,
)
from doc_obligations import (
    apply_semantic_resolutions,
    build_obligations,
    semantic_source_digest,
    status_from_obligations,
    summarize_obligations,
    validate_and_close_obligations,
)
from doc_owned_write import admit_owned_write
from doc_policy import (
    LEGACY_RECEIPT_V3_SCHEMA,
    LLM_SURFACE_ID,
    RECEIPT_SCHEMA,
    adapter_directives,
    discover_surfaces,
    donor_heading_template_adopted,
    git,
    load_json,
    load_policy,
    pointer_validate_root,
    python_fence_validate_root,
    repository_identity,
    resolve_adapter,
    resolve_under_root,
    schema_errors,
    validate_policy,
)
from doc_root import compile_missing_root_docs
from doc_surface_analysis import assess_surface_obligations
from generate_module_readmes import (
    apply_module_readme_plan,
    compile_repository_readmes,
    plan_module_readmes,
)
from root_contracts import architecture_delta, assess_architecture_index, assess_root_agent_contract

RECEIPT_ID = "l9.repo-docs.receipt.v4"
LEGACY_RECEIPT_ID = "l9.repo-docs.receipt.v3"
PACK = Path(__file__).resolve().parents[1]


def head(root: Path) -> str:
    proc = git(root, "rev-parse", "HEAD")
    return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else "UNKNOWN"


def resolve_sha(root: Path, ref: str | None) -> str | None:
    if not ref:
        return None
    proc = git(root, "rev-parse", f"{ref}^{{commit}}")
    return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None


def revision_identity(
    root: Path,
    *,
    base_ref: str | None,
    source_head_sha: str | None,
    tested_revision_sha: str | None,
    dirty_scope: bool,
) -> dict[str, Any]:
    tested = tested_revision_sha or head(root)
    source = source_head_sha or tested
    if base_ref:
        mode = "worktree_to_head" if base_ref == "HEAD" and dirty_scope else "merge_base_to_head"
    else:
        mode = "snapshot" if source != "UNKNOWN" else "unknown"
    return {
        "repository": repository_identity(root),
        "base_ref": base_ref,
        "base_sha": resolve_sha(root, base_ref),
        "source_head_sha": source,
        "tested_revision_sha": tested,
        "comparison_mode": mode,
    }


def build_harvest_request(
    repository: str, surfaces: list[str], semantic_digest: str
) -> dict[str, Any]:
    target = ",".join(surfaces)
    digest = hashlib.sha256(f"{repository}:{semantic_digest}:{target}".encode()).hexdigest()[:12]
    return {
        "request_id": f"repo-docs-{digest}",
        "donor": repository,
        "beneficiary": repository,
        "harvest_target": f"repo-docs:{target}",
        "access_mode": "read-only",
        "depth": "standard",
        "brief": False,
    }


def _harvest_candidates(changed_files: list[str]) -> list[str]:
    return sorted(
        path
        for path in changed_files
        if Path(path).name == "harvest.json" or path.endswith(".harvest.json")
    )


def _harvest_binding_errors(
    harvest: dict[str, Any],
    *,
    repository: str,
    required_surfaces: list[str],
    semantic_digest: str,
) -> list[str]:
    errors: list[str] = []
    expected_target = f"repo-docs:{','.join(required_surfaces)}"
    request = harvest.get("request") if isinstance(harvest.get("request"), dict) else {}
    if request.get("harvest_target") != expected_target:
        actual_target = request.get("harvest_target")
        errors.append(
            f"harvest target mismatch: expected {expected_target!r}, got {actual_target!r}"
        )
    raw_source = harvest.get("source_identity")
    source = raw_source if isinstance(raw_source, dict) else {}
    binding = source.get("repo_docs") if isinstance(source.get("repo_docs"), dict) else {}
    if binding.get("repository") != repository:
        errors.append("harvest repo_docs.repository does not match evaluated repository")
    if binding.get("semantic_source_digest") != semantic_digest:
        errors.append("harvest semantic_source_digest does not match current semantic source files")
    if sorted(binding.get("required_surfaces") or []) != sorted(required_surfaces):
        errors.append("harvest required_surfaces do not match current semantic obligations")
    return errors


def semantic_harvest_state(
    root: Path,
    policy: dict[str, Any],
    impact: dict[str, Any],
    changed_files: list[str],
    harvest_path: str | None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    required = semantic_harvest_required(policy, impact, root)
    semantic_digest, source_paths = semantic_source_digest(root, policy, impact, required)
    state: dict[str, Any] = {
        "owner": policy["semantic_harvest"]["owner"],
        "status": "NotApplicable",
        "required_surfaces": required,
        "input": None,
        "discovered": False,
        "request": None,
        "semantic_source_digest": semantic_digest,
        "source_paths": source_paths,
        "blockers": [],
    }
    if not required:
        return state, None
    if semantic_digest is None:
        state.update(status="BLOCKED", blockers=["semantic source digest could not be derived"])
        return state, None
    repository = repository_identity(root)
    state["request"] = build_harvest_request(repository, required, semantic_digest)
    candidates = [harvest_path] if harvest_path else _harvest_candidates(changed_files)
    candidates = [item for item in candidates if item]
    if not candidates:
        state.update(status="PARTIAL")
        state["blockers"] = [
            "semantic Harvest required but no bound harvest.json was supplied or changed"
        ]
        return state, None
    admitted: list[tuple[str, dict[str, Any], dict[str, Any]]] = []
    rejected: list[str] = []
    schema_path = (PACK / policy["semantic_harvest"]["input_schema"]).resolve()
    for rel in candidates:
        target = resolve_under_root(root, rel)
        if target is None or not target.is_file():
            rejected.append(f"{rel}: harvest input is missing or escapes repository root")
            continue
        try:
            harvest = load_json(target)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            rejected.append(f"{rel}: {exc}")
            continue
        binding_errors = _harvest_binding_errors(
            harvest,
            repository=repository,
            required_surfaces=required,
            semantic_digest=semantic_digest,
        )
        if binding_errors:
            rejected.extend(f"{rel}: {item}" for item in binding_errors)
            continue
        compiled = compile_harvest_evidence(
            harvest,
            required,
            policy["semantic_harvest"]["destinations"],
            schema_path,
            accepted_dispositions=policy["semantic_harvest"]["accepted_dispositions"],
        )
        if compiled["status"] in {"FAIL", "BLOCKED"}:
            rejected.extend(f"{rel}: {item}" for item in compiled.get("blockers", []))
            continue
        admitted.append((rel, harvest, compiled))
    if len(admitted) > 1:
        state.update(status="BLOCKED", blockers=["multiple bound harvest inputs match this change"])
        return state, None
    if not admitted:
        state.update(status="BLOCKED" if harvest_path else "PARTIAL", blockers=rejected)
        return state, None
    rel, _harvest, compiled = admitted[0]
    state.update(
        status=compiled["status"],
        input=rel,
        discovered=harvest_path is None,
        blockers=compiled.get("blockers", []),
    )
    return state, compiled


def build_llm_state(
    root: Path,
    policy: dict[str, Any],
    directives: dict[str, Any],
    base_url_value: str | None,
    write_llm: bool,
    snapshot: dict[str, Any],
    *,
    active: bool = True,
    readme_models: tuple[Any, ...] = (),
) -> tuple[dict[str, Any], list[str]]:
    enabled, enabled_reason = llm_enabled(root, policy, directives)
    base_url, base_source = llm_base_url(directives, base_url_value)
    mutations: list[str] = []
    state: dict[str, Any] = {
        "status": "NotApplicable",
        "enabled": enabled,
        "enabled_reason": enabled_reason,
        "base_url_source": base_source,
        "path": PROJECTION_FILENAME,
        "written": False,
        "admission": "skipped",
        "findings": [],
    }
    if not active:
        return state, mutations
    # A disabled projection never creates llm.txt, so the leftover name is
    # dropped only once the canonical file already exists (no rename).
    try:
        mutations.extend(retire_legacy_llms_txt(root, rename_missing=enabled))
    except OSError as exc:
        state.update(
            status="BLOCKED",
            admission="skipped",
            findings=[f"{LEGACY_FILENAME} retirement failed: {exc}"],
        )
        return state, mutations
    if not enabled:
        return state, mutations
    snapshot = snapshot_with_compiled_readmes(root, snapshot, readme_models)
    rendered = render_llm_txt(root, policy, base_url, snapshot, readme_models)
    render_findings = validate_llm_txt(rendered, root=root, snapshot=snapshot)
    if LLM_MARKER not in rendered:
        render_findings.append(f"{PROJECTION_FILENAME} render missing generator marker")
    target = resolve_under_root(root, PROJECTION_FILENAME)
    if target is None:
        state.update(
            status="BLOCKED",
            admission="skipped",
            findings=[f"{PROJECTION_FILENAME} target escaped repository root"],
        )
        return state, mutations
    if render_findings:
        state.update(status="FAIL", admission="skipped", findings=render_findings)
        return state, mutations
    existing = target.read_text(encoding="utf-8") if target.is_file() else None
    preview = admit_owned_write(existing, rendered, LLM_MARKER)
    if preview in {"create", "refresh"} and not write_llm:
        state.update(status="PASS", admission="skipped", written=False, findings=[])
        return state, mutations
    try:
        written, admission = write_llm_txt(root, rendered)
    except ValueError as exc:
        state.update(status="BLOCKED", admission="skipped", findings=[str(exc)])
        return state, mutations
    except OSError as exc:
        state.update(
            status="BLOCKED",
            admission="skipped",
            findings=[f"{PROJECTION_FILENAME} owned write failed: {exc}"],
        )
        return state, mutations
    if written:
        state["written"] = True
        if PROJECTION_FILENAME not in mutations:
            mutations.append(PROJECTION_FILENAME)
    findings: list[str] = []
    if admission == "preserve":
        findings.append(
            f"{PROJECTION_FILENAME} exists without {LLM_MARKER}; left unowned file in place"
        )
    state.update(status="PASS", admission=admission, findings=findings)
    return state, mutations


def root_contract_validation(root: Path, snapshot: dict[str, Any]) -> dict[str, Any]:
    """Validate explicit root references without interpreting free-form prose."""
    findings: list[str] = []
    for rel in ("README.md", "CLAUDE.md", "AGENTS.md"):
        target = root / rel
        if target.is_file():
            findings.extend(
                f"{rel}: {item['rule_id']}: {item['observed_state']}"
                for item in assess_root_agent_contract(root, target, snapshot).get("findings", [])
            )
    target = root / "ARCHITECTURE.md"
    label = "ARCHITECTURE.md"
    if not target.is_file():
        target = root / "docs/architecture.md"
        label = "docs/architecture.md"
    if target.is_file():
        findings.extend(
            f"{label}: {item['rule_id']}: {item['observed_state']}"
            for item in assess_architecture_index(root, target, snapshot).get("findings", [])
        )
    return {"status": "FAIL" if findings else "PASS", "findings": findings}


def _structural_failure(code: str, severity: str, detail: str) -> dict[str, str]:
    return {"code": code, "severity": severity, "detail": detail}


def _failed_filetree_state(severity: str, detail: str) -> dict[str, Any]:
    return {
        "status": "FAIL" if severity == "FAIL" else "BLOCKED",
        "path": "filetree.md",
        "written": False,
        "admission": "skipped",
        "module_count": 0,
        "missing_readme_count": 0,
        "findings": [detail],
    }


def _status_with_structural(obligation_status: str, failures: list[dict[str, str]]) -> str:
    if any(item["severity"] == "FAIL" for item in failures):
        return "FAIL"
    if any(item["severity"] == "BLOCKED" for item in failures):
        return "BLOCKED"
    return obligation_status


def validate_receipt_shape(receipt: dict[str, Any]) -> list[str]:
    schema = receipt.get("schema")
    if schema == RECEIPT_ID:
        return schema_errors(receipt, RECEIPT_SCHEMA)
    if schema == LEGACY_RECEIPT_ID:
        return schema_errors(receipt, LEGACY_RECEIPT_V3_SCHEMA)
    return [f"schema: unsupported receipt schema {schema!r}"]


def audit_repository(
    root: Path,
    *,
    changed_since: str | None = None,
    adapter: str | None = None,
    llm_base_url_value: str | None = None,
    write_llm: bool = False,
    harvest_path: str | None = None,
    source_head_sha: str | None = None,
    tested_revision_sha: str | None = None,
    write_module_readmes: bool = True,
    write_filetree: bool = True,
    full_module_readmes: bool = False,
    full: bool = False,
) -> dict[str, Any]:
    if full:
        write_llm = True
        write_module_readmes = True
        write_filetree = True
        full_module_readmes = True
    root = root.resolve()
    structural: list[dict[str, str]] = []
    try:
        policy = load_policy()
        policy_errors = validate_policy(policy)
    except (OSError, ValueError, yaml.YAMLError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"unable to load documentation topology: {exc}") from exc
    if policy_errors:
        raise RuntimeError("documentation topology invalid: " + "; ".join(policy_errors))
    adapter_rel, adapter_state = resolve_adapter(root, adapter)
    if adapter_state == "BLOCKED":
        structural.append(
            _structural_failure(
                "adapter_resolution",
                "BLOCKED",
                "explicit adapter is missing or escapes repository root",
            )
        )
    directives = adapter_directives(root, adapter_rel)
    if changed_since:
        changed, error = changed_files_since(root, changed_since)
        changed_files, base_ref = changed or [], changed_since
    else:
        changed_files, base_ref, error = automatic_changed_scope(root)
    if error:
        structural.append(_structural_failure("change_scope", "BLOCKED", error))
    dirty_scope = base_ref == "HEAD" and bool(changed_files)
    revision = revision_identity(
        root,
        base_ref=base_ref,
        source_head_sha=source_head_sha,
        tested_revision_sha=tested_revision_sha,
        dirty_scope=dirty_scope,
    )
    impact_files = classify_impact_files(root, base_ref, changed_files, policy)
    impact = impact_analysis(policy, impact_files)
    snapshot = build_consumer_snapshot(root, policy, revision, changed_files=changed_files)
    adr_catalog = compile_adr_catalog(root, changed_files=changed_files)
    root_contracts = root_contract_validation(root, snapshot)
    compiled_docs = compiled_document_state(root)
    verified_compiled = {rel for rel, ok in compiled_docs["documents"].items() if ok}
    impact_internal = dict(impact)
    impact_internal["all_changed_files"] = changed_files
    writes_authorized = write_filetree or write_module_readmes or write_llm
    root_mutations: list[str] = []
    root_admissions: dict[str, str] = {}
    readme_models: tuple[Any, ...] = ()
    compiled_readmes: list[Any] | None = None
    pointer = pointer_validate_root(root)
    python_fences = python_fence_validate_root(root)
    if pointer["status"] == "FAIL" and donor_heading_template_adopted(directives):
        structural.append(
            _structural_failure("pointer_validation", "FAIL", "; ".join(pointer["findings"]))
        )
    if python_fences["status"] == "FAIL":
        structural.append(
            _structural_failure(
                "python_fence_validation", "FAIL", "; ".join(python_fences["findings"])
            )
        )
    if root_contracts["status"] == "FAIL":
        structural.append(
            _structural_failure("root_contracts", "FAIL", "; ".join(root_contracts["findings"]))
        )
    if compiled_docs["status"] == "FAIL":
        structural.append(
            _structural_failure("compiled_documents", "FAIL", "; ".join(compiled_docs["findings"]))
        )
    # A verified compiled document is replaced as a whole by its compiler, so no block inside
    # it has another owner.
    managed_status, managed_findings = validate_managed_regions(
        root, base_ref, [rel for rel in changed_files if rel not in verified_compiled], policy
    )
    if managed_status == "FAIL":
        structural.append(
            _structural_failure("managed_regions", "FAIL", "; ".join(managed_findings))
        )
    elif managed_status == "PARTIAL":
        structural.append(
            _structural_failure("managed_regions", "BLOCKED", "; ".join(managed_findings))
        )
    module_changes = impact.get("matched_rules", {}).get("module_implementation_change", [])
    module_cap = probe_module_readme_capability(root, policy, module_changes)
    run_mutations: list[str] = list(root_mutations)
    # Diagnostic evidence attached to the existing module_readmes capability.
    # Not a second obligation ledger: DocumentationObligation remains the
    # only durable work unit.
    module_readme_plan: dict[str, int] | None = None
    module_readme_quality: list[dict[str, Any]] | None = None
    path_admissions: dict[str, str] = dict(root_admissions)
    try:
        filetree_opened = FILETREE_SURFACE_ID in set(impact.get("impacted_surfaces", []))
        filetree, inventory, filetree_mutations = build_filetree_state(
            root, write=write_filetree and (filetree_opened or full)
        )
        run_mutations.extend(filetree_mutations)
    except ValueError as exc:
        # The render is invalid: a defect in this skill, so FAIL.
        filetree = _failed_filetree_state("FAIL", str(exc))
        inventory = FiletreeInventory()
        structural.append(_structural_failure("filetree", "FAIL", str(exc)))
    except OSError as exc:
        # The filesystem refused the owned write: environment, so BLOCKED.
        detail = f"filetree.md owned write failed: {exc}"
        filetree = _failed_filetree_state("BLOCKED", detail)
        inventory = FiletreeInventory()
        structural.append(_structural_failure("filetree", "BLOCKED", detail))
    if writes_authorized and filetree["status"] not in {"FAIL", "BLOCKED"}:
        try:
            compiled_readmes = compile_repository_readmes(root, inventory=inventory)
        except OSError as exc:
            structural.append(
                _structural_failure("module_readmes", "BLOCKED", f"README compile failed: {exc}")
            )
        else:
            readme_models = tuple(model for model, _rendered in compiled_readmes)
    if writes_authorized:
        try:
            root_mutations, root_admissions = compile_missing_root_docs(
                root, policy, refresh_owned=full, readme_models=readme_models
            )
            run_mutations.extend(root_mutations)
            path_admissions.update(root_admissions)
        except OSError as exc:
            structural.append(
                _structural_failure("root_contracts", "BLOCKED", f"root doc compile failed: {exc}")
            )
    module_opened = "module_readmes" in set(impact.get("impacted_surfaces", []))
    if (
        write_module_readmes
        and (full_module_readmes or module_opened)
        and module_cap["status"] == "AVAILABLE"
        and filetree["status"] not in {"FAIL", "BLOCKED"}
    ):
        try:
            readme_plan = plan_module_readmes(
                root,
                inventory=inventory,
                changed=None if full_module_readmes else module_changes,
                force=full,
                compiled=compiled_readmes,
            )
            module_readme_plan = readme_plan.counts()
            module_readme_quality = list(readme_plan.quality)
            if readme_plan.errors:
                # Validation is fail-closed: nothing is written. A compiled
                # README that is wrong about the repository is a defect in
                # this skill (FAIL, not BLOCKED), and applying first would
                # leave a failed run with a mutated worktree — invalid
                # documentation written and stale artifacts already deleted.
                structural.append(
                    _structural_failure(
                        "module_readmes",
                        "FAIL",
                        "; ".join(
                            f"{finding.rule_id}: {finding.message}"
                            for finding in readme_plan.errors[:10]
                        ),
                    )
                )
            else:
                run_mutations.extend(apply_module_readme_plan(root, readme_plan))
                for item in readme_plan.items:
                    if item.action in {"create", "refresh", "unchanged", "preserve"}:
                        path_admissions[item.path] = item.action
            refreshed, _, later_mutations = build_filetree_state(root, write=write_filetree)
        except OSError as exc:
            # The filesystem refused the owned write: environment, so BLOCKED.
            detail = f"module README owned write failed: {exc}"
            structural.append(_structural_failure("module_readmes", "BLOCKED", detail))
        else:
            filetree = refreshed
            run_mutations.extend(later_mutations)
    # ``filetree.md`` is an owned projection and may have been created or
    # refreshed above. Re-observe the repository before rendering llm.txt so
    # its digest-backed manifest is validated against the post-generation
    # consumer state rather than the pre-write snapshot.
    snapshot = build_consumer_snapshot(root, policy, revision, changed_files=changed_files)
    llm_opened = LLM_SURFACE_ID in set(impact.get("impacted_surfaces", []))
    llm_missing = not (root / PROJECTION_FILENAME).is_file()
    llm, llm_mutations = build_llm_state(
        root,
        policy,
        directives,
        llm_base_url_value,
        write_llm,
        snapshot,
        active=full or llm_opened or (write_llm and llm_missing),
        readme_models=readme_models,
    )
    run_mutations.extend(llm_mutations)
    if (
        write_filetree
        and PROJECTION_FILENAME in run_mutations
        and filetree["status"]
        not in {
            "FAIL",
            "BLOCKED",
        }
    ):
        # filetree names root files. llm.txt is written after the first
        # inventory, so refresh once or the next audit treats the new name
        # as a filetree change.
        try:
            refreshed, _, later_mutations = build_filetree_state(root, write=True)
        except ValueError as exc:
            filetree = _failed_filetree_state("FAIL", str(exc))
            structural.append(_structural_failure("filetree", "FAIL", str(exc)))
        except OSError as exc:
            detail = f"filetree.md owned write failed: {exc}"
            filetree = _failed_filetree_state("BLOCKED", detail)
            structural.append(_structural_failure("filetree", "BLOCKED", detail))
        else:
            filetree = refreshed
            run_mutations.extend(later_mutations)
    if llm["status"] == "BLOCKED":
        structural.append(
            _structural_failure(LLM_SURFACE_ID, "BLOCKED", "; ".join(llm["findings"]))
        )
    if "filetree.md" in run_mutations:
        impacted = sorted(set(impact.get("impacted_surfaces", [])) | {FILETREE_SURFACE_ID})
        impact["impacted_surfaces"] = impacted
        impact_internal["impacted_surfaces"] = impacted
    generated_surfaces = set(impact.get("impacted_surfaces", []))
    if PROJECTION_FILENAME in run_mutations:
        generated_surfaces.add(LLM_SURFACE_ID)
    if "filetree.md" in run_mutations:
        generated_surfaces.add(FILETREE_SURFACE_ID)
    for filename, surface in (
        ("AGENTS.md", "agents"),
        ("CLAUDE.md", "claude"),
        ("INVARIANTS.md", "invariants"),
    ):
        if root_admissions.get(filename) in {"create", "refresh"}:
            generated_surfaces.add(surface)
    impact["impacted_surfaces"] = sorted(generated_surfaces)
    impact_internal["impacted_surfaces"] = sorted(generated_surfaces)
    semantic_required = semantic_harvest_required(policy, impact, root)
    path_admissions.update(dict.fromkeys(compiled_docs["documents"], "compiled"))
    owned_admissions = {
        LLM_SURFACE_ID: str(llm.get("admission") or "skipped"),
        FILETREE_SURFACE_ID: str(filetree.get("admission") or "skipped"),
    }
    obligations = build_obligations(
        root,
        policy,
        impact_internal,
        revision,
        llm_enabled=llm["enabled"],
        run_mutations=run_mutations,
        semantic_required=semantic_required,
        module_capability=module_cap,
        owned_admissions=owned_admissions,
        target_admissions=path_admissions,
    )
    semantic_state, semantic_compiled = semantic_harvest_state(
        root, policy, impact, changed_files, harvest_path
    )
    if semantic_compiled is not None:
        obligations = apply_semantic_resolutions(
            obligations, semantic_compiled, changed_files=changed_files, run_mutations=run_mutations
        )
    elif semantic_state["status"] in {"BLOCKED", "FAIL"}:
        obligations = apply_semantic_resolutions(
            obligations,
            {"status": semantic_state["status"], "blockers": semantic_state["blockers"]},
            changed_files=changed_files,
            run_mutations=run_mutations,
        )
    obligations = assess_surface_obligations(
        root,
        policy,
        obligations,
        snapshot=snapshot,
        adr_catalog=adr_catalog,
    )
    obligations = validate_and_close_obligations(
        obligations, changed_files=changed_files, run_mutations=run_mutations
    )
    if llm["status"] in {"FAIL", "BLOCKED"}:
        for obligation in obligations:
            if obligation["surface"] == LLM_SURFACE_ID and not obligation["lifecycle"]["terminal"]:
                obligation["lifecycle"] = {
                    "status": "BLOCKED",
                    "reason": f"{PROJECTION_FILENAME} projection failed validation",
                    "terminal": False,
                }
                obligation["blockers"] = sorted(set(obligation["blockers"] + llm["findings"]))
    surfaces = discover_surfaces(root, policy, llm["enabled"])
    impacted = set(impact["impacted_surfaces"])
    for row in surfaces:
        row["impacted"] = row["id"] in impacted
    validators = [
        {"name": "doc_surface_policy", "status": "PASS", "findings": []},
        {"name": "pointer_headings", "status": pointer["status"], "findings": pointer["findings"]},
        {
            "name": "root_python_fences",
            "status": python_fences["status"],
            "findings": python_fences["findings"],
        },
        {
            "name": "root_contracts",
            "status": root_contracts["status"],
            "findings": root_contracts["findings"],
        },
        {
            "name": "compiled_documents",
            "status": compiled_docs["status"],
            "findings": compiled_docs["findings"],
        },
        {
            "name": "adr_catalog",
            "status": adr_catalog["status"],
            "findings": format_adr_findings(adr_catalog),
        },
        {"name": "managed_regions", "status": managed_status, "findings": managed_findings},
        {
            "name": "semantic_harvest",
            "status": semantic_state["status"],
            "findings": semantic_state["blockers"],
        },
        {
            "name": "module_readme_capability",
            "status": module_cap["status"] if module_cap["status"] != "AVAILABLE" else "PASS",
            "findings": module_cap["unsupported_impacted_extensions"],
        },
        {"name": LLM_SURFACE_ID, "status": llm["status"], "findings": llm["findings"]},
        {
            "name": FILETREE_SURFACE_ID,
            "status": filetree["status"],
            "findings": filetree["findings"],
        },
    ]
    summary = summarize_obligations(obligations)
    final_status = _status_with_structural(status_from_obligations(obligations), structural)
    evidence_index = sorted(
        {
            f"{item['source']}::{item['locator']['kind']}={item['locator']['value']}"
            for obligation in obligations
            for item in obligation["evidence"]
        }
    )
    blockers = sorted(
        {item["detail"] for item in structural}
        | {blocker for obligation in obligations for blocker in obligation["blockers"]}
    )
    receipt = {
        "schema": RECEIPT_ID,
        "final_status": final_status,
        "revision": revision,
        "adapter": {"path": adapter_rel, "resolution": adapter_state},
        "changes": {
            "changed_files": sorted(set(changed_files)),
            "run_mutations": sorted(set(run_mutations)),
        },
        "impact": impact,
        "consumer_snapshot": snapshot,
        "architecture_delta": architecture_delta(snapshot),
        "adr_catalog": adr_catalog,
        "surfaces": surfaces,
        "obligations": obligations,
        "summary": summary,
        "semantic_harvest": semantic_state,
        "capabilities": {
            "module_readmes": (
                module_cap
                if module_readme_plan is None
                else {
                    **module_cap,
                    "planned": module_readme_plan,
                    "quality": module_readme_quality,
                }
            )
        },
        LLM_SURFACE_ID: llm,
        FILETREE_SURFACE_ID: filetree,
        "validators_executed": validators,
        "evidence_index": evidence_index,
        "structural_failures": structural,
        "blockers": blockers,
    }
    receipt_errors = validate_receipt_shape(receipt)
    if receipt_errors:
        receipt["structural_failures"].append(
            _structural_failure("receipt_schema", "FAIL", "; ".join(receipt_errors))
        )
        receipt["blockers"] = sorted(set(receipt["blockers"] + receipt_errors))
        receipt["final_status"] = "FAIL"
    return receipt


def exit_code_for_receipt(receipt: dict[str, Any], fail_on_partial: bool = False) -> int:
    del fail_on_partial
    return {"PASS": 0, "PARTIAL": 3, "BLOCKED": 2, "FAIL": 1}[receipt["final_status"]]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--changed-since")
    parser.add_argument("--adapter")
    parser.add_argument("--receipt")
    parser.add_argument("--llm-base-url")
    parser.add_argument("--write-llm", action="store_true")
    parser.add_argument(
        "--no-write-module-readmes",
        action="store_true",
        help="Compile module README obligations without writing README files.",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help=(
            "Generate every file this compiler can write for the repository: "
            "AGENTS.md, CLAUDE.md, and INVARIANTS.md when absent or already "
            "marked by this skill; filetree.md; llm.txt; and every authorized "
            "README, including the repository-root README.md, refreshed onto "
            "the current marker."
        ),
    )
    parser.add_argument(
        "--full-module-readmes",
        action="store_true",
        help="Reconcile the whole README inventory. Default writes only opened obligations.",
    )
    parser.add_argument(
        "--no-write-filetree",
        action="store_true",
        help="Compile without refreshing filetree.md. Diagnosis still reads it when present.",
    )
    parser.add_argument("--harvest")
    parser.add_argument("--source-head-sha")
    parser.add_argument("--tested-revision-sha")
    parser.add_argument("--fail-on-partial", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    try:
        receipt = audit_repository(
            root,
            changed_since=args.changed_since,
            adapter=args.adapter,
            llm_base_url_value=args.llm_base_url,
            write_llm=args.write_llm,
            harvest_path=args.harvest,
            source_head_sha=args.source_head_sha,
            tested_revision_sha=args.tested_revision_sha,
            write_module_readmes=args.full or not args.no_write_module_readmes,
            write_filetree=args.full or not args.no_write_filetree,
            full_module_readmes=args.full or args.full_module_readmes,
            full=args.full,
        )
    except RuntimeError as exc:
        print(json.dumps({"schema": RECEIPT_ID, "final_status": "FAIL", "error": str(exc)}))
        return 1
    if args.receipt:
        target = resolve_under_root(root, args.receipt)
        if target is None:
            # Refusing to write outside the audited root is correct; refusing
            # silently is not. The audit has already run and may already have
            # mutated the tree, so say which path was rejected and still emit
            # the receipt the caller asked for.
            print(
                f"ERROR: --receipt {args.receipt!r} does not resolve under {root}; "
                "receipt not written",
                file=sys.stderr,
            )
            print(json.dumps(receipt, indent=2 if args.json else None, sort_keys=True))
            return 2
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2 if args.json else None, sort_keys=True))
    return exit_code_for_receipt(receipt, args.fail_on_partial)


if __name__ == "__main__":
    raise SystemExit(main())
