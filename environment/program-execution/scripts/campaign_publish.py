#!/usr/bin/env python3
"""Program Execution's finish: publish a completed campaign through the SSOT `make pr`.

Law: `PROGRAM_EXECUTION_MAKE_PR_FINISH_V1` (CANONICAL_LAW.md, AGENTS.md). A
campaign whose every task is COMPLETED publishes exactly once, and only one
way: the governance SSOT's own `make pr`, run against the campaign
integration worktree. That ceremony owns the gate, the push, the org PR
template and the composer that fills it. Program Execution owns nothing of
it: it writes the intent the composer reads, authorizes the exact verified
tree for L4 release, runs the ceremony, and records what it reports.

Never here: a raw `git push`, `gh pr create`, a REST PR write, a merge, or a
`make pr` from any checkout other than the SSOT. Merge stays
/l9-pr-remediation's.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

PUBLICATION_SCHEMA = "l9.program-execution.publication.v1"
PUBLICATION_RECORD = Path("runtime") / "PUBLICATION.json"
PUBLICATION_LOG = Path("runtime") / "publication.log"
PUBLICATION_ROUTE = "make_pr_ssot"
SSOT_ENV = "L9_GOVERNANCE_DIR"
MAKE_PR_TIMEOUT_S = 3600
GIT_TIMEOUT_S = 120
L4_TIMEOUT_S = 120
#: Files the SSOT must carry for its `make pr` to be the governance ceremony.
SSOT_MARKERS = (
    "Makefile",
    ".venv/bin/python",
    "ops/autonomy/l4_local.py",
    "ops/scripts/open_pr_after_gate.sh",
    "ops/scripts/compose_pr_body.py",
)
#: Variables a campaign process carries that must not leak into the ceremony.
_STRIPPED_ENV = ("L9_CAMPAIGN_TUNNEL", "PR_STACK_BASE_EXPLICIT", "OPEN_PR", "PUSH_ONLY")

Spawn = Callable[..., subprocess.CompletedProcess[str]]


class PublicationError(RuntimeError):
    """The campaign could not be published; nothing was merged."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


def _now() -> str:
    return datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run_child() -> Spawn:
    """`campaign_exec.run_child`: the one place a campaign process is spawned."""
    path = Path(__file__).resolve().parent / "campaign_exec.py"
    spec = importlib.util.spec_from_file_location("pe_campaign_exec_publish", path)
    if spec is None or spec.loader is None:
        raise PublicationError("SPAWNER_UNAVAILABLE", f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.run_child


# -- the route ---------------------------------------------------------------


def require_route(authority: Mapping[str, Any]) -> Mapping[str, Any]:
    """The profile's publication block, or a refusal. The runner widens nothing."""
    publication = authority.get("publication")
    if not isinstance(publication, Mapping) or publication.get("route") != PUBLICATION_ROUTE:
        raise PublicationError(
            "PUBLICATION_ROUTE_UNDECLARED",
            f"campaign_execution.publication.route must be {PUBLICATION_ROUTE!r}; "
            "Program Execution publishes only through the governance SSOT make pr",
        )
    if authority.get("merge") != "forbidden":
        raise PublicationError(
            "PUBLICATION_AUTHORITY_WIDENED", "campaign_execution.merge must stay forbidden"
        )
    return publication


def governance_ssot(environ: Mapping[str, str] | None = None) -> Path:
    """The governance SSOT clone whose Makefile owns `pr`."""
    env = os.environ if environ is None else environ
    raw = str(env.get(SSOT_ENV) or "").strip()
    ssot = (Path(raw) if raw else Path.home() / ".cursor-governance").expanduser().resolve()
    missing = [marker for marker in SSOT_MARKERS if not (ssot / marker).exists()]
    if missing:
        raise PublicationError(
            "GOVERNANCE_SSOT_UNAVAILABLE",
            f"{ssot} is not a governance SSOT able to run make pr (missing {', '.join(missing)}); "
            f"set {SSOT_ENV} to the SSOT clone",
        )
    return ssot


def sanctioned_make_pr_argv(ssot: Path, workspace: Path) -> list[str]:
    """The only publication argv Program Execution may spawn."""
    return ["make", "-C", str(ssot), "pr", f"WS={workspace}"]


def is_sanctioned_make_pr(argv: list[str], ssot: Path, workspace: Path) -> bool:
    return [str(part) for part in argv] == sanctioned_make_pr_argv(ssot, workspace)


# -- the tree being published -------------------------------------------------


def _git(spawn: Spawn, repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return spawn(["git", "-C", str(repo), *args], timeout=GIT_TIMEOUT_S, env=_git_env())


def _git_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(key, None)
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def integration_worktree_path(pec_workspace: Path, branch: str) -> Path:
    """``programs/<cid>/integration/campaign__<cid>``: where the Controller integrates."""
    return pec_workspace / "integration" / branch.replace("/", "__")


def _worktrees(spawn: Spawn, target: Path) -> dict[Path, str]:
    """``{worktree path: checked-out branch ref or ''}`` for every worktree of ``target``."""
    listed = _git(spawn, target, "worktree", "list", "--porcelain")
    if listed.returncode != 0:
        raise PublicationError(
            "TARGET_UNREADABLE", f"cannot list worktrees of {target}: {listed.stderr.strip()}"
        )
    found: dict[Path, str] = {}
    current: Path | None = None
    for line in listed.stdout.splitlines():
        if line.startswith("worktree "):
            current = Path(line.removeprefix("worktree ").strip()).resolve()
            found[current] = ""
        elif line.startswith("branch ") and current is not None:
            found[current] = line.removeprefix("branch ").strip()
    return found


def resolve_integration_worktree(
    spawn: Spawn, pec_workspace: Path, target: Path, branch: str
) -> Path:
    """The integration worktree, resolved by the publisher itself (ledger H2, #1482).

    ``programs/<cid>/integration/campaign__<cid>`` is reused when it is a
    worktree of the target with ``branch`` checked out. A path there that is
    anything else is refused, never overwritten. When it is absent, a worktree
    that already has ``branch`` checked out (the target clone itself, for
    instance) is reused; otherwise the canonical worktree is created on the
    existing branch. A campaign whose branch does not exist is refused.
    """
    if not pec_workspace.is_dir():
        raise PublicationError(
            "CAMPAIGN_MISSING", f"no Program Execution workspace at {pec_workspace}"
        )
    exists = _git(spawn, target, "rev-parse", "--verify", f"refs/heads/{branch}")
    if exists.returncode != 0:
        raise PublicationError(
            "CAMPAIGN_MISSING", f"{target} has no {branch}; nothing was integrated to publish"
        )
    wanted = f"refs/heads/{branch}"
    worktrees = _worktrees(spawn, target)
    canonical = integration_worktree_path(pec_workspace, branch)
    if canonical.exists() or canonical.is_symlink():
        resolved = canonical.resolve()
        if worktrees.get(resolved) != wanted:
            raise PublicationError(
                "INTEGRATION_WORKTREE_FOREIGN",
                f"{canonical} exists but is not a worktree of {target} on {branch}; "
                "it is not overwritten",
            )
        return resolved
    for path, ref in worktrees.items():
        if ref == wanted:
            return path
    canonical.parent.mkdir(parents=True, exist_ok=True)
    added = _git(spawn, target, "worktree", "add", str(canonical), branch)
    if added.returncode != 0:
        raise PublicationError(
            "INTEGRATION_WORKTREE_UNAVAILABLE",
            f"cannot add {canonical} on {branch}: {(added.stderr or added.stdout).strip()}",
        )
    return canonical.resolve()


# -- the integration source (ledger G4d, #1469) --------------------------------

INTEGRATION_SOURCE_SCHEMA = "l9.program-execution.integration-source.v1"
INTEGRATION_SOURCE_RECORD = Path("runtime") / "INTEGRATION_SOURCE.json"


def write_integration_source(
    pec_workspace: Path, *, branch: str, source_ref: str, source_revision: str
) -> Path:
    """Record the commit ``branch`` was created from. Written once, when it is created."""
    path = pec_workspace / INTEGRATION_SOURCE_RECORD
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "schema": INTEGRATION_SOURCE_SCHEMA,
        "branch": branch,
        "source_ref": source_ref,
        "source_revision": source_revision,
        "recorded_at": _now(),
    }
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read_integration_source(pec_workspace: Path, branch: str) -> dict[str, Any]:
    """The recorded source, or a refusal: an unrecorded source cannot be checked."""
    path = pec_workspace / INTEGRATION_SOURCE_RECORD
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PublicationError(
            "INTEGRATION_SOURCE_UNRECORDED",
            f"{path} is missing or unreadable ({exc}); without the revision {branch} was built "
            "from, its lineage cannot be checked",
        ) from exc
    revision = str(record.get("source_revision") or "") if isinstance(record, dict) else ""
    if (
        not isinstance(record, dict)
        or record.get("schema") != INTEGRATION_SOURCE_SCHEMA
        or record.get("branch") != branch
        or len(revision) != 40
    ):
        raise PublicationError(
            "INTEGRATION_SOURCE_UNRECORDED",
            f"{path} is not a {INTEGRATION_SOURCE_SCHEMA} record for {branch}",
        )
    return record


def require_source_lineage(
    spawn: Spawn, workspace: Path, pec_workspace: Path, branch: str, head: str
) -> dict[str, Any]:
    """``head`` must still descend from the recorded source; both commits are named."""
    record = read_integration_source(pec_workspace, branch)
    source = str(record["source_revision"])
    descends = _git(spawn, workspace, "merge-base", "--is-ancestor", source, head)
    if descends.returncode != 0:
        raise PublicationError(
            "INTEGRATION_SOURCE_DRIFT",
            f"{branch} at {head} no longer descends from its recorded source {source} "
            f"({record.get('source_ref')}); it would publish state the campaign was not built on",
        )
    return record


def program_identity(blueprint: Path) -> dict[str, str]:
    """Name and objective of the program, from the accepted Blueprint."""
    try:
        document = yaml.safe_load((blueprint / "PROGRAM.yaml").read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise PublicationError("PROGRAM_UNREADABLE", f"{blueprint}/PROGRAM.yaml: {exc}") from exc
    program = document.get("program") if isinstance(document, dict) else None
    if not isinstance(program, dict) or not program.get("name"):
        raise PublicationError("PROGRAM_UNREADABLE", f"{blueprint}/PROGRAM.yaml names no program")
    return {
        "id": str(program.get("id") or ""),
        "name": " ".join(str(program["name"]).split()),
        "objective": " ".join(str(program.get("objective") or "").split()),
    }


def _task_lines(blueprint: Path) -> list[str]:
    """`<task id> <title>` for every task card in the accepted Blueprint."""
    try:
        document = yaml.safe_load((blueprint / "TASK_CARDS.yaml").read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return []
    tasks = document.get("tasks") if isinstance(document, dict) else None
    lines: list[str] = []
    for task in tasks if isinstance(tasks, list) else []:
        if not isinstance(task, dict):
            continue
        task_id = str(task.get("id") or task.get("task_id") or "").strip()
        title = " ".join(str(task.get("title") or "").split())
        if task_id:
            lines.append(f"{task_id} {title}".strip())
    return lines


def write_intent(
    workspace: Path, *, head: str, program: Mapping[str, str], tasks: list[str], campaign_id: str
) -> Path:
    """`.l9/pr/pr-intent.json` (l9.pr_intent.v1) for the SSOT composer."""
    focus = (
        f"Program Execution campaign {campaign_id}: every task below was executed in its own "
        "worker window and verified by the Controller before it was integrated. " + "; ".join(tasks)
    )
    intent = {
        "schema": "l9.pr_intent.v1",
        "head": head,
        # The campaign PR title convention (campaigns/README.md): `[<id>] <name>`.
        "title": f"[{campaign_id}] {program['name']}",
        "problem": program["objective"] or program["name"],
        "reviewer_focus": focus,
    }
    path = workspace / ".l9" / "pr" / "pr-intent.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(intent, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _record(pec_workspace: Path) -> dict[str, Any] | None:
    path = pec_workspace / PUBLICATION_RECORD
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return record if isinstance(record, dict) else None


def _tail(text: str, lines: int = 40) -> str:
    return "\n".join((text or "").splitlines()[-lines:])


# -- the finish ----------------------------------------------------------------


def _changed_files(spawn: Spawn, repo: Path, left: str, right: str) -> set[str]:
    diff = _git(spawn, repo, "diff", "--name-only", "-z", f"{left}..{right}")
    if diff.returncode != 0:
        raise PublicationError(
            "STACK_BASE_UNVERIFIABLE",
            f"cannot diff {left}..{right}: {(diff.stderr or diff.stdout).strip()}",
        )
    return {item for item in diff.stdout.split("\0") if item}


def require_stack_base(
    spawn: Spawn,
    workspace: Path,
    *,
    head: str,
    source: Mapping[str, Any],
    stack: Mapping[str, Any],
) -> dict[str, Any]:
    """The campaign still stands on its declared stack base (ledger H3, #1485).

    The recorded base must be the revision the integration branch was built
    from, and ``head`` must descend from it. When the PR head moved since the
    record, the move must descend from the recorded base and touch no file the
    campaign changed: that is the disjointness re-check at the base. Anything
    else fails closed and names the commits.
    """
    base = str(stack.get("base_sha") or "")
    ref = str(stack.get("head_ref") or "")
    if source.get("source_revision") != base:
        raise PublicationError(
            "STACK_BASE_NOT_SOURCE",
            f"the integration branch was built from {source.get('source_revision')}, not the "
            f"recorded stack base {base} ({ref})",
        )
    if _git(spawn, workspace, "merge-base", "--is-ancestor", base, head).returncode != 0:
        raise PublicationError(
            "STACK_BASE_NOT_IN_CAMPAIGN", f"{head} does not descend from the stack base {base}"
        )
    fetched = _git(
        spawn, workspace, "fetch", "origin", f"+refs/heads/{ref}:refs/remotes/origin/{ref}"
    )
    if fetched.returncode != 0:
        raise PublicationError(
            "BASE_UNFETCHABLE", f"git fetch origin {ref}: {fetched.stderr.strip()}"
        )
    current = _git(spawn, workspace, "rev-parse", f"origin/{ref}").stdout.strip()
    expected = str(stack.get("current_head_sha") or current)
    if not current or current != expected:
        raise PublicationError(
            "STACK_BASE_UNVERIFIABLE",
            f"origin/{ref} is {current or 'unresolved'} but the pull request reports {expected}",
        )
    moved: list[str] = []
    if current != base:
        if _git(spawn, workspace, "merge-base", "--is-ancestor", base, current).returncode != 0:
            raise PublicationError(
                "STACK_BASE_REWRITTEN",
                f"{ref} moved from {base} to {current} without descending from it",
            )
        overlap = _changed_files(spawn, workspace, base, current) & _changed_files(
            spawn, workspace, base, head
        )
        if overlap:
            raise PublicationError(
                "STACK_BASE_NOT_DISJOINT",
                f"{ref} moved from {base} to {current} and changed files this campaign also "
                f"changed: {', '.join(sorted(overlap))}",
            )
        moved = [base, current]
    return {
        "pull_request": stack.get("pull_request"),
        "head_ref": ref,
        "base_sha": base,
        "current_head_sha": current,
        "moved": moved,
        "declared": stack.get("declared"),
        "declared_by": stack.get("declared_by"),
    }


def _release_and_publish(
    run: Spawn,
    *,
    ssot: Path,
    pec_workspace: Path,
    workspace: Path,
    base_ref: str,
    contract_id: str,
    env_source: Mapping[str, str],
    stack: Mapping[str, Any] | None,
    log_path: Path,
) -> tuple[list[str], dict[str, Any]]:
    """L4 release of the exact tree, then the SSOT `make pr`; returns argv and its summary."""
    python = str(ssot / ".venv" / "bin" / "python")
    l4 = str(ssot / "ops" / "autonomy" / "l4_local.py")
    for step in (
        ["begin", "--contract-id", contract_id, "--base", base_ref],
        ["authorize-release"],
    ):
        released = run(
            [python, l4, "--workspace", str(workspace), *step],
            timeout=L4_TIMEOUT_S,
            cwd=workspace,
            env=_git_env(),
        )
        if released.returncode != 0:
            raise PublicationError(
                "L4_RELEASE_REFUSED",
                f"l4_local {step[0]}: {_tail(released.stderr or released.stdout, 10)}",
            )
    argv = sanctioned_make_pr_argv(ssot, workspace)
    child_env = dict(env_source)
    for key in _STRIPPED_ENV:
        child_env.pop(key, None)
    child_env.pop("L9_TASK_BASE_AUTHORIZED", None)
    # publish.mk opens the pull request only when OPEN_PR=1. Stripping a
    # caller value and then setting 1 is the org ceremony: gate, push, and
    # open. PUSH_ONLY stays stripped so this cannot become push-without-PR.
    child_env.update(
        {
            "OPEN_PR": "1",
            "PR_REMEDIATE": "0",
            "PR_BASE": base_ref,
            "PR_STACK": "",
            "WS": str(workspace),
        }
    )
    if stack is not None:
        # The declared stack base is the explicit, recorded non-main base the
        # main-bound gate accepts (E4); PR_STACK stays empty so make pr does not
        # re-resolve it to some other chain tip.
        child_env["L9_TASK_BASE_AUTHORIZED"] = (
            f"declared campaign stack base {stack.get('declared')} = "
            f"#{stack.get('pull_request')} {stack.get('head_ref')}@{stack.get('base_sha')}"
        )
    completed = run(argv, timeout=MAKE_PR_TIMEOUT_S, cwd=workspace, env=child_env)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        f"$ OPEN_PR=1 PR_REMEDIATE=0 PR_BASE={base_ref} {' '.join(argv)}\n"
        f"exit={completed.returncode}\n--- stdout ---\n{completed.stdout}\n"
        f"--- stderr ---\n{completed.stderr}\n",
        encoding="utf-8",
    )
    if completed.returncode != 0:
        raise PublicationError(
            "MAKE_PR_FAILED",
            f"SSOT make pr exited {completed.returncode}; see {log_path}\n"
            + _tail(completed.stdout + "\n" + completed.stderr),
        )
    try:
        summary = json.loads(
            (workspace / ".l9" / "pr" / "pr-summary.json").read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError) as exc:
        raise PublicationError(
            "PUBLICATION_UNREPORTED", f"make pr passed but wrote no readable pr-summary.json: {exc}"
        ) from exc
    if not summary.get("number") or not summary.get("url"):
        raise PublicationError(
            "PUBLICATION_UNREPORTED", "pr-summary.json names no pull request number and url"
        )
    return argv, summary


def _base_for(spawn: Spawn, workspace: Path, base_ref: str, stack: Mapping[str, Any] | None) -> str:
    """The ref publication targets: the stack PR's head branch, else ``base_ref`` fetched."""
    if stack is not None:
        return f"origin/{stack['head_ref']}"
    remote_branch = base_ref.removeprefix("origin/")
    fetched = _git(spawn, workspace, "fetch", "origin", remote_branch)
    if fetched.returncode != 0:
        raise PublicationError(
            "BASE_UNFETCHABLE", f"git fetch origin {remote_branch}: {fetched.stderr.strip()}"
        )
    return base_ref


def _require_clean_head(spawn: Spawn, workspace: Path) -> str:
    dirty = _git(spawn, workspace, "status", "--porcelain", "--untracked-files=no")
    if dirty.returncode != 0 or dirty.stdout.strip():
        raise PublicationError(
            "INTEGRATION_TREE_DIRTY",
            f"{workspace} carries uncommitted tracked changes; only verified commits publish",
        )
    head = _git(spawn, workspace, "rev-parse", "HEAD").stdout.strip()
    if not head:
        raise PublicationError("INTEGRATION_HEAD_UNRESOLVED", f"cannot resolve HEAD of {workspace}")
    return head


def publish_campaign(
    *,
    pec_workspace: Path,
    campaign_id: str,
    target: Path,
    blueprint: Path,
    base_ref: str,
    authority: Mapping[str, Any],
    spawn: Spawn | None = None,
    environ: Mapping[str, str] | None = None,
    stack: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Publish the verified campaign integration branch through the SSOT `make pr`.

    Idempotent per head: a record for the same head is returned as is, and
    `make pr` itself refreshes rather than duplicates an open PR. ``stack`` is
    the recorded stack base refreshed for publication (campaign_stack); when
    given, publication targets that PR's head branch.
    """
    require_route(authority)
    run = spawn or _run_child()
    env_source = os.environ if environ is None else environ
    ssot = governance_ssot(env_source)
    branch = f"campaign/{campaign_id}"
    workspace = resolve_integration_worktree(run, pec_workspace, target, branch)
    head = _require_clean_head(run, workspace)

    prior = _record(pec_workspace)
    if prior and prior.get("status") == "published" and prior.get("head_sha") == head:
        return prior

    source = require_source_lineage(run, workspace, pec_workspace, branch, head)
    stacked = (
        require_stack_base(run, workspace, head=head, source=source, stack=stack)
        if stack is not None
        else None
    )
    base_ref = _base_for(run, workspace, base_ref, stacked)
    ahead = _git(run, workspace, "rev-list", "--count", f"{base_ref}..HEAD").stdout.strip()
    if not ahead.isdigit() or int(ahead) < 1:
        raise PublicationError(
            "NOTHING_TO_PUBLISH", f"{branch} carries no commit ahead of {base_ref}"
        )
    # Commits ahead are not a change: a head whose tree equals the base, or
    # equals the source the campaign was built on, publishes nothing new. The
    # second is the duplicate: memory#307 republished another open PR's head
    # because the campaign added nothing to it (PE-HARDEN W1-2).
    source_revision = str(source.get("source_revision") or "")
    for other, meaning in (
        (base_ref, f"the same tree as {base_ref}"),
        (source_revision, f"nothing over its source {source_revision[:12]}; it would duplicate it"),
    ):
        same = _git(run, workspace, "diff", "--quiet", other, head)
        if same.returncode == 0:
            raise PublicationError(
                "NOTHING_TO_PUBLISH", f"{branch} at {head[:12]} carries {meaning}"
            )
        if same.returncode != 1:
            # An unreadable comparison proves nothing either way: fail closed.
            raise PublicationError(
                "INTEGRATION_HEAD_UNRESOLVED",
                f"cannot compare {branch} at {head[:12]} with {other}: "
                f"{(same.stderr or '').strip()[:300]}",
            )

    program = program_identity(blueprint)
    write_intent(
        workspace,
        head=head,
        program=program,
        tasks=_task_lines(blueprint),
        campaign_id=campaign_id,
    )
    argv, summary = _release_and_publish(
        run,
        ssot=ssot,
        pec_workspace=pec_workspace,
        workspace=workspace,
        base_ref=base_ref,
        contract_id=f"pe-{campaign_id}",
        env_source=env_source,
        stack=stacked,
        log_path=pec_workspace / PUBLICATION_LOG,
    )
    ssot_revision = _git(run, ssot, "rev-parse", "HEAD").stdout.strip()
    record = {
        "schema": PUBLICATION_SCHEMA,
        "campaign_id": campaign_id,
        "status": "published",
        "route": PUBLICATION_ROUTE,
        "repository": summary.get("repo"),
        "number": summary.get("number"),
        "url": summary.get("url"),
        "base": base_ref,
        "head_branch": branch,
        "head_sha": head,
        "published_head_sha": summary.get("head_sha"),
        "summary_source": summary.get("source"),
        "source_revision": source.get("source_revision"),
        "stack": stacked,
        "workspace": str(workspace),
        "ssot": str(ssot),
        "ssot_revision": ssot_revision,
        "command": f"OPEN_PR=1 PR_REMEDIATE=0 PR_BASE={base_ref} {' '.join(argv)}",
        "merge": "not_performed",
        "recorded_at": _now(),
    }
    path = pec_workspace / PUBLICATION_RECORD
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return record


# -- one task (ledger C3, #1444) ------------------------------------------------

INTEGRATION_RECEIPT_SCHEMA = "program-execution-controller.integration-receipt.v2"
TASK_PUBLICATIONS = Path("runtime") / "publications"


def task_branch(campaign_id: str, task_id: str) -> str:
    return f"pec/{campaign_id}/{task_id.lower()}"


def integration_receipt(pec_workspace: Path, campaign_id: str, task_id: str) -> dict[str, Any]:
    """The Controller's integration receipt for ``task_id``: what it landed, where."""
    if not task_id or any(char in task_id for char in "/\\\0") or task_id in {".", ".."}:
        raise PublicationError("TASK_ID_INVALID", f"{task_id!r} is not a task id")
    path = pec_workspace / "receipts" / "integration" / f"{task_id}.json"
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PublicationError(
            "TASK_NOT_INTEGRATED", f"{task_id} has no readable integration receipt at {path}"
        ) from exc
    commits = receipt.get("integrated_commits") if isinstance(receipt, dict) else None
    if (
        not isinstance(receipt, dict)
        or receipt.get("schema") != INTEGRATION_RECEIPT_SCHEMA
        or receipt.get("task_id") != task_id
        or receipt.get("integration_branch") != f"campaign/{campaign_id}"
        or len(str(receipt.get("campaign_sha") or "")) != 40
        or not isinstance(commits, list)
    ):
        raise PublicationError(
            "TASK_NOT_INTEGRATED",
            f"{path} is not an integration receipt of {task_id} on campaign/{campaign_id}",
        )
    if not commits:
        raise PublicationError(
            "NOTHING_TO_PUBLISH", f"{task_id} integrated no commit; there is nothing to publish"
        )
    return receipt


def _task_record_path(pec_workspace: Path, task_id: str) -> Path:
    return pec_workspace / TASK_PUBLICATIONS / f"{task_id}.json"


def _task_record(pec_workspace: Path, task_id: str) -> dict[str, Any] | None:
    try:
        value = json.loads(_task_record_path(pec_workspace, task_id).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _write_task_record(pec_workspace: Path, task_id: str, record: Mapping[str, Any]) -> None:
    path = _task_record_path(pec_workspace, task_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(record), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _prepare_task_tree(
    run: Spawn,
    *,
    pec_workspace: Path,
    target: Path,
    branch: str,
    base_ref: str,
    receipt: Mapping[str, Any],
    task_id: str,
) -> tuple[Path, str]:
    """A worktree on ``branch``: ``base_ref`` plus exactly the task's integrated commits.

    Created once. A later call reuses it only when this publisher prepared it
    from the same campaign_sha (its record says so); anything else at that
    branch or path is refused, never overwritten.
    """
    tree = pec_workspace / "publish" / task_id
    prior = _task_record(pec_workspace, task_id)
    branch_exists = (
        _git(run, target, "rev-parse", "--verify", f"refs/heads/{branch}").returncode == 0
    )
    if branch_exists or tree.exists():
        if (
            not prior
            or prior.get("campaign_sha") != receipt["campaign_sha"]
            or prior.get("branch") != branch
            or _worktrees(run, target).get(tree.resolve()) != f"refs/heads/{branch}"
        ):
            raise PublicationError(
                "TASK_BRANCH_FOREIGN",
                f"{branch} or {tree} already exists and was not prepared by this publisher from "
                f"{task_id} at {receipt['campaign_sha']}; it is not overwritten",
            )
        return tree.resolve(), str(prior["prepared_head"])
    tree.parent.mkdir(parents=True, exist_ok=True)
    added = _git(run, target, "worktree", "add", "-b", branch, str(tree), base_ref)
    if added.returncode != 0:
        raise PublicationError(
            "TASK_WORKTREE_UNAVAILABLE",
            f"cannot add {tree} on {branch} at {base_ref}: "
            f"{(added.stderr or added.stdout).strip()}",
        )
    identity = (
        "-c",
        "user.name=Program Execution Controller",
        "-c",
        "user.email=pec-controller@l9.invalid",
    )
    for commit in receipt["integrated_commits"]:
        picked = _git(run, tree, *identity, "cherry-pick", "--allow-empty-message", str(commit))
        if picked.returncode != 0:
            _git(run, tree, "cherry-pick", "--abort")
            raise PublicationError(
                "TASK_NOT_INDEPENDENT",
                f"{task_id} commit {commit} does not apply to {base_ref} on its own "
                f"({_tail(picked.stderr or picked.stdout, 3)}); it depends on an earlier task. "
                f"Publish the campaign, or that task first. {tree} keeps the failed attempt",
            )
    head = _git(run, tree, "rev-parse", "HEAD").stdout.strip()
    _write_task_record(
        pec_workspace,
        task_id,
        {
            "schema": PUBLICATION_SCHEMA,
            "campaign_id": receipt["integration_branch"].removeprefix("campaign/"),
            "task_id": task_id,
            "status": "prepared",
            "branch": branch,
            "campaign_sha": receipt["campaign_sha"],
            "integrated_commits": list(receipt["integrated_commits"]),
            "prepared_head": head,
            "base": base_ref,
            "recorded_at": _now(),
        },
    )
    return tree.resolve(), head


def publish_task(
    *,
    pec_workspace: Path,
    campaign_id: str,
    task_id: str,
    target: Path,
    blueprint: Path,
    base_ref: str,
    authority: Mapping[str, Any],
    spawn: Spawn | None = None,
    environ: Mapping[str, str] | None = None,
    stack: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Publish one task from its own campaign_sha through the SSOT `make pr` (ledger C3).

    The task's campaign_sha must be on the integration branch, which must
    still descend from its recorded source. A fresh branch at the publication
    base carries exactly the commits the Controller integrated for the task,
    and the same ceremony as a whole campaign (overlap, gitleaks, L4 release,
    file scope) publishes it. Idempotent per prepared head.
    """
    require_route(authority)
    run = spawn or _run_child()
    env_source = os.environ if environ is None else environ
    ssot = governance_ssot(env_source)
    receipt = integration_receipt(pec_workspace, campaign_id, task_id)
    integration = f"campaign/{campaign_id}"
    if _git(run, target, "rev-parse", "--verify", f"refs/heads/{integration}").returncode != 0:
        raise PublicationError(
            "CAMPAIGN_MISSING", f"{target} has no {integration}; nothing was integrated"
        )
    campaign_head = _git(run, target, "rev-parse", f"refs/heads/{integration}").stdout.strip()
    campaign_sha = str(receipt["campaign_sha"])
    if (
        _git(run, target, "merge-base", "--is-ancestor", campaign_sha, campaign_head).returncode
        != 0
    ):
        raise PublicationError(
            "TASK_NOT_INTEGRATED",
            f"{task_id} campaign_sha {campaign_sha} is not in {integration} at {campaign_head}",
        )
    source = require_source_lineage(run, target, pec_workspace, integration, campaign_head)
    stacked = (
        require_stack_base(run, target, head=campaign_head, source=source, stack=stack)
        if stack is not None
        else None
    )
    base_ref = _base_for(run, target, base_ref, stacked)
    branch = task_branch(campaign_id, task_id)
    tree, head = _prepare_task_tree(
        run,
        pec_workspace=pec_workspace,
        target=target,
        branch=branch,
        base_ref=base_ref,
        receipt=receipt,
        task_id=task_id,
    )
    if _require_clean_head(run, tree) != head:
        raise PublicationError(
            "TASK_BRANCH_FOREIGN", f"{tree} moved from the prepared head {head}; not publishing"
        )
    prior = _task_record(pec_workspace, task_id) or {}
    if prior.get("status") == "published" and prior.get("head_sha") == head:
        return prior

    program = program_identity(blueprint)
    titles = {line.split(" ", 1)[0]: line for line in _task_lines(blueprint)}
    write_intent(
        tree,
        head=head,
        program={**program, "name": f"{titles.get(task_id, task_id)} ({program['name']})"},
        tasks=[titles.get(task_id, task_id)],
        campaign_id=campaign_id,
    )
    argv, summary = _release_and_publish(
        run,
        ssot=ssot,
        pec_workspace=pec_workspace,
        workspace=tree,
        base_ref=base_ref,
        contract_id=f"pe-{campaign_id}-{task_id.lower()}",
        env_source=env_source,
        stack=stacked,
        log_path=pec_workspace / TASK_PUBLICATIONS / f"{task_id}.log",
    )
    record = {
        **prior,
        "status": "published",
        "route": PUBLICATION_ROUTE,
        "repository": summary.get("repo"),
        "number": summary.get("number"),
        "url": summary.get("url"),
        "base": base_ref,
        "head_branch": branch,
        "head_sha": head,
        "published_head_sha": summary.get("head_sha"),
        "source_revision": source.get("source_revision"),
        "stack": stacked,
        "workspace": str(tree),
        "ssot": str(ssot),
        "ssot_revision": _git(run, ssot, "rev-parse", "HEAD").stdout.strip(),
        "command": f"OPEN_PR=1 PR_REMEDIATE=0 PR_BASE={base_ref} {' '.join(argv)}",
        "merge": "not_performed",
        "recorded_at": _now(),
    }
    _write_task_record(pec_workspace, task_id, record)
    return record
