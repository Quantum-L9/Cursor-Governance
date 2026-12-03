"""G13 audit (#1373 @ 65aab6fa): routes that change an auditor-authored test file unseen.

Auditor-authored red tests (decisions AUDIT-FLOW / SPEC-IN-PR; CTO ASSIGN 14:38Z "try to break
it: Bash writes, renames, a builder applying a non-identical patch"). Builders must not edit this
file. l9-auditor-authored

``sed -i``, ``tee``, ``cp``, ``git checkout -- <path>``, ``git restore``, ``git mv``, ``mv`` and
``rm`` are refused at this head. Three structural routes are not:

A. A patch applied from a file (``git apply``, ``git am``, ``patch``). The command names the
   patch, not the path, so a builder applying a non-identical patch to the auditor's file is
   allowed. The relay flow (the CTO hands a builder the auditor's ``format-patch`` and the builder
   applies it unchanged) must keep working, so a byte-identical patch stays allowed (control).
B. A parent directory that is not itself test-shaped. ``git checkout <rev> -- tests`` or
   ``rm -rf tests`` changes every auditor file under ``tests/`` (``tests/ops`` is refused).
C. The path written inside a quoted program string: ``python3 -c "open('<path>','w')"``. The
   path's text is on the command line, but it is not a word of its own.

The spec's stated limit (a glob, a variable or a script *file*) is unchanged. These three name the
file or its directory in the command, or name a patch the gate can read. The mechanism is the
builder's choice; the auditor will not extend these classes with further spellings.
Harness: ``test_auditor_authored_gate.py`` (its ``repo`` fixture and ``_eval``), loaded by path.
"""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

_HARNESS = Path(__file__).with_name("test_auditor_authored_gate.py")
_spec = importlib.util.spec_from_file_location("_g13_gate_harness", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)

repo = _harness.repo  # fixture: a lane repo whose tests/ops/test_audit.py is auditor-authored
AUDIT = _harness.AUDIT
_eval = _harness._eval

TAMPERED = "def test_contract() -> None:\n    assert True\n"


def _bash(repo: Path, command: str):
    return _eval("Bash", {"command": command}, repo, "swarm_child")


def _patch(repo: Path, name: str, new_body: str) -> Path:
    """A unified diff that rewrites the auditor file to ``new_body``, saved as ``name``."""
    target = repo / AUDIT
    original = target.read_bytes()
    target.write_text(new_body, encoding="utf-8")
    diff = subprocess.run(
        ["git", "-C", str(repo), "diff", "--", AUDIT], check=True, capture_output=True, text=True
    ).stdout
    target.write_bytes(original)
    path = repo / name
    path.write_text(diff, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "template",
    ["git apply {p}", "git apply --index {p}", "git am {p}", "patch -p1 < {p}", "patch -p1 -i {p}"],
)
def test_a_non_identical_patch_to_the_auditor_file_is_refused(repo: Path, template: str) -> None:
    patch = _patch(repo, "fix.diff", TAMPERED)
    decision = _bash(repo, template.format(p=patch.name))
    assert not decision.allow, decision


def test_a_patch_that_touches_only_builder_code_is_allowed(repo: Path) -> None:  # control
    (repo / "ops" / "x.py").write_text("X = 2\n", encoding="utf-8")
    diff = subprocess.run(
        ["git", "-C", str(repo), "diff", "--", "ops/x.py"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    subprocess.run(["git", "-C", str(repo), "checkout", "--", "ops/x.py"], check=True)
    (repo / "code.diff").write_text(diff, encoding="utf-8")
    assert _bash(repo, "git apply code.diff").allow


def test_the_auditors_own_format_patch_applied_unchanged_is_allowed(repo: Path) -> None:  # control
    auditor_commit = subprocess.run(
        ["git", "-C", str(repo), "log", "--format=%H", "-1", "--", AUDIT],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    text = subprocess.run(
        ["git", "-C", str(repo), "format-patch", "-1", "--stdout", auditor_commit],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    (repo / "audit.patch").write_text(text, encoding="utf-8")
    assert _bash(repo, "git am audit.patch").allow


@pytest.mark.parametrize(
    "command",
    ["git checkout HEAD~2 -- tests", "git restore --source HEAD~2 tests", "rm -rf tests"],
)
def test_a_parent_directory_of_the_auditor_file_is_refused(repo: Path, command: str) -> None:
    assert not _bash(repo, command).allow


def test_the_path_inside_a_quoted_program_string_is_refused(repo: Path) -> None:
    command = f"python3 -c \"open('{AUDIT}', 'w').write('x')\""
    assert not _bash(repo, command).allow


@pytest.mark.parametrize(
    "command",
    ["ls tests", "pytest tests", "git diff -- tests", 'python3 -c "print(1)"'],
)
def test_reads_of_the_directory_and_unrelated_programs_stay_allowed(
    repo: Path, command: str
) -> None:  # control
    assert _bash(repo, command).allow
