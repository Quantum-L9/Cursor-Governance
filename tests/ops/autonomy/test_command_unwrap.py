"""G35 (F-GATE-WRAPPER): ``command_parse.unwrap_command`` peels command wrappers, fail closed.

Builder tests for the helper. The auditor's failing tests are added to the same PR separately.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

from command_parse import (  # noqa: E402
    UNWRAP_MAX_DEPTH,
    unwrap_command,
    wrapper_subcommands,
)


def _runs(command: str, expected: str) -> None:
    result = unwrap_command(command)
    assert expected in result.commands, (command, result.commands)
    assert result.unparseable == (), (command, result.unparseable)


@pytest.mark.parametrize(
    "command",
    [
        "(make test)",
        "(time make test)",
        "time make test",
        "time -p make test",
        "{ make test; }",
        "nohup make test &",
        "command make test",
        "exec make test",
        "exec -a name make test",
        "nice make test",
        "nice -n 5 make test",
        "nice -n5 make test",
        "nice -5 make test",
        "sudo make test",
        "sudo -u bob -E make test",
        "doas -u bob make test",
        "timeout 30 make test",
        "timeout -s KILL 30 make test",
        "timeout --signal=KILL -k 5 30 make test",
        "stdbuf -oL make test",
        "ionice -c3 make test",
        "setsid -w make test",
        "chronic make test",
        "unbuffer make test",
        "caffeinate -i make test",
        "flock /tmp/lock make test",
        "xargs -n1 make test",
        "if make test; then :; fi",
        "while make test; do :; done",
        "for i in 1; do make test; done",
        "! make test",
        "time env nice nohup command make test",
        "(cd /x && time make test)",
    ],
)
def test_each_launcher_and_group_is_peeled(command: str) -> None:
    _runs(command, "make test")


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("env FOO=1 make test", "FOO=1 make test"),
        ("env -i make test", "make test"),
        ("env -u HOME -i FOO=1 make test", "FOO=1 make test"),
        ("env --unset=HOME make test", "make test"),
        ("FOO=1 time make test", "FOO=1 make test"),
        ("env OPEN_PR=0 make pr", "OPEN_PR=0 make pr"),
    ],
)
def test_assignments_stay_attached_to_the_peeled_command(command: str, expected: str) -> None:
    _runs(command, expected)


@pytest.mark.parametrize(
    "command",
    [
        'bash -c "make test"',
        "sh -c 'make test'",
        "zsh -c 'make test'",
        "dash -c 'make test'",
        "bash -lc 'make test'",
        "bash -e -o pipefail -c 'make test'",
        "/bin/bash -c 'make test'",
        "eval make test",
        'env -S "make test"',
        "flock /tmp/lock -c 'make test'",
        "watch -n 5 make test",
        "bash -c \"sh -c 'make test'\"",
        "bash -c 'cd /x && make test'",
        "echo $(make test)",
        'echo "$(make test)"',
        "x=`make test`",
        "diff <(make test) other",
        "nice -n 5 bash -c 'time env A=1 make test'",
    ],
)
def test_carried_strings_and_substitutions_are_split_again(command: str) -> None:
    assert any(
        text.endswith("make test") and "-c" not in text for text in unwrap_command(command).commands
    ), unwrap_command(command).commands
    assert unwrap_command(command).unparseable == ()


@pytest.mark.parametrize(
    "command",
    [
        "bash -c",
        "sh -lc",
        "bash -c 'make test",
        'bash -c "make test',
        "env -S",
        "env -u",
        "env --no-such-option make test",
        "nice --bogus make test",
        "time --bogus make test",
        "timeout -s",
        "flock /tmp/lock -c",
        "(bash -c 'make test)",
    ],
)
def test_an_unparseable_wrapper_is_reported_never_clean(command: str) -> None:
    assert unwrap_command(command).unparseable, unwrap_command(command).commands


def test_nesting_past_the_bound_is_unparseable() -> None:
    within = "eval " * UNWRAP_MAX_DEPTH + "make test"
    assert unwrap_command(within).unparseable == ()
    assert "make test" in unwrap_command(within).commands
    beyond = "eval " * (UNWRAP_MAX_DEPTH + 1) + "make test"
    assert unwrap_command(beyond).unparseable
    assert unwrap_command("x=" + "$(" * (UNWRAP_MAX_DEPTH + 2) + "make test").unparseable


@pytest.mark.parametrize(
    "command",
    [
        "make test",
        "git status --porcelain",
        "echo 'time make test'",
        "echo '$(make test)'",
        "command -v make",
        "ionice -p 123",
        "bash script.sh",
        "echo 'unterminated",
    ],
)
def test_plain_and_non_executing_forms_add_nothing(command: str) -> None:
    result = unwrap_command(command)
    assert result.unparseable == (), result.unparseable
    assert "make test" not in result.commands[1:], result.commands


def test_heredoc_bodies_stay_data() -> None:
    command = "cat <<'EOF'\ntime make test\nEOF"
    assert "make test" not in unwrap_command(command).commands


@pytest.mark.parametrize(
    ("segment", "expected"),
    [
        ("bash -c 'git push'", ["git push"]),
        ("bash -lc 'git push'", []),
        ("sudo git push", []),
        ("sudo bash -c 'git push'", ["git push"]),
        ("xargs -n1 git push", ["-n1 git push"]),
        ("time git push", []),
        ("env A=1 git push", []),
        ("bash -c \"sh -c 'git push'\"", ["sh -c 'git push'", "git push"]),
    ],
)
def test_wrapper_subcommands_legacy_view_is_unchanged(segment: str, expected: list[str]) -> None:
    """Other modules grant exemptions from this view; G35 must not widen it."""
    assert wrapper_subcommands(segment) == expected


# --- #1367 review 4768911322: launchers list every option; unknown is unparseable ---------


@pytest.mark.parametrize(
    "command",
    [
        "sudo --chroot / make test",
        "sudo -R / make test",
        "sudo -En make test",
        "sudo --preserve-env=PATH make test",
        "xargs -0r make test",
        "xargs -i make test",
        "stdbuf -oL make test",
        "watch -d make test",
    ],
)
def test_value_options_and_option_groups_are_consumed(command: str) -> None:
    _runs(command, "make test")


@pytest.mark.parametrize(
    "command",
    ["sudo -h host make test", "chronic -x make test", "watch --bogus make test", "xargs -Z make"],
)
def test_an_option_a_launcher_does_not_take_is_unparseable(command: str) -> None:
    assert unwrap_command(command).unparseable


# --- audit c123e3ae classes A-D, by mechanism ---------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "bash <<< 'make test'",
        "bash <<<'make test'",
        "sh -s <<< 'make test'",
        "bash <<'EOF'\nmake test\nEOF",
        "taskset -c 0 make test",
        "su -c 'make test'",
        "script -qc 'make test' /dev/null",
        "find . -exec make test ';'",
        "uv run make test",
        "uvx make test",
        "coproc make test",
        "'make' test",
        "\\make test",
    ],
)
def test_each_audit_mechanism_reaches_the_command(command: str) -> None:
    _runs(command, "make test")


@pytest.mark.parametrize(
    "command", ["echo 'make test' | bash", "curl -s x | sh", "bash", "bash -s"]
)
def test_a_shell_reading_an_unseen_stdin_is_unparseable(command: str) -> None:
    assert unwrap_command(command).unparseable


@pytest.mark.parametrize(
    "command",
    [
        "pip install pytest",
        "uv pip install pytest",
        "which pytest",
        "grep -rn pytest .",
        "find . -name make",
        "python3 -m pip install pytest",
        "cat <<'EOF'\nmake test\nEOF",
    ],
)
def test_data_heads_are_not_scanned(command: str) -> None:
    result = unwrap_command(command)
    assert result.unparseable == ()
    assert not any(text.split()[:1] in (["pytest"], ["make"]) for text in result.commands[1:])
