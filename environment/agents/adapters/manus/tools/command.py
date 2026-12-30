"""``governance_command`` — run a canonical slash command for a host that has no checkout.

One mechanism for every command. The catalog is ``commands/COMMANDS_MANIFEST.yaml``. What runs is
the command's own mode control, found through the mode contract whose ``activation.entrypoint`` is
the command's file. Which hosts may run it is that contract's ``intended_consumer.hosts``, and what
the host may do beyond on, status and off is its ``hosted_execution`` section. A new command needs
a contract change and nothing here. No rule, prompt or judgment of any command lives in this file.

A session's mode state is kept in a private scratch directory named by host and session, so no
session reads another's request and the governance checkout is never written.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import yaml

from .base import RuntimeContext, ToolInputError, ToolSpec, resolve_within
from .binding import authority_revision, collect_binding, context_python, source_revision
from .commands import catalog

NAME = "governance_command"
AUTHORITY_REPOSITORY = "Quantum-L9/.github"
ACTIONS = ("on", "status", "off", "runtime", "view", "run")
#: One page of runtime text, and the largest set of documents an operation accepts, in characters.
PAGE_CHARS = 40_000
MAX_DOCUMENT_CHARS = 400_000
#: A session nobody has touched for this long is forgotten; ``on`` starts it again.
SESSION_DAYS = 14
_SESSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{7,199}")
FOURSOME = "integrations/REASONING_FOURSOME_BINDING.yaml"
# Every call reads every mode contract; the C parser builds the same documents several
# times faster (test_the_fast_loader_reads_every_mode_contract_as_the_safe_one_does).
FAST_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


# --- which command, and whether this host may run it --------------------------------------


def _contracts(context: RuntimeContext) -> dict[str, tuple[Path, dict[str, Any]]]:
    """Every mode contract by the command file that enters it."""
    found = {}
    for path in sorted((context.governance_root / "governance").glob("*-mode/MODE.yaml")):
        contract = yaml.load(path.read_text(encoding="utf-8"), Loader=FAST_LOADER)
        entrypoint = (contract.get("activation") or {}).get("entrypoint")
        if isinstance(entrypoint, str):
            found[entrypoint] = (path, contract)
    return found


def limitation(entry: dict[str, Any], contract: dict[str, Any] | None, host: str) -> str | None:
    """Why *host* cannot run this command here, or None when it can."""
    if not entry.get("enabled"):
        return "COMMAND_DISABLED"
    if contract is None:
        return "NO_MODE_CONTROL"
    if host not in ((contract.get("intended_consumer") or {}).get("hosts") or ()):
        return "HOST_NOT_DECLARED"
    if not isinstance(contract.get("hosted_execution"), dict):
        return "HOSTED_EXECUTION_NOT_DECLARED"
    return None


LIMITATIONS = {
    "COMMAND_DISABLED": "the canonical manifest disables this command",
    "NO_MODE_CONTROL": "its procedure needs a host with a checkout; no mode control runs it",
    "HOST_NOT_DECLARED": "its mode contract does not name this host as an intended consumer",
    "HOSTED_EXECUTION_NOT_DECLARED": "its mode contract declares nothing for a hosted surface",
}


def eligibility(context: RuntimeContext, host: str) -> dict[str, dict[str, Any]]:
    """Per slash command: whether *host* may run it here. Being listed is not being runnable."""
    contracts = _contracts(context)
    result = {}
    for entry in catalog(context):
        reason = limitation(entry, contracts.get(entry["file"], (None, None))[1], host)
        result[entry["slash"]] = (
            {"runnable": True}
            if reason is None
            else {"runnable": False, "reason": reason, "detail": LIMITATIONS[reason]}
        )
    return result


class _Command:
    """One resolved command: its file, its contract and this session's private directory."""

    def __init__(self, context: RuntimeContext, arguments: dict[str, Any]) -> None:
        self.context = context
        self.host = arguments.get("host") or "manus"
        wanted = arguments.get("command")
        if not isinstance(wanted, str) or not wanted.strip():
            raise ToolInputError("command must name a slash command, e.g. /architect")
        slash = "/" + wanted.strip().lstrip("/").lower()
        entries = {entry["slash"].lower(): entry for entry in catalog(context)}
        if slash not in entries:
            raise ToolInputError(f"unknown command: {slash}")
        self.slash, self.file = entries[slash]["slash"], entries[slash]["file"]
        self.contract_path, self.contract = _contracts(context).get(self.file, (None, None))
        self.limitation = limitation(entries[slash], self.contract, self.host)
        session = arguments.get("session")
        if session is not None and not (isinstance(session, str) and _SESSION.fullmatch(session)):
            raise ToolInputError("session must be 8 to 200 characters: letters, digits, . _ : / -")
        self.session = session

    @property
    def hosted(self) -> dict[str, Any]:
        return self.contract["hosted_execution"]

    @property
    def operations(self) -> dict[str, dict[str, Any]]:
        return self.hosted.get("operations") or {}

    @property
    def session_id(self) -> str:
        """The id the mode control binds to: it names the host and never echoes the caller's."""
        if self.session is None:
            raise ToolInputError("this action needs a session")
        digest = hashlib.sha256(f"{self.host}\0{self.session}".encode()).hexdigest()
        return f"{self.host}-{digest[:32]}"

    @property
    def workspace(self) -> Path:
        return _sessions_root() / self.session_id

    def script(self, relative: str) -> Path:
        path = resolve_within(self.context.governance_root, relative)
        if path.suffix != ".py" or not path.is_file():
            raise ToolInputError(f"{self.slash}: the contract names no script at {relative}")
        return path

    def control(self, verb: str, *extra: str) -> dict[str, Any]:
        """Run the mode's own control for this session and return its report."""
        script = self.script(self.contract["activation"]["control"])
        command = [context_python(self.context), script, verb, *extra]
        command += ["--workspace", self.workspace, "--session-id", self.session_id]
        if verb != "off" and (root := _authority()):
            command += ["--authority-root", root]
        return _report(self.context.run(command, timeout=240, full_output=True))

    def identity(self) -> dict[str, Any]:
        """What ran and at which revisions: attached to every answer."""
        root = self.context.governance_root
        described: dict[str, Any] = {
            "command": {
                "slash": self.slash,
                "file": self.file,
                "digest": _sha256((root / self.file).read_bytes()),
            },
            "host": self.host,
            "source": {
                "repository": "Quantum-L9/Cursor-Governance",
                "revision": source_revision(self.context),
            },
            "authority": {
                "repository": AUTHORITY_REPOSITORY,
                "revision": authority_revision(self.context),
            },
        }
        if self.contract_path is not None:
            described["contract"] = {
                "path": str(self.contract_path.relative_to(root)),
                "digest": _sha256(self.contract_path.read_bytes()),
                "control": self.contract["activation"]["control"],
            }
        if self.session is not None:
            described["session"] = self.session_id
        return described


# --- session scratch ----------------------------------------------------------------------


def _sessions_root() -> Path:
    return Path(tempfile.gettempdir()) / "l9-command-sessions"


def _open_session(command: _Command) -> None:
    root = _sessions_root()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    oldest = time.time() - SESSION_DAYS * 86_400
    for path in root.iterdir():
        if path.is_dir() and path != command.workspace and path.stat().st_mtime < oldest:
            shutil.rmtree(path, ignore_errors=True)
    command.workspace.mkdir(mode=0o700, exist_ok=True)
    os.utime(command.workspace)


def _served(command: _Command) -> dict[str, dict[str, str]]:
    try:
        return json.loads((command.workspace / "served.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _note_served(command: _Command, kind: str, items: dict[str, str]) -> None:
    """Remember what this server handed to the session, by digest. It is not proof of reading."""
    if command.session is None or not command.workspace.is_dir():
        return
    served = _served(command)
    served.setdefault(kind, {}).update(items)
    draft = command.workspace / f"served.{os.getpid()}.tmp"
    draft.write_text(json.dumps(served, sort_keys=True), encoding="utf-8")
    draft.replace(command.workspace / "served.json")


# --- shared helpers -----------------------------------------------------------------------


def _authority() -> Path | None:
    root = os.environ.get("L9_AUTHORITY_ROOT", "").strip()
    return Path(root) if root and Path(root).is_dir() else None


@contextmanager
def _authority_at_main(context: RuntimeContext) -> Iterator[Path | None]:
    """The authority checkout with HEAD at its ``origin/main``, which the validators require.

    A host may keep HEAD elsewhere: the image checks out the revision its bundles pin, and
    authority main moves on. The mode controls take the same snapshot themselves. With no
    ``origin/main`` the checkout is passed as it is and the validator reports that.
    """
    root, main = _authority(), authority_revision(context)
    if root is None or main is None:
        yield root
        return
    snapshots = _module(context.governance_root / "tools/authority/verify_coding_projection.py")
    with snapshots.pinned_checkout(root, main) as holder:
        yield Path(holder) / "authority"


def _module(path: Path) -> Any:
    """A repository module by its path: this adapter's own ``tools`` hides the root's."""
    spec = importlib.util.spec_from_file_location(f"l9_command_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ToolInputError(f"cannot load {path.name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _report(done: dict[str, Any]) -> dict[str, Any]:
    """One program's JSON document, or why there is none. Silence is never a pass."""
    try:
        report = json.loads(done.get("stdout") or "")
    except json.JSONDecodeError:
        report = None
    if isinstance(report, dict):
        return report
    if isinstance(report, list):
        return {"items": report}
    return {
        "status": "UNKNOWN",
        "reason": done.get("status") if done.get("status") != "completed" else "NO_JSON_REPORT",
        "output": (done.get("stdout") or "").strip()[-2000:],
        "error": (done.get("stderr") or "").strip()[-2000:],
    }


# --- on, status, off ----------------------------------------------------------------------


def _loaded(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        item["ref"]: item
        for item in report.get("load") or []
        if isinstance(item, dict) and item.get("ref") and item.get("views")
    }


def _composed(item: dict[str, Any]) -> dict[str, Any]:
    path = Path(item.get("composed_view") or item["views"][0])
    return json.loads(path.read_text(encoding="utf-8"))


def _projection(
    command: _Command, item: dict[str, Any], composed: dict[str, Any]
) -> dict[str, Any]:
    """One admitted view's outline, and which of its classes this session was handed.

    A view read at an earlier release says so wherever it is shown (ADR-0065, decision 3).
    """
    ref, pending = item["ref"], item.get("rebind_pending")
    digest = composed.get("composition_digest")
    served = _served(command).get("views", {})
    payload = composed.get("payload") or {}
    return {
        "ref": ref,
        "composition_digest": digest,
        "source_classes": {key: len(json.dumps(value)) for key, value in payload.items()},
        "served": sorted(key for key in payload if served.get(f"{ref}#{key}") == digest),
        **({"rebind_pending": pending} if pending else {}),
    }


def _mode(command: _Command, report: dict[str, Any]) -> dict[str, Any]:
    """The control's own report, with server paths replaced by what the host may ask for."""
    mode = report.get("mode") or "UNKNOWN"
    result = {
        **command.identity(),
        "mode": mode,
        "reason": report.get("reason"),
        "blockers": report.get("blockers") or ([] if report.get("mode") else [report]),
        "report": {
            key: value
            for key, value in report.items()
            if key not in {"load", "workspace", "mode", "reason", "blockers"}
        },
    }
    if mode == "ACTIVE":
        items = _loaded(report).values()
        result["load"] = [_projection(command, item, _composed(item)) for item in items]
    result["operations"] = {
        name: {
            "documents": list(spec.get("documents") or {}),
            "optional": list(spec.get("optional") or ()),
            "options": list(spec.get("options") or {}),
        }
        for name, spec in command.operations.items()
    }
    result["not_available_here"] = command.hosted.get("not_hosted") or {}
    conditional = (command.contract.get("conditional_projections") or {}).get("projections") or []
    result["conditional_projections"] = [entry["ref"] for entry in conditional]
    files, _ = _runtime_files(command)
    served = _served(command).get("runtime", {})
    result["runtime"] = {
        "pages": len(_pages(files)),
        "files": len(files),
        "files_served": sum(served.get(item["path"]) == item["sha256"] for item in files),
    }
    return result


def _on(command: _Command, _arguments: dict[str, Any]) -> dict[str, Any]:
    binding = collect_binding(command.context, host=command.host)
    if binding["status"] != "BOUND" or binding.get("host") != command.host:
        return {
            **command.identity(),
            "mode": "BLOCKED",
            "reason": "HOST_NOT_BOUND",
            "blockers": binding.get("blockers") or [binding],
        }
    command.session_id  # noqa: B018 — refuses a missing session before anything is written
    _open_session(command)
    return {**_mode(command, command.control("on")), "binding": binding["status"]}


def _status(command: _Command, _arguments: dict[str, Any]) -> dict[str, Any]:
    return _mode(command, command.control("status"))


def _off(command: _Command, _arguments: dict[str, Any]) -> dict[str, Any]:
    report = command.control("off")
    return {**command.identity(), "mode": report.get("mode") or "UNKNOWN", "report": report}


# --- runtime ------------------------------------------------------------------------------


def _pack(command: _Command) -> Path:
    pack = resolve_within(command.context.governance_root, command.hosted["pack"])
    if not (pack / "SKILL.md").is_file():
        raise ToolInputError(f"{command.slash}: the skill pack is absent at {pack.name}")
    return pack


def _pack_order(pack: Path) -> tuple[dict[str, Any], list[str]]:
    """The pack's manifest and what a run loads, in order.

    With a manifest the order is its own, after SKILL.md, and the Reasoning Foursome overlay
    follows the binding that names it. Without one it is SKILL.md, then the references.
    """
    if not (pack / "runtime/MANIFEST.yaml").is_file():
        references = sorted(p for p in (pack / "references").glob("*") if p.suffix == ".md")
        return {}, ["SKILL.md", *(str(p.relative_to(pack)) for p in references)]
    manifest = yaml.safe_load((pack / "runtime/MANIFEST.yaml").read_text(encoding="utf-8"))
    ordered: list[str] = []
    for ref in ("SKILL.md", "runtime/MANIFEST.yaml", *manifest["load_order"]):
        ordered.append(ref)
        if ref == FOURSOME:
            overlay = yaml.safe_load((pack / ref).read_text(encoding="utf-8"))["source_overlay"]
            ordered += sorted(
                value
                for key, value in overlay.items()
                if key.endswith("_ref") and isinstance(value, str)
            )
    return manifest, ordered


def _runtime_files(
    command: _Command, optional: str | None = None
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The command, its contract and its skill pack, as the files stand at this revision."""
    root, pack = command.context.governance_root, _pack(command)
    manifest, refs = _pack_order(pack)
    sets = manifest.get("optional_load") or {}
    prefix = pack.relative_to(root)
    if optional is not None:
        if optional not in sets:
            raise ToolInputError(f"optional must be one of: {', '.join(sorted(sets)) or 'none'}")
        paths = [prefix / ref for ref in sets[optional]["artifacts"]]
    else:
        contract = command.contract_path.relative_to(root)
        paths = [Path(command.file), contract, *(prefix / ref for ref in refs)]
    files = []
    for path in paths:
        data = (root / path).read_bytes()
        files.append({"path": str(path), "sha256": _sha256(data), "content": data.decode("utf-8")})
    return files, manifest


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


def _skill(command: _Command) -> dict[str, str]:
    """The pack's SKILL.md as the canonical registry resolves it: right place, right digest."""
    root, name = command.context.governance_root, _pack(command).name
    if str(root) not in sys.path:
        sys.path.append(str(root))
    from ops.skill_routing.materialize import resolve_skill_resource
    from ops.skill_routing.registry import load_registry, skill_index

    found = resolve_skill_resource(name, skill_index(load_registry(root))[name], root)
    return {key: found[key] for key in ("name", "sha256", "invocation")}


def _runtime(command: _Command, arguments: dict[str, Any]) -> dict[str, Any]:
    optional = arguments.get("optional")
    files, manifest = _runtime_files(command, optional)
    pages = _pages(files)
    page = arguments.get("page", 1)
    if not isinstance(page, int) or isinstance(page, bool) or not 1 <= page <= len(pages):
        raise ToolInputError(f"page must be between 1 and {len(pages)}")
    result = {
        **command.identity(),
        "skill": _skill(command),
        "loading": optional or "required",
        "page": page,
        "pages": len(pages),
        "files": pages[page - 1],
    }
    pack = _pack(command)
    if manifest:
        # The pack's own receipt module defines what its load-order digest is.
        receipt = _module(pack / "scripts/write_plan_run.py")
        result["pack_runtime"] = {
            "id": manifest["manifest"]["runtime_id"],
            "version": manifest["manifest"]["version"],
            "load_order_digest": receipt.load_order_digest(receipt.load_order_entries()),
        }
    sets = manifest.get("optional_load") or {}
    if optional is not None:
        result["load_when"] = sets[optional].get("when")
    elif page == 1:
        result["order"] = [item["path"] for item in files]
        result["optional"] = {key: spec.get("when") for key, spec in sets.items()}
        if validator := command.hosted.get("pack_validator"):
            done = command.context.run(
                [context_python(command.context), command.script(validator)], timeout=120
            )
            result["pack_validation"] = {
                "validator": validator,
                "status": "PASS" if done.get("exit_code") == 0 else "FAIL",
                "output": (done.get("stdout") or done.get("stderr") or "").strip()[-3000:],
            }
    _note_served(command, "runtime", {i["path"]: i["sha256"] for i in pages[page - 1]})
    return result


# --- view ---------------------------------------------------------------------------------


def _view(command: _Command, arguments: dict[str, Any]) -> dict[str, Any]:
    """One source class of one projection, only while the mode is ACTIVE in this session."""
    wanted, source_class = arguments.get("projection"), arguments.get("source_class")
    if not isinstance(wanted, str):
        raise ToolInputError("view needs a projection; status lists them")
    conditional = (command.contract.get("conditional_projections") or {}).get("projections") or []
    if wanted in {entry["ref"] for entry in conditional}:
        requirement = arguments.get("task_requirement")
        if not isinstance(requirement, str) or not requirement.strip():
            raise ToolInputError(f"{wanted} is conditional: state task_requirement")
        # One argument each: a value that starts with a dash is still only a value.
        report = command.control(
            "load-conditional", f"--ref={wanted}", f"--task-requirement={requirement}"
        )
        views = _loaded({"load": [report["load"]]}) if report.get("status") == "LOADED" else {}
        state = report.get("status") or "UNKNOWN"
    else:
        report = command.control("status")
        state, views = report.get("mode") or "UNKNOWN", _loaded(report)
        if state == "ACTIVE" and wanted not in views:
            raise ToolInputError(f"projection must be one of: {', '.join(sorted(views))}")
        views = views if state == "ACTIVE" else {}
    result = {**command.identity(), "state": state}
    if wanted not in views:
        result["reason"] = report.get("reason")
        result["blockers"] = report.get("blockers") or [report]
        return result
    composed = _composed(views[wanted])
    if source_class is not None:
        payload = composed.get("payload") or {}
        if source_class not in payload:
            raise ToolInputError(f"source_class must be one of: {', '.join(sorted(payload))}")
        result["source_class"] = source_class
        result["content"] = payload[source_class]
        digest = composed.get("composition_digest")
        _note_served(command, "views", {f"{wanted}#{source_class}": digest})
    result["projection"] = _projection(command, views[wanted], composed)
    return result


# --- run ----------------------------------------------------------------------------------


def _documents(spec: dict[str, Any], supplied: Any) -> dict[str, Any]:
    known, optional = spec.get("documents") or {}, set(spec.get("optional") or ())
    supplied = supplied or {}
    if not isinstance(supplied, dict) or not all(isinstance(v, dict) for v in supplied.values()):
        raise ToolInputError("documents must map each document name to a JSON object")
    if unknown := sorted(set(supplied) - set(known)):
        raise ToolInputError(f"unknown documents: {', '.join(unknown)}")
    if missing := sorted(set(known) - optional - set(supplied)):
        raise ToolInputError(f"missing documents: {', '.join(missing)}")
    if len(json.dumps(supplied)) > MAX_DOCUMENT_CHARS:
        raise ToolInputError(f"documents exceed {MAX_DOCUMENT_CHARS} characters")
    return supplied


def _options(spec: dict[str, Any], supplied: Any) -> list[str]:
    known, supplied = spec.get("options") or {}, supplied or {}
    if not isinstance(supplied, dict) or not all(isinstance(v, str) for v in supplied.values()):
        raise ToolInputError("options must map each option name to a string")
    if unknown := sorted(set(supplied) - set(known)):
        raise ToolInputError(f"unknown options: {', '.join(unknown)}")
    return [f"{known[name]}={value}" for name, value in supplied.items()]


def _run(command: _Command, arguments: dict[str, Any]) -> dict[str, Any]:
    """One operation the contract declares, on documents the caller sends, report unchanged."""
    name = arguments.get("operation")
    if name not in command.operations:
        reason = (command.hosted.get("not_hosted") or {}).get(name)
        if reason:
            return {**command.identity(), "operation": name, **_limited(reason)}
        raise ToolInputError(f"operation must be one of: {', '.join(command.operations)}")
    spec = command.operations[name]
    documents = _documents(spec, arguments.get("documents"))
    options = _options(spec, arguments.get("options"))
    script, *verbs = spec["run"]
    line: list[Any] = [context_python(command.context), command.script(script), *verbs]
    if spec.get("session"):
        line += ["--workspace", command.workspace, "--session-id", command.session_id]
    with (
        tempfile.TemporaryDirectory(prefix="command-run-") as scratch,
        _authority_at_main(command.context) if spec.get("authority") else _nothing() as authority,
    ):
        for key, value in documents.items():
            path = Path(scratch) / f"{key}.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            flag = spec["documents"][key]
            line += [flag, path] if flag else [path]
        line += options
        if authority is not None:
            line += ["--authority-root", authority]
            if spec.get("repositories"):
                line += ["--repository-root", f"{AUTHORITY_REPOSITORY}={authority}"]
        done = command.context.run(line, timeout=300, full_output=True)
    return {
        **command.identity(),
        "operation": name,
        "ran": " ".join(spec["run"]),
        "exit_code": done.get("exit_code"),
        "passed": done.get("status") == "completed" and done.get("exit_code") == 0,
        "document_digests": {
            key: _sha256(json.dumps(value, sort_keys=True).encode())
            for key, value in documents.items()
        },
        "evidence_repositories": [AUTHORITY_REPOSITORY]
        if spec.get("repositories") and authority is not None
        else [],
        "report": _report(done),
    }


@contextmanager
def _nothing() -> Iterator[None]:
    yield None


# --- the tool -----------------------------------------------------------------------------


def _limited(reason: str, detail: str | None = None) -> dict[str, Any]:
    return {"status": "CAPABILITY_LIMITED", "reason": reason, "detail": detail or reason}


_HANDLERS = {
    "on": _on,
    "status": _status,
    "off": _off,
    "runtime": _runtime,
    "view": _view,
    "run": _run,
}


def handle(context: RuntimeContext, arguments: dict[str, Any]) -> dict[str, Any]:
    action = arguments.get("action")
    if action not in _HANDLERS:
        raise ToolInputError(f"action must be one of: {', '.join(ACTIONS)}")
    command = _Command(context, arguments)
    if command.limitation is not None:
        reason = command.limitation
        return {**command.identity(), **_limited(reason, LIMITATIONS[reason])}
    return {"action": action, **_HANDLERS[action](command, arguments)}


def build_spec() -> ToolSpec:
    text = {"type": "string"}
    return ToolSpec(
        name=NAME,
        description=(
            "Run a canonical slash command such as /architect or /planner in this session. "
            "'on' turns its mode on and verifies every projection it binds; 'runtime' serves the "
            "command, its contract and its skill a page at a time; 'view' serves one source class "
            "of an admitted projection; 'run' runs one operation the contract declares; 'status' "
            "verifies again, for example after a resume; 'off' ends it. A mode changes what the "
            "session reads, never what it may do."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "command": {**text, "description": "The slash command, e.g. /architect."},
                "action": {"type": "string", "enum": list(ACTIONS)},
                "session": {**text, "description": "This conversation's session id."},
                "host": {
                    "type": "string",
                    "enum": ["manus", "chatgpt"],
                    "description": "The host the session runs on. Defaults to manus.",
                },
                "page": {"type": "integer", "minimum": 1, "description": "runtime: default 1."},
                "optional": {**text, "description": "runtime: one optional set of the pack."},
                "projection": {**text, "description": "view: the projection to read."},
                "source_class": {**text, "description": "view: omit to list them with sizes."},
                "task_requirement": {
                    **text,
                    "description": "view: why this task needs a conditional projection.",
                },
                "operation": {**text, "description": "run: one operation 'on' listed."},
                "documents": {
                    "type": "object",
                    "description": "run: each document the operation names, as a JSON object.",
                },
                "options": {
                    "type": "object",
                    "description": "run: each option the operation names, as text.",
                },
            },
            "required": ["command", "action"],
            "additionalProperties": False,
        },
        handler=handle,
    )
