#!/usr/bin/env python3
"""Pre-open PR overlap gate (PR_OVERLAP_GUARDRAIL_V1).

Runs inside open_pr_after_gate.sh — the sole sanctioned publish path — between
the L4 release check and `git push`. Detects whether the current branch
textually conflicts with any already-open PR in the same repo, BEFORE the push,
and blocks with routing instructions.

Collision detection is decided from Git state (invariant E5): the caller
refreshes the base ref, and this gate evaluates the task branch against the
*current* origin/main plus every open PR targeting it — not against the task's
original BASE_SHA. Same-file overlap alone is never a collision; the
`git merge-tree` probe distinguishes disjoint hunks from a real conflict.

Failure policy (invariant E6 — "unable to determine collision state = publication
denied"):
  * **autonomous publication fails CLOSED on missing telemetry.** gh absent, a
    gh api failure, an unresolvable repo identity or unreadable changed-file
    set all mean the collision state is unknown, and an unknown collision state
    is not publishable. Local isolated work stays valid: only the push is
    blocked;
  * fail-open on precision, fail-closed on the decision: a filename overlap
    whose textual probe is unavailable still blocks;
  * fail-closed on a detected non-generated textual conflict.

An interactive human run keeps the old fail-open behaviour, because a person can
see the WARN and judge it. Autonomy is detected from L9_AUTONOMY_ENABLED /
CI / a non-tty stdin, and is overridable both ways:

  PR_OVERLAP_TELEMETRY=closed   always deny on undeterminable state
  PR_OVERLAP_TELEMETRY=open     degrade to WARN (state a justification)

Modes via PR_OVERLAP env: block (default, exit 1) | warn (exit 0 + WARN) |
ignore (skip). PR_STACK=auto: instead of blocking on an unambiguous single open
PR chain, print `STACK_BASE=<head-branch>` and exit 0 — open_pr_after_gate.sh
then re-resolves the PR base to that head (never main). Automatic stacking is
therefore opt-in only: under ordinary main-bound execution the base stays main.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

try:
    from sync_generated_artifacts import GENERATED_PATH_PREFIXES
except Exception as exc:  # pragma: no cover — degraded interpreter without yaml
    print(
        f"WARN: cannot import GENERATED_PATH_PREFIXES ({exc}); "
        "generated paths are not exempted this run"
    )
    GENERATED_PATH_PREFIXES = ()


def autonomous_publication() -> bool:
    """True when no human is watching this publish decision.

    Under autonomy an undeterminable collision state must deny (E6); an
    interactive operator may instead read the WARN and decide.
    """
    if os.environ.get("L9_AUTONOMY_ENABLED", "").strip().lower() in {"1", "true", "yes"}:
        return True
    if os.environ.get("CI", "").strip().lower() in {"1", "true", "yes"}:
        return True
    try:
        return not sys.stdin.isatty()
    except (AttributeError, ValueError):
        return True


#: Telemetry denial exit code, distinct from 1 (a detected conflict).
#:
#: Both deny publication, and every caller must keep denying on either — but
#: they differ in what clears them. A conflict is in the tree: it stays until
#: the diff or the base changes, so the caller's STOP LOOPING receipt, keyed on
#: those digests, describes it exactly. Unreachable telemetry is not in the tree
#: at all. The digest never moves, so a receipt written for it outlives the
#: outage and pins the branch forever — refusing even the "re-run make pr" the
#: block message itself prescribes. Callers distinguish the two by this code.
TELEMETRY_DENIED_EXIT = 3


def telemetry_failure(what: str) -> int:
    """Handle an undeterminable collision state.

    Returns the process exit code: TELEMETRY_DENIED_EXIT (deny) under autonomous
    publication or an explicit PR_OVERLAP_TELEMETRY=closed, else 0 with a WARN.
    """
    policy = os.environ.get("PR_OVERLAP_TELEMETRY", "").strip().lower()
    if policy == "open":
        print(f"WARN: {what} — overlap gate skipped (PR_OVERLAP_TELEMETRY=open)")
        return 0
    if policy == "closed" or autonomous_publication():
        print(f"BLOCK: {what} — collision state undeterminable, so publication is denied (E6).")
        print("  Local work is unaffected: only the push is blocked.")
        print("  Restore telemetry (gh auth/network), then re-run make pr.")
        print("  A human may override with a stated justification: PR_OVERLAP_TELEMETRY=open")
        return TELEMETRY_DENIED_EXIT
    print(f"WARN: {what} — overlap gate skipped (interactive run, fail-open)")
    return 0


def _run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        # Missing binary (typically `gh` off PATH) is telemetry failure, not a crash.
        return subprocess.CompletedProcess(cmd, 127, "", "not found")


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return _run(["git", "-C", str(repo), *args])


#: Backoff between attempts on a transient GitHub failure (#1276): three
#: retries after the first attempt, 1s/2s/4s. Bounded so a real outage still
#: fails closed (E6) within seconds rather than hanging publication.
_GH_RETRY_BACKOFF_S: tuple[float, ...] = (1.0, 2.0, 4.0)
#: Injectable for tests; production sleeps for real.
_gh_retry_sleep: Callable[[float], None] = time.sleep

_TRANSIENT_HTTP = re.compile(r"\bHTTP 5\d\d\b")
_TRANSIENT_MARKERS = (
    "timeout",
    "timed out",
    "deadline exceeded",
    "connection reset",
    "reset by peer",
)


def _is_transient_gh_failure(result: subprocess.CompletedProcess[str]) -> bool:
    """True only for failures a retry can plausibly cure: 5xx, timeouts, resets.

    A 4xx (auth, permission, not found), a missing binary (rc 127), or any
    unrecognized failure is not transient and fails closed on the first try.
    """
    if result.returncode in (0, 127):
        return False
    text = f"{result.stderr or ''}\n{result.stdout or ''}"
    if re.search(r"\bHTTP 4\d\d\b", text):
        return False
    if _TRANSIENT_HTTP.search(text):
        return True
    lowered = text.lower()
    return any(marker in lowered for marker in _TRANSIENT_MARKERS)


def gh(*args: str) -> subprocess.CompletedProcess[str]:
    """Run ``gh`` with a bounded retry on transient failures only (#1276).

    The final result is returned unchanged, so a persistent failure is still a
    non-zero exit that callers treat as telemetry failure, exactly as before.
    """
    result = _run(["gh", *args])
    for delay in _GH_RETRY_BACKOFF_S:
        if not _is_transient_gh_failure(result):
            return result
        _gh_retry_sleep(delay)
        result = _run(["gh", *args])
    return result


def is_generated_prefix_path(rel: str) -> bool:
    """Mirror sync_generated_artifacts.is_generated_path minus the orphan-heal
    SKILL.md rule: overlap exemptions are the canonical generated prefixes only."""
    return any(
        rel.startswith(prefix) or rel == prefix.rstrip(".") for prefix in GENERATED_PATH_PREFIXES
    )


DECLARED_GENERATED_DRIVER = "l9-generated"
_ATTR_FAILURES_REPORTED: set[tuple[str, str]] = set()


def _resolve_base_commit(repo: Path, base: str) -> tuple[str | None, str]:
    result = git(repo, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    sha = result.stdout.strip()
    if result.returncode != 0 or not sha:
        return None, f"base ref {base!r} does not resolve to a commit"
    return sha, ""


def _objects_dir(repo: Path) -> tuple[str | None, str]:
    result = git(repo, "rev-parse", "--path-format=absolute", "--git-path", "objects")
    path = result.stdout.strip()
    if result.returncode != 0 or not path or not Path(path).is_dir():
        return None, "cannot locate the repository object store"
    return path, ""


def declared_generated_paths(repo: Path, base: str, paths: list[str] | set[str]) -> set[str]:
    """Paths the repository itself declares ``merge=l9-generated`` AT ``base``.

    A consumer repository that regenerates a file on every change declares it in
    its own ``.gitattributes`` with the same keep-ours driver Cursor-Governance
    uses for ``GENERATED_PATH_PREFIXES`` (lane GV2-03). The declaration must
    come from the fetched base tree alone, so a branch cannot exempt its own
    conflicts:

    * never HEAD or the working tree;
    * never ``$GIT_DIR/info/attributes`` -- it is local, outranks every
      ``.gitattributes``, and ``ensure_git_merge_drivers.sh`` mirrors the
      WORKING TREE's ``merge=l9-generated`` lines into it each session;
    * never user-global or system attribute files.

    ``git check-attr --source=<base commit>`` therefore runs against a throwaway
    git directory that borrows this repository's object store through
    ``objects/info/alternates`` and has no ``info/attributes`` of its own, so
    git's own matcher (nested ``.gitattributes``, globs, macros) sees the base
    tree and nothing else.

    Fail closed: when the read fails (unresolvable base, missing object store,
    git without ``--source``, malformed output) no path is exempted and the
    failure is named once.
    """
    unique = sorted({path for path in paths if path})
    if not unique:
        return set()
    sha, why = _resolve_base_commit(repo, base)
    if sha is None:
        _report_attr_failure(repo, base, why)
        return set()
    objects, why = _objects_dir(repo)
    if objects is None:
        _report_attr_failure(repo, base, why)
        return set()
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_") or key in ("GIT_EXEC_PATH",)
    }
    env["GIT_ATTR_NOSYSTEM"] = "1"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    with tempfile.TemporaryDirectory(prefix="l9-overlap-attr-") as scratch:
        isolated = Path(scratch) / "attr.git"
        try:
            init = subprocess.run(
                ["git", "init", "-q", "--bare", str(isolated)],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            if init.returncode != 0:
                _report_attr_failure(repo, base, "cannot create an isolated attribute reader")
                return set()
            alternates = isolated / "objects" / "info" / "alternates"
            alternates.parent.mkdir(parents=True, exist_ok=True)
            alternates.write_text(objects + "\n", encoding="utf-8")
            info_attributes = isolated / "info" / "attributes"
            if info_attributes.exists():
                info_attributes.unlink()
            result = subprocess.run(
                [
                    "git",
                    f"--git-dir={isolated}",
                    "-c",
                    f"core.attributesFile={os.devnull}",
                    "check-attr",
                    "-z",
                    "--stdin",
                    f"--source={sha}",
                    "merge",
                ],
                input="\0".join(unique) + "\0",
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
        except (FileNotFoundError, OSError) as exc:
            _report_attr_failure(repo, base, str(exc))
            return set()
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        _report_attr_failure(
            repo, base, detail[0] if detail else f"git check-attr exit {result.returncode}"
        )
        return set()
    fields = result.stdout.split("\0")
    if fields and fields[-1] == "":
        fields.pop()
    if len(fields) % 3:
        _report_attr_failure(repo, base, "unparseable git check-attr output")
        return set()
    declared: set[str] = set()
    for index in range(0, len(fields), 3):
        path, attr, value = fields[index : index + 3]
        if attr == "merge" and value == DECLARED_GENERATED_DRIVER and path in unique:
            declared.add(path)
    return declared


def _report_attr_failure(repo: Path, base: str, detail: str) -> None:
    key = (str(repo), base)
    if key in _ATTR_FAILURES_REPORTED:
        return
    _ATTR_FAILURES_REPORTED.add(key)
    print(
        f"WARN: cannot read .gitattributes at base {base} ({detail}); "
        "repository-declared merge=l9-generated paths are NOT exempted this run"
    )


def generated_paths(repo: Path, base: str, paths: list[str] | set[str]) -> set[str]:
    """Subset of ``paths`` the overlap gate treats as generated.

    Generated = a canonical ``GENERATED_PATH_PREFIXES`` path, or a path the
    repository declares ``merge=l9-generated`` in ``.gitattributes`` at ``base``.
    Declared exemptions are reported by name so the verdict stays auditable.
    """
    candidates = {path for path in paths if path}
    prefixed = {path for path in candidates if is_generated_prefix_path(path)}
    declared = declared_generated_paths(repo, base, candidates - prefixed)
    for path in sorted(declared):
        print(
            f"NOTE: {path} exempt as generated "
            f"(merge={DECLARED_GENERATED_DRIVER} declared by .gitattributes in the base "
            f"tree {base}; local info/attributes, HEAD and the working tree are not read)"
        )
    return prefixed | declared


def gh_available() -> bool:
    return gh("--version").returncode == 0


def current_branch(repo: Path) -> str:
    return git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()


def changed_files(repo: Path, base: str) -> list[str] | None:
    result = git(repo, "diff", "--name-only", f"{base}...HEAD")
    if result.returncode != 0:
        return None
    return [line for line in result.stdout.splitlines() if line]


def resolve_repo_slug(repo: Path) -> str | None:
    """Remote-URL parse first (no API call), then the gh repo view convenience
    (GraphQL) exactly like open_pr_after_gate.sh — optional, never required."""
    url = git(repo, "config", "--get", "remote.origin.url").stdout.strip()
    if url:
        clean = url[:-4] if url.endswith(".git") else url
        if "://" in clean:
            parts = clean.split("://", 1)[1].rstrip("/").split("/")
            if len(parts) >= 3:  # scheme://host/owner/name
                after = "/".join(parts[-2:])
            else:
                after = ""
        else:
            # scp-like: git@host:owner/name (check @ before the colon split)
            after = clean.split("@", 1)[-1]
            if ":" in after.split("/", 1)[0]:
                after = after.split(":", 1)[1]
        if after.count("/") == 1 and after and " " not in after:
            return after
    result = gh("repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner")
    if result.returncode == 0 and result.stdout.strip():
        return result.stdout.strip()
    return None


#: Page size and cap for REST listings. GitHub caps the PR files endpoint at
#: 3000 entries, so 30 full pages is the real ceiling, not an arbitrary budget.
_PAGE_SIZE = 100
_MAX_PAGES = 30


def _paginated_lines(path: str, jq: str) -> list[str] | None:
    """Fetch every page of a REST listing, one explicit page number at a time.

    NOT ``gh api --paginate``. That follows the response Link header, and
    GitHub writes those links in numeric-id form
    (``repositories/<id>/pulls/<n>/files?page=2``). An agent proxy that only
    permits ``repos/<owner>/<repo>/...`` answers the second page with 403, so
    gh exits non-zero and a PR with more than one page of files reads as a
    telemetry failure — blocking every publish behind it, with no collision
    anywhere. Explicit page numbers keep every request on the owner/repo path.

    Returns None on any failed request, and also when the cap is reached with a
    still-full page: a truncated list would silently under-report overlap, and
    this gate fails closed on the decision (rule 53, "no silent caps").
    """
    lines: list[str] = []
    separator = "&" if "?" in path else "?"
    for page in range(1, _MAX_PAGES + 1):
        result = gh("api", f"{path}{separator}per_page={_PAGE_SIZE}&page={page}", "--jq", jq)
        if result.returncode != 0:
            return None
        page_lines = [line for line in result.stdout.splitlines() if line]
        lines.extend(page_lines)
        if len(page_lines) < _PAGE_SIZE:
            return lines
    return None


def open_prs(slug: str) -> list[dict[str, str | int]] | None:
    """REST-only: repos/<o>/<n>/pulls, paginated by explicit page number.

    ``head_sha`` and ``updated_at`` feed only the staleness report printed for a
    blocker; they never decide a verdict, so a row without them stays usable and
    its staleness reads UNKNOWN.
    """
    rows = _paginated_lines(
        f"repos/{slug}/pulls?state=open",
        ".[] | [.number, .head.ref, .base.ref, .head.sha, .updated_at] | @tsv",
    )
    if rows is None:
        return None
    prs: list[dict[str, str | int]] = []
    for line in rows:
        parts = line.split("\t")
        if len(parts) not in (3, 5):
            continue
        number, head, base = parts[:3]
        try:
            row: dict[str, str | int] = {"number": int(number), "head": head, "base": base}
        except ValueError:
            continue
        # A legacy three-column row keeps its exact prior shape; staleness_line()
        # reads the absent fields as UNKNOWN.
        if len(parts) == 5:
            row["head_sha"], row["updated_at"] = parts[3], parts[4]
        prs.append(row)
    return prs


def _dormant_days(updated_at: str, now: datetime) -> int | None:
    try:
        stamp = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        return None
    return max(0, int((now - stamp).total_seconds() // 86400))


def staleness_line(slug: str, pr: dict[str, str | int], now: datetime | None = None) -> str:
    """``PR #N dormant Xd, behind <base> by K``, or ``staleness UNKNOWN (<why>)``.

    Report-only (lane G06): it never changes the verdict and never passes a
    dormant PR. ``behind_by`` comes from REST compare ``<base>...<head sha>``;
    any missing input or failed call reads UNKNOWN, never a number.
    """
    number = pr["number"]
    base = str(pr.get("base") or "")
    head_sha = str(pr.get("head_sha") or "")
    updated_at = str(pr.get("updated_at") or "")
    days = _dormant_days(updated_at, now or datetime.now(UTC)) if updated_at else None
    if days is None:
        return f"PR #{number} staleness UNKNOWN (no usable updated_at)"
    if not base or not head_sha:
        return f"PR #{number} dormant {days}d, staleness UNKNOWN (no base or head sha)"
    result = gh("api", f"repos/{slug}/compare/{base}...{head_sha}", "--jq", ".behind_by")
    behind = result.stdout.strip()
    if result.returncode != 0 or not behind.isdigit():
        return f"PR #{number} dormant {days}d, staleness UNKNOWN (compare {base}...head failed)"
    return f"PR #{number} dormant {days}d, behind {base} by {int(behind)}"


def pr_files(slug: str, number: int) -> list[str] | None:
    """REST-only: repos/<o>/<n>/pulls/<N>/files, paginated by explicit page."""
    return _paginated_lines(f"repos/{slug}/pulls/{number}/files", ".[].filename")


_DEEPENED: set[str] = set()


def ensure_probe_history(repo: Path) -> None:
    """Unshallow a shallow clone once, so the merge probe has a common ancestor.

    Cloud sessions hand agents a shallow clone. The probe then dies with
    "refusing to merge unrelated histories", is reported unavailable, and every
    filename overlap blocks -- so the merge analysis invariant E5 requires would
    never actually run where agents actually run. Deepening costs a few seconds
    and is idempotent per process.
    """
    key = str(repo)
    if key in _DEEPENED:
        return
    _DEEPENED.add(key)
    if git(repo, "rev-parse", "--is-shallow-repository").stdout.strip() != "true":
        return
    result = git(repo, "fetch", "--quiet", "--unshallow", "origin")
    if result.returncode == 0:
        print("NOTE: deepened shallow clone so the textual merge probe can run")
    else:
        print("WARN: could not unshallow the clone — textual probe may be unavailable")


def probe_ref_conflicts(repo: Path, ref: str) -> list[str] | None:
    """Probe HEAD against an already-fetched ref with git merge-tree --write-tree.

    Returns conflicting paths, [] for a clean merge, or None when the probe is
    unavailable (git < 2.38, unrelated histories).
    """
    result = git(repo, "merge-tree", "--write-tree", "--name-only", "HEAD", ref)
    if result.returncode == 0:
        return []
    lines = result.stdout.splitlines()
    first = lines[0].strip() if lines else ""
    # merge-tree also exits 1 for a ref it cannot resolve ("not something we can
    # merge"), printing no tree id. Only a result that leads with the tree it wrote
    # is a conflicted merge; anything else is a probe that did not run, never clean.
    if result.returncode == 1 and len(first) == 40 and all(c in "0123456789abcdef" for c in first):
        # --name-only emits conflicted paths as bare lines; informational lines
        # ("Auto-merging X", "CONFLICT (content): ...") and content hashes carry
        # spaces or are 40-hex/digit tokens — paths in this repo never do.
        conflicts: list[str] = []
        for line in lines[1:]:
            line = line.strip()
            if not line or " " in line or line.isdigit():
                continue
            if len(line) == 40 and all(c in "0123456789abcdef" for c in line):
                continue
            conflicts.append(line)
        return conflicts
    return None


def merge_tree_conflicts(repo: Path, pr_number: int) -> list[str] | None:
    """Fetch pull/<N>/head and probe with git merge-tree --write-tree (needs
    git >= 2.38). Returns conflicting paths, [] for a clean merge, or None when
    the probe is unavailable (fetch/unsupported git) — callers degrade to
    filename-overlap blocking."""
    ensure_probe_history(repo)
    fetch = git(repo, "fetch", "--quiet", "origin", f"pull/{pr_number}/head")
    if fetch.returncode != 0:
        return None
    return probe_ref_conflicts(repo, "FETCH_HEAD")


def base_conflicts(repo: Path, base: str) -> list[str] | None:
    """Conflicting non-generated paths between HEAD and its own PR base.

    The open-PR probe cannot see this class at all: work that already merged
    into the base is not an open PR any more, so a branch re-implementing it
    passes every open-PR check and only fails later, at merge time or in
    review. PR #319 was exactly that — a second architecture compiler built in
    parallel, add/add-conflicting with its base on 28 paths, published clean.

    Unlike the open-PR probe there is no "paths we changed" filter to apply. A
    conflict against the base is by construction one this branch's own side
    caused; the only paths merge-tree can name outside the three-dot diff are
    directory/file collisions, which are exactly the ones that must block.
    Generated paths stay exempt — the keep-ours driver resolves those.
    """
    ensure_probe_history(repo)
    conflicts = probe_ref_conflicts(repo, base)
    if conflicts is None:
        return None
    generated = generated_paths(repo, base, conflicts)
    return sorted({path for path in conflicts if path not in generated})


OVERLAP_RECEIPT_SCHEMA = "l9.pr_overlap_receipt.v1"


def overlap_receipt_keys(
    repo: Path, base: str, changed: list[str], open_numbers: list[int]
) -> dict[str, object]:
    base_sha = git(repo, "rev-parse", base).stdout.strip()
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    digest = hashlib.sha256("\n".join(changed).encode("utf-8")).hexdigest()
    return {
        "schema": OVERLAP_RECEIPT_SCHEMA,
        "base_sha": base_sha,
        "head": head,
        "changed_digest": digest,
        "pr_stack": os.environ.get("PR_STACK", ""),
        "pr_overlap": os.environ.get("PR_OVERLAP", "block"),
        "open_pr_numbers": sorted(open_numbers),
    }


def load_overlap_receipt(path: Path) -> dict[str, object] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def overlap_receipt_matches(stored: dict[str, object], keys: dict[str, object]) -> bool:
    for field in (
        "schema",
        "base_sha",
        "head",
        "changed_digest",
        "pr_stack",
        "pr_overlap",
        "open_pr_numbers",
    ):
        if stored.get(field) != keys.get(field):
            return False
    return True


def write_overlap_receipt(path: Path, keys: dict[str, object], stack_base: str = "") -> None:
    doc = dict(keys)
    if stack_base:
        doc["stack_base"] = stack_base
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def descendant_prs(prs: list[dict], branch: str) -> set[int]:
    """Open PRs stacked on ``branch``, directly or through other stacked PRs (G-OVL).

    A PR whose base is this branch carries this branch's commits by construction, and it
    merges after this one; its overlap with this branch is the stack, not a collision. The
    chain is followed only through a head branch exactly one open PR has: a head that two
    open PRs share cannot be placed, so neither of them is excluded (fail closed).
    Witness: master CTO session_01FYrDGZqNxLcMEnYvoD6VhW, master-overlap-gate-descendants
    (the gate blocked #1502 and #1503 against PRs stacked on their own branches).
    """
    heads: dict[str, int] = {}
    for pr in prs:
        heads[str(pr["head"])] = heads.get(str(pr["head"]), 0) + 1
    found: set[int] = set()
    frontier = [branch]
    seen = {branch}
    while frontier:
        base = frontier.pop()
        for pr in prs:
            head = str(pr["head"])
            if str(pr["base"]) != base or head == branch or heads.get(head, 0) != 1:
                continue
            found.add(int(pr["number"]))
            if head not in seen:
                seen.add(head)
                frontier.append(head)
    return found


def stack_chain(entries: list[dict]) -> list[dict] | None:
    """Bottom-up chain over the blocking PR set; None when ambiguous (siblings
    or a partial chain). One entry is trivially a chain."""
    if len(entries) == 1:
        return list(entries)
    by_head = {str(e["pr"]["head"]): e for e in entries}
    bases = {str(e["pr"]["base"]) for e in entries}
    tops = [e for e in entries if str(e["pr"]["head"]) not in bases]
    if len(tops) != 1:
        return None
    chain: list[dict] = []
    current: dict | None = tops[0]
    seen: set[str] = set()
    while current is not None:
        head = str(current["pr"]["head"])
        if head in seen:
            return None  # cycle
        seen.add(head)
        chain.append(current)
        current = by_head.get(str(current["pr"]["base"]))
    if len(chain) != len(entries):
        return None  # some blocking PRs live outside the chain
    return list(reversed(chain))  # bottom-up


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path.cwd(), help="Repo to gate")
    parser.add_argument("--base", default="origin/main", help="PR base ref (PR_BASE)")
    parser.add_argument(
        "--write-receipt",
        type=Path,
        default=None,
        help="Write overlap receipt after a successful check",
    )
    parser.add_argument(
        "--reuse-receipt",
        type=Path,
        default=None,
        help="Skip probes when receipt keys still match",
    )
    args = parser.parse_args()

    mode = os.environ.get("PR_OVERLAP", "block").strip().lower() or "block"
    auto_stack = os.environ.get("PR_STACK", "").strip().lower() == "auto"

    if mode == "ignore":
        print("NOTE: PR_OVERLAP=ignore — overlap gate skipped")
        return 0
    if mode not in ("block", "warn"):
        print(f"WARN: unknown PR_OVERLAP={mode!r} — treating as block")
        mode = "block"

    repo = args.workspace.resolve()

    if not gh_available():
        return telemetry_failure("gh CLI unavailable")

    branch = current_branch(repo)
    changed = changed_files(repo, args.base)
    if changed is None:
        return telemetry_failure(f"cannot compute changed files vs {args.base}")

    slug = resolve_repo_slug(repo)
    if not slug:
        return telemetry_failure("cannot resolve repository identity (owner/repo)")

    prs = open_prs(slug)
    if prs is None:
        return telemetry_failure("could not enumerate open PRs (gh api failed)")

    open_numbers = [int(pr["number"]) for pr in prs]
    keys = overlap_receipt_keys(repo, args.base, changed, open_numbers)
    if args.reuse_receipt is not None:
        stored = load_overlap_receipt(args.reuse_receipt)
        if stored is not None and overlap_receipt_matches(stored, keys):
            print("OK: overlap receipt reused (inputs unchanged)")
            stack_base = str(stored.get("stack_base") or "")
            if stack_base:
                print(f"STACK_BASE={stack_base}")
            return 0

    def _write_ok(stack_base: str = "") -> None:
        if args.write_receipt is not None:
            write_overlap_receipt(args.write_receipt, keys, stack_base)

    # (b0) Base probe. Runs BEFORE any open-PR reasoning, because the open-PR
    # path returns PASS early when nothing else is open — which is precisely the
    # state a branch duplicating already-merged work arrives in. Receipt reuse
    # above already keyed on base_sha + open_pr_numbers, so a moved base or a
    # new open PR is a new input and reaches this probe.
    base_hits = base_conflicts(repo, args.base)
    if base_hits is None:
        rc = telemetry_failure(f"textual merge probe unavailable against base {args.base}")
        if rc:
            return rc
    elif base_hits:
        print(f"{'FAIL' if mode == 'block' else 'WARN'}: this branch conflicts with its own base")
        print(f"  base: {args.base}")
        print(f"  conflicting paths ({len(base_hits)}):")
        for path in base_hits[:20]:
            print(f"    {path}")
        if len(base_hits) > 20:
            print(f"    ... and {len(base_hits) - 20} more")
        print("")
        print("  This is what already-merged work looks like from a stale branch:")
        print("  the feature landed on the base while this branch was being built,")
        print("  so both sides add the same files. Refresh from the base and")
        print("  resolve, or close this branch if the work is already merged.")
        if mode == "block":
            return 1

    descendants = descendant_prs(prs, branch)
    for number in sorted(descendants):
        print(
            f"NOTE: PR #{number} is stacked on {branch} — its overlap is the stack, not a collision"
        )
    candidates = [pr for pr in prs if pr["head"] != branch and int(pr["number"]) not in descendants]
    if not candidates:
        print("PASS: no other open PRs to overlap")
        _write_ok()
        return 0

    # (c)+(d) filename intersection minus generated paths.
    overlap_by_pr: dict[int, dict] = {}
    for pr in candidates:
        number = int(pr["number"])
        files = pr_files(slug, number)
        if files is None:
            # Unknown file set for a live open PR is an unknown collision state.
            rc = telemetry_failure(f"could not fetch file list for PR #{number}")
            if rc:
                return rc
            continue
        common = sorted(set(changed) & set(files))
        generated = generated_paths(repo, args.base, common)
        common = [path for path in common if path not in generated]
        if common:
            overlap_by_pr[number] = {"pr": pr, "files": common}

    if not overlap_by_pr:
        print("PASS: no non-generated file overlap with open PRs")
        _write_ok()
        return 0

    # (e) textual probe: distinguish same-file/disjoint-hunks from real conflict.
    blockers: dict[int, dict] = {}
    for number, entry in overlap_by_pr.items():
        pr = entry["pr"]
        conflicts = merge_tree_conflicts(repo, number)
        if conflicts is None:
            entry["note"] = "textual probe unavailable (fetch or merge-tree failed)"
            blockers[number] = entry
            continue
        # A conflict in a file this branch never touched cannot be caused by
        # publishing this branch: it is the other PR's conflict with main, and
        # integration is serialized through main anyway. Counting it here blocks
        # an agent for a collision that is not its own -- the same
        # false-positive class as treating same-file overlap as a collision.
        changed_set = set(changed)
        generated = generated_paths(repo, args.base, set(conflicts) & changed_set)
        real = sorted({path for path in conflicts if path not in generated and path in changed_set})
        foreign = sorted(set(conflicts) - changed_set)
        if foreign and not real:
            print(
                f"NOTE: PR #{number} conflicts with main in {len(foreign)} file(s) this branch "
                "does not touch — not this branch's collision"
            )
        if real:
            entry["conflicts"] = real
            blockers[number] = entry
        else:
            print(
                f"NOTE: overlap with PR #{number} ({pr['head']}) is disjoint hunks or "
                "generated-only conflicts — proceeding"
            )

    if not blockers:
        print("PASS: overlapping files merge cleanly (disjoint hunks)")
        _write_ok()
        return 0

    if auto_stack:
        chain = stack_chain(list(blockers.values()))
        if chain is not None:
            top = chain[-1]["pr"]
            print(f"STACK_BASE={top['head']}")
            print(
                f"NOTE: PR_STACK=auto — stacking on open PR #{top['number']} "
                f"head '{top['head']}' (never main)"
            )
            _write_ok(str(top["head"]))
            return 0
        print("NOTE: PR_STACK=auto — no unambiguous single chain to stack on; blocking instead")

    header = (
        "WARN: PR overlap (non-generated files)"
        if mode == "warn"
        else "BLOCK: PR overlap (non-generated files)"
    )
    print(header)
    for number in sorted(blockers):
        entry = blockers[number]
        pr = entry["pr"]
        print(f"  PR #{number} (head branch '{pr['head']}')")
        for path in entry.get("conflicts") or entry["files"]:
            print(f"    - {path}")
        if entry.get("note"):
            print(f"    ({entry['note']})")
        # Report-only staleness (lane G06): the verdict above is already fixed.
        print(f"    staleness: {staleness_line(slug, pr)}")
    print("Routing options (preferred first):")
    print("  1) commit this work into the overlapping open PR branch (its owner's lane)")
    print("  2) stack on the open PR head: PR_STACK=auto (or PR_BASE=origin/<open-pr-head>)")
    print(
        "  3) bypass only under a CTO waiver recorded in decisions.json "
        "(.l9/cto-mode/decisions.json), with a stated PR_OVERLAP=ignore justification"
    )
    print("  A dormant or behind owner is not a pass: staleness is reported, never waived.")
    print("  Wait for merge is forbidden — not a routing option.")
    if mode == "warn":
        _write_ok()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
