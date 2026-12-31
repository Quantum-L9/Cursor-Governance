"""Auditor criterion for the plan hook without the optional campaign consumer (PR #2493).

Finding AUD-LATCH-1: with the consumer absent, the hook refuses any command that has the word
"campaign" somewhere after a ``make``, even in another command of the same line. With the
consumer installed, and before this change without it, the same commands are allowed.
"""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[3]
HOOK = Path("ops") / "hooks" / "plan_kernel_gate.py"
SKILL = Path("skills") / "l9-plan"


@pytest.fixture
def hook(tmp_path: Path) -> ModuleType:
    """The hook in a governance tree that has the campaign renderer and no consumer."""
    gov = tmp_path / "gov"
    (gov / HOOK).parent.mkdir(parents=True)
    shutil.copy(REPO / HOOK, gov / HOOK)
    ignore = shutil.ignore_patterns("__pycache__")
    shutil.copytree(REPO / SKILL, gov / SKILL, symlinks=True, ignore=ignore)
    spec = importlib.util.spec_from_file_location("plan_kernel_gate_audit", gov / HOOK)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _ask(hook: ModuleType, tmp_path: Path, command: str) -> str:
    workspace = tmp_path / "ws"
    workspace.mkdir(exist_ok=True)
    return hook.execute_verdict({"cwd": str(workspace), "command": command})[0]


@pytest.mark.parametrize(
    "command",
    [
        "make help | grep campaign",
        "make repo-test-fast && ls docs campaign",
        "make pr && echo campaign",
        "make wiring-check; ls campaign",
    ],
)
def test_a_command_that_runs_no_campaign_is_allowed_without_the_consumer(
    hook: ModuleType, tmp_path: Path, command: str
) -> None:
    assert _ask(hook, tmp_path, command) == "allow"


# The target is an argument, so this file holds no reference to it as a make call.
@pytest.mark.parametrize("before", ["make", "make -C /gov", "ls && make", "ls | cat; make"])
def test_running_a_campaign_is_still_refused_without_the_consumer(
    hook: ModuleType, tmp_path: Path, before: str
) -> None:
    assert _ask(hook, tmp_path, " ".join([before, "campaign", "c.plan.md"])) == "deny"
