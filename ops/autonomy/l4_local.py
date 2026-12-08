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
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    # One import for the type checker: both runtime branches below bind the same
    # function from the same file, but a name bound by two import statements is a
    # redefinition to mypy (no-redef).
    from ops.autonomy.receipt_binding import tree_digest
else:
    try:
        from ops.autonomy.receipt_binding import tree_digest
    except ImportError:  # pragma: no cover - script invocation from ops/autonomy
        from receipt_binding import tree_digest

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


def authorize_release(root: Path) -> dict[str, Any]:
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
    head = current_head(root)
    digest = tree_digest(root)
    state["phase"] = PHASE_RELEASE
    state["authorized_at"] = _utc_now()
    state["head_sha"] = head
    state["tree_digest"] = digest
    write_autonomy_json(root, STATE_FILENAME, state)
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "phase": PHASE_RELEASE,
        "contract_id": state.get("contract_id"),
        "stacked_branch": branch,
        "stacked_base": state.get("stacked_base"),
        "tree_digest": digest,
        "head_sha": head,
        "authorized_at": state["authorized_at"],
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
    conflict = _state_workspace_conflict(root, receipt, "receipt")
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
    try:
        head = current_head(root)
    except Exception:  # noqa: BLE001 — trail is best-effort
        head = ""
    try:
        digest = tree_digest(root)
    except Exception:  # noqa: BLE001
        digest = ""
    try:
        branch = current_branch(root)
    except Exception:  # noqa: BLE001
        branch = ""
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
    receipt = authorize_release(workspace_root(args.workspace))
    print(json.dumps(receipt, indent=2))
    return 0


def cmd_extend(args: argparse.Namespace) -> int:
    receipt = extend_release(
        workspace_root(args.workspace), from_head=args.from_head, reason=args.reason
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
    a.set_defaults(func=cmd_authorize)

    e = sub.add_parser(
        "extend-release",
        help="Re-bind the release receipt to HEAD after a governed push-recovery merge",
    )
    e.add_argument("--from-head", required=True, help="The sha the receipt currently attests")
    e.add_argument("--reason", default="push-recovery", help="Why HEAD moved (recorded)")
    e.set_defaults(func=cmd_extend)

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
