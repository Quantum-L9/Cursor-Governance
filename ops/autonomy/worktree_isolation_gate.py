#!/usr/bin/env python3
"""Deny shared-worktree git ops that scoop or destroy foreign dirty work.

Incident (2026-08-12): parallel agent on the same Cursor-Governance working
tree ran unscoped ``git add`` of dirty files (including another chat's
``commands/plan.md`` v2.0.0), committed them as a "style" commit, then
``git revert`` — restoring plan.md to v1.2.0 and erasing in-flight work.

Same day: parallel agents kept ``git checkout`` / ``git reset`` thrashing the
primary clone, wiping untracked fix files mid-session.

Destructive-effect classification (which forced clean is safe, which is not)
belongs to ``git_guardrails`` — this module keeps the incident-specific rules
(foreign-work scoops, never-lose scratch holds) and delegates the rest.

Brain lives under ops/ per CANONICAL_LAW §2.1. Invoked from
``local_execution_gate.py`` (Cursor beforeShellExecution + Claude PreToolUse).

Escape hatches (human / ops only):
  L9_GIT_REVERT_AUTHORIZED=<reason>
  L9_GIT_BROAD_ADD_AUTHORIZED=<reason>
  L9_GIT_SWITCH_AUTHORIZED=<reason>
  L9_GIT_RESET_AUTHORIZED=<reason>
  L9_WORKTREE_ISOLATION=0
  L9_GIT_CLEAN_AUTHORIZED=<reason>
  L9_WORKTREE_ADD_AUTHORIZED=<reason>
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from command_parse import (  # noqa: E402
    git_toplevel,
    segment_head,
    segment_words,
    segments_with_directories,
    split_segments,
    strip_heredoc_bodies,
    wrapper_subcommands,
)
from git_guardrails import command_requires_human  # noqa: E402

# Broad add forms that scoop the whole dirty tree.
_BROAD_ADD_SHORT = re.compile(
    # A combined short flag (-uv, -vA) stages everything just as -u / -A does.
    r"\bgit\s+add\s+(?:(?:-[A-Za-z]+|--[a-z-]+)\s+)*-[A-Za-z]*[Au][A-Za-z]*\b",
    re.I,
)
_BROAD_ADD_LONG = re.compile(
    r"\bgit\s+add\s+(?:(?:-[A-Za-z]+|--[a-z-]+)\s+)*(?:--all|--update)\b",
    re.I,
)
_BROAD_ADD_DOT = re.compile(
    r"\bgit\s+add\s+(?:(?:-[A-Za-z]+|--[a-z-]+)\s+)*\.(?:\s|$)",
    re.I,
)

#: Pathspecs that name the whole tree; they never narrow a broad add.
_WIDE_PATHSPECS = frozenset({".", "./", ":", ":/", ":/.", "*", "**", "/"})
#: git global options that consume the following word.
_GIT_OPTIONS_WITH_VALUE = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace"})
_STAGE_ALL_LONG = frozenset({"--all", "--update", "--no-ignore-removal"})


def _git_add_args(segment: str) -> list[str] | None:
    """Arguments after ``git [global options] add`` in *segment*, else ``None``."""
    words = segment_words(segment)
    if "git" not in words:
        return None
    index = words.index("git") + 1
    while index < len(words) and words[index].startswith("-"):
        index += 2 if words[index] in _GIT_OPTIONS_WITH_VALUE else 1
    if index >= len(words) or words[index] != "add":
        return None
    return words[index + 1 :]


def _add_segment_is_broad(args: list[str]) -> bool:
    """True when this ``git add`` stages beyond explicitly named paths."""
    stage_all = False
    paths: list[str] = []
    after_separator = False
    for arg in args:
        if after_separator:
            paths.append(arg)
        elif arg == "--":
            after_separator = True
        elif arg.startswith("--"):
            stage_all = stage_all or arg in _STAGE_ALL_LONG
        elif arg.startswith("-") and arg != "-":
            stage_all = stage_all or "A" in arg[1:] or "u" in arg[1:]
        else:
            paths.append(arg)
    if any(path in _WIDE_PATHSPECS for path in paths):
        return True
    return stage_all and not paths


def _broad_add_is_pathspec_scoped(command: str) -> bool:
    """A broad-add flag is harmless when every add names only explicit paths.

    ``git add -u -- a.py b.py`` stages modifications to exactly those tracked
    paths, which is what the denial message itself asks for. Fail closed: when
    a broad pattern matched but no plain ``git add`` segment can be parsed
    (a ``bash -c`` wrapper, say), the command is not treated as scoped.
    """
    scoped = False
    for segment in split_segments(strip_heredoc_bodies(command)):
        args = _git_add_args(segment)
        if args is None:
            continue
        if _add_segment_is_broad(args):
            return False
        scoped = True
    if not scoped:
        return False
    # Every broad-pattern hit must sit inside a parsed, scoped add segment.
    return not any(
        pattern.search(segment) and _git_add_args(segment) is None
        for segment in split_segments(strip_heredoc_bodies(command))
        for pattern in (_BROAD_ADD_SHORT, _BROAD_ADD_LONG, _BROAD_ADD_DOT)
    )


# Branch moves (not path checkout `git checkout -- file`, not create -b).
_SWITCH = re.compile(r"\bgit\s+switch\b", re.I)
_CHECKOUT_BRANCH = re.compile(
    r"""
    \bgit\s+checkout\s+
    (?!
        (?:--\s+)                  # git checkout -- <paths>
      | (?:-[bB]\b)                # create branch
      | (?:--orphan\b)
      | (?:--\w[\w-]*\s+)*-[bB]\b
    )
    """,
    re.I | re.VERBOSE,
)

_DIFF_NAME = re.compile(r"\bgit\s+diff\b", re.I)
#: A pipe (not `||`), and the list operators that end the command feeding one.
_SINGLE_PIPE = re.compile(r"(?<!\|)\|(?!\|)")
_LIST_OPERATOR = re.compile(r"&&|\|\||;|\n")
_ADD = re.compile(r"\bgit\s+add\b", re.I)


def isolation_disabled() -> bool:
    return os.environ.get("L9_WORKTREE_ISOLATION", "1").strip() in {"0", "false", "no"}


def _authorized(env_key: str) -> bool:
    return bool(os.environ.get(env_key, "").strip())


def _pipe_feeder(before: str) -> str:
    """The command that feeds a pipe: the text back to the last list operator at the top
    level. Operators inside a ``{ …; }`` or ``( … )`` group belong to the group, so a
    grouped ``{ git diff --name-only; } | xargs git add`` is fed by the whole group (#1736
    audit), not by the empty text after its inner ``;``."""
    depth = 0
    start = 0
    index = 0
    while index < len(before):
        char = before[index]
        prev = before[index - 1] if index else " "
        nxt = before[index + 1] if index + 1 < len(before) else " "
        if char == "(" or (char == "{" and prev in " \t\n;&|(" and nxt in " \t\n"):
            depth += 1
        elif depth and (char == ")" or (char == "}" and prev in " \t\n;")):
            depth -= 1
        elif depth == 0:
            match = _LIST_OPERATOR.match(before, index)
            if match:
                start = match.end()
                index = match.end()
                continue
        index += 1
    return before[start:]


def _is_diff_name_pipe_add(command: str) -> bool:
    """True for ``git diff --name-only | while read; do git add`` scoop loops."""
    if "|" not in command:
        return False
    if not _DIFF_NAME.search(command) or not _ADD.search(command):
        return False
    # The scoop is the diff's file list flowing through a pipe into `git add`: judge each
    # pipe by the command that feeds it and what runs after it, not by the words appearing
    # anywhere in the line (lane GATE-EFFECT witness: `git add -- <paths> && git merge-tree
    # --name-only … && git diff --stat … | tail -1` was refused as a scoop loop).
    for pipe in _SINGLE_PIPE.finditer(command):
        feeder = _pipe_feeder(command[: pipe.start()])
        if not _DIFF_NAME.search(feeder):
            continue
        if ("--name-only" in feeder or "--name-status" in feeder) and _ADD.search(
            command[pipe.end() :]
        ):
            return True
    return False


def _is_branch_switch(command: str) -> bool:
    if _SWITCH.search(command):
        # allow git switch -c / --create
        if re.search(r"\bgit\s+switch\s+(?:-[cC]\b|--create\b)", command, re.I):
            return False
        return True
    # Path restore from tree-ish: git checkout <ref> -- <paths>
    if re.search(r"\bgit\s+checkout\b[\s\S]*?\s--\s+\S", command, re.I):
        return False
    return bool(_CHECKOUT_BRANCH.search(command))


#: Governance runtime state written into the workspace by ``make pr`` and
#: ``l4_local.py`` (``.l9/pr/``, ``.l9/autonomy/``). Untracked, it is nobody's
#: in-flight work: a consumer clone whose ``.gitignore`` does not cover it was
#: refused a branch switch on that state alone (#1219).
_RUNTIME_STATE_PREFIX = ".l9/"


def _is_untracked_runtime_state(line: str) -> bool:
    """True for a ``git status --porcelain`` line naming untracked ``.l9/`` state."""
    if not line.startswith("?? "):
        return False
    path = line[3:].strip().strip('"')
    return path.startswith(_RUNTIME_STATE_PREFIX)


def _working_tree_dirty(root: Path | None, *, ignore_runtime_state: bool = False) -> bool:
    """True when the git worktree has staged/unstaged/untracked changes.

    With *ignore_runtime_state*, untracked governance runtime state under
    ``.l9/`` does not count. A tracked ``.l9/`` file that changed still does.
    """
    if root is None or not (root / ".git").exists():
        return False
    proc = subprocess.run(
        ["git", "-C", str(root), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return False
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    if ignore_runtime_state:
        lines = [line for line in lines if not _is_untracked_runtime_state(line)]
    return bool(lines)


# Never-lose scratch: forced cleans answer the guardrail; public-temp holds are denied.
_TMP_PUBLIC = bytes((0x2F, 0x74, 0x6D, 0x70, 0x2F)).decode("ascii")
_GIT_CLEAN_FORCE = re.compile(r"\bgit\s+clean\b(?:\s+-\S+)*\s+-(?:f|fd|fdx|df|dfx)\b", re.I)
_TMP_HOLD_CREATE = re.compile(
    r"(?:\bmkdir\b|\bmktemp\b)\s+\S*(?:cg-\S*hold|untracked-hold)|"
    + re.escape(_TMP_PUBLIC)
    + r"(?:cg-\S*hold|\S*untracked-hold)",
    re.I,
)


def _is_wired_worktree_wrapper(command: str) -> bool:
    return "worktree_add_wired.sh" in command


def _is_raw_worktree_add(command: str) -> bool:
    """True for ``git worktree add`` including ``git -C <path> worktree add``."""
    words = segment_words(command)
    if not words:
        return False
    index = 0
    while index < len(words) and "=" in words[index] and not words[index].startswith(("-", "/")):
        index += 1
    if index >= len(words) or words[index] != "git":
        return False
    index += 1
    while index < len(words):
        word = words[index]
        if word in {"-C", "--git-dir", "--work-tree"}:
            index += 2
            continue
        if word.startswith("--git-dir=") or word.startswith("--work-tree="):
            index += 1
            continue
        if word.startswith("-") and word not in {"worktree"}:
            index += 1
            continue
        break
    return index + 1 < len(words) and words[index] == "worktree" and words[index + 1] == "add"


def _deny_raw_worktree_add(command: str) -> str | None:
    if _authorized("L9_WORKTREE_ADD_AUTHORIZED") or _is_wired_worktree_wrapper(command):
        return None
    if _is_raw_worktree_add(command):
        return (
            "shared-worktree isolation: raw git worktree add denied — "
            "the new folder has no .cursor links. Use "
            "ops/scripts/worktree_add_wired.sh or set "
            "L9_WORKTREE_ADD_AUTHORIZED=<reason>."
        )
    return None


#: git options that precede the subcommand and take a separate value.
_GIT_GLOBAL_WITH_ARG = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace"})


def _without_git_globals(segment: str) -> str:
    """``git -C <dir> -c k=v checkout x`` as ``git checkout x``.

    Every matcher below expects the subcommand right after ``git``, so before
    this a ``git -C <repo> checkout|reset|revert|add -A`` slipped past the whole
    gate (found while fixing #971). Global options never change which
    subcommand runs; the repository they name is resolved separately.
    """
    import shlex

    words = segment_words(segment)
    head = 0
    while head < len(words) and "=" in words[head] and not words[head].startswith("-"):
        head += 1
    if head >= len(words) or PurePosixPath(words[head]).name != "git":
        return segment
    index = head + 1
    while index < len(words) and words[index].startswith("-"):
        word = words[index]
        index += 2 if word in _GIT_GLOBAL_WITH_ARG else 1
    if index == head + 1:
        return segment
    return shlex.join([*words[: head + 1], *words[index:]])


# --- GV2-04: disposable scratch clones under the system temporary directory ---

#: ``git worktree add`` options that consume the following word.
_WORKTREE_ADD_VALUED = frozenset({"-b", "-B", "--reason"})
#: git global options naming the repository through a separate value.
_GIT_REPO_OPTIONS = frozenset({"--git-dir", "--work-tree"})
_DYNAMIC_CHARS = frozenset("$`*?[]{}~")
#: A git environment assignment anywhere in the command (prefix, ``export``,
#: ``env``): git reads the repository from GIT_DIR / GIT_WORK_TREE /
#: GIT_COMMON_DIR and friends, so a scratch cwd says nothing about the target.
_GIT_ENV_ASSIGNMENT = re.compile(r"(?<![A-Za-z0-9_])GIT_[A-Za-z0-9_]*=")
#: Inherited variables that relocate the repository git operates on.
_GIT_REPO_ENV = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR")
#: ``-c`` keys that relocate the work tree.
_GIT_REPO_CONFIG = re.compile(r"^core\.worktree=", re.I)


def _scratch_root() -> Path | None:
    """``realpath`` of the system temporary directory, or None if unusable."""
    try:
        temp = Path(os.path.realpath(tempfile.gettempdir()))
    except (OSError, ValueError):
        return None
    # A temporary directory of "/" would make every path scratch: fail closed.
    if temp == Path(temp.anchor):
        return None
    return temp


def _resolve_static(value: str, base: Path) -> Path | None:
    """``realpath`` of a literal path word relative to *base*, else None."""
    if not value or any(ch in _DYNAMIC_CHARS for ch in value):
        return None
    try:
        return Path(os.path.realpath(base / value))
    except (OSError, ValueError):
        return None


def _strictly_inside(path: Path | None, scratch: Path) -> bool:
    return path is not None and path != scratch and scratch in path.parents


def _git_words(segment: str) -> tuple[list[str], int] | None:
    """Words of a git segment and the index of its subcommand, else None."""
    words = segment_words(segment)
    head = 0
    while head < len(words) and "=" in words[head] and not words[head].startswith(("-", "/")):
        head += 1
    if head >= len(words) or PurePosixPath(words[head]).name != "git":
        return None
    index = head + 1
    while index < len(words) and words[index].startswith("-"):
        index += 2 if words[index] in _GIT_GLOBAL_WITH_ARG else 1
    return words, index


#: `git init` options that take the next word as their value.
_INIT_VALUED = frozenset(
    {"-b", "--initial-branch", "--template", "--separate-git-dir", "--object-format", "--shared"}
)


def _fresh_repository_segments(
    pairs: list[tuple[str, Path | None]],
) -> set[tuple[str, Path]]:
    """(segment, directory) pairs that run in a repository an earlier ``git init`` of the
    same command creates where nothing exists yet (lane GATE-EFFECT).

    Such a repository holds no work but what the command itself puts there, so its dirt is
    its own: before this, the directory did not exist when the hook ran, ``git_toplevel``
    found nothing, and the segment was judged by the session checkout's dirt (witness: a
    `git checkout` in a scratch repository this command had just made was refused as a
    branch switch in the lane worktree). A directory that already exists is judged as
    before; `git init` re-initialises an existing repository without emptying it."""
    created: set[Path] = set()
    fresh: set[tuple[str, Path]] = set()
    #: Paths an earlier command names (``ln -s <protected> <path>``, ``mv``, ``cp``): what
    #: ``git init`` later finds there was not made by it, so it is not a fresh repository.
    named: set[Path] = set()
    for segment, directory in pairs:
        if directory is None:
            continue
        here = Path(os.path.normpath(directory))
        parsed = _git_words(segment)
        if parsed is None:
            words = segment_words(segment)
            if words and PurePosixPath(words[0]).name != "mkdir":
                for word in words[1:]:
                    if word.startswith("-") or not _STATIC_DIR.match(word):
                        continue
                    written = Path(word)
                    named.add(
                        Path(os.path.normpath(written if written.is_absolute() else here / written))
                    )
            continue
        words, index = parsed
        # --git-dir / --work-tree / -c core.worktree / a GIT_* assignment point the segment
        # at another work tree.
        redirected = (
            bool(_repo_option_paths(words, index, here))
            or bool(_GIT_ENV_ASSIGNMENT.search(segment))
            or any(
                (word == "-c" and i + 1 < index and _GIT_REPO_CONFIG.match(words[i + 1]))
                or (word.startswith("-c") and _GIT_REPO_CONFIG.match(word[2:]))
                for i, word in enumerate(words[:index])
            )
        )
        if here in created and not redirected:
            fresh.add((segment, directory))
        if index >= len(words) or words[index] != "init":
            continue
        operands: list[str] = []
        rest = words[index + 1 :]
        skip = False
        for word in rest:
            if skip:
                skip = False
                continue
            if word in _INIT_VALUED:
                skip = True
                continue
            if not word.startswith("-"):
                operands.append(word)
        target = here
        if operands:
            written = Path(operands[0])
            if not _STATIC_DIR.match(operands[0]):
                continue
            target = Path(os.path.normpath(written if written.is_absolute() else here / written))
        if not target.exists() and not target.is_symlink() and target not in named:
            created.add(target)
    return fresh


#: A directory operand the gate can pin: no expansion, glob or quoting left in it.
_STATIC_DIR = re.compile(r"^[^\s$`'\"\\*?\[\]{}~]+$")


def _repo_option_paths(words: list[str], stop: int, base: Path) -> list[Path | None]:
    """Resolved ``--git-dir`` / ``--work-tree`` values before the subcommand."""
    found: list[Path | None] = []
    index = 0
    while index < stop:
        word = words[index]
        if word in _GIT_REPO_OPTIONS:
            value = words[index + 1] if index + 1 < len(words) else ""
            found.append(_resolve_static(value, base))
            index += 2
            continue
        for option in _GIT_REPO_OPTIONS:
            if word.startswith(option + "="):
                found.append(_resolve_static(word.split("=", 1)[1], base))
        index += 1
    return found


def _worktree_add_path(words: list[str], subcommand: int) -> str | None:
    """The ``<path>`` operand of ``git ... worktree add``, else None."""
    if words[subcommand : subcommand + 2] != ["worktree", "add"]:
        return None
    index = subcommand + 2
    while index < len(words):
        word = words[index]
        if word == "--":
            return words[index + 1] if index + 1 < len(words) else None
        if word in _WORKTREE_ADD_VALUED:
            index += 2
            continue
        if word.startswith("-"):
            index += 1
            continue
        return word
    return None


def _segment_targets_scratch(segment: str, directory: Path | None) -> bool:
    """True when *segment*, run in *directory*, only touches scratch clones.

    The repository's top level (and any ``--git-dir`` / ``--work-tree``) must
    resolve strictly inside the system temporary directory; for
    ``worktree add`` the new path must too. Unknown means not exempt.
    """
    scratch = _scratch_root()
    if scratch is None or directory is None:
        return False
    # Every repository-locating input must be judged; ones this module does not
    # resolve (environment, core.worktree) make the segment not exempt.
    if _GIT_ENV_ASSIGNMENT.search(segment) or any(os.environ.get(k) for k in _GIT_REPO_ENV):
        return False
    parsed = _git_words(segment)
    if parsed is None:
        return False
    words, subcommand = parsed
    if subcommand >= len(words):
        return False
    if any(
        words[i] == "-c" and i + 1 < subcommand and _GIT_REPO_CONFIG.match(words[i + 1])
        for i in range(subcommand)
    ):
        return False
    try:
        base = Path(os.path.realpath(directory))
    except (OSError, ValueError):
        return False
    if not base.is_dir():
        return False
    top = git_toplevel(base)
    if top is None:
        return False
    candidates: list[Path | None] = [
        Path(os.path.realpath(top)),
        *_repo_option_paths(words, subcommand, base),
    ]
    if words[subcommand] == "worktree":
        new_path = _worktree_add_path(words, subcommand)
        if new_path is None:
            return False
        candidates.append(_resolve_static(new_path, base))
    return all(_strictly_inside(path, scratch) for path in candidates)


def _deny_shared_git(
    command: str,
    *,
    dirty: bool,
    scratch: bool = False,
    switch_dirty: bool | None = None,
) -> str | None:
    # `switch_dirty` is the tree's dirt for the branch-switch rule alone, which
    # disregards untracked `.l9/` runtime state (#1219); None means `dirty`.
    if switch_dirty is None:
        switch_dirty = dirty
    # Subcommand-position checks: only argv[1] can trigger revert/reset, so a
    # commit message like `git commit -m "mention git revert"` never matches.
    command = _without_git_globals(command)
    words = segment_words(command)
    subcommand = words[1] if len(words) > 1 else None
    if subcommand == "revert" and not _authorized("L9_GIT_REVERT_AUTHORIZED"):
        return (
            "shared-worktree isolation: git "
            "revert denied (destroyed in-flight commands/plan.md on 2026-08-12). "
            "Set L9_GIT_REVERT_AUTHORIZED=<reason> only after confirming the "
            "target commit has no foreign/out-of-scope paths, or use a "
            "dedicated git worktree per parallel agent."
        )
    if dirty and subcommand == "reset" and not _authorized("L9_GIT_RESET_AUTHORIZED"):
        return (
            "shared-worktree isolation: git reset denied while the worktree is "
            "dirty (wipes parallel agents dirty/untracked work). Use a git "
            "worktree, or set L9_GIT_RESET_AUTHORIZED=<reason>."
        )
    if (
        switch_dirty
        and not scratch
        and _is_branch_switch(command)
        and not _authorized("L9_GIT_SWITCH_AUTHORIZED")
    ):
        return (
            "shared-worktree isolation: branch checkout/switch denied while the "
            "worktree is dirty (2026-08-12 thrash wiped in-flight files). "
            "Use a dedicated worktree for parallel branches, or set "
            "L9_GIT_SWITCH_AUTHORIZED=<reason>."
        )
    if _is_diff_name_pipe_add(command) and not _authorized("L9_GIT_BROAD_ADD_AUTHORIZED"):
        return (
            "shared-worktree isolation: piping name-only diff into staging "
            "denied — that scoops parallel agents dirty files. Stage an explicit "
            "allowlist of paths you authored, or set L9_GIT_BROAD_ADD_AUTHORIZED=<reason>."
        )
    if (
        (
            _BROAD_ADD_SHORT.search(command)
            or _BROAD_ADD_LONG.search(command)
            or _BROAD_ADD_DOT.search(command)
        )
        and not _authorized("L9_GIT_BROAD_ADD_AUTHORIZED")
        and not _broad_add_is_pathspec_scoped(command)
    ):
        return (
            "shared-worktree isolation: broad staging (-A/--all/./-u without "
            "pathspecs) denied — scoops foreign dirty work on shared clones. "
            "Stage explicit paths, use a dedicated worktree, or set "
            "L9_GIT_BROAD_ADD_AUTHORIZED=<reason>."
        )
    return None


def _deny_never_lose_scratch(command: str, *, root: Path | None = None) -> str | None:
    if _GIT_CLEAN_FORCE.search(command) and not _authorized("L9_GIT_CLEAN_AUTHORIZED"):
        # Rule 49 used to deny every forced clean by flag alone. Under the
        # context-sensitive guardrail contract the target set decides: a clean
        # whose `git clean -nd` preflight lists only build output and caches
        # destroys nothing, while one that would take an untracked file nobody
        # can prove disposable still fails closed. git_guardrails runs that
        # preflight and returns the deny reason.
        return command_requires_human(command, root=root)
    if _TMP_HOLD_CREATE.search(command):
        return (
            "never-lose scratch: creating public-temp cg-*-hold* or *untracked-hold* "
            "denied. Park scratch via ops/scripts/scratch_hold.py "
            "(.l9/scratch-hold/)."
        )
    return None


def _git_command_segments(command: str) -> list[str]:
    """Segments that ARE git commands, including wrapper-nested ones.

    Heredoc bodies are stripped first (they are data, not commands); quoted
    spans are preserved, so a real ``bash -c 'git revert …'`` still surfaces
    via the wrapper descent.
    """
    segments: list[str] = []
    for segment in split_segments(strip_heredoc_bodies(command)):
        if segment_head(segment) == "git":
            segments.append(segment)
        for nested in wrapper_subcommands(segment):
            if segment_head(nested) == "git":
                segments.append(nested)
    return segments


def command_violates_worktree_isolation(command: str, *, root: Path | None = None) -> str | None:
    """Return deny reason if command is a known foreign-work destroyer."""
    if isolation_disabled() or not command.strip():
        return None
    sanitized = strip_heredoc_bodies(command)
    # #971/#961: a segment's dirt is the dirt of the repository it runs in. A
    # `cd <scratch clone> && git checkout --detach <sha>` was judged by the
    # session checkout's dirt and refused. Unknown targets keep the session root.
    targets: dict[str, list[Path | None]] = {}
    pairs = segments_with_directories(command, root)
    for segment, directory in pairs:
        if segment_head(segment) == "git":
            targets.setdefault(segment, []).append(directory)
    # An earlier `export GIT_DIR=…` anywhere moves every later segment: no exemption then.
    fresh = set() if _GIT_ENV_ASSIGNMENT.search(sanitized) else _fresh_repository_segments(pairs)
    dirt: dict[tuple[Path | None, bool], bool] = {}

    def dirty_for(segment: str, *, ignore_runtime_state: bool = False) -> bool:
        # The same text can run in several repositories; any dirty one counts.
        verdict = False
        for directory in targets.get(segment) or [root]:
            if directory is not None and (segment, directory) in fresh:
                continue  # a repository this command creates: no work but its own
            repo = root
            if directory is not None and directory != root:
                repo = git_toplevel(directory) or root
            key = (repo, ignore_runtime_state)
            if key not in dirt:
                dirt[key] = _working_tree_dirty(repo, ignore_runtime_state=ignore_runtime_state)
            verdict = verdict or dirt[key]
        return verdict

    # Never-lose scratch patterns (forced clean, public-temp hold creation) span
    # whole pipelines and match the sanitized full text; git-subcommand patterns
    # match per git segment so message text in unrelated segments can never trip
    # them. The diff-pipe scoop loop is inherently cross-segment and keeps the
    # full-text check.
    def scratch_for(segment: str) -> bool:
        # GV2-04: every directory this text runs in must be a scratch clone.
        # A segment with no resolved directory is never scratch, and a git
        # environment assignment anywhere in the command (an earlier
        # ``export GIT_DIR=...`` included) voids the exemption.
        if _GIT_ENV_ASSIGNMENT.search(sanitized):
            return False
        directories = targets.get(segment)
        if not directories:
            return False
        return all(_segment_targets_scratch(segment, d) for d in directories)

    exempt: set[str] = set()
    for segment in _git_command_segments(command):
        scratch = scratch_for(segment)
        if scratch:
            exempt.add(segment)
        reason = _deny_shared_git(
            segment,
            dirty=dirty_for(segment),
            scratch=scratch,
            switch_dirty=dirty_for(segment, ignore_runtime_state=True),
        )
        if reason:
            return reason
        if not scratch:
            reason = _deny_raw_worktree_add(segment)
            if reason:
                return reason
    # The whole-text net reads only the leading segment; it is that segment.
    leading = split_segments(sanitized)[:1]
    if not (leading and leading[0] in exempt):
        reason = _deny_raw_worktree_add(sanitized)
        if reason:
            return reason
    if _is_diff_name_pipe_add(sanitized) and not _authorized("L9_GIT_BROAD_ADD_AUTHORIZED"):
        return (
            "shared-worktree isolation: piping name-only diff into staging "
            "denied — that scoops parallel agents dirty files. Stage an explicit "
            "allowlist of paths you authored, or set L9_GIT_BROAD_ADD_AUTHORIZED=<reason>."
        )
    return _deny_never_lose_scratch(sanitized, root=root)
