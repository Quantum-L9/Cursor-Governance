#!/usr/bin/env python3
"""L4 local autonomy — stacked local commits, no mid-execution push.

SSOT doctrine: ops/autonomy/surface_profile.yaml (l4_local_autonomy).
State + receipts live under <workspace>/.l9/autonomy/ (gitignored).

L4 owns exact-tree release authorization only. It does not own validation
or repair: publication validation belongs to `make pr`, and audit/repair
capabilities run outside it (CANONICAL_LAW PUBLISH_ASSURANCE_DECOUPLING_V1).

Phases:
  executing          - local commits on stacked branch; push/PR denied
  release_authorized - scoped push + PR for the exact authorized tree

The release receipt binds the working tree's content digest. `head_sha`
stays recorded, and remains what `extend-release` chains on, but it is
metadata rather than the binding: HEAD is a proxy for a tree, so an amend
or a rebase that changes no bytes used to void an attestation that was
still true — and a receipt that expires for reasons unrelated to its
subject teaches re-stamping on a schedule. A content change still voids it,
which is the part that has to hold.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    # One import for the type checker: both runtime branches below bind the same
    # function from the same file, but a name bound by two import statements is a
    # redefinition to mypy (no-redef).
    from ops.autonomy.receipt_binding import (
        digest_records,
        partitioned_digest,
        tree_digest,
        tree_records,
    )
else:
    try:
        from ops.autonomy.receipt_binding import (
            digest_records,
            partitioned_digest,
            tree_digest,
            tree_records,
        )
    except ImportError:  # pragma: no cover - script invocation from ops/autonomy
        from receipt_binding import digest_records, partitioned_digest, tree_digest, tree_records

SCHEMA = "l9.l4_local_phase/v1"
RECEIPT_SCHEMA = "l9.l4_local_release_receipt/v2"
RECEIPT_SCHEMA_V1 = "l9.l4_local_release_receipt/v1"
STATE_REL = Path(".l9/autonomy/l4-local-phase.json")
RECEIPT_REL = Path(".l9/autonomy/l4-release-receipt.json")

PHASE_EXECUTING = "executing"
PHASE_RELEASE = "release_authorized"


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def workspace_root(explicit: str | None = None) -> Path:
    if explicit:
        candidate = Path(explicit).expanduser()
    else:
        env = os.environ.get("L9_L4_WORKSPACE") or os.environ.get("WS")
        candidate = Path(env).expanduser() if env else Path.cwd()
    return _validated_git_root(candidate)


def hook_home_sentinels() -> frozenset[Path]:
    """Hook process dirs that are never a repo workspace (Cursor/Claude homes).

    Shared with ``workflows/gmp_executor.py``: a git toplevel at one of these
    paths is never an authorized WORK root.
    """
    home = Path.home().resolve()
    return frozenset({home, home / ".cursor", home / ".claude"})


_hook_home_sentinels = hook_home_sentinels


def _cursor_project_slug(root: Path) -> str:
    return "-".join(root.resolve().parts).lstrip("-")


def _usable_dir(raw: object) -> Path | None:
    if not raw:
        return None
    try:
        path = Path(str(raw)).expanduser().resolve()
    except OSError:
        return None
    if path in _hook_home_sentinels() or not path.is_dir():
        return None
    return path


def _event_workspace_roots(event: dict[str, Any]) -> list[Path]:
    raw = event.get("workspace_roots") or event.get("workspaceRoots") or []
    if not isinstance(raw, list):
        return []
    out: list[Path] = []
    for item in raw:
        path = _usable_dir(item)
        if path is not None and path not in out:
            out.append(path)
    return out


def _pick_event_workspace(event: dict[str, Any], candidates: list[Path]) -> Path | None:
    """Prefer the root that matches this conversation's Cursor project folder."""
    if not candidates:
        return None
    transcript = str(event.get("transcript_path") or "").replace("/", "-")
    for cand in candidates:
        slug = _cursor_project_slug(cand)
        if slug and slug in transcript:
            return cand
    ssot = _usable_dir(Path.home() / ".cursor-governance")
    if ssot is not None:
        for cand in candidates:
            if cand == ssot:
                return cand
    return candidates[0]


def workspace_from_event(event: dict[str, Any]) -> Path:
    """Resolve workspace from a Claude/Cursor hook event, else cwd git root.

    Cursor beforeShellExecution often sends ``cwd=""`` and the real checkout in
    ``workspace_roots``. Empty cwd must not fall through to the hook process
    cwd (``~/.cursor`` / ``~/.claude``), which is not a git work tree.
    """
    tool_input = event.get("tool_input") or {}
    explicit: Path | None = None
    if isinstance(tool_input, dict):
        for key in ("cwd", "working_directory", "workspace"):
            explicit = _usable_dir(tool_input.get(key))
            if explicit is not None:
                break
    if explicit is None:
        for key in ("cwd", "working_directory", "workspace"):
            explicit = _usable_dir(event.get(key))
            if explicit is not None:
                break
    candidates: list[Path] = []
    if explicit is not None:
        candidates.append(explicit)
    for root in _event_workspace_roots(event):
        if root not in candidates:
            candidates.append(root)
    picked = _pick_event_workspace(event, candidates)
    if picked is not None:
        return picked
    return workspace_root()


def _validated_git_root(candidate: Path) -> Path:
    """Resolve a workspace only when it is an existing git work tree."""
    root = candidate.resolve()
    if not root.is_dir():
        raise RuntimeError(f"L4 workspace is not a directory: {root}")
    git_meta = root / ".git"
    if not git_meta.exists():
        raise RuntimeError(f"L4 workspace is not a git work tree: {root}")
    return root


STATE_FILENAME = "l4-local-phase.json"
RECEIPT_FILENAME = "l4-release-receipt.json"
BREAKGLASS_FILENAME = "breakglass.json"
BREAKGLASS_SCHEMA = "l9.l4_breakglass.v1"


def _expand_state_dir(raw: str, root: Path) -> Path:
    text = raw.strip().replace("${HOME}", str(Path.home())).replace("$HOME", str(Path.home()))
    path = Path(text).expanduser()
    if not path.is_absolute():
        path = root / path
    return path


def workspace_identity(root: Path) -> str:
    """Stable identity of the workspace an L4 state file belongs to.

    The resolved git work tree, because the L4 unit is the WORKTREE, not the
    repository: rule 49 gives one mutating agent one checkout, and two
    worktrees of the same repo are two independent L4 subjects.
    """
    return str(_validated_git_root(root))


def _workspace_slug(root: Path) -> str:
    """Directory segment that keeps one workspace's state out of another's."""
    identity = workspace_identity(root)
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:12]
    return f"{Path(identity).name}-{digest}"


def _autonomy_dir(root: Path) -> Path:
    """Resolve the L4 state directory.

    ``L9_AUTONOMY_STATE_DIR`` relocates state outside the worktree when set
    (template default: ``$HOME/.l9/autonomy``). Unset, or a leftover receipt
    that only exists under ``<workspace>/.l9/autonomy``, keeps the gitignored
    worktree fallback. This function never deletes the old receipt.

    A relocated directory is namespaced per workspace. It used to be shared:
    every repository on the machine read and wrote ONE ``~/.l9/autonomy``, and
    the state files carried ``stacked_branch`` but no workspace, so a release
    authorized in one repo satisfied ``release_allows_remote`` in a different
    repo whose branch happened to share the name. A fleet where every repo
    carries the same branch name made that the normal case rather than the
    edge one. Namespacing removes the collision; the identity check in
    :func:`_state_workspace_conflict` still refuses a file that reaches this
    workspace by any other route.
    """
    base = _validated_git_root(root)
    legacy = base.joinpath(".l9", "autonomy")
    env = os.environ.get("L9_AUTONOMY_STATE_DIR", "").strip()
    if env:
        chosen = _expand_state_dir(env, base)
        if chosen == legacy:
            return chosen
        scoped = chosen / _workspace_slug(root)
        if not (scoped / RECEIPT_FILENAME).is_file() and (legacy / RECEIPT_FILENAME).is_file():
            return legacy
        return scoped
    return legacy


def state_path(root: Path) -> Path:
    return _autonomy_dir(root).joinpath(STATE_FILENAME)


def receipt_path(root: Path) -> Path:
    return _autonomy_dir(root).joinpath(RECEIPT_FILENAME)


def breakglass_path(root: Path) -> Path:
    return _autonomy_dir(root).joinpath(BREAKGLASS_FILENAME)


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout.strip()


def current_branch(root: Path) -> str:
    """The checked-out branch, including on a repository with no commits.

    `rev-parse --abbrev-ref HEAD` cannot answer for an unborn HEAD -- it fails
    with "ambiguous argument 'HEAD'". A freshly `git init`-ed repository is a
    legitimate state, and this runs inside the execution gate, so raising there
    turned every policy question in such a repository into an
    INTERNAL_EVALUATION_ERROR denial. `branch --show-current` answers without a
    commit; `rev-parse` stays the fallback for a detached HEAD, which
    `--show-current` reports as empty.
    """
    try:
        branch = _git(root, "branch", "--show-current")
    except RuntimeError:
        branch = ""
    if branch:
        return branch
    try:
        return _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    except RuntimeError:
        return ""


def current_head(root: Path) -> str:
    """The HEAD sha, or "" when HEAD is unborn or unreadable."""
    try:
        return _git(root, "rev-parse", "HEAD")
    except RuntimeError:
        return ""


#: Where a PR template copy may live in the RELEASED repository. GitHub's
#: default filename is `.github/pull_request_template.md`.
#:
#: Reported, never composed from: `ops/scripts/open_pr_after_gate.sh` composes
#: every body from the org's canonical `<owner>/.github` template at an exact
#: commit (compose_pr_body.resolve_template), so a local copy cannot change the
#: body's schema. The receipt field says whether the repo still carries one for
#: org-managed sync to reconcile.
PR_TEMPLATE_CANDIDATES: tuple[str, ...] = (
    ".github/pull_request_template.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "docs/PULL_REQUEST_TEMPLATE.md",
)


def resolve_pr_template(root: Path) -> str | None:
    """The released repo's own PR template, workspace-relative, or None.

    `null` is the correct and informative answer for a repository that ships no
    template — the publisher will fall back to the governance clone, and saying
    so honestly is what lets a reader tell the two cases apart. Previously this
    field was the literal string "PULL_REQUEST_TEMPLATE.md" in every receipt,
    whether or not the released repo had one.

    Existence is matched on the directory listing, not Path.is_file alone, so a
    case-insensitive volume cannot return `.github/PULL_REQUEST_TEMPLATE.md`
    for a file created as `pull_request_template.md`.
    """
    for rel in PR_TEMPLATE_CANDIDATES:
        candidate = root / rel
        parent = candidate.parent
        if not parent.is_dir():
            continue
        try:
            names = os.listdir(parent)
        except OSError:
            continue
        if Path(rel).name in names and candidate.is_file():
            return rel
    return None


def load_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def write_autonomy_json(root: Path, filename: str, data: dict[str, Any]) -> None:
    """Write JSON under the resolved L4 state directory using an allowlisted filename only."""
    if filename not in {STATE_FILENAME, RECEIPT_FILENAME, BREAKGLASS_FILENAME}:
        raise RuntimeError(f"refusing non-allowlisted L4 filename: {filename}")
    # Route through _autonomy_dir so L9_AUTONOMY_STATE_DIR is honoured on writes
    # (same path as load_phase / load_receipt) rather than hardcoding <workspace>/.l9/autonomy.
    autonomy_dir = _autonomy_dir(root)
    # Sonar-recognized sanitizer: realpath + commonpath (see render_principals.under_root).
    autonomy_base = os.path.realpath(str(autonomy_dir))
    os.makedirs(autonomy_base, exist_ok=True)
    target = os.path.realpath(os.path.join(autonomy_base, filename))
    if os.path.commonpath([autonomy_base, target]) != autonomy_base:
        raise RuntimeError(f"L4 state path escapes autonomy dir: {target}")
    # Stamp the subject. A state file that cannot name its own workspace cannot
    # be checked against the one asking to push, which is exactly how a receipt
    # written for one repo came to authorize another. Stamped in place, not on a
    # copy, so the dict a caller keeps (and returns) is the one on disk.
    data["workspace"] = workspace_identity(root)
    payload = json.dumps(data, indent=2, sort_keys=True) + "\n"
    with open(target, "w", encoding="utf-8") as handle:
        handle.write(payload)


def load_phase(root: Path) -> dict[str, Any] | None:
    return load_json(state_path(root))


def load_receipt(root: Path) -> dict[str, Any] | None:
    return load_json(receipt_path(root))


#: Where rule 48 has the author write ``pr-intent.json`` before ``make pr``.
PR_STATE_RELPATH = Path(".l9") / "pr"


def ensure_pr_state_dir(root: Path) -> Path:
    """Create ``<workspace>/.l9/pr`` so the PR intent can be written (#1279).

    Only ``make pr`` (pr_preflight.sh) used to create it, after the point where
    rule 48 asks for the intent, so a fresh clone could not hold one. Every
    surface runs ``begin`` / ``authorize-release`` first; an empty directory is
    invisible to git and to the release's tree digest.
    """
    path = root / PR_STATE_RELPATH
    path.mkdir(parents=True, exist_ok=True)
    return path


def begin(
    root: Path,
    *,
    contract_id: str | None = None,
    stacked_base: str | None = None,
) -> dict[str, Any]:
    branch = current_branch(root)
    if branch in {"main", "master", "HEAD"}:
        # Name the directory, not just the branch. A refusal that says only
        # "refused on 'main'" reads as a policy error when the real cause is
        # usually that the command ran from the wrong tree -- a hook, a
        # subshell, or a compound command that changed directory. IMP-06's
        # second clause: say which repository was resolved, and name the flag
        # that retargets it.
        raise RuntimeError(
            f"L4 begin refused on '{branch}' in {root} — "
            "create a stacked feature branch first (run the line below as its own call), "
            "or did you mean --workspace <target repo>?"
            "\n  Run: git switch -c TASK_BRANCH"
        )
    state = {
        "schema": SCHEMA,
        "phase": PHASE_EXECUTING,
        "contract_id": contract_id or f"l4-{_utc_now()}",
        "stacked_branch": branch,
        "stacked_base": stacked_base or os.environ.get("PR_BASE", "origin/main"),
        "started_at": _utc_now(),
        "head_sha_at_begin": current_head(root),
    }
    write_autonomy_json(root, STATE_FILENAME, state)
    rp = receipt_path(root)
    if rp.is_file():
        rp.unlink()
    ensure_pr_state_dir(root)
    return state


# ---------------------------------------------------------------------------
# Generated-artifact heal and its re-attestation (#1069, decision CL12)
# ---------------------------------------------------------------------------
#
# `make pr` regenerates generated artifacts after `authorize-release`, which
# changes the attested tree and used to fail its own remote check with
# "L4 receipt stale". Two remedies, in order of preference:
#
# 1. authorize-release runs the same generated heal BEFORE it freezes the
#    release subject, so the attested tree already holds the generator's
#    output and the later heal has nothing to change.
# 2. Where regeneration still happens afterwards, `rebind-generated` writes a
#    NEW receipt for the new head, linking the original's lineage, but only
#    when independent verification shows material equivalence: identical
#    governing inputs (every non-output path), an identical generator
#    identity and version, and a delta confined to that generator's declared
#    outputs. Anything else is "L4 receipt stale" and needs authorize-release.

#: The governance checkout this module belongs to. The generator that heals a
#: workspace is this checkout's, which is also the one `make pr` runs.
GOVERNANCE_ROOT = Path(__file__).resolve().parents[2]
GENERATOR_REL = "ops/scripts/sync_generated_artifacts.py"
GENERATOR_IDENTITY_SCHEMA = "l9.l4_generator_identity/v1"

#: In GENERATED_PATH_PREFIXES but never accepted as a regenerated-only delta.
#: skills/AUTONOMY_MANIFEST.yaml is the hand-authored routing SSOT that only
#: orphan-heal mutates (rule 53); a hand edit to it is a governing input.
REBIND_INELIGIBLE_OUTPUTS: frozenset[str] = frozenset({"skills/AUTONOMY_MANIFEST.yaml"})

#: Same predicate as run_pr_gate.sh `_generated_sources_changed`: the heal runs
#: only when a generator source changed.
_GENERATED_SOURCE_PREFIXES: tuple[str, ...] = (
    "rules/",
    "skills/",
    "commands/",
    "environment/agents/",
    "ops/generated/",
)

_GENERATOR_DEP_RE = re.compile(r'SCRIPTS / "([A-Za-z0-9_]+\.py)"')


def _module_literal(tree: ast.Module, name: str) -> Any:
    for node in tree.body:
        targets: list[ast.expr] = []
        value: ast.expr | None = None
        if isinstance(node, ast.Assign):
            targets, value = list(node.targets), node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        for target in targets:
            if isinstance(target, ast.Name) and target.id == name and value is not None:
                return ast.literal_eval(value)
    raise RuntimeError(f"{GENERATOR_REL} declares no literal {name}")


def generator_identity(gov_root: Path | None = None) -> dict[str, Any]:
    """Identity and version of the generated-artifact generator.

    The generator script, every sibling script it runs (``SCRIPTS / "x.py"``),
    and the output prefixes it declares, each by content digest. Read with
    ``ast`` rather than imported: this runs under whatever ``python3`` the
    publish path finds, which may lack the generator's dependencies.

    Raises:
        RuntimeError: when the generator is absent or its declarations cannot
            be read. No identity is not an identity that matches.
    """
    root = Path(gov_root or GOVERNANCE_ROOT)
    script = root / GENERATOR_REL
    try:
        raw = script.read_bytes()
        tree = ast.parse(raw.decode("utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError) as exc:
        raise RuntimeError(f"generator identity unreadable: {script}: {exc}") from exc
    declared = tuple(_module_literal(tree, "GENERATED_PATH_PREFIXES"))
    try:
        elsewhere = set(_module_literal(tree, "GENERATED_ELSEWHERE"))
    except RuntimeError:
        elsewhere = set()
    # A prefix another generator owns is not this generator's output.
    prefixes = sorted(
        p for p in declared if p not in elsewhere and p not in REBIND_INELIGIBLE_OUTPUTS
    )
    files = {GENERATOR_REL: hashlib.sha256(raw).hexdigest()}
    for name in sorted(set(_GENERATOR_DEP_RE.findall(raw.decode("utf-8")))):
        rel = f"ops/scripts/{name}"
        dep = root / rel
        files[rel] = hashlib.sha256(dep.read_bytes()).hexdigest() if dep.is_file() else "absent"
    acc = hashlib.sha256()
    for rel in sorted(files):
        acc.update(f"file\0{rel}\0{files[rel]}\n".encode())
    for prefix in prefixes:
        acc.update(f"output\0{prefix}\n".encode())
    return {
        "schema": GENERATOR_IDENTITY_SCHEMA,
        "generator": GENERATOR_REL,
        "files": files,
        "output_prefixes": prefixes,
        "digest": acc.hexdigest(),
    }


def _output_predicate(prefixes: list[str] | tuple[str, ...]) -> Callable[[str], bool]:
    frozen = tuple(prefixes)

    def is_output(rel: str) -> bool:
        return any(rel.startswith(p) or rel == p.rstrip(".") for p in frozen)

    return is_output


#: v2 (P1-GEN): the identity records the declared commands. A v1 identity recorded a
#: target list this module kept itself, so the two cannot be compared.
PE_GENERATOR_IDENTITY_SCHEMA = "l9.l4_pe_generator_identity/v2"
CONSUMER_REGISTRY_REL = "ops/autonomy/consumer_registry.py"


def _declared_generation() -> dict[str, Any] | None:
    """The optional consumer's generator declaration, or None when none is registered.

    Read in a subprocess on the governance interpreter: this module runs under whatever
    ``python3`` the publish path finds, which may lack the PyYAML the registry needs.

    Raises:
        RuntimeError: when the declaration is present but broken, or cannot be read.
    """
    proc = subprocess.run(
        [
            _generator_python(GOVERNANCE_ROOT),
            "-B",
            str(GOVERNANCE_ROOT / CONSUMER_REGISTRY_REL),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()[-300:]
        raise RuntimeError(f"generator declaration cannot be used: {detail}")
    return json.loads(proc.stdout)


def pe_generator_identity(root: Path) -> dict[str, Any] | None:
    """Identity, commands and outputs of the declared consumer's generators, or None.

    None when no consumer declares generators, or the workspace carries none of them (the
    gate's `_gate_run_pe_manifests` skips them then too). They live in the workspace, so
    their code is also a governing input. ``commands`` and ``outputs`` are what the gate
    would run and rewrite: a step marked ``only_if_output_exists`` counts only where its
    output is present.

    Raises:
        RuntimeError: when the declaration is broken, or the workspace carries only some
            of the declared generators.
    """
    declared = _declared_generation()
    if declared is None:
        return None
    scripts = list(dict.fromkeys(step["command"][0] for step in declared["steps"]))
    missing = [rel for rel in scripts if not (root / rel).is_file()]
    if len(missing) == len(scripts):
        return None
    if missing:
        raise RuntimeError("declared generator missing from this workspace: " + ", ".join(missing))
    files = {rel: hashlib.sha256((root / rel).read_bytes()).hexdigest() for rel in scripts}
    steps = [
        step
        for step in declared["steps"]
        if not step["only_if_output_exists"] or (root / step["output"]).is_file()
    ]
    commands = [step["command"] for step in steps]
    outputs = [step["output"] for step in steps]
    acc = hashlib.sha256()
    for rel in sorted(files):
        acc.update(f"file\0{rel}\0{files[rel]}\n".encode())
    for command in commands:
        acc.update(("command\0" + "\0".join(command) + "\n").encode())
    for rel in outputs:
        acc.update(f"output\0{rel}\n".encode())
    return {
        "schema": PE_GENERATOR_IDENTITY_SCHEMA,
        "files": files,
        "commands": commands,
        "outputs": outputs,
        "digest": acc.hexdigest(),
    }


def _pe_identity_format_conflict(receipt: dict[str, Any]) -> str | None:
    """Why a receipt's generator identity cannot be compared with today's, or None."""
    recorded = receipt.get("pe_generator")
    if recorded is None:
        return None
    schema = recorded.get("schema") if isinstance(recorded, dict) else None
    if schema == PE_GENERATOR_IDENTITY_SCHEMA:
        return None
    return (
        f"L4 receipt stale: it records its manifest generators as {schema!r}, but this "
        f"version compares {PE_GENERATOR_IDENTITY_SCHEMA!r} — the receipt was written by "
        "another version of l4_local.py and needs a fresh authorization"
        "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
    )


def _receipt_output_predicate(
    generator: dict[str, Any], pe_generator: dict[str, Any] | None
) -> Callable[[str], bool]:
    """Every declared generator's outputs: sync prefixes plus the consumer's files."""
    by_prefix = _output_predicate(generator["output_prefixes"])
    exact = frozenset((pe_generator or {}).get("outputs") or ())

    def is_output(rel: str) -> bool:
        return rel in exact or by_prefix(rel)

    return is_output


def generated_binding(root: Path, gov_root: Path | None = None) -> dict[str, Any]:
    """The receipt fields a generated-heal re-attestation compares against.

    ``generator`` is None, with the reason, when the generator cannot be
    identified; such a receipt can never be rebound, only re-authorized.
    ``pe_generator`` is None when the workspace has no declared consumer's generators.
    """
    try:
        identity = generator_identity(gov_root)
    except RuntimeError as exc:
        return {
            "generator": None,
            "generator_unavailable": str(exc),
            "pe_generator": None,
            "input_digest": None,
            "generated_outputs": None,
        }
    pe = pe_generator_identity(root)
    inputs, outputs = partitioned_digest(root, _receipt_output_predicate(identity, pe))
    return {
        "generator": identity,
        "pe_generator": pe,
        "input_digest": inputs,
        "generated_outputs": outputs,
    }


def _changed_paths_vs_base(root: Path, base: str) -> list[str] | None:
    """Committed and working-tree paths that differ from ``base``; None if unknown."""
    if not base:
        return None
    diff = subprocess.run(
        ["git", "-C", str(root), "diff", "--name-only", f"{base}...HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    status = subprocess.run(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=all"],
        capture_output=True,
        text=True,
        check=False,
    )
    if diff.returncode != 0 or status.returncode != 0:
        return None
    paths = {line.strip() for line in diff.stdout.splitlines() if line.strip()}
    for line in status.stdout.splitlines():
        rel = line[3:].strip()
        if " -> " in rel:
            rel = rel.split(" -> ", 1)[1]
        if rel:
            paths.add(rel.strip('"'))
    return sorted(p for p in paths if not p.startswith(".l9/"))


def _generator_python(gov_root: Path) -> str:
    venv = gov_root / ".venv" / "bin" / "python"
    return str(venv) if venv.is_file() else sys.executable


def heal_generated_before_freeze(
    root: Path, *, base: str, gov_root: Path | None = None
) -> dict[str, Any]:
    """Run the generated heal before authorize-release freezes the tree.

    Same generator, same change-set scoping and same consumer guard as the
    gate's ``_gate_run_sync``, so the heal `make pr` runs afterwards finds
    nothing to change. It may write only the generator's declared outputs: a
    heal that changed a governing input is refused, with the paths, and the
    changes are left in the tree for the author to review.

    Returns a record of what ran, for the receipt. ``L9_L4_GENERATED_HEAL=0``
    disables it; then a later heal is handled by ``rebind-generated``.
    """
    groot = Path(gov_root or GOVERNANCE_ROOT)
    if os.environ.get("L9_L4_GENERATED_HEAL", "1").strip() in {"0", "false", "False", "no"}:
        return {"status": "disabled", "reason": "L9_L4_GENERATED_HEAL=0"}
    script = groot / GENERATOR_REL
    if not script.is_file():
        return {"status": "skipped", "reason": f"no generator at {script}"}
    if not (root / "skills" / "AUTONOMY_MANIFEST.yaml").is_file():
        return {"status": "skipped", "reason": "no skills/AUTONOMY_MANIFEST.yaml in this workspace"}
    changed = _changed_paths_vs_base(root, base)
    if changed is None:
        return {"status": "skipped", "reason": f"change set undeterminable vs {base!r}"}
    if not any(p.startswith(_GENERATED_SOURCE_PREFIXES) for p in changed):
        return {"status": "skipped", "reason": "generated sources unchanged"}
    identity = generator_identity(groot)
    is_output = _output_predicate(identity["output_prefixes"])
    before = {rec[0]: rec for rec in tree_records(root)}
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
        fh.write("\n".join(changed) + "\n")
        changed_file = fh.name
    try:
        proc = subprocess.run(
            [
                _generator_python(groot),
                str(script),
                "--root",
                str(root),
                "--changed-file",
                changed_file,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        os.unlink(changed_file)
    if proc.returncode != 0:
        raise RuntimeError(
            "generated heal failed before the release subject was frozen "
            f"(exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[-400:]}"
            "\n  Fix the generator failure, then run authorize-release again; or authorize "
            "without the heal (make pr will then require rebind-generated):"
            "\n  Run: L9_L4_GENERATED_HEAL=0 python3 ops/autonomy/l4_local.py authorize-release"
        )
    after = {rec[0]: rec for rec in tree_records(root)}
    moved = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
    inputs_moved = [p for p in moved if not is_output(p)]
    if inputs_moved:
        raise RuntimeError(
            "generated heal changed governing inputs, which an authorization must see: "
            + ", ".join(inputs_moved)
            + "\n  Review and commit those changes, then run authorize-release again:"
            "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
        )
    return {
        "status": "ran",
        "healed_paths": moved,
        "generator_digest": identity["digest"],
    }


def regenerated_mismatches(
    root: Path,
    paths: list[str],
    *,
    gov_root: Path | None = None,
    attested_head: str | None = None,
    attested_outputs: dict[str, str] | None = None,
    pe_generator: dict[str, Any] | None = None,
) -> list[str]:
    """Paths in ``paths`` whose live state the declared generators do not reproduce.

    Copies the digested tree (tracked and untracked-not-ignored, the same
    enumeration the receipt binds) into a scratch git repository with the same
    tracked set, runs the generators there over every path and with a scratch
    ``HOME`` (their reconcilers write user-scope adapters, which must never be
    pointed at a scratch tree), and compares each path's bytes and presence.
    The workspace itself is never written.

    With ``attested_outputs``, every output path in the scratch tree is first
    reset to its AUTHORIZED bytes (read from ``attested_head`` and checked
    against the recorded blob), so a generator that reads its prior output
    (a manifest generator may keep the prior entry shape) starts from what
    was authorized, never from the edit being judged.

    Raises:
        RuntimeError: when the copy, an authorized output, or a generator fails.
    """
    groot = Path(gov_root or GOVERNANCE_ROOT)
    script = groot / GENERATOR_REL
    if not script.is_file():
        raise RuntimeError(f"no generator at {script}")
    records = tree_records(root)
    with tempfile.TemporaryDirectory(prefix="l4-regen-") as tmp:
        scratch = Path(tmp) / "ws"
        home = Path(tmp) / "home"
        scratch.mkdir()
        home.mkdir()
        tracked: list[str] = []
        for rel, membership, mode, _blob in records:
            if mode == "160000":
                continue
            src = root / rel
            dst = scratch / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if mode == "120000":
                os.symlink(os.readlink(src), dst)
            else:
                dst.write_bytes(src.read_bytes())
                if mode == "100755":
                    dst.chmod(0o755)
            if membership == "tracked":
                tracked.append(rel)
        env = {**os.environ, "HOME": str(home), "GIT_CONFIG_GLOBAL": os.devnull}
        for args in (
            ["init", "-q"],
            # -f: a tracked path may also match .gitignore; tracked is tracked.
            ["add", "-f", "--pathspec-from-file=-", "--pathspec-file-nul"],
        ):
            proc = subprocess.run(
                ["git", "-C", str(scratch), *args],
                input="\0".join(tracked) if args[0] == "add" else None,
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"scratch git {args[0]} failed: {proc.stderr.strip()[-300:]}")
        if attested_outputs is not None:
            _seed_attested_outputs(root, scratch, attested_head or "", attested_outputs, set(paths))
        # Every path as the change set: each sub-generator runs, through the same
        # --changed-file interface the gate and authorize-release use.
        changed_file = Path(tmp) / "changed.txt"
        changed_file.write_text("\n".join(rec[0] for rec in records) + "\n", encoding="utf-8")
        proc = subprocess.run(
            [
                _generator_python(groot),
                str(script),
                "--root",
                str(scratch),
                "--changed-file",
                str(changed_file),
            ],
            capture_output=True,
            text=True,
            cwd=str(scratch),
            env=env,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"generator exited {proc.returncode}: "
                + (proc.stderr or proc.stdout).strip()[-300:]
            )
        if pe_generator:
            _run_pe_generators(scratch, pe_generator, python=_generator_python(groot), env=env)
        mismatched: list[str] = []
        for rel in paths:
            live, regen = root / rel, scratch / rel
            live_bytes = live.read_bytes() if os.path.lexists(live) else None
            regen_bytes = regen.read_bytes() if os.path.lexists(regen) else None
            if live_bytes != regen_bytes:
                mismatched.append(rel)
        return mismatched


def _seed_attested_outputs(
    root: Path, scratch: Path, head: str, attested: dict[str, str], paths: set[str]
) -> None:
    """Reset each output in ``paths`` to its authorized state in the scratch tree."""
    for rel in sorted(paths):
        dst = scratch / rel
        record = attested.get(rel)
        if record is None:
            if os.path.lexists(dst):
                dst.unlink()
            continue
        _membership, _mode, blob = str(record).split(":", 2)
        data = _git_bytes(root, "show", f"{head}:{rel}") if head else None
        if data is None or hashlib.sha256(data).hexdigest() != blob:
            raise RuntimeError(f"authorized bytes of {rel} are not recoverable from {head[:12]}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)


def _run_pe_generators(
    scratch: Path, pe_generator: dict[str, Any], *, python: str, env: dict[str, str]
) -> None:
    """The declared commands, in their order, inside the scratch tree."""
    for command in pe_generator["commands"]:
        cmd = [python, "-B", *command]
        proc = subprocess.run(
            cmd, capture_output=True, text=True, cwd=str(scratch), env=env, check=False
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"{command[0]} exited {proc.returncode}: "
                + (proc.stderr or proc.stdout).strip()[-300:]
            )


def _receipt_fingerprint(receipt: dict[str, Any]) -> str:
    body = {k: v for k, v in receipt.items() if k != "workspace"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()


def rebind_generated(root: Path, *, from_head: str, gov_root: Path | None = None) -> dict[str, Any]:
    """Write a new release receipt across a generated-only regeneration.

    Never edits the old receipt into naming the new head: the result is a new
    receipt (new ``receipt_id``, the new ``head_sha`` and tree) whose
    ``lineage`` names the receipt it descends from and what changed. Refuses
    with "L4 receipt stale" unless independent verification establishes
    material equivalence:

    * the receipt authorizes exactly ``from_head``, and ``from_head`` is an
      ancestor of HEAD on the same branch (nothing rewritten);
    * the receipt recorded governing inputs and a generator identity;
    * the generator identity and version are unchanged;
    * every governing input (every non-output path, membership and mode
      included) is unchanged, so the delta is confined to declared outputs.
    """
    receipt = load_receipt(root)
    if not receipt or receipt.get("phase") != PHASE_RELEASE:
        raise RuntimeError("rebind-generated requires an existing release_authorized receipt")
    conflict = _state_workspace_conflict(root, receipt, "receipt") or (
        _pe_identity_format_conflict(receipt)
    )
    if conflict:
        raise RuntimeError(conflict)
    branch = current_branch(root)
    if receipt.get("stacked_branch") != branch:
        raise RuntimeError(
            f"rebind-generated: receipt is for branch {receipt.get('stacked_branch')!r}, "
            f"current is {branch!r}"
        )
    remedy = "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
    pinned = str(receipt.get("head_sha") or "").strip()
    if not pinned or pinned != from_head.strip():
        raise RuntimeError(
            f"L4 receipt stale: receipt authorizes {pinned[:12] or '<none>'}, not the "
            f"claimed prior head {from_head[:12]}" + remedy
        )
    head = current_head(root)
    if not head:
        raise RuntimeError("rebind-generated: HEAD is unreadable")
    if head != pinned:
        ancestor = subprocess.run(
            ["git", "-C", str(root), "merge-base", "--is-ancestor", pinned, head],
            capture_output=True,
            text=True,
            check=False,
        )
        if ancestor.returncode != 0:
            raise RuntimeError(
                f"L4 receipt stale: attested {pinned[:12]} is not an ancestor of HEAD "
                f"{head[:12]} — history was rewritten" + remedy
            )
    live_digest = tree_digest(root)
    if head == pinned and live_digest == receipt.get("tree_digest"):
        return receipt
    recorded_gen = receipt.get("generator")
    recorded_inputs = receipt.get("input_digest")
    recorded_outputs = receipt.get("generated_outputs")
    if not isinstance(recorded_gen, dict) or not recorded_inputs or recorded_outputs is None:
        raise RuntimeError(
            "L4 receipt stale: the receipt records no governing inputs or generator "
            "identity, so a regenerated tree cannot be shown equivalent to it" + remedy
        )
    try:
        live_gen = generator_identity(gov_root)
    except RuntimeError as exc:
        raise RuntimeError(f"L4 receipt stale: {exc}" + remedy) from exc
    if live_gen["digest"] != recorded_gen.get("digest"):
        changed_files = sorted(
            rel
            for rel in set(live_gen["files"]) | set(recorded_gen.get("files") or {})
            if live_gen["files"].get(rel) != (recorded_gen.get("files") or {}).get(rel)
        )
        detail = ", ".join(changed_files) or "declared output prefixes"
        raise RuntimeError(
            f"L4 receipt stale: generator identity changed since authorization ({detail})" + remedy
        )
    recorded_pe = receipt.get("pe_generator")
    live_pe = pe_generator_identity(root)
    if (live_pe or {}).get("digest") != (recorded_pe or {}).get("digest"):
        raise RuntimeError(
            "L4 receipt stale: Program Execution manifest generator changed since "
            "authorization" + remedy
        )
    inputs, outputs = partitioned_digest(root, _receipt_output_predicate(recorded_gen, live_pe))
    if inputs != recorded_inputs:
        raise RuntimeError(
            "L4 receipt stale: governing inputs changed since authorization — only a "
            "delta confined to generated outputs can be re-attested; any other change "
            "needs a fresh authorization" + remedy
        )
    changed = sorted(
        p for p in set(outputs) | set(recorded_outputs) if outputs.get(p) != recorded_outputs.get(p)
    )
    # A path under an output prefix is generated output only if the generator
    # produces those bytes. Regenerate and compare, or a hand edit inside a
    # prefix (.claude/settings.json among them) inherits the authorization.
    if changed:
        try:
            forged = regenerated_mismatches(
                root,
                changed,
                gov_root=gov_root,
                attested_head=pinned,
                attested_outputs=recorded_outputs,
                pe_generator=live_pe,
            )
        except RuntimeError as exc:
            raise RuntimeError(
                f"L4 receipt stale: cannot regenerate outputs to verify them: {exc}" + remedy
            ) from exc
        if forged:
            raise RuntimeError(
                "L4 receipt stale: not what the generator produces from the authorized "
                "inputs: " + ", ".join(forged) + remedy
            )
    lineage = list(receipt.get("lineage") or [])
    lineage.append(
        {
            "receipt_id": receipt.get("receipt_id"),
            "receipt_sha256": _receipt_fingerprint(receipt),
            "authorization_kind": receipt.get("authorization_kind", "authorize_release"),
            "head_sha": pinned,
            "tree_digest": receipt.get("tree_digest"),
            "changed_generated_paths": changed,
            "generator_digest": live_gen["digest"],
            "verified_at": _utc_now(),
        }
    )
    rebound = {
        "schema": RECEIPT_SCHEMA,
        "phase": PHASE_RELEASE,
        "receipt_id": uuid.uuid4().hex,
        "authorization_kind": "generated_heal_rebind",
        "contract_id": receipt.get("contract_id"),
        "stacked_branch": branch,
        "stacked_base": receipt.get("stacked_base"),
        "tree_digest": live_digest,
        "head_sha": head,
        "input_digest": inputs,
        "generated_outputs": outputs,
        "generator": recorded_gen,
        "pe_generator": live_pe,
        # The human attestation this descends from; the rebind is not one.
        "authorized_at": receipt.get("authorized_at"),
        "rebound_at": _utc_now(),
        "lineage": lineage,
        "pr_template": resolve_pr_template(root),
        "doctrine": "l4_local_autonomy",
    }
    write_autonomy_json(root, RECEIPT_FILENAME, rebound)
    state = load_phase(root)
    if state:
        state["head_sha"] = head
        state["tree_digest"] = live_digest
        write_autonomy_json(root, STATE_FILENAME, state)
    return rebound


# ---------------------------------------------------------------------------
# Gate writer delta (#1069 follow-up L4-1069b, decision CL12)
# ---------------------------------------------------------------------------
#
# run_pr_gate.sh commits what its writers rewrote (pre-commit fixers, the
# locked ruff, and the generated/projection heals) after authorize-release.
# That commit used to be re-bound by extend-release, which checks only branch
# and ancestry, so any content in it inherited the authorization. A writer's
# delta is now re-bound only when it is reproduced: the attested bytes of each
# changed path are replayed through the declared writers, at the recorded
# versions, and the attested tree is reconstructed from the live one. The
# reconstruction must hash to the receipt's tree_digest exactly. Anything a
# declared writer did not produce, or a writer/generator version change, is
# "L4 receipt stale".

WRITER_IDENTITY_SCHEMA = "l9.l4_writer_identity/v1"
PRECOMMIT_CONFIG_REL = ".pre-commit-config.yaml"
#: Bump when the replay below changes behaviour: it is part of the identity a
#: receipt records, so a receipt made under one replay is never judged by another.
WRITER_REPLAY_VERSION = "1"
_PRECOMMIT_HOOKS_REPO = "https://github.com/pre-commit/pre-commit-hooks"
_RUFF_HOOKS_REPO = "https://github.com/astral-sh/ruff-pre-commit"
#: identify's `diff` tag, the only exclude_type the governance config uses.
_DIFF_EXTENSIONS = (".diff", ".patch")


def _load_precommit_config(gov_root: Path) -> tuple[bytes, dict[str, Any]]:
    path = gov_root / PRECOMMIT_CONFIG_REL
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise RuntimeError(f"writer identity unreadable: {path}: {exc}") from exc
    try:
        import yaml  # noqa: PLC0415 - optional for every other subcommand
    except ImportError as exc:
        raise RuntimeError("writer identity needs PyYAML to read the pre-commit config") from exc
    config = yaml.safe_load(raw.decode("utf-8"))
    if not isinstance(config, dict):
        raise RuntimeError(f"writer identity: {path} is not a mapping")
    return raw, config


def _hook_repo(config: dict[str, Any], url: str) -> dict[str, Any]:
    for repo in config.get("repos") or []:
        if isinstance(repo, dict) and repo.get("repo") == url:
            return repo
    return {}


def _hook(config: dict[str, Any], url: str, hook_id: str) -> dict[str, Any] | None:
    for hook in _hook_repo(config, url).get("hooks") or []:
        if isinstance(hook, dict) and hook.get("id") == hook_id:
            return hook
    return None


def _resolve_ruff(root: Path, gov_root: Path) -> Path | None:
    """The ruff run_pr_precommit.sh resolves for an unpinned workspace."""
    for candidate in (root / ".venv" / "bin" / "ruff", gov_root / ".venv" / "bin" / "ruff"):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
    return None


def _tool_version(binary: Path) -> str:
    proc = subprocess.run([str(binary), "--version"], capture_output=True, text=True, check=False)
    parts = proc.stdout.split()
    return parts[1] if proc.returncode == 0 and len(parts) >= 2 else ""


def writer_identity(root: Path, gov_root: Path | None = None) -> dict[str, Any]:
    """Identity and version of the gate's declared writers.

    The pre-commit config's bytes (which pin the fixer and ruff revisions and
    every exclude), the ruff binary's version, and this module's replay
    version. Raises RuntimeError when any part cannot be read.
    """
    groot = Path(gov_root or GOVERNANCE_ROOT)
    raw, config = _load_precommit_config(groot)
    ruff = _resolve_ruff(root, groot)
    ruff_version = _tool_version(ruff) if ruff else ""
    fields = {
        "precommit_config_sha256": hashlib.sha256(raw).hexdigest(),
        "precommit_hooks_rev": str(_hook_repo(config, _PRECOMMIT_HOOKS_REPO).get("rev") or ""),
        "ruff_rev": str(_hook_repo(config, _RUFF_HOOKS_REPO).get("rev") or ""),
        "ruff_version": ruff_version,
        "replay_version": WRITER_REPLAY_VERSION,
    }
    acc = hashlib.sha256()
    for key in sorted(fields):
        acc.update(f"{key}\0{fields[key]}\n".encode())
    return {"schema": WRITER_IDENTITY_SCHEMA, **fields, "digest": acc.hexdigest()}


def writer_binding(root: Path, gov_root: Path | None = None) -> dict[str, Any]:
    try:
        return {"writers": writer_identity(root, gov_root)}
    except RuntimeError as exc:
        return {"writers": None, "writers_unavailable": str(exc)}


def _eof_fix(data: bytes) -> bytes:
    """pre-commit-hooks end-of-file-fixer, on bytes."""
    if not data:
        return data
    if data[-1:] not in (b"\n", b"\r"):
        return data + b"\n"
    body = data.rstrip(b"\r\n")
    if not body:
        return b""
    remaining = data[len(body) :]
    for sequence in (b"\n", b"\r\n", b"\r"):
        if remaining == sequence:
            return data
        if remaining.startswith(sequence):
            return body + sequence
    return data


def _trailing_ws_fix(data: bytes, *, is_markdown: bool) -> bytes:
    """pre-commit-hooks trailing-whitespace (_process_line), on bytes."""
    out: list[bytes] = []
    # Binary readlines() splits on b"\n" only; a lone b"\r" is not a line end.
    parts = data.split(b"\n")
    lines = [part + b"\n" for part in parts[:-1]] + ([parts[-1]] if parts[-1] else [])
    for line in lines:
        if line[-2:] == b"\r\n":
            eol, body = b"\r\n", line[:-2]
        elif line[-1:] == b"\n":
            eol, body = b"\n", line[:-1]
        else:
            eol, body = b"", line
        if is_markdown and not body.isspace() and body.endswith(b"  "):
            out.append(body[:-2].rstrip() + b"  " + eol)
        else:
            out.append(body.rstrip() + eol)
    return b"".join(out)


def _markdown_exts(hook: dict[str, Any]) -> set[str]:
    for arg in hook.get("args") or []:
        if isinstance(arg, str) and arg.startswith("--markdown-linebreak-ext="):
            raw = arg.split("=", 1)[1]
            return {"." + ext.strip().lower().lstrip(".") for ext in raw.split(",") if ext}
    return set()


def _hook_applies(hook: dict[str, Any], rel: str) -> bool:
    if hook.get("files") and not re.search(str(hook["files"]), rel):
        return False
    if hook.get("exclude") and re.search(str(hook["exclude"]), rel):
        return False
    if "diff" in (hook.get("exclude_types") or []) and rel.lower().endswith(_DIFF_EXTENSIONS):
        return False
    return True


def _ruff_stdin(ruff: Path, root: Path, rel: str, data: bytes, *args: str) -> bytes:
    proc = subprocess.run(
        [str(ruff), *args, "--force-exclude", "--stdin-filename", rel, "-"],
        input=data,
        capture_output=True,
        cwd=str(root),
        check=False,
    )
    # `check --fix` exits 1 when violations remain; it still prints the fixed source.
    if proc.returncode not in (0, 1):
        raise RuntimeError(proc.stderr.decode("utf-8", "replace").strip()[-300:])
    return proc.stdout


def replay_writers(root: Path, rel: str, data: bytes, *, gov_root: Path | None = None) -> bytes:
    """Replay the gate's writer chain on ``data`` as it would run on ``rel``.

    Config order, as run_pr_precommit.sh runs it: end-of-file-fixer,
    trailing-whitespace, the ruff hooks, then the locked ruff writer. A ruff
    whose version is not the config's pinned revision cannot reproduce the
    gate, so the replay refuses rather than guess.
    """
    groot = Path(gov_root or GOVERNANCE_ROOT)
    _raw, config = _load_precommit_config(groot)
    if config.get("exclude") and re.search(str(config["exclude"]), rel):
        return data
    out = data
    if b"\0" not in data[:8192]:
        eof = _hook(config, _PRECOMMIT_HOOKS_REPO, "end-of-file-fixer")
        if eof is not None and _hook_applies(eof, rel):
            out = _eof_fix(out)
        tws = _hook(config, _PRECOMMIT_HOOKS_REPO, "trailing-whitespace")
        if tws is not None and _hook_applies(tws, rel):
            ext = os.path.splitext(rel.lower())[1]
            out = _trailing_ws_fix(out, is_markdown=ext in _markdown_exts(tws))
    if rel.endswith((".py", ".pyi")):
        ruff = _resolve_ruff(root, groot)
        rev = str(_hook_repo(config, _RUFF_HOOKS_REPO).get("rev") or "").lstrip("v")
        if ruff is None or not rev or _tool_version(ruff) != rev:
            raise RuntimeError(f"no ruff {rev or '<unpinned>'} to replay the gate's formatter")
        for _pass in ("pre-commit", "locked"):
            out = _ruff_stdin(ruff, root, rel, out, "check", "--fix")
            out = _ruff_stdin(ruff, root, rel, out, "format")
    return out


def _git_bytes(root: Path, *args: str) -> bytes | None:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)
    return proc.stdout if proc.returncode == 0 else None


def _ls_tree_mode(root: Path, rev: str, rel: str) -> str:
    out = _git_bytes(root, "ls-tree", "-z", rev, "--", rel)
    if not out:
        return ""
    return out.split(b" ", 1)[0].decode("ascii", "replace")


def _rebind_preconditions(
    root: Path, from_head: str, verb: str
) -> tuple[dict[str, Any], str, str, str]:
    """Receipt, branch, attested head and live head, or a refusal."""
    receipt = load_receipt(root)
    if not receipt or receipt.get("phase") != PHASE_RELEASE:
        raise RuntimeError(f"{verb} requires an existing release_authorized receipt")
    conflict = _state_workspace_conflict(root, receipt, "receipt") or (
        _pe_identity_format_conflict(receipt)
    )
    if conflict:
        raise RuntimeError(conflict)
    branch = current_branch(root)
    if receipt.get("stacked_branch") != branch:
        raise RuntimeError(
            f"{verb}: receipt is for branch {receipt.get('stacked_branch')!r}, "
            f"current is {branch!r}"
        )
    pinned = str(receipt.get("head_sha") or "").strip()
    if not pinned or pinned != from_head.strip():
        raise RuntimeError(
            f"L4 receipt stale: receipt authorizes {pinned[:12] or '<none>'}, not the "
            f"claimed prior head {from_head[:12]}" + _REAUTHORIZE
        )
    head = current_head(root)
    if not head:
        raise RuntimeError(f"{verb}: HEAD is unreadable")
    if head != pinned:
        ancestor = subprocess.run(
            ["git", "-C", str(root), "merge-base", "--is-ancestor", pinned, head],
            capture_output=True,
            text=True,
            check=False,
        )
        if ancestor.returncode != 0:
            raise RuntimeError(
                f"L4 receipt stale: attested {pinned[:12]} is not an ancestor of HEAD "
                f"{head[:12]} — history was rewritten" + _REAUTHORIZE
            )
    return receipt, branch, pinned, head


_REAUTHORIZE = "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"


def _write_rebound(
    root: Path,
    receipt: dict[str, Any],
    *,
    kind: str,
    branch: str,
    head: str,
    live_digest: str,
    link: dict[str, Any],
    fields: dict[str, Any],
) -> dict[str, Any]:
    """A NEW receipt for ``head`` whose lineage names ``receipt``; never an edit of it."""
    lineage = list(receipt.get("lineage") or [])
    lineage.append(
        {
            "receipt_id": receipt.get("receipt_id"),
            "receipt_sha256": _receipt_fingerprint(receipt),
            "authorization_kind": receipt.get("authorization_kind", "authorize_release"),
            "head_sha": receipt.get("head_sha"),
            "tree_digest": receipt.get("tree_digest"),
            **link,
            "verified_at": _utc_now(),
        }
    )
    rebound = {
        "schema": RECEIPT_SCHEMA,
        "phase": PHASE_RELEASE,
        "receipt_id": uuid.uuid4().hex,
        "authorization_kind": kind,
        "contract_id": receipt.get("contract_id"),
        "stacked_branch": branch,
        "stacked_base": receipt.get("stacked_base"),
        "tree_digest": live_digest,
        "head_sha": head,
        **fields,
        # The human attestation this descends from; a rebind is not one.
        "authorized_at": receipt.get("authorized_at"),
        "rebound_at": _utc_now(),
        "lineage": lineage,
        "pr_template": resolve_pr_template(root),
        "doctrine": "l4_local_autonomy",
    }
    write_autonomy_json(root, RECEIPT_FILENAME, rebound)
    state = load_phase(root)
    if state:
        state["head_sha"] = head
        state["tree_digest"] = live_digest
        write_autonomy_json(root, STATE_FILENAME, state)
    return rebound


def rebind_writers(root: Path, *, from_head: str, gov_root: Path | None = None) -> dict[str, Any]:
    """New receipt across the gate's own writer commit, only when reproduced.

    Reconstructs the attested tree from the live one: each generated output
    takes the record the receipt captured, and each other path the gate's
    commit changed takes its attested bytes, which must replay through the
    declared writers to exactly the live bytes. Every other path is taken as
    it is. The reconstruction must hash to the receipt's ``tree_digest``, and
    the writer and generator identities must be unchanged. Otherwise
    "L4 receipt stale".
    """
    groot = Path(gov_root or GOVERNANCE_ROOT)
    receipt, branch, pinned, head = _rebind_preconditions(root, from_head, "rebind-writers")
    live_digest = tree_digest(root)
    if head == pinned and live_digest == receipt.get("tree_digest"):
        return receipt
    recorded_writers = receipt.get("writers")
    recorded_gen = receipt.get("generator")
    recorded_outputs = receipt.get("generated_outputs")
    if (
        not isinstance(recorded_writers, dict)
        or not isinstance(recorded_gen, dict)
        or recorded_outputs is None
    ):
        raise RuntimeError(
            "L4 receipt stale: the receipt records no writer or generator identity, so "
            "the gate's rewrite cannot be reproduced against it" + _REAUTHORIZE
        )
    try:
        live_writers = writer_identity(root, groot)
        live_gen = generator_identity(groot)
    except RuntimeError as exc:
        raise RuntimeError(f"L4 receipt stale: {exc}" + _REAUTHORIZE) from exc
    if live_writers["digest"] != recorded_writers.get("digest"):
        moved = sorted(
            k
            for k in live_writers
            if k not in {"digest", "schema"} and live_writers[k] != recorded_writers.get(k)
        )
        raise RuntimeError(
            "L4 receipt stale: writer identity changed since authorization ("
            + (", ".join(moved) or "digest")
            + ")"
            + _REAUTHORIZE
        )
    if live_gen["digest"] != recorded_gen.get("digest"):
        raise RuntimeError(
            "L4 receipt stale: generator identity changed since authorization" + _REAUTHORIZE
        )
    recorded_pe = receipt.get("pe_generator")
    live_pe = pe_generator_identity(root)
    if (live_pe or {}).get("digest") != (recorded_pe or {}).get("digest"):
        raise RuntimeError(
            "L4 receipt stale: Program Execution manifest generator changed since "
            "authorization" + _REAUTHORIZE
        )
    is_output = _receipt_output_predicate(recorded_gen, live_pe)
    diff = _git_bytes(root, "diff", "--name-only", "-z", "--no-renames", pinned, head)
    if diff is None:
        raise RuntimeError("rebind-writers: git could not diff the gate commit")
    committed = sorted({p.decode("utf-8") for p in diff.split(b"\0") if p})
    live = {rec[0]: rec for rec in tree_records(root)}
    reconstructed = {rel: rec for rel, rec in live.items() if not is_output(rel)}
    for rel, value in recorded_outputs.items():
        membership, mode, blob = str(value).split(":", 2)
        reconstructed[rel] = (rel, membership, mode, blob)
    replayed: list[str] = []
    for rel in committed:
        if is_output(rel):
            continue
        record = live.get(rel)
        attested = _git_bytes(root, "show", f"{pinned}:{rel}")
        if record is None or attested is None:
            raise RuntimeError(
                f"L4 receipt stale: {rel} was added or deleted after authorization; a "
                "writer rewrites files, it does not create or remove them" + _REAUTHORIZE
            )
        mode = record[2]
        if mode not in {"100644", "100755"} or _ls_tree_mode(root, pinned, rel) != mode:
            raise RuntimeError(
                f"L4 receipt stale: {rel} changed type or mode after authorization" + _REAUTHORIZE
            )
        try:
            expected = replay_writers(root, rel, attested, gov_root=groot)
        except RuntimeError as exc:
            raise RuntimeError(
                f"L4 receipt stale: cannot reproduce the writers on {rel}: {exc}" + _REAUTHORIZE
            ) from exc
        if hashlib.sha256(expected).hexdigest() != record[3]:
            raise RuntimeError(
                f"L4 receipt stale: {rel} is not what the declared writers produce from "
                "the authorized bytes — a non-writer change needs a fresh authorization"
                + _REAUTHORIZE
            )
        reconstructed[rel] = (rel, record[1], mode, hashlib.sha256(attested).hexdigest())
        replayed.append(rel)
    if digest_records(reconstructed.values()) != receipt.get("tree_digest"):
        raise RuntimeError(
            "L4 receipt stale: the tree differs from the authorized one outside what the "
            "declared writers and generators produce" + _REAUTHORIZE
        )
    inputs, outputs = partitioned_digest(root, is_output)
    changed_outputs = sorted(
        p for p in set(outputs) | set(recorded_outputs) if outputs.get(p) != recorded_outputs.get(p)
    )
    # The live inputs are the authorized ones after the reproduced writers, so
    # the generator over the live tree must produce each changed output exactly.
    if changed_outputs:
        try:
            forged = regenerated_mismatches(
                root,
                changed_outputs,
                gov_root=groot,
                attested_head=pinned,
                attested_outputs=recorded_outputs,
                pe_generator=live_pe,
            )
        except RuntimeError as exc:
            raise RuntimeError(
                f"L4 receipt stale: cannot regenerate outputs to verify them: {exc}" + _REAUTHORIZE
            ) from exc
        if forged:
            raise RuntimeError(
                "L4 receipt stale: not what the generator produces from the authorized "
                "inputs: " + ", ".join(forged) + _REAUTHORIZE
            )
    return _write_rebound(
        root,
        receipt,
        kind="gate_writer_rebind",
        branch=branch,
        head=head,
        live_digest=live_digest,
        link={
            "replayed_writer_paths": replayed,
            "changed_generated_paths": changed_outputs,
            "writer_digest": live_writers["digest"],
            "generator_digest": live_gen["digest"],
        },
        fields={
            "input_digest": inputs,
            "generated_outputs": outputs,
            "generator": recorded_gen,
            "pe_generator": live_pe,
            "writers": recorded_writers,
        },
    )


def authorize_release(
    root: Path, *, generated_heal: bool = True, gov_root: Path | None = None
) -> dict[str, Any]:
    state = load_phase(root)
    if state is None:
        raise RuntimeError(
            "no L4 phase — run each line below as its own call, in order:"
            "\n  Run: python3 ops/autonomy/l4_local.py begin"
            "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
        )
    branch = current_branch(root)
    if branch != state.get("stacked_branch"):
        # Name the remedy (#957): a phase is bound to one branch, so work that
        # moved to another branch starts its own phase there.
        raise RuntimeError(
            f"branch drift: phase started on {state.get('stacked_branch')!r}, "
            f"now on {branch!r}. If {branch!r} is the branch to publish, start its "
            "phase here — run each line below as its own call, in order:"
            "\n  Run: python3 ops/autonomy/l4_local.py begin"
            "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
            "\n  Otherwise publish from the worktree that holds "
            f"{state.get('stacked_branch')!r}."
        )
    # Heal before the subject is frozen (#1069): the tree attested below then
    # already carries the generator's output.
    if generated_heal:
        heal = heal_generated_before_freeze(
            root, base=str(state.get("stacked_base") or ""), gov_root=gov_root
        )
    else:
        heal = {"status": "disabled", "reason": "--no-generated-heal"}
    head = current_head(root)
    digest = tree_digest(root)
    binding = {**generated_binding(root, gov_root), **writer_binding(root, gov_root)}
    state["phase"] = PHASE_RELEASE
    state["authorized_at"] = _utc_now()
    state["head_sha"] = head
    state["tree_digest"] = digest
    write_autonomy_json(root, STATE_FILENAME, state)
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "phase": PHASE_RELEASE,
        "receipt_id": uuid.uuid4().hex,
        "authorization_kind": "authorize_release",
        "contract_id": state.get("contract_id"),
        "stacked_branch": branch,
        "stacked_base": state.get("stacked_base"),
        "tree_digest": digest,
        "head_sha": head,
        "authorized_at": state["authorized_at"],
        "generated_heal": heal,
        **binding,
        "pr_template": resolve_pr_template(root),
        "doctrine": "l4_local_autonomy",
    }
    write_autonomy_json(root, RECEIPT_FILENAME, receipt)
    ensure_pr_state_dir(root)
    return receipt


def pr_open_for_branch(root: Path, branch: str | None = None) -> bool:
    """True when GitHub reports an open PR for ``branch`` (remediation path).

    Undeterminable (no gh, no network, no GitHub remote) is False: a push the
    probe cannot show to be remediation is treated as a first publication.
    """
    try:
        from open_pr_probe import open_pr_for_branch
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.open_pr_probe import open_pr_for_branch
    return open_pr_for_branch(root, branch or current_branch(root)) is True


def extend_release(root: Path, *, from_head: str, reason: str) -> dict[str, Any]:
    """Re-bind a valid release receipt to HEAD after a governed recovery merge.

    The only caller is the publish path's push recovery
    (``ops/scripts/open_pr_after_gate.sh``): a rejected push is recovered by
    merging the refreshed base (and healing generated artifacts), which moves
    HEAD past the sha the operator attested. Retrying the push on that HEAD
    without re-attestation was audit finding R3. This operation is the
    attestation step: it refuses unless

    * this workspace holds a ``release_authorized`` receipt for the current
      branch whose ``head_sha`` is exactly ``from_head`` (the tree that was
      attested), and
    * ``from_head`` is an ancestor of the current HEAD (the recovery only
      added commits on top; nothing was rewritten).

    It never runs the gate itself — the caller re-runs ``run_pr_gate.sh`` on
    the recovered tree first — and it records the chain (``extended_from``,
    ``extension_reason``) so the receipt says what happened.
    """
    receipt = load_receipt(root)
    if not receipt or receipt.get("phase") != PHASE_RELEASE:
        raise RuntimeError("extend-release requires an existing release_authorized receipt")
    conflict = _state_workspace_conflict(root, receipt, "receipt") or (
        _pe_identity_format_conflict(receipt)
    )
    if conflict:
        raise RuntimeError(conflict)
    branch = current_branch(root)
    if receipt.get("stacked_branch") != branch:
        raise RuntimeError(
            f"extend-release: receipt is for branch {receipt.get('stacked_branch')!r}, "
            f"current is {branch!r}"
        )
    pinned = str(receipt.get("head_sha") or "").strip()
    if not pinned or pinned != from_head.strip():
        raise RuntimeError(
            f"extend-release: receipt authorizes {pinned[:12] or '<none>'}, "
            f"not the claimed prior head {from_head[:12]}"
        )
    head = current_head(root)
    if not head:
        raise RuntimeError("extend-release: HEAD is unreadable")
    if head == pinned:
        return receipt
    ancestor = subprocess.run(
        ["git", "-C", str(root), "merge-base", "--is-ancestor", pinned, head],
        capture_output=True,
        text=True,
        check=False,
    )
    if ancestor.returncode != 0:
        raise RuntimeError(
            f"extend-release: attested {pinned[:12]} is not an ancestor of HEAD {head[:12]} — "
            "history was rewritten; re-run authorize-release:"
            "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
        )
    extended = dict(receipt)
    extended["schema"] = RECEIPT_SCHEMA
    extended["head_sha"] = head
    # The recovery merge changed content, so the old digest is genuinely spent.
    # Re-binding here is the attestation step: the caller has already re-run the
    # gate on the merged tree, and the ancestry check above proved nothing was
    # rewritten. Without this the extended receipt would carry the pre-merge
    # digest and _allow_from_receipt would correctly refuse the retry.
    extended["tree_digest"] = tree_digest(root)
    # The split a later rebind-generated compares must describe this tree, not
    # the pre-merge one the copied receipt carried.
    extended.update(generated_binding(root))
    extended.update(writer_binding(root))
    extended["extended_from"] = pinned
    extended["extension_reason"] = reason.strip() or "push-recovery"
    extended["extended_at"] = _utc_now()
    write_autonomy_json(root, RECEIPT_FILENAME, extended)
    state = load_phase(root)
    if state:
        state["head_sha"] = head
        state["tree_digest"] = extended["tree_digest"]
        write_autonomy_json(root, STATE_FILENAME, state)
    return extended


def _allow_from_receipt(
    root: Path, receipt: dict[str, Any], state: dict[str, Any] | None, branch: str
) -> tuple[bool, str] | None:
    """Decide from the release receipt. The receipt binds branch AND content.

    A release is authorized for the exact tree the operator attested, so the
    binding *is* the authorization, not a detail of it. The phase file used to
    short-circuit this comparison — ``phase == release_authorized`` on the
    same branch answered "allowed" before anything was re-derived — so every
    commit made after ``authorize-release`` inherited an attestation nobody
    gave it (audit R2). The phase file now decides nothing on its own.

    ``tree_digest`` is the binding as of v2, re-derived here on every read.
    ``head_sha`` remains the fallback for a v1 receipt written before the
    upgrade: it is a weaker proxy, not a falsehood, so it is honored rather
    than rejected by name.
    """
    del state  # the phase file never authorizes remote work by itself
    if receipt.get("phase") != PHASE_RELEASE:
        return None
    if receipt.get("stacked_branch") and receipt["stacked_branch"] != branch:
        return False, (
            f"L4 receipt is for branch {receipt['stacked_branch']!r}, "
            f"current is {branch!r} — begin a new L4 phase for this branch; run each "
            "line below as its own call, in order:"
            "\n  Run: python3 ops/autonomy/l4_local.py begin"
            "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
        )
    conflict = _pe_identity_format_conflict(receipt)
    if conflict:
        return False, conflict
    bound = str(receipt.get("tree_digest") or "").strip()
    if bound:
        try:
            live = tree_digest(root)
        except RuntimeError as exc:
            return False, f"L4 receipt binds a tree digest this workspace cannot re-derive: {exc}"
        if live == bound:
            return True, "L4 release_authorized (receipt matches worktree content)"
        # An open PR is not authorization for a changed tree: a repair spends
        # the receipt (CANONICAL_LAW PUBLISH_ASSURANCE_DECOUPLING_V1 item 4).
        return False, (
            f"L4 receipt stale: authorized tree {bound[:12]}, this worktree is "
            f"{live[:12]}. Re-run authorize-release (or extend-release after a "
            "governed push-recovery merge)."
            "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
        )
    pinned = str(receipt.get("head_sha") or "").strip()
    head = current_head(root)
    if pinned and head and pinned == head:
        return True, "L4 release_authorized (v1 receipt matches HEAD)"
    if not pinned:
        return False, (
            "L4 receipt binds neither a tree digest nor a head_sha, so it cannot be shown "
            "to authorize this tree — re-run authorize-release:"
            "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
        )
    return False, (
        f"L4 receipt stale: authorized {pinned[:12]}, HEAD is {head[:12] or 'unreadable'}. "
        "Re-run authorize-release (or extend-release after a governed push-recovery merge)."
        "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
    )


def _allow_from_phase(state: dict[str, Any] | None) -> tuple[bool, str]:
    if state is None:
        return False, (
            "L4 local autonomy: mid-execution remote denied. "
            "Commit locally on a stacked branch, finish the program/contract, "
            "then run each line below as its own call, in order:"
            "\n  Run: python3 ops/autonomy/l4_local.py begin"
            "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
        )
    phase = state.get("phase")
    if phase == PHASE_RELEASE:
        # authorize-release always writes the sha-bound receipt beside this
        # phase file; reaching here means the receipt is absent or unreadable.
        # The phase word alone is not an attestation of any particular tree.
        return False, (
            "L4 phase says release_authorized but no release receipt binds a HEAD sha — "
            "re-run authorize-release:"
            "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
        )
    return False, (
        f"L4 phase={phase}: no mid-execution push/PR. Finish locally, then "
        "authorize-release before publication:"
        "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
    )


def _state_workspace_conflict(root: Path, doc: dict[str, Any] | None, kind: str) -> str | None:
    """Reason to refuse `doc`, or None when it belongs to this workspace.

    Fails closed on an UNSTAMPED file as well as a foreign one. An unstamped
    file predates workspace stamping, and at that time state was shared
    machine-wide — so it is precisely the file that cannot be shown to belong
    here. Re-authorizing is cheap; honouring another workspace's release is not.
    """
    if not doc:
        return None
    ours = workspace_identity(root)
    stamped = str(doc.get("workspace") or "").strip()
    if stamped == ours:
        return None
    if not stamped:
        return (
            f"L4 {kind} carries no workspace stamp — it predates workspace-scoped "
            "state, when one directory was shared by every repository on the "
            "machine. Re-run begin, then authorize-release, each as its own call:"
            "\n  Run: python3 ops/autonomy/l4_local.py begin"
            "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
        )
    return (
        f"L4 {kind} belongs to workspace {stamped!r}, current is {ours!r} — a "
        "release authorized in another checkout does not authorize this one. "
        "Re-run begin, then authorize-release, here, each as its own call:"
        "\n  Run: python3 ops/autonomy/l4_local.py begin"
        "\n  Run: python3 ops/autonomy/l4_local.py authorize-release"
    )


def _record_breakglass(root: Path, variable: str, reason: str) -> None:
    """Leave a trail when an environment variable, not a receipt, allowed remote.

    The two switches are human/ops breakglass (CANONICAL_LAW §6.2.8). They
    used to return True before any receipt was read and record nothing, so
    the one push that bypassed every checker was the one with no evidence at
    all. This changes nothing about who may set them or what they allow; it
    only writes down that they were used, against which head and tree, so the
    PR body can say so. Best-effort: a trail that cannot be written must not
    turn an authorized push into a denied one.
    """
    # nosemgrep: l9.baseline.python.broad-except -- breakglass trail is best-effort
    try:
        head = current_head(root)
    except Exception:  # noqa: BLE001 — trail is best-effort
        head = ""
    # nosemgrep: l9.baseline.python.broad-except -- breakglass trail is best-effort
    try:
        digest = tree_digest(root)
    except Exception:  # noqa: BLE001
        digest = ""
    # nosemgrep: l9.baseline.python.broad-except -- breakglass trail is best-effort
    try:
        branch = current_branch(root)
    except Exception:  # noqa: BLE001
        branch = ""
    # nosemgrep: l9.baseline.python.broad-except -- breakglass trail is best-effort
    try:
        write_autonomy_json(
            root,
            BREAKGLASS_FILENAME,
            {
                "schema": BREAKGLASS_SCHEMA,
                "variable": variable,
                "reason": reason,
                "branch": branch,
                "head": head,
                "tree_digest": digest,
                "used_at": _utc_now(),
            },
        )
    except Exception:  # noqa: BLE001 — trail is best-effort; never deny an authorized push
        pass


def release_allows_remote(root: Path, *, record: bool = False) -> tuple[bool, str]:
    """Return (allowed, reason) for git push / gh pr create.

    ``record=True`` writes the breakglass trail. Status probes must pass
    ``record=False`` (the default) so a read-only check cannot claim a publish.
    """
    l4_switch = os.environ.get("L9_L4_LOCAL_AUTONOMY", "1").strip()
    if l4_switch in {"0", "false", "False", "no"}:
        if record:
            _record_breakglass(root, "L9_L4_LOCAL_AUTONOMY", l4_switch)
        return True, "L9_L4_LOCAL_AUTONOMY disabled"
    push_auth = os.environ.get("L9_LOCAL_PUSH_AUTHORIZED", "").strip()
    if push_auth:
        if record:
            _record_breakglass(root, "L9_LOCAL_PUSH_AUTHORIZED", push_auth)
        return True, "L9_LOCAL_PUSH_AUTHORIZED breakglass"

    receipt = load_receipt(root)
    state = load_phase(root)
    # Identity before contents. Branch name and HEAD sha are not identity: every
    # repository in a fleet may carry the same branch name, and that is what let
    # one repo's receipt authorize a push in another.
    for doc, kind in ((receipt, "receipt"), (state, "phase")):
        conflict = _state_workspace_conflict(root, doc, kind)
        if conflict:
            return False, conflict

    branch = current_branch(root)
    if receipt:
        decided = _allow_from_receipt(root, receipt, state, branch)
        if decided is not None:
            return decided
    return _allow_from_phase(state)


def status_dict(root: Path) -> dict[str, Any]:
    allowed, reason = release_allows_remote(root)
    receipt = load_receipt(root)
    head = current_head(root)
    # Staleness is reported against whatever the receipt actually binds, so
    # `make l4-status` cannot say "stale" about a v2 receipt that a no-op
    # commit moved past — the case the content binding exists to stop.
    bound = str((receipt or {}).get("tree_digest") or "")
    if bound:
        try:
            stale = tree_digest(root) != bound
        except RuntimeError:
            stale = True
    else:
        pinned = str((receipt or {}).get("head_sha") or "")
        stale = bool(pinned and head and pinned != head)
    return {
        "workspace": str(root),
        "branch": current_branch(root),
        "head": head,
        "tree_digest": bound or None,
        "phase": (load_phase(root) or {}).get("phase"),
        "receipt": receipt,
        "state": load_phase(root),
        "remote_allowed": allowed,
        "reason": reason,
        "stale": stale,
        "pr_template": resolve_pr_template(root),
    }


def cmd_begin(args: argparse.Namespace) -> int:
    state = begin(
        workspace_root(args.workspace),
        contract_id=args.contract_id,
        stacked_base=args.base,
    )
    print(json.dumps(state, indent=2))
    return 0


def cmd_authorize(args: argparse.Namespace) -> int:
    receipt = authorize_release(
        workspace_root(args.workspace), generated_heal=not args.no_generated_heal
    )
    print(json.dumps(receipt, indent=2))
    return 0


def cmd_extend(args: argparse.Namespace) -> int:
    receipt = extend_release(
        workspace_root(args.workspace), from_head=args.from_head, reason=args.reason
    )
    print(json.dumps(receipt, indent=2))
    return 0


def cmd_rebind_generated(args: argparse.Namespace) -> int:
    receipt = rebind_generated(
        workspace_root(args.workspace),
        from_head=args.from_head,
        gov_root=Path(args.generator_root) if args.generator_root else None,
    )
    print(json.dumps(receipt, indent=2))
    return 0


def cmd_rebind_writers(args: argparse.Namespace) -> int:
    receipt = rebind_writers(
        workspace_root(args.workspace),
        from_head=args.from_head,
        gov_root=Path(args.generator_root) if args.generator_root else None,
    )
    print(json.dumps(receipt, indent=2))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    print(json.dumps(status_dict(workspace_root(args.workspace)), indent=2))
    return 0


def cmd_check_remote(args: argparse.Namespace) -> int:
    allowed, reason = release_allows_remote(workspace_root(args.workspace), record=True)
    print(json.dumps({"allowed": allowed, "reason": reason}, indent=2))
    return 0 if allowed else 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="L4 local autonomy phase / release receipt CLI")
    p.add_argument("--workspace", default=None, help="Workspace root (default: cwd / WS)")
    sub = p.add_subparsers(dest="command", required=True)

    b = sub.add_parser("begin", help="Start L4 local execution on current stacked branch")
    b.add_argument("--contract-id", default=None)
    b.add_argument("--base", default=None, help="Stacked base ref (default PR_BASE/origin/main)")
    b.set_defaults(func=cmd_begin)

    a = sub.add_parser("authorize-release", help="Authorize push/PR for the current finished tree")
    a.add_argument(
        "--no-generated-heal",
        action="store_true",
        help="Do not run the generated heal before freezing the release subject",
    )
    a.set_defaults(func=cmd_authorize)

    e = sub.add_parser(
        "extend-release",
        help="Re-bind the release receipt to HEAD after a governed push-recovery merge",
    )
    e.add_argument("--from-head", required=True, help="The sha the receipt currently attests")
    e.add_argument("--reason", default="push-recovery", help="Why HEAD moved (recorded)")
    e.set_defaults(func=cmd_extend)

    r = sub.add_parser(
        "rebind-generated",
        help="New receipt across a generated-only regeneration, linked to the original",
    )
    r.add_argument("--from-head", required=True, help="The sha the receipt currently attests")
    r.add_argument(
        "--generator-root",
        default=None,
        help="Governance checkout whose generator ran (default: this checkout)",
    )
    r.set_defaults(func=cmd_rebind_generated)

    w = sub.add_parser(
        "rebind-writers",
        help="New receipt across the gate's writer commit, only when the writers reproduce it",
    )
    w.add_argument("--from-head", required=True, help="The sha the receipt currently attests")
    w.add_argument(
        "--generator-root",
        default=None,
        help="Governance checkout whose writers and generator ran (default: this checkout)",
    )
    w.set_defaults(func=cmd_rebind_writers)

    s = sub.add_parser("status", help="Show L4 phase + remote eligibility")
    s.set_defaults(func=cmd_status)

    c = sub.add_parser("check-remote", help="Exit 0 if push/PR allowed, else 2")
    c.set_defaults(func=cmd_check_remote)
    return p


_SUBCOMMANDS = frozenset(
    {
        "begin",
        "authorize-release",
        "extend-release",
        "rebind-generated",
        "rebind-writers",
        "status",
        "check-remote",
    }
)


def _hoist_workspace_flag(argv: list[str]) -> list[str]:
    """Let `--workspace` follow the subcommand.

    The flag stays a top-level option and still names the checkout path.
    Callers that already place it first are unchanged. Argparse only sees
    parent options before the subcommand, so a trailing flag is moved there.
    """
    try:
        sub_at = next(i for i, tok in enumerate(argv) if tok in _SUBCOMMANDS)
    except StopIteration:
        return list(argv)
    before = argv[:sub_at]
    if any(tok == "--workspace" or tok.startswith("--workspace=") for tok in before):
        return list(argv)
    hoisted: list[str] = []
    kept: list[str] = []
    rest = argv[sub_at + 1 :]
    index = 0
    while index < len(rest):
        tok = rest[index]
        if tok == "--workspace":
            hoisted.append(tok)
            if index + 1 < len(rest):
                hoisted.append(rest[index + 1])
                index += 2
            else:
                index += 1
            continue
        if tok.startswith("--workspace="):
            hoisted.append(tok)
            index += 1
            continue
        kept.append(tok)
        index += 1
    if not hoisted:
        return list(argv)
    return [*before, *hoisted, argv[sub_at], *kept]


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    raw = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(_hoist_workspace_flag(raw))
    try:
        return int(args.func(args))
    except Exception as exc:  # noqa: BLE001 — CLI surface
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
