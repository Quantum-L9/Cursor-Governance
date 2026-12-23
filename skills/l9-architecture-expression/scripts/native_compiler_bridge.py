#!/usr/bin/env python3
"""Run the selected Semantic Compiler's own input checks and report what they said.

This process imports the compiler from ``--compiler-root``, calls its validators on a
disposable copy of a candidate source root, and prints one JSON document of facts. It
decides nothing: no schema, gate or rule is restated here, and no row is judged. Reading
the rows and naming an owner is ``qualify_compiler_input.py``'s job.

The copy is required because the compiler writes the derived authority lock inside the
source root. The candidate pack itself is never written.
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import os
import subprocess
import sys
from collections.abc import Callable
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
            self.add(check, "crashed", code=type(exc).__name__, detail=str(exc), **facts)
            return None
        self.add(check, "passed", **facts)
        return value


def commit(root: Path) -> str:
    """Commit the disposable copy: the compiler attests declared roots and binds a revision."""
    for args in (["init", "-q"], ["add", "-A", "."], ["commit", "-q", "--no-gpg-sign", "-m", "x"]):
        subprocess.run(["git", *args], cwd=root, env=GIT_ENV, check=True, capture_output=True)
    done = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, env=GIT_ENV, check=True, capture_output=True
    )
    return done.stdout.decode().strip()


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
        loaded = checks.run("parse", lambda path=path: loader.load_document(path), root=key)
        if loaded is None:
            continue
        documents[key] = loaded.document
        checks.run("seed", lambda key=key: validate.validate_seed(documents[key]), root=key)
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
    revision = commit(root)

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
    gate = build.product_manifest.get("resolved_manifest_gate") or {}
    checks.rows[-1].update(
        failed_gates=sorted(name for name, passed in gate.items() if not passed),
        passed_gates=sorted(name for name, passed in gate.items() if passed),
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

    blockers = checks.run(
        "implementation_lowering",
        lambda: lower(compiler, build, lock_path, paths["repository_path"], binding),
    )
    checks.rows[-1]["blockers"] = plain(blockers or [])


def lower(compiler: Any, build: Any, lock: Path, repository: Path, binding: str) -> list[Any]:
    """Stage 14 under the IR contract the binding declares, where this compiler offers that."""
    args: dict[str, Any] = {
        "authority_lock_path": lock,
        "repository_path": repository,
        "target_binding": binding,
    }
    if "binding_declared_ir" in compiler.compile_implementation.__code__.co_varnames:
        args["binding_declared_ir"] = True
    return list(compiler.compile_implementation(build, **args).blockers)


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
        "loaded_from": str(Path(compiler.__file__).resolve().parents[2]),
    }
    checks = Checks(errors.SemanticCompilerError)
    if not args.describe:
        root = Path(args.copy).resolve()
        if (root / ROOTS["topology"]).exists() or (root / ROOTS["repository"]).exists():
            product(root, checks, args)
        else:
            workflow_only(root, checks)
    json.dump({**facts, "checks": checks.rows}, sys.stdout, indent=1, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
