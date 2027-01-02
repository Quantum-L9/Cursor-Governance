#!/usr/bin/env python3
"""Publication plane: steers publications to ``make pr`` (an accident barrier).

CANONICAL_LAW §6.2.4 removed name-based gating of ``git``/``gh``: a command is
judged by its effect, never by its spelling. This plane is the effect-based
answer to audit finding R1, and §6.2.8 / §6.2.10 (ADR-0052) is its doctrine.

1. **A first publication** (branch has no open pull request) outside `make pr`
   is denied: the only route that runs the checkers, overlap gate, main-bound
   gate and L4 release check before it reaches GitHub is ``PR_REMEDIATE=0 make pr``.
2. **Remediation of an open pull request** (branch already has an open PR) via
   bare `git push` is also denied (ADR-0052): once a PR exists, the only sanctioned
   way to fix it is by publishing a new stacked child PR via `PR_STACK=auto PR_REMEDIATE=0 make pr`
   to preserve stack ancestry and avoid merge-train conflicts and in-flight CI churn.
3. **Cannot tell → denied.** No ``gh``, no network, no GitHub remote, unreadable
   branch: the collision and review state of the push is undeterminable, so it
   fails closed — the same rule the overlap gate applies (E6). ``make pr`` is
   always available as the sanctioned alternative.

Everything else git does is untouched: read-only git, commits, fetches,
deletes, dry runs, and commands that are not publications never reach the probe
and never earn a denial here. Destructive effect stays with ``git_guardrails``.

Human/ops breakglass: ``L9_LOCAL_PUSH_AUTHORIZED=<reason>`` or a scoped
expiring publish-path receipt (``ops/autonomy/breakglass_receipt.py``).

**Boundary.** This plane is an accident barrier; the server-side ruleset and token
scope are the security boundary. It judges what it can read locally: the command line,
the repository's configuration and environment, and the history git shows. It makes no
claim to see every way a local process can move a push or change what a push sends.
Residual local forms remain, for example other git configuration, environment or
tooling that changes transport or history, and processes that run outside the judged
command. The destination and history checks below (#1743 audits F4-F10) narrow the forms
found so far; none of them is a completeness claim.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent.parent
for _path in (str(_HERE), str(_ROOT / "ops" / "scripts"), str(_ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from command_parse import (  # noqa: E402
    split_segments,
    strip_heredoc_bodies,
    unwrap_command,
    wrapper_subcommands,
)

PUSH_BREAKGLASS_ENV = "L9_LOCAL_PUSH_AUTHORIZED"

#: Declared briefs pull requests (ADR-0052 File-Scope, PR-G B6): the head branches that
#: collect end-session briefs, one directory per session. A new
#: ``docs/roadmap/end-session-briefs/<session-id>/<file>`` is in scope for such a PR; every
#: other new path still is not. Witness: session_01FYrDGZqNxLcMEnYvoD6VhW's push of c4389d6
#: to #1518 (docs/roadmap-l9-blue-sky-series) was refused, so no session could follow the
#: operator's "push straight to that branch" brief process.
DECLARED_BRIEFS_BRANCHES = frozenset({"docs/roadmap-l9-blue-sky-series"})
END_SESSION_BRIEFS = "docs/roadmap/end-session-briefs"


def in_declared_briefs_scope(branch: str | None, path: str) -> bool:
    """True for one session's brief file on a declared briefs branch."""
    if branch not in DECLARED_BRIEFS_BRANCHES:
        return False
    prefix = END_SESSION_BRIEFS + "/"
    if not path.startswith(prefix):
        return False
    session, _sep, rest = path[len(prefix) :].partition("/")
    return (
        bool(session) and bool(rest) and session not in {".", ".."} and ".." not in rest.split("/")
    )


#: Last-resort detector, used only when structural parsing itself fails. A
#: parse fault on a command that names a publication must deny, never allow.
_PUBLISH_TEXT_RE = re.compile(r"\bgit\s+push\b|\bgh\s+pr\s+create\b", re.I)

#: `git` global options that consume the following token.
_GIT_GLOBAL_WITH_ARG = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace"})

#: Push forms that publish every branch (or tag) at once. There is no single
#: branch whose PR could make them remediation, so they are first publications.
_PUSH_WHOLE_REPO_FLAGS = frozenset({"--all", "--mirror", "--tags", "--follow-tags"})

#: `git push` options that consume the following token when written without
#: `=`. Anything else that starts with `-` is a bare flag.
_PUSH_OPTS_WITH_ARG = frozenset(
    {"-o", "--push-option", "--receive-pack", "--exec", "--recurse-submodules", "--signed"}
)

#: `gh` options that consume the following token. `-R/--repo` is the one that
#: matters for publication: `gh -R owner/name pr create` is the repository's
#: own documented spelling (test_pe_local_commit_only), and a filter that only
#: dropped dash-tokens left `owner/name` in front of `pr create` and missed it
#: (audit F1).
_GH_OPTS_WITH_ARG = frozenset({"-R", "--repo", "--hostname"})


def _publish_path_override() -> str:
    try:
        from breakglass_receipt import active_publish_path_reason
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.breakglass_receipt import active_publish_path_reason
    return active_publish_path_reason()


def breakglass_reason() -> str | None:
    """Human/ops authorization that waives this plane, or None."""
    env = os.environ.get(PUSH_BREAKGLASS_ENV, "").strip()
    if env:
        return f"{PUSH_BREAKGLASS_ENV} breakglass"
    receipt = _publish_path_override()
    if receipt:
        return f"publish-path receipt: {receipt}"
    return None


def _split_words(segment: str) -> list[str]:
    import shlex

    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


#: A shell redirection word: an optional fd (``2``) or ``&``, an operator, and an
#: optional attached target (``>/dev/null``, ``2>&1``, ``&>log``). shlex keeps these
#: as words, so before #710 ``git push origin x 2>&1`` read as two refspecs and the
#: redirection was judged as a branch that would be a first publication.
_REDIRECTION = re.compile(r"^(?:\d+|&)?(?:>>|>&|>\||>|<<<|<<|<&|<>|<)(?P<target>.*)$")


def _strip_redirections(words: list[str]) -> list[str]:
    """``words`` without shell redirections; a bare operator also drops its target."""
    kept: list[str] = []
    index = 0
    while index < len(words):
        match = _REDIRECTION.match(words[index])
        if match is None:
            kept.append(words[index])
            index += 1
            continue
        # `>` / `2>` with the target as the next word; `2>&1`, `>/dev/null` carry it.
        index += 1 if match.group("target") else 2
    return kept


#: Fallback builtin list, used only when `git --list-cmds=builtins` cannot be
#: read. Any word not in the live/fallback set is treated as a possible alias
#: and resolved through git config, never assumed harmless.
_BUILTIN_FALLBACK = frozenset(
    """add am annotate apply archive bisect blame branch bundle cat-file checkout
    cherry cherry-pick clean clone commit config describe diff difftool fetch
    format-patch fsck gc grep help init log ls-files ls-remote ls-tree merge
    merge-base mv notes pull push range-diff rebase reflog remote repack replace
    reset restore rev-list rev-parse revert rm send-pack shortlog show
    show-branch show-ref sparse-checkout stash status submodule switch
    symbolic-ref tag update-ref var verify-commit verify-tag version whatchanged
    worktree write-tree""".split()
)

_builtins_cache: frozenset[str] | None = None


def _git_builtins() -> frozenset[str]:
    """The names git itself owns; everything else is an alias or an external git-*."""
    global _builtins_cache  # noqa: PLW0603 - process-wide cache of an immutable fact
    if _builtins_cache is not None:
        return _builtins_cache
    names: set[str] = set(_BUILTIN_FALLBACK)
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "--list-cmds=builtins"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode == 0:
            names.update(word for word in proc.stdout.split() if word)
    except (OSError, subprocess.SubprocessError):
        # Live builtin list is unavailable; keep the static fallback.
        pass
    _builtins_cache = frozenset(names)
    return _builtins_cache


def _git_invocation(words: list[str]) -> tuple[list[str], dict[str, Any]]:
    """(argv after git's global options, invocation context) for a `git …` word list.

    The context is what decides WHICH repository the command acts on and HOW
    its subcommand resolves — the two things the re-audit (F2) showed a
    syntax-only parser losing:

    * ``named_root`` (-C), ``git_dir`` (--git-dir / GIT_DIR) and ``work_tree``
      (--work-tree / GIT_WORK_TREE): repository selectors. A push under any of
      them acts on THAT repository, so the open-PR probe must ask that
      repository, not the ambient one.
    * ``aliases``: ``-c alias.NAME=VALUE`` definitions on the command line,
      which make ``git p …`` a push.
    * ``config_overrides``: configuration the command sets for this one run
      (``-c KEY=…``, ``--config-env=KEY=ENV``, and the ``GIT_CONFIG_*`` /
      ``GIT_CONFIG_PARAMETERS`` environment forms), by key; an environment form
      whose keys cannot be read is recorded by its variable name.
    """
    context: dict[str, Any] = {
        "named_root": None,
        "git_dir": None,
        "work_tree": None,
        "aliases": {},
        "config_overrides": [],
    }
    index = 0
    # Leading environment assignments (`GIT_DIR=… git push`) select a
    # repository exactly like the global options do.
    while index < len(words) and "=" in words[index] and not words[index].startswith(("-", "/")):
        key, _, value = words[index].partition("=")
        if key == "GIT_DIR":
            context["git_dir"] = value
        elif key == "GIT_WORK_TREE":
            context["work_tree"] = value
        elif key.startswith("GIT_CONFIG_KEY_"):
            context["config_overrides"].append(value.lower())
        elif key.startswith("GIT_CONFIG"):
            context["config_overrides"].append(key)
        index += 1
    index += 1  # the `git` executable itself
    while index < len(words):
        word = words[index]
        base, has_value, value = word.partition("=")
        if base in _GIT_GLOBAL_WITH_ARG:
            if not has_value:
                value = words[index + 1] if index + 1 < len(words) else ""
                index += 2
            else:
                index += 1
            if base == "-C":
                previous = context["named_root"]
                if previous is None or os.path.isabs(value):
                    context["named_root"] = value
                else:
                    context["named_root"] = os.path.join(previous, value)
            elif base == "--git-dir":
                context["git_dir"] = value
            elif base == "--work-tree":
                context["work_tree"] = value
            elif base == "-c":
                key, _, setting = value.partition("=")
                context["config_overrides"].append(key.lower())
                if key.lower().startswith("alias."):
                    context["aliases"][key[len("alias.") :]] = setting
            continue
        if base == "--config-env":
            key = value.partition("=")[0] if has_value else ""
            if not has_value:
                key = words[index + 1].partition("=")[0] if index + 1 < len(words) else ""
                index += 1
            context["config_overrides"].append(key.lower() or "--config-env")
            index += 1
            continue
        if word.startswith("-"):
            index += 1
            continue
        break
    return words[index:], context


def _config_alias(root: Path | None, name: str) -> tuple[str, str | None]:
    """(state, expansion) for a git-config alias: 'alias', 'none' or 'unreadable'."""
    argv = ["git"]
    if root is not None:
        argv += ["-C", str(root)]
    argv += ["config", "--get", f"alias.{name}"]
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            argv, capture_output=True, text=True, timeout=10, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return "unreadable", None
    if proc.returncode == 0:
        return "alias", proc.stdout.strip()
    if proc.returncode == 1:
        return "none", None
    return "unreadable", None


def _resolve_subcommand(
    argv: list[str], context: dict[str, Any], root: Path | None
) -> tuple[str | None, list[str], str | None]:
    """(effective subcommand, its args, undeterminable-reason).

    A word that is not a git builtin is resolved as an alias — first from the
    command line (``-c alias.p=push``), then from git config in the targeted
    repository — up to a small depth. An alias whose expansion is a shell
    command (``!…``) can do anything, including push, and its effect cannot be
    read from here: that is undeterminable and the caller fails closed. A word
    that is neither builtin nor alias is an external ``git-<word>`` helper and
    publishes no ref of this repository.
    """
    if not argv:
        return None, [], None
    name, args = argv[0], argv[1:]
    builtins = _git_builtins()
    for _ in range(4):
        if name in builtins:
            return name, args, None
        expansion = context["aliases"].get(name)
        if expansion is None:
            state, expansion = _config_alias(root, name)
            if state == "unreadable":
                return None, [], f"git alias {name!r} could not be resolved (git config unreadable)"
            if state == "none":
                return name, args, None
        expansion = str(expansion or "").strip()
        if expansion.startswith("!"):
            return None, [], f"git alias {name!r} expands to a shell command"
        expanded = _split_words(expansion)
        if not expanded:
            return name, args, None
        name, args = expanded[0], expanded[1:] + args
    return None, [], f"git alias {argv[0]!r} did not resolve within the expansion limit"


def _refspec_branch(refspec: str) -> str | None:
    """The remote branch a push refspec publishes, or None when it publishes none.

    ``src``, ``src:dst``, ``+src:dst`` and ``HEAD:refs/heads/x`` all name a
    destination; ``:dst`` deletes it. The remote-side name is what a PR is
    open for, so ``dst`` wins over ``src`` and ``refs/heads/`` is stripped.
    """
    text = refspec[1:] if refspec.startswith("+") else refspec
    if not text or text.startswith(":"):
        return None
    dst = text.split(":", 1)[1] if ":" in text else text
    if not dst:
        return None
    if dst.startswith("refs/heads/"):
        dst = dst[len("refs/heads/") :]
    return dst


def _classify_push(args: list[str]) -> list[dict[str, Any]]:
    """Every publication a `git push …` argument list performs.

    One entry per refspec: ``git push origin open-pr-branch new-branch`` is two
    publications, and the verdict must see both — a parser that kept only the
    first refspec let the second branch reach GitHub behind a remediation
    push (audit F1). No refspec means the current branch (git's default
    ``push.default`` behaviours all publish the checked-out branch or nothing).
    A dry run, a delete, and a bare `git push` with `--delete` publish nothing.
    """
    positional: list[str] = []
    delete = False
    index = 0
    while index < len(args):
        arg = args[index]
        base = arg.split("=", 1)[0]
        if base in {"-n", "--dry-run"}:
            return []
        if base in _PUSH_WHOLE_REPO_FLAGS:
            return [{"remote": None, "branch": None, "whole_repo": base}]
        if base in {"--delete", "-d"}:
            delete = True
            index += 1
            continue
        if arg == "--":
            positional.extend(args[index + 1 :])
            break
        if arg.startswith("-"):
            if base in _PUSH_OPTS_WITH_ARG and "=" not in arg:
                index += 2
            else:
                index += 1
            continue
        positional.append(arg)
        index += 1
    if delete:
        return []
    remote = positional[0] if positional else "origin"
    implicit = not positional
    refspecs = positional[1:]
    if not refspecs:
        return [{"remote": remote, "branch": None, "whole_repo": None, "remote_implicit": implicit}]
    forms: list[dict[str, Any]] = []
    for refspec in refspecs:
        branch = _refspec_branch(refspec)
        if branch is None:
            continue
        forms.append(
            {
                "remote": remote,
                "branch": branch,
                "whole_repo": None,
                "source": _refspec_source(refspec),
            }
        )
    return forms


def _refspec_source(refspec: str) -> str | None:
    """The local revision a push refspec sends (``src`` of ``[+]src[:dst]``), else None.

    The open-PR footprint is judged on the commits this revision sends, not on HEAD's: a
    ``git push origin <commit>:<branch>`` from a checkout whose HEAD holds other work was
    judged by HEAD's diff (#1702, lane GATE-EFFECT)."""
    text = refspec[1:] if refspec.startswith("+") else refspec
    source = text.split(":", 1)[0]
    return source if source and source != "HEAD" else None  # HEAD is the default


def _gh_creates_pr(words: list[str]) -> bool:
    """True when a `gh …` word list runs `pr create`, wherever its options sit.

    Option-aware: a value-taking option (`-R owner/name`, `--repo owner/name`)
    consumes its value, and a `--opt=value` spelling is one token. The
    subcommand pair is then the first two positional words, or — for an
    option this list does not know — any two consecutive positional words:
    denying a `gh` command that carries `pr create` among its positionals is
    the safe direction.
    """
    positional: list[str] = []
    index = 1
    while index < len(words):
        word = words[index]
        if word.startswith("-"):
            base = word.split("=", 1)[0]
            if base in _GH_OPTS_WITH_ARG and "=" not in word:
                index += 2
            else:
                index += 1
            continue
        positional.append(word)
        index += 1
    return any(
        positional[position : position + 2] == ["pr", "create"]
        for position in range(len(positional) - 1)
    )


#: A ``named_root`` no shell word can spell: ``_static_dir`` refuses it (``$``), so a
#: push after a ``cd`` the gate cannot pin binds to no repository and is denied.
_CD_UNRESOLVED = "$(unresolved cd target)"
_DIR_STACK_BUILTINS = frozenset({"pushd", "popd"})
_WRAPPER_DEPTH = 3


def _cd_target(words: list[str], current: str | None, root: Path | None) -> str:
    """Where ``cd …`` leaves the shell, as a resolved directory or ``_CD_UNRESOLVED``.

    Only one static ``cd`` per scope is followed. ``cd`` with no operand, ``cd -``,
    a dynamic operand, a directory that does not exist, or a second ``cd`` all
    leave the repository unknown (G01: fail closed rather than judge a push in
    the session's repository).
    """
    operands = [word for word in words[1:] if word not in {"-L", "-P", "-e", "-@", "--"}]
    if current is not None or len(operands) != 1 or operands[0] == "-":
        return _CD_UNRESOLVED
    direct = _static_dir(operands[0], root)
    followed = _already_followed(operands[0], root) if root is not None else None
    if direct is not None and followed is not None and direct != followed:
        # Either reading is possible (`root/x/x` beside an already-followed
        # `root`): the gate cannot tell which directory the push runs in.
        return _CD_UNRESOLVED
    resolved = direct or followed
    return str(resolved) if resolved is not None else _CD_UNRESOLVED


def _already_followed(operand: str, root: Path) -> Path | None:
    """A relative ``cd`` the caller's ``root`` has already followed, else None.

    The hooks pass ``local_execution_gate.effective_root``, which moves the root
    to the top level of a ``cd`` target in the same repository (or, from a
    container root that is no repository, into any work tree). Re-resolving the
    operand against that root applies it twice. The operand is therefore also
    tried from each ancestor of ``root``, and accepted only when it lands inside
    ``root``'s own tree, so this never names a repository other than ``root``.
    """
    if any(ch in operand for ch in _DYNAMIC_PATH_CHARS) or os.path.isabs(operand):
        return None
    try:
        anchor = root.resolve()
    except (OSError, RuntimeError):
        return None
    for ancestor in anchor.parents:
        candidate = _static_dir(operand, ancestor)
        if candidate is not None and (candidate == anchor or anchor in candidate.parents):
            return candidate
    return None


_GROUP_OPENERS = "({"
_GROUP_CLOSERS = ")}"


def _ungroup(words: list[str]) -> tuple[list[str], bool]:
    """Words without ``( … )`` / ``{ …; }`` delimiters, and whether a subshell opens.

    ``(git push origin feat)`` is a push of ``feat``, not of ``feat)``; ``{ cd x``
    is a ``cd``. A ``(`` runs what follows in a subshell, so a ``cd`` there never
    moves the outer shell.
    """
    out = list(words)
    subshell = False
    while out and out[0] and out[0][0] in _GROUP_OPENERS:
        subshell = subshell or out[0][0] == "("
        stripped = out[0].lstrip(_GROUP_OPENERS)
        out = [stripped, *out[1:]] if stripped else out[1:]
    while out and out[-1] and out[-1][-1] in _GROUP_CLOSERS:
        stripped = out[-1].rstrip(_GROUP_CLOSERS)
        out = [*out[:-1], stripped] if stripped else out[:-1]
    return out, subshell


def _command_name(words: list[str]) -> str | None:
    """The executable word after any ``VAR=value`` prefixes, as a bare name."""
    for word in words:
        if "=" in word and not word.startswith(("-", "/")):
            continue
        return PurePosixPath(word).name
    return None


_PIPE_SEPARATORS = frozenset({"|", "|&"})
_BACKGROUND_SEPARATOR = "&"


def _segments_with_pipes(command: str) -> list[tuple[str, bool, bool]]:
    """``split_segments`` plus whether each segment touches a pipe or a lone ``&``.

    A pipeline member runs in a subshell (and, under ``lastpipe``, the last one
    may not), so a ``cd`` there cannot be carried to the segments after it. A
    command before a lone backgrounding ``&`` runs in a subshell too (G01d).
    Each row is ``(segment, piped, backgrounded)``; ``piped`` covers both.
    """
    segments = split_segments(command)
    out: list[tuple[str, bool, bool]] = []
    position = 0
    previous_pipe = previous_background = False
    for index, segment in enumerate(segments):
        start = command.find(segment, position)
        if start < 0:  # pragma: no cover - split_segments returns substrings
            return [(item, True, True) for item in segments]
        end = start + len(segment)
        following = ""
        if index + 1 < len(segments):
            nxt = command.find(segments[index + 1], end)
            following = command[end : nxt if nxt >= 0 else len(command)]
        else:
            following = command[end:]
        separator = following.strip()
        next_background = separator == _BACKGROUND_SEPARATOR
        next_pipe = separator in _PIPE_SEPARATORS or next_background
        backgrounded = previous_background or next_background
        out.append((segment, previous_pipe or next_pipe, backgrounded))
        previous_pipe, previous_background = next_pipe, next_background
        position = end
    return out


def _with_cd(selectors: dict[str, Any], cwd: str | None) -> dict[str, Any]:
    """Fold the shell's directory into ``-C``: git starts there, then applies ``-C``."""
    if cwd is None:
        return selectors
    named = selectors.get("named_root")
    if named and os.path.isabs(str(named)):
        return selectors
    joined = cwd if not named else os.path.join(cwd, str(named))
    return {**selectors, "named_root": joined}


#: Configuration a push can set for its own run that changes WHERE it writes: the remote's
#: URLs, URL rewrites, and includes (which can carry either). An environment form
#: (``GIT_CONFIG*``) is recorded by variable name and always counts.
_DESTINATION_KEY = re.compile(
    r"^(?:remote\.[^=]*\.(?:url|pushurl)|url\..*|include\..*|includeif\..*|GIT_CONFIG.*"
    r"|--config-env)$",
    re.I,
)


def _destination_overrides(keys: list[str]) -> list[str]:
    """The overrides among ``keys`` that can change where a push writes."""
    return [key for key in keys if _DESTINATION_KEY.match(key)]


#: The only options a push may carry for its configured destination to be trusted (#1743
#: audit F7, CTO DECISION: an allowlist, failing closed). Everything else on the line is an
#: override: a wrapper word, an assignment, an operator, a redirection, a substitution, a
#: repository selector, or an option not listed here.
_TRUSTED_PUSH_OPTIONS = frozenset({"-u", "--set-upstream", "-q", "--quiet", "--force-with-lease"})
#: A remote named by its configured name, never a path or URL (which names a destination).
_REMOTE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


#: Configuration outside the remote's own section that chooses which remote a push goes to
#: (#1743 audit F8). The remote's section and URL rewrites are judged by allowlist
#: (``_remote_config_overrides``, audit F9), so only these two keys remain named.
#: POSIX ERE for ``git config --get-regexp`` (git lowercases section and key names).
#: Like every check in this block, an accident barrier, not a security boundary (module
#: docstring): the server-side ruleset and token scope are the boundary.
_PUSH_REMOTE_SELECTION_KEYS = r"^(branch\..*\.pushremote|remote\.pushdefault)$"
#: push.default values under which a bare push sends only the current branch to its own name.
_SAFE_PUSH_DEFAULTS = frozenset({"", "simple", "current"})
#: The only keys a remote's section may hold for a grant to be read through it (CTO DECISION
#: on #1743 audit F9): exactly one ``url`` and any ``fetch`` refspecs. Every other key
#: (receivepack, uploadpack, mirror, vcs, proxy, pushurl, push, tagopt, anything future) can
#: move the transfer or what is pushed without changing the URL.
_REMOTE_SECTION_KEYS = frozenset({"url", "fetch"})
#: URL rewrites (``url.<base>.insteadOf`` / ``pushInsteadOf``), POSIX ERE.
_URL_REWRITE_KEYS = r"^url\..*\.(insteadof|pushinsteadof)$"
#: Environment that changes how, or from which repository, git transfers (#1743 audit F9):
#: ssh and proxy programs, the helper search path, allowed protocols, and the repository,
#: object store or namespace a command reads; and environment that changes the history the
#: gate reads (replace refs, grafts, shallow file; audit F10). The gate refuses while any is
#: set, and its own reads of the remote run without them. The variables found so far, not
#: a complete list.
_TRANSPORT_ENV = frozenset(
    {
        "GIT_SSH",
        "GIT_SSH_COMMAND",
        "GIT_SSH_VARIANT",
        "GIT_PROXY_COMMAND",
        "GIT_EXEC_PATH",
        "GIT_ALLOW_PROTOCOL",
        "GIT_PROTOCOL_FROM_USER",
        "GIT_DIR",
        "GIT_COMMON_DIR",
        "GIT_NAMESPACE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        # History the gate reads but the pushed pack does not carry (#1743 audit F10).
        "GIT_REPLACE_REF_BASE",
        "GIT_GRAFT_FILE",
        "GIT_SHALLOW_FILE",
    }
)


def _transport_env_set() -> list[str]:
    """Names of transport-changing git variables set in this process's environment."""
    return sorted(name for name in _TRANSPORT_ENV if os.environ.get(name))


def _transport_safe_env() -> dict[str, str]:
    """This process's environment without the transport-changing git variables, and with
    replace refs ignored (``GIT_NO_REPLACE_OBJECTS``, #1743 audit F10)."""
    env = {key: value for key, value in os.environ.items() if key not in _TRANSPORT_ENV}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    return env


def _history_env() -> dict[str, str]:
    """This process's environment with replace refs ignored (#1743 audit F10), so the gate's
    reads of a branch's files and history do not see a replacement that ``refs/replace/*``
    substitutes locally and the pushed pack does not carry."""
    env = dict(os.environ)
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    return env


def _git_config_lines(root: Path, *args: str) -> list[str] | None:
    """``git config`` output lines; [] when nothing matches; None when config is unreadable."""
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(root), "config", *args],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode == 1:
        return []
    if proc.returncode != 0:
        return None
    return [line for line in proc.stdout.splitlines() if line.strip()]


def _remote_config_overrides(root: Path, name: str) -> list[str]:
    """Why remote ``name`` is not exactly its URL and fetch refspecs (CTO DECISION on #1743
    audit F9), read across every scope, includes included. Its section must hold one
    ``url`` and nothing but ``fetch`` beside it; no URL rewrite may apply to that URL; and
    git must resolve it to that URL for fetch and push alike. Anything unreadable is a
    reason. A name with no ``url`` names no remote (git reads it as a path)."""
    section = _git_config_lines(
        root, "--includes", "--get-regexp", "^remote\\." + name.replace(".", "\\.") + "\\."
    )
    rewrites = _git_config_lines(root, "--includes", "--get-regexp", _URL_REWRITE_KEYS)
    if section is None or rewrites is None:
        return ["git configuration could not be read"]
    prefix = f"remote.{name}."
    urls: list[str] = []
    found: list[str] = []
    for line in section:
        key, _, value = line.partition(" ")
        variable = key[len(prefix) :] if key.startswith(prefix) else key
        if variable == "url":
            urls.append(value.strip())
        elif variable not in _REMOTE_SECTION_KEYS:
            found.append(f"config {key}")
    if not urls:
        # No such remote: git reads the word as a path, and no grant is read through it
        # (verified_remote_main resolves no URL), so only keys already found count.
        return found
    if len(urls) > 1:
        return [*found, f"remote {name!r} has {len(urls)} url entries, not exactly one"]
    raw = urls[0]
    for line in rewrites:
        key, _, value = line.partition(" ")
        if raw.startswith(value.strip()):
            found.append(f"config {key} rewrites remote {name!r}")
    fetch = _git_out(root, "remote", "get-url", name)
    pushes = _git_out(root, "remote", "get-url", "--push", "--all", name)
    if fetch is None or pushes is None:
        return [*found, f"the URLs of remote {name!r} could not be resolved"]
    if fetch.strip() != raw or [url for url in pushes.splitlines() if url.strip()] != [raw]:
        found.append(f"remote {name!r} does not resolve to its configured URL alone")
    return found


def _push_refspec_overrides(root: Path | None, remote: str | None) -> list[str]:
    """Configuration or environment that can change WHAT a push sends, or how and where it
    is transferred, so the push judged is not the push git makes (CTO DECISIONS on #1743
    audit F8 (b) and F9): a remote section holding anything beyond its URL and fetch
    refspecs, a URL rewrite of it, a push.default that can send other refs, a
    transport-changing git variable in the environment, or configuration that cannot be
    read. Any one refuses the push."""
    if root is None:
        return []
    found = [f"environment {name}" for name in _transport_env_set()]
    name = remote or "origin"
    if _REMOTE_NAME.match(name):
        found += _remote_config_overrides(root, name)
    default = _git_config_lines(root, "--includes", "--get", "push.default")
    if default is None:
        return [*found, "git configuration could not be read"]
    value = default[0].strip().lower() if default else ""
    if value not in _SAFE_PUSH_DEFAULTS:
        found.append(f"push.default={value}")
    return found + _substituted_history(root)


def _substituted_history(root: Path) -> list[str]:
    """History the gate would read differently from the objects a push sends (#1743 audit
    F10): a replace ref (``refs/replace/*``) or a grafts file. The gate's own reads ignore
    replace refs (``_history_env``); their presence still refuses, since a reader outside
    this module honours them. A shallow clone needs nothing here: its boundary commits read
    as parentless, which can only attribute more files to the push, never fewer, and the
    footprint itself is a tree diff. Outside a repository there is no history to substitute
    (and nothing for git to push); inside one, anything unreadable is a reason."""
    if _git_out(root, "rev-parse", "--git-dir") is None:
        return []
    replaced = _git_out(root, "for-each-ref", "--count=1", "--format=%(refname)", "refs/replace/")
    grafts = _git_out(root, "rev-parse", "--git-path", "info/grafts")
    if replaced is None or grafts is None:
        return ["the repository's replace refs or grafts could not be read"]
    found = [f"replace ref {replaced}"] if replaced else []
    path = Path(grafts)
    if not path.is_absolute():
        path = root / path
    if path.exists():
        found.append(f"grafts file {grafts}")
    return found


def _push_remote_overrides(root: Path | None, form: dict[str, Any]) -> list[str]:
    """Why the remote or branch a push writes is not the one judged (#1743 audit F10).

    A push that names no remote goes where git resolves it: ``branch.<b>.pushRemote``, then
    ``remote.pushDefault``, then ``branch.<b>.remote``, then ``origin``. The gate judges
    ``origin``, so git's own resolution (``%(push:remotename)``) and that order, read across
    every scope with includes, must both name it. A push that names no refspec sends the
    current branch; its ``branch.<b>.merge``, when set, must name that same branch. Anything
    unreadable is a reason."""
    if root is None or form.get("branch") is not None:
        return []
    try:
        from l4_local import current_branch
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.l4_local import current_branch
    branch = current_branch(root)
    if not branch or branch == "HEAD":
        return []
    judged = str(form.get("remote") or "origin")
    found: list[str] = []
    merge = _git_config_lines(root, "--includes", "--get-all", f"branch.{branch}.merge")
    if merge is None:
        return ["git configuration could not be read"]
    if any(value.strip() != f"refs/heads/{branch}" for value in merge):
        found.append(f"branch.{branch}.merge={','.join(v.strip() for v in merge)}")
    if not form.get("remote_implicit"):
        return found
    resolved = _git_out(root, "for-each-ref", "--format=%(push:remotename)", f"refs/heads/{branch}")
    order: list[str | None] = []
    for key in (f"branch.{branch}.pushremote", "remote.pushdefault", f"branch.{branch}.remote"):
        value = _git_config_lines(root, "--includes", "--get", key)
        if value is None:
            return [*found, "git configuration could not be read"]
        order.append(value[-1].strip() if value else None)
    if resolved is None:
        return [*found, f"the push remote of {branch!r} could not be resolved"]
    chosen = next((value for value in order if value), "origin")
    for source, name in (("git", resolved or "origin"), ("configuration", chosen)):
        if name != judged:
            found.append(
                f"a bare push of {branch!r} goes to remote {name!r} ({source}), not {judged!r}"
            )
    return found


def _push_destination_config(root: Path | None, remote: str | None) -> list[str]:
    """Configuration that chooses WHICH remote a push goes to (CTO DECISION on #1743 audit
    F8 (a)): ``branch.<b>.pushRemote`` or ``remote.pushDefault``, read across every scope,
    includes included, or configuration that cannot be read. Any one is a destination
    override: nothing beyond the PR footprint is admitted."""
    if root is None:
        return []
    selection = _git_config_lines(root, "--includes", "--get-regexp", _PUSH_REMOTE_SELECTION_KEYS)
    if selection is None:
        return ["git configuration could not be read"]
    return [f"config {line.split()[0]}" for line in selection]


def _line_destination_overrides(command: str) -> list[str]:
    """Why ``command`` may send a push somewhere other than its configured remote (fail closed).

    The destination is trusted only when the whole line is one bare ``git push``: the word
    ``git``, then ``push``, then only allowlisted options, a remote name and refspecs. Any
    other shape is reported, and the verdict then admits nothing beyond the PR footprint
    (#1743 audit F5-F7: a wrapper word, an assignment, a redirection or a second command can
    each move the destination past a spelling match). A push within its footprint is not
    affected by this: the verdict consults it only when files outside the footprint would be
    admitted.
    """
    text = command.strip()
    if not text:
        return ["an empty line"]
    if "\n" in text:
        return ["more than one line"]
    if "`" in text or "$(" in text or "${" in text:
        return ["a command or parameter substitution"]
    try:
        lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        lexer.commenters = ""
        words = list(lexer)
    except ValueError:
        return ["an unparsable line"]
    if len(words) < 2 or words[0] != "git" or words[1] != "push":
        return [f"the line is not a bare git push ({' '.join(words[:3])})"]
    found: list[str] = []
    positional: list[str] = []
    for word in words[2:]:
        if word.startswith("-"):
            option = word.split("=", 1)[0]
            if option not in _TRUSTED_PUSH_OPTIONS or (
                "=" in word and option != "--force-with-lease"
            ):
                found.append(f"option {word}")
        elif any(ch in word for ch in ";&|<>()"):
            found.append(f"shell operator {word}")
        elif "=" in word:
            found.append(f"assignment {word.split('=', 1)[0]}")
        else:
            positional.append(word)
    if positional and not _REMOTE_NAME.match(positional[0]):
        found.append(f"remote {positional[0]} is not a configured remote name")
    return found


def publication_forms(command: str, root: Path | None = None) -> list[dict[str, Any]]:
    """Every publication a command would perform, in order.

    Each entry is ``{"form": "git push" | "git send-pack" | "gh pr create",
    ...}``; a push also carries ``remote``, ``branch`` (None = the current
    branch), the repository selectors ``named_root`` (``-C``), ``git_dir``
    (``--git-dir`` / ``GIT_DIR``) and ``work_tree`` (``--work-tree`` /
    ``GIT_WORK_TREE``), and ``whole_repo`` (a flag that publishes everything).
    A multi-refspec push yields one entry per refspec, so the verdict judges
    every branch the command would publish, not only the first. An alias whose
    effect cannot be read yields ``{"form": "git push", "undeterminable": …}``.

    Parsing is local, with one exception: a git word that is not a builtin is
    resolved as an alias through ``git config`` in the repository the command
    targets (``root`` when no selector overrides it), because
    ``git -c alias.p=push p …`` and a configured alias are pushes that a
    syntax-only parser cannot see (audit F2).

    The shell's directory is part of the repository selection (G01): a static
    ``cd <dir>`` is carried into ``named_root`` for the segments after it, and a
    ``cd`` the gate cannot pin, ``pushd``/``popd``, a second ``cd``, a ``cd``
    inside a ``( … )`` subshell or a pipeline, or a relative ``cd`` with two
    possible readings leaves the repository unresolved, which the verdict
    denies. Grouping delimiters are not part of any word. A wrapper's command
    (``bash -c '…'``) is split and walked as its own scope: its ``cd`` applies
    inside it and never to the outer shell.
    """
    found: list[dict[str, Any]] = []
    _walk_publications(strip_heredoc_bodies(command), root, None, 0, found)
    return found


def _walk_publications(
    command: str, root: Path | None, cwd: str | None, depth: int, found: list[dict[str, Any]]
) -> None:
    rows = []
    for segment, piped, backgrounded in _segments_with_pipes(command):
        words, subshell = _ungroup(_strip_redirections(_split_words(segment)))
        rows.append((segment, piped, backgrounded, words, subshell, _command_name(words)))
    if any(
        backgrounded and name in {"cd", *_DIR_STACK_BUILTINS}
        for _, _, backgrounded, _, _, name in rows
    ):
        # A directory change beside a lone `&` runs in a background subshell:
        # whether it ran before or after a push, the gate cannot place the push,
        # so every push in this scope is unresolved and denied (G01d).
        cwd = _CD_UNRESOLVED
    for segment, piped, _backgrounded, words, subshell, name in rows:
        if name == "cd":
            local = subshell or piped
            cwd = _CD_UNRESOLVED if local else _cd_target(words, cwd, root)
        elif name in _DIR_STACK_BUILTINS:
            cwd = _CD_UNRESOLVED
        elif name in {"git", "gh"}:
            _segment_publications(words, name, root, cwd, found)
        else:
            # A push behind a launcher or a shell keyword (`timeout 60 git push`,
            # `for …; do git push && break; done`, `if …; then git push; fi`) is still a
            # push; with none of these followed, a retried push published unjudged (PR-G B6,
            # witness: master push a501948 to #1518). A directory change found there leaves
            # the repository unresolved, which the verdict denies.
            cwd = _unwrapped_publications(segment, root, cwd, found)
        if depth < _WRAPPER_DEPTH:
            # Immediate wrapper bodies only (``_depth`` caps the helper's own
            # recursion); each body is walked as a scope of its own.
            for body in wrapper_subcommands(segment, _depth=_WRAPPER_DEPTH - 1):
                _walk_publications(body, root, cwd, depth + 1, found)


def _unwrapped_publications(
    segment: str, root: Path | None, cwd: str | None, found: list[dict[str, Any]]
) -> str | None:
    """Pushes hidden behind launchers or keywords in ``segment``; returns the cwd after it.

    A shell wrapper's command string (``bash -c '…'``) is walked as its own scope by
    ``_walk_publications`` (its ``cd`` never moves the outer shell), so it is left to that.
    """
    if wrapper_subcommands(segment, _depth=_WRAPPER_DEPTH - 1):
        return cwd
    # nosemgrep: l9.baseline.python.broad-except -- unreadable segment keeps push
    try:
        inner_commands = unwrap_command(segment).commands
    except Exception:  # noqa: BLE001 - an unreadable segment must not hide a push
        if _PUBLISH_TEXT_RE.search(segment):
            found.append({"form": "git push", "undeterminable": "unparseable wrapper"})
        return cwd
    for inner in inner_commands:
        if inner.strip() == segment.strip():
            continue
        words, _subshell = _ungroup(_strip_redirections(_split_words(inner)))
        name = _command_name(words)
        if name in {"git", "gh"}:
            _segment_publications(words, name, root, cwd, found)
        elif name == "cd" or name in _DIR_STACK_BUILTINS:
            cwd = _CD_UNRESOLVED
    return cwd


def _segment_publications(
    words: list[str], name: str, root: Path | None, cwd: str | None, found: list[dict[str, Any]]
) -> None:
    if not words:
        return
    if name == "gh":
        if _gh_creates_pr(words):
            found.append({"form": "gh pr create"})
        return
    argv, context = _git_invocation(words)
    selectors = _with_cd({key: context[key] for key in ("named_root", "git_dir", "work_tree")}, cwd)
    subcommand, args, undeterminable = _resolve_subcommand(
        argv, context, _bind_root(selectors, root)[0]
    )
    if undeterminable:
        found.append({"form": "git push", "undeterminable": undeterminable, **selectors})
        return
    if subcommand == "send-pack":
        found.append({"form": "git send-pack", "whole_repo": "send-pack", **selectors})
        return
    if subcommand != "push":
        return
    overrides = _destination_overrides(context["config_overrides"])
    for push in _classify_push(args):
        push["form"] = "git push"
        push.update(selectors)
        if overrides:
            push["destination_overrides"] = overrides
        found.append(push)


def _deny(what: str, detail: str, *, is_first: bool = True) -> str:
    kind_text = f"would be a FIRST publication ({detail})" if is_first else f"is denied ({detail})"
    return (
        f"Publication plane: `{what}` {kind_text}. "
        "First publication goes through `PR_REMEDIATE=0 make pr`, which runs the "
        "checkers, the overlap and main-bound gates and the L4 release check before "
        "it pushes and opens the PR (ops/scripts/open_pr_after_gate.sh). Direct bare `git push` "
        "advancing an open PR is allowed only for in-scope surgical fixes to files already "
        "modified or created by the PR; touching new files outside the PR's existing scope "
        "must be published as a new stacked PR via `PR_STACK=auto PR_REMEDIATE=0 make pr` "
        f"(ADR-0052). Human/ops breakglass: {PUSH_BREAKGLASS_ENV}=<reason> or a scoped receipt "
        "via ops/autonomy/breakglass_receipt.py (CANONICAL_LAW §6.2.8, §6.2.10)."
    )


_DYNAMIC_PATH_CHARS = "$`()*?[]{}"


def _static_dir(raw: str, base: Path | None) -> Path | None:
    """A repository selector as an existing directory, or None when it cannot be pinned.

    Dynamic tokens (`$VAR`, globs, substitutions) are never widened into a
    path: the gate cannot know what they expand to, so they are unresolvable.
    """
    if any(ch in raw for ch in _DYNAMIC_PATH_CHARS):
        return None
    try:
        candidate = Path(raw).expanduser()
        if not candidate.is_absolute():
            candidate = (base if base is not None else Path.cwd()) / candidate
        candidate = candidate.resolve()
    except (OSError, ValueError, RuntimeError):
        return None
    return candidate if candidate.is_dir() else None


def _bind_root(selectors: dict[str, Any], ambient: Path | None) -> tuple[Path | None, bool]:
    """(repository the command acts on, whether a selector named it).

    ``--work-tree`` names the work tree outright; ``--git-dir`` names the
    repository (its parent when it is a ``.git`` directory, itself when bare);
    ``-C`` changes the directory git starts in. Any selector that is present
    but does not resolve leaves the repository unknown — the caller must fail
    closed rather than fall back to the ambient checkout, which is exactly the
    wrong-repository authorization the re-audit (F2) described.
    """
    base = ambient
    named = selectors.get("named_root")
    if named:
        base = _static_dir(str(named), ambient)
        if base is None:
            return None, True
    work_tree = selectors.get("work_tree")
    if work_tree:
        return _static_dir(str(work_tree), base), True
    git_dir = selectors.get("git_dir")
    if git_dir:
        resolved = _static_dir(str(git_dir), base)
        if resolved is None:
            return None, True
        return (resolved.parent if resolved.name == ".git" else resolved), True
    if named:
        return base, True
    return ambient, False


def _resolve_push_root(push: dict[str, Any], root: Path | None) -> Path | None:
    return _bind_root(push, root)[0]


def _git_out(root: Path, *args: str) -> str | None:
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            # git cuts a hunk header's context line at a byte count, which can split a
            # character (a merge's `diff-tree --cc`). Only paths and ids are read from the
            # output, so an undecodable byte is replaced, never a reason to fail the gate.
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
            env=_history_env(),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def _git_transport(root: Path, *args: str) -> str | None:
    """``_git_out`` for a command that talks to a remote, run without the transport-changing
    git variables (#1743 audit F9). ``args`` may begin with ``-c`` overrides."""
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
            env=_transport_safe_env(),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def _gh_out(args: list[str], cwd: Path) -> str | None:
    if shutil.which("gh") is None:
        return None
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["gh", *args],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


#: GitHub serves at most 3000 files per pull request, 100 per page.
_PR_FILES_PAGE_SIZE = 100
_PR_FILES_MAX_PAGES = 30


def _rest_json(args: list[str], cwd: Path) -> Any | None:
    out = _gh_out(["api", *args], cwd=cwd)
    if out is None:
        return None
    try:
        return json.loads(out)
    except (json.JSONDecodeError, ValueError):
        return None


def _open_pr_base(root: Path, branch: str, remote: str = "origin") -> str | None:
    """The base branch of ``branch``'s open PR over REST, or None when it cannot be read."""
    try:
        from open_pr_probe import repo_slug
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.open_pr_probe import repo_slug
    slug = repo_slug(root, remote)
    if slug is None or not branch or branch == "HEAD":
        return None
    owner = slug.split("/", 1)[0]
    pulls = _rest_json(
        [f"repos/{slug}/pulls?head={owner}:{branch}&state=open&per_page=1"], cwd=root
    )
    if not isinstance(pulls, list) or not pulls or not isinstance(pulls[0], dict):
        return None
    base = pulls[0].get("base")
    ref = base.get("ref") if isinstance(base, dict) else None
    return ref if isinstance(ref, str) and ref.strip() else None


def _rest_open_pr_files(root: Path, slug: str, branch: str) -> set[str] | None:
    """Files of ``branch``'s open PR over REST, or None when any read fails.

    REST is the transport that works where GraphQL is refused
    (docs/DEGRADED_MODE_CONTRACT.md); every page is read, and a page that
    cannot be read makes the whole set undeterminable rather than partial.
    """
    owner = slug.split("/", 1)[0]
    pulls = _rest_json(
        [f"repos/{slug}/pulls?head={owner}:{branch}&state=open&per_page=1"], cwd=root
    )
    if not isinstance(pulls, list) or not pulls or not isinstance(pulls[0], dict):
        return None
    number = pulls[0].get("number")
    if not isinstance(number, int):
        return None
    return _rest_pr_files(root, slug, number)


def _rest_pr_files(root: Path, slug: str, number: int) -> set[str] | None:
    """Every file of PR ``number`` over REST, or None when any page cannot be read."""
    files: set[str] = set()
    for page in range(1, _PR_FILES_MAX_PAGES + 1):
        data = _rest_json(
            [f"repos/{slug}/pulls/{number}/files?per_page={_PR_FILES_PAGE_SIZE}&page={page}"],
            cwd=root,
        )
        if not isinstance(data, list):
            return None
        for item in data:
            if not isinstance(item, dict) or not item.get("filename"):
                return None
            files.add(str(item["filename"]))
        if len(data) < _PR_FILES_PAGE_SIZE:
            return files
    return None  # more pages than GitHub serves: the set cannot be complete


def _graphql_open_pr_files(root: Path, branch: str) -> set[str] | None:
    out = _gh_out(["pr", "view", branch, "--json", "files"], cwd=root)
    if not out:
        return None
    try:
        data = json.loads(out)
    except (json.JSONDecodeError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("files"), list):
        return None
    return {
        str(item.get("path"))
        for item in data["files"]
        if isinstance(item, dict) and item.get("path")
    }


def _open_pr_files(root: Path, branch: str, remote: str = "origin") -> set[str] | None:
    """Files of ``branch``'s open PR: REST first, GraphQL second, else None."""
    if not branch or branch == "HEAD":
        return None
    try:
        from open_pr_probe import repo_slug
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.open_pr_probe import repo_slug
    slug = repo_slug(root, remote)
    if slug is not None:
        files = _rest_open_pr_files(root, slug, branch)
        if files is not None:
            return files
    return _graphql_open_pr_files(root, branch)


def _remote_branch_rev(root: Path, remote: str, branch: str) -> str | None:
    """The remote's current tip of ``branch``, with its objects present locally.

    Asked of the remote itself, so a single-branch clone (no ``remote/branch``
    ref, no upstream) still gets an answer. Objects are fetched without
    writing any ref. None when the remote cannot be read.

    The read removes the transport overrides found so far (#1743 audit F9): it is refused
    while a named transport-changing git variable is set, runs with those variables removed
    from the child's environment, and fixes the remote's ``uploadpack`` program to the
    default both by ``-c`` and by ``--upload-pack``. This is an accident barrier, not a
    security boundary (module docstring).
    """
    if _transport_env_set():
        return None
    neutral = (
        "-c",
        f"remote.{remote}.uploadpack=git-upload-pack",
        "-c",
        "protocol.ext.allow=never",
    )
    listed = _git_transport(
        root,
        *neutral,
        "ls-remote",
        "--upload-pack=git-upload-pack",
        "--heads",
        remote,
        f"refs/heads/{branch}",
    )
    if not listed:
        return None
    rev = listed.split()[0]
    if _git_out(root, "cat-file", "-e", f"{rev}^{{commit}}") is None:
        _git_transport(
            root,
            *neutral,
            "fetch",
            "--upload-pack=git-upload-pack",
            "--quiet",
            "--no-tags",
            "--no-write-fetch-head",
            remote,
            f"refs/heads/{branch}",
        )
        if _git_out(root, "cat-file", "-e", f"{rev}^{{commit}}") is None:
            return None
    return rev


#: More outgoing commits than this are not read one by one; the net diff alone is judged.
_AUTHORED_COMMIT_LIMIT = 500
_CC_HEADER = re.compile(r"^diff --cc (?P<path>.+)$", re.MULTILINE)


def _authored_files(root: Path, rev: str, tip: str, integrated: list[str]) -> set[str] | None:
    """Files the commits ``rev..tip`` author themselves, or None when that cannot be read.

    A commit already reachable from ``integrated`` (the published main) authors nothing in
    this push: merging it in only integrates it. A non-merge commit authors every file it
    changes; a merge commit authors only the files its combined diff (``--cc``) still shows,
    the hunks no parent supplied (a conflict resolution, an evil merge). Witness #1705: a
    merge of main into a stacked PR's branch read main's own changes as the push's scope
    expansion (lane GATE-EFFECT)."""
    listed = _git_out(root, "rev-list", "--parents", f"{rev}..{tip}", "--not", *integrated)
    if listed is None:
        return None
    rows = [line.split() for line in listed.splitlines() if line.strip()]
    if len(rows) > _AUTHORED_COMMIT_LIMIT:
        return None
    authored: set[str] = set()
    for row in rows:
        sha, parents = row[0], row[1:]
        if len(parents) > 1:
            out = _git_out(
                root, "-c", "core.quotePath=false", "diff-tree", "-r", "--cc", "--no-commit-id", sha
            )
            names = [m.group("path") for m in _CC_HEADER.finditer(out or "")]
        else:
            out = _git_out(
                root,
                "-c",
                "core.quotePath=false",
                "diff-tree",
                "-r",
                "--root",
                "--name-only",
                "--no-commit-id",
                sha,
            )
            names = [line for line in (out or "").splitlines() if line.strip()]
        if out is None or any(name.startswith('"') for name in names):
            return None
        authored.update(names)
    return authored


def _scope_expanding_files(
    root: Path | None, branch: str | None, remote: str | None, source: str | None = None
) -> list[str] | None:
    """Non-generated files the outgoing commits touch outside the open PR.

    The outgoing commits are those ``source`` (the pushed revision, HEAD by default) holds
    beyond the remote branch tip. A file is counted only when those commits author it: a
    change that arrives only by integrating commits already on the published main is not
    the push's (``_authored_files``).

    ``[]`` means every outgoing file is already in the PR. None means the set
    could not be determined -- the PR's files or the remote tip were unreadable
    -- and the caller denies (E6): an unknown scope is never an in-scope push.
    """
    try:
        from l4_local import current_branch
        from sync_generated_artifacts import is_generated_path
    except ImportError:  # pragma: no cover - package import
        try:
            from ops.autonomy.l4_local import current_branch
            from ops.scripts.sync_generated_artifacts import is_generated_path
        except ImportError:
            return None

    if root is None:
        return None
    target = branch if branch and branch != "HEAD" else current_branch(root)
    if not target or target == "HEAD":
        return None
    remote_name = remote or "origin"
    pr_files = _open_pr_files(root, target, remote_name)
    if pr_files is None:
        return None
    rev = _remote_branch_rev(root, remote_name, target)
    if not rev:
        return None
    tip = _git_out(root, "rev-parse", "--verify", "-q", f"{source or 'HEAD'}^{{commit}}")
    if not tip:
        return None
    out = _git_out(root, "diff", "--name-only", f"{rev}..{tip}")
    if out is None:
        return None
    outgoing = [line.strip() for line in out.splitlines() if line.strip()]
    base_ref = _git_out(root, "rev-parse", "--verify", f"{remote_name}/main")
    if base_ref:
        branch_diff = _git_out(root, "diff", "--name-only", f"{base_ref}...{tip}")
        branch_files = {line.strip() for line in (branch_diff or "").splitlines() if line.strip()}
        outgoing = [f for f in outgoing if f in branch_files]
        integrated = [base_ref]
        # A stacked PR's base is its parent PR's branch: commits already on it are the
        # parent's, judged by the parent's own footprint, so merging them in authors nothing
        # here (#1705, stacked-footprint against the correct base).
        pr_base = _open_pr_base(root, target, remote_name)
        if pr_base and pr_base != "main":
            parent_tip = _remote_branch_rev(root, remote_name, pr_base)
            if parent_tip:
                integrated.append(parent_tip)
        authored = _authored_files(root, rev, tip, integrated)
        if authored is not None:
            outgoing = [f for f in outgoing if f in authored]
    return [
        f
        for f in outgoing
        if f not in pr_files
        and not is_generated_path(f)
        and not in_declared_briefs_scope(target, f)
    ]


def _open_pr(root: Path | None, branch: str | None, remote: str | None) -> bool | None:
    try:
        from l4_local import current_branch
        from open_pr_probe import open_pr_for_branch
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.l4_local import current_branch
        from ops.autonomy.open_pr_probe import open_pr_for_branch
    if root is None:
        return None
    # `git push origin HEAD` names the checked-out branch; a detached HEAD has
    # no branch and therefore no PR to advance.
    target = branch if branch and branch != "HEAD" else current_branch(root)
    if not target or target == "HEAD":
        return None
    return open_pr_for_branch(root, target, remote=remote or "origin")


#: A campaign's CTO grant file (cto-grants.schema.json), read only as committed at the
#: published main: authored by the master CTO by pull request, never by a lane branch.
_GRANT_FILE = re.compile(
    r"^docs/campaigns/(?P<campaign>[A-Za-z0-9][A-Za-z0-9._-]*)/cto-grants\.json$"
)
_GRANT_KEYS = frozenset({"grantor", "grantee", "paths", "granted_at"})
_SESSION_TRAILER = re.compile(r"^Claude-Session:\s*(\S+)\s*$", re.MULTILINE | re.IGNORECASE)


def _valid_grant(entry: Any) -> bool:
    if not isinstance(entry, dict) or set(entry) != _GRANT_KEYS:
        return False
    if not all(isinstance(entry[k], str) and entry[k].strip() for k in _GRANT_KEYS - {"paths"}):
        return False
    paths = entry["paths"]
    return (
        isinstance(paths, list)
        and bool(paths)
        and all(isinstance(path, str) and path.strip() and ".." not in path for path in paths)
    )


def _issued_by(root: Path, ref: str, rel: str, grantee: str) -> bool:
    """True when a commit at ``ref`` that added ``grantee`` to ``rel`` names ``grantee`` as
    its own session, or when that cannot be read (a grantee never issues its own grant)."""
    log = _git_out(root, "log", "--format=%x01%B", f"-S{grantee}", ref, "--", rel)
    if log is None:
        return True
    bodies = [body for body in log.split("\x01") if body.strip()]
    if not bodies:
        return True
    for body in bodies:
        for value in _SESSION_TRAILER.findall(body):
            if value.rstrip("/").rsplit("/", 1)[-1] == grantee:
                return True
    return False


_REMOTE_IDENTITY = re.compile(
    r"^(?:(?:ssh|git\+ssh)://)?(?:[^@/]+@)?(?P<host>[^:/]+)[:/](?P<slug>[^/]+/[^/]+?)(?:\.git)?/?$"
)
_HTTP_IDENTITY = re.compile(
    r"^(?:https?|git)://(?:[^@/]+@)?(?P<host>[^/:]+)(?::\d+)?/(?P<slug>[^/]+/[^/]+?)(?:\.git)?/?$"
)


def _remote_identity(url: str) -> str | None:
    """The repository a remote URL names: ``host/owner/name`` (lowercased) for a hosted URL,
    the resolved directory for a local path or ``file://`` URL, else None (unknown)."""
    url = url.strip()
    if not url:
        return None
    for pattern in (_HTTP_IDENTITY, _REMOTE_IDENTITY):
        match = pattern.match(url)
        if match and "://" not in match.group("slug"):
            return f"{match.group('host')}/{match.group('slug')}".lower()
    if url.startswith("file://"):
        url = url[len("file://") :]
    if url.startswith("/") or url.startswith("."):
        try:
            return str(Path(url).resolve())
        except OSError:
            return None
    return None


def _push_bound_to_fetch(root: Path, remote: str) -> bool:
    """True when every URL ``git push <remote>`` writes to names the repository its fetch
    URL names, both read after ``insteadOf`` / ``pushInsteadOf`` rewrites (``git remote
    get-url`` applies them). A grant read from the fetch URL authorises only a push that
    lands in that same repository (auditor finding F3 on #1743); anything unreadable or
    different is False (fail closed)."""
    fetch = _git_out(root, "remote", "get-url", remote)
    pushes = _git_out(root, "remote", "get-url", "--push", "--all", remote)
    if not fetch or not pushes:
        return False
    named = _remote_identity(fetch)
    if named is None:
        return False
    return all(_remote_identity(url) == named for url in pushes.splitlines() if url.strip())


def verified_remote_main(root: Path, remote: str = "origin") -> str | None:
    """The tip of ``remote``'s main as the remote itself publishes it, or None (fail closed).

    ``refs/remotes/<remote>/main`` is a local ref the gated session can move
    (``git update-ref``), so a grant or registry read there binds to whatever the session
    put there (auditor finding F1 on #1743). The tip is asked of the remote (``ls-remote``;
    its objects fetched without writing any ref, ``_remote_branch_rev``) and, when the remote
    is a GitHub repository, must equal REST ``commits/main``. Anything unreadable or
    disagreeing is None. Every reader of CTO grants and registries in this gate reads at this
    sha, never at the local ref (CTO DIRECTIVE M-FR01-027).

    The remote asked is the one the push writes to: when the push URL (after rewrites)
    names a different repository from the fetch URL, there is no verified main (auditor
    finding F3 on #1743)."""
    if not _push_bound_to_fetch(root, remote):
        return None
    sha = _remote_branch_rev(root, remote, "main")
    if not sha:
        return None
    try:
        from open_pr_probe import repo_slug
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.open_pr_probe import repo_slug
    slug = repo_slug(root, remote)
    if slug is not None:
        published = _rest_json([f"repos/{slug}/commits/main"], cwd=root)
        if not isinstance(published, dict) or published.get("sha") != sha:
            return None
    return sha


def _registered_session() -> tuple[str, set[str]] | None:
    """(the CTO this session registered under, this session's own ids) for a swarm child or
    an auditor, or None when the role is absent, another role, or unreadable."""
    roles = _session_role()
    # nosemgrep: l9.baseline.python.broad-except -- unreadable role: no registration
    try:
        record = roles.read_role(roles.current_session_id()) or {}
    except Exception:  # noqa: BLE001 - an unreadable role is no registration
        return None
    if record.get("role") not in {roles.ROLE_CHILD, roles.ROLE_AUDITOR}:
        return None
    cto = str(record.get("cto_session") or "").strip()
    own = {
        value.strip()
        for value in (record.get("remote_session_id"), record.get("session_id"))
        if isinstance(value, str) and value.strip()
    }
    return (cto, own) if cto and own else None


def _verified_auditor_tests(root: Path, rev: str, expanded: list[str]) -> list[str]:
    """Test paths whose every outgoing commit is a verified registered-auditor commit.

    Verified as the binding gate verifies an auditor commit a builder applies with
    ``git am`` (CTO ANSWER Q1): ``coding_agent_binding_gate.registered_auditors`` reads the
    ``auditors`` field of the committed ``cto-grants.json`` at the remote's own main
    (``verified_remote_main``) for this session's
    CTO (an entry the auditor added itself counts for nothing), and
    ``verify_auditor_commit`` requires the auditor trailer, exactly one ``Claude-Session``
    naming a registered auditor, the registered author, and test paths only. The trailer
    alone is forgeable text and admits nothing."""
    registered = _registered_session()
    if registered is None:
        return []
    cto = registered[0]
    try:
        import coding_agent_binding_gate as binding  # noqa: PLC0415 - the one auditor reader
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy import coding_agent_binding_gate as binding
    roles = _session_role()
    # The registry is read at the remote's own main, never the local origin/main ref
    # (auditor finding F1; one shared helper, CTO DIRECTIVE M-FR01-027).
    verified = verified_remote_main(root)
    if verified is None:
        return []
    auditors = binding.registered_auditors(root, cto, roles, ref=verified)
    if not auditors:
        return []
    admitted: list[str] = []
    for path in expanded:
        if not roles.is_test_path(path):
            continue
        listed = _git_out(root, "rev-list", f"{rev}..HEAD", "--", path)
        shas = [sha for sha in (listed or "").split() if sha]
        commits = binding._picked_commits(root, shas) if shas else None
        if not commits:
            continue
        if all(
            binding.verify_auditor_commit(commit, auditors, roles) is None for commit in commits
        ):
            admitted.append(path)
    return admitted


def _granted_remediation(root: Path, remote: str) -> list[str]:
    """Path patterns this session's CTO granted it in a committed ``cto-grants.json``.

    Only a grant read at the remote's own main (``verified_remote_main``; never the local
    ``refs/remotes/<remote>/main``, the lane branch, the working tree or a document the
    session itself published) counts, only when its grantee is this
    session, its grantor is the CTO this session registered under (swarm child or auditor),
    it is not a self-grant, and no commit of the grantee's own added it. Any read that fails
    grants nothing."""
    registered = _registered_session()
    if registered is None:
        return []
    cto, own = registered
    ref = verified_remote_main(root, remote)
    if ref is None:
        return []
    listing = _git_out(root, "ls-tree", "-r", "--name-only", ref, "--", "docs/campaigns")
    patterns: list[str] = []
    for rel in (listing or "").splitlines():
        match = _GRANT_FILE.match(rel.strip())
        if match is None:
            continue
        try:
            document = json.loads(_git_out(root, "show", f"{ref}:{rel.strip()}") or "")
        except ValueError:
            continue
        if not isinstance(document, dict) or document.get("schema") != "l9.cto-grants/v1":
            continue
        if document.get("campaign") != match.group("campaign"):
            continue
        for entry in document.get("grants") or []:
            if not _valid_grant(entry) or entry["grantor"] == entry["grantee"]:
                continue
            if entry["grantor"] != cto or entry["grantee"] not in own:
                continue
            if _issued_by(root, ref, rel.strip(), entry["grantee"]):
                continue
            patterns.extend(entry["paths"])
    return patterns


#: A lane spec document: docs/campaigns/<campaign>/<LANE>.md or .../lanes/<LANE>.md.
_LANE_SPEC = re.compile(
    r"^docs/campaigns/[A-Za-z0-9][A-Za-z0-9._-]*/(?:lanes/)?[A-Za-z0-9][A-Za-z0-9._-]*\.md$"
)


def _is_lane_spec(path: str) -> bool:
    return bool(_LANE_SPEC.match(path)) and PurePosixPath(path).name.lower() != "readme.md"


def _lane_spec_admission(
    root: Path, branch: str | None, remote: str, expanded: list[str]
) -> list[str]:
    """The lane's one spec document, when this push adds it to a PR that carries none yet.

    SPEC-IN-PR/CL8 requires the lane spec inside the lane's PR, and the footprint check
    refused it as scope expansion (witnesses: l9-ci-core#467
    ``docs/campaigns/ci-fr01/COST-JUDGE-467.md``, core#462). Exactly one path is admitted:
    none when the PR already carries a lane spec, none when the push adds two. Only the path
    is judged, never the content, so a spec authorises no other file (M-FR01-017)."""
    try:
        from l4_local import current_branch
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.l4_local import current_branch
    specs = [path for path in expanded if _is_lane_spec(path)]
    if len(specs) != 1:
        return []
    target = branch if branch and branch != "HEAD" else current_branch(root)
    if not target or target == "HEAD":
        return []
    pr_files = _open_pr_files(root, target, remote)
    if pr_files is None or any(_is_lane_spec(path) for path in pr_files):
        return []
    return specs


def _lane_remediation(
    root: Path | None, branch: str | None, remote: str | None, expanded: list[str]
) -> list[str]:
    """The outgoing out-of-footprint files the lane's CTO authorised as its remediation
    (ruling FR-M2, bound per CTO DIRECTIVE M-FR01-017).

    Authorisation comes only from a CTO-issued grant committed at the published main
    (``_granted_remediation``): a path matching a pattern the session's CTO granted it
    (``fnmatch``, or a granted directory prefix), the CTO-PATHS-GRANT semantics. A lane spec
    on the remote branch is a document the builder publishes itself, so it authorises
    nothing (the two-publication bypass: publish a spec naming a file, then push the file).
    Neither does the auditor trailer, which is text any commit can carry (A3b, CA-Q3).
    Witnesses: #1732, #1727, #1716, #1695.

    One more path is admitted with no grant: the lane's own spec document
    (``_lane_spec_admission``, CTO DIRECTIVE M-FR01-021, SPEC-IN-PR/CL8). Its presence
    authorises nothing else; its content is never read."""
    if root is None or not expanded:
        return []
    admitted = _lane_spec_admission(root, branch, remote or "origin", expanded)
    target = branch if branch and branch != "HEAD" else None
    if target is None:
        try:
            from l4_local import current_branch
        except ImportError:  # pragma: no cover - package import
            from ops.autonomy.l4_local import current_branch
        target = current_branch(root)
    rev = _remote_branch_rev(root, remote or "origin", target) if target else None
    if rev:
        admitted.extend(
            path for path in _verified_auditor_tests(root, rev, expanded) if path not in admitted
        )
    patterns = _granted_remediation(root, remote or "origin")
    if not patterns:
        return admitted
    for path in expanded:
        if path in admitted:
            continue
        for pattern in patterns:
            if fnmatch.fnmatch(path, pattern) or path.startswith(pattern.rstrip("/") + "/"):
                admitted.append(path)
                break
    return admitted


def _spent_pr_decision(
    root: Path | None, branch: str | None, remote: str, shown: str
) -> dict[str, Any] | None:
    """The refusal for a branch whose pull request has merged or closed, else None.

    A PR that merged while the session worked leaves no remote branch tip, which reads
    exactly like an unreadable scope; ``open_pr_probe.pr_state_for_branch`` tells the two
    apart. The raw-push plane asks only for an unreadable footprint, the publisher before
    every push attempt. It only ever refuses; None (PR still open, no PR, or the read
    failed) leaves the caller's own ruling in place.
    """
    if root is None:
        return None
    try:
        from l4_local import current_branch
        from open_pr_probe import pr_state_for_branch
    except ImportError:  # pragma: no cover - package import
        try:
            from ops.autonomy.l4_local import current_branch
            from ops.autonomy.open_pr_probe import pr_state_for_branch
        except ImportError:
            return None
    target = branch if branch and branch != "HEAD" else current_branch(root)
    if not target or target == "HEAD":
        return None
    # nosemgrep: l9.baseline.python.broad-except -- a probe fault keeps `undeterminable`
    try:
        state = pr_state_for_branch(root, target, remote=remote or "origin")
    except Exception:  # noqa: BLE001 - a probe fault is never a ruling
        return None
    if not state or state.get("state") not in {"merged", "closed"}:
        return None
    number = state.get("number")
    if state["state"] == "merged":
        when = state.get("merged_at") or "an unrecorded time"
        who = f" by {state['merged_by']}" if state.get("merged_by") else ""
        reason = (
            f"stop: PR #{number} merged at {when}{who}; its branch is gone. Nothing more "
            f"can be pushed to {shown!r}: a branch name is never reused after its PR merges "
            "(reused_after_merge). New commits publish from a fresh branch through "
            "`PR_REMEDIATE=0 make pr`"
        )
    else:
        when = state.get("closed_at") or "an unrecorded time"
        reason = (
            f"stop: PR #{number} was closed at {when} without merging; {shown!r} has no open "
            "PR to update. Reopen the PR, or publish the commits as a new PR through "
            "`PR_REMEDIATE=0 make pr`"
        )
    return {
        "allowed": False,
        "kind": state["state"],
        "pr": number,
        "merged_at": state.get("merged_at") or "",
        "merged_by": state.get("merged_by") or "",
        "closed_at": state.get("closed_at") or "",
        "reason": reason,
    }


# --------------------------------------------------------------------------
# Conflict-free in-place remediation (CANONICAL_LAW §6.2.24, ADR-0060)
#
# ADR-0052 routed every out-of-footprint file to a stacked child PR to keep a fix
# from colliding with newer open PRs. That reason holds only where another open PR
# would actually conflict. A file no other open PR touches, or one every such PR
# merges cleanly with, is admitted onto the PR being remediated. Anything the probe
# cannot read admits nothing (E6): the push falls back to the ADR-0052 refusal.

#: Open-PR listing pages read before the set counts as incomplete.
_OPEN_PRS_MAX_PAGES = 10
#: A fetch of another PR's head may move more objects than a metadata read.
_FETCH_TIMEOUT_SECONDS = 120


def _other_open_prs(root: Path, slug: str, branch: str) -> list[dict[str, Any]] | None:
    """Every open PR of ``slug`` except ``branch``'s own, or None when unreadable."""
    rows: list[dict[str, Any]] = []
    for page in range(1, _OPEN_PRS_MAX_PAGES + 1):
        data = _rest_json(
            [f"repos/{slug}/pulls?state=open&per_page={_PR_FILES_PAGE_SIZE}&page={page}"],
            cwd=root,
        )
        if not isinstance(data, list):
            return None
        for item in data:
            if not isinstance(item, dict):
                return None
            head = item.get("head") if isinstance(item.get("head"), dict) else {}
            number = item.get("number")
            ref, sha = head.get("ref"), head.get("sha")
            if not isinstance(number, int) or not ref or not sha:
                return None
            if ref == branch:
                continue
            rows.append({"number": number, "head": str(ref), "head_sha": str(sha)})
        if len(data) < _PR_FILES_PAGE_SIZE:
            return rows
    return None


def _fetch_pr_head(root: Path, remote: str, number: int, sha: str) -> bool:
    """Bring PR ``number``'s head objects in without writing a ref; True when ``sha`` is
    then present locally."""
    if _git_out(root, "cat-file", "-e", f"{sha}^{{commit}}") is not None:
        return True
    if _transport_env_set():
        return False
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [
                "git",
                "-C",
                str(root),
                "-c",
                f"remote.{remote}.uploadpack=git-upload-pack",
                "-c",
                "protocol.ext.allow=never",
                "fetch",
                "--quiet",
                "--no-tags",
                "--no-write-fetch-head",
                "--upload-pack=git-upload-pack",
                remote,
                f"refs/pull/{number}/head",
            ],
            capture_output=True,
            text=True,
            timeout=_FETCH_TIMEOUT_SECONDS,
            check=False,
            env=_transport_safe_env(),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    if proc.returncode != 0:
        return False
    return _git_out(root, "cat-file", "-e", f"{sha}^{{commit}}") is not None


def _merge_tree_conflicts(root: Path, ours: str, theirs: str) -> set[str] | None:
    """Conflicted paths of ``git merge-tree --write-tree ours theirs``; None when the
    probe cannot run (old git, unrelated histories, a missing object).

    ``merge-tree`` exits 1 both for a conflicted merge and for an argument it cannot
    resolve, so both objects are checked first and a conflict result must lead with
    the tree id it wrote: anything else is a probe that did not run, never "clean"."""
    for rev in (ours, theirs):
        if _git_out(root, "cat-file", "-e", f"{rev}^{{commit}}") is None:
            return None
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(root), "merge-tree", "--write-tree", "--name-only", ours, theirs],
            capture_output=True,
            text=True,
            timeout=_FETCH_TIMEOUT_SECONDS,
            check=False,
            env=_history_env(),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode == 0:
        return set()
    lines = proc.stdout.splitlines()
    if proc.returncode != 1 or not lines or not re.fullmatch(r"[0-9a-f]{40}", lines[0].strip()):
        return None
    conflicts: set[str] = set()
    for line in lines[1:]:
        line = line.strip()
        # --name-only prints the tree id, then bare paths, then informational lines
        # that carry spaces ("Auto-merging X", "CONFLICT (content): ...").
        if not line or " " in line or re.fullmatch(r"[0-9a-f]{40}", line):
            continue
        conflicts.add(line)
    return conflicts


def _conflict_free_expansion(
    root: Path | None,
    branch: str | None,
    remote: str | None,
    expanded: list[str],
    source: str | None = None,
) -> tuple[list[str], list[str]]:
    """The out-of-footprint files no other open PR would conflict on.

    Returns ``(admitted, blockers)``. A file is admitted when every other open PR
    touching it merges cleanly with the pushed revision under ``git merge-tree`` (a PR
    stacked on this branch is judged the same way: the probe's merge base is this
    branch, so a clean probe is exactly a clean propagation). Unreadable telemetry
    admits nothing and names why in ``blockers``."""
    if root is None or not expanded:
        return [], []
    try:
        from l4_local import current_branch
        from open_pr_probe import repo_slug
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.l4_local import current_branch
        from ops.autonomy.open_pr_probe import repo_slug
    remote_name = remote or "origin"
    target = branch if branch and branch != "HEAD" else current_branch(root)
    slug = repo_slug(root, remote_name)
    tip = _git_out(root, "rev-parse", "--verify", "-q", f"{source or 'HEAD'}^{{commit}}")
    if not target or target == "HEAD" or slug is None or not tip:
        return [], ["the branch, repository or pushed revision could not be resolved"]
    others = _other_open_prs(root, slug, target)
    if others is None:
        return [], ["the open pull requests could not be read"]
    wanted = set(expanded)
    touching: dict[str, list[int]] = {path: [] for path in expanded}
    blockers: list[str] = []
    blocked: set[str] = set()
    for pr in others:
        files = _rest_pr_files(root, slug, pr["number"])
        if files is None:
            return [], [f"the files of #{pr['number']} could not be read"]
        shared = wanted & files
        if not shared:
            continue
        for path in shared:
            touching[path].append(pr["number"])
        if not _fetch_pr_head(root, remote_name, pr["number"], pr["head_sha"]):
            return [], [f"#{pr['number']}'s head could not be fetched for the merge probe"]
        conflicts = _merge_tree_conflicts(root, tip, pr["head_sha"])
        if conflicts is None:
            return [], [f"the merge probe against #{pr['number']} could not run"]
        clash = sorted(shared & conflicts)
        if clash:
            blocked.update(clash)
            blockers.append(f"#{pr['number']} conflicts on {clash}")
    admitted = [path for path in expanded if path not in blocked]
    return admitted, blockers


def open_pr_update_decision(
    root: Path | None,
    branch: str | None,
    remote: str = "origin",
    *,
    label: str | None = None,
    source: str | None = None,
    recheck_state: bool = False,
) -> dict[str, Any]:
    """CANONICAL_LAW §6.2.10 item 2 / ADR-0052 for one update to an open PR's branch.

    The single decision every publication transport applies to an open PR (#1616): the
    raw-push verdict above, and ``open_pr_after_gate.sh`` through the ``footprint`` CLI,
    so ``make pr`` can no longer add files a raw ``git push`` would be refused. Outgoing
    non-generated files outside the PR's footprint refuse and route to a stacked child PR;
    a session holding an auditor assignment receipt is judged by the A3b contribution
    decision instead (CA-Q3). An undeterminable footprint refuses (E6): as ``merged`` or
    ``closed`` when the branch's PR is shown to have landed or closed, else as
    ``undeterminable``. With ``recheck_state`` (the publisher, before every push attempt)
    the PR's state is read first, so a PR that merged or closed since the caller looked is
    refused even when its branch and files still read cleanly. It never decides
    a first publication: callers reach it only for a branch whose PR is open.

    Returns ``{"allowed": bool, "kind": str, ...}`` with a ``reason`` when refused.
    """
    shown = label or branch or "the current branch"
    if recheck_state:
        spent = _spent_pr_decision(root, branch, remote, shown)
        if spent is not None:
            return spent
    expanded = (
        _scope_expanding_files(root, branch, remote, source=source)
        if source is not None
        else _scope_expanding_files(root, branch, remote)
    )
    if expanded is None:
        spent = None if recheck_state else _spent_pr_decision(root, branch, remote, shown)
        if spent is not None:
            return spent
        return {
            "allowed": False,
            "kind": "undeterminable",
            "reason": (
                f"the scope of {shown!r}'s open PR is undeterminable (its files or the "
                "remote branch tip could not be read), so the ADR-0052 File-Scope check "
                "cannot run; an unknown scope is not an in-scope push (E6)"
            ),
        }
    admitted = _lane_remediation(root, branch, remote, expanded) if expanded else []
    expanded = [path for path in expanded if path not in admitted]
    if holds_assignment_receipt() or _registered_auditor():
        # A3b / AUD-SUCC-RETIRE: an auditor (a registered auditor role, or a session holding
        # an assignment receipt) is judged by the contribution decision for EVERY update, so
        # an in-footprint push onto the producer's branch is refused too, and an auditor
        # without a receipt updates no PR at all; every other session keeps the rules below.
        target = branch
        if not target or target == "HEAD":
            target = (_git_out(root, "rev-parse", "--abbrev-ref", "HEAD") if root else None) or ""
        decision = contribution_admission(root, target, remote) if root else None
        if decision and decision["admitted"]:
            return {"allowed": True, "kind": "auditor_contribution", "decision": decision}
        reasons = decision["reasons"] if decision else ["no workspace root"]
        pr = (decision or {}).get("pr") or shown
        return {
            "allowed": False,
            "kind": "auditor_not_admitted",
            "reason": (
                f"auditor contribution to {pr!r} not admitted: {reasons}. Only new "
                "tests/**/test_*.py from the lane PR's assigned auditor, on its own branch "
                "stacked on the lane PR, are admitted (AUD-SUCC-RETIRE)."
            ),
        }
    if expanded:
        # CANONICAL_LAW §6.2.24 / ADR-0060: a remediation lands on the PR it fixes unless
        # another open PR would really conflict on the file.
        free, blockers = _conflict_free_expansion(root, branch, remote, expanded, source)
        remaining = sorted(path for path in expanded if path not in free)
        if not remaining:
            return {
                "allowed": True,
                "kind": "conflict_free_expansion",
                "expanded": sorted(expanded),
            }
        return {
            "allowed": False,
            "kind": "scope_expansion",
            "expanded": remaining,
            "blockers": blockers,
            "reason": (
                f"push touches files outside {shown!r}'s existing PR scope that are not "
                f"admitted in place: {remaining} ({'; '.join(blockers) or 'no probe ran'}). "
                "A file another open PR would conflict on is published as a stacked PR via "
                "`PR_STACK=auto PR_REMEDIATE=0 make pr` (CANONICAL_LAW §6.2.24, ADR-0060)."
            ),
        }
    return {"allowed": True, "kind": "in_footprint", "expanded": []}


def first_publication_verdict(command: str, *, root: Path | None) -> str | None:
    """Deny reason when ``command`` performs a first publication, else None.

    Pure parsing decides whether the command publishes at all; only a command
    that does reaches the GitHub probe, so a read-only or local git command can
    never be delayed or denied by this plane. A probe that cannot answer denies.
    """
    if not command or not command.strip():
        return None
    # nosemgrep: l9.baseline.python.broad-except -- parse fault is never an allow
    try:
        forms = publication_forms(command, root=root)
    except Exception:  # noqa: BLE001 - a parse fault must not become an allow
        if _PUBLISH_TEXT_RE.search(command):
            return _deny("git push / gh pr create", "the command could not be parsed")
        return None
    if not forms:
        return None
    if breakglass_reason():
        return None
    line_overrides = _line_destination_overrides(strip_heredoc_bodies(command))
    for form in forms:
        if form["form"] == "gh pr create":
            return _deny("gh pr create", "it opens a pull request outside make pr", is_first=True)
        if form.get("undeterminable"):
            detail = f"its effect is undeterminable: {form['undeterminable']}"
            return _deny("git <alias>", detail, is_first=True)
        if form.get("whole_repo"):
            what = form["form"] if form["form"] != "git push" else f"git push {form['whole_repo']}"
            return _deny(what, "it publishes every ref at once", is_first=True)
        push_root, selected = _bind_root(form, root)
        if selected and push_root is None:
            return _deny(
                "git push",
                "the repository named by --git-dir/--work-tree/-C/GIT_DIR or a leading cd "
                "could not be resolved",
                is_first=True,
            )
        try:
            answer = _open_pr(push_root, form.get("branch"), form.get("remote"))
        except Exception as exc:  # noqa: BLE001 - probe fault is undeterminable state
            answer = None
            detail = f"open-PR state undeterminable: {type(exc).__name__}: {exc}"
        else:
            detail = "open-PR state undeterminable (gh/network/remote unavailable)"
        branch = form.get("branch") or "the current branch"
        if branch == "HEAD":
            branch = "the current branch"
        if answer is True:
            refspecs = [
                *_push_refspec_overrides(push_root, form.get("remote")),
                *_push_remote_overrides(push_root, form),
            ]
            if refspecs:
                return _deny(
                    "git push",
                    "configuration or environment can change what it sends or where it is "
                    "transferred ("
                    + "; ".join(refspecs)
                    + "), so the footprint judged is not the push git makes (fail closed)",
                    is_first=False,
                )
        destination = [
            *(form.get("destination_overrides") or []),
            *line_overrides,
            *(_push_destination_config(push_root, form.get("remote")) if answer is True else []),
        ]
        if answer is True and destination:
            # Auditor finding F4 on #1743: grants and the auditor registry are read from the
            # repository the configured remote names, but this push sets configuration for its
            # own run that can send it elsewhere (`git -c remote.origin.pushurl=…`, a URL
            # rewrite, an include, a GIT_CONFIG_* environment form). Nothing is admitted
            # beyond the PR's own footprint: no grant, no auditor admission.
            outside = _scope_expanding_files(push_root, form.get("branch"), form.get("remote"))
            if outside is None or outside:
                overrides = ", ".join(destination)
                return _deny(
                    "git push",
                    f"it sets its own destination configuration ({overrides}), so nothing "
                    f"outside {branch!r}'s PR footprint is admitted: {outside or 'unreadable'}",
                    is_first=False,
                )
        if answer is True:
            update = open_pr_update_decision(
                push_root,
                form.get("branch"),
                str(form.get("remote") or "origin"),
                label=branch,
                source=form.get("source"),
            )
            if not update["allowed"]:
                return _deny("git push", update["reason"], is_first=False)
            continue
        if answer is False:
            return _deny("git push", f"no open pull request for {branch!r}", is_first=True)
        return _deny("git push", detail, is_first=True)
    return None


# --------------------------------------------------------------------------
# Auditor contribution decision (A3b, conformance-auditor-2026-12-08; CA-Q3, CA-Q5)
#
# One decision for every publication route: the raw-push verdict below, the
# publisher (open_pr_after_gate.sh, every push attempt) and the local gate's
# expected-red branch (run_pr_gate.sh) all call contribution_admission, the
# shell ones through the ``contribution`` CLI. It only ever ADMITS files a
# verified, assigned auditor adds as new live test modules; it never widens what
# a session without an assignment receipt may publish (CA-Q3 Q2). Every value it
# cannot read is a reason, so the result is not admitted (L9-UNKNOWN-001).


def _session_role() -> Any:
    try:
        import session_role
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy import session_role
    return session_role


def holds_assignment_receipt() -> bool:
    """True when this host session has an A3 assignment receipt on disk.

    Only selects which decision applies; the receipt proves nothing by itself
    (``session_role.assignment_decision`` re-derives it from host evidence).
    """
    # nosemgrep: l9.baseline.python.broad-except -- probe fault: stricter path
    try:
        roles = _session_role()
        sid = roles.current_session_id()
        return bool(sid) and roles.evidence_assignment_path(sid).is_file()
    except Exception:  # noqa: BLE001 - a probe fault selects the unchanged (stricter) path
        return False


def _registered_auditor() -> bool:
    """True when this session registered the auditor role (a narrowing record). A probe
    fault is treated as an auditor: the stricter decision applies."""
    # nosemgrep: l9.baseline.python.broad-except -- probe fault: stricter path
    try:
        return bool(_session_role().is_auditor())
    except Exception:  # noqa: BLE001 - a probe fault selects the stricter path
        return True


def _open_pr_number(root: Path, branch: str, remote: str = "origin") -> tuple[str, int] | None:
    """(owner/name, number) of ``branch``'s open PR over REST, or None."""
    try:
        from open_pr_probe import repo_slug
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.open_pr_probe import repo_slug
    slug = repo_slug(root, remote)
    if slug is None:
        return None
    owner = slug.split("/", 1)[0]
    pulls = _rest_json(
        [f"repos/{slug}/pulls?head={owner}:{branch}&state=open&per_page=1"], cwd=root
    )
    if not isinstance(pulls, list) or len(pulls) != 1 or not isinstance(pulls[0], dict):
        return None
    number = pulls[0].get("number")
    return (slug, number) if isinstance(number, int) else None


def _name_status(root: Path, tip: str) -> list[tuple[str, str]] | None:
    """``[(status, path)]`` of HEAD's own changes since it forked from ``tip``
    (``tip...HEAD``): a later commit on ``tip`` is not an outgoing change. A rename or copy
    also yields its source, so a renamed-away file is judged as a deletion."""
    out = _git_out(root, "diff", "--name-status", "-M", f"{tip}...HEAD")
    if out is None:
        return None
    entries: list[tuple[str, str]] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            return None
        entries.append((parts[0], parts[-1]))
        if parts[0][:1] in {"R", "C"} and len(parts) == 3:
            entries.append(("D" if parts[0][:1] == "R" else "C", parts[1]))
    return entries


def _authored_at(root: Path, tip: str, path: str) -> bool | None:
    """Whether ``path`` was already auditor-authored at the remote tip (not by the
    outgoing commits), as session_role judges authorship; None when unreadable."""
    roles = _session_role()
    if not roles.is_test_path(path):
        return False
    shown = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", "-C", str(root), "show", f"{tip}:{path}"],
        capture_output=True,
        check=False,
        timeout=20,
        env=_history_env(),
    )
    if shown.returncode == 0 and any(
        roles.AUDITOR_MARKER in line
        for line in shown.stdout.decode("utf-8", errors="replace").splitlines()[:10]
    ):
        return True
    log = _git_out(root, "log", "--format=%H%x00%B%x01", tip, "--", path)
    if log is None:
        return None
    return any(
        roles._carries_auditor_trailer(entry.strip("\n").partition("\x00")[2])
        for entry in log.split("\x01")
        if entry.strip()
    )


def _head_bytes(root: Path) -> Any:
    def read(path: str) -> bytes | None:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "-C", str(root), "show", f"HEAD:{path}"],
            capture_output=True,
            check=False,
            timeout=20,
            env=_history_env(),
        )
        return proc.stdout if proc.returncode == 0 else None

    return read


#: AUD-SUCC-RETIRE (AUD:278-314, :493): the auditor publishes its OWN stacked verification
#: PR on the lane PR. That PR integrates only through the authorized integration route, so
#: no admission ever makes it merge-ready, red or green.
AUDITOR_PR_NOT_MERGE_READY = (
    "an auditor verification PR is never merge-ready: it publishes the assigned auditor's "
    "criteria (red is expected) and integrates only through the authorized integration route"
)


def _lane_pull(root: Path, lane_pr: str, remote: str = "origin") -> dict[str, Any] | None:
    """{head_ref, state} of the lane PR ``owner/name#n`` over REST; None when unreadable or
    when it is not in this checkout's repository."""
    try:
        from open_pr_probe import repo_slug
    except ImportError:  # pragma: no cover - package import
        from ops.autonomy.open_pr_probe import repo_slug
    slug, _, number = lane_pr.partition("#")
    local = repo_slug(root, remote)
    if not number.isdigit() or local is None or local.lower() != slug.lower():
        return None
    pull = _rest_json([f"repos/{slug}/pulls/{number}"], cwd=root)
    head = pull.get("head") if isinstance(pull, dict) else None
    ref = head.get("ref") if isinstance(head, dict) else None
    if not isinstance(ref, str) or not ref.strip():
        return None
    return {"head_ref": ref, "state": pull.get("state")}


def contribution_admission(root: Path, branch: str, remote: str = "origin") -> dict[str, Any]:
    """Whether the outgoing commits on ``branch`` are an admissible auditor contribution.

    AUD-SUCC-RETIRE (AUD:278-314, :493) replaces the A3b push onto the lane PR's branch:
    the assigned auditor publishes its OWN verification branch stacked on the lane PR.

    * ``branch`` is the producer's branch (the lane PR's head): DENIED, whatever changes.
    * Otherwise ``branch`` is the auditor's own branch. Its changes are read against the
      lane PR's current head (``<lane tip>...HEAD``): new live test modules only
      (``session_role.contribution_scope_reasons``), or test files already
      auditor-authored at the lane tip. Its own open PR, when there is one, must target the
      lane PR's branch. A first publication (no own PR yet) is judged the same way, so the
      local gate's expected-red path admits it while red.
    * This session is the lane PR's assigned auditor (``session_role.assignment_decision``,
      which verifies the #1905/#1917 commission chain); every remote tip read is unchanged
      at the end.

    Returns ``{"admitted", "reasons", "pr", "lane_pr", "remote_tip", "contributed",
    "merge_ready", "merge_ready_reason"}``. ``merge_ready`` is always False
    (:data:`AUDITOR_PR_NOT_MERGE_READY`). Every value it cannot read is a reason, so the
    result is not admitted (L9-UNKNOWN-001).
    """
    try:
        from sync_generated_artifacts import is_generated_path
    except ImportError:  # pragma: no cover - package import
        from ops.scripts.sync_generated_artifacts import is_generated_path
    roles = _session_role()
    reasons: list[str] = []
    result: dict[str, Any] = {
        "admitted": False,
        "reasons": reasons,
        "pr": None,
        "lane_pr": None,
        "remote_tip": None,
        "contributed": [],
        "merge_ready": False,
        "merge_ready_reason": AUDITOR_PR_NOT_MERGE_READY,
    }
    lane_pr = roles.assigned_lane_pr()
    result["lane_pr"] = lane_pr
    if not lane_pr:
        reasons.append("no assignment receipt names this session's lane PR")
        reasons.extend(roles.assignment_decision(""))
        return result
    lane = _lane_pull(root, lane_pr, remote)
    if lane is None:
        reasons.append(f"the lane PR {lane_pr} could not be read in this repository")
        return result
    producer = str(lane["head_ref"])
    if lane.get("state") != "open":
        reasons.append(f"the lane PR {lane_pr} is not open")
    if branch == producer:
        reasons.append(
            f"auditor mutation of the producer's branch {producer!r} is denied "
            "(AUD-SUCC-RETIRE): publish the criteria as your own stacked PR on it with "
            "`PR_STACK=auto PR_REMEDIATE=0 make pr`"
        )
        return result
    lane_tip = _remote_branch_rev(root, remote, producer)
    if not lane_tip:
        reasons.append(f"the remote tip of the producer's branch {producer!r} could not be read")
        return result
    own_tip = _remote_branch_rev(root, remote, branch) if branch else None
    result["remote_tip"] = own_tip
    identity = _open_pr_number(root, branch, remote)
    if identity is not None:
        result["pr"] = f"{identity[0]}#{identity[1]}"
        base = _open_pr_base(root, branch, remote)
        if base != producer:
            reasons.append(
                f"{result['pr']} targets {base!r}, not the lane PR's branch {producer!r}"
            )
    entries = _name_status(root, lane_tip)
    if entries is None:
        reasons.append("the outgoing changes against the lane PR could not be read")
    else:
        added: list[tuple[str, str]] = []
        for status, path in entries:
            if is_generated_path(path):
                continue
            if status[:1] == "A":
                added.append((status, path))
                continue
            authored = _authored_at(root, lane_tip, path) if status[:1] == "M" else False
            if authored is None:
                reasons.append(f"{path}: authorship at the lane tip could not be read")
            elif not authored:
                reasons.append(
                    f"{path}: {status[:1]} of a file the auditor did not author "
                    "(implementation, configuration or a builder test)"
                )
        if added:
            reasons.extend(roles.contribution_scope_reasons(added, _head_bytes(root)))
            result["contributed"] = sorted(p for _s, p in added)
        elif not entries:
            reasons.append("no outgoing change against the lane PR to judge")
    reasons.extend(roles.assignment_decision(lane_pr))
    if _remote_branch_rev(root, remote, producer) != lane_tip or (
        own_tip and _remote_branch_rev(root, remote, branch) != own_tip
    ):
        reasons.append("remote head moved during evaluation; re-evaluate")
    result["admitted"] = not reasons
    return result


def _main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Open-PR update decisions: auditor contribution (A3b) and footprint (#1616)"
    )
    parser.add_argument("command", choices=("contribution", "footprint"))
    parser.add_argument("--root", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--remote", default="origin")
    parser.add_argument(
        "--if-receipt",
        action="store_true",
        help="exit 3 (not applicable) when this session holds no assignment receipt",
    )
    args = parser.parse_args(argv)
    if args.command == "footprint":
        # §6.2.10 item 2 for make pr (#1616): 0 = the update stays in the PR's
        # footprint (or is an admitted auditor contribution); anything else refuses.
        try:
            # The publisher asks before every push attempt, so the PR's state is re-read
            # each time: a PR that merged or closed since the last look refuses.
            update = open_pr_update_decision(
                Path(args.root), args.branch, args.remote, recheck_state=True
            )
        except Exception as exc:  # noqa: BLE001 - a fault is never an allow
            update = {"allowed": False, "kind": "error", "reason": f"decision failed: {exc}"}
        print(json.dumps(update, sort_keys=True))
        return 0 if update.get("allowed") is True else 1
    if args.if_receipt and not holds_assignment_receipt():
        print(json.dumps({"applies": False}))
        return 3
    try:
        decision = contribution_admission(Path(args.root), args.branch, args.remote)
    except Exception as exc:  # noqa: BLE001 - a fault is never an admission
        decision = {"admitted": False, "reasons": [f"decision failed: {exc}"]}
    print(json.dumps(decision, sort_keys=True))
    return 0 if decision.get("admitted") is True else 1


main = _main


__all__ = [
    "PUSH_BREAKGLASS_ENV",
    "breakglass_reason",
    "contribution_admission",
    "holds_assignment_receipt",
    "first_publication_verdict",
    "open_pr_update_decision",
    "publication_forms",
]


if __name__ == "__main__":
    sys.exit(_main())
