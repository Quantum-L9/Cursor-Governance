"""A native value is read as what its place declares: a symbol, a test datum, an id or a digest.

Every false finding has its control: the same shape with a real defect in it is still refused.
The specimens are synthetic. The authority is a throwaway repository whose two schemas keep only
the lines of ``Quantum-L9/.github`` these checks read; ``test_native_qualification.py`` asks the
real ones.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

TESTS = Path(__file__).resolve().parent
sys.dont_write_bytecode = True


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


T = load("l9_expression_qualification_tests", TESTS / "test_qualification.py")
if TYPE_CHECKING:
    from test_qualification import QualificationCase
else:
    QualificationCase = T.QualificationCase
S = T.S
TOPOLOGY, REPOSITORY, WORKFLOW, CASES = T.TOPOLOGY, T.REPOSITORY, T.WORKFLOW, T.CASES
BEHAVIOR, BEHAVIOR_REF = "behavior/tally.sum.yaml", "disposable.tally.behavior/sum@1"
RECORD = "contracts/Answer.yaml"
RESULT, RESULT_REF = "contracts/TallyResult.yaml", "urn:disposable:tally:TallyResult:1.0"
Edit = Callable[[Any], Any]


def classes(*values: str) -> dict[str, Any]:
    return {
        "type": "array",
        "items": {"type": "object", "properties": {"class": {"enum": list(values)}}},
    }


SCHEMAS = {
    "behavior_contract.schema.yaml": {
        "artifact_id": "l9.schema/behavior-contract@1",
        "properties": {
            "schema": {"const": "l9.behavior-contract/v1"},
            "contract": {"type": "object", "properties": {"owner": {"type": "semantic_ref"}}},
            "ports": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "operations": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {"outcomes": classes("committed", "unknown")},
                            },
                        }
                    },
                },
            },
            "outcomes": classes("success", "refusal", "unknown"),
        },
    },
    "product_topology.schema.yaml": {
        "artifact_id": "l9.schema/product-topology@1",
        "properties": {"schema": {"const": "l9.product-topology/v1"}},
        "product_file_resolution": {
            "applies_to": [
                "properties.conformance.fields.fixture_case_refs",
                "properties.conformance.fields.harness_surface_ref",
                "properties.contracts.fields.behavior",
            ]
        },
    },
}


def behavior() -> dict[str, Any]:
    """The tally again, now with a mood that may be ``unknown`` and a commit nobody answered."""
    return {
        "schema": "l9.behavior-contract/v1",
        "contract": {"ref": BEHAVIOR_REF, "owner": "disposable.tally-node", "statement": "Sum."},
        "operation": {"kind": "interface_action", "ref": "tally.sum"},
        "enums": [{"id": "mood", "values": ["calm", "unknown"]}],
        "inputs": [
            {"name": "mood", "from": "request", "path": ["context", "mood"], "sort": "mood"},
            {"name": "label", "from": "request", "path": ["label"], "sort": "string"},
        ],
        "ports": [
            {
                "port_ref": "disposable.tally.port/book",
                "operations": [
                    {
                        "operation": "keep",
                        "class": "commit",
                        "outcomes": [
                            {"outcome": "kept", "class": "committed", "fields": []},
                            {"outcome": "unanswered", "class": "unknown", "fields": []},
                        ],
                    }
                ],
            }
        ],
        "steps": [
            {
                "guard": {
                    "require": {
                        "op": "eq",
                        "args": [{"var": "input.mood"}, {"sym": "unknown", "sort": "mood"}],
                    }
                }
            }
        ],
        "outcomes": [
            {
                "id": "summed",
                "class": "success",
                "result": {
                    "record": {
                        "mood": {"var": "input.mood"},
                        "next": {"sym": "unknown", "sort": "mood"},
                        "label": {"var": "input.label"},
                    }
                },
            },
            {"id": "undecided", "class": "unknown", "result": {"record": {}}},
        ],
    }


class InterpretationCase(QualificationCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.shared = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.shared.cleanup)
        cls.authority = T.Authority(Path(cls.shared.name))
        cls.authority.first = cls.authority.commit({**T.LEDGERS, **SCHEMAS})

    def with_behavior(self, name: str = "made") -> Any:
        made = S.node(self.base / name, self.authority.first, self.authority.root)
        made.files[BEHAVIOR] = behavior()
        made.files[RECORD] = {
            "schema": "disposable.tally/answer@1",
            "id": "urn:disposable:tally:Answer:1.0",
            "fields": {"mood": {"type": "string", "values": ["calm", "unknown"]}},
            "outcomes": {"undecided": {"class": "unknown"}},
        }
        sources = [
            {"path": BEHAVIOR, "semantic_role": "behavior", "coordinate": BEHAVIOR_REF},
            {"path": RECORD, "semantic_role": "record", "coordinate": made.files[RECORD]["id"]},
        ]
        made.edit(
            REPOSITORY, lambda d: d["source_surfaces"]["authoritative"]["domain"].extend(sources)
        )
        made.edit(
            TOPOLOGY,
            lambda d: d["contracts"].update(behavior=[{"ref": BEHAVIOR_REF, "digest": "sha256:0"}]),
        )

        def ask(document: dict[str, Any]) -> None:
            case = document["fixture_cases"][0]
            case["when"]["steps"][0]["request"]["context"] = {"mood": "unknown"}
            for path in ("mood", "next"):
                case["expect"]["assertions"].append(
                    {
                        "id": path,
                        "law_ref": "TALLY-SUM-001",
                        "target": {"kind": "step", "ref": "sum", "path": path},
                        "predicate": "equals",
                        "operand": "unknown",
                    }
                )

        def wait(document: dict[str, Any]) -> None:
            document["state_machine"]["states"]["unknown"] = {"class": "executing"}
            document["transitions"].update(
                nobody_answered={"from": "checked", "to": "unknown", "guard": "nobody_answered"},
                read_back={"from": "unknown", "to": "summed", "guard": "read_back"},
            )

        return made.edit(CASES, ask).edit(WORKFLOW, wait)


class TestUnknownAsASymbol(InterpretationCase):
    """SX-2: the word is a decided name where its place declares it, and a gap everywhere else."""

    def test_declared_symbols_are_no_open_question(self) -> None:
        self.assert_sound(self.qualify(self.with_behavior().write()))

    def test_the_same_word_where_nothing_declares_it_is_still_an_erased_question(self) -> None:
        step = "/fixture_cases/0/when/steps/0/request"
        cases: dict[str, tuple[str, str, Edit]] = {
            "free text of a behavior contract": (
                BEHAVIOR,
                "/contract/statement",
                lambda d: d["contract"].update(statement="Unknown"),
            ),
            "its owner": (
                BEHAVIOR,
                "/contract/owner",
                lambda d: d["contract"].update(owner="unknown"),
            ),
            "a class in another spelling than the schema's": (
                BEHAVIOR,
                "/outcomes/1/class",
                lambda d: d["outcomes"][1].update({"class": "Unknown"}),
            ),
            "an enumeration with nothing to choose from": (
                BEHAVIOR,
                "/enums/0/values/0",
                lambda d: d["enums"][0].update(values=["unknown"]),
            ),
            "a symbol its enumeration lacks": (
                BEHAVIOR,
                "/steps/0/guard/require/args/1/sym",
                lambda d: d["enums"][0].update(values=["calm", "angry"]),
            ),
            "a class of an outcome no behavior contract declares": (
                RECORD,
                "/outcomes/invented/class",
                lambda d: d["outcomes"].update(invented={"class": "unknown"}),
            ),
            "a field of a product contract": (
                RECORD,
                "/fields/mood/type",
                lambda d: d["fields"]["mood"].update(type="unknown"),
            ),
            "a state the workflow does not declare": (
                WORKFLOW,
                "/transitions/read_back/from",
                lambda d: d["state_machine"]["states"].pop("unknown"),
            ),
            "a workflow value that names no state": (
                WORKFLOW,
                "/recovery/rule",
                lambda d: d["recovery"].update(rule="unknown"),
            ),
            "a test value of a field with no enumeration": (
                CASES,
                f"{step}/label",
                lambda d: d["fixture_cases"][0]["when"]["steps"][0]["request"].update(
                    label="unknown"
                ),
            ),
            "an expected value of a field with no enumeration": (
                CASES,
                "/fixture_cases/0/expect/assertions/1/operand",
                lambda d: d["fixture_cases"][0]["expect"]["assertions"][1]["target"].update(
                    path="label"
                ),
            ),
        }
        for why, (name, pointer, change) in cases.items():
            with self.subTest(why):
                made = self.with_behavior(why.replace(" ", "-")).edit(name, change)
                report = self.qualify(made.write())
                self.assert_repair(report, "UNKNOWN_ERASED")
                at = [f["pointer"] for f in report["findings"] if f["code"] == "UNKNOWN_ERASED"]
                self.assertIn(pointer, at)

    def test_no_schema_no_symbol(self) -> None:
        # The class is a symbol because the pinned authority says so, not because it looks like one.
        made = S.node(self.base / "bare", self.authority.second, self.authority.root)
        made.files[BEHAVIOR] = behavior()
        made.edit(
            REPOSITORY,
            lambda d: d["source_surfaces"]["authoritative"]["domain"].append(
                {"path": BEHAVIOR, "semantic_role": "behavior", "coordinate": BEHAVIOR_REF}
            ),
        )
        report = self.qualify(made.write())
        at = [f["pointer"] for f in report["findings"] if f["code"] == "UNKNOWN_ERASED"]
        self.assertEqual(at, ["/outcomes/1/class", "/ports/0/operations/0/outcomes/1/class"])

    def test_enumeration_of_a_json_schema(self) -> None:
        for offered, sound in ((["calm", "unknown"], True), (["Unknown"], False)):
            with self.subTest(offered):
                made = self.with_json(str(sound), mood={"type": "string", "enum": offered})
                made.edit(
                    CASES,
                    lambda d, v=offered[-1]: d["fixture_cases"][0]["when"]["steps"][0][
                        "request"
                    ].update(mood=v),
                )
                report = self.qualify(made.write())
                if sound:
                    self.assert_sound(report)
                else:
                    self.assert_repair(report, "UNKNOWN_ERASED")

    def with_json(self, name: str, **properties: Any) -> Any:
        return as_json(
            S.node(self.base / name, self.authority.first, self.authority.root), properties
        )


def as_json(made: Any, properties: dict[str, Any] | None = None) -> Any:
    """The request contract as a JSON Schema file under the same identifier."""
    del made.files[T.REQUEST]
    made.files["contracts/TallyRequest.json"] = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": T.REQUEST_REF,
        "type": "object",
        "properties": {"entries": {"type": "array"}, **(properties or {})},
    }

    def move(document: dict[str, Any]) -> None:
        for entry in document["source_surfaces"]["authoritative"]["domain"]:
            if entry["path"] == T.REQUEST:
                entry["path"] = "contracts/TallyRequest.json"

    return made.edit(REPOSITORY, move)


class TestJsonContracts(InterpretationCase):
    """SKL-1: the compiler reads a JSON contract like a YAML one, and so does this stage."""

    def codes(self, report: dict[str, Any]) -> list[str]:
        return [f["code"] for f in report["findings"] if f["owner"] == "expression"]

    def undeclared(self, made: Any) -> Any:
        """Without the coordinate, only the file itself can say which contract it is."""

        def forget(document: dict[str, Any]) -> None:
            for entry in document["source_surfaces"]["authoritative"]["domain"]:
                if "TallyRequest" in entry["path"]:
                    entry.pop("coordinate")

        return made.edit(REPOSITORY, forget)

    def test_identifier_resolves_from_either_format(self) -> None:
        for name, convert in (("yaml", lambda m: m), ("json", as_json)):
            with self.subTest(name):
                made = S.node(self.base / name, self.authority.first, self.authority.root)
                self.assert_sound(self.qualify(self.undeclared(convert(made)).write()))

    def test_values_of_a_listed_json_contract_are_traced(self) -> None:
        made = as_json(self.specimen())
        path = "contracts/TallyRequest.json"
        made.untraced[(path, "/type")] = "sensible default"
        finding = self.assert_repair(self.qualify(made.write()), "FABRICATED_OR_UNPROVEN_VALUE")
        self.assertEqual(finding["artifact"], f"{S.SOURCE}/{path}")

    def test_unchanged_json_of_the_existing_product_still_declares_its_identifier(self) -> None:
        made, baseline = S.change(self.base, self.authority.first, self.authority.root)
        made = self.undeclared(as_json(made))
        document = made.files.pop("contracts/TallyRequest.json")
        made.write()
        for root in (baseline, made.pack / S.SOURCE):
            (root / "contracts/TallyRequest.yaml").unlink(missing_ok=True)
            (root / "contracts/TallyRequest.json").write_text(json.dumps(document))
        report = self.qualify(made, baseline=str(baseline))
        self.assertNotIn("UNRESOLVED_REFERENCE", self.codes(report))
        self.assertNotIn("UNTRACEABLE_COMPILER_INPUT", self.codes(report))

    def test_json_that_declares_something_else_resolves_nothing(self) -> None:
        def other(made: Any) -> None:
            made.files["contracts/TallyRequest.json"].update({"$id": T.GHOST})

        made = self.undeclared(as_json(self.specimen()))
        other(made)
        self.assert_repair(self.qualify(made.write()), "UNRESOLVED_REFERENCE")

    def test_json_whose_identifier_is_not_its_coordinate(self) -> None:
        made = as_json(self.specimen())
        made.files["contracts/TallyRequest.json"].update({"$id": T.GHOST})
        self.assert_repair(self.qualify(made.write()), "IDENTITY_MISMATCH")

    def test_json_that_does_not_read_one_way_only(self) -> None:
        for why, text in (
            ("a repeated key", f'{{"$id": "{T.GHOST}", "$id": "{T.REQUEST_REF}"}}'),
            ("no JSON at all", '{"$id": '),
        ):
            with self.subTest(why):
                made = S.node(self.base / why, self.authority.first, self.authority.root)
                made = self.undeclared(as_json(made)).write()
                (made.pack / S.SOURCE / "contracts/TallyRequest.json").write_text(text)
                report = self.qualify(made)
                self.assert_repair(report, "UNTRACEABLE_COMPILER_INPUT")
                self.assert_repair(report, "UNRESOLVED_REFERENCE")

    def test_changed_json_of_the_existing_product_loses_no_meaning_silently(self) -> None:
        made, baseline = S.change(self.base, self.authority.first, self.authority.root)
        made = as_json(made)
        (baseline / "contracts/TallyRequest.json").write_text(
            json.dumps({**made.files["contracts/TallyRequest.json"], "additionalProperties": False})
        )
        spec = baseline / REPOSITORY
        spec.write_text(spec.read_text().replace("TallyRequest.yaml", "TallyRequest.json"))
        report = self.qualify(made.write(), baseline=str(baseline))
        lost = [f["pointer"] for f in report["findings"] if f["code"] == "BASELINE_MEANING_LOST"]
        self.assertIn("/additionalProperties", lost)


class TestDigestReferences(InterpretationCase):
    """SX-4 and SKL-2: a digest is compared with the bytes it names, never looked up as an id."""

    def test_digest_of_the_exact_file(self) -> None:
        report = self.qualify(self.with_behavior().write())
        self.assert_sound(report)

    def test_tampered_artifact(self) -> None:
        for name, pointer in (
            (BEHAVIOR, "/contracts/behavior/0/digest"),
            (CASES, "/conformance/fixture_case_refs/0/digest"),
        ):
            with self.subTest(name):
                made = self.with_behavior(Path(name).stem).write()
                target = made.pack / S.SOURCE / name
                target.write_text(target.read_text() + "# one more line\n")
                finding = self.assert_repair(self.qualify(made), "REFERENCE_DIGEST_MISMATCH")
                self.assertEqual(finding["pointer"], pointer)
                S.fidelity.rebind(made.pack)
                self.assert_sound(self.qualify(made))

    def test_reference_to_a_file_that_is_not_there(self) -> None:
        def surfaces(document: dict[str, Any]) -> list[dict[str, Any]]:
            entries: list[dict[str, Any]] = document["source_surfaces"]["authoritative"]["domain"]
            return entries

        def twice(document: dict[str, Any]) -> None:
            surfaces(document).append(
                {"path": RECORD, "semantic_role": "record", "coordinate": BEHAVIOR_REF}
            )

        def nowhere(document: dict[str, Any]) -> None:
            surfaces(document)[:] = [
                e for e in surfaces(document) if e.get("coordinate") != BEHAVIOR_REF
            ]

        def gone(document: dict[str, Any]) -> None:
            for entry in surfaces(document):
                if entry.get("coordinate") == BEHAVIOR_REF:
                    entry["path"] = "behavior/gone.yaml"

        for why, change in (("undeclared", nowhere), ("ambiguous", twice), ("missing", gone)):
            with self.subTest(why):
                made = self.with_behavior(why).edit(REPOSITORY, change)
                report = self.qualify(made.write())
                self.assert_repair(report, "UNRESOLVED_REFERENCE")
                at = [
                    f["pointer"] for f in report["findings"] if f["code"] == "UNRESOLVED_REFERENCE"
                ]
                self.assertEqual(at, ["/contracts/behavior/0/ref"])

    def test_digest_where_an_identifier_belongs(self) -> None:
        # The digest of a real file of the pack is still no name of a contract.
        made = self.with_behavior().write()
        path = made.pack / S.SOURCE / TOPOLOGY
        digest = S.yaml.safe_load(path.read_text())["contracts"]["behavior"][0]["digest"]
        made.edit(TOPOLOGY, lambda d: d["contracts"]["consumed"].append(digest))
        finding = self.assert_repair(self.qualify(made.write()), "UNRESOLVED_REFERENCE")
        self.assertEqual(finding["pointer"], "/contracts/consumed/1")


class TestUndeclaredUnknownIsStillRefused(InterpretationCase):
    """Audit of #2482: a key called ``values`` or ``enum`` declares nothing by its name alone.

    Rule 6 of the lane says a test value is a symbol where the operation's contract enumerates it. In a
    root the authority's schema says what a place is. ``main`` reports every pointer below.
    """

    def erased(self, name: str, file: str, change: Edit) -> list[str]:
        made = self.with_behavior(name).edit(file, change)
        report = self.qualify(made.write())
        return [f["pointer"] for f in report["findings"] if f["code"] == "UNKNOWN_ERASED"]

    def test_a_list_is_no_enumeration_because_of_its_key(self) -> None:
        def sent(document: dict[str, Any], key: str) -> None:
            step = document["fixture_cases"][0]["when"]["steps"][0]
            step["request"][key] = ["unknown", "30"]

        for key in ("values", "enum"):

            def request(d: dict[str, Any], k: str = key) -> None:
                sent(d, k)

            def recovery(d: dict[str, Any], k: str = key) -> None:
                d["recovery"].update({k: ["unknown", "30s"]})

            def purpose(d: dict[str, Any], k: str = key) -> None:
                d["purpose"].update({k: ["unknown", "sum"]})

            cases: dict[str, tuple[str, str, Edit]] = {
                "test data the contract does not enumerate": (
                    CASES,
                    f"/fixture_cases/0/when/steps/0/request/{key}/0",
                    request,
                ),
                "a workflow value nobody decided": (
                    WORKFLOW,
                    f"/recovery/{key}/0",
                    recovery,
                ),
                "a topology value nobody decided": (
                    TOPOLOGY,
                    f"/purpose/{key}/0",
                    purpose,
                ),
            }
            for number, (why, (file, pointer, change)) in enumerate(cases.items()):
                with self.subTest(why, key=key):
                    self.assertIn(pointer, self.erased(f"{key}-{number}", file, change))

    def test_a_malformed_fixture_still_gets_its_report(self) -> None:
        def cases_by_name(document: dict[str, Any]) -> None:
            document["fixture_cases"] = {"one": {"when": {"request": {"mood": "unknown"}}}}

        def assertions_by_name(document: dict[str, Any]) -> None:
            document["fixture_cases"][0]["expect"]["assertions"] = {"one": {"operand": "unknown"}}

        for number, (pointer, change) in enumerate(
            (
                ("/fixture_cases/one/when/request/mood", cases_by_name),
                ("/fixture_cases/0/expect/assertions/one/operand", assertions_by_name),
            )
        ):
            with self.subTest(pointer):
                self.assertIn(pointer, self.erased(f"malformed-{number}", CASES, change))
