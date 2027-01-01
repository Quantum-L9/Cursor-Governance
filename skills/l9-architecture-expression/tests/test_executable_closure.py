"""Accepted intent reaches something that executes it, or the pack says plainly that it does not.

Needs no compiler: the compiler's facts are written here as the bridge reports them.
``test_native_closure.py`` asks a real compiler for them.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
import unittest
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

TESTS = Path(__file__).resolve().parent


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


T = load("l9_expression_qualification_tests", TESTS / "test_qualification.py")
import executable_closure as closure  # noqa: E402

if TYPE_CHECKING:
    from test_qualification import QualificationCase
else:
    QualificationCase = T.QualificationCase
S, Q = T.S, T.Q
TOPOLOGY, REPOSITORY, WORKFLOW, CASES = T.TOPOLOGY, T.REPOSITORY, T.WORKFLOW, T.CASES
OWNS = "/boundary/owns/0"
PORT = "urn:disposable:tally:port:Book:1.0"
BEHAVIOR, BEHAVIOR_REF = "behavior/tally.sum.yaml", "disposable.tally.behavior/sum@1"
SCHEDULE, SCHEDULE_REF = "schedule.yaml", "urn:disposable:tally:schedule:1.0"
Edit = Callable[[dict[str, Any]], Any]


def boundary(capture: dict[str, Any]) -> dict[str, Any]:
    """The claim that accepts what the product owns."""
    return next(c for c in capture["claims"] if any(t["pointer"] == OWNS for t in c["expression"]))


def declare(made: Any, path: str, coordinate: str, document: dict[str, Any]) -> Any:
    made.files[path] = document
    entry = {"path": path, "semantic_role": "declaration", "coordinate": coordinate}
    return made.edit(
        REPOSITORY, lambda d: d["source_surfaces"]["authoritative"]["domain"].append(entry)
    )


def with_schedule(made: Any) -> Any:
    document = {"schema": "disposable.tally/schedule@1", "id": SCHEDULE_REF, "every": "minute"}
    return declare(made, SCHEDULE, SCHEDULE_REF, document)


def with_port(made: Any, **more: Any) -> Any:
    contract = f"{PORT}:contract"
    operations = [{"operation": "keep", "class": "commit"}]
    document = {"schema": "disposable.tally/port@1", "id": contract, "operations": operations}
    port = {"port_ref": PORT, "contract_refs": [contract], **more}
    declare(made, "ports/book.yaml", contract, document)
    return made.edit(TOPOLOGY, lambda d: d["ports"]["outbound"].append(port))


class ClosureCase(QualificationCase):
    def opened(self, made: Any, tamper: Edit | None = None) -> Any:
        """The pack as it would read from disk, without the time that writing it costs."""
        made.base.mkdir(parents=True, exist_ok=True)  # the capture writes its donor there
        files = copy.deepcopy(made.files)
        capture = made.capture()
        if tamper is not None:
            tamper(capture)
        roots = {n: files[n] for n in (TOPOLOGY, REPOSITORY, WORKFLOW)}
        contents = SimpleNamespace(roots=roots, visible=files, json={})
        return Q.fidelity.Pack(made.pack, capture, made.source, contents)

    def judged(self, made: Any, tamper: Edit | None = None) -> tuple[Any, list[str]]:
        """The closure of one written pack, and the codes found from the pack alone."""
        pack = self.opened(made, tamper)
        found = closure.Closure(pack, Q.fidelity.Review())
        return found, [f.code for f in found.trace()]

    def facts(self, found: Any, **more: Any) -> dict[str, Any]:
        """What the bridge reports of the tally: its fixtures, laws and harness are read."""
        read = [name for name in found.sources if name.startswith("conformance/")]
        return {
            "checks": [{"check": "conformance_closure", "status": "passed"}],
            "consumption": {"observed": True, "readers": {name: ["passes.x"] for name in read}},
            "unread": [],
            "sections_not_covered": ["purpose"],
            **more,
        }

    def states(self, found: Any) -> dict[str, str]:
        return {source["path"]: source["state"] for source in found.source_states}


class TestCapabilityReachesAnOperation(ClosureCase):
    """SX-1: an accepted capability that only names its owner is not covered."""

    def test_capability_without_any_operation(self) -> None:
        made = self.specimen()
        made.write(lambda c: boundary(c).pop("realized_by"))
        finding = self.assert_repair(self.qualify(made), "OWNED_CAPABILITY_UNTRACED")
        self.assertEqual(finding["pointer"], OWNS)
        self.assertIn("whole_number_tally", finding["detail"])

    def test_each_owned_capability_is_judged_by_itself(self) -> None:
        made = self.specimen().edit(TOPOLOGY, lambda d: d["boundary"]["owns"].append("mailing"))
        found, codes = self.judged(made, lambda c: boundary(c)["realized_by"].pop())
        self.assertEqual(codes, ["OWNED_CAPABILITY_UNTRACED"])
        self.assertIn("mailing", found.findings[0].detail)

    def test_what_carries_a_capability(self) -> None:
        listed = "urn:disposable:tally:Listed:1.0"
        carriers = {
            "tally.sum": True,
            f"{PORT}::keep": True,
            "urn:disposable:tally:TallyRequest:1.0": True,
            f"{PORT}::forget": False,
            "disposable.tally-node": False,  # an owner
            "src/disposable_tally/service.py::TallyService": False,
            listed: False,  # declared and made public, and nothing that runs uses it
        }
        for operation, carried in carriers.items():
            with self.subTest(operation):
                made = S.node(self.base / str(len(operation)), "0" * 40)
                with_port(made)
                declare(made, "contracts/Listed.yaml", listed, {"schema": "x/1", "id": listed})
                made.edit(TOPOLOGY, lambda d: d["contracts"]["public"].append(listed))
                work = [{"what": OWNS, "operations": [operation]}]

                def carry(c: dict[str, Any], w: list[dict[str, Any]] = work) -> None:
                    boundary(c).update(realized_by=w)

                _, codes = self.judged(made, carry)
                expected = ["CAPABILITY_TRACE_INVALID", "OWNED_CAPABILITY_UNTRACED"]
                self.assertEqual(codes, [] if carried else expected)

    def test_verb_must_be_one_the_claim_says(self) -> None:
        said_or_not = {"exactly as written": True, "send e-mail": False, "": False, "e": False}
        for what, said in {**said_or_not, "exactly as writ": False}.items():
            with self.subTest(what):
                made = S.node(self.base / f"v{len(what)}", "0" * 40)
                verb = {"what": what, "operations": ["tally.sum"]}

                def say(c: dict[str, Any], v: dict[str, Any] = verb) -> None:
                    boundary(c)["realized_by"].append(v)

                found, codes = self.judged(made, say)
                self.assertEqual(codes, [] if said else ["CAPABILITY_TRACE_INVALID"])
                self.assertEqual(what in [c["subject"] for c in found.capabilities], said)

    def test_provided_capability_no_interface_offers(self) -> None:
        extra = {"capability_ref": "disposable.tally-node.capability/mail", "contract_refs": []}
        made = self.specimen().edit(TOPOLOGY, lambda d: d["capabilities"]["provides"].append(extra))
        found, codes = self.judged(made)
        self.assertEqual(codes, ["CAPABILITY_WITHOUT_OPERATION"])
        self.assertEqual(found.findings[0].pointer, "/capabilities/provides/1")

    def split(self, pointer: str) -> Edit:
        """Give one value of the topology a claim of its own."""

        def change(capture: dict[str, Any]) -> None:
            for claim in capture["claims"]:
                targets = [t for t in claim["expression"] if t["pointer"] == pointer]
                if targets and targets[0]["path"].endswith(TOPOLOGY):
                    claim["expression"].remove(targets[0])
                    capture["claims"].append({**claim, "id": "ALONE", "expression": targets})
                    capture["claims"][-1].pop("realized_by", None)
                    return

        return change

    def test_claim_that_reaches_only_text(self) -> None:
        cases = {
            "/purpose/statement": ["CLAIM_REACHES_ONLY_PROSE"],
            "/requirements/hard_constraints/0": ["CLAIM_REACHES_ONLY_PROSE"],
            "/boundary/does_not_own/0": [],  # what a product does not do needs no operation
            "/requirements/invariant_refs/0": [],
        }
        for pointer, expected in cases.items():
            with self.subTest(pointer):
                made = S.node(self.base / pointer.replace("/", "_"), "0" * 40)
                _, codes = self.judged(made, self.split(pointer))
                self.assertEqual(codes, expected)
        for block in (
            {"non_executable_architecture": [{"subject": "ALONE", "reason": "a motive"}]},
            {"non_executable_claims": [{"claim_id": "ALONE", "reason": "a motive"}]},
        ):
            with self.subTest(block):
                made = S.node(self.base / str(len(str(block))), "0" * 40)
                change = self.split("/purpose/statement")
                made.capture_extra = {"realization": block}
                self.assertEqual(self.judged(made, change)[1], [])

    def test_classified_capability_is_no_finding_and_stays_visible(self) -> None:
        gap = {"subject": OWNS, "state": "unsupported", "owner": "compiler", "reason": "no pass"}
        architecture = {"subject": OWNS, "reason": "a boundary, not a duty"}
        for name, entry in (("gaps", gap), ("non_executable_architecture", architecture)):
            with self.subTest(name):
                made = S.node(self.base / name, "0" * 40)
                made.capture_extra = {"realization": {name: [entry]}}
                found, codes = self.judged(made, lambda c: boundary(c).pop("realized_by"))
                self.assertEqual(codes, [])
                report = found.record({})
                shown = report["gaps" if name == "gaps" else "non_executable"]
                self.assertEqual([item["subject"] for item in shown], [OWNS])
                listed = [text for text in report["coverage"]["missing"] if OWNS in text]
                self.assertEqual(len(listed), name == "gaps")

    def test_classification_that_says_nothing(self) -> None:
        gap = {"subject": OWNS, "state": "unbound", "owner": "architecture", "reason": "open"}
        for change in (
            {"state": "fine"},
            {"state": "realized"},
            {"owner": ""},
            {"owner": "Unknown"},
            {"reason": " "},
            {"subject": "/boundary/owns/9"},
        ):
            with self.subTest(change):
                made = S.node(self.base / str(change), "0" * 40)
                made.capture_extra = {"realization": {"gaps": [{**gap, **change}]}}
                _, codes = self.judged(made, lambda c: boundary(c).pop("realized_by"))
                self.assertEqual(codes, ["GAP_MALFORMED", "OWNED_CAPABILITY_UNTRACED"])

    def test_exclusion_from_tracing_excuses_no_capability(self) -> None:
        made = self.specimen()
        made.untraced[(TOPOLOGY, OWNS)] = "coordinate: a name"
        found, codes = self.judged(made, lambda c: None)
        self.assertEqual(codes[-1], "OWNED_CAPABILITY_UNTRACED")
        self.assertIn("no accepted claim", found.findings[-1].detail)

    def test_value_kept_from_the_existing_product_is_not_a_new_claim(self) -> None:
        made, baseline = self.specimen("change")
        report = self.qualify(made.write(), baseline=str(baseline))
        self.assert_sound(report)


class TestDeclarationReachesACompilerPass(ClosureCase):
    """SX-10: a schedule or a configuration that nothing reads is reported as such."""

    def consumed(
        self, made: Any, tamper: Edit | None = None, **facts: Any
    ) -> tuple[Any, list[Any]]:
        found, codes = self.judged(made, tamper)
        self.assertEqual(codes, [])
        schema: dict[str, dict[str, dict[str, str]]] = {"properties": {"configuration": {}}}
        return found, found.consume(self.facts(found, **facts), schema)

    def test_the_sound_specimens_have_no_finding(self) -> None:
        found, findings = self.consumed(self.specimen())
        self.assertEqual(findings, [])
        self.assertEqual(
            self.states(found),
            {
                "conformance/fixture-cases.yaml": "realized",
                "conformance/harness-surface.yaml": "realized",
                "conformance/invariants.yaml": "realized",
                # The action uses both, and no behavior contract says what it does.
                "contracts/TallyRequest.yaml": "unproven",
                "contracts/TallyResult.yaml": "unproven",
            },
        )

    def test_schedule_nothing_reads(self) -> None:
        found, findings = self.consumed(with_schedule(self.specimen()))
        self.assertEqual([f.code for f in findings], ["INTENT_WITHOUT_CONSUMER"])
        self.assertTrue(findings[0].artifact.endswith(SCHEDULE))
        self.assertEqual(self.states(found)[SCHEDULE], "unconsumed")

    def test_source_that_only_names_itself_decided_nothing(self) -> None:
        for stated, count in (({}, 0), ({"jobs": []}, 0), ({"jobs": ["drive"]}, 1)):
            with self.subTest(stated):
                made = S.node(self.base / str(stated), "0" * 40)
                document = {"schema": "x/1", "id": SCHEDULE_REF, **stated}
                found, findings = self.consumed(declare(made, SCHEDULE, SCHEDULE_REF, document))
                self.assertEqual(len(findings), count)
                self.assertEqual(self.states(found)[SCHEDULE], "unconsumed")

    def test_being_listed_is_not_being_used(self) -> None:
        made = with_schedule(self.specimen())
        made.edit(TOPOLOGY, lambda d: d["contracts"]["public"].append(SCHEDULE_REF))
        self.assertEqual(len(self.consumed(made)[1]), 1)

    def test_the_same_schedule_once_something_uses_it(self) -> None:
        def cite(document: dict[str, Any]) -> None:
            document["ports"]["outbound"].append({"port_ref": PORT, "policy_ref": SCHEDULE_REF})

        uses = {
            "a port": (TOPOLOGY, cite),
            "a document a pass reads": (CASES, lambda d: d.update(clock_ref=SCHEDULE_REF)),
        }
        for why, (name, change) in uses.items():
            with self.subTest(why):
                made = S.node(self.base / why, "0" * 40)
                self.assertEqual(self.consumed(with_schedule(made).edit(name, change))[1], [])
        made = S.node(self.base / "read", "0" * 40)
        found, _ = self.judged(with_schedule(made))
        facts = self.facts(found)
        facts["consumption"]["readers"][SCHEDULE] = ["passes.schedule"]
        self.assertEqual(found.consume(facts, None), [])
        self.assertEqual(self.states(found)[SCHEDULE], "realized")

    def test_classified_schedule(self) -> None:
        gap = {"state": "unsupported", "owner": "compiler", "reason": "it has no schedules"}
        made = with_schedule(self.specimen())
        made.capture_extra = {"realization": {"gaps": [{"subject": SCHEDULE, **gap}]}}
        found, findings = self.consumed(made)
        self.assertEqual(findings, [])
        self.assertIn(f"admitted gap: {SCHEDULE}", found.record({})["coverage"]["missing"])

    def test_gap_the_compiler_contradicts(self) -> None:
        gap = {"state": "unconsumed", "owner": "compiler", "reason": "it is not read"}
        made = self.specimen()
        made.capture_extra = {"realization": {"gaps": [{"subject": CASES, **gap}]}}
        self.assertEqual([f.code for f in self.consumed(made)[1]], ["GAP_CONTRADICTED"])

    def test_topology_block_no_pass_reads(self) -> None:
        for block, state in (("configuration", "unsupported"), ("house_rules", "unconsumed")):
            with self.subTest(block):
                made = S.node(self.base / block, "0" * 40)
                made.edit(TOPOLOGY, lambda d, b=block: d.update({b: {"limit": "ten"}}))
                unread = [{"root": "topology", "block": block}]
                found, findings = self.consumed(made, unread=unread)
                self.assertEqual([f.pointer for f in findings], [f"/{block}"])
                self.assertEqual(found.blocks, [{"block": block, "state": state}])
        # How a repository is organized is not the product's intent; a reader is shown the block.
        made = S.node(self.base / "repository", "0" * 40)
        unread = [{"root": "repository", "block": "house_rules"}]
        self.assertEqual(self.consumed(made, unread=unread)[1], [])

    def test_without_reader_facts_the_state_is_unknown_and_nothing_is_accused(self) -> None:
        consumption = {"observed": False, "missing": "the build did not finish"}
        found, findings = self.consumed(with_schedule(self.specimen()), consumption=consumption)
        self.assertEqual(findings, [])
        self.assertEqual(self.states(found)[SCHEDULE], "unknown")
        self.assertIn("the build did not finish", " ".join(found.unknown))

    def test_behavior_contracts_follow_the_compilers_verdict(self) -> None:
        document = {"schema": "l9.behavior-contract/v1", "contract": {"ref": BEHAVIOR_REF}}
        row = {"check": "behavior_contract", "coordinate": BEHAVIOR_REF, "path": BEHAVIOR}
        cases = {
            "accepted": ({"status": "passed", "bound": True}, "realized", "realized", 0),
            "refused": ({"status": "refused", "bound": True}, "unproven", "unproven", 0),
            "named by nobody": ({"status": "passed", "bound": False}, "unbound", "realized", 1),
        }
        for why, (verdict, state, operation, count) in cases.items():
            with self.subTest(why):
                made = S.node(self.base / why, "0" * 40)
                declare(made, BEHAVIOR, BEHAVIOR_REF, document)
                action = {"behavior_contract_ref": BEHAVIOR_REF}
                made.edit(TOPOLOGY, lambda d, a=action: d["interfaces"]["actions"][0].update(a))
                found, findings = self.consumed(made, checks=[{**row, **verdict}])
                self.assertEqual(self.states(found)[BEHAVIOR], state)
                self.assertEqual(found.operations["tally.sum"]["state"], operation)
                self.assertEqual(self.states(found)["contracts/TallyRequest.yaml"], operation)
                self.assertEqual(len(findings), count)

    def test_port_operations(self) -> None:
        built = {"port_ref": PORT, "document": {"path": "stores/book.yaml"}}
        row = {"check": "port_realization", "status": "passed"}
        code = {"implementation_ref": "src/x.py::Book"}
        cases = {
            "nothing realizes it": ({}, [], "unbound"),
            "code nobody judged": (code, [], "unproven"),
            "a generated store": (code, [{**row, "realizations": [built]}], "realized"),
            "a generated port nothing is bound to": (
                code,
                [{**row, "realizations": [{**built, "unbound_operations": ["keep"]}]}],
                "unbound",
            ),
        }
        for why, (port, checks, state) in cases.items():
            with self.subTest(why):
                made = S.node(self.base / why, "0" * 40)
                found, findings = self.consumed(with_port(made, **port), checks=checks)
                self.assertEqual(found.operations[f"{PORT}::keep"]["state"], state)
                self.assertEqual(self.states(found)["ports/book.yaml"], state)
                self.assertEqual(findings, [])  # an unbound port is an obligation it declares


class TestSoundDeclarationsAreNotAccused(ClosureCase):
    """Audit of #2504 (F2504-1, F2504-2): nothing is lost here, and a compiler refuses none of it."""

    def consumed(self, made: Any, unread: list[dict[str, str]]) -> list[tuple[str, str | None]]:
        found, codes = self.judged(made)
        self.assertEqual(codes, [])
        facts = self.facts(found, unread=unread)
        return [(f.artifact, f.pointer) for f in found.consume(facts, None)]

    def test_shared_definition_a_used_contract_points_into(self) -> None:
        """``$ref: <id>#/$defs/<name>`` is how one JSON Schema uses a part of another."""
        shared = "urn:disposable:tally:Shared:1.0"
        document = {"$id": shared, "$defs": {"Whole": {"type": "integer"}}}
        for part, used in (("", True), ("#/$defs/Whole", True), (None, False)):
            with self.subTest(part):
                made = S.node(self.base / f"shared{part is None}{len(part or '')}", "0" * 40)
                declare(made, "contracts/Shared.yaml", shared, document)
                if part is not None:
                    left = {"properties": {"left": {"$ref": f"{shared}{part}"}}}
                    made.edit("contracts/TallyRequest.yaml", lambda d, v=left: d.update(v))
                accused = [("product/contracts/Shared.yaml", None)]
                self.assertEqual(self.consumed(made, []), [] if used else accused)

    def test_block_that_states_nothing_loses_nothing(self) -> None:
        unread = [{"root": "topology", "block": "configuration"}]
        cases: dict[str, tuple[Any, bool]] = {
            "no field": ({}, True),
            "only empty lists": ({"required": [], "optional": [], "forbidden": []}, True),
            "one name": ({"required": ["TALLY_LIMIT"], "optional": []}, False),
        }
        for why, (block, empty) in cases.items():
            with self.subTest(why):
                made = S.node(self.base / why, "0" * 40)
                made.edit(TOPOLOGY, lambda d, b=block: d.update(configuration=b))
                accused = [("product/product-topology.yaml", "/configuration")]
                self.assertEqual(self.consumed(made, unread), [] if empty else accused)


class TestTwinRunThatStoppedEarly(unittest.TestCase):
    """The comparison counts only when the twin got exactly as far as the run it explains."""

    def test_no_reader_is_named_without_a_complete_comparison(self) -> None:
        rows = [["product_build", "passed"], ["conformance_closure", "passed"]]
        decoy = {f"x/{T.B.DECOY}": [["index", "all"]]}
        for reached, observed in ((rows, True), (rows[:1], False), ([rows[0], ["y", "z"]], False)):
            with self.subTest(reached):
                output = json.dumps({"opened": decoy, "reached": reached}).encode()
                twin = T.B.Twin.__new__(T.B.Twin)
                twin.declared = ["x/a.yaml"]
                done = {"returncode": 0, "communicate": lambda text=output: (text, None)}
                twin.process = SimpleNamespace(**done)
                checks = T.B.Checks(ValueError)
                for check, status in rows:
                    checks.add(check, status)
                checks.add("behavior_contract", "refused")  # asked beside the build, by one run
                found = {"x/a.yaml": {("index", "all"), ("resolve", "passes.x")}}
                facts = twin.compared(checks, found)
                self.assertEqual(facts["observed"], observed)
                self.assertEqual(
                    facts.get("readers"), {"x/a.yaml": ["passes.x"]} if observed else None
                )


class TestCoverageIsNeverClaimedEarly(ClosureCase):
    def test_every_open_boundary_is_named(self) -> None:
        made = self.specimen()
        found, _ = self.judged(made)
        found.consume(self.facts(found), None)
        sound = {"source_reference_matched": True, "omission_inventory_reconciled": True}
        said = found.record(sound)["coverage"]
        self.assertFalse(said["full"])  # the compiler has no report of consumed root values
        self.assertNotIn("donor", " ".join(said["missing"]))
        for lost in sound:
            with self.subTest(lost):
                missing = found.record({**sound, lost: False})["coverage"]["missing"]
                self.assertEqual(len(missing), len(said["missing"]) + 1)

    def test_the_report_carries_it_and_the_outcome_does_not_read_it(self) -> None:
        report = self.qualify(self.specimen().write())
        self.assert_sound(report)
        shown = report["executable_closure"]
        self.assertFalse(shown["coverage"]["full"])
        self.assertEqual({item["state"] for item in shown["operations"]}, {"unknown"})
        self.assertEqual(
            report["for_review"]["capabilities_and_their_operations"][0]["what"],
            "whole_number_tally",
        )
        self.assertIsNone(self.qualify(self.specimen_of_a_concept())["executable_closure"])

    def specimen_of_a_concept(self) -> Any:
        made = S.concept(self.base / "concept", "0" * 40)
        return made.write()


class TestAttributionOfContractVerdicts(ClosureCase):
    """A verdict on a contract names its owner, and never hides that the build stopped early."""

    def attributed(self, *rows: dict[str, Any], document: Any = None) -> list[Any]:
        made = self.specimen()
        if document is not None:
            declare(made, BEHAVIOR, BEHAVIOR_REF, document)
        pack = self.opened(made)
        result = Q.Qualification()
        Q.Attribution(result, pack, list(rows), {}).run()
        return [f for f in result.findings if f.code != "NATIVE_CHECKS_INCOMPLETE"]

    row = {
        "check": "behavior_contract",
        "status": "refused",
        "coordinate": BEHAVIOR_REF,
        "path": BEHAVIOR,
        "result": "unresolved",
        "detail": "refused",
    }

    def test_broken_rule_is_quoted_from_the_compiler(self) -> None:
        broken = {"rule": "names_are_declared", "path": "$.finish", "detail": "no outcome 'x'"}
        echo = {"rule": "r", "path": "$", "detail": "an echo", "follows_from": broken}
        (finding,) = self.attributed({**self.row, "violations": [broken, echo]})
        self.assertNotIn("an echo", finding.detail)
        self.assertEqual((finding.code, finding.owner), ("BEHAVIOR_CONTRACT_REFUSED", "expression"))
        for said in ("names_are_declared", "$.finish", "no outcome 'x'"):
            self.assertIn(said, finding.detail)
        self.assertTrue(finding.artifact.endswith(BEHAVIOR))

    def test_contract_its_owner_has_not_accepted(self) -> None:
        document: dict[str, object] = {
            "schema": "l9.behavior-contract/v1",
            "contract": {"status": "candidate"},
        }
        (finding,) = self.attributed(self.row, document=document)
        self.assertEqual(finding.owner, "architecture")
        document["unresolved"] = [{"id": "open"}]  # a question that is a finding already
        self.assertEqual(self.attributed(self.row, document=document), [])

    def test_compiler_without_the_pass_is_the_compilers_gap(self) -> None:
        lacks = {"check": "behavior_contract", "status": "unavailable", "detail": "no such pass"}
        (finding,) = self.attributed(lacks)
        self.assertEqual((finding.code, finding.owner), ("COMPILER_CAPABILITY_GAP", "compiler"))

    def test_refused_contract_does_not_explain_missing_checks(self) -> None:
        pack = self.opened(self.specimen())
        result = Q.Qualification()
        Q.Attribution(result, pack, [self.row], {}).run()
        self.assertIn("NATIVE_CHECKS_INCOMPLETE", [f.code for f in result.findings])


if __name__ == "__main__":
    unittest.main()
