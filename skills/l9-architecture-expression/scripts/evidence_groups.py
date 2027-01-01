"""The values whose words no evidence says, grouped so that a person can read them.

One test call holds a dozen values, and a claim that says "cases as written" stands behind each. In a
list a real decision among them is not found again. So two things are told apart:

* *test data*: a value in a test call that a law explains. Its case cites laws that the pack
  declares, and a contract or such a law names the field the value stands in;
* everything else, a value of a test call that no cited law explains included. Somebody decided it,
  and a reader has to compare it with the claim.

Rows are grouped by claim and file. No row is dropped: every group says how many it has and how to
find them. This compares names. Whether a law really is about the value, only a reader sees.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from typing import Any

from declared_symbols import FIXTURES, entries, table

SHOWN = 3  # examples per group
WHERE = "the lines of the .rows.jsonl file that --out writes beside the report"
NOT_CONTRACTS = ("l9.product-topology/", "l9.repository-", "l9.workflow-", FIXTURES)
# What every test call has: its own names and the words of the fixture schema.
FORM = {"id", "disposition", "mode", "operation", "kind", "ref", "law_ref", "predicate", "surface"}
DATA = {"request", "context", "input", "precondition"}


def words(node: Any) -> Iterator[str]:
    """Every key, and every word of every text, below a node."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield str(key)
            yield from words(value)
    elif isinstance(node, list):
        for value in node:
            yield from words(value)
    elif isinstance(node, str):
        yield node
        yield from re.findall(r"[\w.-]*\w", node)


class TestData:
    """Which values of a test call a cited law explains."""

    def __init__(self, documents: dict[str, Any], operations: set[str]) -> None:
        self.documents, self.operations = documents, operations
        self.laws: set[str] = set()
        self.named: set[str] = set()
        for document in documents.values():
            schema = str(table(document).get("schema"))
            for law in entries(table(document).get("invariants")):
                self.laws.add(str(law.get("id")))
            if not schema.startswith(NOT_CONTRACTS):
                self.named.update(words(document))
        self.found: dict[tuple[str, str, int], tuple[list[str], str | None]] = {}

    def judged(self, path: str, pointer: str, value: Any) -> tuple[str, list[str], str | None]:
        """(``decision`` or ``test_data``, the cited laws, why no law explains a test value)."""
        document = self.documents.get(path)
        parts = [p.replace("~1", "/").replace("~0", "~") for p in pointer.split("/")[1:]]
        calls = (
            table(document).get(parts[0]) if parts[0] in ("fixture_cases", "witnesses") else None
        )
        # A map of calls is refused elsewhere.
        fixtures = str(table(document).get("schema")).startswith(FIXTURES)
        if len(parts) <= 2 or not isinstance(calls, list) or not fixtures:
            return "decision", [], None
        case = table(calls[int(parts[1])])
        key = (path, parts[0], int(parts[1]))
        if key not in self.found:
            self.found[key] = self.cited(case)
        laws, problem = self.found[key]
        problem = problem or self.place(case, parts[2:], value)
        return ("decision" if problem else "test_data"), laws, problem

    def cited(self, case: dict[str, Any]) -> tuple[list[str], str | None]:
        given = case.get("source_law_refs", case.get("cites"))
        laws = [str(law) for law in given] if isinstance(given, list) else []
        if not laws:
            return laws, "its case cites no law"
        if not set(laws) <= self.laws:
            return laws, "its case cites a law that no document of the pack declares"
        return laws, None

    def place(self, case: dict[str, Any], parts: list[str], value: Any) -> str | None:
        """Why this place in a test call is not one that a contract or a law names."""
        names = keys(case, parts)
        data = next((i for i, p in enumerate(names) if p in DATA), None)
        if data is not None:
            for name in names[data + 1 :]:
                steps = name.split(".")  # a path written as one key may hold places of a list
                if not all(n in self.named or (len(steps) > 1 and n.isdigit()) for n in steps):
                    return "no contract and no law names its field"
            return None
        if not names:
            return "it is no part of a test call that is known here"
        last = names[-1]
        if last == "operation":
            known = str(value) in self.operations
            return None if known else "no interface declares this operation"
        if last in ("source_law_refs", "cites", "derived_from") or last in FORM:
            return None
        fields = [n for n in str(value).split(".") if not n.isdigit()]
        if last == "path":
            named = set(fields) <= self.named | {""}
            return None if named else "no contract and no law names its field"
        if last in ("operand", "step") or "operand" in names or "expected" in names:
            plain = not isinstance(value, str) or value in self.named
            echoed = isinstance(value, str) and value in set(words(case.get("when")))
            return None if plain or echoed else "no contract and no law names this expected word"
        return "it is no part of a test call that is known here"


def keys(node: Any, parts: list[str]) -> list[str]:
    """The keys of a place without the places in a list. A key may be written in digits too."""
    found = []
    for part in parts:
        if isinstance(node, list):
            node = node[int(part)] if part.isdigit() and int(part) < len(node) else None
        else:
            found.append(part)
            node = table(node).get(part)
    return found


def grouped(
    rows: Iterable[dict[str, Any]], data: TestData
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(the groups, every row with the group it is in). Rows keep the shape they have elsewhere."""
    held: dict[tuple[Any, ...], dict[str, Any]] = {}
    for row in rows:
        kind, laws, why = data.judged(row["artifact"], row["pointer"], row["value"])
        key = (kind == "test_data", row["artifact"], tuple(map(str, row["claims"])), why or "")
        group = held.setdefault(key, {"kind": kind, "laws": set(), "rows": []})
        group["rows"].append(row)
        group["laws"].update(laws)
    groups, lines = [], []
    for number, key in enumerate(sorted(held), start=1):
        group, name = held[key], f"G{number}"
        made: dict[str, Any] = {"group": name, "kind": group["kind"]}
        made.update(claims=list(key[2]), artifact=key[1], rows=len(group["rows"]))
        if key[3]:
            made["why"] = key[3]
        if group["laws"] and not key[3]:
            made["laws"] = sorted(group["laws"])
        made["find"] = f"{WHERE} with group {name}"
        made["examples"] = [{k: r[k] for k in ("pointer", "value")} for r in group["rows"][:SHOWN]]
        groups.append(made)
        lines += [{"group": name, "row": row} for row in group["rows"]]
    return groups, lines
