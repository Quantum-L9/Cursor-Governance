"""The one grammar for a peer-executable validation command.

This law used to live privately inside the Claude permission renderer, which
meant the renderer was the only layer that knew what a valid command was. Every
upstream layer — the campaign-source compiler, launchability inference — could
emit a command the renderer would later refuse, and the refusal arrived at
provider dispatch: after isolation, compile, bootstrap and arm.

`ls -1 'a' 'b' >/dev/null` is the exact shape that cost a campaign run. It was
synthesized by launchability, survived compile and admission, and died at the
permission ceiling because `>` composes two shell operations.

So the grammar moves here and the renderer becomes a consumer. Nothing about
the ceiling is relaxed in the move: the same operators, substitutions, inline
interpreters and git subcommands are rejected, for the same reasons. What
changes is *when* a producer finds out.

P1-F made these commands declarable by a task, so the ceiling is read the way
the shell and each program read their arguments, not by exact token match:

* a wrapper (`env`, `nice`, `timeout`, `xargs`, `exec`, `command`, ...) is looked
  through, and the command it runs is judged; `eval`, `sudo` and similar run
  something no ceiling can see and are refused;
* an inline program counts in a combined option cluster (`bash -lc`,
  `python3 -Ic`, `perl -lE`) and through long options (`node --eval`), but only
  among the interpreter's own options: `python3 -m pytest -c x` hands `-c` to
  pytest;
* git's global `-c` / `--config-env` can make any subcommand run a program
  (`-c core.fsmonitor=./x status`), so they are refused, as are `--exec-path`,
  `--ext-diff` and `--output` anywhere on the line.
"""

from __future__ import annotations

import shlex
from pathlib import Path

_SHELL_OPERATORS = frozenset({";", "&&", "||", "|", "&", ">", ">>", "<", "<<", "<<<"})

#: Executables that run arbitrary strings or another identity; never validation.
_REFUSED_EXECUTABLES = frozenset({"busybox", "doas", "eval", "gh", "su", "sudo"})

#: Commands that run the rest of the line as another command. The ceiling judges
#: the command they wrap. Each entry names the wrapper's options that consume the
#: next argument, so the wrapped executable is located exactly.
_WRAPPERS: dict[str, frozenset[str]] = {
    "command": frozenset(),
    "env": frozenset({"-u", "--unset", "-C", "--chdir"}),
    "exec": frozenset({"-a"}),
    "nice": frozenset({"-n", "--adjustment"}),
    "nohup": frozenset(),
    "setsid": frozenset(),
    "stdbuf": frozenset({"-i", "--input", "-o", "--output", "-e", "--error"}),
    "time": frozenset({"-f", "--format", "-o", "--output"}),
    "timeout": frozenset({"-s", "--signal", "-k", "--kill-after"}),
    "xargs": frozenset(
        {
            "-a",
            "--arg-file",
            "-d",
            "--delimiter",
            "-E",
            "-I",
            "-L",
            "--max-lines",
            "-n",
            "--max-args",
            "-P",
            "--max-procs",
            "-s",
            "--max-chars",
        }
    ),
}
#: Wrappers whose first operand is not the command (`timeout DURATION cmd`).
_WRAPPER_LEADING_OPERANDS = {"timeout": 1}


class _Interpreter:
    """How one program family takes an inline program from its own options."""

    def __init__(
        self,
        inline: str,
        *,
        valued: str = "",
        numeric: str = "",
        stop: str = "",
        inline_long: tuple[str, ...] = (),
        valued_long: tuple[str, ...] = (),
    ) -> None:
        self.inline = frozenset(inline)  # short letters that take a program
        self.valued = frozenset(valued)  # short letters whose value is the rest
        self.numeric = frozenset(numeric)  # short letters taking optional digits only
        self.stop = frozenset(stop)  # short letters ending interpreter options
        self.inline_long = inline_long
        self.valued_long = valued_long


_SHELL = _Interpreter("c", valued="oO")
_INTERPRETERS: dict[str, _Interpreter] = {
    **{
        name: _SHELL
        for name in ("ash", "bash", "csh", "dash", "fish", "ksh", "mksh", "sh", "tcsh", "zsh")
    },
    "python": _Interpreter("c", valued="WX", stop="m"),
    "pypy": _Interpreter("c", valued="WX", stop="m"),
    "node": _Interpreter(
        "ep",
        valued="rC",
        inline_long=("--eval", "--print"),
        valued_long=("--require", "--import", "--loader", "--conditions", "--input-type"),
    ),
    "nodejs": _Interpreter(
        "ep",
        valued="rC",
        inline_long=("--eval", "--print"),
        valued_long=("--require", "--import", "--loader", "--conditions", "--input-type"),
    ),
    "perl": _Interpreter("eE", valued="IMmxiFdD", numeric="0lC"),
    "ruby": _Interpreter("e", valued="IrCEFKx", numeric="0WT"),
}

#: GNU make reads a makefile from its own arguments with `--eval` / `-E`, and runs
#: recipes through whatever `SHELL` names; `MAKEFLAGS` re-enters both as options.
#: make permutes its arguments (`make build --eval=x`) and accepts any unique
#: abbreviation of a long option (`--ev=x`), so every argument is read.
_MAKE_EVAL_LONG = "--eval"
_MAKE_VALUED_SHORT = frozenset("CfIoW")
#: Characters that may precede `=` as part of a make assignment operator
#: (`:=`, `::=`, `:::=`, `+=`, `?=`, `!=`).
_MAKE_OPERATOR_PREFIX = frozenset(":+?!")
_MAKE_RESERVED_VARIABLES = frozenset(
    {"SHELL", ".SHELLFLAGS", "MAKEFLAGS", "MFLAGS", "GNUMAKEFLAGS", "MAKE", "MAKESHELL"}
)

_GIT_PREFIX_FLAGS = frozenset({"-C", "--git-dir", "--work-tree", "--namespace"})
_GIT_PREFIX_ASSIGNMENTS = ("--git-dir=", "--work-tree=", "--namespace=")
#: The only global options a git command may carry besides the prefix flags.
_GIT_GLOBAL_OPTIONS = frozenset({"--no-pager", "--no-replace-objects", "--literal-pathspecs"})
#: Options a read-only subcommand may take: an allow-list, so an option that
#: hands git a program to run (`-O`, `--open-files-in-pager`, `--textconv`,
#: `--ext-diff`, `--exec`, ...) or a file to write (`--output`) is refused by
#: not being on it. A value goes after `=` or in the next argument, which the
#: check reads as an operand.
_GIT_SUBCOMMAND_OPTIONS = frozenset(
    {
        "--abbrev",
        "--abbrev-commit",
        "--abbrev-ref",
        "--all",
        "--all-match",
        "--ancestry-path",
        "--author",
        "--basic-regexp",
        "--batch-check",
        "--branch",
        "--cached",
        "--committer",
        "--contains",
        "--count",
        "--date",
        "--decorate",
        "--deleted",
        "--dirstat",
        "--exclude",
        "--exclude-standard",
        "--exit-code",
        "--extended-regexp",
        "--files-with-matches",
        "--first-parent",
        "--fixed-strings",
        "--format",
        "--full-name",
        "--git-dir",
        "--graph",
        "--grep",
        "--heads",
        "--ignore-case",
        "--ignored",
        "--invert-grep",
        "--is-ancestor",
        "--is-inside-work-tree",
        "--line-number",
        "--long",
        "--max-count",
        "--merges",
        "--modified",
        "--name-only",
        "--name-status",
        "--no-color",
        "--no-merges",
        "--no-renames",
        "--no-textconv",
        "--no-ext-diff",
        "--null",
        "--numstat",
        "--oneline",
        "--others",
        "--porcelain",
        "--pretty",
        "--quiet",
        "--reverse",
        "--short",
        "--shortstat",
        "--show-toplevel",
        "--since",
        "--sort",
        "--stage",
        "--staged",
        "--stat",
        "--summary",
        "--symbolic-full-name",
        "--tags",
        "--until",
        "--untracked-files",
        "--verify",
        "--word-regexp",
        "--batch",
        "--check",
        "--diff-filter",
    }
)
#: Short options a read-only subcommand may take, alone or clustered (`-nw`).
#: `-O` (open files in a pager program) and `-p` are deliberately absent.
_GIT_SUBCOMMAND_SHORT = frozenset("abcEeFhHiIlLmnoqstuvwz")

# Read-only git subcommands a worker may run to prove its own work. A command
# that writes the index, the worktree or a remote is not validation.
SAFE_GIT_VALIDATION_COMMANDS = frozenset(
    {
        "cat-file",
        "check-ignore",
        "describe",
        "diff",
        "for-each-ref",
        "grep",
        "log",
        "ls-files",
        "merge-base",
        "rev-parse",
        "show",
        "status",
    }
)


class ValidationCommandError(ValueError):
    """A command no peer permission ceiling will admit.

    Raised by producers and consumers alike, so the diagnostic reads the same
    whether it surfaced at source preflight or at permission rendering.
    """


def _shell_tokens(value: str) -> tuple[str, ...]:
    lexer = shlex.shlex(value, posix=True, punctuation_chars=";&|<>")
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        return tuple(lexer)
    except ValueError as exc:
        raise ValidationCommandError(
            f"validation command is not valid shell syntax: {value!r}"
        ) from exc


def _skip_wrapper(tokens: tuple[str, ...], index: int, wrapper: str) -> int:
    """Index just past `wrapper`'s own options and leading operands."""
    valued = _WRAPPERS[wrapper]
    operands = _WRAPPER_LEADING_OPERANDS.get(wrapper, 0)
    while index < len(tokens):
        token = tokens[index]
        if wrapper == "env" and "=" in token and not token.startswith("-"):
            index += 1
            continue
        if token == "--":
            return index + 1
        if token.startswith("-") and token != "-":
            name = token.split("=", 1)[0]
            if wrapper == "env" and (name in {"-S", "--split-string"} or token.startswith("-S")):
                raise ValidationCommandError(
                    "validation command must not split a string into a command"
                )
            index += 2 if name in valued and "=" not in token else 1
            continue
        if operands:
            operands -= 1
            index += 1
            continue
        return index
    return index


def _is_assignment(token: str) -> bool:
    """`NAME=value`, which the shell applies to the command that follows."""
    name, sep, _value = token.partition("=")
    return bool(sep) and name.replace("_", "a").isalnum() and not name[:1].isdigit()


def _executable_index(tokens: tuple[str, ...]) -> int:
    """Index of the executable that really runs.

    Leading `NAME=value` assignments are not the executable (`FOO=1 git push`
    runs git), and a wrapper is looked through to the command it runs.
    """
    index = 0
    while index < len(tokens):
        if _is_assignment(tokens[index]):
            index += 1
        elif Path(tokens[index]).name in _WRAPPERS:
            index = _skip_wrapper(tokens, index + 1, Path(tokens[index]).name)
        else:
            break
    return index


def _interpreter(name: str) -> _Interpreter | None:
    """`python3.12` -> python, `perl5.36` -> perl, `bash` -> shell."""
    return _INTERPRETERS.get(name) or _INTERPRETERS.get(name.rstrip("0123456789."))


def _inline_program_option(interpreter: _Interpreter, tail: tuple[str, ...]) -> str | None:
    """The option among the interpreter's own that takes an inline program, if any."""
    index = 0
    while index < len(tail):
        token = tail[index]
        if token == "--" or not token.startswith(("-", "+")) or token in {"-", "+"}:
            return None
        if token.startswith("--"):
            name = token.split("=", 1)[0]
            if name in interpreter.inline_long:
                return token
            index += 2 if name in interpreter.valued_long and "=" not in token else 1
            continue
        letters = token[1:]
        consumes_next = False
        position = 0
        while position < len(letters):
            letter = letters[position]
            if letter in interpreter.inline:
                return token
            if letter in interpreter.stop:
                return None
            if letter in interpreter.valued:
                consumes_next = position == len(letters) - 1
                break
            position += 1
            if letter in interpreter.numeric:
                # `-l`, `-0777`, `-W2`: optional digits, then more option letters.
                while position < len(letters) and letters[position].isdigit():
                    position += 1
        index += 2 if consumes_next else 1
    return None


def _make_variable(token: str) -> str | None:
    """The variable a make command-line definition sets, or None.

    GNU make reads any argument that contains an assignment operator as a
    definition: every operator (`=`, `:=`, `::=`, `:::=`, `+=`, `?=`, `!=`),
    names that begin with a dot (`.SHELLFLAGS`), and whitespace before the name
    and around the operator (`' MAKEFLAGS += x'`). So the name is whatever
    precedes the operator, with all whitespace stripped (make also skips
    a vertical tab or a form feed); no spelling of the
    name or the operator is enumerated.
    """
    equals = token.find("=")
    if equals < 0:
        return None
    start = equals
    while start > 0 and token[start - 1] in _MAKE_OPERATOR_PREFIX:
        start -= 1
    name = token[:start].strip()
    return name or None


def _make_definition_runs_code(token: str) -> bool:
    """Whether a make command-line definition makes make run something.

    A reserved variable (`SHELL`, `MAKEFLAGS`, ...) hands make a shell or its
    own options; a `!=` definition runs its right-hand side through the shell
    before any target, whatever the variable is called
    (`make 'X!=touch pwned' build`); and make expands a definition's value, so
    any `$` in it can run code (a `shell` function in `$(...)` or `${...}`, or
    `$` before a single character). `$$` is refused too: it stores a literal
    `$`, which a recipe then hands to its shell, so `CFLAGS=$$(cmd)` runs `cmd`
    wherever `$(CFLAGS)` appears in a recipe line. For the same reason a value
    that reaches a recipe must not carry shell control: see
    `_recipe_shell_control`.
    """
    name = _make_variable(token)
    if name is None:
        return False
    if name in _MAKE_RESERVED_VARIABLES:
        return True
    equals = token.find("=")
    if token[equals - 1] == "!":
        return True
    value = token[equals + 1 :]
    return _recipe_shell_control(value) or _value_names_a_refused_program(value)


def _value_names_a_refused_program(value: str) -> bool:
    """Whether a make definition's value would run a program the ceiling refuses.

    A recipe line such as `$(CC) ...` runs the value as its command, so a value
    must not carry a program that is refused when declared directly
    (`CC=sh -c '...'`, `CC=env touch x`, `CC=./evil`):

    * a value led by a non-option could be a program, so it is judged exactly as
      a declared command (`declared_command_error`, the executable allow-list):
      `CC=gcc` passes because gcc is declarable. Two single-word shapes are data,
      not programs: a number (`VERBOSE=1`) and a repository-relative path that
      does not start with `./` (`PREFIX=build/out`). A command word is refused
      even alone (`CC=sh`), since `$(CC) -c x.c` would run `x.c` as a script;
    * a value led by an option is a flag list, refused when any non-option word
      in it names a program or an interpreter, or is a `./` or `/` path.
    """
    try:
        words = shlex.split(value)
    except ValueError:
        return True
    if not words:
        return False
    if words[0].startswith("-"):
        return any(_names_a_program(word) for word in words if not word.startswith("-"))
    if len(words) == 1:
        word = words[0]
        if _family(word) in _COMMAND_WORDS or word.startswith(("./", "/")):
            return True
        if word.isdigit() or "/" in word:
            return False
    return declared_command_error(value) is not None


def _names_a_program(word: str) -> bool:
    """Whether a word in a make flag list names a program to run."""
    return (
        word.startswith(("./", "/"))
        or _family(word) in _COMMAND_WORDS
        or _family(word) in DECLARED_EXECUTABLES
        or _interpreter(Path(word).name) is not None
    )


#: Characters that let a make variable's value run a command once a recipe
#: hands it to the shell: expansion (`$`, backtick), command separators and
#: pipes (`;`, `|`, `&`, newline) and redirections (`<`, `>`).
_RECIPE_SHELL_CONTROL = frozenset("$`;|&<>\n\r")


def _recipe_shell_control(value: str) -> bool:
    """Whether a make definition's value can run a command in a recipe shell.

    Any character of `_RECIPE_SHELL_CONTROL`, anywhere. A parenthesis outside
    quotes too: a recipe line that is only `$(X)` puts the value at the start
    of a command, where `(touch pwned)` is a subshell. Quoted parentheses
    (`-DX="(a)"`) stay literal text.
    """
    if any(char in _RECIPE_SHELL_CONTROL for char in value):
        return True
    quote = ""
    for char in value:
        if quote:
            if char == quote:
                quote = ""
        elif char in ("'", '"'):
            quote = char
        elif char in "()":
            return True
    return False


def _make_program_option(tokens: tuple[str, ...], executable_index: int) -> str | None:
    """A make argument that hands make a makefile or a shell to run, if any."""
    for token in tokens[:executable_index]:
        if _make_definition_runs_code(token):
            return token
    arguments = tokens[executable_index + 1 :]
    index = 0
    while index < len(arguments):
        token = arguments[index]
        index += 1
        if token == "--":
            break
        if _make_definition_runs_code(token):
            return token
        if token.startswith("--"):
            name = token.split("=", 1)[0]
            if len(name) >= len("--ev") and _MAKE_EVAL_LONG.startswith(name):
                return token
            continue
        if not token.startswith("-") or token == "-":
            continue
        letters = token[1:]
        for position, letter in enumerate(letters):
            if letter == "E":
                return token
            if letter in _MAKE_VALUED_SHORT:
                if position == len(letters) - 1:
                    index += 1  # the value is the next argument
                break
    for token in arguments[index:]:
        if _make_definition_runs_code(token):
            return token
    return None


def _git_subcommand(tokens: tuple[str, ...], executable_index: int) -> tuple[str | None, int]:
    """The subcommand and its index. Global options are allow-listed: `-c`,
    `--config-env`, `--exec-path`, `-p` / `--paginate` and anything else that
    could make the subcommand run a program are refused by not being on it."""
    index = executable_index + 1
    while index < len(tokens):
        token = tokens[index]
        if token in _GIT_PREFIX_FLAGS:
            index += 2
            continue
        if token.startswith(_GIT_PREFIX_ASSIGNMENTS) or token in _GIT_GLOBAL_OPTIONS:
            index += 1
            continue
        if token.startswith("-"):
            raise ValidationCommandError(
                "validation git command uses a global option outside the allowlist: " + token
            )
        return token, index
    return None, index


def _git_option_outside_allowlist(arguments: tuple[str, ...]) -> str | None:
    for token in arguments:
        if token == "--":
            return None
        if not token.startswith("-") or token == "-":
            continue
        if token.startswith("--"):
            if token.split("=", 1)[0] not in _GIT_SUBCOMMAND_OPTIONS:
                return token
            continue
        letters = token[1:]
        if letters.isdigit():  # `-1`, `-20`: a commit count
            continue
        if letters[:1] == "n" and letters[1:].isdigit():  # `-n5`
            continue
        if not set(letters) <= _GIT_SUBCOMMAND_SHORT:
            return token
    return None


def validate_validation_command(command: str) -> str:
    """Return the command unchanged, or raise ValidationCommandError.

    Returning the input is deliberate: callers embed the result directly
    (`Bash(<command>)`), so a validator that silently rewrote its input would
    grant a permission for a command nobody wrote.
    """
    value = command.strip()
    if not value:
        raise ValidationCommandError("validation command must not be empty")
    if any(char in value for char in ("\x00", "\r", "\n")):
        raise ValidationCommandError("validation command must be a single shell line")
    if "$(" in value or "`" in value:
        raise ValidationCommandError("validation command must not use shell command substitution")
    tokens = _shell_tokens(value)
    if not tokens:
        raise ValidationCommandError("validation command must contain an executable")
    if any(token in _SHELL_OPERATORS for token in tokens):
        raise ValidationCommandError(
            "validation command must not compose multiple shell operations"
        )

    executable_index = _executable_index(tokens)
    if executable_index >= len(tokens):
        raise ValidationCommandError("validation command must contain an executable")
    executable = Path(tokens[executable_index]).name
    tail = tokens[executable_index + 1 :]
    if executable in _REFUSED_EXECUTABLES:
        raise ValidationCommandError(
            "validation command conflicts with the peer permission ceiling"
        )
    interpreter = _interpreter(executable)
    # The exact-token rule this ceiling always had stays, wherever the token sits;
    # the option parse adds the clustered and long spellings on top of it.
    if interpreter is _SHELL and ("-c" in tail or _inline_program_option(interpreter, tail)):
        raise ValidationCommandError("validation command must not execute an inline shell program")
    if interpreter is not None and (
        any(flag in tail for flag in ("-c", "-e")) or _inline_program_option(interpreter, tail)
    ):
        raise ValidationCommandError("validation command must not execute inline code")
    if Path(tokens[executable_index]).name in {"make", "gmake"}:
        refused = _make_program_option(tokens, executable_index)
        if refused is not None:
            raise ValidationCommandError(
                "validation command must not hand make a makefile or shell to run: " + refused
            )
    if executable == "git":
        subcommand, position = _git_subcommand(tokens, executable_index)
        if subcommand not in SAFE_GIT_VALIDATION_COMMANDS:
            raise ValidationCommandError(
                "validation git command is not in the read-only validation allowlist: " + value
            )
        refused = _git_option_outside_allowlist(tokens[position + 1 :])
        if refused is not None:
            raise ValidationCommandError(
                "validation git command uses an option outside the read-only allowlist: " + refused
            )
    return value


def path_outside_repository(command: str) -> str | None:
    """The first argument of ``command`` that names a path outside the repository.

    A declared command (P1-F) may name repository paths only. A path is judged
    however the argument spells it: the bare token, the value of an assignment
    (`DESTDIR=/x`, `--prefix=/x`) and the value glued to a short option
    (`-C/x`, `-f/x`, `-C..`). Absolute, drive-qualified, home-relative and `..`
    paths are outside. Not part of `validate_validation_command`: validation
    commands keep their own rule.
    """
    try:
        tokens = shlex.split(command)
    except ValueError:
        return command
    for token in tokens:
        bodies = [token]
        if "=" in token:
            bodies.append(token.split("=", 1)[1])
        if token.startswith("-") and not token.startswith("--") and len(token) > 2:
            bodies.append(token[2:])
        for body in bodies:
            if (
                body.startswith(("/", "~"))
                or (len(body) > 2 and body[1] == ":" and body[2] in "\\/")
                or ".." in body.replace("\\", "/").split("/")
            ):
                return token
    return None


#: Executables a declared command (P1-F) may start, by family (`python3.12` is
#: `python`). An allow-list: a launcher nobody listed (`watch`, `flock`,
#: `ionice`, `taskset`, `chrt`, `unbuffer`, `parallel`, `script`, ...) is refused
#: because it is not on it, not because someone remembered to deny it. The
#: wrappers the ceiling looks through stay usable in front of these.
DECLARED_EXECUTABLES = frozenset(
    {
        "bash",
        "cargo",
        "cc",
        "clang",
        "gcc",
        "git",
        "go",
        "ls",
        "make",
        "mypy",
        "node",
        "nodejs",
        "npm",
        "perl",
        "pypy",
        "pytest",
        "python",
        "ruby",
        "ruff",
        "sh",
        "tox",
    }
)

#: Words that name a program. In the arguments of a declared command one of these
#: is another command being handed over to run (`watch git push`,
#: `npm exec git`), so it is refused. Test runners stay usable as module names
#: (`python3 -m pytest`).
_COMMAND_WORDS = frozenset(
    {
        "ash",
        "bash",
        "busybox",
        "cargo",
        "chrt",
        "command",
        "csh",
        "curl",
        "dash",
        "doas",
        "docker",
        "env",
        "eval",
        "exec",
        "fish",
        "flock",
        "gh",
        "git",
        "go",
        "ionice",
        "ksh",
        "kubectl",
        "make",
        "mksh",
        "nice",
        "node",
        "nodejs",
        "nohup",
        "npm",
        "npx",
        "parallel",
        "perl",
        "pip",
        "pnpm",
        "podman",
        "pypy",
        "python",
        "rsync",
        "ruby",
        "scp",
        "script",
        "setsid",
        "sh",
        "ssh",
        "stdbuf",
        "su",
        "sudo",
        "taskset",
        "tcsh",
        "time",
        "timeout",
        "unbuffer",
        "uv",
        "uvx",
        "watch",
        "wget",
        "xargs",
        "yarn",
        "zsh",
    }
)


def _family(word: str) -> str:
    return Path(word).name.rstrip("0123456789.")


def declared_command_error(command: str) -> str | None:
    """Why ``command`` is not a declarable worker command (P1-F), or None.

    On top of the validation ceiling: the executable that really runs (after
    leading assignments and the wrappers the ceiling looks through) must be on
    `DECLARED_EXECUTABLES`, and no argument after it may name another program.
    Repository-path rules are `path_outside_repository`'s.
    """
    problem = validation_command_error(command)
    if problem is not None:
        return problem
    tokens = _shell_tokens(command.strip())
    index = _executable_index(tokens)
    executable = _family(tokens[index])
    if executable not in DECLARED_EXECUTABLES and Path(tokens[index]).name not in (
        DECLARED_EXECUTABLES
    ):
        return f"declared command starts {tokens[index]!r}, which is not a declarable executable"
    for token in tokens[index + 1 :]:
        for word in (token, token.split("=", 1)[1]) if "=" in token else (token,):
            if word and not word.startswith("-") and _family(word) in _COMMAND_WORDS:
                return f"declared command hands another program to run: {token!r}"
    return None


def validation_command_error(command: str) -> str | None:
    """The rejection reason, or None when the command is admissible.

    For producers that report many findings rather than raising on the first.
    """
    try:
        validate_validation_command(command)
    except ValidationCommandError as exc:
        return str(exc)
    return None


#: The execution gate every peer worker runs under. Its classifier
#: (`command_runs_unscoped_pytest`) is the one source of truth for "this runs
#: the whole test catalog"; this module consumes it and never restates its
#: grammar (L9-OWNER-001).
_EXECUTION_GATE = (
    Path(__file__).resolve().parents[3] / "ops" / "autonomy" / "local_execution_gate.py"
)
_EXECUTION_GATE_RULE = "full-catalog test run (local_execution_gate.command_runs_unscoped_pytest)"


def gate_refused_validation_error(command: str) -> str | None:
    """Why the worker's own execution gate would refuse ``command``, or None.

    A validation the gate refuses as an unscoped / full-catalog test run can
    never pass: the worker honestly reports it BLOCKED, and the controller then
    scores that claim against its own passing run. Producers catch it here,
    before dispatch. The gate's behaviour and its human/ops override are not
    consulted or changed: a campaign cannot rely on an operator breakglass.

    Fails closed: when the gate's classifier cannot be loaded, the command
    cannot be judged admissible.
    """
    from peer_execution.imports import load_module  # noqa: PLC0415

    try:
        gate = load_module(_EXECUTION_GATE, "pe_local_execution_gate")
        offending = gate.command_runs_unscoped_pytest(command)
    except (ImportError, AttributeError) as exc:
        return f"cannot be checked against the execution gate ({_EXECUTION_GATE_RULE}): {exc}"
    if offending is None:
        return None
    return (
        f"is refused by the worker's execution gate as a {_EXECUTION_GATE_RULE}: "
        f"`{offending}`, so the worker can only report it BLOCKED. Remedy: target the "
        "test path or node, e.g. `python -m pytest tests/x/test_y.py -q` or "
        "`pytest tests/x/test_y.py::test_z`"
    )
