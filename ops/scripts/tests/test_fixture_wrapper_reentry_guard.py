"""Regression: a generated tool wrapper can never recurse into itself.

2026-11-30: test_bootstrap_diagnostic_contract.py wrapped each mutating tool as
``guard_mutation.py $(shutil.which name)``. In a hosted session the first rm on
PATH is a stand-in whose only program is "the next rm on PATH"; the fixture's
own bin is that child PATH, so the next rm was the wrapper again, without end
(over 2,000 processes). These cases drive that exact shape, contained by the
suite watchdog (conftest.py) with a small budget and a timeout.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
DIAGNOSTIC = HERE / "test_bootstrap_diagnostic_contract.py"
SMALL_BUDGET = 16


def _diagnostic() -> ModuleType:
    name = "_l9_bootstrap_diagnostic_contract"
    module = sys.modules.get(name)
    if module is None:
        spec = importlib.util.spec_from_file_location(name, DIAGNOSTIC)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return module


D = _diagnostic()


def _put(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)
    return path


class Chain:
    """bin/rm wrapper -> guard -> tool, with ``bin`` the child's only PATH."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.bin = root / "bin"
        self.trace = root / "trace"
        self.victim = root / "victim"
        self.victim.write_text("x")
        self.guard = _put(
            root / "guard.py",
            "import subprocess, sys\n"
            f"open({str(self.trace)!r}, 'a').write('guard\\n')\n"
            "tool, *args = sys.argv[1:]\n"
            "raise SystemExit(subprocess.run([tool, *args], check=False).returncode)\n",
        )
        # The host stand-in's shape: run "the next rm on PATH".
        self.stand_in = _put(root / "host-guard" / "rm", '#!/bin/sh\nexec rm "$@"\n')

    def wrap(self, tool: str, *, guarded: bool = True) -> None:
        if guarded:
            script = D.guarded_wrapper_script("rm", sys.executable, self.guard, tool)
        else:  # the pre-fix generator, verbatim in shape
            script = f'#!/bin/bash\nexec {sys.executable} -B -I {self.guard} {tool} "$@"\n'
        _put(self.bin / "rm", script)

    def run(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(self.bin / "rm"), str(self.victim)],
            env={"PATH": str(self.bin)},
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def guard_runs(self) -> int:
        return len(self.trace.read_text().splitlines()) if self.trace.exists() else 0


Watchdog = Callable[[int], Any]


def test_self_referential_wrapper_refuses_instead_of_recursing(
    tmp_path: Path, child_process_watchdog: Watchdog
) -> None:
    chain = Chain(tmp_path)
    chain.wrap(str(chain.stand_in))
    with child_process_watchdog(SMALL_BUDGET) as watchdog:
        proc = chain.run()
    assert watchdog.tripped is None, watchdog.tripped
    assert proc.returncode == D.WRAPPER_REENTRY_EXIT, proc.stderr
    assert "FORBIDDEN wrapper re-entry: rm" in proc.stderr
    assert chain.guard_runs() == 1
    assert chain.victim.exists()


def test_unguarded_wrapper_is_the_runaway_and_the_budget_contains_it(
    tmp_path: Path, child_process_watchdog: Watchdog
) -> None:
    """Without the marker the same chain recurses; the suite budget stops it."""
    chain = Chain(tmp_path)
    chain.wrap(str(chain.stand_in), guarded=False)
    with child_process_watchdog(SMALL_BUDGET) as watchdog:
        proc = chain.run()
    assert watchdog.tripped is not None, (proc.returncode, chain.guard_runs())
    assert "child-process budget exceeded" in watchdog.tripped
    assert proc.returncode != 0
    assert chain.guard_runs() > 1


def test_wrapper_around_a_system_tool_runs_it_exactly_once(
    tmp_path: Path, child_process_watchdog: Watchdog
) -> None:
    chain = Chain(tmp_path)
    chain.wrap(D.system_tool("rm", forbidden_roots=(tmp_path,)))
    with child_process_watchdog(SMALL_BUDGET) as watchdog:
        proc = chain.run()
    assert watchdog.tripped is None, watchdog.tripped
    assert proc.returncode == 0, proc.stderr
    assert chain.guard_runs() == 1
    assert not chain.victim.exists()


def test_system_tool_ignores_a_stand_in_first_on_the_ambient_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stand_in = _put(tmp_path / "host-guard" / "rm", '#!/bin/sh\nexec rm "$@"\n')
    monkeypatch.setenv("PATH", f"{stand_in.parent}{os.pathsep}{os.environ.get('PATH', '')}")
    assert shutil.which("rm") == str(stand_in)  # the trap the old code fell into
    tool = Path(D.system_tool("rm", forbidden_roots=(tmp_path,)))
    assert str(tool.parent) in D.SYSTEM_TOOL_DIRS
    assert not tool.resolve().is_relative_to(tmp_path)


def test_system_tool_refuses_a_forbidden_root() -> None:
    with pytest.raises(AssertionError, match="forbidden root"):
        D.system_tool("rm", forbidden_roots=(Path("/"),))


def test_diagnostic_fixture_never_resolves_a_tool_from_the_ambient_path() -> None:
    """Every shutil.which in the fixture must name an explicit search path."""
    tree = ast.parse(DIAGNOSTIC.read_text(), filename=str(DIAGNOSTIC))
    bare = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "which"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "shutil"
        and not any(kw.arg == "path" for kw in node.keywords)
    ]
    assert bare == [], f"bare shutil.which at {DIAGNOSTIC.name} lines {bare}"
