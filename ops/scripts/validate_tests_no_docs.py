#!/usr/bin/env python3
"""Fail closed when a test resolves a path under this repository's docs/.

Repo invariant (INVARIANTS.md, INV-TESTS-NO-DOCS): no test may ever depend on
or reference any file in docs/. A test does that when it builds a path from
the checkout root into docs/. A temporary
tree or a string fixture that happens to contain the segment docs is not
this directory.
"""

from __future__ import annotations

import argparse
import ast
import os
import sys
from pathlib import Path

CHANGED_FILE_ENV = "L9_PRECOMMIT_CHANGED_FILE"

_SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__"}


def _test_files(root: Path) -> list[Path]:
    found: list[Path] = []
    for path in root.rglob("*.py"):
        if any(part in _SKIP_DIRS for part in path.parts):
            continue
        rel = path.relative_to(root)
        name = path.name
        if (
            "tests" in rel.parts
            or name.startswith("test_")
            or name.endswith("_test.py")
            or name == "self_test.py"
            or name.endswith("_self_test.py")
        ):
            found.append(path)
    return sorted(found)


def _call_name(node: ast.AST) -> str | None:
    if not isinstance(node, ast.Call):
        return None
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _is_dunder_file(node: ast.AST) -> bool:
    return isinstance(node, ast.Name) and node.id == "__file__"


def _is_path_of_file(node: ast.AST) -> bool:
    if _call_name(node) != "Path" or not isinstance(node, ast.Call):
        return False
    return len(node.args) == 1 and _is_dunder_file(node.args[0])


def _is_repo_root(node: ast.AST, roots: set[str]) -> bool:
    if isinstance(node, ast.Name) and node.id in roots:
        return True
    cur: ast.AST = node
    while True:
        if isinstance(cur, ast.Subscript) and isinstance(cur.value, ast.Attribute):
            if cur.value.attr == "parents":
                cur = cur.value.value
                continue
            return False
        if isinstance(cur, ast.Attribute) and cur.attr == "parent":
            cur = cur.value
            continue
        if isinstance(cur, ast.Call) and isinstance(cur.func, ast.Attribute):
            if cur.func.attr == "resolve":
                cur = cur.func.value
                continue
            return False
        return _is_path_of_file(cur)


def _docs_constant(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and (node.value == "docs" or node.value.startswith("docs/"))
    )


def _is_docs_expr(node: ast.AST, roots: set[str]) -> bool:
    """A path built from the checkout root into docs/, not a later use of that name."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        if _docs_constant(node.right) and (
            _is_repo_root(node.left, roots) or _is_docs_expr(node.left, roots)
        ):
            return True
        return _is_docs_expr(node.left, roots) and not _docs_constant(node.right)
    if isinstance(node, ast.Call) and _call_name(node) in {"join", "joinpath"}:
        if not any(_docs_constant(arg) for arg in node.args):
            return False
        head = node.func.value if isinstance(node.func, ast.Attribute) else None
        if head is not None and (_is_repo_root(head, roots) or _is_docs_expr(head, roots)):
            return True
        return bool(node.args) and (
            _is_repo_root(node.args[0], roots) or _is_docs_expr(node.args[0], roots)
        )
    return False


def _repo_roots(tree: ast.AST) -> set[str]:
    roots: set[str] = set()
    assigns: list[tuple[int, int, list[ast.expr], ast.expr]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            assigns.append((node.lineno, node.col_offset, list(node.targets), node.value))
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            assigns.append((node.lineno, node.col_offset, [node.target], node.value))
    for _lineno, _col, targets, value in sorted(assigns):
        if _is_repo_root(value, roots):
            roots.update(target.id for target in targets if isinstance(target, ast.Name))
    return roots


def _file_defects(root: Path, path: Path) -> list[str]:
    rel = path.relative_to(root).as_posix()
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"{rel}: unreadable ({exc})"]
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [f"{rel}:{exc.lineno}: unparseable ({exc.msg})"]
    roots = _repo_roots(tree)
    lines: set[int] = set()
    for node in ast.walk(tree):
        if _is_docs_expr(node, roots):
            lines.add(node.lineno)
    return [f"{rel}:{lineno}: test resolves a path under docs/" for lineno in sorted(lines)]


def collect_defects(root: Path) -> list[str]:
    defects: list[str] = []
    for path in _test_files(root):
        defects.extend(_file_defects(root, path))
    return defects


def _is_test_path(root: Path, path: Path) -> bool:
    try:
        rel = path.relative_to(root)
    except ValueError:
        return False
    # Same file set as the full scan (_test_files globs *.py): a non-Python
    # fixture or script under tests/ is not a test and is never parsed as one.
    if path.suffix != ".py":
        return False
    name = path.name
    return (
        "tests" in rel.parts
        or name.startswith("test_")
        or name.endswith("_test.py")
        or name == "self_test.py"
        or name.endswith("_self_test.py")
    )


def collect_changed_defects(root: Path, changed: list[str]) -> list[str]:
    defects: list[str] = []
    for item in changed:
        path = (root / item).resolve()
        if not path.is_file():
            continue
        if not _is_test_path(root, path):
            continue
        defects.extend(_file_defects(root, path))
    return defects


def _publication_changed_files() -> tuple[str, list[str] | None]:
    """Return (status, files). status is absent, empty, missing, or ready."""
    if CHANGED_FILE_ENV not in os.environ:
        return "absent", None
    raw = os.environ.get(CHANGED_FILE_ENV, "")
    if not raw:
        return "empty", []
    path = Path(raw)
    if not path.is_file():
        return "missing", None
    changed = [
        line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    if not changed:
        return "empty", []
    return "ready", changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=None)
    args = parser.parse_args(argv)
    root = (args.root or Path(__file__).resolve().parents[2]).resolve()
    status, changed = _publication_changed_files()
    if status == "missing":
        print("FAIL: changed-file list missing", file=sys.stderr)
        return 2
    if status == "empty":
        print("FAIL: changed-file list is empty", file=sys.stderr)
        return 2
    if status == "ready" and changed is not None:
        defects = collect_changed_defects(root, changed)
    else:
        defects = collect_defects(root)
    if defects:
        print("FAIL: tests must not depend on or reference files in docs/", file=sys.stderr)
        for item in defects:
            print(f"  {item}", file=sys.stderr)
        return 1
    print("OK: no test resolves a path under docs/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
