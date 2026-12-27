"""Run the canonical GAR pack for a host that has no checkout of its own.

``skills/l9-global-architect`` is the runtime. These three tools only carry it over MCP: they
hand out its artifacts at the revision this server runs, release a bound projection after its own
control has verified it, and run the pack's own validators on a document the caller sends. No
rule, prompt or judgment of GAR's lives here.

Read-only: a document is written to a private temporary directory for the length of one check.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import yaml

from .base import RuntimeContext, ToolInputError, ToolSpec
from .binding import authority_revision, context_python, source_revision

SKILL = "l9-global-architect"
PACK = f"skills/{SKILL}"
AUTHORITY_REPOSITORY = "Quantum-L9/.github"
MODE_CONTROL = "ops/autonomy/architect_mode.py"
#: One page of runtime text, and the largest document a check accepts, in characters.
PAGE_CHARS = 40_000
MAX_DOCUMENT_CHARS = 400_000
#: check name -> (validator, extra flags, whether it reads evidence repositories).
CHECKS: dict[str, tuple[str, tuple[str, ...], bool]] = {
    "architecture_intelligence": (
        "verify_architecture_intelligence.py",
        ("--mode", "admitted"),
        False,
    ),
    "obligations": ("validate_architecture_synthesis.py", ("--owed",), True),
    "architecture_synthesis": ("validate_architecture_synthesis.py", (), True),
    "product_architecture_decision": ("validate_product_architecture_decision.py", (), False),
    "run_state": ("validate_run_state.py", (), True),
}
#: Checks that verify the authority checkout, so they accept ``--authority-root``.
USES_AUTHORITY = frozenset(CHECKS) - {"product_architecture_decision"}


def _pack(context: RuntimeContext) -> Path:
    pack = context.governance_root / PACK
    if not (pack / "runtime/MANIFEST.yaml").is_file():
        raise ToolInputError(f"the GAR pack is absent at {PACK}")
    return pack


def _authority() -> Path | None:
    root = os.environ.get("L9_AUTHORITY_ROOT", "").strip()
    return Path(root) if root and Path(root).is_dir() else None


@contextmanager
def _authority_at_main(context: RuntimeContext) -> Iterator[Path | None]:
    """The authority checkout with HEAD at its ``origin/main``, which the validators require.

    A host may keep HEAD elsewhere: the image checks out the revision its bundles pin, and
    authority main moves on. The mode control takes the same snapshot for ``governance_gar_view``.
    With no ``origin/main`` the checkout is passed as it is and the validator reports that.
    """
    root, main = _authority(), authority_revision(context)
    if root is None or main is None:
        yield root
        return
    snapshots = _module(context.governance_root / "tools/authority/verify_coding_projection.py")
    with snapshots.pinned_checkout(root, main) as holder:
        yield Path(holder) / "authority"


def _load_order(pack: Path) -> tuple[dict[str, Any], list[str]]:
    """The manifest, and what SKILL.md's boot steps make every run load, in that order."""
    manifest = yaml.safe_load((pack / "runtime/MANIFEST.yaml").read_text(encoding="utf-8"))
    overlay = yaml.safe_load(
        (pack / "integrations/REASONING_FOURSOME_BINDING.yaml").read_text(encoding="utf-8")
    )["source_overlay"]
    foursome = sorted(v for k, v in overlay.items() if k.endswith("_ref") and isinstance(v, str))
    ordered: list[str] = []
    for ref in ("SKILL.md", "runtime/MANIFEST.yaml", *manifest["load_order"]):
        ordered.append(ref)
        if ref == "integrations/REASONING_FOURSOME_BINDING.yaml":
            ordered.extend(foursome)
    return manifest, ordered


def _module(path: Path) -> Any:
    """A repository module by its path: this adapter's own ``tools`` hides the root's."""
    spec = importlib.util.spec_from_file_location(f"l9_gar_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ToolInputError(f"cannot load {path.name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _run_receipt(pack: Path) -> Any:
    """The pack's own run-receipt module, which defines what a load-order digest is."""
    return _module(pack / "scripts/write_plan_run.py")


def _skill(context: RuntimeContext) -> dict[str, str]:
    """GAR's SKILL.md as the canonical skill registry resolves it: right place, right digest."""
    root = str(context.governance_root)
    if root not in sys.path:
        sys.path.append(root)
    from ops.skill_routing.materialize import resolve_skill_resource
    from ops.skill_routing.registry import load_registry, skill_index

    registry = load_registry(context.governance_root)
    found = resolve_skill_resource(SKILL, skill_index(registry)[SKILL], context.governance_root)
    return {"name": found["name"], "sha256": found["sha256"], "invocation": found["invocation"]}


def _provenance(context: RuntimeContext, pack: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    receipt = _run_receipt(pack)
    return {
        "runtime": {
            "id": manifest["manifest"]["runtime_id"],
            "version": manifest["manifest"]["version"],
            "load_order_digest": receipt.load_order_digest(receipt.load_order_entries()),
        },
        "source": {
            "repository": "Quantum-L9/Cursor-Governance",
            "revision": source_revision(context),
            "path": PACK,
            "skill": _skill(context),
        },
        "authority": {
            "repository": AUTHORITY_REPOSITORY,
            "revision": authority_revision(context),
        },
    }


def _report(done: dict[str, Any]) -> dict[str, Any]:
    """One validator's JSON document, or why there is none. Silence is never a pass."""
    try:
        report = json.loads(done.get("stdout") or "")
    except json.JSONDecodeError:
        report = None
    if isinstance(report, dict):
        return report
    return {
        "status": "UNKNOWN",
        "reason": done.get("status") if done.get("status") != "completed" else "NO_JSON_REPORT",
        "output": (done.get("stdout") or "").strip()[-2000:],
        "error": (done.get("stderr") or "").strip()[-2000:],
    }


# --- governance_gar_runtime --------------------------------------------------------------


def _pages(files: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    pages: list[list[dict[str, Any]]] = [[]]
    used = 0
    for item in files:
        size = len(item["content"])
        if pages[-1] and used + size > PAGE_CHARS:
            pages.append([])
            used = 0
        pages[-1].append(item)
        used += size
    return pages


def runtime(context: RuntimeContext, arguments: dict[str, Any]) -> dict[str, Any]:
    pack = _pack(context)
    manifest, required = _load_order(pack)
    optional = manifest.get("optional_load") or {}
    name = arguments.get("optional")
    if name is not None:
        if name not in optional:
            raise ToolInputError(f"optional must be one of: {', '.join(sorted(optional))}")
        refs = list(optional[name]["artifacts"])
    else:
        refs = required
    files = []
    for ref in refs:
        data = (pack / ref).read_bytes()
        files.append(
            {
                "path": ref,
                "sha256": hashlib.sha256(data).hexdigest(),
                "content": data.decode("utf-8"),
            }
        )
    pages = _pages(files)
    page = arguments.get("page", 1)
    if not isinstance(page, int) or isinstance(page, bool) or not 1 <= page <= len(pages):
        raise ToolInputError(f"page must be between 1 and {len(pages)}")
    result = {
        **_provenance(context, pack, manifest),
        "loading": name or "required",
        "page": page,
        "pages": len(pages),
        "files": pages[page - 1],
    }
    if name is not None:
        result["load_when"] = optional[name].get("when")
    elif page == 1:
        done = context.run(
            [context_python(context), pack / "scripts/validate_runtime_alignment.py"], timeout=120
        )
        result["order"] = refs
        result["optional"] = {key: spec.get("when") for key, spec in optional.items()}
        result["alignment"] = {
            "validator": f"{PACK}/scripts/validate_runtime_alignment.py",
            "status": "PASS" if done.get("exit_code") == 0 else "FAIL",
            "output": (done.get("stdout") or done.get("stderr") or "").strip()[-3000:],
        }
    return result


# --- governance_gar_view -----------------------------------------------------------------


def view(context: RuntimeContext, arguments: dict[str, Any]) -> dict[str, Any]:
    pack = _pack(context)
    manifest, _ = _load_order(pack)
    wanted, source_class = arguments.get("projection"), arguments.get("source_class")
    with tempfile.TemporaryDirectory(prefix="gar-view-") as scratch:
        command = [context_python(context), context.governance_root / MODE_CONTROL, "on"]
        command += ["--workspace", scratch, "--session-id", f"mcp-{uuid.uuid4()}"]
        if root := _authority():
            command += ["--authority-root", root]
        done = context.run(command, timeout=240, full_output=True)
    mode = _report(done)
    result = {
        **_provenance(context, pack, manifest),
        "control": MODE_CONTROL,
        "mode": mode.get("mode") or "UNKNOWN",
        "blockers": mode.get("blockers") or ([mode] if not mode.get("mode") else []),
    }
    loaded = {
        entry["ref"]: entry.get("views") or []
        for entry in mode.get("load") or []
        if isinstance(entry, dict) and entry.get("ref")
    }
    result["projections"] = sorted(loaded)
    if result["mode"] != "ACTIVE" or wanted is None:
        return result
    if wanted not in loaded:
        raise ToolInputError(f"projection must be one of: {', '.join(sorted(loaded))}")
    composed = json.loads(Path(loaded[wanted][0]).read_text(encoding="utf-8"))
    payload = composed.get("payload") or {}
    result["projection"] = wanted
    result["composition_digest"] = composed.get("composition_digest")
    result["source_classes"] = {key: len(json.dumps(value)) for key, value in payload.items()}
    if source_class is not None:
        if source_class not in payload:
            raise ToolInputError(f"source_class must be one of: {', '.join(sorted(payload))}")
        result["source_class"] = source_class
        result["content"] = payload[source_class]
    return result


# --- governance_gar_check ----------------------------------------------------------------


def check(context: RuntimeContext, arguments: dict[str, Any]) -> dict[str, Any]:
    name = arguments.get("check")
    if name not in CHECKS:
        raise ToolInputError(f"check must be one of: {', '.join(CHECKS)}")
    document, cite = arguments.get("document"), arguments.get("cite")
    needs_document = name != "architecture_intelligence"
    if needs_document and not isinstance(document, dict):
        raise ToolInputError(f"{name} needs a document object")
    if not needs_document and document is not None:
        raise ToolInputError(f"{name} takes no document")
    if cite is not None and (needs_document or not isinstance(cite, str)):
        raise ToolInputError("cite is a SOURCE_CLASS:/POINTER for architecture_intelligence only")
    pack = _pack(context)
    manifest, _ = _load_order(pack)
    script, flags, reads_repositories = CHECKS[name]
    with (
        tempfile.TemporaryDirectory(prefix="gar-check-") as scratch,
        _authority_at_main(context) as authority,
    ):
        command: list[Any] = [context_python(context), pack / "scripts" / script]
        if needs_document:
            body = json.dumps(document)
            if len(body) > MAX_DOCUMENT_CHARS:
                raise ToolInputError(f"document exceeds {MAX_DOCUMENT_CHARS} characters")
            path = Path(scratch) / "document.json"
            path.write_text(body, encoding="utf-8")
            command.append(path)
        command += flags
        if authority is not None and name in USES_AUTHORITY:
            command += ["--authority-root", authority]
            if reads_repositories:
                command += ["--repository-root", f"{AUTHORITY_REPOSITORY}={authority}"]
        if cite is not None:
            command += ["--cite", cite]
        done = context.run(command, timeout=300, full_output=True)
    return {
        **_provenance(context, pack, manifest),
        "check": name,
        "validator": f"{PACK}/scripts/{script}",
        "exit_code": done.get("exit_code"),
        "passed": done.get("status") == "completed" and done.get("exit_code") == 0,
        "document_digest": None
        if document is None
        else "sha256:" + hashlib.sha256(json.dumps(document, sort_keys=True).encode()).hexdigest(),
        "evidence_repositories": [AUTHORITY_REPOSITORY]
        if reads_repositories and authority is not None
        else [],
        "report": _report(done),
    }


def _schema(properties: dict[str, Any], required: tuple[str, ...] = ()) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(required),
        "additionalProperties": False,
    }


def build_specs() -> tuple[ToolSpec, ...]:
    return (
        ToolSpec(
            name="governance_gar_runtime",
            description=(
                "Load the canonical GAR runtime (skills/l9-global-architect) in its manifest's "
                "order, a page at a time, with each file's digest, the runtime version, this "
                "server's source revision and the authority revision. Page 1 also runs the pack's "
                "own alignment validator. Loading activates nothing by itself."
            ),
            input_schema=_schema(
                {
                    "page": {"type": "integer", "minimum": 1, "description": "Defaults to 1."},
                    "optional": {
                        "type": "string",
                        "description": (
                            "Load one of the manifest's optional sets instead, when its condition "
                            "applies: page 1 lists them."
                        ),
                    },
                }
            ),
            handler=runtime,
        ),
        ToolSpec(
            name="governance_gar_view",
            description=(
                "Verify the domain projections GAR binds and, only when every one is admitted and "
                "current, return one source class of one projection. Any blocker is returned "
                "instead of content."
            ),
            input_schema=_schema(
                {
                    "projection": {
                        "type": "string",
                        "description": "A bound projection; omit to verify and list them.",
                    },
                    "source_class": {
                        "type": "string",
                        "description": "One source class; omit to list them with their sizes.",
                    },
                }
            ),
            handler=view,
        ),
        ToolSpec(
            name="governance_gar_check",
            description=(
                "Run one of the GAR pack's own validators on a document and return its report "
                "unchanged. run_state decides whether a run may claim its terminal state; it "
                "verifies claimed bindings here instead of trusting the run."
            ),
            input_schema=_schema(
                {
                    "check": {"type": "string", "enum": list(CHECKS)},
                    "document": {
                        "type": "object",
                        "description": (
                            "The record the validator reads: a synthesis record, a product "
                            "architecture decision, or {runtime, run_state, evaluations, "
                            "synthesis_record}."
                        ),
                    },
                    "cite": {
                        "type": "string",
                        "description": "architecture_intelligence only: SOURCE_CLASS:/POINTER.",
                    },
                },
                ("check",),
            ),
            handler=check,
        ),
    )
