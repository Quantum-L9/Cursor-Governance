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
  standard library that only compute on what they are given;
* an attribute whose name is in ``ATTRIBUTES`` or is one that a class of the suite defines.

State is not followed at all. Where a suite sets an attribute of anything but ``self`` in
``__init__``, fills a table or calls a function when it is imported, nothing in it is certain.
Annotations run at import like other code. Two things are excepted: a witness is registered under a
written name, and a decorator does it that only stores its function under its first argument.
"""

from __future__ import annotations

import ast
import builtins
import importlib
from collections.abc import Iterable, Iterator
from types import (
    CodeType,
    CoroutineType,
    FrameType,
    FunctionType,
    GeneratorType,
    MethodType,
    ModuleType,
    TracebackType,
)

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
# What may be read from a value: the methods of plain data and a few names of dates and matches.
PLAIN = (str, bytes, int, float, list, tuple, dict, set, frozenset)
ATTRIBUTES = frozenset(n for kind in PLAIN for n in dir(kind) if not n.startswith("_")) | frozenset(
    "args data date day days group groups hour isoformat minute month now second seconds strftime "
    "strptime time today total_seconds year".split()
)
# Names that lead from a value back to the code or the module it comes from.
RUNNING = (CodeType, CoroutineType, FrameType, FunctionType, GeneratorType, MethodType)
LEADS_BACK = frozenset(n for kind in (*RUNNING, ModuleType, TracebackType, type) for n in dir(kind))
# Methods of a class that only answer what is asked of one object. Python calls others by itself.
ORDINARY = frozenset(
    f"__{n}__"
    for n in "init repr str bytes len iter next contains getitem bool hash eq ne lt le gt ge add sub "
    "mul neg abs int float index".split()
)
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
WRITTEN = (
    ast.Assign | ast.Expr | ast.Assert | ast.Return | ast.Pass | ast.If | ast.BoolOp | ast.BinOp
    | ast.UnaryOp | ast.Compare | ast.IfExp | ast.Constant | ast.Dict | ast.Set | ast.List
    | ast.Tuple | ast.Name | PARTS
)  # fmt: skip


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
    """Every node below, without annotations, which ``plainly_annotated`` and ``at_import`` read."""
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
            waiting += annotations(node)
        else:
            waiting += ast.iter_child_nodes(node)


def annotations(node: ast.AST) -> list[ast.AST]:
    found = [getattr(part, "annotation", None) for part in ast.walk(node)]
    found += [getattr(part, "returns", None) for part in ast.walk(node)]
    return [part for part in found if isinstance(part, ast.AST)]


def runs_nothing(node: ast.AST) -> bool:
    """Certain without following anything: only values that are written out stand in the function."""
    written = {
        target.id
        for part in ast.walk(node)
        if isinstance(part, ast.Assign) and literal(part.value)
        for target in part.targets
        if isinstance(target, ast.Name)
    }
    for part in ast.walk(node):
        if isinstance(part, ast.Name):
            if part.id not in written:
                return False
        elif isinstance(part, ast.Assign):
            if not literal(part.value) or not all(isinstance(t, ast.Name) for t in part.targets):
                return False
        elif part is not node and not isinstance(part, WRITTEN):
            return False
    return isinstance(node, ast.FunctionDef | ast.Lambda)


def literal(node: ast.AST) -> bool:
    return not any(isinstance(n, ast.Name) or not isinstance(n, WRITTEN) for n in ast.walk(node))


def registers(node: ast.AST, registry: str) -> bool:
    """A decorator that stores its function under its first argument, and nothing else."""

    def body(function: ast.FunctionDef) -> list[ast.stmt]:
        said = function.body
        return said[1:] if isinstance(said[0], ast.Expr) and fixed(said[0].value) else said

    def takes_one(function: ast.AST) -> bool:
        if not isinstance(function, ast.FunctionDef) or function.decorator_list:
            return False
        given = function.args
        more = [*given.posonlyargs, *given.kwonlyargs, *given.defaults, given.vararg, given.kwarg]
        return len(given.args) == 1 and not any(more)

    if not isinstance(node, ast.FunctionDef) or not takes_one(node) or len(body(node)) != 2:
        return False
    keep, back = body(node)
    if not isinstance(keep, ast.FunctionDef) or not takes_one(keep) or len(body(keep)) != 2:
        return False
    store, same = body(keep)
    name, function = node.args.args[0].arg, keep.args.args[0].arg
    if len({registry, name, function, keep.name}) != 4:
        return False
    wanted = f"{registry}[{name}] = {function}", f"return {function}", f"return {keep.name}"
    return (ast.unparse(store), ast.unparse(same), ast.unparse(back)) == wanted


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
        kinds = [
            n for tree in modules.values() for n in ast.walk(tree) if isinstance(n, ast.ClassDef)
        ]
        named = {n.name for kind in kinds for n in kind.body if isinstance(n, ast.FunctionDef)}
        for kind in kinds:
            stored = (n for n in ast.walk(kind) if not loads(n))
            named |= {n.attr if isinstance(n, ast.Attribute) else n.id for n in stored
                      if isinstance(n, ast.Attribute | ast.Name)}  # fmt: skip
        self.readable = ATTRIBUTES | (named - LEADS_BACK)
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
        registrars = {
            name: ways[0]
            for name, ways in self.bound[self.home].items()
            if len(ways) == 1 and registers(ways[0], self.registry)
        }
        allowed = {id(n) for way in registrars.values() for n in ast.walk(way)}
        for module, tree in self.modules.items():
            selves = {
                id(part)
                for kind in ast.walk(tree)
                if isinstance(kind, ast.ClassDef)
                for method in kind.body
                if isinstance(method, ast.FunctionDef) and method.name == "__init__"
                if method.args.args
                for part in ast.walk(method)
                if isinstance(part, ast.Attribute)
                and isinstance(part.value, ast.Name)
                and part.value.id == "self" == method.args.args[0].arg
            }
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and node.id in SETS_STATE:
                    raise NotCertain(f"{module} uses {node.id}")
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                    if node.name.startswith("__") and node.name not in ORDINARY:
                        raise NotCertain(f"{module} defines {node.name}, which Python calls itself")
                # The table behind a module or a class, and the table of all modules. A direct
                # __init__ could set the attributes of something else.
                if isinstance(node, ast.Attribute) and node.attr in (
                    "__dict__",
                    "__init__",
                    "modules",
                ):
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
            stated = {id(n.value) for n in ast.walk(tree) if id(n) in named}  # type: ignore[attr-defined]
            for node in tree.body:
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                    for mark in node.decorator_list:
                        called = mark.func if isinstance(mark, ast.Call) else mark
                        known = module == self.home and isinstance(called, ast.Name)
                        if not known or called.id not in registrars:  # type: ignore[attr-defined]
                            raise NotCertain(f"{node.name} in {module} is decorated")
                        arguments = mark.args if isinstance(mark, ast.Call) else []
                        if len(arguments) != 1 or not isinstance(arguments[0], ast.Constant):
                            raise NotCertain(
                                "a witness is registered under a name that is computed"
                            )
                        marks.add(id(mark))
                        stated.add(id(called))
            watched = {self.registry, *registrars} if module == self.home else set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and node.id in watched and loads(node):
                    if id(node) not in stated | allowed:
                        raise NotCertain(f"{module} uses {node.id} for something else")
            for node in at_import(tree.body):
                if isinstance(node, ast.Subscript) and not loads(node):
                    self.only_registered(module, node)
                    if id(node) not in named:
                        raise NotCertain("a witness is registered under a name that is computed")
                elif isinstance(node, ast.Call) and id(node) not in marks:
                    raise NotCertain(f"{module} calls {ast.unparse(node.func)} when it is imported")
                elif isinstance(node, ast.FunctionDef | ast.ClassDef | ast.AsyncFunctionDef):
                    if any(id(mark) not in marks for mark in node.decorator_list):
                        raise NotCertain(f"{node.name} in {module} is decorated")

    def only_registered(self, module: str, node: ast.Subscript) -> None:
        base = node.value
        if not (isinstance(base, ast.Name) and (module, base.id) == (self.home, self.registry)):
            raise NotCertain(f"{module} fills a table when it is imported")

    # ── the forms ────────────────────────────────────────────────────────────────────────────────

    def witness(self, node: ast.AST) -> None:
        """The registered function itself, which alone may carry its registration."""
        if self.changed:
            raise NotCertain(self.changed)
        self.seen = set()
        if isinstance(node, ast.Name):
            self.name(self.home, node.id, None)
        elif isinstance(node, ast.FunctionDef | ast.Lambda):
            if len(self.bound[self.home].get(getattr(node, "name", ""), [])) > 1:
                raise NotCertain("its name is bound more than once")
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
            inner = f"{origin}.{wanted}"
            ways = self.bound.get(origin, {}).get(wanted, []) if inner in self.modules else []
            if origin in self.everything or any(
                not self.is_import_of(w, origin, inner) for w in ways
            ):
                raise NotCertain(f"{inner} is a file, and {origin} gives that name to something")
            if inner in self.modules:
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

    def is_import_of(self, node: ast.AST, module: str, wanted: str) -> bool:
        """``from . import x`` in a package, which gives the file x its own name."""
        if not isinstance(node, ast.ImportFrom):
            return False
        origin = imported_from(node, module, module in self.packages)
        short = wanted.rpartition(".")[2]
        return f"{origin}.{short}" == wanted and any(
            a.name == short and a.asname in (None, short) for a in node.names
        )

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
        for note in annotations(node):
            if any(isinstance(n, ast.Call | ast.NamedExpr | ast.Await) for n in ast.walk(note)):
                raise NotCertain("an annotation runs code")
        arguments = [n.args for n in inside([node]) if isinstance(n, ast.FunctionDef | ast.Lambda)]
        for given in arguments:
            if not all(map(fixed, filter(None, [*given.defaults, *given.kw_defaults]))):
                raise NotCertain("a default of a function can change")
        for part in inside([node]):
            if isinstance(part, ast.FunctionDef) and part is not node and part.decorator_list:
                raise NotCertain(f"{part.name} is decorated")
            if not isinstance(part, STATEMENTS | EXPRESSIONS | PARTS):
                raise NotCertain(f"{type(part).__name__.lower()} is not on the list")
            if isinstance(part, ast.Attribute) and not self.may_read(module, part, own):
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

    def may_read(self, module: str, part: ast.Attribute, own: set[str]) -> bool:
        """A name on the written list, or one of a module or class that an import on the list gives."""
        if part.attr.startswith("_"):
            return False
        if part.attr in self.readable:
            return True
        base = part.value
        if not isinstance(base, ast.Name) or base.id in own:
            return False
        ways = self.bound[module].get(base.id, [])
        if len(ways) != 1 or not isinstance(ways[0], ast.Import | ast.ImportFrom):
            return False
        node = ways[0]
        alias = next(a for a in node.names if (a.asname or a.name.partition(".")[0]) == base.id)
        if isinstance(node, ast.Import):
            return True  # a module, and what is read of it is followed or refused by its name
        origin = imported_from(node, module, module in self.packages)
        if f"{origin}.{alias.name}" in self.modules:
            return True
        found = None
        if origin in COMPUTES and origin not in self.modules:
            found = getattr(importlib.import_module(origin), alias.name, None)
        return isinstance(found, type) and hasattr(found, part.attr) and part.attr not in LEADS_BACK
