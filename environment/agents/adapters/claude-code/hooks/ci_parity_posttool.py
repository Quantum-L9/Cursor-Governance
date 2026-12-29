#!/usr/bin/env python3
"""Edit-time scanner feedback, and a SonarCloud refresh after a push.

Registered `--class observer` on PostToolUse (Edit|Write|MultiEdit|NotebookEdit|Bash).

* Edit / Write: runs the fast lanes (shellcheck, actionlint, zizmor, yamllint,
  biome, ruff) on the edited file and returns findings on the lines just
  changed as `additionalContext`, so they are fixed before anything is pushed.
* Bash: the same lanes run on the files the command wrote (a heredoc, `sed -i`,
  a script). Without this an agent that edits through the shell never saw a
  finding. A `git push` refreshes the SonarCloud PR read in the background.

The commit-time background scan this hook used to start when HEAD moved is
retired with the rest of CI-parity's PR-path role (2026-12-03,
docs/decisions/ADR-0057-ci-parity-retired-from-pr-path.md): no whole-tree lane runs locally.

Never blocks, never writes inside the worktree. Silent on non-Claude surfaces
and when L9_CI_PARITY=0. See ops/ci_parity/README.md.
"""

from __future__ import annotations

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
#: Above the slowest lane budget in ops/ci_parity/tools.yaml (l9-debt-lsp, 15 s),
#: below the hook's own 20 s in settings.template.json.
FILE_TIMEOUT = 18
#: The file lanes share one budget per call, so a command that writes many files
#: has its newest ones checked, and the agent is told how many were not.
MAX_WRITTEN = 3
MAX_REPOS = 3
#: `cd <dir>` and `git -C <dir>`: where a command worked, when not in its cwd.
_WENT = re.compile(
    r"""(?:(?:^|[;&|(\n])\s*cd|\bgit\s+-C)\s+(?:"([^"$`]+)"|'([^']+)'|([^\s"'$`;&|)]+))"""
)
#: Absolute paths a command names: a task worktree is outside the session's cwd.
_NAMED = re.compile(r"""(?<![\w.$}/~*-])/[^\s"'`$;&|()<>*?]+""")
MAX_NAMED = 20
#: Reflog entries read to find what a command committed.
RECENT_COMMITS = 20
_PUSH = re.compile(r"(?:^|[;&|(]\s*)git(?:\s+-C\s+\S+|\s+-c\s+\S+)*\s+push\b")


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


def _unanalyzed(paths: list[Path]) -> str:
    """What to say when a hosted session has no language server to ask."""
    import manifest  # noqa: PLC0415

    if os.environ.get("CLAUDE_CODE_REMOTE") != "true":
        return ""  # elsewhere the native plugin may be the one delivering
    loaded = manifest.load()
    lane = loaded.lanes["l9-debt-lsp"]
    names = [path.name for path in paths if lane.matches(path.name)]
    if not names or loaded.resolve(lane.tool) is not None:
        return ""
    return (
        f"ci-parity: {lane.tool} is not installed, so the defense pack did not see "
        f"{', '.join(names)}: not analyzed, not clean"
    )


def _check(paths: list[Path], *notes: str) -> None:
    names = ", ".join(path.name for path in paths)
    text = ""
    try:
        proc = subprocess.run(
            [sys.executable, str(RUNNER), "--file", *map(str, paths)],
            capture_output=True,
            text=True,
            timeout=FILE_TIMEOUT,
            check=False,
        )
        text = proc.stdout.strip()
        failed = f"failed (exit {proc.returncode})" if proc.returncode else ""
    except subprocess.TimeoutExpired:
        failed = f"did not finish in {FILE_TIMEOUT} s"
    if failed:
        text += f"\nci-parity: the check {failed}: {names} not analyzed, not clean"
    text = "\n".join(filter(None, [text.strip(), _unanalyzed(paths), *notes]))
    if text:
        _emit(text)


def on_edit(event: dict[str, Any], tool_input: dict[str, Any]) -> None:
    named = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not named or not Path(str(named)).is_file():
        return
    path = Path(str(named))
    top = _git(path.parent, "rev-parse", "--show-toplevel")
    if top:
        _since(event, Path(top))
    _check([path])


def _since(event: dict[str, Any], repo: Path) -> float:
    """When this session last checked this repository; notes that it does now.

    One mark per repository, so commands running side by side in two of them do
    not hide each other's files. Before a repository's first check, the session's
    first call counts, so files that were already dirty then are left alone.
    """
    import manifest  # noqa: PLC0415

    session = re.sub(r"[^A-Za-z0-9_-]", "", str(event.get("session_id") or "")) or "unknown"
    marks = manifest.load().cache_root / "last-check" / session
    marks.mkdir(parents=True, exist_ok=True)
    start = marks / "start"
    if not start.exists():
        start.touch()
    mark = marks / str(repo).strip("/").replace("/", "__")
    since = (mark if mark.exists() else start).stat().st_mtime
    mark.touch()
    return since


def _repos(event: dict[str, Any], command: str) -> list[Path]:
    """The repositories a command worked in: its cwd's, each it went to or named."""
    here = Path(str(event.get("cwd") or os.getcwd()))
    places = [here]
    for match in _WENT.finditer(command):
        target = here / Path(next(filter(None, match.groups()))).expanduser()
        if target.is_dir():
            places.append(target)
            if not match.group(0).lstrip("\n;&|( \t").startswith("git"):
                here = target
    for name in list(dict.fromkeys(_NAMED.findall(command)))[:MAX_NAMED]:
        place = Path(name) if Path(name).is_dir() else Path(name).parent
        if place != Path("/") and place.is_dir():
            places.append(place)
    tops = [_git(place, "rev-parse", "--show-toplevel") for place in dict.fromkeys(places)]
    return [Path(top) for top in dict.fromkeys(filter(None, tops))][:MAX_REPOS]


def _committed(repo: Path) -> list[str]:
    """Files in the commits at the top of the reflog: the ones just made here.

    A checkout, merge or pull ends the run, so its files are never named.
    """
    log = _git(
        repo,
        *("-c", "core.quotepath=off", "log", "-g", f"-n{RECENT_COMMITS}"),
        *("--format=%x01%gs", "--name-only", "HEAD"),
    )
    names: list[str] = []
    for entry in log.split("\x01")[1:]:
        subject, *files = entry.splitlines()
        if not subject.startswith("commit"):
            break
        names += filter(None, files)
    return list(dict.fromkeys(names))


def on_written(event: dict[str, Any], command: str) -> None:
    import manifest  # noqa: PLC0415

    lanes = manifest.load().lanes.values()
    written: list[tuple[float, Path]] = []
    unseen: list[str] = []
    for repo in _repos(event, command):
        since = _since(event, repo)
        names = _git(repo, "diff", "--name-only", "-z", "HEAD").split("\0")
        names += _git(repo, "ls-files", "--others", "--exclude-standard", "-z").split("\0")
        dirty = set(filter(None, names))
        for name in dict.fromkeys([*filter(None, names), *_committed(repo)]):
            path = repo / name
            if path.is_file() and not path.is_symlink() and path.stat().st_mtime > since:
                if any(lane.matches(name) for lane in lanes):
                    if name in dirty:
                        written.append((path.stat().st_mtime, path))
                    else:
                        unseen.append(name)
    newest = [path for _, path in sorted(written, reverse=True)]
    notes = []
    if newest[MAX_WRITTEN:]:
        count = len(newest[MAX_WRITTEN:])
        notes.append(f"ci-parity: {count} more file(s) this command wrote were not checked")
    if unseen:
        # Findings are kept on lines changed vs HEAD; a commit leaves none.
        notes.append(
            f"ci-parity: {len(unseen)} file(s) this command wrote and committed were not "
            f"analyzed: {', '.join(unseen[:MAX_WRITTEN])}" + (", ..." if unseen[3:] else "")
        )
    if newest:
        _check(newest[:MAX_WRITTEN], *notes)
    elif notes:
        _emit("\n".join(notes))


def on_bash(event: dict[str, Any]) -> None:
    command = str((event.get("tool_input") or {}).get("command") or "")
    if not _PUSH.search(command) or not SONAR.is_file():
        return
    cwd = Path(str(event.get("cwd") or os.getcwd()))
    top = _git(cwd, "rev-parse", "--show-toplevel")
    if not top:
        return
    import manifest  # noqa: PLC0415

    slug_dir = manifest.load().cache_root / _slug(Path(top)).replace("/", "__")
    _detach([sys.executable, str(SONAR), "--auto", "--workspace", top], slug_dir / "sonar.log")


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
            on_edit(event, tool_input)
        elif tool == "Bash":
            on_bash(event)
            on_written(event, str(tool_input.get("command") or ""))
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0  # an observer never turns a scanner fault into a tool failure
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
