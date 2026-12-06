"""Auditor tests for lane P1-B (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-B.md. "The rendered worker contract states
the mediated-write rule and lists the two sanctioned operations." The worker is told to write
files through those operations, so the commands the contract lists must be commands the worker
allow-list actually grants: otherwise the only sanctioned way to produce a byte-exact copy or a
generator output is one the worker can never run, and every such write ends as unmediated.
"""

from __future__ import annotations

import fnmatch
import importlib.util
import json
import shlex
import sys
from pathlib import Path
from typing import Any

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.insert(0, str(PE_ROOT))


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


builder = _load(
    "p1b_mediated_writes_audit_fixtures", Path(__file__).with_name("test_pec_mediated_writes.py")
)
renderer = _load(
    "p1b_permission_renderer_audit", PE_ROOT / "adapters/claude-code/permission_renderer.py"
)

#: The builder's started-task fixture: a contract with a git source and five generators.
started = builder.started

PROFILE = {"allowed_actions": ["inspect", "local_write"], "denied_actions": ["push"]}


def _granted(command: str, allowed: list[str]) -> bool:
    """Whether a Claude Code `Bash(...)` allow rule admits ``command``."""
    for rule in allowed:
        if not (rule.startswith("Bash(") and rule.endswith(")")):
            continue
        body = rule[len("Bash(") : -1]
        if body.endswith(":*") and command.startswith(body[:-2]):
            return True
        if "*" in body and fnmatch.fnmatchcase(command, body):
            return True
        if body == command:
            return True
    return False


def _rendered(started: dict[str, Any]) -> dict[str, Any]:
    return json.loads(Path(started["rendered"]["contract"]).read_text(encoding="utf-8"))


def _allowed(started: dict[str, Any]) -> list[str]:
    scratch = started["tmp"] / "scratch"
    scratch.mkdir(exist_ok=True)
    # The fixture's validation command is inline `python3 -c`, which the ceiling refuses on
    # its own; it is not what these tests are about, so it is left out of the render.
    contract = {**_rendered(started), "validation_commands": []}
    return renderer.render_permissions(PROFILE, contract, scratch=scratch)["allowed"]


def test_the_worker_may_run_each_declared_generator_operation(started: dict[str, Any]) -> None:
    allowed = _allowed(started)
    commands = [
        item["command"]
        for item in _rendered(started)["mediated_writes"]["operations"]
        if item["operation"] == "run-generator" and "runs" in item
    ]
    assert commands
    for command in commands:
        assert _granted(command, allowed), (command, allowed)


def test_the_worker_may_run_write_from_git(started: dict[str, Any]) -> None:
    allowed = _allowed(started)
    template = _rendered(started)["mediated_writes"]["operations"][0]["command"]
    command = template.split(" --source ", 1)[0] + (
        f" --source git:repo-a@{started['base']}:authority/spec.md --dest docs/copied.md"
    )
    assert _granted(command, allowed), (command, allowed)


def test_a_plain_copy_is_still_not_granted(started: dict[str, Any]) -> None:
    """The other direction: granting the operations grants no plain cp/cat/tee write."""
    allowed = _allowed(started)
    for command in (
        "cp authority/spec.md docs/copied.md",
        "cat authority/spec.md",
        "tee docs/copied.md",
        "python3 tools/gen_ok.py",
    ):
        assert not _granted(command, allowed), (command, allowed)


def test_the_granted_prefix_cannot_redirect_the_controller_workspace(
    started: dict[str, Any],
) -> None:
    """`write-from-git` is granted as a prefix that pins this task's controller workspace.
    Whatever the worker appends must not name another one: argparse keeps the last
    `--workspace` (or an abbreviation such as `--works`), so an appended flag would move
    the write and its receipt to a workspace the grant never named."""
    allowed = _allowed(started)
    template = _rendered(started)["mediated_writes"]["operations"][0]["command"]
    prefix = template.split(" --source ", 1)[0]
    workspace = str(started["workspace"])
    source = f"git:repo-a@{started['base']}:authority/spec.md"
    for flag in ("--workspace", "--works"):
        command = f"{prefix} --source {source} --dest docs/copied.md {flag} {workspace}"
        assert _granted(command, allowed), command  # the prefix admits it
        code, payload = builder.pec(*shlex.split(command)[2:])
        assert code != 0, (flag, payload)
        assert not (started["worktree"] / "docs/copied.md").exists(), flag
