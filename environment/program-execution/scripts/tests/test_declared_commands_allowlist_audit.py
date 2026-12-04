"""Auditor tests for lane P1-F (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-F.md — "check-input refuses an
`allowed_commands` entry that is empty, contains a shell metacharacter not in the allowed
composite grammar, or names a path outside the repository", and the worker allow-list is
rendered from that declaration. A declaration check-input admits must be one the worker
allow-list then grants (a source must not pass the check and fail at the run), and a path
outside the repository is refused however the argument spells it.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
REPO = PE_ROOT.parents[1]
RUN_CAMPAIGN = PE_ROOT / "scripts/run_campaign.py"
FIXTURE = PE_ROOT / "campaigns/bounded-replanning-v1/CAMPAIGN_SOURCE.yaml"
CONTROLLER_SCRIPTS = PE_ROOT / "core/program-execution-controller-template/scripts"
for _path in (str(PE_ROOT), str(CONTROLLER_SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from pec import contracts  # noqa: E402


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


renderer = _load(
    "p1f_permission_renderer_audit", PE_ROOT / "adapters/claude-code/permission_renderer.py"
)


def _check_input(entries: list[str]) -> tuple[int, str]:
    source = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))
    for index, task in enumerate(source.get("tasks") or [], start=1):
        if not task.get("paths") and not task.get("outputs"):
            task["paths"] = [f"docs/program-execution/notes/task-{index:03d}.md"]
    source["tasks"][0]["allowed_commands"] = entries
    # Owner decision D1 = C (lane P1-E): an `accepted` decision without the owner's own
    # statement is refused at check-input; this fixture's decisions are pending.
    for decision in source.get("decisions") or []:
        decision["status"] = "pending"
    with tempfile.TemporaryDirectory() as raw:
        path = Path(raw) / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(RUN_CAMPAIGN), "--check-input", str(path)],
            capture_output=True,
            text=True,
            cwd=str(REPO),
            check=False,
            timeout=180,
        )
    return proc.returncode, proc.stdout + proc.stderr


# -- the front door admits the declarations the spec names ----------------------------------


def test_check_input_admits_exact_and_composite_declarations() -> None:
    code, output = _check_input(
        ["python3 tools/build_rehearsal_venv.py", "npm run build", "make build && make test"]
    )
    assert code == 0, output


# -- a path outside the repository, however it is spelled -----------------------------------

OUTSIDE = [
    pytest.param("make install DESTDIR=/etc", id="make-variable-absolute"),
    pytest.param("FOO=/etc/passwd make build", id="env-prefix-absolute"),
    pytest.param("make build PREFIX=../outside", id="make-variable-dotdot"),
]


@pytest.mark.parametrize("entry", OUTSIDE)
def test_path_outside_the_repository_is_refused_at_check_input(entry: str) -> None:
    code, output = _check_input([entry])
    assert code != 0, output


@pytest.mark.parametrize("entry", OUTSIDE)
def test_path_outside_the_repository_is_never_granted(entry: str) -> None:
    with pytest.raises(ValueError):
        renderer.declared_command_grants(entry)


# -- check-input and the renderer agree -----------------------------------------------------

RENDER_REFUSED = [
    pytest.param("git push", id="git-write"),
    pytest.param("bash -c 'make build'", id="inline-shell"),
]


@pytest.mark.parametrize("entry", RENDER_REFUSED)
def test_what_the_allow_list_refuses_is_refused_at_check_input(entry: str) -> None:
    """The renderer refuses these at run time; intake must refuse them first, so a source
    cannot pass check-input and then fail when its worker launches."""
    with pytest.raises(ValueError):
        renderer.declared_command_grants(entry)
    assert contracts.allowed_command_error(entry) is not None, entry
    code, output = _check_input([entry])
    assert code != 0, output


# -- a path glued to a short option is still a path ----------------------------------------

GLUED = [
    pytest.param("make -C/etc build", id="short-option-absolute"),
    pytest.param("make -f/etc/Makefile", id="short-option-absolute-file"),
    pytest.param("make -C.. build", id="short-option-dotdot"),
    pytest.param("make -C../outside build", id="short-option-dotdot-path"),
]


@pytest.mark.parametrize("entry", GLUED)
def test_path_glued_to_a_short_option_is_refused(entry: str) -> None:
    """`make -C/etc` is `make -C /etc`, which both gates already refuse: the spelling
    must not decide whether a path outside the repository is admitted and granted."""
    assert contracts.allowed_command_error(entry) is not None, entry
    with pytest.raises(ValueError):
        renderer.declared_command_grants(entry)
    code, output = _check_input([entry])
    assert code != 0, output
