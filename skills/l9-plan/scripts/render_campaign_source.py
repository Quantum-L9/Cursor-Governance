#!/usr/bin/env python3
"""Render a PLAN_DOCUMENT as a Program Execution campaign-source.v2 for `make campaign`.

`l9-plan` is the Program Execution campaign planner (CANONICAL_LAW
PROGRAM_EXECUTION_PLANNER_V1). Its campaign deliverable is a complete
`l9.program-execution.campaign-source.v2` that `make campaign` takes on its
direct route (campaign_source -> blueprint -> PEC) with nothing synthesized,
inferred or hand-edited: the plan's own dependencies become dependency_edges
and waves, each todo's writable files become the task's scope, and each todo's
own validation commands become the task's terminal verification.

The renderer refuses rather than guesses. A todo that writes files without a
validation command, a dependency on an unknown todo, a cycle, or an unknown the
plan marks `ask`/`block` stops the render. A rendered source is then judged by
Program Execution itself, not by a second validator here:

1. `campaign_input.classify` + `campaign_input.preflight` (what
   `make campaign-check-input` runs);
2. `compile_campaign_source.compile_source` into a Blueprint kept beside the YAML;
3. `launchability.check_tasks` with inference OFF, which must report the
   campaign launchable with no synthesized validation.

An admitting run stamps the plan: `--plan-md` is required (a run that admits
the YAML and skips the stamp is not a deliverable, and a missing `--plan-md` or
a `.plan.md` without YAML frontmatter is refused). On admission the script
records `campaign_source`, `campaign_source_sha256` and `campaign_blueprint` on
that `.plan.md`, clears the plan-pipeline latch bound to it, and prints the
`next` line only after the stamp. `make campaign INTENT=<plan.md>` reads the
recorded paths. It does not call this script.

usage:
  render_campaign_source.py <plan.json> --plan-md <projected .plan.md>
                            [--out PATH] [--target OWNER/REPO]
                            [--campaign-id ID] [--no-check] [--json]

Exit codes: 0 rendered, admitted and stamped; 1 refused (render, PE check,
missing stamp, or Program Execution not installed); 2 usage.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

SCRIPTS = Path(__file__).resolve().parent
GOV_ROOT = SCRIPTS.parents[2]
PE_SCRIPTS = GOV_ROOT / "environment" / "program-execution" / "scripts"
SOURCE_SCHEMA = "l9.program-execution.campaign-source.v2"
NOT_INSTALLED = (
    "Program Execution is not installed, so no campaign was rendered or admitted "
    "and the plan file was not changed"
)
CAMPAIGN_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,62}$")
HASH_PROGRAM_RE = re.compile(r"^pe-[0-9a-f]{8,}$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
REMOTE_RE = re.compile(r"github\.com[:/]+([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$")
#: Plan risk -> campaign risk tier. A writing task is never below T2 in PE.
RISK_TIER = {"low": "T2", "medium": "T2", "high": "T3", "irreversible": "T4"}
BLOCKING_RESOLUTIONS = frozenset({"ask", "block"})
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
STACK_REF_RE = re.compile(r"^(?:pull/[1-9][0-9]*/head|[0-9a-f]{40})$")
BASELINE_SHA_RE = re.compile(
    r"\|\s*commit_sha\s*\|\s*`?([0-9a-f]{40})`?\s*\|",
    re.I,
)
BASELINE_REPO_RE = re.compile(
    r"\|\s*repository\s*\|\s*`?([^`|\n]+?)`?\s*\|",
    re.I,
)
AUTHORITY_ORDER = [
    "applicable_safety_legal_security_requirements",
    "cursor_governance_canonical_law",
    "latest_explicit_operator_instruction",
    "accepted_program_decision",
    "approved_task_card",
    "repository_local_governance",
    "implementation",
    "documentation",
]
OPERATING_RULES = [
    "source_is_immutable_after_intake",
    "targets_array_is_the_single_repository_identity",
    "dependency_edges_are_the_only_task_ordering_authority",
    "writable_paths_are_explicit",
    "validation_commands_are_single_admissible_shell_operations",
    "remote_actions_are_forbidden_in_program_execution",
]
TERMINAL_VERDICTS = [
    "CONVERGED",
    "CONVERGED_WITH_NON_BLOCKING_RISKS",
    "NOT_CONVERGED",
    "INCONCLUSIVE",
]


class RenderError(RuntimeError):
    """The plan cannot become an admissible campaign source; nothing was written."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RenderError([f"cannot load {path}"])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:63].rstrip("-")


def _one_line(text: Any) -> str:
    return " ".join(str(text or "").split())


def resolve_target(plan: Mapping[str, Any], explicit: str | None, repo_root: Path) -> str:
    """The one target repository: --target, then plan.campaign, then the git origin."""
    declared = explicit or (plan.get("campaign") or {}).get("target_repository")
    if declared:
        if not REPO_RE.match(str(declared)):
            raise RenderError([f"target repository {declared!r} is not OWNER/REPO"])
        return str(declared)
    remote = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", "-C", str(repo_root), "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
        check=False,
    )
    match = REMOTE_RE.search(remote.stdout.strip()) if remote.returncode == 0 else None
    if not match:
        raise RenderError(
            [
                "no target repository: pass --target OWNER/REPO, set campaign.target_repository "
                f"in the plan, or run from a checkout whose origin is on GitHub ({repo_root})"
            ]
        )
    return match.group(1)


def resolve_campaign_id(plan: Mapping[str, Any], explicit: str | None) -> str:
    campaign_id = (
        explicit
        or (plan.get("campaign") or {}).get("campaign_id")
        or _slug(str(plan.get("title") or ""))
    )
    if not CAMPAIGN_ID_RE.match(campaign_id) or HASH_PROGRAM_RE.match(campaign_id):
        raise RenderError(
            [
                f"campaign id {campaign_id!r} must match {CAMPAIGN_ID_RE.pattern} and must not "
                "look like a hashed program id; set campaign.campaign_id"
            ]
        )
    return campaign_id


def _git(repo_root: Path, *args: str) -> str:
    proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def bind_expected_revision(
    repo_root: Path, plan_md: Path | None, target: str
) -> tuple[str, str | None]:
    """Pin the planning baseline. Do not replace a recorded SHA with a later HEAD."""
    head = _git(repo_root, "rev-parse", "HEAD").lower()
    if not SHA_RE.match(head):
        raise RenderError([f"cannot bind expected_revision: {repo_root} has no HEAD commit"])
    origin = _git(repo_root, "remote", "get-url", "origin")
    match = REMOTE_RE.search(origin) if origin else None
    if match and match.group(1) != target:
        raise RenderError(
            [
                f"target {target!r} conflicts with checkout origin {match.group(1)!r}; "
                "refuse a campaign whose repository identity does not match the planning checkout"
            ]
        )
    recorded = ""
    recorded_repo = ""
    if plan_md is not None and plan_md.is_file():
        text = plan_md.read_text(encoding="utf-8")
        sha_match = BASELINE_SHA_RE.search(text)
        repo_match = BASELINE_REPO_RE.search(text)
        if sha_match:
            recorded = sha_match.group(1).lower()
        if repo_match:
            recorded_repo = repo_match.group(1).strip()
    projected_repo = match.group(1) if match else ""
    if not projected_repo and origin:
        local = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?/?$", origin)
        projected_repo = local.group(1) if local else Path(repo_root).name
    if recorded_repo and recorded_repo not in {
        target,
        projected_repo,
        Path(repo_root).name,
    }:
        raise RenderError(
            [f"plan baseline repository {recorded_repo!r} conflicts with target {target!r}"]
        )
    if recorded:
        if recorded != head:
            raise RenderError(
                [
                    f"plan baseline {recorded} does not match checkout HEAD {head}; "
                    "re-plan against the current baseline rather than silently advancing it"
                ]
            )
        present = _git(repo_root, "cat-file", "-t", recorded)
        if present != "commit":
            raise RenderError([f"plan baseline {recorded} is not a commit in {repo_root}"])
        return recorded, recorded
    return head, None


def bind_stack(plan: Mapping[str, Any], expected_revision: str) -> str | None:
    """Preserve an explicitly declared predecessor. Do not infer a stack."""
    declared = str((plan.get("campaign") or {}).get("source_of_truth") or "").strip()
    if not declared or declared == "repository_origin_main":
        return None
    if declared.startswith("pull/") or SHA_RE.match(declared):
        if not STACK_REF_RE.match(declared):
            raise RenderError(
                [
                    f"stacked predecessor {declared!r} is not pull/<N>/head or a "
                    "lower-case 40-character commit id"
                ]
            )
        if SHA_RE.match(declared) and declared != expected_revision:
            raise RenderError(
                [
                    f"stacked predecessor {declared} disagrees with expected_revision "
                    f"{expected_revision}"
                ]
            )
        return declared
    if declared in {"main", "origin/main"} or declared.startswith("#"):
        raise RenderError(
            [
                f"source_of_truth {declared!r} is not a stacked predecessor spelling; "
                "declare pull/<N>/head or the predecessor commit, or omit the stack"
            ]
        )
    return None


def consume_gar(
    plan: Mapping[str, Any],
    *,
    plan_path: Path,
    repo_root: Path,
    gar_run: Path | None,
) -> dict[str, Any] | None:
    """Reuse the existing GAR run file. Do not invent an architecture decision."""
    boundaries = [
        str(item).strip()
        for item in ((plan.get("complexity") or {}).get("architectural_boundaries_crossed") or [])
        if str(item).strip()
    ]
    candidate = gar_run
    if candidate is None:
        sibling = plan_path.with_name(plan_path.stem + ".gar-run.json")
        if sibling.is_file():
            candidate = sibling
    if candidate is None:
        if boundaries:
            raise RenderError(
                [
                    "architecture is unresolved: complexity.architectural_boundaries_crossed "
                    f"names {boundaries} and no verified GAR run is bound"
                ]
            )
        return None
    if not candidate.is_file():
        raise RenderError([f"GAR run file is absent: {candidate}"])
    scripts = GOV_ROOT / "skills" / "l9-global-architect" / "scripts"
    writer = _load("l9_plan_gar_write_plan_run", scripts / "write_plan_run.py")
    problems = writer.verify_run(candidate, workspace=repo_root)
    if problems:
        raise RenderError(["GAR run failed verification: " + "; ".join(problems)])
    try:
        body = json.loads(candidate.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RenderError([f"GAR run file is not readable: {exc}"]) from exc
    if not isinstance(body, dict):
        raise RenderError(["GAR run file root must be an object"])
    status = str(body.get("status") or body.get("gar_status") or "settled").strip().lower()
    if status in {"unresolved", "blocked", "missing"}:
        raise RenderError([f"GAR run {candidate} records unresolved architecture ({status})"])
    body["_path"] = str(candidate.resolve())
    body["_sha256"] = hashlib.sha256(candidate.read_bytes()).hexdigest()
    return body


def campaign_consumer_installed() -> bool:
    """Whether the optional campaign consumer is here; leftover caches are not it."""
    return any(PE_SCRIPTS.glob("*.py"))


def attach_target_validations(tasks: list[dict[str, Any]], target: str) -> None:
    """Add the validations the target registry owes for each task's writable paths."""
    if not campaign_consumer_installed():
        raise RenderError([NOT_INSTALLED])
    if str(PE_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(PE_SCRIPTS))
    campaign_input = _load("l9_plan_pe_campaign_input_defaults", PE_SCRIPTS / "campaign_input.py")
    try:
        defaults = campaign_input._target_validation_defaults()
    except RuntimeError as exc:
        raise RenderError([f"target validation defaults unreadable: {exc}"]) from exc
    rule = defaults.get(target)
    if not isinstance(rule, dict):
        return
    families = rule.get("families") or {}
    for task in tasks:
        paths = [str(path) for path in task.get("paths") or []]
        if not paths:
            continue
        declared = {
            " ".join(str(item.get("command_or_inspection") or "").split())
            for item in task.get("validation") or []
            if isinstance(item, dict)
        }
        owed: list[str] = []
        for name in campaign_input.TARGET_VALIDATION_FAMILIES:
            family = families.get(name) or {}
            for family_rule in family.get("rules") or []:
                commands, outputs = campaign_input._rule_obligations(family_rule, paths)
                for command in commands:
                    if command not in declared and command not in owed:
                        owed.append(command)
                for output in outputs:
                    if not campaign_input._scope_covers(paths, output) and output not in paths:
                        paths.append(output)
                        task.setdefault("paths", []).append(output)
        validation = list(task.get("validation") or [])
        for offset, command in enumerate(owed, start=1):
            validation.append(
                {
                    "id": f"VAL-{task['id'].split('-')[-1]}-T{offset:02d}",
                    "method": "command",
                    "command_or_inspection": command,
                    "environment": "repo_local",
                    "expected_result": "PASS",
                }
            )
            declared.add(command)
        task["validation"] = validation


def blueprint_digest(blueprint: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(blueprint.rglob("*")):
        if not path.is_file():
            continue
        digest.update(path.relative_to(blueprint).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _waves(order: list[str], deps: Mapping[str, list[str]]) -> dict[str, int]:
    """Topological level of every todo; refuses a cycle or an unknown dependency."""
    level: dict[str, int] = {}
    visiting: set[str] = set()
    errors: list[str] = []

    def walk(node: str) -> int:
        if node in level:
            return level[node]
        if node in visiting:
            errors.append(f"todo dependency cycle through {node!r}")
            return 0
        visiting.add(node)
        prerequisites = deps.get(node, [])
        level[node] = 1 + max((walk(dep) for dep in prerequisites), default=-1)
        visiting.discard(node)
        return level[node]

    for node in order:
        walk(node)
    if errors:
        raise RenderError(sorted(set(errors)))
    return level


def render(
    plan: Mapping[str, Any],
    *,
    target: str,
    campaign_id: str,
    stamp: str | None = None,
    repo_root: Path | None = None,
    plan_md: Path | None = None,
    plan_path: Path | None = None,
    gar_run: Path | None = None,
) -> dict[str, Any]:
    """The campaign-source.v2 document for *plan*, or RenderError listing every gap."""
    errors: list[str] = []
    todos = [todo for todo in plan.get("todos") or [] if isinstance(todo, dict)]
    if not todos:
        errors.append("plan has no todos")
    todo_ids = [str(todo.get("id")) for todo in todos]
    if len(set(todo_ids)) != len(todo_ids):
        errors.append("todo ids are not unique")
    known = set(todo_ids)
    deps: dict[str, list[str]] = {}
    for todo in todos:
        todo_id = str(todo.get("id"))
        listed = [str(dep) for dep in todo.get("dependencies") or []]
        for dep in listed:
            if dep not in known:
                errors.append(f"todo {todo_id!r} depends on unknown todo {dep!r}")
        deps[todo_id] = [dep for dep in listed if dep in known]
        files = [str(path) for path in todo.get("files") or [] if str(path).strip()]
        commands = [str(cmd).strip() for cmd in todo.get("validation") or [] if str(cmd).strip()]
        blocker = _one_line(todo.get("blocker"))
        if blocker:
            errors.append(
                f"todo {todo_id!r} is blocked ({blocker}); resolve the blocker before rendering "
                "a campaign, or a dependent task would run past missing ground truth"
            )
        if files and not commands:
            errors.append(
                f"todo {todo_id!r} writes {files} but declares no validation command; add "
                "todos[].validation (single admissible commands) so the campaign task has a "
                "terminal verifier"
            )
        if files and not _one_line(todo.get("acceptance")):
            errors.append(
                f"todo {todo_id!r} writes {files} but declares no acceptance statement; "
                "a writing task cannot enter Program Execution without genuine acceptance"
            )
        if str(todo.get("risk") or "") == "irreversible":
            errors.append(
                f"todo {todo_id!r} is irreversible and the plan records no accepted risk "
                "disposition; refuse rather than mark the risk accepted"
            )
    for unknown in plan.get("unknowns") or []:
        if isinstance(unknown, dict) and unknown.get("resolution") in BLOCKING_RESOLUTIONS:
            errors.append(
                f"unknown {unknown.get('id')!r} is unresolved ({unknown.get('resolution')}); "
                "resolve it before rendering a campaign"
            )
    if errors:
        raise RenderError(errors)
    level = _waves(todo_ids, deps)
    task_id = {todo_id: f"TASK-{index:03d}" for index, todo_id in enumerate(todo_ids, start=1)}
    title = _one_line(plan.get("title"))
    objective = _one_line(plan.get("objective"))
    owner = _one_line(plan.get("owner")) or "program_owner"
    success = [_one_line(item) for item in plan.get("success_criteria") or [] if item]
    scope = plan.get("scope") or {}
    created = stamp or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    root = (repo_root or Path.cwd()).resolve()
    expected_revision, _bound = bind_expected_revision(root, plan_md, target)
    stack_ref = bind_stack(plan, expected_revision)
    gar = consume_gar(
        plan,
        plan_path=plan_path or Path("plan.json"),
        repo_root=root,
        gar_run=gar_run,
    )

    tasks: list[dict[str, Any]] = []
    gates: list[dict[str, Any]] = []
    for index, todo in enumerate(todos, start=1):
        todo_id = str(todo["id"])
        tid = task_id[todo_id]
        gate_id = f"GATE-{index:03d}"
        files = [str(path) for path in todo.get("files") or [] if str(path).strip()]
        _refuse_forbidden_writes(plan, files)
        commands = [str(cmd).strip() for cmd in todo.get("validation") or [] if str(cmd).strip()]
        writes = bool(files)
        risk = str(todo.get("risk") or "medium")
        text = _one_line(todo.get("task"))
        acceptance = _one_line(todo.get("acceptance")) or (
            f"{text}: every declared validation command passes."
            if commands
            else f"{text}: the inspection is recorded."
        )
        operation = _one_line(todo.get("operation")) or ("change" if writes else "inspect")
        anchor = _one_line(todo.get("anchor")) or "declared paths"
        predecessors = ", ".join(task_id[dep] for dep in deps[todo_id]) or "none"
        objective_text = (
            f"{text}. Operation {operation} at {anchor}. "
            f"Writable paths: {', '.join(files) if files else 'none'}. "
            f"Predecessor outputs: {predecessors}."
        )
        validation = [
            {
                "id": f"VAL-{index:03d}-{number:02d}",
                "method": "command",
                "command_or_inspection": command,
                "environment": "repo_local",
                "expected_result": "PASS",
            }
            for number, command in enumerate(commands, start=1)
        ] or [
            {
                "id": f"VAL-{index:03d}-01",
                "method": "inspection",
                "command_or_inspection": acceptance,
                "environment": "repo_local",
                "expected_result": "PASS",
            }
        ]
        task_evidence = f"EVID-{index + 1:03d}"
        tasks.append(
            {
                "id": tid,
                "title": text[:120] or tid,
                "definition_status": "ready",
                "workstream_id": "WS-01",
                "wave_id": f"W{level[todo_id]}",
                "target_id": "TARGET-001",
                "execution_kind": "repo_local" if writes else "read_only",
                "kernel_profile": "CHANGE" if writes else "AUDIT",
                "objective": objective_text,
                "authority_basis_ids": ["AUTH-001"],
                "required_decision_ids": [],
                "blocking_unknown_ids": [],
                "input_evidence_ids": ["EVID-001"],
                "paths": files,
                "consumers": ["program_execution_controller", "campaign_operator"],
                "entrypoints": ["make campaign"],
                "actions": (
                    [
                        f"{operation.lower()}_declared_paths",
                        f"anchor_{re.sub(r'[^a-z0-9]+', '_', anchor.lower()).strip('_') or 'declared'}",
                    ]
                    if writes
                    else ["inspect_declared_scope"]
                ),
                "acceptance": [
                    {
                        "id": f"AC-{index:03d}",
                        "statement": acceptance,
                        "required_evidence_types": ["test_result"] if commands else ["inspection"],
                        "validation_ids": [
                            item["id"] for item in validation if item["method"] == "command"
                        ],
                    }
                ],
                "validation": validation,
                "negative_cases": ["write_outside_declared_scope", "declared_validation_fails"],
                "rollback": _declared_rollback(plan),
                "risk": {
                    "tier": RISK_TIER.get(risk, "T2") if writes else "T0",
                    "reversibility": "irreversible" if risk == "irreversible" else "reversible",
                    "blast_radius": ", ".join(files) if files else "read_only",
                },
                "authorization_ceiling": _authorization_ceiling(plan, writes),
                "completion_gate_ids": [gate_id],
            }
        )
        gates.append(
            {
                "id": gate_id,
                "name": f"{tid.lower()}_validated",
                "gate_type": "completion",
                "blocking": True,
                "owner_authority_id": "AUTH-002",
                "task_ids": [tid],
                "required_evidence_ids": ["EVID-001", task_evidence],
                "pass_criteria": [
                    f"{tid} is complete with its declared validation passing.",
                    f"{task_evidence} records this task's own acceptance, not repository identity.",
                ],
                "failure_effect": "BLOCKED",
            }
        )

    risks = [
        {
            "id": f"RISK-{index:03d}",
            "statement": _one_line(item.get("risk")),
            "owner": owner,
            "mitigations": [_one_line(item.get("mitigation"))],
            "acceptance_status": "open",
        }
        for index, item in enumerate(plan.get("risks") or [], start=1)
        if isinstance(item, dict) and item.get("risk")
    ]
    unknowns: list[dict[str, Any]] = []
    for index, item in enumerate(plan.get("unknowns") or [], start=1):
        if not isinstance(item, dict):
            continue
        resolution = str(item.get("resolution") or "")
        if resolution in BLOCKING_RESOLUTIONS:
            continue
        unknowns.append(
            {
                "id": f"UNK-{index:03d}",
                "statement": (
                    f"{_one_line(item.get('id'))}: {_one_line(item.get('question'))} "
                    f"({_one_line(item.get('decision_effect'))}; resolution {resolution})"
                ),
                "owner": "AUTH-001",
                "status": "accepted_risk" if resolution == "accept_bounded" else "open",
                "blocking_task_ids": [],
                "resolution_method": resolution or "probe",
                "resolution_evidence_ids": [],
            }
        )
    evidence = [
        {
            "id": "EVID-001",
            "claim": "The target repository identity and pre-execution revision are recorded.",
            "source_type": "repository_inspection",
            "source_location": target,
            "collection_method": "read_only_inspection",
            "freshness": "collect_at_admission",
            "producer": "controller",
            "supports": [gate["id"] for gate in gates],
            "contradicts": [],
        }
    ]
    for index, todo in enumerate(todos, start=1):
        evidence.append(
            {
                "id": f"EVID-{index + 1:03d}",
                "claim": (
                    f"TASK-{index:03d} acceptance is proved by its declared validation, "
                    "not by repository identity evidence."
                ),
                "source_type": "task_validation",
                "source_location": ", ".join(
                    str(path) for path in todo.get("files") or [] if str(path).strip()
                )
                or target,
                "collection_method": "declared_validation",
                "freshness": f"collect_at_task_{index}",
                "producer": f"TASK-{index:03d}",
                "supports": [f"GATE-{index:03d}"],
                "contradicts": [],
            }
        )
    next_evidence = len(evidence) + 1
    for item in plan.get("pre_validation") or []:
        if not isinstance(item, dict):
            continue
        evidence.append(
            {
                "id": f"EVID-{next_evidence:03d}",
                "claim": (
                    f"Preflight {_one_line(item.get('id')) or 'P'} "
                    f"{_one_line(item.get('status')) or 'pending'}: "
                    f"{_one_line(item.get('command_or_action'))} "
                    f"({_one_line(item.get('pass_criteria'))})."
                ),
                "source_type": "plan_pre_validation",
                "source_location": _one_line(item.get("command_or_action")) or target,
                "collection_method": "declared_preflight",
                "freshness": "collect_at_admission",
                "producer": "controller",
                "supports": [gate["id"] for gate in gates],
                "contradicts": [],
            }
        )
        next_evidence += 1
    handoff = plan.get("gmp_handoff") if isinstance(plan.get("gmp_handoff"), dict) else {}
    if handoff:
        evidence.append(
            {
                "id": f"EVID-{next_evidence:03d}",
                "claim": (
                    "Authorized write surfaces may_modify="
                    + ", ".join(str(item) for item in handoff.get("may_modify") or [])
                    + "; must_not_modify="
                    + ", ".join(str(item) for item in handoff.get("must_not_modify") or [])
                    + "."
                ),
                "source_type": "plan_write_bounds",
                "source_location": target,
                "collection_method": "declared_handoff",
                "freshness": "collect_at_admission",
                "producer": "controller",
                "supports": [gate["id"] for gate in gates],
                "contradicts": [],
            }
        )
        next_evidence += 1
    if gar is not None:
        evidence.append(
            {
                "id": f"EVID-{next_evidence:03d}",
                "claim": (
                    "Accepted architecture decision identity "
                    f"{gar.get('run_id') or 'gar-plan-run'} sha256 {gar.get('_sha256')} "
                    f"cause {_one_line(gar.get('governing_cause'))} "
                    f"intervention {_one_line(gar.get('intervention'))}."
                ),
                "source_type": "architecture_decision",
                "source_location": str(gar.get("_path") or ""),
                "collection_method": "read_only_inspection",
                "freshness": "collect_at_admission",
                "producer": "controller",
                "supports": [gate["id"] for gate in gates],
                "contradicts": [],
            }
        )
        next_evidence += 1
    decisions: list[dict[str, Any]] = []
    if gar is not None:
        decisions.append(
            {
                "id": "DEC-001",
                "question": _one_line(gar.get("governing_cause"))
                or "Which architecture governs this campaign?",
                "status": "pending",
                "options": [
                    {
                        "id": "OPT-001",
                        "description": _one_line(gar.get("intervention"))
                        or "Use the verified GAR intervention.",
                    }
                ],
                "selected_option_id": "OPT-001",
                "required_evidence_ids": [f"EVID-{next_evidence - 1:03d}"],
                "blocking_task_ids": [],
                # Program-definition authority owned by the plan owner. AUTH-002
                # is controller evidence and gate evaluation, not this decision.
                "authority_id": "AUTH-001",
            }
        )
    final_commands: list[str] = []
    final_notes: list[str] = []
    declared_commands = {
        str(cmd).strip()
        for todo in todos
        for cmd in todo.get("validation") or []
        if str(cmd).strip()
    }
    for item in plan.get("final_validation") or []:
        if not isinstance(item, dict):
            continue
        status = str(item.get("status") or "pending")
        command = _one_line(item.get("command"))
        criteria = _one_line(item.get("pass_criteria"))
        final_id = _one_line(item.get("id")) or "V"
        if status in {"not_applicable", "skipped"}:
            final_notes.append(f"{final_id} is {status}: {criteria or command}")
            continue
        if command in declared_commands:
            final_notes.append(
                f"{final_id} is already bound to a task validation ({command}); not duplicated."
            )
            continue
        admissible = (
            bool(command)
            and not re.search(r"[;&|<>]", command)
            and (
                " " in command
                or command.split()[0] in {"test", "python3", "python", "grep", "pytest"}
            )
        )
        if admissible:
            final_commands.append(command)
            final_notes.append(f"{final_id} remains pending implementation proof: {criteria}")
        elif command:
            final_notes.append(
                f"{final_id} is recorded on the plan, not executed: {command!r} "
                "is not a single admissible command."
            )
    # A terminal task needs a command to prove: the Controller executes only
    # repo_local tasks, and launchability refuses a repo_local task whose only
    # validation is an inspection (verification_deadlock). Final validations
    # already bound to a task validation are proven by that task; an
    # inadmissible or not-applicable one cannot be proven by a command, so it
    # stays recorded on the plan rather than becoming an unexecutable task.
    if final_commands:
        final_index = len(tasks) + 1
        final_tid = f"TASK-{final_index:03d}"
        final_gate = f"GATE-{final_index:03d}"
        final_wave = max(level.values(), default=0) + 1
        validation = [
            {
                "id": f"VAL-{final_index:03d}-{number:02d}",
                "method": "command",
                "command_or_inspection": command,
                "environment": "repo_local",
                "expected_result": "PASS",
            }
            for number, command in enumerate(final_commands, start=1)
        ]
        tasks.append(
            {
                "id": final_tid,
                "title": "Prove plan-level final validation",
                "definition_status": "ready",
                "workstream_id": "WS-01",
                "wave_id": f"W{final_wave}",
                "target_id": "TARGET-001",
                # The Controller leases, contracts and verifies repo_local tasks
                # only; read_only is admitted but never executable. An
                # inspect-only ceiling keeps this task a non-writer.
                "execution_kind": "repo_local",
                "kernel_profile": "AUDIT",
                "objective": (
                    "Allocate each applicable final_validation property after implementation. "
                    "A structurally complete plan is not completed work. " + " ".join(final_notes)
                ),
                "authority_basis_ids": ["AUTH-001"],
                "required_decision_ids": [],
                "blocking_unknown_ids": [],
                "input_evidence_ids": ["EVID-001"],
                "paths": [],
                "consumers": ["program_execution_controller", "campaign_operator"],
                "entrypoints": ["make campaign"],
                "actions": ["inspect_declared_scope"],
                "acceptance": [
                    {
                        "id": f"AC-{final_index:03d}",
                        "statement": "Every applicable final validation property is checked.",
                        "required_evidence_types": ["test_result"],
                    }
                ],
                "validation": validation,
                "negative_cases": ["declared_validation_fails"],
                "rollback": _declared_rollback(plan),
                "risk": {
                    "tier": "T0",
                    "reversibility": "reversible",
                    "blast_radius": "read_only",
                },
                "authorization_ceiling": _authorization_ceiling(plan, False),
                "completion_gate_ids": [final_gate],
            }
        )
        gates.append(
            {
                "id": final_gate,
                "name": "final_validation_proved",
                "gate_type": "completion",
                "blocking": True,
                "owner_authority_id": "AUTH-002",
                "task_ids": [final_tid],
                "required_evidence_ids": ["EVID-001"],
                "pass_criteria": final_notes or ["final validation properties are checked"],
                "failure_effect": "BLOCKED",
            }
        )
    by_wave: dict[int, list[str]] = {}
    for todo_id in todo_ids:
        by_wave.setdefault(level[todo_id], []).append(task_id[todo_id])
    final_tasks = [task for task in tasks if task["id"] not in set(task_id.values())]
    for task in final_tasks:
        wave_number = int(str(task["wave_id"]).lstrip("W") or "0")
        by_wave.setdefault(wave_number, []).append(task["id"])
    waves = [
        {
            "id": f"W{number}",
            "name": f"wave_{number}",
            "task_ids": by_wave[number],
            "predecessor_wave_ids": (
                [f"W{prev}"]
                if (prev := max((n for n in by_wave if n < number), default=None)) is not None
                else []
            ),
            "exit_gate_ids": [
                gate["id"] for gate in gates if gate["task_ids"][0] in by_wave[number]
            ],
        }
        for number in sorted(by_wave)
    ]
    edges = [
        {"from": task_id[dep], "to": task_id[todo_id]}
        for todo_id in todo_ids
        for dep in deps[todo_id]
    ]
    for task in final_tasks:
        for todo_id in todo_ids:
            edges.append({"from": task_id[todo_id], "to": task["id"]})
    attach_target_validations(tasks, target)
    return {
        "schema": SOURCE_SCHEMA,
        "schema_version": "2.1.0",
        "plan_status": "Ready",
        "metadata": {
            "campaign_id": campaign_id,
            "title": title,
            "version": "1.0.0",
            "created_at": created,
            "status": "operator_intake",
            "owner": owner,
            "intended_host": target,
            "source_is_immutable": True,
            "remote_mutation_during_admission": False,
            "rendered_by": "skills/l9-plan/scripts/render_campaign_source.py",
        },
        "integrity": {
            "digest_algorithm": "sha256",
            "canonical_encoding": "utf-8",
            "canonical_line_endings": "lf",
            "digest_record_location": "source-integrity-receipt.json",
            "generated_counts_or_digests_may_be_hand_edited": False,
        },
        "pipeline_contract": {
            "pair": "program-execution-system.v2",
            "blueprint": "program-execution-blueprint.v2",
            "controller": "program-execution-controller.v2",
        },
        "operator_directive": {
            "objective": objective,
            "mode": "controlled_autonomous_until_material_boundary",
        },
        "program": {
            "id": campaign_id,
            "name": title,
            "version": "1.0.0",
            "owner": owner,
            "definition_status": "ready",
            "snapshot_at": created[:10],
            "target_repository_id": target,
            "objective": objective,
            "problem_statement": objective,
            "target_state": "; ".join(success) or objective,
            "scope": {
                "include": [str(item) for item in scope.get("in") or []],
                "exclude": [str(item) for item in scope.get("out") or []],
            },
            "authority_order": list(AUTHORITY_ORDER),
            "operating_rules": list(OPERATING_RULES),
            "terminal_verdicts": list(TERMINAL_VERDICTS),
        },
        "targets": [
            {
                "id": "TARGET-001",
                "name": target,
                "kind": "git_repository",
                "authority_owner": target,
                "execution_mode": "repo_local",
                "adapter": "git",
                "repository_id": target,
                "source_of_truth": (
                    "repository_origin_main"
                    if stack_ref
                    else str(
                        (plan.get("campaign") or {}).get("source_of_truth")
                        or "repository_origin_main"
                    )
                ),
                "environments": ["local"],
                "mutability": "reversible",
                "expected_revision": expected_revision,
                **({"base_ref": stack_ref} if stack_ref else {}),
            }
        ],
        "authorities": [
            {
                "id": "AUTH-001",
                "responsibility": "program_definition_and_terminal_verdict",
                "owner": owner,
                "scope": ["whole_program", "scope_changes", "terminal_verdict"],
            },
            {
                "id": "AUTH-002",
                "responsibility": "controller_evidence_and_gate_evaluation",
                "owner": "controller",
                "scope": ["evidence_collection", "gate_evaluation"],
            },
        ],
        "decisions": decisions,
        "unknowns": unknowns,
        "evidence_requirements": evidence,
        "workstreams": [
            {
                "id": "WS-01",
                "name": "plan_execution",
                "objective": objective,
                "owner": owner,
                "target_id": "TARGET-001",
            }
        ],
        "dependency_edges": edges,
        "waves": waves,
        "tasks": tasks,
        "gates": gates,
        "risks": risks,
    }


def _upsert_frontmatter_scalar(body: str, key: str, value: str) -> str:
    line = f"{key}: {json.dumps(value)}"
    pattern = re.compile(rf"^{re.escape(key)}:.*$", re.M)
    if pattern.search(body):
        return pattern.sub(line, body, count=1)
    return body.rstrip() + "\n" + line + "\n"


def record_plan_paths(
    plan_md: Path,
    source: Path,
    blueprint: Path,
    source_sha256: str,
    blueprint_sha256: str = "",
) -> None:
    """Write the admitted campaign paths onto a Cursor plan without rewriting its body."""
    text = plan_md.read_text(encoding="utf-8")
    match = re.match(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", text, re.S)
    if not match:
        raise RenderError([f"{plan_md} has no YAML frontmatter to record campaign paths on"])
    body = _upsert_frontmatter_scalar(match.group(1), "campaign_source", str(source.resolve()))
    body = _upsert_frontmatter_scalar(body, "campaign_source_sha256", source_sha256)
    body = _upsert_frontmatter_scalar(body, "campaign_blueprint", str(blueprint.resolve()))
    if blueprint_sha256:
        body = _upsert_frontmatter_scalar(body, "campaign_blueprint_sha256", blueprint_sha256)
    stamped = "---\n" + body.rstrip() + "\n---\n" + text[match.end() :]
    temporary = plan_md.with_name(f".{plan_md.name}.stamp-{os.getpid()}")
    temporary.write_text(stamped, encoding="utf-8")
    os.replace(temporary, plan_md)
    if "kernel_pass:" in stamped:
        if str(SCRIPTS) not in sys.path:
            sys.path.insert(0, str(SCRIPTS))
        checker = _load(
            "l9_plan_validate_plan_kernel_receipt", SCRIPTS / "validate_plan_kernel_receipt.py"
        )
        failures = checker.check_plan(plan_md)
        if failures:
            plan_md.write_text(text, encoding="utf-8")
            raise RenderError(
                [
                    "stamped plan failed the kernel receipt check; apply kernels after the "
                    "stamp and do not refresh a digest to hide an unperformed pass: "
                    + "; ".join(failures[:6])
                ]
            )


def bind_blueprint_to_source(blueprint: Path, source: Path) -> str:
    """Record the admitted source bytes on the blueprint manifest."""
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    manifest_path = blueprint / "MANIFEST.yaml"
    if not manifest_path.is_file():
        raise RenderError([f"{blueprint} has no MANIFEST.yaml to bind to {source}"])
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    if not isinstance(manifest, dict):
        raise RenderError([f"{manifest_path} is not a mapping"])
    manifest["source_sha256"] = digest
    manifest_path.write_text(
        yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True, width=100),
        encoding="utf-8",
    )
    return digest


def _pipeline_latch_paths(repo_root: Path | None) -> list[Path]:
    """Workspace pipeline latches that belong to the admitted artifact set."""
    roots: list[Path] = []
    if repo_root is not None:
        roots.append(repo_root.resolve())
    cwd = Path.cwd().resolve()
    if cwd not in roots:
        roots.append(cwd)
    return [root / ".l9" / "plan" / "pipeline-required.json" for root in roots]


def _snapshot_admitted_set(
    out: Path, plan_md: Path | None, repo_root: Path | None = None
) -> dict[str, Any]:
    """Capture the previously admitted coherent artifact set before promotion."""
    blueprint = out.parent / "blueprint"
    files: dict[str, bytes] | None = None
    if blueprint.is_dir():
        files = {
            str(path.relative_to(blueprint)): path.read_bytes()
            for path in blueprint.rglob("*")
            if path.is_file()
        }
    latches: dict[str, bytes | None] = {}
    for path in _pipeline_latch_paths(repo_root):
        latches[str(path)] = path.read_bytes() if path.is_file() else None
    return {
        "source": out.read_bytes() if out.is_file() else None,
        "blueprint": files,
        "plan": plan_md.read_bytes() if plan_md is not None and plan_md.is_file() else None,
        "latches": latches,
    }


def _restore_admitted_set(out: Path, plan_md: Path | None, snapshot: dict[str, Any]) -> None:
    """Restore the previously admitted coherent artifact set after a refused stamp."""
    blueprint = out.parent / "blueprint"
    previous_source = snapshot.get("source")
    if previous_source is None:
        out.unlink(missing_ok=True)
    else:
        out.write_bytes(previous_source)
    if blueprint.exists():
        shutil.rmtree(blueprint)
    previous_blueprint = snapshot.get("blueprint")
    if isinstance(previous_blueprint, dict):
        for relative, data in previous_blueprint.items():
            destination = blueprint / str(relative)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
    previous_plan = snapshot.get("plan")
    if plan_md is not None and isinstance(previous_plan, bytes):
        plan_md.write_bytes(previous_plan)
    previous_latches = snapshot.get("latches")
    if isinstance(previous_latches, dict):
        for raw_path, data in previous_latches.items():
            path = Path(str(raw_path))
            if data is None:
                path.unlink(missing_ok=True)
            elif isinstance(data, bytes):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)


def _path_matches_bound(path: str, bound: str) -> bool:
    candidate = path.strip().lstrip("./")
    limit = bound.strip().lstrip("./")
    if not candidate or not limit:
        return False
    if candidate == limit.rstrip("/"):
        return True
    prefix = limit if limit.endswith("/") else f"{limit}/"
    return candidate.startswith(prefix)


def _declared_rollback(plan: Mapping[str, Any]) -> dict[str, str]:
    stress = plan.get("stress_test") if isinstance(plan.get("stress_test"), dict) else {}
    strategy = _one_line(stress.get("rollback")) if isinstance(stress, dict) else ""
    return {
        "strategy": strategy or "discard_unaccepted_artifacts_or_revert_local_commit",
        "trigger": "validation_failure_or_scope_violation",
        "validation": "git status --short",
    }


def _authorization_ceiling(plan: Mapping[str, Any], writes: bool) -> dict[str, bool]:
    envelope = (
        plan.get("execution_envelope") if isinstance(plan.get("execution_envelope"), dict) else {}
    )
    network = envelope.get("network") if isinstance(envelope.get("network"), dict) else {}
    mode = str(network.get("mode") or "none")
    complexity = plan.get("complexity") if isinstance(plan.get("complexity"), dict) else {}
    return {
        "inspect": True,
        "local_write": writes,
        "commit": writes,
        "push": False,
        "pull_request": False,
        "merge": False,
        "publish_or_release": False,
        "deploy_or_migrate": bool(writes and complexity.get("migration_required")),
        "destructive_change": False,
        "external_message": mode == "bounded_external_write",
    }


def _refuse_forbidden_writes(plan: Mapping[str, Any], files: list[str]) -> None:
    handoff = plan.get("gmp_handoff") if isinstance(plan.get("gmp_handoff"), dict) else {}
    forbidden = [str(item) for item in handoff.get("must_not_modify") or [] if str(item).strip()]
    blocked = [
        path for path in files if any(_path_matches_bound(path, bound) for bound in forbidden)
    ]
    if blocked:
        raise RenderError(
            [
                "todo writes a path the plan forbids: "
                + ", ".join(blocked)
                + "; gmp_handoff.must_not_modify is an authorized-write bound"
            ]
        )


def _clear_plan_pipeline_latch(plan_md: Path, repo_root: Path) -> None:
    """Clear the plan-pipeline latch bound to the stamped plan (best-effort).

    The plan-kernel gate routes an unadmitted campaign plan's repair through
    this renderer, so the repair is complete only when the latch clears —
    exactly as run_plan_pipeline.py clears it for simple plans. A latch the
    renderer cannot clear is reported; it never flips ADMITTED.
    """
    hooks = GOV_ROOT / "ops" / "hooks"
    if not hooks.is_dir():
        return
    if str(hooks) not in sys.path:
        sys.path.insert(0, str(hooks))
    try:
        import plan_kernel_gate  # noqa: PLC0415 - imported only after the stamp
    except Exception as exc:  # noqa: BLE001 - a missing gate must not un-admit
        print(f"WARN: plan pipeline latch not checked: {exc}", file=sys.stderr)
        return
    for workspace in {repo_root.resolve(), Path.cwd().resolve()}:
        try:
            plan_kernel_gate.clear_pipeline_required(workspace, plan_md)
        except OSError:
            continue


def check_admission(source_path: Path, repo_root: Path, *, blueprint_dir: Path) -> dict[str, Any]:
    """Judge the rendered source with Program Execution's own front door and compiler.

    A passing admission leaves the compiled blueprint at ``blueprint_dir``.
    A refusal deletes that directory.
    """
    if str(PE_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(PE_SCRIPTS))
    campaign_input = _load("l9_plan_pe_campaign_input", PE_SCRIPTS / "campaign_input.py")
    try:
        found = campaign_input.classify(source_path)
        if found.kind is not campaign_input.CampaignInputKind.CAMPAIGN_SOURCE_V2:
            raise RenderError([f"rendered source classified as {found.kind.value}, not v2"])
        warnings = campaign_input.preflight(found)
    except campaign_input.CampaignInputRejected as exc:
        raise RenderError([f"PE front door rejected the source: {exc.render()}"]) from exc
    compiler = _load(
        "l9_plan_pe_compile_campaign_source", PE_SCRIPTS / "compile_campaign_source.py"
    )
    launchability = _load("l9_plan_pe_launchability", PE_SCRIPTS / "launchability.py")
    stack = _load("l9_plan_pe_context7_stack_proof", PE_SCRIPTS / "context7_stack_proof.py")
    document = yaml.safe_load(source_path.read_text(encoding="utf-8"))
    # compile_source writes a staging directory beside this path and swaps it
    # into place. The path must not already exist, or instantiate refuses.
    if blueprint_dir.exists():
        shutil.rmtree(blueprint_dir)
    blueprint_dir.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="l9-plan-campaign-") as raw:
            # The same stack proof the renderer uses at admission. make campaign
            # on a rendered plan does not run it again.
            receipt = stack.prove_stack(campaign_input.seed_view(document), primed_dir=Path(raw))
            compiler.compile_source(source_path, blueprint_dir, stack_proof=Path(receipt["path"]))
        report = launchability.check_tasks(
            launchability.blueprint_tasks(blueprint_dir), repo_root, infer=False
        )
    except Exception as exc:  # noqa: BLE001 - every compile failure is a refusal
        shutil.rmtree(blueprint_dir, ignore_errors=True)
        raise RenderError([f"PE compiler refused the source: {exc}"]) from exc
    if not report.get("launchable") or report.get("synthesized_validations"):
        shutil.rmtree(blueprint_dir, ignore_errors=True)
    if not report.get("launchable"):
        raise RenderError(
            [
                f"{item.get('task_id')}: {item.get('code')} — {item.get('remedy')}"
                for item in report.get("blockers") or []
            ]
        )
    if report.get("synthesized_validations"):
        raise RenderError(["launchability had to synthesize validations; declare them in the plan"])
    return {
        "front_door": "campaign-source.v2",
        "route": found.route,
        "preflight_warnings": list(warnings),
        "compiled": True,
        "launchable": True,
        "task_count": report.get("task_count"),
        "blueprint": str(blueprint_dir.resolve()),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("plan", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--target", default=None, help="OWNER/REPO the campaign changes")
    parser.add_argument("--campaign-id", default=None)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--no-check", action="store_true", help="render only (tests)")
    parser.add_argument(
        "--plan-md",
        type=Path,
        default=None,
        help="record campaign_source and campaign_blueprint on this .plan.md",
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--gar-run", type=Path, default=None)
    args = parser.parse_args(argv)
    if not campaign_consumer_installed():
        if args.json:
            print(json.dumps({"status": "REFUSED", "errors": [NOT_INSTALLED]}, indent=2))
        else:
            print(f"REFUSED: {NOT_INSTALLED}", file=sys.stderr)
        return 1
    if str(SCRIPTS) not in sys.path:
        # The validator imports its sibling `paths`; loaded by path from another
        # caller, the skill's scripts directory is not otherwise importable.
        sys.path.insert(0, str(SCRIPTS))
    validator = _load("l9_plan_validate_plan_document", SCRIPTS / "validate_plan_document.py")
    plan_path = args.plan.resolve()
    errors = validator.validate_path(plan_path)
    try:
        if errors:
            raise RenderError([f"PLAN_DOCUMENT invalid: {error}" for error in errors])
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        repo_root = args.repo_root.resolve()
        if not args.no_check and args.plan_md is None:
            raise RenderError(
                [
                    "a campaign render that admits must stamp the plan: pass --plan-md "
                    "<the projected .plan.md>. A run that admits the YAML and skips the "
                    "stamp is not a deliverable."
                ]
            )
        if not args.no_check and args.plan_md is not None:
            plan_text = args.plan_md.read_text(encoding="utf-8") if args.plan_md.is_file() else ""
            if not re.match(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", plan_text, re.S):
                raise RenderError(
                    [f"{args.plan_md} has no YAML frontmatter to record campaign paths on"]
                )
        campaign_id = resolve_campaign_id(plan, args.campaign_id)
        target = resolve_target(plan, args.target, repo_root)
        declared = (plan.get("campaign") or {}).get("target_repository")
        if args.target and declared and str(declared) != str(args.target):
            raise RenderError(
                [f"--target {args.target!r} conflicts with campaign.target_repository {declared!r}"]
            )
        source = render(
            plan,
            target=target,
            campaign_id=campaign_id,
            repo_root=repo_root,
            plan_md=args.plan_md,
            plan_path=plan_path,
            gar_run=args.gar_run,
        )
        out = (
            args.out or repo_root / ".l9" / "plans" / campaign_id / "CAMPAIGN_SOURCE.yaml"
        ).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        # Judge a staged copy; only an admitted source replaces the handoff path,
        # so a refused re-render never destroys a previously admitted one.
        staged = out.with_name(f".{out.stem}.staged-{os.getpid()}{out.suffix or '.yaml'}")
        staged.write_text(
            yaml.safe_dump(source, sort_keys=False, allow_unicode=True, width=100),
            encoding="utf-8",
        )
        staged_blueprint = out.parent / f"blueprint.staged-{os.getpid()}"
        blueprint_path: Path | None = None
        source_sha256 = ""
        snapshot = _snapshot_admitted_set(
            out,
            args.plan_md.resolve() if args.plan_md is not None else None,
            args.repo_root.resolve(),
        )
        promoted = False
        try:
            if args.no_check:
                if args.plan_md is not None:
                    raise RenderError(
                        ["--plan-md requires the admission check that persists the blueprint"]
                    )
                admission = {"skipped": True}
            else:
                admission = check_admission(staged, repo_root, blueprint_dir=staged_blueprint)
            os.replace(staged, out)
            promoted = True
            if not args.no_check:
                final_blueprint = out.parent / "blueprint"
                if final_blueprint.exists():
                    shutil.rmtree(final_blueprint)
                staged_blueprint.rename(final_blueprint)
                blueprint_path = final_blueprint.resolve()
                source_sha256 = bind_blueprint_to_source(blueprint_path, out)
                admission["blueprint"] = str(blueprint_path)
                admission["source_sha256"] = source_sha256
                admission["blueprint_sha256"] = blueprint_digest(blueprint_path)
            if args.plan_md is not None and blueprint_path is not None:
                record_plan_paths(
                    args.plan_md.resolve(),
                    out,
                    blueprint_path,
                    source_sha256,
                    str(admission.get("blueprint_sha256") or ""),
                )
                _clear_plan_pipeline_latch(args.plan_md.resolve(), repo_root)
        except Exception:
            if promoted:
                _restore_admitted_set(
                    out,
                    args.plan_md.resolve() if args.plan_md is not None else None,
                    snapshot,
                )
            raise
        finally:
            # Admitted: the yaml is already at --out and the blueprint has been renamed.
            # Refused or interrupted: discard both staged artifacts.
            staged.unlink(missing_ok=True)
            if staged_blueprint.exists():
                shutil.rmtree(staged_blueprint, ignore_errors=True)
    except RenderError as exc:
        if args.json:
            print(json.dumps({"status": "REFUSED", "errors": exc.errors}, indent=2))
        else:
            print("REFUSED: the plan is not an admissible campaign-source.v2", file=sys.stderr)
            for error in exc.errors:
                print(f"  - {error}", file=sys.stderr)
        return 1
    next_lines: list[str] = []
    if args.plan_md is not None and blueprint_path is not None:
        next_lines.append(
            'make -C "$HOME/.cursor-governance" campaign INTENT='
            + str(args.plan_md.resolve())
            + ' WS="$PWD"'
        )
    result = {
        "status": "ADMITTED" if not args.no_check else "RENDERED",
        "campaign_id": campaign_id,
        "target": target,
        "source": str(out),
        "admission": admission,
        "blueprint": str(blueprint_path) if blueprint_path is not None else "",
        "next": next_lines,
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{result['status']}: {out}")
        print(f"  campaign_id: {campaign_id}  target: {target}")
        if next_lines:
            print("  next (any instructed agent may run it; CL16):")
            for line in next_lines:
                print(f"    {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
