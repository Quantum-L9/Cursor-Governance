"""A real compiler says which contract it accepts and which source it reads.

Needs the two checkouts ``test_native_qualification.py`` names, and is skipped without them.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

TESTS = Path(__file__).resolve().parent


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


if TYPE_CHECKING:
    import test_native_qualification as N
else:  # the module, not its test class: a loader runs every test class it finds here
    N = load("l9_native_qualification_tests", TESTS / "test_native_qualification.py")
TOPOLOGY, REPOSITORY, CASES = N.TOPOLOGY, N.REPOSITORY, N.CASES
BEHAVIOR, BEHAVIOR_REF = "behavior/tally.yaml", "disposable.tally.behavior/tally@1"
REQUEST, RESULT = (f"urn:disposable:tally:Tally{part}:1.0" for part in ("Request", "Result"))
FALSIFYING = Path(N.COMPILER, "tests/fixtures/synthetic_behavior_node/candidate")
Edit = Callable[[dict[str, Any]], Any]


def behavior() -> dict[str, Any]:
    """The tally of two numbers, stated whole: every outcome is declared, reached and typed."""

    def outcome(ident: str, kind: str, **record: Any) -> dict[str, Any]:
        coded = {"reason_code": "INVALID"} if kind == "refusal" else {}
        result = {"record": {"outcome": {"const": ident}, **record}}
        return {"id": ident, "class": kind, "contract": "result", **coded, "result": result}

    def number(name: str) -> dict[str, Any]:
        path = {"name": name, "from": "request", "path": [name], "sort": "int"}
        return {**path, "optional": False, "nullable": False}

    return {
        "schema": "l9.behavior-contract/v1",
        "contract": {
            "ref": BEHAVIOR_REF,
            "owner": "disposable.tally-node",
            "status": "authoritative",
            "statement": "Add two whole numbers.",
            "source": {"artifact": "disposable/tally.md", "locator": "sum", "revision": "one"},
        },
        "operation": {
            "kind": "interface_action",
            "ref": "tally.sum",
            "request_contract_ref": REQUEST,
            "result_contract_ref": RESULT,
        },
        "enums": [],
        "inputs": [number("left"), number("right")],
        "ports": [],
        "invalid_input": "rejected",
        "steps": [
            {
                "guard": {
                    "require": {"op": "ge", "args": [{"var": "input.left"}, {"const": 0}]},
                    "otherwise": {"outcome": "below"},
                }
            },
            {
                "derive": {
                    "name": "total",
                    "sort": "int",
                    "value": {"op": "add", "args": [{"var": "input.left"}, {"var": "input.right"}]},
                }
            },
        ],
        "finish": {"outcome": "ok"},
        "effects": [],
        "outcomes": [
            outcome("ok", "success", total={"var": "total"}),
            outcome("below", "success"),
            outcome("rejected", "refusal"),
        ],
        "idempotency": {"mode": "none"},
        "unresolved": [],
    }


@unittest.skipUnless(
    N.COMPILER and N.AUTHORITY, "set L9_SEMANTIC_COMPILER_SRC and L9_AUTHORITY_ROOT to run"
)
class NativeClosureCase(N.TestNativeQualification):
    """The helpers of the native suite, without running its tests a second time."""

    judges_behavior: bool

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        passes = Path(N.COMPILER, "src/l9_semantic_compiler/passes")
        cls.judges_behavior = (passes / "behavior_contract.py").is_file()

    def declare(self, made: Any, path: str, coordinate: str, document: dict[str, Any]) -> Any:
        made.files[path] = document
        entry = {"path": path, "semantic_role": "declaration", "coordinate": coordinate}
        return made.edit(
            REPOSITORY, lambda d: d["source_surfaces"]["authoritative"]["domain"].append(entry)
        )

    def with_behavior(
        self, change: Edit | None = None, name: str = "made", kind: str = "node"
    ) -> Any:
        made = getattr(self.make, kind)(self.base / name, self.revision, Path(N.AUTHORITY))
        document = behavior()
        if change is not None:
            change(document)
        self.declare(made, BEHAVIOR, BEHAVIOR_REF, document)

        def bind(topology: dict[str, Any]) -> None:
            topology["contracts"]["behavior"] = [{"ref": BEHAVIOR_REF, "digest": "sha256:0"}]
            (operation,) = self.make.fidelity.public_operations(topology)
            operation["behavior_contract_ref"] = BEHAVIOR_REF

        return made.edit(TOPOLOGY, bind)

    def sources(self, report: dict[str, Any]) -> dict[str, dict[str, Any]]:
        return {source["path"]: source for source in report["executable_closure"]["sources"]}

    def refused(self, report: dict[str, Any]) -> list[str]:
        return [f["detail"] for f in report["findings"] if f["code"] == "BEHAVIOR_CONTRACT_REFUSED"]


for inherited in [name for name in dir(NativeClosureCase) if name.startswith("test_")]:
    setattr(NativeClosureCase, inherited, None)


class TestThreeWaysToLoseIntent(NativeClosureCase):
    def test_capability_without_an_operation(self) -> None:
        def forget(capture: dict[str, Any]) -> None:
            for claim in capture["claims"]:
                claim.pop("realized_by", None)

        made = self.specimen("node").write(forget)
        report = self.qualify(made)
        self.assertEqual([f["code"] for f in report["findings"]], ["OWNED_CAPABILITY_UNTRACED"])
        self.assertEqual(report["outcome"], "REPAIR_REQUIRED")

    def test_function_with_an_outcome_its_contract_does_not_declare_or_never_reaches(self) -> None:
        if not self.judges_behavior:
            self.skipTest("this compiler does not judge behavior contracts; that gap is reported")
        cases: dict[str, tuple[Edit, str]] = {
            "undeclared": (lambda d: d["finish"].update(outcome="nowhere"), "nowhere"),
            "needed and omitted": (lambda d: d["outcomes"].pop(1), "below"),
            "declared and never reached": (
                lambda d: d["outcomes"].append({**d["outcomes"][1], "id": "spare"}),
                "spare",
            ),
        }
        for why, (change, name) in cases.items():
            with self.subTest(why):
                made = self.with_behavior(change, why)
                finding = self.assert_repair(made.write(), "BEHAVIOR_CONTRACT_REFUSED")
                self.assertIn(name, finding["detail"])
                self.assertEqual(finding["artifact"], f"{self.make.SOURCE}/{BEHAVIOR}")

    def test_schedule_and_configuration_nothing_consumes(self) -> None:
        made = self.specimen("node")
        schedule = {"schema": "disposable.tally/schedule@1", "id": "urn:disposable:tally:s:1.0"}
        self.declare(made, "schedule.yaml", schedule["id"], {**schedule, "every": "minute"})
        made.edit(TOPOLOGY, lambda d: d.update(configuration={"limit": "ten entries"}))
        report = self.qualify(made.write())
        found = [f for f in report["findings"] if f["code"] == "INTENT_WITHOUT_CONSUMER"]
        places = {(f["artifact"].rsplit("/", 1)[-1], f["pointer"]) for f in found}
        self.assertEqual(places, {("schedule.yaml", None), (TOPOLOGY, "/configuration")})
        self.assertEqual(report["outcome"], "REPAIR_REQUIRED")
        self.assertEqual(self.sources(report)["schedule.yaml"]["read_by"], [])


class TestSoundPacksHaveNoFinding(NativeClosureCase):
    def test_real_operation_and_consumed_declarations(self) -> None:
        for kind in ("node", "dependency"):
            with self.subTest(kind):
                made = getattr(self.make, kind)(self.base / kind, self.revision, Path(N.AUTHORITY))
                report = self.qualify(made.write())
                self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")
                if report["findings"]:
                    continue  # this compiler lacks a pass, and says so
                for path, source in self.sources(report).items():
                    # The twin run removed who opens every file: only the contracts, which an
                    # operation uses and no pass interprets, are left without a reader.
                    self.assertEqual(bool(source["read_by"]), path.startswith("conformance/"), path)
                    self.assertTrue(source["read_by"] or source["used_by"], path)

    def test_architecture_nothing_executes_when_it_is_marked(self) -> None:
        made = self.specimen("node")
        reason = {"reason": "it says why, not what"}
        charter = {"schema": "disposable.tally/charter@1", "id": "urn:disposable:tally:c:1.0"}
        self.declare(made, "charter.yaml", charter["id"], {**charter, "why": "Trust is lent."})
        made.capture_extra = {
            "realization": {"non_executable_architecture": [{"subject": "charter.yaml", **reason}]}
        }
        report = self.qualify(made.write())
        self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")
        self.assertEqual(
            report["for_review"]["intent_nothing_executes"], [{"subject": "charter.yaml", **reason}]
        )

    def test_valid_behavior_contract(self) -> None:
        def offer(document: dict[str, Any]) -> None:
            surface = {"kind": "public_programmatic_surface", "ref": "tally"}
            document["operation"].update(surface, result_contract_ref=REQUEST)

        made = self.with_behavior(offer, kind="dependency")
        # The binding whose target generates behavior; the older one admits no behavior contract.
        target = {"target_binding_refs": ["l9.binding/python-dependency-package@2"]}
        made.edit(TOPOLOGY, lambda d: d.update(build=target))
        made.edit(TOPOLOGY, lambda d: d["ports"]["inbound"][0].pop("implementation_ref"))
        report = self.qualify(made.write())
        if not self.judges_behavior:
            self.assertEqual({f["owner"] for f in report["findings"]}, {"compiler"})
            return
        self.assertEqual([f["detail"] for f in report["findings"]], [])
        self.assertEqual(self.sources(report)[BEHAVIOR]["state"], "realized")
        operations = {o["id"]: o["state"] for o in report["executable_closure"]["operations"]}
        self.assertEqual(operations, {"tally": "realized"})


class TestVerdictIsTheCompilersOwn(NativeClosureCase):
    """SKL-3: the skill repeats the compiler's verdict on a contract, and holds no rule itself."""

    def setUp(self) -> None:
        super().setUp()
        if not self.judges_behavior:
            self.skipTest("this compiler does not judge behavior contracts; that gap is reported")
        source = str(Path(N.COMPILER, "src"))
        if source not in sys.path:
            sys.path.insert(0, source)
        self.judge = importlib.import_module("l9_semantic_compiler.passes.behavior_contract")
        self.errors = importlib.import_module("l9_semantic_compiler.engine.errors")
        ledgers = self.make.fidelity.Authority.read(Path(N.AUTHORITY), self.revision)
        self.schema = ledgers.documents["semantics/behavior_contract.schema.yaml"]

    def verdict(self, raw: bytes, name: str) -> list[tuple[str, str]]:
        """The rules the compiler says this file breaks, asked without the skill."""
        try:
            document = self.judge.load_behavior_document(raw, source=name)
        except self.errors.SemanticCompilerError as exc:
            return [(str(exc.diagnostics.get("rule")), "$")]
        found = self.judge.behavior_contract_violations(document, self.schema)
        return [(v.record()["rule"], v.record()["path"]) for v in found]

    def test_every_case_the_compiler_itself_is_tested_with(self) -> None:
        cases = load("l9_behavior_cases", FALSIFYING / "behavior_contract_cases.py")
        bridge = load("l9_closure_bridge", N.TESTS.parent / "scripts/native_compiler_bridge.py")
        compiler = importlib.import_module("l9_semantic_compiler.product.compiler")
        root = self.base / "root"
        (root / "behavior").mkdir(parents=True)
        expected: dict[str, list[tuple[str, str]]] = {}
        for group in ("falsifying", "accepted"):
            folder = FALSIFYING / group
            for case in yaml.safe_load((folder / "cases.yaml").read_text(encoding="utf-8"))[
                "cases"
            ]:
                base = (folder / case["base"]).read_text(encoding="utf-8")
                raw = cases.materialize(case, base).encode(case.get("encoding", "utf-8"))
                name = f"behavior/{group}-{case['id']}.yaml"
                (root / name).write_bytes(raw)
                expected[name] = self.verdict(raw, name)
        entries = [{"path": name, "coordinate": f"x/{name}"} for name in expected]
        documents = {
            "topology": {"interfaces": {}, "contracts": {}},
            "repository": {"source_surfaces": {"authoritative": {"domain": entries}}},
        }
        checks = bridge.Checks(self.errors.SemanticCompilerError)
        bridge.Contracts(root, documents, checks, N.AUTHORITY, compiler).behavior()
        given = {
            row["path"]: [(v["rule"], v["path"]) for v in row.get("violations", [])]
            for row in checks.rows
            if row["check"] == "behavior_contract"
        }
        self.assertGreater(len(expected), 100)
        self.assertEqual(given, expected)
        self.assertIn([], given.values())

    def test_contract_an_operation_names(self) -> None:
        cases: dict[str, Edit | None] = {
            "valid": None,
            "a name nothing declares": lambda d: d["steps"][1]["derive"].update(sort="colour"),
            "another owner than the product's": lambda d: d["contract"].update(owner="somebody"),
            "another operation": lambda d: d["operation"].update(ref="tally.other"),
        }
        for why, change in cases.items():
            with self.subTest(why):
                made = self.with_behavior(change, why).write()
                root = made.pack / self.make.SOURCE
                read = {n: yaml.safe_load((root / n).read_bytes()) for n in (TOPOLOGY, REPOSITORY)}
                direct = self.judge.resolve_behavior_contracts(
                    topology=read[TOPOLOGY],
                    repository=read[REPOSITORY],
                    repo_root=root,
                    schema=self.schema,
                )
                self.assertEqual(bool(direct.refused), change is not None)
                self.assertEqual(bool(self.refused(self.qualify(made))), bool(direct.refused))


if __name__ == "__main__":
    unittest.main()
