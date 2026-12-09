from __future__ import annotations

import fnmatch
import re
import shlex
from pathlib import Path
from typing import Any

from .common import digest_object, load_json, write_json
from .ledger import EventLedger
from .runtime import verification_receipt_path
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

    A path under a FORBIDDEN_WRITE_DIRECTORIES name, at any depth, matches no
    pattern.

    ``PurePosixPath.match`` used to be a fallback here. It is right-anchored
    (it matches a suffix of the path's segments), so a pattern also matched the
    same name under any parent directory. For a root-anchored match it accepts
    nothing ``fnmatchcase`` does not already accept, because ``*`` in
    ``fnmatchcase`` also crosses ``/``; dropping it removes only the suffix
    matches.
    """
    normalized = normalize_repo_path(path, allow_glob=False)
    # No scope grants a path under a forbidden directory (#1468): a broad glob
    # such as `**/*.md` stays a valid scope, and `*` crosses `/`, so without this
    # it would also match `.l9/notes.md`. Refused here, where every write-scope
    # check (verify gate, mediated writes, generator outputs) asks.
    if forbidden_write_directory(normalized) is not None:
        return False
    for raw in patterns:
        directory_scope = isinstance(raw, str) and raw.strip().replace("\\", "/").endswith("/")
        pattern = normalize_repo_path(raw, allow_glob=True)
        if directory_scope and (normalized == pattern or normalized.startswith(pattern + "/")):
            return True
        if fnmatch.fnmatchcase(normalized, pattern):
            return True
    return False


#: Directory names no worker write may land under, at any depth (#1468, lane PE-A).
#: Control state (.l9, .git), the governance symlink plane (.cursor-commands) and
#: tool caches (.venv, node_modules, __pycache__): formatters and linters ignore
#: them, so a write there is never checked, and some are not the repository's.
#: environment/program-execution/scripts/campaign_input.py refuses a scope that can
#: name one at intake and restates this tuple; a test holds the two equal.
FORBIDDEN_WRITE_DIRECTORIES = (
    ".l9",
    ".cursor-commands",
    ".git",
    ".venv",
    "node_modules",
    "__pycache__",
)


def forbidden_write_directory(path: str) -> str | None:
    """The forbidden directory a repository path lies under, or None."""
    parts = str(path).replace("\\", "/").split("/")
    for part in parts:
        if part in FORBIDDEN_WRITE_DIRECTORIES:
            return part
    return None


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
            if (
                not isinstance(item, dict)
                or not {"command", "outputs"} <= set(item) <= GENERATOR_FIELDS
            ):
                raise ContractError(
                    f"generators[{index}] must be exactly {{command, outputs}} plus an "
                    "optional network"
                )
            command = item["command"]
            if not isinstance(command, str) or not command.strip() or "\n" in command:
                raise ContractError(f"generators[{index}].command must be one non-empty line")
            outputs = item["outputs"]
            if not isinstance(outputs, list) or not outputs:
                raise ContractError(f"generators[{index}].outputs must be a non-empty list")
            entry: dict[str, Any] = {
                "command": command.strip(),
                "outputs": [normalize_repo_path(pattern) for pattern in outputs],
            }
            if "network" in item:
                entry["network"] = _generator_network(index, item["network"])
            normalized.append(entry)
        out["generators"] = normalized
    return out


#: The keys a `generators` entry may carry (P1-B; `network` lane PEC-GENERATORS).
GENERATOR_FIELDS = frozenset({"command", "outputs", "network"})

#: One exact, lowercase DNS host name: no scheme, port, path or wildcard.
GENERATOR_NETWORK_HOST = re.compile(
    r"^(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*$"
)


def _generator_network(index: int, network: Any) -> list[str]:
    """A generator's declared hosts, or ContractError naming the field."""
    if not isinstance(network, list) or not network:
        raise ContractError(f"generators[{index}].network must be a non-empty list of hosts")
    hosts: list[str] = []
    for host in network:
        if not isinstance(host, str) or not GENERATOR_NETWORK_HOST.match(host):
            raise ContractError(
                f"generators[{index}].network entry {host!r} is not one exact lowercase host "
                "(no scheme, port, path or wildcard)"
            )
        if host in hosts:
            raise ContractError(f"generators[{index}].network repeats {host!r}")
        hosts.append(host)
    return hosts


def command_argv(command: str) -> tuple[str, ...]:
    """A command as the argv it runs, so spacing between tokens never decides equality."""
    try:
        return tuple(shlex.split(command))
    except ValueError:
        return tuple(command.split())


def generator_validation_overlap(
    generators: list[Any], validation_commands: list[Any]
) -> list[tuple[int, str]]:
    """`(index, command)` of each generator that is also a validation command.

    A generator rewrites files; a validation command observes them. One command in
    both roles would let verify's own evidence regenerate what it checks, and would
    hand the worker the generator as a raw, unmediated grant (lane PEC-GENERATORS).
    """
    validations = {
        command_argv(command)
        for command in validation_commands
        if isinstance(command, str) and command.strip()
    }
    return [
        (index, str(item.get("command")))
        for index, item in enumerate(generators)
        if isinstance(item, dict)
        and isinstance(item.get("command"), str)
        and command_argv(item["command"]) in validations
    ]


#: Optional Source Contract fields for declared verify checks (lane PE-B). Each one
#: only adds a check `verify` evaluates; none widens what the worker may write.
DECLARED_CHECK_FIELDS = frozenset({"invariant_paths", "git_blob_equals", "declared_pins"})

#: `git:<repository_id>@<rev>:<path>`, the same grammar `pec write-from-git` takes.
GIT_SOURCE_SPEC = re.compile(r"^git:(?P<repo>[^@\s]+)@(?P<rev>[^:\s]+):(?P<path>\S+)$")
_PIN = re.compile(r"^(?:(?:sha256:)?[0-9a-f]{64}|[0-9a-f]{40})$")


def _declared_path(field: str, value: Any) -> str:
    """One exact repository path of a declared check, or ContractError naming the field."""
    try:
        return normalize_repo_path(value, allow_glob=False)
    except ContractError as exc:
        raise ContractError(f"{field}: {exc}") from exc


def _declared_check_declarations(contract: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize the PE-B declared-check fields; absent fields stay absent."""
    out: dict[str, Any] = {}
    if "invariant_paths" in contract:
        paths = contract["invariant_paths"]
        if not isinstance(paths, list) or not paths:
            raise ContractError("invariant_paths must be a non-empty list of repository paths")
        out["invariant_paths"] = sorted({_declared_path("invariant_paths", path) for path in paths})
    if "git_blob_equals" in contract:
        entries = contract["git_blob_equals"]
        if not isinstance(entries, list) or not entries:
            raise ContractError("git_blob_equals must be a non-empty list")
        normalized: list[dict[str, str]] = []
        for index, item in enumerate(entries):
            if not isinstance(item, dict) or set(item) != {"path", "source"}:
                raise ContractError(f"git_blob_equals[{index}] must be exactly {{path, source}}")
            source = item["source"]
            match = GIT_SOURCE_SPEC.match(source.strip()) if isinstance(source, str) else None
            if match is None:
                raise ContractError(
                    f"git_blob_equals[{index}].source must be git:<repository_id>@<rev>:<path>"
                )
            _declared_path(f"git_blob_equals[{index}].source", match.group("path"))
            normalized.append(
                {
                    "path": _declared_path(f"git_blob_equals[{index}].path", item["path"]),
                    "source": source.strip(),
                }
            )
        out["git_blob_equals"] = normalized
    if "declared_pins" in contract:
        pins = contract["declared_pins"]
        if not isinstance(pins, list) or not pins:
            raise ContractError("declared_pins must be a non-empty list")
        for pin in pins:
            if not isinstance(pin, str) or not _PIN.match(pin):
                raise ContractError(
                    f"declared_pins entry {pin!r} is not a sha256 digest or a 40-hex commit"
                )
        out["declared_pins"] = sorted(set(pins))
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
    allowed = required | {
        "kernel_profile",
        "consumers",
        "entrypoints",
        "projection_context",
        "allowed_commands",
    }
    allowed |= MEDIATED_WRITE_FIELDS
    allowed |= DECLARED_CHECK_FIELDS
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
    validated = {
        **contract,
        "requested_actions": sorted(set(actions)),
        "writable_paths": sorted(set(writable)),
        "validation_commands": list(dict.fromkeys(commands)),
        **_mediated_write_declarations(contract),
        **_declared_check_declarations(contract),
    }
    overlap = generator_validation_overlap(
        validated.get("generators") or [], validated["validation_commands"]
    )
    if overlap:
        index, command = overlap[0]
        raise ContractError(
            f"generators[{index}] {command!r} is also a validation command; a generator "
            "may never be declared as a validation command"
        )
    if "allowed_commands" in contract:
        validated["allowed_commands"] = validate_allowed_commands(contract["allowed_commands"])
    return validated


#: The only operator an `allowed_commands` entry may use: a composite `a && b`.
ALLOWED_COMMAND_OPERATOR = "&&"
#: Shell syntax an `allowed_commands` entry may not carry. Each would make one grant cover
#: commands nobody declared: other operators chain or redirect, substitution and
#: expansion assemble the command at run time, and globs widen an exact match.
_ALLOWED_COMMAND_FORBIDDEN = (
    ";", "|", "&", ">", "<", "$", "`", "(", ")", "{", "}", "*", "?", "[", "]", "~", "\\",
)  # fmt: skip


def allowed_command_error(command: Any) -> str | None:
    """Why ``command`` is not an admissible `allowed_commands` entry, or None (P1-F).

    An entry is an exact command, or a composite of exact commands joined by `&&`, each
    of which the worker allow-list renders as its own exact grant. It names no path
    outside the repository: no absolute path, no `..` segment, no home-relative path.
    """
    import shlex  # local: this module's import block is shared with concurrent lanes

    if not isinstance(command, str) or not command.strip():
        return "allowed_commands entry must be a non-empty string"
    value = command.strip()
    if any(char in value for char in ("\x00", "\r", "\n")):
        return f"allowed_commands entry must be a single line: {value!r}"
    components = [part.strip() for part in value.split(ALLOWED_COMMAND_OPERATOR)]
    if any(not part for part in components):
        return f"allowed_commands entry has an empty component around '&&': {value!r}"
    for part in components:
        bad = sorted({char for char in _ALLOWED_COMMAND_FORBIDDEN if char in part})
        if bad:
            return (
                f"allowed_commands entry {value!r} uses shell syntax outside the composite "
                f"grammar (only '&&' may join exact commands): {' '.join(bad)}"
            )
        try:
            shlex.split(part)
        except ValueError:
            return f"allowed_commands entry is not valid shell syntax: {value!r}"
        from .validation_ceiling import path_outside_repository  # local: shared imports

        outside = path_outside_repository(part)
        if outside is not None:
            return (
                f"allowed_commands entry {value!r} names a path outside the repository: {outside}"
            )
        ceiling = _declared_component_ceiling(part)
        if ceiling is not None:
            return f"allowed_commands entry {value!r}: {ceiling}"
    return None


def _declared_component_ceiling(component: str) -> str | None:
    """Why one declared component exceeds the worker command ceiling, or None.

    The ceiling is `peer_execution.validation_command`, which the renderer applies
    at launch. The controller template is self-contained and does not import
    peer_execution, so it carries that module byte for byte as
    `pec/validation_ceiling.py`; a P1-F test holds the two identical.
    """
    from .validation_ceiling import declared_command_error  # local: shared import block

    return declared_command_error(component)


def validate_allowed_commands(value: Any) -> list[str]:
    """The task's declared `allowed_commands`, or ContractError naming the first defect."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ContractError("allowed_commands must be a list of command strings")
    commands: list[str] = []
    for item in value:
        error = allowed_command_error(item)
        if error is not None:
            raise ContractError(error)
        commands.append(item.strip())
    return list(dict.fromkeys(commands))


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
    # The commands the task declares it needs beyond validation (P1-F). Carried from the
    # locked task source; the worker allow-list is rendered from exactly these.
    declared = source.get("allowed_commands")
    if declared:
        payload["allowed_commands"] = validate_allowed_commands(declared)
    for field in sorted(MEDIATED_WRITE_FIELDS | DECLARED_CHECK_FIELDS):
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
                # The hosts the Controller's proxy forwards for this generator; any
                # other host refuses the run by name (lane PEC-GENERATORS).
                "network": list(generator.get("network") or []),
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


#: Evidence kind of an owner's own statement accepting a decision (lane P1-E, D1 = C).
OWNER_STATEMENT_KIND = "owner_statement"


def decision_provenance(db: StateDB, task: dict[str, Any]) -> list[dict[str, Any]]:
    """How each required decision of ``task`` was accepted: the owner's statement it rests
    on, relayed or direct, with its source_ref. Shown on the claim record and the worker
    brief so a relayed acceptance is visible on every task it unblocks."""
    labels: list[dict[str, Any]] = []
    for decision_id in task.get("required_decisions") or []:
        decision = db.decision(decision_id)
        if decision is None:
            continue
        for evidence_id in decision["evidence_ids"]:
            item = db.evidence(evidence_id)
            if not item or item.get("kind") != OWNER_STATEMENT_KIND:
                continue
            labels.append(
                {
                    "decision_id": decision_id,
                    "source": item.get("source"),
                    "source_ref": item.get("source_ref"),
                    "said_at": item.get("said_at"),
                    "recorded_by": item.get("recorded_by"),
                    "evidence_id": evidence_id,
                }
            )
    return labels


def _provenance_lines(labels: list[dict[str, Any]]) -> list[str]:
    """Worker-brief lines naming each owner decision this task rests on."""
    if not labels:
        return []
    return [
        "Owner decisions this task rests on:",
        *[
            f"- `{item['decision_id']}`: source: {item['source']}; "
            f"source_ref: {item['source_ref']}; said_at: {item['said_at']}"
            for item in labels
        ],
        "",
    ]


#: Bytes of each failing validation stream a retry carries forward. The
#: verification receipt already holds a tail; this bounds the copy again so a
#: chatty command cannot bloat every later contract.
PRIOR_EVIDENCE_STREAM_TAIL = 4000

_EVIDENCE_ATTEMPT = re.compile(r"-(\d+)$")


def prior_attempt_evidence(
    db: StateDB, workspace: Path, task_id: str, attempt_number: int
) -> dict[str, Any] | None:
    """The previous attempt's controller verification, carried into a retry (#1451).

    Read from the canonical receipt record (durable typed state), never from a
    file alone or from conversation. None on a first attempt. A retry whose
    earlier attempt left no canonical verification states that explicitly
    (``UNAVAILABLE``) instead of rendering as though nothing had failed.
    """
    if attempt_number <= 1:
        return None
    record = db.receipt_by_artifact(str(verification_receipt_path(workspace, task_id)))
    payload = dict((record or {}).get("payload") or {})
    match = _EVIDENCE_ATTEMPT.search(str(payload.get("evidence_id") or ""))
    verified_attempt = int(match.group(1)) if match else None
    if (
        str(payload.get("task_id") or "") != task_id
        or verified_attempt is None
        or verified_attempt >= attempt_number
    ):
        return {
            "status": "UNAVAILABLE",
            "reason": "no canonical controller verification recorded for an earlier attempt",
        }
    tail = PRIOR_EVIDENCE_STREAM_TAIL
    return {
        "status": "AVAILABLE",
        "attempt_number": verified_attempt,
        "verification_id": str(payload.get("verification_id") or ""),
        "evidence_id": str(payload.get("evidence_id") or ""),
        "receipt_digest": str(payload.get("receipt_digest") or ""),
        "verified_at": str(payload.get("verified_at") or ""),
        "verdict": str(payload.get("verdict") or "UNKNOWN"),
        "kernel_verdict": str(payload.get("kernel_verdict") or "UNKNOWN"),
        "failing_gates": {
            str(name): str(value)
            for name, value in sorted((payload.get("gates") or {}).items())
            if value != "PASS"
        },
        "failing_validations": [
            {
                "command": str(item.get("command") or ""),
                "status": str(item.get("status") or "UNKNOWN"),
                "exit_code": item.get("exit_code"),
                "stdout_tail": str(item.get("stdout") or "")[-tail:],
                "stderr_tail": str(item.get("stderr") or "")[-tail:],
            }
            for item in payload.get("validations") or []
            if isinstance(item, dict) and item.get("status") != "PASS"
        ],
    }


def _prior_evidence_lines(evidence: dict[str, Any] | None) -> list[str]:
    """Worker-brief section for a retry; empty on a first attempt."""
    if evidence is None:
        return []
    if evidence["status"] != "AVAILABLE":
        return [
            "Prior attempt evidence:",
            f"- UNAVAILABLE: {evidence['reason']}",
            "",
        ]
    lines = [
        f"Prior attempt evidence (attempt {evidence['attempt_number']}, "
        f"verdict {evidence['verdict']}, evidence `{evidence['evidence_id']}`, "
        f"receipt digest `{evidence['receipt_digest']}`):",
        "This is a retry. Address these failures; do not repeat the prior attempt unchanged.",
        *[f"- gate `{name}`: {value}" for name, value in evidence["failing_gates"].items()],
    ]
    for item in evidence["failing_validations"]:
        lines.append(
            f"- validation `{item['command']}`: {item['status']} (exit {item['exit_code']})"
        )
        for label in ("stdout_tail", "stderr_tail"):
            if item[label].strip():
                body = [f"  {row}" for row in item[label].splitlines()]
                lines += [f"  {label}:", "  ```", *body, "  ```"]
    return [*lines, ""]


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
    prior = prior_attempt_evidence(db, workspace, task_id, attempt_number)
    if prior is not None:
        rendered["prior_attempt_evidence"] = prior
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
                *_provenance_lines(decision_provenance(db, task)),
                *_prior_evidence_lines(prior),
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
