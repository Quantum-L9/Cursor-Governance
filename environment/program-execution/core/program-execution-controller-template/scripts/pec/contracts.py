from __future__ import annotations

import fnmatch
import re
from pathlib import Path
from typing import Any

from .common import digest_object, load_json, write_json
from .ledger import EventLedger
from .state import StateDB

ACTIONS = {
    "inspect",
    "local_write",
    "commit",
    "push",
    "pull_request",
    "merge",
    "publish_or_release",
    "deploy_or_migrate",
    "destructive_change",
    "external_message",
}
# The only actions a repo-local Source Contract may request. Remote mutation is
# denied in the universal Controller core, so no remote action is projectable.
REPO_LOCAL_ACTIONS = ("inspect", "local_write", "commit")
# Actions the sealed local runner performs itself. Anything outside this set
# needs an adapter this core does not install, so a task requesting it is not
# eligible to claim. `commit` belongs here: a verified local commit is the
# runner's terminal effect, not an external capability.
LOCALLY_EXECUTABLE_ACTIONS = ("inspect", "local_write", "commit", "destructive_change")
RISK_ORDER = {"T0": 0, "T1": 1, "T2": 2, "T3": 3, "T4": 4}


class ContractError(RuntimeError):
    pass


def normalize_repo_path(value: Any, *, allow_glob: bool = True) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractError("repository path must be a non-empty string")
    raw = value.strip().replace("\\", "/")
    if raw.startswith("/") or re.match(r"^[A-Za-z]:/", raw):
        raise ContractError(f"absolute path forbidden: {value}")
    if raw.startswith("~") or "\x00" in raw:
        raise ContractError(f"unsafe path forbidden: {value}")
    parts = [part for part in raw.split("/") if part not in {"", "."}]
    if ".." in parts:
        raise ContractError(f"path traversal forbidden: {value}")
    if not parts:
        raise ContractError("empty repository path")
    if parts[0] in {
        ".git",
        ".program-controller",
        ".pec",
        "runtime",
        "ledger",
        "receipts",
        "contracts",
    }:
        raise ContractError(f"controller or git internals forbidden: {value}")
    normalized = "/".join(parts)
    if not allow_glob and any(ch in normalized for ch in "*?["):
        raise ContractError(f"glob forbidden here: {value}")
    return normalized


def path_allowed(path: str, patterns: list[str]) -> bool:
    """Match a repository path against scope / do_not_build patterns.

    Every pattern is anchored at the repository root: it must match the whole
    normalized path. ``fnmatchcase`` compares the entire string, so
    ``.github/**`` matches ``.github/workflows/x.yml`` and never
    ``authority/admitted/.github/x.yml``.

    ``PurePosixPath.match`` used to be a fallback here. It is right-anchored
    (it matches a suffix of the path's segments), so a pattern also matched the
    same name under any parent directory. For a root-anchored match it accepts
    nothing ``fnmatchcase`` does not already accept, because ``*`` in
    ``fnmatchcase`` also crosses ``/``; dropping it removes only the suffix
    matches.
    """
    normalized = normalize_repo_path(path, allow_glob=False)
    for raw in patterns:
        directory_scope = isinstance(raw, str) and raw.strip().replace("\\", "/").endswith("/")
        pattern = normalize_repo_path(raw, allow_glob=True)
        if directory_scope and (normalized == pattern or normalized.startswith(pattern + "/")):
            return True
        if fnmatch.fnmatchcase(normalized, pattern):
            return True
    return False


#: Optional Source Contract fields for mediated writes (lane P1-B). A task may
#: declare the repositories `pec write-from-git` may copy from besides its own,
#: and the generators `pec run-generator` may run. Both only narrow what the
#: worker may do outside the effect hook; the write scope still bounds every path.
MEDIATED_WRITE_FIELDS = frozenset({"generators", "git_sources"})

#: The rule the rendered worker contract states (E4).
MEDIATED_WRITE_RULE = (
    "Every file you create or modify must be written through the Write or Edit tool, "
    "or through one of the two sanctioned Controller operations below. A file produced "
    "any other way -- cp, cat >, tee, or a script you run -- is an unmediated write and the "
    "Controller refuses the attempt, naming the path and, where known, the command that "
    "wrote it. Copy a file byte-exactly from git with write-from-git; produce declared "
    "generator outputs with run-generator. Both write only inside writable_paths."
)


def _mediated_write_declarations(contract: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize `git_sources` and `generators`; absent fields stay absent."""
    out: dict[str, Any] = {}
    if "git_sources" in contract:
        sources = contract["git_sources"]
        if not isinstance(sources, list):
            raise ContractError("git_sources must be a list")
        seen: list[str] = []
        for item in sources:
            if not isinstance(item, dict) or set(item) != {"repository_id"}:
                raise ContractError("each git_sources entry must be exactly {repository_id}")
            repository = item["repository_id"]
            if not isinstance(repository, str) or not repository.strip():
                raise ContractError("git_sources repository_id must be a non-empty string")
            if repository.strip() not in seen:
                seen.append(repository.strip())
        out["git_sources"] = [{"repository_id": repository} for repository in seen]
    if "generators" in contract:
        generators = contract["generators"]
        if not isinstance(generators, list):
            raise ContractError("generators must be a list")
        normalized: list[dict[str, Any]] = []
        for index, item in enumerate(generators):
            if not isinstance(item, dict) or set(item) != {"command", "outputs"}:
                raise ContractError(f"generators[{index}] must be exactly {{command, outputs}}")
            command = item["command"]
            if not isinstance(command, str) or not command.strip() or "\n" in command:
                raise ContractError(f"generators[{index}].command must be one non-empty line")
            outputs = item["outputs"]
            if not isinstance(outputs, list) or not outputs:
                raise ContractError(f"generators[{index}].outputs must be a non-empty list")
            normalized.append(
                {
                    "command": command.strip(),
                    "outputs": [normalize_repo_path(pattern) for pattern in outputs],
                }
            )
        out["generators"] = normalized
    return out


def validate_source_contract(contract: dict[str, Any], task: dict[str, Any]) -> dict[str, Any]:
    required = {
        "schema",
        "task_id",
        "target_id",
        "repository_id",
        "objective",
        "requested_actions",
        "acceptance_obligation_ids",
        "writable_paths",
        "verification_mechanisms",
        "validation_commands",
        "required_gate_ids",
        "required_evidence_ids",
        "risk_tier",
        "remote_mutation",
        "stop_conditions",
        "rollback",
    }
    allowed = required | {"kernel_profile", "consumers", "entrypoints", "projection_context"}
    allowed |= MEDIATED_WRITE_FIELDS
    missing = sorted(required - set(contract))
    unknown = sorted(set(contract) - allowed)
    if missing:
        raise ContractError(f"missing source-contract fields: {missing}")
    if unknown:
        raise ContractError(f"unsupported source-contract fields: {unknown}")
    if contract["schema"] != "program-execution-controller.source-contract.v2":
        raise ContractError("unsupported source-contract schema")
    if contract["task_id"] != task["id"]:
        raise ContractError("task ID mismatch")
    if contract["target_id"] != task["target_id"]:
        raise ContractError("target ID mismatch")
    if contract["repository_id"] != task.get("repository_id"):
        raise ContractError("repository ID mismatch")
    if task["execution_kind"] != "repo_local":
        raise ContractError("repository Source Contracts are only valid for repo_local tasks")
    if contract["remote_mutation"] != "denied":
        raise ContractError("remote mutation must be denied in the universal Controller core")
    actions = contract.get("requested_actions") or []
    if not actions or not set(actions) <= ACTIONS:
        raise ContractError("requested_actions contains unsupported values")
    ceiling = task.get("authorization_ceiling") or {}
    inflated = sorted(action for action in actions if not ceiling.get(action, False))
    if inflated:
        raise ContractError(f"Source Contract widens Blueprint authorization ceiling: {inflated}")
    if RISK_ORDER.get(contract["risk_tier"], -1) < RISK_ORDER.get(task["risk_tier"], -1):
        raise ContractError("Source Contract risk tier may not downgrade the Blueprint task risk")
    writable = [normalize_repo_path(value) for value in contract.get("writable_paths") or []]
    if "local_write" in actions and not writable:
        raise ContractError("local_write requires non-empty writable_paths")
    mechanisms = contract.get("verification_mechanisms") or []
    if not all(isinstance(item, dict) for item in mechanisms):
        raise ContractError("verification_mechanisms must contain typed objects")
    locked_mechanisms = task.get("verification_mechanisms") or []
    if mechanisms != locked_mechanisms:
        raise ContractError(
            "Source Contract must preserve Blueprint verification_mechanisms exactly"
        )
    commands = contract.get("validation_commands") or []
    if not all(isinstance(command, str) and command.strip() for command in commands):
        raise ContractError("validation commands must be non-empty strings")
    derived_commands = [
        str(item.get("command_or_inspection") or "")
        for item in mechanisms
        if item.get("method") in {"command", "command_and_inspection"}
    ]
    if commands != derived_commands:
        raise ContractError(
            "validation_commands must be the command-only projection of verification_mechanisms"
        )
    required_commands = set(task.get("required_validation_commands") or [])
    if not required_commands <= set(commands):
        raise ContractError(
            f"Source Contract omits Blueprint validation commands: {sorted(required_commands - set(commands))}"  # noqa: E501
        )
    if not set(task.get("required_acceptance") or []) <= set(
        contract.get("acceptance_obligation_ids") or []
    ):
        raise ContractError("Source Contract omits Blueprint acceptance obligations")
    if not set(task.get("completion_gates") or []) <= set(contract.get("required_gate_ids") or []):
        raise ContractError("Source Contract omits Blueprint completion gates")
    if not set(task.get("required_evidence") or []) <= set(
        contract.get("required_evidence_ids") or []
    ):
        raise ContractError("Source Contract omits Blueprint evidence obligations")
    if not contract.get("stop_conditions") or not contract.get("rollback"):
        raise ContractError("stop_conditions and rollback are required")
    rollback = contract.get("rollback")
    if isinstance(rollback, str) and "REPLACE_WITH" in rollback:
        raise ContractError("rollback placeholder REPLACE_WITH is forbidden")
    return {
        **contract,
        "requested_actions": sorted(set(actions)),
        "writable_paths": sorted(set(writable)),
        "validation_commands": list(dict.fromkeys(commands)),
        **_mediated_write_declarations(contract),
    }


def _task_source_from_lock(workspace: Path, task_id: str) -> dict[str, Any]:
    lock_path = workspace / "runtime" / "program-lock.json"
    lock = load_json(lock_path)
    for item in lock.get("tasks") or []:
        if item.get("id") == task_id:
            source = item.get("source")
            return source if isinstance(source, dict) else {}
    return {}


def draft_source_contract(
    db: StateDB, task_id: str, output: Path, *, workspace: Path | None = None
) -> Path:
    task = db.task(task_id)
    if task is None:
        raise ContractError(f"unknown task: {task_id}")
    if task["execution_kind"] != "repo_local" or not task.get("repository_id"):
        raise ContractError("task does not use a repository Source Contract")
    source = _task_source_from_lock(workspace, task_id) if workspace is not None else {}
    rollback = str((source.get("rollback") or {}).get("strategy") or "").strip()
    if not rollback or "REPLACE_WITH" in rollback:
        raise ContractError(
            "DEFINITION_INVALID: source.rollback.strategy missing or contains REPLACE_WITH"
        )
    writable = [
        str(item.get("location"))
        for item in (source.get("outputs") or [])
        if isinstance(item, dict) and item.get("location")
    ]
    # commit is a first-class action and the runner reaches a local commit, so
    # omitting it here drafted a contract that understated what the task would
    # actually do -- and left every downstream surface deriving commit authority
    # from something other than the locked ceiling. Projected when, and only
    # when, the locked task ceiling permits it; every remote action stays out of
    # the repo-local Source Contract, and `validate_source_contract` still
    # refuses anything the ceiling does not carry.
    requested = [
        action
        for action, allowed in task["authorization_ceiling"].items()
        if allowed and action in REPO_LOCAL_ACTIONS
    ]
    payload = {
        "schema": "program-execution-controller.source-contract.v2",
        "task_id": task_id,
        "target_id": task["target_id"],
        "repository_id": task["repository_id"],
        "objective": task["objective"],
        "requested_actions": requested or ["inspect"],
        "acceptance_obligation_ids": task["required_acceptance"],
        "writable_paths": writable,
        "verification_mechanisms": task.get("verification_mechanisms") or [],
        "validation_commands": task["required_validation_commands"],
        "required_gate_ids": task["completion_gates"],
        "required_evidence_ids": task["required_evidence"],
        "risk_tier": task["risk_tier"],
        "remote_mutation": "denied",
        "stop_conditions": ["stop_on_program_contract_scope_authority_or_base_state_drift"],
        "rollback": rollback,
        "kernel_profile": str(
            source.get("kernel_profile") or task.get("kernel_profile") or "BUILD"
        ),
    }
    if source.get("projection_context") is True or task.get("projection_context") is True:
        payload["projection_context"] = True
    for field in sorted(MEDIATED_WRITE_FIELDS):
        if field in source:
            payload[field] = source[field]
    payload = validate_source_contract(payload, task)
    write_json(output, payload)
    return output


def register_source_contract(
    db: StateDB,
    ledger: EventLedger,
    workspace: Path,
    task_id: str,
    source: Path,
    actor: str,
    replace: bool = False,
) -> dict[str, Any]:
    task = db.task(task_id)
    if task is None:
        raise ContractError(f"unknown task: {task_id}")
    contract = validate_source_contract(load_json(source), task)
    target = workspace / "contracts" / "source" / f"{task_id}.json"
    digest = digest_object(contract)
    if target.exists() and not replace:
        # The guard exists to stop a *conflicting* contract from silently
        # replacing a registered one. An identical contract replaces nothing, so
        # this is the same request arriving twice -- which is what re-preparing
        # an already-prepared campaign looks like from here. Requiring the
        # already-registered digest to match, and its recorded path to be this
        # target, keeps the state DB the authority rather than the bare file.
        registered_digest = str(task.get("source_contract_digest") or "")
        registered_path = str(task.get("source_contract_path") or "")
        if registered_digest == digest and registered_path == str(target):
            return {
                "status": "ALREADY_REGISTERED",
                "task_id": task_id,
                "path": str(target),
                "digest": digest,
            }
        raise ContractError("Source Contract already exists; explicit replacement is required")
    write_json(target, contract)
    db.update_task(
        task_id,
        source_contract_path=str(target),
        source_contract_digest=digest,
        scope_status="exact",
    )
    ledger.append(
        "SOURCE_CONTRACT_REGISTERED",
        actor,
        {"task_id": task_id, "path": str(target), "digest": digest, "replaced": bool(replace)},
    )
    return {"status": "REGISTERED", "task_id": task_id, "path": str(target), "digest": digest}


def _mediated_write_terms(rendered: dict[str, Any], workspace: Path) -> dict[str, Any]:
    """The mediated-write rule and the exact commands of its two operations (E4)."""
    pec = Path(__file__).resolve().parents[1] / "pec.py"
    base = f"python3 {pec}"
    task_id = rendered["task_id"]
    sources = [rendered["repository_id"]] + [
        item["repository_id"] for item in rendered.get("git_sources") or []
    ]
    operations = [
        {
            "operation": "write-from-git",
            "command": (
                f"{base} write-from-git {task_id} --workspace {workspace} "
                "--source git:<repository_id>@<rev>:<path> --dest <writable path>"
                " [--source-checkout <local clone, for a repository other than "
                f"{rendered['repository_id']}>]"
            ),
            "source_repositories": sources,
        }
    ]
    for index, generator in enumerate(rendered.get("generators") or []):
        operations.append(
            {
                "operation": "run-generator",
                "command": (
                    f"{base} run-generator {task_id} --workspace {workspace} --generator {index}"
                ),
                "runs": generator["command"],
                "outputs": list(generator["outputs"]),
            }
        )
    if len(operations) == 1:
        operations.append(
            {
                "operation": "run-generator",
                "command": "none: this contract declares no generators",
            }
        )
    return {"rule": MEDIATED_WRITE_RULE, "operations": operations}


def render_contract(
    db: StateDB, ledger: EventLedger, workspace: Path, task_id: str
) -> dict[str, Any]:
    task = db.task(task_id)
    if task is None:
        raise ContractError(f"unknown task: {task_id}")
    lease = db.active_lease_for_task(task_id)
    if lease is None:
        raise ContractError("active lease required")
    if task["runtime_state"] != "PREPARED":
        raise ContractError(
            f"task must be PREPARED before rendering, found {task['runtime_state']}"
        )
    if not task.get("source_contract_path"):
        raise ContractError("registered Source Contract required")
    source = load_json(Path(task["source_contract_path"]))
    source = validate_source_contract(source, task)
    if digest_object(source) != task["source_contract_digest"]:
        raise ContractError("Source Contract digest mismatch")
    program_digest = db.get_meta("program_digest")
    # Same authority start_task() allocates from: a dispatched-but-unsubmitted
    # generation has consumed its number and is never rendered again.
    attempt_number = db.next_execution_attempt_number(task_id)
    receipt_path = (
        workspace / "attempts" / task_id / f"attempt-{attempt_number:03d}" / "attempt-receipt.json"
    )
    rendered = {
        **source,
        "schema": "program-execution-controller.rendered-contract.v2",
        "program_digest": program_digest,
        "source_contract_digest": task["source_contract_digest"],
        "base_sha": lease["base_sha"],
        "branch": lease["branch"],
        "worktree": lease["worktree"],
        "lease_id": lease["lease_id"],
        "attempt_number": attempt_number,
        "attempt_receipt_path": str(receipt_path),
    }
    # Fresh attempt contracts are rendered from current durable typed state, so
    # each new attempt carries the active plan revision and any active Replan
    # Revision. Conversational history is never an input to rendering.
    from .replan import current_plan_revision

    plan = current_plan_revision(workspace)
    rendered["plan_revision"] = plan["plan_revision"]
    rendered["active_replan_revision_id"] = plan.get("active_replan_revision_id")
    rendered["mediated_writes"] = _mediated_write_terms(rendered, workspace)
    rendered["contract_digest"] = digest_object(rendered)
    target = workspace / "contracts" / "rendered" / f"{task_id}.json"
    write_json(target, rendered)
    brief = workspace / "contracts" / "rendered" / f"{task_id}.WORKER_BRIEF.md"
    brief.write_text(
        "\n".join(
            [
                f"# Worker Brief: {task_id}",
                "",
                f"Objective: {rendered['objective']}",
                "",
                f"kernel_profile: {rendered.get('kernel_profile') or 'BUILD'}",
                "",
                f"Target: `{rendered['target_id']}` / `{rendered['repository_id']}`",
                f"Worktree: `{rendered['worktree']}`",
                f"Base SHA: `{rendered['base_sha']}`",
                f"Program digest: `{rendered['program_digest']}`",
                f"Contract digest: `{rendered['contract_digest']}`",
                "",
                "Allowed actions:",
                *[f"- `{action}`" for action in rendered["requested_actions"]],
                "",
                "Writable paths:",
                *[f"- `{path}`" for path in rendered["writable_paths"]],
                "",
                "Verification mechanisms:",
                *[
                    f"- `{item['method']}`: {item['command_or_inspection']}"
                    for item in rendered["verification_mechanisms"]
                ],
                "",
                "Validation commands:",
                *[f"- `{command}`" for command in rendered["validation_commands"]],
                "",
                "Stop immediately on any program, contract, scope, authorization, lease, or base-state drift.",  # noqa: E501
                "Do not use remote credentials or claim independent verification.",
                "",
                "Mediated writes:",
                rendered["mediated_writes"]["rule"],
                *[
                    f"- `{item['operation']}`: `{item['command']}`"
                    for item in rendered["mediated_writes"]["operations"]
                ],
                "",
                f"Write the Attempt Receipt to `{rendered['attempt_receipt_path']}`.",
                "",
                (
                    "Worktree contract: leave changes dirty (uncommitted) OR commit them on "
                    + "this task branch — verification covers both. Declare EVERY touched path "
                    + "in `changed_files` exactly; commits happen later at campaign integration, "
                    + "not inside this task."
                ),
                "",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    # The brief is built only from the typed Rendered Contract fields above, so
    # it never carries kernel markdown. A filename substring lint used to run
    # here; it matched target-repository paths such as RELEASE_VALIDATION.md
    # and cited a decision that was never recorded, so it was removed.
    db.update_task(
        task_id,
        rendered_contract_path=str(target),
        rendered_contract_digest=rendered["contract_digest"],
    )
    db.transition_task(task_id, "CONTRACTED")
    db.update_lease(lease["lease_id"], contract_digest=rendered["contract_digest"])
    ledger.append(
        "CONTRACT_RENDERED",
        "controller",
        {
            "task_id": task_id,
            "path": str(target),
            "digest": rendered["contract_digest"],
            "lease_id": lease["lease_id"],
        },
    )
    return {
        "task_id": task_id,
        "contract": str(target),
        "worker_brief": str(brief),
        "contract_digest": rendered["contract_digest"],
    }
