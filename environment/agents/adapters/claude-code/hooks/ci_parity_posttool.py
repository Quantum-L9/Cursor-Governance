#!/usr/bin/env python3
"""CI-parity feedback at the two cheapest moments: after an edit, after a commit.

Registered `--class observer` on PostToolUse (Edit|Write|MultiEdit|NotebookEdit|Bash).

* Edit / Write: runs the fast lanes (shellcheck, actionlint, zizmor, yamllint,
  biome, ruff) on the edited file and returns findings on the lines just
  changed as `additionalContext`, so they are fixed before anything is pushed.
* Bash: when HEAD moved since the last call in this worktree (a commit, amend,
  merge — however it was spelled) and no receipt for that HEAD exists, starts
  the heavy lanes (CodeQL, Semgrep, osv-scanner) for the new commit in the
  background. A security-relevant diff then tells the agent to read that
  receipt before publish. make pr does not start CodeQL.
  A `git push` also refreshes the SonarCloud PR read in the background.

Never blocks, never writes inside the worktree. Silent on non-Claude surfaces
and when L9_CI_PARITY=0. See ops/ci_parity/README.md.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

GOV = Path(__file__).resolve().parents[5]
RUNNER = GOV / "ops" / "ci_parity" / "run.py"
SONAR = GOV / "ops" / "ci_parity" / "sonar_status.py"
for _path in (GOV / "ops" / "autonomy", GOV / "ops" / "ci_parity"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

EDIT_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})
FILE_TIMEOUT = 12
_PUSH = re.compile(r"(?:^|[;&|(]\s*)git(?:\s+-C\s+\S+|\s+-c\s+\S+)*\s+push\b")
_SINK = re.compile(
    r"\blogging\b|\bsubprocess\b|\bos\.path\b|\bpathlib\b|\brequests\b|\burllib\b|\bhttpx\b"
)
_RECEIPT_REMINDER = (
    "codeql: this commit touches logging, subprocess, paths, or an HTTP client. "
    "Before publish, read `python3 ops/ci_parity/run.py --status` and the codeql receipt. "
    "A missing receipt or `codeql: database create failed` is not a pass. "
    "Do not start a second scan and do not add CodeQL to make pr."
)


def claude_surface() -> bool:
    try:
        import surface_detect  # noqa: PLC0415
    except ImportError:
        return False
    return bool(surface_detect.is_claude_gate_surface())


def disabled() -> bool:
    return (os.environ.get("L9_CI_PARITY") or "1").strip() == "0"


def _emit(text: str) -> None:
    print(
        json.dumps(
            {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}
        )
    )


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=False
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _detach(argv: list[str], log: Path) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("ab") as handle:
        subprocess.Popen(
            argv, stdout=handle, stderr=handle, stdin=subprocess.DEVNULL, start_new_session=True
        )


def on_edit(tool_input: dict[str, Any]) -> None:
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not path or not Path(str(path)).is_file():
        return
    try:
        proc = subprocess.run(
            [sys.executable, str(RUNNER), "--file", str(path)],
            capture_output=True,
            text=True,
            timeout=FILE_TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return
    if proc.stdout.strip():
        _emit(proc.stdout.strip())


def diff_is_security_relevant(diff: str) -> bool:
    """True when a commit diff can feed a CodeQL taint sink."""
    return bool(_SINK.search(diff))


def on_bash(event: dict[str, Any]) -> None:
    cwd = Path(str(event.get("cwd") or os.getcwd()))
    top = _git(cwd, "rev-parse", "--show-toplevel")
    if not top:
        return
    head = _git(Path(top), "rev-parse", "HEAD")
    if not head:
        return
    import manifest  # noqa: PLC0415

    loaded = manifest.load()
    slug_dir = loaded.cache_root / _slug(Path(top)).replace("/", "__")
    marker = worktree_marker(slug_dir, top)
    try:
        seen = marker.read_text(encoding="utf-8").strip()
    except OSError:
        seen = ""
    if head != seen:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(head + "\n", encoding="utf-8")
        if seen:  # first sight of a worktree is a baseline, not a commit
            if not receipts_exist(slug_dir, head):
                _detach(
                    [
                        sys.executable,
                        str(RUNNER),
                        "--commit",
                        head,
                        "--background",
                        "--workspace",
                        top,
                    ],
                    slug_dir / "commit.log",
                )
            diff = _git(Path(top), "show", "--format=", "--unified=0", "HEAD")
            if diff_is_security_relevant(diff):
                _emit(_RECEIPT_REMINDER)
    command = str((event.get("tool_input") or {}).get("command") or "")
    if _PUSH.search(command) and SONAR.is_file():
        _detach([sys.executable, str(SONAR), "--auto", "--workspace", top], slug_dir / "sonar.log")


def worktree_marker(slug_dir: Path, top: str) -> Path:
    """The last HEAD this hook saw in one worktree.

    Keyed by the worktree's resolved top level, not the repository: worktrees of
    one repository sit at different HEADs, and a repository-wide marker flipped
    on every Bash call that changed worktree, starting a whole-tree scan each
    time and taking the snapshot-clone lock `make pr`'s gate waits on.
    """
    key = hashlib.sha256(str(Path(top).resolve()).encode("utf-8")).hexdigest()[:16]
    return slug_dir / "worktrees" / key / "last-head"


def receipts_exist(slug_dir: Path, head: str) -> bool:
    """Receipts for `head` are already on disk (against any merge base).

    Mirrors `run.receipt_dir` (`receipts/<sha[:12]>__<base[:12]>/<lane>.json`)
    without resolving a merge base, which the hook cannot afford per Bash call.
    `run.py --status` and the gate still judge whether each receipt is reusable.
    """
    for directory in (slug_dir / "receipts").glob(f"{head[:12]}__*"):
        if directory.is_dir() and any(directory.glob("*.json")):
            return True
    return False


def _slug(repo: Path) -> str:
    url = _git(repo, "remote", "get-url", "origin").rstrip("/").removesuffix(".git")
    parts = url.replace(":", "/").split("/")
    return f"{parts[-2]}/{parts[-1]}" if len(parts) >= 2 and parts[-1] else f"local/{repo.name}"


def main() -> int:
    if disabled() or not claude_surface() or not RUNNER.is_file():
        return 0
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return 0
    tool = str(event.get("tool_name") or "")
    tool_input = event.get("tool_input") if isinstance(event.get("tool_input"), dict) else {}
    try:
        if tool in EDIT_TOOLS:
            on_edit(tool_input)
        elif tool == "Bash":
            on_bash(event)
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0  # an observer never turns a scanner fault into a tool failure
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
