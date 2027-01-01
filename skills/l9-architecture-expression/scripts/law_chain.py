#!/usr/bin/env python3
"""Follow each law to the witness that names it, and each witness to the operation it runs.

Three things are easily taken for one another. A law can have a witness; the witness can run a
real operation; and the witness can have run. Only a receipt says the last, and its owner,
l9-conformance, decides whether a receipt is one:

  law_chain.py CONFORMANCE_ROOT RECEIPT     ask that checkout's own validator, print its answer

A witness is a fixture case, which states its operation, or a function of the product's own
suite, which is code. That code is read and never run. What it shows is a lower bound: a name of
an operation in code that also uses the product's package. Whether a witness certainly never uses
it is another question, and ``closed_code.py`` answers it. The compiler decides whether a named
witness is registered, and that is not repeated here.
"""

from __future__ import annotations

import ast
import builtins
import json
import re
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from closed_code import Closed, NotCertain, imported_from, runs_nothing
from declared_symbols import entries, table

NOT_RUN = "not_run"
RECEIPT_FILES = {"conformance_ir": "conformance-ir.json", "fixture_ir": "fixture-ir.json"}


# What a receipt says of a case when it ran and did not hold. Every other word but "pass" means
# that the case was not decided, and that is no failure.
FAILED = {"fail", "error", "contradicted"}


@dataclass(frozen=True)
class Scope:
    """Everything each top-level name of a module can stand for."""

    imported: dict[str, list[tuple[str, str]]]
    defined: dict[str, list[ast.AST]]
    stars: list[str]


def own_code(body: Iterable[ast.AST]) -> Iterator[ast.AST]:
    """Every node that runs with the module itself, so nothing inside a function or a class."""
    waiting = list(body)
    while waiting:
        node = waiting.pop(0)
        yield node
        inside = isinstance(
            node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef | ast.Lambda
        )
        if not inside:
            waiting = [*ast.iter_child_nodes(node), *waiting]


def bound_inside(node: ast.AST) -> set[str]:
    """Names that get their value inside this code, whose own source is therefore read here too."""
    found: set[str] = set()
    for part in ast.walk(node):
        if isinstance(part, ast.Name) and not isinstance(part.ctx, ast.Load):
            found.add(part.id)
        elif isinstance(part, ast.arg):
            found.add(part.arg)
        elif isinstance(part, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            found.add(part.name)
        elif isinstance(part, ast.ExceptHandler | ast.MatchAs | ast.MatchStar) and part.name:
            found.add(part.name)
        elif isinstance(part, ast.MatchMapping) and part.rest:
            found.add(part.rest)
    return found


class Suite:
    """The declared witness functions of a product, read from their source."""

    def __init__(self, source: Path, repository: dict[str, Any], operations: set[str]) -> None:
        self.operations = operations
        structure = table(repository, "repository_structure")
        module, _, self.registry = str(structure.get("conformance_witnesses") or "").partition(":")
        packaging = table(repository, "packaging")
        self.packages = {str(packaging.get("import_package") or "\0")}
        self.modules: dict[str, ast.Module] = {}
        self.folders: set[str] = set()
        self.functions: dict[str, ast.AST] = {}
        self.unread: list[str] = []
        self.closed: Closed | None = None
        self.scopes: dict[str, Scope] = {}
        roots = structure.get("conformance_harness_roots")
        for root in roots if isinstance(roots, list) and self.registry else ():
            folder = source / str(root)
            inside = folder.resolve().is_relative_to(source.resolve())
            if not inside or not (folder / f"{module}.py").is_file():
                continue
            for path in sorted(folder.rglob("*.py")):
                parts = path.relative_to(folder).with_suffix("").parts
                name = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
                if name in self.modules:
                    self.unread.append(name)  # a file and a folder of one name
                if parts[-1] == "__init__":
                    self.folders.add(name)
                try:
                    self.modules[name] = ast.parse(path.read_bytes())
                except (SyntaxError, ValueError):
                    self.unread.append(name)  # the compiler refuses a suite it cannot parse
            break
        self.home = module
        if module in self.modules:
            for name, node in self.registered(self.modules[module]):
                if name in self.functions:
                    self.unread.append(name)  # which of two functions counts is not decided here
                self.functions[name] = node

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
        """The operations a witness's code names, and whether it uses the product at all.

        ``uses_product`` is False only when ``closed_code.py`` followed everything the witness
        reaches. Otherwise it is None, and ``not_certain`` says at what it stopped. ``runs_nothing``
        needs no following at all: the function holds nothing but values that are written out.
        """
        start = self.functions.get(name)
        if start is None:
            return None
        words: set[str] = set()
        uses = False
        waiting: list[tuple[str, ast.AST]] = [(self.home, start)]
        seen: set[Any] = set()
        while waiting:
            module, node = waiting.pop()
            key = (module, node.id) if isinstance(node, ast.Name) else id(node)
            if key in seen:
                continue
            seen.add(key)
            named = isinstance(node, ast.Name)
            scope = self.scope(module)
            inner = {} if named else self.imports(ast.walk(node), module)
            local = set() if named or isinstance(node, ast.Module) else bound_inside(node)
            notes = {id(n.value) for n in ast.walk(node) if isinstance(n, ast.Expr)}
            for part in ast.walk(node):
                if isinstance(part, ast.Constant) and isinstance(part.value, str):
                    if id(part) in notes:
                        continue  # a docstring runs nothing
                    words.add(part.value)
                    # Started or imported by name: python -m <package>, import_module("<package>").
                    uses = uses or bool(self.packages & set(re.findall(r"\w+", part.value)))
                elif isinstance(part, ast.Attribute):
                    words.add(part.attr)
                if not isinstance(part, ast.Name) or (module, part.id) == (
                    self.home,
                    self.registry,
                ):
                    continue
                if part.id not in inner and part.id in scope.defined:
                    waiting += [(module, value) for value in scope.defined[part.id]]
                known = inner.get(part.id) or scope.imported.get(part.id) or []
                if not known and part.id not in scope.defined and part.id not in local:
                    if hasattr(builtins, part.id):
                        continue
                    known = [(origin, part.id) for origin in scope.stars]
                for origin, original in known:
                    top = origin.partition(".")[0]
                    if top in self.packages:
                        uses = True
                        words.add(original)
                    else:
                        waiting += self.reach(origin, original)
        if uses:
            return {"operations": sorted(self.operations & words), "uses_product": True}
        try:
            if self.unread:
                raise NotCertain(f"{self.unread[0]} cannot be read one way only")
            self.closed = self.closed or Closed(
                self.modules, self.folders, self.home, self.registry
            )
            self.closed.witness(start)
        except NotCertain as why:
            return {"operations": [], "uses_product": None, "not_certain": str(why)}
        found: dict[str, Any] = {"operations": [], "uses_product": False}
        if isinstance(start, ast.Name):  # the closed list allows one meaning for it only
            (start,) = self.closed.bound[self.home].get(start.id) or [start]
        # The closed list lets a decorator only store its function under the name of the witness.
        if isinstance(start, ast.FunctionDef):
            start = ast.FunctionDef(**{**vars(start), "decorator_list": []})
        return {**found, "runs_nothing": True} if runs_nothing(start) else found

    def reach(self, origin: str, name: str) -> list[tuple[str, ast.AST]]:
        """A name of another module of the suite, or that whole module where it is what is named."""
        module = f"{origin}.{name}" if f"{origin}.{name}" in self.modules else origin
        if module not in self.modules:
            return []
        if module != origin and origin in self.modules:
            # What a package binds comes before its file of that name, unless it binds that file.
            package = self.scope(origin)
            others = [e for e in package.imported.get(name, []) if e != (origin, name)]
            if name in package.defined or others or package.stars:
                given: list[tuple[str, ast.AST]] = [(origin, ast.Name(id=name, ctx=ast.Load()))]
                return [*given, (module, self.modules[module])] if package.stars else given
        scope = self.scope(module)
        if module == origin and (name in scope.defined or name in scope.imported or scope.stars):
            return [(module, ast.Name(id=name, ctx=ast.Load()))]
        return [(module, self.modules[module])]

    def imports(self, nodes: Iterable[ast.AST], module: str) -> dict[str, list[tuple[str, str]]]:
        """Each name these statements import, as every (module, name there) it can stand for."""
        found: dict[str, list[tuple[str, str]]] = {}
        for node in nodes:
            if isinstance(node, ast.ImportFrom):
                origin = self.origin(node, module)
                for alias in node.names:
                    if alias.name != "*":
                        found.setdefault(alias.asname or alias.name, []).append(
                            (origin, alias.name)
                        )
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    name = alias.asname or alias.name.partition(".")[0]
                    found.setdefault(name, []).append((alias.name, alias.name))
        return found

    def origin(self, node: ast.ImportFrom, module: str) -> str:
        return imported_from(node, module, module in self.folders)

    def scope(self, module: str) -> Scope:
        """What a module of the suite binds at its top level, on every branch and in every way."""
        if module in self.scopes:
            return self.scopes[module]
        tree = self.modules[module]
        nodes = list(own_code(tree.body))
        defined: dict[str, list[ast.AST]] = {}
        for node in nodes:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                defined.setdefault(node.name, []).append(node)
            elif isinstance(node, ast.stmt | ast.NamedExpr | ast.comprehension):
                for name, value in self.assigned(node):
                    defined.setdefault(name, []).append(value)
        imported = self.imports(nodes, module)
        stars = [
            self.origin(node, module)
            for node in nodes
            if isinstance(node, ast.ImportFrom) and node.names[0].name == "*"
        ]
        self.scopes[module] = Scope(imported, defined, stars)
        return self.scopes[module]

    @staticmethod
    def assigned(node: ast.AST) -> Iterator[tuple[str, ast.AST]]:
        """Each name a statement gives a value, with the code that value comes from."""
        pairs: list[tuple[ast.AST | None, ast.AST | None]] = []
        if isinstance(node, ast.Assign):
            pairs = [(target, node.value) for target in node.targets]
        elif isinstance(node, ast.AnnAssign | ast.AugAssign | ast.NamedExpr):
            pairs = [(node.target, node.value)]
        elif isinstance(node, ast.For | ast.AsyncFor | ast.comprehension):
            pairs = [(node.target, node.iter)]
        elif isinstance(node, ast.With | ast.AsyncWith):
            pairs = [(item.optional_vars, item.context_expr) for item in node.items]
        elif isinstance(node, ast.Match):
            for case in node.cases:
                yield from ((name, node.subject) for name in bound_inside(case.pattern))
        for target, value in pairs:
            for part in ast.walk(target) if target is not None and value is not None else ():
                if isinstance(part, ast.Name) and not isinstance(part.ctx, ast.Load):
                    yield part.id, value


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
        self.empty: set[str] = set()  # witnesses that hold no code at all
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
            self.empty |= {ident} if shown and shown.get("runs_nothing") else set()
            if shown and "not_certain" in shown:
                found["not_certain"] = shown["not_certain"]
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
            elif ident in self.empty:
                yield "WITNESS_RUNS_NO_OPERATION", path, self.in_name_only(found)

    @staticmethod
    def in_name_only(found: dict[str, Any]) -> str:
        return (
            f"witness {found['witness']} is code that never uses the product's package, so "
            f"{', '.join(found['laws']) or 'the law it is for'} has a witness in name only"
        )

    def without_the_product(self) -> Iterator[dict[str, Any]]:
        """Each witness no use of the product was found in, where only a reader can be certain."""
        for ident, found in self.witnesses.items():
            if "uses_product" not in found or found["uses_product"] or ident in self.empty:
                continue
            item = {"witness": ident, "laws": found["laws"]}
            if "not_certain" in found:
                text = f"no use of the product's package was found in witness {ident}"
                yield {**item, "detail": text, "reason": found["not_certain"]}
            elif found["uses_product"] is False:
                reason = "nothing it reaches uses the product, as far as its source can be read"
                yield {**item, "detail": self.in_name_only(found), "reason": reason}

    def executed(self, verdicts: dict[str, str]) -> None:
        for ident, found in self.witnesses.items():
            found["execution"] = verdicts.get(ident, NOT_RUN)

    def record(self, receipt: dict[str, Any]) -> dict[str, Any]:
        by_law: dict[str, list[dict[str, Any]]] = {ref: [] for ref in self.laws}
        for found in self.witnesses.values():
            for ref in found["laws"]:
                by_law.setdefault(ref, []).append(found)
        kept = ("witness", "kind", "operations", "uses_product", "not_certain", "execution")
        chain = [
            {
                **self.laws.get(ref, {"law": ref, "verification_class": None}),
                "state": self.state(witnesses),
                "witnesses": [{k: w[k] for k in kept if k in w} for w in witnesses],
            }
            for ref, witnesses in sorted(by_law.items())
        ]
        empty = [
            w["witness"]
            for w in self.witnesses.values()
            if w.get("uses_product") is False and w["execution"] != NOT_RUN
        ]
        if empty:
            receipt = {**receipt, "ran_without_the_product": sorted(empty)}
        return {"receipt": receipt, "laws": chain}

    def state(self, witnesses: list[dict[str, Any]]) -> str:
        """What its witnesses show and, only then, what a receipt adds to it.

        One that never uses the product shows nothing, run or not. Of the others the least that any
        of them reached counts, because each shows a part of the law.
        """
        if not witnesses:
            return "no_witness"
        real = [w for w in witnesses if w.get("uses_product", True) is not False]
        if not real:
            return "in_name_only"
        said = {w["execution"] for w in real}
        if said & FAILED:
            return "failed"
        if said != {"pass"}:
            return NOT_RUN
        seen = any(w.get("uses_product", True) for w in real)
        return "passed" if seen else "passed_unseen"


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
