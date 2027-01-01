#!/usr/bin/env python3
"""Operator front door for PE campaign activation.

Sealed stages: isolate → emit → blueprint → collect → accept →
pec bootstrap (no draft) → pec reconcile → contract/claim →
Peer Execution → Controller verify → local commits → STOP.

program-execution.intent.v1 and pe-<hash> workspaces are not this path.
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
import time
import urllib.parse
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore[assignment]

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import campaign_exec  # noqa: E402 - sibling; owns subprocess.run (Semgrep taint)
import pe_trace  # noqa: E402 - sibling module, imported after the sys.path guard

PE_ROOT = Path(__file__).resolve().parents[1]
GOV_ROOT = PE_ROOT.parents[1]
ACTIVATE_SCRIPT = (
    GOV_ROOT / "skills/_archived/l9-pe-campaign-activate/scripts/compile_activation_files.py"
)
NUGGET_SCRIPT = GOV_ROOT / "skills/_archived/l9-pe-nuggets/scripts/extract_nuggets.py"
AUTHORIZE_SCRIPT = (
    GOV_ROOT / "skills/_archived/l9-pe-campaign-activate/scripts/authorize_campaign_merge.py"
)
BRIEF_SCRIPT = GOV_ROOT / "skills/_archived/l9-pe-campaign-activate/scripts/compile_brief.py"
COMPILE_SOURCE = PE_ROOT / "scripts/compile_campaign_source.py"
CAMPAIGN_INPUT = PE_ROOT / "scripts/campaign_input.py"
COLLECT_EVIDENCE = PE_ROOT / "scripts/collect_evidence.py"
ACCEPT_BLUEPRINT = PE_ROOT / "scripts/accept_blueprint.py"
VALIDATE_BLUEPRINT = (
    PE_ROOT / "core/program-execution-blueprint-template/scripts/validate_blueprint.py"
)
PEC = PE_ROOT / "core/program-execution-controller-template/scripts/pec.py"
PEC_SCRIPTS = PEC.parent
ALLOWED_CAMPAIGN_FILES = {"CAMPAIGN_SOURCE.yaml", "source-integrity-receipt.json"}
UNTIL_STAGES = (
    "activate",
    "blueprint",
    "admit",
    "bootstrap",
    "arm",
    "execute",
    "pr",
)
UNTIL_ALIASES = {"bootstrap": "arm"}
# Stages past `pr` stay refused: merge is /l9-pr-remediation's, never a campaign stage.
LEGACY_PUBLICATION_STAGES = ("close", "merge")
STAGE_INDEX = {name: index for index, name in enumerate(UNTIL_STAGES + ("close",))}
HOST_REPO_DEFAULT = "Quantum-L9/Cursor-Governance"
HASH_PROGRAM_RE = re.compile(r"^pe-[0-9a-f]{8,}$")
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
FIRST_TASK_ID = "TASK-001"
PE_MODE_ENV = "L9_PE_MODE"
# PROGRAM_EXECUTION_MAKE_PR_FINISH_V1: a campaign finishes by publishing its
# verified integration branch through the governance SSOT `make pr`
# (campaign_publish.py), and only that way. No other publication path exists:
# run_cmd still refuses every push, PR verb and `make pr`, and merge belongs to
# /l9-pr-remediation. The historical release variable is a diagnostic
# compatibility name only; it never widens runner authority.
PE_RELEASE_ENV = "L9_PE_RELEASE_AUTHORIZED"
AUTONOMOUS_LAST_STAGE = "pr"
LOCAL_LAST_STAGE = "execute"
PUBLICATION_STAGES = ("close",)
PREPARATION_STAGES = (
    "stack_proof",
    "isolate",
    "plan_window",
    "emit",
    "compile",
    "launchability",
    "validate_blueprint",
    "admission_evidence",
    "accept",
    "bootstrap",
    "arm",
)


def fast_mode(explicit: bool | None = None) -> bool:
    """Fast mode relaxes preparation ceremony, never an authority boundary."""
    if explicit is not None:
        return explicit
    return os.environ.get(PE_MODE_ENV, "").strip().lower() == "fast"


GIT_TIMEOUT_S = 45
PEC_TIMEOUT_S = 30
CLONE_TIMEOUT_S = 90
GH_TIMEOUT_S = 45
MAKE_PR_TIMEOUT_S = 180
COMPILE_TIMEOUT_S = 60
TASK_BUDGET_MINUTES = 15


class CampaignError(RuntimeError):
    def __init__(self, message: str, *, exit_code: int = 2, error_code: str | None = None) -> None:
        super().__init__(message)
        self.exit_code = exit_code
        # Telemetry aggregates failures by code; without one every campaign
        # failure collapses into the single label "CampaignError".
        self.error_code = error_code


def release_authorized() -> bool:
    """Compatibility probe: Program Execution never owns release authority."""
    return False


def refuse_publication(action: str) -> None:
    """Fail closed on every remote publication attempt from Program Execution."""
    raise CampaignError(
        f"Program Execution publishes only through the governance SSOT make pr; refusing to "
        f"{action}. A campaign ends at '{AUTONOMOUS_LAST_STAGE}', where campaign_publish runs "
        "`make -C <SSOT> pr WS=<integration worktree>`; merge only through "
        "/l9-pr-remediation. L9_PE_RELEASE_AUTHORIZED cannot widen PE authority."
    )


_PUBLICATION_GIT_SUBCOMMANDS = frozenset({"push"})
_PUBLICATION_GH_PR_SUBCOMMANDS = frozenset({"create", "merge", "edit", "ready", "close", "reopen"})
_MUTATING_HTTP_METHODS = frozenset({"POST", "PATCH", "PUT", "DELETE"})
#: `gh api` flags that carry a request body. gh sends POST for any of them
#: unless a method is named, so a body without `-X` is still a mutation.
_GH_API_BODY_FLAGS = frozenset({"-f", "--raw-field", "-F", "--field", "--input"})
#: gh global options that take a value and may precede the subcommand.
_GH_GLOBAL_VALUE_OPTIONS = frozenset({"-R", "--repo", "--hostname"})
#: Scripts that are publication acts wherever they are spawned from: the
#: sanctioned publisher itself, the stack-safe merge helper, and the two
#: merge-authorization writers.
_PUBLICATION_SCRIPTS = frozenset(
    {
        "open_pr_after_gate.sh",
        "stack_safe_merge.py",
        "authorize_campaign_merge.py",
        "authorize_merge.py",
    }
)


def _gh_subcommand_tokens(rest: list[str]) -> list[str]:
    """`rest` with gh's leading global options removed."""
    index = 0
    while index < len(rest):
        token = rest[index]
        if token in _GH_GLOBAL_VALUE_OPTIONS:
            index += 2
            continue
        if token.startswith("-"):
            index += 1
            continue
        break
    return rest[index:]


def _git_subcommand(rest: list[str]) -> str:
    """First non-option token, skipping the global options that take a value."""
    index = 0
    while index < len(rest):
        token = rest[index]
        if token in {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}:
            index += 2
            continue
        if token.startswith("-"):
            index += 1
            continue
        return token
    return ""


def publication_command(cmd: list[str]) -> str | None:
    """Name the remote-publication action a command performs, else None.

    Every campaign subprocess funnels through `run_cmd`, so classifying here
    catches a publication path added anywhere on the execution path — including
    one added later by a refactor that forgets this boundary exists.
    """
    argv = [str(part) for part in cmd]
    if not argv:
        return None
    exe = Path(argv[0]).name
    rest = argv[1:]
    if exe == "git" and _git_subcommand(rest) in _PUBLICATION_GIT_SUBCOMMANDS:
        return "push a branch to a remote"
    if exe == "gh":
        # Global options (`gh -R owner/repo pr merge 1`) precede the subcommand
        # and must not hide it from classification.
        rest = _gh_subcommand_tokens(rest)
        if rest[:1] == ["pr"]:
            verbs = [token for token in rest[1:] if not token.startswith("-")]
            if verbs and verbs[0] in _PUBLICATION_GH_PR_SUBCOMMANDS:
                return f"run gh pr {verbs[0]}"
        if rest[:1] == ["api"]:
            for index, token in enumerate(rest):
                if token in {"-X", "--method"} and index + 1 < len(rest):
                    if rest[index + 1].upper() in _MUTATING_HTTP_METHODS:
                        return "mutate GitHub through the REST API"
                if token in _GH_API_BODY_FLAGS or any(
                    token.startswith(f"{flag}=") for flag in _GH_API_BODY_FLAGS
                ):
                    return "mutate GitHub through the REST API"
        return None
    if exe in {"make", "l9"}:
        # `l9 pr` is the cross-repo dispatcher's spelling of `make pr`.
        for token in rest:
            if token.startswith("-") or ENV_ASSIGN_RE.match(token):
                continue
            if token == "pr":
                return "invoke the make pr publish path"
        return None
    # Publication scripts are publication acts wherever they are spawned from.
    for part in argv:
        name = Path(part).name
        if name in _PUBLICATION_SCRIPTS:
            if name.startswith("authorize"):
                return "write a merge authorization receipt"
            return f"invoke the publication script {name}"
    return None


@dataclass
class Hooks:
    compile_activation: Callable[[Path, Path], dict[str, Any]] | None = None
    compile_source: Callable[[Path, Path], None] | None = None
    validate_blueprint: Callable[[Path], list[str]] | None = None
    pec_bootstrap: Callable[[Path, Path], dict[str, Any]] | None = None
    admit: Callable[[Path], dict[str, Any]] | None = None
    arm: Callable[[Path, str], dict[str, Any]] | None = None
    execute: Callable[[Path, str], dict[str, Any]] | None = None
    close: Callable[[Path, str], dict[str, Any]] | None = None
    make_pr: Callable[[Path, str], dict[str, Any]] | None = None
    push_integration: Callable[[Path, str], None] | None = None
    open_task_pr: Callable[[Path, str, dict[str, Any]], dict[str, Any]] | None = None
    pr_status: Callable[[str, int | None], dict[str, Any]] | None = None
    authorize_and_merge: Callable[[str, int], dict[str, Any]] | None = None
    git: Callable[..., str] | None = None
    context7_stack: Callable[[dict[str, Any], Path], dict[str, Any]] | None = None
    write_task_output: Callable[[Path, str, str], str] | None = None
    plan_window: Callable[[dict[str, Any], Path, Path], dict[str, Any]] | None = None
    compile_architecture: Callable[..., dict[str, Any]] | None = None
    bind_projection: Callable[[dict[str, Any]], dict[str, Any]] | None = None


@dataclass
class CampaignReport:
    campaign_id: str
    until: str
    worktree: str
    primary: str
    blueprint: str = ""
    pec_workspace: str = ""
    host_pr: str = ""
    host_pr_number: int | None = None
    merge_sha: str = ""
    pec_note: str = ""
    activation_blockers: list[str] = field(default_factory=list)
    program_blockers: list[str] = field(default_factory=list)
    stages_completed: list[str] = field(default_factory=list)
    mode: str = "standard"
    timings: dict[str, Any] = field(default_factory=dict)
    launchability: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "timings": dict(self.timings),
            "launchability": dict(self.launchability),
            "campaign_id": self.campaign_id,
            "until": self.until,
            "worktree": self.worktree,
            "primary": self.primary,
            "blueprint": self.blueprint,
            "pec_workspace": self.pec_workspace,
            "host_pr": self.host_pr,
            "host_pr_number": self.host_pr_number,
            "merge_sha": self.merge_sha,
            "pec_note": self.pec_note,
            "activation_blockers": list(self.activation_blockers),
            "program_blockers": list(self.program_blockers),
            "stages_completed": list(self.stages_completed),
        }


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def log(message: str) -> None:
    print(f"campaign: {message}", flush=True)


@contextmanager
def traced(
    trace: pe_trace.ExecutionTrace | None,
    category: str,
    operation: str,
    **kwargs: Any,
) -> Iterator[dict[str, Any]]:
    """trace.span() when a trace is present, otherwise a no-op.

    Telemetry is additive: a stage that is handed no trace runs exactly as
    it did before, and never fails because tracing is unavailable.
    """
    if trace is None:
        yield {}
        return
    with trace.span(category, operation, **kwargs) as carrier:
        yield carrier


def emit(
    trace: pe_trace.ExecutionTrace | None,
    event_type: str,
    category: str,
    operation: str,
    **kwargs: Any,
) -> None:
    if trace is not None:
        trace.event(event_type, category, operation, **kwargs)


@contextmanager
def trace_stepped_aside(trace: pe_trace.ExecutionTrace | None, workspace: Path) -> Iterator[None]:
    """Hold telemetry outside `workspace` while pec bootstrap rebuilds it."""
    if trace is None:
        yield
        return
    staging = workspace.parent / f".{workspace.name}.trace-staging"
    with trace.stepped_aside(staging):
        yield


def blueprint_fingerprint(blueprint: Path) -> str:
    """SHA-256 over the compiled Blueprint pair.

    Blueprint validation and pec bootstrap both consume this directory, so
    two runs over an unchanged Blueprint share a fingerprint and the
    harvester can count the repeat.

    MANIFEST.yaml is skipped: it is nothing but a per-file sha256 index of
    the very files hashed here, taken before emission timestamps are
    normalised away. Including it would add no information and would make
    every recompilation look like a different input.
    """
    # A missing or unreadable blueprint is not a stable input: keying it would
    # let "nothing" reuse a prepared stage. OSError propagates instead.
    files = sorted(
        item for item in blueprint.rglob("*") if item.is_file() and item.name != "MANIFEST.yaml"
    )
    return pe_trace.fingerprint(
        *[part for item in files for part in (str(item.relative_to(blueprint)), item)],
        strict=True,
    )


def auto_harvest(trace: pe_trace.ExecutionTrace | None) -> None:
    """Write run-summary.{json,md} beside the events on the way out.

    A harvest failure must never replace the campaign result that is
    already on its way to the operator, so every error is a warning here.
    """
    if trace is None or trace.path is None:
        return
    workspace = trace.path.parent.parent
    try:
        pe_trace.harvest_and_write(workspace)
    except Exception as exc:  # noqa: BLE001 - telemetry never masks the run
        print(f"pe-trace: harvest failed for {workspace}: {exc}", file=sys.stderr)


def _commit_identity_args(repo: Path) -> list[str]:
    """`-c user.*` for `git commit` ONLY when the checkout resolves no identity.

    CI runners and freshly created task worktrees carry no committer identity,
    and `git commit` then refuses with "Author identity unknown". An identity
    the operator configured (repo, global, or GIT_* environment) is read, not
    assumed, and never overridden.
    """
    for key in ("user.email", "user.name"):
        configured = run_cmd(
            ["git", "-C", str(repo), "config", key],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        if configured.returncode != 0 or not (configured.stdout or "").strip():
            break
    else:
        return []
    return ["-c", "user.name=make-campaign", "-c", "user.email=make-campaign@l9.local"]


def git_env() -> dict[str, str]:
    return campaign_exec.git_env()


def run_cmd(
    cmd: list[str],
    *,
    timeout: int,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    # Single choke point: no campaign subprocess reaches a remote unless a
    # governed release transition is open. The spawn itself lives in
    # campaign_exec so Semgrep taint rules do not time out on this file.
    action = publication_command(cmd)
    if action is not None:
        refuse_publication(action)
    try:
        return campaign_exec.run_child(cmd, timeout=timeout, cwd=cwd, env=env)
    except subprocess.TimeoutExpired as exc:
        raise CampaignError(f"timed out after {timeout}s: {' '.join(cmd[:6])}") from exc


def load_yaml(path: Path) -> Any:
    if yaml is None:
        raise CampaignError("PyYAML required")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


# File paths only. Never interpolate a caller string into import_module.
_PEC_MODULE_FILES: dict[str, Path] = {
    "exec_env": PEC_SCRIPTS / "pec" / "exec_env.py",
}


def load_pec_module(name: str) -> Any:
    """Load an allowlisted pec module from its file.

    The controller normally runs as a subprocess, but validation-environment and
    workspace-recovery logic must be identical on the campaign side; copying it
    is how the two drifted apart in the first place. The name is a whitelist
    key, not a package path — `import_module(f"pec.{name}")` is refused.
    """
    source = _PEC_MODULE_FILES.get(name)
    if source is None:
        raise CampaignError(f"refused pec module {name!r}; not in allowlist")
    path = source.resolve()
    pec_dir = (PEC_SCRIPTS / "pec").resolve()
    if path.parent != pec_dir or path.suffix != ".py" or not path.is_file():
        raise CampaignError(f"pec module is not an allowlisted file under pec/: {path}")
    module_name = f"pec.{path.stem}"
    cached = sys.modules.get(module_name)
    if cached is not None and Path(getattr(cached, "__file__", "")).resolve() == path:
        return cached
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise CampaignError(f"cannot load pec module {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


#: Per-command validation budget. One source: the controller's own default in
#: `pec.exec_env`, which `pec verify` applies on the controller side. Two
#: constants (300 here, 300 there) could drift so the campaign side killed a
#: command the controller still allowed, or the reverse.
VALIDATION_TIMEOUT_S: int = load_pec_module("exec_env").DEFAULT_VALIDATION_TIMEOUT_S


def dump_yaml(path: Path, value: Any) -> None:
    if yaml is None:
        raise CampaignError("PyYAML required")
    path.write_text(
        yaml.safe_dump(value, sort_keys=False, allow_unicode=True, width=88),
        encoding="utf-8",
    )


def load_activate_seed(path: Path) -> dict[str, Any]:
    """Parse an *activate seed*. Only valid after classification says ACTIVATE.

    This is not a general campaign-input parser and must not be used as one: a
    campaign-source.v2 keeps `campaign_id` under `metadata` and would be
    rejected here even though it is a supported input. Route through
    `classify_campaign_input()` first.
    """
    raw = load_yaml(path)
    if not isinstance(raw, dict):
        raise CampaignError("intent must be a mapping")
    schema = str(raw.get("schema") or "")
    if schema == "program-execution.intent.v1":
        raise CampaignError(
            "program-execution.intent.v1 is not an activate seed; "
            "need campaign_id, title, objective, and tasks"
        )
    campaign_id = str(raw.get("campaign_id") or "").strip()
    title = str(raw.get("title") or "").strip()
    objective = str(raw.get("objective") or "").strip()
    tasks = raw.get("tasks")
    if not campaign_id:
        raise CampaignError("campaign_id is required")
    if not title:
        raise CampaignError("title is required")
    if not objective:
        raise CampaignError("objective is required")
    if not isinstance(tasks, list) or not tasks:
        raise CampaignError("tasks must be a non-empty list")
    return raw


def host_campaign_ids(root: Path) -> set[str]:
    """Ids that already exist, read from real state.

    This answers "is this id taken", never "is this id permitted". Campaign
    directories, the status ledger, and the completed archive are evidence of
    what exists; none of them is an admission list, and a new id needs no entry
    in any of them to compile.
    """
    ids: set[str] = set()
    campaigns = root / "environment/program-execution/campaigns"
    if campaigns.is_dir():
        for path in campaigns.iterdir():
            if path.is_dir() and path.name not in {"COMPLETED", "scripts", "stale"}:
                ids.add(path.name)
    status = root / "environment/program-execution/campaigns/CAMPAIGN_STATUS.yaml"
    if status.is_file():
        for item in (load_yaml(status) or {}).get("campaigns") or []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            life = str(item.get("lifecycle") or "")
            if life in {"complete", "cancelled"}:
                ids.add(str(item["id"]))
    completed = root / "environment/program-execution/campaigns/COMPLETED"
    if completed.is_dir():
        for path in completed.iterdir():
            if path.is_dir() and path.name not in {"stale"}:
                ids.add(path.name)
    return ids


def resolve_operator_intent(
    path: Path,
    *,
    host_root: Path,
    target_override: str | None = None,
    primed_dir: Path | None = None,
) -> Path:
    """Return an activate-seed path. Memos are compiled; YAML seeds pass through.

    Restricted to the BRIEF and ACTIVATE routes. A campaign-source.v2 never
    reaches here — it goes straight to the campaign-source compiler so its task
    definitions, dependencies, validations, gates, and authority data are not
    rebuilt from a weaker representation.
    """
    raw: Any = None
    try:
        raw = load_yaml(path)
    except (CampaignError, Exception):
        raw = None
    if isinstance(raw, dict) and str(raw.get("schema") or "") == "program-execution.intent.v1":
        raise CampaignError(
            "program-execution.intent.v1 is not an activate seed; "
            "pass a memo .md or an activate YAML"
        )
    if (
        isinstance(raw, dict)
        and str(raw.get("campaign_id") or "").strip()
        and str(raw.get("title") or "").strip()
        and str(raw.get("objective") or "").strip()
        and isinstance(raw.get("tasks"), list)
        and raw.get("tasks")
    ):
        return path
    loader = importlib.util.spec_from_file_location("compile_brief", BRIEF_SCRIPT)
    if loader is None or loader.loader is None:
        raise CampaignError(f"cannot load {BRIEF_SCRIPT}")
    module = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    try:
        result = module.compile_brief(
            path,
            primed_dir=primed_dir,
            existing_ids=host_campaign_ids(host_root),
            target_override=target_override,
        )
    except module.BriefError as exc:
        raise CampaignError(str(exc), exit_code=getattr(exc, "exit_code", 2)) from exc
    resolved = Path(result["output"])
    log(f"brief compiled {path.name} → {resolved}")
    return resolved


def is_dirty(repo: Path) -> bool:
    if not (repo / ".git").exists() and not (repo / ".git").is_file():
        return False
    result = run_cmd(
        ["git", "-C", str(repo), "status", "--porcelain"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    return bool(result.stdout.strip())


KNOWN_REMOTE_DEFAULT_BRANCHES = {
    "cryptoxdog/ib-odoo_19": "Staging",
    "quantum-l9/cursor-governance": "main",
}


def proven_untracked(repo: Path, path: Path) -> bool:
    """True only when git proves nothing under ``path`` is tracked in ``repo``.

    Residue is decided by provenance, not by pathname: Cursor-Governance tracks
    `.claude/settings.json` itself, and that is the same regular-file shape
    SessionStart writes into a consumer checkout. ``ls-files --error-unmatch``
    exits 1 when the pathspec matches no tracked file (a directory pathspec
    matches every tracked file below it). Tracked (0) or git unable to answer
    (128) both keep the path: cleanup destroys, so an unproven target stays.
    """
    try:
        rel = path.relative_to(repo)
    except ValueError:
        return False
    result = run_cmd(
        ["git", "-C", str(repo), "ls-files", "--error-unmatch", "--", str(rel)],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    return result.returncode == 1


def has_foreign_session_residue(repo: Path) -> bool:
    """SessionStart / concurrent-agent files that porcelain can miss when ignored.

    A tracked `.claude/settings.json` is repository configuration, not residue;
    flagging it quarantined every Cursor-Governance target on every reuse.
    """
    settings = repo / ".claude" / "settings.json"
    if settings.is_file() and not settings.is_symlink() and proven_untracked(repo, settings):
        return True
    receipts = repo / ".l9" / "memory" / "receipts"
    return receipts.is_dir() and any(
        proven_untracked(repo, path) for path in receipts.glob("unknown-agent__*.json")
    )


def strip_session_residue(repo: Path) -> None:
    """Remove SessionStart churn so an exclusive PE tree can stay isolated.

    Only paths git proves untracked are removed; a tracked settings file is
    left byte-for-byte so the checkout is neither dirtied nor quarantined.
    """
    claude = repo / ".claude"
    if claude.is_dir():
        settings = claude / "settings.json"
        if settings.is_file() and not settings.is_symlink() and proven_untracked(repo, settings):
            settings.unlink()
        for name in ("commands", "skills"):
            target = claude / name
            if target.is_dir() and not target.is_symlink() and proven_untracked(repo, target):
                shutil.rmtree(target)
    receipts = repo / ".l9" / "memory" / "receipts"
    if receipts.is_dir():
        for path in receipts.glob("unknown-agent__*.json"):
            if proven_untracked(repo, path):
                path.unlink()


#: Where a host session keeps its own memory bookkeeping inside its cwd.
HOST_SESSION_RECEIPTS = Path(".l9") / "memory" / "receipts"


def relocate_host_session_residue(
    worktree: Path,
    destination: Path,
    baseline: Mapping[str, str] | None = None,
) -> list[str]:
    """Move host session bookkeeping out of a task worktree before it is judged.

    A real Claude host writes memory receipts under `.l9/memory/receipts/` in
    its working directory as a session opens and closes. No tool call produces
    them, so no PreToolUse authorization can ever cover them, and they are not
    task output. Left in place they are indistinguishable from an unmediated
    provider write, which is what mediation coverage refuses. A window that
    was lost mid-flight leaves the same files under a session id nobody ever
    reported, so the rule is by location and provenance, not by session.

    Only files that are all of the following are moved, and they are moved
    rather than deleted so the evidence survives beside the attempt:

    * regular files directly inside the host receipt directory;
    * absent from the pre-dispatch effect baseline;
    * proven untracked by git.

    Moving cannot hide an effect from the attempt: whatever is moved is no
    longer in the worktree the Controller verifies and commits. Everything
    else stays where it is and is judged by mediation coverage. Returns the
    repo-relative paths that were moved.
    """
    receipts = worktree / HOST_SESSION_RECEIPTS
    if not receipts.is_dir() or receipts.is_symlink():
        return []
    known = dict(baseline or {})
    moved: list[str] = []
    for path in sorted(receipts.iterdir()):
        if path.is_symlink() or not path.is_file():
            continue
        relative = path.relative_to(worktree).as_posix()
        if relative in known or not proven_untracked(worktree, path):
            continue
        destination.mkdir(parents=True, exist_ok=True)
        target = destination / path.name
        if target.exists():
            target = destination / f"{path.name}.{time.time_ns()}"
        shutil.move(str(path), str(target))
        moved.append(relative)
    return moved


def normalize_remote_ref(value: str) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if text.startswith("refs/remotes/"):
        text = text[len("refs/remotes/") :]
    if text.startswith("origin/"):
        return text
    return f"origin/{text}"


def known_remote_default_branch(repository_id: str) -> str:
    return KNOWN_REMOTE_DEFAULT_BRANCHES.get(str(repository_id or "").strip().lower(), "")


def remote_lineage_candidates(
    repo: Path,
    *,
    repository_id: str = "",
    declared: str = "",
) -> list[str]:
    """Ordered ``origin/<branch>`` candidates for the remote default, deduplicated.

    Declared ``source_of_truth`` wins, then origin/HEAD, then the known default,
    then ``origin/main``. Shared by the fetch that refreshes the candidates and
    the resolution that trusts one, so both see the same lineage.
    """
    candidates: list[str] = []
    if declared:
        candidates.append(normalize_remote_ref(declared))
    head = run_cmd(
        ["git", "-C", str(repo), "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if head.returncode == 0 and (head.stdout or "").strip():
        candidates.append(normalize_remote_ref(head.stdout.strip()))
    known = known_remote_default_branch(repository_id)
    if known:
        candidates.append(f"origin/{known}")
    candidates.append("origin/main")
    ordered: list[str] = []
    for ref in candidates:
        if ref and ref not in ordered:
            ordered.append(ref)
    return ordered


def refresh_remote_lineage(
    repo: Path,
    *,
    repository_id: str = "",
    declared: str = "",
) -> list[str]:
    """Fetch every lineage candidate from origin; return the refs that refreshed.

    A remote-tracking ref proves only that origin *once* had that tip. An
    exclusive checkout that survived from an earlier campaign still carries
    ``origin/main`` from that day, and nothing later in the run fetches the
    default branch (``fetch_stack_refs`` fetches campaign and pec refs only), so
    trusting the ref as-is bases ``campaign/<id>`` and the admission SHA on a
    stale tip. Each branch is fetched with an explicit refspec so a
    single-branch clone refreshes a declared non-default lineage too.

    Fails closed when no candidate could be fetched: an exclusive PE tree whose
    remote cannot be reached has no provable lineage.
    """
    fetched: list[str] = []
    failures: list[str] = []
    for ref in remote_lineage_candidates(repo, repository_id=repository_id, declared=declared):
        branch = ref.removeprefix("origin/")
        result = run_cmd(
            [
                "git",
                "-C",
                str(repo),
                "fetch",
                "--no-tags",
                "origin",
                f"+refs/heads/{branch}:refs/remotes/origin/{branch}",
            ],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        if result.returncode == 0:
            fetched.append(ref)
            continue
        detail = (result.stderr or result.stdout or "").strip().splitlines()
        failures.append(f"{ref}: {detail[-1] if detail else 'fetch failed'}")
    if not fetched:
        raise CampaignError(
            f"cannot refresh remote lineage for {repo} from origin ({'; '.join(failures)}); "
            "an exclusive PE checkout is bound to the remote default only after a fetch "
            "proves it (IB-Odoo_19: origin/Staging)"
        )
    return fetched


def remote_lineage_ref(
    repo: Path,
    *,
    repository_id: str = "",
    declared: str = "",
) -> str:
    """Remote default branch for an exclusive PE checkout. Never a local branch.

    IB-Odoo_19's remote default is Staging, not main. Governance stays origin/main.
    Declared ``source_of_truth`` wins, then origin/HEAD, then the known default.
    Resolves against whatever remote-tracking refs exist; callers that need the
    ref to be *current* run ``refresh_remote_lineage`` first.
    """
    for ref in remote_lineage_candidates(repo, repository_id=repository_id, declared=declared):
        verify = run_cmd(
            ["git", "-C", str(repo), "rev-parse", "--verify", ref],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        if verify.returncode == 0:
            return ref
    raise CampaignError(
        f"cannot resolve remote lineage in {repo}; fetch origin and bind "
        "source_of_truth (IB-Odoo_19: origin/Staging)"
    )


def isolate_matches_remote_base(worktree: Path, *, branch: str, origin_sha: str) -> bool:
    if not origin_sha:
        return False
    if is_dirty(worktree) or has_foreign_session_residue(worktree):
        return False
    current = run_cmd(
        ["git", "-C", str(worktree), "rev-parse", "--abbrev-ref", "HEAD"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if current.returncode != 0 or current.stdout.strip() != branch:
        return False
    head = run_cmd(
        ["git", "-C", str(worktree), "rev-parse", "HEAD"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    return head.returncode == 0 and head.stdout.strip() == origin_sha


def feat_branch_occupants(primary: Path, branch: str) -> list[str]:
    listed = run_cmd(
        ["git", "-C", str(primary), "worktree", "list", "--porcelain"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if listed.returncode != 0:
        return []
    occupants: list[str] = []
    current_path = ""
    want = f"refs/heads/{branch}"
    for line in (listed.stdout or "").splitlines():
        if line.startswith("worktree "):
            current_path = line[len("worktree ") :]
        elif line.startswith("branch ") and line[len("branch ") :] == want and current_path:
            occupants.append(current_path)
    return occupants


def refuse_write_to_dirty_primary(primary: Path, write_root: Path) -> None:
    if write_root.resolve() != primary.resolve():
        return
    if is_dirty(primary):
        raise CampaignError(
            f"refuse writing dirty primary clone {primary}; "
            "use an exclusive worktree from the remote default branch"
        )


def _git(repo: Path, *args: str) -> str:
    result = run_cmd(
        ["git", "-C", str(repo), *args],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if result.returncode != 0:
        raise CampaignError(
            f"git {' '.join(args)} failed: {result.stderr.strip() or result.stdout.strip()}"
        )
    return result.stdout.strip()


def ensure_workspace_wired(workspace: Path) -> None:
    """Wire gitignored .cursor links after worktree create/reuse. Not sessionStart."""
    script = GOV_ROOT / "ops/scripts/ensure_workspace_wired.sh"
    if not script.is_file() or not workspace.is_dir():
        return
    env = os.environ.copy()
    env["L9_WIRE_LINKS_ONLY"] = "1"
    run_cmd(["bash", str(script), str(workspace)], timeout=60, env=env)


# A writable root for isolation when the primary governance clone is read-only (PEC container,
# design C6 / HX3: the executor's governance is mounted read-only). Authority inputs are still
# read from the primary; only the git state isolation must write (FETCH_HEAD, the worktree's
# admin directory, branches) moves to a writable clone under this root.
ISOLATE_ROOT_ENV = "L9_CAMPAIGN_ISOLATE_ROOT"
ISOLATE_CLONES_DIR = "isolate-clones"


def isolate_repository(primary: Path, writable_root: Path | None) -> Path | None:
    """The writable clone to isolate from, or None to isolate from *primary* as always.

    None (today's behaviour, byte-identical) unless ``L9_CAMPAIGN_ISOLATE_ROOT`` names a root or
    the primary clone's ``.git`` exists and is not writable. Then the clone lives under that
    root, or under *writable_root* (the run's L9 home) when no root is named.
    """
    override = os.environ.get(ISOLATE_ROOT_ENV, "").strip()
    git_dir = primary / ".git"
    if not override and (not git_dir.exists() or os.access(git_dir, os.W_OK)):
        return None
    root = Path(override).expanduser() if override else writable_root
    if root is None:
        raise CampaignError(
            f"primary governance clone {primary} is read-only and no writable isolate root "
            f"is known; set {ISOLATE_ROOT_ENV}"
        )
    return root.resolve() / ISOLATE_CLONES_DIR / primary.name


def ensure_isolate_clone(primary: Path, clone: Path) -> Path:
    """A writable clone of *primary* whose origin is primary's origin. Reads primary only."""
    if (clone / ".git").is_dir():
        return clone
    url = run_cmd(
        ["git", "-C", str(primary), "remote", "get-url", "origin"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if url.returncode != 0 or not url.stdout.strip():
        raise CampaignError(f"primary governance clone {primary} has no origin remote")
    clone.parent.mkdir(parents=True, exist_ok=True)
    # --no-hardlinks: objects are copied, so the clone never depends on the read-only store.
    _git(clone.parent, "clone", "--no-checkout", "--no-hardlinks", str(primary), str(clone))
    _git(clone, "remote", "set-url", "origin", url.stdout.strip())
    log(f"isolate clone {clone} (primary {primary} is read-only)")
    return clone


def isolate_worktree(
    primary: Path,
    campaign_id: str,
    worktree: Path,
    *,
    git_fn: Callable[..., str] | None = None,
    trace: pe_trace.ExecutionTrace | None = None,
    writable_root: Path | None = None,
) -> Path:
    """Create an exclusive host isolate from origin/main. Never attach a leftover local feat/.

    The isolate's git writes go to *primary* unless it is read-only (``isolate_repository``);
    then they go to a writable clone, and *primary* is only ever read.
    """
    clone = isolate_repository(primary, writable_root)
    repo = primary if clone is None else ensure_isolate_clone(primary, clone)
    git = git_fn or (lambda *args, repo=repo: _git(repo, *args))
    git("fetch", "origin", "main")
    worktree.parent.mkdir(parents=True, exist_ok=True)
    branch = f"feat/{campaign_id}"
    origin = run_cmd(
        ["git", "-C", str(repo), "rev-parse", "origin/main"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    origin_sha = origin.stdout.strip() if origin.returncode == 0 else ""
    if worktree.exists():
        if isolate_matches_remote_base(worktree, branch=branch, origin_sha=origin_sha):
            log(f"isolate reuse worktree {worktree}")
            ensure_workspace_wired(worktree)
            return worktree
        log(f"isolate quarantine leftover or unexpected worktree {worktree}")
        quarantine_occupied(worktree, trace=trace)
        git("worktree", "prune")
    occupants = feat_branch_occupants(repo, branch)
    if occupants:
        raise CampaignError(
            f"{branch} is checked out in {occupants[0]}; "
            "a concurrent session owns that worktree. PE will not attach."
        )
    git("worktree", "add", "-B", branch, str(worktree), "origin/main")
    campaign_branch = f"campaign/{campaign_id}"
    has_campaign = run_cmd(
        ["git", "-C", str(worktree), "rev-parse", "--verify", f"origin/{campaign_branch}"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if has_campaign.returncode != 0:
        local = run_cmd(
            ["git", "-C", str(worktree), "rev-parse", "--verify", campaign_branch],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        if local.returncode != 0:
            _git(worktree, "branch", campaign_branch, "origin/main")
    log(f"isolate worktree {worktree} from origin/main")
    ensure_workspace_wired(worktree)
    return worktree


def campaign_input_module() -> Any:
    return _load_script("campaign_input", CAMPAIGN_INPUT)


def campaign_stack_module() -> Any:
    return _load_script("campaign_stack", PE_ROOT / "scripts" / "campaign_stack.py")


def campaign_publish_module() -> Any:
    return _load_script("campaign_publish", PE_ROOT / "scripts" / "campaign_publish.py")


#: ``STACK_ON=<pr>``: the open pull request a campaign stacks on (lane P2-C, #1485).
STACK_ON_ENV = "STACK_ON"


def campaign_stack_base(
    pec_workspace: Path, campaign_source: Any, *, resolver: Any = None
) -> dict[str, Any] | None:
    """The campaign's stack base: recorded once, then reused for the life of the campaign.

    The first run resolves ``targets[].base_ref`` / ``STACK_ON`` to one commit
    (refusing an expected_revision that disagrees) and records it in
    ``runtime/STACK_BASE.json``. A resume reuses that record rather than
    re-resolving: the campaign was isolated and admitted at that commit.
    """
    module = campaign_stack_module()
    try:
        recorded = module.read_record(pec_workspace)
        if recorded is not None:
            return recorded
        # Inside the PEC container there is no GitHub credential: the host
        # resolved the base and passed it in (PE-STACK-BASE-HOST). That record
        # is the resolver; it answers only for the base it was resolved for.
        stack_on = os.environ.get(STACK_ON_ENV)
        host_record = os.environ.get(module.HOST_RECORD_ENV, "")
        if host_record and resolver is None:
            resolver = module.host_resolver(host_record)
            stack_on = stack_on or module.host_stack_on(host_record)
        if not isinstance(campaign_source, dict):
            if (stack_on or "").strip():
                raise module.StackError(
                    "STACK_BASE_UNDECLARABLE",
                    f"{STACK_ON_ENV} is set but this campaign input has no campaign source",
                )
            return None
        resolved = campaign_input_module().stack_base(
            campaign_source, stack_on=stack_on, resolver=resolver
        )
    except module.StackError as exc:
        raise CampaignError(str(exc), error_code=exc.code) from exc
    if resolved is not None:
        module.write_record(pec_workspace, resolved)
    return resolved


def classify_campaign_input(path: Path) -> Any:
    """Classify the operator's input once, before anything can have side effects.

    Supported kinds return a classification; unsupported kinds raise the
    terminal refusal. There is deliberately no third outcome — a caller cannot
    receive "unsupported, but here is a partial route" and improvise the rest.
    """
    module = campaign_input_module()
    found = module.classify(Path(path))
    if not found.supported:
        raise module.reject(found)
    return found


def existing_target_checkout(candidate: Path | str | None) -> Path | None:
    """A local clone to inspect read-only, or None. Never creates one."""
    raw = str(candidate or os.environ.get("TARGET_CHECKOUT") or "").strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    return path.resolve() if path.is_dir() else None


def architecture_module() -> Any:
    return _load_script(
        "compile_architecture_intent", PE_ROOT / "scripts/compile_architecture_intent.py"
    )


def default_compile_architecture(
    intent: Path,
    *,
    target: str | None,
    admission: str,
    repo_root: Path,
    primed_dir: Path,
    target_checkout: Path | None = None,
) -> dict[str, Any]:
    """Compile architecture prose into a campaign-source.v2, before side effects.

    Deliberately *not* routed through brief → activate afterwards: the compiler
    has already produced the rich representation, and rebuilding it from an
    activate seed would flatten exactly the tasks, validations, dependencies,
    and prohibitions this route exists to carry. The emitted source enters the
    same direct placement path an operator-supplied campaign-source.v2 uses.
    """
    module = architecture_module()
    try:
        return module.compile_architecture_intent(
            Path(intent),
            target=target,
            admission=admission,
            repo_root=repo_root,
            target_checkout=target_checkout,
            cache_root=primed_dir,
        )
    except module.ArchitectureCompileError as exc:
        raise CampaignError(exc.render(), exit_code=exc.exit_code) from exc


def activation_module() -> Any:
    """The archived activation compiler, without its surface-profile write.

    `ops/autonomy/surface_profile.yaml` is root's file: Program Execution reads
    its standing authority there and never writes it. The archived script still
    registers each campaign in it, from inside `compile_activation`, so its
    patcher is replaced on this private module instance; the script itself is
    archived and stays as it is. A campaign registers only in the policy and
    the status ledger, which Program Execution owns.
    """
    # Loaded fresh, not through `_load_script`: that caches by name, and the
    # replacement must never leak into another holder of the same module.
    loader = importlib.util.spec_from_file_location("compile_activation_files", ACTIVATE_SCRIPT)
    if loader is None or loader.loader is None:
        raise CampaignError(f"cannot load {ACTIVATE_SCRIPT}")
    module = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    module.patch_surface_profile = lambda _path, _campaign_id: False
    return module


def place_campaign_source(source_doc: dict[str, Any], repo_root: Path, campaign_id: str) -> None:
    """Write a supplied campaign-source.v2 to the path the compiler reads.

    This is the direct route's counterpart to `compile_activation`, minus the
    generation step: the operator's source is written verbatim rather than
    rebuilt from a weaker seed, so its tasks, dependencies, validations,
    writable paths, gates, evidence requirements, and authority data survive
    intact. Only the host registry bookkeeping is shared with the activate path.
    """
    module = activation_module()
    campaign_dir = repo_root / "environment/program-execution/campaigns" / campaign_id
    campaign_dir.mkdir(parents=True, exist_ok=True)
    source_path = campaign_dir / "CAMPAIGN_SOURCE.yaml"
    dump_yaml(source_path, source_doc)
    module.write_receipt(source_path, campaign_id, stamp=module.utc_now())
    hosts = (
        # No allowlist patch: compilation no longer admits by list membership,
        # so registering into one would only recreate the preregistration step
        # under a different name.
        (
            repo_root / "environment/program-execution/campaigns/CAMPAIGN_EXECUTION_POLICY.yaml",
            module.patch_execution_policy,
        ),
        (
            repo_root / "environment/program-execution/campaigns/CAMPAIGN_STATUS.yaml",
            module.patch_status_ledger,
        ),
    )
    for path, patcher in hosts:
        if not path.is_file() and path.name != "CAMPAIGN_STATUS.yaml":
            raise CampaignError(f"missing host file: {path}")
        patcher(path, campaign_id)


def default_compile_activation(intent: Path, repo_root: Path) -> dict[str, Any]:
    return activation_module().compile_activation(intent, repo_root)


def default_plan_window(
    seed: dict[str, Any], primed_dir: Path, stack_proof_path: Path
) -> dict[str, Any]:
    loader = importlib.util.spec_from_file_location("extract_nuggets", NUGGET_SCRIPT)
    if loader is None or loader.loader is None:
        raise CampaignError(f"cannot load {NUGGET_SCRIPT}")
    module = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    return module.project_plan_window(seed, primed_dir, stack_proof_path)


def dispatch_kernel_change(verification: dict[str, Any]) -> dict[str, Any]:
    kernel = str(verification.get("kernel_verdict") or "").strip()
    gates = verification.get("gates") or {}
    failed = [name for name, value in gates.items() if value == "FAIL"]
    if kernel == "INCOMPLETE":
        return {
            "action": "skip_change",
            "reason": "INCOMPLETE does not enter CHANGE",
            "diagnosed": False,
        }
    if kernel != "FAIL":
        return {"action": "none", "diagnosed": False}
    if not failed:
        return {
            "action": "refuse",
            "reason": "Diagnose First: refuse mutate-before-diagnosis",
            "diagnosed": False,
        }
    return {
        "action": "change",
        "reason": "Diagnose First",
        "diagnosed": True,
        "failed_gates": failed,
        "kernel_profile": "CHANGE",
    }


def failed_gates(verification: dict[str, Any]) -> list[str]:
    gates = verification.get("gates") or {}
    return sorted(name for name, value in gates.items() if value == "FAIL")


def incomplete_gates(verification: dict[str, Any]) -> list[str]:
    gates = verification.get("gates") or {}
    return sorted(name for name, value in gates.items() if value in {"INCOMPLETE", "BLOCKED"})


def apply_fail_change(
    verification: dict[str, Any],
    rewrite: Callable[[], Any],
    reverify: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    decision = dispatch_kernel_change(verification)
    if decision["action"] != "change":
        return decision
    rewrite()
    verified = reverify()
    decision["reverify"] = verified
    return decision


def default_context7_stack(
    seed: dict[str, Any], primed_dir: Path, tool_cache: Any | None = None
) -> dict[str, Any]:
    # Live path never honors a skip env. Tests inject Hooks.context7_stack.
    module = _load_script("context7_stack_proof", PE_ROOT / "scripts/context7_stack_proof.py")
    try:
        return module.prove_stack(seed, primed_dir=primed_dir, tool_cache=tool_cache)
    except module.StackProofError as exc:
        raise CampaignError(str(exc), exit_code=getattr(exc, "exit_code", 2)) from exc


def refuse_hash_campaign_id(campaign_id: str) -> None:
    if HASH_PROGRAM_RE.match(campaign_id):
        raise CampaignError(
            f"{campaign_id} is a program-execution.intent.v1 hash id; "
            "operator campaigns use make campaign INTENT= only"
        )


def default_compile_source(
    source: Path,
    target: Path,
    *,
    stack_proof: Path | None = None,
) -> None:
    cmd = [
        sys.executable,
        str(COMPILE_SOURCE),
        "--source",
        str(source),
        "--target",
        str(target),
    ]
    if stack_proof is not None:
        cmd.extend(["--stack-proof", str(stack_proof)])
    result = run_cmd(cmd, timeout=COMPILE_TIMEOUT_S, cwd=GOV_ROOT)
    if result.returncode != 0:
        raise CampaignError(
            f"compile_campaign_source failed: {result.stderr.strip() or result.stdout.strip()}"
        )


def default_validate_blueprint(target: Path) -> list[str]:
    result = run_cmd(
        [sys.executable, str(VALIDATE_BLUEPRINT), str(target), "--mode", "template"],
        timeout=PEC_TIMEOUT_S,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        return [detail or "template validate failed"]
    return []


def default_pec_bootstrap(workspace: Path, blueprint: Path) -> dict[str, Any]:
    first = run_cmd(
        [
            sys.executable,
            str(PEC),
            "bootstrap",
            "--workspace",
            str(workspace),
            "--blueprint",
            str(blueprint),
        ],
        timeout=PEC_TIMEOUT_S,
    )
    combined = (first.stderr + "\n" + first.stdout).strip()
    if first.returncode == 0:
        return {"ok": True, "draft": False, "output": combined}
    raise CampaignError(
        "pec bootstrap failed; make campaign must accept the blueprint before lock: " + combined
    )


def campaign_runtime_root() -> Path:
    """`$L9_ROOT` / `$L9_RUNTIME_ROOT` resolved by the one canonical resolver.

    `run_campaign` and the Makefile spelled the root `L9_ROOT`; every other
    subsystem spelled it `L9_RUNTIME_ROOT`. Both names now resolve through
    `environment/agents/runtime_paths.py`, which refuses when they disagree.
    """
    runtime_paths = _load_script(
        "pe_agent_runtime_paths", GOV_ROOT / "environment" / "agents" / "runtime_paths.py"
    )
    return Path(runtime_paths.runtime_root())


def generated_data_database(workspace: Path) -> Path:
    """The generated-data pipeline database for THIS campaign's runtime root.

    A campaign runs under one root (`--l9-root` / `$L9_ROOT`), and its pec
    workspace is `<root>/programs/<id>`. Publication used to resolve a second,
    unrelated variable (`L9_RUNTIME_ROOT`) and default to the real home, so a
    campaign run under a scratch root still wrote into `~/.l9`. A workspace not
    shaped `<root>/programs/<id>` falls back to the canonical resolver in
    `environment/agents/runtime_paths.py`, never to a literal here.
    """
    workspace = Path(workspace).resolve()
    if workspace.parent.name == "programs":
        return workspace.parents[1] / "generated-data" / "pipeline.sqlite3"
    runtime_paths = _load_script(
        "pe_agent_runtime_paths", GOV_ROOT / "environment" / "agents" / "runtime_paths.py"
    )
    return Path(runtime_paths.canonical_generated_data_database())


def _bind_pec_package() -> Any:
    """Bind the controller package `pec` by FILE LOCATION, never via sys.path.

    Prepending the controller template's `scripts/` directory exposed every
    bare module name in it -- including `instantiate`, a basename the Blueprint
    template's `scripts/` also defines with a different contract -- so which
    `instantiate` a later bare import resolved depended on import order. The
    package binder resolves `pec` from its directory under the one name it
    owns and adds nothing to the import path.
    """
    if str(PE_ROOT) not in sys.path:
        # APPEND, never insert(0): `scripts` is a top-level name shared with the
        # repository root (see peer_execution.imports.pe_script).
        sys.path.append(str(PE_ROOT))
    from peer_execution.imports import load_package  # noqa: PLC0415

    return load_package(PEC_SCRIPTS / "pec", "pec")


def _write_json_atomic(path: Path, payload: Any) -> Path:
    """Write-then-rename through pe_timing, the one atomic JSON writer here.

    LAUNCH.json, campaign-status.json and STACK.json are the resume gates: a
    torn write to any of them made `resumable_workspace` read a live runtime
    as a draft leftover and quarantine it, sqlite, leases and worktrees alike.
    """
    timing = _load_script("pe_timing", PE_ROOT / "scripts/pe_timing.py")
    return timing.write_json_atomic(path, payload)


def _load_script(name: str, path: Path) -> Any:
    cached = sys.modules.get(name)
    if cached is not None and getattr(cached, "__file__", None) == str(path):
        return cached
    loader = importlib.util.spec_from_file_location(name, path)
    if loader is None or loader.loader is None:
        raise CampaignError(f"cannot load {path}")
    module = importlib.util.module_from_spec(loader)
    # Registered before execution so dataclasses in the loaded module can
    # resolve their own annotations, which needs the module in sys.modules.
    sys.modules[name] = module
    try:
        loader.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def quarantine_occupied(path: Path, *, trace: pe_trace.ExecutionTrace | None = None) -> Path | None:
    """Move a leftover runtime dir aside so pec bootstrap can start empty.

    A stopped campaign leaves `$L9_ROOT/programs/<id>` occupied. The next
    `make campaign` for that id must not attach to the draft workspace.
    """
    path = path.resolve()
    if not path.exists():
        return None
    if path.is_dir() and not any(
        item.name != pe_trace.TELEMETRY_DIRNAME for item in path.iterdir()
    ):
        # Only this run's own telemetry lives here, so nothing was left
        # behind to quarantine. Tracing must not invent a workspace recycle.
        return None
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    dest = path.parent / "stale" / f"{path.name}-{stamp}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if trace is not None:
        with trace.span(
            "workspace",
            "workspace_quarantine",
            metadata={"path": str(path), "destination": str(dest)},
        ):
            traced_events = trace.path is not None and trace.path.is_relative_to(path)
            path.rename(dest)
            if traced_events:
                # The events file moved with the workspace; follow it so the
                # recycle itself stays inside one continuous trace.
                trace.rehome(dest)
    else:
        path.rename(dest)
    log(f"quarantine occupied {path} → {dest}")
    return dest


def is_git_repo(path: Path) -> bool:
    return (path / ".git").exists() or (path / ".git").is_file()


def is_linked_worktree(path: Path) -> bool:
    return (path / ".git").is_file()


def is_shallow_repo(path: Path) -> bool:
    result = run_cmd(
        ["git", "-C", str(path), "rev-parse", "--is-shallow-repository"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    return result.returncode == 0 and (result.stdout or "").strip() == "true"


def may_clone_local(donor: Path) -> bool:
    """`clone --local` from a linked worktree or a shallow repo yields a hollow store."""
    return is_git_repo(donor) and not is_linked_worktree(donor) and not is_shallow_repo(donor)


def history_walkable(path: Path) -> bool:
    """True when HEAD exists and every parent it records is present as an object.

    A genuine root commit records no parent and is walkable. A clone taken from
    a worktree of a shallow repo records a parent SHA whose object it does not
    have, which is what makes the pec verify base_sha gate exit 128.
    """
    head = run_cmd(
        ["git", "-C", str(path), "rev-parse", "HEAD"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    sha = (head.stdout or "").strip()
    if head.returncode != 0 or not sha:
        return False
    shown = run_cmd(
        ["git", "-C", str(path), "cat-file", "-p", sha],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if shown.returncode != 0:
        return False
    parents = [
        line.split()[1] for line in (shown.stdout or "").splitlines() if line.startswith("parent ")
    ]
    for parent in parents:
        typed = run_cmd(
            ["git", "-C", str(path), "cat-file", "-t", parent],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        if typed.returncode != 0 or (typed.stdout or "").strip() != "commit":
            return False
    return True


_GITHUB_SSH_ORIGIN = re.compile(
    r"^(?:ssh://)?git@github\.com[:/](?P<repo>[^/\s]+/[^/\s]+?)(?:\.git)?/?$"
)


def github_repository_from_url(url: str) -> str | None:
    """`owner/name` when `url` is a GitHub remote, else None.

    Decided from the parsed host, never from a substring: a URL that merely
    contains "github.com" somewhere in its path or query is not GitHub.
    """
    value = url.strip()
    if not value:
        return None
    ssh = _GITHUB_SSH_ORIGIN.match(value)
    if ssh:
        return ssh.group("repo")
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme not in {"https", "http", "ssh", "git"}:
        return None
    if (parsed.hostname or "").lower() != "github.com":
        return None
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2:
        return None
    name = parts[1][:-4] if parts[1].endswith(".git") else parts[1]
    return f"{parts[0]}/{name}"


def ensure_target_history(dest: Path, repository_id: str) -> None:
    """Fail closed unless the target can walk its own history before pec verify."""
    dest = dest.resolve()
    if history_walkable(dest) and not is_shallow_repo(dest):
        return
    origin = f"https://github.com/{repository_id}.git"
    # Read the checkout's identity before rewriting its remote: an existing
    # GitHub origin that names a different repository is not this target.
    current = run_cmd(
        ["git", "-C", str(dest), "remote", "get-url", "origin"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    current_url = (current.stdout or "").strip() if current.returncode == 0 else ""
    named = github_repository_from_url(current_url)
    if named is not None and named.lower() != repository_id.lower():
        raise CampaignError(
            f"target checkout {dest} has origin {current_url}, not {repository_id}; "
            "refuse to repoint another repository's remote"
        )
    run_cmd(
        ["git", "-C", str(dest), "remote", "set-url", "origin", origin],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if is_shallow_repo(dest):
        run_cmd(
            ["git", "-C", str(dest), "fetch", "--unshallow", "origin"],
            timeout=CLONE_TIMEOUT_S,
            env=git_env(),
        )
    if not history_walkable(dest):
        run_cmd(
            ["git", "-C", str(dest), "fetch", "origin", "--deepen=128"],
            timeout=CLONE_TIMEOUT_S,
            env=git_env(),
        )
    if not history_walkable(dest):
        raise CampaignError(f"target checkout {dest} cannot walk its parents; refuse hollow clone")


def _bind_exclusive_remote_lineage(
    dest: Path, *, repository_id: str, source_of_truth: str = ""
) -> None:
    """Point an exclusive target clone at the remote default, never a local leftover.

    The remote default is fetched *before* any remote-tracking ref is trusted:
    an existing ``origin/main`` is evidence of a past tip, not of the current
    one. When lineage still cannot be proven after the fetch, execution stops
    here — returning would leave the exclusive checkout on whatever local HEAD
    it happened to have and let ``ensure_integration_branch`` fall back to it.
    """
    fetched = refresh_remote_lineage(dest, repository_id=repository_id, declared=source_of_truth)
    try:
        ref = remote_lineage_ref(dest, repository_id=repository_id, declared=source_of_truth)
    except CampaignError as exc:
        raise CampaignError(
            f"exclusive checkout {dest} has no provable remote lineage after fetching origin "
            f"({exc}); refusing to leave it on an arbitrary local HEAD"
        ) from exc
    if ref not in fetched:
        raise CampaignError(
            f"exclusive checkout {dest} resolved {ref} from a remote-tracking ref that origin "
            f"did not refresh (fetched: {', '.join(fetched)}); a stale ref is not lineage"
        )
    wanted = run_cmd(
        ["git", "-C", str(dest), "rev-parse", ref],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    current = run_cmd(
        ["git", "-C", str(dest), "rev-parse", "HEAD"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if (
        wanted.returncode == 0
        and current.returncode == 0
        and wanted.stdout.strip() == current.stdout.strip()
    ):
        return
    local = ref.removeprefix("origin/")
    checked = run_cmd(
        ["git", "-C", str(dest), "checkout", "-B", local, ref],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if checked.returncode != 0:
        raise CampaignError(
            f"cannot bind {dest} to {ref}: {(checked.stderr or checked.stdout).strip()}"
        )


#: Where the donor workspace's HEAD is fetched into an exclusive target clone.
DONOR_HEAD_REF = "refs/l9/donor/HEAD"


#: Where a campaign's declared evidence refs are fetched (#1448).
EVIDENCE_REF_PREFIX = "refs/l9/evidence/"
_EVIDENCE_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_EVIDENCE_PULL = re.compile(r"^pull/[1-9][0-9]*/head$")
_EVIDENCE_BRANCH = re.compile(r"^refs/heads/[A-Za-z0-9._/-]+$")
_EVIDENCE_COMMIT = re.compile(r"^[0-9a-f]{40}$")


def declared_evidence_refs(document: Any) -> list[tuple[str, str]]:
    """The campaign source's ``evidence_refs`` as ``(name, ref)`` pairs.

    The schema refuses a malformed entry at intake. This re-checks at run time,
    because a resumed or hook-supplied document did not necessarily pass intake,
    and a ref this function cannot read must not be skipped silently.
    """
    if not isinstance(document, Mapping):
        return []
    entries = document.get("evidence_refs")
    if entries is None:
        return []
    if not isinstance(entries, list):
        raise CampaignError(
            "campaign source evidence_refs must be a list", error_code="EVIDENCE_REF_INVALID"
        )
    declared: list[tuple[str, str]] = []
    for entry in entries:
        name = str(entry.get("name") or "") if isinstance(entry, Mapping) else ""
        ref = str(entry.get("ref") or "") if isinstance(entry, Mapping) else ""
        if not _EVIDENCE_NAME.match(name) or not (
            _EVIDENCE_PULL.match(ref) or _EVIDENCE_BRANCH.match(ref) or _EVIDENCE_COMMIT.match(ref)
        ):
            raise CampaignError(
                f"campaign source evidence_refs entry is invalid: {entry!r}",
                error_code="EVIDENCE_REF_INVALID",
            )
        if any(name == seen for seen, _ in declared):
            raise CampaignError(
                f"campaign source evidence_refs declares {name!r} more than once",
                error_code="EVIDENCE_REF_INVALID",
            )
        declared.append((name, ref))
    return declared


def fetch_evidence_refs(dest: Path, document: Any) -> dict[str, str]:
    """Fetch every declared evidence ref from origin into ``refs/l9/evidence/<name>``.

    Returns ``{name: sha}``. Task worktrees are linked worktrees of ``dest`` and
    share its refs, so one fetch here serves every task. A ref origin cannot
    serve is a CampaignError, never a skip: a task that cites it would
    otherwise run without its evidence (#1448).
    """
    declared = declared_evidence_refs(document)
    if not declared:
        return {}
    if not is_git_repo(dest):
        raise CampaignError(
            f"cannot fetch evidence refs: {dest} is not a git repository",
            error_code="EVIDENCE_REF_UNAVAILABLE",
        )
    fetched: dict[str, str] = {}
    for name, ref in declared:
        local = f"{EVIDENCE_REF_PREFIX}{name}"
        source = f"refs/{ref}" if _EVIDENCE_PULL.match(ref) else ref
        result = run_cmd(
            ["git", "-C", str(dest), "fetch", "--no-tags", "origin", f"+{source}:{local}"],
            timeout=CLONE_TIMEOUT_S,
            env=git_env(),
        )
        if result.returncode != 0:
            raise CampaignError(
                f"cannot fetch evidence ref {name!r} ({ref}) from origin into {dest}: "
                f"{(result.stderr or result.stdout).strip()}",
                error_code="EVIDENCE_REF_UNAVAILABLE",
            )
        head = run_cmd(
            ["git", "-C", str(dest), "rev-parse", "--verify", "--quiet", f"{local}^{{commit}}"],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        sha = (head.stdout or "").strip()
        if head.returncode != 0 or not sha:
            raise CampaignError(
                f"evidence ref {name!r} ({ref}) did not resolve to a commit in {dest}",
                error_code="EVIDENCE_REF_UNAVAILABLE",
            )
        fetched[name] = sha
        log(f"evidence ref {name} {ref}@{sha}")
    return fetched


def fetch_donor_head(dest: Path, donor: Path | None, repository_id: str) -> str:
    """Fetch the donor workspace's HEAD into ``dest``; return its sha, or ``""``.

    A linked worktree cannot seed ``clone --local`` (it yields a hollow store),
    so such a donor used to contribute nothing and the target was cloned from
    the remote alone. A campaign written against the workspace's unpublished
    commits then had no tree to start on (scu-2026-12 lane M, PEC-12). An
    ordinary fetch from the worktree transfers complete objects, so it is safe
    where ``--local`` is not. Shallow donors are skipped: their history is not
    whole. Nothing but ``DONOR_HEAD_REF`` is written; a failure is logged and
    left to the declared-revision check, which refuses an unheld commit.
    """
    if donor is None or not is_git_repo(donor) or is_shallow_repo(donor):
        return ""
    if not donor_matches_repository(donor, repository_id):
        return ""
    fetched = run_cmd(
        [
            "git",
            "-C",
            str(dest),
            "fetch",
            "--no-tags",
            str(donor.resolve()),
            f"+HEAD:{DONOR_HEAD_REF}",
        ],
        timeout=CLONE_TIMEOUT_S,
        env=git_env(),
    )
    if fetched.returncode != 0:
        log(f"donor fetch from {donor} failed: {(fetched.stderr or fetched.stdout).strip()}")
        return ""
    head = run_cmd(
        ["git", "-C", str(dest), "rev-parse", DONOR_HEAD_REF],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    return (head.stdout or "").strip() if head.returncode == 0 else ""


def default_ensure_target_checkout(
    dest: Path,
    repository_id: str,
    *,
    donor: Path | None = None,
    source_of_truth: str = "",
) -> Path:
    tree = _ensure_target_checkout_tree(
        dest, repository_id, donor=donor, source_of_truth=source_of_truth
    )
    for candidate in donor_candidates(donor):
        if fetch_donor_head(tree, candidate, repository_id):
            break
    return tree


#: The workspace a campaign was invoked for (``make campaign WS=``). It is the
#: same name ``campaign_authority`` reads.
MODE_WORKSPACE_ENV = "L9_PE_MODE_WORKSPACE"


def donor_candidates(donor: Path | None) -> list[Path]:
    """Workspaces that may hold the target's unpublished HEAD, in order.

    The caller's donor is the campaign's write root, which for a cross-repository
    campaign is the governance worktree, not the target. The target's commits
    live in the invoking workspace (``WS=``), so that workspace is tried too
    (scu-2026-12 lane M, PEC-13). ``fetch_donor_head`` still refuses any
    candidate whose origin is not the target repository.
    """
    out: list[Path] = []
    raw = os.environ.get(MODE_WORKSPACE_ENV, "").strip()
    for candidate in (donor, Path(raw) if raw else None):
        if candidate is not None and candidate not in out:
            out.append(candidate)
    return out


def _ensure_target_checkout_tree(
    dest: Path,
    repository_id: str,
    *,
    donor: Path | None = None,
    source_of_truth: str = "",
) -> Path:
    dest = dest.resolve()
    if dest.exists() and is_git_repo(dest):
        strip_session_residue(dest)
        if is_dirty(dest) or has_foreign_session_residue(dest):
            log(f"quarantine dirty exclusive target {dest}")
            quarantine_occupied(dest)
        else:
            ensure_target_history(dest, repository_id)
            _bind_exclusive_remote_lineage(
                dest, repository_id=repository_id, source_of_truth=source_of_truth
            )
            return dest
    if dest.exists():
        raise CampaignError(f"target path exists and is not a git checkout: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if (
        donor is not None
        and may_clone_local(donor)
        and donor_matches_repository(donor, repository_id)
    ):
        # A dirty donor still clones clean: uncommitted and untracked files are
        # not objects, so the campaign tree does not inherit them.
        clone = run_cmd(
            ["git", "clone", "--local", str(donor.resolve()), str(dest)],
            timeout=CLONE_TIMEOUT_S,
            env=git_env(),
        )
        if clone.returncode == 0:
            github = f"https://github.com/{repository_id}.git"
            run_cmd(
                ["git", "-C", str(dest), "remote", "set-url", "origin", github],
                timeout=GIT_TIMEOUT_S,
                env=git_env(),
            )
            run_cmd(
                ["git", "-C", str(dest), "remote", "add", "donor", str(donor.resolve())],
                timeout=GIT_TIMEOUT_S,
                env=git_env(),
            )
            if history_walkable(dest):
                _bind_exclusive_remote_lineage(
                    dest, repository_id=repository_id, source_of_truth=source_of_truth
                )
                return dest
            shutil.rmtree(dest)
    url = f"https://github.com/{repository_id}.git"
    try:
        clone = run_cmd(
            ["git", "clone", url, str(dest)],
            timeout=CLONE_TIMEOUT_S,
            env=git_env(),
        )
    except CampaignError:
        # A killed clone leaves `dest/.git` behind, and the next run would take
        # the existing-checkout branch and try to repair a hollow tree instead
        # of cloning again. `dest` did not exist when this function started.
        shutil.rmtree(dest, ignore_errors=True)
        raise
    if clone.returncode != 0:
        shutil.rmtree(dest, ignore_errors=True)
        raise CampaignError(
            f"cannot checkout {repository_id} at {dest}: {(clone.stderr or clone.stdout).strip()}"
        )
    _bind_exclusive_remote_lineage(
        dest, repository_id=repository_id, source_of_truth=source_of_truth
    )
    return dest


def pre_birth_target_worktree(target: dict[str, Any]) -> str:
    """Resolve the local workspace path or fail closed with a CampaignError."""
    workspace_path = str(target.get("workspace_path") or "").strip()
    if not workspace_path:
        raise CampaignError(
            "pre-birth target is missing workspace_path; the local execution workspace "
            "is never inferred"
        )
    return str(Path(workspace_path).expanduser().resolve())


def default_ensure_pre_birth_workspace(dest: Path) -> Path:
    """Create or verify the local-only source boundary for a greenfield run.

    This is intentionally not a factory staging API.  It is the normal PE
    execution checkout with a reproducible initial commit and no remote.  A
    remote here would make a completed PE run accidentally publishable.
    """
    dest = dest.resolve()
    if dest.exists() and not is_git_repo(dest):
        raise CampaignError(f"pre-birth workspace exists and is not a git checkout: {dest}")
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        created = run_cmd(
            ["git", "init", "-b", "main", str(dest)], timeout=GIT_TIMEOUT_S, env=git_env()
        )
        if created.returncode != 0:
            raise CampaignError(f"cannot initialize pre-birth workspace {dest}: {created.stderr}")
    remotes = run_cmd(
        ["git", "-C", str(dest), "remote"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    names = [line.strip() for line in (remotes.stdout or "").splitlines() if line.strip()]
    if remotes.returncode == 0 and names:
        raise CampaignError(
            f"pre-birth workspace {dest} has remotes {names}; PE local realization must not "
            "attach to a remote repository"
        )
    if is_dirty(dest):
        raise CampaignError(f"pre-birth workspace is dirty: {dest}")
    has_head = run_cmd(
        ["git", "-C", str(dest), "rev-parse", "--verify", "HEAD"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if has_head.returncode != 0:
        committed = run_cmd(
            [
                "git",
                "-C",
                str(dest),
                "-c",
                "user.name=Program Execution",
                "-c",
                "user.email=program-execution@local.invalid",
                "commit",
                "--allow-empty",
                "-m",
                "chore: initialize pre-birth execution workspace",
            ],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        if committed.returncode != 0:
            raise CampaignError(f"cannot initialize pre-birth revision: {committed.stderr}")
    return dest


def donor_matches_repository(donor: Path, repository_id: str) -> bool:
    url = run_cmd(
        ["git", "-C", str(donor), "remote", "get-url", "origin"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if url.returncode != 0:
        return False
    named = repository_of_remote_url((url.stdout or "").strip())
    return named is not None and named == repository_id.strip().lower()


_SCP_REMOTE = re.compile(r"^[^/:@]+@[^/:]+:(?P<path>[^:]+)$")


def repository_of_remote_url(url: str) -> str | None:
    """``<owner>/<name>`` named by a GitHub-style remote URL, lowercased, or None.

    Accepts ``https://host/<owner>/<name>[.git]`` and scp form
    ``user@host:<owner>/<name>[.git]``. The path must be exactly two segments,
    so a lookalike (``<name>-fork``, a longer name, or another owner's nested
    path ending in ``<owner>/<name>``) names a different repository (PEC-13
    audit).
    """
    text = url.strip()
    scp = _SCP_REMOTE.match(text)
    if scp:
        path = scp.group("path")
    else:
        parsed = urllib.parse.urlsplit(text)
        if not parsed.scheme or not parsed.netloc:
            return None
        path = parsed.path
    path = path.strip("/")
    if path.endswith(".git"):
        path = path[: -len(".git")]
    parts = path.split("/")
    if len(parts) != 2 or not all(parts):
        return None
    return "/".join(parts).lower()


def fetch_stack_refs(dest: Path, campaign_id: str) -> None:
    dest = dest.resolve()
    if not is_git_repo(dest):
        return
    run_cmd(
        ["git", "-C", str(dest), "fetch", "origin", f"campaign/{campaign_id}"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    run_cmd(
        ["git", "-C", str(dest), "fetch", "origin", "refs/heads/pec/*:refs/remotes/origin/pec/*"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )


def default_reconcile(workspace: Path, repository_id: str, target_path: Path) -> dict[str, Any]:
    mapping = f"{repository_id}={target_path}"
    result = run_cmd(
        [
            sys.executable,
            str(PEC),
            "reconcile",
            "--workspace",
            str(workspace),
            "--repository",
            mapping,
        ],
        timeout=PEC_TIMEOUT_S,
    )
    if result.returncode != 0:
        raise CampaignError(f"pec reconcile failed: {(result.stderr or result.stdout).strip()}")
    return {"ok": True, "mapping": mapping, "output": (result.stdout or "").strip()}


def default_admit(blueprint: Path, *, revision: str) -> dict[str, Any]:
    collect = _load_script("collect_evidence", COLLECT_EVIDENCE)
    accept = _load_script("accept_blueprint", ACCEPT_BLUEPRINT)
    collected = collect.collect_evidence(
        blueprint,
        evidence_id="EVID-001",
        revision=revision,
        digest=None,
        notes="make campaign admission bind",
        producer="make-campaign",
        expires_at=None,
    )
    accepted = accept.accept_blueprint(blueprint, actor="make-campaign", evidence_ids=["EVID-001"])
    return {"collected": collected, "accepted": accepted}


def locked_tasks(workspace: Path) -> list[dict[str, Any]]:
    lock_path = workspace / "runtime" / "program-lock.json"
    if not lock_path.is_file():
        raise CampaignError(f"program lock missing: {lock_path}")
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    tasks = [
        item for item in (lock.get("tasks") or []) if isinstance(item, dict) and item.get("id")
    ]
    tasks.sort(key=lambda item: str(item["id"]))
    return tasks


def pec_branch(wave_id: str, task_id: str) -> str:
    return f"pec/{wave_id.lower()}/{task_id.lower()}"


def refuse_unstacked_pr_base(pr_base: str) -> None:
    name = pr_base.rsplit("/", 1)[-1]
    if name in {"main", "master"}:
        raise CampaignError(f"PRs must stack; refuse PR_BASE={pr_base}")


def build_pr_stack(campaign_id: str, tasks: list[dict[str, Any]]) -> dict[str, Any]:
    integration = f"campaign/{campaign_id}"
    stack: list[dict[str, str]] = []
    previous = integration
    for task in tasks:
        task_id = str(task["id"])
        branch = pec_branch(str(task.get("wave_id") or "W0"), task_id)
        stack.append(
            {
                "task_id": task_id,
                "title": str(task.get("title") or task_id),
                "branch": branch,
                "pr_base": previous,
            }
        )
        previous = branch
    return {
        "schema": "l9.program-execution.pr-stack.v1",
        "campaign_id": campaign_id,
        "integration_branch": integration,
        "forbid_pr_base": ["main", "master", "origin/main"],
        "stack": stack,
    }


def write_pr_stack(workspace: Path, stack: dict[str, Any]) -> Path:
    path = workspace / "runtime" / "STACK.json"
    _write_json_atomic(path, stack)
    return path


#: A declared revision is a commit id. ``UNKNOWN`` and ``collect_at_admission``
#: declare none, exactly as container/campaign_preflight.py reads them.
DECLARED_REVISION = re.compile(r"[0-9a-f]{7,40}")
UNDECLARED_REVISIONS = frozenset({"UNKNOWN", "collect_at_admission"})


def declared_expected_revision(document: Any, repository_id: str) -> str:
    """The commit id a campaign source declares as ``expected_revision``, or ``""``.

    A hex commit id is a declaration. An absent value or a known sentinel
    (``UNKNOWN``, ``collect_at_admission``) declares none and leaves the start
    point to the remote default. Anything else (a branch name, ``HEAD``, a
    typo) is refused: reading it as "no declaration" would silently start the
    campaign on a tree its author did not name, which is the PEC-9 defect.
    """
    if not isinstance(document, dict):
        return ""
    wanted = repository_id.strip().lower()
    for target in document.get("targets") or []:
        if not isinstance(target, dict):
            continue
        if str(target.get("repository_id") or "").strip().lower() != wanted:
            continue
        value = str(target.get("expected_revision") or "").strip()
        if not value or value in UNDECLARED_REVISIONS:
            return ""
        if DECLARED_REVISION.fullmatch(value.lower()):
            return value.lower()
        raise CampaignError(
            f"target {repository_id} expected_revision {value!r} is neither a commit id nor "
            f"one of {sorted(UNDECLARED_REVISIONS)}; name the commit the campaign was written "
            "against, or UNKNOWN when there is none"
        )
    return ""


def ensure_integration_branch(
    target_path: Path,
    campaign_id: str,
    *,
    repository_id: str = "",
    source_of_truth: str = "",
    expected_revision: str = "",
    source_record: Path | None = None,
) -> str:
    """Create ``campaign/<id>`` once, at the tree the campaign was written against.

    ``source_record`` is the Program Execution workspace. When the branch is
    created here, the exact commit it starts from is recorded there
    (``runtime/INTEGRATION_SOURCE.json``, ledger G4d): publication refuses a
    branch that no longer descends from it.

    ``expected_revision`` is the target revision the campaign source declares.
    When the remote has no ``campaign/<id>`` yet, the branch starts there: a
    campaign whose files exist only on an unmerged branch (a follow-up fix to
    worker code, scu-2026-12 lane M PEC-9) would otherwise start from the
    remote default, lack every file it names, and fail every gate. A declared
    revision the checkout does not hold is refused, never silently replaced.
    """
    branch = f"campaign/{campaign_id}"
    exists = run_cmd(
        ["git", "-C", str(target_path), "rev-parse", "--verify", branch],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if exists.returncode != 0:
        # Prefer the remote campaign branch when one exists. Otherwise start
        # from the repository's remote default (IB-Odoo_19: origin/Staging),
        # never a dirty local leftover branch.
        remote = run_cmd(
            ["git", "-C", str(target_path), "rev-parse", "--verify", f"origin/{branch}"],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        revision = expected_revision.strip()
        if remote.returncode == 0:
            start = f"origin/{branch}"
        elif revision:
            held = run_cmd(
                ["git", "-C", str(target_path), "rev-parse", "--verify", f"{revision}^{{commit}}"],
                timeout=GIT_TIMEOUT_S,
                env=git_env(),
            )
            if held.returncode != 0:
                raise CampaignError(
                    f"cannot start {branch} at the declared expected_revision {revision}: "
                    f"{target_path} does not hold that commit. Publish it, or run from a "
                    "workspace whose HEAD is that revision so the target clone inherits it."
                )
            start = held.stdout.strip()
        else:
            try:
                start = remote_lineage_ref(
                    target_path, repository_id=repository_id, declared=source_of_truth
                )
            except CampaignError:
                start = "HEAD"
        created = run_cmd(
            ["git", "-C", str(target_path), "branch", branch, start],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        if created.returncode != 0:
            raise CampaignError(
                f"cannot create {branch} from {start}: {(created.stderr or created.stdout).strip()}"
            )
        if source_record is not None:
            started = run_cmd(
                ["git", "-C", str(target_path), "rev-parse", f"{branch}^{{commit}}"],
                timeout=GIT_TIMEOUT_S,
                env=git_env(),
            )
            started_sha = started.stdout.strip()
            if started.returncode != 0 or len(started_sha) != 40:
                raise CampaignError(f"cannot read the commit {branch} was created from ({start})")
            campaign_publish_module().write_integration_source(
                source_record, branch=branch, source_ref=start, source_revision=started_sha
            )
    return branch


def align_checkout_with_integration_branch(
    target_path: Path, branch: str, *, expected_revision: str = ""
) -> str:
    """Detach a declared-revision campaign's checkout at its integration head.

    Reconcile records the checkout's HEAD as the repository record, and every
    lease refuses an integration branch that does not descend from that record.
    A campaign started at a declared ``expected_revision`` on an unmerged branch
    (PEC-9) sits beside a remote default that has since moved on, so HEAD on the
    default is not an ancestor of ``campaign/<id>`` and the first claim failed
    (scu-2026-12 lane M, PEC-14). Detaching at the branch head records the
    campaign's own lineage; the branch ref is left where it is.

    Only a campaign that declares ``expected_revision``, whose branch descends
    from that revision, is aligned. Every other campaign keeps HEAD on the
    re-bound default, so the lease guard still refuses a same-default branch
    that lags the default (#1576 audit). When HEAD is already an ancestor
    nothing changes. Returns the recorded HEAD sha.
    """

    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return run_cmd(["git", "-C", str(target_path), *args], timeout=GIT_TIMEOUT_S, env=git_env())

    head = git("rev-parse", "HEAD")
    tip = git("rev-parse", "--verify", f"refs/heads/{branch}^{{commit}}")
    if head.returncode != 0 or tip.returncode != 0:
        raise CampaignError(f"cannot read HEAD or {branch} in {target_path}")
    head_sha, tip_sha = head.stdout.strip(), tip.stdout.strip()
    if head_sha == tip_sha or git("merge-base", "--is-ancestor", head_sha, tip_sha).returncode == 0:
        return head_sha
    declared = expected_revision.strip()
    if not declared:
        return head_sha
    if git("merge-base", "--is-ancestor", declared, tip_sha).returncode != 0:
        return head_sha
    detached = git("checkout", "--quiet", "--detach", tip_sha)
    if detached.returncode != 0:
        raise CampaignError(
            f"cannot detach {target_path} at {branch} ({tip_sha}): "
            f"{(detached.stderr or detached.stdout).strip()}"
        )
    return tip_sha


def register_task_contract(workspace: Path, task_id: str) -> Path:
    contract = workspace / "runtime" / f"{task_id}.source.json"
    contract.parent.mkdir(parents=True, exist_ok=True)
    draft = run_cmd(
        [
            sys.executable,
            str(PEC),
            "draft-contract",
            task_id,
            "--workspace",
            str(workspace),
            "--output",
            str(contract),
        ],
        timeout=PEC_TIMEOUT_S,
    )
    if draft.returncode != 0:
        raise CampaignError(
            f"pec draft-contract {task_id} failed: {(draft.stderr or draft.stdout).strip()}"
        )
    register = run_cmd(
        [
            sys.executable,
            str(PEC),
            "register-contract",
            task_id,
            "--workspace",
            str(workspace),
            "--file",
            str(contract),
            "--actor",
            "make-campaign",
        ],
        timeout=PEC_TIMEOUT_S,
    )
    if register.returncode != 0:
        detail = (register.stderr or register.stdout).strip()
        raise CampaignError(f"pec register-contract {task_id} failed: {detail}")
    return contract


def dependency_depth(tasks: list[dict[str, Any]]) -> dict[str, int]:
    """How many dependency hops separate each task from a task that can start now.

    Depth 0 is a task with no unmet dependency inside the program. Depth is used
    instead of `wave_id` because waves are a declared grouping and dependencies
    are the thing that actually decides what can be worked on next.

    The same edge has two spellings: an authored campaign source declares
    `depends_on`, and `pec bootstrap` freezes it into the program lock as
    `dependencies`. Read both, because this runs against the lock but is
    reasoned about against the source.
    """
    parents = {
        str(task["id"]): [
            str(dep) for dep in (task.get("dependencies") or task.get("depends_on") or ())
        ]
        for task in tasks
    }
    depth: dict[str, int] = {}

    def resolve(task_id: str, seen: frozenset[str]) -> int:
        if task_id in depth:
            return depth[task_id]
        if task_id in seen:
            # A dependency cycle is the blueprint validator's failure to report,
            # not this function's: treat it as startable rather than recursing.
            return 0
        known = [dep for dep in parents.get(task_id, ()) if dep in parents]
        value = 1 + max((resolve(dep, seen | {task_id}) for dep in known), default=-1)
        depth[task_id] = value
        return value

    for task_id in parents:
        resolve(task_id, frozenset())
    return depth


def materialization_frontier(
    tasks: list[dict[str, Any]],
    *,
    completed: Iterable[str] = (),
    lookahead: int = 1,
) -> list[str]:
    """The tasks whose contracts are worth rendering now.

    Arming used to render a contract for every locked task, which costs two
    subprocesses each and dominated preparation on a large campaign -- while all
    but the first wave described work that could not be started yet and would be
    re-rendered anyway if the program was replanned before reaching it.

    So render the runnable frontier plus `lookahead` waves beyond it: enough that
    finishing a task never waits on a render, without paying for the tail of the
    program up front. Everything else materializes on demand.
    """
    depth = dependency_depth(tasks)
    done = set(completed)
    pending = [str(task["id"]) for task in tasks if str(task["id"]) not in done]
    if not pending:
        return []
    horizon = min(depth[task_id] for task_id in pending) + lookahead
    return [task_id for task_id in pending if depth[task_id] <= horizon]


def ensure_task_contract(workspace: Path, task_id: str) -> Path:
    """Register `task_id`'s source contract unless it is already registered.

    The on-demand half of lazy materialization. Registration is idempotent for
    identical content, so the cost of calling this on an already-armed task is
    one `pec` invocation rather than a conflict.
    """
    registered = workspace / "contracts" / "source" / f"{task_id}.json"
    if registered.is_file():
        return workspace / "runtime" / f"{task_id}.source.json"
    return register_task_contract(workspace, task_id)


#: Runtime states in which TASK-001 is already claimed by an earlier run of this
#: campaign; a repeat `make campaign` resumes them rather than claiming again.
_ALREADY_CLAIMED_STATES = frozenset(
    {"LEASED", "PREPARED", "CONTRACTED", "EXECUTING", "SUBMITTED", "VERIFYING", "PASSED_LOCAL"}
)


def _claim_first_task(workspace: Path) -> dict[str, Any]:
    """Claim TASK-001, or confirm an earlier run of this campaign already did.

    The claim used to run through a bare `run_cmd` whose exit code was never
    read, so a refused claim (task not eligible, decision pending, lease held
    by someone else) still reported the campaign as armed with TASK-001
    claimed. `pec_cmd` raises on refusal. The one refusal that is NOT a defect
    is our own earlier claim on a resumed campaign, which is read from the
    controller first rather than inferred from the error text.
    """
    for task in pec_status_tasks(workspace):
        if str(task.get("id")) != FIRST_TASK_ID:
            continue
        state = str(task.get("runtime_state") or "")
        if state in _ALREADY_CLAIMED_STATES or state == "COMPLETED":
            return {"status": "already_claimed", "task_id": FIRST_TASK_ID, "runtime_state": state}
    return pec_cmd(
        workspace,
        "claim",
        FIRST_TASK_ID,
        "--holder",
        "make-campaign",
        "--ttl-minutes",
        str(task_budget(workspace, FIRST_TASK_ID, "task_budget_minutes")),
    )


def default_arm(
    workspace: Path,
    campaign_id: str,
    *,
    repository_id: str,
    target_path: Path,
    source_of_truth: str = "",
    expected_revision: str = "",
    trace: pe_trace.ExecutionTrace | None = None,
) -> dict[str, Any]:
    refuse_hash_campaign_id(campaign_id)
    # Read the remote lineage BEFORE deciding where the local integration
    # branch starts: every task lease bases itself on refs/heads/campaign/<id>,
    # so a local branch minted from a dirty local Staging/main HEAD while
    # origin/Staging (or origin/campaign/<id>) already carries the remote
    # lineage puts every later lease and verification on the wrong tree.
    fetch_stack_refs(target_path, campaign_id)
    branch = ensure_integration_branch(
        target_path,
        campaign_id,
        repository_id=repository_id,
        source_of_truth=source_of_truth,
        expected_revision=expected_revision,
        source_record=workspace,
    )
    align_checkout_with_integration_branch(target_path, branch, expected_revision=expected_revision)
    with traced(trace, "reconcile", "reconcile", metadata={"repository": repository_id}):
        reconciled = default_reconcile(workspace, repository_id, target_path)
    tasks = locked_tasks(workspace)
    if not tasks or str(tasks[0]["id"]) != FIRST_TASK_ID:
        raise CampaignError("program lock is missing TASK-001")
    # Only the frontier is rendered now; the rest materializes when it is
    # claimed. The PR stack stays whole -- it is the routing map every later task
    # needs to know its base, and computing it is pure arithmetic over the lock.
    frontier = materialization_frontier(tasks, completed=completed_task_ids(workspace))
    contracts = [str(ensure_task_contract(workspace, task_id)) for task_id in frontier]
    deferred = [str(task["id"]) for task in tasks if str(task["id"]) not in set(frontier)]
    stack = build_pr_stack(campaign_id, tasks)
    write_pr_stack(workspace, stack)
    claim = _claim_first_task(workspace)
    return {
        "task_id": FIRST_TASK_ID,
        "armed_task_ids": list(frontier),
        "deferred_task_ids": deferred,
        "contracts": contracts,
        "claim": claim,
        "reconcile": reconciled,
        "stack": stack,
    }


def default_make_pr(pec_workspace: Path, campaign_id: str) -> dict[str, Any]:
    """Publish the completed campaign through the governance SSOT `make pr`.

    PROGRAM_EXECUTION_MAKE_PR_FINISH_V1. The target checkout and accepted
    Blueprint come from the launch pointer the runner wrote at arm; the base is
    the target's remote default (origin/main for Cursor-Governance). The
    ceremony, the push, the org PR template and its composer all belong to the
    SSOT `make pr`; this runner only hands it the verified tree.
    """
    module = _load_script("campaign_publish", PE_ROOT / "scripts" / "campaign_publish.py")
    target, blueprint = _launch_target(pec_workspace)
    authority, _invocation = admit_invocation()
    try:
        return module.publish_campaign(
            pec_workspace=pec_workspace,
            campaign_id=campaign_id,
            target=target,
            blueprint=blueprint,
            base_ref=remote_lineage_ref(target),
            authority=authority,
            stack=publication_stack(pec_workspace),
        )
    except module.PublicationError as exc:
        raise CampaignError(str(exc), error_code=exc.code) from exc


def publication_stack(pec_workspace: Path) -> dict[str, Any] | None:
    """The recorded stack base, re-read from GitHub for publication; None when unstacked.

    Publication targets the recorded PR's head branch. The PR must still be
    open on the same branch; campaign_publish then re-checks the campaign at
    that base (descends from it; a later move of the PR head is disjoint).
    """
    module = campaign_stack_module()
    try:
        recorded = module.read_record(pec_workspace)
        return None if recorded is None else module.refresh_for_publication(recorded)
    except module.StackError as exc:
        raise CampaignError(str(exc), error_code=exc.code) from exc


LAUNCH_PATH_UNRESOLVED = "LAUNCH_PATH_UNRESOLVED"
LAUNCH_WORKTREE_REPAIR_FAILED = "LAUNCH_WORKTREE_REPAIR_FAILED"


def _launch_root_map(launch: dict[str, Any], pec_workspace: Path) -> tuple[Path, Path] | None:
    """``(recorded .l9 root, this machine's .l9 root)`` when the pointer was written elsewhere.

    A PEC container mounts the host run directory at its HOME, so a pointer it
    wrote names ``/pec/home/.l9/...`` while the host finds that same pointer
    under ``<run_dir>/.l9``. The pointer's own ``pec_workspace``
    (``<root>/programs/<cid>``) names the root it was written under; where the
    pointer was read from names this machine's. None when they are the same
    place (a container-native publish), or when the recorded workspace does not
    have that shape, so nothing is re-rooted and an absent path is refused.
    """
    recorded = str(launch.get("pec_workspace") or "").strip()
    if not recorded:
        return None
    recorded_ws = Path(recorded)
    actual_ws = pec_workspace.resolve()
    if not recorded_ws.is_absolute() or recorded_ws == actual_ws:
        return None
    if recorded_ws.exists() and recorded_ws.resolve() == actual_ws:
        return None
    if recorded_ws.parts[-2:] != actual_ws.parts[-2:] or actual_ws.parent.name != "programs":
        return None
    return recorded_ws.parent.parent, actual_ws.parent.parent


def _launch_dir(
    raw: str, field: str, root_map: tuple[Path, Path] | None, launch_path: Path
) -> Path:
    """The directory ``raw`` names on this machine, re-rooted when the pointer was written
    elsewhere. Refused (LAUNCH_PATH_UNRESOLVED) when it cannot be resolved; never guessed."""
    if not raw:
        raise CampaignError(
            f"cannot publish: launch pointer names no {field} ({launch_path}); "
            f"{LAUNCH_PATH_UNRESOLVED}",
            error_code=LAUNCH_PATH_UNRESOLVED,
        )
    path = Path(raw)
    if root_map is not None:
        # The pointer was written elsewhere, so its paths name that machine, not this
        # one. Only a path inside the recorded root has a meaning here, and only once
        # re-rooted: a path outside it, or one whose ``..`` climbs out of it, is never
        # looked up on this filesystem, even when something happens to exist there.
        recorded_root, host_root = root_map
        if not path.is_absolute() or ".." in path.parts or not path.is_relative_to(recorded_root):
            raise CampaignError(
                f"cannot publish: launch pointer {field} {raw} is not inside the root "
                f"{recorded_root} the pointer was written under, so it names nothing on this "
                f"machine ({launch_path}); refusing to guess; {LAUNCH_PATH_UNRESOLVED}",
                error_code=LAUNCH_PATH_UNRESOLVED,
            )
        mapped = host_root / path.relative_to(recorded_root)
        if not mapped.resolve().is_relative_to(host_root.resolve()):
            raise CampaignError(
                f"cannot publish: launch pointer {field} {raw} re-roots to {mapped}, which "
                f"resolves outside the run root {host_root} ({launch_path}); "
                f"{LAUNCH_PATH_UNRESOLVED}",
                error_code=LAUNCH_PATH_UNRESOLVED,
            )
        if mapped.is_dir():
            return mapped
        raise CampaignError(
            f"cannot publish: launch pointer {field} {raw} re-roots from {recorded_root} "
            f"to {mapped}, which is not a directory on this machine ({launch_path}); "
            f"{LAUNCH_PATH_UNRESOLVED}",
            error_code=LAUNCH_PATH_UNRESOLVED,
        )
    if path.is_dir():
        return path
    raise CampaignError(
        f"cannot publish: launch pointer {field} {raw} is not a directory on this machine, "
        "and the pointer records no pec_workspace this machine can re-root from "
        f"({launch_path}); refusing to guess; {LAUNCH_PATH_UNRESOLVED}",
        error_code=LAUNCH_PATH_UNRESOLVED,
    )


def _repair_relocated_worktrees(target: Path, pec_workspace: Path) -> None:
    """Re-link the integration worktrees a relocated run carries to this machine's paths.

    ``git worktree add`` inside the container wrote absolute container paths into
    both links (the target's ``.git/worktrees/<name>/gitdir`` and the worktree's
    ``.git`` file); on the host they name nothing, and the publisher would refuse
    the worktree as foreign. ``git worktree repair <path>`` run in the moved main
    worktree re-establishes both directions. Only worktrees under this campaign's
    ``integration/`` are touched; a failed repair refuses publication.
    """
    integration = pec_workspace / "integration"
    linked = sorted(p for p in integration.glob("*") if (p / ".git").is_file())
    if not linked:
        return
    repaired = run_cmd(
        ["git", "-C", str(target), "worktree", "repair", *(str(p) for p in linked)],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if repaired.returncode != 0:
        raise CampaignError(
            f"cannot publish: git worktree repair in {target} failed for the relocated "
            f"integration worktrees: {(repaired.stderr or repaired.stdout).strip()}; "
            f"{LAUNCH_WORKTREE_REPAIR_FAILED}",
            error_code=LAUNCH_WORKTREE_REPAIR_FAILED,
        )


def _launch_target(pec_workspace: Path) -> tuple[Path, Path]:
    """The target checkout and Blueprint the launch pointer names, on this machine.

    The one LAUNCH.json reader for publication: the runner's pr stage
    (``campaign.until: pr``, inside the container) and ``pec-publish`` on the
    host both come here. A pointer written in a PEC container is re-rooted from
    the container's ``.l9`` to the host run directory's (``_launch_root_map``),
    including pointers written before this re-rooting existed, and its
    integration worktrees are re-linked; a container-native pointer is used as
    written. Verification and stack proof stay with campaign_publish.
    """
    launch_path = pec_workspace / "runtime" / "LAUNCH.json"
    try:
        launch = json.loads(launch_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CampaignError(f"cannot publish: launch pointer unreadable at {launch_path}") from exc
    if not isinstance(launch, dict):
        raise CampaignError(f"cannot publish: launch pointer unreadable at {launch_path}")
    root_map = _launch_root_map(launch, pec_workspace)
    target = _launch_dir(
        str(launch.get("target_worktree") or launch.get("target_tree") or ""),
        "target",
        root_map,
        launch_path,
    )
    blueprint = _launch_dir(str(launch.get("blueprint") or ""), "blueprint", root_map, launch_path)
    if root_map is not None:
        _repair_relocated_worktrees(target, pec_workspace)
    return target, blueprint


def default_publish_task(pec_workspace: Path, campaign_id: str, task_id: str) -> dict[str, Any]:
    """Publish ONE task from its own campaign_sha through the SSOT `make pr` (ledger C3).

    The same ceremony as a whole campaign; only the tree differs: the
    publication base plus exactly the commits the Controller integrated for
    the task (campaign_publish.publish_task).
    """
    module = campaign_publish_module()
    target, blueprint = _launch_target(pec_workspace)
    authority, _invocation = admit_invocation()
    try:
        return module.publish_task(
            pec_workspace=pec_workspace,
            campaign_id=campaign_id,
            task_id=task_id,
            target=target,
            blueprint=blueprint,
            base_ref=remote_lineage_ref(target),
            authority=authority,
            stack=publication_stack(pec_workspace),
        )
    except module.PublicationError as exc:
        raise CampaignError(str(exc), error_code=exc.code) from exc


def build_publish_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_campaign.py publish",
        description=(
            "Publish a campaign, or one of its tasks, through the governance SSOT make pr. "
            "Resolves programs/<cid>/integration/campaign__<cid> itself."
        ),
    )
    parser.add_argument("--campaign", required=True, help="campaign id")
    parser.add_argument("--task", default=None, help="publish only this task (TASK-NNN)")
    parser.add_argument("--l9-root", type=Path, default=None)
    return parser


def publish_command(argv: list[str]) -> int:
    """`run_campaign.py publish`: the documented PEC publish entrypoint (ledger H2, #1482)."""
    args = build_publish_parser().parse_args(argv)
    campaign_id = str(args.campaign).strip()
    try:
        refuse_hash_campaign_id(campaign_id)
        root = (args.l9_root or campaign_runtime_root()).expanduser().resolve()
        pec_workspace = root / "programs" / campaign_id
        if not (pec_workspace / "runtime").is_dir():
            raise CampaignError(
                f"no campaign {campaign_id} under {root / 'programs'}",
                error_code="CAMPAIGN_MISSING",
            )
        if args.task:
            record = default_publish_task(pec_workspace, campaign_id, str(args.task).strip())
        else:
            if not all_required_tasks_completed(pec_workspace):
                raise CampaignError(
                    f"{campaign_id} has required tasks that are not COMPLETED; publish one task "
                    "with --task, or finish the campaign",
                    error_code="CAMPAIGN_NOT_COMPLETE",
                )
            record = default_make_pr(pec_workspace, campaign_id)
    except CampaignError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return exc.exit_code
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


def default_pr_status(host_repo: str, number: int | None) -> dict[str, Any]:
    fields = "number,url,mergeable,state,headRefOid"
    cmd = ["gh", "pr", "view", "--repo", host_repo, "--json", fields]
    if number is not None:
        cmd.insert(3, str(number))
    view = run_cmd(cmd, timeout=GH_TIMEOUT_S)
    if view.returncode != 0:
        raise CampaignError(f"gh pr view failed: {view.stderr.strip()}")
    data = json.loads(view.stdout)
    checks = run_cmd(
        ["gh", "pr", "checks", str(data["number"]), "--repo", host_repo],
        timeout=GH_TIMEOUT_S,
    )
    check_text = (checks.stdout + "\n" + checks.stderr).lower()
    green = checks.returncode == 0 and "fail" not in check_text and "pending" not in check_text
    mergeable = str(data.get("mergeable") or "").upper() in {"MERGEABLE", "TRUE"}
    return {
        "number": int(data["number"]),
        "url": str(data.get("url") or ""),
        "green": green,
        "mergeable": mergeable,
        "sha": str(data.get("headRefOid") or ""),
        "output": checks.stdout.strip(),
    }


def default_authorize_and_merge(host_repo: str, number: int) -> dict[str, Any]:
    """Refused. Merge is `/l9-pr-remediation` under human authorization, never PE.

    The authorize + `gh pr merge` implementation that used to sit under this
    refusal (audit Y7) was unreachable; it is gone so the runner carries no
    merge machinery at all.
    """
    del host_repo, number
    refuse_publication("authorize and merge a pull request")
    raise AssertionError("unreachable: refuse_publication raises")  # pragma: no cover


def campaign_source_path(worktree: Path, campaign_id: str) -> Path:
    """Where the emitted campaign source lives inside a host worktree."""
    return (
        worktree / "environment/program-execution/campaigns" / campaign_id / "CAMPAIGN_SOURCE.yaml"
    )


def assert_allowed_campaign_dir(worktree: Path, campaign_id: str) -> None:
    campaign_dir = worktree / "environment/program-execution/campaigns" / campaign_id
    if not campaign_dir.is_dir():
        raise CampaignError(f"campaign directory missing: {campaign_dir}")
    names = {path.name for path in campaign_dir.iterdir() if path.is_file()}
    extras = names - ALLOWED_CAMPAIGN_FILES
    if extras:
        raise CampaignError("forbidden extra files: " + ", ".join(sorted(extras)))
    missing = ALLOWED_CAMPAIGN_FILES - names
    if missing:
        raise CampaignError("missing campaign files: " + ", ".join(sorted(missing)))


OPERATOR_ACK_NOTE = (
    "operator_ack.acknowledged_at requires a real acknowledgment from Igor Beylin; "
    "agents must stop and ask, never forge it"
)
ACTIVE_NOTE = "launched by make campaign; pec runtime_status=active; " + OPERATOR_ACK_NOTE


def yaml_scalar(value: str) -> str:
    """Quote only when a plain scalar would change meaning."""
    raw = str(value)
    if not raw:
        return '""'
    if raw.strip() != raw or raw[0] in "'\"[{&*!|>%@`" or ": " in raw or " #" in raw:
        return json.dumps(raw)
    if raw.endswith(":") or ":" in raw and not raw.startswith("http"):
        return json.dumps(raw)
    return raw


def block_bounds(lines: list[str], start: int) -> tuple[int, int]:
    """Return (child_indent, end) for the block opened by lines[start]."""
    opener = lines[start]
    indent = len(opener) - len(opener.lstrip())
    if opener.lstrip().startswith("- "):
        indent += 2
    child_indent = None
    end = len(lines)
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        current = len(line) - len(line.lstrip())
        if current < indent or (current == indent and line.lstrip().startswith("- ")):
            end = index
            break
        if child_indent is None:
            child_indent = current
    return (child_indent if child_indent is not None else indent + 2, end)


def set_block_fields(lines: list[str], start: int, updates: dict[str, str]) -> list[str]:
    """Set key: value inside one YAML block, preserving comments and layout."""
    child_indent, end = block_bounds(lines, start)
    pad = " " * child_indent
    for key, value in updates.items():
        rendered = f"{pad}{key}: {yaml_scalar(value)}"
        for index in range(start, end):
            stripped = lines[index].lstrip("- ").lstrip()
            if stripped.startswith(f"{key}:"):
                if index == start:
                    head = lines[index][: len(lines[index]) - len(lines[index].lstrip())]
                    lines[index] = f"{head}- {key}: {yaml_scalar(value)}"
                else:
                    lines[index] = rendered
                break
        else:
            lines.insert(end, rendered)
            end += 1
    return lines


def find_entry(lines: list[str], campaign_id: str) -> int | None:
    """Index of `- id: <campaign_id>` or `<campaign_id>:` in a campaigns block."""
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped in {f"- id: {campaign_id}", f"{campaign_id}:"}:
            return index
    return None


def patch_yaml_text(path: Path, mutate: Callable[[list[str]], list[str] | None]) -> None:
    """Rewrite a campaign ledger YAML by line, never by load and dump.

    load_yaml then dump_yaml drops every comment in these files. Status edits
    are single scalars, so edit the lines in place.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    updated = mutate(lines)
    if updated is None:
        return
    path.write_text("\n".join(updated) + "\n", encoding="utf-8")


def set_top_scalar(lines: list[str], key: str, value: str) -> None:
    rendered = f"{key}: {yaml_scalar(value)}"
    for index, line in enumerate(lines):
        if line.startswith(f"{key}:"):
            lines[index] = rendered
            return
    lines.insert(0, rendered)


def campaign_list_indent(lines: list[str], opener: int) -> int:
    """Indent of the first list item under ``lines[opener]``, else 0.

    The committed status ledger uses column-0 items (``- id:``). Inserting a
    two-space item into that file makes the next launch unable to parse it.
    """
    for line in lines[opener + 1 :]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        stripped = line.lstrip()
        if stripped.startswith("- "):
            return len(line) - len(stripped)
        break
    return 0


def campaign_list_end(lines: list[str], opener: int, indent: int) -> int:
    """Index just after the last item of the list opened by ``lines[opener]``.

    ``block_bounds`` ends a column-0 sequence at its first item, because the
    item sits at the opener's own indent; appending there put a new row first,
    while an indented ledger got it last. Walk the items themselves instead:
    a line belongs to the list while it is an item at ``indent`` or deeper
    than ``indent``. An empty block (``campaigns:`` then a sibling key) ends
    right after the opener, and a bare ``campaigns:`` / ``campaigns: []`` is
    rewritten to a block so the row parses.
    """
    end = opener + 1
    for index in range(opener + 1, len(lines)):
        line = lines[index]
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        current = len(line) - len(line.lstrip())
        if current > indent or (current == indent and line.lstrip().startswith("- ")):
            end = index + 1
            continue
        break
    return end


def mark_host_campaign_active(
    worktree: Path,
    campaign_id: str,
    *,
    pec_workspace: str,
    blueprint: str,
    target_worktree: str,
) -> None:
    """Promote the campaign ledgers agents read from planned/dust to active.

    Only Program Execution's own files: the status ledger and the execution
    policy. The surface profile is root's and is never written.
    """
    now = utc_now()

    status_path = worktree / "environment/program-execution/campaigns/CAMPAIGN_STATUS.yaml"
    if status_path.is_file():

        def patch_status(lines: list[str]) -> list[str]:
            set_top_scalar(lines, "updated", now)
            index = find_entry(lines, campaign_id)
            fields = {
                "lifecycle": "in_progress",
                "started_at": now,
                "launched_by": "make campaign",
                "pec_workspace": pec_workspace,
                "blueprint": blueprint,
                "worktree": target_worktree,
                "notes": ACTIVE_NOTE,
            }
            if index is None:
                for position, line in enumerate(lines):
                    if line.startswith("campaigns:"):
                        if line.split(":", 1)[1].strip() in {"", "[]", "null", "~"}:
                            lines[position] = "campaigns:"
                        indent = campaign_list_indent(lines, position)
                        end = campaign_list_end(lines, position, indent)
                        pad = " " * indent
                        entry = [f"{pad}- id: {campaign_id}"] + [
                            f"{pad}  {key}: {yaml_scalar(value)}" for key, value in fields.items()
                        ]
                        lines[end:end] = entry
                        break
                return lines
            _, end = block_bounds(lines, index)
            for position in range(index, end):
                if lines[position].strip() in {"lifecycle: complete", "lifecycle: cancelled"}:
                    return lines
            fields.pop("started_at")
            return set_block_fields(lines, index, fields)

        patch_yaml_text(status_path, patch_status)

    policy_path = (
        worktree / "environment/program-execution/campaigns/CAMPAIGN_EXECUTION_POLICY.yaml"
    )
    if policy_path.is_file():

        def patch_policy(lines: list[str]) -> list[str]:
            set_top_scalar(lines, "updated", now)
            index = find_entry(lines, campaign_id)
            if index is None:
                return lines
            return set_block_fields(
                lines, index, {"lifecycle": "in_progress", "launched_by": "make campaign"}
            )

        patch_yaml_text(policy_path, patch_policy)


def annotate_phase0_without_forging_ack(blueprint: Path) -> None:
    """Record that the campaign is launched. Never set operator_ack.acknowledged_at."""
    path = blueprint / "PHASE0_USER_CONFIG.yaml"
    if not path.is_file():
        return
    data = load_yaml(path)
    if not isinstance(data, dict):
        return
    ack = dict(data.get("operator_ack") or {})
    if ack.get("acknowledged_at"):
        raise CampaignError(
            "PHASE0 operator_ack.acknowledged_at is already set; "
            "make campaign will not overwrite a human acknowledgment"
        )
    ack.setdefault("name", "Igor Beylin")
    ack["acknowledged_at"] = None
    data["operator_ack"] = ack
    data["program_deploying"] = False
    completeness = dict(data.get("completeness") or {})
    completeness["phase0_complete"] = False
    data["completeness"] = completeness
    data["notes"] = (
        "Campaign launched by make campaign. " + OPERATOR_ACK_NOTE + ". "
        "program_deploying stays false until that ack."
    )
    dump_yaml(path, data)
    ops = _load_script("blueprint_ops", PE_ROOT / "scripts/blueprint_ops.py")
    compiled_from = "make-campaign"
    manifest = blueprint / "MANIFEST.yaml"
    if manifest.is_file():
        existing = load_yaml(manifest)
        if isinstance(existing, dict) and existing.get("compiled_from"):
            compiled_from = str(existing["compiled_from"])
    ops.write_manifest(blueprint, compiled_from)


def activate_pec_runtime(
    workspace: Path, *, campaign_id: str, actor: str = "make-campaign"
) -> dict[str, Any]:
    """Set pec runtime_status=active so agents do not treat draft intake as idle."""
    workspace = workspace.resolve()
    sqlite = workspace / "runtime" / "state.sqlite"
    if sqlite.is_file():
        _bind_pec_package()
        from pec.controller import ensure_campaign_active, open_runtime  # noqa: PLC0415

        db, ledger = open_runtime(workspace)
        try:
            return ensure_campaign_active(workspace, actor, db, ledger)
        finally:
            db.close()
    status_path = workspace / "runtime" / "campaign-status.json"
    status_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "program-execution-controller.campaign-status.v1",
        "campaign_id": campaign_id,
        "source_status": "operator_intake",
        "runtime_status": "active",
        "activated_at": utc_now(),
        "completed_at": None,
        "verdict": None,
        "evidence": {},
        "actor": actor,
    }
    _write_json_atomic(status_path, payload)
    return payload


#: Preparation stages in the order the runner reaches them. The launch pointer
#: records which one wrote it; a task is claimed only at `arm`.
LAUNCH_POINTER_STAGES = ("activate", "blueprint", "admit", "bootstrap", "arm")


def _pointer_runtime_status(workspace: Path) -> str:
    """What the controller says about this workspace, never a constant.

    Before bootstrap there is no controller runtime, and a pointer that said
    `active` anyway made `resumable_workspace` a function of which stage the
    last run stopped at rather than of whether a runtime exists.
    """
    status_path = workspace / "runtime" / "campaign-status.json"
    try:
        status = json.loads(status_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "not_bootstrapped"
    value = str(status.get("runtime_status") or "").strip() if isinstance(status, dict) else ""
    return value or "not_bootstrapped"


def _operator_ack_name(blueprint: str) -> str | None:
    """Human acknowledgment identity from PHASE0, never program ownership.

    `PROGRAM.owner` names the accountable program owner, which now carries a
    shared Program Execution default. A pointer that reused it as the person
    who must acknowledge would turn that default into a fabricated human.
    """
    config_path = Path(blueprint) / "PHASE0_USER_CONFIG.yaml"
    if not config_path.is_file():
        return None
    try:
        config = load_yaml(config_path)
    except (OSError, ValueError, yaml.YAMLError):
        # An unreadable PHASE0 contract is "ack identity unknown", not a guess.
        return None
    if not isinstance(config, dict):
        return None
    name = (config.get("operator_ack") or {}).get("name")
    return str(name).strip() or None if name else None


def write_launch_pointer(
    workspace: Path,
    *,
    campaign_id: str,
    blueprint: str,
    target_worktree: str,
    host_worktree: str,
    stage: str,
) -> Path:
    if stage not in LAUNCH_POINTER_STAGES:
        raise ValueError(f"unknown launch pointer stage {stage!r}")
    path = workspace / "runtime" / "LAUNCH.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    armed = stage == "arm"
    execution_card = workspace / "runtime" / f"{FIRST_TASK_ID}.md"
    payload = {
        "schema": "l9.program-execution.launch-pointer.v1",
        "campaign_id": campaign_id,
        "stage_reached": stage,
        "runtime_status": _pointer_runtime_status(workspace),
        "host_lifecycle": "in_progress",
        "pec_workspace": str(workspace),
        "blueprint": blueprint,
        "target_worktree": target_worktree,
        "host_worktree": host_worktree,
        "operator_ack_required": False,
        # Human acknowledgment identity is owned by PHASE0, not PROGRAM.owner.
        "operator_ack_from": _operator_ack_name(blueprint),
        "forge_operator_ack": False,
        "only_pec_workspace": True,
        "claimed_task": FIRST_TASK_ID if armed else None,
        "execution_card": str(execution_card) if execution_card.is_file() else None,
        "pr_stack": str(workspace / "runtime" / "STACK.json"),
        "forbid_pr_base_main": True,
        "load_operator_brief": False,
        "max_task_minutes": TASK_BUDGET_MINUTES,
        "reconcile_required": True,
        "pec_ready_empty_is_expected": True,
        "write_tree": str(Path(workspace) / "worktrees" / FIRST_TASK_ID),
        "host_tree": host_worktree,
        "target_tree": target_worktree,
        "autonomy_packets_not_required": True,
        "refuse_hash_program": True,
        "next": (
            f"Read {workspace}/runtime/{FIRST_TASK_ID}.md and STACK.json. "
            f"Execute {FIRST_TASK_ID} on {target_worktree} within "
            f"{TASK_BUDGET_MINUTES} minutes. Stack every PR on the previous "
            "task branch. Never PR_BASE=main. Do not open the operator memo. "
            "If blocked, stop and report; do not sit."
        ),
    }
    _write_json_atomic(path, payload)
    return path


def first_task_title(seed: dict[str, Any]) -> str:
    tasks = seed.get("tasks") or []
    if tasks and isinstance(tasks[0], dict):
        return str(tasks[0].get("title") or tasks[0].get("objective") or FIRST_TASK_ID).strip()
    return FIRST_TASK_ID


def write_execution_card(
    workspace: Path,
    *,
    campaign_id: str,
    target_worktree: str,
    title: str,
    task_id: str = FIRST_TASK_ID,
    pr_base: str = "",
    branch: str = "",
) -> Path:
    path = workspace / "runtime" / f"{task_id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    base = pr_base or f"campaign/{campaign_id}"
    refuse_unstacked_pr_base(base)
    head = branch or pec_branch("W0", task_id)
    path.write_text(
        (
            f"# {task_id}\n\n"
            f"Campaign: `{campaign_id}`\n"
            f"Do: {title}\n"
            f"Where: `{target_worktree}`\n"
            f"Branch: `{head}`\n"
            f"PR_BASE: `{base}` — never main\n"
            f"Pec: `{workspace}`\n"
            f"Budget: {TASK_BUDGET_MINUTES} minutes. If blocked, stop and report.\n\n"
            "MUST NOT open the operator memo, attach to pe-<hash>, "
            "write the dirty primary, forge operator_ack, or open a PR onto main.\n"
        ),
        encoding="utf-8",
    )
    return path


def write_stack_cards(
    workspace: Path,
    *,
    campaign_id: str,
    target_worktree: str,
    stack: dict[str, Any],
) -> list[Path]:
    written: list[Path] = []
    for item in stack.get("stack") or []:
        written.append(
            write_execution_card(
                workspace,
                campaign_id=campaign_id,
                target_worktree=target_worktree,
                title=str(item.get("title") or item["task_id"]),
                task_id=str(item["task_id"]),
                pr_base=str(item["pr_base"]),
                branch=str(item["branch"]),
            )
        )
    return written


def default_program_blockers(
    campaign_id: str, *, armed: bool = False, executed: bool = False
) -> list[str]:
    blockers: list[str] = []
    if not armed:
        blockers.append("target work not started")
    if not executed:
        blockers.append(f"do not close {campaign_id} after host-only merge")
    if not armed:
        blockers.append("control-plane binding pending")
    return blockers


def normalize_until(until: str) -> str:
    mapped = UNTIL_ALIASES.get(until, until)
    if until in LEGACY_PUBLICATION_STAGES or mapped in PUBLICATION_STAGES:
        refuse_publication(f"run campaign stage {until!r}")
    if mapped not in UNTIL_STAGES:
        raise CampaignError(
            "until must be one of " + ", ".join(UNTIL_STAGES + tuple(UNTIL_ALIASES))
        )
    return mapped


def should_run(until: str, stage: str) -> bool:
    return STAGE_INDEX[stage] <= STAGE_INDEX[until]


def _budgets() -> Any:
    """`provider_loader`: the one owner of campaign budget resolution."""
    if str(PE_ROOT) not in sys.path:
        sys.path.append(str(PE_ROOT))
    from peer_execution.imports import pe_script  # noqa: PLC0415

    return pe_script("provider_loader")


def _budget_refused(exc: Exception) -> CampaignError:
    return CampaignError(f"campaign budgets refused: {exc}", error_code="BUDGET_REFUSED")


def budget_defaults() -> dict[str, int]:
    """Today's defaults, kept where they always lived (one source each)."""
    return {
        "task_budget_minutes": TASK_BUDGET_MINUTES,
        "validation_timeout_seconds": VALIDATION_TIMEOUT_S,
    }


def prepare_campaign_budgets(workspace: Path, source: Path) -> dict[str, Any]:
    """Resolve the source's declared budgets and record them for every execution side.

    Written before execution into `<workspace>/runtime/budgets.json`, which the
    claim, the validation runs on both sides and the peer adapter's dispatch
    cap all read. A budget that cannot be applied is refused here (E6), never
    dropped: a value above its registry ceiling, an unknown key, a budget on a
    task without an id.
    """
    module = _budgets()
    document = load_yaml(source) if source.is_file() else {}
    if not isinstance(document, dict):
        raise CampaignError(f"campaign source is not a mapping: {source}")
    try:
        resolved = module.resolve_campaign_budgets(document, defaults=budget_defaults())
    except module.BudgetError as exc:
        raise _budget_refused(exc) from exc
    module.write_resolved_budgets(workspace, resolved)
    return resolved


def task_budget(workspace: Path, task_id: str | None, key: str) -> int:
    """One task's resolved budget, else today's default."""
    default = budget_defaults()[key]
    if not task_id:
        return default
    module = _budgets()
    try:
        values = module.task_budgets(workspace, task_id)
    except module.BudgetError as exc:
        raise _budget_refused(exc) from exc
    return int(values.get(key, default))


def _pe_worker() -> Any:
    """`pe_worker`: owner of the worker-timeout derivation and the lease margin."""
    if str(PE_ROOT) not in sys.path:
        sys.path.append(str(PE_ROOT))
    from peer_execution.imports import pe_script  # noqa: PLC0415

    return pe_script("pe_worker")


def _profile_dispatch_seconds(module: Any) -> tuple[int, int]:
    """(lowest, highest) dispatch_seconds any execution profile applies undeclared.

    The runner does not know which profile the front door will bind. A cap it
    writes for an undeclared task is therefore needed only when the highest
    profile value could outrun the lease, and is then held at or below the
    lowest: a lease cap can only lower a worker's window, never raise it.
    """
    registry = module.load_profile_registry(module.subsystem_root())
    values = [
        int((profile.get("timeout_budget") or {}).get("dispatch_seconds"))
        for profile in (registry.get("profiles") or {}).values()
        if isinstance(profile, Mapping)
        and (profile.get("timeout_budget") or {}).get("dispatch_seconds") is not None
    ]
    if not values:
        raise CampaignError("EXECUTION_PROFILE_REGISTRY.yaml declares no dispatch_seconds")
    return min(values), max(values)


@contextmanager
def _budgets_lock(workspace: Path) -> Iterator[None]:
    """Serialize read-modify-write of runtime/budgets.json across concurrent tasks."""
    import fcntl  # noqa: PLC0415

    lock_path = workspace / "runtime" / ".budgets.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("w", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def cap_dispatch_to_lease(
    workspace: Path,
    task_id: str,
    autonomy_authority: Mapping[str, Any] | None,
    *,
    now: datetime | None = None,
) -> int | None:
    """Hold the peer worker's dispatch cap under the task lease (lane P-LEASE).

    The worker runs under the Controller's task lease (the Program parent in the
    task's autonomy authority); once that lease expires every effect it attempts
    is refused with PROGRAM_PARENT_EXPIRED. Its window is therefore
    ``min(dispatch cap, remaining lease - pe_worker.LEASE_SAFETY_MARGIN_S)``,
    recorded as this task's `dispatch_seconds` in runtime/budgets.json, which the
    peer adapter applies. Lower-only: the task lease and TASK_BUDGET_MINUTES are
    never changed, and a cap is written only when it is below what would apply.
    A lease with no more than the margin left fails the task closed before
    dispatch, naming the lease. Returns the cap applied, or None with no lease.
    """
    parent = (autonomy_authority or {}).get("program_parent")
    expires_at = parent.get("expires_at") if isinstance(parent, Mapping) else None
    if not task_id or not expires_at:
        return None
    worker = _pe_worker()
    module = _budgets()
    with _budgets_lock(workspace):
        try:
            resolved = module.load_resolved_budgets(workspace)
        except module.BudgetError as exc:
            raise _budget_refused(exc) from exc
        if resolved is None:
            resolved = {
                "schema": module.RESOLVED_BUDGETS_SCHEMA,
                "ceilings": module.budget_ceilings(),
                "campaign": budget_defaults(),
                "tasks": {},
            }
        campaign = dict(resolved.get("campaign") or {})
        tasks = dict(resolved.get("tasks") or {})
        entry = dict(tasks.get(task_id) or campaign)
        declared = entry.get("dispatch_seconds")
        if declared is not None:
            current, floor = int(declared), int(declared)
        else:
            floor, current = _profile_dispatch_seconds(module)
        try:
            capped = worker.lease_capped_timeout_s(current, str(expires_at), now=now)
        except worker.LeaseExhausted as exc:
            raise CampaignError(f"{task_id}: {exc}", error_code="LEASE_EXHAUSTED") from exc
        if capped >= current:
            return current if declared is not None else None
        applied = min(capped, floor)
        entry["dispatch_seconds"] = applied
        tasks[task_id] = entry
        module.write_resolved_budgets(workspace, {**resolved, "tasks": tasks})
    return applied


def pec_verify_timeout(workspace: Path, task_id: str | None) -> int:
    """The outer budget for `pec verify`: every command's own budget, plus RPC.

    The controller runs each validation command under the task's validation
    budget. One outer budget of the same size meant a contract
    with N commands was killed by the caller before the controller's own
    per-command timeout could report which command overran -- a false
    FAIL that named nothing. The budget is now N x per-command, from the
    rendered contract, plus the controller's RPC allowance; a task whose
    contract cannot be read gets the single-command budget.
    """
    per_command = task_budget(workspace, task_id, "validation_timeout_seconds")
    if not task_id:
        return per_command
    rendered = workspace / "contracts" / "rendered" / f"{task_id}.json"
    try:
        contract = json.loads(rendered.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return per_command
    commands = contract.get("validation_commands") if isinstance(contract, dict) else None
    count = len(commands) if isinstance(commands, list) and commands else 1
    return per_command * count + PEC_TIMEOUT_S


def pec_cmd(workspace: Path, command: str, *rest: str) -> dict[str, Any]:
    cmd = [sys.executable, str(PEC), command, *rest, "--workspace", str(workspace)]
    env: dict[str, str] | None = None
    # verify re-runs contract validation_commands. Those may be pytest suites
    # that legitimately exceed the short controller RPC budget.
    if command == "verify":
        task_id = next((item for item in rest if not item.startswith("-")), None)
        timeout = pec_verify_timeout(workspace, task_id)
        # The controller applies the same per-command budget this side used.
        env = {
            **os.environ,
            load_pec_module("exec_env").VALIDATION_TIMEOUT_ENV: str(
                task_budget(workspace, task_id, "validation_timeout_seconds")
            ),
        }
    else:
        timeout = PEC_TIMEOUT_S
    if env is None:
        result = run_cmd(cmd, timeout=timeout)
    else:
        result = run_cmd(cmd, timeout=timeout, env=env)
    payload: dict[str, Any] = {}
    text = (result.stdout or "").strip()
    if text:
        try:
            loaded = json.loads(text)
            if isinstance(loaded, dict):
                payload = loaded
        except json.JSONDecodeError:
            payload = {"output": text}
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip() or str(payload)
        raise CampaignError(
            f"pec {command} failed: {detail}",
            error_code=f"PEC_{command.upper().replace('-', '_')}_FAILED",
        )
    return payload


def pec_status_tasks(workspace: Path) -> list[dict[str, Any]]:
    payload = pec_cmd(workspace, "status")
    return [item for item in (payload.get("tasks") or []) if isinstance(item, dict)]


def completed_task_ids(workspace: Path) -> list[str]:
    """Task ids the controller already considers COMPLETED.

    Read from the controller rather than the lock: the lock says what the program
    is, only runtime state says how far through it we are.
    """
    if not (workspace / "runtime" / "state.sqlite").is_file():
        return []
    return [
        str(item["id"])
        for item in pec_status_tasks(workspace)
        if str(item.get("runtime_state")) == "COMPLETED" and item.get("id")
    ]


def all_required_tasks_completed(workspace: Path) -> bool:
    locked = locked_tasks(workspace)
    if not locked:
        return False
    by_id = {str(item["id"]): item for item in pec_status_tasks(workspace)}
    return all(
        str(by_id.get(str(task["id"]), {}).get("runtime_state")) == "COMPLETED" for task in locked
    )


def task_output_locations(task: dict[str, Any]) -> list[str]:
    locations: list[str] = []
    for item in (task.get("source") or {}).get("outputs") or []:
        if isinstance(item, dict) and item.get("location"):
            location = str(item["location"]).strip()
            if location and not location.startswith("receipts/") and location not in locations:
                locations.append(location)
    if not locations:
        locations.append(f"docs/program-execution/{task['id']}.md")
    return locations


def task_output_location(task: dict[str, Any]) -> str:
    return task_output_locations(task)[0]


def is_stub_output(path: Path, title: str, *, primary: bool = True) -> bool:
    """True when `path` still carries the rendered stub rather than real work.

    The length heuristic belongs to the PRIMARY output only. Applied to every
    declared writable path it silently dropped legitimate short files -- an
    empty `__init__.py`, a `.gitkeep`, a one-line config -- from `git add`, so
    the task verified and completed with that file never committed.
    """
    if not path.is_file():
        return True
    try:
        existing = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return False  # binary content is real work, not the rendered stub
    stripped = existing.strip()
    if stripped == f"{path.stem} complete: {title}":
        return True
    return primary and len(stripped) < 40


def live_lock_missing_seed_paths(seed: dict[str, Any], pec_workspace: Path) -> bool:
    """True when compiled plan files are not in the live rendered contracts.

    Resume must not skip emit/relock when a companion PLAN_DOCUMENT just
    supplied writable paths the stub inspection fallback never had.
    """
    rendered = pec_workspace / "contracts" / "rendered"
    if not rendered.is_dir():
        return False
    for index, item in enumerate(seed.get("tasks") or [], start=1):
        if not isinstance(item, dict):
            continue
        declared = [str(path) for path in (item.get("paths") or []) if path]
        if not declared:
            continue
        raw_id = str(item.get("id") or "").strip()
        candidates = [name for name in (raw_id, f"TASK-{index:03d}") if name]
        found: Path | None = None
        for name in candidates:
            candidate = rendered / f"{name}.json"
            if candidate.is_file():
                found = candidate
                break
        if found is None:
            continue
        try:
            payload = json.loads(found.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return True
        writable = {str(path) for path in (payload.get("writable_paths") or [])}
        if any(path not in writable for path in declared):
            return True
    return False


def resumable_workspace(workspace: Path) -> bool:
    """True when $L9_ROOT/programs/<id> is a live pec runtime, not a draft leftover."""
    launch_path = workspace / "runtime" / "LAUNCH.json"
    if not launch_path.is_file() or not (workspace / "runtime" / "program-lock.json").is_file():
        return False
    try:
        launch = json.loads(launch_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(launch, dict):
        return False
    return (
        str(launch.get("runtime_status") or "") == "active"
        and str(launch.get("host_lifecycle") or "") == "in_progress"
        and bool(str(launch.get("campaign_id") or "").strip())
    )


def runtime_already_admitted(pec_workspace: Path, blueprint: Path) -> bool:
    """Is this blueprint already frozen into the live runtime's lock?

    Acceptance precedes bootstrap by design, and `accept_blueprint` refuses to
    re-accept a blueprint some workspace has already locked. That refusal is
    correct for a fresh campaign and wrong for a resumed one, where the program
    was admitted on an earlier run and the change since then has been recorded
    per task by the relock.
    """
    lock_path = pec_workspace / "runtime" / "program-lock.json"
    if not lock_path.is_file():
        return False
    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    recorded = str(lock.get("blueprint_root") or "")
    return bool(recorded) and Path(recorded).resolve() == blueprint.resolve()


def campaign_source_shape(source: Path) -> dict[str, Any] | None:
    """Digest the authored campaign source as a body plus one digest per task.

    This is the artifact an operator actually edits, so it is the only honest
    place to ask what they changed. The compiled blueprint cannot answer it:
    admission and acceptance annotate several of its files after the lock has
    frozen them, so a rerun that recompiles from an unchanged source still
    produces different digests for `PROGRAM.yaml` and `EVIDENCE_CATALOG.yaml`,
    and a per-file comparison reads one edited task card as a program-wide
    change.
    """
    doc = load_yaml(source)
    if not isinstance(doc, dict):
        return None
    body = {key: value for key, value in doc.items() if key != "tasks"}
    tasks = doc.get("tasks") or []
    if not isinstance(tasks, list):
        return None
    digests: dict[str, str] = {}
    for task in tasks:
        if not isinstance(task, dict) or not task.get("id"):
            return None
        # Operator sources are compared byte-for-byte: an edit confined to a
        # timestamp scalar is still an edit, so no timestamp normalisation here.
        digests[str(task["id"])] = pe_trace.fingerprint_inputs(task)
    return {"body": pe_trace.fingerprint_inputs(body), "tasks": digests}


def edited_task_ids(current: dict[str, Any], recorded: Any) -> list[str] | None:
    """Which task definitions moved, or None if the change is wider than tasks.

    Wider means anything a live runtime cannot absorb per task: the program body,
    or the set of task ids. Those decide the shape of the program the lock froze,
    so adopting them in place would leave the runtime describing a program that
    no longer exists.
    """
    if not isinstance(recorded, dict) or not isinstance(recorded.get("tasks"), dict):
        return None
    if current["body"] != recorded.get("body"):
        return None
    before: dict[str, Any] = recorded["tasks"]
    if set(before) != set(current["tasks"]):
        return None
    return sorted(
        task_id for task_id, value in current["tasks"].items() if before[task_id] != value
    )


def adopt_changed_definitions(workspace: Path, task_ids: Iterable[str]) -> dict[str, Any] | None:
    """Relock the named task definitions, or None if the runtime refuses.

    The caller decides *which* definitions moved, from the authored source; the
    controller decides whether this runtime can absorb them, by attempting the
    absorption. `pec relock` refuses without mutating, so a refusal is the
    signal to quarantine and rebuild rather than an error.
    """
    named: list[str] = []
    for task_id in task_ids:
        named.extend(["--task", str(task_id)])
    result = run_cmd(
        [
            sys.executable,
            str(PEC),
            "relock",
            "--workspace",
            str(workspace),
            "--actor",
            "make-campaign",
            *named,
        ],
        timeout=PEC_TIMEOUT_S,
    )
    if result.returncode != 0:
        return None
    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def preparation_is_resumable(
    *,
    pec_workspace: Path,
    blueprint: Path,
    state: Any,
    compile_key: str,
) -> bool:
    """True when the live runtime was prepared from exactly these inputs.

    Resuming is only sound when all three agree: the pec runtime is live rather
    than a draft leftover, its blueprint is still on disk, and the compile inputs
    that produced it are the ones this run computed. A campaign whose source
    moved is a different campaign wearing the same id, and must still be
    quarantined rather than attached to.
    """
    if not resumable_workspace(pec_workspace):
        return False
    if not blueprint.is_dir():
        return False
    recorded = str((state.stages.get("compile") or {}).get("key") or "")
    return bool(recorded) and recorded == compile_key


def committed_changed_files(worktree: Path, base_sha: str, candidate_sha: str) -> list[str]:
    """Claim the diff git actually recorded, not the paths the task declared.

    pec verify compares the receipt against `git diff base..candidate`
    (`changed_files_exact`, `scope`). Claiming every declared writable path is a
    false claim for a task whose deliverables already existed at the base, and
    the honest answer for that task is an empty diff.
    """
    if base_sha == candidate_sha:
        return []
    diff = run_cmd(
        ["git", "-C", str(worktree), "diff", "--name-only", f"{base_sha}..{candidate_sha}"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if diff.returncode != 0:
        raise CampaignError(f"cannot read the committed diff: {(diff.stderr or '').strip()}")
    return [line.strip() for line in diff.stdout.splitlines() if line.strip()]


def observe_first_write(worktree: Path, changed: list[str]) -> list[str]:
    """Paths the repository shows as touched, not paths the worker claimed.

    Prefers the committed diff against the contract base, and falls back to
    the dirty working tree for workers that leave their edits uncommitted.

    Limitation: the runner drives the worker synchronously and has no
    watcher, so the earliest point at which it can observe a write is after
    the worker returns. TASK_FIRST_WRITE therefore times the first write the
    runner can *see*, which is an upper bound on when the write happened.
    Contract PE-TRACE-001 §12 accepts this in place of a watcher daemon.
    """
    if changed:
        return changed
    status = run_cmd(
        ["git", "-C", str(worktree), "status", "--porcelain", "--untracked-files=all"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if status.returncode != 0:
        return []
    return [line[3:].strip() for line in status.stdout.splitlines() if line.strip()]


def traced_verify(
    workspace: Path,
    task_id: str,
    *,
    trace: pe_trace.ExecutionTrace | None = None,
    attempt_number: int | None = None,
) -> dict[str, Any]:
    """Run one controller verification and record the attempt.

    Every call site goes through here, so a task verified three times leaves
    three TASK_VERIFY_STARTED/FINISHED pairs and the repeat is visible
    without a counter of our own.
    """
    emit(
        trace,
        "TASK_VERIFY_STARTED",
        "verification",
        "pec_verify",
        status=pe_trace.STATUS_STARTED,
        task_id=task_id,
        attempt_number=attempt_number,
    )
    with traced(
        trace,
        "verification",
        "pec_verify",
        task_id=task_id,
        attempt_number=attempt_number,
    ) as span:
        verification = pec_cmd(workspace, "verify", task_id)
        span["kernel_verdict"] = verification.get("kernel_verdict")
        span["verdict"] = verification.get("verdict")
        if verification.get("verdict") != "PASSED_LOCAL":
            span["error_code"] = str(
                verification.get("kernel_verdict") or verification.get("verdict") or "UNKNOWN"
            )
    emit(
        trace,
        "TASK_VERIFY_FINISHED",
        "verification",
        "pec_verify_finished",
        task_id=task_id,
        attempt_number=attempt_number,
        metadata={
            "kernel_verdict": verification.get("kernel_verdict"),
            "verdict": verification.get("verdict"),
        },
    )
    return verification


def run_declared_validations(
    worktree: Path,
    commands: list[str],
    *,
    trace: pe_trace.ExecutionTrace | None = None,
    task_id: str | None = None,
    attempt_number: int | None = None,
    workspace: Path | None = None,
) -> list[dict[str, Any]]:
    """Run the contract's validation commands and report what actually happened.

    pec verify re-runs these commands itself and compares them against the
    attempt receipt (`worker_validation_claim`). Submitting an empty
    `validation_results` while the contract declares commands is a false claim,
    so the worker runs them first and records the real exit codes.

    Both sides go through `pec.exec_env`, so the interpreter the worker used is
    the interpreter the controller re-runs the command with.
    """
    results: list[dict[str, Any]] = []
    exec_env_mod = load_pec_module("exec_env")
    resolved = exec_env_mod.resolve_exec_env(worktree)
    # The task's declared validation budget, the same value `pec verify` applies.
    per_command = (
        task_budget(workspace, task_id, "validation_timeout_seconds")
        if workspace is not None
        else VALIDATION_TIMEOUT_S
    )
    for index, command in enumerate(commands, start=1):
        with traced(
            trace,
            "validation",
            "validation_command",
            task_id=task_id,
            attempt_number=attempt_number,
            # Position, not text. A contract-declared command line can carry a
            # token in a flag, and the resolved cwd is a machine path; neither
            # belongs in a persisted trace. `count` still says which of the
            # declared commands this span is.
            metadata={"count": index, "validation_count": len(commands)},
        ) as span:
            attempt_result = exec_env_mod.to_attempt_result(
                exec_env_mod.run_validation_command(
                    command, worktree, exec_env=resolved, timeout=per_command
                )
            )
            span["exit_code"] = attempt_result["exit_code"]
            if attempt_result["exit_code"] != 0:
                # The exit code and the error code go to telemetry; the command
                # output tail stays in the receipt, not the persisted trace.
                span["error_code"] = "VALIDATION_COMMAND_FAILED"
        results.append(attempt_result)
    return results


def render_progress(
    pec_workspace: Path,
    *,
    campaign_id: str,
    timer: Any,
    timing: Any,
    published: str,
) -> str:
    """Report preparation, execution, verification and publish as separate axes.

    A completed preparation checklist is not a completed campaign, and reporting
    one number for both is how "100%" came to mean "zero tasks executed".
    """
    try:
        tasks = pec_status_tasks(pec_workspace)
    except CampaignError:
        tasks = []
    elapsed = timer.by_phase({"preparation": PREPARATION_STAGES, "execution": ("execute",)})
    report = timing.progress(
        tasks,
        campaign_id=campaign_id,
        preparation="COMPLETE",
        published=published,
        timings=elapsed,
    )
    path = pec_workspace / "runtime" / "PROGRESS.json"
    if path.parent.is_dir():
        _write_json_atomic(path, report)
    return timing.format_progress(report)


def blueprint_byte_inventory(blueprint: Path) -> dict[str, str]:
    """Content inventory for the accepted Blueprint, including MANIFEST bytes.

    Regular files only: a symlink inside the tree is refused by `tree_files`
    rather than digested as if its target were blueprint content.
    """
    ops = _load_script("blueprint_ops", PE_ROOT / "scripts/blueprint_ops.py")
    return {
        path.relative_to(blueprint).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in ops.tree_files(blueprint)
    }


def task_count_agreement(
    blueprint: Path, launchability: Mapping[str, Any], pec_workspace: Path
) -> dict[str, int]:
    """Compiled, launchable and locked task counts, as three independent reads.

    Each is taken from the artifact that stage actually produced, not from a
    shared variable, because a shared variable is what would hide the defect
    this measures.
    """
    module = _load_script("launchability", PE_ROOT / "scripts/launchability.py")
    lock_path = pec_workspace / "runtime" / "program-lock.json"
    locked = 0
    if lock_path.is_file():
        try:
            locked = len(json.loads(lock_path.read_text(encoding="utf-8")).get("tasks") or [])
        except (OSError, json.JSONDecodeError):  # pragma: no cover - lock is written by pec
            locked = -1
    return {
        "compiled": len(module.blueprint_tasks(blueprint)),
        "launchability": int(launchability.get("task_count") or 0),
        "program_lock": locked,
    }


def assert_task_counts_agree(
    blueprint: Path, launchability: Mapping[str, Any], pec_workspace: Path
) -> dict[str, int]:
    """Fatal invariant: compile, launchability and the lock saw the same tasks.

    B1 was exactly this disagreement, and nothing noticed. Launchability read
    `tasks.json`, found nothing, and self-skipped as "no_task_cards" while
    compile had produced a full set and the lock froze them. Every stage looked
    healthy in isolation; only the counts side by side show the adapter had come
    unplugged. Cheap to check, and it fails at bootstrap rather than as a
    mystery at arm or verify.
    """
    counts = task_count_agreement(blueprint, launchability, pec_workspace)
    if len(set(counts.values())) == 1:
        return counts
    detail = ", ".join(f"{stage}={count}" for stage, count in sorted(counts.items()))
    raise CampaignError(
        f"task count disagreement across stages ({detail}); a stage is reading a "
        "different task source than the others",
        error_code="TASK_COUNT_DISAGREEMENT",
    )


def assert_blueprint_immutable(blueprint: Path, accepted: dict[str, str], *, phase: str) -> int:
    """Fatal executable invariant: accepted Blueprint bytes never move in execution."""
    current = blueprint_byte_inventory(blueprint)
    changed = sorted(
        path for path in set(accepted) | set(current) if accepted.get(path) != current.get(path)
    )
    if changed:
        raise CampaignError(
            f"post_accept_blueprint_write_count={len(changed)} during {phase}; "
            f"sealed Blueprint changed: {', '.join(changed[:20])}",
            error_code="POST_ACCEPT_BLUEPRINT_WRITE",
        )
    return 0


def check_launchability(
    blueprint: Path,
    repo_root: Path,
    *,
    fast: bool,
    campaign_id: str,
) -> dict[str, Any]:
    """Refuse to bootstrap a campaign that cannot possibly execute.

    Cheap, and deliberately not a correctness proof: it only catches the
    conditions that make execution impossible, so they surface here instead of
    as an INCOMPLETE verdict or a post-bootstrap restart cycle.
    """
    module = _load_script("launchability", PE_ROOT / "scripts/launchability.py")
    tasks = module.blueprint_tasks(blueprint)
    if not tasks:
        return {"launchable": True, "task_count": 0, "findings": [], "skipped": "no_task_cards"}
    report = module.check_tasks(tasks, repo_root, infer=fast)
    # Inference is only true if it lands in the artifact the contract is rendered
    # from. Write it into the Task Cards now, while the blueprint is still ours
    # to change -- after bootstrap freezes the lock it is too late, and the task
    # would reach `pec verify` with nothing to run.
    injected = module.apply_synthesized_validations(
        blueprint, report.get("synthesized_validations") or {}, validate=False
    )
    if injected:
        report["injected_validations"] = injected
        log(f"validations inferred and written into {len(injected)} task card(s)")
    receipt = module.launchability_report_path(blueprint)
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    log(module.format_report(report))
    if not report["launchable"]:
        detail = "; ".join(
            f"{item['task_id']}: {item['code']} — {item['remedy']}" for item in report["blockers"]
        )
        raise CampaignError(
            f"{campaign_id} is not launchable: {len(report['blockers'])} blocker(s) would make "
            f"execution impossible after bootstrap. {detail}. "
            f"Full report: {receipt}"
        )
    return report


def measure_admission_evidence(target_path: Path) -> dict[str, Any]:
    """Measure the mechanical facts admission needs instead of asking for them.

    Repository SHA, branch, and cleanliness are machine-measurable. Requiring an
    operator to type them is how the evidence ended up missing until after
    bootstrap had already frozen the blueprint and forbidden collecting it.
    """
    measured: dict[str, Any] = {"local_path": str(target_path)}
    if not is_git_repo(target_path):
        measured["available"] = False
        return measured
    for key, args in (
        ("revision", ("rev-parse", "HEAD")),
        ("branch", ("rev-parse", "--abbrev-ref", "HEAD")),
        ("tree", ("rev-parse", "HEAD^{tree}")),
    ):
        result = run_cmd(
            ["git", "-C", str(target_path), *args], timeout=GIT_TIMEOUT_S, env=git_env()
        )
        measured[key] = result.stdout.strip() if result.returncode == 0 else ""
    dirty = run_cmd(
        ["git", "-C", str(target_path), "status", "--porcelain"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    measured["clean"] = dirty.returncode == 0 and not dirty.stdout.strip()
    measured["available"] = bool(measured.get("revision"))
    return measured


def stale_unittest_should_yield_to_pytest(existing: str, inferred: str) -> bool:
    """Diagnostic compatibility predicate; never authorizes runtime Blueprint mutation."""
    return "-m unittest" in existing and "-m pytest" in inferred


def adoptable_inferred_command(command: str) -> bool:
    """Diagnostic classifier retained for compatibility tests, not execution adoption."""
    text = str(command).strip()
    return (
        "-m unittest" in text
        or "-m pytest" in text
        or text.startswith("bash -n ")
        or text.startswith("test -s ")
        or text.startswith("ls -1 ")
    )


def fill_inferred_validation(
    contract_path: Path, contract: dict[str, Any], worktree: Path
) -> dict[str, Any]:
    """Normal execution is assertion-only after Blueprint acceptance.

    Missing execution completeness is a structured pre-dispatch blocker. It is
    never repaired by editing TASK_CARDS.yaml, relocking, or rematerializing a
    rendered contract after the Blueprint has become authority.
    """
    del contract_path, worktree
    requested = {str(item) for item in (contract.get("requested_actions") or [])}
    mutating = bool(requested & {"local_write", "commit", "destructive_change"})
    mechanisms = [
        item for item in (contract.get("verification_mechanisms") or []) if isinstance(item, dict)
    ]
    terminal = any(
        str(item.get("method") or "") in {"command", "command_and_inspection", "external_adapter"}
        for item in mechanisms
    )
    if mutating and not terminal:
        task_id = str(contract.get("task_id") or "UNKNOWN")
        raise CampaignError(
            f"{task_id}: missing terminal verification mechanism before provider launch; "
            "repair the pre-seal Blueprint instead of mutating sealed authority",
            error_code="MISSING_TERMINAL_VERIFIER",
        )
    return contract


def _peer_identity() -> tuple[str, str, str | None]:
    """Resolve the live agent/surface identity without inventing a provider."""
    agent_ref = os.environ.get("L9_PE_AGENT_REF", "").strip()
    surface = os.environ.get("L9_PE_SURFACE", "").strip()
    provider_ref = os.environ.get("L9_PE_PROVIDER_REF", "").strip() or None
    if agent_ref and surface:
        return agent_ref, surface, provider_ref
    governance_surface = os.environ.get("L9_GOVERNANCE_SURFACE", "").strip().lower()
    # Surfaces here must exist in the topology SSOT
    # (environment/agents/PEER_RUNTIME_BINDINGS.yaml); a default that names a
    # surface the SSOT does not declare can never resolve a provider.
    # Claude Code is ONE peer (ActorIdentity claude-code) with several
    # execution surfaces; the surface is derived by the one resolver
    # (ops/memory/agent_identity.py) from the remaining host markers. An
    # entrypoint that does not select an assigned surface has no surface and
    # fails below rather than being guessed (only cli and web exist).
    identity = _agent_identity_module()
    claude_actor = identity.CLAUDE_ACTOR
    claude_env = {k: v for k, v in os.environ.items() if k != "CURSOR_AGENT"}
    claude_surface = identity.resolve_surface_id({**claude_env, "CLAUDECODE": "1"})
    claude_here = (claude_actor, claude_surface) if claude_surface else None
    if str(GOV_ROOT) not in sys.path:
        sys.path.append(str(GOV_ROOT))
    from ops.autonomy.surface_detect import detect_surface  # noqa: PLC0415

    coarse = detect_surface(os.environ)
    aliases = {
        "claude-cli": (claude_actor, identity.CLAUDE_CLI_SURFACE),
        "claude-mobile": (claude_actor, identity.CLAUDE_WEB_SURFACE),
        "claude-web": (claude_actor, identity.CLAUDE_WEB_SURFACE),
        "cursor": ("cursor", "cursor-ide"),
        "cursor-ide": ("cursor", "cursor-ide"),
        "codex": ("codex", "codex-cloud"),
        "gemini": ("gemini", "gemini-cli"),
        "manus": ("manus", "manus-cloud"),
    }
    if claude_here is not None:
        aliases["claude-code"] = claude_here
    binding = aliases.get(governance_surface)
    if binding is None and coarse == "cursor":
        binding = aliases["cursor"]
        if provider_ref is None:
            provider_ref = "cursor-foreground"
    if binding is None:
        raise CampaignError(
            "Peer Execution requires a canonical runtime binding. Set L9_PE_AGENT_REF and "
            "L9_PE_SURFACE, or run from a recognized L9_GOVERNANCE_SURFACE."
        )
    return binding[0], binding[1], provider_ref


def _agent_identity_module():
    """ops/memory/agent_identity.py by FILE LOCATION (the one identity resolver)."""
    path = GOV_ROOT / "ops" / "memory" / "agent_identity.py"
    module_name = "l9_agent_identity"
    cached = sys.modules.get(module_name)
    if cached is not None and Path(getattr(cached, "__file__", "")).resolve() == path.resolve():
        return cached
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise CampaignError(f"cannot load agent identity resolver {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _peer_imports():
    """Bind the canonical Peer Execution scheduler types.

    The provider lifecycle itself is not restated here: `run_peer_task_pipeline`
    already owns binding -> probe -> prepare/dispatch/collect, and this runner
    reuses those helpers rather than growing a second copy of them.
    """
    # APPEND, never insert(0) -- see peer_execution.imports.pe_script:
    # `scripts` is a top-level name shared with the repository root.
    if str(PE_ROOT) not in sys.path:
        sys.path.append(str(PE_ROOT))
    from peer_execution.autonomy.models import (  # noqa: PLC0415
        ActionRuntime,
        ActionSpec,
        ActionStatus,
        CampaignState,
        ConcurrencyBudget,
        ResourceLock,
    )
    from peer_execution.autonomy.scheduler import plan_ready_set  # noqa: PLC0415

    return {
        "ActionRuntime": ActionRuntime,
        "ActionSpec": ActionSpec,
        "ActionStatus": ActionStatus,
        "CampaignState": CampaignState,
        "ConcurrencyBudget": ConcurrencyBudget,
        "ResourceLock": ResourceLock,
        "plan_ready_set": plan_ready_set,
    }


def _peer_pipeline() -> Any:
    """The canonical Peer Execution front door (`peer_execution.front_door`)."""
    if str(PE_ROOT) not in sys.path:
        sys.path.append(str(PE_ROOT))
    from peer_execution import front_door  # noqa: PLC0415

    return front_door


ENFORCED_CONCURRENCY_LIMITS = frozenset(
    {
        # ConcurrencyBudget lanes (plan_ready_set):
        "max_active_dispatches",
        "max_mutating_dispatches",
        # target-lineage write locks admit exactly one mutating holder:
        "max_mutating_dispatches_per_target_lineage",
    }
)


def _scope_disjoint() -> Any:
    """`peer_execution.autonomy.scope_disjoint`: policy check and disjointness proof."""
    if str(PE_ROOT) not in sys.path:
        sys.path.append(str(PE_ROOT))
    from peer_execution.autonomy import scope_disjoint  # noqa: PLC0415

    return scope_disjoint


def _concurrency_policy() -> dict[str, Any]:
    policy = load_yaml(PE_ROOT / "registry/EXECUTION_CONCURRENCY_POLICY.yaml")
    return dict(policy or {})


def scope_disjoint_lineage_limit(policy: dict[str, Any] | None = None) -> int:
    """Mutating tasks one lineage may admit per batch; 1 unless the opt-in is on.

    The policy block is judged by the same function `validate_autonomy.py`
    applies, and any finding refuses the campaign rather than being ignored.
    """
    policy = _concurrency_policy() if policy is None else policy
    module = _scope_disjoint()
    failures = module.scope_disjoint_policy_failures(policy)
    if failures:
        raise CampaignError(
            "EXECUTION_CONCURRENCY_POLICY scope_disjoint_mutation refused: " + "; ".join(failures)
        )
    return int(module.scope_disjoint_limit(policy))


def _peer_concurrency_budget():
    modules = _peer_imports()
    policy = _concurrency_policy()
    scope_disjoint_lineage_limit(policy)
    limits = dict((policy or {}).get("limits") or {})
    # Silent no-op policy fields are forbidden: every declared limit must be
    # runtime-enforced or the policy is rejected as unsupported.
    unsupported = sorted(set(limits) - ENFORCED_CONCURRENCY_LIMITS)
    if unsupported:
        raise CampaignError(
            "EXECUTION_CONCURRENCY_POLICY declares limits nothing enforces: "
            + ", ".join(unsupported)
        )
    lineage_limit = limits.get("max_mutating_dispatches_per_target_lineage")
    if lineage_limit is not None and int(lineage_limit) != 1:
        raise CampaignError(
            "max_mutating_dispatches_per_target_lineage is enforced by exclusive "
            f"target-lineage write locks; only 1 is enforceable, got {lineage_limit}"
        )
    # Program Execution's lanes are drawn from the autonomy profile of the
    # surface it runs on. Its own policy may narrow them and may not exceed them.
    authority = _campaign_authority_module()
    try:
        total_lanes, mutation_lanes = authority.narrowed_lanes(
            authority.lane_ceiling(GOV_ROOT),
            total_lanes=int(limits.get("max_active_dispatches") or 1),
            mutation_lanes=int(limits.get("max_mutating_dispatches") or 1),
        )
    except authority.CampaignAuthorityError as exc:
        raise CampaignError(str(exc), error_code=exc.code) from exc
    return modules["ConcurrencyBudget"](
        total_lanes=total_lanes,
        mutation_lanes=mutation_lanes,
    )


#: Ceiling actions whose grant makes a locked task a writer of its scope.
_MUTATING_CEILING_ACTIONS = ("local_write", "commit", "destructive_change")


def task_is_mutating(task: dict[str, Any]) -> bool:
    """Does this locked task mutate the target, by its own locked definition?

    The scheduler used to mark every task ``mutation=True`` and write-lock its
    resources (audit Y5), so inspection tasks — `read_only` execution kind, or a
    ceiling that grants no write — consumed mutation lanes and serialized
    behind each other for no reason. The locked task carries the answer: the
    Blueprint's `execution_kind` and `authorization_ceiling` are what the
    Controller renders the Source Contract's `requested_actions` from, so the
    same fields decide here. A task the lock cannot describe is treated as
    mutating: over-serializing is safe, under-locking is not.
    """
    kind = str(task.get("execution_kind") or "").strip()
    ceiling = task.get("authorization_ceiling")
    if kind == "read_only":
        return False
    if isinstance(ceiling, dict) and ceiling:
        return any(bool(ceiling.get(action)) for action in _MUTATING_CEILING_ACTIONS)
    return True


def _task_target_lineage(task: dict[str, Any]) -> tuple[str, ...]:
    candidates = task.get("target_ids") or task.get("target_id") or task.get("target") or ()
    if isinstance(candidates, str):
        values = [candidates]
    elif isinstance(candidates, (list, tuple)):
        values = [str(item) for item in candidates if item]
    else:
        values = []
    return tuple(values or ["TARGET-001"])


def task_write_scope(task: dict[str, Any]) -> list[str]:
    """The writable scope a locked task declared: its outputs plus its paths.

    The same rule as `compile_campaign_source._declared_writable_locations`,
    which is what the Source Contract's writable paths are rendered from.
    """
    source = task.get("source") or {}
    found: list[str] = []
    for output in source.get("outputs") or []:
        if isinstance(output, dict):
            text = str(output.get("location") or "").strip()
            if text and not text.startswith("receipts/") and text not in found:
                found.append(text)
    for path in source.get("paths") or []:
        text = str(path or "").strip()
        if text and not text.startswith("receipts/") and text not in found:
            found.append(text)
    return found or task_output_locations(task)


@dataclass
class PeerBatchPlan:
    """The next batch, and the scope-disjoint groups it admits (opt-in only).

    `groups` maps a target lineage to the mutating tasks sharing it in this
    batch and the recorded proof that let them; empty under the default.
    """

    selected: list[str]
    groups: dict[str, dict[str, Any]] = field(default_factory=dict)


def _peer_batch_state(
    campaign_id: str,
    tasks: list[dict[str, Any]],
    task_states: dict[str, str],
    *,
    proven: dict[str, str] | None = None,
    scope_mode: bool = False,
) -> Any:
    modules = _peer_imports()
    proven = proven or {}
    specs: dict[str, Any] = {}
    runtime: dict[str, Any] = {}
    for index, task in enumerate(tasks):
        task_id = str(task["id"])
        mutating = task_is_mutating(task)
        # A writer takes the exclusive target-lineage lock and write-locks its
        # declared outputs. A reader declares the same keys in read mode: it
        # still cannot run while a writer holds them (it would observe a tree
        # mid-mutation), but readers never exclude each other and never
        # consume a mutation lane.
        mode = "write" if mutating else "read"
        if mutating and task_id in proven:
            # Scope-disjoint opt-in, with a recorded proof for this batch: the
            # lineage is shared, and each declared scope entry is write-locked
            # glob-aware, so a writer whose scope overlaps still waits.
            target = proven[task_id]
            resources = [modules["ResourceLock"](key=f"target-lineage:{target}", mode="read")]
            resources.extend(
                modules["ResourceLock"](key=_scope_lock_key(target, pattern), mode="write")
                for pattern in task_write_scope(task)
            )
        else:
            resources = [
                modules["ResourceLock"](key=f"target-lineage:{target}", mode=mode)
                for target in _task_target_lineage(task)
            ]
            resources.extend(
                modules["ResourceLock"](key=f"path:{path}", mode=mode)
                for path in task_output_locations(task)
            )
            if scope_mode and not mutating:
                # Under the opt-in a proven writer holds the lineage in read
                # mode, so a reader also reads the whole scope: it still waits
                # for every writer on its lineage, and readers still share.
                resources.extend(
                    modules["ResourceLock"](key=_scope_lock_key(target, "**"), mode="read")
                    for target in _task_target_lineage(task)
                )
        specs[task_id] = modules["ActionSpec"](
            action_id=task_id,
            objective=str(task.get("title") or task.get("objective") or task_id),
            depends_on=tuple(
                str(item) for item in (task.get("dependencies") or task.get("depends_on") or [])
            ),
            resources=tuple(resources),
            mutation=mutating,
            preconditions_satisfied=task_states.get(task_id) not in {"STALE", "CANCELLED"},
            priority=max(0, len(tasks) - index),
        )
        status = task_states.get(task_id)
        runtime[task_id] = modules["ActionRuntime"](
            status=(
                modules["ActionStatus"].COMPLETED
                if status == "COMPLETED"
                else modules["ActionStatus"].PENDING
            )
        )
    return modules["CampaignState"](
        campaign_id=campaign_id,
        objective=f"Execute {campaign_id} through Peer Execution Core",
        action_specs=specs,
        action_runtime=runtime,
    )


def _scope_lock_key(target: str, pattern: str) -> str:
    if str(PE_ROOT) not in sys.path:
        sys.path.append(str(PE_ROOT))
    from peer_execution.autonomy.resource_locks import scope_key  # noqa: PLC0415

    return scope_key(target, pattern)


def _lineage_base_sha(repo: Path | None, campaign_id: str) -> str | None:
    """The batch base: the head every task of this batch forks from.

    Batch tasks fork from the campaign integration branch, so that branch's
    head is the tree their scopes are proven against. No branch, no base: the
    caller falls back to the exclusive lineage lock.
    """
    if repo is None:
        return None
    result = run_cmd(
        ["git", "-C", str(repo), "rev-parse", "--verify", f"refs/heads/campaign/{campaign_id}"],
        timeout=GIT_TIMEOUT_S,
    )
    sha = (result.stdout or "").strip()
    return sha if result.returncode == 0 and sha else None


def _scope_proof_dir(workspace: Path) -> Path:
    return workspace / "receipts" / "scope-disjointness"


def _record_scope_proof(
    workspace: Path, target: str, group: list[str], proof: dict[str, Any]
) -> dict[str, Any]:
    """Write the proof to the program receipts and a citation per dispatched task."""
    body = json.dumps(proof, sort_keys=True).encode("utf-8")
    digest = "sha256:" + hashlib.sha256(body).hexdigest()
    root = _scope_proof_dir(workspace)
    path = root / f"{target}-{str(proof.get('base_sha') or 'nobase')[:12]}-{digest[7:19]}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    citation = {
        "schema": "l9.campaign-scope-disjointness.citation.v1",
        "target": target,
        "tasks": list(group),
        "base_sha": proof.get("base_sha"),
        "proof": str(path.relative_to(workspace)),
        "proof_digest": digest,
    }
    for task_id in group:
        cited = root / "dispatch" / f"{task_id}.json"
        cited.parent.mkdir(parents=True, exist_ok=True)
        cited.write_text(json.dumps(citation, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return citation


def _sequence_allocator() -> Any:
    """`peer_execution.autonomy.sequence_allocator` (G6b)."""
    if str(PE_ROOT) not in sys.path:
        sys.path.append(str(PE_ROOT))
    from peer_execution.autonomy import sequence_allocator  # noqa: PLC0415

    return sequence_allocator


def _tree_sequence_numbers(sequences: Any, repo: Path | None, base: str | None) -> set[int]:
    if repo is None or not base:
        return set()
    try:
        return set(sequences.tree_numbers(repo, base, "adr"))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return set()


def _held_sequence_numbers(sequences: Any, workspace: Path, target: str) -> dict[int, str]:
    """number -> task already holding it on this lineage."""
    ledger_path = workspace / sequences.LEDGER_RELATIVE
    if not ledger_path.is_file():
        return {}
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    holders = ((ledger.get("lineages") or {}).get(target) or {}).get("adr") or {}
    return {int(number): str(task_id) for task_id, number in holders.items()}


def _allocate_sequence_numbers(
    workspace: Path,
    target: str,
    group: list[str],
    by_id: dict[str, dict[str, Any]],
    repo: Path | None,
    base: str | None,
) -> dict[str, list[int]]:
    """Reserve or allocate ADR numbers for a shared batch, and cite them per task.

    A literal new number in a task's scope is reserved for it (a number another
    task holds is refused). A task whose scope can create an ADR but names no
    number is allocated the next free one. Each task's numbers are written to
    `receipts/sequence-allocations/dispatch/<task>.json`.
    """
    sequences = _sequence_allocator()
    existing = _tree_sequence_numbers(sequences, repo, base)
    patterns_overlap = _scope_disjoint().patterns_overlap
    allocations: dict[str, list[int]] = {}
    for task_id in group:
        scope = task_write_scope(by_id[task_id])
        numbers = sorted(sequences.scope_numbers("adr", scope) - existing)
        try:
            for number in numbers:
                sequences.reserve(
                    workspace, lineage=target, sequence="adr", task_id=task_id, number=number
                )
        except sequences.SequenceCollision as exc:
            raise CampaignError(str(exc), error_code="SEQUENCE_NUMBER_COLLISION") from exc
        if not numbers and sequences.scope_touches("adr", scope, patterns_overlap):
            numbers = [
                sequences.allocate(
                    workspace, lineage=target, sequence="adr", task_id=task_id, existing=existing
                )["number"]
            ]
        if not numbers:
            continue
        allocations[task_id] = numbers
        citation = workspace / "receipts" / "sequence-allocations" / "dispatch" / f"{task_id}.json"
        citation.parent.mkdir(parents=True, exist_ok=True)
        citation.write_text(
            json.dumps(
                {
                    "schema": "l9.campaign-sequence-allocation.citation.v1",
                    "target": target,
                    "task_id": task_id,
                    "sequence": "adr",
                    "numbers": numbers,
                    "base_sha": base,
                    "ledger": str(sequences.LEDGER_RELATIVE),
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
    return allocations


def plan_peer_task_batch(
    campaign_id: str,
    tasks: list[dict[str, Any]],
    task_states: dict[str, str],
    *,
    workspace: Path | None = None,
) -> PeerBatchPlan:
    """Choose the next non-conflicting ready set with the canonical scheduler.

    Default (scope_disjoint_mutation off): exactly today's plan, one mutating
    task per target lineage. Opt-in: on each lineage, up to N ready mutating
    tasks whose write scopes a recorded proof shows disjoint at the batch base
    share the lineage; every task the proof does not cover keeps the
    exclusive lineage lock.
    """
    modules = _peer_imports()
    limit = scope_disjoint_lineage_limit()
    budget = _peer_concurrency_budget()
    scope_mode = limit > 1
    state = _peer_batch_state(campaign_id, tasks, task_states, scope_mode=scope_mode)
    plan = modules["plan_ready_set"](state, budget)
    if not scope_mode or workspace is None:
        return PeerBatchPlan(selected=list(plan.selected))
    by_id = {str(task["id"]): task for task in tasks}
    candidates: dict[str, list[str]] = {}
    for task_id in plan.ready:
        task = by_id[str(task_id)]
        targets = _task_target_lineage(task)
        # A task that declares no validation command gives fan-in nothing to
        # re-run on the combined head, so it never shares a lineage: it keeps
        # the exclusive lock (audit P1-D).
        if (
            task_is_mutating(task)
            and len(targets) == 1
            and any(
                str(command).strip() for command in task.get("required_validation_commands") or []
            )
        ):
            candidates.setdefault(targets[0], []).append(str(task_id))
    module = _scope_disjoint()
    sequences = _sequence_allocator()
    groups: dict[str, tuple[list[str], dict[str, Any]]] = {}
    bases: dict[str, tuple[Path | None, str | None]] = {}
    for target, ready in sorted(candidates.items()):
        if len(ready) < 2:
            continue
        repo = _task_repository_path(workspace, ready[0])
        base = _lineage_base_sha(repo, campaign_id)
        bases[target] = (repo, base)
        existing = _tree_sequence_numbers(sequences, repo, base)
        held = _held_sequence_numbers(sequences, workspace, target)
        group: list[str] = []
        claimed: set[int] = set()
        proof: dict[str, Any] | None = None
        for task_id in ready:
            if len(group) >= limit:
                break
            # G6b: a task that names a new ADR number another task already
            # holds (in this group or on this lineage) never runs beside it.
            numbers = sequences.scope_numbers("adr", task_write_scope(by_id[task_id])) - existing
            if numbers & claimed or any(held.get(number, task_id) != task_id for number in numbers):
                continue
            trial = group + [task_id]
            attempt = module.prove_scope_disjointness(
                repo, base, {item: task_write_scope(by_id[item]) for item in trial}
            )
            if attempt["disjoint"]:
                group, proof = trial, attempt
                claimed |= numbers
        if len(group) >= 2 and proof is not None:
            groups[target] = (group, proof)
    if not groups:
        return PeerBatchPlan(selected=list(plan.selected))
    proven = {task_id: target for target, (group, _) in groups.items() for task_id in group}
    state = _peer_batch_state(campaign_id, tasks, task_states, proven=proven, scope_mode=True)
    selected = list(modules["plan_ready_set"](state, budget).selected)
    recorded: dict[str, dict[str, Any]] = {}
    for target, (group, proof) in groups.items():
        sharing = [task_id for task_id in group if task_id in selected]
        if len(sharing) >= 2:
            repo, base = bases[target]
            recorded[target] = {
                "tasks": sharing,
                "citation": _record_scope_proof(workspace, target, sharing, proof),
                "sequence_allocations": _allocate_sequence_numbers(
                    workspace, target, sharing, by_id, repo, base
                ),
            }
    return PeerBatchPlan(selected=selected, groups=recorded)


def _plan_peer_task_batch(
    campaign_id: str,
    tasks: list[dict[str, Any]],
    task_states: dict[str, str],
) -> list[str]:
    """Use the canonical scheduler to choose the next non-conflicting ready set."""
    return plan_peer_task_batch(campaign_id, tasks, task_states).selected


def _task_autonomy_authority(
    workspace: Path,
    contract: dict[str, Any],
) -> dict[str, Any] | None:
    """This task/attempt's root authority, read from its own grant receipt.

    The task/attempt-scoped grant receipt is the authority evidence of record
    (`integrations/autonomy-control-plane/README.md`). Reading the sidecar back
    from it — rather than from a second in-memory copy — means a dispatch can
    only ever carry authority that the grant actually recorded for this exact
    task and attempt.
    """
    task_id = str(contract.get("task_id") or contract.get("id") or "")
    if not task_id:
        return None
    _generation, receipt = _grant_module().latest_grant_receipt(workspace, task_id)
    if not receipt:
        return None
    authority = receipt.get("autonomy_authority")
    return dict(authority) if isinstance(authority, dict) else None


def _cited_sequence_reservation(workspace: Path, task_id: str) -> dict[str, tuple[int, ...]]:
    """The sequence numbers P1-D reserved for this task, from its dispatch citation.

    No citation means no reservation. A citation that is unreadable, names another
    task, or carries malformed numbers fails closed: the worker would otherwise pick
    its own number and fan-in would refuse the batch after the fact.
    """
    unsafe = any(char in task_id for char in ("/", "\\", "\x00")) or task_id in {".", ".."}
    if not task_id or unsafe:
        return {}
    citation = workspace / "receipts" / "sequence-allocations" / "dispatch" / f"{task_id}.json"
    if not citation.is_file():
        return {}
    try:
        value = json.loads(citation.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CampaignError(
            f"{task_id}: sequence-allocation citation {citation} is unreadable: {exc}",
            error_code="SEQUENCE_RESERVATION_INVALID",
        ) from exc
    if not isinstance(value, dict) or value.get("task_id") != task_id:
        raise CampaignError(
            f"{task_id}: sequence-allocation citation {citation} does not name this task",
            error_code="SEQUENCE_RESERVATION_INVALID",
        )
    sequence = value.get("sequence")
    numbers = value.get("numbers")
    valid = (
        isinstance(sequence, str)
        and bool(sequence.strip())
        and isinstance(numbers, list)
        and all(isinstance(n, int) and not isinstance(n, bool) and n >= 1 for n in numbers)
    )
    if not valid:
        raise CampaignError(
            f"{task_id}: sequence-allocation citation {citation} carries a malformed "
            "sequence or numbers",
            error_code="SEQUENCE_RESERVATION_INVALID",
        )
    return {sequence: tuple(sorted(set(numbers)))} if numbers else {}


def _run_peer_execution(
    workspace: Path,
    contract: dict[str, Any],
    autonomy_authority: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute one rendered contract through the public Peer Execution front door.

    The runner supplies the campaign's identity, workspace and this task's root
    authority; `peer_execution.front_door.execute` owns binding resolution,
    probe, dispatch, retry/failover classification and normalization
    (PEC-P3-001). The result is a provider claim, never a Controller verdict.
    """
    front_door = _peer_pipeline()
    if autonomy_authority is None:
        autonomy_authority = _task_autonomy_authority(workspace, contract)
    # The binding is verified on every dispatch (fail closed), but its views
    # reach the worker only when the task contract asks for them: a worker's
    # context is the contract, and governance semantics it does not need cost
    # it turns and tokens.
    projection = bound_projection_context(workspace)
    if contract.get("projection_context") is not True:
        projection = None
    agent_ref, surface, provider_override = _peer_identity()
    task_id = contract.get("task_id")
    # The worker never outlives its task lease (P-LEASE): cap its window, or fail
    # closed here -- before dispatch -- when the lease is too close to expiry.
    cap_dispatch_to_lease(workspace, str(task_id or ""), autonomy_authority)
    attempt = _live_controller_attempt(workspace, str(task_id or ""))
    request = front_door.PeerExecutionRequest(
        workspace=workspace,
        contract=contract,
        agent_ref=agent_ref,
        surface=surface,
        provider_ref=provider_override,
        autonomy_authority=autonomy_authority,
        attempt_id=(attempt or {}).get("attempt_id"),
        lease_id=(attempt or {}).get("lease_id"),
        projection=projection,
        reserved_sequence_numbers=_cited_sequence_reservation(workspace, str(task_id or "")),
    )
    try:
        outcome = front_door.execute(request)
    except front_door.RetryReceiptUnrecorded as exc:
        # The provider may have run; what is missing is the durable record of
        # the tries. That is a fail-closed stop, never a claim to reconcile.
        raise CampaignError(
            f"{task_id}: Peer Execution could not record its retry receipt "
            f"({exc.target}); the attempt is not admissible without it. {exc.cause}",
            error_code="RETRY_RECEIPT_UNRECORDED",
        ) from exc
    except ValueError as exc:
        raise CampaignError(
            f"Peer provider resolution failed for {agent_ref}/{surface}: {exc}. "
            "Set L9_PE_PROVIDER_REF to the intended provider_ref from "
            "environment/agents/PEER_RUNTIME_BINDINGS.yaml."
        ) from exc
    if (
        outcome.get("status") != "PASS"
        and outcome.get("failure_class") == front_door.SAFE_BEFORE_DISPATCH
        and not outcome.get("dispatch_id")
    ):
        raise CampaignError(
            f"Peer Execution capability probe blocked {task_id}: "
            f"{outcome.get('reason') or 'UNKNOWN'}"
        )
    # A non-PASS provider outcome is preserved, not thrown away: the terminal
    # failure result is evidence the batch reconciler must keep so the failed
    # child can be published durably after canonical failure is recorded.
    return {
        "status": str(outcome.get("status") or "UNKNOWN"),
        "reason": str(outcome.get("reason") or ""),
        "receipt": dict(outcome.get("receipt") or {}),
        "dispatch_id": str(outcome.get("dispatch_id") or ""),
        "provider_ref": outcome.get("provider_ref"),
        "execution_profile_ref": outcome.get("execution_profile_ref"),
        "agent_ref": agent_ref,
        "surface": surface,
        "failure_class": outcome.get("failure_class"),
        "failover_unsafe": bool(outcome.get("failover_unsafe")),
        "attempts": list(outcome.get("attempts") or []),
        "attempt_id": outcome.get("attempt_id"),
        "lease_id": outcome.get("lease_id"),
    }


def bound_projection_context(workspace: Path) -> dict[str, Any]:
    """The projection this campaign was bound to, re-verified for one window.

    The binding is recorded when the campaign is bootstrapped or resumed
    (`runtime/coding-projection-binding.json`). A campaign with no record was
    never bound and dispatches nothing; a view whose bytes no longer carry the
    bound digest is refused rather than handed to a worker.
    """
    path = workspace / "runtime" / "coding-projection-binding.json"
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CampaignError(
            f"no projection binding is recorded at {path}; a campaign that was not bound "
            "to its execution projection dispatches no worker",
            error_code="PROJECTION_BINDING_UNRECORDED",
        ) from exc
    verified = record.get("verified") if isinstance(record, dict) else None
    binding = (verified or [None])[-1] or (record or {}).get("bootstrap")
    if not isinstance(binding, dict):
        raise CampaignError(
            f"{path} carries no binding", error_code="PROJECTION_BINDING_UNRECORDED"
        )
    _peer_imports()
    from peer_execution.context import projection_context  # noqa: PLC0415

    try:
        return projection_context(binding, GOV_ROOT)
    except ValueError as exc:
        raise CampaignError(str(exc), error_code="PROJECTION_NOT_HANDED") from exc


def _live_controller_attempt(workspace: Path, task_id: str) -> dict[str, Any] | None:
    """The Controller's live execution attempt for this task, for identity binding."""
    if not task_id:
        return None
    try:
        for item in pec_status_tasks(workspace):
            if str(item.get("id")) == task_id:
                attempt = item.get("execution_attempt")
                return dict(attempt) if isinstance(attempt, dict) else None
    except CampaignError:
        return None
    return None


def _grant_module() -> Any:
    """The root-autonomy grant integration (single authorization owner)."""
    return _load_script(
        "pe_root_autonomy_grant",
        PE_ROOT / "integrations/autonomy-control-plane/grant.py",
    )


def _persisted_task_grant(workspace: Path, contract: dict[str, Any]) -> dict[str, Any] | None:
    """The grant receipt PE recorded for this task/attempt, if one exists.

    A resumed SUBMITTED/VERIFYING task is finished by verification alone, but
    the subordinate lease its window ran under is still live until something
    terminalizes it. Reading the receipt back is what lets the resume retire
    that lease instead of leaving it ACTIVE for its whole TTL.
    """
    task_id = str(contract.get("task_id") or contract.get("id") or "")
    if not task_id:
        return None
    _generation, receipt = _grant_module().latest_grant_receipt(workspace, task_id)
    return receipt if isinstance(receipt, dict) and receipt.get("lease_id") else None


def _retire_resumed_grant(unit: dict[str, Any], verification: dict[str, Any]) -> None:
    """Close the root lease of a resumed attempt once the Controller has ruled.

    Verification is the Controller's; what this closes is only the child
    authority. A verified attempt releases its lease, a rejected one revokes
    it, and neither outcome is allowed to mask the verdict itself.
    """
    grant = unit.get("grant")
    if not grant:
        return
    grants = _grant_module()
    verdict = str(verification.get("verdict") or "UNKNOWN")
    try:
        if verdict == "PASSED_LOCAL":
            grants.release_task_grant(grant, reason="RESUMED_ATTEMPT_VERIFIED")
        else:
            grants.revoke_task_grant(grant, reason=f"resumed attempt verdict {verdict}"[:500])
    except Exception as exc:  # noqa: BLE001 — never mask the Controller verdict
        log(f"root lease retirement for resumed {unit.get('task_id')} failed: {exc}")


def _grant_root_authority(
    workspace: Path,
    task_id: str,
    contract: dict[str, Any],
    *,
    trace: pe_trace.ExecutionTrace | None,
) -> dict[str, Any]:
    """Obtain the root-Autonomy mutation grant before any provider dispatch.

    Peer-scheduler readiness is never mutation authority: the only thing that
    authorizes a provider window to write is this grant. A grant failure is
    recorded through the canonical Controller failure path so the Controller
    writer lease is never orphaned. A halted campaign stops the runner instead:
    its tasks are not failed.
    """
    grants = _grant_module()
    # The root plane numbers grant generations itself: a lost window's live
    # grant is resumed, a terminal one is succeeded by the next generation.
    attempt_number = contract.get("attempt_number")
    # The root lease carries the full canonical peer identity, not just the
    # surface: the adapter session it is bound to must be the conformant
    # session for this peer/surface/provider/profile tuple.
    agent_ref, surface, provider_override = _peer_identity()
    try:
        binding = _peer_pipeline().resolve_peer_binding(
            GOV_ROOT, agent_ref, surface, provider_override
        )
    except ValueError as exc:
        raise CampaignError(
            f"{task_id}: canonical peer binding unresolved for {agent_ref}/{surface}: {exc}"
        ) from exc
    try:
        with traced(trace, "task_prepare", "root_autonomy_grant", task_id=task_id):
            grant = grants.grant_task_mutation(
                GOV_ROOT,
                workspace,
                contract,
                attempt_number=int(attempt_number) if attempt_number else None,
                adapter_id=binding.provider_ref,
                agent_ref=binding.agent_ref,
                surface=binding.surface,
                provider_ref=binding.provider_ref,
                execution_profile_ref=binding.execution_profile_ref,
            )
    except Exception as exc:
        if str(exc).startswith("PROGRAM_HALTED:"):
            # The halt is the campaign's, not this task's failure: its lease,
            # grant and attempt count stay as they are for `pec resume`.
            raise CampaignError(
                f"{task_id} gets no grant: {exc}", error_code="PROGRAM_HALTED"
            ) from exc
        reason = f"root autonomy grant refused: {type(exc).__name__}: {exc}"
        try:
            pec_cmd(workspace, "fail", task_id, "--reason", reason, "--actor", "make-campaign")
        except CampaignError as fail_exc:
            log(f"canonical failure record for {task_id} also failed: {fail_exc}")
        raise CampaignError(f"{task_id}: {reason}") from exc
    emit(
        trace,
        "TASK_AUTHORITY_GRANTED",
        "authority",
        "root_autonomy_grant",
        task_id=task_id,
        metadata={
            "campaign_id": grant.get("campaign_id"),
            "action_id": grant.get("action_id"),
            "lease_id": grant.get("lease_id"),
            "capability_id": grant.get("capability_id"),
            "agent_id": grant.get("agent_id"),
            "adapter_session_id": grant.get("adapter_session_id"),
            "program_lease_id": grant.get("program_lease_id"),
        },
    )
    return grant


def actual_changed_paths(worktree: Path) -> list[str]:
    """What the worktree itself shows as changed — never what a worker claimed.

    Mediation coverage has to be judged against real filesystem effects. A
    provider that writes directly and then reports an empty `changed_files`
    would otherwise mediate nothing and still be accepted.
    """
    status = run_cmd(
        ["git", "-C", str(worktree), "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if status.returncode != 0:
        raise CampaignError(
            f"cannot observe actual changed paths in {worktree}: {status.stderr.strip()[:400]}"
        )
    paths: set[str] = set()
    parts = status.stdout.split("\0")
    index = 0
    while index < len(parts):
        entry = parts[index]
        if not entry:
            index += 1
            continue
        code = entry[:2]
        path = entry[3:]
        if code[0] in {"R", "C"} and index + 1 < len(parts):
            index += 1
            path = parts[index]
        if path:
            paths.add(path.replace("\\", "/"))
        index += 1
    return sorted(paths)


def _path_fingerprint(worktree: Path, relative: str) -> str:
    """Enough of a path's state to tell "changed again" from "unchanged"."""
    target = worktree / relative
    if target.is_symlink():
        return "link:" + os.readlink(target)
    if target.is_dir():
        return "dir"
    try:
        return "file:" + hashlib.sha256(target.read_bytes()).hexdigest()
    except OSError:
        return "absent"


def worktree_effect_baseline(worktree: Path) -> dict[str, str]:
    """Fingerprints of everything already changed before the provider window.

    Program Execution wires the task worktree itself (governance links, plan
    directories) before dispatch. Those are its own writes, not the provider's,
    and holding a provider to account for them would make mediation coverage
    unusable. Fingerprints rather than a path list, so a provider that rewrites
    one of those paths is still an effect that must be authorized.
    """
    return {path: _path_fingerprint(worktree, path) for path in actual_changed_paths(worktree)}


def provider_effected_paths(worktree: Path, baseline: Mapping[str, str] | None) -> list[str]:
    """Paths this provider window created or altered."""
    known = dict(baseline or {})
    return sorted(
        path
        for path in actual_changed_paths(worktree)
        if known.get(path) != _path_fingerprint(worktree, path)
    )


EFFECT_BASELINE_SCHEMA = "l9.program-execution.effect-baseline.v1"


def effect_baseline_path(workspace: Path, task_id: str) -> Path:
    """Where PE keeps the pre-dispatch effect baseline it took for one task."""
    return workspace / "runtime" / "peer-execution" / "effect-baselines" / f"{task_id}.json"


def persist_effect_baseline(
    workspace: Path,
    task_id: str,
    *,
    contract: Mapping[str, Any],
    worktree: Path,
    baseline: Mapping[str, str],
) -> Path:
    """Record the snapshot taken before this task's provider window opens.

    Mediation coverage is judged against a baseline that predates every
    provider effect. Taking that baseline from the live tree is right exactly
    once -- before the first window is dispatched. A resumed EXECUTING task
    already carries its interrupted window's writes, and a fresh snapshot
    there would fingerprint those writes INTO the baseline and exempt them
    from coverage, so an unmediated write could ride a resume into a recorded
    Program attempt. Persisting the original snapshot, bound to the exact
    rendered contract, base SHA and worktree, is what lets a resume be judged
    against the same starting point its window was.
    """
    payload = {
        "schema": EFFECT_BASELINE_SCHEMA,
        "task_id": task_id,
        "contract_digest": str(contract.get("contract_digest") or ""),
        "base_sha": str(contract.get("base_sha") or ""),
        "worktree": str(Path(worktree).resolve()),
        "recorded_at": utc_now(),
        "baseline": dict(baseline),
    }
    return _write_json_atomic(effect_baseline_path(workspace, task_id), payload)


def load_effect_baseline(
    workspace: Path,
    task_id: str,
    *,
    contract: Mapping[str, Any],
    worktree: Path,
) -> dict[str, str]:
    """The persisted pre-dispatch baseline of a resumed EXECUTING task, or fail closed.

    A task that is EXECUTING with no baseline PE itself recorded was started
    outside a dispatch PE witnessed. Its worktree effects cannot be attributed
    to any mediated window, and guessing a baseline from the current tree is
    the hole this function exists to close -- so the answer is a refusal, not
    a best effort.
    """
    path = effect_baseline_path(workspace, task_id)
    if not path.is_file():
        raise CampaignError(
            f"{task_id} is EXECUTING with no persisted pre-dispatch effect baseline at {path}; "
            "its worktree effects cannot be attributed to a mediated provider window, so "
            "Program Execution refuses to resume it. Reset the task (pec fresh-workspace, "
            "then claim and start) so a fresh window is dispatched under a fresh baseline.",
            error_code="EFFECT_BASELINE_MISSING",
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CampaignError(
            f"{task_id}: persisted effect baseline is unreadable: {path}: {exc}",
            error_code="EFFECT_BASELINE_MISSING",
        ) from exc
    if not isinstance(payload, dict):
        raise CampaignError(
            f"{task_id}: persisted effect baseline is not an object: {path}",
            error_code="EFFECT_BASELINE_MISMATCH",
        )
    expected = {
        "schema": EFFECT_BASELINE_SCHEMA,
        "task_id": task_id,
        "contract_digest": str(contract.get("contract_digest") or ""),
        "base_sha": str(contract.get("base_sha") or ""),
        "worktree": str(Path(worktree).resolve()),
    }
    for key, value in expected.items():
        recorded = str(payload.get(key) or "")
        if recorded != value:
            raise CampaignError(
                f"{task_id}: persisted effect baseline {key} {recorded!r} does not match the "
                f"resumed task {value!r}; refusing to attribute effects across a changed {key}",
                error_code="EFFECT_BASELINE_MISMATCH",
            )
    baseline = payload.get("baseline")
    if not isinstance(baseline, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in baseline.items()
    ):
        raise CampaignError(
            f"{task_id}: persisted effect baseline carries no path fingerprints: {path}",
            error_code="EFFECT_BASELINE_MISMATCH",
        )
    return dict(baseline)


def _controller_attributions(workspace: Path | None, task_id: str) -> dict[str, Any]:
    """The Controller's re-verified mediated-write receipts (lane P1-B), or none.

    `pec attributions` re-checks every receipt against the tree as it is now,
    and a git receipt against its source object. An unreadable answer counts
    as no attributions, so the gate falls back to the hook-only verdict and
    refuses more, never less.
    """
    if workspace is None:
        return {}
    try:
        payload = pec_cmd(workspace, "attributions", task_id)
    except CampaignError:
        return {}
    return payload if isinstance(payload.get("attributed"), list) else {}


def _shell_writers(grants: Any, grant: Mapping[str, Any]) -> list[str]:
    """Shell commands the hook recorded for this lease, when it records them."""
    commands: list[str] = []
    for row in grants.lease_decisions(grant, capability="test.run"):
        try:
            metadata = json.loads(row.get("metadata_json") or "{}")
        except (TypeError, ValueError):
            continue
        command = metadata.get("command") if isinstance(metadata, dict) else None
        if isinstance(command, str) and command.strip() and command not in commands:
            commands.append(command.strip())
    return commands


def _require_mediated_effects(
    unit: dict[str, Any],
    *,
    trace: pe_trace.ExecutionTrace | None,
    workspace: Path | None = None,
) -> list[str]:
    """Every actual change must carry a pre-effect root authorization.

    This is the campaign-side half of P0-AP-001. The hook authorizes each
    effect as it happens; this proves, before the Controller is asked to record
    anything, that no effect reached the filesystem around it. An unmediated
    write is not a Program attempt, so it never becomes one.

    Coverage is asked of `effect`-phase decisions only, and only under this
    task's own subordinate lease. Any earlier allowed decision -- above all the
    capability probe the grant itself takes on the task's first writable path
    -- proves the lease *holds* the capability. It says nothing about whether
    the write that actually happened went through the hook, which is the only
    question here.
    """
    grants = _grant_module()
    task_id = str(unit["task_id"])
    grant = unit.get("grant")
    changed = provider_effected_paths(
        Path(str(unit["worktree"])), unit.get("pre_dispatch_baseline")
    )
    if not grant:
        if changed:
            raise CampaignError(
                f"{task_id}: {len(changed)} worktree change(s) with no root autonomy grant"
            )
        return changed
    mediated = grants.authorized_resources(
        grant,
        phase=grants.AUTHORIZATION_PHASE_EFFECT,
    )
    attributions = _controller_attributions(workspace, task_id)
    # A generator output counts only when every script it depends on was
    # itself mediated: an unmediated script makes its outputs unmediated too.
    attributed = [
        item["path"]
        for item in attributions.get("attributed") or []
        if all(script in mediated for script in item.get("requires_mediation") or [])
    ]
    unmediated = grants.unmediated_changed_paths(
        grant,
        changed,
        phase=grants.AUTHORIZATION_PHASE_EFFECT,
        attributed=attributed,
    )
    emit(
        trace,
        "TASK_EFFECT_MEDIATION",
        "authority",
        "root_decision_coverage",
        task_id=task_id,
        metadata={
            "changed": len(changed),
            "unmediated": len(unmediated),
            "effect_authorized": len(mediated),
            "controller_attributed": len(attributed),
            "authorization_phase": grants.AUTHORIZATION_PHASE_EFFECT,
            "lease_id": grant.get("lease_id"),
        },
    )
    if unmediated:
        # E4: name the writing process wherever it is known -- a refused or
        # stale generator/write-from-git receipt names its own command, and a
        # shell decision that recorded its command names that.
        writers: dict[str, str] = {}
        for item in [*(attributions.get("refused") or []), *(attributions.get("stale") or [])]:
            if item.get("path") in unmediated and item.get("writer"):
                reason = f" ({item['reason']})" if item.get("reason") else ""
                writers.setdefault(str(item["path"]), f"{item['writer']}{reason}")
        shell = _shell_writers(grants, grant)
        named = {
            path: writers.get(path)
            or (f"a shell command, one of {shell}" if shell else "unknown writer")
            for path in unmediated[:50]
        }
        raise CampaignError(
            f"{task_id}: unmediated worktree writes with no root authorization: "
            f"{json.dumps(unmediated[:50], sort_keys=True)}; writers: "
            f"{json.dumps(named, sort_keys=True)}. Write files with the Write or Edit tool, or "
            "with the Controller's write-from-git or run-generator operation (the rendered "
            "contract's mediated_writes)."
        )
    return changed


def _terminalize_root_authority(
    unit: dict[str, Any],
    *,
    contract: dict[str, Any],
    changed: list[str],
    candidate_sha: str | None,
    status: str | None = None,
) -> str | None:
    """Hand the root executor lease its terminal result, or leave it revoked.

    Root autonomy does not get to say the Program task passed — the Controller
    does that next, independently. What this closes is the child authority: a
    completed executor action releases the lease and its resource claims, so a
    finished worker keeps no live mutation authority. A recon grant's action
    contract expects a ReconReport, so the subordinate's own outcome status
    travels with the result instead of a mutation payload.
    """
    grant = unit.get("grant")
    if not grant:
        return None
    grants = _grant_module()
    try:
        result = grants.submit_task_result(
            grant,
            changed_files=changed,
            candidate_sha=candidate_sha,
            contract_digest=str(contract.get("contract_digest") or ""),
            evidence={"attempt_receipt_path": str(contract.get("attempt_receipt_path") or "")},
            status=status,
        )
    except Exception as exc:  # noqa: BLE001 — a failed handoff must revoke, not linger
        grants.revoke_task_grant(
            grant, reason=f"root result handoff failed: {type(exc).__name__}: {exc}"[:500]
        )
        raise CampaignError(
            f"{unit['task_id']}: root autonomy refused the subordinate result: "
            f"{type(exc).__name__}: {exc}"
        ) from exc
    if not result.get("submitted"):
        return None
    return str(result["artifact_id"])


def _record_canonical_failure(
    workspace: Path,
    unit: dict[str, Any] | None,
    task_id: str,
    reason: str,
) -> None:
    """One canonical cleanup for a failed child: Controller FAILED + root revoke.

    Failure evidence (worktree, attempt receipts, grant receipts) is preserved;
    only live authority is retired so the failed child cannot keep mutating.
    """
    try:
        pec_cmd(workspace, "fail", task_id, "--reason", reason[:2000], "--actor", "make-campaign")
    except CampaignError as exc:
        log(f"canonical Controller failure record for {task_id} failed: {exc}")
    grant = (unit or {}).get("grant")
    if grant:
        try:
            _grant_module().revoke_task_grant(grant, reason=f"child failed: {reason[:500]}")
        except Exception as exc:  # noqa: BLE001 — revocation must not mask the root failure
            log(f"root autonomy revoke for {task_id} failed: {type(exc).__name__}: {exc}")


def _dispatch_peer_batch(
    workspace: Path,
    units: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """Run provider windows concurrently and harvest every child before returning.

    Returns ``(outcomes, failures)`` — one entry per dispatched task either
    way. Raising here would strand successful siblings mid-flight, so batch
    reconciliation (finish the passes, canonically fail the failures, then
    surface the campaign error) belongs to the caller.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed  # noqa: PLC0415

    if not units:
        return {}, {}
    outcomes: dict[str, dict[str, Any]] = {}
    failures: dict[str, str] = {}
    dispatchable: list[dict[str, Any]] = []
    for unit in units:
        if unit.get("grant"):
            dispatchable.append(unit)
        else:
            # Fail closed: peer-scheduler readiness without a root-Autonomy
            # grant is not mutation authority.
            failures[str(unit["task_id"])] = "no root autonomy grant; provider dispatch refused"
    if not dispatchable:
        return outcomes, failures
    # Load the pipeline module once on this thread: `_load_script` caches through
    # sys.modules, and a concurrent first import would execute it twice.
    _peer_pipeline()
    with ThreadPoolExecutor(max_workers=len(dispatchable), thread_name_prefix="pe-peer") as pool:
        futures = {
            pool.submit(_run_peer_execution, workspace, unit["contract"]): str(unit["task_id"])
            for unit in dispatchable
        }
        for future in as_completed(futures):
            task_id = futures[future]
            try:
                outcome = future.result()
                outcomes[task_id] = outcome
                if outcome.get("status") != "PASS":
                    failures[task_id] = f"provider status={outcome.get('status') or 'UNKNOWN'}" + (
                        f" ({outcome['reason']})" if outcome.get("reason") else ""
                    )
            except Exception as exc:  # harvest all child outcomes before failing the batch
                failures[task_id] = f"{type(exc).__name__}: {exc}"
    return outcomes, failures


PEER_RETRY_RECEIPT_SCHEMA = "l9.peer-execution.retry-receipt.v1"
PEER_KNOWN_TERMINAL = "KNOWN_TERMINAL"


def _terminal_peer_retry_receipt(workspace: Path, task_id: str) -> dict[str, Any] | None:
    """The newest Peer Execution retry receipt that classified this task KNOWN_TERMINAL.

    Receipts are written by the peer front door at
    ``runtime/peer-execution/retry-receipts/<task_id>-<attempt_id>.json`` and are
    read-only here. ``None`` when there is no receipt for the task, or when its
    latest receipt is any other failure class (SAFE_BEFORE_DISPATCH and
    AMBIGUOUS_SIDE_EFFECT are not evidence that the window is over).
    """
    root = workspace / "runtime" / "peer-execution" / "retry-receipts"
    if not root.is_dir():
        return None
    newest: tuple[float, dict[str, Any]] | None = None
    for path in root.glob(f"{task_id}-*.json"):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            mtime = path.stat().st_mtime
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(payload, dict):
            continue
        if str(payload.get("schema") or "") != PEER_RETRY_RECEIPT_SCHEMA:
            continue
        if str(payload.get("task_id") or "") != task_id:
            continue
        if newest is None or mtime > newest[0]:
            newest = (mtime, payload)
    if newest is None:
        return None
    receipt = newest[1]
    if str(receipt.get("failure_class") or "") != PEER_KNOWN_TERMINAL:
        return None
    return receipt


def _task_repository_path(
    workspace: Path,
    task_id: str,
    *,
    status: dict[str, Any] | None = None,
) -> Path | None:
    """The local checkout the Controller registered for this task's repository.

    Prefer the Controller registration over ``LAUNCH.json``'s campaign-level
    target so a multi-target Program recovers the repository the task owns.
    """
    payload = status
    if payload is None:
        try:
            payload = pec_cmd(workspace, "status")
        except CampaignError:
            payload = {}
    task = next(
        (
            item
            for item in (payload.get("tasks") or [])
            if isinstance(item, dict) and str(item.get("id") or "") == task_id
        ),
        None,
    )
    raw = (task or {}).get("repository_local_path")
    if raw and Path(str(raw)).is_dir():
        return Path(str(raw))
    repo_id = (task or {}).get("repository_id")
    if repo_id:
        for repo in payload.get("repositories") or []:
            if not isinstance(repo, dict):
                continue
            if str(repo.get("repository_id") or "") != str(repo_id):
                continue
            path = repo.get("local_path")
            if path and Path(str(path)).is_dir():
                return Path(str(path))
    launch_path = workspace / "runtime" / "LAUNCH.json"
    try:
        launch = json.loads(launch_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        launch = {}
    target = str(launch.get("target_worktree") or launch.get("target_tree") or "")
    if target and Path(target).is_dir():
        return Path(target)
    return None


def _recover_terminal_peer_task(
    workspace: Path,
    task_id: str,
    *,
    trace: pe_trace.ExecutionTrace | None,
) -> bool:
    """Recover a FAILED task whose window ended KNOWN_TERMINAL, through the Controller.

    Fires only when all three hold: the task is FAILED, its newest peer retry
    receipt is ``KNOWN_TERMINAL``, and the Controller reports no live execution
    attempt for it. Then, in order: retire the finished generation's persisted
    root-Autonomy grant and prove its lease is no longer ACTIVE (a generation
    that still holds live mutation authority is not recovered -- the task stays
    FAILED and the run stops with ``GRANT_RETIREMENT_FAILED``); then
    ``pec fresh-workspace --task-id`` (``recover_execution`` -- evidence
    preserved, attempt fenced, Controller lease released, task STALE --
    followed by the worktree / ``pec/*`` sweep); then return True so the caller
    re-enters the ordinary claim. The successor is numbered by the Controller
    (attempt N+1) and granted as a new generation; nothing here re-dispatches
    the old one.

    Returns False when the preconditions do not hold; the caller's guard then
    refuses the task exactly as before.
    """
    receipt = _terminal_peer_retry_receipt(workspace, task_id)
    if receipt is None:
        return False
    status = pec_cmd(workspace, "status")
    live = [
        item
        for item in (status.get("live_execution_attempts") or [])
        if isinstance(item, dict) and str(item.get("task_id") or "") == task_id
    ]
    if live:
        return False
    task_row = next(
        (
            item
            for item in (status.get("tasks") or [])
            if isinstance(item, dict) and str(item.get("id") or "") == task_id
        ),
        None,
    )
    consumed = int(
        (task_row or {}).get("consumed_attempts") or (task_row or {}).get("attempts") or 0
    )
    budget = (task_row or {}).get("max_attempts")
    if isinstance(budget, int) and not isinstance(budget, bool) and consumed >= budget:
        raise CampaignError(
            f"{task_id}: KNOWN_TERMINAL recovery refused; {consumed} attempt(s) already "
            f"meet the risk-tier budget {budget}",
            error_code="RETRY_BUDGET_EXHAUSTED",
        )
    repository = _task_repository_path(workspace, task_id, status=status)
    if repository is None:
        raise CampaignError(
            f"{task_id}: KNOWN_TERMINAL attempt is recoverable but the Controller names no "
            "registered repository local_path (and LAUNCH.json has no target worktree)",
            error_code="RUNTIME_RECONCILIATION_REQUIRED",
        )
    failure_class = str(receipt.get("failure_class") or PEER_KNOWN_TERMINAL)
    reason = f"peer attempt {receipt.get('attempt_id') or '?'} ended {failure_class}"
    # Authority is retired before the workspace is touched. If the old
    # generation's root-Autonomy lease cannot be proven non-ACTIVE, nothing
    # below runs: the task stays FAILED with its receipt in place, so the next
    # front-door pass retries this same step instead of finding a STALE task
    # whose old window still holds live mutation authority.
    grant_revoked, lease_status = _retire_recovered_grant(workspace, task_id, reason)
    # `recovery` is the pe_trace category the summary counts under
    # workspace_recovery_counts; filing this under task_prepare would hide the
    # one recovery action this front door performs.
    with traced(trace, "recovery", "recover_terminal_attempt", task_id=task_id):
        recovered = pec_cmd(
            workspace,
            "fresh-workspace",
            "--repository",
            str(repository),
            "--task-id",
            task_id,
            "--actor",
            "make-campaign",
            "--reason",
            reason[:500],
        )
    log(f"recovered {task_id}: {reason}; successor will dispatch as a new attempt")
    emit(
        trace,
        "TASK_TERMINAL_ATTEMPT_RECOVERED",
        "recovery",
        "task_terminal_attempt_recovered",
        task_id=task_id,
        metadata={
            "attempt_id": str(receipt.get("attempt_id") or ""),
            "failure_class": failure_class,
            "recovery": (recovered.get("recovery") or {}).get("status"),
            "grant_revoked": grant_revoked,
            "grant_lease_status": lease_status,
        },
    )
    return True


def _retire_recovered_grant(workspace: Path, task_id: str, reason: str) -> tuple[bool, str | None]:
    """Retire the root-Autonomy grant of a finished generation, or refuse recovery.

    Returns ``(revoked, lease_status)``: ``revoked`` is what this revoke call
    did; ``lease_status`` is the authoritative postcondition read back from the
    Autonomy runtime (``None`` when the grant names no readable lease, so there
    is nothing live). A revoke that raises is logged and then judged by the
    lease row, not by the exception: an ACTIVE lease after the attempt is a
    generation still holding mutation authority, and recovering the workspace
    under it would hand the successor a live sibling. That case raises
    ``GRANT_RETIREMENT_FAILED`` before anything else changes.
    """
    grant = _persisted_task_grant(workspace, {"task_id": task_id})
    if not grant:
        return False, None
    grants = _grant_module()
    revoked_flag = False
    try:
        revoked = grants.revoke_task_grant(
            grant, reason=f"terminal peer attempt recovered: {reason}"[:500]
        )
        revoked_flag = bool(isinstance(revoked, dict) and revoked.get("revoked"))
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, AttributeError) as exc:
        log(f"root autonomy revoke for recovered {task_id} failed: {type(exc).__name__}: {exc}")
    lease_status = grants.grant_lease_status(grant)
    lease_status = str(lease_status) if lease_status is not None else None
    if lease_status == "ACTIVE":
        raise CampaignError(
            f"{task_id}: KNOWN_TERMINAL recovery refused; root-Autonomy lease "
            f"{grant.get('lease_id')} of the finished generation is still ACTIVE after "
            "revoke, so the old window would keep live mutation authority beside its "
            "successor. Retire that lease, then re-run make campaign",
            error_code="GRANT_RETIREMENT_FAILED",
        )
    return revoked_flag, lease_status


def _prepare_peer_unit(
    workspace: Path,
    task: dict[str, Any],
    *,
    trace: pe_trace.ExecutionTrace | None,
) -> dict[str, Any]:
    task_id = str(task["id"])
    states = {str(item["id"]): item for item in pec_status_tasks(workspace)}
    state = str((states.get(task_id) or {}).get("runtime_state") or "")
    # A FAILED task whose Peer Execution window ended KNOWN_TERMINAL, with no
    # execution attempt still live, is a finished generation -- not a retry of
    # an unknown one. It is recovered through the Controller's own path
    # (recover_execution: evidence preserved, attempt fenced, lease released,
    # STALE) and re-enters the ordinary claim below as attempt N+1. Every other
    # FAILED / STALE / CANCELLED task still meets the guard unchanged.
    if state == "FAILED" and _recover_terminal_peer_task(workspace, task_id, trace=trace):
        state = "RECOVERED"
    if state in {"STALE", "CANCELLED", "FAILED"}:
        raise CampaignError(f"{task_id} is {state}; Peer Core does not blind-retry failed attempts")
    # An EXECUTING task at entry is a window PE dispatched earlier and lost
    # (interrupted campaign process). Its worktree may already carry that
    # window's effects, so the coverage baseline must be the one recorded
    # before that window opened -- never a fresh snapshot of the tree.
    resumed_executing = state == "EXECUTING"
    contract_path = workspace / "contracts" / "rendered" / f"{task_id}.json"
    worktree = workspace / "worktrees" / task_id
    already_submitted = state in {"SUBMITTED", "VERIFYING"}
    if already_submitted:
        if not contract_path.is_file():
            raise CampaignError(f"{task_id} is {state} without a Rendered Contract")
        rendered = {"contract": str(contract_path)}
    else:
        if state not in {"LEASED", "PREPARED", "CONTRACTED", "EXECUTING"}:
            with traced(trace, "task_prepare", "materialize_contract", task_id=task_id):
                ensure_task_contract(workspace, task_id)
            with traced(trace, "task_prepare", "pec_claim", task_id=task_id):
                pec_cmd(
                    workspace,
                    "claim",
                    task_id,
                    "--holder",
                    "make-campaign",
                    "--ttl-minutes",
                    str(task_budget(workspace, task_id, "task_budget_minutes")),
                )
            state = "LEASED"
        emit(trace, "TASK_SELECTED", "task", "task_selected", task_id=task_id)
        if state == "LEASED":
            with traced(trace, "task_prepare", "task_worktree_create", task_id=task_id):
                prepared = pec_cmd(workspace, "prepare", task_id)
            worktree = Path(str(prepared.get("worktree") or worktree))
        if state in {"LEASED", "PREPARED"} or not contract_path.is_file():
            with traced(trace, "task_prepare", "render_contract", task_id=task_id):
                rendered = pec_cmd(workspace, "render-contract", task_id)
        else:
            rendered = {"contract": str(contract_path)}
    ensure_workspace_wired(worktree)
    emit(
        trace,
        "TASK_WORKTREE_READY",
        "task",
        "task_worktree_ready",
        task_id=task_id,
        metadata={"worktree": str(worktree)},
    )
    contract = json.loads(Path(str(rendered["contract"])).read_text(encoding="utf-8"))
    contract = fill_inferred_validation(Path(str(rendered["contract"])), contract, worktree)
    grant: dict[str, Any] | None = None
    # Snapshot of everything PE itself changed while wiring the worktree, taken
    # before any provider effect exists, so coverage is judged on the
    # provider's own writes. Persisted at first dispatch and reloaded on a
    # resume: a resumed EXECUTING window is judged against the baseline its
    # own dispatch recorded, and one with no recorded baseline fails closed.
    pre_dispatch_baseline: dict[str, str] = {}
    if not already_submitted:
        if resumed_executing:
            # The Controller is the authority on whether a dispatch exists to
            # resume. EXECUTING with no live execution attempt (a runtime
            # migrated mid-flight, or one whose attempt recovery already
            # settled) has effects nobody can attribute; fail closed.
            if not (states.get(task_id) or {}).get("execution_attempt"):
                reason = (
                    f"{task_id} is EXECUTING with no live Controller execution attempt; "
                    "its worktree effects cannot be attributed to a dispatch the Controller "
                    "witnessed. Run `pec recover-execution` (or `pec fresh-workspace`) "
                    "to fence and preserve them before a successor is dispatched."
                )
                _record_canonical_failure(workspace, None, task_id, reason)
                raise CampaignError(reason, error_code="RUNTIME_RECONCILIATION_REQUIRED")
            try:
                pre_dispatch_baseline = load_effect_baseline(
                    workspace, task_id, contract=contract, worktree=Path(str(worktree))
                )
            except CampaignError as exc:
                # Effects nobody can attribute never become a Program attempt.
                # The task is FAILED canonically now, before any grant is
                # issued, so nothing holds live authority for it afterwards.
                _record_canonical_failure(workspace, None, task_id, str(exc))
                raise
            baseline_source = "persisted"
        else:
            pre_dispatch_baseline = worktree_effect_baseline(Path(str(worktree)))
            persist_effect_baseline(
                workspace,
                task_id,
                contract=contract,
                worktree=Path(str(worktree)),
                baseline=pre_dispatch_baseline,
            )
            baseline_source = "observed"
        emit(
            trace,
            "TASK_EFFECT_BASELINE",
            "authority",
            "pre_dispatch_effect_baseline",
            task_id=task_id,
            metadata={"source": baseline_source, "paths": len(pre_dispatch_baseline)},
        )
        # Required prepare sequence: contract → claim → worktree → render →
        # fill/lock validation → effect baseline → root-Autonomy grant → start
        # → dispatch. The peer scheduler's readiness decision is never mutation
        # authority.
        grant = _grant_root_authority(workspace, task_id, contract, trace=trace)
        # Re-read the live state: the inferred-validation relock path re-claims
        # and restarts the task itself, and starting twice is an illegal edge.
        live_state = str(
            next(
                (
                    item.get("runtime_state")
                    for item in pec_status_tasks(workspace)
                    if str(item["id"]) == task_id
                ),
                "",
            )
            or ""
        )
        if live_state in {"LEASED", "PREPARED", "CONTRACTED"}:
            pec_cmd(workspace, "start", task_id, "--actor", "make-campaign")
    else:
        # The attempt is recorded; only verification remains. Its window's
        # root lease is still live and must be retired once the Controller
        # has ruled, so the resume carries the grant it ran under.
        grant = _persisted_task_grant(workspace, contract)
    writable = [str(path) for path in (contract.get("writable_paths") or []) if path]
    if not writable:
        writable = task_output_locations(task)
    return {
        "task": task,
        "task_id": task_id,
        "worktree": worktree,
        "contract": contract,
        "writable": writable,
        "rel": writable[0],
        "title": str(task.get("title") or task_id),
        "already_submitted": already_submitted,
        "resumed_executing": resumed_executing,
        "grant": grant,
        "autonomy_authority": (grant or {}).get("autonomy_authority"),
        "pre_dispatch_baseline": pre_dispatch_baseline,
    }


def publish_task_outcome(
    workspace: Path,
    campaign_id: str,
    task: dict[str, Any],
    task_id: str,
    contract: dict[str, Any],
    verification: dict[str, Any] | None,
    evidence_id: str | None,
    *,
    trace: pe_trace.ExecutionTrace | None,
    terminal_receipt: dict[str, Any] | None = None,
    failure_reason: str | None = None,
) -> None:
    """Publish one verified task outcome through the canonical ingress.

    Both completion paths call this — the live Peer Core path and the retained
    hook-owned path. One function is what keeps the live path from silently
    skipping publication, which is what anchoring on a single call site would
    have done.
    """
    # Publish the verified PE outcome through the canonical generated-data
    # ingress. Learning remains non-blocking for campaign success, but the
    # exact source payload and any failure are persisted beside the attempt.
    source_path = workspace / "runtime" / f"{task_id}.generated-data.source.json"
    publication_path = workspace / "runtime" / f"{task_id}.generated-data.json"
    try:
        publisher_module = _load_script(
            "pe_generated_data_outcome_publisher",
            PE_ROOT / "integrations/subagent-generated-data/outcome_publisher.py",
        )
        if source_path.is_file():
            outcome_payload = json.loads(source_path.read_text(encoding="utf-8"))
        else:
            attempt_path = workspace / "runtime" / f"{task_id}.attempt.json"
            attempt_payload = (
                json.loads(attempt_path.read_text(encoding="utf-8"))
                if attempt_path.is_file()
                else {}
            )
            source_receipt = dict(terminal_receipt or attempt_payload)
            reusable_units = source_receipt.get("generated_data_units")
            if not isinstance(reusable_units, list):
                reusable_units = list(task.get("generated_data_units") or [])
            verdict = verification.get("verdict") if verification else "FAILED"
            generated_at = (verification.get("verified_at") if verification else None) or utc_now()
            compiler_module = _load_script(
                "pe_generated_data_compile_units",
                PE_ROOT / "integrations/subagent-generated-data/compile_units.py",
            )
            compile_receipt = {
                **source_receipt,
                "task_id": task_id,
                "generated_data_units": reusable_units,
                **({"failure_reason": failure_reason} if failure_reason else {}),
                **({"verification": verification} if verification else {}),
            }
            compiled = compiler_module.compile_generated_data_units(
                compile_receipt,
                repository=str(
                    contract.get("repository")
                    or contract.get("repository_id")
                    or task.get("repository_id")
                    or HOST_REPO_DEFAULT
                ),
                base_sha=str(contract["base_sha"]),
                generated_at=str(generated_at),
                verification=verification if isinstance(verification, dict) else None,
                failure_reason=failure_reason,
            )
            if compiled.get("compiled"):
                reusable_units = list(compiled["units"])
            reuse_assessment = (
                task.get("reuse_assessment")
                if isinstance(task.get("reuse_assessment"), dict) and not compiled.get("compiled")
                else compiled["reuse_assessment"]
            )
            inspected = compiled.get("inspected_paths") or source_receipt.get("inspected_paths")
            outcome_payload = {
                **source_receipt,
                "campaign_id": campaign_id,
                "graph_id": str(task.get("graph_id") or f"{campaign_id}-graph"),
                "task_id": task_id,
                "evidence_id": evidence_id,
                "verdict": verdict,
                "generated_at": generated_at,
                "generated_data_units": reusable_units,
                **({"failure_reason": failure_reason} if failure_reason else {}),
                "reuse_assessment": reuse_assessment
                or {
                    "reusable_data_found": bool(reusable_units),
                    "confidence": 1.0 if reusable_units else 0.0,
                    "reason": "PE task supplied reusable findings"
                    if reusable_units
                    else "PE task supplied no reusable findings",
                },
                **({"inspected_paths": inspected} if inspected else {}),
            }
            source_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = source_path.with_name(f".{source_path.name}.{os.getpid()}.tmp")
            try:
                temporary.write_text(
                    json.dumps(outcome_payload, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                os.replace(temporary, source_path)
            finally:
                temporary.unlink(missing_ok=True)
        publisher = publisher_module.OutcomePublisher(GOV_ROOT, generated_data_database(workspace))
        published = publisher.publish(
            outcome_payload,
            repository=str(
                contract.get("repository")
                or contract.get("repository_id")
                or task.get("repository_id")
                or HOST_REPO_DEFAULT
            ),
            base_sha=str(contract["base_sha"]),
            agent_id="make-campaign",
            campaign_id=campaign_id,
            graph_id=str(task.get("graph_id") or f"{campaign_id}-graph"),
            independent_validation_present=(
                bool(verification) and verification.get("verdict") == "PASSED_LOCAL"
            ),
            designated_authority_approval=False,
            recurrence_counts=(
                task.get("recurrence_counts")
                if (
                    bool(verification)
                    and verification.get("verdict") == "PASSED_LOCAL"
                    and isinstance(task.get("recurrence_counts"), dict)
                )
                else None
            ),
        )
        publication_path.write_text(
            json.dumps(published, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        emit(
            trace,
            "PE_OUTCOME_PUBLISHED",
            "evidence",
            "generated_data_outcome_publish",
            task_id=task_id,
            metadata={"count": 1},
        )
    except Exception as exc:  # noqa: BLE001 - learning must not mask task success
        failure = {
            "schema": "l9.pe.generated-data-publication-failure.v1",
            "campaign_id": campaign_id,
            "task_id": task_id,
            "source_path": str(source_path),
            "error_type": type(exc).__name__,
            "error": str(exc),
        }
        publication_path.write_text(
            json.dumps(failure, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        emit(
            trace,
            "PE_OUTCOME_PUBLISH_FAILED",
            "evidence",
            "generated_data_outcome_publish",
            status=pe_trace.STATUS_FAILED,
            task_id=task_id,
            error_code="PE_OUTCOME_PUBLISH_FAILED",
            error_message=str(exc),
        )
        log(f"generated-data publication failed for {task_id}: {exc}")


def _bind_dispatch_correlation(
    workspace: Path, task_id: str, outcome: dict[str, Any] | None
) -> None:
    """Persist the provider's dispatch id on the Controller's live attempt.

    Correlation only: recovery can ask the provider about a window it can name.
    A provider that offers no id is not refused here; it falls into the stricter
    fencing path. A bind the Controller refuses (fenced or stale attempt) is not
    masked either -- record-attempt refuses the same result a moment later.
    """
    dispatch_id = str((outcome or {}).get("dispatch_id") or "")
    if not dispatch_id:
        return
    args = ["--provider-execution-id", dispatch_id]
    provider_ref = str((outcome or {}).get("provider_ref") or "")
    if provider_ref:
        args.extend(["--provider-ref", provider_ref])
    try:
        pec_cmd(workspace, "bind-dispatch", task_id, *args)
    except CampaignError as exc:
        log(f"dispatch correlation for {task_id} was not bound: {exc}")


def _finish_peer_unit(
    workspace: Path,
    campaign_id: str,
    unit: dict[str, Any],
    outcome: dict[str, Any] | None,
    *,
    trace: pe_trace.ExecutionTrace | None,
    timer: Any,
) -> None:
    task = unit["task"]
    task_id = unit["task_id"]
    worktree = unit["worktree"]
    contract = unit["contract"]
    writable = unit["writable"]
    attempt_number: int | None = None
    # The effects this dispatch made, judged against its pre-dispatch baseline.
    # A resumed SUBMITTED/VERIFYING unit has no window here and commits nothing:
    # whatever it left uncommitted is refused by the Controller, fail closed.
    effected: list[str] = []
    if not unit["already_submitted"]:
        if outcome is None:
            raise CampaignError(f"missing Peer Execution outcome for {task_id}")
        receipt = dict(outcome["receipt"])
        changed = [str(path) for path in (receipt.get("changed_files") or [])]
        observed = observe_first_write(worktree, changed)
        if observed:
            emit(
                trace,
                "TASK_FIRST_WRITE",
                "filesystem_write",
                "task_first_write",
                task_id=task_id,
                metadata={"path": observed[0], "changed_paths": observed[:50]},
            )
        validations = [dict(item) for item in (receipt.get("validation_results") or [])]
        emit(
            trace,
            "TASK_VALIDATION_FINISHED",
            "validation",
            "task_validation_finished",
            task_id=task_id,
            metadata={
                "failed": sum(1 for item in validations if item.get("status") != "PASS"),
                "total": len(validations),
                "provider_ref": outcome["provider_ref"],
                "execution_profile_ref": outcome["execution_profile_ref"],
            },
        )
        receipt_path = Path(str(contract["attempt_receipt_path"]))
        if not receipt_path.is_file():
            raise CampaignError(f"Peer Core did not persist attempt receipt for {task_id}")
        _bind_dispatch_correlation(workspace, task_id, outcome)
        residue = relocate_host_session_residue(
            Path(str(worktree)),
            workspace / "runtime" / "peer-execution" / "host-session-residue" / str(task_id),
            unit.get("pre_dispatch_baseline"),
        )
        if residue:
            emit(
                trace,
                "TASK_HOST_SESSION_RESIDUE",
                "filesystem_write",
                "host_session_residue_relocated",
                task_id=task_id,
                metadata={"paths": residue[:50]},
            )
        # Mediation coverage precedes the Controller: an unmediated write must
        # never become a recorded Program attempt.
        actual_changed = _require_mediated_effects(unit, trace=trace, workspace=workspace)
        effected = list(actual_changed)
        with traced(trace, "commit", "record_attempt", task_id=task_id):
            recorded = pec_cmd(workspace, "record-attempt", task_id, "--receipt", str(receipt_path))
        if isinstance(recorded.get("attempt"), int):
            attempt_number = int(recorded["attempt"])
        root_artifact_id = _terminalize_root_authority(
            unit,
            contract=contract,
            changed=actual_changed,
            candidate_sha=receipt.get("candidate_sha"),
            status=outcome.get("status"),
        )
        emit(
            trace,
            "TASK_AUTHORITY_TERMINAL",
            "authority",
            "root_autonomy_terminal",
            task_id=task_id,
            metadata={
                "artifact_id": root_artifact_id,
                "lease_id": (unit.get("grant") or {}).get("lease_id"),
            },
        )
    else:
        root_artifact_id = None

    # PE's commit boundary comes BEFORE the Controller's verdict, so the verdict
    # binds to the committed candidate revision (PE-HARDEN). Verifying the
    # dirty tree and committing afterwards let three live runs reach
    # PASSED_LOCAL "changed" with candidate_sha == base_sha, then publish
    # nothing or the unchanged base. Provider execution owns mutation; PE
    # stages exactly the effects it observed against the pre-dispatch baseline.
    # Without commit authority nothing is committed and a write stays dirty --
    # which the Controller refuses, because a dirty tree never verifies.
    if effected and contract_allows_commit(contract):
        write_and_commit_output(
            worktree,
            unit["rel"],
            unit["title"],
            writable=writable,
            commit_authorized=True,
            observed=effected,
        )
    with timer.stage("task_verify", task_id=task_id):
        verification = traced_verify(workspace, task_id, trace=trace, attempt_number=attempt_number)
    if unit["already_submitted"]:
        _retire_resumed_grant(unit, verification)
    if verification.get("verdict") != "PASSED_LOCAL":
        # The Controller rejected the attempt this root evidence supported.
        # Root autonomy withdraws its support; it never decides the verdict.
        if root_artifact_id:
            try:
                _grant_module().invalidate_task_support(
                    unit["grant"],
                    artifact_id=root_artifact_id,
                    reason=f"controller verdict {verification.get('verdict')!r}",
                )
            except Exception as exc:  # noqa: BLE001 — never mask the real verdict
                log(f"root support invalidation for {task_id} failed: {type(exc).__name__}: {exc}")
        decision = dispatch_kernel_change(verification)
        reason = str(
            decision.get("reason")
            or verification.get("kernel_verdict")
            or verification.get("verdict")
            or "UNKNOWN"
        )
        raise CampaignError(
            f"Diagnose First: Peer Core attempt for {task_id} did not verify cleanly; "
            f"action={decision.get('action', 'unknown')} reason={reason}; "
            f"failed gates={json.dumps(failed_gates(verification), sort_keys=True)}; "
            f"incomplete gates={json.dumps(incomplete_gates(verification), sort_keys=True)}"
        )
    # The candidate is what the Controller verified, never a later commit:
    # nothing is committed after the verdict, and a moved HEAD is refused here
    # rather than published as if it had been verified.
    candidate = target_head_sha(worktree)
    verified = str(verification.get("candidate_sha") or "")
    if candidate != verified:
        raise CampaignError(
            f"{task_id}: worktree HEAD {candidate[:12]} is not the verified candidate "
            f"{verified[:12] or '<none>'}; refuse to complete unverified work"
        )
    emit(
        trace,
        "TASK_LOCAL_COMMIT",
        "commit",
        "task_local_commit",
        task_id=task_id,
        metadata={"candidate_sha": candidate},
    )
    evidence_id = str(verification["evidence_id"])
    evaluate_completion_gates(
        workspace, task, evidence_id, trace=trace, attempt_number=attempt_number
    )
    pec_cmd(
        workspace,
        "complete",
        task_id,
        "--actor",
        "make-campaign",
        "--evidence-id",
        evidence_id,
    )
    emit(
        trace,
        "TASK_COMPLETED",
        "task",
        "task_completed",
        task_id=task_id,
        attempt_number=attempt_number,
        metadata={"evidence_id": evidence_id},
    )
    publish_task_outcome(
        workspace,
        campaign_id,
        task,
        task_id,
        contract,
        verification,
        evidence_id,
        trace=trace,
    )


def _halt_refusal(workspace: Path, task_id: str, exc: Exception) -> CampaignError | None:
    """The stop to report when `exc` refused this task because of the halt, else None.

    A halt that arrives while a batch is prepared meets the next claim, grant or
    start, and each of them words its refusal itself.
    """
    code = getattr(exc, "error_code", None)
    if code == "PROGRAM_HALTED" and isinstance(exc, CampaignError):
        return exc
    words = {"PEC_CLAIM_FAILED": "global_halt", "PEC_START_FAILED": "the campaign is halted"}
    if code not in words or words[code] not in str(exc):
        return None
    return CampaignError(
        f"{task_id} is not prepared: PROGRAM_HALTED: the campaign at {workspace} is halted; "
        "nothing is authorized until `pec resume`",
        error_code="PROGRAM_HALTED",
    )


def _default_execute_peer(
    workspace: Path,
    campaign_id: str,
    *,
    hooks: Hooks,
    live_prs: bool,
    trace: pe_trace.ExecutionTrace | None = None,
    timer: Any | None = None,
) -> dict[str, Any]:
    if live_prs:
        refuse_publication("open task pull requests from the live PE runner")
    timing = _load_script("pe_timing", PE_ROOT / "scripts/pe_timing.py")
    timer = timer if timer is not None else timing.StageTimer(workspace)
    tasks = locked_tasks(workspace)
    completed: list[str] = []
    while len(completed) < len(tasks):
        status_rows = pec_status_tasks(workspace)
        task_states = {
            str(item["id"]): str(item.get("runtime_state") or "") for item in status_rows
        }
        completed = [task_id for task_id, state in task_states.items() if state == "COMPLETED"]
        # A shared batch's combined head must pass before anything else is
        # scheduled or the program is declared complete, on a resume too.
        barrier_tasks = enforce_fan_in_barrier(workspace, campaign_id, task_states, trace=trace)
        if len(completed) == len(tasks):
            break
        if scope_disjoint_lineage_limit() > 1:
            batch_plan = plan_peer_task_batch(campaign_id, tasks, task_states, workspace=workspace)
        else:
            # Default: exactly today's planning call, through the same seam.
            batch_plan = PeerBatchPlan(
                selected=_plan_peer_task_batch(campaign_id, tasks, task_states)
            )
        selected = batch_plan.selected
        # A resumed SUBMITTED/VERIFYING task needs verification before any new dispatch.
        resumable = [
            str(task["id"])
            for task in tasks
            if task_states.get(str(task["id"])) in {"SUBMITTED", "VERIFYING"}
        ]
        if resumable:
            selected = [resumable[0]]
            batch_plan = PeerBatchPlan(selected=selected)
        if barrier_tasks:
            # An unfinished shared batch is still pending: only its own tasks
            # may proceed until its combined head has been validated.
            selected = [task_id for task_id in selected if task_id in barrier_tasks]
            batch_plan = PeerBatchPlan(selected=selected)
            if not selected:
                raise CampaignError(
                    "a shared batch's combined-head validation is pending and none of its "
                    f"tasks ({', '.join(sorted(barrier_tasks))}) can run; nothing else is "
                    "scheduled until it passes",
                    error_code="COMBINED_HEAD_UNVALIDATED",
                )
        for target, group in sorted(batch_plan.groups.items()):
            emit(
                trace,
                "TASK_SCOPE_DISJOINT_BATCH",
                "schedule",
                "scope_disjoint_batch",
                metadata={"target": target, **group["citation"]},
            )
        if not selected:
            raise CampaignError(
                "Peer scheduler found no runnable task while the program is incomplete: "
                + json.dumps(task_states, sort_keys=True)
            )
        by_id = {str(task["id"]): task for task in tasks}
        units: list[dict[str, Any]] = []
        for task_id in selected:
            try:
                units.append(_prepare_peer_unit(workspace, by_id[task_id], trace=trace))
            except Exception as exc:
                # A halt is no failure of the batch: the prepared units keep
                # lease, grant and attempt count, and go on after `pec resume`.
                halted = _halt_refusal(workspace, task_id, exc)
                if halted is not None:
                    raise halted from exc
                # Units prepared before this one already hold live authority
                # (Controller EXECUTING + a root lease). Retire it canonically
                # before the campaign error surfaces, or they strand mid-flight
                # and the next run re-dispatches them as if nothing happened.
                reason = f"batch preparation aborted at {task_id}: {type(exc).__name__}: {exc}"
                for prepared in units:
                    if not prepared.get("already_submitted"):
                        _record_canonical_failure(
                            workspace, prepared, str(prepared["task_id"]), reason
                        )
                if isinstance(exc, CampaignError):
                    raise
                raise CampaignError(reason) from exc
        dispatch_units = [unit for unit in units if not unit["already_submitted"]]
        record_fan_in_barrier(workspace, batch_plan, units)
        for unit in dispatch_units:
            grant = unit.get("grant") or {}
            emit(
                trace,
                "TASK_WORKER_STARTED",
                "worker",
                "peer_execution_started",
                task_id=unit["task_id"],
                metadata={
                    "root_campaign_id": grant.get("campaign_id"),
                    "root_action_id": grant.get("action_id"),
                    "root_lease_id": grant.get("lease_id"),
                    "root_agent_id": grant.get("agent_id"),
                },
            )
        with timer.stage("task_worker"):
            outcomes, failures = _dispatch_peer_batch(workspace, dispatch_units)
        # Reconcile the whole batch: every successful sibling finishes first,
        # every failed sibling is recorded canonically (Controller FAILED +
        # root-Autonomy revoke), and only then does the campaign-level error
        # surface. A mixed batch must never strand a passing child EXECUTING
        # or leave a failing child holding live authority.
        units_by_id = {str(unit["task_id"]): unit for unit in units}
        for unit in units:
            task_id = str(unit["task_id"])
            if task_id in failures:
                continue
            try:
                _finish_peer_unit(
                    workspace,
                    campaign_id,
                    unit,
                    outcomes.get(task_id),
                    trace=trace,
                    timer=timer,
                )
            except CampaignError as exc:
                failures[task_id] = str(exc)
            except Exception as exc:  # noqa: BLE001 — every sibling is reconciled below
                # Anything else (a decode error reading a writable path, a grant
                # refusal) is still this child's failure; an escaping exception
                # here left the failing sibling EXECUTING with a live lease.
                failures[task_id] = f"{type(exc).__name__}: {exc}"
        if failures:
            for task_id, reason in sorted(failures.items()):
                unit = units_by_id.get(task_id)
                _record_canonical_failure(workspace, unit, task_id, reason)
                # Durable failed-child evidence goes through the same canonical
                # outcome publisher once the canonical failure is recorded.
                if unit is not None:
                    publish_task_outcome(
                        workspace,
                        campaign_id,
                        unit["task"],
                        task_id,
                        unit["contract"],
                        None,
                        None,
                        trace=trace,
                        terminal_receipt=dict((outcomes.get(task_id) or {}).get("receipt") or {}),
                        failure_reason=reason,
                    )
            raise CampaignError(
                "Peer Execution batch failed: " + json.dumps(failures, sort_keys=True)
            )
        # Fan-in: tasks that shared a lineage were each verified on their own
        # fork, never together. Their combined head is validated before the
        # next batch is claimed; a failure blocks it. The barrier recorded
        # before dispatch makes this hold across an interruption too.
        enforce_fan_in_barrier(workspace, campaign_id, None, trace=trace)
    return {"completed": sorted(completed)}


FAN_IN_BARRIER_SCHEMA = "l9.campaign-fan-in-barrier.v1"


def _fan_in_barrier_path(workspace: Path) -> Path:
    return workspace / "runtime" / "fan-in-barrier.json"


def _load_fan_in_barrier(workspace: Path) -> dict[str, Any]:
    path = _fan_in_barrier_path(workspace)
    if not path.is_file():
        return {"schema": FAN_IN_BARRIER_SCHEMA, "entries": []}
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or value.get("schema") != FAN_IN_BARRIER_SCHEMA:
        raise CampaignError(
            f"{path} is not a {FAN_IN_BARRIER_SCHEMA} record; refusing to schedule past it",
            error_code="COMBINED_HEAD_UNVALIDATED",
        )
    return value


def _save_fan_in_barrier(workspace: Path, barrier: dict[str, Any]) -> None:
    path = _fan_in_barrier_path(workspace)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(barrier, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def record_fan_in_barrier(
    workspace: Path, batch_plan: PeerBatchPlan, units: list[dict[str, Any]]
) -> None:
    """Persist a pending combined-head barrier for each shared group, before dispatch.

    Written before any task of the batch can complete, so an interruption
    anywhere between dispatch and fan-in validation still leaves the barrier
    standing for the resume to enforce.
    """
    if not batch_plan.groups:
        return
    units_by_id = {str(unit["task_id"]): unit for unit in units}
    barrier = _load_fan_in_barrier(workspace)
    for target, group in sorted(batch_plan.groups.items()):
        commands: list[list[str]] = []
        for task_id in group["tasks"]:
            contract = (units_by_id.get(task_id) or {}).get("contract") or {}
            for command in contract.get("validation_commands") or []:
                if command and [task_id, str(command)] not in commands:
                    commands.append([task_id, str(command)])
        barrier["entries"].append(
            {
                "target": target,
                "tasks": list(group["tasks"]),
                "base_sha": group["citation"].get("base_sha"),
                "commands": commands,
                "allocations": group.get("sequence_allocations") or {},
                "status": "pending",
            }
        )
    _save_fan_in_barrier(workspace, barrier)


def enforce_fan_in_barrier(
    workspace: Path,
    campaign_id: str,
    task_states: dict[str, str] | None,
    *,
    trace: pe_trace.ExecutionTrace | None = None,
) -> set[str]:
    """Validate every pending shared batch whose tasks have all completed.

    Returns the tasks of pending batches that have not completed yet: until
    their barrier passes, only those may be scheduled. A pending batch that
    fails now raises and is recorded `failed`. A `failed` batch is never re-run
    silently: it keeps raising on every resume until `request_fan_in_retry`
    records who retries it and why, so a pass after a failure stays visible.
    Neither a resume nor the "all tasks complete" exit passes an unvalidated
    combined head.
    """
    barrier = _load_fan_in_barrier(workspace)
    if task_states is None:
        task_states = {
            str(item["id"]): str(item.get("runtime_state") or "")
            for item in pec_status_tasks(workspace)
        }
    waiting: set[str] = set()
    for entry in barrier["entries"]:
        if entry.get("status") == "passed":
            continue
        if entry.get("status") == "failed":
            raise CampaignError(
                f"combined-head validation for {entry['target']} "
                f"({', '.join(entry['tasks'])}) failed; the next batch is blocked. A re-run "
                "needs an explicit, recorded retry (request_fan_in_retry with actor and reason)",
                error_code="COMBINED_HEAD_VALIDATION_FAILED",
            )
        if any(task_states.get(task_id) != "COMPLETED" for task_id in entry["tasks"]):
            waiting.update(entry["tasks"])
            continue
        try:
            with traced(trace, "validation", "combined_head_revalidation"):
                receipt = revalidate_combined_head(workspace, campaign_id, entry)
        except CampaignError as exc:
            entry["status"] = "failed"
            _record_retry_outcome(entry, f"FAIL: {exc}")
            _save_fan_in_barrier(workspace, barrier)
            raise
        entry["status"] = "passed"
        entry["receipt_head"] = receipt.get("combined_head")
        _record_retry_outcome(entry, "PASS")
        _save_fan_in_barrier(workspace, barrier)
    return waiting


def _record_retry_outcome(entry: dict[str, Any], outcome: str) -> None:
    retries = entry.get("retries") or []
    if retries and retries[-1].get("outcome") is None:
        retries[-1]["outcome"] = outcome


def request_fan_in_retry(
    workspace: Path,
    *,
    actor: str,
    reason: str,
    target: str | None = None,
) -> list[dict[str, Any]]:
    """Record an explicit retry of failed combined-head validations.

    The retry names who asked for it and why, and its outcome is written back
    when the barrier runs again, so a pass that follows a failure is always on
    record. Without one, a failed barrier keeps blocking.
    """
    if not str(actor).strip() or not str(reason).strip():
        raise CampaignError(
            "a combined-head retry needs a named actor and a reason",
            error_code="COMBINED_HEAD_RETRY_REFUSED",
        )
    barrier = _load_fan_in_barrier(workspace)
    retried: list[dict[str, Any]] = []
    for entry in barrier["entries"]:
        if entry.get("status") != "failed" or (target is not None and entry["target"] != target):
            continue
        request = {
            "actor": str(actor).strip(),
            "reason": str(reason).strip(),
            "requested_at": datetime.now(UTC).isoformat(),
            "outcome": None,
        }
        entry.setdefault("retries", []).append(request)
        entry["status"] = "pending"
        retried.append(entry)
    if not retried:
        raise CampaignError(
            "no failed combined-head validation to retry" + (f" for {target}" if target else ""),
            error_code="COMBINED_HEAD_RETRY_REFUSED",
        )
    _save_fan_in_barrier(workspace, barrier)
    return retried


def revalidate_combined_head(
    workspace: Path,
    campaign_id: str,
    entry: dict[str, Any],
) -> dict[str, Any]:
    """Re-run the shared batch's validation on the combined integration head.

    Each task's own validation ran on its fork of the batch base. After fan-in
    the campaign branch holds all of them at once, and only that tree is what
    the next batch builds on, so the union of the batch's declared validation
    commands runs there. The checkout lives under `<workspace>/worktrees/`, so
    `pec.exec_env` resolves the same consumer environment a task worktree gets.
    The ADR identities the batch created are also checked against what was
    allocated to it (G6b). A failure raises: the next batch is never claimed on
    a head nobody validated.
    """
    target = str(entry["target"])
    task_ids = [str(task_id) for task_id in entry.get("tasks") or []]
    commands = [
        (str(task_id), str(command))
        for task_id, command in entry.get("commands") or []
        if str(command).strip()
    ]
    if not task_ids or not commands:
        # Nothing would re-run, so the combined head would be unvalidated, not
        # validated: empty is never PASS (validation-and-correctness).
        raise CampaignError(
            f"combined-head validation for {target} ({', '.join(task_ids) or 'no tasks'}) has "
            "no validation command to run; an unvalidated head is not PASS and the next batch "
            "is blocked",
            error_code="COMBINED_HEAD_UNVALIDATED",
        )
    repo = _task_repository_path(workspace, task_ids[0])
    head = _lineage_base_sha(repo, campaign_id)
    if repo is None or head is None:
        raise CampaignError(
            f"combined-head validation for {target} ({', '.join(task_ids)}) cannot find "
            f"campaign/{campaign_id}; the next batch is blocked",
            error_code="COMBINED_HEAD_UNVALIDATED",
        )
    checkout = workspace / "worktrees" / f"fan-in-{head[:12]}"
    if checkout.exists():
        shutil.rmtree(checkout)
    checkout.parent.mkdir(parents=True, exist_ok=True)
    added = run_cmd(
        ["git", "-C", str(repo), "worktree", "add", "--detach", str(checkout), head],
        timeout=GIT_TIMEOUT_S,
    )
    if added.returncode != 0:
        raise CampaignError(
            f"combined-head validation cannot check out {head}: "
            f"{(added.stderr or added.stdout or '').strip()}; the next batch is blocked",
            error_code="COMBINED_HEAD_UNVALIDATED",
        )
    results: list[dict[str, Any]] = []
    try:
        exec_env_mod = load_pec_module("exec_env")
        resolved = exec_env_mod.resolve_exec_env(checkout)
        for task_id, command in commands:
            result = exec_env_mod.run_validation_command(
                command,
                checkout,
                exec_env=resolved,
                timeout=task_budget(workspace, task_id, "validation_timeout_seconds"),
            )
            results.append(
                {
                    "task_id": task_id,
                    "command": command,
                    "status": result.get("status"),
                    "exit_code": result.get("exit_code"),
                }
            )
    finally:
        run_cmd(
            ["git", "-C", str(repo), "worktree", "remove", "--force", str(checkout)],
            timeout=GIT_TIMEOUT_S,
        )
    allocated = {
        int(number) for numbers in (entry.get("allocations") or {}).values() for number in numbers
    }
    base = entry.get("base_sha")
    identity = (
        _sequence_allocator().identity_violations(repo, str(base), head, allocated) if base else []
    )
    passed = all(item["status"] == "PASS" for item in results) and not identity
    receipt = {
        "schema": "l9.campaign-combined-head-validation.v1",
        "campaign_id": campaign_id,
        "target": target,
        "tasks": task_ids,
        "base_sha": base,
        "combined_head": head,
        "results": results,
        "identity_violations": identity,
        "status": "PASS" if passed else "FAIL",
    }
    path = workspace / "receipts" / "fan-in" / f"{head}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if receipt["status"] != "PASS":
        failed = [
            f"{item['task_id']}: {item['command']}" for item in results if item["status"] != "PASS"
        ] + identity
        raise CampaignError(
            f"combined-head validation failed on campaign/{campaign_id} @ {head[:12]} "
            f"after the {target} batch ({', '.join(task_ids)}); the next batch is blocked: "
            + "; ".join(failed),
            error_code="COMBINED_HEAD_VALIDATION_FAILED",
        )
    return receipt


def run_worker_handoff(
    workspace: Path,
    task: dict[str, Any],
    contract: dict[str, Any],
    worktree: Path,
    *,
    hooks: Hooks,
) -> dict[str, Any]:
    """Give an implementation task to a worker before anything verifies it.

    An implementation task that reaches verification with an untouched worktree
    is an execution-path defect, not a task failure, so it is refused here with
    the reason rather than certified as complete downstream.
    """
    if hooks.write_task_output is not None:
        # A test or embedding harness owns the write step; no worker is involved.
        return {"invoked": False, "changed": False, "reason": "hook_owns_write"}
    worker = _load_script("pe_worker", PE_ROOT / "scripts/pe_worker.py")
    if worker.is_inspection_only(task):
        return {"invoked": False, "changed": False, "reason": "inspection_only"}
    outcome = worker.invoke_worker(task, contract, worktree, workspace=workspace)
    if not outcome.changed:
        raise CampaignError(worker.unexecuted_task_message(task, outcome, worktree))
    log(
        f"worker {task.get('id')} {outcome.reason} in {outcome.duration_s:.1f}s "
        f"(exit={outcome.exit_code})"
    )
    return outcome.to_dict()


def locked_gates(workspace: Path) -> list[dict[str, Any]]:
    """Gate definitions as the Program Lock froze them."""
    lock_path = workspace / "runtime" / "program-lock.json"
    if not lock_path.is_file():
        return []
    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    gates = lock.get("gates") if isinstance(lock, dict) else None
    return [gate for gate in (gates or []) if isinstance(gate, dict)]


def evaluate_completion_gates(
    workspace: Path,
    task: dict[str, Any],
    evidence_id: str,
    *,
    trace: pe_trace.ExecutionTrace | None = None,
    attempt_number: int | None = None,
) -> None:
    """Ask the Controller to evaluate this task's completion gates.

    One owner for both execution paths. The runner supplies the verification
    evidence it holds plus whatever evidence the gate's own definition declares
    it requires; the Controller decides whether that evidence supports the
    gate's scope. The runner never decides a gate -- a gate whose declared
    evidence does not exist stays unevaluated and the campaign stops truthfully.
    """
    task_id = str(task.get("id") or "")
    gates = {str(gate.get("id")): gate for gate in locked_gates(workspace) if gate.get("id")}
    for gate_id in task.get("completion_gates") or task.get("completion_gate_ids") or []:
        definition = gates.get(str(gate_id)) or {}
        required = [str(item) for item in definition.get("required_evidence_ids") or []]
        argv: list[str] = []
        for item in dict.fromkeys([evidence_id, *required]):
            argv.extend(["--evidence-id", item])
        with traced(
            trace,
            "gate",
            "evaluate_gate",
            task_id=task_id,
            attempt_number=attempt_number,
            metadata={"gate_id": str(gate_id)},
        ):
            pec_cmd(
                workspace,
                "evaluate-gate",
                str(gate_id),
                "PASS",
                *argv,
                "--method",
                "inspection",
                "--actor",
                "make-campaign",
            )


def contract_allows_commit(contract: dict[str, Any]) -> bool:
    """Does this rendered contract actually carry commit authority?"""
    return "commit" in {str(item) for item in (contract.get("requested_actions") or [])}


def write_and_commit_output(
    worktree: Path,
    rel: str,
    title: str,
    writable: list[str] | None = None,
    *,
    commit_authorized: bool,
    observed: list[str] | None = None,
) -> str:
    """Commit exactly the verified work, not one stub.

    The commit boundary is where PE's terminal effect happens, so authority is
    checked here rather than at each caller: a task whose rendered contract does
    not request `commit` never reaches `git add`. `local_write` is not commit
    authority and never implies it.

    When the Controller has already verified the tree, `observed` is the exact
    set of paths its verdict covers and is what gets staged -- a path the
    verdict saw but a declared-path filter would have dropped (a glob scope, a
    file under a directory scope) is committed, and nothing the verdict did not
    see is. Without a verdict the declared writable paths are the only guide.
    """
    if not commit_authorized:
        raise CampaignError(
            f"refusing to commit {rel}: the rendered contract does not request the 'commit' "
            "action. Local write authority is not commit authority -- the task's "
            "authorization ceiling must permit commit for its work to be committed"
        )
    if observed is not None:
        if rel in observed and is_stub_output(worktree / rel, title, primary=True):
            raise CampaignError(
                f"refuse stub output for {rel}; implement the task in {worktree} first"
            )
        to_add = [item for item in dict.fromkeys(observed) if item]
        if not to_add:
            raise CampaignError(
                f"refuse to commit {rel}: the verification observed no changed files"
            )
    else:
        declared = list(dict.fromkeys([*(writable or []), rel]))
        to_add = [
            item
            for item in declared
            if item and not is_stub_output(worktree / item, title, primary=(item == rel))
        ]
    if not to_add:
        raise CampaignError(f"refuse stub output for {rel}; implement the task in {worktree} first")
    added = run_cmd(
        ["git", "-C", str(worktree), "add", "--", *to_add],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if added.returncode != 0:
        raise CampaignError(f"git add failed: {(added.stderr or added.stdout).strip()}")
    staged = run_cmd(
        ["git", "-C", str(worktree), "diff", "--cached", "--quiet"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if staged.returncode == 0:
        # Every declared file already holds the work at this base, so there is
        # nothing to commit. That is not an error: the task's own validation
        # command decides whether it is done, not the presence of a new commit.
        head = run_cmd(
            ["git", "-C", str(worktree), "rev-parse", "HEAD"],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        if head.returncode != 0:
            raise CampaignError("cannot read candidate SHA for an already-satisfied task")
        return head.stdout.strip()
    commit = run_cmd(
        [
            "git",
            *_commit_identity_args(worktree),
            "-C",
            str(worktree),
            "commit",
            "-m",
            f"pec: {Path(rel).stem} output",
        ],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if commit.returncode != 0:
        raise CampaignError(f"git commit failed: {(commit.stderr or commit.stdout).strip()}")
    sha = run_cmd(
        ["git", "-C", str(worktree), "rev-parse", "HEAD"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if sha.returncode != 0:
        raise CampaignError("cannot read candidate SHA after task commit")
    return sha.stdout.strip()


def record_stack_pr(workspace: Path, task_id: str, number: int, url: str) -> None:
    path = workspace / "runtime" / "STACK.json"
    if not path.is_file():
        return
    stack = json.loads(path.read_text(encoding="utf-8"))
    for item in stack.get("stack") or []:
        if str(item.get("task_id")) == task_id:
            item["pr_number"] = number
            item["pr_url"] = url
    _write_json_atomic(path, stack)


def recorded_stack_pr_numbers(workspace: Path) -> list[int]:
    path = workspace / "runtime" / "STACK.json"
    if not path.is_file():
        return []
    stack = json.loads(path.read_text(encoding="utf-8"))
    numbers: list[int] = []
    for item in stack.get("stack") or []:
        number = item.get("pr_number")
        if isinstance(number, int):
            numbers.append(number)
    return numbers


def maybe_open_task_pr(
    hooks: Hooks,
    worktree: Path,
    campaign_id: str,
    item: dict[str, Any],
) -> dict[str, Any] | None:
    """Refused. Opening a task PR is publication by definition.

    Gated ahead of the hook so an injected opener cannot route around the
    boundary either. The remote-add / push / `gh pr create` body that used to
    sit under this refusal was unreachable (audit Y7) and is gone.
    """
    del hooks, worktree, campaign_id, item
    refuse_publication("open a task pull request")
    raise AssertionError("unreachable: refuse_publication raises")  # pragma: no cover


def _default_execute_legacy(
    workspace: Path,
    campaign_id: str,
    *,
    hooks: Hooks,
    live_prs: bool,
    trace: pe_trace.ExecutionTrace | None = None,
    timer: Any | None = None,
) -> dict[str, Any]:
    refuse_hash_campaign_id(campaign_id)
    timing = _load_script("pe_timing", PE_ROOT / "scripts/pe_timing.py")
    timer = timer if timer is not None else timing.StageTimer(workspace)
    tasks = locked_tasks(workspace)
    stack_path = workspace / "runtime" / "STACK.json"
    stack_items = []
    if stack_path.is_file():
        stack_items = list(json.loads(stack_path.read_text(encoding="utf-8")).get("stack") or [])
    by_stack = {str(item.get("task_id")): item for item in stack_items if item.get("task_id")}
    completed: list[str] = []
    first_write_seen: set[str] = set()
    for task in tasks:
        task_id = str(task["id"])
        states = {str(item["id"]): item for item in pec_status_tasks(workspace)}
        state = str((states.get(task_id) or {}).get("runtime_state") or "")
        if state == "COMPLETED":
            completed.append(task_id)
            continue
        emit(
            trace,
            "TASK_ELIGIBLE",
            "task",
            "task_eligible",
            task_id=task_id,
            metadata={"runtime_state": state},
        )
        contract_path = workspace / "contracts" / "rendered" / f"{task_id}.json"
        worktree = workspace / "worktrees" / task_id
        already_submitted = state == "SUBMITTED"
        if already_submitted:
            if not contract_path.is_file():
                raise CampaignError(f"{task_id} is SUBMITTED without a Rendered Contract")
            rendered = {"contract": str(contract_path)}
        else:
            if state not in {
                "LEASED",
                "PREPARED",
                "CONTRACTED",
                "EXECUTING",
                "FAILED",
                "VERIFYING",
            }:
                # Arming only rendered the frontier, and a claim is refused
                # without a registered source contract. This is where a deferred
                # task becomes concrete: at the moment it is actually started.
                with traced(trace, "task_prepare", "materialize_contract", task_id=task_id):
                    ensure_task_contract(workspace, task_id)
                with traced(trace, "task_prepare", "pec_claim", task_id=task_id):
                    pec_cmd(
                        workspace,
                        "claim",
                        task_id,
                        "--holder",
                        "make-campaign",
                        "--ttl-minutes",
                        str(task_budget(workspace, task_id, "task_budget_minutes")),
                    )
                state = "LEASED"
            emit(trace, "TASK_SELECTED", "task", "task_selected", task_id=task_id)
            if state == "LEASED":
                with traced(trace, "task_prepare", "task_worktree_create", task_id=task_id):
                    prepared = pec_cmd(workspace, "prepare", task_id)
                worktree = Path(str(prepared.get("worktree") or worktree))
            if state in {"LEASED", "PREPARED"} or not contract_path.is_file():
                with traced(trace, "task_prepare", "render_contract", task_id=task_id):
                    rendered = pec_cmd(workspace, "render-contract", task_id)
            else:
                rendered = {"contract": str(contract_path)}
            if state in {"LEASED", "PREPARED", "CONTRACTED", "FAILED", "VERIFYING"}:
                pec_cmd(workspace, "start", task_id, "--actor", "make-campaign")
        ensure_workspace_wired(worktree)
        emit(
            trace,
            "TASK_WORKTREE_READY",
            "task",
            "task_worktree_ready",
            task_id=task_id,
            metadata={"worktree": str(worktree)},
        )
        contract = json.loads(Path(str(rendered["contract"])).read_text(encoding="utf-8"))
        contract = fill_inferred_validation(Path(str(rendered["contract"])), contract, worktree)
        writable = [str(path) for path in (contract.get("writable_paths") or []) if path]
        if not writable:
            writable = task_output_locations(task)
        rel = writable[0]
        title = str(task.get("title") or task_id)
        writer = hooks.write_task_output or write_and_commit_output

        def rewrite_output(
            worktree: Path = worktree,
            rel: str = rel,
            title: str = title,
            writable: list[str] = writable,
        ) -> str:
            if hooks.write_task_output is None:
                return write_and_commit_output(
                    worktree,
                    rel,
                    title,
                    writable=writable,
                    commit_authorized=contract_allows_commit(contract),
                )
            return writer(worktree, rel, title)

        attempt_number: int | None = None

        def submit_attempt(
            worktree: Path = worktree,
            contract: dict[str, Any] = contract,
            task_id: str = task_id,
            task: dict[str, Any] = task,
        ) -> None:
            nonlocal attempt_number
            emit(trace, "TASK_WORKER_STARTED", "worker", "worker_started", task_id=task_id)
            with traced(trace, "worker", "worker_write", task_id=task_id):
                with timer.stage("task_worker", task_id=task_id):
                    run_worker_handoff(workspace, task, contract, worktree, hooks=hooks)
                candidate = rewrite_output()
            changed = committed_changed_files(worktree, contract["base_sha"], candidate)
            observed = observe_first_write(worktree, changed)
            if observed and task_id not in first_write_seen:
                first_write_seen.add(task_id)
                emit(
                    trace,
                    "TASK_FIRST_WRITE",
                    "filesystem_write",
                    "task_first_write",
                    task_id=task_id,
                    metadata={"path": observed[0], "changed_paths": observed[:50]},
                )
            declared_commands = [
                str(command) for command in (contract.get("validation_commands") or []) if command
            ]
            emit(
                trace,
                "TASK_VALIDATION_STARTED",
                "validation",
                "task_validation",
                status=pe_trace.STATUS_STARTED,
                task_id=task_id,
                metadata={"command_count": len(declared_commands)},
            )
            with timer.stage("task_validation", task_id=task_id):
                validation_results = run_declared_validations(
                    worktree,
                    declared_commands,
                    trace=trace,
                    task_id=task_id,
                    workspace=workspace,
                )
            emit(
                trace,
                "TASK_VALIDATION_FINISHED",
                "validation",
                "task_validation_finished",
                task_id=task_id,
                metadata={
                    "failed": sum(1 for item in validation_results if item["status"] != "PASS"),
                    "total": len(validation_results),
                },
            )
            receipt = {
                "schema": "program-execution-controller.attempt-receipt.v2",
                "task_id": task_id,
                "contract_digest": contract["contract_digest"],
                "program_digest": contract["program_digest"],
                "base_sha": contract["base_sha"],
                "candidate_sha": candidate,
                "changed_files": changed,
                "validation_results": validation_results,
                "produced_evidence": [],
                "residual_unknowns": [],
                "claimed_status": "completed",
            }
            receipt_path = workspace / "runtime" / f"{task_id}.attempt.json"
            _write_json_atomic(receipt_path, receipt)
            with traced(trace, "commit", "record_attempt", task_id=task_id):
                recorded = pec_cmd(
                    workspace, "record-attempt", task_id, "--receipt", str(receipt_path)
                )
            # Attempt identity is PEC state, never a counter of our own.
            if isinstance(recorded.get("attempt"), int):
                attempt_number = int(recorded["attempt"])

        def repair_attempt(task_id: str = task_id) -> None:
            """Take a FAILED verdict back to SUBMITTED as a new attempt.

            A verdict is final for the attempt that earned it. Repair therefore
            re-enters execution and submits fresh work rather than asking the
            controller to verify the same attempt a second time.
            """
            pec_cmd(workspace, "start", task_id, "--actor", "make-campaign")
            submit_attempt()

        if not already_submitted:
            submit_attempt()
        with timer.stage("task_verify", task_id=task_id):
            verification = traced_verify(
                workspace, task_id, trace=trace, attempt_number=attempt_number
            )
        decision = dispatch_kernel_change(verification)
        if decision["action"] == "skip_change":
            raise CampaignError(
                f"pec verify {task_id} INCOMPLETE: skip CHANGE ({decision['reason']}); "
                f"gates={json.dumps(incomplete_gates(verification), sort_keys=True)}. "
                "An INCOMPLETE verdict means the controller could not judge the attempt, "
                "usually because the contract declares no runnable validation command. "
                "Declare validation_commands for the task, or run with --fast to infer them."
            )
        if decision["action"] == "refuse":
            raise CampaignError(f"Diagnose First: {decision['reason']}")
        if decision["action"] == "change":
            emit(
                trace,
                "TASK_CHANGE_STARTED",
                "retry",
                "apply_fail_change",
                status=pe_trace.STATUS_STARTED,
                task_id=task_id,
                attempt_number=attempt_number,
                metadata={"reason": decision["reason"]},
            )
            with traced(
                trace,
                "retry",
                "apply_fail_change",
                task_id=task_id,
                attempt_number=attempt_number,
            ):
                apply_fail_change(
                    verification,
                    rewrite=repair_attempt,
                    reverify=lambda: traced_verify(
                        workspace, task_id, trace=trace, attempt_number=attempt_number
                    ),
                )
            verification = traced_verify(
                workspace, task_id, trace=trace, attempt_number=attempt_number
            )
            if verification.get("kernel_verdict") != "PASS":
                raise CampaignError(
                    f"pec verify {task_id} after CHANGE did not PASS: "
                    f"{verification.get('kernel_verdict') or verification.get('verdict')}; "
                    f"failed gates={decision.get('failed_gates')}"
                )
        if verification.get("verdict") != "PASSED_LOCAL":
            raise CampaignError(
                f"pec verify {task_id} did not PASS: {verification.get('verdict')}; "
                f"failed gates={json.dumps(failed_gates(verification), sort_keys=True)}"
            )
        evidence_id = str(verification["evidence_id"])
        evaluate_completion_gates(
            workspace, task, evidence_id, trace=trace, attempt_number=attempt_number
        )
        pec_cmd(
            workspace,
            "complete",
            task_id,
            "--actor",
            "make-campaign",
            "--evidence-id",
            evidence_id,
        )
        emit(
            trace,
            "TASK_COMPLETED",
            "task",
            "task_completed",
            task_id=task_id,
            attempt_number=attempt_number,
            metadata={"evidence_id": evidence_id},
        )
        publish_task_outcome(
            workspace,
            campaign_id,
            task,
            task_id,
            contract,
            verification,
            evidence_id,
            trace=trace,
        )
        if live_prs:
            item = by_stack.get(task_id) or {
                "task_id": task_id,
                "title": task.get("title") or task_id,
                "branch": pec_branch(str(task.get("wave_id") or "W0"), task_id),
                "pr_base": f"campaign/{campaign_id}",
            }
            with traced(trace, "publish", "open_task_pr", task_id=task_id):
                opened = maybe_open_task_pr(hooks, worktree, campaign_id, item)
            if opened and opened.get("number"):
                record_stack_pr(
                    workspace, task_id, int(opened["number"]), str(opened.get("url") or "")
                )
        completed.append(task_id)
    return {"completed": completed}


def default_execute(
    workspace: Path,
    campaign_id: str,
    *,
    hooks: Hooks,
    live_prs: bool,
    trace: pe_trace.ExecutionTrace | None = None,
    timer: Any | None = None,
) -> dict[str, Any]:
    """Execute through Peer Core; hook-owned writes retain the legacy test seam only."""
    if hooks.write_task_output is not None:
        return _default_execute_legacy(
            workspace,
            campaign_id,
            hooks=hooks,
            live_prs=live_prs,
            trace=trace,
            timer=timer,
        )
    return _default_execute_peer(
        workspace,
        campaign_id,
        hooks=hooks,
        live_prs=live_prs,
        trace=trace,
        timer=timer,
    )


def commit_host_emit(worktree: Path, campaign_id: str) -> None:
    if not is_git_repo(worktree):
        return
    campaign_dir = f"environment/program-execution/campaigns/{campaign_id}"
    run_cmd(
        ["git", "-C", str(worktree), "add", "--", campaign_dir],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    staged = run_cmd(
        ["git", "-C", str(worktree), "diff", "--cached", "--name-only", "--", campaign_dir],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if not (staged.stdout or "").strip():
        return
    commit = run_cmd(
        [
            "git",
            *_commit_identity_args(worktree),
            "-C",
            str(worktree),
            "commit",
            "-m",
            f"campaign: emit {campaign_id}",
            "--",
            campaign_dir,
        ],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if commit.returncode != 0:
        raise CampaignError(f"emit commit failed: {(commit.stderr or commit.stdout).strip()}")


def github_push_remote(worktree: Path, repository_id: str = HOST_REPO_DEFAULT) -> str:
    listed = run_cmd(
        ["git", "-C", str(worktree), "remote"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    remotes = (listed.stdout or "").split()
    origin = run_cmd(
        ["git", "-C", str(worktree), "remote", "get-url", "origin"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    url = (origin.stdout or "").strip()
    if url.startswith("https://github.com/") or url.startswith("git@github.com:"):
        return "origin"
    github = f"https://github.com/{repository_id}.git"
    if "github" not in remotes:
        added = run_cmd(
            ["git", "-C", str(worktree), "remote", "add", "github", github],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        if added.returncode != 0:
            raise CampaignError(
                f"cannot add github remote: {(added.stderr or added.stdout).strip()}"
            )
    return "github"


def require_remote_campaign_branch(worktree: Path, campaign_id: str) -> None:
    branch = f"campaign/{campaign_id}"
    for remote in ("github", "origin"):
        check = run_cmd(
            ["git", "-C", str(worktree), "rev-parse", "--verify", f"{remote}/{branch}"],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        if check.returncode == 0:
            return
        listed = run_cmd(
            ["git", "-C", str(worktree), "ls-remote", "--heads", remote, branch],
            timeout=GIT_TIMEOUT_S,
            env=git_env(),
        )
        if listed.returncode == 0 and branch in (listed.stdout or ""):
            return
    raise CampaignError(f"remote {branch} missing; push campaign branch before task PRs")


def push_integration_branch(worktree: Path, campaign_id: str) -> None:
    """Refused. The integration branch leaves the machine only via `make pr` (audit Y7)."""
    del worktree, campaign_id
    refuse_publication("push the campaign integration branch")


def default_close(
    workspace: Path,
    campaign_id: str,
    *,
    write_root: Path,
    host_repo: str,
    hooks: Hooks,
    merge_recorded: bool,
) -> dict[str, Any]:
    del host_repo, hooks
    if merge_recorded:
        # Merge is /l9-pr-remediation's authority; the merge loop that used to
        # follow this refusal was unreachable (audit Y7) and is gone.
        refuse_publication("merge recorded stack pull requests")
    # The verdict is the Controller's recommendation, read from a handoff it
    # exported over its own state -- never a literal the runner asserts.
    handoff_path = workspace / "receipts" / "handoffs" / "campaign-close-handoff.json"
    handoff = pec_cmd(
        workspace,
        "export-handoff",
        "--actor",
        "make-campaign",
        "--output",
        str(handoff_path),
    )
    verdict = str(handoff.get("recommended_program_verdict") or "INCONCLUSIVE")
    if verdict not in {"CONVERGED", "CONVERGED_WITH_NON_BLOCKING_RISKS"}:
        raise CampaignError(
            f"refuse to close {campaign_id}: Controller recommends {verdict}; "
            f"handoff {handoff.get('handoff_id')} at {handoff_path}"
        )
    closed = pec_cmd(
        workspace,
        "close",
        "--actor",
        "make-campaign",
        "--verdict",
        verdict,
        "--evidence",
        f"campaign_id={campaign_id}",
        "--evidence",
        f"handoff_id={handoff.get('handoff_id')}",
    )
    closure_receipt = str(closed.get("closure_receipt") or "")
    if not closure_receipt:
        raise CampaignError(
            f"pec close produced no Controller Closure Receipt for {campaign_id}; "
            "the campaign ledger cannot be projected without one",
            error_code="TERMINAL_AUTHORITY_MISSING",
        )
    # The in-repo ledger is a projection of the Controller's closure: it takes
    # the receipt, validates its identity and digest, and records the verdict
    # the receipt carries. The runner never hands it a verdict of its own.
    closer = _load_script("close_campaign", PE_ROOT / "campaigns/scripts/close_campaign.py")
    campaigns_root = write_root / "environment/program-execution/campaigns"
    closer.close_campaign(
        campaigns_root,
        campaign_id,
        Path(closure_receipt),
        "make-campaign",
        extra_evidence={"handoff_id": str(handoff.get("handoff_id") or "")},
        expected_verdict=verdict,
    )
    archived = closer.archive_completed(campaigns_root, campaign_id)
    return {"archived": str(archived)}


def target_head_sha(target_path: Path) -> str:
    sha = run_cmd(
        ["git", "-C", str(target_path), "rev-parse", "HEAD"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    value = (sha.stdout or "").strip()
    if sha.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", value):
        raise CampaignError(f"admit requires a reconciled 40-char target HEAD, got {value!r}")
    return value


def record_compiled_source(
    primed: Path, state: Any, *, key: str, value: dict[str, Any], reason: str
) -> None:
    """Persist the ``compile`` record a resume reads back (``recorded_value``).

    ``recorded_value`` needs both halves: the state names the stage's key and
    the cache holds the value under that key. The cache is written enabled
    whatever ``--fast`` says, because ``reconcile_resumed_source`` always reads
    it enabled. An existing state entry keeps its key and decision; only a
    missing one is recorded, through ``state`` itself so a caller holding that
    state in memory does not save over it later.
    """
    timing = _load_script("pe_timing", PE_ROOT / "scripts/pe_timing.py")
    prepare = _load_script("pe_prepare_state", PE_ROOT / "scripts/pe_prepare_state.py")
    timing.StageCache(primed, enabled=True).put("compile", key, value)
    if str((state.stages.get("compile") or {}).get("key") or "") != key:
        state.record("compile", key=key, decision=prepare.Decision(False, reason))


def reconcile_resumed_source(
    *,
    campaign_id: str,
    source: Path,
    pec_workspace: Path,
    l9_home: Path,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Refuse or absorb authored-source drift before a resumed runtime executes.

    Compares the campaign source on disk with the shape the prepared runtime
    was compiled from (`PREPARE_STATE.json`, `compile.source`). A per-task edit
    is relocked through the Controller, exactly as a fresh `make campaign`
    would do it; an edit to the program body or the task set cannot be
    absorbed and stops the resume with `SOURCE_DRIFT_ON_RESUME`. No recorded
    shape means the runtime was prepared before this record existed. That is
    not attested automatically: ``attest_resume_source`` is an explicit
    operator command because Controller ``EXACT_MATCH`` compares Blueprint to
    Program Lock and does not prove the current source produced the runtime.
    """
    if not source.is_file():
        raise CampaignError(
            f"{campaign_id}: the campaign source is unavailable at {source}; "
            "refusing to resume without authored-source provenance",
            error_code="RESUME_SOURCE_UNVERIFIED",
        )
    shape = campaign_source_shape(source)
    if shape is None:
        raise CampaignError(
            f"{campaign_id}: campaign source {source} is not a campaign-source document; "
            "refusing to resume against it",
            error_code="SOURCE_DRIFT_ON_RESUME",
        )
    timing = _load_script("pe_timing", PE_ROOT / "scripts/pe_timing.py")
    prepare = _load_script("pe_prepare_state", PE_ROOT / "scripts/pe_prepare_state.py")
    primed = l9_home / "primed" / campaign_id
    reuse = prepare.PrepareCache(
        timing.StageCache(primed, enabled=True),
        prepare.PrepareState.load(primed / "PREPARE_STATE.json", campaign_id=campaign_id),
    )
    cached = reuse.recorded_value("compile")
    recorded = (cached or {}).get("source") if isinstance(cached, dict) else None
    if not isinstance(recorded, dict):
        # EXACT_MATCH is Blueprint-vs-Lock, not source-to-Blueprint. Writing
        # the current source here would make edited_task_ids compare the
        # edited source with itself and resume an obsolete Blueprint.
        raise CampaignError(
            f"{campaign_id}: the prepared runtime records no compiled source shape for "
            f"{source}, so this resume cannot tell an edited source from the one the "
            "Blueprint was compiled from. Once you have verified that this source is the "
            "one that produced the runtime's Blueprint, record it with "
            f"`run_campaign.py attest-resume-source --campaign-id {campaign_id} "
            f"--source {source}` and re-run make campaign; otherwise rebuild the runtime",
            error_code="RESUME_SOURCE_UNVERIFIED",
        )
    edited = edited_task_ids(shape, recorded)
    if edited is None:
        raise CampaignError(
            f"{campaign_id}: the campaign source changed its program body or task set since "
            "the runtime was prepared; a resume cannot absorb that. Run make campaign "
            "without a live runtime (or quarantine it) to rebuild from the new source.",
            error_code="SOURCE_DRIFT_ON_RESUME",
        )
    if not edited:
        return {"status": "CURRENT"}
    adopted = adopt_changed_definitions(pec_workspace, edited)
    if adopted is None:
        raise CampaignError(
            f"{campaign_id}: edited task definitions {edited} cannot be absorbed by the live "
            "runtime (pec relock refused); rebuild from the new source instead of resuming",
            error_code="SOURCE_DRIFT_ON_RESUME",
        )
    key = str((reuse.state.stages.get("compile") or {}).get("key") or "")
    if key:
        reuse.store("compile", key, {**cached, "source": shape})
    log(f"resume {campaign_id}: relocked edited definitions {', '.join(edited)}")
    return {"status": "RELOCKED", "relocked": edited, "adopted": adopted}


def admit_resume_identity(pec_workspace: Path, campaign_id: str) -> dict[str, Any]:
    """Prove the live runtime still describes the Program on disk, or stop.

    Asks the Controller (`pec admit-resume`) rather than reimplementing drift
    classification here. TASK_SCOPED_DRIFT is absorbed through the canonical
    relock with exactly the scope the Controller named, then re-admitted; the
    relock is never trusted to have produced EXACT_MATCH without asking again.
    """
    verdict = _admit_resume(pec_workspace)
    decision = str(verdict.get("decision") or "UNKNOWN")
    if decision == "TASK_SCOPED_DRIFT":
        scope = [str(item) for item in (verdict.get("relock_scope") or [])]
        adopted = adopt_changed_definitions(pec_workspace, scope)
        if adopted is None:
            raise CampaignError(
                f"resume {campaign_id}: task definitions {scope} drifted and the Controller "
                "refused to relock them; rebuild instead of resuming",
                error_code="RESUME_SOURCE_MISMATCH",
            )
        log(f"resume {campaign_id}: relocked drifted definitions {', '.join(scope)}")
        verdict = _admit_resume(pec_workspace)
        decision = str(verdict.get("decision") or "UNKNOWN")
    if decision != "EXACT_MATCH":
        reasons = "; ".join(str(item) for item in (verdict.get("reasons") or [])) or decision
        raise CampaignError(
            f"resume {campaign_id}: the live runtime does not describe the Program on disk "
            f"({decision}: {reasons}); refusing to execute",
            error_code="RESUME_SOURCE_MISMATCH" if decision != "LOCK_INVALID" else "LOCK_INVALID",
        )
    return verdict


def _admit_resume(pec_workspace: Path) -> dict[str, Any]:
    """`pec admit-resume`, read-only; a non-zero exit still carries the verdict."""
    result = run_cmd(
        [sys.executable, str(PEC), "admit-resume", "--workspace", str(pec_workspace)],
        timeout=PEC_TIMEOUT_S,
    )
    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        payload = {}
    if not isinstance(payload, dict) or "decision" not in payload:
        detail = (result.stderr or result.stdout or "").strip()
        raise CampaignError(
            f"pec admit-resume gave no verdict: {detail}", error_code="RESUME_SOURCE_MISMATCH"
        )
    return payload


def attest_resume_source(
    *,
    campaign_id: str,
    l9_home: Path,
    repo_root: Path | None,
    source: Path | None = None,
) -> dict[str, Any]:
    """Record the compiled-source shape for a runtime prepared before it existed.

    The one documented reconciliation for RESUME_SOURCE_UNVERIFIED. It records
    nothing unless the Controller admits the Blueprint on disk against the
    active lock as EXACT_MATCH, so the shape written is the shape of the
    Program the runtime actually froze.

    ``source`` names the authored source when it is not the emitted
    ``campaigns/<id>/CAMPAIGN_SOURCE.yaml``: a rendered plan's source lives
    where /l9-plan rendered it (the plan's ``campaign_source``), and the
    resume reconciles against that path.
    """
    pec_workspace = l9_home / "programs" / campaign_id
    if not resumable_workspace(pec_workspace):
        raise CampaignError(f"{campaign_id}: no live runtime at {pec_workspace}")
    launch = json.loads((pec_workspace / "runtime" / "LAUNCH.json").read_text(encoding="utf-8"))
    host = str(launch.get("host_worktree") or launch.get("host_tree") or "")
    write_root = repo_root.resolve() if repo_root is not None else Path(host).resolve()
    if source is None:
        source = campaign_source_path(write_root, campaign_id)
    else:
        source = source.resolve()
    shape = campaign_source_shape(source) if source.is_file() else None
    if shape is None:
        raise CampaignError(f"{campaign_id}: campaign source unavailable at {source}")
    verdict = _admit_resume(pec_workspace)
    if verdict.get("decision") != "EXACT_MATCH":
        raise CampaignError(
            f"{campaign_id}: cannot attest the source shape; the Controller reports "
            f"{verdict.get('decision')}: {'; '.join(verdict.get('reasons') or [])}",
            error_code="RESUME_SOURCE_MISMATCH",
        )
    timing = _load_script("pe_timing", PE_ROOT / "scripts/pe_timing.py")
    prepare = _load_script("pe_prepare_state", PE_ROOT / "scripts/pe_prepare_state.py")
    primed = l9_home / "primed" / campaign_id
    reuse = prepare.PrepareCache(
        timing.StageCache(primed, enabled=True),
        prepare.PrepareState.load(primed / "PREPARE_STATE.json", campaign_id=campaign_id),
    )
    cached = reuse.recorded_value("compile")
    key = str((reuse.state.stages.get("compile") or {}).get("key") or "") or "attested"
    record_compiled_source(
        primed,
        reuse.state,
        key=key,
        value={**(cached if isinstance(cached, dict) else {}), "source": shape},
        reason="operator_attested",
    )
    return {
        "status": "ATTESTED",
        "campaign_id": campaign_id,
        "source": str(source),
        "program_digest": verdict.get("program_digest"),
    }


def _campaign_authority_module() -> Any:
    return _load_script("pe_campaign_authority", PE_ROOT / "scripts/campaign_authority.py")


def admit_invocation() -> tuple[dict[str, Any], dict[str, Any]]:
    """The profile's campaign authority and the record of who invoked this run.

    Program Execution runs only at the stage the Autonomy Surface Profile names
    (an absent block or an unknown stage still executes nothing). Who invokes
    it is not a gate (CL16, operator decision 2026-12-08): any agent instructed
    to use it may. The invocation record is traceability only; it never
    refuses.
    """
    module = _campaign_authority_module()
    try:
        authority = module.load_campaign_authority(GOV_ROOT)
    except module.CampaignAuthorityError as exc:
        raise CampaignError(str(exc), error_code=exc.code) from exc
    return authority, module.invocation_record(authority)


def default_bind_projection(authority: dict[str, Any]) -> dict[str, Any]:
    """Bind the run to the admitted coding-agent execution projection.

    The projection is a property of the run and its workers' contract, not of
    the invoking session: the invoker's own /coding-agent mode is no
    precondition (CL16). The binding is still refused unless the profile's own
    status reader verifies the bundle as admitted and current, and a resume
    under a different bundle is refused (PROJECTION_BINDING_DRIFT). Live path
    never honors a skip env; tests inject Hooks.bind_projection.
    """
    module = _campaign_authority_module()
    try:
        return module.bind_coding_projection(GOV_ROOT, authority)
    except module.CampaignAuthorityError as exc:
        raise CampaignError(str(exc), error_code=exc.code) from exc


def record_campaign_admission(
    pec_workspace: Path,
    invocation: dict[str, Any],
    binding: dict[str, Any],
    *,
    trace: pe_trace.ExecutionTrace | None,
) -> None:
    """Persist who invoked this run (audit only, CL16) and what the pipeline was bound to."""
    module = _campaign_authority_module()
    record = dict(invocation)
    if record.get("campaign_id") in (None, "", "unknown"):
        record["campaign_id"] = pec_workspace.name
    try:
        module.record_projection_binding(pec_workspace, binding)
        module.record_invocation(pec_workspace, record)
    except module.CampaignAuthorityError as exc:
        raise CampaignError(str(exc), error_code=exc.code) from exc
    emit(
        trace,
        "CAMPAIGN_ADMITTED",
        "authority",
        "invocation_record_and_projection_binding",
        metadata={
            "stage": record.get("stage"),
            "invoker_role": (record.get("invoker") or {}).get("role"),
            "instruction_digest": record.get("instruction_digest"),
            "profile_ref": binding.get("profile_ref"),
            "bundle_revision": binding.get("bundle_revision"),
            "projection_status": binding.get("status"),
        },
    )


def resumed_stage_timer(timing: Any, pec_workspace: Path) -> Any:
    """A stage timer that continues the interrupted run's record.

    A fresh `StageTimer(workspace)` starts empty and its first flush replaces
    `runtime/TIMINGS.json`, so resuming used to erase how long preparation and
    the completed tasks took. The stages already recorded are carried forward;
    an unreadable record is not trusted and the timer starts empty.
    """
    timer = timing.StageTimer(pec_workspace)
    recorded = pec_workspace / "runtime" / "TIMINGS.json"
    try:
        prior = json.loads(recorded.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return timer
    stages = prior.get("stages") if isinstance(prior, dict) else None
    if isinstance(stages, list):
        timer.stages = [dict(item) for item in stages if isinstance(item, dict) and "stage" in item]
    return timer


def publish_completed_campaign(
    report: CampaignReport,
    pec_workspace: Path,
    campaign_id: str,
    *,
    executed: bool,
    hooks: Hooks,
    trace: pe_trace.ExecutionTrace | None,
) -> CampaignReport:
    """The `pr` stage: every task COMPLETED, then the governance SSOT `make pr`.

    The campaign's last act. Nothing merges here; the PR it opens is handed to
    /l9-pr-remediation like any other.
    """
    if not executed:
        raise CampaignError(
            "refuse to publish before every task is COMPLETED",
            exit_code=2,
            error_code="CAMPAIGN_NOT_COMPLETE",
        )
    log(f"publish {campaign_id} through the governance SSOT make pr")
    with traced(trace, "pr", "make_pr_ssot"):
        publication = (hooks.make_pr or default_make_pr)(pec_workspace, campaign_id)
    report.host_pr = str(publication.get("url") or "")
    number = publication.get("number")
    report.host_pr_number = int(number) if number is not None else None
    report.program_blockers = []
    report.stages_completed.append("pr")
    log(
        f"campaign complete: published {report.host_pr} "
        f"(head {publication.get('head_branch')} -> {publication.get('base')}); "
        "merge stays /l9-pr-remediation"
    )
    return report


def resume_live_campaign(
    *,
    campaign_id: str,
    seed: dict[str, Any],
    submitted_source: Path | None,
    requested_until: str,
    until: str,
    primary: Path,
    repo_root: Path | None,
    l9_home: Path,
    host_repo: str,
    hooks: Hooks,
    trace: pe_trace.ExecutionTrace | None = None,
) -> CampaignReport:
    """Continue an armed campaign instead of quarantining its live pec workspace.

    Re-running make campaign for an id whose runtime is active used to move
    $L9_ROOT/programs/<id> aside, stranding the leased worktree and every
    recorded attempt. An active LAUNCH.json means execute, not re-arm.
    """
    pec_workspace = l9_home / "programs" / campaign_id
    launch = json.loads((pec_workspace / "runtime" / "LAUNCH.json").read_text(encoding="utf-8"))
    if str(launch.get("campaign_id") or "").strip() != campaign_id:
        raise CampaignError(
            f"LAUNCH.json campaign_id {launch.get('campaign_id')!r} is not {campaign_id}"
        )
    host = str(launch.get("host_worktree") or launch.get("host_tree") or "")
    if repo_root is not None:
        write_root = repo_root.resolve()
    elif host:
        write_root = Path(host).resolve()
    else:
        raise CampaignError(f"resume {campaign_id}: LAUNCH.json has no host worktree")
    refuse_write_to_dirty_primary(primary, write_root)
    target_worktree = str(launch.get("target_worktree") or launch.get("target_tree") or "")
    report = CampaignReport(
        campaign_id=campaign_id,
        until=requested_until,
        worktree=str(write_root),
        primary=str(primary),
        blueprint=str(launch.get("blueprint") or (l9_home / "blueprints" / campaign_id)),
        pec_workspace=str(pec_workspace),
        program_blockers=default_program_blockers(campaign_id, armed=True),
    )
    resume_blueprint = Path(report.blueprint)
    resume_blueprint_inventory = blueprint_byte_inventory(resume_blueprint)
    # The authored source is not runtime state, but a resume that never looks
    # at it would execute a lock the operator has since edited underneath. Ask
    # the source what moved: per-task edits are relocked, anything wider is a
    # different program wearing the same id and is refused.
    # Direct campaign-source inputs must bind the exact document this invocation
    # submitted. Activation/plan inputs have no source document of their own,
    # so they reconcile the persisted authored source at the recorded host.
    # Missing persisted source remains RESUME_SOURCE_UNVERIFIED.
    resume_source = submitted_source or campaign_source_path(write_root, campaign_id)
    reconcile_resumed_source(
        campaign_id=campaign_id,
        source=resume_source,
        pec_workspace=pec_workspace,
        l9_home=l9_home,
        repo_root=write_root,
    )
    # Immutable Program identity is the Controller's decision, taken from the
    # semantic delta between the active lock and the compiled Blueprint. The
    # source comparison above is one execution safety check; it never decides
    # Program equivalence. Only EXACT_MATCH executes; TASK_SCOPED_DRIFT goes
    # through the canonical relock and is re-admitted; anything wider stops.
    admit_resume_identity(pec_workspace, campaign_id)
    # A resumed run is a new run: it needs the operator's invocation again and
    # the projection must still be the one this campaign was bootstrapped under.
    campaign_authority, invocation = admit_invocation()
    with traced(trace, "bootstrap", "bind_coding_projection"):
        projection_binding = (hooks.bind_projection or default_bind_projection)(campaign_authority)
    record_campaign_admission(pec_workspace, invocation, projection_binding, trace=trace)
    log(f"resume {campaign_id} (runtime active; workspace kept, not quarantined)")
    report.stages_completed.append("resume")
    target = seed.get("target") if isinstance(seed.get("target"), dict) else {}
    target_lifecycle = str(target.get("lifecycle") or "existing_repository")
    repository_id = str(target.get("repository_id") or host_repo)
    target_path = Path(target_worktree) if target_worktree else None
    if target_path is not None and target_path.exists() and is_git_repo(target_path):
        strip_session_residue(target_path)
        if is_dirty(target_path):
            raise CampaignError(
                f"target checkout is dirty: {target_path}; "
                "PE will not attach to a leftover local tree — quarantine and recreate "
                "from the remote default (IB-Odoo_19: origin/Staging)"
            )
        if target_lifecycle == "pre_birth_local_execution_workspace":
            default_ensure_pre_birth_workspace(target_path)
        else:
            with traced(trace, "reconcile", "ensure_target_history"):
                ensure_target_history(target_path, repository_id)
            # A resumed run re-fetches the source's declared evidence refs (#1448).
            if resume_source.is_file():
                fetch_evidence_refs(target_path, load_yaml(resume_source))
    log(f"execute {campaign_id}")
    timing = _load_script("pe_timing", PE_ROOT / "scripts/pe_timing.py")
    timer = resumed_stage_timer(timing, pec_workspace)
    with timer.stage("execute", resumed=True):
        with traced(trace, "execute", "execute"):
            if hooks.execute is not None:
                hooks.execute(pec_workspace, campaign_id)
            elif (pec_workspace / "runtime" / "program-lock.json").is_file():
                prepare_campaign_budgets(pec_workspace, resume_source)
                default_execute(
                    pec_workspace,
                    campaign_id,
                    hooks=hooks,
                    live_prs=False,
                    trace=trace,
                    timer=timer,
                )
    assert_blueprint_immutable(resume_blueprint, resume_blueprint_inventory, phase="resume_execute")
    executed = False
    if (pec_workspace / "runtime" / "program-lock.json").is_file():
        executed = all_required_tasks_completed(pec_workspace)
    report.timings = timer.report()
    # A resumed campaign reports the same progress projection a fresh one does.
    # Without it `runtime/PROGRESS.json` was missing after an interrupted run,
    # or kept the counts of the run that was interrupted.
    log(
        render_progress(
            pec_workspace,
            campaign_id=campaign_id,
            timer=timer,
            timing=timing,
            published="PENDING" if should_run(until, "pr") else "NOT STARTED",
        )
    )
    report.program_blockers = default_program_blockers(campaign_id, armed=True, executed=executed)
    report.stages_completed.append("execute")
    with traced(trace, "commit", "commit_host_emit"):
        commit_host_emit(write_root, campaign_id)
    if not should_run(until, "pr"):
        log("campaign complete: local commits only (until=execute); not published")
        return report
    report = publish_completed_campaign(
        report, pec_workspace, campaign_id, executed=executed, hooks=hooks, trace=trace
    )
    return report


def run_campaign(
    intent_path: Path,
    *,
    until: str = AUTONOMOUS_LAST_STAGE,
    primary: Path | None = None,
    worktree: Path | None = None,
    repo_root: Path | None = None,
    l9_root: Path | None = None,
    host_repo: str = HOST_REPO_DEFAULT,
    target_override: str | None = None,
    hooks: Hooks | None = None,
    fast: bool | None = None,
    target_checkout: Path | None = None,
) -> CampaignReport:
    """Run the campaign and leave a forensic execution trace behind it.

    Every invocation gets its own run_id, so a resumed campaign keeps the
    campaign identity and starts a new run. The trace is unbound until the
    seed names a campaign: events emitted before that are buffered and
    flushed into `<pec workspace>/telemetry/events.jsonl` on bind.
    """
    trace = pe_trace.ExecutionTrace()
    try:
        # Category "campaign" is deliberately outside the §21 time buckets:
        # this span is the wall clock, and bucketing it would double-count
        # every stage inside it.
        with traced(
            trace,
            "campaign",
            "campaign_run",
            metadata={"until": until, "host_repo": host_repo},
        ):
            return _run_campaign_stages(
                intent_path,
                until=until,
                primary=primary,
                worktree=worktree,
                repo_root=repo_root,
                l9_root=l9_root,
                host_repo=host_repo,
                target_override=target_override,
                hooks=hooks,
                fast=fast,
                trace=trace,
                target_checkout=target_checkout,
            )
    finally:
        auto_harvest(trace)


@dataclass
class _CampaignRun:
    """Everything one campaign run carries between its stages.

    `_run_campaign_stages` used to be one 670-line function. The org semgrep
    taint rules analyze a function in time that grows with (live variables x
    statements), and that one function alone consumed half of the per-file
    budget -- the gate went `incomplete` the moment the file grew. Each stage
    below is the same code over this shared record instead of one scope.
    """

    fast: bool
    hooks: Hooks
    host_repo: str
    host_root: Path
    intent_path: Path
    l9_home: Path
    primary: Path
    requested_until: str
    until: str
    blueprint: Any = None
    campaign_id: Any = None
    campaign_source_doc: Any = None
    compile_generation: Any = None
    compile_input: Any = None
    ensure_target_checkout_once: Any = None
    pec_workspace: Any = None
    prepare: Any = None
    primed_root: Any = None
    repo_root: Any = None
    report: Any = None
    repository_id: Any = None
    resolved_intent: Any = None
    reuse: Any = None
    scoped_resume: Any = None
    seed: Any = None
    source_of_truth: str = ""
    stack_proof_path: Any = None
    target_checkout: Any = None
    target_override: Any = None
    target_path: Any = None
    target_worktree: Any = None
    timer: Any = None
    timing: Any = None
    trace: Any = None
    accepted_blueprint_inventory: Any = None
    worktree: Any = None
    write_root: Any = None


def _stage_classify_and_prime(run: _CampaignRun) -> CampaignReport | None:
    fast = run.fast
    hooks = run.hooks
    host_repo = run.host_repo
    host_root = run.host_root
    intent_path = run.intent_path
    l9_home = run.l9_home
    primary = run.primary
    repo_root = run.repo_root
    requested_until = run.requested_until
    target_checkout = run.target_checkout
    target_override = run.target_override
    timer = run.timer
    timing = run.timing
    trace = run.trace
    until = run.until

    with traced(
        trace, "input", "input_classification", metadata={"intent": str(intent_path)}
    ) as classified:
        # Classify once, before any stage can create a worktree, mutate a blueprint,
        # or touch PEC state. An unsupported input fails here in milliseconds.
        kinds = campaign_input_module().CampaignInputKind
        classification = classify_campaign_input(intent_path)
        campaign_source_doc: dict[str, Any] | None = None
        architecture_receipt: dict[str, Any] | None = None
        if classification.kind is kinds.ARCHITECTURE_INTENT_V1:
            # Semantic compilation runs here, in the classification stage, for
            # the same reason classification does: a source that cannot be
            # compiled must fail before a worktree, a Blueprint, or any PEC
            # state exists. Its only output is a compiler artifact under
            # primed/, which is not an executing workspace.
            compile_architecture = hooks.compile_architecture or default_compile_architecture
            try:
                architecture_receipt = compile_architecture(
                    classification.path,
                    target=target_override or os.environ.get("TARGET"),
                    admission=classification.admission or "declared",
                    repo_root=host_root,
                    primed_dir=l9_home / "primed",
                    # Read-only grounding against an existing local clone, when
                    # the operator names one. Nothing is created here: this stage
                    # runs before any side effect, and materializing a checkout
                    # to inspect it would be one.
                    target_checkout=existing_target_checkout(target_checkout),
                )
            except architecture_module().ArchitectureCompileError as exc:
                # Presented the same way whoever raised it: the refusal already
                # states that nothing ran, and it is written to be pasted to an
                # operator rather than summarized.
                raise CampaignError(exc.render(), exit_code=exc.exit_code) from exc
            resolved_intent = Path(str(architecture_receipt["campaign_source"]))
            campaign_source_doc = load_yaml(resolved_intent)
            seed = campaign_input_module().seed_view(campaign_source_doc or {})
            log(
                "architecture compiled: "
                f"{architecture_receipt['coverage']['status']} coverage, "
                f"{architecture_receipt['task_count']} tasks, "
                f"{architecture_receipt['blocked_task_count']} blocked"
            )
            classified["architecture_source_sha256"] = str(architecture_receipt["source"]["sha256"])
            classified["coverage_status"] = str(architecture_receipt["coverage"]["status"])
        elif classification.kind is kinds.CAMPAIGN_SOURCE_V2:
            # Same preflight authority as `campaign-check-input`, called here so a
            # deterministic source defect cannot reach `isolate worktree`. Not a
            # second copy of the rules: one function, two callers.
            # The same target tree `--check-input` reads, so a slash-less scope
            # entry naming a directory is decided identically by both callers.
            campaign_input_module().preflight(
                classification, target_checkout=existing_target_checkout(target_checkout)
            )
            campaign_source_doc = classification.document
            resolved_intent = classification.path
            seed = campaign_input_module().seed_view(campaign_source_doc or {})
        else:
            resolved_intent = resolve_operator_intent(
                intent_path,
                host_root=host_root,
                target_override=target_override or os.environ.get("TARGET"),
                primed_dir=l9_home / "primed",
            )
            seed = load_activate_seed(resolved_intent)
        campaign_id = str(seed["campaign_id"]).strip()
        if not campaign_id:
            raise CampaignError(f"campaign input has no campaign_id: {intent_path}")
        log(f"PE campaign input: {classification.kind.value}")
        log(f"campaign id: {campaign_id}")
        refuse_hash_campaign_id(campaign_id)
        classified["campaign_id"] = campaign_id
        classified["resolved_intent"] = str(resolved_intent)
    if trace is not None:
        trace.bind(l9_home / "programs" / campaign_id, campaign_id=campaign_id)
    pec_workspace = l9_home / "programs" / campaign_id
    if (
        should_run(until, "execute")
        and resumable_workspace(pec_workspace)
        and not live_lock_missing_seed_paths(seed, pec_workspace)
    ):
        return resume_live_campaign(
            campaign_id=campaign_id,
            seed=seed,
            submitted_source=resolved_intent if campaign_source_doc is not None else None,
            requested_until=requested_until,
            until=until,
            primary=primary,
            repo_root=repo_root,
            l9_home=l9_home,
            host_repo=host_repo,
            hooks=hooks,
            trace=trace,
        )
    primed_root = l9_home / "primed"
    cache = timing.StageCache(primed_root / campaign_id, enabled=fast)
    # The cache and the prepare-state record live under `primed/`, deliberately
    # outside the pec workspace and the blueprint: those two get stepped aside on
    # rebuild, and evidence of what was already prepared must survive that.
    prepare = _load_script("pe_prepare_state", PE_ROOT / "scripts/pe_prepare_state.py")
    reuse = prepare.PrepareCache(
        cache,
        prepare.PrepareState.load(
            primed_root / campaign_id / "PREPARE_STATE.json", campaign_id=campaign_id
        ),
    )
    stack_fn = hooks.context7_stack or default_context7_stack
    log(f"stack-proof {campaign_id}")
    # Network-backed research is the single most expensive preparation stage and
    # the one most likely to be retried; keyed on the seed, a retry that changed
    # nothing reuses the receipt instead of re-priming.
    stack_key = timing.fingerprint(seed)

    def _stack_receipt_survives(cached: Any) -> bool:
        return Path(str((cached or {}).get("path") or "")).is_file()

    with reuse.stage(timer, "stack_proof", stack_key, verify=_stack_receipt_survives) as staged:
        if staged.reused:
            stack_receipt = dict(staged.value)
        else:
            with traced(trace, "research", "context7_stack_proof"):
                # The receipt is keyed on the whole seed, so any edit misses here
                # and the proof is rebuilt. Rebuilding it is cheap; re-proving
                # each tool over the network is not, so the default proof reuses
                # per-tool evidence that the edit did not invalidate.
                if hooks.context7_stack is not None:
                    stack_receipt = stack_fn(seed, primed_root)
                else:
                    stack_receipt = stack_fn(seed, primed_root, cache)
            staged.value = dict(stack_receipt)
    stack_proof_path = Path(
        str((stack_receipt or {}).get("path") or (primed_root / campaign_id / "stack-proof.json"))
    )

    run.campaign_id = campaign_id
    run.campaign_source_doc = campaign_source_doc
    run.pec_workspace = pec_workspace
    run.prepare = prepare
    run.primed_root = primed_root
    run.resolved_intent = resolved_intent
    run.reuse = reuse
    run.seed = seed
    run.stack_proof_path = stack_proof_path
    return None


def _stage_isolate_and_emit(run: _CampaignRun) -> CampaignReport | None:
    campaign_id = run.campaign_id
    campaign_source_doc = run.campaign_source_doc
    fast = run.fast
    hooks = run.hooks
    l9_home = run.l9_home
    primary = run.primary
    primed_root = run.primed_root
    repo_root = run.repo_root
    requested_until = run.requested_until
    resolved_intent = run.resolved_intent
    reuse = run.reuse
    seed = run.seed
    stack_proof_path = run.stack_proof_path
    timer = run.timer
    timing = run.timing
    trace = run.trace
    until = run.until
    worktree = run.worktree

    with timer.stage("isolate"):
        if repo_root is not None:
            write_root = repo_root.resolve()
        else:
            write_root = (worktree or (l9_home / "gov-worktrees" / campaign_id)).resolve()
            with traced(trace, "workspace", "isolate_worktree"):
                write_root = isolate_worktree(
                    primary,
                    campaign_id,
                    write_root,
                    git_fn=hooks.git,
                    trace=trace,
                    writable_root=l9_home,
                ).resolve()
    refuse_write_to_dirty_primary(primary, write_root)

    report = CampaignReport(
        campaign_id=campaign_id,
        until=requested_until,
        worktree=str(write_root),
        primary=str(primary),
        blueprint=str(l9_home / "blueprints" / campaign_id),
        pec_workspace=str(l9_home / "programs" / campaign_id),
        program_blockers=default_program_blockers(campaign_id, armed=False),
        mode="fast" if fast else "standard",
    )

    compile_activation = hooks.compile_activation or default_compile_activation
    if campaign_source_doc is not None:
        # A campaign source is already the fully projected artifact the plan
        # window exists to produce. Running it through projection and the
        # activation compiler would rebuild it from a weaker representation —
        # the exact loss this route avoids. `plan_status` is optional in
        # campaign-source.schema.json, so an omitted property is admitted as
        # Ready. An explicitly declared value is read as written: a malformed
        # or non-ready declaration still refuses the seal rather than falling
        # back to the default.
        if "plan_status" not in campaign_source_doc:
            log("campaign: direct campaign source omits plan_status; defaulting admission to Ready")
            plan_status = "Ready"
        else:
            plan_status = str(campaign_source_doc.get("plan_status") or "").strip()
        if plan_status not in {"Ready", "ConditionallyReady"}:
            raise CampaignError(
                f"plan_status {plan_status!r} is not Ready or ConditionallyReady; refuse seal"
            )
        log("compiler: compile_campaign_source (direct, no activation rebuild)")
        log(f"emit {campaign_id} into {write_root}")
        emitted = campaign_source_path(write_root, campaign_id)
        emit_key = timing.fingerprint(campaign_source_doc, str(write_root))
        with reuse.stage(timer, "emit", emit_key, outputs=[emitted]) as staged:
            if not staged.reused:
                with traced(trace, "compile", "place_campaign_source"):
                    place_campaign_source(campaign_source_doc, write_root, campaign_id)
                staged.value = {"path": str(emitted)}
    else:
        plan_fn = hooks.plan_window or default_plan_window
        log(f"plan-window {campaign_id}")
        plan_key = timing.fingerprint(seed, stack_proof_path)

        def _planned_intent_survives(receipt: Any) -> bool:
            # The receipt is only reusable while the intent it projected is still
            # on disk; the next stage reads that file.
            declared = str((receipt or {}).get("intent_path") or "")
            return not declared or Path(declared).is_file()

        with reuse.stage(timer, "plan_window", plan_key, verify=_planned_intent_survives) as staged:
            if staged.reused:
                plan_receipt = staged.value
            else:
                with traced(trace, "planning", "plan_window") as planned:
                    plan_receipt = plan_fn(seed, primed_root / campaign_id, stack_proof_path)
                    planned["plan_status"] = str(plan_receipt.get("plan_status") or "")
                staged.value = plan_receipt
        projected_intent = Path(str(plan_receipt.get("intent_path") or resolved_intent))
        if str(plan_receipt.get("plan_status") or "") not in {"Ready", "ConditionallyReady"}:
            if hooks.compile_activation is None:
                raise CampaignError(
                    f"plan_status {plan_receipt.get('plan_status')!r} is not Ready or "
                    "ConditionallyReady; refuse seal"
                )
        log(f"emit {campaign_id} into {write_root}")
        activation_input = projected_intent if projected_intent.is_file() else resolved_intent
        emitted = campaign_source_path(write_root, campaign_id)
        emit_key = timing.fingerprint(activation_input, str(write_root))
        with reuse.stage(timer, "emit", emit_key, outputs=[emitted]) as staged:
            if not staged.reused:
                with traced(trace, "compile", "compile_activation"):
                    compile_activation(activation_input, write_root)
                staged.value = {"path": str(emitted)}
    assert_allowed_campaign_dir(write_root, campaign_id)
    target = seed.get("target") if isinstance(seed.get("target"), dict) else {}
    if str(target.get("lifecycle") or "") == "pre_birth_local_execution_workspace":
        target_worktree = pre_birth_target_worktree(target)
    else:
        target_worktree = str(l9_home / "program-worktrees" / campaign_id)
    mark_host_campaign_active(
        write_root,
        campaign_id,
        pec_workspace=report.pec_workspace,
        blueprint=report.blueprint,
        target_worktree=target_worktree,
    )
    log("host status in_progress (active, not planned)")
    report.stages_completed.append("activate")
    if not should_run(until, "blueprint"):
        write_launch_pointer(
            Path(report.pec_workspace),
            campaign_id=campaign_id,
            blueprint=report.blueprint,
            target_worktree=target_worktree,
            host_worktree=str(write_root),
            stage="activate",
        )
        return report

    run.report = report
    run.target_worktree = target_worktree
    run.write_root = write_root
    return None


def _stage_blueprint(run: _CampaignRun) -> CampaignReport | None:
    campaign_id = run.campaign_id
    fast = run.fast
    hooks = run.hooks
    report = run.report
    reuse = run.reuse
    stack_proof_path = run.stack_proof_path
    target_worktree = run.target_worktree
    timer = run.timer
    timing = run.timing
    trace = run.trace
    until = run.until
    write_root = run.write_root

    source = campaign_source_path(write_root, campaign_id)
    blueprint = Path(report.blueprint)
    # Fingerprint the campaign's own inputs only. Folding a shared registry in
    # meant registering an unrelated campaign invalidated this one's prepared
    # runtime and forced a full rebuild.
    compile_input = pe_trace.fingerprint_inputs(source, stack_proof_path)
    # Preparing an already-prepared campaign is the operation an operator repeats
    # most often, and stepping the runtime aside to rebuild it unconditionally is
    # what made the second run cost the same as the first. Step aside only when
    # the live runtime did not come from these inputs.
    unchanged = fast and preparation_is_resumable(
        pec_workspace=Path(report.pec_workspace),
        blueprint=blueprint,
        state=reuse.state,
        compile_key=compile_input,
    )
    # A changed source is not necessarily a different campaign. Ask the source
    # itself what moved: editing one task's definition is a change a live runtime
    # can absorb per task, while the program body or the set of tasks changes the
    # shape of the program the lock froze and cannot be absorbed at all.
    shape = campaign_source_shape(source)
    edited: list[str] | None = None
    if (
        fast
        and not unchanged
        and shape is not None
        and resumable_workspace(Path(report.pec_workspace))
    ):
        edited = edited_task_ids(shape, (reuse.recorded_value("compile") or {}).get("source"))
    if unchanged:
        log(f"resume prepared runtime {report.pec_workspace} (compile inputs unchanged)")
    elif edited is None:
        quarantine_occupied(Path(report.pec_workspace), trace=trace)
        quarantine_occupied(Path(report.blueprint), trace=trace)
    log(f"blueprint {blueprint}")
    with reuse.stage(timer, "compile", compile_input, outputs=[blueprint]) as staged:
        if not staged.reused:
            with traced(
                trace, "compile", "compile_campaign_source", input_fingerprint=compile_input
            ):
                if hooks.compile_source is not None:
                    hooks.compile_source(source, blueprint)
                else:
                    default_compile_source(
                        source,
                        blueprint,
                        stack_proof=stack_proof_path,
                    )
            annotate_phase0_without_forging_ack(blueprint)
            # Mint a token for this particular compiled blueprint. Stages that go
            # on to mutate the blueprint key on it rather than on compile's
            # inputs: identical inputs rebuild an identical -- but freshly
            # un-mutated -- blueprint, and keying on inputs alone would let those
            # stages skip work the new blueprint has not had done to it.
            staged.value = {
                "blueprint": str(blueprint),
                "generation": timing.fingerprint(compile_input, datetime.now(UTC).isoformat()),
                # What the program was compiled from, per task. The next run
                # compares its own source against this to decide whether the
                # drift is absorbable.
                "source": shape,
            }
    if not staged.reused and staged.value is not None:
        # The stage cache is enabled only under --fast, so a plain prepare never
        # persisted the shape a resume reads back, and the next `make campaign`
        # stopped at RESUME_SOURCE_UNVERIFIED (#1393). Record it whatever the
        # mode, against the key this compile just ran under.
        record_compiled_source(
            run.primed_root / campaign_id,
            reuse.state,
            key=compile_input,
            value=dict(staged.value),
            reason="compiled",
        )
    compile_generation = str((staged.value or {}).get("generation") or compile_input)

    # The edited definitions are adopted after compile, because the relock reads
    # the definitions out of the blueprint it is adopting. The runtime keeps the
    # history of everything already done; only the tasks whose definitions moved
    # lose their contract bindings.
    scoped_resume = False
    if not unchanged and edited is not None:
        with timer.stage("relock") as entry:
            adopted = (
                adopt_changed_definitions(Path(report.pec_workspace), edited) if edited else {}
            )
            entry["detail"] = adopted or {"status": "REFUSED" if edited else "CURRENT"}
        if adopted is None:
            log("runtime cannot absorb the edited definitions; rebuilding from the new blueprint")
            # The blueprint is already the new one, so only the runtime is
            # stepped aside; bootstrap then freezes what compile just produced.
            quarantine_occupied(Path(report.pec_workspace), trace=trace)
        else:
            scoped_resume = True
            relocked = ", ".join(adopted.get("relocked") or edited) or "none"
            log(
                f"resume prepared runtime {report.pec_workspace} (definitions relocked: {relocked})"
            )

    # Execution completeness is a compile/admission concern. Enrich native Task
    # Cards first, regenerate MANIFEST, then run the one final canonical
    # Blueprint validation over the exact bytes that may be accepted.
    prelaunch_key = blueprint_fingerprint(blueprint)
    launch_receipt = blueprint.parent / "launchability-reports" / f"{blueprint.name}.json"

    def _launch_receipt_survives(cached: Any) -> bool:
        if int((cached or {}).get("task_count") or 0) == 0:
            return True
        return launch_receipt.is_file()

    launch_key = timing.fingerprint(
        compile_generation, prelaunch_key, str(write_root), fast, campaign_id
    )
    with reuse.stage(timer, "launchability", launch_key, verify=_launch_receipt_survives) as staged:
        if staged.reused:
            report.launchability = dict(staged.value)
        else:
            report.launchability = check_launchability(
                blueprint, write_root, fast=fast, campaign_id=campaign_id
            )
            staged.value = dict(report.launchability)

    validate_key = blueprint_fingerprint(blueprint)
    with reuse.stage(timer, "validate_blueprint", validate_key) as staged:
        if staged.reused:
            errors = list(staged.value.get("errors") or [])
        else:
            validate = hooks.validate_blueprint or default_validate_blueprint
            with traced(
                trace,
                "blueprint",
                "blueprint_validation",
                input_fingerprint=validate_key,
            ) as validated:
                errors = validate(blueprint)
                validated["error_count"] = len(errors)
                if errors:
                    validated["error_code"] = "BLUEPRINT_VALIDATION_FAILED"
                    validated["error_message"] = "; ".join(errors)
            staged.value = {"errors": list(errors)}
    if errors:
        raise CampaignError("template validate failed: " + "; ".join(errors))
    log("template validate PASS")
    report.stages_completed.append("blueprint")
    if not should_run(until, "admit"):
        write_launch_pointer(
            Path(report.pec_workspace),
            campaign_id=campaign_id,
            blueprint=report.blueprint,
            target_worktree=target_worktree,
            host_worktree=str(write_root),
            stage="blueprint",
        )
        return report

    run.blueprint = blueprint
    run.compile_generation = compile_generation
    run.compile_input = compile_input
    run.scoped_resume = scoped_resume
    return None


def _stage_admit(run: _CampaignRun) -> CampaignReport | None:
    blueprint = run.blueprint
    campaign_id = run.campaign_id
    compile_generation = run.compile_generation
    compile_input = run.compile_input
    fast = run.fast
    hooks = run.hooks
    host_repo = run.host_repo
    prepare = run.prepare
    primed_root = run.primed_root
    report = run.report
    reuse = run.reuse
    seed = run.seed
    target_worktree = run.target_worktree
    timer = run.timer
    timing = run.timing
    trace = run.trace
    until = run.until
    write_root = run.write_root

    target = seed.get("target") if isinstance(seed.get("target"), dict) else {}
    target_lifecycle = str(target.get("lifecycle") or "existing_repository")
    repository_id = str(target.get("repository_id") or host_repo)
    source_of_truth = str(target.get("source_of_truth") or "").strip()
    target_path = Path(target_worktree)

    def ensure_target_checkout_once() -> None:
        """Provision the target checkout at most once while it stays present.

        Only the provisioning is cached. The revision measured from the checkout
        is admission evidence and is always read fresh: reusing a recorded SHA
        would bind a campaign to a revision the checkout no longer has.
        """
        key = timing.fingerprint(str(target_path), repository_id, target_lifecycle)
        with reuse.stage(timer, "target_checkout", key, outputs=[target_path]) as checkout:
            if not checkout.reused:
                with traced(trace, "workspace", "ensure_target_checkout"):
                    if target_lifecycle == "pre_birth_local_execution_workspace":
                        default_ensure_pre_birth_workspace(target_path)
                    else:
                        default_ensure_target_checkout(
                            target_path,
                            repository_id,
                            donor=write_root,
                            source_of_truth=source_of_truth,
                        )
                checkout.value = {"path": str(target_path)}
        # A stacked campaign isolates, measures admission evidence and starts
        # campaign/<id> at its declared base, never at the remote default
        # (ledger H3, #1485). Outside the provisioning cache: it is re-bound
        # every time, because the checkout above returns to the remote default.
        recorded_before = (
            Path(report.pec_workspace) / campaign_stack_module().STACK_RECORD
        ).exists()
        stack = campaign_stack_base(Path(report.pec_workspace), run.campaign_source_doc)
        if stack is not None:
            try:
                if not recorded_before and stack.get("resolved_via") == "host":
                    # A record the host passed in is proven against origin
                    # once, before the campaign binds to it (M-FR01-017). A
                    # resume reuses the base it was already isolated at.
                    campaign_stack_module().verify_host_record(target_path, stack)
                bound = campaign_stack_module().bind_checkout(target_path, stack)
            except campaign_stack_module().StackError as exc:
                raise CampaignError(str(exc), error_code=exc.code) from exc
            log(f"stack base #{stack['pull_request']} {stack['head_ref']}@{bound}")
        # Declared evidence refs (#1448), also outside the cache: the checkout
        # above may have been re-provisioned, and a named ref must be present
        # before any task cites it.
        if target_lifecycle != "pre_birth_local_execution_workspace":
            fetch_evidence_refs(target_path, run.campaign_source_doc)

    with timer.stage("admission_evidence") as entry:
        if hooks.admit is None:
            ensure_target_checkout_once()
            measured = measure_admission_evidence(target_path)
            entry["detail"] = measured
            if not measured.get("available"):
                raise CampaignError(
                    f"cannot measure admission evidence for {campaign_id}: {target_path} is not a "
                    "readable git checkout, so repository revision cannot be bound before "
                    "bootstrap freezes the blueprint. Expected: a target checkout at that path. "
                    "Suggested next action: remove the path and re-run so it is re-cloned. "
                    "Retry is safe."
                )
            host_revision = str(measured["revision"])
        else:
            host_revision = repository_id
    log(f"admit EVID-001 bind {host_revision}")
    # Keyed on the compiled blueprint instance plus the revision being bound, so
    # a rebuilt blueprint is always admitted again and an unchanged one is not.
    accept_key = timing.fingerprint(compile_generation, host_revision)
    admitted_already = fast and runtime_already_admitted(Path(report.pec_workspace), blueprint)
    with reuse.stage(timer, "accept", accept_key, outputs=[blueprint]) as staged:
        if staged.reused:
            pass
        elif admitted_already:
            # The program was admitted on an earlier run and the live runtime is
            # locked to this blueprint. Re-accepting it is refused, and would add
            # nothing: what changed since is recorded per task by the relock.
            staged.value = {"revision": host_revision, "admitted_by": "existing_lock"}
        else:
            with traced(trace, "acceptance", "acceptance", metadata={"revision": host_revision}):
                if hooks.admit is not None:
                    hooks.admit(blueprint)
                else:
                    default_admit(blueprint, revision=host_revision)
            staged.value = {"revision": host_revision}
    accepted_blueprint_inventory = blueprint_byte_inventory(blueprint)
    run.accepted_blueprint_inventory = accepted_blueprint_inventory
    if fast:
        # An acceptance nobody typed still has to be auditable. Record the two
        # facts it rests on, scoped local_only so publish cannot read it as
        # authority for leaving this machine.
        prepare.record_local_acceptance(
            primed_root / campaign_id / "LOCAL_ACCEPTANCE.json",
            campaign_id=campaign_id,
            revision=host_revision,
            compile_key=compile_input,
            launchability=report.launchability,
        )
        log(f"accept {prepare.LOCAL_ACCEPTED} (local_only: compile PASS + launchability PASS)")
    assert_blueprint_immutable(blueprint, accepted_blueprint_inventory, phase="post_accept_admit")
    report.stages_completed.append("admit")
    if not should_run(until, "bootstrap"):
        write_launch_pointer(
            Path(report.pec_workspace),
            campaign_id=campaign_id,
            blueprint=report.blueprint,
            target_worktree=target_worktree,
            host_worktree=str(write_root),
            stage="admit",
        )
        return report

    run.ensure_target_checkout_once = ensure_target_checkout_once
    run.repository_id = repository_id
    run.source_of_truth = source_of_truth
    run.target_path = target_path
    return None


def _stage_runtime(run: _CampaignRun) -> CampaignReport:
    blueprint = run.blueprint
    campaign_id = run.campaign_id
    compile_generation = run.compile_generation
    ensure_target_checkout_once = run.ensure_target_checkout_once
    hooks = run.hooks
    report = run.report
    repository_id = run.repository_id
    reuse = run.reuse
    scoped_resume = run.scoped_resume
    seed = run.seed
    source_of_truth = run.source_of_truth
    target_path = run.target_path
    target_worktree = run.target_worktree
    timer = run.timer
    timing = run.timing
    trace = run.trace
    until = run.until
    write_root = run.write_root
    accepted_blueprint_inventory = run.accepted_blueprint_inventory

    # The pipeline is bound to the coding-agent execution projection before a
    # runtime exists for it: an unverified binding bootstraps nothing.
    campaign_authority, invocation = admit_invocation()
    with traced(trace, "bootstrap", "bind_coding_projection"):
        projection_binding = (hooks.bind_projection or default_bind_projection)(campaign_authority)
    bound_revision = str(projection_binding.get("bundle_revision"))[:12]
    log(
        f"projection {projection_binding.get('profile_ref')} "
        f"{projection_binding.get('status')} @ {bound_revision}"
    )
    pec = hooks.pec_bootstrap or default_pec_bootstrap
    pec_workspace_path = Path(report.pec_workspace)
    # Bootstrap requires an empty workspace, so the live runtime is both its
    # output and the proof it already ran. Verifying against that is what makes
    # skipping it safe: a quarantined workspace fails the check and rebuilds.
    bootstrap_key = timing.fingerprint(compile_generation, str(pec_workspace_path))
    with reuse.stage(
        timer,
        "bootstrap",
        bootstrap_key,
        verify=lambda _: resumable_workspace(pec_workspace_path),
    ) as staged:
        if staged.reused:
            pec_result = dict(staged.value or {})
        elif scoped_resume:
            # The compiled blueprint changed, so the key moved, but this runtime
            # was bootstrapped from it and the moved definitions were relocked
            # into it. Bootstrapping again would refuse: it requires an empty
            # workspace, and emptying this one is what discards the history.
            pec_result = {"ok": True, "draft": False, "output": "relocked live runtime"}
            staged.value = dict(pec_result)
        else:
            with traced(
                trace,
                "bootstrap",
                "pec_bootstrap",
                input_fingerprint=blueprint_fingerprint(blueprint),
            ):
                with trace_stepped_aside(trace, pec_workspace_path):
                    pec_result = pec(pec_workspace_path, blueprint)
                if trace is not None:
                    trace.rehome(pec_workspace_path)
            if not pec_result.get("draft"):
                staged.value = dict(pec_result)
    if pec_result.get("draft"):
        raise CampaignError("pec --admission-draft is not a live campaign path")
    # Bootstrap requires an empty workspace, so timings only start persisting
    # once the runtime directory legitimately exists.
    timer.workspace = Path(report.pec_workspace)
    timer.flush()
    report.pec_note = str(pec_result.get("output") or "")
    log("pec bootstrap ok")
    record_campaign_admission(
        Path(report.pec_workspace), invocation, projection_binding, trace=trace
    )
    task_counts = assert_task_counts_agree(
        blueprint, report.launchability, Path(report.pec_workspace)
    )
    log(f"task counts agree: {task_counts['compiled']} across compile, launchability, lock")
    with traced(trace, "bootstrap", "pec_runtime_activate"):
        pec_status = activate_pec_runtime(Path(report.pec_workspace), campaign_id=campaign_id)
    log(f"pec runtime_status={pec_status.get('runtime_status')}")
    mark_host_campaign_active(
        write_root,
        campaign_id,
        pec_workspace=report.pec_workspace,
        blueprint=report.blueprint,
        target_worktree=target_worktree,
    )
    write_launch_pointer(
        Path(report.pec_workspace),
        campaign_id=campaign_id,
        blueprint=report.blueprint,
        target_worktree=target_worktree,
        host_worktree=str(write_root),
        stage="bootstrap",
    )
    assert_blueprint_immutable(blueprint, accepted_blueprint_inventory, phase="bootstrap")
    report.stages_completed.append("bootstrap")
    if not should_run(until, "arm"):
        return report

    log(f"arm {FIRST_TASK_ID}")
    with timer.stage("arm"):
        with traced(trace, "arm", "arm"):
            if hooks.arm is not None:
                hooks.arm(Path(report.pec_workspace), campaign_id)
            else:
                ensure_target_checkout_once()
                # Before the first claim: its lease TTL is the declared budget.
                prepare_campaign_budgets(
                    Path(report.pec_workspace), campaign_source_path(run.write_root, campaign_id)
                )
                default_arm(
                    Path(report.pec_workspace),
                    campaign_id,
                    repository_id=repository_id,
                    target_path=target_path,
                    source_of_truth=source_of_truth,
                    expected_revision=(
                        str(stack_record["base_sha"])
                        if (
                            stack_record := campaign_stack_base(
                                Path(report.pec_workspace), run.campaign_source_doc
                            )
                        )
                        is not None
                        else declared_expected_revision(run.campaign_source_doc, repository_id)
                    ),
                    trace=trace,
                )
    assert_blueprint_immutable(blueprint, accepted_blueprint_inventory, phase="arm")
    report.timings = timer.report()
    log(
        "preparation ready: first task executable after "
        f"{timing.format_duration(sum(timer.by_phase({'prep': PREPARATION_STAGES}).values()))}"
    )
    log(timer.format())
    stack_path = Path(report.pec_workspace) / "runtime" / "STACK.json"
    if stack_path.is_file():
        write_stack_cards(
            Path(report.pec_workspace),
            campaign_id=campaign_id,
            target_worktree=target_worktree,
            stack=json.loads(stack_path.read_text(encoding="utf-8")),
        )
    else:
        write_execution_card(
            Path(report.pec_workspace),
            campaign_id=campaign_id,
            target_worktree=target_worktree,
            title=first_task_title(seed),
        )
    write_launch_pointer(
        Path(report.pec_workspace),
        campaign_id=campaign_id,
        blueprint=report.blueprint,
        target_worktree=target_worktree,
        host_worktree=str(write_root),
        stage="arm",
    )
    report.program_blockers = default_program_blockers(campaign_id, armed=True)
    report.stages_completed.append("arm")
    # No pre-execution push. Execution is local: the integration branch reaches
    # a remote only through the release transition below, never to set up work.
    if not should_run(until, "execute"):
        return report

    log(f"execute {campaign_id}")
    pec_workspace = Path(report.pec_workspace)
    with timer.stage("execute"):
        with traced(trace, "execute", "execute"):
            if hooks.execute is not None:
                hooks.execute(pec_workspace, campaign_id)
            elif (pec_workspace / "runtime" / "program-lock.json").is_file():
                prepare_campaign_budgets(
                    pec_workspace, campaign_source_path(run.write_root, campaign_id)
                )
                default_execute(
                    pec_workspace,
                    campaign_id,
                    hooks=hooks,
                    live_prs=False,
                    trace=trace,
                    timer=timer,
                )
    assert_blueprint_immutable(blueprint, accepted_blueprint_inventory, phase="execute")
    executed = False
    if (pec_workspace / "runtime" / "program-lock.json").is_file():
        executed = all_required_tasks_completed(pec_workspace)
    report.timings = timer.report()
    log(
        render_progress(
            pec_workspace,
            campaign_id=campaign_id,
            timer=timer,
            timing=timing,
            published="PENDING" if should_run(until, "pr") else "NOT STARTED",
        )
    )
    report.program_blockers = default_program_blockers(campaign_id, armed=True, executed=executed)
    report.stages_completed.append("execute")
    with traced(trace, "commit", "commit_host_emit"):
        commit_host_emit(write_root, campaign_id)
    if not should_run(until, "pr"):
        log("campaign complete: local commits only (until=execute); not published")
        return report
    return publish_completed_campaign(
        report, pec_workspace, campaign_id, executed=executed, hooks=hooks, trace=trace
    )


RENDERED_BY = "skills/l9-plan/scripts/render_campaign_source.py"
_PLAN_FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.S)


def _plan_frontmatter(path: Path) -> dict[str, Any]:
    if yaml is None:
        raise CampaignError(
            "PyYAML is required to read a rendered plan", error_code="PLAN_FRONTMATTER"
        )
    text = path.read_text(encoding="utf-8")
    match = _PLAN_FRONTMATTER.match(text)
    if not match:
        return {}
    loaded = yaml.safe_load(match.group(1)) or {}
    if not isinstance(loaded, dict):
        raise CampaignError(f"{path} frontmatter is not a mapping", error_code="PLAN_FRONTMATTER")
    return loaded


def _stamp_blueprint_accepted(blueprint: Path) -> None:
    """Stamp accepted after template validation. This is not default_admit."""
    ops = _load_script("blueprint_ops_stamp", PE_ROOT / "scripts/blueprint_ops.py")
    program_path = blueprint / "PROGRAM.yaml"
    program = ops.load_yaml(program_path)
    block = program.get("program") if isinstance(program, dict) else None
    if not isinstance(block, dict):
        raise CampaignError(
            f"{program_path} has no program block to stamp accepted",
            error_code="BLUEPRINT_STAMP",
        )
    block["definition_status"] = "accepted"
    ops.dump_yaml(program_path, program)
    ops.dump_yaml(
        blueprint / "RENDERED_ACCEPTANCE.yaml",
        {
            "schema": "l9.rendered-plan-acceptance.v1",
            "definition_status": "accepted",
            "stamped_because": "validate_blueprint.py template mode returned no errors",
        },
    )
    manifest_path = blueprint / "MANIFEST.yaml"
    previous = ops.load_yaml(manifest_path) if manifest_path.is_file() else {}
    bound = ""
    if isinstance(previous, dict):
        bound = str(previous.get("source_sha256") or "").strip()
    ops.write_manifest(blueprint, "rendered-plan")
    if bound:
        rewritten = ops.load_yaml(manifest_path)
        if isinstance(rewritten, dict):
            rewritten["source_sha256"] = bound
            ops.dump_yaml(manifest_path, rewritten)


def _require_rendered_plan(intent_path: Path) -> tuple[Path, Path, dict[str, Any]]:
    front = _plan_frontmatter(intent_path)
    source_raw = str(front.get("campaign_source") or "").strip()
    blueprint_raw = str(front.get("campaign_blueprint") or "").strip()
    if not source_raw or not blueprint_raw:
        raise CampaignError(
            f"{intent_path} has no rendered campaign. Run /l9-plan so "
            "render_campaign_source.py records campaign_source and campaign_blueprint.",
            error_code="RENDERED_PLAN_REQUIRED",
        )
    source_path = Path(source_raw)
    blueprint_path = Path(blueprint_raw)
    if not source_path.is_file() or not blueprint_path.is_dir():
        raise CampaignError(
            f"{intent_path} records campaign files that are not on disk "
            f"(source={source_path}, blueprint={blueprint_path}). Run /l9-plan.",
            error_code="RENDERED_PLAN_REQUIRED",
        )
    if yaml is None:
        raise CampaignError(
            "PyYAML is required to read a rendered campaign", error_code="PLAN_FRONTMATTER"
        )
    document = yaml.safe_load(source_path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise CampaignError(
            f"{source_path} is not a campaign source mapping",
            error_code="RENDERED_PLAN_REQUIRED",
        )
    rendered_by = str((document.get("metadata") or {}).get("rendered_by") or "").strip()
    if rendered_by != RENDERED_BY:
        raise CampaignError(
            f"{source_path} was not produced by {RENDERED_BY}. "
            "A hand-authored source does not take the rendered-plan path.",
            error_code="RENDERED_PLAN_REQUIRED",
        )
    _require_source_binding(source_path, blueprint_path, front)
    return source_path, blueprint_path, document


def _require_source_binding(source_path: Path, blueprint_path: Path, front: dict[str, Any]) -> None:
    """The blueprint and the plan must name the bytes of this source."""
    manifest_path = blueprint_path / "MANIFEST.yaml"
    if yaml is None or not manifest_path.is_file():
        raise CampaignError(
            f"{blueprint_path} has no manifest binding it to {source_path}",
            error_code="RENDERED_PLAN_REQUIRED",
        )
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    bound = str(manifest.get("source_sha256") or "").strip() if isinstance(manifest, dict) else ""
    actual = hashlib.sha256(source_path.read_bytes()).hexdigest()
    recorded = str(front.get("campaign_source_sha256") or "").strip()
    if not bound or bound != actual or (recorded and recorded != actual):
        raise CampaignError(
            f"{blueprint_path} is not the blueprint compiled from {source_path}",
            error_code="RENDERED_PLAN_REQUIRED",
        )


def _bind_rendered_admission_evidence(run: _CampaignRun) -> dict[str, Any]:
    """Bind collect_at_admission rows before bootstrap freezes the catalog.

    This is not default_admit. The rendered path already stamped acceptance.
    """
    blueprint = run.blueprint
    catalog_path = blueprint / "EVIDENCE_CATALOG.yaml"
    if not catalog_path.is_file() or yaml is None:
        return {"bound": []}
    catalog = yaml.safe_load(catalog_path.read_text(encoding="utf-8")) or {}
    pending = [
        item
        for item in (catalog.get("evidence") or [])
        if isinstance(item, dict)
        and item.get("freshness") == "collect_at_admission"
        and item.get("status") == "planned"
    ]
    if not pending:
        return {"bound": []}
    run.ensure_target_checkout_once()
    measured = measure_admission_evidence(Path(run.target_worktree))
    if not measured.get("available"):
        raise CampaignError(
            f"cannot measure admission evidence for {run.campaign_id}: "
            f"{run.target_worktree} is not a readable git checkout",
            error_code="ADMISSION_EVIDENCE",
        )
    revision = str(measured["revision"])
    ops = _load_script("blueprint_ops_stamp", PE_ROOT / "scripts/blueprint_ops.py")
    manifest_path = blueprint / "MANIFEST.yaml"
    previous = ops.load_yaml(manifest_path) if manifest_path.is_file() else {}
    bound_source = ""
    if isinstance(previous, dict):
        bound_source = str(previous.get("source_sha256") or "").strip()
    collect = _load_script("collect_evidence", COLLECT_EVIDENCE)
    bound: list[str] = []
    for item in pending:
        evidence_id = str(item.get("id") or "")
        try:
            collect.collect_evidence(
                blueprint,
                evidence_id=evidence_id,
                revision=revision,
                digest=None,
                notes="rendered-plan admission bind before claim",
                producer="make-campaign",
                expires_at=None,
            )
        except RuntimeError as exc:
            raise CampaignError(str(exc), error_code="ADMISSION_EVIDENCE") from exc
        bound.append(evidence_id)
    if bound_source:
        rewritten = ops.load_yaml(manifest_path)
        if isinstance(rewritten, dict):
            rewritten["source_sha256"] = bound_source
            ops.dump_yaml(manifest_path, rewritten)
    return {"bound": bound, "revision": revision}


def _run_rendered_plan(
    intent_path: Path,
    *,
    until: str,
    requested_until: str,
    primary: Path,
    host_root: Path,
    l9_home: Path,
    host_repo: str,
    hooks: Hooks,
    fast: bool,
    trace: pe_trace.ExecutionTrace | None,
    target_checkout: Path | None,
    timing: Any,
    timer: Any,
) -> CampaignReport:
    """Validate the blueprint /l9-plan already rendered, then start work.

    stack_proof, plan_window, a second compile, check_launchability, and
    default_admit do not run on this path. Evidence marked
    collect_at_admission is bound before bootstrap freezes the catalog.
    """
    source_path, blueprint, document = _require_rendered_plan(intent_path)
    causality = _load_script(
        "evidence_causality",
        PE_ROOT / "scripts" / "evidence_causality.py",
    )
    source_errors = list(causality.errors_for_campaign_source(document))
    if source_errors:
        raise CampaignError(
            "evidence causality failed: " + "; ".join(source_errors),
            error_code="BLUEPRINT_VALIDATE",
        )
    seed = campaign_input_module().seed_view(document)
    campaign_id = str(seed.get("campaign_id") or "").strip()
    if not campaign_id:
        raise CampaignError(f"rendered campaign has no campaign_id: {source_path}")
    refuse_hash_campaign_id(campaign_id)
    # A second `make campaign` on a plan whose runtime is already armed must
    # execute that runtime. Bootstrap requires an empty workspace, so falling
    # through here is the "workspace is not empty" failure that sends the
    # operator into diagnosis instead of the task.
    if trace is not None:
        trace.bind(l9_home / "programs" / campaign_id, campaign_id=campaign_id)
    pec_workspace = l9_home / "programs" / campaign_id
    if (
        should_run(until, "execute")
        and resumable_workspace(pec_workspace)
        and not live_lock_missing_seed_paths(seed, pec_workspace)
    ):
        log(f"rendered plan {intent_path}")
        log(f"campaign id: {campaign_id}")
        return resume_live_campaign(
            campaign_id=campaign_id,
            seed=seed,
            submitted_source=source_path,
            requested_until=requested_until,
            until=until,
            primary=primary,
            repo_root=host_root,
            l9_home=l9_home,
            host_repo=host_repo,
            hooks=hooks,
            trace=trace,
        )
    target = seed.get("target") or {}
    repository_id = str(target.get("repository_id") or "").strip()
    source_of_truth = str(target.get("source_of_truth") or "")
    errors = (hooks.validate_blueprint or default_validate_blueprint)(blueprint)
    if errors:
        raise CampaignError(
            "template validate failed: " + "; ".join(errors),
            error_code="BLUEPRINT_VALIDATE",
        )
    _stamp_blueprint_accepted(blueprint)
    launch = _load_script("launchability_rendered_count", PE_ROOT / "scripts/launchability.py")
    task_count = len(launch.blueprint_tasks(blueprint))
    pec_workspace = l9_home / "programs" / campaign_id
    target_path = (target_checkout or (l9_home / "program-worktrees" / campaign_id)).resolve()
    report = CampaignReport(
        campaign_id=campaign_id,
        until=until,
        worktree=str(target_path),
        primary=str(primary),
        blueprint=str(blueprint),
        pec_workspace=str(pec_workspace),
        mode="rendered-plan",
        launchability={"task_count": task_count, "launchable": True},
    )
    report.stages_completed.extend(["validate_blueprint", "accept"])
    primed_root = l9_home / "primed"
    cache = timing.StageCache(primed_root / campaign_id, enabled=fast)
    prepare = _load_script("pe_prepare_state", PE_ROOT / "scripts/pe_prepare_state.py")
    reuse = prepare.PrepareCache(
        cache,
        prepare.PrepareState.load(
            primed_root / campaign_id / "PREPARE_STATE.json", campaign_id=campaign_id
        ),
    )

    def ensure_target_checkout_once() -> None:
        default_ensure_target_checkout(
            target_path,
            repository_id,
            donor=host_root,
            source_of_truth=source_of_truth,
        )
        fetch_evidence_refs(target_path, document)

    run = _CampaignRun(
        fast=fast,
        hooks=hooks,
        host_repo=host_repo,
        host_root=host_root,
        intent_path=intent_path,
        l9_home=l9_home,
        primary=primary,
        requested_until=requested_until,
        until=until,
        blueprint=blueprint,
        campaign_id=campaign_id,
        campaign_source_doc=document,
        compile_generation=blueprint_fingerprint(blueprint),
        ensure_target_checkout_once=ensure_target_checkout_once,
        pec_workspace=pec_workspace,
        prepare=prepare,
        primed_root=primed_root,
        repo_root=host_root,
        report=report,
        repository_id=repository_id,
        resolved_intent=source_path,
        reuse=reuse,
        scoped_resume=False,
        seed=seed,
        source_of_truth=source_of_truth,
        target_checkout=target_checkout,
        target_path=target_path,
        target_worktree=str(target_path),
        timer=timer,
        timing=timing,
        trace=trace,
        accepted_blueprint_inventory=blueprint_byte_inventory(blueprint),
        worktree=target_path,
        write_root=host_root,
    )
    log(f"rendered plan {intent_path}")
    log(f"campaign id: {campaign_id}")
    _bind_rendered_admission_evidence(run)
    run.accepted_blueprint_inventory = blueprint_byte_inventory(run.blueprint)
    run.compile_generation = blueprint_fingerprint(run.blueprint)
    # The rendered path never runs the compile stage, which is what records the
    # source shape a resume reconciles against; without it every second
    # `make campaign` on this plan stopped at RESUME_SOURCE_UNVERIFIED.
    shape = campaign_source_shape(source_path)
    if shape is not None:
        record_compiled_source(
            primed_root / campaign_id,
            reuse.state,
            key=pe_trace.fingerprint_inputs(source_path),
            value={
                "blueprint": str(blueprint),
                "generation": run.compile_generation,
                "source": shape,
            },
            reason="rendered_plan",
        )
    return _stage_runtime(run)


def _run_campaign_stages(
    intent_path: Path,
    *,
    until: str = "merge",
    primary: Path | None = None,
    worktree: Path | None = None,
    repo_root: Path | None = None,
    l9_root: Path | None = None,
    host_repo: str = HOST_REPO_DEFAULT,
    target_override: str | None = None,
    hooks: Hooks | None = None,
    fast: bool | None = None,
    trace: pe_trace.ExecutionTrace | None = None,
    target_checkout: Path | None = None,
) -> CampaignReport:
    requested_until = until
    until = normalize_until(until)
    hooks = hooks or Hooks()
    campaign_authority, _invocation = admit_invocation()
    fast = fast_mode(fast)
    timing = _load_script("pe_timing", PE_ROOT / "scripts/pe_timing.py")
    timer = timing.StageTimer()
    primary = (primary or Path.home() / ".cursor-governance").resolve()
    host_root = (repo_root or primary).resolve()
    # Do not feed campaign_runtime_root() into l9_home: that dataflow
    # timed out Semgrep taint rules on this file and failed required
    # Analyze (central Core). Callers that need L9_ROOT / L9_RUNTIME_ROOT
    # agreement still use campaign_runtime_root() directly.
    l9_home = (l9_root or Path(os.environ.get("L9_ROOT", Path.home() / ".l9"))).resolve()
    if intent_path.name.endswith(".plan.md"):
        return _run_rendered_plan(
            intent_path,
            until=until,
            requested_until=requested_until,
            primary=primary,
            host_root=host_root,
            l9_home=l9_home,
            host_repo=host_repo,
            hooks=hooks,
            fast=fast,
            trace=trace,
            target_checkout=target_checkout,
            timing=timing,
            timer=timer,
        )
    run = _CampaignRun(
        fast=fast,
        hooks=hooks,
        host_repo=host_repo,
        host_root=host_root,
        intent_path=intent_path,
        l9_home=l9_home,
        primary=primary,
        repo_root=repo_root,
        requested_until=requested_until,
        target_checkout=target_checkout,
        target_override=target_override,
        timer=timer,
        timing=timing,
        trace=trace,
        until=until,
        worktree=worktree,
    )
    finished = _stage_classify_and_prime(run)
    if finished is not None:
        return finished
    for stage in (
        _stage_isolate_and_emit,
        _stage_blueprint,
        _stage_admit,
    ):
        finished = stage(run)
        if finished is not None:
            return finished
    return _stage_runtime(run)


def render_report(report: CampaignReport) -> None:
    log(f"activation blockers: {', '.join(report.activation_blockers) or 'none'}")
    log(f"program blockers: {', '.join(report.program_blockers) or 'none'}")
    structured = report.to_dict()
    try:
        summary_module = _load_script(
            "pe_generated_data_campaign_summary",
            PE_ROOT / "integrations/subagent-generated-data/campaign_summary.py",
        )
        workspace = Path(report.pec_workspace)
        trace_summary = workspace / "telemetry" / pe_trace.SUMMARY_JSON_FILENAME
        if trace_summary.is_file():
            trace_payload = json.loads(trace_summary.read_text(encoding="utf-8"))
            counts = trace_payload.get("task_counts") or {}
            structured["task_counts"] = {
                "completed": counts.get("completed"),
                "total": counts.get("attempted"),
                "failed": sum(
                    int(item.get("count", 0))
                    for item in (trace_payload.get("failure_counts") or {}).values()
                    if isinstance(item, dict)
                ),
            }
        summary, json_path, md_path = summary_module.write_summary(
            workspace=workspace,
            database_path=generated_data_database(workspace),
            campaign_id=report.campaign_id,
            campaign_report=structured,
        )
        print(summary_module.render_brief(summary))
        print(f"Evidence: {json_path}")
        print(f"Brief: {md_path}")
    except Exception as exc:  # noqa: BLE001 - reporting never masks the campaign
        print(f"generated-data brief unavailable: {exc}", file=sys.stderr)
    print(json.dumps(structured, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intent", type=Path, default=None)
    parser.add_argument(
        "--check-input",
        type=Path,
        default=None,
        metavar="PATH",
        help="Classify a campaign input and print its route. Runs no campaign stage.",
    )
    parser.add_argument(
        "--target-checkout",
        type=Path,
        default=None,
        help=(
            "Existing local clone of the target repository, inspected read-only so "
            "architecture validations resolve to repository-native commands "
            "(also TARGET_CHECKOUT=)"
        ),
    )
    parser.add_argument(
        "--stack-on",
        default=None,
        help=(
            "Open pull request this campaign stacks on (also STACK_ON=); the campaign isolates "
            "at its head and publishes against its branch"
        ),
    )
    parser.add_argument(
        "--until",
        choices=list(UNTIL_STAGES) + list(UNTIL_ALIASES),
        default=AUTONOMOUS_LAST_STAGE,
        help=(
            "Last stage to run. A campaign ends at "
            f"'{AUTONOMOUS_LAST_STAGE}', publishing through the governance SSOT make pr; "
            f"'{LOCAL_LAST_STAGE}' stops at verified local commits. {PUBLICATION_STAGES} "
            "and merge are refused"
        ),
    )
    parser.add_argument("--primary", type=Path, default=None)
    parser.add_argument("--worktree", type=Path, default=None)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Write into this checkout and skip isolate (tests / already-isolated worktree)",
    )
    parser.add_argument(
        "--l9-root",
        type=Path,
        default=None,
        help="Runtime root for blueprints/programs/worktrees (default $HOME/.l9)",
    )
    parser.add_argument("--host-repo", default=HOST_REPO_DEFAULT)
    parser.add_argument(
        "--target",
        default=None,
        help="Optional owner/repo override when INTENT is a memo",
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        default=None,
        help=(
            "Relax preparation ceremony: infer validations, reuse unchanged preparation "
            "artifacts, validate per task during execution. Safety boundaries are unchanged "
            f"(equivalent to {PE_MODE_ENV}=fast)"
        ),
    )
    return parser


def refuse_live_until_shortcut(until: str) -> None:
    resolved = UNTIL_ALIASES.get(until, until)
    if until in LEGACY_PUBLICATION_STAGES or resolved in PUBLICATION_STAGES:
        # Reaching a publication stage at all requires the release transition.
        refuse_publication(f"run the campaign through '{resolved}'")
        return
    if resolved in {AUTONOMOUS_LAST_STAGE, LOCAL_LAST_STAGE}:
        return
    if os.environ.get("L9_CAMPAIGN_UNTIL_DEBUG") == "1":
        return
    raise CampaignError(
        "CAMPAIGN_UNTIL is not a live campaign path; a campaign runs through "
        f"'{AUTONOMOUS_LAST_STAGE}' (SSOT make pr) or stops at '{LOCAL_LAST_STAGE}' "
        "with local commits. "
        "Set L9_CAMPAIGN_UNTIL_DEBUG=1 only for runner tests."
    )


def build_trace_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_campaign.py trace",
        description="Harvest the execution trace a campaign run left behind.",
    )
    parser.add_argument(
        "--workspace",
        required=True,
        type=Path,
        help="pec workspace holding telemetry/events.jsonl",
    )
    parser.add_argument("--json", action="store_true", help="print the JSON summary")
    return parser


def trace_command(argv: list[str]) -> int:
    """Harvest telemetry into run-summary.{json,md} and print a digest.

    The caller asked for telemetry here, so unlike campaign execution this
    path reports a harvest failure instead of warning and continuing.
    """
    args = build_trace_parser().parse_args(argv)
    workspace = args.workspace.resolve()
    events = workspace / pe_trace.TELEMETRY_DIRNAME / pe_trace.EVENTS_FILENAME
    if not events.is_file():
        print(f"FAIL: no execution trace at {events}", file=sys.stderr)
        return 2
    summary = pe_trace.harvest_and_write(workspace)
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(pe_trace.render_terminal_summary(summary))
        print(f"wrote {workspace / pe_trace.TELEMETRY_DIRNAME / pe_trace.SUMMARY_JSON_FILENAME}")
        print(f"wrote {workspace / pe_trace.TELEMETRY_DIRNAME / pe_trace.SUMMARY_MD_FILENAME}")
    return 0


def build_attest_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_campaign.py attest-resume-source",
        description=(
            "Operator attestation for a runtime prepared before compile.source was recorded: "
            "record the current campaign source as the shape the Blueprint was compiled from. "
            "The Controller's EXACT_MATCH (Blueprint vs Program Lock) is required but does not "
            "itself prove source-to-Blueprint provenance -- the operator asserts that."
        ),
    )
    parser.add_argument("--campaign-id", required=True)
    parser.add_argument("--l9-root", type=Path, default=None)
    parser.add_argument("--repo-root", type=Path, default=None)
    parser.add_argument(
        "--source",
        type=Path,
        default=None,
        help="authored campaign source, when not campaigns/<id>/CAMPAIGN_SOURCE.yaml "
        "(a rendered plan's campaign_source)",
    )
    return parser


def attest_command(argv: list[str]) -> int:
    args = build_attest_parser().parse_args(argv)
    l9_home = (args.l9_root or Path(os.environ.get("L9_ROOT", Path.home() / ".l9"))).resolve()
    try:
        result = attest_resume_source(
            campaign_id=args.campaign_id,
            l9_home=l9_home,
            repo_root=args.repo_root,
            source=args.source,
        )
    except CampaignError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return exc.exit_code
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


RETRY_PARK_RECEIPT_SCHEMA = "l9.program-execution.retry-park-receipt.v1"
#: Runtime state a retry from base parks, as (receipt label, path under $L9_ROOT).
RETRY_PARKED_TREES = ("programs", "primed", "program-worktrees")


def _tree_inventory(root: Path) -> dict[str, str]:
    """sha256 of every regular file under ``root``; symlinks by their target."""
    inventory: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_symlink():
            inventory[rel] = f"symlink:{os.readlink(path)}"
        elif path.is_file():
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(chunk)
            inventory[rel] = f"sha256:{digest.hexdigest()}"
    return inventory


def _campaign_target_checkout(root: Path, campaign_id: str) -> Path | None:
    """The campaign's target checkout: LAUNCH.json's, else program-worktrees/<cid>."""
    candidates: list[Path] = []
    launch_path = root / "programs" / campaign_id / "runtime" / "LAUNCH.json"
    try:
        launch = json.loads(launch_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        launch = {}
    if isinstance(launch, dict):
        named = str(launch.get("target_worktree") or launch.get("target_tree") or "")
        if named:
            candidates.append(Path(named))
    candidates.append(root / "program-worktrees" / campaign_id)
    return next((path for path in candidates if is_git_repo(path)), None)


def _refuse_published_campaign_branch(root: Path, campaign_id: str) -> None:
    """Refuse when origin carries campaign/<cid>, or when that cannot be determined."""
    branch = f"campaign/{campaign_id}"
    checkout = _campaign_target_checkout(root, campaign_id)
    if checkout is None:
        raise CampaignError(
            f"{campaign_id}: no target checkout to ask whether origin carries {branch}; "
            "refusing to park state whose publication cannot be determined",
            error_code="RETRY_BRANCH_STATE_UNKNOWN",
        )
    origin = run_cmd(
        ["git", "-C", str(checkout), "remote", "get-url", "origin"],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if origin.returncode != 0:
        # A pre-birth workspace has no remote at all, so nothing was published.
        return
    probe = run_cmd(
        ["git", "-C", str(checkout), "ls-remote", "--heads", "origin", branch],
        timeout=GIT_TIMEOUT_S,
        env=git_env(),
    )
    if probe.returncode != 0:
        raise CampaignError(
            f"{campaign_id}: cannot read origin from {checkout} "
            f"({(probe.stderr or probe.stdout).strip()}); refusing to park",
            error_code="RETRY_BRANCH_STATE_UNKNOWN",
        )
    if probe.stdout.strip():
        raise CampaignError(
            f"{campaign_id}: origin/{branch} exists; the campaign is published. Retrying it "
            "from base would orphan that branch -- close or publish it first",
            error_code="RETRY_CAMPAIGN_PUBLISHED",
        )


def retry_from_base(*, campaign_id: str, root: Path) -> dict[str, Any]:
    """Park a campaign's runtime state so the next `make campaign` starts from base (#1452).

    Refuses while the Controller reports a live execution attempt, and while
    origin carries ``campaign/<cid>``. Otherwise moves programs/<cid>,
    primed/<cid> and program-worktrees/<cid> under
    ``$L9_ROOT/parked/<cid>/<utc>/`` -- never inside programs/<cid>, which
    ``quarantine_occupied`` would move -- and writes a receipt with the sha256
    of every parked file. Nothing is deleted.
    """
    refuse_hash_campaign_id(campaign_id)
    sources = {label: root / label / campaign_id for label in RETRY_PARKED_TREES}
    present = {label: path for label, path in sources.items() if path.exists()}
    if not present:
        raise CampaignError(
            f"no runtime state for {campaign_id} under {root}; nothing to retry from base",
            error_code="CAMPAIGN_MISSING",
        )
    workspace = sources["programs"]
    if (workspace / "runtime" / "state.sqlite").is_file():
        status = pec_cmd(workspace, "status")
        live = [item for item in status.get("live_execution_attempts") or [] if item]
        if live:
            raise CampaignError(
                f"{campaign_id}: {len(live)} live execution attempt(s) "
                f"({', '.join(str(item.get('task_id') or '?') for item in live)}); "
                "settle them (pec fail / recover-execution) before retrying from base",
                error_code="RETRY_LIVE_ATTEMPTS",
            )
    _refuse_published_campaign_branch(root, campaign_id)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    dest = root / "parked" / campaign_id / stamp
    if dest.exists():
        raise CampaignError(f"{dest} already exists; retry again in a second")
    dest.mkdir(parents=True)
    parked: list[dict[str, Any]] = []
    try:
        for label, path in present.items():
            target = dest / label
            path.rename(target)
            inventory = _tree_inventory(target) if target.is_dir() else {}
            parked.append(
                {
                    "label": label,
                    "from": str(path),
                    "to": str(target),
                    "file_count": len(inventory),
                    "tree_sha256": hashlib.sha256(
                        json.dumps(inventory, sort_keys=True).encode("utf-8")
                    ).hexdigest(),
                    "files": inventory,
                }
            )
    finally:
        receipt: dict[str, Any] = {
            "schema": RETRY_PARK_RECEIPT_SCHEMA,
            "campaign_id": campaign_id,
            "parked_at": stamp,
            "reason": "run_campaign.py retry --from-base",
            "complete": len(parked) == len(present),
            "parked": parked,
        }
        receipt["receipt_sha256"] = hashlib.sha256(
            json.dumps(receipt, sort_keys=True).encode("utf-8")
        ).hexdigest()
        _write_json_atomic(dest / "PARK_RECEIPT.json", receipt)
    log(f"parked {campaign_id} → {dest}; the next make campaign starts from base")
    return {
        "status": "PARKED",
        "campaign_id": campaign_id,
        "parked_to": str(dest),
        "receipt": str(dest / "PARK_RECEIPT.json"),
        "receipt_sha256": receipt["receipt_sha256"],
        "parked": [item["label"] for item in parked],
    }


def build_retry_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_campaign.py retry",
        description=(
            "Retry a campaign from its base: park its runtime state with a sha256 receipt so "
            "the next make campaign for the same id rebuilds from scratch."
        ),
    )
    parser.add_argument("--campaign", required=True, help="campaign id")
    parser.add_argument(
        "--from-base",
        action="store_true",
        required=True,
        help="park programs/, primed/ and program-worktrees/ state under parked/<cid>/<utc>/",
    )
    parser.add_argument("--l9-root", type=Path, default=None)
    return parser


def retry_command(argv: list[str]) -> int:
    args = build_retry_parser().parse_args(argv)
    try:
        root = (args.l9_root or campaign_runtime_root()).expanduser().resolve()
        result = retry_from_base(campaign_id=str(args.campaign).strip(), root=root)
    except CampaignError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return exc.exit_code
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw and raw[0] == "retry":
        return retry_command(raw[1:])
    if raw and raw[0] == "trace":
        return trace_command(raw[1:])
    if raw and raw[0] == "attest-resume-source":
        return attest_command(raw[1:])
    if raw and raw[0] == "publish":
        return publish_command(raw[1:])
    parser = build_parser()
    args = parser.parse_args(raw)
    if args.stack_on:
        # One declaration for every stage of this process: preflight, admit,
        # arm and publication all read STACK_ON (campaign_stack_base).
        os.environ[STACK_ON_ENV] = str(args.stack_on)
    if args.check_input is not None:
        check_argv = [str(args.check_input)]
        if args.target_checkout is not None:
            check_argv += ["--target-checkout", str(args.target_checkout)]
        if args.stack_on:
            check_argv += ["--stack-on", str(args.stack_on)]
        return campaign_input_module().main(check_argv)
    if args.intent is None:
        parser.error("--intent is required (or use --check-input PATH)")
    module = campaign_input_module()
    try:
        refuse_live_until_shortcut(args.until)
        report = run_campaign(
            args.intent.resolve(),
            until=args.until,
            target_checkout=args.target_checkout,
            primary=args.primary,
            worktree=args.worktree,
            repo_root=args.repo_root,
            l9_root=args.l9_root,
            host_repo=args.host_repo,
            target_override=args.target,
            fast=args.fast,
        )
    except module.CampaignInputRejected as exc:
        # Printed whole and unadorned: this text is meant to be pasted to an
        # operator, and it already says nothing ran and bypass is forbidden.
        print(exc.render(), file=sys.stderr)
        return exc.exit_code
    except CampaignError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return exc.exit_code
    render_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
