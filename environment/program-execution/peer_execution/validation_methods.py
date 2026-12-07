"""Declared validation methods that are not command strings (lane P-FMTEQ).

A validation command is one shell line, and ``validation_command.py`` refuses
pipes and inline code in it. That ceiling stays exactly as it is. Some
assertions cannot be written as one such line: "this file is exactly what the
pinned formatter makes of its base bytes" needs the base bytes, the formatter
and a byte comparison. Such an assertion is a declared *method*: a structured
entry the Controller runs itself, never a command string a worker or a shell
interprets.

``formatter_equivalence`` is the first. Given a formatter id and paths, it runs
the formatter, at its pinned version, over each path's bytes at the task's base
revision and byte-compares the output with the path's bytes in the head
worktree. It passes only when every path is in the task's write scope and every
output matches. It fails closed when the formatter is unpinned, unavailable or
reports another version, when a path is outside the write scope, and when a
base or head file is missing.

Validation here is observational: nothing in the worktree or the repository is
written. The formatter reads the base bytes on stdin and writes to stdout.
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

METHOD = "formatter_equivalence"
RESULT_SCHEMA = "l9.peer-execution.validation-method-result.v1"
FORMATTER_TIMEOUT_S = 120
GIT_TIMEOUT_S = 60

_PE_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _PE_ROOT.parents[1]
_CONTROLLER_SCRIPTS = _PE_ROOT / "core" / "program-execution-controller-template" / "scripts"
_PIN_MANIFEST = _REPO_ROOT / "ops" / "ci_parity" / "manifest.py"


@dataclass(frozen=True)
class Formatter:
    """How a formatter id reads source on stdin and writes the formatted bytes."""

    formatter_id: str
    #: The tool name in the pin manifest (ops/ci_parity/tools.yaml).
    pin: str
    #: Arguments after the binary; ``{path}`` is the repository-relative path,
    #: so the formatter picks the language and configuration of the real file.
    stdin_argv: tuple[str, ...]


#: The formatters this method knows. An id outside this table is refused; an id
#: in it whose pin is absent from the manifest is UNPINNED, never run unpinned.
FORMATTERS: Mapping[str, Formatter] = {
    "ruff": Formatter("ruff", "ruff", ("format", "--stdin-filename", "{path}", "-")),
    "biome": Formatter("biome", "biome", ("format", "--stdin-file-path={path}")),
    "prettier": Formatter("prettier", "prettier", ("--stdin-filepath", "{path}")),
}


@dataclass(frozen=True)
class PinnedTool:
    """A formatter as the pin manifest declares it, resolved on this machine."""

    version: str
    #: The executable at the pinned version, or None when it is not installed.
    binary: Path | None
    #: The version command must print ``version`` as a whole token (reports_version).
    version_cmd: tuple[str, ...] = ("--version",)


#: ``pin name -> PinnedTool``, or None when the manifest pins no such tool.
PinResolver = Callable[[str], "PinnedTool | None"]


class MethodDeclarationError(ValueError):
    """A declared validation method entry is malformed; nothing was run."""


# -- the declaration ----------------------------------------------------------


def parse_formatter_equivalence(entry: Mapping[str, Any]) -> tuple[str, list[str]]:
    """``(formatter id, paths)`` from a declared entry, or a refusal.

    The entry carries no command string: ``command_or_inspection`` may only
    describe the method, and is never executed.
    """
    if entry.get("method") != METHOD:
        raise MethodDeclarationError(f"not a {METHOD} entry: method {entry.get('method')!r}")
    formatter = entry.get("formatter")
    if not isinstance(formatter, str) or not formatter.strip():
        raise MethodDeclarationError(f"{METHOD} names no formatter")
    paths = entry.get("paths")
    if (
        not isinstance(paths, list)
        or not paths
        or not all(isinstance(path, str) and path.strip() for path in paths)
    ):
        raise MethodDeclarationError(f"{METHOD} must name a non-empty list of paths")
    if len(set(paths)) != len(paths):
        raise MethodDeclarationError(f"{METHOD} names a path twice")
    return formatter.strip(), [path.strip() for path in paths]


# -- the pins ------------------------------------------------------------------


def manifest_pin(pin: str) -> PinnedTool | None:
    """The tool as ops/ci_parity/tools.yaml pins it, resolved on this machine."""
    if str(_PIN_MANIFEST.parent) not in sys.path:
        sys.path.append(str(_PIN_MANIFEST.parent))
    spec = importlib.util.spec_from_file_location("l9_ci_parity_manifest", _PIN_MANIFEST)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, module)
    spec.loader.exec_module(module)
    loaded = module.load()
    tool = loaded.tools.get(pin)
    if tool is None or not str(tool.version or "").strip():
        return None
    return PinnedTool(
        version=str(tool.version),
        binary=loaded.resolve(pin),
        version_cmd=tuple(tool.version_cmd or ("--version",)),
    )


# -- the write scope -----------------------------------------------------------


def _contracts() -> Any:
    """``pec.contracts`` of the controller template: the one root-anchored scope matcher."""
    if str(_CONTROLLER_SCRIPTS) not in sys.path:
        sys.path.append(str(_CONTROLLER_SCRIPTS))
    return importlib.import_module("pec.contracts")


def outside_scope(paths: Sequence[str], writable_paths: Sequence[str]) -> list[str]:
    """Paths the task may not write; a path the matcher cannot parse is outside."""
    contracts = _contracts()
    patterns = [str(item) for item in writable_paths]
    outside: list[str] = []
    for path in paths:
        try:
            normalized = contracts.normalize_repo_path(path, allow_glob=False)
            allowed = contracts.path_allowed(normalized, patterns)
        except contracts.ContractError:
            allowed = False
        if not allowed:
            outside.append(path)
    return outside


# -- the method ----------------------------------------------------------------


def _result(formatter: str, status: str, code: str, reason: str, **extra: Any) -> dict[str, Any]:
    return {
        "schema": RESULT_SCHEMA,
        "method": METHOD,
        "formatter": formatter,
        "status": status,
        "code": code,
        "reason": reason,
        **extra,
    }


#: Git modes of a regular file. A symlink (120000), a submodule (160000) or a
#: tree is never file content.
_FILE_MODES = frozenset({"100644", "100755"})


def _git(repo: Path, *args: str, env: Mapping[str, str] | None = None, text: bool = True):
    return subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=text,
        timeout=GIT_TIMEOUT_S,
        check=False,
        env=None if env is None else dict(env),
    )


def _blob_bytes(repo: Path, rev: str, path: str) -> bytes | None:
    """``path``'s bytes in the git object ``rev`` (a commit or tree), or None.

    Read from the object database, never the working tree. Only a regular
    file counts: ``ls-tree`` finds no entry for a path that runs through a
    symlinked directory in that tree, and a symlink entry itself is refused.
    """
    listed = _git(repo, "ls-tree", "-z", "--full-tree", rev, "--", path)
    if listed.returncode != 0 or not listed.stdout:
        return None
    entries = [item for item in listed.stdout.split("\0") if item]
    if len(entries) != 1:
        return None
    meta, _, name = entries[0].partition("\t")
    mode, kind, blob = (meta.split() + ["", "", ""])[:3]
    if name != path or kind != "blob" or mode not in _FILE_MODES:
        return None
    shown = _git(repo, "cat-file", "blob", blob, text=False)
    return shown.stdout if shown.returncode == 0 else None


def _head_tree(worktree: Path, paths: Sequence[str]) -> tuple[str | None, set[str]]:
    """The worktree's declared paths as a git tree object, and the paths it could not take.

    The worker never commits, so the head exists only in the worktree. It is
    recorded into a throwaway index (``GIT_INDEX_FILE`` in a temporary
    directory) on top of ``HEAD`` and written as a tree, and the head bytes are
    then read from that tree like the base bytes. Git refuses a path beyond a
    symbolic link, so a file reached through a symlinked directory never enters
    the tree. No ref, no real index and no worktree file changes: the only
    effect is unreferenced, content-addressed objects.
    """
    refused: set[str] = set()
    with tempfile.TemporaryDirectory() as scratch:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(scratch) / "index")}
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"):
            env.pop(key, None)
        if _git(worktree, "read-tree", "HEAD", env=env).returncode != 0:
            return None, set(paths)
        for path in paths:
            if _git(worktree, "add", "--", path, env=env).returncode != 0:
                refused.add(path)
        written = _git(worktree, "write-tree", env=env)
    tree = written.stdout.strip() if written.returncode == 0 else ""
    return (tree or None), refused


#: A version-shaped token in a tool's version output (``v`` prefix allowed).
_VERSION_TOKEN = re.compile(
    r"(?<![0-9A-Za-z.+-])v?([0-9]+(?:\.[0-9A-Za-z]+)*(?:[-+][0-9A-Za-z.]+)?)"
)


def reports_version(output: str, version: str) -> bool:
    """True only when ``output`` names exactly ``version`` as a whole token.

    A substring is not a match: ``1.2.30``, ``11.2.3`` and ``1.2.3-rc1`` are
    other versions than ``1.2.3``.
    """
    wanted = version.strip().removeprefix("v")
    return bool(wanted) and wanted in {match.group(1) for match in _VERSION_TOKEN.finditer(output)}


def verify_formatter_equivalence(
    *,
    repo: Path,
    base_sha: str,
    worktree: Path,
    formatter: str,
    paths: Sequence[str],
    writable_paths: Sequence[str],
    resolve_pin: PinResolver | None = None,
    timeout: int = FORMATTER_TIMEOUT_S,
) -> dict[str, Any]:
    """Each path's head bytes must equal the pinned formatter's output on its base bytes.

    Returns a result with ``status`` PASS or FAIL and a ``code`` naming why.
    Never raises for a verdict; a malformed call (no paths) is a FAIL too.
    """
    entry = FORMATTERS.get(formatter)
    if entry is None:
        return _result(
            formatter,
            "FAIL",
            "FORMATTER_UNKNOWN",
            f"{formatter!r} is not a formatter this method knows ({', '.join(sorted(FORMATTERS))})",
        )
    if not paths:
        return _result(formatter, "FAIL", "NO_PATHS", f"{METHOD} was given no paths")
    outside = outside_scope(paths, writable_paths)
    if outside:
        return _result(
            formatter,
            "FAIL",
            "PATH_OUTSIDE_WRITE_SCOPE",
            f"{', '.join(outside)} outside the task's writable_paths {list(writable_paths)}",
        )
    pinned = (resolve_pin or manifest_pin)(entry.pin)
    if pinned is None or not pinned.version.strip():
        return _result(
            formatter,
            "FAIL",
            "FORMATTER_UNPINNED",
            f"{entry.pin} has no pinned version in ops/ci_parity/tools.yaml; an unpinned "
            "formatter's output is not evidence",
        )
    binary = pinned.binary
    if binary is None or not binary.is_file():
        return _result(
            formatter,
            "FAIL",
            "FORMATTER_UNAVAILABLE",
            f"{entry.pin} {pinned.version} is not installed at its pinned version on this machine",
            pinned_version=pinned.version,
        )
    try:
        probe = subprocess.run(  # noqa: S603 - pinned binary, fixed argv
            [str(binary), *pinned.version_cmd],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return _result(
            formatter,
            "FAIL",
            "FORMATTER_UNAVAILABLE",
            f"{binary} could not report its version: {exc}",
            pinned_version=pinned.version,
        )
    reported = f"{probe.stdout}\n{probe.stderr}"
    if probe.returncode != 0 or not reports_version(reported, pinned.version):
        return _result(
            formatter,
            "FAIL",
            "FORMATTER_VERSION_MISMATCH",
            f"{binary} reports {reported.strip()[:200]!r}, pinned {pinned.version}",
            pinned_version=pinned.version,
        )
    checked: list[dict[str, Any]] = []
    failures: list[str] = []
    head_tree, refused = _head_tree(worktree, paths)
    for path in paths:
        base = _blob_bytes(repo, base_sha, path)
        head = (
            _blob_bytes(worktree, head_tree, path)
            if head_tree is not None and path not in refused
            else None
        )
        if base is None or head is None:
            missing = "base" if base is None else "head"
            checked.append({"path": path, "status": "FAIL", "code": f"{missing.upper()}_ABSENT"})
            failures.append(f"{path}: no {missing} file")
            continue
        argv = [str(binary), *(arg.replace("{path}", path) for arg in entry.stdin_argv)]
        try:
            formatted = subprocess.run(  # noqa: S603 - pinned binary, fixed argv, no shell
                argv,
                input=base,
                capture_output=True,
                cwd=str(worktree),
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            checked.append({"path": path, "status": "FAIL", "code": "FORMATTER_FAILED"})
            failures.append(f"{path}: {exc}")
            continue
        if formatted.returncode != 0:
            checked.append({"path": path, "status": "FAIL", "code": "FORMATTER_FAILED"})
            failures.append(
                f"{path}: formatter exited {formatted.returncode}: "
                f"{formatted.stderr.decode('utf-8', 'replace').strip()[:200]}"
            )
            continue
        equal = formatted.stdout == head
        checked.append(
            {
                "path": path,
                "status": "PASS" if equal else "FAIL",
                "code": "FORMAT_EQUIVALENT" if equal else "NOT_FORMAT_ONLY",
            }
        )
        if not equal:
            failures.append(f"{path}: head bytes are not the formatter's output on the base bytes")
    if failures:
        return _result(
            formatter,
            "FAIL",
            "NOT_FORMAT_EQUIVALENT",
            "; ".join(failures),
            pinned_version=pinned.version,
            base_sha=base_sha,
            paths=checked,
        )
    return _result(
        formatter,
        "PASS",
        "FORMAT_EQUIVALENT",
        f"{len(checked)} path(s) are exactly {entry.pin} {pinned.version} applied to {base_sha}",
        pinned_version=pinned.version,
        base_sha=base_sha,
        paths=checked,
    )


def run_declared_method(
    entry: Mapping[str, Any],
    *,
    repo: Path,
    base_sha: str,
    worktree: Path,
    writable_paths: Sequence[str],
    resolve_pin: PinResolver | None = None,
) -> dict[str, Any]:
    """The dispatch: run one declared, non-command validation method entry."""
    method = entry.get("method")
    if method != METHOD:
        return _result(
            str(entry.get("formatter") or ""),
            "FAIL",
            "METHOD_UNKNOWN",
            f"no declared validation method {method!r}",
        )
    try:
        formatter, paths = parse_formatter_equivalence(entry)
    except MethodDeclarationError as exc:
        return _result(str(entry.get("formatter") or ""), "FAIL", "DECLARATION_INVALID", str(exc))
    result = verify_formatter_equivalence(
        repo=repo,
        base_sha=base_sha,
        worktree=worktree,
        formatter=formatter,
        paths=paths,
        writable_paths=writable_paths,
        resolve_pin=resolve_pin,
    )
    result["id"] = entry.get("id")
    return result
