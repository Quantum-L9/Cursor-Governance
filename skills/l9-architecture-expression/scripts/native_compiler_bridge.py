#!/usr/bin/env python3
"""Run the selected Semantic Compiler's own input checks and report what they said.

This process imports the compiler from ``--compiler-root``, calls its validators on a
disposable copy of a candidate source root, and prints one JSON document of facts. It
decides nothing: no schema, gate or rule is restated here, and no row is judged. Reading
the rows and naming an owner is ``qualify_compiler_input.py``'s job.

The copy is required because the compiler writes the derived authority lock inside the
source root. The candidate pack itself is never written.

The compiler stops judging acceptance at the first refusal, and code a specification declares
but nobody has written is a refusal. So the copy also gets a stand-in file for exactly that
code, and only where the declaration itself is well formed. Every later native check then
runs, and whatever is still refused is about the specification. The stand-ins are listed.
"""

from __future__ import annotations

import argparse
import ast
import importlib
import importlib.util
import json
import os
import subprocess
import sys
import traceback
from collections.abc import Callable, Iterator
from functools import partial
from pathlib import Path
from typing import Any

import yaml

LOCK = "semantics.lock.yaml"
ROOTS = {
    "topology": "product-topology.yaml",
    "repository": "repository-spec.yaml",
    "workflow": "workflow-spec.yaml",
}
CATALOG = "contracts/compiler-core.yaml"
# The passes whose own documentation says how an author writes the surface they read.
AUTHORED = (
    "declared_sources",
    "distribution_plan",
    "driver_factory",
    "fixture_lowering",
    "harness_roots",
    "harness_surface",
    "local_call_table",
    "node_distribution",
    "python_dependency",
    "workflow_lowering",
)
GIT_ENV = {
    "GIT_AUTHOR_NAME": "disposable",
    "GIT_AUTHOR_EMAIL": "disposable@invalid",
    "GIT_COMMITTER_NAME": "disposable",
    "GIT_COMMITTER_EMAIL": "disposable@invalid",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "PATH": os.environ.get("PATH", ""),
}


def plain(value: Any) -> Any:
    """JSON-safe copy of compiler diagnostics."""
    return json.loads(json.dumps(value, default=str))


class Checks:
    """The ordered native checks: each one passed, refused, crashed or is not offered."""

    def __init__(self, compiler_error: type[Exception]) -> None:
        self.compiler_error = compiler_error
        self.rows: list[dict[str, Any]] = []
        self.stand_ins: list[dict[str, str]] = []
        self.unread: list[dict[str, str]] = []

    def add(self, check: str, status: str, **facts: Any) -> None:
        self.rows.append({"check": check, "status": status, **plain(facts)})

    def run(self, check: str, call: Callable[[], Any], **facts: Any) -> Any:
        try:
            value = call()
        except self.compiler_error as exc:
            self.add(
                check,
                "refused",
                code=getattr(exc, "typed_ref", type(exc).__name__),
                detail=str(exc),
                diagnostics=getattr(exc, "diagnostics", None) or {},
                **facts,
            )
            return None
        except Exception as exc:  # the compiler gives malformed input no typed error
            frame = traceback.extract_tb(exc.__traceback__)[-1]
            at = f"{Path(frame.filename).name}:{frame.lineno}: {frame.line}"
            self.add(check, "crashed", code=type(exc).__name__, detail=str(exc), at=at, **facts)
            return None
        self.add(check, "passed", **facts)
        return value


def commit(root: Path) -> str:
    """Commit the disposable copy: the compiler attests declared roots and binds a revision."""

    def git(*args: str) -> str:
        done = subprocess.run(
            ["git", *args], cwd=root, env=GIT_ENV, check=True, capture_output=True
        )
        return done.stdout.decode().strip()

    if not (root / ".git").exists():
        git("init", "-q")
    git("add", "-A", ".")
    git("commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", "x")
    return git("rev-parse", "HEAD")


def workflow_only(root: Path, checks: Checks) -> None:
    """A governed workflow without a product: the compiler's WorkflowSpec checks alone."""
    validate = importlib.import_module("l9_semantic_compiler.passes.validate")
    document = yaml.safe_load((root / ROOTS["workflow"]).read_text(encoding="utf-8"))
    checks.run("seed", lambda: validate.validate_seed(document), root="workflow")
    lower_workflow(document, checks)


def lower_workflow(document: Any, checks: Checks) -> None:
    name = "l9_semantic_compiler.passes.workflow_lowering"
    if importlib.util.find_spec(name) is None:
        checks.add("workflow_lowering", "unavailable", detail=f"{name} is not in this compiler")
        return
    lowered = checks.run(
        "workflow_lowering", lambda: importlib.import_module(name).lower_workflow(document)
    )
    if isinstance(lowered, dict):
        residual = lowered.get("residual_obligations") or []
        checks.rows[-1]["residual_obligations"] = plain(residual)


def product(root: Path, checks: Checks, args: argparse.Namespace) -> None:
    compiler = importlib.import_module("l9_semantic_compiler.product.compiler")
    validate = importlib.import_module("l9_semantic_compiler.passes.validate")
    loader = importlib.import_module("l9_semantic_compiler.engine.loader")
    sources = importlib.import_module("l9_semantic_compiler.passes.declared_sources")

    documents: dict[str, Any] = {}
    for key, name in ROOTS.items():
        path = root / name
        if not path.is_file():
            checks.add("seed", "refused", root=key, code="missing_root", detail=f"no {name}")
            continue
        loaded = checks.run("parse", partial(loader.load_document, path), root=key)
        if loaded is None:
            continue
        documents[key] = loaded.document
        checks.run("seed", partial(validate.validate_seed, loaded.document), root=key)
    if len(documents) == len(ROOTS):
        lower_workflow(documents["workflow"], checks)
    if any(r["status"] in ("refused", "crashed") for r in checks.rows):
        return

    refused = checks.run(
        "contract_index",
        lambda: sources.coordinate_contract_index(documents["repository"], root)[1],
    )
    for row in refused or []:
        checks.add("contract_index", "refused", code=str(row.get("refusal")), **row)

    paths = {
        "topology_path": root / ROOTS["topology"],
        "repository_path": root / ROOTS["repository"],
        "workflow_path": root / ROOTS["workflow"],
    }
    lock_path = root / LOCK
    conformance: dict[str, Any] = {}
    if args.conformance_root:
        conformance = {
            "conformance_root": Path(args.conformance_root),
            "conformance_revision": args.conformance_revision,
        }
    lock = checks.run(
        "product_lock",
        lambda: compiler.generate_product_lock(
            **paths,
            authority_root=Path(args.authority_root),
            authority_revision=compiler._CANONICAL_AUTHORITY_REVISION,
            lock_path=lock_path,
            **conformance,
        ),
    )
    if lock is None:
        return
    failures = checks.run(
        "product_lock_verification",
        lambda: compiler.verify_product_lock(
            lock_path=lock_path,
            topology_path=paths["topology_path"],
            repository_path=paths["repository_path"],
            authority_root=Path(args.authority_root),
        ),
    )
    if failures:
        checks.rows[-1].update(status="refused", code="lock_unverified", detail=str(failures))
        return
    commit(root)

    catalog = root / CATALOG
    compile_args: dict[str, Any] = {
        "authority_lock_path": lock_path,
        "authority_root": Path(args.authority_root),
    }
    if catalog.is_file():
        compile_args["contract_catalog_path"] = catalog
    build = checks.run("product_build", lambda: compiler.compile_product(**paths, **compile_args))
    if build is None:
        return
    checks.stand_ins = StandIns(root, documents, build.product_manifest).write()
    revision = commit(root)
    if checks.stand_ins:
        checks.rows.pop()
        build = checks.run(
            "product_build", lambda: compiler.compile_product(**paths, **compile_args)
        )
        if build is None:
            return
    gate = build.product_manifest.get("resolved_manifest_gate") or {}
    checks.unread = unread_blocks(documents, Path(str(compiler.__file__)).parents[1])
    checks.rows[-1].update(
        failed_gates=sorted(name for name, passed in gate.items() if not passed),
        root_failures=compiler.declared_root_failures(documents["repository"], root),
        stage_qualification=plain(getattr(build, "stage_qualification", None) or {}),
    )

    selection = importlib.import_module("l9_semantic_compiler.passes.binding_selection")
    kind = (documents["topology"].get("product") or {}).get("kind")
    authority = checks.run(
        "implementation_authority", lambda: compiler.implementation_authority(lock_path)
    )
    if authority is None:
        return
    binding = args.target_binding
    if not binding:
        chosen = checks.run(
            "target_binding", lambda: selection.select_target_binding(authority, kind)
        )
        if chosen is None:
            return
        checks.rows[-1]["selected"] = plain(chosen)
        binding = chosen["binding"]

    closure = importlib.import_module("l9_semantic_compiler.product.birth_closure")
    built = checks.run(
        "conformance_closure",
        lambda: closure.compile_birth_closure(
            **paths, **compile_args, target_binding=binding, source_revision=revision
        ),
    )
    if built is not None:
        checks.rows[-1]["requirements"] = plain(built.requirements)

    lowering: dict[str, Any] = {
        "authority_lock_path": lock_path,
        "repository_path": paths["repository_path"],
    }
    implementation = checks.run(
        "implementation_lowering",
        lambda: compiler.compile_implementation(
            build, **lowering, target_binding=binding, **declared_ir(compiler)
        ),
    )
    if implementation is None:
        return
    checks.rows[-1]["blockers"] = plain(implementation.blockers)
    if implementation.blockers:
        return
    # The closure says only that a build refused. The build's own error names the field.
    if kind == "node":
        checks.run(
            "node_build",
            lambda: compiler.compile_node(
                build,
                implementation,
                **lowering,
                packaging_mode="INCLUDE_VERIFIED_BOUND_SOURCE",
                topology_path=paths["topology_path"],
                workflow_path=paths["workflow_path"],
            ),
        )
    elif hasattr(compiler, "compile_package"):
        checks.run(
            "package_build", lambda: compiler.compile_package(build, implementation, **lowering)
        )


def unread_blocks(documents: dict[str, Any], package: Path) -> list[dict[str, str]]:
    """Top-level blocks of a root whose name this compiler's source never spells."""
    source = "".join(path.read_text(encoding="utf-8") for path in package.rglob("*.py"))
    return [
        {"root": root, "block": str(block)}
        for root, document in documents.items()
        for block in document
        if f'"{block}"' not in source and f"'{block}'" not in source
    ]


def declared_ir(compiler: Any) -> dict[str, bool]:
    """Ask for the IR contract the binding declares, where this compiler offers that."""
    names = compiler.compile_implementation.__code__.co_varnames
    return {"binding_declared_ir": True} if "binding_declared_ir" in names else {}


class StandIns:
    """Files for code the specification declares and nobody has written yet.

    Placement, form and action routing are asked of the compiler. A declaration it would
    refuse gets no stand-in, so the refusal survives.
    """

    def __init__(self, root: Path, documents: dict[str, Any], manifest: dict[str, Any]) -> None:
        self.root, self.repository = root, documents["repository"]
        self.topology, self.manifest = documents["topology"], manifest
        self.node = importlib.import_module("l9_semantic_compiler.passes.python_node")
        self.bodies: dict[str, list[str]] = {}
        self.listed: list[dict[str, str]] = []

    def write(self) -> list[dict[str, str]]:
        declared = importlib.import_module("l9_semantic_compiler.passes.harness_surface")
        driver = importlib.import_module("l9_semantic_compiler.passes.driver_factory")
        structure = self.repository.get("repository_structure") or {}
        import_root = driver._import_root(self.repository)
        registrars = self.registrars()
        for path in sorted(p for p in self.root.rglob("*") if p.suffix in (".yaml", ".json")):
            text = path.read_text(encoding="utf-8")
            try:
                document = json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)
            except json.JSONDecodeError:
                continue  # it declares nothing; whoever reads it refuses it
            for entry in mappings(document):
                coordinate = entry.get("implementation_ref")
                if isinstance(coordinate, str) and not declared.implementation_ref_problem(
                    coordinate
                ):
                    file, _, symbol = coordinate.partition("::")
                    self.add(file, symbol, registrars.get(coordinate))
                calls = entry.get("local_call_surfaces")
                for target in calls.values() if isinstance(calls, dict) else ():
                    self.module(import_root, target)
        self.module(import_root, structure.get("conformance_driver"))
        for group in ("implementation_roots", "validation_roots"):
            for declared_root in structure.get(group) or []:
                self.fill(str(declared_root))
        for file, bodies in self.bodies.items():
            self.put(self.root / file, "\n\n".join(dict.fromkeys(bodies)) or "STAND_IN = True")
        # A node's modules must be importable. A dependency's package files are generated.
        if (self.topology.get("product") or {}).get("kind") == "node":
            for file in self.bodies:
                self.packages(file, import_root)
        return self.listed

    def put(self, target: Path, text: str) -> None:
        """The only place a file is written: never through a link that leaves the copy."""
        if not target.resolve().is_relative_to(self.root.resolve()):
            raise ValueError(f"{target.relative_to(self.root)} leads outside the disposable copy")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"{text}\n", encoding="utf-8")

    def add(self, file: str, symbol: str, actions: list[str] | None = None) -> None:
        if not file.endswith(".py") or (self.root / file).exists():
            return  # real code is judged as it stands
        bodies = self.bodies.setdefault(file, [])
        label = f"{file}::{symbol}" if symbol else file
        if {"coordinate": label} not in self.listed:
            self.listed.append({"coordinate": label})
        if actions is not None:
            sdk, register = self.node.GATE_SDK_MODULE, self.node._REGISTER_HANDLER
            bodies.insert(0, f"from {sdk} import {register}")
            calls = [f"    {register}({action!r}, subject)" for action in actions]
            bodies.append(
                "\n".join([f"def {symbol}(subject):", *(calls or ["    return subject"])])
            )
        elif symbol[:1].isupper():
            bodies.append(f"class {symbol}:\n    stand_in = True")
        elif symbol:
            bodies.append(f"def {symbol}(subject):\n    return subject")

    def module(self, import_root: str | None, target: Any) -> None:
        name, _, symbol = str(target or "").partition(":")
        if not import_root or not symbol.isidentifier():
            return
        if not all(part.isidentifier() for part in name.split(".")):
            return
        if name == (self.repository.get("packaging") or {}).get("import_package"):
            return  # generated for a dependency, and packages() adds it for a node
        base = f"{import_root.strip('/')}/{name.replace('.', '/')}"
        if not (self.root / base / "__init__.py").exists():
            self.add(f"{base}.py", symbol)

    def fill(self, declared: str) -> None:
        relative = Path(declared)
        if relative.is_absolute() or ".." in relative.parts or (self.root / declared).exists():
            return
        if not any(file.startswith(f"{declared.rstrip('/')}/") for file in self.bodies):
            self.bodies[f"{declared.rstrip('/')}/stand_in.py"] = []
            self.listed.append({"coordinate": declared})

    def packages(self, file: str, import_root: str | None) -> None:
        stop = self.root / (import_root or "")
        folder = (self.root / file).parent
        while import_root and stop in folder.parents:
            if not (folder / "__init__.py").exists():
                self.put(folder / "__init__.py", "STAND_IN = True")
            folder = folder.parent

    def registrars(self) -> dict[str, list[str]]:
        """Each inbound adapter's callable and the actions its port serves."""
        implementation = importlib.import_module("l9_semantic_compiler.passes.implementation")
        routes = implementation.inbound_routes(self.manifest)
        found: dict[str, list[str]] = {}
        for adapter in (self.topology.get("adapters") or {}).get("inbound") or []:
            port = adapter.get("realizes_port") or adapter.get("port_ref")
            served = [str(action) for action, ports in routes.items() if port in (ports or [])]
            found[str(adapter.get("implementation_ref"))] = sorted(served)
        return found


def mappings(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from mappings(value)
    elif isinstance(node, list):
        for item in node:
            yield from mappings(item)


def gate_rules(compiler: Any) -> dict[str, dict[str, Any]]:
    """Each product gate as this compiler's own source states it, so an author can satisfy it.

    A gate refuses with a bare false. Quoting the rule keeps it in one place: here it is read
    from the selected revision, never copied into the skill.
    """
    path = Path(compiler.__file__)
    text = path.read_text(encoding="utf-8")
    module = ast.parse(text)
    functions = {f.name: f for f in module.body if isinstance(f, ast.FunctionDef)}
    rules: dict[str, dict[str, Any]] = {}

    def quote(node: ast.AST) -> str:
        return " ".join((ast.get_source_segment(text, node) or "").split())

    for function in functions.values():
        assigned: dict[str, ast.AST] = {}
        for node in ast.walk(function):
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                assigned[node.targets[0].id] = node.value
        for table in (n for n in ast.walk(function) if isinstance(n, ast.Dict)):
            keys = [k.value if isinstance(k, ast.Constant) else None for k in table.keys]
            if "product_kind_resolved" not in keys:
                continue
            for key, value in zip(keys, table.values, strict=True):
                names = [n.id for n in ast.walk(value) if isinstance(n, ast.Name)]
                for name in names:  # grows: a rule often names a value computed above it
                    inner = ast.walk(assigned[name]) if name in assigned else ()
                    found = [n.id for n in inner if isinstance(n, ast.Name)]
                    names += [n for n in dict.fromkeys(found) if n not in names]
                rules[str(key)] = {
                    "rule": quote(value),
                    "where": {n: quote(assigned[n]) for n in names if n in assigned},
                    "calls": {n: quote(functions[n]) for n in names if n in functions},
                    "source": f"{path.name}:{value.lineno}",
                }
    return rules


def input_notes(source: Path) -> dict[str, str]:
    """What this revision documents about each surface; a pass it lacks is simply absent."""
    found = {}
    for name in AUTHORED:
        path = source / "l9_semantic_compiler" / "passes" / f"{name}.py"
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        note = ast.get_docstring(ast.parse(text))
        if note:
            found[name] = note
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copy", help="disposable copy of the candidate source root; written to")
    parser.add_argument("--compiler-root", required=True)
    parser.add_argument("--authority-root")
    parser.add_argument("--target-binding")
    parser.add_argument("--conformance-root")
    parser.add_argument("--conformance-revision")
    parser.add_argument("--describe", action="store_true", help="identify the compiler and stop")
    args = parser.parse_args()

    sys.path.insert(0, str(Path(args.compiler_root).resolve() / "src"))
    errors = importlib.import_module("l9_semantic_compiler.engine.errors")
    compiler = importlib.import_module("l9_semantic_compiler.product.compiler")
    facts: dict[str, Any] = {
        "compiler_version": compiler.SemanticCompiler.version,
        "authority_revision": compiler._CANONICAL_AUTHORITY_REVISION,
        "loaded_from": str(Path(str(compiler.__file__)).resolve().parents[2]),
    }
    checks = Checks(errors.SemanticCompilerError)
    if args.describe:
        facts["gate_rules"] = gate_rules(compiler)
        facts["input_notes"] = input_notes(Path(facts["loaded_from"]))
        stages = importlib.import_module("l9_semantic_compiler.passes.implementation")
        facts["stages_an_unknown_can_block"] = sorted(getattr(stages, "RECOGNIZED_STAGES", ()))
    else:
        root = Path(args.copy).resolve()
        if (root / ROOTS["topology"]).exists() or (root / ROOTS["repository"]).exists():
            product(root, checks, args)
        else:
            workflow_only(root, checks)
    facts.update(checks=checks.rows, stand_ins=checks.stand_ins, unread=checks.unread)
    json.dump(facts, sys.stdout, indent=1, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
