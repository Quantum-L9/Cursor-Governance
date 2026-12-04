from __future__ import annotations

import inspect
import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml
from peer_execution.driver_execution import DriverExecutionAdapter
from peer_execution.execution import PeerExecutionAdapter
from peer_execution.imports import load_module
from peer_execution.profiles import load_profile_registry, resolve_profile_for_provider
from peer_execution.schema_registry import SchemaRegistry


def subsystem_root() -> Path:
    return Path(__file__).resolve().parents[1]


def repository_root() -> Path:
    return subsystem_root().parents[1]


def _required_string(name: str, value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value


def _subsystem_path(value: object, *, label: str) -> Path:
    relative = Path(_required_string(label, value))
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"{label} must stay inside Program Execution: {relative}")
    root = subsystem_root().resolve()
    target = (root / relative).resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"{label} escapes Program Execution: {relative}")
    if not target.is_file():
        raise ValueError(f"{label} does not exist: {relative}")
    return target


def load_registry() -> dict[str, Any]:
    path = subsystem_root() / "registry/EXECUTION_ADAPTER_REGISTRY.yaml"
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("execution adapter registry must be an object")
    if value.get("schema") != "program-execution-adapter.registry.v1":
        raise ValueError("unsupported execution adapter registry schema")
    entries = value.get("adapters")
    if not isinstance(entries, list) or not entries:
        raise ValueError("execution adapter registry requires adapters")
    adapter_ids: list[str] = []
    priorities: list[int] = []
    for item in entries:
        if not isinstance(item, Mapping):
            raise ValueError("execution adapter registry entries must be objects")
        adapter_ids.append(_required_string("adapter_id", item.get("adapter_id")))
        _subsystem_path(item.get("descriptor"), label="adapter descriptor")
        _subsystem_path(item.get("provider_module"), label="provider module")
        priority = item.get("priority")
        if isinstance(priority, bool) or not isinstance(priority, int) or priority < 1:
            raise ValueError("adapter priority must be a positive integer")
        priorities.append(priority)
    if len(set(adapter_ids)) != len(adapter_ids):
        raise ValueError("execution adapter registry contains duplicate adapter_id values")
    if len(set(priorities)) != len(priorities):
        raise ValueError("execution adapter registry contains duplicate priorities")
    return value


def registry_entry(adapter_id: str) -> dict[str, Any]:
    adapter_id = _required_string("adapter_id", adapter_id)
    entries = load_registry()["adapters"]
    matches = [item for item in entries if item.get("adapter_id") == adapter_id]
    if len(matches) != 1:
        raise ValueError(f"adapter registry entry not unique: {adapter_id}")
    return dict(matches[0])


def descriptor_for(adapter_id: str) -> dict[str, Any]:
    entry = registry_entry(adapter_id)
    path = _subsystem_path(entry.get("descriptor"), label="adapter descriptor")
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"adapter descriptor must be an object: {path}")
    errors = SchemaRegistry(subsystem_root()).validate_adapter_spec(value)
    if errors:
        raise ValueError(f"adapter descriptor schema errors: {errors}")
    if value.get("adapter_id") != adapter_id:
        raise ValueError(
            f"adapter descriptor identity mismatch: registry={adapter_id} "
            f"descriptor={value.get('adapter_id')!r}"
        )
    if value.get("adapter_kind") != entry.get("adapter_kind"):
        raise ValueError(f"adapter kind mismatch for {adapter_id}")
    return value


def _instantiate_class(provider: type, runtime_root: str | Path):
    parameters = inspect.signature(provider.__init__).parameters
    kwargs: dict[str, object] = {}
    if "runtime_root" in parameters:
        kwargs["runtime_root"] = runtime_root
    if "repository_root" in parameters:
        kwargs["repository_root"] = repository_root()
    if kwargs:
        return provider(**kwargs)
    return provider()


def _load_module(adapter_id: str):
    entry = registry_entry(adapter_id)
    provider_path = _subsystem_path(entry.get("provider_module"), label="provider module")
    return load_module(
        provider_path,
        "pes_provider_" + adapter_id.replace("-", "_"),
    )


def _load_thin_component(
    adapter_id: str,
    runtime_root: str | Path,
    module: object | None = None,
):
    loaded = module if module is not None else _load_module(adapter_id)
    provider_class = getattr(loaded, "PROVIDER_CLASS", None)
    if not inspect.isclass(provider_class):
        raise ValueError(f"thin execution module must expose PROVIDER_CLASS: {adapter_id}")
    provider = _instantiate_class(provider_class, runtime_root)
    if getattr(provider, "provider_id", None) != adapter_id:
        raise ValueError(f"thin execution component identity mismatch: {adapter_id}")
    for method in ("probe", "invoke", "poll", "cancel"):
        if not callable(getattr(provider, method, None)):
            raise ValueError(
                f"thin execution component missing required hook {method}: {adapter_id}"
            )
    return provider


def default_execution_profile_ref(adapter_id: str, entry: Mapping[str, Any]) -> str:
    """The profile a peer adapter falls back to when nothing names one.

    Precedence is explicit ref, then the provider's unique peer binding, then
    this. It used to be inferred in code from the descriptor (verifier ->
    reviewer-default, no local_write -> worker-read-only). An adapter's
    permission ceiling is registry data: EXECUTION_ADAPTER_REGISTRY.yaml names
    it per adapter, and validate_execution_adapters.py checks it exists and
    does not exceed the descriptor's capabilities.
    """
    ref = entry.get("default_execution_profile_ref")
    if not isinstance(ref, str) or not ref.strip():
        raise ValueError(
            f"adapter {adapter_id} declares no default_execution_profile_ref in "
            "EXECUTION_ADAPTER_REGISTRY.yaml; a peer adapter needs one or an explicit profile"
        )
    return ref


#: Budgets a campaign source may declare in program.budgets / tasks[].budgets.
BUDGET_KEYS = ("dispatch_seconds", "task_budget_minutes", "validation_timeout_seconds")
#: Resolved, ceiling-checked budgets for one Program, written by run_campaign
#: into the PEC workspace before execution and read by every execution side.
RESOLVED_BUDGETS_SCHEMA = "l9.program-execution.resolved-budgets.v1"
RESOLVED_BUDGETS_RELATIVE = Path("runtime") / "budgets.json"


class BudgetError(ValueError):
    """A declared budget cannot be applied: refused, never silently ignored (E6)."""


def budget_ceilings() -> dict[str, int]:
    """The governed ceilings, from registry/EXECUTION_PROFILE_REGISTRY.yaml (the authority)."""
    ceilings = load_profile_registry(subsystem_root()).get("budget_ceilings")
    if not isinstance(ceilings, Mapping) or set(ceilings) != set(BUDGET_KEYS):
        raise BudgetError(
            "EXECUTION_PROFILE_REGISTRY.yaml budget_ceilings is missing or incomplete"
        )
    return {key: int(ceilings[key]) for key in BUDGET_KEYS}


def check_budgets(scope: str, values: object, ceilings: Mapping[str, int]) -> dict[str, int]:
    """Validate one budgets mapping against the governed ceilings."""
    if values is None:
        return {}
    if not isinstance(values, Mapping):
        raise BudgetError(f"{scope}: budgets must be a mapping")
    checked: dict[str, int] = {}
    for key, value in values.items():
        if key not in BUDGET_KEYS:
            raise BudgetError(
                f"{scope}: unknown budget {key!r}; declarable budgets are {', '.join(BUDGET_KEYS)}"
            )
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise BudgetError(f"{scope}: {key} must be a positive integer, got {value!r}")
        if value > ceilings[key]:
            raise BudgetError(
                f"{scope}: {key}={value} exceeds the governed ceiling {ceilings[key]} "
                f"(registry/EXECUTION_PROFILE_REGISTRY.yaml budget_ceilings.{key})"
            )
        checked[str(key)] = int(value)
    return checked


def resolve_campaign_budgets(
    source: Mapping[str, Any], *, defaults: Mapping[str, int]
) -> dict[str, Any]:
    """Per-task budgets: task value, else campaign value, else today's default.

    `defaults` holds the code-owned defaults (task budget minutes, validation
    timeout). `dispatch_seconds` has no campaign-wide default here: absent, the
    execution profile's own value applies. Every declared value is checked
    against the registry ceiling; a budget on a task without an id is refused
    rather than dropped.
    """
    ceilings = budget_ceilings()
    program = source.get("program")
    program = program if isinstance(program, Mapping) else {}
    campaign = {
        **{key: int(value) for key, value in defaults.items()},
        **check_budgets("program.budgets", program.get("budgets"), ceilings),
    }
    tasks: dict[str, dict[str, int]] = {}
    for index, task in enumerate(source.get("tasks") or []):
        if not isinstance(task, Mapping):
            continue
        task_id = str(task.get("id") or "")
        if not task_id:
            if task.get("budgets") is not None:
                raise BudgetError(f"tasks[{index}].budgets: the task has no id to apply it to")
            continue
        declared = check_budgets(f"tasks[{task_id}].budgets", task.get("budgets"), ceilings)
        tasks[task_id] = {**campaign, **declared}
    return {
        "schema": RESOLVED_BUDGETS_SCHEMA,
        "ceilings": ceilings,
        "campaign": campaign,
        "tasks": tasks,
    }


def resolved_budgets_path(workspace: str | Path) -> Path:
    return Path(workspace) / RESOLVED_BUDGETS_RELATIVE


def write_resolved_budgets(workspace: str | Path, resolved: Mapping[str, Any]) -> Path:
    path = resolved_budgets_path(workspace)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(dict(resolved), indent=2, sort_keys=True) + "\n", "utf-8")
    os.replace(temporary, path)
    return path


def load_resolved_budgets(workspace: str | Path) -> dict[str, Any] | None:
    """The resolved budgets, re-checked against the current ceilings; None when absent."""
    path = resolved_budgets_path(workspace)
    if not path.is_file():
        return None
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, Mapping) or value.get("schema") != RESOLVED_BUDGETS_SCHEMA:
        raise BudgetError(f"{path} is not a {RESOLVED_BUDGETS_SCHEMA} document")
    ceilings = budget_ceilings()
    check_budgets(f"{path}: campaign", value.get("campaign"), ceilings)
    for task_id, budgets in (value.get("tasks") or {}).items():
        check_budgets(f"{path}: tasks[{task_id}]", budgets, ceilings)
    return dict(value)


def task_budgets(workspace: str | Path, task_id: str) -> dict[str, int]:
    """One task's resolved budgets; empty when no budgets were resolved."""
    resolved = load_resolved_budgets(workspace)
    if resolved is None:
        return {}
    tasks = resolved.get("tasks") or {}
    return dict(tasks.get(str(task_id)) or resolved.get("campaign") or {})


def _dispatch_overrides(runtime_root: str | Path) -> dict[str, Any]:
    """Declared dispatch_seconds for the Program whose runtime this adapter serves.

    The peer runtime lives at `<pec workspace>/runtime/peer-execution`, so the
    resolved budgets sit beside it in `<pec workspace>/runtime/budgets.json`.
    """
    workspace = Path(runtime_root).resolve().parent.parent
    resolved = load_resolved_budgets(workspace)
    if resolved is None:
        return {}
    campaign = (resolved.get("campaign") or {}).get("dispatch_seconds")
    tasks = {
        str(task_id): int(budgets["dispatch_seconds"])
        for task_id, budgets in (resolved.get("tasks") or {}).items()
        if isinstance(budgets, Mapping) and "dispatch_seconds" in budgets
    }
    overrides: dict[str, Any] = {"tasks": tasks}
    if campaign is not None:
        overrides["campaign"] = int(campaign)
    return overrides


def instantiate(
    adapter_id: str,
    runtime_root: str | Path,
    *,
    execution_profile_ref: str | None = None,
    binding_context: Mapping[str, Any] | None = None,
):
    entry = registry_entry(adapter_id)
    if entry.get("status") == "non_routable":
        raise ValueError(f"adapter is explicitly non-routable: {adapter_id}")
    descriptor = descriptor_for(adapter_id)
    identity = descriptor.get("identity") or {}
    module = _load_module(adapter_id)
    component = _load_thin_component(adapter_id, runtime_root, module)
    if identity.get("binding") == "peer_runtime_binding":
        profile = resolve_profile_for_provider(
            subsystem_root(),
            repository_root(),
            adapter_id,
            execution_profile_ref,
            fallback_profile_ref=default_execution_profile_ref(adapter_id, entry),
        )
        return PeerExecutionAdapter(
            runtime_root,
            descriptor=descriptor,
            provider=component,
            execution_profile=profile,
            binding_context=binding_context,
            dispatch_overrides=_dispatch_overrides(runtime_root),
        )
    if descriptor.get("adapter_kind") in {
        "verifier",
        "remote_action",
        "deployment_record",
        "worker_host",
    }:
        return DriverExecutionAdapter(
            runtime_root,
            descriptor=descriptor,
            driver=component,
        )
    raise ValueError(f"unsupported routable adapter kind: {descriptor.get('adapter_kind')}")
