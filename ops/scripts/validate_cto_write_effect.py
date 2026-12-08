#!/usr/bin/env python3
"""Fail closed if the CTO no-code rule stops being judged by effect (#1610, GATE-FX).

Repo invariant (INVARIANTS.md ``CTO_NO_CODE_BY_EFFECT_V1``): a session registered as a CTO
writes only ``.l9/**``, its own end-session briefs and the paths its master granted it,
whichever tool does the writing. The binding gate must therefore

* export the one predicate every effect check asks (``is_allowed_write``);
* judge every PreToolUse Bash command of a CTO by its write targets
  (``evaluate`` calls ``cto_bash_write_decision`` on the Bash branch);
* carry the end-of-turn diff backstop (``stop_backstop_decision`` / ``stop_main``).

Static check of the checkout under test: it parses the gate's AST and reads INVARIANTS.md,
never ``$HOME/.cursor-governance``. Behaviour is pinned by
``tests/ops/autonomy/test_gate_fx_cto_write_effect.py``.
"""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

GATE_REL = Path("ops/autonomy/coding_agent_binding_gate.py")
INVARIANTS_REL = Path("INVARIANTS.md")
MARKER = "<!-- CTO_NO_CODE_BY_EFFECT_V1 -->"
REQUIRED_FUNCTIONS = (
    "is_allowed_write",
    "cto_bash_write_decision",
    "stop_backstop_decision",
    "stop_main",
)
SEAM_PARAMETERS = ("session_role", "path")


def _calls(node: ast.AST) -> set[str]:
    names: set[str] = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Call) and isinstance(child.func, ast.Name):
            names.add(child.func.id)
    return names


def _bash_branch_calls(evaluate: ast.FunctionDef) -> set[str]:
    """Calls made inside ``if tool_name == "Bash":`` in ``evaluate``."""
    for node in ast.walk(evaluate):
        if (
            isinstance(node, ast.If)
            and isinstance(node.test, ast.Compare)
            and isinstance(node.test.left, ast.Name)
            and node.test.left.id == "tool_name"
            and any(
                isinstance(c, ast.Constant) and c.value == "Bash" for c in node.test.comparators
            )
        ):
            return set().union(*(_calls(stmt) for stmt in node.body))
    return set()


def defects(root: Path) -> list[str]:
    found: list[str] = []
    invariants = root / INVARIANTS_REL
    if not invariants.is_file() or MARKER not in invariants.read_text(encoding="utf-8"):
        found.append(f"{INVARIANTS_REL}: missing the {MARKER} invariant section")
    gate = root / GATE_REL
    try:
        tree = ast.parse(gate.read_text(encoding="utf-8"))
    except (OSError, SyntaxError) as exc:
        return [*found, f"{GATE_REL}: unreadable ({exc})"]
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    for name in REQUIRED_FUNCTIONS:
        if name not in functions:
            found.append(f"{GATE_REL}: {name}() is missing")
    seam = functions.get("is_allowed_write")
    if seam is not None:
        params = [arg.arg for arg in seam.args.args]
        if tuple(params[: len(SEAM_PARAMETERS)]) != SEAM_PARAMETERS:
            found.append(
                f"{GATE_REL}: is_allowed_write must take ({', '.join(SEAM_PARAMETERS)}) first, "
                f"got {params}"
            )
    evaluate = functions.get("evaluate")
    if evaluate is None:
        found.append(f"{GATE_REL}: evaluate() is missing")
    elif "cto_bash_write_decision" not in _bash_branch_calls(evaluate):
        found.append(
            f"{GATE_REL}: evaluate() no longer judges a Bash command's write targets "
            "(cto_bash_write_decision is not called on the Bash branch)"
        )
    decision = functions.get("cto_bash_write_decision")
    if decision is not None and "is_allowed_write" not in _calls(decision):
        found.append(f"{GATE_REL}: cto_bash_write_decision does not ask is_allowed_write")
    backstop = functions.get("out_of_scope_changes")
    if backstop is None or "is_allowed_write" not in _calls(backstop):
        found.append(f"{GATE_REL}: the Stop backstop does not ask is_allowed_write")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args(argv)
    problems = defects(args.root)
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    if problems:
        return 1
    print("PASS: the CTO no-code rule is judged by effect (CTO_NO_CODE_BY_EFFECT_V1)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
