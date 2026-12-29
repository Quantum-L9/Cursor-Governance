#!/usr/bin/env python3
"""Check a produced architecture synthesis record against the semantics GAR binds.

GAR's binding verifiers prove that a projection was admitted and current. They cannot show that
an architecture decision used it. This validator closes that gap for the decision's artifact: it
recomputes, from the verified composed views and never from the record, what the bound
architecture projection obliges for the record's inputs, and refuses a record that does not
account for it.

It defines no synthesis contract, pattern list, rule or reasoning step. Every one of these is
read or called where it already lives:

* output fields, required inputs: ``architecture_synthesis`` in the bound architecture view;
* obligations: ``product_kinds``, node and dependency archetypes, ``architecture_rules`` and the
  pattern catalog's ``composition_rules`` in the same view;
* binding selection, drift checks, hard-constraint order and Strategic Value appraisal:
  ``ops/autonomy/architect_mode.py`` (governance/architect-mode/MODE.yaml);
* admission and currency: each binding's own verifier.

Record (YAML or JSON): ``synthesis_contract``, ``semantics`` (``composition_digest`` of the
architecture view the decision read, plus ``strategic_value_composition_digest`` when a
preference is recorded), ``inputs`` (the canonical input names) and ``output`` (exactly the
canonical output names). Entry shapes are listed in
``integrations/DOMAIN_SEMANTICS_BINDING.yaml#synthesis_record``.

Evidence is an observable anchor, never a statement: ``{repository, revision, path, quote}`` is
read from that commit and must contain the quote; ``{input: name}`` must name a non-empty input.

What PASS means: the artifact conforms to the bound semantics. It says nothing about private
reasoning, does not prove who authored the record, and grants no authority. Whether a quoted line
really establishes a precondition stays a judgment for an independent reviewer; the report lists
every anchor so that review is possible.

UNRESOLVED: the record accounts for everything, but a pattern the subject is obliged to use has a
precondition nothing satisfies yet. That is a blocker to report, never a pass.

``--owed`` prints what the bound view obliges for the record's inputs and judges nothing, so
obligations are resolved before any pattern is chosen. It needs ``--first-order``, the file that
holds ``first_order_decision``, and refuses without a complete one: patterns are chosen inside the
bound First-Order intervention, so the decision comes first. For a record that holds no design yet
it also prints ``first_order_event``, the run-state event that shows this order;
``validate_run_state.py`` refuses a run that entered ARCHITECT without it (RS-041).

Exit codes: 0 PASS, 1 FAIL or UNRESOLVED, 2 usage, 3 BLOCKED (a bound projection is not ADMITTED_AND_CURRENT,
or it drifted from the mode contract).
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
import subprocess
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import yaml

sys.dont_write_bytecode = True

PACK = Path(__file__).resolve().parents[1]
REPO = PACK.parents[1]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

try:
    import architect_mode
    import projection_mode
except ImportError as exc:  # a standalone pack has no bound architecture projection
    print(json.dumps({"status": "BLOCKED", "reason": "MODE_CONTROL_UNRESOLVED", "error": str(exc)}))
    sys.exit(3)

sys.path.insert(0, str(PACK / "scripts"))
import validate_run_state  # noqa: E402

REPORT_KIND = "gar_architecture_synthesis_conformance"
ELIMINATED = ("obligation", "precondition", "forbidden_use", "guarantee")
# The pattern field each elimination class must name a declared entry of.
DECLARED_BY = {
    "precondition": "preconditions",
    "forbidden_use": "forbidden",
    "guarantee": "guarantees",
}
REASONS = (*ELIMINATED, "preference", "no_demand")
IR_SOURCES = ("obligation", "pattern", "existing_owner", "gap")
ARCHETYPE_CATALOGS = {"node_archetypes": "node", "dependency_archetypes": "dependency"}
# Rule conditions the record's own resolutions already answer.
COMPUTED_CONDITIONS = (
    ("requirement", "admitted_product_kind_exception"),
    ("requirement", "product_archetype_resolution"),
)
_SHA = re.compile(r"[0-9a-f]{40}")
Resolve = Callable[[dict[str, Any]], str | None]


class RecordError(ValueError):
    """The record cannot be read as a synthesis record."""


def load_record(path: Path) -> dict[str, Any]:
    try:
        record = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise RecordError(f"RECORD_UNREADABLE: {exc}") from exc
    if not isinstance(record, dict):
        raise RecordError("RECORD_NOT_A_MAPPING")
    return record


def git_resolver(roots: dict[str, Path], inputs: dict[str, Any]) -> Resolve:
    """Resolve one evidence entry; return the refusal, or None when the anchor holds."""

    def resolve(entry: dict[str, Any]) -> str | None:
        if set(entry) == {"input"}:
            return None if inputs.get(str(entry["input"])) else f"input {entry['input']!r} is empty"
        if set(entry) != {"repository", "revision", "path", "quote"}:
            return f"malformed evidence entry {sorted(entry)}"
        root = roots.get(str(entry["repository"]))
        if root is None:
            return f"no --repository-root for {entry['repository']}"
        revision, path = str(entry["revision"]), str(entry["path"])
        quote = " ".join(str(entry["quote"]).split())
        if not _SHA.fullmatch(revision) or not quote:
            return "evidence needs a full revision and a non-empty quote"
        shown = subprocess.run(
            ["git", "-C", str(root), "show", f"{revision}:{path}"], capture_output=True, check=False
        )
        if shown.returncode != 0:
            return f"{entry['repository']}@{revision[:12]}:{path} does not resolve"
        text = " ".join(shown.stdout.decode("utf-8", "replace").split())
        return None if quote in text else f"quote absent from {entry['repository']}:{path}"

    return resolve


def _items(value: Any) -> list[dict[str, Any]]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _map(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _by(field: str, value: Any) -> dict[str, dict[str, Any]]:
    return {e[field]: e for e in _items(value) if isinstance(e.get(field), str) and e[field]}


def _reason(entry: dict[str, Any]) -> dict[str, Any]:
    return _map(entry.get("reason"))


def _names(value: Any) -> list[str]:
    """The names in a list of strings or of ``{id: ...}`` / ``{ref: ...}`` mappings."""
    names = []
    for item in value if isinstance(value, list) else []:
        name = (item.get("id") or item.get("ref")) if isinstance(item, dict) else item
        if isinstance(name, str) and name:
            names.append(name)
    return names


def _value(resolution: Any) -> str | None:
    value = resolution.get("value") if isinstance(resolution, dict) else resolution
    return value if isinstance(value, str) and value else None


def _rules(view: dict[str, Any]) -> list[dict[str, Any]]:
    """Every conditional rule of the bound view, whichever catalog holds it."""
    return [
        *((view.get("architecture_rules") or {}).get("rules") or []),
        *((view.get("architecture_patterns") or {}).get("composition_rules") or []),
    ]


def _wanted(value: Any) -> list[str]:
    return value if isinstance(value, list) else [value]


def rule_conditions(view: dict[str, Any]) -> list[tuple[str, str]]:
    """Every ``when`` condition a record must answer because it cannot be computed."""
    computed = {"product_kind", "product_archetype"}
    found = {
        (key, name)
        for rule in _rules(view)
        for key, value in (rule.get("when") or {}).items()
        if key not in computed
        for name in _wanted(value)
    }
    return sorted(found - set(COMPUTED_CONDITIONS))


def _exception(view: dict[str, Any], topology: dict[str, Any]) -> dict[str, str]:
    """``displaced path -> replacement`` of the admitted exception bound to this exact product."""
    for entry in (view.get("product_kinds") or {}).get("kind_exceptions") or []:
        subject = entry.get("subject") or {}
        if (
            entry.get("id") == topology.get("kind_exception_ref")
            and entry.get("status") == "admitted"
            and subject.get("product_ref") == topology.get("product_ref")
        ):
            return {d["displaces"]: d["replacement"] for d in entry.get("departures") or []}
    return {}


def obligations(view: dict[str, Any], inputs: dict[str, Any]) -> dict[str, Any]:
    """What the bound view obliges for *inputs*: required and recommended patterns, and the
    architecture obligations of every matching rule, each with the rule that says so."""
    kind = _value(inputs.get("product_kind_resolution"))
    archetype = _value(inputs.get("product_archetype_resolution"))
    topology = _map(inputs.get("product_topology"))
    displaced = _exception(view, topology)
    answers = _map(topology.get("rule_conditions"))
    kinds = (view.get("product_kinds") or {}).get("kinds") or {}
    archetypes = {
        entry["id"]: {**entry, "of_kind": of_kind}
        for catalog, of_kind in ARCHETYPE_CATALOGS.items()
        for entry in (view.get(catalog) or {}).get("archetypes") or []
    }
    lineage = [archetype] if archetype in archetypes else []
    for ref in lineage:  # an archetype keeps what the archetypes it extends oblige
        lineage += [x for x in archetypes[ref].get("extends") or [] if x not in lineage]
    computed = {
        ("requirement", "admitted_product_kind_exception"): bool(displaced),
        ("requirement", "product_archetype_resolution"): archetype in archetypes,
    }
    required: dict[str, list[str]] = {}
    recommended: dict[str, list[str]] = {}
    derived: list[dict[str, str]] = []

    def holds(key: str, name: str) -> bool:
        if key == "product_kind":
            return name == kind
        if key == "product_archetype":
            return name == archetype
        return computed.get((key, name), _map(answers.get(key)).get(name) is True)

    def add(into: dict[str, list[str]], refs: Any, source: str) -> None:
        for ref in refs or []:
            into.setdefault(ref, []).append(source)

    def oblige(source: str, names: Any, path: str) -> None:
        for name in names or []:
            derived.append({"rule": source, "obligation": displaced.get(f"{path}.{name}", name)})

    if kind in kinds:
        source = f"product_kinds#{kind}"
        add(required, kinds[kind].get("required_patterns"), source)
        for field in ("requires", "forbidden"):
            path = f"product_kinds.yaml#kinds.{kind}.{field}"
            oblige(source, kinds[kind].get(field), path)
    for ref in lineage:
        entry = archetypes[ref]
        add(required, (entry.get("requires") or {}).get("architecture_patterns"), ref)
        add(recommended, entry.get("optional_patterns"), ref)
        oblige(ref, entry.get("forbidden"), f"#archetypes[{ref}].forbidden")
    for rule in _rules(view):
        when = rule.get("when") or {}
        if not when or not all(holds(k, name) for k, v in when.items() for name in _wanted(v)):
            continue
        add(required, rule.get("requires_patterns"), rule["id"])
        add(required, rule.get("require_patterns"), rule["id"])
        add(recommended, rule.get("recommend_patterns"), rule["id"])
        oblige(
            rule["id"],
            (rule.get("derive") or {}).get("architecture_obligations"),
            f"architecture_rules.yaml#rules[{rule['id']}].derive.architecture_obligations",
        )
    # A pattern another kind requires and this one does not is bound to that other kind.
    foreign = {
        ref: other
        for other, entry in kinds.items()
        if kind in kinds and other != kind
        for ref in entry.get("required_patterns") or []
        if ref not in (kinds[kind].get("required_patterns") or [])
    }
    return {
        "kind_known": kind in kinds,
        "archetype_kind": (archetypes.get(archetype) or {}).get("of_kind"),
        "conformance_classes": {
            name
            for ref in lineage
            for name in (archetypes[ref].get("requires") or {}).get("conformance_classes") or []
        },
        "required": required,
        "recommended": {r: s for r, s in recommended.items() if r not in required},
        "derived": derived,
        "foreign": foreign,
        "displaced": displaced,
    }


class _Check:
    """Collects violations; one method per output field."""

    def __init__(
        self,
        record: dict[str, Any],
        view: dict[str, Any],
        contract: dict[str, Any],
        known_invariants: set[str],
        resolve: Resolve,
    ) -> None:
        self.inputs, self.output = _map(record.get("inputs")), _map(record.get("output"))
        self.view, self.contract, self.resolve = view, contract, resolve
        self.known_invariants = known_invariants
        catalog = view.get("architecture_patterns") or {}
        self.synthesis = catalog.get("architecture_synthesis") or {}
        self.catalog = {p["id"]: p for p in catalog.get("patterns") or []}
        self.owed = obligations(view, self.inputs)
        self.violations: list[dict[str, str]] = []
        self.anchors: list[dict[str, Any]] = []
        self.open: list[dict[str, str]] = []
        self.selected = _by("ref", self.output.get("selected_pattern_refs"))
        self.rejected = _by("ref", self.output.get("rejected_pattern_refs"))
        self.gaps = _by("id", self.output.get("unresolved_pattern_gaps"))

    def fail(self, code: str, detail: str) -> None:
        self.violations.append({"code": code, "detail": detail})

    def declared(self, ref: str, field: str) -> list[str]:
        """A pattern's declared entries, as displaced by this product's admitted exception."""
        path = f"architecture_patterns.yaml#patterns[{ref}].{field}"
        names = (self.catalog.get(ref) or {}).get(field) or []
        return [self.owed["displaced"].get(f"{path}.{name}", name) for name in names]

    def evidence(self, value: Any, subject: str) -> bool:
        entries = _items(value)
        if not entries:
            self.fail("EVIDENCE_ABSENT", subject)
            return False
        refusals = [r for r in map(self.resolve, entries) if r is not None]
        for refusal in refusals:
            self.fail("EVIDENCE_UNRESOLVED", f"{subject}: {refusal}")
        self.anchors.extend({"subject": subject, **entry} for entry in entries)
        return not refusals

    def check_inputs(self) -> None:
        required = (self.synthesis.get("inputs") or {}).get("required") or []
        optional = (self.synthesis.get("inputs") or {}).get("optional") or []
        for name in required:
            if name not in self.inputs:
                self.fail("INPUT_ABSENT", f"{name} (record an explicit empty list or UNKNOWN)")
        for name in sorted(set(self.inputs) - {*required, *optional}):
            self.fail("INPUT_OUTSIDE_CONTRACT", name)
        for name in ("product_kind_resolution", "product_archetype_resolution"):
            resolution = self.inputs.get(name)
            if _value(resolution) not in (None, "UNKNOWN", "NOT_APPLICABLE"):
                self.evidence(
                    resolution.get("evidence") if isinstance(resolution, dict) else None, name
                )
        kind = _value(self.inputs.get("product_kind_resolution"))
        if kind not in (None, "UNKNOWN", "NOT_APPLICABLE") and not self.owed["kind_known"]:
            self.fail("PRODUCT_KIND_UNKNOWN", str(kind))
        archetype = _value(self.inputs.get("product_archetype_resolution"))
        if archetype not in (None, "UNKNOWN", "NOT_APPLICABLE") and (
            self.owed["archetype_kind"] != kind
        ):
            self.fail("PROHIBITED_COMBINATION", f"archetype {archetype} is not of kind {kind}")
        for name in sorted(
            self.owed["conformance_classes"]
            - set(_names(self.inputs.get("applicable_conformance")))
        ):
            self.fail("INPUT_UNDERSTATED", f"applicable_conformance: {name}")
        for name in _names(self.inputs.get("applicable_invariants")):
            if name not in self.known_invariants:
                self.fail("INVARIANT_NOT_BOUND", name)
        topology = _map(self.inputs.get("product_topology"))
        for key, name in rule_conditions(self.view):
            answers = _map(_map(topology.get("rule_conditions")).get(key))
            if not isinstance(answers.get(name), bool):
                self.fail("RULE_CONDITION_UNRESOLVED", f"{key}: {name} needs true or false")
        if topology.get("kind_exception_ref") and not self.owed["displaced"]:
            self.fail("KIND_EXCEPTION_NOT_BOUND", str(topology["kind_exception_ref"]))

    def check_dispositions(self) -> None:
        listed = [
            str(e.get("ref"))
            for field in ("selected_pattern_refs", "rejected_pattern_refs")
            for e in _items(self.output.get(field))
        ]
        for ref in sorted({r for r in listed if listed.count(r) > 1}):
            self.fail("PATTERN_DISPOSED_TWICE", ref)
        for ref in listed:
            if ref not in self.catalog:
                self.fail("PATTERN_NOT_ADMITTED", ref)
        for ref in sorted(set(self.catalog) - set(listed)):
            self.fail("PATTERN_NOT_CONSIDERED", ref)
        for ref, sources in sorted(self.owed["required"].items()):
            if ref not in self.selected:
                self.fail("REQUIRED_PATTERN_NOT_SELECTED", f"{ref} required by {sources}")

    def held_open(self, ref: str, name: str) -> bool:
        """A pattern the subject is obliged to use cannot be dropped for an unmet precondition.
        It stays selected only while a gap names that precondition, and the result is UNRESOLVED."""
        for gap in self.gaps.values():
            wanted = _map(gap.get("precondition"))
            if ref in self.owed["required"] and wanted == {"pattern_ref": ref, "name": name}:
                self.open.append({"pattern_ref": ref, "precondition": name, "gap": gap["id"]})
                return True
        return False

    def check_selected(self) -> None:
        for ref, entry in self.selected.items():
            if ref not in self.catalog:
                continue
            for field, code in (
                ("preconditions", "PRECONDITION"),
                ("forbidden_uses", "FORBIDDEN_USE"),
            ):
                declared = self.declared(ref, "forbidden" if code == "FORBIDDEN_USE" else field)
                given = _by("name", entry.get(field))
                for name in declared:
                    if name not in given:
                        self.fail(f"{code}_NOT_EVALUATED", f"{ref}: {name}")
                    elif (
                        given[name].get("satisfied" if code == "PRECONDITION" else "avoided")
                        is not True
                    ):
                        if code == "PRECONDITION" and self.held_open(ref, name):
                            continue
                        broken = "UNSATISFIED" if code == "PRECONDITION" else "EXERCISED"
                        self.fail(f"{code}_{broken}", f"{ref}: {name}")
                    else:
                        self.evidence(given[name].get("evidence"), f"{ref}: {name}")
                for name in sorted(set(given) - set(declared)):
                    self.fail(f"{code}_NOT_DECLARED", f"{ref}: {name}")
            other = self.owed["foreign"].get(ref)
            if other is not None:
                self.fail("PROHIBITED_COMBINATION", f"{ref} is bound to product kind {other}")
            if ref not in self.owed["required"] and not entry.get("serves"):
                self.fail("SELECTED_WITHOUT_DEMAND", ref)
            unknown = set(_names(entry.get("guarantees"))) - set(self.declared(ref, "guarantees"))
            if unknown:
                self.fail("GUARANTEE_NOT_DECLARED", f"{ref}: {sorted(unknown)}")

    def check_rejected(self) -> None:
        inputs = self.inputs
        named = {
            *(o["obligation"] for o in self.owed["derived"]),
            *(
                n
                for f in (
                    "applicable_invariants",
                    "applicable_laws",
                    "applicable_conformance",
                    "admitted_product_contracts",
                )
                for n in _names(inputs.get(f))
            ),
            *(s for sources in self.owed["required"].values() for s in sources),
        }
        for ref, entry in self.rejected.items():
            reason = _reason(entry)
            kind, constraint = reason.get("class"), reason.get("constraint")
            if ref not in self.catalog:
                continue
            if kind not in REASONS or not str(reason.get("statement") or "").strip():
                self.fail("REJECTION_REASON_REQUIRED", ref)
                continue
            if kind in DECLARED_BY and constraint not in self.declared(ref, DECLARED_BY[kind]):
                self.fail("REJECTION_CONSTRAINT_NOT_DECLARED", f"{ref}: {kind} {constraint!r}")
            if kind == "obligation" and constraint not in named:
                self.fail("REJECTION_CONSTRAINT_NOT_DECLARED", f"{ref}: obligation {constraint!r}")
            # A recommendation is a claim of the bound view that the pattern is relevant.
            if ref in self.owed["recommended"] or kind in ELIMINATED:
                self.evidence(reason.get("evidence"), f"{ref}: rejected")
            if kind == "preference" and reason.get("preferred") not in self.selected:
                self.fail("PREFERENCE_WITHOUT_PREFERRED", ref)

    def check_strategic_value(self) -> None:
        """Hard constraints first, then a qualitative appraisal of feasible survivors only."""
        preferences = {
            r: e for r, e in self.rejected.items() if _reason(e).get("class") == "preference"
        }
        alternatives = [
            {
                "ref": r,
                "eliminated": True,
                "violated": str(_reason(e).get("constraint") or ""),
                **({"answers": e["appraisal"]} if "appraisal" in e else {}),
            }
            for r, e in self.rejected.items()
            if _reason(e).get("class") in ELIMINATED
        ]
        if not preferences and not any("answers" in a for a in alternatives):
            return
        preferred = {str(_reason(e).get("preferred")) for e in preferences.values()}
        for ref in (*preferences, *sorted(preferred & set(self.selected))):
            entry = preferences.get(ref) or self.selected[ref]
            if not isinstance(entry.get("appraisal"), dict):
                self.fail("PREFERENCE_NOT_APPRAISED", ref)
            alternatives.append(
                {"ref": ref, "eliminated": False, "answers": entry.get("appraisal")}
            )
        planner = architect_mode._planner()
        try:
            architect_mode.appraise_alternatives(alternatives)
        except planner.AppraisalError as exc:
            self.fail("STRATEGIC_VALUE_REFUSED", str(exc))

    def check_requirements(self) -> None:
        carried = {
            (str(s.get("kind")), str(s.get("ref")), str(e.get("requirement")))
            for e in _items(self.output.get("architecture_validation_requirements"))
            if (s := _map(e.get("source")))
        }
        for item in self.owed["derived"]:
            if ("obligation", item["rule"], item["obligation"]) not in carried:
                self.fail("OBLIGATION_DROPPED", f"{item['rule']}: {item['obligation']}")
        for ref in self.selected:
            for name in self.declared(ref, "architecture_obligations"):
                if ("pattern", ref, name) not in carried:
                    self.fail("OBLIGATION_DROPPED", f"{ref}: {name}")
        traced = {ref for kind, ref, _ in carried if kind == "invariant"}
        for name in _names(self.inputs.get("applicable_invariants")):
            if name not in traced:
                self.fail("OBLIGATION_DROPPED", f"invariant {name}")

    def check_residual(self) -> dict[str, list[str]]:
        """Every desired capability is reused, owned, or named as a gap; nothing is invented."""
        status = self.contract["pattern_first_consumption"]["delta"]["new_domain_meaning_status"]
        elements = _items(_map(self.output.get("architecture_ir")).get("elements"))
        covered: dict[str, list[str]] = {
            n: [] for n in _names(self.inputs.get("desired_capabilities"))
        }

        def cover(names: Any, by: str) -> None:
            for name in _names(names):
                if name in covered:
                    covered[name].append(by)
                else:
                    self.fail("CAPABILITY_NOT_DESIRED", f"{by}: {name}")

        for ref, entry in self.selected.items():
            cover(entry.get("serves"), ref)
            if entry.get("serves") and not _names(entry.get("guarantees")):
                self.fail("COVERAGE_WITHOUT_GUARANTEE", ref)
        if not elements:
            self.fail("ARCHITECTURE_IR_EMPTY", "architecture_ir.elements")
        rules = {o["rule"] for o in self.owed["derived"]}
        inputs = {
            *rules,
            *_names(self.inputs.get("applicable_invariants")),
            *_names(self.inputs.get("admitted_product_contracts")),
        }
        for element in elements:
            name = str(element.get("id"))
            source = _map(element.get("source"))
            kind, ref = source.get("kind"), source.get("ref")
            resolves = {"pattern": self.selected, "gap": self.gaps, "obligation": inputs}.get(kind)
            if kind not in IR_SOURCES or not ref or (resolves is not None and ref not in resolves):
                self.fail("ELEMENT_WITHOUT_SOURCE", f"{name}: {kind} {ref}")
            if kind == "existing_owner":
                self.evidence(source.get("evidence"), f"element {name}")
                cover(element.get("serves"), f"existing_owner:{ref}")
        for name, gap in self.gaps.items():
            if gap.get("status") != status:
                self.fail("GAP_CLAIMS_ADMISSION", f"{name}: status must be {status}")
            considered = _names(gap.get("considered_pattern_refs"))
            if not considered or set(considered) - set(self.catalog):
                self.fail("GAP_WITHOUT_REUSE_SEARCH", name)
            if gap.get("precondition"):
                if name not in {o["gap"] for o in self.open}:
                    self.fail("GAP_WITHOUT_DEMAND", f"{name}: no obliged pattern holds it open")
                continue
            demand = gap.get("demand")
            if not demand:
                self.fail("GAP_WITHOUT_DEMAND", name)
            if covered.get(demand):
                self.fail(
                    "INVENTION_BEFORE_REUSE", f"{name}: {demand} is covered by {covered[demand]}"
                )
            cover([demand] if demand else [], f"gap:{name}")
        for name, by in covered.items():
            if not by:
                self.fail("CAPABILITY_UNACCOUNTED", name)
        return covered


def check(
    record: dict[str, Any],
    *,
    composed: dict[str, Any],
    contract: dict[str, Any],
    known_invariants: set[str],
    resolve: Resolve,
    strategic_value_digest: str | None = None,
) -> dict[str, Any]:
    """Judge *record* against one verified architecture composed view."""
    run = _Check(record, composed.get("payload") or {}, contract, known_invariants, resolve)
    section = contract["pattern_first_consumption"]
    extra = sorted(set(record) - {"task", "synthesis_contract", "semantics", "inputs", "output"})
    if extra or record.get("synthesis_contract") != section["synthesis_contract"]:
        run.fail("RECORD_SHAPE", f"synthesis_contract/unknown fields {extra}")
    expected = run.synthesis.get("output") or []
    if sorted(run.output) != sorted(expected):
        run.fail("OUTPUT_FIELDS", f"{sorted(run.output)} != bound contract {sorted(expected)}")
    semantics = _map(record.get("semantics"))
    if semantics.get("composition_digest") != composed.get("composition_digest"):
        run.fail("SEMANTICS_STALE", f"record read {semantics.get('composition_digest')}")
    reasons = [str(_reason(e).get("class")) for e in run.rejected.values()]
    if "preference" in reasons and (
        strategic_value_digest is None
        or semantics.get("strategic_value_composition_digest") != strategic_value_digest
    ):
        run.fail("SEMANTICS_STALE", "strategic value view not cited at its current digest")
    run.check_inputs()
    run.check_dispositions()
    run.check_selected()
    run.check_rejected()
    run.check_strategic_value()
    run.check_requirements()
    covered = run.check_residual()
    compatible = {r: set(p.get("compatible_with") or []) for r, p in run.catalog.items()}
    chosen = sorted(set(run.selected) & set(run.catalog))
    return {
        "kind": REPORT_KIND,
        "status": "FAIL" if run.violations else "UNRESOLVED" if run.open else "PASS",
        "open_preconditions": run.open,
        "violations": run.violations,
        "record_digest": "sha256:"
        + hashlib.sha256(
            json.dumps(record, sort_keys=True, separators=(",", ":"), default=str).encode()
        ).hexdigest(),
        "composition_digest": composed.get("composition_digest"),
        "utilization": {
            "patterns_in_catalog": len(run.catalog),
            "patterns_disposed": len((set(run.selected) | set(run.rejected)) & set(run.catalog)),
            "required": run.owed["required"],
            "recommended": run.owed["recommended"],
            "selected": chosen,
            "rejected_by_reason": {r: reasons.count(r) for r in REASONS if r in reasons},
            "rule_conditions": _map(run.inputs.get("product_topology")).get("rule_conditions"),
            "derived_obligations": run.owed["derived"],
            "capability_coverage": covered,
            "residual_demand": sorted(run.gaps),
        },
        "evidence_anchors": run.anchors,
        # Facts of the bound catalog a reader needs; not defects of the record.
        "catalog_limits": {
            "selected_without_declared_preconditions": [
                r for r in chosen if not run.catalog[r].get("preconditions")
            ],
            "selected_without_declared_forbidden_uses": [
                r for r in chosen if not run.catalog[r].get("forbidden")
            ],
            "pairs_without_declared_compatibility": [
                [a, b]
                for a, b in itertools.combinations(chosen, 2)
                if b not in compatible[a] and a not in compatible[b]
            ],
        },
        "proves": "the artifact conforms to the bound semantics at composition_digest",
        "does_not_prove": [
            "private_reasoning",
            "record_authorship",
            "that_a_quote_entails_its_claim",
            "live_operational_use",
            "that_the_first_order_decision_preceded_the_design",
        ],
        "grants_permission": False,
    }


def bound_views(authority_root: Path | None) -> tuple[dict[str, Any], dict[str, Path], list[Any]]:
    """The architect-mode contract, its verified composed views, and every blocker."""
    contract = architect_mode.load_contract()
    store = projection_mode._verdict_store()
    verify = (
        projection_mode.run_verifier if store is None else store.wrap(projection_mode.run_verifier)
    )
    entries = contract["selection"]["projections"]
    root = projection_mode.resolve_authority(authority_root, REPO)
    with ThreadPoolExecutor(max_workers=len(entries)) as pool:
        results = list(pool.map(lambda e: verify(REPO / e["binding"], root), entries))
    views: dict[str, Path] = {}
    blockers: list[Any] = []
    for entry, result in zip(entries, results, strict=True):
        if result.get("status") != projection_mode.ADMITTED:
            blockers.append(
                {
                    "ref": entry["ref"],
                    "status": result.get("status"),
                    "reason": result.get("reason"),
                }
            )
            continue
        binding = yaml.safe_load((REPO / entry["binding"]).read_text(encoding="utf-8"))
        views[entry["ref"]] = projection_mode.binding_views(binding)[0]
    if not blockers:
        section = contract[architect_mode.SECTION]
        evaluation = contract[architect_mode.EVALUATION]
        _, drift = architect_mode.effective_view(section, views[section["projection"]])
        _, sv_drift = architect_mode.evaluation_view(
            evaluation, views[architect_mode.STRATEGIC_VALUE]
        )
        blockers.extend({"status": architect_mode.DRIFT, "reason": d} for d in drift)
        blockers.extend({"status": architect_mode.EVALUATION_DRIFT, "reason": d} for d in sv_drift)
    return contract, views, blockers


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check one architecture synthesis record.")
    parser.add_argument("record", type=Path)
    parser.add_argument("--authority-root", type=Path)
    parser.add_argument("--owed", action="store_true", help="print the inputs' obligations only")
    parser.add_argument(
        "--first-order", type=Path, help="with --owed: the file that holds first_order_decision"
    )
    parser.add_argument(
        "--repository-root",
        action="append",
        default=[],
        metavar="OWNER/NAME=PATH",
        help="checkout each evidence repository is read from (repeatable)",
    )
    args = parser.parse_args(argv)
    decision: Any = None
    if args.owed:
        try:
            decision = load_record(args.first_order) if args.first_order else {}
        except RecordError as exc:
            decision = {"first_order_decision": str(exc)}
        decision = decision.get("first_order_decision", decision or None)
        if problems := validate_run_state.decision_problems(decision):
            refusal = {
                "kind": REPORT_KIND,
                "status": "FAIL",
                "reason": "INTERVENTION_SELECTION_UNBOUND",
                "detail": problems,
                "required_action": "record the First-Order decision, then run --owed again",
            }
            print(json.dumps(refusal, indent=2))
            return 1
    roots: dict[str, Path] = {}
    for item in args.repository_root:
        name, _, path = item.partition("=")
        if not name or not path:
            parser.error(f"--repository-root {item!r} is not OWNER/NAME=PATH")
        roots[name] = Path(path).expanduser()
    contract, views, blockers = bound_views(args.authority_root)
    if blockers:
        print(
            json.dumps({"kind": REPORT_KIND, "status": "BLOCKED", "blockers": blockers}, indent=2)
        )
        return 3
    composed = {ref: json.loads(path.read_text(encoding="utf-8")) for ref, path in views.items()}
    known = {
        i["id"]
        for doc in composed.values()
        for i in ((doc.get("payload") or {}).get("invariants") or {}).get("invariants") or []
        if isinstance(i, dict) and i.get("id")
    }
    try:
        record = load_record(args.record)
        if args.owed:
            view = composed[contract[architect_mode.SECTION]["projection"]].get("payload") or {}
            owed = obligations(view, _map(record.get("inputs")))
            owed["conformance_classes"] = sorted(owed["conformance_classes"])
            owed["rule_conditions_to_answer"] = rule_conditions(view)
            # A record that already holds a design cannot show that the decision came first.
            owed["first_order_event"] = (
                None if record.get("output") else validate_run_state.bound_event(decision)
            )
            print(json.dumps(owed, indent=2, sort_keys=True))
            return 0
        report = check(
            record,
            composed=composed[contract[architect_mode.SECTION]["projection"]],
            contract=contract,
            known_invariants=known,
            resolve=git_resolver(roots, _map(record.get("inputs"))),
            strategic_value_digest=composed[architect_mode.STRATEGIC_VALUE].get(
                "composition_digest"
            ),
        )
    except RecordError as exc:
        print(json.dumps({"kind": REPORT_KIND, "status": "FAIL", "reason": str(exc)}, indent=2))
        return 1
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
