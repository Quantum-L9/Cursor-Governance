#!/usr/bin/env python3
"""Ask the selected Semantic Compiler what it will require, before an author has written it.

  contracts           the two executable contract grammars, their rules and checked examples
  contract FILE       the compiler's verdict on one contract, no pack needed
  missing ROOT        every field of a complete source root the compiler refuses to do without

No rule is stated here. A rule is quoted from the authority's schema at the compiler's pin, and a
requirement is found by leaving one field out of a source root the compiler accepts and asking it
again. An example is printed only when the compiler has just confirmed it.

Like ``native_compiler_bridge.py`` this process imports the compiler, works on disposable copies
and prints facts. ``qualify_compiler_input.py requirements`` and ``check-contract`` call it.
"""

from __future__ import annotations

import argparse
import copy
import functools
import hashlib
import importlib
import json
import os
import shutil
import sys
import tempfile
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import native_compiler_bridge as bridge  # noqa: E402
import yaml  # noqa: E402

EXAMPLES = Path(__file__).resolve().parents[1] / "references" / "contract-examples"
# schema of a document -> (its file at the authority, the compiler pass that judges it)
GRAMMARS = {
    bridge.BEHAVIOR: ("behavior_contract.schema.yaml", "behavior_contract"),
    bridge.STRUCTURE: ("structural_requirements_ir.schema.yaml", "structural_requirements"),
}
# Where the compiler's own tests keep one sentence per way to break a rule. A revision without
# them simply shows none.
OWN_CASES = "tests/fixtures/synthetic_behavior_node/candidate/falsifying/cases.yaml"
# Who issued a schema and what governs it says nothing about how to write a document.
ISSUER = ("canonical", "authority", "artifact_id", "canonical_source", "governed_by")


class Judge:
    """The compiler's validators for the two contract grammars."""

    def __init__(self, authority_root: str, revision: str, compiler_error: type[Exception]) -> None:
        self.compiler_error = compiler_error
        self.rules = {
            schema: bridge.authority_schema(authority_root, revision, file)
            for schema, (file, _) in GRAMMARS.items()
        }

    def offered(self, schema: str) -> str | None:
        """Why this grammar cannot be judged here, or None."""
        if self.rules.get(schema) is None:
            return f"the authority has no {GRAMMARS[schema][0]} at the compiler's pin"
        module = f"l9_semantic_compiler.passes.{GRAMMARS[schema][1]}"
        if importlib.util.find_spec(module) is None:
            return f"{module} is not in this compiler"
        return None

    def verdict(self, raw: bytes, name: str) -> dict[str, Any]:
        schema = bridge.Contracts.schema_named(raw)
        if schema not in GRAMMARS:
            raise ValueError(
                f"{name} says it follows {schema or 'no schema'}, not {list(GRAMMARS)}"
            )
        lacks = self.offered(schema)
        if lacks:
            return {"schema": schema, "accepted": None, "reason": lacks, "violations": []}
        module = importlib.import_module(f"l9_semantic_compiler.passes.{GRAMMARS[schema][1]}")
        ask = self.behavior if schema == bridge.BEHAVIOR else self.structure
        found = ask(module, raw, name, self.rules[schema])
        return {"schema": schema, "accepted": not found["violations"], **bridge.plain(found)}

    def behavior(self, judge: Any, raw: bytes, name: str, rules: Any) -> dict[str, Any]:
        try:
            document = judge.load_behavior_document(raw, source=name)
        except self.compiler_error as exc:
            facts = getattr(exc, "diagnostics", None) or {}
            row = {"rule": facts.get("rule"), "path": "$", "detail": facts.get("detail")}
            return {"violations": [row]}
        broken = [v.record() for v in judge.behavior_contract_violations(document, rules)]
        if broken and hasattr(judge, "source_lines"):
            lines = judge.source_lines(raw, [row["path"] for row in broken])
            broken = [{**row, "line": lines.get(row["path"])} for row in broken]
        facts = {"violations": broken}
        if not broken:
            facts["supports_generable"] = judge.content_supports_generable(document)
            facts["topology_entry"] = {
                "ref": document["contract"]["ref"],
                "digest": "sha256:" + hashlib.sha256(raw).hexdigest(),
            }
        return facts

    def structure(self, judge: Any, raw: bytes, name: str, rules: Any) -> dict[str, Any]:
        try:
            judge.require_implemented_grammar(rules)
            document = judge.read_document(name, raw)
            found = judge.document_violations(document, rules)
        except self.compiler_error as exc:
            facts = getattr(exc, "diagnostics", None) or {}
            rows = facts.get("violations") or [{"rule": None, "message": str(exc)}]
            broken = [
                {"rule": r.get("rule"), "path": r.get("location"), "detail": r.get("message")}
                for r in rows
            ]
            return {"violations": broken}
        broken = [{"rule": rule, "path": at, "detail": detail} for rule, at, detail in found]
        digest = getattr(judge, "R_DIGEST", None)
        causes = [row for row in broken if row["rule"] != digest]
        if causes:
            # The digest is computed from the document, so it is wrong until the rest is right.
            first = {k: causes[0][k] for k in ("rule", "path")}
            broken = causes + [
                {**row, "follows_from": first} for row in broken if row["rule"] == digest
            ]
            return {"violations": broken}
        facts = {
            "violations": broken,
            "structural_requirements_digest": judge.structural_requirements_digest(document),
        }
        if not broken and document.get("unresolved"):
            facts["note"] = (
                "the document leaves requirements under unresolved, and the compiler refuses such "
                "a contract for the request of a generated action of a node"
            )
        return facts


def mistaken(text: str, mistake: dict[str, Any]) -> str:
    for edit in mistake["change"]:
        if text.count(edit["find"]) != 1:
            raise ValueError(f"{mistake['id']}: {edit['find']!r} is not there exactly once")
        text = text.replace(edit["find"], edit["replace"])
    return text


def examples(judge: Judge) -> list[dict[str, Any]]:
    """Each example and each mistake with the compiler's own verdict, and whether it is as stated."""
    texts = {p.name: p.read_text(encoding="utf-8") for p in sorted(EXAMPLES.glob("*.yaml"))}
    mistakes = yaml.safe_load(texts.pop("mistakes.yaml"))["mistakes"]
    shown = []
    for name, text in texts.items():
        verdict = judge.verdict(text.encode(), name)
        wrong = []
        for mistake in (m for m in mistakes if m["example"] == name):
            said = judge.verdict(mistaken(text, mistake).encode(), name)
            causes = [v for v in said["violations"] if not v.get("follows_from")]
            wrong.append(
                {
                    **{k: mistake[k] for k in ("id", "what", "rule", "change")},
                    "compiler_says": [f"{v['path']}: {v['detail']}" for v in causes],
                    "confirmed": {v["rule"] for v in causes} == {mistake["rule"]},
                }
            )
        shown.append(
            {
                "name": name,
                "schema": verdict["schema"],
                "document": text,
                "confirmed": verdict["accepted"] is True,
                "violations": verdict["violations"],
                "mistakes": wrong,
            }
        )
    return shown


def contracts(judge: Judge, compiler_root: Path) -> dict[str, Any]:
    cases = compiler_root / OWN_CASES
    listed = yaml.safe_load(cases.read_bytes())["cases"] if cases.is_file() else []
    broken_by: dict[str, list[str]] = {}
    for case in listed:
        broken_by.setdefault(str(case.get("rule")), []).append(str(case.get("change")))
    checked = examples(judge)
    found = {}
    for schema, (_, name) in GRAMMARS.items():
        rules = judge.rules[schema]
        lacks = judge.offered(schema)
        if rules is None or lacks:
            found[schema] = {"unavailable": lacks}
            continue
        source = compiler_root / "src/l9_semantic_compiler/passes" / f"{name}.py"
        found[schema] = {
            "grammar": {k: v for k, v in rules.items() if k not in (*ISSUER, "semantic_rules")},
            "rules": {rule: broken_by.get(rule, []) for rule in rules["semantic_rules"]},
            "compiler_notes": bridge.docstring(source),
            "examples": [e for e in checked if e["schema"] == schema and e["confirmed"]],
        }
    # An example another compiler revision no longer confirms is named, and never shown as true.
    stale = [e["name"] for e in checked if not e["confirmed"]]
    for example in checked:
        stale += [m["id"] for m in example["mistakes"] if not m["confirmed"]]
        example["mistakes"] = [m for m in example["mistakes"] if m["confirmed"]]
    return {"contracts": found, "examples_not_confirmed": sorted(stale)}


# ── What the compiler refuses to do without ──────────────────────────────────────────────────────


def parsed_once() -> None:
    """Equal text parsed with the same loader gives an equal value, so parse it once.

    The compiler reads the same ledgers for every question. Only the time changes: each reader
    still gets a value of its own.
    """
    load, seen = yaml.load, {}

    def remembered(stream: Any, Loader: Any) -> Any:
        if not isinstance(stream, str | bytes):
            return load(stream, Loader)
        if (stream, Loader) not in seen:
            seen[stream, Loader] = load(stream, Loader)
        return copy.deepcopy(seen[stream, Loader])

    yaml.load = remembered


def fields(node: Any, at: str = "") -> Iterator[str]:
    """Every field, with its JSON pointer. A list is represented by its first entry."""
    if isinstance(node, dict):
        for key, value in node.items():
            here = f"{at}/{str(key).replace('~', '~0').replace('/', '~1')}"
            yield here
            yield from fields(value, here)
    elif isinstance(node, list) and node:
        yield from fields(node[0], f"{at}/0")


def without(document: Any, pointer: str) -> Any:
    changed = copy.deepcopy(document)
    steps = [s.replace("~1", "/").replace("~0", "~") for s in pointer[1:].split("/")]
    node = changed
    for step in steps[:-1]:
        node = node[int(step)] if isinstance(node, list) else node[step]
    # A key need not be text, so it is found by what it looks like.
    del node[next(key for key in node if str(key) == steps[-1])]
    return changed


def restates(refusal: dict[str, Any]) -> bool:
    """Beside a failed gate this only says that a gate failed."""
    return str(refusal.get("code")).endswith("UNSATISFIED_PRECONDITION")


def refusals(checks: Any) -> list[str]:
    """What stands in the way, each once and as specific as the compiler says it."""
    gates = [g for row in checks.rows for g in row.get("failed_gates") or []]
    said = [f"gate {gate}" for gate in gates]
    for row in checks.rows:
        facts = row.get("diagnostics") or {}
        listed = [
            refusal
            for refusal in facts.get("refusals") or []
            if refusal.get("stage") != "product_gate" and not (gates and restates(refusal))
        ]
        if row["status"] == "passed":
            said += [f"{b.get('obligation_ref')}: {b['reason']}" for b in row.get("blockers") or []]
        elif listed:
            said += [f"{r.get('field')}: {r.get('detail')}" for r in listed]
        elif not (gates and (restates(row) or facts.get("refusals"))):
            field = facts.get("field")
            said.append(f"{field}: {row.get('detail')}" if field else str(row.get("detail")))
    return list(dict.fromkeys(said))


def residuals(checks: Any) -> dict[str, str]:
    """What the workflow lowering accepts and still leaves for somebody to supply."""
    left = [r for row in checks.rows for r in row.get("residual_obligations") or []]
    return {json.dumps(r, sort_keys=True): str(r.get("kind")) for r in left}


def conformance_required(checks: Any) -> bool:
    asked = [(r.get("requirements") or {}).get("conformance") or {} for r in checks.rows]
    return any(facts.get("required") for facts in asked)


class Missing:
    """Leaves one field at a time out of an accepted source root."""

    def __init__(self, root: Path, args: argparse.Namespace, compiler_error: Any) -> None:
        self.root, self.args, self.compiler_error = root, args, compiler_error
        self.raw = {name: (root / name).read_bytes() for name in bridge.ROOTS.values()}
        topology = yaml.safe_load(self.raw[bridge.ROOTS["topology"]])
        if args.target_binding:
            topology["build"] = {
                **(topology.get("build") or {}),
                "target_binding_refs": [args.target_binding],
            }
            self.raw = self.changed({bridge.ROOTS["topology"]: topology})
        self.documents = {name: yaml.safe_load(raw) for name, raw in self.raw.items()}

    def changed(self, change: dict[str, Any]) -> dict[str, bytes]:
        """The roots with ``change`` in place. A root may name another by digest, which is derived."""
        files = {
            **self.raw,
            **{n: yaml.safe_dump(d, sort_keys=False).encode() for n, d in change.items()},
        }
        for name in change:
            old, new = (hashlib.sha256(f[name]).hexdigest() for f in (self.raw, files))
            files = {k: v.replace(old.encode(), new.encode()) for k, v in files.items()}
        return files

    def asked(self, change: dict[str, Any], *, birth: bool = False) -> Any:
        """The native checks over a copy in which ``change`` replaces whole roots."""
        with tempfile.TemporaryDirectory(prefix="l9-requirements-") as scratch:
            copied = Path(scratch) / "source"
            shutil.copytree(self.root, copied, ignore=shutil.ignore_patterns(".git"))
            for name, raw in self.changed(change).items():
                (copied / name).write_bytes(raw)
            checks = bridge.Checks(self.compiler_error)
            asked = argparse.Namespace(**{**vars(self.args), "twin": not birth})
            bridge.product(copied, checks, asked)
            return checks

    def one(self, question: tuple[str, str]) -> tuple[str, str, list[str], list[str]]:
        name, pointer = question
        checks = self.asked({name: without(self.documents[name], pointer)})
        left = [kind for said, kind in residuals(checks).items() if said not in self.left]
        said = refusals(checks)
        if not said and self.judged and not conformance_required(checks):
            said = ["accepted, and then no conformance is required, so no behavior is checked"]
        return name, pointer, said, sorted(set(left))

    def answer(self) -> dict[str, Any]:
        whole = self.asked({}, birth=True)
        refused, self.left = refusals(whole), residuals(whole)
        self.judged = conformance_required(whole)
        found: dict[str, Any] = {"target_binding": whole.binding, "birth": whole.birth}
        if refused:
            # What a refused root lacks hides what else it would need.
            return {**found, "asked": False, "example_is_refused_for": refused}
        questions = [(n, p) for n, document in self.documents.items() for p in fields(document)]
        needed: dict[str, dict[str, list[str]]] = {name: {} for name in self.documents}
        leaves: dict[str, dict[str, list[str]]] = {name: {} for name in self.documents}
        free: dict[str, list[str]] = {name: [] for name in self.documents}
        # Forked, so every worker starts with the ledgers the first question has already read.
        workers = min(8, os.cpu_count() or 1)
        with ProcessPoolExecutor(workers, mp_context=get_context("fork")) as pool:
            for name, pointer, said, left in pool.map(self.one, questions, chunksize=4):
                if said:
                    needed[name][pointer] = said
                elif left:
                    leaves[name][pointer] = left
                else:
                    free[name].append(pointer)
        return {
            **found,
            "asked": True,
            "refused_when_missing": needed,
            "residual_when_missing": leaves,
            "accepted_without": free,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("contracts")
    commands.add_parser("contract").add_argument("file")
    commands.add_parser("missing").add_argument("root")
    for command in commands.choices.values():
        command.add_argument("--compiler-root", required=True)
        command.add_argument("--authority-root", required=True)
        command.add_argument("--target-binding")
        command.add_argument("--conformance-root")
        command.add_argument("--conformance-revision")
        command.add_argument("--consumed-package", action="append", default=[])
    args = parser.parse_args()
    sys.path.insert(0, str(Path(args.compiler_root).resolve() / "src"))
    errors = importlib.import_module("l9_semantic_compiler.engine.errors")
    compiler = importlib.import_module("l9_semantic_compiler.product.compiler")
    judge = functools.partial(
        Judge,
        args.authority_root,
        compiler._CANONICAL_AUTHORITY_REVISION,
        errors.SemanticCompilerError,
    )
    answers: dict[str, Callable[[], dict[str, Any]]] = {
        "contracts": lambda: contracts(judge(), Path(args.compiler_root).resolve()),
        "contract": lambda: judge().verdict(Path(args.file).read_bytes(), args.file),
        "missing": lambda: Missing(
            Path(args.root).resolve(), args, errors.SemanticCompilerError
        ).answer(),
    }
    if args.command == "missing":
        parsed_once()
    json.dump(answers[args.command](), sys.stdout, indent=1, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
