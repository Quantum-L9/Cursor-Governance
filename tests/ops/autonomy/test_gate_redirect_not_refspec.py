"""Lane GATE-REFSPEC-FIX: a shell redirection is never a push argument.

Witnesses: issues #1688, #1769, #1777, #1784 and #1820. Each reported the same refusal: the
execution gate read the redirection in ``git push origin <ref> 2>&1 | tail`` as a push
refspec and refused it as a force-push ("source '2>&1' does not resolve to a commit").

Root cause: the push classifiers built the push argv with ``command_parse.segment_words``
(plain ``shlex.split``), which keeps ``2>&1``, ``>/dev/null``, ``> log`` and ``<<EOF`` as
words. ``command_parse.argv_words`` drops them, as the shell does, and every push-argument
parser now uses it. A real force (a forcing flag, a ``+`` refspec, a non-fast-forward)
stays refused with or without a redirection.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import command_parse  # noqa: E402
import git_guardrails  # noqa: E402
import merge_gate  # noqa: E402


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_builder = _load("gate_refspec_fix_merge_gate", Path(__file__).with_name("test_merge_gate.py"))
ff_repo = _builder.ff_repo
FF_FORCE = _builder.FF_FORCE


def _denied(command: str, cwd: Path) -> tuple[bool, str]:
    code, out = _builder._ff_run(command, cwd)
    assert code == 0, out
    return _builder._ff_denied(out), out


# --- argv_words ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("segment", "argv"),
    [
        ("git push origin HEAD:x 2>&1", ["git", "push", "origin", "HEAD:x"]),
        ("git push origin x 2>/dev/null", ["git", "push", "origin", "x"]),
        ("git push origin x > /tmp/log 2>&1", ["git", "push", "origin", "x"]),
        ("git push origin x >>log", ["git", "push", "origin", "x"]),
        ("git push origin x &>log", ["git", "push", "origin", "x"]),
        ("git push origin x >&2", ["git", "push", "origin", "x"]),
        ("git push origin x 2>& 1", ["git", "push", "origin", "x"]),
        ("git push origin x < /dev/null", ["git", "push", "origin", "x"]),
        ("cat <<EOF", ["cat"]),
        ("cat << EOF", ["cat"]),
    ],
)
def test_argv_words_drops_redirections_and_their_targets(segment: str, argv: list[str]) -> None:
    assert command_parse.argv_words(segment) == argv


@pytest.mark.parametrize(
    "segment",
    [
        "git push origin HEAD:x",
        "git commit -m 'a > b'",
        'git commit -m "2>&1 is a redirect"',
        "diff <(git show a) <(git show b)",
        "git log --format='%h > %s'",
        "echo a\\ b",
    ],
)
def test_argv_words_without_a_redirection_is_segment_words(segment: str) -> None:
    assert command_parse.argv_words(segment) == command_parse.segment_words(segment)


def test_a_quoted_redirection_is_an_argument() -> None:
    assert command_parse.argv_words("git commit -m '2>&1' 2>&1") == [
        "git",
        "commit",
        "-m",
        "2>&1",
    ]


def test_segment_words_still_carries_redirections_for_the_write_judges() -> None:
    """argv parsing changed; the words the redirection-write judges read did not."""
    assert command_parse.segment_words("git push origin x > out") == [
        "git",
        "push",
        "origin",
        "x",
        ">",
        "out",
    ]


# --- unwrap_command keeps a redirection a redirection ----------------------------------


@pytest.mark.parametrize(
    ("command", "peeled"),
    [
        ("git push origin HEAD:x 2>&1", "git push origin HEAD:x 2>&1"),
        ("timeout 9 git push origin HEAD:x 2>&1", "git push origin HEAD:x 2>&1"),
        ("env A=1 git push origin HEAD:x > log", "A=1 git push origin HEAD:x > log"),
    ],
)
def test_unwrap_never_quotes_a_redirection_into_an_argument(command: str, peeled: str) -> None:
    """Root cause: the peeled form was ``shlex.join`` of the words, so ``2>&1`` came back
    as the quoted argument ``'2>&1'`` and every gate reading it saw an extra argument."""
    commands = command_parse.unwrap_command(command).commands
    assert peeled in commands, commands
    assert not any("'2>&1'" in inner or "'>'" in inner for inner in commands), commands


@pytest.mark.parametrize(
    "command",
    [
        "timeout 9 git push origin HEAD:x -o '>' --force HEAD:diverged",
        "git push origin HEAD:x -o '>' --force HEAD:diverged",
        'timeout 9 git push origin -o ">" --force HEAD:diverged',
        "timeout 9 git push origin -o '2>&1' --force HEAD:diverged",
    ],
)
def test_a_quoted_redirection_shaped_argument_stays_an_argument(command: str) -> None:
    """Codex review on #2071: deciding from the unquoted word turned ``-o '>'`` into a
    redirection, which then swallowed ``--force``. Only a raw unquoted token is one."""
    commands = command_parse.unwrap_command(command).commands
    assert all("--force" in command_parse.argv_words(inner) for inner in commands), commands
    assert merge_gate._forces_push(command), command


@pytest.mark.parametrize(
    "command",
    [
        "timeout 9 git push origin HEAD:lane 2>'>' --force",
        'timeout 9 git push origin HEAD:lane 2>">" --force',
        "timeout 9 git push origin HEAD:lane >'>' --force",
        "env A=1 git push origin HEAD:lane 2>'>' --force",
    ],
)
def test_a_redirection_with_a_quoted_target_keeps_its_quoting_when_peeled(command: str) -> None:
    """Codex P1 on #2093: ``2>'>'`` was re-joined as the bare word ``2>>``, a target-less
    append that took ``--force`` as its target, so the peeled push read as a fast-forward.
    The peeled form keeps the raw redirection token; every layer still sees ``--force``."""
    commands = command_parse.unwrap_command(command).commands
    assert len(commands) > 1, commands
    assert all("--force" in command_parse.argv_words(inner) for inner in commands), commands
    assert not any(" 2>> " in inner or " >> " in inner for inner in commands), commands
    assert merge_gate._forces_push(command), command


def test_a_quoted_argument_stays_quoted_in_the_peeled_form() -> None:
    commands = command_parse.unwrap_command("timeout 9 git commit -m 'a > b'").commands
    assert "git commit -m 'a > b'" in commands, commands


# --- the issues' exact commands --------------------------------------------------------

ISSUE_COMMANDS = [
    # #1688 (Cursor-Governance#1682, Constellation.Gate#128, enrichment.inference.engine#591)
    pytest.param("git push origin HEAD:agent/x/P1-F 2>&1 | tail", id="1688-head-colon-tail"),
    pytest.param("git push origin HEAD:agent/x/P1-F 2>&1 | tail -1", id="1688-tail-1"),
    # #1769 (l9-ci-debt-resolver#98): commit and push in one compound command
    pytest.param(
        "git commit -q --allow-empty -m wip && git push origin HEAD:agent/x/P1-F 2>&1",
        id="1769-commit-then-push",
    ),
    # #1777 (l9-ci-debt-intelligence#138)
    pytest.param("git push origin HEAD:agent/x/P1-F 2>&1 | tail", id="1777-push-tail"),
    # #1784 (Cursor-Governance#1773): stderr redirect after the publish verb
    pytest.param("git push origin HEAD:agent/x/P1-F 2>/dev/null", id="1784-stderr-devnull"),
    # #1820 (l9-ci-core#508)
    pytest.param("git push origin HEAD:agent/x/P1-F 2>&1", id="1820-plain-redirect"),
    # this lane's own witness (session refusal on #2032)
    pytest.param("git push origin HEAD:refs/heads/agent/x/P1-F 2>&1 | tail -3", id="refs-heads"),
    pytest.param("git push origin HEAD:agent/x/P1-F > /tmp/push.log 2>&1", id="file-and-dup"),
    pytest.param("timeout 60 git push origin HEAD:agent/x/P1-F 2>&1 | tail", id="launcher"),
]


@pytest.mark.parametrize("command", ISSUE_COMMANDS)
def test_a_fast_forward_with_a_redirection_is_not_a_force_push(ff_repo: Path, command: str) -> None:
    denied, out = _denied(command, ff_repo)
    assert not denied, out


@pytest.mark.parametrize("command", [c.values[0] for c in ISSUE_COMMANDS])
def test_the_never_waive_classifier_agrees(command: str) -> None:
    assert not merge_gate._forces_push(command), command


# --- a real force stays refused with a redirection -------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        pytest.param("git push origin HEAD:diverged 2>&1 | tail", id="non-fast-forward"),
        pytest.param(f"git push {FF_FORCE} origin HEAD:agent/x/P1-F 2>&1", id="force-flag"),
        pytest.param("git push origin +HEAD:agent/x/P1-F 2>&1 | tail -1", id="plus-refspec"),
        pytest.param("git push origin :agent/x/P1-F 2>/dev/null", id="delete-refspec"),
        pytest.param(
            f"timeout 9 git push origin HEAD:agent/x/P1-F -o '>' {FF_FORCE} HEAD:diverged",
            id="codex-quoted-gt-push-option",
        ),
        pytest.param(
            "timeout 9 git push origin HEAD:agent/x/P1-F -o '>' HEAD:diverged 2>&1",
            id="codex-quoted-gt-non-fast-forward",
        ),
    ],
)
def test_a_real_force_with_a_redirection_is_still_denied(ff_repo: Path, command: str) -> None:
    denied, out = _denied(command, ff_repo)
    assert denied, out


@pytest.mark.parametrize(
    ("plain", "redirected"),
    [
        ("git push origin HEAD:agent/x/P1-F", "git push origin HEAD:agent/x/P1-F 2>&1"),
        (f"git push {FF_FORCE} origin lane", f"git push {FF_FORCE} origin lane 2>&1"),
        ("git push origin +lane", "git push origin +lane 2>/dev/null"),
    ],
)
def test_guardrails_judge_a_redirected_push_as_its_plain_form(
    ff_repo: Path, plain: str, redirected: str
) -> None:
    assert git_guardrails.command_requires_human(
        redirected, root=ff_repo
    ) == git_guardrails.command_requires_human(plain, root=ff_repo)
