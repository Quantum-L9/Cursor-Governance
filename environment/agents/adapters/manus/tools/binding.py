"""``governance_binding`` — report one host's projection binding.

Wraps ``ops/autonomy/host_binding.py --host <host>``: one contract per host, so a
report for one host is never evidence about another. This is the same report
``make manus-start`` prints, exposed as a tool so a session can establish
whether operating-plane semantics may be cited *before* it cites them.

Read-only: the binding report verifies and prints, and binds nothing by itself.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

import yaml

from .base import RuntimeContext, ToolInputError, ToolSpec

NAME = "governance_binding"
DESCRIPTION = (
    "Report one host's projection binding (BOUND / NOT_BOUND / DEGRADED) and the "
    "authority commit it resolved against. Read-only: it verifies and prints, and "
    "binds nothing by itself."
)
INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "format": {
            "type": "string",
            "enum": ["json", "line"],
            "description": "Structured report (default) or the human binding line.",
        },
        "host": {
            "type": "string",
            "enum": ["manus", "chatgpt"],
            "description": "The host the session runs on. Defaults to manus.",
        },
    },
    "additionalProperties": False,
}

_BINDING_SCRIPT = "ops/autonomy/host_binding.py"
HOSTS = ("manus", "chatgpt")
_REVISION = re.compile(r"[0-9a-f]{40}")


def requested_host(arguments: dict[str, Any]) -> str:
    host = arguments.get("host", HOSTS[0])
    if host not in HOSTS:
        raise ToolInputError(f"host must be one of: {', '.join(HOSTS)}")
    return host


def host_identity(context: RuntimeContext, host: str) -> dict[str, Any]:
    """The canonical actor and surfaces the host's own binding contract names."""
    path = context.governance_root / "governance/host-bindings" / f"{host}.yaml"
    if not path.is_file():
        return {"contract": None, "actor_ref": None, "surface_refs": []}
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {
        "contract": document.get("artifact_id"),
        "actor_ref": (document.get("host") or {}).get("actor_ref"),
        "surface_refs": (document.get("host") or {}).get("surface_refs") or [],
    }


def source_revision(context: RuntimeContext) -> str | None:
    """The commit this governance tree is, or None. The image carries no Git data, so its build
    records the commit (Dockerfile ``L9_SOURCE_REVISION``); a checkout answers for itself."""
    recorded = os.environ.get("L9_SOURCE_REVISION", "").strip()
    if _REVISION.fullmatch(recorded):
        return recorded
    if not (context.governance_root / ".git").exists():
        return None
    done = context.run(["git", "-C", context.governance_root, "rev-parse", "HEAD"], timeout=30)
    text = (done.get("stdout") or "").strip()
    return text if done.get("exit_code") == 0 and _REVISION.fullmatch(text) else None


def authority_revision(context: RuntimeContext) -> str | None:
    """The org-authority commit this host verifies against: ``origin/main`` of its checkout."""
    root = os.environ.get("L9_AUTHORITY_ROOT", "").strip()
    if not root or not os.path.isdir(root):
        return None
    done = context.run(["git", "-C", root, "rev-parse", "origin/main"], timeout=30)
    text = (done.get("stdout") or "").strip()
    return text if done.get("exit_code") == 0 and _REVISION.fullmatch(text) else None


def collect_binding(
    context: RuntimeContext, *, host: str = "manus", timeout: int = 90
) -> dict[str, Any]:
    """Run the binding report and normalise its outcome."""

    script = context.governance_root / _BINDING_SCRIPT
    if not script.is_file():
        raise ToolInputError(f"binding control absent at {_BINDING_SCRIPT}")

    result = context.run(
        [context_python(context), script, "--host", host, "--format", "json"],
        timeout=timeout,
    )
    if result.get("status") != "completed":
        return {
            "status": "UNKNOWN",
            "reason": result.get("status"),
            "detail": result.get("error") or result.get("timeout_seconds"),
            "raw": result,
        }

    raw = (result.get("stdout") or "").strip()
    try:
        report = json.loads(raw)
    except json.JSONDecodeError:
        return {
            "status": "UNKNOWN",
            "reason": "binding report was not JSON",
            "exit_code": result.get("exit_code"),
            "stderr": (result.get("stderr") or "").strip()[:2000],
        }

    if report.get("host") not in (None, host):
        # A report is evidence about the host it names and no other.
        return {
            "status": "UNKNOWN",
            "host": host,
            "reason": f"the binding report names host {report.get('host')}, not {host}",
        }

    default = report.get("default") or {}
    return {
        "status": report.get("status") or default.get("status") or "UNKNOWN",
        "host": report.get("host"),
        "authority_root": report.get("authority_root"),
        "canonical_binding_ref": report.get("canonical_binding_ref"),
        "default_projection": default,
        "activations": report.get("activations"),
        "blockers": report.get("blockers"),
        "domains": report.get("domains"),
        "fail_open": report.get("fail_open"),
        "exit_code": result.get("exit_code"),
    }


def context_python(context: RuntimeContext) -> str:
    """Prefer the repository's locked interpreter when it exists."""

    candidate = context.governance_root / ".venv/bin/python"
    return str(candidate) if candidate.is_file() else "python3"


def handle(context: RuntimeContext, arguments: dict[str, Any]) -> dict[str, Any]:
    requested = arguments.get("format", "json")
    if requested not in {"json", "line"}:
        raise ToolInputError("format must be json or line")

    host = requested_host(arguments)
    report = collect_binding(context, host=host)
    if requested == "line":
        default = report.get("default_projection") or {}
        if report["status"] == "BOUND":
            sha = (default.get("authority_main") or "")[:12]
            line = (
                f"default projection binding ({host}): BOUND — every default projection "
                f"verified (authority {sha or 'unknown'})"
            )
        else:
            line = (
                f"default projection binding ({host}): {report['status']} — "
                f"{default.get('reason') or 'no reason reported'}"
            )
        return {"status": report["status"], "line": line, "report": report}
    return report


def build_spec() -> ToolSpec:
    return ToolSpec(
        name=NAME,
        description=DESCRIPTION,
        input_schema=INPUT_SCHEMA,
        handler=handle,
    )
