"""Core's required check name is read from Core's contract, never carried.

`ops/scripts/core_contract.py` reads `entrypoint.required_check.name` from the
vendored, digest-pinned copy of l9-ci-core `.l9/org-runtime-contract.yaml`.
These tests pin that reader and fail when a functional file (code, a test, a
shell script or a workflow) writes the name as a literal, so a rename stays a
Core-only change. Prose (comments, docstrings, docs and dated evidence) is out
of scope and keeps whatever spelling it has.
"""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import core_contract  # noqa: E402

NAME = core_contract.required_check_name()

# Functional surfaces: executable code, tests, shell, workflows and Make.
PY_ROOTS = ("ops", "tests", "environment", "autonomy", "tools", "hooks", "skills")
SKIP_PARTS = {".venv", "node_modules", "_archived", "__pycache__", ".git"}


def _tracked(*patterns: str) -> list[Path]:
    out = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "--", *patterns],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    return [REPO / p for p in out if not SKIP_PARTS.intersection(Path(p).parts)]


def _python_literals(path: Path) -> list[int]:
    """Lines of non-docstring string constants that contain the name."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return []
    docstrings: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                docstrings.add(id(body[0].value))
    hits = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
            and NAME in node.value
        ):
            hits.append(node.lineno)
    return hits


def _non_comment_lines(path: Path) -> list[int]:
    hits = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        return []
    for number, line in enumerate(lines, 1):
        if line.lstrip().startswith("#"):
            continue
        if NAME in line:
            hits.append(number)
    return hits


def test_reader_returns_the_core_name() -> None:
    assert NAME.strip() == NAME and NAME
    record = json.loads(core_contract.SOURCE_RECORD.read_text(encoding="utf-8"))
    assert record["repository"] == "Quantum-L9/l9-ci-core"
    assert record["path"] == ".l9/org-runtime-contract.yaml"
    assert len(record["commit"]) == 40


def test_altered_vendored_bytes_fail_closed(tmp_path: Path) -> None:
    record = json.loads(core_contract.SOURCE_RECORD.read_text(encoding="utf-8"))
    (tmp_path / "ops" / "config").mkdir(parents=True)
    shutil.copy(core_contract.SOURCE_RECORD, tmp_path / "ops" / "config")
    vendored = tmp_path / record["vendored_at"]
    vendored.parent.mkdir(parents=True)
    vendored.write_bytes((REPO / record["vendored_at"]).read_bytes() + b"# edited\n")
    with pytest.raises(core_contract.CoreContractError, match="sha256"):
        core_contract.required_check_name(tmp_path)


def test_missing_key_fails_closed(tmp_path: Path) -> None:
    import hashlib

    body = b"entrypoint:\n  required_check: {}\n"
    (tmp_path / "ops" / "config").mkdir(parents=True)
    (tmp_path / "v.yaml").write_bytes(body)
    record = {
        "schema": core_contract.SCHEMA,
        "repository": "Quantum-L9/l9-ci-core",
        "path": ".l9/org-runtime-contract.yaml",
        "commit": "0" * 40,
        "sha256": hashlib.sha256(body).hexdigest(),
        "vendored_at": "v.yaml",
    }
    (tmp_path / "ops" / "config" / core_contract.SOURCE_RECORD.name).write_text(json.dumps(record))
    with pytest.raises(core_contract.CoreContractError, match="required_check.name"):
        core_contract.required_check_name(tmp_path)


def test_no_functional_file_carries_the_literal_name() -> None:
    offenders: list[str] = []
    for path in _tracked(*(f"{root}/**/*.py" for root in PY_ROOTS), "*.py"):
        offenders += [f"{path.relative_to(REPO)}:{n}" for n in _python_literals(path)]
    shell_and_ci = _tracked(
        "*.sh",
        "**/*.sh",
        ".github/workflows/*.yml",
        ".github/workflows/*.yaml",
        "Makefile",
        "*.mk",
        "**/*.mk",
    )
    for path in shell_and_ci:
        offenders += [f"{path.relative_to(REPO)}:{n}" for n in _non_comment_lines(path)]
    assert not offenders, (
        f"functional files carry the literal {NAME!r}; read it with "
        f"ops/scripts/core_contract.py instead: {sorted(set(offenders))}"
    )


def test_guard_detects_a_literal(tmp_path: Path) -> None:
    bad_py = tmp_path / "bad.py"
    bad_py.write_text(f'"""Doc mentions {NAME}."""\nCHECK = "{NAME}"\n')
    assert _python_literals(bad_py) == [2]
    bad_sh = tmp_path / "bad.sh"
    bad_sh.write_text(f"# comment {NAME}\necho '{NAME}'\n")
    assert _non_comment_lines(bad_sh) == [2]


def _required_check_names(node: object) -> list[str]:
    """Every ``required_check_name`` value anywhere in a parsed YAML document."""
    found: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "required_check_name":
                found.append(value)
            else:
                found += _required_check_names(value)
    elif isinstance(node, list):
        for item in node:
            found += _required_check_names(item)
    return found


def test_org_invariants_name_the_check_core_publishes() -> None:
    """ORG_INVARIANTS.yaml may state the name; it must equal Core's contract.

    The file is canonical and append-only (ops/config/root-file-protection.json),
    and its schema requires ``required_check_name``, so the guard above cannot
    ban the value there. Instead a Core rename, once re-vendored, fails here
    until the invariant is amended under its own governance; it never stays
    silently stale.
    """
    import yaml

    document = yaml.safe_load((REPO / "ORG_INVARIANTS.yaml").read_text(encoding="utf-8"))
    names = _required_check_names(document)
    assert names, "ORG_INVARIANTS.yaml no longer names a required check"
    assert set(names) == {NAME}, (
        f"ORG_INVARIANTS.yaml required_check_name {sorted(set(names))} differs from "
        f"Core's contract {NAME!r}; amend the invariant (append-only) to match"
    )


def test_invalid_yaml_with_a_matching_digest_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import hashlib

    body = b"entrypoint: [unclosed\n"
    (tmp_path / "ops" / "config").mkdir(parents=True)
    (tmp_path / "v.yaml").write_bytes(body)
    record = {
        "schema": core_contract.SCHEMA,
        "repository": "Quantum-L9/l9-ci-core",
        "path": ".l9/org-runtime-contract.yaml",
        "commit": "0" * 40,
        "sha256": hashlib.sha256(body).hexdigest(),
        "vendored_at": "v.yaml",
    }
    (tmp_path / "ops" / "config" / core_contract.SOURCE_RECORD.name).write_text(json.dumps(record))
    with pytest.raises(core_contract.CoreContractError, match="not valid YAML"):
        core_contract.required_check_name(tmp_path)
    # The CLI reports it as ERROR with exit 2, never a traceback.
    monkeypatch.setattr(core_contract, "_vendored_bytes", lambda root=None: body)
    assert core_contract.main(["required-check-name"]) == 2
    assert capsys.readouterr().err.startswith("ERROR: vendored Core contract is not valid YAML")
