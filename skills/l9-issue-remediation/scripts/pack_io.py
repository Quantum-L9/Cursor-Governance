#!/usr/bin/env python3
"""Shared run directory, schema, GitHub REST and friction helpers. Stdlib + gh CLI.

Every refusal is ``BLOCKED: <NAME>: <detail>``, so a caller can act on the name.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from secret_redact import redact_secrets  # noqa: E402

SCHEMAS = _HERE.parent / "schemas"
RUN_DIR_ENV = "L9_ISSUE_RUN_DIR"
SESSION_ENVS = ("CLAUDE_CODE_SESSION_ID", "CURSOR_SESSION_ID", "CURSOR_CONVERSATION_ID")
FRICTION_FILE = "friction.jsonl"
FRICTION_FIELDS = ("step", "what", "did", "evidence")
USER_AGENT = "User-Agent: Quantum-L9-l9-issue-remediation"
_PAGE = 100
_PAGE_GUARD = 50


def refuse(name: str, detail: str) -> SystemExit:
    return SystemExit(f"BLOCKED: {name}: {detail}")


# --- run directory --------------------------------------------------------------


def _ancestors(path: Path) -> list[Path]:
    return [path, *path.parents]


def git_tree_of(path: Path) -> Path | None:
    """The git work tree that contains ``path``, or None."""
    return next((item for item in _ancestors(path) if (item / ".git").exists()), None)


def in_governance_clone(path: Path) -> bool:
    return any(
        (item / ".git").exists() and (item / "CANONICAL_LAW.md").is_file()
        for item in _ancestors(path)
    )


def run_dir_path() -> Path:
    """The run directory: ``L9_ISSUE_RUN_DIR``, else one per host session under ``~/.l9``.

    Every step of one session resolves the same directory, so the steps find each
    other's files. Set the variable to keep a second run of the session apart.
    """
    explicit = os.environ.get(RUN_DIR_ENV, "").strip()
    if explicit:
        path = Path(explicit).expanduser().resolve()
    else:
        session = next((os.environ[k] for k in SESSION_ENVS if os.environ.get(k)), "")
        key = re.sub(r"[^A-Za-z0-9._-]+", "-", session).strip("-.")
        key = key or f"local-{datetime.now(UTC):%Y-%m-%d}"
        path = (Path.home() / ".l9" / "issue-remediation" / "runs" / key).resolve()
    tree = git_tree_of(path)
    if tree is not None:
        raise refuse("RUN_DIR_IN_WORK_TREE", f"{path} is inside the git work tree {tree}")
    return path


def output_path(value: str, default_name: str, *, beside: Path | None = None) -> Path:
    """Resolve an output file. Empty ``value`` means the default name in the run.

    The default sits beside the input file when there is one, else in the run
    directory. An explicit path stays inside the working or the run directory.
    Nothing is ever written into a governance clone.
    """
    if value:
        cwd = Path.cwd().resolve()
        resolved = (cwd / value).resolve()
        if cwd not in resolved.parents and run_dir_path() not in resolved.parents:
            raise refuse(
                "OUTPUT_OUTSIDE_RUN",
                f"--output must stay within the working directory or {run_dir_path()}",
            )
    else:
        resolved = (beside.resolve() if beside is not None else run_dir_path()) / default_name
    if in_governance_clone(resolved):
        raise refuse("OUTPUT_IN_GOVERNANCE_CLONE", f"{resolved}; use {RUN_DIR_ENV}")
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return resolved


def write_json(path: Path, payload: object) -> Path:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


# --- validated input ------------------------------------------------------------


def read_json(path: Path, label: str) -> Any:
    if not path.is_file():
        raise refuse("INPUT_MISSING", f"{label} file {path}")
    return parse_json(path.read_text(encoding="utf-8"), f"{label} file {path}")


def parse_json(text: str, label: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise refuse("INVALID_JSON", f"{label}: {exc}") from exc


_TYPES: dict[str, type] = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
    "integer": int,
    "null": type(None),
}
_ANNOTATIONS = frozenset({"$schema", "$id", "$defs", "$comment", "title", "description"})
_KEYWORDS = _ANNOTATIONS | {
    "$ref",
    "type",
    "const",
    "enum",
    "pattern",
    "minLength",
    "minimum",
    "items",
    "minItems",
    "required",
    "properties",
    "additionalProperties",
    "propertyNames",
    "minProperties",
    "if",
    "then",
    "else",
}


def _is_type(value: object, name: str) -> bool:
    if name == "integer" and isinstance(value, bool):
        return False
    return isinstance(value, _TYPES[name])


def schema_errors(value: object, schema: dict, root: dict | None = None, at: str = "$") -> list:
    """Errors of ``value`` against the JSON Schema subset the pack's schemas use.

    The pack runs on a bare ``python3``, so it cannot depend on ``jsonschema``. An
    unsupported keyword raises: a rule nobody evaluates must not read as satisfied.
    """
    root = schema if root is None else root
    unknown = set(schema) - _KEYWORDS
    if unknown:
        raise refuse("UNSUPPORTED_SCHEMA_KEYWORD", f"{sorted(unknown)} at {at}")
    if "$ref" in schema:
        return schema_errors(value, root["$defs"][schema["$ref"].rsplit("/", 1)[-1]], root, at)
    names = schema.get("type")
    names = [names] if isinstance(names, str) else (names or [])
    if names and not any(_is_type(value, name) for name in names):
        return [f"{at}: expected {' or '.join(names)}"]
    errors: list[str] = []
    if "const" in schema and value != schema["const"]:
        errors.append(f"{at}: expected {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{at}: {value!r} is not one of {schema['enum']}")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{at}: must not be empty")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{at}: {value!r} does not match {schema['pattern']}")
    if _is_type(value, "integer") and value < schema.get("minimum", value):
        errors.append(f"{at}: below {schema['minimum']}")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errors.append(f"{at}: must not be empty")
        for index, item in enumerate(value):
            errors += schema_errors(item, schema.get("items", {}), root, f"{at}[{index}]")
    if isinstance(value, dict):
        errors += _object_errors(value, schema, root, at)
    if "if" in schema:
        branch = "else" if schema_errors(value, schema["if"], root, at) else "then"
        errors += schema_errors(value, schema.get(branch, {}), root, at)
    return errors


def _object_errors(value: dict, schema: dict, root: dict, at: str) -> list:
    errors = [f"{at}: missing {key!r}" for key in schema.get("required", []) if key not in value]
    if len(value) < schema.get("minProperties", 0):
        errors.append(f"{at}: must not be empty")
    known = schema.get("properties", {})
    extra = schema.get("additionalProperties", True)
    for key, item in value.items():
        errors += schema_errors(key, schema.get("propertyNames", {}), root, f"{at} key")
        if key in known:
            errors += schema_errors(item, known[key], root, f"{at}.{key}")
        elif extra is False:
            errors.append(f"{at}: unknown key {key!r}")
        elif isinstance(extra, dict):
            errors += schema_errors(item, extra, root, f"{at}[{key!r}]")
    return errors


def load_schema(name: str) -> dict:
    loaded = read_json(SCHEMAS / f"{name}.schema.json", "schema")
    if not isinstance(loaded, dict):
        raise refuse("INVALID_SCHEMA", name)
    return loaded


def require_valid(value: Any, name: str, label: str) -> Any:
    """Return ``value`` once it matches ``schemas/<name>.schema.json``."""
    errors = schema_errors(value, load_schema(name))
    if errors:
        code = f"INVALID_{name.upper().replace('-', '_')}"
        raise refuse(code, f"{label}: {'; '.join(errors[:8])}")
    return value


def load_valid(path: Path, name: str) -> Any:
    return require_valid(read_json(path, name), name, str(path))


# --- GitHub REST ----------------------------------------------------------------


def gh_api(path: str, *, method: str = "GET", body: dict | None = None) -> Any:
    """One REST call through ``gh api``, the transport every surface has (rules/62)."""
    if path.startswith("-") or ".." in path.split("?", 1)[0].split("/"):
        raise refuse("UNSAFE_API_PATH", path)
    if not shutil.which("gh"):
        raise refuse("GH_MISSING", "gh CLI not found on PATH")
    command = ["gh", "api", "-X", method, "-H", USER_AGENT, path]
    if body is not None:
        command += ["--input", "-"]
    try:
        done = subprocess.run(
            command,
            input=None if body is None else json.dumps(body),
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise refuse("GITHUB_UNREACHABLE", f"{method} {path}: {exc}") from exc
    if done.returncode != 0:
        detail = redact_secrets(" ".join(done.stderr.split()))[:300]
        raise refuse("GITHUB_REFUSED", f"{method} {path}: {detail}")
    return parse_json(done.stdout or "null", f"{method} {path}")


_PR_REF = re.compile(
    r"(?:https://github\.com/)?([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)(?:/pull/|#)([1-9][0-9]*)"
)


def pr_ref(reference: str) -> tuple[str, int]:
    """``(owner/repo, number)`` of a pull request URL or ``owner/repo#n``."""
    match = _PR_REF.fullmatch(reference.strip())
    if not match:
        raise refuse("INVALID_PR", f"{reference!r} is not a pull request URL or owner/repo#n")
    return match.group(1), int(match.group(2))


def gh_pages(path: str) -> list[dict]:
    """Every row of a list endpoint. A listing that never ends short is refused."""
    rows: list[dict] = []
    mark = "&" if "?" in path else "?"
    for page in range(1, _PAGE_GUARD + 1):
        payload = gh_api(f"{path}{mark}per_page={_PAGE}&page={page}")
        if not isinstance(payload, list):
            raise refuse("UNEXPECTED_PAYLOAD", f"{path} is not a list")
        rows += [row for row in payload if isinstance(row, dict)]
        if len(payload) < _PAGE:
            return rows
    raise refuse("LISTING_TOO_LONG", path)


# --- friction -------------------------------------------------------------------


def append_friction(line: str) -> dict:
    """Append one ``step|what|did|evidence`` record to the run's friction file."""
    parts = [part.strip() for part in (line or "").split("|", len(FRICTION_FIELDS) - 1)]
    if len(parts) != len(FRICTION_FIELDS) or not all(parts):
        raise refuse("INVALID_FRICTION", 'expected "<step>|<what>|<did>|<evidence>"')
    record = {"at": datetime.now(UTC).isoformat()}
    record |= {key: redact_secrets(part) for key, part in zip(FRICTION_FIELDS, parts, strict=True)}
    path = output_path("", FRICTION_FILE)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
    return record


def read_friction() -> list[dict]:
    path = run_dir_path() / FRICTION_FILE
    if not path.is_file():
        return []
    rows = path.read_text(encoding="utf-8").splitlines()
    return [parse_json(row, f"friction file {path}") for row in rows if row.strip()]
