"""One execution environment for worker-side and controller-side validation.

Both sides used to shell out through ``bash -lc``. A login shell re-runs the
user's profile, so PATH — and therefore ``python3`` — was whatever the profile
happened to export, not the interpreter the campaign was launched with. A
worker could pass a pytest command that the controller then failed, purely
because the two resolved different interpreters.

This module resolves the environment once and hands the same resolution to both
sides. Commands run under ``bash -c`` (no ``-l``), with the resolved
interpreter's directory prepended to PATH, so ``python3`` in a validation
command means the campaign's interpreter.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

#: The single source of the per-command validation budget. `run_campaign`
#: reads this value instead of keeping its own constant.
DEFAULT_VALIDATION_TIMEOUT_S = 300
#: A campaign-declared per-task validation budget. `run_campaign` sets it on
#: the `pec verify` subprocess after checking it against the registry ceiling,
#: so the controller side applies the same budget the campaign side does.
VALIDATION_TIMEOUT_ENV = "L9_PE_VALIDATION_TIMEOUT_S"
_ENV_OVERRIDE = "L9_PE_PYTHON"
_EVIDENCE_TAIL = 2000
_STREAM_TAIL = 8000
# Same four files as classify_workspace_kind / is_governance_identity_tree.
_GOVERNANCE_IDENTITY = (
    "CANONICAL_LAW.md",
    "skills/AUTONOMY_MANIFEST.yaml",
    "rules/RULES-MANIFEST.yaml",
    "ops/scripts/check_governance_wiring.sh",
)


class ExecEnvError(RuntimeError):
    """The task interpreter could not be resolved."""


#: The target's install declaration, exported by the PEC container from its
#: `targets.<repo>` entry (`installable`, `pythonpath`). Unset means
#: installable: the editable install below runs and its failure stays a named
#: ExecEnvError. Only an explicit `false` changes that, and only to the
#: declared alternative: the toolchain interpreter with the declared import
#: roots on PYTHONPATH. Validation still runs either way.
TARGET_INSTALLABLE_ENV = "L9_PE_TARGET_INSTALLABLE"
TARGET_PYTHONPATH_ENV = "L9_PE_TARGET_PYTHONPATH"


def target_installable() -> bool:
    """The declared install mode. A value that is neither true nor false is refused."""
    raw = os.environ.get(TARGET_INSTALLABLE_ENV, "").strip().lower()
    if raw in ("", "1", "true"):
        return True
    if raw in ("0", "false"):
        return False
    raise ExecEnvError(f"{TARGET_INSTALLABLE_ENV}={raw!r} is neither true nor false")


def target_pythonpath(cwd: Path) -> list[str]:
    """The declared import roots, resolved inside ``cwd``. Each must stay inside it."""
    raw = os.environ.get(TARGET_PYTHONPATH_ENV, "").strip()
    roots: list[str] = []
    base = cwd.resolve()
    for entry in (item.strip() for item in raw.split(":")):
        if not entry:
            continue
        resolved = (base / entry).resolve()
        if Path(entry).is_absolute() or not resolved.is_relative_to(base):
            raise ExecEnvError(
                f"{TARGET_PYTHONPATH_ENV} entry {entry!r} is not a root inside the worktree"
            )
        roots.append(str(resolved))
    return roots


def _venv_root(python: Path) -> Path | None:
    """Return the virtualenv root owning ``python``, or None outside a venv."""
    parent = python.parent
    if parent.name != "bin" and parent.name.lower() != "scripts":
        return None
    root = parent.parent
    return root if (root / "pyvenv.cfg").is_file() else None


def _keep_venv_shim(candidate: Path) -> Path:
    """Keep the venv entrypoint. ``Path.resolve()`` follows it to Homebrew.

    Invoking the Cellar interpreter drops ``pyvenv.cfg``, so ``import yaml``
    and other locked extras disappear even though the donor venv has them.
    """
    absolute = candidate.absolute()
    root = _venv_root(absolute)
    if root is not None:
        return root.resolve() / absolute.parent.name / absolute.name
    return absolute.resolve()


def is_l9_isolate_workspace(path: Path) -> bool:
    """Match ops/scripts/resolve_governance_paths.sh is_l9_isolate_workspace."""
    workspace = path.resolve()
    l9 = (Path.home() / ".l9").resolve()
    try:
        parts = workspace.relative_to(l9).parts
    except ValueError:
        return False
    return len(parts) >= 2 and parts[0] in {"gov-worktrees", "programs"}


def is_governance_identity_tree(path: Path) -> bool:
    """True when the worktree is this governance repo, whatever directory it sits in."""
    root = path.resolve()
    return all((root / rel).is_file() for rel in _GOVERNANCE_IDENTITY)


def _uv_package_disabled(project: Path) -> bool:
    """True when pyproject says this tree is not an installable uv package."""
    path = project / "pyproject.toml"
    if not path.is_file():
        return False
    try:
        import tomllib
    except ImportError:  # pragma: no cover - Python 3.11+
        return False
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return False
    tool = data.get("tool")
    uv = tool.get("uv") if isinstance(tool, dict) else None
    return isinstance(uv, dict) and uv.get("package") is False


def is_consumer_task_worktree(path: Path) -> bool:
    """True for $L9_ROOT/programs/<id>/worktrees/<task> consumer checkouts.

    Those trees are the target repository, not a governance isolate. Validation
    must use that project's interpreter, never the PE controller venv.
    """
    workspace = path.resolve()
    l9 = (Path.home() / ".l9").resolve()
    try:
        parts = workspace.relative_to(l9).parts
    except ValueError:
        return False
    return len(parts) >= 3 and parts[0] == "programs" and "worktrees" in parts


def _donor_toolchain_python() -> Path | None:
    roots: list[Path] = []
    override = os.environ.get("GOV_TOOLCHAIN_ROOT", "").strip()
    if override:
        roots.append(Path(override))
    roots.append(Path.home() / ".cursor-governance")
    seen: set[Path] = set()
    for root in roots:
        resolved = root.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        for exe in (".venv/bin/python3", ".venv/bin/python", ".venv/Scripts/python.exe"):
            candidate = resolved / exe
            if candidate.is_file():
                return _keep_venv_shim(candidate)
    return None


def _discover_python(cwd: Path | None) -> Path:
    """Resolve the interpreter validation commands must see as ``python3``."""
    override = os.environ.get(_ENV_OVERRIDE, "").strip()
    if override:
        base: Path | None = None
        candidate = Path(override)
        if candidate.is_file():
            base = _keep_venv_shim(candidate)
        else:
            located = shutil.which(override)
            if located:
                base = _keep_venv_shim(Path(located))
        if base is not None:
            # The override names the toolchain, not the target. A consumer task
            # worktree is the target repository: validation needs it installed,
            # never reached through an ad-hoc PYTHONPATH (#1399).
            if cwd is not None and _installable_consumer(cwd):
                return _target_python(cwd, base)
            return base
    # A governance checkout is this repo even when it lives under programs/.
    # Its pyproject is not an installable package, so uv must not provision it.
    if cwd is not None and is_governance_identity_tree(cwd):
        donor = _donor_toolchain_python()
        if donor is None:
            raise ExecEnvError("governance worktree has no donor toolchain; set L9_PE_PYTHON")
        return donor
    consumer = cwd is not None and is_consumer_task_worktree(cwd)
    # Governance isolates are not uv projects. Their local .venv, if any, is
    # pytest-less. Validation must use the donor toolchain that owns extras.
    # Consumer task worktrees are the target repo — never the PE controller venv.
    if cwd is not None and is_l9_isolate_workspace(cwd) and not consumer:
        donor = _donor_toolchain_python()
        if donor is not None:
            return donor
    if consumer and cwd is not None:
        project = _consumer_project_python(cwd)
        if project is not None:
            return project
    if not consumer:
        virtual_env = os.environ.get("VIRTUAL_ENV", "").strip()
        if virtual_env:
            for name in ("bin/python3", "bin/python", "Scripts/python.exe"):
                candidate = Path(virtual_env) / name
                if candidate.is_file():
                    return _keep_venv_shim(candidate)
    if cwd is not None:
        provisioned = _provisioned_python(cwd)
        if provisioned is not None:
            return provisioned
        for name in (".venv", "venv"):
            for exe in ("bin/python3", "bin/python", "Scripts/python.exe"):
                candidate = cwd / name / exe
                if candidate.is_file():
                    return _keep_venv_shim(candidate)
    return _keep_venv_shim(Path(sys.executable))


def _existing_venv_python(cwd: Path) -> Path | None:
    for name in (".venv", "venv"):
        for exe in ("bin/python3", "bin/python", "Scripts/python.exe"):
            candidate = cwd / name / exe
            if candidate.is_file():
                return _keep_venv_shim(candidate)
    return None


def exec_env_root(worktree: Path) -> Path | None:
    """Where a consumer task worktree's provisioned environment lives.

    `$L9_ROOT/programs/<id>/worktrees/<task>` gets
    `$L9_ROOT/programs/<id>/runtime/exec-env/<task>`: inside the controller
    workspace, outside the candidate tree. Provisioning used to run
    `uv venv` and `uv pip install -e .[dev]` INSIDE the candidate, so verifying
    an attempt wrote a `.venv` into the tree whose changed files it was about
    to judge. None for a path that is not a consumer task worktree.
    """
    workspace = worktree.resolve()
    l9 = (Path.home() / ".l9").resolve()
    try:
        parts = workspace.relative_to(l9).parts
    except ValueError:
        return None
    if len(parts) < 4 or parts[0] != "programs" or parts[2] != "worktrees":
        return None
    return l9 / "programs" / parts[1] / "runtime" / "exec-env" / parts[3]


def _provisioned_python(worktree: Path) -> Path | None:
    root = exec_env_root(worktree)
    return _existing_venv_python(root) if root is not None else None


def _consumer_project_python(cwd: Path) -> Path | None:
    """Prefer the target repo project environment over the PE controller venv.

    Consumer repos here install with ``pip install -e .[dev]`` (see EIE
    ``make setup``). ``uv sync`` fails when ``requires-python`` is wider than a
    git dependency allows. Provision ``uv venv --python 3.12`` then
    ``uv pip install -e <worktree>[dev]`` -- into the exec-env root beside the
    controller runtime, never into the candidate worktree.
    """
    if not (cwd / "pyproject.toml").is_file():
        return None
    if not target_installable():
        raise ExecEnvError(
            f"target declared {TARGET_INSTALLABLE_ENV}=false needs the toolchain "
            f"interpreter it verifies with; set {_ENV_OVERRIDE}"
        )
    if _uv_package_disabled(cwd):
        return _sync_unpacked_project(cwd)
    existing = _provisioned_python(cwd) or _existing_venv_python(cwd)
    uv = shutil.which("uv")
    root = exec_env_root(cwd)
    if uv is None or root is None:
        return existing
    venv = root / ".venv"
    if _provisioned_python(cwd) is None:
        venv.parent.mkdir(parents=True, exist_ok=True)
        created = subprocess.run(
            [uv, "venv", "--python", "3.12", str(venv)],
            cwd=str(root),
            text=True,
            capture_output=True,
            check=False,
            timeout=120,
        )
        if created.returncode != 0:
            return existing
    python = _provisioned_python(cwd)
    if python is None:
        return existing
    installed = subprocess.run(
        [uv, "pip", "install", "--python", str(python), "-e", f"{cwd}[dev]"],
        cwd=str(root),
        text=True,
        capture_output=True,
        check=False,
        timeout=600,
    )
    if installed.returncode != 0:
        detail = (installed.stderr or installed.stdout or "").strip().splitlines()
        reason = detail[-1] if detail else "non-zero exit"
        raise ExecEnvError(
            "editable install failed and was not adopted as the task interpreter: " + reason
        )
    return python


def _installable_consumer(cwd: Path) -> bool:
    """A consumer task worktree whose pyproject declares an installable project."""
    return (
        is_consumer_task_worktree(cwd)
        and not is_governance_identity_tree(cwd)
        and (cwd / "pyproject.toml").is_file()
        and not _uv_package_disabled(cwd)
        and target_installable()
    )


def _declared_uninstalled_consumer(cwd: Path) -> bool:
    """A consumer task worktree whose target is declared ``installable: false``."""
    return (
        is_consumer_task_worktree(cwd)
        and not is_governance_identity_tree(cwd)
        and not target_installable()
    )


def _project_table(cwd: Path) -> dict[str, Any]:
    import tomllib  # noqa: PLC0415 - Python 3.11+

    try:
        data = tomllib.loads((cwd / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ExecEnvError(f"target pyproject.toml is unreadable: {exc}") from exc
    project = data.get("project")
    return project if isinstance(project, dict) else {}


_IMPORT_PATH_INJECTORS = ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONUSERBASE")


def _clean_environ() -> dict[str, str]:
    """This process's environment without the variables that steer Python's imports.

    Import paths come from the resolved interpreter and its installs only. A
    PYTHONPATH the controller inherited would shadow the target's editable
    install with whatever copy it names (#1399); PYTHONHOME relocates the stdlib
    (a wrong one stops every interpreter from starting), PYTHONSTARTUP runs code
    and PYTHONUSERBASE moves the user site. The task venv's creation, its install
    and every validation command run without them; a command that needs one sets
    it itself, where the contract shows it.
    """
    env = dict(os.environ)
    for name in _IMPORT_PATH_INJECTORS:
        env.pop(name, None)
    return env


def _target_python(cwd: Path, base: Path) -> Path:
    """The task interpreter for a consumer worktree under an ``L9_PE_PYTHON`` toolchain.

    A venv of its own per task worktree, created from the toolchain interpreter,
    with the target repository installed editable into it. The toolchain venv's
    own site-packages are linked in through a ``.pth`` file (``_toolchain_paths``):
    ``--system-site-packages`` would expose the BASE interpreter's packages, not
    the toolchain venv's, and validation would lose pytest and the rest. It lives in the exec-env
    root beside the controller runtime, never inside the candidate tree, and is
    never the shared toolchain venv: concurrent workers would race its install.

    A failed install, or a project that is still not importable after it, is a
    named ``ExecEnvError`` -- never a fall-back to the bare toolchain, which would
    turn "the target is not installed" into an unrelated ImportError later.
    """
    root = exec_env_root(cwd)
    if root is None:
        raise ExecEnvError(f"no exec-env root for consumer worktree {cwd}")
    project = _project_table(cwd)
    name = str(project.get("name") or "").strip()
    if not name:
        raise ExecEnvError(f"target {cwd / 'pyproject.toml'} declares no [project] name")
    venv = root / ".venv"
    python = _existing_venv_python(root)
    if python is None:
        venv.parent.mkdir(parents=True, exist_ok=True)
        created = subprocess.run(
            [str(base), "-m", "venv", str(venv)],
            env=_clean_environ(),
            text=True,
            capture_output=True,
            check=False,
            timeout=300,
        )
        python = _existing_venv_python(root)
        if created.returncode != 0 or python is None:
            raise ExecEnvError(
                f"could not create the task venv for target {name!r} from {base}: "
                + _last_line(created)
            )
    _link_toolchain(python, base, name)
    extras = project.get("optional-dependencies")
    spec = f"{cwd}[dev]" if isinstance(extras, dict) and "dev" in extras else str(cwd)
    installed = subprocess.run(
        [str(python), "-m", "pip", "install", "--disable-pip-version-check", "-e", spec],
        cwd=str(root),
        env=_clean_environ(),
        text=True,
        capture_output=True,
        check=False,
        timeout=900,
    )
    if installed.returncode != 0:
        raise ExecEnvError(
            f"editable install of target {name!r} failed and was not adopted as the "
            "task interpreter: " + _last_line(installed)
        )
    probe = subprocess.run(
        [
            str(python),
            "-c",
            "import importlib.metadata, sys; importlib.metadata.distribution(sys.argv[1])",
            name,
        ],
        env=_clean_environ(),
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if probe.returncode != 0:
        raise ExecEnvError(f"target package {name!r} is not installed in {venv}")
    return python


_TOOLCHAIN_PTH = "_l9_pe_toolchain.pth"
_SITE_PATHS = (
    "import json, sysconfig; p = sysconfig.get_paths(); "
    "print(json.dumps(sorted({p['purelib'], p['platlib']})))"
)


def _toolchain_paths(base: Path) -> list[str]:
    """The site-packages directories of the toolchain interpreter's own environment."""
    import json  # noqa: PLC0415

    probe = subprocess.run(
        [str(base), "-c", _SITE_PATHS],
        env=_clean_environ(),
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if probe.returncode != 0:
        raise ExecEnvError(
            f"cannot read the toolchain's site-packages from {base}: " + _last_line(probe)
        )
    return [str(path) for path in json.loads(probe.stdout)]


def _link_toolchain(python: Path, base: Path, name: str) -> None:
    """Make the toolchain's packages importable after the task venv's own.

    A ``.pth`` line is appended to ``sys.path`` after the venv's site-packages,
    so the target's editable install and its dependencies win, and toolchain
    packages (pytest and friends) remain available behind them.
    """
    import json  # noqa: PLC0415

    probe = subprocess.run(
        [
            str(python),
            "-c",
            "import json, sysconfig; print(json.dumps(sysconfig.get_paths()['purelib']))",
        ],
        env=_clean_environ(),
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if probe.returncode != 0:
        raise ExecEnvError(f"cannot locate the task venv's site-packages for {name!r}")
    site = Path(json.loads(probe.stdout))
    own = {str(site)}
    lines = [path for path in _toolchain_paths(base) if path not in own]
    (site / _TOOLCHAIN_PTH).write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")


def _last_line(completed: subprocess.CompletedProcess[str]) -> str:
    detail = (completed.stderr or completed.stdout or "").strip().splitlines()
    return detail[-1] if detail else "non-zero exit"


def _sync_unpacked_project(cwd: Path) -> Path | None:
    """Sync dependencies for ``[tool.uv] package = false`` without installing the project.

    ``package = false`` means the tree is not an installable distribution. It
    does not mean the project has no dependencies. ``uv sync --no-install-project``
    updates the environment. The environment lives beside the controller
    runtime, not inside the candidate worktree.
    """
    uv = shutil.which("uv")
    root = exec_env_root(cwd)
    if uv is None or root is None:
        return _provisioned_python(cwd) or _existing_venv_python(cwd)
    venv = root / ".venv"
    root.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["UV_PROJECT_ENVIRONMENT"] = str(venv)
    synced = subprocess.run(
        [uv, "sync", "--no-install-project", "--directory", str(cwd)],
        cwd=str(cwd),
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=600,
    )
    if synced.returncode != 0:
        detail = (synced.stderr or synced.stdout or "").strip().splitlines()
        reason = detail[-1] if detail else "non-zero exit"
        raise ExecEnvError(
            "dependency sync failed and was not adopted as the task interpreter: " + reason
        )
    python = _existing_venv_python(root)
    if python is None:
        raise ExecEnvError("uv sync reported success but left no interpreter")
    return python


@dataclass(frozen=True)
class ExecEnv:
    """A resolved, reproducible environment for running validation commands."""

    python: Path
    env: dict[str, str] = field(default_factory=dict)

    @property
    def bin_dir(self) -> Path:
        return self.python.parent

    def describe(self) -> dict[str, Any]:
        """Resolution detail worth returning with a failure, not just a code."""
        return {
            "python": str(self.python),
            "python_version": self.python_version(),
            "bin_dir": str(self.bin_dir),
            "virtual_env": self.env.get("VIRTUAL_ENV") or None,
            "path_head": self.env.get("PATH", "").split(os.pathsep)[0],
        }

    def python_version(self) -> str:
        completed = subprocess.run(
            [str(self.python), "-c", "import sys; print('.'.join(map(str, sys.version_info[:3])))"],
            env=self.env or _clean_environ(),
            text=True,
            capture_output=True,
            check=False,
            timeout=30,
        )
        return completed.stdout.strip() or "unknown"


def resolve_exec_env(cwd: Path | None = None) -> ExecEnv:
    """Resolve the single environment both validation sides must use."""
    python = _discover_python(cwd)
    env = _clean_environ()
    bin_dir = str(python.parent)
    path = env.get("PATH", os.defpath)
    if path.split(os.pathsep)[0] != bin_dir:
        env["PATH"] = os.pathsep.join([bin_dir, *[p for p in path.split(os.pathsep) if p]])
    venv = _venv_root(python)
    if venv is not None:
        env["VIRTUAL_ENV"] = str(venv)
    else:
        env.pop("VIRTUAL_ENV", None)
    env["GIT_TERMINAL_PROMPT"] = "0"
    # A user site-packages directory is not part of the resolved environment and
    # would let the two sides diverge again.
    env["PYTHONNOUSERSITE"] = "1"
    env["L9_PE_PYTHON"] = str(python)
    if cwd is not None and venv is not None and _installable_consumer(cwd):
        # `uv run` inside a target's own Makefile must reuse this environment,
        # not sync a `.venv` into the candidate tree.
        env["UV_PROJECT_ENVIRONMENT"] = str(venv)
    if cwd is not None and _declared_uninstalled_consumer(cwd):
        # Declared, not inherited: the import roots the target's own CI uses,
        # resolved inside this worktree so each task imports its own edits.
        roots = target_pythonpath(cwd)
        if roots:
            env["PYTHONPATH"] = os.pathsep.join(roots)
    return ExecEnv(python=python, env=env)


def validation_timeout_s() -> int:
    """The per-command validation budget: the declared value, else the default.

    A declared value that is not a positive integer is refused, never ignored:
    a campaign that asked for a budget must not silently run under another.
    """
    raw = os.environ.get(VALIDATION_TIMEOUT_ENV, "").strip()
    if not raw:
        return DEFAULT_VALIDATION_TIMEOUT_S
    try:
        value = int(raw)
    except ValueError:
        value = 0
    if value <= 0:
        raise ValueError(f"{VALIDATION_TIMEOUT_ENV}={raw!r} is not a positive integer")
    return value


def run_validation_command(
    command: str,
    cwd: Path,
    *,
    exec_env: ExecEnv | None = None,
    timeout: int | None = None,
) -> dict[str, Any]:
    """Run one contract-declared validation command and report what happened."""
    if timeout is None:
        timeout = validation_timeout_s()
    resolved = exec_env or resolve_exec_env(cwd)
    try:
        completed = subprocess.run(  # noqa: S603 - contract-declared command, no login shell
            ["bash", "-c", command],
            cwd=str(cwd),
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout,
            env=resolved.env,
        )
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout if isinstance(exc.stdout, str) else ""
        return {
            "command": command,
            "status": "FAIL",
            "exit_code": 124,
            "stdout": stdout[-_STREAM_TAIL:],
            "stderr": f"validation command timed out after {timeout}s",
            "stdout_truncated": len(stdout) > _STREAM_TAIL,
            "stderr_truncated": False,
            "exec_env": resolved.describe(),
        }
    full_stdout = completed.stdout or ""
    full_stderr = completed.stderr or ""
    stdout = full_stdout[-_STREAM_TAIL:]
    stderr = full_stderr[-_STREAM_TAIL:]
    empty = _empty_test_collection(command, stdout, stderr)
    failed = completed.returncode != 0 or empty
    result: dict[str, Any] = {
        "command": command,
        "status": "FAIL" if failed else "PASS",
        "exit_code": 2 if empty and completed.returncode == 0 else completed.returncode,
        "stdout": stdout,
        "stderr": (f"{stderr}\nvalidation collected zero tests".strip() if empty else stderr),
        # The streams above are tails. A reader of the receipt must be told
        # when the command wrote more than was kept, or a cut-off traceback
        # reads as the whole story.
        "stdout_truncated": len(full_stdout) > _STREAM_TAIL,
        "stderr_truncated": len(full_stderr) > _STREAM_TAIL,
    }
    if failed:
        result["exec_env"] = resolved.describe()
    return result


def _empty_test_collection(command: str, stdout: str, stderr: str) -> bool:
    """Unittest/pytest exit 0 with zero collected tests is a false PASS."""
    if "-m unittest" not in command and "-m pytest" not in command:
        return False
    output = f"{stdout}\n{stderr}"
    if "collected 0 items /" in output:
        return False
    return "NO TESTS RAN" in output or "Ran 0 tests" in output or "collected 0 items" in output


TRUNCATION_MARKER = "[output truncated: showing the last"


def to_attempt_result(result: dict[str, Any]) -> dict[str, Any]:
    """Shrink a validation result to the attempt-receipt shape.

    The receipt schema admits exactly `command`, `status`, `exit_code` and
    `evidence`, so truncation is declared inside the evidence text: a leading
    marker line names how much of the output survived. Without it a tail cut
    at an arbitrary character was indistinguishable from complete output.
    """
    full_evidence = ((result.get("stdout") or "") + (result.get("stderr") or "")).strip()
    evidence = full_evidence[-_EVIDENCE_TAIL:]
    streams_cut = bool(result.get("stdout_truncated") or result.get("stderr_truncated"))
    if evidence and (streams_cut or len(full_evidence) > len(evidence)):
        shown = len(evidence)
        total = f"{len(full_evidence)}+" if streams_cut else str(len(full_evidence))
        evidence = f"{TRUNCATION_MARKER} {shown} of {total} characters]\n{evidence}"
    entry: dict[str, Any] = {
        "command": result["command"],
        "status": result["status"],
        "exit_code": result["exit_code"],
        "evidence": evidence or None,
    }
    return entry
