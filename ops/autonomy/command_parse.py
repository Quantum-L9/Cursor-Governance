"""Quote-aware Bash command-string parsing shared by the autonomy gates.

Design constraints (fail-closed):

- Heredoc bodies are DATA, not commands — they are stripped before matching.
  Terminators are tracked with a stack and matched line-start/exact; a data
  line that merely looks like a terminator closes the body early, which means
  we match MORE of the remaining text (the safe direction).
- Quoted spans are NEVER stripped. Stripping them would hide real commands
  passed to wrappers (``bash -c 'git push …'``) — a fail-open hole. Segment
  splitting honors quote state instead.
- Only static named paths are extracted (``git -C <path>`` / ``cd <path>`` /
  make ``WS=``); tokens containing substitutions or glob characters are
  ignored so dynamic targets can never widen a gate.
"""

from __future__ import annotations

import re
import shlex
import shutil
from pathlib import Path, PurePosixPath

# Opener only — no repeating optional-quantifier group. CodeQL 410/412 flagged
# both `\S+` and `[^\s>|&;]+` after `[0-9]?>>?` inside `*`: `>a>a…` / `!0>`
# have exponentially many decompositions. Redirects after the delimiter are
# checked in Python so the engine never backtracks.
_HEREDOC_OPEN_RE = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
_REDIRECT_OP_RE = re.compile(r"[0-9]?>>?")
_SEPARATOR_PAIRS = ("&&", "||")
_SEPARATOR_SINGLES = ";|"


_SEPARATOR_STARTS = (*_SEPARATOR_PAIRS, *_SEPARATOR_SINGLES)


def _remainder_is_redirects(rest: str) -> bool:
    """True when REST is only whitespace, redirect clauses, or a separator tail.

    A heredoc opener may be followed on the SAME line by redirects (`> file`,
    `2>err`) and by the start of the next command — `git commit -F - <<'MSG' &&
    git log` is ordinary Bash, and the body still begins on the following line.
    Only redirects were accepted before, so that form was not recognised as an
    opener at all and its body was never stripped.

    The consequence was a false DENY, not a false allow. The unstripped body
    reached ``split_segments``, which splits on ``&&`` regardless of where the
    text came from, so prose in a commit message could yield a fragment whose
    first word is ``git``. A message quoting ``cd <clone> && git checkout
    <branch>`` produced the phantom segment ``git checkout <branch>` was
    denied.``, and ``worktree_isolation_gate`` refused the commit as a branch
    switch on a dirty tree — describing a command that was never run. It needed
    a dirty tree to fire, so it presented as intermittent.
    """
    tokens = rest.split()
    index = 0
    while index < len(tokens):
        token = tokens[index]
        # `&& git log`, `; echo`, `| tee` — the heredoc body is still the next
        # line; this token begins a sibling command, which stays on the opener
        # line and is segmented normally.
        if token.startswith(_SEPARATOR_STARTS):
            return True
        if _REDIRECT_OP_RE.fullmatch(token):
            if index + 1 >= len(tokens):
                return False
            index += 2
            continue
        glued = _REDIRECT_OP_RE.match(token)
        if glued is not None and glued.end() < len(token):
            index += 1
            continue
        return False
    return True


def _heredoc_delimiter(line: str) -> str | None:
    """Return the terminator word when LINE opens a heredoc, else None."""
    match = _HEREDOC_OPEN_RE.search(line)
    if match is None:
        return None
    if not _remainder_is_redirects(line[match.end() :]):
        return None
    return match.group(2)


def strip_heredoc_bodies(command: str) -> str:
    """Remove heredoc bodies; keeps the line that opens the heredoc.

    A terminator is only honoured when a matching closing line actually
    follows. Skipping to end-of-input on an opener that never closes is the
    fail-OPEN direction — every later line would go unscanned — and widening
    which lines count as openers (see ``_remainder_is_redirects``) would
    otherwise widen that blindness too. Unclosed openers are therefore left in
    place and matched as text, consistent with this module's rule that an
    early-closing body makes us match MORE of the remaining text, never less.
    """
    lines = command.splitlines()
    out: list[str] = []
    terminators: list[str] = []
    for position, line in enumerate(lines):
        if terminators:
            if line.strip() == terminators[-1]:
                terminators.pop()
            continue
        out.append(line)
        delimiter = _heredoc_delimiter(line)
        if delimiter is not None and any(
            later.strip() == delimiter for later in lines[position + 1 :]
        ):
            terminators.append(delimiter)
    return "\n".join(out)


def split_segments(command: str) -> list[str]:
    """Split on ``&&`` ``||`` ``;`` ``|`` background ``&`` newline, the way bash does.

    Quotes, backslash escapes, ``$( … )`` / ``<( … )`` / backtick substitutions and
    ``#`` comments are read as bash reads them (``_scan_segments``), so a separator
    inside any of them does not split. A command whose quoting or substitutions do
    not close falls back to the older quote-only splitter, so a text bash itself would
    refuse is still read the conservative way (fail closed), never skipped.
    """
    scanned = _scan_segments(command)
    if scanned is not None:
        return scanned
    return _legacy_split_segments(command)


def _at_word_start(buf: list[str]) -> bool:
    """True when the next character begins a word (``#`` there opens a comment)."""
    if not buf:
        return True
    if len(buf[-1]) == 2 and buf[-1][0] == "\\":
        # An escaped character (`foo\ #bar`) stays inside the current word: bash reads
        # that `#` as text, not as the start of a comment.
        return False
    last = buf[-1][-1:]
    return last.isspace() or last in ";&|()"


def _scan_segments(command: str) -> list[str] | None:
    """Bash-faithful segmentation, or None when a quote or substitution never closes.

    Inside single quotes nothing escapes (``'a\\'`` closes at the second quote). Outside
    them a backslash escapes the next character, and a backslash-newline joins lines.
    Separators split only at the top level: not inside quotes, ``$( … )`` (nested
    parentheses counted), ``<( … )``, ``>( … )`` or backticks. An unquoted ``#`` that
    starts a word comments out the rest of its line, as in bash.
    """
    segments: list[str] = []
    buf: list[str] = []
    stack: list[str] = []
    index = 0
    length = len(command)

    def flush() -> None:
        if buf:
            segments.append("".join(buf))
            buf.clear()

    while index < length:
        ch = command[index]
        nxt = command[index + 1 : index + 2]
        top = stack[-1] if stack else None
        if top == "'":
            buf.append(ch)
            if ch == "'":
                stack.pop()
            index += 1
            continue
        if ch == "\\":
            if nxt == "\n" and top is None:
                buf.append(" ")
            else:
                buf.append(command[index : index + 2])
            index += 2
            continue
        if top == '"':
            buf.append(ch)
            if ch == '"':
                stack.pop()
            elif ch == "$" and nxt == "(":
                buf.append("(")
                stack.append("(")
                index += 2
                continue
            elif ch == "`":
                stack.append("`")
            index += 1
            continue
        if top == "`":
            buf.append(ch)
            if ch == "`":
                stack.pop()
            elif ch in "'\"":
                stack.append(ch)
            index += 1
            continue
        if top == "(":
            buf.append(ch)
            if ch == ")":
                stack.pop()
            elif ch == "(" or ch in "'\"`":
                stack.append(ch)
            index += 1
            continue
        # Top level.
        if ch in "'\"`":
            stack.append(ch)
            buf.append(ch)
            index += 1
            continue
        if ch in "$<>" and nxt == "(":
            buf.append(ch + "(")
            stack.append("(")
            index += 2
            continue
        if ch == "#" and _at_word_start(buf):
            end = command.find("\n", index)
            index = length if end == -1 else end
            continue
        pair = command[index : index + 2]
        if pair in _SEPARATOR_PAIRS:
            flush()
            index += 2
            continue
        if ch == "&" and index > 0 and command[index - 1] == "|":
            index += 1
            continue
        if ch == "|" and index > 0 and command[index - 1] == ">":
            # `>|` is the clobbering redirection, not a pipe: its target is a write.
            buf.append(ch)
            index += 1
            continue
        if ch in _SEPARATOR_SINGLES or ch == "\n" or _is_background_ampersand(command, index):
            flush()
            index += 1
            continue
        buf.append(ch)
        index += 1
    if stack:
        return None
    flush()
    return [segment.strip() for segment in segments if segment.strip()]


def _legacy_split_segments(command: str) -> list[str]:
    """The quote-only splitter ``split_segments`` falls back to on unbalanced input."""
    segments: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    index = 0
    while index < len(command):
        ch = command[index]
        if quote is not None:
            buf.append(ch)
            if ch == quote and (index == 0 or command[index - 1] != "\\"):
                quote = None
            index += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            index += 1
            continue
        pair = command[index : index + 2]
        if pair in _SEPARATOR_PAIRS:
            if buf:
                segments.append("".join(buf))
                buf = []
            index += 2
            continue
        if ch == "&" and index > 0 and command[index - 1] == "|":
            # The `&` of `|&` belongs to the pipe that already split here.
            index += 1
            continue
        if ch in _SEPARATOR_SINGLES or ch == "\n" or _is_background_ampersand(command, index):
            if buf:
                segments.append("".join(buf))
                buf = []
            index += 1
            continue
        buf.append(ch)
        index += 1
    if buf:
        segments.append("".join(buf))
    return [segment.strip() for segment in segments if segment.strip()]


def _is_background_ampersand(command: str, index: int) -> bool:
    """True when the unquoted ``&`` at ``index`` ends a command (``a & b``).

    A lone ``&`` backgrounds the command before it and starts the next one, so
    it separates segments exactly like ``;``. Not a terminator: ``&&`` (taken
    as a pair before this is asked), a redirection (``2>&1``, ``>&2``, ``<&3``,
    ``&>``, ``&>>``) and an escaped ``\\&``.
    """
    if command[index] != "&":
        return False
    previous = command[index - 1] if index > 0 else ""
    following = command[index + 1] if index + 1 < len(command) else ""
    return previous not in ("<", ">", "\\") and following != ">"


def _dequote(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] and token[0] in ("'", '"'):
        return token[1:-1]
    return token


def segment_words(segment: str) -> list[str]:
    """Word-split a segment honoring quotes (no glob/expansion semantics)."""
    import shlex

    try:
        return shlex.split(segment)
    except ValueError:
        return segment.split()


def segment_head(segment: str) -> str | None:
    """First command word of a segment, skipping env-assignment prefixes."""
    words = segment_words(segment)
    index = 0
    while index < len(words) and "=" in words[index] and not words[index].startswith(("-", "/")):
        index += 1
    return words[index] if index < len(words) else None


def heredoc_bodies(text: str) -> dict[str, str]:
    """Closed heredoc bodies of ``text`` by delimiter (first occurrence)."""
    return _heredoc_bodies(text)


def heredoc_delimiter_in(segment: str) -> str | None:
    """The delimiter of the heredoc a segment opens, or None."""
    match = _HEREDOC_OPEN_RE.search(segment)
    return match.group(2) if match else None


def heredoc_expands(segment: str) -> bool:
    """True when the heredoc a segment opens has an unquoted delimiter (``<<EOF``).

    Bash runs ``$( … )`` and backticks in such a body before the command reads it, so
    the body is not only data. A quoted delimiter (``<<'EOF'``, ``<<"EOF"``) or an
    escaped one (``<<\\EOF``) leaves the body literal.
    """
    match = _HEREDOC_OPEN_RE.search(segment)
    if match is None or match.group(1):
        return False
    return not segment[: match.start()].endswith("\\")


def substitutions(segment: str) -> list[str]:
    """The command texts a segment's ``$( … )``, ``<( … )``, ``>( … )`` and backticks run."""
    return _substitutions(segment)


def shell_command_strings(
    words: list[str], *, stdin: str | None = None
) -> tuple[list[str], str | None]:
    """(command strings a shell or ``eval`` argv runs, a problem when they cannot be read).

    ``bash -c '<string>'``, ``eval <words>``, ``bash <<<'<string>'`` and a shell fed the
    heredoc body ``stdin``. A shell reading a pipe or the terminal is a problem.
    """
    if not words:
        return [], None
    name = PurePosixPath(words[0]).name
    if name not in _SHELLS and name != "eval":
        return [], None
    return _carried_strings(words, stdin=stdin)


def is_shell(word: str) -> bool:
    return PurePosixPath(word).name in _SHELLS


def is_interpreter(word: str) -> bool:
    """A language runtime whose program text this parser does not read as shell."""
    name = PurePosixPath(word).name
    return bool(_INTERPRETER.fullmatch(name)) or name in _PROGRAM_RUNTIMES


#: Runtimes that run a program string given with ``-e`` / ``-c`` or on stdin.
_PROGRAM_RUNTIMES = frozenset({"node", "ruby", "perl", "php", "deno", "bun"})


_WRAPPERS = ("bash", "sh", "zsh", "sudo", "xargs")


def wrapper_subcommands(segment: str, *, _depth: int = 0) -> list[str]:
    """Nested command strings carried by wrapper invocations (``bash -c '…'``).

    Quotes are preserved on the returned strings — callers must never strip
    them before matching. Depth-limited to avoid pathological nesting.

    This is the legacy view, kept byte-identical for the modules that use it
    (two of them grant an exemption from it, which a wider descent would widen).
    It reads carried strings with the same ``_carried_strings`` as
    ``unwrap_command``, which is what the execution gate uses (G35).
    """
    if _depth >= 3:
        return []
    words = segment_words(segment)
    if not words or words[0] not in _WRAPPERS:
        return []
    nested: list[str] = []
    for sub in _carried_strings(words, legacy=True)[0]:
        nested.append(sub)
        nested.extend(wrapper_subcommands(sub, _depth=_depth + 1))
    return nested


# --- Command unwrapping for the execution gate (G35, F-GATE-WRAPPER) --------------------

#: Nesting bound for carried strings and substitutions (``bash -c "sh -c '…'"``).
UNWRAP_MAX_DEPTH = 8
#: Bound on the words peeled off one command, so a hostile argv cannot stall the gate.
_UNWRAP_MAX_PEELS = 64

_SHELLS = frozenset(
    {"bash", "sh", "zsh", "dash", "ksh", "mksh", "ash", "yash", "posh", "fish", "tcsh", "csh"}
)
#: Shell options that consume the next word (``bash -o pipefail -c …``).
_SHELL_VALUED = frozenset({"-o", "+o", "-O", "+O", "--rcfile", "--init-file"})
_BUNDLED_C = re.compile(r"-[A-Za-z]*c[A-Za-z]*")
#: Shell keywords that precede the command they run (``if make test; then …``).
_SHELL_KEYWORDS = frozenset({"!", "if", "then", "elif", "else", "while", "until", "do", "{"})


#: Commands that never run their arguments as a command. Every other head that is not a
#: known launcher or shell has each later word read as a possible command start (class B/C
#: of the G35 audit: ``taskset -c 0 make test``, ``f(){ make test; }``, ``coproc …``).
#: Interpreters are here on purpose: a script they run is outside what this parser reads.
_DATA_HEADS = frozenset(
    {
        "echo",
        "printf",
        "grep",
        "egrep",
        "fgrep",
        "rg",
        "ag",
        "ack",
        "cat",
        "bat",
        "less",
        "more",
        "head",
        "tail",
        "ls",
        "tree",
        "wc",
        "sort",
        "uniq",
        "cut",
        "tr",
        "paste",
        "column",
        "diff",
        "cmp",
        "comm",
        "file",
        "stat",
        "which",
        "whereis",
        "type",
        "realpath",
        "readlink",
        "basename",
        "dirname",
        "pwd",
        "touch",
        "mkdir",
        "rmdir",
        "rm",
        "cp",
        "mv",
        "ln",
        "chmod",
        "chown",
        "du",
        "df",
        "true",
        "false",
        "test",
        "[",
        "[[",
        "git",
        "gh",
        "pip",
        "pip3",
        "pipx",
        "ruff",
        "mypy",
        "black",
        "isort",
        "pyright",
        "jq",
        "yq",
        "tee",
        "date",
        "sleep",
        "kill",
        "pgrep",
        "pkill",
        "ps",
        "id",
        "whoami",
        "uname",
        "hostname",
        "sed",
        "awk",
        "gawk",
        "tar",
        "zip",
        "unzip",
        "gzip",
        "gunzip",
        "curl",
        "wget",
        "make",
        "pytest",
        "cd",
        "pushd",
        "popd",
        "export",
        "unset",
        "set",
        "source",
        ".",
        "read",
        "local",
        "declare",
        "readonly",
        "shift",
        "exit",
        "return",
        "wait",
        "trap",
        "alias",
        "unalias",
        "hash",
        "ulimit",
        "umask",
        "shopt",
        "python",
        "python3",
        "node",
        "ruby",
        "perl",
        "ssh",
        "scp",
        "rsync",
        "docker",
        "kubectl",
        "openssl",
        "base64",
        "sha256sum",
        "md5sum",
        "xxd",
        "od",
        "hexdump",
        "shellcheck",
        "shfmt",
        "biome",
        "prettier",
        "sqlite3",
        "psql",
        "npm",
        "yarn",
        "pnpm",
        "fi",
        "esac",
        "done",
        "}",
    }
)
_INTERPRETER = re.compile(r"(?:python|pypy)[0-9.]*")
#: A command word assembled at run time: ``$(…)``, backticks or ``${…}`` in its final path
#: component (G35 residual). A plain ``$NAME`` is outside the ruled set.
_RUNTIME_WORD = re.compile(r"\$\(|`|\$\{")


def _built_at_run_time(name: str) -> bool:
    """True when a command word's final path component opens or holds a substitution.

    Word splitting cuts ``x=`make test``` into ``x=`make`` and ``test```; a fragment
    whose only backticks close it (``test```) is the tail of an argument, not a command
    word assembled at run time.
    """
    return bool(_RUNTIME_WORD.search(name.rstrip("`")))


#: ``<tool> run <command>`` runners; their other subcommands are data (``uv pip install``).
_RUNNERS = frozenset({"uv", "poetry", "pdm", "hatch", "pipenv"})
#: ``find`` actions that run the words up to ``;`` / ``+`` as a command.
_FIND_EXEC = frozenset({"-exec", "-execdir", "-ok", "-okdir"})


class _Launcher:
    """How a launcher's argv is laid out before the command it runs.

    Every option a launcher takes is listed; any other option is unparseable (fail closed),
    because an unlisted option that takes a value would swallow the command word
    (``sudo --chroot / git push``). ``valued``: consumes the next word, or carries it
    attached (``-n5``, ``--opt=v``). ``optional``: a value only when attached (``xargs -i``,
    ``--preserve-env=LIST``). ``flags``: takes nothing. ``stop``: the launcher runs no
    command (``command -v``). ``positional``: words before the command (``timeout DURATION``,
    ``flock FILE``). ``carrier``: the value is a command string (``flock -c``).
    ``numeric``: ``-N`` is an option (``nice -5``). Short options may be grouped (``-En``).
    """

    def __init__(
        self,
        valued: tuple[str, ...] = (),
        flags: tuple[str, ...] = (),
        *,
        optional: tuple[str, ...] = (),
        stop: tuple[str, ...] = (),
        positional: int = 0,
        carrier: tuple[str, ...] = (),
        numeric: bool = False,
    ) -> None:
        self.valued = frozenset(valued)
        self.flags = frozenset(flags)
        self.optional = frozenset(optional)
        self.stop = frozenset(stop)
        self.positional = positional
        self.carrier = frozenset(carrier)
        self.numeric = numeric


_LAUNCHERS: dict[str, _Launcher] = {
    "time": _Launcher(
        ("-f", "--format", "-o", "--output"),
        ("-p", "-v", "--verbose", "-a", "--append", "-q", "--quiet", "--portability"),
    ),
    "nice": _Launcher(("-n", "--adjustment"), (), numeric=True),
    "nohup": _Launcher(),
    "command": _Launcher((), ("-p",), stop=("-v", "-V")),
    "exec": _Launcher(("-a",), ("-c", "-l")),
    # sudo(8). `-h` is help alone but a host with an argument: unlisted, so unparseable.
    "sudo": _Launcher(
        (
            "-a",
            "--auth-type",
            "-C",
            "--close-from",
            "-c",
            "--login-class",
            "-D",
            "--chdir",
            "-g",
            "--group",
            "--host",
            "-p",
            "--prompt",
            "-R",
            "--chroot",
            "-r",
            "--role",
            "-t",
            "--type",
            "-T",
            "--command-timeout",
            "-U",
            "--other-user",
            "-u",
            "--user",
        ),
        (
            "-A",
            "--askpass",
            "-b",
            "--background",
            "-B",
            "--bell",
            "-E",
            "--preserve-env",
            "-H",
            "--set-home",
            "-i",
            "--login",
            "-k",
            "--reset-timestamp",
            "-n",
            "--non-interactive",
            "-N",
            "--no-update",
            "-P",
            "--preserve-groups",
            "-S",
            "--stdin",
            "-s",
            "--shell",
        ),
        optional=("--preserve-env",),
        stop=(
            "-e",
            "--edit",
            "-K",
            "--remove-timestamp",
            "-l",
            "--list",
            "-V",
            "--version",
            "-v",
            "--validate",
            "--help",
        ),
    ),
    "doas": _Launcher(("-u", "-C"), ("-n", "-s"), stop=("-L",)),
    "timeout": _Launcher(
        ("-s", "--signal", "-k", "--kill-after"),
        ("--preserve-status", "--foreground", "-v", "--verbose"),
        positional=1,
    ),
    "stdbuf": _Launcher(("-i", "-o", "-e", "--input", "--output", "--error"), ()),
    "ionice": _Launcher(
        ("-c", "-n", "--class", "--classdata"),
        ("-t", "--ignore"),
        stop=("-p", "--pid", "-P", "--pgid", "-u", "--uid"),
    ),
    "setsid": _Launcher((), ("-f", "-w", "-c", "--fork", "--wait", "--ctty")),
    "chronic": _Launcher((), ("-e", "-v")),
    "unbuffer": _Launcher((), ("-p",)),
    "caffeinate": _Launcher(("-t", "-w"), ("-d", "-i", "-m", "-s", "-u")),
    "flock": _Launcher(
        ("-w", "--timeout", "-E", "--conflict-exit-code"),
        (
            "-s",
            "-x",
            "-e",
            "-n",
            "-u",
            "-o",
            "-F",
            "--shared",
            "--exclusive",
            "--nonblock",
            "--unlock",
            "--close",
            "--no-fork",
            "--verbose",
        ),
        positional=1,
        carrier=("-c", "--command"),
    ),
    "xargs": _Launcher(
        (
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
            "--process-slot-var",
        ),
        (
            "-0",
            "--null",
            "-o",
            "--open-tty",
            "-p",
            "--interactive",
            "-r",
            "--no-run-if-empty",
            "-t",
            "--verbose",
            "-x",
            "--exit",
        ),
        optional=("-e", "--eof", "-i", "--replace", "-l"),
        stop=("--show-limits", "--version", "--help"),
    ),
    "watch": _Launcher(
        ("-n", "--interval", "-q", "--equexit", "-s", "--shotsdir"),
        (
            "-b",
            "--beep",
            "-c",
            "--color",
            "-C",
            "--no-color",
            "-e",
            "--errexit",
            "-g",
            "--chgexit",
            "-p",
            "--precise",
            "-r",
            "--no-rerun",
            "-t",
            "--no-title",
            "-w",
            "--no-wrap",
            "-x",
            "--exec",
        ),
        optional=("-d", "--differences"),
        stop=("-h", "--help", "-v", "--version"),
    ),
}

#: ``env`` options; ``-S`` / ``--split-string`` carry a command line.
_ENV_FLAGS = frozenset({"-i", "-", "--ignore-environment", "-0", "--null", "-v", "--debug"})
_ENV_VALUED = frozenset({"-u", "--unset", "-C", "--chdir"})
_ENV_SPLIT = frozenset({"-S", "--split-string"})


class Unwrapped:
    """What a command runs once its wrappers are peeled (``unwrap_command``).

    ``commands``: every executed segment, then every command it wraps, in order, each
    with its leading ``NAME=val`` assignments kept. ``unparseable``: why a wrapper could
    not be read; a caller treats a non-empty tuple as possibly wrapping what it denies.
    """

    __slots__ = ("commands", "unparseable")

    def __init__(self, commands: tuple[str, ...], unparseable: tuple[str, ...]) -> None:
        self.commands = commands
        self.unparseable = unparseable


def unwrap_command(command: str, *, max_depth: int = UNWRAP_MAX_DEPTH) -> Unwrapped:
    """Every command ``command`` executes, with its wrappers peeled (fail closed).

    Peels ``( … )`` / ``{ …; }`` groups and the keywords before a command, leading
    assignments, the launchers in ``_LAUNCHERS`` and ``env``, ``bash|sh|… -c <string>``
    (also ``-lc``), ``eval``, ``xargs``, and ``$( … )`` / backtick / ``<( … )``
    substitutions; a carried string is split again. Heredoc bodies are data. An
    unterminated quote in a wrapper, a missing ``-c`` argument, an option a wrapper does
    not take, or nesting past ``max_depth`` is reported in ``unparseable``.
    """
    commands: list[str] = []
    problems: list[str] = []
    _unwrap_text(command, 0, max_depth, commands, problems, carried=False)
    return Unwrapped(tuple(dict.fromkeys(commands)), tuple(dict.fromkeys(problems)))


def _unwrap_text(
    text: str,
    depth: int,
    max_depth: int,
    out: list[str],
    problems: list[str],
    *,
    carried: bool,
) -> None:
    if depth > max_depth:
        problems.append(f"wrapper nesting deeper than {max_depth}")
        return
    bodies = _heredoc_bodies(text)
    segments = list(split_segments(strip_heredoc_bodies(text)))
    for index, segment in enumerate(segments):
        out.append(segment)
        for inner in _substitutions(segment):
            _unwrap_text(inner, depth + 1, max_depth, out, problems, carried=True)
        try:
            words = shlex.split(segment)
        except ValueError:
            if carried or _looks_wrapped(segment):
                problems.append(f"unterminated quote in `{segment[:80]}`")
            continue
        if words:
            # The shell runs `'make' test` and `\make test` as `make test` (class D).
            out.append(shlex.join(words))
        opener = _HEREDOC_OPEN_RE.search(segment)
        stdin = bodies.pop(opener.group(2), None) if opener else None
        if words and PurePosixPath(words[0]).name == "at" and index:
            piped = _data_payload(segments[index - 1])
            if piped:
                _unwrap_text(piped, depth + 1, max_depth, out, problems, carried=True)
        _peel(words, depth, max_depth, out, problems, stdin=stdin)


def _heredoc_bodies(text: str) -> dict[str, str]:
    """Closed heredoc bodies by delimiter (first occurrence), for a shell that reads one."""
    lines = text.splitlines()
    bodies: dict[str, str] = {}
    index = 0
    while index < len(lines):
        delimiter = _heredoc_delimiter(lines[index])
        if delimiter is None:
            index += 1
            continue
        end = next(
            (later for later in range(index + 1, len(lines)) if lines[later].strip() == delimiter),
            None,
        )
        if end is None:
            index += 1
            continue
        bodies.setdefault(delimiter, "\n".join(lines[index + 1 : end]))
        index = end + 1
    return bodies


def _looks_wrapped(segment: str) -> bool:
    """True when a segment that cannot be word-split starts like a wrapper."""
    head = (segment.split() or [""])[0]
    if head.startswith(("(", "{", "$(", "`")):
        return True
    name = PurePosixPath(head.strip("'\"")).name
    return (
        name in _SHELLS
        or name in _LAUNCHERS
        or name in {"env", "eval"}
        or name in _SHELL_KEYWORDS
        or bool(ENV_ASSIGN_RE.match(head))
    )


def _peel(
    words: list[str],
    depth: int,
    max_depth: int,
    out: list[str],
    problems: list[str],
    *,
    stdin: str | None = None,
    scan: bool = True,
) -> None:
    """Peel one argv down to the command it runs; append it when anything was peeled.

    ``stdin`` is a heredoc body the segment feeds its command. ``scan`` reads every later
    word of an unknown head as a possible command start; it is off for those candidates
    themselves, so the work stays linear in the argv.
    """
    assigns: list[str] = []
    peeled = False
    for _ in range(_UNWRAP_MAX_PEELS):
        grouped = _strip_grouping(words)
        if grouped != words:
            words, peeled = grouped, True
        if not words:
            return
        head = words[0]
        if ENV_ASSIGN_RE.match(head):
            assigns.append(head)
            words = words[1:]
            continue
        if head in _SHELL_KEYWORDS:
            words, peeled = words[1:], True
            continue
        name = PurePosixPath(head).name
        if scan and _built_at_run_time(name):
            # G35 residual: the command is assembled at run time, so this gate cannot
            # read it; fail closed. An argument-position substitution is not judged here.
            problems.append(f"command word `{head}` is built at run time")
            return
        if name in _SHELLS or name == "eval":
            strings, problem = _carried_strings(words, stdin=stdin)
            if problem:
                problems.append(problem)
            for string in strings:
                _unwrap_text(string, depth + 1, max_depth, out, problems, carried=True)
            return
        if name == "env":
            rest, strings, problem = _peel_env(words[1:], assigns)
            if problem:
                problems.append(problem)
                return
            for string in strings:
                _unwrap_text(string, depth + 1, max_depth, out, problems, carried=True)
            words, peeled = rest, True
            continue
        launcher = _LAUNCHERS.get(name)
        if launcher is None:
            if name in _RUNNERS or name == "uvx":
                runs = name == "uvx" or words[1:2] == ["run"] or words[1:3] == ["tool", "run"]
                if runs and scan:
                    _scan_words(words, depth, max_depth, out, problems)
                break
            if name == "find":
                for argv in _find_exec_argvs(words):
                    out.append(shlex.join(argv))
                    _peel(argv, depth, max_depth, out, problems, scan=False)
                break
            inner = _command_behind_data_head(name, words)
            if inner:
                out.append(shlex.join(inner))
                _peel(inner, depth, max_depth, out, problems, scan=False)
                break
            if name == "at" and stdin:
                _unwrap_text(stdin, depth + 1, max_depth, out, problems, carried=True)
                break
            if scan and name not in _DATA_HEADS and not _INTERPRETER.fullmatch(name):
                _scan_words(words, depth, max_depth, out, problems)
            break
        rest, strings, problem = _peel_launcher(name, launcher, words[1:])
        if problem:
            problems.append(problem)
            return
        for string in strings:
            _unwrap_text(string, depth + 1, max_depth, out, problems, carried=True)
        if rest is None:
            return
        if name == "watch" and rest:
            # watch runs its arguments through `sh -c`.
            _unwrap_text(" ".join(rest), depth + 1, max_depth, out, problems, carried=True)
            return
        words, peeled = rest, True
    else:
        problems.append(f"more than {_UNWRAP_MAX_PEELS} wrapper words")
        return
    if peeled and words:
        out.append(shlex.join([*assigns, *words]))


#: Keywords that may open a command string; what follows them is the command.
_OPENING_KEYWORDS = frozenset({"!", "if", "while", "until", "{", "time"})
#: Keywords that cannot open one (``do x`` alone is a bash syntax error).
_CLOSING_KEYWORDS = frozenset({"then", "elif", "else", "do", "done", "fi", "esac", "}", "in"})


def _could_run(text: str) -> bool:
    """True when ``text``, run as a command string, could execute something (fail closed).

    False only for text whose first word no shell could execute: a keyword that cannot
    start a command, or a bare word that is neither a known command, a path, a word built
    at run time, an assignment, nor an executable on ``PATH``. Every segment of the text is
    asked, so ``note; git push`` still reads as a command. Text that cannot be split is
    treated as runnable.
    """
    for segment in split_segments(text):
        try:
            words = shlex.split(segment)
        except ValueError:
            return True
        while words and words[0] in _OPENING_KEYWORDS:
            words = words[1:]
        if not words:
            continue
        head = words[0]
        if head in _CLOSING_KEYWORDS:
            continue
        name = PurePosixPath(head).name
        if (
            "/" in head
            or head.startswith(("$", "`", "(", "{", "~"))
            or ENV_ASSIGN_RE.match(head)
            or name in _SHELLS
            or name in _LAUNCHERS
            or name in _DATA_HEADS
            or name in _RUNNERS
            or name in {"env", "eval", "exec", "command", "builtin", "uvx", "xargs", "sudo"}
            or _INTERPRETER.fullmatch(name)
            or shutil.which(head) is not None
        ):
            return True
    return False


def _scan_words(
    words: list[str], depth: int, max_depth: int, out: list[str], problems: list[str]
) -> None:
    """Read every later word of an unknown head as a possible command start (fail closed).

    A word after a ``-c``-style option (``su -c``, ``script -qc``) is read as a command
    string, and so is every argument word that contains whitespace (``parallel ::: 'make
    test'``; ``--run='make test'`` reads its value): any launcher whose arguments become
    commands is covered whatever its name (G35 residual). Each other non-option word starts
    a candidate command, which is peeled (a launcher or shell inside it is read) but not
    scanned again.

    A whitespace word is read as a command string only when its first word could run
    (``_could_run``). Prose passed as an argument (``--detail "never git push --force"``)
    starts with a word no shell would execute, so it is data, not a push (G7c, #1477).
    """
    for index in range(1, len(words)):
        word = words[index]
        if (word == "--command" or _BUNDLED_C.fullmatch(word)) and index + 1 < len(words):
            _unwrap_text(words[index + 1], depth + 1, max_depth, out, problems, carried=False)
        if any(ch.isspace() for ch in word):
            text = word.split("=", 1)[1] if word.startswith("-") and "=" in word else word
            if _could_run(text):
                _unwrap_text(text, depth + 1, max_depth, out, problems, carried=False)
        if word.startswith("-"):
            continue
        candidate = words[index:]
        out.append(shlex.join(candidate))
        _peel(candidate, depth, max_depth, out, problems, scan=False)


def _data_payload(segment: str) -> str | None:
    """The text ``printf`` or ``echo`` would write, when a later ``at`` runs it."""
    try:
        words = shlex.split(segment)
    except ValueError:
        return None
    if not words or PurePosixPath(words[0]).name not in {"printf", "echo"}:
        return None
    args = [word for word in words[1:] if not word.startswith("-")]
    if not args:
        return None
    text = args[0] if PurePosixPath(words[0]).name == "printf" else " ".join(args)
    return text.replace("\\n", "\n").strip()


def _command_behind_data_head(name: str, words: list[str]) -> list[str] | None:
    """The command a data head runs, for the forms the G35 residual audit names.

    ``git`` and the package managers stay data heads for every other subcommand.
    """
    if name == "git":
        rest = [word for word in words[1:] if not word.startswith("-")]
        if rest[:2] == ["bisect", "run"] and len(rest) > 2:
            return rest[2:]
        if rest[:2] == ["submodule", "foreach"] and len(rest) > 2:
            payload = rest[2] if len(rest) == 3 else shlex.join(rest[2:])
            try:
                return shlex.split(payload)
            except ValueError:
                return rest[2:]
        return None
    if name in {"npm", "pnpm", "yarn"} and len(words) > 2 and words[1] == "exec":
        rest = words[2:]
        if rest[:1] == ["--"]:
            rest = rest[1:]
        return rest or None
    return None


def _find_exec_argvs(words: list[str]) -> list[list[str]]:
    """The commands ``find -exec … ;`` (and ``-execdir``, ``-ok``, ``-okdir``) runs."""
    found: list[list[str]] = []
    index = 0
    while index < len(words):
        if words[index] in _FIND_EXEC:
            end = index + 1
            while end < len(words) and words[end] not in (";", "+"):
                end += 1
            argv = [word for word in words[index + 1 : end] if word != "{}"]
            if argv:
                found.append(argv)
            index = end
        index += 1
    return found


def _strip_grouping(words: list[str]) -> list[str]:
    """Drop ``(`` / ``{`` openers, unmatched ``)`` closers, and a trailing ``}``."""
    words = list(words)
    while words and (words[0].startswith("(") or words[0] == "{"):
        rest = words[0].lstrip("(") if words[0] != "{" else ""
        words = ([rest] if rest else []) + words[1:]
    while words and words[-1] == "}":
        words.pop()
    if words:
        last = words[-1]
        extra = last.count(")") - last.count("(")
        if extra > 0 and last.endswith(")"):
            trimmed = last
            while extra > 0 and trimmed.endswith(")"):
                trimmed, extra = trimmed[:-1], extra - 1
            words = words[:-1] + ([trimmed] if trimmed else [])
    return words


def _carried_strings(
    words: list[str], *, legacy: bool = False, stdin: str | None = None
) -> tuple[list[str], str | None]:
    """The command strings a shell (or ``eval`` / ``xargs``) carries, and any problem.

    ``legacy`` is ``wrapper_subcommands``' reading, unchanged: every ``-c`` /
    ``--command`` word's successor, and for ``xargs`` the rest of the line. Otherwise a
    shell's options are read the way the shell reads them: ``-c`` may be bundled
    (``-lc``), the string is the first non-option word after it, and ``-c`` with no
    string is a problem. Without ``-c`` a shell runs a script file (nothing carried), or
    reads stdin: a here-string or the heredoc body ``stdin`` is carried, and stdin from a
    pipe or a terminal is a problem, because this parser cannot see it (class A).
    """
    if legacy:
        found = [
            words[index + 1]
            for index, word in enumerate(words)
            if word in ("-c", "--command") and index + 1 < len(words)
        ]
        if words and words[0] == "xargs" and len(words) > 1:
            # xargs <cmd...> — everything after xargs is the wrapped command
            found.append(" ".join(words[1:]))
        return found, None
    name = PurePosixPath(words[0]).name
    if name == "eval":
        return ([" ".join(words[1:])] if len(words) > 1 else []), None
    carries = False
    reads_stdin = False
    index = 1
    while index < len(words):
        word = words[index]
        if word == "--":
            index += 1
            break
        if word in _SHELL_VALUED:
            index += 2
            continue
        if word == "--command" or _BUNDLED_C.fullmatch(word):
            carries = True
            index += 1
            continue
        if word.startswith(("-", "+")) and len(word) > 1:
            reads_stdin = reads_stdin or (word.startswith("-") and "s" in word[1:])
            index += 1
            continue
        break
    if not carries:
        for position, word in enumerate(words):
            if word == "<<<":
                if position + 1 < len(words):
                    return [words[position + 1]], None
                return [], f"`{name} <<<` without a string"
            if word.startswith("<<<"):
                return [word[3:]], None
        script = words[index] if index < len(words) else None
        if script is not None and not reads_stdin and not script.startswith("<"):
            return [], None
        if stdin is not None:
            return [stdin], None
        return [], f"`{name}` reads its commands from stdin (a pipe or the terminal)"
    if index >= len(words):
        return [], f"`{name} -c` without a command string"
    return [words[index]], None


def _option_value(word: str, valued: frozenset[str]) -> tuple[bool, bool]:
    """(is a valued option, its value is attached to this word)."""
    if word in valued:
        return True, False
    if word.startswith("--") and "=" in word and word.split("=", 1)[0] in valued:
        return True, True
    if not word.startswith("--") and len(word) > 2 and word[:2] in valued:
        return True, True
    return False, False


def _peel_env(words: list[str], assigns: list[str]) -> tuple[list[str], list[str], str | None]:
    """``env``'s command words (assignments moved to ``assigns``), carried strings, problem."""
    index = 0
    strings: list[str] = []
    while index < len(words):
        word = words[index]
        if word == "--":
            index += 1
            break
        if ENV_ASSIGN_RE.match(word):
            assigns.append(word)
            index += 1
            continue
        split, attached = _option_value(word, _ENV_SPLIT)
        if split:
            if attached:
                value = word.split("=", 1)[1] if word.startswith("--") else word[2:]
                index += 1
            elif index + 1 < len(words):
                value = words[index + 1]
                index += 2
            else:
                return [], [], "`env -S` without a command string"
            strings.append(" ".join([value, *words[index:]]))
            return [], strings, None
        valued, attached = _option_value(word, _ENV_VALUED)
        if valued:
            if not attached and index + 1 >= len(words):
                return [], [], f"`env {word}` without its argument"
            index += 1 if attached else 2
            continue
        if word in _ENV_FLAGS:
            index += 1
            continue
        if word.startswith("-"):
            return [], [], f"`env` option `{word}` is not one this gate can read"
        break
    return words[index:], strings, None


def _peel_launcher(
    name: str, launcher: _Launcher, words: list[str]
) -> tuple[list[str] | None, list[str], str | None]:
    """A launcher's command words (``None``: it runs none), carried strings, problem.

    Long options are read whole (``--opt`` / ``--opt=value``); short options one letter at
    a time, so a group (``-En``) or an attached value (``-oL``, ``-n5``) is read the way the
    launcher reads it. Any option not listed for the launcher is a problem (fail closed).
    """
    index = 0
    while index < len(words):
        word = words[index]
        if word == "--":
            index += 1
            break
        if not word.startswith("-") or word == "-":
            break
        if launcher.numeric and word[1:].isdigit():
            index += 1
            continue
        if word.startswith("--"):
            key, eq, value = word.partition("=")
            if key in launcher.stop:
                return None, [], None
            if key in launcher.carrier:
                if eq:
                    return None, [value], None
                if index + 1 >= len(words):
                    return [], [], f"`{name} {key}` without a command string"
                return None, [words[index + 1]], None
            if key in launcher.valued:
                if not eq and index + 1 >= len(words):
                    return [], [], f"`{name} {key}` without its argument"
                index += 1 if eq else 2
                continue
            if key in launcher.optional or (not eq and key in launcher.flags):
                index += 1
                continue
            return [], [], f"`{name}` option `{word}` is not one this gate can read"
        consumed = 1
        letters = word[1:]
        for position, letter in enumerate(letters):
            option = f"-{letter}"
            attached = letters[position + 1 :]
            if option in launcher.stop:
                return None, [], None
            if option in launcher.carrier:
                if attached:
                    return None, [attached], None
                if index + 1 >= len(words):
                    return [], [], f"`{name} {option}` without a command string"
                return None, [words[index + 1]], None
            if option in launcher.valued:
                if not attached:
                    if index + 1 >= len(words):
                        return [], [], f"`{name} {option}` without its argument"
                    consumed = 2
                break
            if option in launcher.optional:
                break
            if option in launcher.flags:
                continue
            return [], [], f"`{name}` option `{option}` is not one this gate can read"
        index += consumed
    rest = words[index:]
    if launcher.positional:
        # `timeout 30 cmd`, `flock FILE cmd`; `flock FILE -c 'cmd'` carries a string.
        tail = rest[launcher.positional :]
        if launcher.carrier and tail[:1] and tail[0] in launcher.carrier:
            if len(tail) < 2:
                return [], [], f"`{name} {tail[0]}` without a command string"
            return None, [tail[1]], None
        rest = tail
    return rest, [], None


def _substitution_end(segment: str, start: int) -> tuple[int, bool]:
    """(index just past the ``)`` closing a substitution opened before ``start``, closed).

    Parentheses are counted outside quotes only, so ``$(python3 -c "print(')')")`` closes
    where bash closes it. Single quotes escape nothing; elsewhere a backslash escapes the
    next character.
    """
    level = 1
    quote: str | None = None
    end = start
    while end < len(segment):
        ch = segment[end]
        if quote == "'":
            if ch == "'":
                quote = None
            end += 1
            continue
        if ch == "\\":
            end += 2
            continue
        if quote == '"':
            if ch == '"':
                quote = None
            end += 1
            continue
        if ch in "'\"":
            quote = ch
        elif ch == "(":
            level += 1
        elif ch == ")":
            level -= 1
            if level == 0:
                return end + 1, True
        end += 1
    return len(segment), False


def _substitutions(segment: str) -> list[str]:
    """Bodies of ``$( … )``, ``<( … )``, ``>( … )`` and backtick substitutions outside
    single quotes. An unclosed one runs to the end of the segment (``split_segments`` may
    have cut it); the parts after the cut are separate segments and are read there."""
    found: list[str] = []
    quote: str | None = None
    index = 0
    while index < len(segment):
        ch = segment[index]
        if ch == "\\" and quote != "'":
            index += 2
            continue
        if quote == "'":
            if ch == "'":
                quote = None
            index += 1
            continue
        if ch == "'" and quote is None:
            quote = "'"
            index += 1
            continue
        if ch == '"':
            quote = None if quote == '"' else '"'
            index += 1
            continue
        if ch in "$<>" and segment[index + 1 : index + 2] == "(":
            start = index + 2
            if segment[start : start + 1] == "(":
                # $(( … )) is arithmetic, not a command.
                index = start + 1
                continue
            end, closed = _substitution_end(segment, start)
            body = segment[start : end - 1] if closed else segment[start:]
            if body.strip():
                found.append(body)
            index = end
            continue
        if ch == "`":
            end = segment.find("`", index + 1)
            body = segment[index + 1 : end] if end != -1 else segment[index + 1 :]
            if body.strip():
                found.append(body)
            index = end + 1 if end != -1 else len(segment)
            continue
        index += 1
    return found


#: Executables whose ``-C <path>`` names a directory. For ``git`` that is the
#: repo. For ``make`` it is the makefile directory — the workspace a goal
#: acts on is ``WS=`` (Makefile ``WS ?= $(CURDIR)``). When ``WS=`` is present
#: it is the named root and ``make -C`` is not.
_DASH_C_EXECUTABLES = frozenset({"git", "make"})

ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
MAKE_WORKSPACE_VARS = frozenset({"WS", "L9_L4_WORKSPACE"})
_MAKE_OPTS_WITH_ARG = frozenset(
    {"-C", "-f", "-j", "-l", "-o", "-W", "--directory", "--file", "--makefile", "--jobs"}
)


def _assignment_value(token: str, keys: frozenset[str]) -> str | None:
    if not ENV_ASSIGN_RE.match(token):
        return None
    key, _, value = token.partition("=")
    if key not in keys:
        return None
    cleaned = _dequote(value.strip())
    return cleaned or None


def make_workspace_raw(segment: str) -> str | None:
    """Last ``WS=`` / ``L9_L4_WORKSPACE=`` on a make segment, or None."""
    tokens = segment_words(segment)
    index = 0
    found: str | None = None
    while index < len(tokens) and ENV_ASSIGN_RE.match(tokens[index]):
        raw = _assignment_value(tokens[index], MAKE_WORKSPACE_VARS)
        if raw is not None:
            found = raw
        index += 1
    if index >= len(tokens) or PurePosixPath(tokens[index]).name != "make":
        return None
    index += 1
    while index < len(tokens):
        token = tokens[index]
        if token in _MAKE_OPTS_WITH_ARG:
            index += 2
            continue
        raw = _assignment_value(token, MAKE_WORKSPACE_VARS)
        if raw is not None:
            found = raw
        index += 1
    return found


def extract_named_roots(command: str) -> list[str]:
    """Static repo paths named by ``git -C``, make ``WS=`` / ``make -C``, or ``cd``.

    A make ``WS=`` / ``L9_L4_WORKSPACE=`` is the workspace the Makefile acts
    on. ``make -C`` is only used when those are absent (CURDIR after ``-C``).

    Fail-closed: tokens containing ``$``, backticks, ``(``/``)``, wildcards,
    braces, or ``~`` are ignored (dynamic targets never widen a gate).
    Heredoc bodies are stripped first — data inside them is not a command.
    Every command the line runs is read, wrappers peeled (``unwrap_command``, G35),
    so ``bash -c 'git -C /x push'`` names ``/x``; a root counts once per top-level
    segment, however many of its forms name it. Only the execution gate uses this.
    """
    roots: list[str] = []
    for top in split_segments(strip_heredoc_bodies(command)):
        roots.extend(dict.fromkeys(_segment_named_roots(top)))
    return roots


def _segment_named_roots(top: str) -> list[str]:
    """Roots named by one top-level segment and every command it wraps (each once there)."""
    roots: list[str] = []
    for segment in unwrap_command(top).commands:
        make_ws = make_workspace_raw(segment)
        skip_make_dash_c = False
        if make_ws and not any(ch in make_ws for ch in "$`()*?[]{}~"):
            roots.append(make_ws)
            skip_make_dash_c = True
        tokens = segment_words(segment)
        for index, token in enumerate(tokens):
            head = token.rstrip(";")
            candidate: str | None = None
            if (
                head in _DASH_C_EXECUTABLES
                and index + 2 < len(tokens)
                and tokens[index + 1] == "-C"
            ):
                if skip_make_dash_c and head == "make":
                    continue
                candidate = tokens[index + 2]
            elif head == "cd" and index + 1 < len(tokens):
                candidate = tokens[index + 1]
            if candidate is None:
                continue
            candidate = _dequote(candidate)
            if not candidate or any(ch in candidate for ch in "$`()*?[]{}~"):
                continue
            roots.append(candidate)
    return roots


# --- Effective directory per segment (#971) -----------------------------------

_DYNAMIC_PATH_CHARS = frozenset("$`()*?[]{}~")


def _static_path(token: str) -> str | None:
    value = _dequote(token)
    if not value or any(ch in _DYNAMIC_PATH_CHARS for ch in value):
        return None
    return value


def _git_dash_c(words: list[str], cwd: Path) -> Path | None:
    """The directory a ``git`` word list runs in after its ``-C`` options."""
    index = 1
    here = cwd
    while index < len(words):
        word = words[index]
        if word == "-C" and index + 1 < len(words):
            path = _static_path(words[index + 1])
            if path is None:
                return None
            here = here / path
            index += 2
            continue
        if word.startswith("-"):
            index += 1
            continue
        break
    return here


def segments_with_directories(
    command: str, root: Path | None, *, nested: bool = True
) -> list[tuple[str, Path | None]]:
    """Every executable segment paired with the directory it effectively runs in.

    Starts at ``root``. A ``cd <dir>`` segment moves later segments (the common
    ``cd X && git ...`` chain); ``git -C <dir>`` moves its own segment (cumulative,
    relative to the current directory). A dynamic or absent ``cd`` target, or a
    dynamic ``-C``, makes the directory unknown (None) -- callers keep their
    session root then, so an unknown target never widens a gate. Wrapper-nested
    segments (``bash -c '...'``) inherit their parent's directory. Heredoc bodies
    are data, not commands.
    """
    found: list[tuple[str, Path | None]] = []
    cwd: Path | None = root
    for segment in split_segments(strip_heredoc_bodies(command)):
        words = segment_words(segment)
        index = 0
        while index < len(words) and "=" in words[index] and not words[index].startswith("-"):
            index += 1
        words = words[index:]
        here = cwd
        if words and words[0] == "cd":
            target = _static_path(words[1]) if len(words) > 1 else None
            if not target:
                cwd = None
            elif Path(target).is_absolute():
                cwd = Path(target)
            else:
                cwd = cwd / target if cwd is not None else None
            here = cwd
        elif words and PurePosixPath(words[0]).name == "git" and here is not None:
            here = _git_dash_c(words, here)
        found.append((segment, here))
        if not nested:
            continue
        for inner in wrapper_subcommands(segment):
            inner_words = segment_words(inner)
            inner_here = here
            if inner_words and PurePosixPath(inner_words[0]).name == "git" and inner_here:
                inner_here = _git_dash_c(inner_words, inner_here)
            found.append((inner, inner_here))
    return found


def git_toplevel(path: Path) -> Path | None:
    """The work-tree root containing ``path``, or None when it is not in one."""
    import subprocess

    try:
        proc = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    top = proc.stdout.strip()
    return Path(top) if proc.returncode == 0 and top else None
