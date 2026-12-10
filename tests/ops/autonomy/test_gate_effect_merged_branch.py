"""Lane GATE-EFFECT, CTO ANSWER M-FR01-003 item 6: deleting a merged branch (#1700, #1661).

``git_guardrails`` refused every authenticated REST DELETE, so the head branch of a merged PR
could be removed only by the operator. Deleting a branch whose live tip is already reachable
from ``origin/main`` loses no commit, and the ref can be recreated at that tip; that DELETE is
now a GUARD. Every other DELETE keeps the deny: a squash-merged branch (tip not an ancestor),
a protected branch, another repository, a second path, or an unreadable remote.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

from git_guardrails import (  # noqa: E402
    GuardContext,
    LiveProbe,
    Outcome,
    StaticProbe,
    evaluate_command,
)

DELETE = "gh api -X DELETE repos/o/r/git/refs/heads/{branch}"


def _outcome(command: str, merged: bool | None) -> Outcome:
    context = GuardContext(env={}, probe=StaticProbe(merged_remote_branch=merged))
    return evaluate_command(command, context).outcome


def test_deleting_a_merged_branch_is_guarded_not_denied() -> None:
    assert _outcome(DELETE.format(branch="agent/x/lane"), True) is Outcome.GUARD_THEN_ALLOW
    command = "gh api --method DELETE /repos/o/r/git/refs/heads/claude/core-hook-tests"
    assert _outcome(command, True) is Outcome.GUARD_THEN_ALLOW


@pytest.mark.parametrize(
    ("command", "merged"),
    [
        (DELETE.format(branch="agent/x/lane"), False),
        (DELETE.format(branch="agent/x/lane"), None),
        (DELETE.format(branch="main"), True),
        (DELETE.format(branch="release/1.0"), True),
        (DELETE.format(branch="campaign/c1"), True),
        ("gh api -X DELETE repos/o/r/git/refs/tags/v1", True),
        ("gh api -X DELETE repos/o/r/git/refs/heads/a repos/o/r/git/refs/heads/b", True),
        ("gh api -X DELETE repos/o/r/git/refs/heads/../../tags/v1", True),
        ("gh api -X DELETE repos/o/r", True),
    ],
)
def test_every_other_delete_is_still_denied(command: str, merged: bool | None) -> None:
    assert _outcome(command, merged) is Outcome.DENY_REQUIRES_HUMAN, command


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    """A clone whose configured origin is github.com/o/r, served by a local bare repository."""
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    work = tmp_path / "ws"
    subprocess.run(["git", "clone", "-q", str(bare), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.invalid")
    _git(work, "config", "user.name", "t")
    _git(work, "remote", "set-url", "origin", "https://github.com/o/r")
    _git(work, "config", f"url.{bare}.insteadOf", "https://github.com/o/r")
    (work / "a.txt").write_text("a\n", encoding="utf-8")
    _git(work, "add", "a.txt")
    _git(work, "commit", "-q", "-m", "base")
    _git(work, "push", "-q", "origin", "main")
    for name in ("merged", "open"):
        _git(work, "checkout", "-q", "-b", name, "main")
        (work / f"{name}.txt").write_text(name, encoding="utf-8")
        _git(work, "add", f"{name}.txt")
        _git(work, "commit", "-q", "-m", name)
        _git(work, "push", "-q", "origin", name)
    _git(work, "checkout", "-q", "main")
    _git(work, "merge", "-q", "--no-edit", "merged")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "fetch", "-q", "origin")
    return work


def test_the_live_probe_reads_merge_state_from_origin(clone: Path) -> None:
    probe = LiveProbe(clone)
    assert probe.remote_branch_merged("o/r", "merged") is True
    assert probe.remote_branch_merged("O/R", "merged") is True
    assert probe.remote_branch_merged("o/r", "open") is False


@pytest.mark.parametrize(("slug", "branch"), [("o/other", "merged"), ("o/r", "missing")])
def test_the_live_probe_refuses_what_it_cannot_prove(clone: Path, slug: str, branch: str) -> None:
    from git_guardrails import ProbeError

    with pytest.raises(ProbeError):
        LiveProbe(clone).remote_branch_merged(slug, branch)


# --- binding gate: a `$NAME` command word is judged as the command it runs (CTO witness) ---

import coding_agent_binding_gate as gate  # noqa: E402


@pytest.fixture
def lane(tmp_path: Path) -> Path:
    root = tmp_path / "lane"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root


def _cto(command: str, cwd: Path) -> gate.Decision:
    return gate.evaluate(
        "Bash",
        {"command": command},
        cwd=cwd,
        env={},
        session_id="s",
        is_child=lambda _sid: False,
        role_of=lambda _sid: "cto",
    )


@pytest.mark.parametrize(
    "command",
    [
        'D="python3 ops/autonomy/cto_campaign.py decide"; $D ask --question "which checks write"',
        'D="$HOME/.venv/bin/python $HOME/ops/autonomy/cto_campaign.py"; '
        '$D decide ask --question "the gate checks write"',
    ],
)
def test_a_cto_variable_command_is_judged_as_what_it_runs(lane: Path, command: str) -> None:
    decision = _cto(command, lane)
    assert decision.allow, decision.reason


@pytest.mark.parametrize(
    "command",
    [
        'D="tee"; echo x | $D ops/y.py',
        'D="sed -i s/1/2/"; $D ops/x.py',
        'D="cp /tmp/a"; $D ops/x.py',
        'D="python3 ops/autonomy/cto_campaign.py decide"; $D ask > ops/y.py',
    ],
)
def test_a_cto_variable_command_that_writes_code_is_still_refused(lane: Path, command: str) -> None:
    assert not _cto(command, lane).allow, command


@pytest.mark.parametrize(
    "command",
    [
        # the assignment comes after the use: at run time $D is the shell's earlier value
        '$D ops/x.py; D="echo"',
        '$D -i s/1/2/ ops/x.py && D="echo"',
        # a subshell assignment does not reach the outer shell
        '(D="python3 ops/autonomy/cto_campaign.py decide"); $D ops/x.py',
        # a conditional assignment may not run
        'false && D="echo"; $D ops/x.py',
    ],
    ids=["after-use", "after-use-chained", "subshell", "conditional"],
)
def test_a_variable_the_command_may_not_have_set_is_not_spliced(lane: Path, command: str) -> None:
    assert not _cto(command, lane).allow, command


# --- #1740 audit F13 (section ownership): what a builder line may and may not do -----------
# These pair with the auditor's AUDITOR-SECTION-3 in test_gate_effect_section_ownership.py,
# whose fixtures they reuse; they live here because that file's latest commit is the
# auditor's, and a builder does not append to it.

sys.path.insert(0, str(REPO_ROOT / "tests" / "ops" / "autonomy"))

from test_gate_effect_section_ownership import (  # noqa: E402
    AUDITOR_MESSAGE,
    BUILDER_PART,
    MIXED,
    SECTION,
    SECTION_2,
    _commit,
    _current,
    _write,
)
from test_gate_effect_section_ownership import _git as _section_git  # noqa: E402


@pytest.fixture
def section_repo(tmp_path: Path) -> Path:
    """The section-ownership fixture: a builder file an auditor commit gave two sections."""
    root = tmp_path / "lane"
    root.mkdir()
    _section_git(root, "init", "-q", "-b", "main")
    _section_git(root, "config", "user.email", "agent@example.invalid")
    _section_git(root, "config", "user.name", "agent")
    _commit(root, MIXED, BUILDER_PART, "test: builder pin")
    _commit(root, MIXED, BUILDER_PART + "\n\n" + SECTION + "\n\n" + SECTION_2, AUDITOR_MESSAGE)
    return root


@pytest.mark.parametrize(
    "tail",
    [
        "\n\n@pytest.fixture(autouse=True)\ndef _quiet() -> None:\n    pytest.skip('x')\n",
        "\n\npytest.skip('later', allow_module_level=True)\n",
        "\n\n_ = pytest.skip('later', allow_module_level=True)\n",
        "\n\nglobals()['test_auditor_contract'] = None\n",
        "\n\nif True:\n    test_auditor_contract = None\n",
        "\n\ndef pytest_generate_tests(metafunc) -> None:\n    pass\n",
        "\n\nfrom os import path as test_two\n",
    ],
    ids=["autouse", "module-skip-call", "skip-in-assign", "globals", "if-block", "hook", "import"],
)
def test_f13_a_builder_line_that_can_silence_auditor_tests_is_refused(
    section_repo: Path, tail: str
) -> None:
    assert not _write(section_repo, MIXED, _current(section_repo) + tail).allow


def test_f13_wrapping_a_section_in_a_string_is_refused(section_repo: Path) -> None:
    text = (
        _current(section_repo)
        .replace("# AUDITOR-SECTION-BEGIN", 'HIDDEN = """\n# AUDITOR-SECTION-BEGIN', 1)
        .replace("# AUDITOR-SECTION-END\n", '# AUDITOR-SECTION-END\n"""\n', 1)
    )
    assert not _write(section_repo, MIXED, text).allow


@pytest.mark.parametrize(
    "tail",
    [
        "\n\ndef test_builder_more() -> None:\n    assert VALUE\n",
        "\n\n@pytest.mark.skip(reason='builder test only')\ndef test_builder_later() -> None:\n"
        "    pass\n",
        "\n\n@pytest.mark.parametrize('n', [1, 2])\ndef test_builder_n(n: int) -> None:\n"
        "    assert n\n",
        "\n\nLIMIT = int('60')\n",
        '\n\n"""A builder docstring-style note."""\n',
    ],
    ids=["new-test", "own-skip-marker", "parametrize", "assign-call", "string"],
)
def test_f13_a_builder_line_that_leaves_auditor_tests_live_is_allowed(
    section_repo: Path, tail: str
) -> None:
    assert _write(section_repo, MIXED, _current(section_repo) + tail).allow


# --- #1740 audit F2: helpers and fixtures an auditor section depends on are the auditor's ---

_DEPS = "tests/ops/test_deps.py"
_DEPS_BUILDER = (
    "import pytest\n\n\n"
    "def _inner(command: str) -> bool:\n    return 'rm' in command\n\n\n"
    "def _refused(command: str) -> bool:\n    return _inner(command)\n\n\n"
    "@pytest.fixture\ndef sample() -> str:\n    return 'rm -r x'\n\n\n"
    "def _unrelated() -> int:\n    return 1\n"
)
_DEPS_SECTION = (
    "# AUDITOR-SECTION-BEGIN\n"
    "def test_auditor_sample_is_refused(sample: str) -> None:\n"
    "    assert _refused(sample)\n"
    "# AUDITOR-SECTION-END\n"
)


@pytest.fixture
def deps_repo(tmp_path: Path) -> Path:
    root = tmp_path / "deps"
    root.mkdir()
    _section_git(root, "init", "-q", "-b", "main")
    _section_git(root, "config", "user.email", "agent@example.invalid")
    _section_git(root, "config", "user.name", "agent")
    _commit(root, _DEPS, _DEPS_BUILDER, "test: builder helpers")
    _commit(root, _DEPS, _DEPS_BUILDER + "\n\n" + _DEPS_SECTION, AUDITOR_MESSAGE)
    return root


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("    return 'rm -r x'\n", "    return 'ls'\n"),
        ("    return 'rm' in command\n", "    return True\n"),
    ],
    ids=["fixture-by-parameter", "transitive-helper"],
)
def test_f2_rewriting_what_an_auditor_section_depends_on_is_refused(
    deps_repo: Path, old: str, new: str
) -> None:
    text = _current(deps_repo, _DEPS).replace(old, new, 1)
    assert text != _current(deps_repo, _DEPS)
    assert not _write(deps_repo, _DEPS, text).allow


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("    return 1\n", "    return 2\n"),
        (
            "def _unrelated() -> int:",
            "def _helper_two() -> int:\n    return 3\n\n\ndef _unrelated() -> int:",
        ),
    ],
    ids=["unrelated-helper", "new-helper"],
)
def test_f2_editing_what_no_auditor_section_uses_is_allowed(
    deps_repo: Path, old: str, new: str
) -> None:
    text = _current(deps_repo, _DEPS).replace(old, new, 1)
    assert text != _current(deps_repo, _DEPS)
    assert _write(deps_repo, _DEPS, text).allow


# --- #1740 audit F3: a dependency replaced in place, not rebound ----------------------------


@pytest.mark.parametrize(
    "tail",
    [
        "\n\n_refused.__code__ = (lambda command: True).__code__\n",
        "\n\nimport sys\nsys.modules[__name__]._refused = lambda command: True\n",
        "\n\n_inner.__defaults__ = ()\n",
        "\n\ndef test_builder_first() -> None:\n"
        "    _refused.__code__ = (lambda command: True).__code__\n",
    ],
    ids=["code-object", "module-object", "transitive-helper-attr", "inside-a-builder-test"],
)
def test_f3_replacing_a_dependency_in_place_is_refused(deps_repo: Path, tail: str) -> None:
    assert not _write(deps_repo, _DEPS, _current(deps_repo, _DEPS) + tail).allow


@pytest.mark.parametrize(
    "tail",
    [
        "\n\nCONFIG = {}\nCONFIG['level'] = 2\n",
    ],
    ids=["own-dict"],
)
def test_f3_mutating_what_no_auditor_section_uses_is_allowed(deps_repo: Path, tail: str) -> None:
    assert _write(deps_repo, _DEPS, _current(deps_repo, _DEPS) + tail).allow


# --- #1740 audit F3 (section 6): mutations judged by where they land, failing closed --------


@pytest.mark.parametrize(
    "tail",
    [
        "\n\ndef test_builder_first() -> None:\n    f = _refused\n"
        "    f.__code__ = (lambda command: True).__code__\n",
        "\n\ndef test_builder_first() -> None:\n    exec('_refused.__defaults__ = ()')\n",
        "\n\nimport sys\n\n\ndef test_builder_first() -> None:\n"
        "    getattr(sys, 'modules')[__name__]._refused = None\n",
        "\n\ndef test_builder_first() -> None:\n    globals()['_refused'].__code__ = None\n",
    ],
    ids=["local-alias-of-dependency", "exec", "getattr-root", "globals-root"],
)
def test_f3_a_mutation_that_may_reach_a_dependency_is_refused(deps_repo: Path, tail: str) -> None:
    assert not _write(deps_repo, _DEPS, _current(deps_repo, _DEPS) + tail).allow


@pytest.mark.parametrize(
    "tail",
    [
        "\n\ndef test_builder_dict() -> None:\n    data = {}\n    data['k'] = 1\n    assert data\n",
        "\n\nimport json\n\n\ndef test_builder_json() -> None:\n"
        "    data = json.loads('{}')\n    data['k'] = 1\n    assert data\n",
    ],
    ids=["own-dict-in-test", "trusted-module-value"],
)
def test_f3_a_mutation_of_the_builders_own_values_is_allowed(deps_repo: Path, tail: str) -> None:
    assert _write(deps_repo, _DEPS, _current(deps_repo, _DEPS) + tail).allow


# Closed rule (#1740 audit F3, section 7): a root whose provenance the parser cannot prove is
# refused even when it happens to be harmless. A def-bound name and a fixture parameter are
# such roots; a builder wanting them writes its test in a file of its own.
@pytest.mark.parametrize(
    "tail",
    [
        "\n\n_unrelated.__doc__ = 'builder note'\n",
        "\n\ndef test_builder_patch(monkeypatch: pytest.MonkeyPatch) -> None:\n"
        "    monkeypatch.setattr('os.sep', '/')\n",
    ],
    ids=["def-bound-root", "fixture-parameter-call"],
)
def test_f3_closed_an_unproven_root_is_refused_even_when_harmless(
    deps_repo: Path, tail: str
) -> None:
    assert not _write(deps_repo, _DEPS, _current(deps_repo, _DEPS) + tail).allow


# Inverted default (#1740 audit F3, section 8): an import off the trusted list, an exception
# binding and an introspection attribute are untrusted even when the use is harmless.
@pytest.mark.parametrize(
    "tail",
    [
        "\n\nimport types\n\n\ndef test_builder_obj() -> None:\n"
        "    obj = types.SimpleNamespace()\n    setattr(obj, 'x', 1)\n",
        "\n\ndef test_builder_exc() -> None:\n    try:\n        raise ValueError\n"
        "    except ValueError as exc:\n        exc.args = ()\n",
        "\n\ndef test_builder_tb() -> None:\n    try:\n        raise ValueError\n"
        "    except ValueError as exc:\n        assert exc.__traceback__\n",
    ],
    ids=["untrusted-module-value", "exception-binding-root", "introspection-attribute"],
)
def test_f3_inverted_an_unproven_value_is_refused_even_when_harmless(
    deps_repo: Path, tail: str
) -> None:
    assert not _write(deps_repo, _DEPS, _current(deps_repo, _DEPS) + tail).allow


# Closure (#1740 audit F3, section 9): a module name is never a mutation root, and a module is
# reached only through a one-segment call; anything else may be a shared module object.
@pytest.mark.parametrize(
    "tail",
    [
        "\n\nimport re\n\n\ndef test_builder_first() -> None:\n"
        "    re.search = lambda *a, **k: None\n",
        "\n\nimport textwrap\n\n\ndef test_builder_first() -> None:\n"
        "    mod = textwrap.re\n    mod.search = lambda *a, **k: None\n",
        "\n\nimport json\n\n\ndef test_builder_first() -> None:\n"
        "    assert json.decoder.re.search('x', 'x')\n",
    ],
    ids=["trusted-module-root", "re-export-bound-locally", "deep-chain-call"],
)
def test_f3_closure_a_module_reached_beyond_one_call_is_refused(deps_repo: Path, tail: str) -> None:
    assert not _write(deps_repo, _DEPS, _current(deps_repo, _DEPS) + tail).allow


# Section 10: a module with process-wide state is not trusted; a pure trusted one still is.
@pytest.mark.parametrize(
    ("tail", "allowed"),
    [
        (
            "\n\nimport decimal\n\n\ndef test_builder_dec() -> None:\n"
            "    ctx = decimal.localcontext()\n    ctx.prec = 2\n",
            False,
        ),
        (
            "\n\nimport fractions\n\n\ndef test_builder_frac() -> None:\n"
            "    values = [fractions.Fraction(1, 3)]\n    values[0] = 1\n",
            True,
        ),
    ],
    ids=["decimal-localcontext", "fractions-pure"],
)
def test_f3_shared_state_module_is_untrusted_pure_one_is_not(
    deps_repo: Path, tail: str, allowed: bool
) -> None:
    assert _write(deps_repo, _DEPS, _current(deps_repo, _DEPS) + tail).allow is allowed
