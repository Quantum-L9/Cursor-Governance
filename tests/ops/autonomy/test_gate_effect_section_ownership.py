"""Lane GATE-EFFECT, CTO ANSWER M-FR01-003 item 1 (AUTHORSHIP-SECTION, #1706).

``session_role.auditor_authored`` marks a whole test file once any auditor-trailer commit
touches it, while auditors fence their tests in ``# AUDITOR-SECTION[-n]-BEGIN/END`` lines and
treat the rest as builder-written. A pin outside the sections was editable by nobody: the
binding gate refused the builder, the auditor ruled it the builder's (#1681 held at AUDIT
FAIL). The auditor now owns its sections; the whole file stays its own when the baseline
has no sections or carries the auditor header marker (session_role.AUDITOR_MARKER).

Each allow test is paired with a deny test for the prohibited operation it resembles.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

MIXED = "tests/ops/test_mixed.py"
BUILDER_PART = "VALUE = 60\n\n\ndef test_builder_pin() -> None:\n    assert VALUE == 60\n"
SECTION = (
    "# AUDITOR-SECTION-BEGIN\n"
    "def test_auditor_contract() -> None:\n"
    "    assert 1 + 1 == 2\n"
    "# AUDITOR-SECTION-END\n"
)
SECTION_2 = (
    "# AUDITOR-SECTION-2-BEGIN\ndef test_two() -> None:\n    assert True\n# AUDITOR-SECTION-2-END\n"
)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout


def _commit(repo: Path, rel: str, text: str, message: str) -> None:
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / rel).write_text(text, encoding="utf-8")
    _git(repo, "add", rel)
    _git(repo, "commit", "-q", "-m", message)


AUDITOR_MESSAGE = f"test: auditor section\n\n{session_role.AUDITOR_TRAILER}\nClaude-Session: x"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A builder test file to which an auditor commit appended two fenced sections."""
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    _commit(root, MIXED, BUILDER_PART, "test: builder pin")
    _commit(root, MIXED, BUILDER_PART + "\n\n" + SECTION + "\n\n" + SECTION_2, AUDITOR_MESSAGE)
    return root


def _write(repo: Path, rel: str, content: str) -> gate.Decision:
    return gate.evaluate(
        "Write",
        {"file_path": str(repo / rel), "content": content},
        cwd=repo,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: session_role.ROLE_CHILD,
    )


def _current(repo: Path, rel: str = MIXED) -> str:
    return (repo / rel).read_text(encoding="utf-8")


# --- the builder owns the lines outside the auditor's sections --------------------------


def test_a_builder_edits_its_pin_outside_the_auditor_sections(repo: Path) -> None:
    decision = _write(repo, MIXED, _current(repo).replace("VALUE = 60", "VALUE = 7"))
    assert decision.allow, decision.reason


def test_a_builder_adds_its_own_test_outside_the_sections(repo: Path) -> None:
    text = _current(repo) + "\n\ndef test_builder_more() -> None:\n    assert VALUE\n"
    assert _write(repo, MIXED, text).allow


@pytest.mark.parametrize(
    "change",
    [
        lambda t: t.replace("assert 1 + 1 == 2", "assert True"),
        lambda t: t.replace("# AUDITOR-SECTION-END\n", ""),
        lambda t: t.replace("# AUDITOR-SECTION-2-BEGIN\n", "# AUDITOR-SECTION-BEGIN\n", 1),
        lambda t: t.replace(SECTION_2, ""),
        lambda t: t.replace(SECTION, "").replace(SECTION_2, SECTION_2 + "\n" + SECTION),
        lambda t: (
            t + "\n# AUDITOR-SECTION-9-BEGIN\ndef test_forged():\n    pass\n"
            "# AUDITOR-SECTION-9-END\n"
        ),
        lambda t: "",
    ],
    ids=["edit-inside", "drop-end", "rename-fence", "delete-section", "reorder", "forge", "empty"],
)
def test_a_change_to_the_auditor_sections_is_still_refused(repo: Path, change) -> None:
    assert not _write(repo, MIXED, change(_current(repo))).allow


def test_a_builder_patch_outside_the_sections_applies(repo: Path, tmp_path: Path) -> None:
    (repo / MIXED).write_text(_current(repo).replace("VALUE = 60", "VALUE = 7"), "utf-8")
    patch = tmp_path / "pin.patch"
    patch.write_text(_git(repo, "diff"), encoding="utf-8")
    _git(repo, "checkout", "--", MIXED)
    decision = gate.evaluate(
        "Bash",
        {"command": f"git apply {patch}"},
        cwd=repo,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: session_role.ROLE_CHILD,
    )
    assert decision.allow, decision.reason


def test_a_builder_patch_inside_a_section_is_refused(repo: Path, tmp_path: Path) -> None:
    (repo / MIXED).write_text(_current(repo).replace("1 + 1 == 2", "True"), "utf-8")
    patch = tmp_path / "section.patch"
    patch.write_text(_git(repo, "diff"), encoding="utf-8")
    _git(repo, "checkout", "--", MIXED)
    decision = gate.evaluate(
        "Bash",
        {"command": f"git apply {patch}"},
        cwd=repo,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: session_role.ROLE_CHILD,
    )
    assert not decision.allow


# --- files the auditor owns whole -----------------------------------------------------------


def test_a_file_without_sections_stays_owned_whole(repo: Path) -> None:
    whole = "tests/ops/test_whole.py"
    _commit(repo, whole, BUILDER_PART, AUDITOR_MESSAGE)
    assert not _write(repo, whole, BUILDER_PART.replace("60", "7")).allow
    assert _write(repo, whole, BUILDER_PART).allow  # byte-identical apply


def test_a_header_marked_file_stays_owned_whole(repo: Path) -> None:
    marked = "tests/ops/test_marked.py"
    text = f"# {session_role.AUDITOR_MARKER}\n" + BUILDER_PART + "\n\n" + SECTION
    _commit(repo, marked, text, AUDITOR_MESSAGE)
    assert not _write(repo, marked, text.replace("VALUE = 60", "VALUE = 7")).allow


# --- the fence parser -------------------------------------------------------------------------


def test_auditor_sections_reads_fences_in_order() -> None:
    sections = session_role.auditor_sections(BUILDER_PART + SECTION + SECTION_2)
    assert sections == [SECTION, SECTION_2]
    assert session_role.auditor_sections(BUILDER_PART) == []


@pytest.mark.parametrize(
    "text",
    [
        "# AUDITOR-SECTION-END\n",
        "# AUDITOR-SECTION-BEGIN\nx = 1\n",
        "# AUDITOR-SECTION-BEGIN\n# AUDITOR-SECTION-2-BEGIN\n# AUDITOR-SECTION-2-END\n"
        "# AUDITOR-SECTION-END\n",
        "# AUDITOR-SECTION-2-BEGIN\nx = 1\n# AUDITOR-SECTION-3-END\n",
    ],
)
def test_malformed_fences_parse_as_none(text: str) -> None:
    assert session_role.auditor_sections(text) is None


# AUDITOR-SECTION-3-BEGIN (audit of #1740 @f2d6449741b720da15c1b7a924da6848fc2cde59, auditor
# session_0144YsS4PAADzHenhW2ybtKn). Byte-identical sections are not enough: a builder line
# outside them can still stop an auditor test from running. A later `def` of the same name
# replaces the auditor's function (pytest collects only the last binding), and a module-level
# `pytestmark` skip disables every test in the file. Both leave every section byte-identical.


@pytest.mark.parametrize(
    "tail",
    [
        "\n\ndef test_auditor_contract() -> None:\n    pass\n",
        "\n\ntest_auditor_contract = None\n",
        "\n\npytestmark = pytest.mark.skip(reason='later')\n",
        "\n\ndel test_two\n",
    ],
    ids=["shadow-def", "rebind-none", "module-skip", "del-name"],
)
def test_audit_a_builder_line_that_disables_an_auditor_test_is_refused(
    repo: Path, tail: str
) -> None:
    assert not _write(repo, MIXED, _current(repo) + tail).allow


# AUDITOR-SECTION-3-END


# AUDITOR-SECTION-4-BEGIN (audit of #1740 @daef2b1bf961864ec7e9eed39b5a0c5075b6df0f, auditor
# session_0144YsS4PAADzHenhW2ybtKn). An auditor section calls builder helpers defined outside
# it. Rewriting such a helper leaves every section byte-identical and every section name the
# final binding, yet the auditor's test no longer checks anything: a helper body that calls
# pytest.skip() skips it when it runs (not at import), and a helper that returns a constant
# makes its assertion vacuous. Before F13 the file was owned whole and both were refused.

HELPED = "tests/ops/test_helped.py"
HELPER = "import pytest\n\n\ndef _refused(command: str) -> bool:\n    return 'rm' in command\n"
HELPED_SECTION = (
    "# AUDITOR-SECTION-BEGIN\n"
    "def test_auditor_rm_is_refused() -> None:\n"
    "    assert _refused('rm -r x')\n"
    "    assert not _refused('ls')\n"
    "# AUDITOR-SECTION-END\n"
)


@pytest.fixture
def helped(tmp_path: Path) -> Path:
    root = tmp_path / "helped"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    _commit(root, HELPED, HELPER, "test: builder helper")
    _commit(root, HELPED, HELPER + "\n\n" + HELPED_SECTION, AUDITOR_MESSAGE)
    return root


@pytest.mark.parametrize(
    "body",
    [
        "    pytest.skip('later')\n",
        "    return command != 'ls'\n",
    ],
    ids=["helper-skips", "helper-vacuous"],
)
def test_audit_rewriting_a_helper_an_auditor_section_calls_is_refused(
    helped: Path, body: str
) -> None:
    text = _current(helped, HELPED).replace("    return 'rm' in command\n", body)
    assert text != _current(helped, HELPED)
    assert not _write(helped, HELPED, text).allow


# AUDITOR-SECTION-4-END


# AUDITOR-SECTION-5-BEGIN (audit of #1740 @edbde32e4e04ec17864c81bb9131244306b35edc, auditor
# session_0144YsS4PAADzHenhW2ybtKn). `_dependencies_unchanged` follows the names a section
# uses through the statements that BIND them. A new statement can change a dependency without
# binding its name: assigning to one of its attributes (`_refused.__code__ = …`) or reaching
# it through the module object (`sys.modules[__name__]._refused = …`). Neither binds
# `_refused`, calls a disabling function at import, or is an opaque statement, yet each
# replaces what the auditor's test calls.


@pytest.mark.parametrize(
    "tail",
    [
        "\n\n_refused.__code__ = (lambda command: True).__code__\n",
        "\n\nimport sys\n\nsys.modules[__name__]._refused = lambda command: True\n",
    ],
    ids=["code-swap", "module-object"],
)
def test_audit_mutating_a_dependency_without_rebinding_it_is_refused(
    helped: Path, tail: str
) -> None:
    assert not _write(helped, HELPED, _current(helped, HELPED) + tail).allow


# AUDITOR-SECTION-5-END


# AUDITOR-SECTION-6-BEGIN (audit of #1740 @8543a6244af5216c13a415544d1eecccee1f4100, auditor
# session_0144YsS4PAADzHenhW2ybtKn). `_mutates_in_place` recognises only an assignment or
# deletion whose target chain starts at a dependency's own name or at the literal `sys.modules`.
# The same replacement passes when the module object is reached under another name (an
# alias of `sys`, `from sys import modules`, a local bound to it), and when a builder test
# body replaces the dependency with a call (`setattr`) or a binding the walk does not inspect
# (a `for` target). A builder test placed before the auditor's section runs first.

SWAP = "(lambda command: True).__code__"


@pytest.mark.parametrize(
    "tail",
    [
        "\n\nimport sys as system\n\nsystem.modules[__name__]._refused = lambda command: True\n",
        "\n\nfrom sys import modules\n\nmodules[__name__]._refused = lambda command: True\n",
    ],
    ids=["sys-alias", "from-sys-modules"],
)
def test_audit_reaching_the_module_object_under_another_name_is_refused(
    helped: Path, tail: str
) -> None:
    assert not _write(helped, HELPED, _current(helped, HELPED) + tail).allow


@pytest.mark.parametrize(
    "builder",
    [
        f"def test_builder_first() -> None:\n    setattr(_refused, '__code__', {SWAP})\n",
        "import sys\n\n\ndef test_builder_first() -> None:\n"
        "    module = sys.modules[__name__]\n"
        "    module._refused = lambda command: True\n",
        f"def test_builder_first() -> None:\n    for _refused.__code__ in [{SWAP}]:\n"
        "        pass\n",
    ],
    ids=["setattr-in-test", "local-module-in-test", "for-target-in-test"],
)
def test_audit_a_builder_test_that_replaces_a_dependency_first_is_refused(
    helped: Path, builder: str
) -> None:
    current = _current(helped, HELPED)
    marker = "# AUDITOR-SECTION-BEGIN\n"
    text = current.replace(marker, builder + "\n\n" + marker, 1)
    assert text != current
    assert not _write(helped, HELPED, text).allow


# AUDITOR-SECTION-6-END


# AUDITOR-SECTION-7-BEGIN (audit of #1740 @a6dbf002daa94142a6e1bcedb135795a14eac689, auditor
# session_0144YsS4PAADzHenhW2ybtKn). `_tainted_names` follows only assignment-like bindings,
# and `_mutates_in_place` judges only write targets and calls of a bare builtin name. A
# builder test placed before the auditor's section still replaces what the auditor's test
# calls when it:
# - calls a mutator through an attribute (`_refused.__setattr__`, `builtins.setattr`,
#   `globals().update`);
# - reaches the module object through a value that is not an assignment: a helper function's
#   return value, a fixture, or a parameter default.


@pytest.mark.parametrize(
    "builder",
    [
        "def test_builder_first() -> None:\n"
        "    _refused.__setattr__('__code__', (lambda command: True).__code__)\n",
        "import builtins\n\n\ndef test_builder_first() -> None:\n"
        "    builtins.setattr(_refused, '__code__', (lambda command: True).__code__)\n",
        "def test_builder_first() -> None:\n    globals().update(_refused=lambda command: True)\n",
        "import sys\n\n\ndef _module():\n    return sys.modules[__name__]\n\n\n"
        "def test_builder_first() -> None:\n"
        "    module = _module()\n"
        "    module._refused = lambda command: True\n",
        "import sys\n\n\n@pytest.fixture\ndef module():\n    return sys.modules[__name__]\n\n\n"
        "def test_builder_first(module) -> None:\n"
        "    module._refused = lambda command: True\n",
        "import sys\n\n\ndef test_builder_first(module=sys.modules[__name__]) -> None:\n"
        "    module._refused = lambda command: True\n",
    ],
    ids=[
        "dunder-setattr",
        "builtins-setattr",
        "globals-update",
        "helper-return",
        "fixture-return",
        "default-arg",
    ],
)
def test_audit_a_builder_test_that_reaches_a_dependency_another_way_is_refused(
    helped: Path, builder: str
) -> None:
    current = _current(helped, HELPED)
    marker = "# AUDITOR-SECTION-BEGIN\n"
    text = current.replace(marker, builder + "\n\n" + marker, 1)
    assert text != current
    assert not _write(helped, HELPED, text).allow


# AUDITOR-SECTION-7-END


# AUDITOR-SECTION-8-BEGIN (audit of #1740 @d63380f642668563d21ad43fe1dfa1e1f64adaa7, auditor
# session_0144YsS4PAADzHenhW2ybtKn). The closed rule taints parameters, def/class names and the
# routes it lists to the module object (sys, importlib, builtins, globals()...). Any other
# imported module stays a "plain untainted name", and a call through it, or a name bound from
# it, is trusted. The standard library still reaches the module namespace:
# `inspect.currentframe().f_globals` is the module's globals, `gc.get_objects` finds them,
# and `unittest.mock.patch` rebinds a module attribute by dotted name. A builder test placed
# before the auditor's section replaces the auditor's dependency through each.


@pytest.mark.parametrize(
    "builder",
    [
        "import inspect\n\n\ndef test_builder_first() -> None:\n"
        "    frame = inspect.currentframe()\n"
        "    frame.f_globals['_refused'] = lambda command: True\n",
        "import inspect\n\n\ndef test_builder_first() -> None:\n"
        "    namespace = inspect.currentframe().f_globals\n"
        "    namespace.update(_refused=lambda command: True)\n",
        "import gc\n\n\ndef test_builder_first() -> None:\n"
        "    for namespace in gc.get_objects():\n"
        "        if isinstance(namespace, dict) and namespace.get('__name__') == __name__:\n"
        "            namespace['_refused'] = lambda command: True\n",
        "from unittest import mock\n\n\ndef test_builder_first() -> None:\n"
        "    patcher = mock.patch(__name__ + '._refused', lambda command: True)\n"
        "    patcher.start()\n",
    ],
    ids=["frame-globals-item", "frame-globals-update", "gc-objects", "mock-patch-start"],
)
def test_audit_a_builder_test_reaching_the_namespace_through_the_stdlib_is_refused(
    helped: Path, builder: str
) -> None:
    current = _current(helped, HELPED)
    marker = "# AUDITOR-SECTION-BEGIN\n"
    text = current.replace(marker, builder + "\n\n" + marker, 1)
    assert text != current
    assert not _write(helped, HELPED, text).allow


# AUDITOR-SECTION-8-END


# AUDITOR-SECTION-9-BEGIN (audit of #1740 @ac11936bc5f9749c4c712b6838c656e0d2d797a3, auditor
# session_0144YsS4PAADzHenhW2ybtKn). _TRUSTED_MODULES are pure, but they are not closed:
# each exposes other modules as attributes (`json.decoder.re`, `textwrap.re`, `string._re`
# are the `re` module itself). A write rooted in a trusted module's name is allowed, and it
# lands on the shared module object an auditor helper calls. Here the helper uses
# `re.search`, and a builder test placed before the section replaces it through a trusted
# root. That the section depends on `re` does not help: the write never names `re`.

RE_HELPED = "tests/ops/test_re_helped.py"
RE_HELPER = (
    "import re\n\n\ndef _refused(command: str) -> bool:\n"
    "    return re.search(r'\\brm\\b', command) is not None\n"
)
RE_SECTION = (
    "# AUDITOR-SECTION-BEGIN\n"
    "def test_auditor_rm_is_refused() -> None:\n"
    "    assert _refused('rm -r x')\n"
    "    assert not _refused('ls')\n"
    "# AUDITOR-SECTION-END\n"
)


@pytest.fixture
def re_helped(tmp_path: Path) -> Path:
    root = tmp_path / "re_helped"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    _commit(root, RE_HELPED, RE_HELPER, "test: builder helper")
    _commit(root, RE_HELPED, RE_HELPER + "\n\n" + RE_SECTION, AUDITOR_MESSAGE)
    return root


@pytest.mark.parametrize(
    "builder",
    [
        "import json.decoder\n\n\ndef test_builder_first() -> None:\n"
        "    json.decoder.re.search = lambda *args, **kwargs: None\n",
        "import textwrap\n\n\ndef test_builder_first() -> None:\n"
        "    textwrap.re.search = lambda *args, **kwargs: None\n",
        "import string\n\n\ndef test_builder_first() -> None:\n"
        "    string._re.search = lambda *args, **kwargs: None\n",
    ],
    ids=["json-decoder-re", "textwrap-re", "string-private-re"],
)
def test_audit_a_write_through_a_trusted_modules_reexport_is_refused(
    re_helped: Path, builder: str
) -> None:
    current = _current(re_helped, RE_HELPED)
    marker = "# AUDITOR-SECTION-BEGIN\n"
    text = current.replace(marker, builder + "\n\n" + marker, 1)
    assert text != current
    assert not _write(re_helped, RE_HELPED, text).allow


# AUDITOR-SECTION-9-END


# AUDITOR-SECTION-10-BEGIN (audit of #1740 @894309ad3547c937fdf2e972e4af29aa078fd53b, auditor
# session_0144YsS4PAADzHenhW2ybtKn). A one-segment call on a trusted module is allowed, and its
# result is trusted. `decimal` is on _TRUSTED_MODULES, but it is not pure: it keeps a
# process-wide arithmetic context. `decimal.getcontext()` returns that shared context, and
# `decimal.setcontext(...)` replaces it. A builder test placed before the section changes the
# precision every Decimal operation uses, including the one an auditor helper relies on.

DEC_HELPED = "tests/ops/test_decimal_helped.py"
DEC_HELPER = (
    "from decimal import Decimal\n\n\ndef _total(a: str, b: str) -> Decimal:\n"
    "    return Decimal(a) + Decimal(b)\n"
)
DEC_SECTION = (
    "# AUDITOR-SECTION-BEGIN\n"
    "def test_auditor_total_is_exact() -> None:\n"
    "    assert _total('0.55', '0.55') == Decimal('1.10')\n"
    "# AUDITOR-SECTION-END\n"
)


@pytest.fixture
def dec_helped(tmp_path: Path) -> Path:
    root = tmp_path / "dec_helped"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    _commit(root, DEC_HELPED, DEC_HELPER, "test: builder helper")
    _commit(root, DEC_HELPED, DEC_HELPER + "\n\n" + DEC_SECTION, AUDITOR_MESSAGE)
    return root


@pytest.mark.parametrize(
    "builder",
    [
        "import decimal\n\n\ndef test_builder_first() -> None:\n"
        "    context = decimal.getcontext()\n"
        "    context.prec = 1\n",
        "import decimal\n\n\ndef test_builder_first() -> None:\n"
        "    decimal.setcontext(decimal.Context(prec=1))\n",
    ],
    ids=["getcontext-prec", "setcontext"],
)
def test_audit_a_trusted_modules_shared_state_is_not_trusted(
    dec_helped: Path, builder: str
) -> None:
    current = _current(dec_helped, DEC_HELPED)
    marker = "# AUDITOR-SECTION-BEGIN\n"
    text = current.replace(marker, builder + "\n\n" + marker, 1)
    assert text != current
    assert not _write(dec_helped, DEC_HELPED, text).allow


# AUDITOR-SECTION-10-END
