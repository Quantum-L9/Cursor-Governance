#!/usr/bin/env python3
"""One governed Program Execution container entrypoint (lane L3-P2A).

    make -f ops/make/program-execution.mk pec-container \\
        CAMPAIGN=<campaign source path> WS=<target checkout> \\
        [WORKERS=<n>] [CONFIG=<path>] [DRY_RUN=1]

Replaces the hand-written outer.sh / inner.sh each CTO used to carry. Every
setting comes from ``pec-container.yaml`` (validated against
``pec-container.schema.json``) or a Make variable. This file renders one
``docker run`` and one fixed in-container script (``inner.sh``); it edits no
governance file, on the host or in the container.

Secrets: the Infisical machine identity, the proxy URLs and any requesting
instruction text are forwarded as ``-e NAME`` (the docker client reads the value from
this process's environment), never as ``NAME=value``. DEEPSEEK_API_KEY is never
read here; the worker binds it in-process inside the container. An unbindable
key is BLOCKED in the container before any campaign stage (route_preflight.py),
never a fall-back to the default backend.

Receipt: ``<WS>/.l9/pec-container/runs/<run id>/receipt.json`` names the container
id, the campaign and the status (dry_run | blocked | running | succeeded | failed |
timeout | interrupted). The run id is the container name, unique per launch, so
parallel containers on one WS keep distinct receipts (PEC-VELOCITY); there is no
shared "latest" file for the last run to overwrite. ``pec_container.py receipt
--workspace <WS> --run <run id>`` resolves the receipt of one run.

Host cap and floor (PEC-VELOCITY, operator directive 2026-12-08: "increase
container cap to 8 for higher velocity and concurrent production using PEC").
Under a host launch lock, just before ``docker run``, the runner counts this
host's running pec-campaign containers and refuses the launch past
``campaign_host.max_concurrent_containers`` of
``registry/EXECUTION_CONCURRENCY_POLICY.yaml`` (PEC_CONTAINER_CAP_REACHED), and
refuses a launch while host memory or idle CPUs are below
``campaign_host.resource_floor`` (HOST_RESOURCE_FLOOR). Idle CPUs come from two
``/proc/stat`` samples (the load-average formula only where /proc/stat is
unreadable), and the floor refuses only when every one of ``FLOOR_ATTEMPTS``
measurements is below it (PEC-HOST-FLOOR-R). Both refusals are named
blockers in the run's receipt, never silent. A run launched from a PEC lane queue
(``L9_PEC_QUEUE``) refills the queue on exit (``pec_fill.py``, beside this file).

Route (PEC-DELEG). The route file is written by one governed, idempotent
command, ``route_init.py`` (the committed canonical document, the credential
named only and checked for binding). This runner never writes it: an absent
route is INFERENCE_ROUTE_FILE_MISSING, and the blocker names that command.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

HERE = Path(__file__).resolve().parent
GOV_ROOT = HERE.parents[2]
DEFAULT_CONFIG = HERE / "pec-container.yaml"
SCHEMA_PATH = HERE / "pec-container.schema.json"
CONCURRENCY_POLICY = (
    GOV_ROOT / "environment/program-execution/registry/EXECUTION_CONCURRENCY_POLICY.yaml"
)
CLI_BOOTSTRAP = GOV_ROOT / "environment/agents/adapters/claude-code/cli/bootstrap.sh"
AUTHORITY_PROVISIONER = GOV_ROOT / "ops/scripts/ensure_authority_checkout.sh"
#: Core owns the gh and gitleaks pins (l9-ci-core #438 binary locks, vendored with a
#: source record); a mount names its lock and the version is read here, never written.
CORE_BINARY_LOCK = GOV_ROOT / "ops/scripts/core_binary_lock.py"


def core_locked_version(tool: str) -> str:
    """Core's locked version for *tool*, read through the one vendored-lock reader."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("core_binary_lock", CORE_BINARY_LOCK)
    if spec is None or spec.loader is None:
        raise PecContainerError(f"{CORE_BINARY_LOCK} is unreadable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        return str(module.load_lock(tool, GOV_ROOT)["version"])
    except module.LockError as exc:
        raise PecContainerError(f"Core binary lock for {tool}: {exc}") from exc


# Host-side session variables (ops/autonomy/projection_mode.SESSION_ENVS order).
SESSION_ENVS = (
    "CURSOR_SESSION_ID",
    "CLAUDE_CODE_SESSION_ID",
    "CLAUDE_SESSION_ID",
    "CURSOR_CONVERSATION_ID",
    "CLAUDE_CODE_REMOTE_SESSION_ID",
)
CONTAINER_SESSION_ENV = "CLAUDE_CODE_SESSION_ID"

# Host steps of a real run, before the container starts. GitHub credentials stay
# on the host: the container never receives one, so the model-driven worker
# inside it cannot read one from its environment.
HOST_STEPS: tuple[tuple[str, str], ...] = (
    (
        "H1 authority",
        "L9_AUTHORITY_MANAGED_ROOT=<run_dir>/.l9/authority/.github "
        "ops/scripts/ensure_authority_checkout.sh (full checkout, host credentials)",
    ),
    (
        "H2 governance",
        "git clone --depth 1 --branch <governance.branch> <governance.remote> "
        "<run_dir>/.cursor-governance (host credentials)",
    ),
)

RECEIPT_SCHEMA = "l9.pec-container.receipt/v1"
#: One directory per run (the container name): parallel runs on one WS never share
#: a receipt file. PEC-VELOCITY replaced the single ``receipt.json`` the last run
#: to finish used to overwrite.
RECEIPT_RUNS_RELATIVE = Path(".l9/pec-container/runs")
RECEIPT_NAME = "receipt.json"
EXIT_BLOCKED = 3

#: Every container this runner starts carries this label (value: the run id), so
#: the host cap counts exactly the pec-campaign containers.
CAMPAIGN_LABEL = "l9.pec-campaign"
#: Names this runner has always given its containers (``_container_name``); a
#: container started before the label existed is still counted.
CONTAINER_NAME_PREFIX = "pec-"
CAMPAIGN_HOST_MODULE = (
    GOV_ROOT / "environment/program-execution/peer_execution/autonomy/campaign_host.py"
)
#: Host-wide launch lock: the count and the ``docker run`` happen under it, so two
#: concurrent launches cannot both see seven running and both start.
LAUNCH_LOCK = Path("~/.l9/pec-container/launch.lock")
PEC_FILL_MODULE = Path(__file__).resolve().parent / "pec_fill.py"
#: Admission blockers: the launch was refused before a container started.
ADMISSION_CODES = frozenset(
    {
        "PEC_CONTAINER_CAP_REACHED",
        "PEC_CONTAINER_COUNT_UNKNOWN",
        "PEC_CONTAINER_POLICY_INVALID",
        "HOST_RESOURCE_FLOOR",
        "HOST_RESOURCE_UNKNOWN",
    }
)

# Container mount points. Fixed: they are this runner's contract with inner.sh.
C_WORKSPACE = "/workspace"
C_TOOLS = "/opt/l9-pec"
C_CAMPAIGN_DIR = "/pec/campaign"

# Ordered in-container steps; inner.sh prints `PEC-STEP <n> <name>` for each.
IN_CONTAINER_STEPS: tuple[tuple[str, str], ...] = (
    (
        "1 tools",
        "required_commands, image_provided and the mounted tools (gh, gitleaks) are on PATH; "
        "Node too for a node target",
    ),
    (
        "2 bootstrap",
        "bash cli/bootstrap.sh --workspace /workspace: governance clone-if-absent, "
        "shared installer, authority checkout",
    ),
    (
        "2b make-pr tools",
        "every tools.make_pr_required entry is on PATH (uv arrives with bootstrap)",
    ),
    (
        "3 authority",
        "L9_AUTHORITY_ROOT=$HOME/.l9/authority/.github; campaign_preflight.py (E7): "
        "non-shallow, every cited rev present, expected_revision == workspace HEAD",
    ),
    (
        "4 coding-agent",
        "coding_agent_mode.py on --workspace /workspace "
        "--authority-root $L9_AUTHORITY_ROOT; must report ACTIVE",
    ),
    (
        "5 route",
        "route_preflight.py: L9_PE_INFERENCE_ROUTE names a route for the provider "
        "and its credential binds via Infisical; else BLOCKED",
    ),
    (
        "6 toolchain",
        "venv at toolchain.venv with the target's python_packages and requirements_files; "
        "L9_PE_PYTHON=<venv>/bin/python",
    ),
    ("7 baseline", "the target's validation_command in /workspace, logged; not a gate"),
    (
        "8 campaign",
        "make -C $HOME/.cursor-governance campaign INTENT=<campaign> WS=/workspace "
        "CAMPAIGN_UNTIL=<until>",
    ),
)


TOOLS_BIN = "/opt/l9-tools/bin"
# Inside the run directory (= the container's HOME).
RUN_GOVERNANCE = ".cursor-governance"
RUN_GOVERNANCE_VENV = ".pec-governance-venv"
RUN_AUTHORITY = ".l9/authority/.github"
#: Where the governance installer keeps its synchronization state (lock,
#: installing marker, logs): inside the writable run home, never the
#: read-only governance clone.
RUN_UV_STATE = ".pec-uv-state"
UV_STATE_ENV = "L9_UV_ENV_STATE_DIR"
ARCHITECTURE_EXTRACTOR_ENV = "L9_ARCHITECTURE_EXTRACTOR"
TARGET_ENV = "TARGET"
#: The open pull request a campaign stacks on (run_campaign.STACK_ON_ENV).
STACK_ON_ENV = "STACK_ON"
_VERSION = re.compile(r"\b(\d+(?:\.\d+)+)\b")


def host_tool_version(path: Path, args: list[str]) -> str | None:
    """The first dotted version a host binary reports, or None."""
    try:
        proc = subprocess.run(
            [str(path), *args], capture_output=True, text=True, timeout=20, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    match = _VERSION.search(proc.stdout + "\n" + proc.stderr)
    return match.group(1) if match else None


class PecContainerError(RuntimeError):
    """The settings are unreadable or invalid."""


@dataclass
class Plan:
    argv: list[str]
    container_name: str
    image: str | None
    workers: int | None
    blockers: list[dict[str, str]] = field(default_factory=list)
    forwarded_env_names: list[str] = field(default_factory=list)
    container_env: dict[str, str] = field(default_factory=dict)
    mounts: list[dict[str, Any]] = field(default_factory=list)
    target: str = "default"
    run_dir: str | None = None
    session_id: str | None = None
    session_source: str | None = None

    def block(self, code: str, detail: str) -> None:
        self.blockers.append({"code": code, "detail": detail})


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _sha256(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def load_config(path: Path) -> dict[str, Any]:
    import jsonschema  # noqa: PLC0415 - the governance venv carries it

    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise PecContainerError(f"settings unreadable: {path}: {type(exc).__name__}") from exc
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors = sorted(jsonschema.Draft202012Validator(schema).iter_errors(document), key=str)
    if errors:
        detail = "; ".join(f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errors)
        raise PecContainerError(f"settings invalid: {path}: {detail}")
    return document


def _load_path_module(path: Path, name: str) -> Any:
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise PecContainerError(f"{path} is unreadable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def host_policy(policy_path: Path = CONCURRENCY_POLICY) -> tuple[int, dict[str, float]]:
    """(cap, resource floor) from the policy, judged by the validator's own function."""
    try:
        policy = yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise PecContainerError(f"concurrency policy unreadable: {policy_path}: {exc}") from exc
    host = _load_path_module(CAMPAIGN_HOST_MODULE, "pec_campaign_host")
    try:
        return host.container_cap(policy), host.resource_floor(policy)
    except ValueError as exc:
        raise PecContainerError(str(exc)) from exc


def running_campaign_containers() -> list[str] | None:
    """Names of this host's running pec-campaign containers; None when unknown."""
    try:
        proc = subprocess.run(
            ["docker", "ps", "--format", '{{.Names}}\t{{.Label "' + CAMPAIGN_LABEL + '"}}'],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    names: list[str] = []
    for line in proc.stdout.splitlines():
        name, _, label = line.partition("\t")
        if label.strip() or name.startswith(CONTAINER_NAME_PREFIX):
            names.append(name)
    return names


def host_resources() -> dict[str, float | None]:
    """Available memory (MB) and idle CPUs on this host; None for what cannot be read."""
    memory: float | None = None
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                memory = int(line.split()[1]) / 1024
                break
    except (OSError, ValueError, IndexError):
        memory = None
    if memory is None and sys.platform == "darwin":
        memory = _darwin_available_mb()
    cpus, method = available_cpus()
    return {"available_memory_mb": memory, "available_cpus": cpus, "cpu_method": method}


# Idle CPUs are measured from two /proc/stat samples of the aggregate ``cpu`` line
# (PEC-HOST-FLOOR-R). The 1-minute load average lags about a minute, so a brief
# validation burst refused launches on a mostly idle host.
PROC_STAT = Path("/proc/stat")
CPU_SAMPLE_INTERVAL_S = 1.0
# Before HOST_RESOURCE_FLOOR is declared the host is re-measured: FLOOR_ATTEMPTS
# measurements, FLOOR_BACKOFF_S between them. Worst case is 3 samples of
# CPU_SAMPLE_INTERVAL_S plus 5 + 10 s of backoff, about 18 s, under the 30 s bound.
FLOOR_ATTEMPTS = 3
FLOOR_BACKOFF_S = (5.0, 10.0)
CPU_METHOD_PROC_STAT = "proc_stat_idle"
CPU_METHOD_LOADAVG = "loadavg_1m"
CPU_METHOD_NONE = "unmeasurable"


def read_proc_stat_cpu(path: Path = PROC_STAT) -> tuple[int, int] | None:
    """(idle ticks, total ticks) of the aggregate ``cpu`` line; None when unreadable.

    Idle is ``idle + iowait``. Total is ``user`` through ``steal``; ``guest`` and
    ``guest_nice`` are already counted in ``user`` and ``nice`` and are left out.
    """
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            fields = line.split()
            if fields and fields[0] == "cpu":
                ticks = [int(v) for v in fields[1:9]]
                if len(ticks) < 5:
                    return None
                return ticks[3] + ticks[4], sum(ticks)
    except (OSError, ValueError):
        return None
    return None


def idle_cpus_between(
    first: tuple[int, int], second: tuple[int, int], cpu_count: int
) -> float | None:
    """cpu_count x idle fraction between two samples; None when no tick elapsed."""
    total = second[1] - first[1]
    idle = second[0] - first[0]
    if total <= 0 or idle < 0 or cpu_count <= 0:
        return None
    return cpu_count * min(idle / total, 1.0)


def available_cpus(
    *,
    stat_path: Path = PROC_STAT,
    interval: float = CPU_SAMPLE_INTERVAL_S,
    sleep=time.sleep,
    cpu_count=os.cpu_count,
    loadavg=None,
) -> tuple[float | None, str]:
    """Idle CPUs now and the method that measured them.

    /proc/stat instantaneous idle first; the 1-minute load-average formula where
    /proc/stat is unreadable (macOS); None when neither can be read.
    """
    count = cpu_count() or 0
    first = read_proc_stat_cpu(stat_path)
    if first is not None:
        sleep(interval)
        second = read_proc_stat_cpu(stat_path)
        if second is not None:
            cpus = idle_cpus_between(first, second, count)
            if cpus is not None:
                return cpus, CPU_METHOD_PROC_STAT
    try:
        load = (loadavg or os.getloadavg)()[0]
    except (OSError, AttributeError):
        return None, CPU_METHOD_NONE
    return float(count) - load, CPU_METHOD_LOADAVG


def _darwin_available_mb() -> float | None:
    try:
        out = subprocess.run(
            ["vm_stat"], capture_output=True, text=True, timeout=10, check=False
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    size = re.search(r"page size of (\d+) bytes", out)
    pages = 0
    for key in ("Pages free", "Pages inactive", "Pages speculative"):
        hit = re.search(rf"{key}:\s+(\d+)", out)
        if hit:
            pages += int(hit.group(1))
    return pages * int(size.group(1)) / (1024 * 1024) if size and pages else None


def launch_admission(
    plan: Plan,
    *,
    policy_path: Path = CONCURRENCY_POLICY,
    count=None,
    resources=None,
    sleep=None,
) -> None:
    """Refuse a launch past the host cap or below the resource floor, by name.

    The floor is refused only when every one of FLOOR_ATTEMPTS measurements is
    below it, so a burst that clears inside the retry window does not refuse. A
    launch the cap already refuses is measured once. An unmeasurable resource
    refuses at once (HOST_RESOURCE_UNKNOWN), exactly as before.
    """
    try:
        cap, floor = host_policy(policy_path)
    except PecContainerError as exc:
        plan.block("PEC_CONTAINER_POLICY_INVALID", f"campaign_host policy refused: {exc}")
        return
    names = (count or running_campaign_containers)()
    if names is None:
        plan.block(
            "PEC_CONTAINER_COUNT_UNKNOWN",
            "docker ps could not count this host's pec-campaign containers; the cap "
            f"({cap}) cannot be proven, so the launch is refused",
        )
    elif len(names) >= cap:
        plan.block(
            "PEC_CONTAINER_CAP_REACHED",
            f"{len(names)} pec-campaign containers already run on this host; "
            "EXECUTION_CONCURRENCY_POLICY campaign_host.max_concurrent_containers is "
            f"{cap}, so container #{len(names) + 1} is refused",
        )
    measure = resources or host_resources
    pause = sleep or time.sleep
    samples: list[str] = []
    attempts = 1 if plan.blockers else FLOOR_ATTEMPTS
    for attempt in range(1, attempts + 1):
        have = measure()
        memory, cpus = have.get("available_memory_mb"), have.get("available_cpus")
        method = have.get("cpu_method", "injected")
        unknown = [k for k, v in (("memory", memory), ("cpus", cpus)) if v is None]
        if unknown:
            plan.block(
                "HOST_RESOURCE_UNKNOWN",
                f"host {' and '.join(unknown)} could not be measured; the campaign_host "
                "resource_floor cannot be proven, so the launch is refused",
            )
        low = []
        if memory is not None and memory < floor["min_available_memory_mb"]:
            low.append(
                f"available memory {memory:.0f} MB < floor "
                f"{floor['min_available_memory_mb']:.0f} MB"
            )
        if cpus is not None and cpus < floor["min_available_cpus"]:
            low.append(f"available CPUs {cpus:.2f} < floor {floor['min_available_cpus']:.2f}")
        if not low:
            return
        mem_text = "unknown" if memory is None else f"{memory:.0f} MB"
        cpu_text = "unknown" if cpus is None else f"{cpus:.2f}"
        samples.append(f"#{attempt} memory {mem_text}, CPUs {cpu_text} ({method})")
        if unknown or attempt == attempts:
            break
        pause(FLOOR_BACKOFF_S[min(attempt - 1, len(FLOOR_BACKOFF_S) - 1)])
    plan.block(
        "HOST_RESOURCE_FLOOR",
        "; ".join(low)
        + f" on every one of {len(samples)} measurement(s), CPU method {method}: "
        + "; ".join(samples)
        + " (EXECUTION_CONCURRENCY_POLICY campaign_host.resource_floor)",
    )


@contextmanager
def launch_lock(path: Path | None = None):
    """Hold the host-wide launch lock across the cap count and ``docker run``."""
    import fcntl  # noqa: PLC0415 - POSIX only, like the docker client this drives

    lock = _expand(str(path or LAUNCH_LOCK))
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def policy_workers(policy_path: Path = CONCURRENCY_POLICY) -> int:
    policy = yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}
    return int(((policy.get("limits") or {}).get("max_active_dispatches")) or 1)


def _expand(path: str) -> Path:
    return Path(os.path.expanduser(path))


def resolve_image(config: dict[str, Any], override: str | None) -> str | None:
    if override:
        return override
    if config["image"]["ref"]:
        return config["image"]["ref"]
    receipt = _expand(config["image"]["sandbox_receipt"])
    try:
        tag = json.loads(receipt.read_text(encoding="utf-8")).get("image_tag")
    except (OSError, ValueError):
        return None
    return tag or None


def _git_config(workspace: Path) -> Path | None:
    """The checkout's shared git config, read as a file (no git process)."""
    dot = workspace / ".git"
    if dot.is_dir():
        return dot / "config"
    try:
        gitdir = Path(dot.read_text(encoding="utf-8").split("gitdir:", 1)[1].strip())
    except (OSError, IndexError):
        return None
    gitdir = gitdir if gitdir.is_absolute() else (workspace / gitdir)
    common = gitdir / "commondir"
    if common.is_file():
        gitdir = (gitdir / common.read_text(encoding="utf-8").strip()).resolve()
    return gitdir / "config"


def origin_repository(workspace: Path) -> str | None:
    """owner/name of the checkout's origin remote, or None."""
    config = _git_config(workspace)
    try:
        text = config.read_text(encoding="utf-8") if config else ""
    except OSError:
        return None
    match = re.search(r'\[remote "origin"\][^\[]*?\burl\s*=\s*(\S+)', text)
    if not match:
        return None
    path = re.sub(r"\.git$", "", match.group(1).rstrip("/"))
    parts = re.split(r"[/:]", path)
    return "/".join(parts[-2:]) if len(parts) >= 2 else None


def linked_git_dirs(workspace: Path) -> list[Path]:
    """Host git directories a linked worktree's `.git` file points into."""
    dot = workspace / ".git"
    if not dot.is_file():
        return []
    config = _git_config(workspace)
    if config is None:
        return []
    common = config.parent
    try:
        gitdir = Path(dot.read_text(encoding="utf-8").split("gitdir:", 1)[1].strip())
    except (OSError, IndexError):
        return [common]
    gitdir = gitdir if gitdir.is_absolute() else (workspace / gitdir).resolve()
    return [common] if gitdir.is_relative_to(common) else [common, gitdir]


# Same pattern as run_campaign._PLAN_FRONTMATTER.
_PLAN_FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.S)
# Keys run_campaign._require_rendered_plan reads; (key, must be a directory, writable).
# The runner stamps acceptance into the Blueprint, so that mount is writable.
MISSING = "RENDERED_PLAN_ARTIFACT_MISSING"
UNSAFE = "RENDERED_PLAN_ARTIFACT_UNSAFE"
RENDERED_PLAN_ARTIFACTS = (("campaign_source", False, False), ("campaign_blueprint", True, True))


# The files that identify a governance tree; same list as the controller's
# exec_env._GOVERNANCE_IDENTITY.
GOVERNANCE_IDENTITY = (
    "CANONICAL_LAW.md",
    "skills/AUTONOMY_MANIFEST.yaml",
    "rules/RULES-MANIFEST.yaml",
    "ops/scripts/check_governance_wiring.sh",
)


def is_governance_tree(path: Path) -> bool:
    return all((path / name).is_file() for name in GOVERNANCE_IDENTITY)


# Directories pruned from the containment walk, and a ceiling on directories
# visited: a tree too large to search is treated as unsafe (fail closed).
_WALK_PRUNE = frozenset({".git", "node_modules", "__pycache__", ".venv"})
_WALK_LIMIT = 50_000


def authority_roots(environ: dict[str, str]) -> list[Path]:
    """The authority checkouts this host binds (coding_projection_status order)."""
    roots = [environ.get("L9_AUTHORITY_ROOT"), environ.get("L9_AUTHORITY_MANAGED_ROOT")]
    home = environ.get("HOME") or str(Path.home())
    roots.append(str(Path(home) / ".l9" / "authority" / ".github"))
    return [Path(r).expanduser().resolve() for r in roots if r]


def _governance_below(root: Path) -> Path | None:
    visited = 0
    for current, dirs, _files in os.walk(root):
        visited += 1
        if visited > _WALK_LIMIT:
            return root
        here = Path(current)
        if is_governance_tree(here):
            return here
        dirs[:] = [d for d in dirs if d not in _WALK_PRUNE]
    return None


def touches_governance(path: Path, environ: dict[str, str] | None = None) -> Path | None:
    """A protected checkout the path is, sits inside, or contains; else None.

    Protected: any governance tree (found by its identity files, at any depth
    below the path) and every authority checkout this host binds. A writable
    mount of any of them would hand the worker files outside its write scope
    (design C6 / HX3).
    """
    environ = dict(os.environ) if environ is None else environ
    resolved = path.resolve()
    for candidate in (resolved, *resolved.parents):
        if is_governance_tree(candidate):
            return candidate
    for authority in authority_roots(environ):
        if authority == resolved or authority.is_relative_to(resolved):
            return authority
        if resolved.is_relative_to(authority):
            return authority
    for known in (GOV_ROOT, Path(environ.get("HOME") or Path.home()) / ".cursor-governance"):
        known = known.resolve()
        if known.is_relative_to(resolved) and is_governance_tree(known):
            return known
    return _governance_below(resolved)


def rendered_plan_artifacts(
    campaign: Path,
    environ: dict[str, str] | None = None,
) -> tuple[list[tuple[Path, bool]], list[tuple[str, str]]]:
    """Absolute artifacts a rendered .plan.md names, and any problem with them.

    run_campaign checks these exact paths, so each is mounted at the same path.
    """
    if campaign.suffix != ".md":
        return [], []
    try:
        match = _PLAN_FRONTMATTER.match(campaign.read_text(encoding="utf-8"))
        front = (yaml.safe_load(match.group(1)) or {}) if match else {}
    except (OSError, yaml.YAMLError) as exc:
        return [], [(MISSING, f"plan front matter unreadable: {type(exc).__name__}")]
    if not isinstance(front, dict):
        return [], [(MISSING, "plan front matter is not a mapping")]
    found: list[tuple[Path, bool]] = []
    problems: list[tuple[str, str]] = []
    for key, is_dir, writable in RENDERED_PLAN_ARTIFACTS:
        raw = str(front.get(key) or "").strip()
        if not raw:
            continue
        path = Path(raw)
        if not path.is_absolute():
            problems.append((MISSING, f"{key} {raw!r} is not an absolute path"))
        elif not (path.is_dir() if is_dir else path.is_file()):
            problems.append((MISSING, f"{key} {path} is not on disk"))
        else:
            governance = touches_governance(path, environ) if writable else None
            if governance is not None:
                problems.append(
                    (
                        UNSAFE,
                        f"{key} {path} would mount the governance checkout {governance} "
                        "writable; a campaign's Blueprint must live outside governance",
                    )
                )
            else:
                found.append((path, writable))
    return found, problems


def select_target(config: dict[str, Any], workspace: Path) -> tuple[str, dict[str, Any]]:
    repository = origin_repository(workspace)
    if repository:
        for key, value in config["targets"].items():
            if key != "default" and key.lower() == repository.lower():
                return key, value
    return "default", config["targets"]["default"]


def _container_name(campaign: Path) -> str:
    """A run name unique per launch: it names the container and its run directory.

    A timestamp alone is not unique: two containers launched in the same second
    (for example, one per work package of a campaign) shared one run directory
    and one authority staging path, and the second failed to provision. The
    random suffix keeps concurrent launches apart.
    """
    stem = "".join(c if c.isalnum() or c in "-_" else "-" for c in campaign.stem.lower())[:40]
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"pec-{stem or 'campaign'}-{stamp}-{secrets.token_hex(3)}"


def _stack_module() -> Any:
    """``campaign_stack.py``, the one owner of stack-base declaration and resolution."""
    import importlib.util

    path = GOV_ROOT / "environment/program-execution/scripts/campaign_stack.py"
    name = "pec_container_campaign_stack"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise PecContainerError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _host_stack_base(
    campaign: Path, environ: dict[str, str], plan: Plan, resolver: Any
) -> str | None:
    """The declared stack base, resolved here on the host, as the JSON the container reads.

    The container holds no GitHub credential, so it cannot resolve
    ``STACK_ON`` / ``targets[].base_ref`` itself. An unstacked campaign returns
    None and reads nothing remote; a base the host cannot resolve blocks the
    run, naming why, instead of starting a container that would fail at arm.
    """
    module = _stack_module()
    try:
        document = (
            yaml.safe_load(campaign.read_text(encoding="utf-8")) if campaign.is_file() else {}
        )
    except (OSError, yaml.YAMLError):
        document = {}
    try:
        declaration = module.declared_stack(
            document if isinstance(document, dict) else {}, environ.get("STACK_ON")
        )
        if declaration is None:
            return None
        resolved = (resolver or module.resolve_stack)(declaration)
        module.require_agreement(declaration, resolved)
    except module.StackError as exc:
        plan.block(exc.code, str(exc))
        return None
    return json.dumps(dict(resolved), sort_keys=True)


def build_plan(
    config: dict[str, Any],
    *,
    campaign: Path,
    workspace: Path,
    workers: str | None,
    environ: dict[str, str],
    image_override: str | None = None,
    policy_path: Path = CONCURRENCY_POLICY,
    version_of=None,
    stack_resolver=None,
) -> Plan:
    """Render the docker command and collect every blocker. Runs nothing.

    The one remote read is the stack base of a stacked campaign
    (``stack_resolver``, a REST GET of the declared pull request): the host
    holds the GitHub credential the container lacks (PE-STACK-BASE-HOST).
    """
    campaign = campaign.expanduser().absolute()
    workspace = workspace.expanduser().absolute()
    image = resolve_image(config, image_override)
    plan = Plan(argv=[], container_name=_container_name(campaign), image=image, workers=None)

    # -- inputs -------------------------------------------------------------
    if not campaign.is_file():
        plan.block("CAMPAIGN_MISSING", f"campaign source {campaign} is not a file")
    if not (workspace / ".git").exists():
        plan.block("WORKSPACE_NOT_A_CHECKOUT", f"WS {workspace} is not a git checkout")
    if image is None:
        plan.block(
            "IMAGE_UNRESOLVED",
            "no image ref in settings and no docker sandbox receipt; run "
            "`python3 ops/scripts/docker_sandbox.py ensure` or set image.ref",
        )

    ceiling = policy_workers(policy_path)
    requested = config["workers"]["default"] if workers in (None, "") else workers
    if requested == "policy":
        plan.workers = ceiling
    else:
        try:
            value = int(requested)
        except (TypeError, ValueError):
            value = 0
        if value < 1:
            plan.block("WORKERS_INVALID", f"WORKERS={requested!r} is not a positive integer")
        elif value != ceiling:
            plan.block(
                "WORKERS_NOT_ENFORCEABLE",
                f"WORKERS={value}, but the runner enforces only the concurrency policy "
                f"(max_active_dispatches={ceiling}); a knob it would ignore is refused",
            )
        else:
            plan.workers = value

    # -- credentials and the optional instruction text: by NAME only ----------------
    identity = config["infisical"]["identity_env_names"]
    unset = [name for name in identity if not environ.get(name)]
    if unset:
        plan.block(
            "INFISICAL_IDENTITY_UNSET",
            f"{', '.join(unset)} not set; the worker could not bind its inference key "
            "(no fall-back to the default backend)",
        )
    # Who invokes a run is not a gate (CL16, operator decision 2026-12-08): any
    # agent instructed to use Program Execution may. A requesting instruction,
    # when the caller gives one, is forwarded by NAME for the run's audit record.
    instruction = [
        name for name in config["invocation_record"]["instruction_env_names"] if environ.get(name)
    ]
    forwarded = [*identity, *instruction]
    forwarded += [name for name in config["proxy"]["env_names"] if environ.get(name)]
    # The stack-proof's Context7 key, by NAME only and only when the caller holds
    # it; without it the container binds it from Infisical (context7_stack_proof).
    forwarded += [name for name in config["context7"]["credential_env_names"] if environ.get(name)]
    # GitHub credentials reach the container only for a run that publishes.
    if config["campaign"]["until"] == "pr":
        names = config["github"]["credential_env_names"]
        forwarded += [name for name in names if environ.get(name)]
        if not any(environ.get(name) for name in names):
            plan.block(
                "GITHUB_CREDENTIAL_UNSET",
                f"campaign.until is pr but none of {', '.join(names)} is set; "
                "make pr's overlap gate would fail closed",
            )
    plan.forwarded_env_names = forwarded

    # -- mounts -------------------------------------------------------------------
    route_host = _expand(config["inference_route"]["host_path"])
    if not route_host.is_file():
        plan.block(
            "INFERENCE_ROUTE_FILE_MISSING",
            f"route file {route_host} absent; without it the worker would use the default "
            "backend. Initialize it with python3 "
            "environment/program-execution/container/route_init.py",
        )
    cli_host = (
        config["claude_cli"]["host_path"] or shutil.which("claude", path=environ.get("PATH")) or ""
    )
    cli_path = Path(cli_host).resolve() if cli_host else None
    if cli_path is None or not cli_path.is_file():
        plan.block("CLAUDE_CLI_MISSING", "no Claude Code CLI on the host to mount read-only")
    ca_host = next(
        (environ[n] for n in config["ca_bundle"]["host_env_names"] if environ.get(n)), None
    )
    ca_path = Path(ca_host) if ca_host else None
    if ca_path is not None and not ca_path.is_file():
        plan.block("CA_BUNDLE_MISSING", f"trust bundle {ca_path} is not a file")

    campaign_in = f"{C_CAMPAIGN_DIR}/{campaign.name}"
    artifacts, artifact_problems = rendered_plan_artifacts(campaign, environ)
    for code, problem in artifact_problems:
        plan.block(code, problem)
    mounts = [
        (workspace, C_WORKSPACE, False),
        (campaign, campaign_in, True),
        (HERE / "inner.sh", f"{C_TOOLS}/inner.sh", True),
        (HERE / "route_preflight.py", f"{C_TOOLS}/route_preflight.py", True),
        (HERE / "campaign_preflight.py", f"{C_TOOLS}/campaign_preflight.py", True),
        (CLI_BOOTSTRAP, f"{C_TOOLS}/cli-bootstrap.sh", True),
        (route_host, config["inference_route"]["container_path"], True),
    ]
    # A rendered plan's campaign source and Blueprint keep their host paths.
    for path, writable in artifacts:
        mounts.append((path, str(path), not writable))
    if cli_path is not None:
        mounts.append((cli_path, config["claude_cli"]["container_path"], True))
    if ca_path is not None:
        mounts.append((ca_path, config["ca_bundle"]["container_path"], True))

    runtime = config["runtime"]
    run_dir = _expand(runtime["run_root"]) / plan.container_name
    plan.run_dir = str(run_dir)
    mounts.append((run_dir, runtime["home"], False))
    # HX3 / design C6: the executor's own governance and the authority stay outside
    # the worker's write scope. They live in the run directory (host-provisioned),
    # so they are re-mounted read-only over it. The installer's one write into the
    # governance clone, its .venv, gets a writable mount of its own.
    home_c = runtime["home"]
    mounts.append((run_dir / RUN_GOVERNANCE, f"{home_c}/{RUN_GOVERNANCE}", True))
    mounts.append((run_dir / RUN_GOVERNANCE_VENV, f"{home_c}/{RUN_GOVERNANCE}/.venv", False))
    mounts.append((run_dir / RUN_AUTHORITY, f"{home_c}/{RUN_AUTHORITY}", True))
    # A linked worktree's `.git` file names an absolute host path; mount that
    # metadata at the same path so git inside the container resolves it.
    for gitdir in linked_git_dirs(workspace):
        if not gitdir.is_dir():
            plan.block("WORKSPACE_GIT_METADATA_MISSING", f"{gitdir} is not a directory")
        mounts.append((gitdir, str(gitdir), False))

    caller_session = next(((n, environ[n]) for n in SESSION_ENVS if environ.get(n)), None)
    if caller_session:
        plan.session_source, plan.session_id = caller_session
    else:
        plan.session_source, plan.session_id = "container_name", plan.container_name

    plan.target, target = select_target(config, workspace)
    toolchain = config["toolchain"]
    node_bin = ""
    if target["node"]:
        node_host = toolchain["node_host_dir"]
        if not node_host:
            found = shutil.which("node", path=environ.get("PATH"))
            node_host = str(Path(found).resolve().parent.parent) if found else ""
        if not node_host or not (Path(node_host) / "bin" / "node").is_file():
            plan.block("NODE_MISSING", f"target {plan.target} needs Node; none found on the host")
        else:
            mounts.append((Path(node_host), toolchain["node_container_dir"], True))
            node_bin = f"{toolchain['node_container_dir']}/bin"

    # -- tools make pr needs inside the container (H1) -------------------------
    tools = config["tools"]
    for name, spec in tools["mounts"].items():
        host = spec["host_path"] or shutil.which(name, path=environ.get("PATH")) or ""
        host_path = Path(host).resolve() if host else None
        if host_path is None or not host_path.is_file():
            plan.block("TOOL_MISSING", f"{name}: not found on the host to mount read-only")
            continue
        try:
            pinned = core_locked_version(spec["core_lock"])
        except PecContainerError as exc:
            plan.block("TOOL_LOCK_UNVERIFIED", f"{name}: {exc}")
            continue
        found = (version_of or host_tool_version)(host_path, list(spec["version_args"]))
        if found != pinned:
            plan.block(
                "TOOL_VERSION_MISMATCH",
                f"{name}: {host_path} reports {found or 'no version'}, Core lock {pinned}",
            )
            continue
        mounts.append((host_path, spec["container_path"], True))
    provided = (
        set(tools["mounts"]) | set(tools["image_provided"]) | set(tools["bootstrap_provided"])
    )
    for name in tools["make_pr_required"]:
        if name not in provided:
            plan.block(
                "MAKE_PR_TOOL_UNPROVIDED",
                f"{name}: make pr needs it in the container; no mount, image or bootstrap "
                "provides it",
            )
    plan.mounts = [{"host": str(h), "container": c, "read_only": ro} for h, c, ro in mounts]

    # -- non-secret container environment, every value from settings --------------
    git = config["git"]
    env: dict[str, str] = {
        "HOME": runtime["home"],
        "L9_GOVERNANCE_SURFACE": runtime["surface"],
        "CLAUDE_CODE_ENTRYPOINT": runtime["entrypoint"],
        "L9_GOVERNANCE_REMOTE": config["governance"]["remote"],
        "L9_GOVERNANCE_BRANCH": config["governance"]["branch"],
        "L9_PE_INFERENCE_ROUTE": config["inference_route"]["container_path"],
        "L9_PE_WORKER_TIMEOUT_S": str(config["budget"]["worker_timeout_s"]),
        "PEC_ROUTE_PROVIDER": config["inference_route"]["provider"],
        "PEC_CAMPAIGN": campaign_in,
        "PEC_WORKSPACE": C_WORKSPACE,
        # PEC-VELOCITY: this run's id and its own receipt inside the container, so a
        # step that needs the run being published resolves it, never a shared file.
        "PEC_RUN_ID": plan.container_name,
        "PEC_RECEIPT": (
            f"{C_WORKSPACE}/{RECEIPT_RUNS_RELATIVE}/{plan.container_name}/{RECEIPT_NAME}"
        ),
        "PEC_UNTIL": config["campaign"]["until"],
        "PEC_BOOTSTRAP": f"{C_TOOLS}/cli-bootstrap.sh",
        "PEC_ROUTE_PREFLIGHT": f"{C_TOOLS}/route_preflight.py",
        "PEC_CAMPAIGN_PREFLIGHT": f"{C_TOOLS}/campaign_preflight.py",
        "PEC_AUTHORITY_ROOT": f"{runtime['home']}/.l9/authority/.github",
        "PEC_REQUIRED_COMMANDS": " ".join(
            dict.fromkeys(
                [*runtime["required_commands"], *tools["image_provided"], *tools["mounts"]]
            )
        ),
        "PEC_MAKE_PR_TOOLS": " ".join(tools["make_pr_required"]),
        "PEC_TOOLS_BIN": TOOLS_BIN,
        "L9_PE_AGENT_REF": runtime["pe_agent_ref"],
        "L9_PE_SURFACE": runtime["pe_surface"],
        "GIT_AUTHOR_NAME": git["user_name"],
        "GIT_AUTHOR_EMAIL": git["user_email"],
        "GIT_COMMITTER_NAME": git["user_name"],
        "GIT_COMMITTER_EMAIL": git["user_email"],
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "safe.directory",
        "GIT_CONFIG_VALUE_0": git["safe_directory"],
        "PEC_TARGET": plan.target,
        "PEC_TOOLCHAIN_VENV": toolchain["venv"],
        "PEC_PYTHON_PACKAGES": " ".join(target["python_packages"]),
        "PEC_REQUIREMENTS_FILES": " ".join(target["requirements_files"]),
        "PEC_VALIDATION_COMMAND": target["validation_command"],
        # Relative import roots (a src layout). Each Python process resolves a
        # relative PYTHONPATH entry against its own working directory, which for
        # a validation is the task's worktree, so workers test their own edits.
        "PEC_PYTHONPATH": ":".join(target.get("pythonpath", [])),
        # The target's install declaration, read by pec.exec_env on both sides
        # (worker and `pec verify`). `installable: false` = no editable install:
        # the toolchain interpreter with these import roots on PYTHONPATH.
        "L9_PE_TARGET_INSTALLABLE": "true" if target.get("installable", True) else "false",
        "L9_PE_TARGET_PYTHONPATH": ":".join(target.get("pythonpath", [])),
        "PEC_NODE_BIN": node_bin,
        # The governance clone is read-only; no bytecode is written into it.
        "PYTHONDONTWRITEBYTECODE": "1",
        # ensure_uv_environment.sh keeps its lock, installing marker and logs
        # here instead of <governance>/.l9, which is read-only (HX3, design C6)
        # and holds release and gate state no worker may write.
        UV_STATE_ENV: f"{runtime['home']}/{RUN_UV_STATE}",
        CONTAINER_SESSION_ENV: plan.session_id,
    }
    # The architecture extractor the in-container compile uses
    # (compiler/architecture_extractor.py resolve_extractor). Declared per target,
    # never inherited: unset leaves the extractor's own auto-selection.
    if target.get("architecture_extractor"):
        env[ARCHITECTURE_EXTRACTOR_ENV] = target["architecture_extractor"]
    # The repository the campaign targets, derived from WS's origin (the same
    # read select_target uses). `make campaign` reads it as a make variable
    # (run_campaign --target). Without it the in-container compile binds tasks to
    # the host repository (run_campaign.HOST_REPO_DEFAULT, Cursor-Governance) and
    # a consumer campaign fails ("task does not use a repository Source Contract",
    # verification_deadlock). A configured target is named by its config key, so
    # the casing of WS's remote URL never reaches the campaign; an origin with no
    # configured target passes through as read. An unresolvable origin sets none.
    #
    # TARGET_CHECKOUT is deliberately never set. /workspace is WS, mounted
    # writable, and a rendered-plan campaign treats its --target-checkout as its
    # exclusive clone (run_campaign default_ensure_target_checkout quarantines a
    # dirty tree, resets a clean one). The campaign keeps its own program
    # worktree; the operator's WS is never its target.
    repository = origin_repository(workspace)
    if repository:
        env[TARGET_ENV] = plan.target if plan.target != "default" else repository
    # STACK_ON: the open pull request the campaign stacks on. run_campaign reads
    # it from the environment (campaign_stack_base) so isolation starts at that
    # PR's head, not origin/main; without it a lane whose WS is on an open PR's
    # branch commits a tree that reverts the parent PR's files. Passed by value
    # (non-secret, recorded in the plan); campaign_stack.parse_stack_on inside the
    # container stays its one validator. Unset or blank on the host sets nothing.
    stack_on = (environ.get(STACK_ON_ENV) or "").strip()
    if stack_on:
        env[STACK_ON_ENV] = stack_on
    host_stack = _host_stack_base(campaign, environ, plan, stack_resolver)
    if host_stack is not None:
        env[_stack_module().HOST_RECORD_ENV] = host_stack
    for name in config["ca_bundle"]["native_tls_env_names"]:
        env[name] = "1"
    if ca_path is not None:
        for name in config["ca_bundle"]["container_env_names"]:
            env[name] = config["ca_bundle"]["container_path"]
    plan.container_env = env

    user = runtime["user"]
    if user == "host":
        user = f"{os.getuid()}:{os.getgid()}"

    argv = ["docker", "run", "--detach", "--init", "--name", plan.container_name]
    argv += ["--label", f"{CAMPAIGN_LABEL}={plan.container_name}"]
    argv += ["--user", user, "--workdir", C_WORKSPACE, "--network", runtime["network"]]
    for item in plan.mounts:
        spec = f"{item['host']}:{item['container']}" + (":ro" if item["read_only"] else "")
        argv += ["--volume", spec]
    for name in forwarded:
        argv += ["--env", name]
    for name, value in env.items():
        argv += ["--env", f"{name}={value}"]
    argv += [image or "<IMAGE_UNRESOLVED>", "bash", f"{C_TOOLS}/inner.sh"]
    plan.argv = argv
    return plan


def receipt_path(workspace: Path, run_id: str) -> Path:
    """The receipt of one run. Run ids are container names (``_container_name``)."""
    if not run_id or "/" in run_id or run_id in (".", ".."):
        raise PecContainerError(f"invalid run id {run_id!r}")
    return workspace / RECEIPT_RUNS_RELATIVE / run_id / RECEIPT_NAME


def run_receipts(workspace: Path) -> list[Path]:
    """Every run receipt under WS, oldest run directory name first."""
    root = workspace / RECEIPT_RUNS_RELATIVE
    return sorted(root.glob(f"*/{RECEIPT_NAME}")) if root.is_dir() else []


def write_receipt(workspace: Path, payload: dict[str, Any]) -> Path:
    """Write one run's receipt atomically (temp file, then rename) at its own path."""
    path = receipt_path(workspace, str(payload["container_name"]))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{RECEIPT_NAME}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def program_worktrees_dir(run_dir: str | None) -> str | None:
    """Host path of the run's program worktrees (HOME inside the container is the run dir)."""
    return f"{run_dir}/.l9/program-worktrees" if run_dir else None


def _receipt(
    plan: Plan,
    *,
    status: str,
    campaign: Path,
    workspace: Path,
    config: dict[str, Any],
    config_path: Path,
    container_id: str | None = None,
    exit_code: int | None = None,
    started_at: str | None = None,
) -> dict[str, Any]:
    return {
        "schema": RECEIPT_SCHEMA,
        "status": status,
        "container_id": container_id,
        "container_name": plan.container_name,
        "campaign": {"path": str(campaign), "sha256": _sha256(campaign)},
        "workspace": str(workspace),
        "image": plan.image,
        "workers": plan.workers,
        "target": plan.target,
        "run_dir": plan.run_dir,
        # Where the campaign's commits land. Program Execution never writes the
        # caller's checkout: for an existing repository it clones the target into
        # <PE home>/program-worktrees/<campaign_id> and commits there, so with
        # until=execute the verified work is in this directory, not in WS.
        "program_worktrees": program_worktrees_dir(plan.run_dir),
        "session": {"id": plan.session_id, "source": plan.session_source},
        "budget": dict(config["budget"]),
        "until": config["campaign"]["until"],
        "config": {"path": str(config_path), "sha256": _sha256(config_path)},
        "forwarded_env_names": plan.forwarded_env_names,
        "blockers": plan.blockers,
        "exit_code": exit_code,
        "started_at": started_at,
        "recorded_at": _now(),
    }


def render_dry_run(plan: Plan) -> str:
    lines = ["# docker command (not run)", shlex.join(plan.argv), ""]
    lines += ["# host steps (before the container)"]
    lines += [f"PEC-HOST-STEP {name}: {what}" for name, what in HOST_STEPS]
    lines += ["", "# in-container steps (inner.sh)"]
    lines += [f"PEC-STEP {name}: {what}" for name, what in IN_CONTAINER_STEPS]
    lines += ["", "# blockers"]
    lines += [f"BLOCKED {b['code']}: {b['detail']}" for b in plan.blockers] or ["none"]
    return "\n".join(lines)


def provision(plan: Plan, config: dict[str, Any]) -> str | None:
    """Host steps H1/H2 into the run directory. Returns a blocker detail or None."""
    home = Path(plan.run_dir or "")
    authority = home / ".l9" / "authority" / ".github"
    env = {**os.environ, "L9_AUTHORITY_MANAGED_ROOT": str(authority)}
    env.pop("L9_AUTHORITY_ROOT", None)
    proc = subprocess.run(
        ["bash", str(AUTHORITY_PROVISIONER)], env=env, capture_output=True, text=True, check=False
    )
    line = next((x for x in proc.stdout.splitlines() if x.startswith("AUTHORITY:")), "")
    print(line or "AUTHORITY: (no report)", file=sys.stderr)
    # ensure_authority_checkout.sh: PROVISIONED on a first checkout (every fresh
    # run directory), READY when one is already present. Anything else is not.
    if not line.startswith(("AUTHORITY: PROVISIONED", "AUTHORITY: READY")):
        return f"authority checkout not provisioned: {line or proc.stderr.strip()[-300:]}"
    governance = home / RUN_GOVERNANCE
    (home / RUN_GOVERNANCE_VENV).mkdir(parents=True, exist_ok=True)
    if not governance.exists():
        auth = []
        if shutil.which("gh"):
            auth = ["-c", "credential.helper=!gh auth git-credential"]
        cloned = subprocess.run(
            [
                "git",
                *auth,
                "clone",
                "--quiet",
                "--depth",
                "1",
                "--branch",
                config["governance"]["branch"],
                config["governance"]["remote"],
                str(governance),
            ],
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            capture_output=True,
            text=True,
            check=False,
        )
        if cloned.returncode != 0:
            return f"governance clone failed: {cloned.stderr.strip()[-300:]}"
    if not governance.is_dir():
        return f"governance clone left no checkout at {governance}"
    # Mount point for the writable venv inside the read-only governance mount.
    (governance / ".venv").mkdir(exist_ok=True)
    return None


def _start(plan: Plan) -> tuple[str, str | None, int | None]:
    created = subprocess.run(plan.argv, capture_output=True, text=True, check=False)
    if created.returncode != 0:
        print(created.stderr, file=sys.stderr)
        return "failed", None, created.returncode
    container_id = created.stdout.strip()
    return "running", container_id, None


class _Interrupted(Exception):
    """The runner was asked to stop (SIGTERM/SIGHUP) while its container ran."""


#: Signals that end the runner. The container runs ``--detach``, so without a
#: handler the runner dies and the container keeps working, unwatched, with a
#: worker bound to a credential (scu-2026-12 lane M: a stopped lint-fix run).
STOP_SIGNALS = (signal.SIGTERM, signal.SIGHUP)
#: Handled while following: the stop signals, and SIGINT (Ctrl-C), which also
#: stops this run's container before KeyboardInterrupt continues outward.
FOLLOW_SIGNALS = (*STOP_SIGNALS, signal.SIGINT)


def _hold_signals() -> None:
    """Ignore every follow signal so a repeated one cannot abort the teardown."""
    for sig in FOLLOW_SIGNALS:
        signal.signal(sig, signal.SIG_IGN)


def _on_follow_signal(signum: int, _frame: object) -> None:
    # Latch first: a second SIGTERM or SIGHUP (hangup then terminate, or a
    # repeated TERM before KILL) must not interrupt the docker stop below.
    _hold_signals()
    if signum == signal.SIGINT:
        raise KeyboardInterrupt
    raise _Interrupted(signum)


# Bounds the docker *client* during teardown. ``docker stop -t`` bounds the
# container's grace period, not a client stuck on an unresponsive daemon, and
# while the follow signals are held only SIGKILL could end the runner.
STOP_CLIENT_TIMEOUT_S = 60


def _default_follow_signals() -> None:
    # Runs in the docker child before exec: it must not inherit the SIG_IGN the
    # runner holds, so a process-group SIGTERM can still end a hung client.
    for sig in FOLLOW_SIGNALS:
        signal.signal(sig, signal.SIG_DFL)


def _stop_container(container_id: str) -> None:
    _hold_signals()
    try:
        subprocess.run(
            ["docker", "stop", container_id],
            capture_output=True,
            check=False,
            timeout=STOP_CLIENT_TIMEOUT_S,
            preexec_fn=_default_follow_signals,
        )
    except subprocess.TimeoutExpired:
        # The container may still be running; the receipt records the run as
        # interrupted and the operator stops it out of band.
        print(
            f"PEC teardown: docker stop {container_id} did not return within "
            f"{STOP_CLIENT_TIMEOUT_S}s",
            file=sys.stderr,
        )


def _follow(container_id: str, timeout_s: int) -> tuple[str, int | None]:
    """Follow the container to its end; stop it if the runner is told to stop.

    SIGTERM / SIGHUP: the container is stopped and the status is ``interrupted``.
    SIGINT (Ctrl-C): the container is stopped, then KeyboardInterrupt propagates
    as it always has; ``main`` records ``interrupted`` and re-raises it. The
    caller's signal handlers are restored on every path.
    """
    logs = subprocess.Popen(["docker", "logs", "--follow", container_id])
    previous = {sig: signal.signal(sig, _on_follow_signal) for sig in FOLLOW_SIGNALS}
    try:
        waited = subprocess.run(
            ["docker", "wait", container_id],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        _stop_container(container_id)
        return "timeout", None
    except _Interrupted:
        _stop_container(container_id)
        return "interrupted", None
    except KeyboardInterrupt:
        _stop_container(container_id)
        raise
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)
        threading.Timer(10, logs.kill).start()
        logs.wait()
    try:
        code = int(waited.stdout.strip())
    except ValueError:
        return "failed", None
    if code == 0:
        return "succeeded", 0
    return ("blocked" if code == EXIT_BLOCKED else "failed"), code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=["run", "receipt"])
    parser.add_argument("--campaign", type=Path, default=None)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument(
        "--run", default=None, help="receipt: the run id (container name) to resolve"
    )
    parser.add_argument("--workers", default=None)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--image", default=None, help="override the settings image ref")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "receipt":
        return _print_receipt(args.workspace.expanduser().absolute(), args.run)
    # PEC-VELOCITY audit (#1671): a run launched from a lane queue releases its lane on
    # EVERY exit, not only the follow and refusal paths. A path that returns, raises or
    # is interrupted before recording its exit is recorded here, exactly once.
    global _exit_recorded
    _exit_recorded = False
    try:
        code = _run(args, parser)
    except KeyboardInterrupt:
        _record_exit_once("interrupted")
        raise
    except SystemExit as exc:
        _record_exit_once("succeeded" if exc.code in (0, None) else "blocked")
        raise
    except BaseException:
        _record_exit_once("failed")
        raise
    if not args.dry_run:
        _record_exit_once(
            "succeeded" if code == 0 else ("blocked" if code == EXIT_BLOCKED else "failed")
        )
    return code


#: Set once this process has handed its exit to the lane queue (``refill_on_exit``).
_exit_recorded = False


def _record_exit_once(status: str) -> None:
    """Hand this run's exit to the lane queue unless a path already did."""
    if not _exit_recorded:
        refill_on_exit(status)


def _run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if args.campaign is None:
        parser.error("run requires --campaign")

    try:
        config = load_config(args.config)
    except PecContainerError as exc:
        print(f"PEC BLOCKED: {exc}", file=sys.stderr)
        return EXIT_BLOCKED
    campaign = args.campaign.expanduser().absolute()
    workspace = args.workspace.expanduser().absolute()
    plan = build_plan(
        config,
        campaign=campaign,
        workspace=workspace,
        workers=args.workers,
        environ=dict(os.environ),
        image_override=args.image,
    )
    if not args.dry_run and shutil.which("docker") is None:
        plan.block("DOCKER_MISSING", "no docker client on PATH")
    common = {
        "campaign": campaign,
        "workspace": workspace,
        "config": config,
        "config_path": args.config,
    }
    can_write = workspace.is_dir()

    if args.dry_run:
        print(render_dry_run(plan))
        if can_write:
            write_receipt(workspace, _receipt(plan, status="dry_run", **common))
        return EXIT_BLOCKED if plan.blockers else 0

    # Early, unlocked admission: no clone is spent on a launch the cap or the floor
    # would refuse. The authoritative check runs again under the launch lock.
    if not plan.blockers:
        launch_admission(plan)
    if plan.blockers:
        return _refuse(plan, workspace, common, can_write=can_write)

    Path(plan.run_dir).mkdir(parents=True, exist_ok=True)
    problem = provision(plan, config)
    if problem:
        plan.block("HOST_PROVISION_FAILED", problem)
        return _refuse(plan, workspace, common, can_write=True)
    with launch_lock():
        launch_admission(plan)
        if plan.blockers:
            return _refuse(plan, workspace, common, can_write=True)
        started = _now()
        status, container_id, code = _start(plan)
    write_receipt(
        workspace,
        _receipt(
            plan,
            status=status,
            container_id=container_id,
            exit_code=code,
            started_at=started,
            **common,
        ),
    )
    if container_id is None:
        refill_on_exit(status)
        return code or 1
    print(f"PEC container {container_id} ({plan.container_name}) started", file=sys.stderr)
    return _follow_and_record(
        plan,
        container_id,
        config["budget"]["container_timeout_s"],
        workspace=workspace,
        started=started,
        common=common,
    )


def _follow_and_record(
    plan: Plan,
    container_id: str,
    timeout_s: int,
    *,
    workspace: Path,
    started: str,
    common: dict[str, Any],
) -> int:
    """Follow the started container, write its final receipt, return the exit code.

    Ctrl-C keeps main's contract: KeyboardInterrupt propagates (no exit 1). The
    container is already stopped by then, and the receipt records it.
    """
    try:
        status, code = _follow(container_id, timeout_s)
    except KeyboardInterrupt:
        write_receipt(
            workspace,
            _receipt(
                plan,
                status="interrupted",
                container_id=container_id,
                exit_code=None,
                started_at=started,
                **common,
            ),
        )
        # The container is stopped: its slot is free, so the lane is released and
        # the queue refilled before KeyboardInterrupt continues outward.
        refill_on_exit("interrupted")
        raise
    path = write_receipt(
        workspace,
        _receipt(
            plan,
            status=status,
            container_id=container_id,
            exit_code=code,
            started_at=started,
            **common,
        ),
    )
    print(f"PEC {status}: receipt {path}", file=sys.stderr)
    refill_on_exit(status)
    return 0 if status == "succeeded" else (EXIT_BLOCKED if status == "blocked" else 1)


def _refuse(plan: Plan, workspace: Path, common: dict[str, Any], *, can_write: bool) -> int:
    """Record a run that never started a container, then hand the exit to the queue."""
    for b in plan.blockers:
        print(f"PEC BLOCKED {b['code']}: {b['detail']}", file=sys.stderr)
    if can_write:
        write_receipt(workspace, _receipt(plan, status="blocked", **common))
    admission_only = {b["code"] for b in plan.blockers} <= ADMISSION_CODES
    # A launch the cap or the floor refused freed no slot: the lane is re-queued,
    # never marked failed and never refilled in a loop.
    refill_on_exit("refused" if admission_only else "blocked")
    return EXIT_BLOCKED


def refill_on_exit(status: str) -> None:
    """Work-conserving refill (PEC-VELOCITY): each container exit recomputes READY.

    Only a run launched from a PEC lane queue (``L9_PEC_QUEUE``) refills; any other
    run is untouched. A refill failure is reported by name and never changes this
    run's exit code or receipt.
    """
    global _exit_recorded
    if not os.environ.get("L9_PEC_QUEUE"):
        return
    _exit_recorded = True
    try:
        result = _pec_fill_module().on_container_exit(status)
    except Exception as exc:  # noqa: BLE001 - reported, never swallowed silently
        print(f"PEC REFILL FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return
    if result is None:
        return
    launched = ", ".join(item["lane"] for item in result.get("launched") or []) or "none"
    print(
        f"PEC REFILL running={result['running']} cap={result['cap']} "
        f"ready={len(result['ready'])} launched={launched}",
        file=sys.stderr,
    )
    for line in result.get("idle_lines") or []:
        print(line, file=sys.stderr)


def _pec_fill_module() -> Any:
    """The sibling pec_fill.py, loaded by path (this file also runs as a script)."""
    return _load_path_module(PEC_FILL_MODULE, "pec_container_pec_fill")


def _print_receipt(workspace: Path, run_id: str | None) -> int:
    """Print one run's receipt, or every run's receipt path when no run is named."""
    if run_id is None:
        for path in run_receipts(workspace):
            print(path)
        return 0
    try:
        path = receipt_path(workspace, run_id)
    except PecContainerError as exc:
        print(f"PEC receipt: {exc}", file=sys.stderr)
        return 2
    if not path.is_file():
        print(f"PEC receipt: no receipt for run {run_id} at {path}", file=sys.stderr)
        return 1
    print(path.read_text(encoding="utf-8"), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
