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


# -- the worker ceiling holds whatever the spelling (CTO ANSWER: finding on #1502) ----------

CEILING_REFUSED = [
    pytest.param("bash -lc 'make build'", id="shell-combined-flag"),
    pytest.param("sh -ec 'make build'", id="sh-combined-flag"),
    pytest.param("python3 -Ic print", id="python-combined-flag"),
    pytest.param("node --eval x", id="node-long-eval"),
    pytest.param("node -p x", id="node-print"),
    pytest.param("perl -E x", id="perl-upper-e"),
    pytest.param("env -i bash -c x", id="env-flag-then-inline-shell"),
    pytest.param("nice git push", id="wrapper-nice-git-write"),
    pytest.param("timeout 5 git push", id="wrapper-timeout-git-write"),
    pytest.param("xargs git push", id="wrapper-xargs-git-write"),
    pytest.param("exec git push", id="wrapper-exec-git-write"),
    pytest.param("command gh api", id="wrapper-command-gh"),
    pytest.param("git -c core.fsmonitor=./hook status", id="git-config-fsmonitor"),
    pytest.param("git -c core.pager=./hook log", id="git-config-pager"),
    pytest.param("git -ccore.pager=./hook log", id="git-config-glued"),
]


@pytest.mark.parametrize("entry", CEILING_REFUSED)
def test_the_worker_ceiling_refuses_every_spelling(entry: str) -> None:
    """No gh, no inline code, no git write: a combined or long flag, a wrapper command, or
    a git config override must not carry what the plain spelling is refused for."""
    assert contracts.allowed_command_error(entry) is not None, entry
    with pytest.raises(ValueError):
        renderer.declared_command_grants(entry)


CEILING_ADMITTED = [
    pytest.param("python3 -m pytest -q tests", id="python-module"),
    pytest.param("python3 -B tools/build_rehearsal_venv.py", id="python-flag-without-code"),
    pytest.param("git log --oneline", id="git-read"),
    pytest.param("make build && make test", id="composite"),
]


@pytest.mark.parametrize("entry", CEILING_ADMITTED)
def test_the_ceiling_still_admits_what_it_should(entry: str) -> None:
    assert contracts.allowed_command_error(entry) is None, entry
    assert renderer.declared_command_grants(entry)


# -- the ceiling is not a list of known launchers (#1502 re-audit at a93329e) --------------

CEILING_REFUSED_MORE = [
    pytest.param("watch git push", id="watch-git-write"),
    pytest.param("flock lockfile git push", id="flock-git-write"),
    pytest.param("ionice git push", id="ionice-git-write"),
    pytest.param("taskset 1 git push", id="taskset-git-write"),
    pytest.param("chrt 1 git push", id="chrt-git-write"),
    pytest.param("unbuffer git push", id="unbuffer-git-write"),
    pytest.param("parallel git push ::: origin", id="parallel-git-write"),
    pytest.param("script -c 'make build'", id="script-inline-shell"),
    pytest.param("git grep -Ohook foo", id="git-grep-open-files-in-pager-short"),
    pytest.param("git grep --open-files-in-pager=hook foo", id="git-grep-open-files-in-pager"),
]


@pytest.mark.parametrize("entry", CEILING_REFUSED_MORE)
def test_any_launcher_or_git_program_option_is_held_to_the_ceiling(entry: str) -> None:
    """A command that runs another command (or a program git starts for it) is judged by
    what it runs: a launcher not on a known list must not carry a git write, and a
    read-only git subcommand must not be handed a program to execute."""
    assert contracts.allowed_command_error(entry) is not None, entry
    with pytest.raises(ValueError):
        renderer.declared_command_grants(entry)
