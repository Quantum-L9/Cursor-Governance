"""Follow accepted intent to what executes it, and say plainly where nothing does.

A value can be traced, valid and still reach nobody: a boundary that names an owner, a schedule
no compiler pass reads. This module joins three things that are each written by somebody else:

  the capture record    which operations a claim says carry it out, and which gaps it admits
  the native roots      which operations, ports and contracts the pack really declares
  the compiler's facts  which source a pass reads for its meaning, and what it refused

It keeps five states apart, and ``unknown`` where the compiler gives no fact:

  realized     a compiler pass takes the meaning in, and refused none of it
  unproven     declared and used, but the behavior behind it is not judged, or was refused
  unbound      declared, and no operation or implementation is tied to it
  unsupported  the authority admits it, and the selected compiler has no pass for it
  unconsumed   nothing reads it for its meaning
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

from expression_fidelity import (
    DECLARING_KEYS,
    NATIVE,
    SEMANTIC,
    TOPOLOGY,
    Finding,
    Pack,
    Review,
    entries,
    leaves,
    mappings,
    table,
)

REALIZED, UNPROVEN, UNBOUND = "realized", "unproven", "unbound"
UNSUPPORTED, UNCONSUMED, UNKNOWN = "unsupported", "unconsumed", "unknown"
# From the least to the most that is known to be missing.
STATES = (REALIZED, UNPROVEN, UNBOUND, UNSUPPORTED, UNCONSUMED, UNKNOWN)
GAPS = STATES[1:5]
USED = "used"  # only while a contract waits for the state of what uses it
OWNS = "/boundary/owns/"
# Text for people. Nothing executes it, so a claim that reaches only these reaches no operation.
# The workflow has no entry: its own lowering says which of its sections it does not cover.
PROSE = ("/purpose/statement", "/requirements/hard_constraints/")
# What a product does not do needs no operation.
LIMITS = ("/boundary/does_not_own/", "/boundary/authority_boundary_refs/")
# Where a topology ties a contract to something that runs. ``contracts`` and ``capabilities``
# only list coordinates, so being named there alone proves no consumer.
EXECUTABLE = ("interfaces", "ports", "adapters")
BEHAVIOR, STRUCTURE = "l9.behavior-contract/v1", "l9.structural-requirements-ir/v1"
CLASSIFY = (
    "or classify it under realization: gaps for what is still missing, "
    "non_executable_architecture for what nothing should execute"
)


def says_something(node: Any, *identity: str) -> bool:
    """Whether a block or document holds any value, beside the keys that only name it."""
    if isinstance(node, dict):
        node = {key: value for key, value in node.items() if key not in identity}
    return any(value not in (None, "", [], {}) for _, value in leaves(node))


class Closure:
    """What the pack says carries out its intent, and what the compiler shows about it."""

    def __init__(self, pack: Pack, review: Review) -> None:
        self.pack, self.review = pack, review
        self.findings: list[Finding] = []
        self.claims = [c for c in pack.claims if c.get("disposition") == "converged"]
        self.sources = self.declared_sources()
        self.names = self.declared_names()
        self.operations = self.declared_operations()
        self.contracts = self.executed_contracts()
        self.gaps, self.exempt = self.classified()
        self.capabilities: list[dict[str, Any]] = []
        self.unknown: list[str] = []
        self.uncovered: list[str] = []
        self.source_states: list[dict[str, Any]] = []
        self.blocks: list[dict[str, Any]] = []

    def fail(
        self, code: str, detail: str, path: str, pointer: str | None, repair: str, stage: str
    ) -> None:
        found = Finding(code, (stage,), "expression", detail, path, pointer, 5, repair)
        self.findings.append(found)

    # What the pack declares -------------------------------------------------------------------

    def declared_sources(self) -> dict[str, dict[str, Any]]:
        surfaces = table(self.pack.repository, "source_surfaces").get("authoritative")
        roots = set(self.pack.roots)
        return {
            entry["path"]: {
                "coordinate": entry.get("coordinate"),
                "document": self.pack.declared.get(self.pack.rel(entry["path"])),
            }
            for entry in mappings(surfaces)
            if isinstance(entry.get("path"), str) and entry["path"] not in roots
        }

    def declared_names(self) -> dict[str, str]:
        """The source that declares each coordinate, or each scoped id one file alone declares."""
        within: dict[str, set[str]] = {}
        for name, source in self.sources.items():
            for entry in mappings(source["document"]):
                for value in (entry.get(key) for key in DECLARING_KEYS):
                    if isinstance(value, str) and (":" in value or "/" in value):
                        within.setdefault(value, set()).add(name)
        names = {ref: min(files) for ref, files in within.items() if len(files) == 1}
        declared = {str(s["coordinate"]): n for n, s in self.sources.items() if s["coordinate"]}
        return {**names, **declared}

    def cited(self, value: Any) -> str | None:
        """The declared coordinate a value cites, whole or by a part: ``<id>#/$defs/<name>``."""
        if not isinstance(value, str):
            return None
        return next((ref for ref in (value, value.partition("#")[0]) if ref in self.names), None)

    def named(self, value: str) -> Any:
        ref = self.cited(value)
        return self.sources[self.names[ref]]["document"] if ref else None

    def declared_operations(self) -> dict[str, dict[str, Any]]:
        """Interface entries by id, and the operations of each port's contract by port and name."""
        found: dict[str, dict[str, Any]] = {}
        interfaces = table(self.pack.topology, "interfaces")
        for group in interfaces.values():
            for entry in entries(group):
                if isinstance(entry.get("id"), str):
                    found[entry["id"]] = {
                        "kind": "interface",
                        "capability_ref": entry.get("capability_ref"),
                        "contracts": {v for _, v in leaves(entry) if isinstance(v, str)},
                        "behavior": entry.get("behavior_contract_ref"),
                    }
        for direction in table(self.pack.topology, "ports").values():
            for port in entries(direction):
                refs = {v for _, v in leaves(port) if isinstance(v, str)}
                for document in map(self.named, sorted(refs)):
                    for operation in entries(table(document).get("operations")):
                        name = operation.get("operation") or operation.get("id")
                        if isinstance(name, str):
                            found[f"{port.get('port_ref')}::{name}"] = {
                                "kind": "port",
                                "port": port,
                                "name": name,
                                "contracts": refs,
                            }
        return found

    def executed_contracts(self) -> dict[str, set[str]]:
        """Each contract coordinate, with the operations and ports that use it."""
        users: dict[str, set[str]] = {}
        for ident, operation in self.operations.items():
            for ref in operation["contracts"]:
                users.setdefault(ref, set()).add(ident)
        for block in EXECUTABLE[1:]:
            for entry in mappings(self.pack.topology.get(block)):
                name = entry.get("port_ref") or entry.get("adapter_ref") or block
                for _, value in leaves(entry):
                    if isinstance(value, str) and value != name:
                        users.setdefault(value, set()).add(str(name))
        # A dependency's surface names one contract; its answer is named by what it provides.
        for entry in entries(table(self.pack.topology, "capabilities").get("provides")):
            for ref in entry.get("contract_refs") or []:
                users.setdefault(str(ref), set()).update(self.offering(entry))
        executed: dict[str, set[str]] = {}
        for value, names in users.items():
            ref = self.cited(value)
            if ref and names:
                executed.setdefault(ref, set()).update(names)
        return executed

    def offering(self, provided: dict[str, Any]) -> list[str]:
        """The interface entries that offer a provided capability."""
        ref, contracts = provided.get("capability_ref"), set(provided.get("contract_refs") or [])
        return sorted(
            ident
            for ident, operation in self.operations.items()
            if operation["kind"] == "interface"
            and (operation["capability_ref"] == ref or contracts & operation["contracts"])
        )

    # What the capture record classifies -------------------------------------------------------

    def classified(self) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
        """The admitted gaps and the statements nothing should execute, each by its subject."""
        gaps: dict[str, dict[str, Any]] = {}
        exempt: dict[str, str] = {}
        ids = {str(c.get("id")) for c in self.pack.claims}
        places = {p for p, _ in leaves(self.pack.topology)}
        places |= {f"/{key}" for key in self.pack.topology}
        known = ids | places | self.sources.keys()

        def malformed(name: str, index: int, detail: str) -> None:
            self.fail(
                "GAP_MALFORMED",
                detail,
                "capture.yaml",
                f"/realization/{name}/{index}",
                "give a subject the pack declares, one of the states "
                f"{', '.join(GAPS)}, the owner who can close it, and the reason",
                SEMANTIC,
            )

        def stated(entry: dict[str, Any], *keys: str) -> bool:
            words = [str(entry.get(k) or "").strip().casefold() for k in keys]
            return all(word and word != "unknown" for word in words)

        for index, entry in enumerate(entries(self.pack.realization.get("gaps"))):
            subject = str(entry.get("subject"))
            if subject not in known:
                malformed("gaps", index, f"{subject!r} is no claim, source or topology place here")
            elif entry.get("state") not in GAPS or not stated(entry, "owner", "reason"):
                malformed("gaps", index, f"the gap for {subject} names no state, owner or reason")
            else:
                gaps[subject] = {k: entry[k] for k in ("subject", "state", "owner", "reason")}
        name = "non_executable_architecture"
        for index, entry in enumerate(entries(self.pack.realization.get(name))):
            subject = str(entry.get("subject"))
            if subject not in known or not stated(entry, "reason"):
                malformed(name, index, f"{subject!r} is not declared here, or has no reason")
            else:
                exempt[subject] = str(entry["reason"])
                item = {"subject": subject, "reason": exempt[subject]}
                self.review.add("intent_nothing_executes", item)
        for entry in entries(self.pack.realization.get("non_executable_claims")):
            if stated(entry, "reason"):
                exempt[str(entry.get("claim_id"))] = str(entry["reason"])
        return gaps, exempt

    def settled(self, *subjects: Any) -> bool:
        return any(str(s) in self.gaps or str(s) in self.exempt for s in subjects)

    # Intent to operation, from the pack alone --------------------------------------------------

    def trace(self) -> list[Finding]:
        """Every accepted capability names what carries it out. An owner's name is not enough."""
        if not self.pack.topology:
            return self.findings
        path = self.pack.rel(TOPOLOGY)
        values = dict(leaves(self.pack.topology))
        # A capability excluded from tracing still needs its operation, unless it is not new.
        excluded = entries(self.pack.artifacts.get(path, {}).get("non_semantic_pointers"))
        carried: dict[str, list[dict[str, Any]]] = {
            str(entry.get("pointer")): []
            for entry in excluded
            if str(entry.get("pointer")).startswith(OWNS)
            and not str(entry.get("reason")).startswith("baseline:")
        }
        for claim in self.claims:
            ident = str(claim.get("id"))
            pointers = {
                str(t.get("pointer"))
                for t in entries(claim.get("expression"))
                if t.get("path") == path
            }
            works = [
                w for item in entries(claim.get("realized_by")) for w in self.work(claim, item)
            ]
            for pointer in sorted(p for p in pointers if p.startswith(OWNS)):
                own = [w for w in works if w["subject"] == pointer]
                carried.setdefault(pointer, []).extend([{"claim": ident}, *own])
            self.capabilities += [w for w in works if not w["subject"].startswith(OWNS)]
            told = claim.get("material") is True and not works and not self.settled(ident)
            if told and self.prose_only(claim):
                self.fail(
                    "CLAIM_REACHES_ONLY_PROSE",
                    f"accepted claim {ident} ({claim.get('semantic_key')}) reaches only text, "
                    "which nothing executes",
                    "capture.yaml",
                    None,
                    "name the operations that carry it out in the claim's realized_by, " + CLASSIFY,
                    SEMANTIC,
                )
        for pointer, traces in sorted(carried.items()):
            claims = [t["claim"] for t in traces if "claim" in t]
            operations = sorted({o for t in traces for o in t.get("operations", ())})
            value = values.get(pointer)
            self.capabilities.append(
                {"subject": pointer, "what": value, "claims": claims, "operations": operations}
            )
            if not operations and not self.settled(pointer, *claims):
                self.fail(
                    "OWNED_CAPABILITY_UNTRACED",
                    f"the product owns {value!r}, and {', '.join(claims) or 'no accepted claim'} "
                    "names no operation that does it",
                    path,
                    pointer,
                    "name its operations in the claim's realized_by, " + CLASSIFY,
                    SEMANTIC,
                )
        self.provided(path)
        return self.findings

    def work(self, claim: dict[str, Any], item: dict[str, Any]) -> Iterator[dict[str, Any]]:
        """One ``realized_by`` entry, when the claim really says it and the operations exist."""
        ident, what = str(claim.get("id")), str(item.get("what") or "").strip()
        operations = item.get("operations")
        operations = [str(o) for o in operations] if isinstance(operations, list) else []
        own = {str(t.get("pointer")) for t in entries(claim.get("expression"))}
        quotes = [str(e.get("quote")) for e in entries(claim.get("evidence"))]
        said = " ".join([str(claim.get("statement")), *quotes]).casefold()
        absent = [o for o in operations if o not in self.operations and o not in self.contracts]
        problem = None
        # Whole words only: a letter is in every text and says nothing.
        words = re.search(rf"(?<!\w){re.escape(what.casefold())}(?!\w)", said)
        if not what or (what not in own if what.startswith("/") else not words):
            problem = f"{what!r} is neither a place this claim expresses nor words it says"
        elif not operations:
            problem = f"{what!r} names no operation"
        elif absent:
            problem = f"{what!r} names {', '.join(absent)}, which nothing in this pack executes"
        if problem is None:
            yield {"subject": what, "claims": [ident], "operations": operations}
            return
        self.fail(
            "CAPABILITY_TRACE_INVALID",
            f"claim {ident}: {problem}",
            "capture.yaml",
            None,
            "name an interface id, <port_ref>::<operation>, or a declared contract that an "
            "operation, port or adapter uses",
            SEMANTIC,
        )

    def prose_only(self, claim: dict[str, Any]) -> bool:
        """The claim reaches text the compiler sees, and nothing but text."""
        text = False
        for target in entries(claim.get("expression")):
            path, pointer = str(target.get("path")), str(target.get("pointer"))
            if path not in self.pack.visible:
                continue
            if path == self.pack.rel(TOPOLOGY) and pointer.startswith(LIMITS):
                continue
            if path != self.pack.rel(TOPOLOGY) or not pointer.startswith(PROSE):
                return False  # an owned capability is judged by itself
            text = True
        return text

    def provided(self, path: str) -> None:
        provides = table(self.pack.topology, "capabilities").get("provides")
        for index, entry in enumerate(entries(provides)):
            ref, pointer = entry.get("capability_ref"), f"/capabilities/provides/{index}"
            found = self.offering(entry)
            item = {"subject": pointer, "what": ref, "claims": [], "operations": found}
            self.capabilities.append(item)
            if not found and not self.settled(pointer, f"{pointer}/capability_ref"):
                self.fail(
                    "CAPABILITY_WITHOUT_OPERATION",
                    f"{ref} is provided, and no interface entry offers it",
                    path,
                    pointer,
                    "declare the operation that provides it, " + CLASSIFY,
                    SEMANTIC,
                )

    # Intent to consumer, from the compiler's facts ---------------------------------------------

    def consume(self, facts: dict[str, Any], admitted: Any) -> list[Finding]:
        """Each declared source and topology block, and whether the compiler takes it in.

        ``admitted`` is the authority's ProductTopology schema: it tells a block this compiler does
        not support from one the authority never heard of.
        """
        before = len(self.findings)
        rows = entries(facts.get("checks"))
        consumption = table(facts, "consumption")
        observed = consumption.get("observed") is True
        readers = table(consumption, "readers")
        if not observed:
            why = consumption.get("missing") or "this run gave no reader facts"
            self.unknown.append(f"which declared source a pass reads: {why}")
        self.operation_states(rows)
        users = self.users(readers)
        verdicts = {
            name: self.source_state(name, source, rows, readers, name in users, observed)
            for name, source in self.sources.items()
        }
        self.inherit(verdicts, users)
        for name, source in sorted(self.sources.items()):
            state, why = verdicts[name]
            record = {"path": name, "coordinate": source["coordinate"], "state": state, "why": why}
            record["read_by"] = readers.get(name, [])
            record["used_by"] = sorted(users.get(name, ()))
            self.source_states.append(record)
            behavior = table(source["document"]).get("schema") == BEHAVIOR
            lost = state == UNCONSUMED or (state == UNBOUND and behavior)
            lost = lost and says_something(source["document"], "schema", *DECLARING_KEYS)
            self.judge(name, state, lost, f"{name}: {why}", self.pack.rel(name), None)
        blocks = table(admitted, "properties")
        for entry in entries(facts.get("unread")):
            if entry.get("root") != "topology":
                continue
            block = str(entry.get("block"))
            if not says_something(self.pack.topology.get(block)):
                continue  # nothing was decided there, so nothing is lost
            state = UNSUPPORTED if block in blocks else UNCONSUMED
            self.blocks.append({"block": block, "state": state})
            detail = f"no pass of this compiler reads the block {block!r}"
            self.judge(f"/{block}", state, True, detail, self.pack.rel(TOPOLOGY), f"/{block}")
        self.unknown.append(
            "which values of the other blocks of the three roots a pass uses: the compiler has no "
            "report of consumed input"
        )
        self.uncovered = [str(s) for s in facts.get("sections_not_covered") or []]
        return self.findings[before:]

    def judge(
        self, subject: str, state: str, lost: bool, detail: str, path: str, pointer: str | None
    ) -> None:
        if state == REALIZED and subject in self.gaps:
            self.fail(
                "GAP_CONTRADICTED",
                f"{subject} is listed as {self.gaps[subject]['state']}, and the compiler takes it "
                "in",
                "capture.yaml",
                "/realization/gaps",
                "remove the gap, or name what is really missing",
                NATIVE,
            )
        elif lost and not self.settled(subject):
            self.fail(
                "INTENT_WITHOUT_CONSUMER",
                f"{detail} ({state})",
                path,
                pointer,
                "express it where an operation or a compiler pass uses it, " + CLASSIFY,
                NATIVE,
            )

    def operation_states(self, rows: list[dict[str, Any]]) -> None:
        verdicts = {r.get("coordinate"): r for r in rows if r["check"] == "behavior_contract"}
        ports = {
            realization.get("port_ref"): realization
            for row in rows
            if row["check"] == "port_realization" and row["status"] == "passed"
            for realization in entries(row.get("realizations"))
        }
        for operation in self.operations.values():
            if operation["kind"] == "interface":
                verdict = verdicts.get(operation["behavior"])
                if verdict is None:
                    state, why = UNPROVEN, "no behavior contract says what it does"
                elif verdict["status"] == "passed":
                    state, why = REALIZED, "the compiler accepts its behavior contract"
                else:
                    state, why = UNPROVEN, "the compiler refuses its behavior contract"
            else:
                realized = ports.get(operation["port"].get("port_ref"))
                if realized is None:
                    code = operation["port"].get("implementation_ref")
                    state = UNPROVEN if code else UNBOUND
                    why = f"left to {code}" if code else "no implementation is declared"
                elif operation["name"] in (realized.get("unbound_operations") or []):
                    state, why = UNBOUND, "the compiler generates a port that nothing is bound to"
                else:
                    state, why = REALIZED, "the compiler generates it from the declared store"
            operation.update(state=state, why=why)

    def users(self, readers: dict[str, Any]) -> dict[str, set[str]]:
        """Who uses each source, followed through the documents that are used themselves."""
        users: dict[str, set[str]] = {}
        for ref, names in self.contracts.items():
            users.setdefault(self.names[ref], set()).update(names)
        waiting = [
            name
            for name, source in self.sources.items()
            if readers.get(name)
            or name in users
            or table(source["document"]).get("schema") == STRUCTURE
        ]
        done: set[str] = set()
        while waiting:
            name = waiting.pop()
            if name in done:
                continue
            done.add(name)
            for _, value in leaves(self.sources[name]["document"]):
                cited = self.cited(value)
                other = self.names[cited] if cited else None
                if other and other != name:
                    users.setdefault(other, set()).add(name)
                    waiting.append(other)
        return users

    def source_state(
        self,
        name: str,
        source: dict[str, Any],
        rows: list[dict[str, Any]],
        readers: dict[str, Any],
        used: bool,
        observed: bool,
    ) -> tuple[str, str]:
        document = source["document"]
        if document is None:
            return UNKNOWN, "it is no document this stage can read"
        schema = table(document).get("schema")
        kind = {BEHAVIOR: "behavior_contract", STRUCTURE: "structural_contract"}.get(str(schema))
        if kind:
            row = next((r for r in rows if r["check"] == kind and r.get("path") == name), None)
            if row is None:
                offered = any(r["check"] == kind and r["status"] == "unavailable" for r in rows)
                lacks = "this compiler has no pass that judges it"
                return (
                    (UNSUPPORTED, lacks) if offered else (UNKNOWN, "the compiler gave no verdict")
                )
            if row["status"] != "passed":
                return UNPROVEN, "the compiler refuses it"
            if kind == "structural_contract":
                return UNPROVEN, "it is valid; the command that builds from it is not run here"
            if row.get("bound"):
                return REALIZED, "the compiler accepts it for the operation that names it"
            return UNBOUND, "no interface entry names it"
        if readers.get(name):
            passed = {r["check"]: r for r in rows if r["status"] == "passed"}
            ports = entries(table(passed.get("port_realization")).get("realizations"))
            if any(table(port, "document").get("path") == name for port in ports):
                return REALIZED, "the compiler generates a port from it"
            if "conformance_closure" not in passed:
                return UNPROVEN, "a pass reads it, and the conformance closure did not pass"
            return REALIZED, "a pass reads it for its meaning"
        if used:
            return USED, "it is as far along as what uses it"
        if not observed:
            return UNKNOWN, "no reader facts"
        return UNCONSUMED, "no pass reads it for its meaning, and nothing that runs names it"

    def inherit(self, verdicts: dict[str, tuple[str, str]], users: dict[str, set[str]]) -> None:
        """Give a contract the state of the best operation that uses it, else of the best source.

        A fixture that names a contract does not show that the operation behind it is realized.
        """
        open_names = {name for name, (state, _) in verdicts.items() if state == USED}
        for name in open_names:
            reached: set[str] = set()
            waiting = [name]
            while waiting:
                for user in users.get(waiting.pop(), set()) - reached:
                    reached.add(user)
                    if user in open_names:
                        waiting.append(user)
            states = {self.state_of(user) for user in reached if user in self.operations}
            if not states:
                states = {verdicts[user][0] for user in reached if user in verdicts} - {USED}
            state = min(states or {UNPROVEN}, key=STATES.index)
            verdicts[name] = (state, verdicts[name][1])

    def state_of(self, operation: str) -> str:
        """The state of an operation, or of the best one that uses a named contract."""
        if operation in self.operations:
            return str(self.operations[operation].get("state", UNKNOWN))
        users = [u for u in self.contracts.get(operation, ()) if u in self.operations]
        return min((self.state_of(u) for u in users), key=STATES.index, default=UNPROVEN)

    # The report --------------------------------------------------------------------------------

    def record(self, donor: dict[str, Any]) -> dict[str, Any]:
        """The states, and what still forbids a claim of full coverage. It decides no outcome."""
        for capability in self.capabilities:
            states = [self.state_of(o) for o in capability["operations"]]
            capability["state"] = max(states, key=STATES.index) if states else UNBOUND
            subject = str(capability["subject"])
            if subject.startswith(OWNS) and capability["operations"]:
                item = {k: capability[k] for k in ("what", "claims", "operations")}
                self.review.add("capabilities_and_their_operations", item)
        operations = [
            {"id": i, "kind": o["kind"], "state": o.get("state", UNKNOWN), "why": o.get("why")}
            for i, o in sorted(self.operations.items())
        ]
        groups = {
            "operations": operations,
            "capabilities": self.capabilities,
            "sources": self.source_states,
            "topology_blocks": self.blocks,
        }
        missing = [text for text, holds in self.boundary(donor).items() if not holds]
        missing += [f"admitted gap: {subject}" for subject in sorted(self.gaps)]
        missing += [f"unknown: {text}" for text in self.unknown]
        if self.uncovered:
            missing.append(f"workflow lowering leaves {len(self.uncovered)} sections uncovered")
        for name, items in groups.items():
            left = sum(1 for item in items if item["state"] != REALIZED)
            missing += [f"{left} of {len(items)} {name} are not realized"] if left else []
        missing += [f"{len(self.findings)} open findings of this check"] if self.findings else []
        return {
            **groups,
            "counts": {
                name: {s: n for s in STATES if (n := sum(i["state"] == s for i in items))}
                for name, items in groups.items()
            },
            "gaps": [self.gaps[subject] for subject in sorted(self.gaps)],
            "non_executable": [{"subject": s, "reason": r} for s, r in sorted(self.exempt.items())],
            "unknown": self.unknown,
            "workflow_sections_not_covered": self.uncovered,
            "coverage": {"full": not missing, "missing": missing},
        }

    def boundary(self, donor: dict[str, Any]) -> dict[str, bool]:
        """What is wrong with the donor's boundary, and whether that is excluded."""
        source, coverage = table(self.pack.capture, "source"), table(self.pack.capture, "coverage")
        return {
            "the donor is not matched to an independently held original": bool(
                donor.get("source_reference_matched")
            ),
            "the donor is not declared complete": source.get("completeness") == "full_declared",
            "the whole donor was not reviewed": coverage.get("reviewed_full_source") is True,
            "no independent omission check is reconciled": bool(
                donor.get("omission_inventory_reconciled")
            ),
            "open questions are left": not self.pack.capture.get("unknowns"),
        }
