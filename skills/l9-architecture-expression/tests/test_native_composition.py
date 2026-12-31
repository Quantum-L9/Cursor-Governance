"""Packs that consume compiled packages, judged beside the compiler's own commands.

Every package here is synthetic and built by the selected compiler from the specimens of this
folder. Needs the two checkouts ``test_native_qualification.py`` names, and is skipped without them.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

TESTS = Path(__file__).resolve().parent


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


C = load("l9_native_closure_tests", TESTS / "test_native_closure.py")
N = C.N
TOPOLOGY, REPOSITORY = N.TOPOLOGY, N.REPOSITORY
CONSUMED = Path(N.COMPILER, "src/l9_semantic_compiler/product/consumed_packages.py")
BINDING = {"target_binding_refs": ["l9.binding/python-dependency-package@2"]}
IDENTITY = ["-c", "user.name=t", "-c", "user.email=t@invalid"]
Edit = Callable[[dict[str, Any]], Any]


def named(name: str, text: str) -> str:
    """The specimen's text for a product of another name."""
    return re.sub(r"disposable([._:/-])tally", rf"disposable\1{name}", text)


def product(name: str) -> str:
    return f"disposable.{name}-node"


def capability(name: str) -> str:
    return f"{product(name)}.capability/tally"


def contract(name: str) -> str:
    return named(name, C.REQUEST)


@unittest.skipUnless(
    N.COMPILER and N.AUTHORITY and CONSUMED.is_file(),
    "set L9_SEMANTIC_COMPILER_SRC, to a compiler that consumes packages, and L9_AUTHORITY_ROOT",
)
class CompositionCase(C.NativeClosureCase):
    """A bottom product, a middle one built on it, and packs that consume them."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        shared = tempfile.TemporaryDirectory()
        cls.addClassCleanup(shared.cleanup)
        cls.shared = Path(shared.name)
        cls.bottom = cls.built("bottom", cls.pack_of(cls.shared / "b1", "bottom"))
        louder = cls.pack_of(cls.shared / "b2", "bottom", limit=7)
        cls.louder = cls.built("louder", louder)
        middle = cls.pack_of(cls.shared / "m", "middle", needs=("bottom",))
        cls.middle = cls.built("middle", middle, cls.bottom)

    @classmethod
    def pack_of(
        cls, base: Path, name: str, needs: tuple[str, ...] = (), limit: int = 0, **edits: Edit
    ) -> Any:
        """A dependency with one generated operation that requires the capability of each other."""
        made = cls.make.dependency(base, cls.revision, Path(N.AUTHORITY))
        document = C.behavior()
        surface = {"kind": "public_programmatic_surface", "ref": "tally"}
        document["operation"].update(surface, result_contract_ref=C.REQUEST)
        document["steps"][0]["guard"]["require"]["args"][1] = {"const": limit}
        made.files[C.BEHAVIOR] = document
        entry = {"path": C.BEHAVIOR, "semantic_role": "behavior", "coordinate": C.BEHAVIOR_REF}
        made.files[REPOSITORY]["source_surfaces"]["authoritative"]["domain"].append(entry)
        topology = made.files[TOPOLOGY]
        topology["contracts"]["behavior"] = [{"ref": C.BEHAVIOR_REF, "digest": "sha256:0"}]
        (operation,) = topology["interfaces"]["public_programmatic_surfaces"]
        operation["behavior_contract_ref"] = C.BEHAVIOR_REF
        topology["build"] = dict(BINDING)
        topology["ports"]["inbound"][0].pop("implementation_ref")
        made.files = json.loads(named(name, json.dumps(made.files)))
        topology, repository = made.files[TOPOLOGY], made.files[REPOSITORY]
        topology["capabilities"]["requires"] = [
            {"capability_ref": capability(n), "contract_refs": [contract(n)]} for n in needs
        ]
        topology["relationships"]["products"] = [
            {"product_ref": product(n), "relation": "compose"} for n in needs
        ]
        repository["packaging"]["runtime_dependencies"] = [f"disposable-{n}==0.1.0" for n in needs]
        for file, change in edits.items():
            change({"topology": topology, "repository": repository}[file])
        return made

    @classmethod
    def command(cls, name: str, root: Path, out: Path, *packages: Path) -> dict[str, Any]:
        """One of the compiler's own commands on a committed copy that has its code."""
        env = {**os.environ, "PYTHONPATH": str(Path(N.COMPILER, "src"))}

        def run(*args: str) -> subprocess.CompletedProcess[str]:
            command = [sys.executable, "-B", "-m", "l9_semantic_compiler", *args]
            return subprocess.run(command, capture_output=True, text=True, env=env, cwd=root)

        if not (root / ".git").exists():
            package = yaml.safe_load((root / REPOSITORY).read_bytes())["packaging"][
                "import_package"
            ]
            (root / "src" / package).mkdir(parents=True)
            (root / "src" / package / "api.py").write_text("def tally(request):\n    return {}\n")
            files = [("topology", TOPOLOGY), ("repository-spec", REPOSITORY)]
            files.append(("workflow-spec", N.WORKFLOW))
            inputs = [word for flag, file in files for word in (f"--{flag}", str(root / file))]
            inputs += ["--authority-root", N.AUTHORITY, "--authority-revision", cls.revision]
            lock = run("product-lock", *inputs, "--output", str(root / "semantics.lock.yaml"))
            assert lock.returncode == 0, lock.stdout + lock.stderr
            for step in (["init", "-q"], ["add", "."], ["commit", "-qm", "x", "--no-gpg-sign"]):
                subprocess.run(["git", *IDENTITY, *step], cwd=root, check=True)
        args = [name, "--source-root", str(root), "--output-dir", str(out)]
        args += ["--authority-root", N.AUTHORITY]
        if name == "birth-closure":
            head = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True
            )
            args += ["--source-revision", head.stdout.strip()]
        done = run(*args, *(w for p in packages for w in ("--consumed-package", str(p))))
        report: dict[str, Any] = yaml.safe_load(done.stdout)
        return {"accepted": done.returncode == 0, "report": report, "said": done.stdout}

    @classmethod
    def built(cls, name: str, made: Any, *packages: Path) -> Path:
        root = cls.shared / f"{name}-source"
        shutil.copytree(made.write().pack / cls.make.SOURCE, root)
        done = cls.command("package-build", root, cls.shared / name, *packages)
        assert done["accepted"], done["said"]
        return cls.shared / name / "package"

    def composed(self, made: Any, *packages: Path) -> dict[str, Any]:
        flags = [word for path in packages for word in ("--consumed-package", str(path))]
        return self.qualify(made, *flags)

    def direct(self, made: Any, *packages: Path) -> dict[str, Any]:
        """The verdict of the compiler's own birth-closure on the same product and packages."""
        root = self.base / "direct"
        shutil.copytree(made.pack / self.make.SOURCE, root)
        return self.command("birth-closure", root, self.base / "direct-out", *packages)


for inherited in [name for name in dir(C.NativeClosureCase) if name.startswith("test_")]:
    setattr(CompositionCase, inherited, None)


class TestPackThatComposes(CompositionCase):
    def test_qualifies_with_the_packages_it_consumes(self) -> None:
        for needs, packages in (
            (("bottom",), (self.bottom,)),
            (("bottom", "middle"), (self.middle, self.bottom)),
        ):
            with self.subTest(needs):
                made = self.pack_of(self.base / "-".join(needs), "top", needs=needs).write()
                report = self.composed(made, *packages)
                self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")
                offered = report["composition"]
                self.assertEqual(
                    {p["product_ref"] for p in offered["packages"]}, set(map(product, needs))
                )
                for need in offered["required"]:
                    (held,) = need["contracts"]
                    self.assertEqual(held["product_ref"], need["provided_by"])

    def test_names_of_the_consumed_product_resolve_through_its_package_only(self) -> None:
        cited = f"{named('bottom', C.BEHAVIOR_REF)}"

        def cite(topology: dict[str, Any], ref: str = cited) -> None:
            topology["contracts"]["consumed"].append(ref)

        made = self.pack_of(self.base / "cites", "top", needs=("bottom",), topology=cite)
        self.assert_sound(self.composed(made.write(), self.bottom), "QUALIFIED_FOR_COMPILATION")
        ghost = cited.replace("/tally@1", "/ghost@1")
        made = self.pack_of(
            self.base / "ghost", "top", needs=("bottom",), topology=lambda t: cite(t, ghost)
        )
        (finding,) = self.composed(made.write(), self.bottom)["findings"]
        self.assertEqual(finding["code"], "UNRESOLVED_REFERENCE")
        self.assertIn(product("bottom"), finding["detail"])

    def test_what_a_package_already_offers_is_shown_before_it_is_written_again(self) -> None:
        needs = [f"{capability('bottom')}={contract(n)}" for n in ("bottom", "middle")]
        command = [sys.executable, "-B", str(N.QUALIFIER), "requirements", "--kind", "dependency"]
        command += [
            "--consumed-package",
            str(self.bottom),
            "--needs",
            needs[0],
            "--needs",
            needs[1],
        ]
        done = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout[-2000:])
        said = json.loads(done.stdout)
        (package,) = said["consumed_packages"]
        self.assertEqual(package["pin"], "disposable-bottom==0.1.0")
        self.assertEqual([len(n["offered_by"]) for n in said["needs"]], [1, 0])

    def test_meaning_stated_again_is_shown(self) -> None:
        def again(topology: dict[str, Any]) -> None:
            (surface,) = topology["interfaces"]["public_programmatic_surfaces"]
            extra = {"id": "again", "capability_ref": capability("bottom")}
            topology["interfaces"]["public_programmatic_surfaces"].append({**surface, **extra})

        made = self.pack_of(self.base / "again", "top", needs=("bottom",), topology=again)
        review = self.composed(made.write(), self.bottom)["for_review"]
        (item,) = review["meaning_a_consumed_package_already_offers"]
        self.assertEqual(item["again"], [capability("bottom")])


class TestPackageThatDoesNotFit(CompositionCase):
    """The finding is about the package, in the compiler's words, and nothing blames the text."""

    def assert_package(self, made: Any, packages: tuple[Path, ...], code: str, *said: str) -> None:
        report = self.composed(made.write(), *packages)
        self.assertEqual({f["owner"] for f in report["findings"]}, {"operator"}, report["findings"])
        self.assertEqual({f["code"] for f in report["findings"]}, {code})
        self.assertEqual(report["outcome"], "BLOCKED_ON_OWNER")
        detail = " ".join(f["detail"] for f in report["findings"])
        for words in said:
            self.assertIn(words, detail)
        direct = self.direct(made, *packages)
        if code == "CONSUMED_PACKAGE_MISSING":
            # Recorded decision of the compiler (its ADR-0025): it reports a missing one.
            open_needs = [
                n for n in direct["report"]["required_capabilities"] if not n["provided_by"]
            ]
            self.assertTrue(open_needs)
            for need in open_needs:
                self.assertIn(need["capability_ref"], detail)
            return
        self.assertFalse(direct["accepted"])
        for words in said[1:]:
            self.assertIn(words, direct["said"])

    def test_missing(self) -> None:
        made = self.pack_of(self.base / "missing", "top", needs=("bottom",))
        self.assert_package(made, (), "CONSUMED_PACKAGE_MISSING", product("bottom"))
        made = self.pack_of(self.base / "one", "top", needs=("bottom", "middle"))
        shutil.rmtree(self.base / "direct")
        shutil.rmtree(self.base / "direct-out")
        code = "CONSUMED_PACKAGE_MISSING"
        self.assert_package(made, (self.bottom,), code, product("middle"), "provided_by: null")

    def test_transitive_package_missing(self) -> None:
        made = self.pack_of(self.base / "transitive", "top", needs=("middle",))
        code = "consumed_package_needs_another_package"
        names = product("middle"), code, product("bottom")
        self.assert_package(made, (self.middle,), "CONSUMED_PACKAGE_REFUSED", *names)

    def test_incompatible(self) -> None:
        def later(topology: dict[str, Any]) -> None:
            topology["capabilities"]["requires"][0]["contract_refs"] = [contract("bottom") + ".1"]

        def pinned(repository: dict[str, Any]) -> None:
            repository["packaging"]["runtime_dependencies"] = ["disposable-bottom==0.2.0"]

        cases = {
            "package_does_not_offer_a_required_contract": {"topology": later},
            "runtime_dependencies_do_not_pin_the_package": {"repository": pinned},
        }
        for problem, edits in cases.items():
            with self.subTest(problem):
                self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
                made = self.pack_of(self.base / "p", "top", needs=("bottom",), **edits)
                names = product("bottom"), problem
                self.assert_package(made, (self.bottom,), "CONSUMED_PACKAGE_REFUSED", *names)

    def test_stale(self) -> None:
        # The middle package was compiled against another build of the bottom one.
        made = self.pack_of(self.base / "stale", "top", needs=("bottom", "middle"))
        names = product("middle"), "consumed_package_needs_another_package"
        self.assert_package(made, (self.middle, self.louder), "CONSUMED_PACKAGE_REFUSED", *names)

    def test_changed(self) -> None:
        changed = self.base / "changed"
        shutil.copytree(self.bottom, changed)
        module = next((changed / "src").rglob("behavior*.py"), None) or next(changed.rglob("*.py"))
        module.write_text(module.read_text() + "\n# edited\n")
        made = self.pack_of(self.base / "consumer", "top", needs=("bottom",))
        names = product("bottom"), "generated artifact does not match its recorded digest"
        self.assert_package(made, (changed,), "CONSUMED_PACKAGE_REFUSED", *names)

    def test_requirements_say_that_a_package_was_refused(self) -> None:
        """Audit F2512-4. "Nothing offers it" is no answer about a package that was not read."""
        changed = self.base / "changed"
        shutil.copytree(self.bottom, changed)
        module = next(changed.rglob("*.py"))
        module.write_text(module.read_text() + "\n# edited\n")
        command = [sys.executable, "-B", str(N.QUALIFIER), "requirements", "--kind", "dependency"]
        command += ["--consumed-package", str(changed)]
        command += ["--needs", f"{capability('bottom')}={contract('bottom')}"]
        done = subprocess.run(command, capture_output=True, text=True)
        self.assertIn(
            "generated artifact does not match its recorded digest", done.stdout + done.stderr
        )

    def test_two_builds_of_one_product(self) -> None:
        made = self.pack_of(self.base / "twice", "top", needs=("bottom",))
        names = product("bottom"), "package_is_given_twice"
        given = (self.bottom, self.louder)
        self.assert_package(made, given, "CONSUMED_PACKAGE_REFUSED", *names)


class TestPackThatConsumesNothing(CompositionCase):
    def test_same_report_as_without_the_feature(self) -> None:
        made = self.pack_of(self.base / "alone", "top").write()
        report = self.qualify(made)
        self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")
        self.assertIsNone(report["composition"])

    def test_a_product_it_calls_remotely_is_no_missing_package(self) -> None:
        def remote(topology: dict[str, Any]) -> None:
            topology["relationships"]["products"][0]["relation"] = "invoke"

        made = self.pack_of(self.base / "remote", "top", needs=("bottom",), topology=remote)
        codes = {f["code"] for f in self.qualify(made.write())["findings"]}
        self.assertNotIn("CONSUMED_PACKAGE_MISSING", codes)

    def test_an_integrated_product_is_an_open_question_and_no_missing_package(self) -> None:
        def integrated(topology: dict[str, Any]) -> None:
            topology["relationships"]["products"][0]["relation"] = "integrate"

        made = self.pack_of(self.base / "with", "top", needs=("bottom",), topology=integrated)
        report = self.qualify(made.write())
        self.assertNotIn("CONSUMED_PACKAGE_MISSING", {f["code"] for f in report["findings"]})
        (item,) = report["for_review"]["relations_the_foundation_leaves_open"]
        self.assertEqual((item["product_ref"], item["owner"]), (product("bottom"), "foundation"))

    def test_a_product_it_provides_to_is_no_missing_package(self) -> None:
        """Audit F2512-3. The Foundation's provide_to names a consumer of this product."""

        def offers(topology: dict[str, Any]) -> None:
            topology["capabilities"]["requires"] = [
                {"capability_ref": "l9.capability/semantic-compilation"}
            ]
            topology["relationships"]["products"] = [
                {"product_ref": product("reader"), "relation": "provide_to"}
            ]

        made = self.pack_of(self.base / "offers", "top", topology=offers).write()
        self.assertTrue(self.direct(made)["accepted"])
        self.assert_sound(self.qualify(made), "QUALIFIED_FOR_COMPILATION")


if __name__ == "__main__":
    unittest.main()
