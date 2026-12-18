"""Unit tests for the quote-aware command parser shared by the autonomy gates."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

from command_parse import (  # noqa: E402
    UNRESOLVED_VARIABLE_PREFIX,
    extract_named_roots,
    make_workspace_raw,
    resolve_literal_variables,
    segments_with_directories,
    split_segments,
    strip_heredoc_bodies,
)


def test_strip_heredoc_bodies_removes_data():
    command = "python - <<'EOF'\ngit revert foo\necho inside\nEOF\ngit status"
    stripped = strip_heredoc_bodies(command)
    assert "git revert" not in stripped
    assert stripped.strip().endswith("git status")


def test_strip_heredoc_bodies_allows_redirect_after_delimiter():
    command = "cat <<'EOF' > notes.md\ngit revert foo\nEOF\necho done"
    stripped = strip_heredoc_bodies(command)
    assert "git revert" not in stripped
    assert "echo done" in stripped


def test_shift_expression_is_not_a_heredoc_opener():
    command = "print(1 << SHIFT)\ngit revert foo"
    stripped = strip_heredoc_bodies(command)
    assert "git revert" in stripped


def test_strip_heredoc_bodies_handles_nested_terminator_words():
    # A data line that equals the terminator closes early → we match MORE text
    # afterwards (fail-closed direction), never hide the tail.
    command = "cat <<EOF\nhello\nEOF\nEOF\ngit revert x\nEOF\necho done"
    stripped = strip_heredoc_bodies(command)
    assert "git revert" in stripped


def test_split_segments_honors_quotes():
    command = "echo 'a && b' ; git status && printf \"x|y\""
    segments = split_segments(command)
    assert segments[0] == "echo 'a && b'"
    assert segments[1] == "git status"
    assert segments[2] == 'printf "x|y"'


def test_split_segments_splits_or():
    segments = split_segments("git push || echo fail")
    assert segments == ["git push", "echo fail"]


def test_extract_named_roots_static_only():
    command = 'cd /tmp/work && git -C /tmp/work push origin HEAD && git -C "$DYNAMIC" push'
    assert extract_named_roots(command) == ["/tmp/work", "/tmp/work"]


def test_extract_named_roots_rejects_dynamic_and_unsafe_tokens():
    assert extract_named_roots("cd ~/repo && git push") == []
    assert extract_named_roots("git -C $(pwd) push") == []
    assert extract_named_roots("git -C '$(pwd)' push") == []
    assert extract_named_roots("cd /tmp/x* && git push") == []


def test_extract_named_roots_ignores_heredoc_data():
    command = (
        "python - <<'EOF'\ncd /tmp/not-a-command && git -C /tmp/also-data push\nEOF\n"
        "cd /tmp/real && git push"
    )
    assert extract_named_roots(command) == ["/tmp/real"]


@pytest.mark.parametrize("bad", ["", None])
def test_extract_named_roots_empty_command(bad):
    assert extract_named_roots(bad or "") == []


def test_make_workspace_raw_leading_and_trailing():
    assert make_workspace_raw("WS=/tmp/wb make pr") == "/tmp/wb"
    assert make_workspace_raw("make -C /tmp/gov pr WS=/tmp/wb") == "/tmp/wb"
    assert make_workspace_raw("PR_REMEDIATE=0 make pr") is None
    assert make_workspace_raw("git -C /tmp/wb push") is None


def test_extract_named_roots_make_ws_beats_make_dash_c():
    """Governance makefile lives at -C; the target checkout is WS=."""
    command = "PR_REMEDIATE=0 make -C /tmp/gov pr WS=/tmp/wb"
    assert extract_named_roots(command) == ["/tmp/wb"]


def test_extract_named_roots_make_dash_c_when_ws_absent():
    assert extract_named_roots("make -C /tmp/gov pr") == ["/tmp/gov"]


def test_make_workspace_raw_quoted_path_with_spaces():
    assert make_workspace_raw('make pr WS="/tmp/Consumer Repo"') == "/tmp/Consumer Repo"
    assert make_workspace_raw('WS="/tmp/Consumer Repo" make pr') == "/tmp/Consumer Repo"


def test_extract_named_roots_quoted_ws_with_spaces():
    assert extract_named_roots('make pr WS="/tmp/Consumer Repo"') == ["/tmp/Consumer Repo"]


def test_heredoc_opener_may_be_followed_by_a_separator():
    """`cmd <<EOF && next` is ordinary Bash: the body still starts next line.

    Only redirects were accepted after the delimiter, so this form was not an
    opener at all and its body was never stripped. That leaked DATA into
    command matching: split_segments splits on `&&` wherever it appears, so
    prose in a commit message became a segment whose first word is `git`.
    """
    command = "git commit -F - <<'MSG' && git log --oneline -1\ngit revert foo\nMSG\necho done"
    stripped = strip_heredoc_bodies(command)
    assert "git revert" not in stripped
    assert "git log --oneline -1" in stripped, "the sibling command shares the opener line"
    assert "echo done" in stripped


def test_heredoc_opener_accepts_redirects_then_separator():
    command = "cat <<'EOF' > notes.md && echo saved\ngit revert foo\nEOF\necho done"
    stripped = strip_heredoc_bodies(command)
    assert "git revert" not in stripped
    assert "echo saved" in stripped
    assert "echo done" in stripped


def test_quoted_shift_text_is_still_not_an_opener():
    """Widening the remainder rule must not make quoted text open a heredoc."""
    command = 'echo "a << EOF" && git status\ngit revert foo'
    stripped = strip_heredoc_bodies(command)
    assert "git revert" in stripped, "nothing was opened, so nothing may be hidden"


def test_unterminated_heredoc_does_not_hide_later_commands():
    """Fail-OPEN guard: an opener that never closes must not blind the scan.

    Skipping to end-of-input would leave every later line unmatched. Widening
    which lines count as openers would widen that blindness too, so a
    terminator is only honoured when a matching closing line actually follows.
    """
    command = "cat <<EOF && echo hi\nsome data\ngit revert HEAD~3"
    stripped = strip_heredoc_bodies(command)
    assert "git revert HEAD~3" in stripped


# --- G01c: a single `&` (backgrounding) ends a command like `;` does ---


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("true & git push origin b", ["true", "git push origin b"]),
        ("sleep 1 &git push origin b", ["sleep 1", "git push origin b"]),
        ("a & b & c", ["a", "b", "c"]),
        ("git push origin b &", ["git push origin b"]),
        ("(cd x && git push) & wait", ["(cd x", "git push)", "wait"]),
    ],
)
def test_split_segments_splits_on_a_background_ampersand(command, expected):
    assert split_segments(command) == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("git push origin b 2>&1", ["git push origin b 2>&1"]),
        ("git push origin b >&2", ["git push origin b >&2"]),
        ("git push origin b &> push.log", ["git push origin b &> push.log"]),
        ("git push origin b &>> push.log", ["git push origin b &>> push.log"]),
        ("cmd 0<&3", ["cmd 0<&3"]),
        ("a && b", ["a", "b"]),
        ("a || b", ["a", "b"]),
        ("a | b", ["a", "b"]),
        ("a; b", ["a", "b"]),
        ("echo 'x & y'", ["echo 'x & y'"]),
        ('echo "x & y"', ['echo "x & y"']),
        (r"echo x \& y", [r"echo x \& y"]),
        ("git push origin b 2>&1 | tail -3", ["git push origin b 2>&1", "tail -3"]),
    ],
)
def test_an_ampersand_that_is_not_a_command_terminator_does_not_split(command, expected):
    assert split_segments(command) == expected


def test_a_backgrounded_push_reaches_the_publication_gate():
    """`true & git push origin b` was one segment headed `true`: no publication seen."""
    import first_publication_gate

    forms = first_publication_gate.publication_forms("true & git push origin b")
    assert [form["branch"] for form in forms] == ["b"]


@pytest.mark.parametrize("command", ["a |& b", "a|&b"])
def test_the_ampersand_of_a_stderr_pipe_is_part_of_the_pipe(command):
    assert split_segments(command) == ["a", "b"]


# --- Literal variables assigned earlier in the same command (#1190, #1222, #1417)

_GONE = "${" + UNRESOLVED_VARIABLE_PREFIX + "S}"


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("S=/tmp/x; rm -rf $S/state-stage", "S=/tmp/x; rm -rf /tmp/x/state-stage"),
        ('S=/tmp/x && rm -rf "$S/a"', 'S=/tmp/x && rm -rf "/tmp/x/a"'),
        ("S=/tmp/x; rm -rf ${S}/a", "S=/tmp/x; rm -rf /tmp/x/a"),
        ("export S=/repo; git -C $S checkout main", "export S=/repo; git -C /repo checkout main"),
        ("S='/tmp/x'; rm -rf $S/y", "S='/tmp/x'; rm -rf /tmp/x/y"),
        ("S=/r\nrm -rf $S/y 2>&1 | tail -3", "S=/r\nrm -rf /r/y 2>&1 | tail -3"),
        ("true && S=/x && rm -rf $S/y", "true && S=/x && rm -rf /x/y"),
        ("S=/a T=$S; rm $T/q", "S=/a T=/a; rm /a/q"),
        ("S=/a; T=$S/b; rm -rf $T", "S=/a; T=/a/b; rm -rf /a/b"),
        ('S=/r; make -C /g pr WS="$S"', 'S=/r; make -C /g pr WS="/r"'),
        ("A=/a && S=/x; rm -rf $S/y", "A=/a && S=/x; rm -rf /x/y"),
        ("A=$(false) && S=/x && rm -rf $S/y", "A=$(false) && S=/x && rm -rf /x/y"),
    ],
)
def test_literal_assignment_resolves_later_uses(command: str, expected: str) -> None:
    assert resolve_literal_variables(command) == expected


@pytest.mark.parametrize(
    "command",
    [
        "S=$(mktemp -d); rm -rf $S/x",
        "S=`mktemp -d`; rm -rf $S/x",
        "S=/tmp/x; S=$(cmd); rm -rf $S/x",
        "S=/tmp/x; S=$OTHER; rm -rf $S/x",
        "false && S=/x; rm -rf $S/y",
        "S=/x || S=/y; rm -rf $S/z",
        "S=/x | cat; rm -rf $S/z",
        "S=/x & rm -rf $S/z",
        "S=; rm -rf $S/z",
        'S=""; rm -rf $S/z',
        'S="/tmp/x y"; rm -rf $S/y',
        "S=~/x; rm -rf $S/y",
        "S='/tmp/*'; rm -rf $S/y",
        "S=/a; unset S; rm -rf $S/z",
        "S=/a; read S; rm -rf $S/z",
        "S=/a; source f; rm -rf $S/z",
        "S=/a; eval x; rm -rf $S/z",
        "S=/a; S+=b; rm -rf $S/z",
        "S=/a; printf -v S %s /b; rm -rf $S/z",
        "S=/a; : ${S:=/b}; rm -rf $S/z",
        "S=/repo; bash -c 'rm -rf $S/x'",
        "A=$(false) && S=/x; rm -rf $S/y",
    ],
)
def test_non_literal_or_uncertain_assignment_is_never_resolved(command: str) -> None:
    """Fail closed: the use is renamed so not even the hook's environment resolves it."""
    resolved = resolve_literal_variables(command)
    tail = resolved.rsplit(";", 1)[-1].rsplit("&", 1)[-1]
    assert "/tmp/x/" not in tail and "/a/z" not in tail and "/x/" not in tail, resolved
    assert UNRESOLVED_VARIABLE_PREFIX + "S" in tail, resolved


_RENAMED = UNRESOLVED_VARIABLE_PREFIX + "S"


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("S=$(cmd); rm -rf $S/x", "S=$(cmd); rm -rf " + _GONE + "/x"),
        ('S=$(cmd); "$S" x.py', 'S=$(cmd); "' + _GONE + '" x.py'),
        ("S=$(cmd); echo $S.y $Sx", "S=$(cmd); echo " + _GONE + ".y $Sx"),
        ("S=$(cmd); rm -rf ${S}/x", "S=$(cmd); rm -rf " + _GONE + "/x"),
        ('S=$(cmd); "${S}" x.py', 'S=$(cmd); "' + _GONE + '" x.py'),
        ("S=$(cmd); echo ${S:-d}", "S=$(cmd); echo ${" + _RENAMED + ":-d}"),
    ],
)
def test_an_unresolved_use_is_renamed_to_the_braced_marker(command: str, expected: str) -> None:
    """`$S` and `${S}` alike become `${…}` (F-2219-2): a name the command assigned a value
    the gate cannot read is a word assembled at run time, never a plain `$NAME`. The name
    ends where the original did, so `$Sx` (another variable) is untouched."""
    assert resolve_literal_variables(command) == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("G=$(command -v gh); $G pr merge 1", "G=$(command -v gh); gh pr merge 1"),
        ('P="$(command -v python3)"; "$P" x.py', 'P="$(command -v python3)"; "python3" x.py'),
        ("P=$(type -P python3); $P x.py", "P=$(type -P python3); python3 x.py"),
        ("P=$(which python3); $P x.py", "P=$(which python3); python3 x.py"),
    ],
)
def test_a_command_lookup_is_read_as_the_tool_it_names(command: str, expected: str) -> None:
    """`P=$(command -v TOOL); $P …` runs TOOL, so the gates classify it as TOOL."""
    assert resolve_literal_variables(command) == expected


@pytest.mark.parametrize(
    "command",
    [
        "G=$(command -v $T); $G pr merge 1",
        "G=$(command -v gh | head -1); $G pr merge 1",
        'G="$(command -v gh); $G pr merge 1',
        "alias gh=ls; G=$(command -v gh); $G pr merge 1",
    ],
)
def test_any_other_substitution_stays_unread(command: str) -> None:
    resolved = resolve_literal_variables(command)
    assert "gh pr merge" not in resolved.rsplit(";", 1)[-1], resolved


def test_prefix_assignment_does_not_reach_the_commands_own_arguments() -> None:
    """bash expands `rm`'s words before `A=/x` applies: `$A` is the old value."""
    assert resolve_literal_variables("A=/x rm -rf $A/y") == "A=/x rm -rf $A/y"
    assert resolve_literal_variables("A=/x make pr WS=$A") == "A=/x make pr WS=$A"
    assert resolve_literal_variables("A=/x rm -rf $A/y; rm -rf $A/z").endswith(
        "rm -rf " + "${" + UNRESOLVED_VARIABLE_PREFIX + "A}/z"
    )


def test_prefix_assignment_overrides_nothing_for_the_shell() -> None:
    assert resolve_literal_variables("S=/a; S=/b rm -rf $S/y") == "S=/a; S=/b rm -rf /a/y"


@pytest.mark.parametrize(
    "command",
    [
        "rm -rf $S/x",
        "if true; then S=/x; fi; rm -rf $S/y",
        "(S=/x); rm -rf $S/y",
        "f() { S=/x; }; f; rm -rf $S/y",
        "IFS=/; S=/tmp/x; rm -rf $S",
        "S=/r; declare -n R=S; R=/e; rm -rf $S",
        "S=/x; cat <<EOF\n$S\nEOF\nrm -rf $S/y",
        "S=/a; echo \\$S",
    ],
)
def test_unprovable_structure_leaves_the_command_unchanged(command: str) -> None:
    assert resolve_literal_variables(command) == command


def test_shell_managed_names_are_never_literal() -> None:
    assert resolve_literal_variables("PWD=/x; rm -rf $PWD/y").endswith(
        "${" + UNRESOLVED_VARIABLE_PREFIX + "PWD}/y"
    )
    assert resolve_literal_variables("PWD=/x; rm -rf ${PWD}/y").endswith(
        "${" + UNRESOLVED_VARIABLE_PREFIX + "PWD}/y"
    )
    command = 'cd "/c" && make -C "/m" pr WS="$PWD"'
    assert resolve_literal_variables(command) == command


def test_absolute_dash_c_is_honoured_when_the_cwd_is_unknown() -> None:
    """#1222: an absolute `git -C` names its repository whatever the cwd is."""
    got = segments_with_directories("git -C /srv/r checkout main && git -C rel status", None)
    assert [str(d) for _s, d in got] == ["/srv/r", "None"]
    got = segments_with_directories("cd $X && git -C /srv/r reset", Path("/s"))
    assert [str(d) for _s, d in got] == ["None", "/srv/r"]
