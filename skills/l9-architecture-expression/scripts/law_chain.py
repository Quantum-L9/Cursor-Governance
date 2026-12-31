#!/usr/bin/env python3
"""Follow each law to the witness that names it, and each witness to the operation it runs.

Three things are easily taken for one another. A law can have a witness; the witness can run a
real operation; and the witness can have run. Only a receipt says the last, and its owner,
l9-conformance, decides whether a receipt is one:

  law_chain.py CONFORMANCE_ROOT RECEIPT     ask that checkout's own validator, print its answer

A witness is a fixture case, which states its operation, or a function of the product's own
suite, which is code. That code is read and never run. What it shows is a lower bound: a name of
an operation in code that also uses the product's package. The compiler decides whether a named
witness is registered, and that is not repeated here.
"""

from __future__ import annotations

import ast
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml
from declared_symbols import entries, table

NOT_RUN = "not_run"
RECEIPT_FILES = {"conformance_ir": "conformance-ir.json", "fixture_ir": "fixture-ir.json"}


class Suite:
    """The declared witness functions of a product, read from their source."""

    def __init__(self, source: Path, repository: dict[str, Any], operations: set[str]) -> None:
        self.operations = operations
        structure = table(repository, "repository_structure")
        module, _, self.registry = str(structure.get("conformance_witnesses") or "").partition(":")
        packaging = table(repository, "packaging")
        self.packages = {str(packaging.get("import_package") or "\0")}
        self.modules: dict[str, ast.Module] = {}
        self.functions: dict[str, ast.AST] = {}
        roots = structure.get("conformance_harness_roots")
        for root in roots if isinstance(roots, list) and self.registry else ():
            folder = source / str(root)
            inside = folder.resolve().is_relative_to(source.resolve())
            if not inside or not (folder / f"{module}.py").is_file():
                continue
            for path in sorted(folder.glob("*.py")):
                try:
                    self.modules[path.stem] = ast.parse(path.read_bytes())
                except (SyntaxError, ValueError):
                    continue  # the compiler refuses a suite it cannot parse
            break
        self.home = module
        if module in self.modules:
            self.functions = dict(self.registered(self.modules[module]))

    def registered(self, module: ast.Module) -> Iterator[tuple[str, ast.AST]]:
        """Where each registered name keeps its function. Which names count, the compiler says."""

        def text(node: ast.AST | None) -> str | None:
            return (
                node.value
                if isinstance(node, ast.Constant) and isinstance(node.value, str)
                else None
            )

        for node in module.body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                for mark in node.decorator_list:
                    name = text(mark.args[0]) if isinstance(mark, ast.Call) and mark.args else None
                    if name:
                        yield name, node
            if not isinstance(node, ast.Assign | ast.AnnAssign) or node.value is None:
                continue
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Name) and target.id == self.registry:
                    if isinstance(node.value, ast.Dict):
                        for key, value in zip(node.value.keys, node.value.values, strict=True):
                            if text(key):
                                yield str(text(key)), value
                elif isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name):
                    if target.value.id == self.registry and text(target.slice):
                        yield str(text(target.slice)), node.value

    def shows(self, name: str) -> dict[str, Any] | None:
        """The operations a witness's code names, and whether it uses the product at all."""
        start = self.functions.get(name)
        if start is None:
            return None
        words: set[str] = set()
        uses = False
        waiting, seen = [(self.home, start)], set()
        while waiting:
            module, node = waiting.pop()
            if id(node) in seen:
                continue
            seen.add(id(node))
            imported, defined = self.scope(module)
            for part in ast.walk(node):
                if isinstance(part, ast.Constant) and isinstance(part.value, str):
                    words.add(part.value)
                    uses = uses or part.value.partition(".")[0] in self.packages
                elif isinstance(part, ast.Attribute):
                    words.add(part.attr)
                elif isinstance(part, ast.Import | ast.ImportFrom):
                    uses = uses or bool(self.packages & set(self.origins(part).values()))
                elif isinstance(part, ast.Name):
                    if part.id in defined:
                        waiting.append((module, defined[part.id]))
                    elif part.id in imported:
                        origin, original = imported[part.id]
                        if origin.partition(".")[0] in self.packages:
                            uses = True
                            words.add(original)
                        elif origin in self.modules:
                            waiting += self.reach(origin, original)
        shown = sorted(self.operations & words) if uses else []
        return {"operations": shown, "uses_product": uses}

    def reach(self, module: str, name: str) -> list[tuple[str, ast.AST]]:
        """A name another module of the suite defines, or that whole module when it is imported."""
        _, defined = self.scope(module)
        if name in defined:
            return [(module, defined[name])]
        return [(module, self.modules[module])] if name == module else []

    @staticmethod
    def origins(node: ast.Import | ast.ImportFrom) -> dict[str, str]:
        if isinstance(node, ast.ImportFrom):
            top = (node.module or "").partition(".")[0]
            return {alias.asname or alias.name: top for alias in node.names}
        return {
            (a.asname or a.name).partition(".")[0]: a.name.partition(".")[0] for a in node.names
        }

    def scope(self, module: str) -> tuple[dict[str, tuple[str, str]], dict[str, ast.AST]]:
        """What a module of the suite imports, as (module, name), and what it defines itself."""
        imported: dict[str, tuple[str, str]] = {}
        defined: dict[str, ast.AST] = {}
        for node in self.modules[module].body:
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    imported[alias.asname or alias.name] = (node.module or "", alias.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    name = alias.asname or alias.name.partition(".")[0]
                    imported[name] = (alias.name, alias.name)
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                defined[node.name] = node
            elif isinstance(node, ast.Assign):
                defined.update({t.id: node.value for t in node.targets if isinstance(t, ast.Name)})
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                if node.value is not None:
                    defined[node.target.id] = node.value
        return imported, defined


def leaves(node: Any) -> Iterator[Any]:
    """Every scalar below a node."""
    if isinstance(node, dict | list):
        for value in node.values() if isinstance(node, dict) else node:
            yield from leaves(value)
    else:
        yield node


def ran(stated: Any) -> set[str]:
    """The operations a case or an input states, never a value of that name inside a request."""
    steps = [table(stated), *entries(table(stated).get("steps"))]
    return {step["operation"] for step in steps if isinstance(step.get("operation"), str)}


class Laws:
    """The laws a pack declares, each with its witnesses and what is known of them."""

    def __init__(
        self,
        documents: dict[str, Any],
        source: Path,
        repository: dict[str, Any],
        operations: set[str],
    ) -> None:
        self.operations = operations
        self.helpers: set[str] = set()
        self.suite = Suite(source, repository, operations)
        self.laws: dict[str, dict[str, Any]] = {}
        self.witnesses: dict[str, dict[str, Any]] = {}
        for path, document in documents.items():
            for law in entries(table(document).get("invariants")):
                self.law(law.get("id"), law.get("verification_class"))
            for law in entries(table(document).get("law_index")):
                self.law(law.get("law_ref"), law.get("verification_class"))
            # Set up and controlled by the harness, and no operation of the product.
            surface = table(document, "interface_surface")
            for group in ("setup_ports", "harness_controls", "harness_observations"):
                self.helpers.update(v for v in leaves(surface.get(group)) if isinstance(v, str))
            for case in entries(table(document).get("fixture_cases")):
                laws = case.get("source_law_refs")
                asked = ran(case.get("when")) if case.get("disposition") != "unresolved" else set()
                self.witness(path, case, "fixture_case", laws, asked)
            for case in entries(table(document).get("witnesses")):
                self.witness(path, case, *self.kind(case))

    def law(self, ref: Any, kind: Any) -> None:
        if isinstance(ref, str):
            self.laws.setdefault(ref, {"law": ref, "verification_class": kind})

    def kind(self, case: dict[str, Any]) -> tuple[str, Any, set[str] | None]:
        if {"input", "expected"} & set(case):
            return "declared_witness", case.get("cites"), ran(case.get("input"))
        return "suite_function", case.get("cites"), None

    def witness(
        self, path: str, case: dict[str, Any], kind: str, laws: Any, asked: set[str] | None
    ) -> None:
        ident = str(case.get("id"))
        found: dict[str, Any] = {"witness": ident, "kind": kind, "declared_in": path}
        found["laws"] = [str(law) for law in laws] if isinstance(laws, list) else []
        if asked is None:
            shown = self.suite.shows(ident)
            found["operations"] = shown["operations"] if shown else []
            found["uses_product"] = shown["uses_product"] if shown else None
        else:
            found["operations"] = sorted(asked)
        found["execution"] = NOT_RUN
        self.witnesses[ident] = found

    def problems(self) -> Iterator[tuple[str, str, str]]:
        """(code, the document, what is wrong) for a witness that can prove nothing."""
        for found in self.witnesses.values():
            ident, path = found["witness"], found["declared_in"]
            absent = sorted(set(found["operations"]) - self.operations - self.helpers)
            if absent and self.operations:
                yield (
                    "WITNESS_OPERATION_UNKNOWN",
                    path,
                    f"witness {ident} runs {', '.join(absent)}, which no interface entry declares",
                )
            elif found.get("uses_product") is False:
                yield (
                    "WITNESS_RUNS_NO_OPERATION",
                    path,
                    f"witness {ident} is code that never uses the product's package, so "
                    f"{', '.join(found['laws']) or 'the law it is for'} has a witness in name only",
                )

    def executed(self, verdicts: dict[str, str]) -> None:
        for ident, found in self.witnesses.items():
            found["execution"] = verdicts.get(ident, NOT_RUN)

    def record(self, receipt: dict[str, Any]) -> dict[str, Any]:
        by_law: dict[str, list[dict[str, Any]]] = {ref: [] for ref in self.laws}
        for found in self.witnesses.values():
            for ref in found["laws"]:
                by_law.setdefault(ref, []).append(found)
        kept = ("witness", "kind", "operations", "uses_product", "execution")
        chain = [
            {
                **self.laws.get(ref, {"law": ref, "verification_class": None}),
                "state": self.state(witnesses),
                "witnesses": [{k: w[k] for k in kept if k in w} for w in witnesses],
            }
            for ref, witnesses in sorted(by_law.items())
        ]
        return {"receipt": receipt, "laws": chain}

    def state(self, witnesses: list[dict[str, Any]]) -> str:
        """The least any of its witnesses reached, because each shows a part of the law."""
        if not witnesses:
            return "no_witness"
        said = {w["execution"] for w in witnesses}
        if said - {"pass", NOT_RUN}:
            return "failed"
        if NOT_RUN not in said:
            return "passed"
        named = [w for w in witnesses if w["operations"] or w.get("uses_product")]
        return NOT_RUN if named else "in_name_only"


def bound(receipt: dict[str, Any], product: Any, files: dict[str, str]) -> str | None:
    """Why a receipt is about something else than this pack, or None when it is about it."""
    if not files:
        return "the compiler built no conformance closure here to compare it with"
    named = table(receipt, "exact_subject_ref").get("product_ref")
    if named != product:
        return f"it is about {named}"
    coordinates = table(receipt, "governing_coordinates")
    given = {name: table(coordinates, key).get("digest") for key, name in RECEIPT_FILES.items()}
    suite = entries(table(coordinates, "rendered_suite").get("files"))
    given |= {f"suite/{entry.get('path')}": entry.get("sha256") for entry in suite}
    differ = sorted(n for n in given.keys() | files.keys() if given.get(n) != files.get(n))
    return f"it was made for another {', '.join(differ[:3])}" if differ else None


def verdicts(receipt: dict[str, Any]) -> dict[str, str]:
    """Each case with its verdict; one that has two different ones is not passed."""
    found: dict[str, str] = {}
    for obligation in entries(table(receipt, "observation_or_outcome").get("obligations")):
        for case in entries(obligation.get("cases")):
            ident, verdict = str(case.get("case_id")), str(case.get("verdict"))
            found[ident] = verdict if found.get(ident, verdict) == verdict else "contradicted"
    return found


def main() -> int:
    root, path = sys.argv[1:]
    sys.path.insert(0, root)
    from l9_conformance import receipt as owner

    document = yaml.safe_load(Path(path).read_bytes())
    try:
        owner.verify_receipt(document)
        answer: dict[str, Any] = {"valid": True}
    except (owner.ReceiptInvalid, LookupError, TypeError, AttributeError) as exc:
        answer = {"valid": False, "reason": f"{type(exc).__name__}: {exc}"}
    answer["validator"] = str(Path(owner.__file__).resolve())
    print(json.dumps(answer))
    return 0


if __name__ == "__main__":
    sys.exit(main())
