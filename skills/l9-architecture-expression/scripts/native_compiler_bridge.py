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

No report of the compiler says which declared source a pass reads for its meaning, so that is
observed: every file a compiler function opens in the copy is recorded with that function. The
compiler also opens every declared source alike, to digest it. Which functions do that is
measured too, by a twin run whose copy declares sources that mean nothing, and those openings
are left out.
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import hashlib
import importlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import traceback
from collections.abc import Callable, Iterator
from functools import partial
from pathlib import Path
from typing import Any

import weakened_rules
import yaml

LOCK = "semantics.lock.yaml"
BEHAVIOR, STRUCTURE = "l9.behavior-contract/v1", "l9.structural-requirements-ir/v1"
DECOY = "0_l9_decoy.yaml"  # first by name: some passes open only the first file of a folder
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


class Reads:
    """Which compiler functions open which file of the copy, while a native check runs."""

    def __init__(self, root: Path, package: Path) -> None:
        self.root, self.package = str(root) + os.sep, str(package) + os.sep
        self.found: dict[str, set[tuple[str, ...]]] = {}
        self.on = False
        sys.addaudithook(self.opened)

    def opened(self, event: str, args: tuple[Any, ...]) -> None:
        if not self.on or event != "open" or not isinstance(args[0], str | os.PathLike):
            return
        name = os.fspath(args[0])
        if not isinstance(name, str) or not name.startswith(self.root):
            return
        # The function that opens a file is often a shared reader, so its caller counts too.
        chain: list[str] = []
        frame = sys._getframe(1)
        while frame is not None and len(chain) < 2:
            file = frame.f_code.co_filename
            if file.startswith(self.package):
                module = file.removeprefix(self.package).removesuffix(".py").replace(os.sep, ".")
                chain.append(f"{module}.{frame.f_code.co_name}")
            frame = frame.f_back  # type: ignore[assignment]
        if chain:
            self.found.setdefault(name.removeprefix(self.root), set()).add(tuple(chain))

    @contextlib.contextmanager
    def recorded(self) -> Iterator[None]:
        self.on = True
        try:
            yield
        finally:
            self.on = False


class Checks:
    """The ordered native checks: each one passed, refused, crashed or is not offered."""

    def __init__(self, compiler_error: type[Exception]) -> None:
        self.compiler_error = compiler_error
        self.rows: list[dict[str, Any]] = []
        self.stand_ins: list[dict[str, str]] = []
        self.unread: list[dict[str, str]] = []
        self.sections: list[str] | None = None
        self.packages: Packages | None = None
        self.reads: Reads | None = None
        self.binding: str | None = None
        self.birth: dict[str, Any] | None = None
        self.weakened: dict[str, Any] | None = None

    def add(self, check: str, status: str, **facts: Any) -> None:
        self.rows.append({"check": check, "status": status, **plain(facts)})

    def run(self, check: str, call: Callable[[], Any], **facts: Any) -> Any:
        recorded = self.reads.recorded() if self.reads else contextlib.nullcontext()
        try:
            with recorded:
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
        checks.sections = lowered.get("sections_not_covered")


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
    stopped = any(r["status"] in ("refused", "crashed") for r in checks.rows)
    if "topology" in documents and "repository" in documents and not args.twin:
        # Before anything can stop: a later pass that never runs must not hide these verdicts.
        contracts = Contracts(root, documents, checks, args.authority_root, compiler)
        contracts.behavior()
        contracts.structure()
    if "topology" in documents and "repository" in documents:
        checks.packages = Packages(documents, checks, args.consumed_package, compiler)
        checks.packages.verify()
    if stopped:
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
    if checks.packages is not None:
        # The revision as the compiler writes it in its own lock, which is what it compares.
        checks.packages.resolve(yaml.safe_load(lock_path.read_bytes())["authority"])
        if checks.packages.refused:
            return  # built without a package it needs, the product would be blamed for the gap
    commit(root)

    catalog = root / CATALOG
    compile_args: dict[str, Any] = {
        "authority_lock_path": lock_path,
        "authority_root": Path(args.authority_root),
    }
    if catalog.is_file():
        compile_args["contract_catalog_path"] = catalog
    if args.consumed_package:
        compile_args["consumed_packages"] = [Path(p) for p in args.consumed_package]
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
    realize_ports(root, documents, checks)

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
    checks.binding = binding

    closure = importlib.import_module("l9_semantic_compiler.product.birth_closure")
    close = partial(
        closure.compile_birth_closure,
        **paths,
        **compile_args,
        target_binding=binding,
        source_revision=revision,
    )
    built = checks.run("conformance_closure", close)
    if built is not None and not args.twin:
        checks.birth = birth(documents["repository"], built, close, checks.compiler_error)
        checks.weakened = weaker_rules(
            documents["topology"],
            root,
            built.files.get("fixture-ir.json"),
            authority_schema(
                args.authority_root,
                compiler._CANONICAL_AUTHORITY_REVISION,
                "behavior_contract.schema.yaml",
            ),
        )
    if built is not None:
        checks.rows[-1]["requirements"] = plain(built.requirements)
        # What a conformance receipt of these laws, cases and witnesses names by digest.
        checks.rows[-1]["bound_files"] = {
            name: "sha256:" + hashlib.sha256(raw).hexdigest()
            for name, raw in built.files.items()
            if name in ("conformance-ir.json", "fixture-ir.json") or name.startswith("suite/")
        }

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


def own_source() -> str | None:
    """The digest the compiler itself prints for its source, where it has one."""
    name = "l9_semantic_compiler.engine.source_identity"
    if importlib.util.find_spec(name) is None:
        return None
    return str(importlib.import_module(name).compiler_source_digest())


def weaker_rules(
    topology: Any, root: Path, lowered: bytes | None, rules: dict[str, Any] | None
) -> dict[str, Any]:
    """Which weaker rules the pack's own test calls would not notice. No finding, so no row."""
    interfaces = topology.get("interfaces") or {}
    public = [*mappings(interfaces.get("actions"))]
    public += mappings(interfaces.get("public_programmatic_surfaces"))
    contracts: dict[str, Any] = {str(entry.get("id")): None for entry in public if "id" in entry}
    if lowered is None:
        return {
            "not_answered": "the product asks for no final conformance, so no test call is built"
        }
    if rules is None:
        return {"not_answered": "the authority holds no schema of a behavior contract at this pin"}
    try:
        for path in sorted(root.rglob("*.yaml")):
            document = yaml.safe_load(path.read_bytes())
            if isinstance(document, dict) and document.get("schema") == BEHAVIOR:
                operation = str((document.get("operation") or {}).get("ref"))
                if operation in contracts:
                    contracts[operation] = document
        cases = json.loads(lowered).get("fixture_cases") or []
        return weakened_rules.asked(weakened_rules.Compiler(rules), contracts, cases)
    except Exception as exc:  # a compiler without these passes answers nothing, and that is said
        return {"not_answered": f"{type(exc).__name__}: {exc}"}


def birth(
    repository: Any, built: Any, close: Callable[..., Any], compiler_error: type[Exception]
) -> dict[str, Any]:
    """What a birth still needs, in the compiler's words: its requirements and its strict refusals.

    None of it is a defect of the pack, so it is no row among the checks.
    """
    facts: dict[str, Any] = {"requirements": plain(built.requirements), "refusals": []}
    try:
        close(strict=True)
    except compiler_error as exc:
        said = plain(getattr(exc, "diagnostics", None) or {})
        facts["service"] = said.get("birth_ready")  # for a service, its list of requirements
        alone = {k: said[k] for k in ("field", "remedy") if k in said}
        facts["refusals"] = said.get("refusals") or [{**alone, "detail": str(exc)}]
    except Exception as exc:  # as in Checks.run: the compiler gives some input no typed error
        facts["not_answered"] = f"{type(exc).__name__}: {exc}"
    name = "l9_semantic_compiler.passes.repository_projection"
    if importlib.util.find_spec(name) is not None:
        try:
            importlib.import_module(name).projection_plan(repository, gate=None)
        except compiler_error as exc:
            said = plain(getattr(exc, "diagnostics", None) or {})
            facts["refusals"].append({"stage": "projection", "detail": str(exc), **said})
    return facts


class Packages:
    """The compiled packages this product consumes, verified and resolved by the compiler alone.

    Each is asked for by itself first, so that one refusal names its package and hides no other.
    """

    def __init__(
        self, documents: dict[str, Any], checks: Checks, given: list[str], compiler: Any
    ) -> None:
        self.topology = documents.get("topology") or {}
        self.repository = documents.get("repository") or {}
        self.checks, self.given, self.compiler = checks, given, compiler
        self.facts: list[dict[str, Any]] = []
        self.manifests: list[tuple[str, dict[str, Any]]] = []
        self.required: list[dict[str, Any]] = []
        self.refused = False

    def verify(self) -> None:
        for path in self.given:
            manifest = self.verified(path)
            if manifest is not None:
                self.manifests.append((path, manifest))

    def resolve(self, authority: dict[str, Any]) -> None:
        name = "l9_semantic_compiler.product.consumed_packages"
        composed = self.related("compose")
        used = bool(self.given or composed)
        if not used and not self.related("integrate"):
            return
        if importlib.util.find_spec(name) is None:
            if not used:
                return  # an open question alone is no reason to miss this pass
            self.row("unavailable", None, detail=f"{name} is not in this compiler")
            self.refused = bool(self.given)
            return
        judge = importlib.import_module(name)
        bound = {
            "topology": self.topology,
            "repository": self.repository,
            "authority_revision": authority.get("effective_revision"),
        }
        fitting, records = [], []
        for path, manifest in self.manifests:
            ask = partial(judge.resolve_consumed_packages, [manifest], **bound)
            found = self.asked(ask, manifest["product_ref"], path)
            if found:
                fitting.append(manifest)
                records += found
        if len(fitting) > 1:
            ask = partial(judge.resolve_consumed_packages, fitting, **bound)
            records = self.asked(ask, None, None) or records
        self.required = plain(judge.required_capabilities(self.topology, records))
        open_refs = [r["capability_ref"] for r in self.required if r["provided_by"] is None]
        named = {self.claimed(path) for path in self.given}
        absent = [product for product in composed if product not in named]
        if open_refs and absent:
            # The compiler names the capabilities. Which product would provide one, nobody says.
            self.refused = True
            self.row(
                "refused",
                None,
                code="package_not_given",
                detail=f"the compiler finds no provider (provided_by: null) for "
                f"{', '.join(map(str, open_refs))}; the topology composes "
                f"{', '.join(absent)}, and no package of it was given",
            )

    def related(self, relation: str) -> list[str]:
        """Products the topology relates to this one so, where it requires a capability at all.

        compose is the Foundation's word for using one inside this product. invoke is a remote call,
        provide_to names a consumer, and for integrate it leaves open how the other one is used.
        """
        requires = (self.topology.get("capabilities") or {}).get("requires")
        related = (self.topology.get("relationships") or {}).get("products")
        found = [
            str(entry.get("product_ref"))
            for entry in (related if isinstance(related, list) else [])
            if isinstance(entry, dict) and entry.get("relation") == relation
        ]
        return sorted(set(found)) if requires else []

    def verified(self, path: str) -> dict[str, Any] | None:
        manifest = self.asked(
            partial(self.compiler.verify_package_build, Path(path)), self.claimed(path), path
        )
        if manifest is None:
            return None
        self.facts.append({"path": path, **self.offer(manifest, Path(path))})
        return manifest  # type: ignore[no-any-return]

    @staticmethod
    def claimed(path: str) -> str | None:
        """The product a package says it is, to name it when the compiler refuses the package."""
        try:
            raw = (Path(path) / "evidence" / "artifact-manifest.yaml").read_bytes()
            return str(yaml.safe_load(raw)["product_ref"])
        except (OSError, LookupError, TypeError, ValueError, yaml.YAMLError):
            return None

    def offer(self, manifest: dict[str, Any], path: Path) -> dict[str, Any]:
        """What a verified package attests: its surfaces, and every name it declares with them."""
        canonical = importlib.import_module("l9_semantic_compiler.engine.canonical")
        emission = manifest["emission"]
        behavior = {g["surface"]: g for g in emission.get("generated_behavior") or []}
        surfaces = [
            {
                "surface": surface["id"],
                "capability_ref": surface["capability_ref"],
                "contract_ref": surface["contract_ref"],
                "behavior_contract_ref": (behavior.get(surface["id"]) or {}).get(
                    "behavior_contract_ref"
                ),
                "exported_as": (behavior.get(surface["id"]) or {}).get("exported_as"),
            }
            for surface in emission.get("public_programmatic_surfaces") or []
        ]
        names = {manifest["product_ref"]}
        names |= {s[k] for s in surfaces for k in s if k.endswith("_ref") and s[k]}
        for entry in behavior.values():
            if entry.get("behavior_contract_path"):
                document = yaml.safe_load((path / entry["behavior_contract_path"]).read_bytes())
                names |= {
                    value
                    for mapping in mappings(document)
                    for key, value in mapping.items()
                    if key.endswith("_ref") and isinstance(value, str)
                }
        fields = (emission.get("installable_artifact") or {}).get("fields") or {}
        value = {k: (fields.get(k) or {}).get("value") for k in fields}
        return {
            "product_ref": manifest["product_ref"],
            "manifest_digest": canonical.digest(manifest),
            "authority_revision": manifest.get("authority_revision"),
            "pin": f"{value.get('package_identity')}=={value.get('version_declaration')}",
            "offers": surfaces,
            "compiled_against": [
                {k: c.get(k) for k in ("product_ref", "manifest_digest")}
                for c in manifest.get("consumed_packages") or []
            ],
            "names": sorted(names),
        }

    def asked(self, call: Callable[[], Any], product: str | None, path: str | None) -> Any:
        before = len(self.checks.rows)
        found = self.checks.run("consumed_package", call, product_ref=product, package=path)
        row = self.checks.rows[before]
        if row["status"] == "passed":
            self.checks.rows.pop()  # one row per package, added when it also fits
            if isinstance(found, list) and path is not None:
                self.row("passed", product, package=path)
        else:
            self.refused = True
            named = (row.get("diagnostics") or {}).get("product_ref")
            row["product_ref"] = product or named
        return found

    def row(self, status: str, product: str | None, **facts: Any) -> None:
        self.checks.add("consumed_package", status, product_ref=product, **facts)


def realize_ports(root: Path, documents: dict[str, Any], checks: Checks) -> None:
    """What the declared stores and unbound ports become, where this compiler generates them."""
    declared = documents["repository"].get("port_realizations")
    name = "l9_semantic_compiler.passes.port_realization"
    if declared is None:
        return
    if importlib.util.find_spec(name) is None:
        checks.add("port_realization", "unavailable", detail=f"{name} is not in this compiler")
        return
    built = checks.run(
        "port_realization",
        lambda: importlib.import_module(name).compile_port_realizations(
            documents["topology"], documents["repository"], root
        ),
    )
    if built is not None:
        checks.rows[-1]["realizations"] = [plain(dict(each.record)) for each in built]


class Twin:
    """The same run over a second copy that also declares sources which mean nothing.

    Whoever opens those opens every source alike, and says nothing about the one it opened.
    """

    def __init__(self, copy: str) -> None:
        root = Path(copy).resolve()
        self.process: subprocess.Popen[bytes] | None = None
        try:
            repository = yaml.safe_load((root / ROOTS["repository"]).read_bytes())
            groups = repository["source_surfaces"]["authoritative"]
            entries = [e for e in mappings(groups) if isinstance(e.get("path"), str)]
            group = next(g for g in groups.values() if isinstance(g, list))
        except (OSError, LookupError, TypeError, AttributeError, StopIteration, yaml.YAMLError):
            return  # the parser refuses these roots, and nothing is compiled from them
        self.declared = sorted({str(e["path"]) for e in entries})
        folders = {(root / name).parent for name in self.declared}
        inside = (f for f in sorted(folders) if f.is_dir() and f.is_relative_to(root))
        decoys = [(folder / DECOY).relative_to(root).as_posix() for folder in inside]
        if not decoys:
            return
        self.root = root.with_name(root.name + "-twin")
        shutil.copytree(root, self.root)
        for name in decoys:
            (self.root / name).write_text("id: l9.decoy/source@1\n", encoding="utf-8")
        entry = {"path": decoys[0], "semantic_role": "decoy", "coordinate": "l9.decoy/source@1"}
        group.append(entry)
        text = yaml.safe_dump(repository, sort_keys=False)
        (self.root / ROOTS["repository"]).write_text(text, encoding="utf-8")
        given = [arg for arg in sys.argv[1:] if arg != copy]
        command = [sys.executable, "-B", __file__, str(self.root), *given, "--twin"]
        self.process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=dict(os.environ)
        )

    @staticmethod
    def reached(checks: Checks) -> list[list[str]]:
        """The compiler's checks in order, with their result: how far a run got."""
        asked = ("behavior_contract", "behavior_contracts", "structural_contract")  # not by a twin
        return [[r["check"], r["status"]] for r in checks.rows if r["check"] not in asked]

    def stop(self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.process.kill()
            self.process.wait()

    def compared(self, checks: Checks, found: dict[str, set[tuple[str, ...]]]) -> dict[str, Any]:
        """Per declared source the functions that open it and do not open every source alike."""
        if self.process is None:
            return {"observed": False, "missing": "the RepositorySpec declares no readable source"}
        output, _ = self.process.communicate()
        if not any(r["check"] == "product_build" and r["status"] == "passed" for r in checks.rows):
            missing = "the product build, which reads the declared sources, did not finish"
            return {"observed": False, "missing": missing}
        twin = json.loads(output) if self.process.returncode == 0 else {}
        # A twin that stopped earlier never showed which later functions open every source.
        if twin.get("reached") != self.reached(checks):
            missing = "the comparison run did not end where this run ended"
            return {"observed": False, "missing": missing}
        opened = twin["opened"]
        alike = {tuple(c) for n, chains in opened.items() if n.endswith(DECOY) for c in chains}
        if not alike:
            missing = "the comparison run opened no decoy, so nothing could be compared"
            return {"observed": False, "missing": missing}
        readers = {
            name: sorted(
                {
                    chain[-1]
                    for file, chains in found.items()
                    if file == name or file.startswith(name.rstrip("/") + "/")
                    for chain in chains - alike
                }
            )
            for name in self.declared
        }
        return {"observed": True, "readers": readers}


def authority_schema(root: str | None, revision: str, name: str) -> dict[str, Any] | None:
    """The authority's schema at the revision the compiler implements, never the checkout's."""
    if not root:
        return None
    done = subprocess.run(
        ["git", "-C", root, "show", f"{revision}:semantics/{name}"],
        env={**GIT_ENV, "HOME": os.environ.get("HOME", "")},
        capture_output=True,
    )
    document = yaml.safe_load(done.stdout) if done.returncode == 0 else None
    return document if isinstance(document, dict) else None


class Contracts:
    """The compiler's own verdict on each behavior and structural contract of the source root."""

    def __init__(
        self,
        root: Path,
        documents: dict[str, Any],
        checks: Checks,
        authority_root: str | None,
        compiler: Any,
    ) -> None:
        self.root, self.checks, self.authority_root = root, checks, authority_root
        self.topology, self.repository = documents["topology"], documents["repository"]
        self.revision = compiler._CANONICAL_AUTHORITY_REVISION
        self.declared: list[tuple[str, str, str]] = []
        for entry in mappings((self.repository.get("source_surfaces") or {}).get("authoritative")):
            name = str(entry.get("path"))
            file = (root / name).resolve()
            schema = self.schema_named(file.read_bytes()) if self.inside(file) else ""
            self.declared.append((name, str(entry.get("coordinate")), schema))

    @staticmethod
    def schema_named(raw: bytes) -> str:
        """The schema a file says it follows, also when nobody can read the rest of it."""
        try:
            document = yaml.safe_load(raw)
        except (ValueError, LookupError, AttributeError, RecursionError, yaml.YAMLError):
            line = re.search(rb"^schema:\s*(\S+)\s*$", raw, re.M)
            return line[1].decode(errors="replace") if line else ""
        return str(document.get("schema")) if isinstance(document, dict) else ""

    def inside(self, file: Path) -> bool:
        return file.is_file() and file.is_relative_to(self.root.resolve())

    def passes(self, check: str, name: str, schema: str) -> tuple[Any, dict[str, Any]] | None:
        module = f"l9_semantic_compiler.passes.{name}"
        rules = authority_schema(self.authority_root, self.revision, schema)
        if importlib.util.find_spec(module) is None or rules is None:
            lacks = f"{module} is not in this compiler" if rules else f"no {schema} at its pin"
            self.checks.add(check, "unavailable", detail=lacks)
            return None
        return importlib.import_module(module), rules

    def behavior(self) -> None:
        named = (self.topology.get("contracts") or {}).get("behavior")
        files = {ref: name for name, ref, schema in self.declared if schema == BEHAVIOR}
        if not named and not files:
            return
        found = self.passes(
            "behavior_contract", "behavior_contract", "behavior_contract.schema.yaml"
        )
        if found is None:
            return
        judge, rules = found
        resolved = self.quietly(
            "behavior_contracts",
            lambda: judge.resolve_behavior_contracts(
                topology=self.topology,
                repository=self.repository,
                repo_root=self.root,
                schema=rules,
            ),
        )
        interfaces = mappings(self.topology.get("interfaces"))
        bound = {entry.get("behavior_contract_ref") for entry in interfaces}
        accepted = resolved.contracts if resolved is not None else {}
        refused = resolved.refused if resolved is not None else {}
        for ref in sorted({*files, *accepted, *refused}):
            facts = {
                "coordinate": ref,
                "path": files.get(ref),
                "bound": ref in bound,
            }
            broken = self.violations(judge, rules, files[ref]) if ref in files else []
            if ref in refused or broken:
                reason = refused[ref].reason if ref in refused else "it breaks its schema's rules"
                facts["result"] = refused[ref].result if ref in refused else None
                self.checks.add(
                    "behavior_contract", "refused", detail=reason, violations=broken, **facts
                )
            else:
                self.checks.add("behavior_contract", "passed", **facts)

    def violations(self, judge: Any, rules: dict[str, Any], name: str) -> list[dict[str, Any]]:
        try:
            document = judge.load_behavior_document((self.root / name).read_bytes(), source=name)
            return [v.record() for v in judge.behavior_contract_violations(document, rules)]
        except self.checks.compiler_error as exc:
            facts = getattr(exc, "diagnostics", None) or {}
            return [{"rule": str(facts.get("rule")), "path": "$", "detail": str(exc)}]

    def structure(self) -> None:
        files = [(name, ref) for name, ref, schema in self.declared if schema == STRUCTURE]
        if not files:
            return
        found = self.passes(
            "structural_contract",
            "structural_requirements",
            "structural_requirements_ir.schema.yaml",
        )
        if found is None:
            return
        judge, rules = found

        def judged(name: str) -> None:
            judge.require_implemented_grammar(rules)
            document = judge.read_document(name, (self.root / name).read_bytes())
            judge.require_document(document, rules)

        for name, ref in files:
            facts = {"coordinate": ref, "path": name}
            self.quietly("structural_contract", partial(judged, name), **facts)

    def quietly(self, check: str, call: Callable[[], Any], **facts: Any) -> Any:
        """This stage asks for the verdict, so the opening is no pass consuming the source."""
        reads, self.checks.reads = self.checks.reads, None
        try:
            return self.checks.run(check, call, **facts)
        finally:
            self.checks.reads = reads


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
    passes = source / "l9_semantic_compiler" / "passes"
    notes = {name: docstring(passes / f"{name}.py") for name in AUTHORED}
    return {name: note for name, note in notes.items() if note}


def docstring(path: Path) -> str | None:
    return ast.get_docstring(ast.parse(path.read_text("utf-8"))) if path.is_file() else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copy", help="disposable copy of the candidate source root; written to")
    parser.add_argument("--compiler-root", required=True)
    parser.add_argument("--authority-root")
    parser.add_argument("--target-binding")
    parser.add_argument("--conformance-root")
    parser.add_argument("--conformance-revision")
    parser.add_argument("--consumed-package", action="append", default=[])
    parser.add_argument("--describe", action="store_true", help="identify the compiler and stop")
    parser.add_argument("--twin", action="store_true", help="only list who opens which file")
    args = parser.parse_args()

    sys.path.insert(0, str(Path(args.compiler_root).resolve() / "src"))
    errors = importlib.import_module("l9_semantic_compiler.engine.errors")
    compiler = importlib.import_module("l9_semantic_compiler.product.compiler")
    facts: dict[str, Any] = {
        "compiler_version": compiler.SemanticCompiler.version,
        "compiler_source": own_source(),
        "authority_revision": compiler._CANONICAL_AUTHORITY_REVISION,
        "loaded_from": str(Path(str(compiler.__file__)).resolve().parents[2]),
    }
    checks = Checks(errors.SemanticCompilerError)
    root = Path(args.copy).resolve()
    if args.describe:
        facts["gate_rules"] = gate_rules(compiler)
        facts["input_notes"] = input_notes(Path(facts["loaded_from"]))
        stages = importlib.import_module("l9_semantic_compiler.passes.implementation")
        facts["stages_an_unknown_can_block"] = sorted(getattr(stages, "RECOGNIZED_STAGES", ()))
        packages = Packages({}, checks, args.consumed_package, compiler)
        for path in args.consumed_package:
            packages.verified(path)
        facts["packages"] = packages.facts
    elif (root / ROOTS["topology"]).exists() or (root / ROOTS["repository"]).exists():
        checks.reads = Reads(root, Path(str(compiler.__file__)).parents[1])
        if args.twin:
            product(root, checks, args)
            opened = {name: sorted(chains) for name, chains in checks.reads.found.items()}
            json.dump({"opened": opened, "reached": Twin.reached(checks)}, sys.stdout)
            return 0
        twin = Twin(args.copy)
        try:
            product(root, checks, args)
            facts["consumption"] = twin.compared(checks, checks.reads.found)
        finally:
            twin.stop()
    else:
        workflow_only(root, checks)
    facts.update(checks=checks.rows, stand_ins=checks.stand_ins, unread=checks.unread)
    facts["sections_not_covered"] = checks.sections
    facts["birth"] = checks.birth
    facts["weakened_rules"] = checks.weakened
    if checks.packages is not None:
        facts["packages"] = checks.packages.facts
        facts["required_capabilities"] = checks.packages.required
    json.dump(facts, sys.stdout, indent=1, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
