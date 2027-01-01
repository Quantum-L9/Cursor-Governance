#!/usr/bin/env python3
"""Streamable-HTTP MCP server for the thin Manus governance adapter.

This service exposes a deliberately narrow control plane over the checked-out
L9 governance repository. It does not expose a shell, raw credentials, a
memory provider, or repository-writing tools. Manus continues to edit an
already-authorized workspace through its normal coding environment; this MCP
server makes the shared governance contract discoverable and invokes only the
existing shared bootstrap in an explicit diagnostic or apply mode.
"""

from __future__ import annotations

import argparse
import hmac
import importlib.util
import json
import os
import subprocess
import sys
import time
import tomllib
import uuid
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from typing import Any
from urllib.parse import urlparse

ADAPTER_ROOT = Path(__file__).resolve().parent
if str(ADAPTER_ROOT) not in sys.path:  # tools/ and session/ are local packages
    sys.path.insert(0, str(ADAPTER_ROOT))

from callers import Caller, CallerRefusedError, bind_tokens, load_callers  # noqa: E402
from tools.binding import authority_revision, source_revision  # noqa: E402

from tools import RuntimeContext, build_registry  # noqa: E402

SERVER_NAME = "l9-governance"
#: environment/agents/adapters/manus -> the governance repository root.
GOVERNANCE_ROOT = ADAPTER_ROOT.parents[3]
UNKNOWN_VERSION = "unknown"
PROVENANCE_KEY = "l9.governance/provenance"


def governance_version(root: Path = GOVERNANCE_ROOT) -> str:
    """The released version: ``[project].version`` of the governance pyproject.toml.

    The project is not installed as a package (``[tool.uv] package = false``),
    so the version is read from the file the release engine reads
    (``.l9/release.json`` ``version_authority``). ``/health`` reports it, and
    l9-deploy checks it equals the release tag
    (``.l9/deployment.yaml`` ``health.post_deploy.version_field``). An unreadable
    or versionless pyproject reports ``unknown``, never a guessed version.
    """
    try:
        document = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return UNKNOWN_VERSION
    project = document.get("project")
    version = project.get("version") if isinstance(project, dict) else None
    return version if isinstance(version, str) and version.strip() else UNKNOWN_VERSION


SERVER_VERSION = governance_version()
SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
MAX_REQUEST_BYTES = 1_000_000
MAX_SESSIONS = 1024
MAX_TOOL_OUTPUT_CHARS = 16_000
MAX_DOCUMENT_BYTES = 512_000
MAX_READ_LINES = 500
MAX_SEARCH_RESULTS = 50

ROOT_DOCUMENTS = {
    "AGENTS.md",
    "ARCHITECTURE.md",
    "CANONICAL_LAW.md",
    "INVARIANTS.md",
    "ORG_INVARIANTS.yaml",
    "README.md",
}
READABLE_PREFIXES = (
    "commands/",
    "docs/",
    "environment/agents/",
    "environment/contracts/",
    "governance/",
    "kernels/",
    "ops/autonomy/",
    "ops/config/",
    "rules/",
    "skills/",
)
DENIED_PARTS = {".git", ".venv", "__pycache__", "ops/secrets", "ops/vendor"}
READABLE_SUFFIXES = {".json", ".md", ".mdc", ".py", ".sh", ".toml", ".txt", ".yaml", ".yml"}


class ToolInputError(ValueError):
    """A caller supplied invalid tool input."""


def _truncate(text: str, limit: int = MAX_TOOL_OUTPUT_CHARS) -> str:
    if len(text) <= limit:
        return text
    return f"{text[:limit]}\n… output truncated after {limit} characters"


def _text_content(value: dict[str, Any], *, is_error: bool = False) -> dict[str, Any]:
    serialized = json.dumps(value, indent=2, sort_keys=True)
    result: dict[str, Any] = {
        "content": [{"type": "text", "text": _truncate(serialized)}],
        "structuredContent": value,
    }
    if is_error:
        result["isError"] = True
    return result


def _run(
    command: list[str], *, cwd: Path, timeout: int = 120, full_output: bool = False
) -> dict[str, Any]:
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"command": command, "status": "timed_out", "timeout_seconds": timeout}
    except OSError as exc:
        return {"command": command, "status": "execution_error", "error": str(exc)}
    return {
        "command": command,
        "status": "completed",
        "exit_code": completed.returncode,
        "stdout": completed.stdout if full_output else _truncate(completed.stdout),
        "stderr": _truncate(completed.stderr),
    }


class GovernanceMcpService:
    """Implements the tool layer independently of the HTTP transport."""

    def __init__(
        self,
        governance_root: Path,
        *,
        bootstrap_enabled: bool = False,
        bootstrap_apply_enabled: bool = False,
        memory_lifecycle_enabled: bool = False,
    ) -> None:
        self.governance_root = governance_root.resolve()
        if not (self.governance_root / "CANONICAL_LAW.md").is_file():
            raise ValueError(f"not a Cursor-Governance checkout: {self.governance_root}")
        self.adapter_root = self.governance_root / "environment/agents/adapters/manus"
        self.bootstrap_enabled = bootstrap_enabled
        self.bootstrap_apply_enabled = bootstrap_apply_enabled
        self.memory_lifecycle_enabled = memory_lifecycle_enabled
        self._tool_context = RuntimeContext(
            self.governance_root,
            self.adapter_root,
            runner=lambda command, **options: _run(command, **options),
        )
        self.tool_registry = build_registry(self._tool_context)
        self._source_revision = source_revision(self._tool_context)
        #: Latest session receipt per caller name (None: the primary bearer). Never shared.
        self.session_receipts: dict[str | None, dict[str, Any]] = {}

    def provenance(self) -> dict[str, Any]:
        """What this process serves, on every tool result (``_meta``). An unknown part is null.

        The authority revision is read each time: a session start can move it.
        """
        return {
            "governance_version": SERVER_VERSION,
            "governance_revision": self._source_revision,
            "authority_revision": authority_revision(self._tool_context),
        }

    def tools(self) -> list[dict[str, Any]]:
        tools = [
            {
                "name": "governance_status",
                "description": (
                    "Read the L9 governance checkout status, Manus adapter contract status, and an "
                    "optional workspace Git summary. This tool never changes files."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "workspace": {
                            "type": "string",
                            "description": (
                                "Optional absolute path to a local Git workspace for a read-only "
                                "status summary."
                            ),
                        }
                    },
                    "additionalProperties": False,
                },
            },
            {
                "name": "governance_validate",
                "description": (
                    "Run existing L9 structural validators for the Manus adapter. Mode 'full' also "
                    "validates the agent registry and Program Execution provider descriptor. "
                    "Validators are read-only."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "mode": {
                            "type": "string",
                            "enum": ["manus", "full"],
                            "description": "Validation scope. Defaults to manus.",
                        }
                    },
                    "additionalProperties": False,
                },
            },
            {
                "name": "governance_bootstrap",
                "description": (
                    "Delegate an existing Git workspace to the shared L9 Manus bootstrap. "
                    "This tool requires a bearer-protected deployment; check is observational. "
                    "Apply mode also requires "
                    "--allow-bootstrap-apply and never installs credentials or changes remote "
                    "services."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "workspace": {
                            "type": "string",
                            "description": "Absolute path to the Git workspace to bootstrap.",
                        },
                        "mode": {
                            "type": "string",
                            "enum": ["check", "apply"],
                            "description": (
                                "Use check for diagnostic mode or apply to run the shared "
                                "bootstrap. "
                                "Defaults to check."
                            ),
                        },
                    },
                    "required": ["workspace"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "governance_read",
                "description": (
                    "Read a bounded text range from a governance policy, rule, skill, command, "
                    "adapter, or Program Execution file. Secret, vendor, Git, and "
                    "virtual-environment paths are blocked."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Repository-relative path to an allowed text file.",
                        },
                        "start_line": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "First line to return. Defaults to 1.",
                        },
                        "end_line": {
                            "type": "integer",
                            "minimum": 1,
                            "description": (
                                "Last line to return. Defaults to at most 500 lines after "
                                "start_line."
                            ),
                        },
                    },
                    "required": ["path"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "governance_search",
                "description": (
                    "Search allowed governance text for a literal, case-insensitive query. "
                    "Returns bounded path, line, and excerpt results; it never searches secret "
                    "or Git paths."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "minLength": 2,
                            "maxLength": 160,
                            "description": "Literal text to search for.",
                        },
                        "max_results": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 50,
                            "description": "Maximum number of matching lines. Defaults to 20.",
                        },
                    },
                    "required": ["query"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "governance_list_skills",
                "description": (
                    "List the active L9 skill packs and their short descriptions from the shared "
                    "governance checkout."
                ),
                "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            },
        ]
        if self.memory_lifecycle_enabled:
            tools.extend(
                [
                    {
                        "name": "memory_lifecycle_status",
                        "description": (
                            "Report the hosted-native Memory connector state: manus-native client, "
                            "operator-owned actor admission, live UNKNOWN. No Memory I/O."
                        ),
                        "inputSchema": {
                            "type": "object",
                            "properties": {},
                            "additionalProperties": False,
                        },
                    },
                    {
                        "name": "memory_lifecycle_start",
                        "description": (
                            "Status-only compatibility stub for explicit health-only startup. "
                            "Manus hydrates through the hosted connector; no workspace resolution, "
                            "receipt or operator fallback. "
                            "Memory is not a repository-write precondition."
                        ),
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "workspace": {
                                    "type": "string",
                                    "description": "Retained compatibility input; not resolved.",
                                },
                                "task": {
                                    "type": "string",
                                    "minLength": 1,
                                    "maxLength": 1000,
                                    "description": (
                                        "Current task objective used for bounded context retrieval."
                                    ),
                                },
                                "session_id": {
                                    "type": "string",
                                    "minLength": 1,
                                    "maxLength": 120,
                                    "description": (
                                        "Stable Manus session identifier for lifecycle evidence."
                                    ),
                                },
                            },
                            "required": ["workspace", "task", "session_id"],
                            "additionalProperties": False,
                        },
                    },
                    {
                        "name": "memory_lifecycle_close",
                        "description": (
                            "Status-only compatibility stub; returns the hosted connector state "
                            "without reading workspace, echoing summary, creating a transcript "
                            "or emulating close/admin distill."
                        ),
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "workspace": {
                                    "type": "string",
                                    "description": "Absolute Git workspace path to close.",
                                },
                                "session_id": {
                                    "type": "string",
                                    "minLength": 1,
                                    "maxLength": 120,
                                    "description": (
                                        "The same identifier passed to memory_lifecycle_start."
                                    ),
                                },
                                "summary": {
                                    "type": "string",
                                    "minLength": 1,
                                    "maxLength": 4000,
                                    "description": (
                                        "Concise work summary; do not include credentials "
                                        "or raw secrets."
                                    ),
                                },
                                "next_action": {
                                    "type": "string",
                                    "minLength": 1,
                                    "maxLength": 1000,
                                    "description": (
                                        "The next concrete action for a future continuation."
                                    ),
                                },
                            },
                            "required": ["workspace", "session_id", "summary", "next_action"],
                            "additionalProperties": False,
                        },
                    },
                ]
            )
        tools.extend(spec.schema() for spec in self.tool_registry.values())
        return tools

    def _resolve_workspace(self, raw: Any) -> Path:
        if not isinstance(raw, str) or not raw.strip():
            raise ToolInputError("workspace must be a non-empty absolute path")
        path = Path(raw).expanduser()
        if not path.is_absolute():
            raise ToolInputError("workspace must be an absolute path")
        try:
            resolved = path.resolve(strict=True)
        except OSError as exc:
            raise ToolInputError(f"workspace is not accessible: {exc}") from exc
        if resolved == Path.home().resolve():
            raise ToolInputError("workspace must be a Git repository, not the home directory")
        if not (resolved / ".git").exists():
            probe = _run(
                ["git", "-C", str(resolved), "rev-parse", "--is-inside-work-tree"],
                cwd=self.governance_root,
            )
            if probe.get("exit_code") != 0:
                raise ToolInputError("workspace is not a Git work tree")
        return resolved

    def _allowed_path(self, raw: Any) -> Path:
        if not isinstance(raw, str) or not raw.strip():
            raise ToolInputError("path must be a non-empty repository-relative path")
        candidate = Path(raw)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise ToolInputError("path must be repository-relative and may not traverse upward")
        relative = candidate.as_posix()
        if relative in ROOT_DOCUMENTS:
            allowed = True
        else:
            allowed = any(relative.startswith(prefix) for prefix in READABLE_PREFIXES)
        if not allowed:
            raise ToolInputError("path is outside the governance MCP read allowlist")
        if any(part in DENIED_PARTS for part in candidate.parts):
            raise ToolInputError("path is blocked by the governance MCP safety boundary")
        if candidate.suffix.lower() not in READABLE_SUFFIXES:
            raise ToolInputError("path is not an allowed text artifact")
        resolved = (self.governance_root / candidate).resolve()
        if self.governance_root not in resolved.parents or not resolved.is_file():
            raise ToolInputError(
                "path does not resolve to a readable file in the governance checkout"
            )
        if resolved.stat().st_size > MAX_DOCUMENT_BYTES:
            raise ToolInputError("file exceeds the governance MCP read limit")
        return resolved

    def _iter_searchable_files(self) -> list[Path]:
        files: list[Path] = []
        for root_document in ROOT_DOCUMENTS:
            candidate = self.governance_root / root_document
            if candidate.is_file():
                files.append(candidate)
        for prefix in READABLE_PREFIXES:
            base = self.governance_root / prefix.rstrip("/")
            if not base.is_dir():
                continue
            for candidate in base.rglob("*"):
                if not candidate.is_file() or candidate.suffix.lower() not in READABLE_SUFFIXES:
                    continue
                relative = candidate.relative_to(self.governance_root)
                if any(part in DENIED_PARTS for part in relative.parts):
                    continue
                if candidate.stat().st_size <= MAX_DOCUMENT_BYTES:
                    files.append(candidate)
        return sorted(set(files))

    def _adapter_contract_report(self) -> dict[str, Any]:
        validator = self.adapter_root / "validate_manus_adapter.py"
        spec = importlib.util.spec_from_file_location("manus_validate_manus_adapter", validator)
        if spec is None or spec.loader is None:
            raise ToolInputError(f"unable to load adapter validator at {validator}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.validation_report(self.governance_root)

    def _adapter_contract_errors(self) -> list[str]:
        return self._adapter_contract_report()["errors"]

    def _memory_lifecycle(self):
        """Load the thin lifecycle wrapper after binding it to this checkout."""

        root = str(self.governance_root)
        path = self.adapter_root / "memory_lifecycle.py"
        spec = importlib.util.spec_from_file_location("manus_memory_lifecycle", path)
        if spec is None or spec.loader is None:
            raise ToolInputError(f"unable to load memory lifecycle at {path}")
        module = importlib.util.module_from_spec(spec)
        saved = list(sys.path)
        try:
            if root not in sys.path:
                sys.path.insert(0, root)
            spec.loader.exec_module(module)
        finally:
            sys.path[:] = saved
        return module

    def _require_memory_lifecycle(self) -> None:
        if not self.memory_lifecycle_enabled:
            raise ToolInputError(
                "memory lifecycle requires a bearer-protected MCP deployment with "
                "--enable-memory-lifecycle"
            )

    def status(self, arguments: dict[str, Any], caller: Caller | None = None) -> dict[str, Any]:
        git_head = _run(["git", "rev-parse", "--short", "HEAD"], cwd=self.governance_root)
        git_branch = _run(["git", "status", "--porcelain=v1", "--branch"], cwd=self.governance_root)
        report = self._adapter_contract_report()
        result: dict[str, Any] = {
            "governance_root": str(self.governance_root),
            **self.provenance(),
            "caller": caller.name if caller else None,
            "governance_git_head": git_head.get("stdout", "").strip(),
            "governance_git_status": git_branch.get("stdout", "").strip(),
            "manus_adapter": {
                "status": "validated" if not report["errors"] else "invalid",
                "contract_errors": report["errors"],
                "validation": report,
                "mcp_server": {"transport": "streamable-http", "endpoint": "/mcp"},
                "memory": {
                    "status": report["native_binding"]["status"],
                    "native_client": report["native_binding"]["native_client"],
                    "live": report["live"]["status"],
                    "actor_admission": report["native_binding"]["actor_admission"],
                    "lifecycle": "status-stubs" if self.memory_lifecycle_enabled else "disabled",
                },
                "bootstrap_enabled": self.bootstrap_enabled,
                "bootstrap_apply_enabled": self.bootstrap_apply_enabled,
            },
        }
        receipt = self.session_receipts.get(caller.name if caller else None)
        if receipt is not None:
            result["session_receipt"] = {
                "host": receipt.get("host"),
                "issued_at": receipt.get("issued_at"),
                "binding_status": receipt.get("binding_status"),
                "bound": receipt.get("bound"),
                "authority_sha": receipt.get("authority_sha"),
            }
        if "workspace" in arguments:
            if not self.bootstrap_enabled:
                raise ToolInputError("workspace status requires a bearer-protected MCP deployment")
            workspace = self._resolve_workspace(arguments["workspace"])
            workspace_status = _run(["git", "status", "--porcelain=v1", "--branch"], cwd=workspace)
            workspace_head = _run(["git", "rev-parse", "--short", "HEAD"], cwd=workspace)
            result["workspace"] = {
                "path": str(workspace),
                "git_head": workspace_head.get("stdout", "").strip(),
                "git_status": workspace_status.get("stdout", "").strip(),
            }
        return result

    def memory_lifecycle_status(self, _arguments: dict[str, Any]) -> dict[str, Any]:
        self._require_memory_lifecycle()
        lifecycle = self._memory_lifecycle()
        return lifecycle.native_memory_status()

    def memory_lifecycle_start(self, arguments: dict[str, Any]) -> dict[str, Any]:
        self._require_memory_lifecycle()
        lifecycle = self._memory_lifecycle()
        return lifecycle.start_session(
            workspace=arguments.get("workspace"),
            task=arguments.get("task"),
            session_id=arguments.get("session_id"),
        )

    def memory_lifecycle_close(self, arguments: dict[str, Any]) -> dict[str, Any]:
        self._require_memory_lifecycle()
        lifecycle = self._memory_lifecycle()
        return lifecycle.close_session_from_manus(
            workspace=arguments.get("workspace"),
            session_id=arguments.get("session_id"),
            summary=arguments.get("summary"),
            next_action=arguments.get("next_action"),
        )

    def validate(self, arguments: dict[str, Any]) -> dict[str, Any]:
        if not self.bootstrap_enabled:
            raise ToolInputError("governance_validate requires a bearer-protected MCP deployment")
        mode = arguments.get("mode", "manus")
        if mode not in {"manus", "full"}:
            raise ToolInputError("mode must be manus or full")
        commands = [
            [
                sys.executable,
                str(self.adapter_root / "validate_manus_adapter.py"),
                "--repo-root",
                str(self.governance_root),
            ]
        ]
        if mode == "full":
            commands.extend(
                [
                    [
                        sys.executable,
                        str(self.governance_root / "environment/agents/tools/validate_agents.py"),
                    ],
                ]
            )
        results = [_run(command, cwd=self.governance_root) for command in commands]
        passed = all(item.get("exit_code") == 0 for item in results)
        return {"mode": mode, "status": "passed" if passed else "failed", "checks": results}

    def bootstrap(self, arguments: dict[str, Any]) -> dict[str, Any]:
        workspace = self._resolve_workspace(arguments.get("workspace"))
        mode = arguments.get("mode", "check")
        if mode not in {"check", "apply"}:
            raise ToolInputError("mode must be check or apply")
        if not self.bootstrap_enabled:
            raise ToolInputError("governance bootstrap requires a bearer-protected MCP deployment")
        if mode == "apply" and not self.bootstrap_apply_enabled:
            raise ToolInputError(
                "bootstrap apply requires a bearer-protected MCP deployment with "
                "--allow-bootstrap-apply"
            )
        command = [
            "bash",
            str(self.adapter_root / "install.sh"),
            "--governance",
            str(self.governance_root),
            "--workspace",
            str(workspace),
            "--quiet",
        ]
        if mode == "check":
            command.append("--check")
        result = _run(command, cwd=self.governance_root, timeout=300)
        exit_code = result.get("exit_code")
        if exit_code == 0:
            status = "ready"
        elif exit_code == 6:
            status = "degraded"
        else:
            status = "blocked"
        return {"mode": mode, "workspace": str(workspace), "status": status, "bootstrap": result}

    def read(self, arguments: dict[str, Any]) -> dict[str, Any]:
        path = self._allowed_path(arguments.get("path"))
        start_line = arguments.get("start_line", 1)
        end_line = arguments.get("end_line")
        if not isinstance(start_line, int) or start_line < 1:
            raise ToolInputError("start_line must be a positive integer")
        if end_line is not None and (not isinstance(end_line, int) or end_line < start_line):
            raise ToolInputError("end_line must be an integer greater than or equal to start_line")
        if end_line is None:
            end_line = start_line + MAX_READ_LINES - 1
        end_line = min(end_line, start_line + MAX_READ_LINES - 1)
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        selected = [
            f"{line_number}: {line}"
            for line_number, line in enumerate(lines[start_line - 1 : end_line], start=start_line)
        ]
        return {
            "path": path.relative_to(self.governance_root).as_posix(),
            "start_line": start_line,
            "end_line": min(end_line, len(lines)),
            "total_lines": len(lines),
            "content": "\n".join(selected),
        }

    def search(self, arguments: dict[str, Any]) -> dict[str, Any]:
        query = arguments.get("query")
        if not isinstance(query, str) or not 2 <= len(query.strip()) <= 160:
            raise ToolInputError("query must contain 2 to 160 characters")
        max_results = arguments.get("max_results", 20)
        if not isinstance(max_results, int) or not 1 <= max_results <= MAX_SEARCH_RESULTS:
            raise ToolInputError("max_results must be an integer between 1 and 50")
        needle = query.casefold()
        matches: list[dict[str, Any]] = []
        for path in self._iter_searchable_files():
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for line_number, line in enumerate(lines, start=1):
                if needle in line.casefold():
                    matches.append(
                        {
                            "path": path.relative_to(self.governance_root).as_posix(),
                            "line": line_number,
                            "excerpt": line[:400],
                        }
                    )
                    if len(matches) >= max_results:
                        return {"query": query, "matches": matches, "truncated": True}
        return {"query": query, "matches": matches, "truncated": False}

    def list_skills(self, _arguments: dict[str, Any]) -> dict[str, Any]:
        skills_root = self.governance_root / "skills"
        skills: list[dict[str, str]] = []
        for manifest in sorted(skills_root.glob("*/SKILL.md")):
            if manifest.parent.name.startswith("_"):
                continue
            description = ""
            for line in manifest.read_text(encoding="utf-8", errors="replace").splitlines()[:30]:
                if line.startswith("description:"):
                    description = line.partition(":")[2].strip()
                    break
            skills.append({"name": manifest.parent.name, "description": description})
        return {"skills": skills, "count": len(skills)}

    def call_tool(self, name: str, arguments: Any, caller: Caller | None = None) -> dict[str, Any]:
        if caller is not None:
            known = {tool["name"]: tool for tool in self.tools()}
            try:
                arguments = caller.arguments(known.get(name), name, arguments)
            except CallerRefusedError as exc:
                return _text_content({"error": str(exc), "refused": True}, is_error=True)
        if not isinstance(arguments, dict):
            return _text_content({"error": "tool arguments must be an object"}, is_error=True)
        if caller is None and name == "governance_command":
            # A named caller's host has its own credential; its sessions are opened with that one.
            if arguments.get("host") in {entry.host for entry in load_callers().values()}:
                error = f"host {arguments['host']} has its own caller"
                return _text_content({"error": error, "refused": True}, is_error=True)
        try:
            if name == "governance_status":
                return _text_content(self.status(arguments, caller))
            if name == "governance_validate":
                return _text_content(self.validate(arguments))
            if name == "governance_bootstrap":
                return _text_content(self.bootstrap(arguments))
            if name == "governance_read":
                return _text_content(self.read(arguments))
            if name == "governance_search":
                return _text_content(self.search(arguments))
            if name == "governance_list_skills":
                return _text_content(self.list_skills(arguments))
            if name == "memory_lifecycle_status":
                return _text_content(self.memory_lifecycle_status(arguments))
            if name == "memory_lifecycle_start":
                return _text_content(self.memory_lifecycle_start(arguments))
            if name == "memory_lifecycle_close":
                return _text_content(self.memory_lifecycle_close(arguments))
            spec = self.tool_registry.get(name)
            if spec is not None:
                result = spec.handler(self._tool_context, arguments)
                if name == "governance_session_start":
                    self.session_receipts[caller.name if caller else None] = result
                return _text_content(result)
            return _text_content({"error": f"unknown tool: {name}"}, is_error=True)
        except (ImportError, OSError, RuntimeError, ToolInputError, ValueError) as exc:
            return _text_content({"error": str(exc)}, is_error=True)

    def handle_rpc(self, payload: Any, caller: Caller | None = None) -> dict[str, Any] | None:
        if not isinstance(payload, dict):
            return self._error(None, -32600, "request must be a JSON object")
        request_id = payload.get("id")
        if payload.get("jsonrpc") != "2.0" or not isinstance(payload.get("method"), str):
            return self._error(request_id, -32600, "invalid JSON-RPC request")
        method = payload["method"]
        params = payload.get("params", {})
        if not isinstance(params, dict):
            return self._error(request_id, -32602, "params must be an object")
        if method == "initialize":
            requested = params.get("protocolVersion")
            version = (
                requested
                if requested in SUPPORTED_PROTOCOL_VERSIONS
                else SUPPORTED_PROTOCOL_VERSIONS[0]
            )
            result: dict[str, Any] = {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "instructions": (
                    "Use this MCP server to inspect the shared L9 governance contract and run the "
                    "existing Manus bootstrap. A protected deployment may additionally expose the "
                    "Manus memory status stubs; Memory itself is the hosted connector. "
                    "It never exposes a memory provider, "
                    "credentials, shell, arbitrary file access, or repository-writing tool."
                ),
            }
            return self._result(request_id, result)
        if method == "notifications/initialized":
            return None
        if method == "tools/list":
            tools = self.tools()
            if caller is not None:
                tools = caller.list_tools(tools)
            return self._result(request_id, {"tools": tools})
        if method == "tools/call":
            name = params.get("name")
            if not isinstance(name, str):
                return self._error(request_id, -32602, "tools/call requires a string name")
            result = self.call_tool(name, params.get("arguments", {}), caller)
            result["_meta"] = {PROVENANCE_KEY: self.provenance()}
            return self._result(request_id, result)
        return self._error(request_id, -32601, f"method not found: {method}")

    @staticmethod
    def _result(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    @staticmethod
    def _error(request_id: Any, code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


METRICS_PATH = "/metrics"
#: The l9-deploy project id, by which the organization's metrics store names this service.
METRICS_SERVICE = "cursor-governance"
#: Probes and metric reads say nothing about work done.
UNCOUNTED_PATHS = ("/health", METRICS_PATH)


class RequestMetrics:
    """This server's request counts, in the names and labels every constellation node uses.

    The Gate SDK owns them. Labels are closed sets: a path, a tool, an argument or a caller
    never is one. The runtime network reads ``/metrics`` without a token; the public address
    answers 404 for it before a request gets here (l9-deploy ADR 0030).
    """

    def __init__(self) -> None:
        # Only a running server needs the SDK, not every importer of this module.
        from constellation_node_sdk.runtime import observability  # noqa: PLC0415
        from constellation_node_sdk.runtime.config import NodeRuntimeConfig  # noqa: PLC0415

        self._sdk = observability
        # The SDK reads only the service name from it here. This server is not a Gate node.
        self._config = NodeRuntimeConfig(
            environment="prod",
            node_name=METRICS_SERVICE,
            service_name=METRICS_SERVICE,
            service_version=SERVER_VERSION,
        )
        self._sdk.set_readiness(config=self._config, ready=True)

    def record(self, path: str, status: int, seconds: float) -> None:
        """One answered request. A refusal is the client's doing; only a 5xx is a failure."""
        if path in UNCOUNTED_PATHS:
            return
        if status < 400:
            result = self._sdk.RESULT_ACCEPTED
        elif status < 500:
            result = self._sdk.RESULT_REJECTED
        else:
            result = self._sdk.RESULT_FAILED
        self._sdk.record_execution(config=self._config, result=result, duration_seconds=seconds)

    def exposition(self) -> tuple[bytes, str]:
        response = self._sdk.metrics_response()
        return bytes(response.body), response.headers["content-type"]


class GovernanceMcpRequestHandler(BaseHTTPRequestHandler):
    server: GovernanceMcpHttpServer

    def send_response(self, code: int, message: str | None = None) -> None:
        self._status = int(code)
        super().send_response(code, message)

    def _measured(self, serve: Callable[[], None]) -> None:
        """Serve one request and count it. One that raises before it answers has failed."""
        started = time.perf_counter()
        self._status = int(HTTPStatus.INTERNAL_SERVER_ERROR)
        try:
            serve()
        finally:
            seconds = time.perf_counter() - started
            self.server.metrics.record(urlparse(self.path).path, self._status, seconds)

    def do_GET(self) -> None:  # noqa: N802
        self._measured(self._get)

    def do_POST(self) -> None:  # noqa: N802
        self._measured(self._post)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header(
            "Access-Control-Allow-Headers", "Authorization, Content-Type, MCP-Session-Id"
        )
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.end_headers()

    def _get(self) -> None:
        path = urlparse(self.path).path
        if path == "/health":
            self._send_json(
                HTTPStatus.OK, {"status": "ok", "server": SERVER_NAME, "version": SERVER_VERSION}
            )
            return
        if path == METRICS_PATH:
            body, content_type = self.server.metrics.exposition()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def _post(self) -> None:
        if urlparse(self.path).path != "/mcp":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
            return
        authorized, caller = self._authorized()
        if not authorized:
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "missing or invalid bearer token"})
            return
        content_type = self.headers.get("Content-Type", "").split(";", maxsplit=1)[0].strip()
        if content_type.casefold() != "application/json":
            self._send_json(
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                {"error": "Content-Type must be application/json"},
            )
            return
        content_length = self.headers.get("Content-Length")
        try:
            size = int(content_length or "0")
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid Content-Length"})
            return
        if size <= 0 or size > MAX_REQUEST_BYTES:
            self._send_json(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {"error": "request size is invalid or exceeds the limit"},
            )
            return
        try:
            payload = json.loads(self.rfile.read(size).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "request body must be UTF-8 JSON"})
            return
        # Session binding (MCP Streamable HTTP, session management): ``initialize``
        # issues a session id; every later request must carry one this server
        # issued. Missing is 400, unknown or expired is 404 (the client re-initializes).
        # The id echoed back is always the server's own stored value, never the
        # bytes the client sent, so a request header cannot shape a response header.
        initializing = isinstance(payload, dict) and payload.get("method") == "initialize"
        supplied = self.headers.get("MCP-Session-Id", "")
        if initializing:
            session = self.server.open_session(caller)
        elif not supplied:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "MCP-Session-Id header is required"})
            return
        else:
            issued = self.server.issued_session(supplied, caller)
            if issued is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "unknown or expired MCP session"})
                return
            session = issued
        response = self.server.service.handle_rpc(payload, caller)
        if response is None:
            self.send_response(HTTPStatus.ACCEPTED)
            self.send_header("MCP-Session-Id", session)
            self.end_headers()
            return
        self._send_json(HTTPStatus.OK, response, session=session)

    def _authorized(self) -> tuple[bool, Caller | None]:
        """Whether the bearer is known, and which named caller holds it (None: the primary)."""
        expected = self.server.bearer_token
        if not expected:
            return True, None
        supplied = self.headers.get("Authorization", "").encode("utf-8")
        if hmac.compare_digest(supplied, f"Bearer {expected}".encode()):
            return True, None
        for token, caller in self.server.callers.items():
            if hmac.compare_digest(supplied, f"Bearer {token}".encode()):
                return True, caller
        return False, None

    def _send_json(
        self, status: HTTPStatus, payload: dict[str, Any], *, session: str | None = None
    ) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if session:
            self.send_header("MCP-Session-Id", session)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args: Any) -> None:
        del fmt, args
        return


class GovernanceMcpHttpServer(ThreadingHTTPServer):
    def __init__(
        self,
        server_address: tuple[str, int],
        service: GovernanceMcpService,
        bearer_token: str,
        callers: dict[str, Caller] | None = None,
    ) -> None:
        super().__init__(server_address, GovernanceMcpRequestHandler)
        self.service = service
        self.bearer_token = bearer_token
        self.callers = callers or {}
        self.metrics = RequestMetrics()
        #: session id -> the name of the caller it was issued to (None: the primary bearer).
        self._sessions: dict[str, str | None] = {}
        self._sessions_lock = Lock()

    def open_session(self, caller: Caller | None = None) -> str:
        """Issue a session id for one ``initialize``; the oldest is dropped past the bound."""
        session = str(uuid.uuid4())
        with self._sessions_lock:
            self._sessions[session] = caller.name if caller else None
            while len(self._sessions) > MAX_SESSIONS:
                self._sessions.pop(next(iter(self._sessions)))
        return session

    def issued_session(self, supplied: str, caller: Caller | None = None) -> str | None:
        """The stored id equal to ``supplied``, or None. Another caller's session is unknown."""
        name = caller.name if caller else None
        with self._sessions_lock:
            for known, owner in self._sessions.items():
                if owner == name and hmac.compare_digest(
                    supplied.encode("utf-8"), known.encode("utf-8")
                ):
                    return known
        return None

    def known_session(self, session: str) -> bool:
        return self.issued_session(session) is not None


def _load_token(path: Path | None) -> str:
    if path is None:
        return ""
    try:
        token = path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise ValueError(f"could not read auth token file: {exc}") from exc
    if not token:
        raise ValueError("auth token file is empty")
    return token


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--governance-root",
        type=Path,
        default=Path(__file__).resolve().parents[4],
        help="Cursor-Governance repository root",
    )
    parser.add_argument("--host", default=os.environ.get("L9_MANUS_MCP_HOST", "0.0.0.0"))
    parser.add_argument(
        "--port", type=int, default=int(os.environ.get("L9_MANUS_MCP_PORT", "8787"))
    )
    parser.add_argument(
        "--auth-token-file",
        type=Path,
        help=(
            "Optional file containing the bearer token required on POST /mcp; the token is never "
            "logged."
        ),
    )
    parser.add_argument(
        "--caller-token-file",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help=(
            "Bearer token file of one caller declared in contracts/callers.v1.yaml; repeatable. "
            "Requires --auth-token-file."
        ),
    )
    parser.add_argument(
        "--allow-bootstrap-apply",
        action="store_true",
        help="Enable the mutating bootstrap apply mode; requires --auth-token-file.",
    )
    parser.add_argument(
        "--enable-memory-lifecycle",
        action="store_true",
        help="Expose Memory status compatibility stubs; requires --auth-token-file.",
    )
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    bearer_token = ""
    try:
        bearer_token = _load_token(args.auth_token_file)
        callers = bind_tokens(args.caller_token_file, primary=bearer_token, callers=load_callers())
    except ValueError as exc:
        parser.error(str(exc))
    if args.allow_bootstrap_apply and not bearer_token:
        parser.error("--allow-bootstrap-apply requires --auth-token-file")
    if args.enable_memory_lifecycle and not bearer_token:
        parser.error("--enable-memory-lifecycle requires --auth-token-file")
    try:
        service = GovernanceMcpService(
            args.governance_root,
            bootstrap_enabled=bool(bearer_token),
            bootstrap_apply_enabled=args.allow_bootstrap_apply,
            memory_lifecycle_enabled=args.enable_memory_lifecycle,
        )
    except ValueError as exc:
        parser.error(str(exc))
    server = GovernanceMcpHttpServer((args.host, args.port), service, bearer_token, callers)
    auth_mode = "bearer" if bearer_token else "none"
    print(
        f"{SERVER_NAME} listening on http://{args.host}:{args.port}/mcp "
        f"(auth={auth_mode}; callers={len(callers)}; health=/health)",
        file=sys.stderr,
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
