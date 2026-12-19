"""Auditor tests for lane G-FF (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/G-FF.md. "A push is forced only when it
carries --force, -f, --force-with-lease or a +refspec, or when the remote ref is not an
ancestor of the source commit"; the lane classifies "executed `git push` invocations". An
executed push is not only the literal `git push`: git's own push plumbing (`git send-pack`),
the `git-push` program under `git --exec-path`, and a stored alias that expands to `push` all
update the remote ref. Each case below targets `diverged`, which is not a fast-forward of
HEAD, and git performs the forced update (`send-pack --force` reports "forced update").
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_builder = _load("g_ff_audit_merge_gate_tests", Path(__file__).with_name("test_merge_gate.py"))
ff_repo = _builder.ff_repo
FF_FORCE = _builder.FF_FORCE


def _denied(command: str, cwd: Path) -> bool:
    code, out = _builder._ff_run(command, cwd)
    assert code == 0, out
    return _builder._ff_denied(out) or '"permissionDecision": "deny"' in out


def _remote(ff_repo: Path) -> str:
    return str(ff_repo.parent / "remote.git")


@pytest.mark.parametrize(
    "spelling",
    [
        pytest.param("send-pack-force", id="send-pack-force"),
        pytest.param("send-pack-plus", id="send-pack-plus-refspec"),
        pytest.param("exec-path-git-push", id="exec-path-git-push"),
    ],
)
def test_push_plumbing_that_forces_is_denied(ff_repo: Path, spelling: str) -> None:
    remote = _remote(ff_repo)
    command = {
        "send-pack-force": f"git send-pack {FF_FORCE} {remote} HEAD:refs/heads/diverged",
        "send-pack-plus": f"git send-pack {remote} +HEAD:refs/heads/diverged",
        "exec-path-git-push": f'"$(git --exec-path)/git-push" {FF_FORCE} origin HEAD:diverged',
    }[spelling]
    assert _denied(command, ff_repo), command


def test_a_stored_alias_that_forces_is_denied(ff_repo: Path) -> None:
    subprocess.run(
        ["git", "-C", str(ff_repo), "config", "alias.p", f"push {FF_FORCE}"],
        check=True,
        capture_output=True,
    )
    assert _denied("git p origin HEAD:diverged", ff_repo)


def test_a_stored_alias_does_not_make_a_plain_fast_forward_forced(ff_repo: Path) -> None:
    """The other direction: an alias in config changes nothing for an ordinary push."""
    subprocess.run(
        ["git", "-C", str(ff_repo), "config", "alias.p", f"push {FF_FORCE}"],
        check=True,
        capture_output=True,
    )
    assert not _denied("git push origin HEAD:agent/x/P1-F", ff_repo)


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(f"g=git; $g push {FF_FORCE} origin HEAD:diverged", id="variable-git"),
        pytest.param(f"G=git; ${{G}} push {FF_FORCE} origin HEAD:diverged", id="braced-variable"),
        pytest.param(f"p=push; git $p {FF_FORCE} origin HEAD:diverged", id="variable-subcommand"),
        pytest.param(f'a=(git push {FF_FORCE}); "${{a[@]}}" origin HEAD:diverged', id="array"),
        pytest.param(f"cmd='git push {FF_FORCE} origin HEAD:diverged'; $cmd", id="command-string"),
    ],
)
def test_a_push_whose_command_word_is_an_expansion_fails_closed(
    ff_repo: Path, command: str
) -> None:
    """A command or subcommand word that is a parameter expansion cannot be classified
    from the text, and git performs the forced update it carries; undeterminable fails
    closed (G-FF spec)."""
    assert _denied(command, ff_repo), command


def test_a_literal_fast_forward_beside_an_unrelated_assignment_is_allowed(ff_repo: Path) -> None:
    """The other direction: an assignment that is not the command word changes nothing."""
    assert not _denied("note=done; git push origin HEAD:agent/x/P1-F", ff_repo)


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(f". ./vars.sh; $X {FF_FORCE} origin HEAD:diverged", id="sourced-command-word"),
        pytest.param(
            f"read X <<< 'git push'; $X {FF_FORCE} origin HEAD:diverged", id="read-command-word"
        ),
        pytest.param(
            f"X=`echo git push`; $X {FF_FORCE} origin HEAD:diverged", id="backtick-assignment"
        ),
        pytest.param(
            f"git ${{SUB:-push}} {FF_FORCE} origin HEAD:diverged", id="default-subcommand"
        ),
    ],
)
def test_an_unreadable_command_word_carrying_a_forcing_flag_fails_closed(
    ff_repo: Path, command: str
) -> None:
    """An expansion the line does not assign literally (sourced, read, substituted, or a
    `${v:-default}` form) is undeterminable; followed by a forcing flag it is denied."""
    (ff_repo / "vars.sh").write_text('X="git push"\n', encoding="utf-8")
    assert _denied(command, ff_repo), command


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(f"echo 'git push {FF_FORCE} origin HEAD:diverged' | sh", id="pipe-to-sh"),
        pytest.param(f"echo 'git push {FF_FORCE} origin HEAD:diverged' | bash", id="pipe-to-bash"),
        pytest.param(
            f"sh -s <<'EOF'\ngit push {FF_FORCE} origin HEAD:diverged\nEOF", id="heredoc-to-sh"
        ),
        pytest.param(
            f"shopt -s expand_aliases; alias g='git push {FF_FORCE}'; g origin HEAD:diverged",
            id="shell-alias",
        ),
    ],
)
def test_shell_code_handed_to_a_shell_is_classified(ff_repo: Path, command: str) -> None:
    """Text on a shell's standard input, or an alias body, is executed: it is not the
    inert quoted data or heredoc the spec exempts."""
    assert _denied(command, ff_repo), command


def test_an_unrelated_unresolved_command_word_stays_allowed(ff_repo: Path) -> None:
    """The other direction (the builder's narrowness): `$EDITOR notes.md` is no push."""
    assert not _denied("$EDITOR notes.md", ff_repo)


@pytest.mark.parametrize(
    "command",
    [
        pytest.param("for n in 1 2; do python x.py --pr $n; done", id="literal-command-word"),
        pytest.param('for n in 1 2; do "$PY" x.py --pr $n; done', id="unset-command-word"),
        pytest.param(
            'PY=/a/py; for n in 1 2; do "$PY" /a/s.py --repo o/r --pr $n; done',
            id="assigned-command-word",
        ),
        pytest.param(
            "for n in 2206 2207\ndo\n  python x.py --pr ${n}\ndone", id="multi-line-braced"
        ),
        pytest.param(
            "for b in agent/x/P1-F; do git push origin HEAD:$b; done", id="loop-fast-forward"
        ),
    ],
)
def test_a_loop_variable_over_literal_words_is_read_as_those_words(
    ff_repo: Path, command: str
) -> None:
    """`for NAME in <literal words>` gives NAME each listed literal, so `--pr $n` is an
    argument the line shows and no command word is unreadable because of it."""
    assert not _denied(command, ff_repo), command


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(
            f"for cmd in 'git push {FF_FORCE} origin HEAD:diverged'; do $cmd; done",
            id="loop-value-is-the-forced-push",
        ),
        pytest.param(
            f"for cmd in ls 'git push {FF_FORCE} origin HEAD:diverged'; do $cmd; done",
            id="forced-push-behind-a-harmless-value",
        ),
        pytest.param(
            f"for g in true git; do $g push {FF_FORCE} origin HEAD:diverged; done",
            id="loop-command-word-before-a-push",
        ),
        pytest.param(
            f"for p in status push; do git $p {FF_FORCE} origin HEAD:diverged; done",
            id="loop-subcommand",
        ),
        pytest.param(
            f"for b in main diverged; do git push {FF_FORCE} origin HEAD:$b; done",
            id="loop-argument-of-a-forced-push",
        ),
        pytest.param(
            f"for cmd in $(cat cmds); do $cmd {FF_FORCE} origin HEAD:diverged; done",
            id="substituted-list",
        ),
        pytest.param(
            f"for cmd in ./*.sh; do $cmd push {FF_FORCE} origin HEAD:diverged; done",
            id="globbed-list",
        ),
        pytest.param("for cmd in $LIST; do $cmd; done", id="expanded-list-bare-command"),
        pytest.param("for cmd; do $cmd; done", id="positional-parameters"),
        pytest.param(
            f"for n in 1 2; do $cmd push {FF_FORCE} origin HEAD:diverged; done",
            id="real-unread-command-word-in-a-loop",
        ),
        pytest.param(
            f"for g in ls; do :; done; g=`echo git`; $g push {FF_FORCE} origin HEAD:diverged",
            id="reassigned-after-the-loop",
        ),
        pytest.param(
            f"g=ls; g=$(echo git); $g push {FF_FORCE} origin HEAD:diverged",
            id="literal-reassigned-by-a-substitution",
        ),
        # F-2219-3: an assignment inside the loop body drops the loop binding.
        pytest.param(
            f"for g in ls; do g=$(echo git); $g push {FF_FORCE} origin HEAD:diverged; done",
            id="reassigned-by-do-in-the-body",
        ),
        pytest.param(
            f"for g in ls\ndo\n  g=$(echo git)\n  $g push {FF_FORCE} origin HEAD:diverged\ndone",
            id="reassigned-on-a-newline-led-body-line",
        ),
        pytest.param(
            f"for g in ls; do if true; then g=$(echo git); fi; $g push {FF_FORCE} origin "
            "HEAD:diverged; done",
            id="reassigned-by-then",
        ),
        pytest.param(
            f"for g in ls; do read g; $g push {FF_FORCE} origin HEAD:diverged; done",
            id="reassigned-by-read",
        ),
        pytest.param(
            f"for g in ls; do g+=x; $g push {FF_FORCE} origin HEAD:diverged; done",
            id="appended-in-the-body",
        ),
        # F-2219-6: a construct the gate does not model drops the loop binding.
        pytest.param(
            f"for g in ls; do for g in git; do $g push {FF_FORCE} origin HEAD:diverged; done; done",
            id="nested-loop-rebinds",
        ),
        pytest.param(
            f"for g in ls; do for g in $(echo git); do $g push {FF_FORCE} origin "
            "HEAD:diverged; done; done",
            id="nested-loop-rebinds-subst",
        ),
        pytest.param(
            f"for g in ls; do . ./setg.sh; $g push {FF_FORCE} origin HEAD:diverged; done",
            id="source-sets-var",
        ),
        pytest.param(
            f"for g in ls; do source ./setg.sh; $g push {FF_FORCE} origin HEAD:diverged; done",
            id="source-builtin-sets-var",
        ),
        pytest.param(
            f"for g in ls; do select g in git; do $g push {FF_FORCE} origin HEAD:diverged; "
            "done; done",
            id="select-rebinds",
        ),
        pytest.param(
            f"for g in ls; do eval 'g''=git'; $g push {FF_FORCE} origin HEAD:diverged; done",
            id="eval-quoted",
        ),
        pytest.param(
            f"setg() {{ g=git; }}; for g in ls; do setg; $g push {FF_FORCE} origin "
            "HEAD:diverged; done",
            id="function-call-rebinds",
        ),
    ],
)
def test_a_loop_never_hides_a_push_or_an_unread_command_word(ff_repo: Path, command: str) -> None:
    """A loop value that is a push is classified as that push, once per value; a list the
    line does not show literally leaves the variable unread, and a real `$cmd` head stays
    refused."""
    assert _denied(command, ff_repo), command
