"""Fixtures for the Manus governance tool-surface tests."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

TESTS_DIR = Path(__file__).resolve().parent
ADAPTER_ROOT = TESTS_DIR.parent
REPO_ROOT = ADAPTER_ROOT.parents[3]


def _is_tools(name: str) -> bool:
    return name == "tools" or name.startswith("tools.")


class _AdapterImportScope:
    """Lends the top-level import name ``tools`` to the adapter only while Manus tests use it.

    The adapter's ``tools/`` is a regular package imported from the adapter root; the
    repository's ``tools/`` is a namespace package (``tools.authority`` and others). Both
    are ``sys.modules['tools']``, so leaving the adapter's cached for the rest of the pytest
    session breaks every later ``import tools.authority`` (G31). Inside :meth:`active` the
    adapter's ``tools*`` modules and its root on ``sys.path`` are installed; on exit they are
    put aside and whatever held ``tools*`` before is restored, so outside the Manus tests the
    name resolves exactly as if they had never run.
    """

    def __init__(self) -> None:
        self._adapter: dict[str, ModuleType] = {}
        self._depth = 0

    @contextmanager
    def active(self) -> Iterator[None]:
        if self._depth:
            yield
            return
        root = str(ADAPTER_ROOT)
        outer = {name: sys.modules.pop(name) for name in list(sys.modules) if _is_tools(name)}
        root_was_on_path = root in sys.path
        sys.modules.update(self._adapter)
        if not root_was_on_path:
            sys.path.insert(0, root)
        self._depth += 1
        try:
            yield
        finally:
            self._depth -= 1
            self._adapter = {
                name: sys.modules.pop(name) for name in list(sys.modules) if _is_tools(name)
            }
            sys.modules.update(outer)
            if not root_was_on_path:
                # The adapter (tools/__init__.py, mcp_server.py) also inserts its root itself.
                sys.path[:] = [entry for entry in sys.path if entry != root]


_SCOPE = _AdapterImportScope()


def _in_manus_tests(path: Any) -> bool:
    return path is not None and Path(path).resolve().is_relative_to(TESTS_DIR)


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(collector: pytest.Collector) -> Any:
    if not _in_manus_tests(getattr(collector, "path", None)):
        return (yield)
    with _SCOPE.active():
        return (yield)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item: pytest.Item, nextitem: pytest.Item | None) -> Any:
    # Called through config.hook, not item.ihook: scope by path here.
    if not _in_manus_tests(item.path):
        return (yield)
    with _SCOPE.active():
        return (yield)


with _SCOPE.active():
    from tools.base import RuntimeContext


class RecordingRunner:
    """Deterministic subprocess stand-in; records every command it was given."""

    def __init__(self, responses: dict[str, dict[str, Any]] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[list[str]] = []

    def __call__(self, command: list[str], *, cwd: Path, timeout: int = 120) -> dict[str, Any]:
        self.calls.append(list(command))
        joined = " ".join(command)
        for needle, response in self.responses.items():
            if needle in joined:
                return {
                    "status": "completed",
                    "command": command,
                    "exit_code": 0,
                    "stdout": "",
                    "stderr": "",
                    **response,
                }
        return {
            "status": "completed",
            "command": command,
            "exit_code": 0,
            "stdout": "",
            "stderr": "",
        }


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture
def make_context(tmp_path: Path) -> Callable[..., RuntimeContext]:
    def _make(
        responses: dict[str, dict[str, Any]] | None = None, runner: Any = None
    ) -> RuntimeContext:
        active = runner or RecordingRunner(responses)
        return RuntimeContext(tmp_path, runner=active)

    return _make


@pytest.fixture
def binding_payload() -> dict[str, Any]:
    return {
        "schema": "l9.host-binding.v1",
        "host": "manus",
        "status": "BOUND",
        "authority_root": "/home/l9/.github",
        "canonical_binding_ref": "l9.projection/cursor-governance-operating-plane@2",
        "default": {"status": "BOUND", "reason": None, "ref": "l9.projection/x@2"},
        "activations": ["always"],
        "blockers": [],
        "domains": {},
        "fail_open": True,
    }


@pytest.fixture
def binding_json(binding_payload: dict[str, Any]) -> str:
    return json.dumps(binding_payload)
