"""Whether a witness certainly never uses the product: only code of a short, closed list of forms.

Code can hide what it runs in more ways than anybody can list. So nothing is listed that hides it.
Listed is the little that can be followed to its end, and everything else is *not certain*:

* a plain function: no decorator, defaults nothing can change, and a body of assignments,
  expressions, ``if``, ``for``, ``while``, ``assert``, ``raise``, ``return`` and ``pass``;
* a plain class: no decorator and no keyword, bases that are themselves on this list, and a body of
  plain functions and values nothing can change;
* a name that is bound once in its module to one of these, to a value nothing can change, or by an
  import of one of these from another module of the suite;
* names of a function's own, a few built-in functions, and functions of a few modules of the
  standard library that only compute on what they are given.

State is not followed at all. Where a suite sets an attribute of anything but ``self``, fills a table
or calls a function when it is imported, nothing in it is certain. Two things are excepted: a witness
is registered under a written name, and a decorator on this list does it.
"""

from __future__ import annotations

import ast
import builtins
import importlib
from collections.abc import Iterable, Iterator
from types import ModuleType

COMPUTES = frozenset(
    "base64 bisect collections copy datetime decimal fractions functools hashlib heapq itertools "
    "json math operator random re statistics string textwrap time unicodedata".split()
)
BUILT_IN = frozenset(
    "abs all any bool bytes chr dict divmod enumerate filter float frozenset hash int isinstance "
    "issubclass iter len list map max min next object ord pow print range repr reversed round set "
    "sorted str sum super tuple zip NotImplemented Ellipsis".split()
)
READS_BY_NAME = frozenset(("attrgetter", "methodcaller"))
SETS_STATE = frozenset("setattr delattr exec eval globals locals vars".split())
STATEMENTS = (
    ast.Assign | ast.AnnAssign | ast.AugAssign | ast.Expr | ast.If | ast.For | ast.While
    | ast.Assert | ast.Raise | ast.Return | ast.Pass | ast.Break | ast.Continue | ast.FunctionDef
)  # fmt: skip
EXPRESSIONS = (
    ast.BoolOp | ast.BinOp | ast.UnaryOp | ast.Compare | ast.IfExp | ast.Lambda | ast.Call
    | ast.Dict | ast.Set | ast.List | ast.Tuple | ast.ListComp | ast.SetComp | ast.DictComp
    | ast.GeneratorExp | ast.Constant | ast.JoinedStr | ast.FormattedValue | ast.Attribute
    | ast.Subscript | ast.Starred | ast.Slice | ast.Name
)  # fmt: skip
PARTS = (
    ast.arguments | ast.arg | ast.keyword | ast.comprehension | ast.expr_context | ast.boolop
    | ast.operator | ast.unaryop | ast.cmpop
)  # fmt: skip
Binding = tuple[str, ast.AST]


class NotCertain(Exception):
    """Something the witness reaches is not on the list. The text says what."""


def fixed(node: ast.AST | None) -> bool:
    """A value nothing can change afterwards."""
    if isinstance(node, ast.Tuple):
        return all(map(fixed, node.elts))
    if isinstance(node, ast.UnaryOp):
        return fixed(node.operand)
    return isinstance(node, ast.Constant)


def inside(nodes: Iterable[ast.AST]) -> Iterator[ast.AST]:
    """Every node below, without annotations: they are written for a reader and run nothing."""
    waiting = list(nodes)
    while waiting:
        node = waiting.pop()
        yield node
        for name, value in ast.iter_fields(node):
            if name not in ("annotation", "returns"):
                found = value if isinstance(value, list) else [value]
                waiting += [child for child in found if isinstance(child, ast.AST)]


def at_import(body: Iterable[ast.AST]) -> Iterator[ast.AST]:
    """What runs when a module is imported: everything but the bodies of its functions."""
    waiting = list(body)
    while waiting:
        node = waiting.pop()
        yield node
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda):
            marks = getattr(node, "decorator_list", [])
            waiting += [*marks, *filter(None, [*node.args.defaults, *node.args.kw_defaults])]
        else:
            waiting += ast.iter_child_nodes(node)


def own_names(node: ast.AST) -> set[str]:
    found = {n.id for n in inside([node]) if isinstance(n, ast.Name) and not loads(n)}
    found |= {n.arg for n in inside([node]) if isinstance(n, ast.arg)}
    nested = (n for n in inside([node]) if isinstance(n, ast.FunctionDef) and n is not node)
    return found | {n.name for n in nested}


def imported_from(node: ast.ImportFrom, module: str, package: bool) -> str:
    """The module an import names. A relative one starts at the package that holds the module."""
    above = module.split(".") if node.level else []
    up = node.level - package
    above = above[: len(above) - up] if up > 0 else above
    return ".".join([*above, *([node.module] if node.module else [])])


def loads(node: ast.AST) -> bool:
    return isinstance(getattr(node, "ctx", None), ast.Load)


def root(node: ast.AST) -> ast.AST:
    while isinstance(node, ast.Attribute | ast.Subscript):
        node = node.value
    return node


class Closed:
    """Follows one witness through the modules of its suite and raises at the first other form."""

    def __init__(
        self, modules: dict[str, ast.Module], packages: set[str], home: str, registry: str
    ) -> None:
        self.modules, self.packages = modules, packages
        self.home, self.registry = home, registry
        self.bound = {name: self.bindings(tree) for name, tree in modules.items()}
        self.seen: set[int] = set()
        self.everything = {
            name
            for name, tree in modules.items()
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.names[0].name == "*"
        }
        self.changed: str | None = None
        try:
            self.nothing_is_changed()
        except NotCertain as why:
            self.changed = str(why)

    @staticmethod
    def bindings(tree: ast.Module) -> dict[str, list[ast.AST]]:
        """Each name of a module with everything that binds it, in any way and on any branch."""
        found: dict[str, list[ast.AST]] = {}
        waiting: list[ast.AST] = list(tree.body)
        while waiting:
            node = waiting.pop()
            names: list[str] = []
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                names = [node.name]
            elif isinstance(node, ast.Import | ast.ImportFrom):
                names = [(a.asname or a.name.partition(".")[0]) for a in node.names]
            elif isinstance(node, ast.Assign) and all(
                isinstance(t, ast.Name) for t in node.targets
            ):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names = [node.target.id]
            else:
                if isinstance(node, ast.Name) and not loads(node):
                    names = [node.id]
                names += [
                    n for n in (getattr(node, "name", None), getattr(node, "rest", None)) if n
                ]
                waiting += ast.iter_child_nodes(node)
            for name in names:
                found.setdefault(name, []).append(node)
        for node in ast.walk(tree):
            if isinstance(node, ast.Global):
                for name in node.names:
                    found.setdefault(name, []).append(node)
        return found

    # ── the suite as a whole ─────────────────────────────────────────────────────────────────────

    def nothing_is_changed(self) -> None:
        """No module of the suite changes what this check takes for what it reads."""
        table = self.bound[self.home].get(self.registry, [])
        made = getattr(table[0], "value", None) if len(table) == 1 else None
        if not (isinstance(made, ast.Dict) and all(isinstance(k, ast.Constant) for k in made.keys)):
            raise NotCertain("the table of witnesses is not written out in one place")
        for module, tree in self.modules.items():
            selves = {
                id(part)
                for kind in ast.walk(tree)
                if isinstance(kind, ast.ClassDef)
                for method in kind.body
                if isinstance(method, ast.FunctionDef) and method.args.args
                for part in ast.walk(method)
                if isinstance(part, ast.Attribute)
                and isinstance(part.value, ast.Name)
                and part.value.id == "self" == method.args.args[0].arg
            }
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and node.id in SETS_STATE:
                    raise NotCertain(f"{module} uses {node.id}")
                # The table behind a module or a class, and the table of all modules.
                if isinstance(node, ast.Attribute) and node.attr in ("__dict__", "modules"):
                    raise NotCertain(f"{module} uses {node.attr}")
                if isinstance(node, ast.Attribute) and not loads(node) and id(node) not in selves:
                    raise NotCertain(f"{module} sets the attribute {node.attr} of something")
            named = {
                id(target)
                for node in tree.body
                if isinstance(node, ast.Assign)
                for target in node.targets
                if isinstance(target, ast.Subscript) and isinstance(target.slice, ast.Constant)
            }
            marks: set[int] = set()
            for node in at_import(tree.body):  # a decorator comes after what it decorates
                if isinstance(node, ast.Subscript) and not loads(node):
                    self.only_registered(module, node)
                    if id(node) not in named:
                        raise NotCertain("a witness is registered under a name that is computed")
                elif isinstance(node, ast.Call) and id(node) not in marks:
                    raise NotCertain(f"{module} calls {ast.unparse(node.func)} when it is imported")
                for mark in getattr(node, "decorator_list", []):
                    marks.add(id(mark))
                    self.decorates(module, mark.func if isinstance(mark, ast.Call) else mark)

    def only_registered(self, module: str, node: ast.Subscript) -> None:
        base = node.value
        if not (isinstance(base, ast.Name) and (module, base.id) == (self.home, self.registry)):
            raise NotCertain(f"{module} fills a table when it is imported")

    def decorates(self, module: str, called: ast.AST) -> None:
        if not isinstance(called, ast.Name):
            raise NotCertain(f"{module} calls {ast.unparse(called)} when it is imported")
        self.name(module, called.id, None)

    # ── the forms ────────────────────────────────────────────────────────────────────────────────

    def witness(self, node: ast.AST) -> None:
        """The registered function itself, which alone may carry its registration."""
        if self.changed:
            raise NotCertain(self.changed)
        self.seen = set()
        if isinstance(node, ast.Name):
            self.name(self.home, node.id, None)
        elif isinstance(node, ast.FunctionDef | ast.Lambda):
            if any(True for _ in ast.iter_child_nodes(node.args)):
                raise NotCertain("whoever calls the witness decides what it gets")
            self.code(self.home, node)
        else:
            raise NotCertain("it is registered as something else than a plain function")

    def function(self, module: str, node: ast.FunctionDef) -> None:
        if node.decorator_list:
            raise NotCertain(f"{node.name} is decorated")
        self.code(module, node)

    def kind(self, module: str, node: ast.ClassDef) -> None:
        if node.decorator_list or node.keywords:
            raise NotCertain(f"the class {node.name} is decorated or has a keyword")
        for base in node.bases:
            self.code(module, base)
        for part in node.body:
            if isinstance(part, ast.FunctionDef):
                self.function(module, part)
            elif not (
                isinstance(part, ast.Pass)
                or (isinstance(part, ast.Expr) and fixed(part.value))
                or (isinstance(part, ast.Assign | ast.AnnAssign) and fixed(part.value))
            ):
                raise NotCertain(f"the class {node.name} holds something that can change")

    def name(self, module: str, name: str, attribute: str | None) -> None:
        """What a name of a module stands for, or what its attribute does where it is a module."""
        ways = self.bound[module].get(name, [])
        if module in self.everything:
            raise NotCertain(f"{module} imports everything of another module")
        if len(ways) > 1:
            raise NotCertain(f"{name} is bound more than once in {module}")
        if not ways:
            known = getattr(builtins, name, None)
            error = isinstance(known, type) and issubclass(known, BaseException)
            if name not in BUILT_IN and not error:
                raise NotCertain(f"{name} is not on the list")
            return
        node = ways[0]
        if isinstance(node, ast.Import | ast.ImportFrom):
            self.imported(module, node, name, attribute)
        elif id(node) in self.seen:
            return
        elif isinstance(node, ast.FunctionDef):
            self.seen.add(id(node))
            self.function(module, node)
        elif isinstance(node, ast.ClassDef):
            self.seen.add(id(node))
            self.kind(module, node)
        elif not (isinstance(node, ast.Assign | ast.AnnAssign) and fixed(node.value)):
            raise NotCertain(f"{name} in {module} is a value that can change")

    def imported(
        self, module: str, node: ast.Import | ast.ImportFrom, name: str, attribute: str | None
    ) -> None:
        alias = next(a for a in node.names if (a.asname or a.name.partition(".")[0]) == name)
        if isinstance(node, ast.Import):
            if "." in alias.name:
                raise NotCertain(f"{alias.name} is not on the list")
            origin, wanted = alias.name, attribute
        else:
            origin = imported_from(node, module, module in self.packages)
            wanted = alias.name
            if f"{origin}.{wanted}" in self.modules:
                origin, wanted = f"{origin}.{wanted}", attribute
        if origin in self.modules:
            if wanted is None or wanted not in self.bound[origin]:
                raise NotCertain(f"{origin} is used as a whole")
            self.name(origin, wanted, None)
        elif origin in COMPUTES:
            found = getattr(importlib.import_module(origin), str(wanted), None)
            hidden = str(wanted).startswith("_") or wanted in READS_BY_NAME
            if wanted is None or found is None or hidden or isinstance(found, ModuleType):
                raise NotCertain(f"{origin} is used in a way that is not on the list")
        else:
            raise NotCertain(f"{origin} is not on the list")

    def code(self, module: str, node: ast.AST) -> None:
        """A function, a base of a class or the lambda of a witness: every node is on the list."""
        own = own_names(node)
        twice = own & (set(self.bound[module]) | (set(dir(builtins)) - BUILT_IN))
        if twice:
            raise NotCertain(f"{min(twice)} is a name of the function and of something else")
        marked = getattr(node, "decorator_list", [])
        spoken = {
            id(part.value): part.attr
            for part in inside([node])
            if isinstance(part, ast.Attribute) and isinstance(part.value, ast.Name)
        }
        filled = {
            id(part.value)
            for part in inside([node])
            if isinstance(part, ast.Subscript) and not loads(part)
        }
        arguments = [n.args for n in inside([node]) if isinstance(n, ast.FunctionDef | ast.Lambda)]
        for given in arguments:
            if not all(map(fixed, filter(None, [*given.defaults, *given.kw_defaults]))):
                raise NotCertain("a default of a function can change")
        for part in inside([node]):
            if isinstance(part, ast.FunctionDef) and part is not node and part.decorator_list:
                raise NotCertain(f"{part.name} is decorated")
            if not isinstance(part, STATEMENTS | EXPRESSIONS | PARTS):
                raise NotCertain(f"{type(part).__name__.lower()} is not on the list")
            if isinstance(part, ast.Attribute) and part.attr.startswith("__"):
                raise NotCertain(f"{part.attr} is not on the list")
            if isinstance(part, ast.Subscript) and not loads(part):
                base = root(part)
                ours = isinstance(base, ast.Name) and base.id in own
                if not ours:
                    self.only_registered(module, part)
            if isinstance(part, ast.Name) and part.id not in own:
                if (module, part.id) == (self.home, self.registry):
                    if id(part) not in filled:
                        raise NotCertain("it reads the table of witnesses")
                    continue
                self.name(module, part.id, spoken.get(id(part)))
        if marked and not isinstance(node, ast.FunctionDef):
            raise NotCertain("something else than a function is decorated")
