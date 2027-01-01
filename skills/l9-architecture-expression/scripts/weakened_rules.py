"""Would the pack's own test calls notice a weaker rule?

Each rule of a behavior contract is changed once, the compiler generates the operation from the
changed contract, and the pack's own cases are asked again. What they expect comes from the pack
and never from a contract. How an operation behaves, how a path is read and how a value compares
is the compiler's code; this module only changes documents and counts.

Only an operation that reads its request and nothing else can be asked here. One with a port needs
the product's own code behind it, which this skill never runs. It is named and counted as not
checked.

A change nobody noticed is no defect. It may make no difference at all, and where that follows from
the document alone it is listed apart with the reason. Everything else counts as not noticed.
"""

from __future__ import annotations

import copy
import importlib
import json
from collections.abc import Iterator
from typing import Any

# A comparison whose limit moves by one, and an equality turned around.
MOVED = {"lt": "le", "le": "lt", "gt": "ge", "ge": "gt", "eq": "ne", "ne": "eq"}
EDGES = ("lt", "le", "gt", "ge")
# The bound of one run. A contract costs by its length, so characters are counted and not contracts.
MAX_TEXT = 8_000_000
MAX_RUNS = 400_000  # cases asked in one run
REQUEST_ONLY = ["request"]
# A case reads what the product's own entry point gives back, and that code is not run here. It hands
# on the compiler's outcome with the value beside it or spread into it; the cases show which.
FORMS = ("value_beside_the_outcome", "value_spread_into_the_outcome")
# (place, what was changed, contracts that change it, of which the first valid one is asked, and why
# it makes no difference, or None)
Change = tuple[str, str, list[dict[str, Any]], str | None]


def at(document: Any, path: tuple[Any, ...]) -> Any:
    for step in path:
        document = document[step]
    return document


def pointer(path: tuple[Any, ...]) -> str:
    return "/" + "/".join(str(step).replace("~", "~0").replace("/", "~1") for step in path)


def replaced(document: dict[str, Any], path: tuple[Any, ...], value: Any) -> dict[str, Any]:
    made = copy.deepcopy(document)
    at(made, path[:-1])[path[-1]] = value
    return made


def without(document: dict[str, Any], path: tuple[Any, ...]) -> dict[str, Any]:
    made = copy.deepcopy(document)
    del at(made, path[:-1])[path[-1]]
    return made


def whole(document: dict[str, Any]) -> dict[str, Any]:
    """Without the outcomes that nothing selects any more: a valid contract holds none."""
    chosen = {document["invalid_input"]}
    waiting: list[Any] = [document["steps"], document["finish"], document["effects"]]
    while waiting:
        node = waiting.pop()
        if isinstance(node, dict):
            chosen |= {str(v) for k, v in node.items() if k == "outcome"}
            if isinstance(node.get("outcome_map"), dict):
                chosen |= {str(v) for v in node["outcome_map"].values()}
            waiting += node.values()
        elif isinstance(node, list):
            waiting += node
    return {**document, "outcomes": [o for o in document["outcomes"] if o["id"] in chosen]}


def operators(node: Any, path: tuple[Any, ...]) -> Iterator[tuple[tuple[Any, ...], dict[str, Any]]]:
    """Every operator below a node, with its place and the one it stands in."""
    if isinstance(node, dict):
        if isinstance(node.get("op"), str):
            yield path, node
        for key, value in node.items():
            yield from operators(value, (*path, key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from operators(value, (*path, index))


def no_difference(document: dict[str, Any], path: tuple[Any, ...]) -> str | None:
    """Why moving this comparison's limit cannot change an answer, where the text alone shows it."""
    node = at(document, path)
    if node["op"] not in EDGES or path[-2:] != ("args", 0):
        return None
    chooser = at(document, path[:-2])
    if chooser.get("op") == "ite" and sorted(map(text, chooser["args"][1:])) == sorted(
        map(text, node["args"])
    ):
        return "it chooses between the two values it compares, and at the limit they are equal"
    return None


def text(node: Any) -> str:
    return json.dumps(node, sort_keys=True)


def constants(node: Any, path: tuple[Any, ...]) -> Iterator[tuple[tuple[Any, ...], Any]]:
    """Every written value of a result, however deep it stands."""
    if isinstance(node, dict):
        if set(node) == {"const"}:
            yield (*path, "const"), node["const"]
            return
        for key, value in node.items():
            yield from constants(value, (*path, key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from constants(value, (*path, index))


def other(value: Any) -> Any:
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return value + 1
    return f"{value} changed" if isinstance(value, str) else "changed"


def ends(document: dict[str, Any], path: tuple[Any, ...]) -> Iterator[Change]:
    """The outcome a path ends in replaced by another one, of its own class where there is one."""
    kinds = {o["id"]: o["class"] for o in document["outcomes"]}
    here = at(document, path)
    others = sorted((e for e in kinds if e != here), key=lambda e: kinds[e] != kinds.get(here))
    made = [whole(replaced(document, path, into)) for into in others]
    if made:
        yield pointer(path), f"ends in another outcome than {here}", made, None


def changes(document: dict[str, Any]) -> Iterator[Change]:
    passed: list[str] = []
    yield from ends(document, ("invalid_input",))
    for number, step in enumerate(document["steps"]):
        here = ("steps", number)
        if "guard" in step:
            need = text(step["guard"]["require"])
            reason = None
            if need in passed:
                reason = "an earlier guard already required exactly this"
            passed.append(need)
            yield pointer(here), "guard removed", [whole(without(document, here))], reason
        for path in (("guard", "otherwise", "outcome"), ("derive", "undigestible", "outcome")):
            try:
                at(step, path)
            except KeyError:
                continue
            yield from ends(document, (*here, *path))
        for path, node in operators(step, here):
            if node["op"] in MOVED:
                into = MOVED[node["op"]]
                made = replaced(document, (*path, "op"), into)
                why = no_difference(document, path)
                yield pointer(path), f"{node['op']} became {into}", [made], why
            if node["op"] in ("and", "or") and len(node["args"]) > 1:
                for index in range(len(node["args"])):
                    place = (*path, "args", index)
                    rest = [a for i, a in enumerate(node["args"]) if i != index]
                    left = {**node, "args": rest} if len(rest) > 1 else rest[0]
                    yield pointer(place), "part removed", [replaced(document, path, left)], None
    for number, outcome in enumerate(document["outcomes"]):
        for path, value in constants(outcome["result"], ("outcomes", number, "result")):
            made = [replaced(document, path, other(value))]
            yield pointer(path), f"answers {other(value)!r}", made, None
        if isinstance(outcome.get("reason_code"), str):
            path = ("outcomes", number, "reason_code")
            made = [replaced(document, path, f"{outcome['reason_code']}_CHANGED")]
            yield pointer(path), "gives another reason_code", made, None


class Compiler:
    """The compiler's own code for an operation, for a path into an answer and for a verdict.

    It is imported only here, in the process that already speaks to the selected compiler.
    """

    def __init__(self, rules: dict[str, Any]) -> None:
        self.rules = rules
        passes = "l9_semantic_compiler.passes"
        self.behavior = importlib.import_module(f"{passes}.python_behavior")
        self.cases = importlib.import_module(f"{passes}.fixture_ir")
        self.judge = importlib.import_module(f"{passes}.behavior_contract")

    def operation(self, document: dict[str, Any]) -> Any:
        payload = self.behavior.lower_python_behavior(
            document,
            function="operation",
            product_ref="weakened",
            contract_ref="weakened",
            contract_digest="weakened",
        )
        space: dict[str, Any] = {"__name__": "generated"}
        source = self.behavior.render_python_behavior(payload)
        exec(compile(source, "<generated>", "exec", dont_inherit=True), space)  # noqa: S102
        return space["operation"]

    def first_valid(self, made: list[dict[str, Any]]) -> dict[str, Any]:
        """The first contract the compiler accepts. It renders one that breaks a rule as well, and a
        call would then fail for a reason that has nothing to do with the changed rule."""
        said = []
        for document in made:
            broken = self.judge.behavior_contract_violations(document, self.rules)
            if not broken:
                return document
            said.append(str(broken[0].record().get("rule")))
        raise ValueError(f"the changed contract breaks its schema's rule {said[0]}")

    def steps(self, case: dict[str, Any]) -> list[dict[str, Any]]:
        return [*(case["given"].get("steps") or []), *self.cases.when_steps(case["when"])]

    def filled(self, value: Any, answers: dict[str, Any]) -> Any:
        """A request with each reference to an earlier answer replaced by what it names."""
        if isinstance(value, dict):
            if set(value) == {"$from"}:
                ref = value["$from"]
                return self.cases.resolve_path(answers[ref["step"]], ref.get("path", ""))
            return {key: self.filled(inner, answers) for key, inner in value.items()}
        return [self.filled(v, answers) for v in value] if isinstance(value, list) else value

    def holds(self, case: dict[str, Any], operations: dict[str, Any], form: str) -> bool:
        """Whether every stated expectation of a case is met. Code that fails meets none."""
        answers: dict[str, Any] = {}
        for step in self.steps(case):
            answer = operations[step["operation"]](request=self.filled(step["request"], answers))
            given = {k: getattr(answer, k) for k in ("outcome", "outcome_class", "reason_code")}
            spread = form == FORMS[1] and isinstance(answer.value, dict)
            answers[step["id"]] = {**(answer.value if spread else {"value": answer.value}), **given}
            if "precondition" in step:
                held = self.cases.evaluate_precondition(step["precondition"], answers[step["id"]])
                if held != "hold":
                    return False
        group = [answers[step["id"]] for step in self.cases.when_steps(case["when"])]
        return all(
            self.cases.evaluate_assertion(assertion, answers, group) == "pass"
            for assertion in case["expect"]["assertions"]
        )


def asked(compiler: Any, contracts: dict[str, Any], cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Each operation with what its cases noticed, and everything that was not asked with the reason."""
    found: dict[str, Any] = {"operations": [], "not_checked": []}
    operations: dict[str, Any] = {}
    for surface, document in sorted(contracts.items()):
        reason = None
        if document is None:
            reason = "no behavior contract states what it does"
        elif document["ports"]:
            reason = "it calls a port, and only the product's own code can answer that"
        elif compiler.behavior.callable_parameters(document) != REQUEST_ONLY:
            reason = "it reads more than its request"
        if reason:
            found["not_checked"].append({"operation": surface, "reason": reason})
        else:
            operations[surface] = compiler.operation(document)
    left = {"text": MAX_TEXT, "runs": MAX_RUNS}
    for surface in operations:
        document = contracts[surface]
        own = [c for c in cases if surface in uses(compiler, c)]
        mixed = [c for c in own if not uses(compiler, c) <= set(operations)]
        usable = [c for c in own if uses(compiler, c) <= set(operations)]
        row = weakened(compiler, surface, document, usable, operations, left)
        if mixed:
            row["cases_not_used"] = sorted(c["id"] for c in mixed)
        found["operations"].append(row)
    found["every_change_was_noticed"] = (
        bool(operations)
        and not found["not_checked"]
        and all(
            row["state"] == "checked"
            and not row["not_noticed"]
            and not row["not_built"]
            and not row["not_asked"]
            and not row.get("cases_not_used")
            for row in found["operations"]
        )
    )
    return found


def uses(compiler: Any, case: dict[str, Any]) -> set[str]:
    return {str(step.get("operation")) for step in compiler.steps(case)}


def weakened(
    compiler: Any,
    surface: str,
    document: dict[str, Any],
    cases: list[dict[str, Any]],
    operations: dict[str, Any],
    left: dict[str, int],
) -> dict[str, Any]:
    row: dict[str, Any] = {"operation": surface, "cases": len(cases)}
    if not cases:
        return {**row, "state": "void", "reason": "no case asks it without a port"}
    failed = {
        form: [c["id"] for c in cases if not answered(compiler, c, operations, form)]
        for form in FORMS
    }
    form = min(FORMS, key=lambda name: len(failed[name]))
    wrong = failed[form]
    if wrong:
        reason = "the unchanged contract does not give what these cases expect"
        return {**row, "state": "void", "reason": reason, "cases_that_fail": wrong[:20]}
    row.update(state="checked", answers_read_as=form, changes=0, noticed=0)
    row.update(not_noticed=[], no_difference=[], not_built=[], not_asked=0)
    size = len(text(document))
    for place, what, made, proof in changes(document):
        row["changes"] += 1
        shown = {"pointer": place, "change": what}
        if proof:
            row["no_difference"].append({**shown, "proof": proof})
            continue
        if left["text"] <= 0 or left["runs"] <= 0:
            row["not_asked"] += 1
            continue
        left["text"] -= size
        try:
            changed = {**operations, surface: compiler.operation(compiler.first_valid(made))}
        except Exception as exc:  # whatever refuses it, this change says nothing about the cases
            row["not_built"].append({**shown, "reason": f"{type(exc).__name__}: {exc}"[:200]})
            continue
        for case in cases:
            left["runs"] -= 1
            if not answered(compiler, case, changed, form):
                row["noticed"] += 1
                break
        else:
            row["not_noticed"].append(shown)
    return row


def answered(compiler: Any, case: dict[str, Any], operations: dict[str, Any], form: str) -> bool:
    try:
        return bool(compiler.holds(case, operations, form))
    except Exception:  # an operation that fails gives no answer, so it is not the expected one
        return False
