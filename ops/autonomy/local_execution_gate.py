#!/usr/bin/env python3
"""Deny mid-execution PR create until L4 release is authorized.

Also enforces shared-worktree isolation (scoop/revert/switch/reset of foreign
dirty files) via ``worktree_isolation_gate``.

``git`` and ``gh`` shell commands are EXEMPT from the *workflow* denials below
— publish-path, L4 phase, worktree isolation — see ``git_execution_exemption``.
The classifiers still report a raw publish, so a policy engine can say "you
bypassed `make pr`" after the fact; this gate no longer turns that report into
a blocked command.

Three planes answer before that exemption, so a git command can still earn a
denial: ``git_guardrails`` (destruction), ``verification_bypass_gate``
(skipping the hooks that verify a commit — contract
``l9-commit-verification-integrity``, declared in
``ops/config/commit-verification-contract.json``) and
``first_publication_gate`` (a ``git push`` / ``gh pr create`` that would be a
FIRST publication — a branch with no open PR — is denied outside ``make pr``;
advancing an open PR stays allowed; CANONICAL_LAW §6.2.8, audit R1).

That exemption is about workflow preference, not about destroying work, and it
is NOT a blanket allow of git: every shell command is first evaluated by
``git_guardrails`` (contract ``l9-context-sensitive-git-guardrails``), which
decides from the command's actual effect, target sensitivity, and provable
recoverability. Read-only git stays allowed unconditionally, a destructive
primitive over disposable state stays allowed, and only an unrecoverable
sensitive mutation is denied — to a human, not to a workflow phase.

Governed non-git commands and the MCP GitHub write tools are unaffected.

Claude Code PreToolUse adapter:
  environment/agents/adapters/claude-code/hooks/local_execution_gate_wrap.py

Cursor beforeShellExecution adapter:
  ops/hooks/l4-local-execution-gate-shell.sh

Both adapters resolve this file through ``ops/autonomy/resolve_execution_gate.py``.
Do not add a third path lookup. A missing gate or a crashed evaluation is a
deny, never an implicit allow.

Brain lives under ops/ per CANONICAL_LAW §2.1.

Escape hatches (human / ops only):
  L9_GIT_DESTRUCTIVE_AUTHORIZED=<reason>
  L9_LOCAL_PUSH_AUTHORIZED=<reason>
  L9_L4_LOCAL_AUTONOMY=0
  L9_GIT_REVERT_AUTHORIZED=<reason>
  L9_GIT_BROAD_ADD_AUTHORIZED=<reason>
  L9_GIT_SWITCH_AUTHORIZED=<reason>
  L9_GIT_RESET_AUTHORIZED=<reason>
  L9_WORKTREE_ISOLATION=0
  L9_VERIFY_BYPASS_AUTHORIZED=<reason>   (alias: L9_VERIFICATION_BYPASS_AUTHORIZED)
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from command_parse import (  # noqa: E402
    extract_named_roots,
    make_workspace_raw,
    resolve_literal_variables,
    segment_head,
    segment_words,
    split_segments,
    strip_heredoc_bodies,
    unwrap_command,
)
from first_publication_gate import first_publication_verdict  # noqa: E402
from git_execution_exemption import (  # noqa: E402
    SHELL_TOOL_NAMES,
    event_is_git_or_gh,
    payload_is_git_or_gh,
)
from git_guardrails import command_requires_human  # noqa: E402
from l4_local import release_allows_remote, workspace_from_event  # noqa: E402
from verification_bypass_gate import command_bypasses_verification  # noqa: E402
from worktree_isolation_gate import command_violates_worktree_isolation  # noqa: E402

#: git/gh forms that reach GitHub. `make` is NOT matched by regex here: see
#: MAKE_REMOTE_GOALS, because exact goal parsing avoids prefix false positives.
REMOTE_BASH_PATTERNS = (
    re.compile(r"\bgit\s+push\b", re.I),
    re.compile(r"\bgh\s+pr\s+create\b", re.I),
    re.compile(r"\bgh\s+pr\s+edit\b", re.I),
)

#: Makefile goals that perform remote mutation, matched as exact goal tokens.
MAKE_REMOTE_GOALS = frozenset({"pr", "push"})

DENY_MCP_TOOLS = {
    "mcp__github__create_pull_request",
    "mcp__github__push_files",
    "create_pull_request",
    "push_files",
}

# ---------------------------------------------------------------------------
# Publish-path classification vs enforcement (CANONICAL_LAW §6.2.4).
#
# Campaign first publish still prefers `PR_REMEDIATE=0 make pr` (checkers, then
# open). Remediator publish of an already-open PR is `make precommit-repo`
# then `git push` (rule 48 / skill l9-pr-remediation). Classifiers still *name*
# a raw git/gh publish so a policy engine can report it afterwards.
#
# Enforcement does not deny git/gh forms — including when they share a shell
# with `make precommit-repo`, `cd`, or a pipe. The all-git exemption cannot
# see those compounds, and treating them as a publish-path deny is what
# blocked remediator velocity (F-14). Effect stays with git_guardrails
# (force-push, hard-reset, protected-branch rewrite).
#
# Still workflow-denied at every phase: `make push`, MCP create_pull_request /
# push_files. Breakglass for those is a scoped expiring receipt
# (ops/autonomy/breakglass_receipt.py). A standing L9_PUBLISH_PATH_OVERRIDE
# string is inert.
# ---------------------------------------------------------------------------
RAW_PUBLISH_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bgit\s+push\b", re.I), "git push"),
    (re.compile(r"\bgh\s+pr\s+create\b", re.I), "gh pr create"),
    (re.compile(r"\bgh\s+pr\s+edit\b", re.I), "gh pr edit"),
)

#: Labels ``command_bypasses_publish_path`` returns for git/gh executables.
#: Workflow enforcement must not deny these (bare or compounded).
GIT_GH_PUBLISH_FORMS = frozenset({"git push", "gh pr create", "gh pr edit"})

#: Makefile goals that reach GitHub outside the sanctioned `pr` goal, matched
#: as exact goal tokens for the same reason as MAKE_REMOTE_GOALS.
MAKE_BYPASS_GOALS = frozenset({"push"})

# A leading `VAR=value` shell assignment. Anchored and non-nested: linear time.
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

# `make` options that consume a following argument, so that argument is never
# mistaken for the goal (`make -C /path pr`).
_MAKE_OPTS_WITH_ARG = frozenset(
    {"-C", "-f", "-j", "-l", "-o", "-W", "--directory", "--file", "--makefile", "--jobs"}
)


def make_goals(segment: str) -> tuple[str, ...]:
    """Every goal a `make` segment invokes, or () when it is not a make call.

    Deliberately a token scan, not a regex. Matching the real forms
    (``PR_REMEDIATE=0 make pr``, ``make -C /path pr``, ``make pr WS=…``) needs
    alternation under repetition, which is precisely the shape that backtracks
    exponentially (CodeQL py/redos, flagged on PR #168). This gate runs on every
    shell command an agent issues, so a hostile or merely long argument list must
    not be able to stall it: this scan is linear in the token count.

    Goals are exact tokens, which is the whole point: a regex for ``make pr``
    must not classify unrelated goal tokens as `pr`.

    All goals are returned, not just the first, so a caller asking "does this
    publish?" sees every explicit `pr` goal.
    """
    tokens = segment.split()
    index = 0
    while index < len(tokens) and ENV_ASSIGN_RE.match(tokens[index]):
        index += 1
    if index >= len(tokens) or PurePosixPath(tokens[index]).name != "make":
        return ()
    index += 1
    goals: list[str] = []
    while index < len(tokens):
        token = tokens[index]
        if token in _MAKE_OPTS_WITH_ARG:
            index += 2
            continue
        if token.startswith("-") or ENV_ASSIGN_RE.match(token):
            index += 1
            continue
        goals.append(token)
        index += 1
    return tuple(goals)


def _resolve_named_workspace(raw: str, root: Path) -> Path | None:
    """Existing git work tree named by WS=, or None (ignore the override)."""
    if any(ch in raw for ch in "$`()*?[]{}~"):
        return None
    try:
        candidate = Path(raw)
    except (OSError, ValueError):
        return None
    if not candidate.is_absolute():
        candidate = root / candidate
    try:
        candidate = candidate.resolve()
    except OSError:
        return None
    home = Path.home().resolve()
    if candidate in {home, home / ".cursor", home / ".claude"}:
        return None
    if not candidate.is_dir():
        return None
    toplevel = _git_out(candidate, "rev-parse", "--show-toplevel")
    return Path(toplevel) if toplevel else None


def command_make_workspace(command: str, root: Path) -> Path | None:
    """Workspace named by a make ``WS=`` / ``L9_L4_WORKSPACE=``, if valid."""
    # Every command the line runs, wrappers peeled (G35): `time make pr WS=…` names WS too.
    for text in unwrap_command(command).commands:
        raw = make_workspace_raw(text)
        if raw is None:
            continue
        resolved = _resolve_named_workspace(raw, root)
        if resolved is not None:
            return resolved
    return None


def _make_directory_raw(segment: str) -> str | None:
    """The directory a `make` segment names with ``-C`` / ``--directory``.

    A token scan for the same reason `make_goals` is one: alternation under
    repetition is the shape that backtracks exponentially, and this runs on
    every shell command an agent issues.
    """
    tokens = segment.split()
    index = 0
    while index < len(tokens) and ENV_ASSIGN_RE.match(tokens[index]):
        index += 1
    if index >= len(tokens) or PurePosixPath(tokens[index]).name != "make":
        return None
    index += 1
    while index < len(tokens):
        token = tokens[index]
        if token in {"-C", "--directory"}:
            if index + 1 < len(tokens):
                return tokens[index + 1].strip("\"'")
            return None
        if token.startswith("--directory="):
            return token.split("=", 1)[1].strip("\"'")
        if token.startswith("-C") and len(token) > 2:
            return token[2:].strip("\"'")
        index += 1
    return None


def command_make_directory(command: str, root: Path) -> Path | None:
    """Work tree named by `make -C <dir>`, if valid.

    Make runs with that directory as ``CURDIR``, and this repository's Makefile
    defaults ``WS ?= $(CURDIR)``, so ``-C`` names the tree the goal acts on as
    explicitly as ``WS=`` does -- and, like ``WS=``, it may name another
    repository. Resolving it is what makes the gate judge the tree Make will
    actually touch; authorization is unchanged, because the L4 receipt must
    still exist at the resolved root and bind its head SHA.
    """
    for text in unwrap_command(command).commands:
        raw = _make_directory_raw(text)
        if raw is None:
            continue
        if raw.startswith("~"):
            # The shell expands this before make sees it; a tilde is always
            # $HOME, unlike $VAR, whose value this gate cannot know.
            try:
                raw = str(Path(raw).expanduser())
            except RuntimeError:
                continue
        resolved = _resolve_named_workspace(raw, root)
        if resolved is not None:
            return resolved
    return None


# GNU make options that run no ordinary recipe: `-n` prints recipes, `-q` only
# reports whether targets are current. A recipe line starting with `+` or
# containing $(MAKE) would still run under both; the `pr` chain has neither
# (pinned by tests/ops/autonomy/test_publish_path_gate.py).
_MAKE_NO_EXEC_LONG = frozenset({"--just-print", "--dry-run", "--recon", "--question"})
_MAKE_NO_EXEC_SHORT = frozenset("nq")
# Short options whose argument may be attached (`-C/path`, `-j4`): the rest of a
# short-option group after one of these is that argument, not more flags.
_MAKE_SHORT_WITH_ARG = frozenset("CfIjloWE")


def _make_runs_no_recipes(segment: str) -> bool:
    """True when a `make` segment carries a dry-run or question option.

    Uses the same token scan as `make_goals`, so a word consumed by `-C`/`-f`
    is never read as a flag. `MAKEFLAGS=n` is deliberately not honoured: an
    environment-supplied flag is invisible to a reviewer and fails closed.
    """
    tokens = segment.split()
    index = 0
    while index < len(tokens) and ENV_ASSIGN_RE.match(tokens[index]):
        index += 1
    if index >= len(tokens) or PurePosixPath(tokens[index]).name != "make":
        return False
    index += 1
    while index < len(tokens):
        token = tokens[index]
        if token == "--":
            # GNU make reads every later word as a target or variable: a `-n`
            # after `--` is a goal named "-n", and the recipes still run.
            return False
        if token in _MAKE_OPTS_WITH_ARG:
            index += 2
            continue
        if token in _MAKE_NO_EXEC_LONG:
            return True
        if token.startswith("-") and not token.startswith("--"):
            for flag in token[1:]:
                if flag in _MAKE_NO_EXEC_SHORT:
                    return True
                if flag in _MAKE_SHORT_WITH_ARG:
                    break
        index += 1
    return False


def _make_gate_only(segment: str) -> bool:
    """True when a Make invocation deliberately suppresses publication.

    `OPEN_PR=0` stops before GitHub; `-n` / `-q` and their long forms run no
    recipe at all, so neither publishes.
    """
    return any(token == "OPEN_PR=0" for token in segment.split()) or _make_runs_no_recipes(segment)


def is_make_pr(segment: str) -> bool:
    """True when this segment invokes the publishing form of the `pr` goal.

    `OPEN_PR=0 make pr` is the direct, non-publishing diagnosis form. It still
    runs the reader wave but must not require an L4 release receipt or be
    classified as remote mutation.
    """
    return "pr" in make_goals(segment) and not _make_gate_only(segment)


PUBLISH_PATH_OVERRIDE_ENV = "L9_PUBLISH_PATH_OVERRIDE"


def _publish_path_override() -> str:
    """Return the grant reason only when a valid unexpired receipt is in force.

    The standing environment string is deliberately ignored: a session-wide
    paste must not widen the publish plane.
    """
    try:
        from breakglass_receipt import active_publish_path_reason
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.breakglass_receipt import active_publish_path_reason
    return active_publish_path_reason()


def _compound_stage_note(command: str) -> str:
    """Name that a compound command stopped before later stages ran."""
    if "&&" not in command and ";" not in command:
        return ""
    # #933: the gate judges the whole command before any stage runs, so an
    # earlier stage (e.g. `l4_local.py authorize-release`) has not taken effect
    # when a later one (`make pr`) is judged. Name the split; allow nothing new.
    return (
        " Refused stage of a compound command; later stages did not run."
        " The gate judges the whole command before any stage runs, so an earlier"
        " stage (such as `l4_local.py authorize-release`) has not taken effect yet:"
        " run that stage as its own call, then run the refused stage"
        " (such as the publish step) as its own call."
    )


def _publish_deny_reason(what: str) -> str:
    return (
        f"Publish path: `{what}` is not a sanctioned way to reach GitHub. "
        "Use `PR_REMEDIATE=0 make pr`, which runs the Makefile checkers and then "
        "pushes and opens the PR via ops/scripts/open_pr_after_gate.sh. "
        "Being L4 release_authorized does not permit a raw push — L4 governs WHEN, "
        "this governs HOW. Human/ops override: a scoped expiring receipt via "
        "ops/autonomy/breakglass_receipt.py "
        f"(standing {PUBLISH_PATH_OVERRIDE_ENV} is inert)."
    )


#: What a check reports for a wrapper it cannot read (G35): never "clean".
UNPARSEABLE_WRAPPER_LABEL = "unparseable command wrapper"


def _unparseable_wrapper_reason(problems: tuple[str, ...]) -> str:
    return (
        "GATE_WRAPPER_UNPARSEABLE: this command wraps another in a form the execution gate "
        f"cannot read ({'; '.join(problems)}), so it cannot tell what would run and refuses "
        "(fail closed). Run the wrapped command directly, or fix the quoting."
    )


def command_bypasses_publish_path(command: str) -> str | None:
    """Return the offending command form when it reaches GitHub outside `make pr`.

    Command-position scoped exactly like ``command_is_remote_mutation``: heredoc
    bodies are stripped and only segments whose head is the named tool count, so
    ``echo 'git push'`` is data, not a push. A segment containing `make pr` is
    the sanctioned path and is never reported.
    """
    unwrapped = unwrap_command(command)
    if unwrapped.unparseable:
        # Fail closed (G35): a wrapper this gate cannot read may carry a raw publish.
        return UNPARSEABLE_WRAPPER_LABEL
    for segment in unwrapped.commands:
        if is_make_pr(segment):
            continue
        head = segment_head(segment)
        if head is None:
            continue
        name = PurePosixPath(head).name
        if name == "make":
            bypass = MAKE_BYPASS_GOALS.intersection(make_goals(segment))
            if bypass:
                return f"make {sorted(bypass)[0]}"
            continue
        if name not in {"git", "gh"}:
            continue
        for pattern, label in RAW_PUBLISH_PATTERNS:
            if pattern.search(segment):
                return label
    return None


def command_has_make_remote(command: str) -> bool:
    """True when any segment invokes a Makefile remote goal (`pr` or `push`).

    Wrappers are peeled (G35); an unparseable wrapper counts as remote (fail closed).
    """
    unwrapped = unwrap_command(command)
    if unwrapped.unparseable:
        return True
    for segment in unwrapped.commands:
        goals = MAKE_REMOTE_GOALS.intersection(make_goals(segment))
        if "push" in goals:
            return True
        if "pr" in goals and not _make_gate_only(segment):
            return True
    return False


def publish_path_workflow_deny(command: str) -> str | None:
    """Workflow-plane publish deny, or None.

    git/gh forms stay reported by ``command_bypasses_publish_path`` and are
    not denied here — remediator ``make precommit-repo && git push`` and
    ``git push | tail`` must match bare ``git push``. Only non-git bypasses
    (`make push`) are denied. Override hands those to the L4 check.
    """
    if _publish_path_override():
        return None
    bypass = command_bypasses_publish_path(command)
    if bypass is None or bypass in GIT_GH_PUBLISH_FORMS:
        return None
    return _publish_deny_reason(bypass)


# ---------------------------------------------------------------------------
# Validation path: a whole-catalog pytest run belongs to CI, not to a chat turn.
#
# `make pr` is the designed local gate: it runs precommit once and selects
# pytest targets from the changed set (ops/scripts/select_pr_pytest_paths.py),
# so it finishes in seconds instead of ten minutes and picks the suites that own
# what was actually touched. Hand-picking directories is how a CI-only failure
# gets missed — the swallowed-failure ratchet lives in ops/scripts/tests/ while
# the neighbouring tests/ops/scripts/ looks like the obvious place.
#
# Only UNSCOPED runs are denied. `pytest path/to/test_x.py` stays allowed: a
# targeted run is legitimate debugging and is the fast half of the loop.
#
# Breakglass is human/ops only: L9_FULL_PYTEST_AUTHORIZED=<reason>.
# ---------------------------------------------------------------------------
FULL_PYTEST_OVERRIDE_ENV = "L9_FULL_PYTEST_AUTHORIZED"
REMEDIATOR_ENV = "L9_REMEDIATOR"

#: Makefile goals that run the reader wave / ceremony publish. Remediator
#: verify is ``make precommit-repo`` and must not invoke these.
MAKE_CEREMONY_WAVE_GOALS = frozenset({"pr", "pr-full"})

#: Makefile goals that run the whole Python catalog.
MAKE_FULL_CATALOG_GOALS = frozenset({"test", "pr-full"})

#: `pytest`, or a path whose final component is exactly `pytest`. Anchored at
#: both ends so a directory merely *named* like pytest cannot pass: CI runs
#: under `/tmp/pytest-of-<user>/pytest-<n>/`, and an unanchored match there
#: turned `cd <tmpdir> && make pr` into a bogus catalog run.
_PYTEST_EXEC_RE = re.compile(r"(?:\S*/)?pytest", re.I).fullmatch
_PYTHON_EXEC_RE = re.compile(r"(?:\S*/)?python[0-9.]*", re.I).fullmatch
_ASSIGNMENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=\S*").fullmatch

#: Prefixes that run the following words as their own command, unchanged.
_TRANSPARENT_WRAPPERS = frozenset({"command", "env", "exec", "nohup", "sudo", "time"})

#: `<tool> run <command>` forms. `uv run pytest` is the house style here.
_RUNNER_WRAPPERS = frozenset({"hatch", "pdm", "pipenv", "poetry", "uv"})

#: Short options that consume the next token: `-n auto`, `-p no:cacheprovider`,
#: `-k expr`, `-m expr`. Long options carry their value with `=`.
_OPTIONS_TAKING_A_VALUE = frozenset({"-n", "-p", "-k", "-m", "-o", "-c", "--rootdir"})


def _pytest_argv(segment: str) -> list[str] | None:
    """Return pytest's own argv when SEGMENT invokes pytest, else ``None``.

    Only the command word counts. A `pytest`-shaped component elsewhere in the
    line is an argument, not an invocation — `cd /tmp/pytest-of-x/run && make pr`
    runs make.
    """

    tokens = segment.split()
    index = 0
    while index < len(tokens):
        word = tokens[index]
        if _ASSIGNMENT_RE(word) or word in _TRANSPARENT_WRAPPERS:
            index += 1
            continue
        if word in _RUNNER_WRAPPERS and tokens[index + 1 : index + 2] == ["run"]:
            index += 2
            while index < len(tokens) and tokens[index].startswith("-"):
                index += 1
            continue
        break
    if index >= len(tokens):
        return None
    word = tokens[index]
    rest = tokens[index + 1 :]
    if _PYTEST_EXEC_RE(word):
        return rest
    if _PYTHON_EXEC_RE(word) and rest[:1] == ["-m"] and len(rest) > 1 and _PYTEST_EXEC_RE(rest[1]):
        return rest[2:]
    return None


def _positional_targets(argv: list[str]) -> list[str]:
    """The paths in ARGV, with options and the values they consume removed."""

    targets: list[str] = []
    skip_next = False
    for token in argv:
        if skip_next:
            skip_next = False
            continue
        if token.startswith("-"):
            if token in _OPTIONS_TAKING_A_VALUE:
                skip_next = True
            continue
        if token in {"|", "&&", "||", ";", ")", "("}:
            break
        targets.append(token)
    return targets


def command_runs_unscoped_pytest(command: str) -> str | None:
    """Return the offending form when a command runs the whole test catalog.

    Unscoped means: no positional target at all, or the target is the repository
    root (`.` / `./`). Either collects every test in the tree.

    Every command the line runs is read, with its wrappers peeled (G35):
    `(time make test)`, `env FOO=1 make test`, `bash -c "make test"`. A wrapper this
    gate cannot read is treated as running the catalog (fail closed).
    """

    unwrapped = unwrap_command(command)
    if unwrapped.unparseable:
        return f"{UNPARSEABLE_WRAPPER_LABEL} ({unwrapped.unparseable[0]})"
    for segment in unwrapped.commands:
        text = segment.strip()
        if not text:
            continue
        goals = make_goals(text)
        hit = MAKE_FULL_CATALOG_GOALS.intersection(goals)
        if hit:
            return f"make {sorted(hit)[0]}"
        argv = _pytest_argv(text)
        if argv is None:
            continue
        targets = _positional_targets(argv)
        if not targets:
            return "pytest with no target"
        if any(target in {".", "./"} for target in targets):
            return "pytest ."
    return None


def _full_pytest_deny_reason(what: str) -> str:
    return (
        f"Validation path: `{what}` runs the whole test catalog, which belongs to CI, "
        "not to a chat turn. Campaign/feature local quality is `make pr` "
        "(changed-file precommit plus scoped pytest). Remediator local verify is "
        "`L9_REMEDIATOR=1 make precommit-repo` — never the reader wave. A targeted run "
        "(`pytest path/to/test_x.py`) is still allowed for debugging. "
        f"Human/ops override: {FULL_PYTEST_OVERRIDE_ENV}=<reason>."
    )


_REMEDIATOR_TRUE = frozenset({"1", "true", "yes"})
_LEADING_ASSIGN = re.compile(r"\A(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(\S+)\s+")


def remediator_env_active(command: str = "") -> bool:
    if os.environ.get(REMEDIATOR_ENV, "").strip().lower() in _REMEDIATOR_TRUE:
        return True
    # The whole line, then every command it runs with wrappers peeled (G35):
    # `env L9_REMEDIATOR=1 make pr` sets it as surely as a leading assignment.
    for text in (command, *unwrap_command(command).commands):
        rest = text.lstrip()
        while True:
            match = _LEADING_ASSIGN.match(rest)
            if match is None:
                break
            if (
                match.group(1) == REMEDIATOR_ENV
                and match.group(2).strip("'\"").lower() in _REMEDIATOR_TRUE
            ):
                return True
            rest = rest[match.end() :]
    return False


def command_runs_reader_wave(command: str) -> str | None:
    """Return the ceremony form when a command would start ``run_pr_gate.sh``.

    Wrappers are peeled (G35); an unparseable wrapper is treated as starting it.
    """
    unwrapped = unwrap_command(command)
    if unwrapped.unparseable:
        return UNPARSEABLE_WRAPPER_LABEL
    for segment in unwrapped.commands:
        goals = make_goals(segment)
        hit = MAKE_CEREMONY_WAVE_GOALS.intersection(goals)
        if hit:
            return f"make {sorted(hit)[0]}"
        if "run_pr_gate.sh" in segment:
            return "run_pr_gate.sh"
    return None


def _remediator_wave_deny_reason(what: str) -> str:
    return (
        f"Remediator path: `{what}` runs the reader wave (pytest, projection, wiring). "
        "Local verify is `L9_REMEDIATOR=1 PR_BASE=origin/main make precommit-repo`. "
        "Unset L9_REMEDIATOR only for campaign/feature `make pr`."
    )


def command_is_remote_mutation(command: str) -> bool:
    """Detect remote mutation in command text only (heredoc data is excluded).

    Matching is command-position scoped: a segment only counts when its head
    is the tool the pattern names (git/gh/make). Quoted spans are preserved,
    so ``bash -c 'git push …'`` still matches via the wrapper descent.
    ``echo 'git push'`` and other data segments never match. Residual accepted:
    ``ssh host 'git push'`` / ``sudo git push`` heads are not pattern targets.

    A `make` segment is classified by its goals, not by a regex over the text.
    Exact token parsing prevents unrelated Make goals from being treated as
    the sanctioned `pr` publication goal.

    Every command the line runs is read with its wrappers peeled (G35); an
    unparseable wrapper counts as remote mutation (fail closed).
    """
    unwrapped = unwrap_command(command)
    if unwrapped.unparseable:
        return True
    for segment in unwrapped.commands:
        head = segment_head(segment)
        if head is None:
            continue
        name = PurePosixPath(head).name
        if name == "make":
            goals = MAKE_REMOTE_GOALS.intersection(make_goals(segment))
            if "push" in goals or ("pr" in goals and not _make_gate_only(segment)):
                return True
            continue
        if name not in {"git", "gh"}:
            continue
        if any(pattern.search(segment) for pattern in REMOTE_BASH_PATTERNS):
            return True
    return False


def _repo_root_from_path(path: str) -> Path | None:
    """Resolve a named path to its git repo root (symlinks resolved).

    Fails closed: only an existing directory inside a git work tree qualifies.
    """
    try:
        candidate = Path(path).resolve()
    except OSError:
        return None
    if not candidate.is_dir():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(candidate), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    top = Path(proc.stdout.strip())
    return top if top.is_dir() else None


def evaluate(tool_name: str, tool_input: dict[str, Any], *, root: Path) -> str | None:
    """Return deny reason or None if allowed. Compound commands name the stop."""
    reason = _evaluate(tool_name, tool_input, root=root)
    if not reason:
        return None
    command = str(tool_input.get("command") or tool_input.get("cmd") or "")
    note = _compound_stage_note(command)
    if note and note not in reason:
        return reason + note
    return reason


def _evaluate(tool_name: str, tool_input: dict[str, Any], *, root: Path) -> str | None:
    """Return deny reason or None if allowed.

    Workspace resolution: when the command explicitly names repo paths
    (``git -C <path>`` / ``cd <path>``), EVERY named root must hold a valid L4
    release receipt — otherwise the session-root check applies unchanged.
    Dynamic path tokens never widen the gate (extract_named_roots ignores
    them), so unknown targets stay fail-closed.

    Order matters. The context-sensitive guardrail plane runs FIRST on every
    shell command: it is the one denial a git command can still earn, and it
    earns it from the effect it would actually have, never from its name. Only
    then does the git/gh exemption short-circuit the workflow plane, so no
    state lookup, phase check, or authorization lookup can deny a git command
    that destroys nothing.
    """
    if tool_name in SHELL_TOOL_NAMES:
        raw_command = str(tool_input.get("command") or tool_input.get("cmd") or "")
        guardrail = command_requires_human(raw_command, root=root)
        if guardrail:
            return guardrail
        # Verification-bypass runs with the guardrail plane, before the git/gh
        # exemption: a git command is exempt from workflow denials, never from
        # suppressing the verification it would otherwise have to pass. Skipping
        # a hook destroys nothing, so the guardrails' effect taxonomy cannot see
        # it; it is nonetheless a denial a git command can earn.
        bypass = command_bypasses_verification(raw_command)
        if bypass:
            return bypass
        # Publication plane, also before the exemption: a first publication is
        # an effect (a branch reaches GitHub with none of the checkers run),
        # and it is the one workflow question a raw git command still answers.
        publication = first_publication_verdict(raw_command, root=root)
        if publication:
            return publication
        queued = queued_push_verdict(raw_command, root=root)
        if queued:
            return queued

    if event_is_git_or_gh(tool_name, tool_input):
        return None

    if tool_name in DENY_MCP_TOOLS or tool_name.endswith("create_pull_request"):
        # An MCP push/PR call can never be the sanctioned publish path — it does
        # not run the Makefile checkers — so it is denied regardless of L4 phase.
        if not _publish_path_override():
            return _publish_deny_reason(tool_name)
        allowed, reason = release_allows_remote(root, record=True)
        return None if allowed else reason

    if tool_name in SHELL_TOOL_NAMES:
        command = str(tool_input.get("command") or tool_input.get("cmd") or "")
        iso = command_violates_worktree_isolation(command, root=root)
        if iso:
            return iso
        unparseable = unwrap_command(command).unparseable
        if unparseable:
            return _unparseable_wrapper_reason(unparseable)
        deny = publish_path_workflow_deny(command)
        if deny:
            return deny
        catalog = command_runs_unscoped_pytest(command)
        if catalog and not os.environ.get(FULL_PYTEST_OVERRIDE_ENV, "").strip():
            return _full_pytest_deny_reason(catalog)
        if remediator_env_active(command):
            wave = command_runs_reader_wave(command)
            if wave:
                return _remediator_wave_deny_reason(wave)
        if not command_is_remote_mutation(command):
            return None
        if not command_has_make_remote(command):
            return None
        unresolved = unresolved_publish_workspace(command)
        if unresolved is not None:
            return _unresolved_workspace_reason(unresolved)
        named_roots = extract_named_roots(command)
        if named_roots:
            resolved = [_repo_root_from_path(path) for path in named_roots]
            if any(item is None for item in resolved):
                return (
                    "L4 named root could not be resolved to a git repository; "
                    "fail-closed on unresolved remote-mutation targets"
                )
            if all(release_allows_remote(item, record=True)[0] for item in resolved):  # type: ignore[union-attr]
                return None
            denied = next(
                item
                for item in resolved
                if item is not None and not release_allows_remote(item, record=True)[0]
            )
            _, reason = release_allows_remote(denied, record=True)
            return reason
        allowed, reason = release_allows_remote(root, record=True)
        return None if allowed else reason
    return None


def _guardrail_from_payload(raw: str) -> str | None:
    """Guardrail verdict for a raw hook payload. Never raises.

    The git/gh exemption answers before the event is parsed, so the guardrail
    has to answer there too — otherwise a destructive git command would be
    waved through by the exemption before any policy ran.

    It resolves the root the same way ``main_claude``'s later ``evaluate`` call
    does. Answering first is only safe while both answer about the same
    checkout: this pre-check ran on the *reported* workspace while the main path
    applied ``effective_root``, and in a cloud container that reported workspace
    is ``/home/user`` — many clones side by side, itself no repository.
    ``LiveProbe`` then ran ``git -C /home/user status --porcelain``, got exit
    128, and every command whose classification needs the dirty set failed
    closed on I017 before the corrected root was ever computed.

    That denied `cd <repo> && git checkout <existing-branch>` unconditionally on
    this surface — not because switching branches was risky, but because the
    probe could not run. `git checkout -b` stayed allowed throughout (a new
    branch off HEAD clobbers nothing, so it never consults the dirty set), which
    is why the failure looked intermittent rather than total. It is the same
    defect the ``evaluate`` call below already carries a comment about, one
    plane earlier.
    """
    try:
        event = json.loads(raw)
    except (json.JSONDecodeError, ValueError, TypeError):
        return None
    if not isinstance(event, dict):
        return None
    tool_name = str(event.get("tool_name") or event.get("toolName") or "")
    if tool_name and tool_name not in SHELL_TOOL_NAMES:
        return None
    command = str(event.get("command") or event.get("full_command") or "")
    if not command:
        tool_input = event.get("tool_input") or event.get("toolInput") or {}
        if isinstance(tool_input, dict):
            command = str(tool_input.get("command") or tool_input.get("cmd") or "")
    if not command.strip():
        return None
    # Broad by design; the handler below carries the reason.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        root = workspace_from_event(event)
        if root is not None:
            root = effective_root(resolve_pwd_workspace(command, event), root)
    except Exception:  # noqa: BLE001 - an unresolvable workspace is not a verdict
        root = None
    return command_requires_human(command, root=root)


def _command_from_payload(raw: str) -> str | None:
    """Shell command carried by a raw hook payload, or None. Never raises."""
    try:
        event = json.loads(raw)
    except (json.JSONDecodeError, ValueError, TypeError):
        return None
    if not isinstance(event, dict):
        return None
    tool_name = str(event.get("tool_name") or event.get("toolName") or "")
    if tool_name and tool_name not in SHELL_TOOL_NAMES:
        return None
    command = str(event.get("command") or event.get("full_command") or "")
    if not command:
        tool_input = event.get("tool_input") or event.get("toolInput") or {}
        if isinstance(tool_input, dict):
            command = str(tool_input.get("command") or tool_input.get("cmd") or "")
    return command or None


def _first_publication_from_payload(raw: str) -> str | None:
    """Publication-plane verdict for a raw hook payload.

    Answers only when the git/gh exemption would otherwise short-circuit the
    event before ``evaluate`` sees it (``payload_is_git_or_gh``); a compound
    command that is not all-git reaches ``_evaluate``, which asks the same
    question once. Fails closed: a fault while deciding about a command that
    names a publication is a denial, never an allow (F-11).
    """
    command = _command_from_payload(raw)
    if not command or not command.strip():
        return None
    # Broad by design; the handler below carries the reason.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        event = json.loads(raw)
        root: Path | None = workspace_from_event(event) if isinstance(event, dict) else None
        if root is not None:
            root = effective_root(resolve_pwd_workspace(command, event), root)
    except Exception:  # noqa: BLE001 - an unresolvable workspace is undeterminable state
        root = None
    try:
        return first_publication_verdict(command, root=root) or queued_push_verdict(
            command, root=root
        )
    except Exception as exc:  # noqa: BLE001 - security boundary: deny on any fault
        _fail_closed_note(exc)
        return INTERNAL_EVALUATION_ERROR


def _queue_membership(slug: str, branch: str) -> tuple[int, str]:
    """Run the one membership command (``ops/autonomy/queue_membership.py``). Never raises."""
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [
                sys.executable,
                str(_HERE / "queue_membership.py"),
                "--repo",
                slug,
                "--branch",
                branch,
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, f"queue_membership.py could not run ({exc})"
    lines = (proc.stdout or proc.stderr or "").strip().splitlines()
    return proc.returncode, lines[-1] if lines else f"queue_membership.py exited {proc.returncode}"


#: ``git push`` flags that update every branch at once (a queued PR's head among them).
_QUEUE_WHOLE_REPO_PUSH = frozenset({"--all", "--mirror", "--branches"})
#: ``git push`` options that consume the next word when written without ``=``.
_QUEUE_PUSH_OPTS_WITH_ARG = frozenset(
    {"-o", "--push-option", "--receive-pack", "--exec", "--signed", "--recurse-submodules"}
)


def _queue_push_targets(args: list[str], remotes: set[str]) -> list[tuple[str, str | None]]:
    """``(remote, branch)`` for every remote branch a ``git push`` argument list updates or deletes.

    ``branch`` None means "the branch git's push config picks" (no refspec), and ``"*"`` means
    every branch (``--all``/``--mirror``/``--branches``). Deletes count (``:<b>``, ``--delete``,
    ``-d``): deleting a queued PR's head ejects it too. ``--repo=<remote>`` names the remote. A
    dry run updates nothing.
    """
    positional: list[str] = []
    repo_option = ""
    whole = False
    index = 0
    while index < len(args):
        arg = args[index]
        base, has_value, value = arg.partition("=")
        if base in {"-n", "--dry-run"}:
            return []
        if base in _QUEUE_WHOLE_REPO_PUSH:
            whole = True
        elif base == "--repo":
            if not has_value:
                value = args[index + 1] if index + 1 < len(args) else ""
                index += 1
            repo_option = value
        elif arg == "--":
            positional.extend(args[index + 1 :])
            break
        elif arg.startswith("-"):
            if base in _QUEUE_PUSH_OPTS_WITH_ARG and not has_value:
                index += 1
        else:
            positional.append(arg)
        index += 1
    if repo_option and (not positional or positional[0] not in remotes):
        # `--repo=<remote>` names the remote; every positional is then a refspec.
        remote, refspecs = repo_option, positional
    else:
        remote = positional[0] if positional else "origin"
        refspecs = positional[1:]
    if whole:
        return [(remote, "*")]
    if not refspecs:
        return [(remote, None)]
    targets: list[tuple[str, str | None]] = []
    for refspec in refspecs:
        text = refspec[1:] if refspec.startswith("+") else refspec
        dst = text.split(":", 1)[1] if ":" in text else text
        dst = dst.removeprefix("refs/heads/")
        if dst:
            targets.append((remote, dst))
    return targets


def queued_push_verdict(command: str, *, root: Path | None) -> str | None:
    """Deny a raw ``git push`` that updates or deletes the head branch of an enqueued open PR.

    MQ-E-LIVE, GATE CHANGE owner-approved 2026-12-02: no one pushes to a PR while it is
    enqueued (a push ejects the entry). Pushes are read two ways and both are judged: the
    first-publication parser (``cd``, aliases, repository selectors) and every command the G35
    unwrap peels (``time``/``env``/``nohup``/``timeout``/``bash -c`` …), whose ``git push``
    arguments are read for updates, deletes, ``--repo`` and whole-repo flags. A repository with
    no entry in ``ops/config/merge-queue.json`` is allowed with no network read. Otherwise the
    one membership command answers for every branch the push touches: 0 allows; 20 (queued)
    and every read failure deny. No override variable; every agent and surface.
    """
    if not command or not re.search(r"\bpush\b", command):
        return None
    from first_publication_gate import (  # noqa: PLC0415
        _bind_root,
        _git_invocation,
        _git_out,
        publication_forms,
    )
    from l4_local import current_branch  # noqa: PLC0415
    from merge_gate import QueueConfigError, load_merge_queues  # noqa: PLC0415
    from open_pr_probe import _HTTP_REMOTE, _SSH_REMOTE, repo_slug  # noqa: PLC0415

    what = "git push onto a possibly queued PR"
    unwrapped = unwrap_command(command)
    if unwrapped.unparseable:
        return f"BLOCKED ({what}): the command could not be unwrapped ({unwrapped.unparseable[0]})."
    # (push root, remote, branch | None | "*")
    targets: list[tuple[Path | None, str, str | None]] = []
    for form in publication_forms(command, root=root):
        if form.get("form") != "git push" or form.get("undeterminable"):
            continue
        push_root, _ = _bind_root(form, root)
        branch = "*" if form.get("whole_repo") else form.get("branch")
        targets.append((push_root, str(form.get("remote") or "origin"), branch))
    for segment in unwrapped.commands:
        words = segment_words(segment)
        start = 0
        while start < len(words) and "=" in words[start] and not words[start].startswith("-"):
            start += 1
        if start >= len(words) or Path(words[start]).name != "git":
            continue
        args, context = _git_invocation(words)
        if not args or args[0] != "push":
            continue
        push_root, _ = _bind_root(context, root)
        listing = _git_out(push_root, "remote") if push_root is not None else None
        remotes = set((listing or "").split())
        for remote, branch in _queue_push_targets(args[1:], remotes):
            targets.append((push_root, remote, branch))

    checked: set[tuple[str, str]] = set()
    try:
        listed = {repo for repo, _base in load_merge_queues()}
    except QueueConfigError as exc:
        listed = None
        queue_file_error = str(exc)
    for push_root, remote, branch in dict.fromkeys(targets):
        if push_root is None:
            return f"BLOCKED ({what}): the repository the push targets is unresolved."
        slug = repo_slug(push_root, remote)
        if slug is None:
            match = _SSH_REMOTE.match(remote) or _HTTP_REMOTE.match(remote)
            slug = match.group("slug") if match else None
        if slug is None:
            continue  # not a GitHub repository: no merge queue can hold its branch
        if listed is None:
            return f"BLOCKED ({what}): merge-queue file unreadable ({queue_file_error})."
        if slug.lower() not in listed:
            continue  # no queue base in this repository: no network read
        if branch == "*":
            return (
                f"BLOCKED ({what}): the push updates every branch of {slug}, which has a merge "
                "queue base; push the branch by name."
            )
        current = current_branch(push_root) or ""
        if branch and branch != "HEAD":
            branches = [branch]
        elif not current or current == "HEAD":
            continue  # a detached HEAD advances no PR branch
        elif branch == "HEAD":
            branches = [current]  # `HEAD` names the current branch on the remote
        else:
            # No refspec: git's push config picks the remote branch, which need not share
            # the local name (push.default=upstream, remote.<name>.push).
            if _git_out(push_root, "config", "--get-all", f"remote.{remote}.push"):
                return (
                    f"BLOCKED ({what}): remote.{remote}.push is configured, so the branch a "
                    "refspec-less push updates is not determinable here; name it explicitly."
                )
            branches = [current]
            upstream = _git_out(push_root, "config", "--get", f"branch.{current}.merge") or ""
            upstream = upstream.removeprefix("refs/heads/")
            if upstream and upstream not in branches:
                branches.append(upstream)
        for name in branches:
            if (slug, name) in checked:
                continue
            checked.add((slug, name))
            code, line = _queue_membership(slug, name)
            if code == 0:
                continue
            if code == 20:
                return (
                    f"BLOCKED (git push onto a queued PR): {line}. No one pushes to a PR while it "
                    "is enqueued: dequeue it through stack_safe_merge.py first, then push, then "
                    "re-audit at the new head (MQ-E-LIVE)."
                )
            return f"BLOCKED ({what}): {line} (exit {code}); unknown is never 'not queued'."
    return None


def _verification_bypass_from_payload(raw: str) -> str | None:
    """Verification-bypass verdict for a raw hook payload. Never raises.

    Must answer HERE, not only inside ``evaluate``. ``payload_is_git_or_gh``
    short-circuits before the event is parsed, so a plane wired only into
    ``evaluate`` never sees a git command — which is the entire class this one
    exists to catch. The destructive plane learned the same lesson; see
    ``_guardrail_from_payload``.
    """
    command = _command_from_payload(raw)
    if not command or not command.strip():
        return None
    return command_bypasses_verification(command)


def _deny_claude(reason: str) -> int:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    return 0


def _emit_cursor(permission: str, message: str | None = None) -> int:
    payload: dict[str, Any] = {"permission": permission}
    if message:
        payload["user_message"] = message
    print(json.dumps(payload))
    return 0


#: Denial reason used when the gate cannot complete a policy evaluation.
#: A caller sees a denial; stderr keeps the detail needed to diagnose it.
INTERNAL_EVALUATION_ERROR = (
    "INTERNAL_EVALUATION_ERROR: the execution gate could not complete a policy "
    "evaluation for this command, so it denied it. This is a gate fault, not a "
    "policy decision about the command. See the hook's stderr for the failure."
)


def _fail_closed_note(exc: BaseException) -> None:
    """Record why evaluation failed. Never the gate's decision channel."""
    print(
        f"local_execution_gate: evaluation failed ({type(exc).__name__}: {exc}); failing closed",
        file=sys.stderr,
    )


def main_claude() -> int:
    raw = sys.stdin.read()
    # The destructive-risk plane answers first, even for git: the exemption
    # below removes workflow denials, not the guardrail.
    guardrail = _guardrail_from_payload(raw)
    if guardrail:
        return _deny_claude(guardrail)
    bypass = _verification_bypass_from_payload(raw)
    if bypass:
        return _deny_claude(bypass)
    # Answered before parsing, and outside the fail-closed handler below: for a
    # git/gh command, execution permission must not depend on this gate being
    # able to evaluate anything at all — except a first publication, which is
    # the one effect the exemption must not wave through (§6.2.8).
    if payload_is_git_or_gh(raw):
        publication = _first_publication_from_payload(raw)
        if publication:
            return _deny_claude(publication)
        return 0
    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        # Deliberate and unchanged: an unparseable event is a malformed
        # invocation, not a failed evaluation, and a hook must not brick a
        # session over one. Everything past this point is security evaluation
        # and fails closed instead.
        return 0
    if not isinstance(event, dict):
        return 0
    try:
        tool_name = str(event.get("tool_name", ""))
        tool_input = event.get("tool_input") or {}
        if not isinstance(tool_input, dict):
            tool_input = {}
        # Same resolution main_cursor_shell() performs. Without it this surface
        # judged a `cd <worktree> && make pr` against the reported project root,
        # so the worktree's L4 receipt was never the one consulted and no
        # worktree could publish from Claude Code at all.
        command = str(tool_input.get("command") or tool_input.get("cmd") or "")
        root = workspace_from_event(event)
        if command:
            # The gate judges `WS="$PWD"` as the literal cwd; the shell still
            # runs the original command.
            resolved = resolve_pwd_workspace(command, event)
            if resolved != command:
                key = "command" if tool_input.get("command") else "cmd"
                tool_input = {**tool_input, key: resolved}
            root = effective_root(resolved, root)
        reason = evaluate(tool_name, tool_input, root=root)
    except Exception as exc:  # noqa: BLE001 - security boundary: deny on any fault
        # Workspace resolution, policy loading and command evaluation all land
        # here. Previously an exception propagated as a traceback and a non-zero
        # exit, which PreToolUse treats as non-blocking — a crash in a gate whose
        # whole purpose is to fail closed became an accidental permit (F-11).
        _fail_closed_note(exc)
        return _deny_claude(INTERNAL_EVALUATION_ERROR)
    if reason:
        return _deny_claude(reason)
    return 0


_LEADING_CD = re.compile(r"^\s*cd\s+(?P<path>\"[^\"]+\"|'[^']+'|[^\s;&|]+)")


def _git_out(cwd: Path, *args: str) -> str:
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(cwd), *args],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _common_dir(cwd: Path) -> Path | None:
    """Shared .git directory, identical across every worktree of one repository.

    `--git-common-dir` is reported relative to git's own cwd, which `-C` pins to
    `cwd`, so a relative answer must be resolved against `cwd` and not the
    interpreter's working directory.
    """
    out = _git_out(cwd, "rev-parse", "--git-common-dir")
    if not out:
        return None
    path = Path(out)
    if not path.is_absolute():
        path = cwd / path
    try:
        return path.resolve()
    except OSError:
        return None


def _origin_identity(cwd: Path) -> str | None:
    """Normalized `origin` remote, identical across clones of one repository.

    Two clones share no git directory, so `--git-common-dir` cannot relate them
    -- the remote they both publish to can. This fleet keeps the SSOT at
    `~/.cursor-governance` and consumer checkouts elsewhere, so `cd` between
    them is ordinary, and judging the second against the first's receipt was a
    gate that could never authorize the tree the command actually ran in.

    The spelling normalization lives in `ops.autonomy.publish_authority.normalize_origin`
    (one normalizer for the gate and the publish-route registry).
    """
    from ops.autonomy.publish_authority import normalize_origin

    return normalize_origin(_git_out(cwd, "config", "--get", "remote.origin.url"))


def _cd_target(command: str, root: Path) -> Path | None:
    """Directory a leading `cd` moves the shell into, or None."""
    match = _LEADING_CD.match(command)
    if not match:
        return None
    raw = match.group("path").strip("\"'")
    try:
        candidate = Path(os.path.expandvars(raw)).expanduser()
    except (OSError, ValueError):
        return None
    if not candidate.is_absolute():
        # A reported root is absolute, so a relative cd is relative to it.
        # Treating one as unresolvable judged `cd ../sibling && make pr`
        # against the session's checkout instead of the sibling's.
        candidate = root / candidate
    try:
        candidate = candidate.resolve()
    except OSError:
        return None
    return candidate if candidate.is_dir() else None


def _same_repository(root: Path, candidate: Path) -> bool:
    """Whether `candidate` is a work tree of the repository at `root`."""
    candidate_common = _common_dir(candidate)
    if candidate_common is None:
        return False
    root_common = _common_dir(root)
    if root_common is None:
        # Container root: accept any real work tree, reject a plain directory.
        return True
    if root_common == candidate_common:
        return True
    identity = _origin_identity(root)
    return identity is not None and identity == _origin_identity(candidate)


# A make `WS=` whose whole value is the shell's working directory. The hook
# payload reports that directory, so these exact forms can be read literally;
# every other expansion (including a single-quoted '$PWD', which the shell
# never expands) stays unresolvable. No nested repetition: linear time.
_PWD_WORKSPACE = re.compile(
    r"(?<![\w-])(?P<key>WS|L9_L4_WORKSPACE)="
    r"(?:\"\$PWD\"|\$PWD|\"\$\{PWD\}\"|\$\{PWD\}|\"\$\(pwd\)\"|\$\(pwd\)|\"`pwd`\"|`pwd`)"
    r"(?=[\s;&|)]|$)"
)
_DIR_CHANGERS = frozenset({"cd", "pushd", "popd"})
# Characters that make a WS= value something only the shell can resolve.
_DYNAMIC_PATH_CHARS = "$`()*?[]{}~"


def _event_cwd(event: dict[str, Any]) -> Path | None:
    """The shell's working directory as the hook payload reports it."""
    tool_input = event.get("tool_input") or {}
    for source in (tool_input if isinstance(tool_input, dict) else {}, event):
        raw = source.get("cwd")
        if not raw:
            continue
        try:
            path = Path(str(raw)).resolve()
        except OSError:
            continue
        if path.is_dir():
            return path
    return None


def _word_split_form(segment: str) -> str:
    """``segment`` as ``unwrap_command`` lists its word-split form, or itself."""
    try:
        return shlex.join(shlex.split(segment))
    except ValueError:
        return segment


def _first_command_word(text: str) -> str:
    """The command word of a segment, past grouping (`(`, `{`) and `NAME=val` prefixes."""
    words = text.split()
    index = 0
    while index < len(words):
        word = words[index].lstrip("({")
        if not word or ENV_ASSIGN_RE.match(word):
            index += 1
            continue
        return word
    return ""


def _shell_cwd(command: str, event: dict[str, Any]) -> Path | None:
    """Where `$PWD` points when the command's make segment runs, or None.

    Only a leading `cd` is followed. Any other directory change (a later `cd`,
    `pushd`, `popd`, a subshell `cd`) makes `$PWD` unknowable here.
    """
    base = _event_cwd(event) or workspace_from_event(event)
    # A directory change inside a wrapper (`(cd x && …)`, `bash -c 'cd x; …'`) moves a
    # shell this gate cannot follow, so $PWD is unknown there (G35, fail closed).
    # The first command word is read past `(`/`{` and leading `NAME=val` assignments:
    # `X=1 cd /x` changes directory as surely as `cd /x` (#1367 review 4768911337).
    outer = split_segments(strip_heredoc_bodies(command))
    # A top-level segment in its word-split form (`cd "/x"` -> `cd /x`) is still top level.
    top_level = {*outer, *(_word_split_form(segment) for segment in outer)}
    unwrapped = unwrap_command(command)
    if unwrapped.unparseable or any(
        _first_command_word(text) in _DIR_CHANGERS
        for text in unwrapped.commands
        if text not in top_level
    ):
        return None
    movers = [
        index
        for index, segment in enumerate(outer)
        if _first_command_word(segment) in _DIR_CHANGERS
    ]
    if not movers:
        return base
    if movers == [0]:
        return _cd_target(command, base)
    return None


def resolve_pwd_workspace(command: str, event: dict[str, Any]) -> str:
    """Rewrite `WS="$PWD"` (and its exact equivalents) to the literal shell cwd.

    `make -C "$GOV" pr WS="$PWD"` is the documented consumer publish form
    (rules/48). Without this the gate could not read the workspace, fell back
    to the -C checkout, and judged the governance clone's release receipt
    instead of the consumer's. The rewritten command is only what the gate
    evaluates; the shell still runs the original.

    A variable the same command assigned a literal (`S=/repo; make pr WS=$S`)
    is resolved first, by the shared ``resolve_literal_variables`` (#1417):
    without it the gate refused that WS= as dynamic. A variable assigned any
    other way stays unresolvable and is refused by name.
    """
    command = resolve_literal_variables(command)
    if not _PWD_WORKSPACE.search(command):
        return command
    cwd = _shell_cwd(command, event)
    if cwd is None:
        return command
    literal = shlex.quote(str(cwd))
    return _PWD_WORKSPACE.sub(lambda match: f"{match.group('key')}={literal}", command)


def unresolved_publish_workspace(command: str) -> str | None:
    """A publishing make segment's WS= value this gate cannot resolve, or None.

    The receipt that authorizes a publish must belong to the tree the Makefile
    acts on. When WS= is dynamic that tree is unknown, and falling back to the
    -C directory or the session root would consult some other checkout's
    receipt, so the caller refuses instead.
    """
    for text in unwrap_command(command).commands:
        goals = make_goals(text)
        if "push" not in goals and ("pr" not in goals or _make_gate_only(text)):
            continue
        raw = make_workspace_raw(text)
        if raw is not None and any(ch in raw for ch in _DYNAMIC_PATH_CHARS):
            return raw
    return None


def _unresolved_workspace_reason(raw: str) -> str:
    return (
        f"L4: make names WS={raw}, which this gate cannot resolve to a checkout, so it "
        "cannot tell whose release receipt authorizes the publish. Pass a literal path "
        '(WS=/abs/path/to/repo), WS="$PWD" from that checkout (a leading `cd <repo> &&` '
        "is followed; a later cd is not), or a variable this same command assigned a "
        "literal path before the make (`R=/abs/repo; make pr WS=$R`; not via $(...), a "
        "pipeline, `||`, or a `NAME=value make` prefix)."
    )


def effective_root(command: str, root: Path) -> Path:
    """The checkout the command will actually run in.

    Cursor's beforeShellExecution reports the *project root*, not the shell's
    cwd. Rule 49 tells every agent to work in a linked worktree, so a command
    that begins by cd-ing into one would otherwise be judged against the wrong
    checkout -- wrong branch, wrong L4 receipt -- and no worktree could ever
    publish.

    An explicit make ``WS=`` / ``L9_L4_WORKSPACE=`` names the checkout the
    Makefile will act on and *may* be another repository. That is how this
    repo's goals are invoked from a Cursor-Governance chat
    (``make -C ~/.cursor-governance pr WS=<consumer>``). L4 is still checked
    at the named tree; a foreign receipt cannot authorize this one. A bare
    ``cd`` into an unrelated repository still does not redirect.

    A cloud session reports something different again: a *container root* that
    holds many clones side by side and is itself no repository (`/home/user`).
    `_common_dir` is None there, so the same-repository test could never
    succeed and every worktree resolved back to a path that cannot hold an L4
    receipt -- reproducing, for a whole surface, the impossibility described
    above. With no repository at the root there is nothing to be steered away
    from, so a cd into a real work tree is the only signal available and is
    accepted. Authorization is unchanged: the receipt must still exist at the
    resolved root and bind the head SHA. When the root *is* a repository the
    same-repository rule still applies, so this is not a way to reach an
    unrelated checkout from a real one. A second *clone* of the same repository
    is related by its `origin` remote rather than by a shared git directory,
    and is accepted on that evidence (`_origin_identity`).
    """
    named = command_make_workspace(command, root)
    if named is not None:
        return named

    base = root
    target = _cd_target(command, root)
    if target is not None and _same_repository(root, target):
        toplevel = _git_out(target, "rev-parse", "--show-toplevel")
        if toplevel:
            base = Path(toplevel)

    # After the cd, because a relative `-C` is relative to the shell's cwd,
    # which the cd has already changed.
    directed = command_make_directory(command, base)
    if directed is not None:
        return directed
    return base


def cursor_shell_verdict(raw: str) -> tuple[str, str | None]:
    """L4 / isolation / publish-path decision for a Cursor shell payload.

    Returns ``(permission, message)`` and never prints. The combined
    ``before_shell_execution_gate`` shares stdin with Graphiti and the plan
    kernel; those callers must not re-read stdin.
    """
    guardrail = _guardrail_from_payload(raw)
    if guardrail:
        return "deny", guardrail
    bypass = _verification_bypass_from_payload(raw)
    if bypass:
        return "deny", bypass
    publication = _first_publication_from_payload(raw)
    if publication:
        return "deny", publication
    if payload_is_git_or_gh(raw):
        return "allow", None
    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        return "allow", None
    if not isinstance(event, dict):
        return "allow", None
    try:
        command = resolve_pwd_workspace(
            str(event.get("command") or event.get("full_command") or ""), event
        )
        root = effective_root(command, workspace_from_event(event))
        guardrail = command_requires_human(command, root=root)
        if guardrail:
            return "deny", guardrail
        bypass = command_bypasses_verification(command)
        if bypass:
            return "deny", bypass
        iso = command_violates_worktree_isolation(command, root=root)
        if iso:
            return "deny", iso
        deny = publish_path_workflow_deny(command)
        if deny:
            return "deny", deny
        if remediator_env_active(command):
            wave = command_runs_reader_wave(command)
            if wave:
                return "deny", _remediator_wave_deny_reason(wave)
        if not command_is_remote_mutation(command):
            return "allow", None
        if not command_has_make_remote(command):
            return "allow", None
        unresolved = unresolved_publish_workspace(command)
        if unresolved is not None:
            return "deny", _unresolved_workspace_reason(unresolved)
        allowed, reason = release_allows_remote(root, record=True)
    except Exception as exc:  # noqa: BLE001 - security boundary: deny on any fault
        _fail_closed_note(exc)
        return "deny", INTERNAL_EVALUATION_ERROR
    if allowed:
        return "allow", None
    return "deny", reason


def main_cursor_shell() -> int:
    perm, msg = cursor_shell_verdict(sys.stdin.read())
    return _emit_cursor(perm, msg)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "claude"
    if mode in {"cursor-shell", "shell"}:
        raise SystemExit(main_cursor_shell())
    raise SystemExit(main_claude())


# Qualification run; removed before this merges (see #2410).
