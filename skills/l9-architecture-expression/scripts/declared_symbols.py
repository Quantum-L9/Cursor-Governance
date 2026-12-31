"""Whether the word ``unknown`` at one place is a declared symbol or an undecided question.

An outcome class, an effect state or a rights verdict may be called ``unknown``. That is a decided
name. The same word where nothing declares it says that nobody decided. Which one it is follows
from what declares the place, never from the word: the pinned authority's schema for the document,
an enumeration, a state machine, or the behavior contract that types a test value. Spelling counts,
so ``Unknown`` in a place that declares ``unknown`` is still an open question.

A place whose declaration cannot be found is not a symbol here, and stays a finding.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any

BEHAVIOR = "l9.behavior-contract/v1"
FIXTURES = "l9.fixture-ir/"
# Where a state machine names one of its own states: the block, then the key of one entry in it.
STATE_KEYS = {"transitions": {"from", "to", "state"}, "passes": {"from_state", "to_state"}}


def table(node: Any, *keys: str) -> dict[str, Any]:
    for key in keys:
        node = node.get(key) if isinstance(node, dict) else None
    return node if isinstance(node, dict) else {}


def entries(node: Any) -> list[dict[str, Any]]:
    return [e for e in node if isinstance(e, dict)] if isinstance(node, list) else []


def mappings(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from mappings(value)
    elif isinstance(node, list):
        for item in node:
            yield from mappings(item)


# Below these keywords of a JSON Schema stands data, not a declaration.
SCHEMA_DATA = {"const", "default", "examples"}


def enumeration(values: Any) -> bool:
    """A choice needs two members: a list that holds only ``Unknown`` decides nothing."""
    return isinstance(values, list) and len({str(v) for v in values}) > 1


def member(node: Any, part: str) -> Any:
    """The child one pointer token names. YAML keys need not be text."""
    if isinstance(node, list):
        return node[int(part)]
    return next(value for key, value in node.items() if str(key) == part)


class Symbols:
    """Every declaration in the pack and its pinned authority that can make a word a symbol."""

    def __init__(self, documents: Iterable[Any], ledgers: Iterable[Any]) -> None:
        self.schemas = {}
        for ledger in ledgers:
            governs = table(ledger, "properties", "schema").get("const")
            if isinstance(governs, str):
                self.schemas[governs] = ledger
        self.behaviors: dict[str, dict[str, Any]] = {}
        self.contracts: dict[str, dict[str, Any]] = {}
        self.requests: dict[str, str] = {}
        self.outcomes: set[tuple[str, str]] = set()
        for document in documents:
            if table(document).get("schema") == BEHAVIOR:
                self.behaviors[str(table(document, "operation").get("ref"))] = document
                for entry in mappings(document):
                    name = entry.get("outcome", entry.get("id"))
                    if isinstance(name, str) and isinstance(entry.get("class"), str):
                        self.outcomes.add((name, entry["class"]))
            for key in ("id", "$id"):
                if isinstance(table(document).get(key), str):
                    self.contracts[document[key]] = document
            for entry in entries(table(document, "interfaces").get("actions")):
                self.requests[str(entry.get("id"))] = str(entry.get("contract_ref"))

    def declares(self, document: Any, pointer: str, value: str) -> bool:
        """Whether something declares ``value`` as a symbol at ``pointer`` of ``document``."""
        parts = [p.replace("~1", "/").replace("~0", "~") for p in pointer.split("/")[1:]]
        above = [document]
        for part in parts[:-1]:
            above.append(member(above[-1], part))
        key, holder = parts[-1], above[-1]
        if key == "sym" and table(document).get("schema") == BEHAVIOR:
            return value in self.members(document, holder.get("sort"))
        if key == "class" and self.owned(document):
            name = holder.get("outcome", holder.get("id", parts[-2] if len(parts) > 1 else None))
            if isinstance(name, str) and (name, value) in self.outcomes:
                return True  # a product's own contract restates what the behavior contract declares
        return (
            self.choice(document, parts, above)
            or self.admitted(document, parts, value)
            or self.state(document, parts, value)
            or self.tested(document, parts, value)
        )

    def owned(self, document: Any) -> bool:
        """A contract the product owns: it names itself, and no schema of the authority governs it."""
        schema = str(table(document).get("schema"))
        named = any(isinstance(table(document).get(key), str) for key in ("id", "$id"))
        governed = schema in self.schemas or schema == BEHAVIOR or schema.startswith(FIXTURES)
        return named and not governed

    def choice(self, document: Any, parts: list[str], above: list[Any]) -> bool:
        """The value is a member of a list that the kind of document makes an enumeration.

        ``values`` and ``enum`` are ordinary words. They declare something in the ``enums`` of a
        behavior contract, under a typed field of a product's own contract, and in a JSON Schema.
        """
        if len(parts) < 2 or not isinstance(above[-1], list) or not enumeration(above[-1]):
            return False
        if table(document).get("schema") == BEHAVIOR:
            return len(parts) == 4 and (parts[0], parts[2]) == ("enums", "values")
        if parts[-2] == "enum" and isinstance(table(document).get("$schema"), str):
            return SCHEMA_DATA.isdisjoint(parts)
        typed = any(isinstance(table(above[-2]).get(key), str) for key in ("type", "sort"))
        return parts[-2] in ("enum", "values") and typed and self.owned(document)

    def admitted(self, document: Any, parts: list[str], value: str) -> bool:
        """The authority's schema for this document enumerates the value at this place."""
        node: Any = self.schemas.get(str(table(document).get("schema")))
        for part in parts:
            fields = table(node, "properties") or table(node, "fields")
            node = fields.get(part) if fields else table(node, "items")
        allowed = table(node).get("enum")
        return isinstance(allowed, list) and value in allowed

    @staticmethod
    def members(document: Any, sort: Any) -> list[Any]:
        """The values of an enum that a behavior contract declares."""
        for declared in entries(table(document).get("enums")):
            if declared.get("id") == sort and enumeration(declared.get("values")):
                return list(declared["values"])
        return []

    @staticmethod
    def state(document: Any, parts: list[str], value: str) -> bool:
        """The place names a state, and the document declares a state of exactly this name."""
        declared = table(document, "state_machine", "states") or table(document, "states")
        place = parts[1:] if parts[0] == "state_machine" else parts
        names_one = place == ["initial_state"] or (
            len(place) == 3
            and (place[0] == "terminal_states" or place[2] in STATE_KEYS.get(place[0], ()))
        )
        return names_one and len(declared) > 1 and value in declared

    def tested(self, document: Any, parts: list[str], value: str) -> bool:
        """A test sends or expects the value, and the operation's own contract enumerates it there."""
        if not str(table(document).get("schema")).startswith(FIXTURES):
            return False
        if parts[0] != "fixture_cases" or not isinstance(document["fixture_cases"], list):
            return False
        case = document["fixture_cases"][int(parts[1])]
        given, when, expect = (table(case, part) for part in ("given", "when", "expect"))
        groups = (given.get("steps"), when.get("steps"), expect.get("observations"))
        steps = {str(step.get("id")): step for group in groups for step in entries(group)}
        if parts[2:4] == ["expect", "assertions"]:
            if parts[5:] != ["operand"] or not isinstance(expect["assertions"], list):
                return False
            target = table(expect["assertions"][int(parts[4])], "target")
            step = steps.get(str(target.get("ref")), when)
            return self.answered(step.get("operation"), str(target.get("path")).split("."), value)
        if "request" not in parts:
            return False
        at = parts.index("request")
        holder = case
        for part in parts[2:at]:
            holder = member(holder, part)
        return self.sent(holder.get("operation"), parts[at + 1 :], value)

    def sent(self, operation: Any, path: list[str], value: str) -> bool:
        behavior = self.behaviors.get(str(operation))
        for declared in entries(table(behavior).get("inputs")):
            if declared.get("from") == "request" and declared.get("path") == path:
                return value in self.members(behavior, declared.get("sort"))
        node: Any = self.contracts.get(self.requests.get(str(operation), ""))
        for part in path:  # a contract that is a JSON Schema
            node = table(node, "properties").get(part)
        allowed = table(node).get("enum")
        return isinstance(allowed, list) and enumeration(allowed) and value in allowed

    def answered(self, operation: Any, path: list[str], value: str) -> bool:
        behavior = self.behaviors.get(str(operation))
        sorts = {
            f"input.{e.get('name')}": e.get("sort") for e in entries(table(behavior).get("inputs"))
        }
        for step in entries(table(behavior).get("steps")):
            derived = table(step, "derive")
            sorts[str(derived.get("name"))] = derived.get("sort")
        for outcome in entries(table(behavior).get("outcomes")):
            node: Any = outcome.get("result")
            for part in path:
                node = table(node, "record").get(part)
            sort = table(node).get("sort") if "sym" in table(node) else None
            sort = sort or sorts.get(str(table(node).get("var")))
            if value in self.members(behavior, sort):
                return True
        return False
