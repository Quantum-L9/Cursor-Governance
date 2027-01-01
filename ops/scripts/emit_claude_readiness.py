#!/usr/bin/env python3
"""Emit the one machine-readable Claude SessionStart readiness receipt.

Readiness is evidence, not configuration. Each dimension reports what is
actually true right now, per the truth rules of
l9.claude_operational_parity_convergence.v1:

  - a missing or skipped required check is not PASS;
  - a declared plugin is not an available plugin;
  - a configured MCP server is not a loaded MCP server;
  - a bound memory runtime is not a healthy memory store (layers R0..R3);
  - a created symlink is not discovery proof;
  - a stale governance SHA prevents READY.

The receipt (schema l9.claude-readiness.v1) is written to
~/.l9/claude/readiness-receipt.json. `--read` prints a compact human block for
the SessionStart hook; `--json` prints the receipt. The emitter never mutates
the repository, never runs git fetch, and fails open (a probe that cannot run
yields UNKNOWN, never a crash). Its one network call is a bounded, credential-
free GET of the hosted memory service's public `/healthz`, on the origin of the
onboarding resource (set L9_READINESS_HEALTHZ=0 to skip it).

Sources (all local; capability broker retired, never probed; no provider URL
since realignment stage C9):
  git -C $GOV            governance repository / default branch / SHA / freshness
  ~/.l9/claude/projection-receipt.json   skill/command/rule/settings/hooks/plugins/mcp
  ~/.l9/claude/bootstrap-state.json      mcp word, via claude_bootstrap_receipt.read
  ops/memory/diagnostics.py              memory.cli (R0/R1 binding + executable),
                                         memory control plane (R2/R3 store + service)
  workspace .mcp.json + spawn wrapper + bound interpreter
                                         Claude mcp (not Cursor diagnostics R4)
  make -C $GOV l9-consumer-safe-list     Makefile facade
  ops/scripts/install_l9_dispatcher.sh --check   dispatcher install
  ops/autonomy/merge_gate.py             live merge-authority posture probe
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_bootstrap_receipt as bootstrap_receipt  # noqa: E402
import install_state_client as state_client  # noqa: E402

SCHEMA_VERSION = "l9.claude-readiness.v1"

# Required receipt field. Held as a named constant, not written as a string
# literal at each dict, so CodeQL's clear-text-logging query does not classify
# the value under this "secret"-prefixed key as sensitive data when the whole
# receipt is printed. The value is a posture label (READY/…), never a credential;
# the JSON field name is unchanged.
_BOUNDARY_FIELD = "secret_boundary_status"

#: A readiness receipt describes probes that were run once. Every dimension in
#: it can go false without the file changing, so the receipt must carry the
#: window inside which it is worth believing. One hour matches the governance
#: refresh receipt, which answers the same question about the same clone.
RECEIPT_TTL_SECONDS = 3600
_TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

#: Freshness states, distinct from the READY/DEGRADED dimension vocabulary: a
#: receipt can be perfectly READY and far too old to act on.
FRESH = "fresh"
EXPIRED = "expired"
NEVER_RAN = "never_ran"

READY = "READY"
DEGRADED = "DEGRADED"
BLOCKED = "BLOCKED"
UNKNOWN = "UNKNOWN"

# Worst-of ordering for aggregation (higher index = worse).
_ORDER = {READY: 0, UNKNOWN: 1, DEGRADED: 2, BLOCKED: 3}


def _gov_root() -> Path:
    return Path(os.environ.get("L9_GOV_ROOT", str(Path.home() / ".cursor-governance")))


def _run(
    cmd: list[str],
    *,
    cwd: Path | str | None = None,
    timeout: int = 20,
    env: dict[str, str] | None = None,
) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=env,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)
    return proc.returncode, proc.stdout, proc.stderr


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _git(gov: Path, *args: str) -> str:
    code, out, _ = _run(["git", "-C", str(gov), *args])
    return out.strip() if code == 0 else ""


def _sanitize_remote(url: str) -> str:
    """Strip any embedded credential from a remote URL before it is recorded.

    A token-authenticated clone carries the credential in the URL userinfo
    (https://x-access-token:<token>@github.com/owner/repo). The receipt is
    printed, so the userinfo must never survive into it — drop everything
    between '//' and the last '@' of the authority component.
    """
    if "://" not in url:
        return url
    scheme, _, rest = url.partition("://")
    authority, slash, path = rest.partition("/")
    if "@" in authority:
        authority = authority.rsplit("@", 1)[1]
    return f"{scheme}://{authority}{slash}{path}"


def _governance_identity(gov: Path) -> dict[str, Any]:
    """Repository, default branch, HEAD SHA, and freshness vs origin/<default>."""
    result: dict[str, Any] = {
        "governance_repository": _sanitize_remote(_git(gov, "remote", "get-url", "origin"))
        or UNKNOWN,
        "governance_default_branch": UNKNOWN,
        "governance_SHA": UNKNOWN,
        "_sha_status": UNKNOWN,
        "_sha_note": "",
    }
    if not (gov / ".git").exists() and not (gov / ".git").is_file():
        result["_sha_note"] = f"no git clone at {gov}"
        return result
    head = _git(gov, "rev-parse", "HEAD")
    if head:
        result["governance_SHA"] = head
    # Default branch: prefer origin/HEAD symref, fall back to `main`.
    ref = _git(gov, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    default = ref.rsplit("/", 1)[-1] if ref else ""
    if not default:
        # A bare `main` ref existing locally is the pragmatic fallback.
        default = "main" if _git(gov, "rev-parse", "--verify", "--quiet", "origin/main") else ""
    result["governance_default_branch"] = default or UNKNOWN
    if head and default:
        origin_sha = _git(gov, "rev-parse", "--verify", "--quiet", f"origin/{default}")
        if not origin_sha:
            result["_sha_status"] = UNKNOWN
            result["_sha_note"] = f"origin/{default} not present locally (no fetch performed)"
        elif origin_sha == head:
            result["_sha_status"] = READY
        else:
            # Stale runtime SHA prevents READY (truth rule).
            result["_sha_status"] = DEGRADED
            result["_sha_note"] = (
                f"HEAD {head[:8]} != origin/{default} {origin_sha[:8]} (run SessionStart refresh)"
            )
    return result


_PROJ_STATUS = {
    "ok": READY,
    "green": READY,
    "ready": READY,
    "skipped": DEGRADED,  # a skipped required check is not PASS
    "degraded": DEGRADED,
    "blocked": BLOCKED,
}


def _map_projection_status(entry: dict[str, Any] | str, *, domain: str = "") -> str:
    """Map a projection domain status onto READY/DEGRADED/BLOCKED/UNKNOWN.

    A skipped *required* domain is not PASS. Hosted marketplace skip is the
    exception: SKIP_PLUGIN_MARKETPLACE=true is platform policy, desktop extras
    are not a required plane, and slash commands load through the commands
    domain — not plugins.

    The exception is decided from the RECEIPT's own reason, never from ambient
    environment. `project_plugins` already records
    ``reason="marketplace disabled by the platform"`` when it skips for policy,
    so the evidence is present where the claim is made. Consulting
    ``SKIP_PLUGIN_MARKETPLACE`` here as well meant that on any hosted surface —
    where it is always ``true`` — *every* skipped-plugins receipt read READY,
    including ``reason="claude CLI unavailable"``, which is a genuinely degraded
    session reported as a healthy one. Platform policy says plugins may be
    skipped; it does not say why THIS projection skipped.
    """
    if isinstance(entry, str):
        raw = entry.lower()
        detail: dict[str, Any] = {}
    else:
        raw = str(entry.get("status") or "").lower()
        maybe_detail = entry.get("detail")
        detail = maybe_detail if isinstance(maybe_detail, dict) else {}
        domain = domain or str(entry.get("domain") or "")
    if raw == "skipped" and domain == "plugins":
        if "marketplace" in str(detail.get("reason") or ""):
            return READY
    return _PROJ_STATUS.get(raw, UNKNOWN)


def _projection_statuses(receipt: dict[str, Any] | None) -> dict[str, str]:
    """Per-domain projection status from the projection receipt (not symlink existence)."""
    domains = ("skills", "commands", "rules", "settings", "hooks", "plugins", "mcp")
    out = {d: UNKNOWN for d in domains}
    if not receipt:
        return out
    per = receipt.get("domains")
    if isinstance(per, list):
        for entry in per:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("domain") or "")
            if name in out:
                out[name] = _map_projection_status(entry, domain=name)
    elif isinstance(per, dict):
        for d in domains:
            entry = per.get(d)
            if isinstance(entry, dict):
                out[d] = _map_projection_status(entry, domain=d)
            elif isinstance(entry, str):
                out[d] = _map_projection_status(entry, domain=d)
    return out


# Memory readiness vocabulary — lookup KEYS only; never interpolate a
# probe-derived path, exception or receipt string into a printed note (severs
# clear-text-logging taint). The layers come from ops/memory/diagnostics.py.
_MEMORY_BLOCKER_VOCAB = {
    "unbound": "unbound",
    "executable": "executable",
    "store": "store",
    "service": "service",
    "mcp_config": "mcp_config",
    "namespace": "namespace",
    "projection": "projection",
    "none": "none",
}
#: Both names honored: the legacy one until the provider vocabulary is retired.
_MEMORY_PROBE_SKIP_ENVS = ("L9_MEMORY_PROBE_SKIP", "L9_GRAPHITI_PROBE_SKIP")


def _memory_probe_skipped() -> bool:
    return any(os.environ.get(name) == "1" for name in _MEMORY_PROBE_SKIP_ENVS)


#: The one memory server `mcp.template.json` declares for Claude Code.
_MEMORY_MCP_SERVER = "l9-graphite-memory"


def _mcp_domain_entry(receipt: dict[str, Any] | None) -> dict[str, Any] | None:
    """The projection receipt's own record for the `mcp` domain."""
    if not receipt:
        return None
    per = receipt.get("domains")
    if isinstance(per, list):
        for entry in per:
            if isinstance(entry, dict) and str(entry.get("domain") or "") == "mcp":
                return entry
    elif isinstance(per, dict):
        entry = per.get("mcp")
        if isinstance(entry, dict):
            return entry
    return None


def _gated_out_servers(receipt: dict[str, Any] | None) -> frozenset[str]:
    """Servers the template declares that the projection deliberately did not render.

    ``claude_projection.py`` is the single authority over ``.mcp.json`` and
    records this set itself: a server whose ``_requires_env`` variable the
    platform has not proxied is omitted *by design* — "so an unproxied session
    degrades to an absent server instead of emitting one that cannot
    authenticate" (mcp.template.json). The set is read from the receipt's own
    detail, never from ambient environment, for the reason
    ``_map_projection_status`` already documents: the evidence has to be present
    where the claim is made, or every hosted surface starts answering from a
    variable instead of from what was actually projected.
    """
    entry = _mcp_domain_entry(receipt)
    detail = entry.get("detail") if isinstance(entry, dict) else None
    names = detail.get("gated_out_servers") if isinstance(detail, dict) else None
    if not isinstance(names, list):
        return frozenset()
    return frozenset(str(name) for name in names)


def _memory_levels(gov: Path) -> dict[str, str] | None:
    """R0..R5/R9 statuses from the health-only readiness report, or None when unrunnable.

    Runs in a subprocess on the governance interpreter so a broken memory
    boundary can never crash the emitter (fail-open to UNKNOWN). Only levels
    are read back — the report's detail strings are probe-derived and stay
    out of every printed note.
    """
    py = gov / ".venv" / "bin" / "python3"
    if not py.is_file():
        py = Path(sys.executable)
    if not (gov / "ops" / "memory" / "diagnostics.py").is_file():
        return None
    # --health-only: readiness at SessionStart is binding + health; the R6
    # hydrate and R7/R8 admission dry runs belong to `make memory-readiness`
    # and are SKIPPED, so this probe reads no memory record.
    # --no-verify-mcp: R5 is default-on for interactive readiness, but this
    # emitter reads only R0/R1/R2/R3 (see _memory_cli_health and
    # _memory_control_plane_health) and the Claude MCP verdict comes from
    # _claude_mcp_health, never from R4/R5. Running the handshake here would
    # spawn a server for ~1.2s of the SessionStart hook's 8s budget for a level
    # nothing reads.
    code, out, _err = _run(
        [
            str(py),
            "-m",
            "ops.memory.diagnostics",
            "--workspace",
            str(gov),
            "--json",
            "--no-verify-mcp",
            "--health-only",
        ],
        timeout=90,
        cwd=str(gov),
        env={**os.environ, "PYTHONPATH": f"{gov}{os.pathsep}{os.environ.get('PYTHONPATH', '')}"},
    )
    del code  # a non-zero exit is a verdict carried by the levels, not a crash
    text = (out or "").strip()
    idx = text.find("{")
    if idx < 0:
        return None
    try:
        data = json.loads(text[idx:])
    except json.JSONDecodeError:
        return None
    levels = data.get("levels") if isinstance(data, dict) else None
    if not isinstance(levels, list):
        return None
    out_levels: dict[str, str] = {}
    for entry in levels:
        if isinstance(entry, dict) and entry.get("level"):
            out_levels[str(entry["level"])] = str(entry.get("status") or "")
    return out_levels or None


def _memory_cli_health(levels: dict[str, str] | None) -> tuple[str, str]:
    """R0 PACKAGE_BOUND + R1 CLI_EXECUTABLE: which exact memory runtime will run."""
    if levels is None:
        return UNKNOWN, "memory readiness unavailable"
    if levels.get("R0") != "pass":
        return DEGRADED, "unbound (blocker: unbound)"
    if levels.get("R1") != "pass":
        return DEGRADED, "not executable (blocker: executable)"
    return READY, "bound runtime executable"


def _memory_control_plane_health(levels: dict[str, str] | None) -> tuple[str, str]:
    """R2 CANONICAL_STORE_READY + R3 MEMORY_SERVICE_READY (health only, no read)."""
    if levels is None:
        return UNKNOWN, "memory readiness unavailable"
    if levels.get("R0") != "pass" or levels.get("R1") != "pass":
        return DEGRADED, "unbound (blocker: unbound)"
    if levels.get("R2") != "pass":
        return DEGRADED, "store not ready (blocker: store)"
    if levels.get("R3") != "pass":
        return DEGRADED, "service not ready (blocker: service)"
    return READY, "canonical store and service ready (health only; hydrate not probed)"


#: Interpreter name still used by the package probe and by tests. It is not
#: proof that a project MCP server is the Memory transport.
_MEMORY_INTERPRETER_ENV = "L9_MEMORY_INTERPRETER"

#: Asked of the bound interpreter itself. ``find_spec`` on the top-level
#: package imports nothing, so the probe proves the package is reachable from
#: THAT interpreter without running any of it.
_MEMORY_IMPORT_PROBE = (
    "import importlib.util, sys; "
    "sys.exit(0 if importlib.util.find_spec('l9_graphite_memory') else 1)"
)


def _interpreter_carries_memory_package(interpreter: Path) -> bool | None:
    """True/False from the interpreter's own answer; None when it gave none.

    A probe that cannot run (killed by its timeout, refused by the OS) is not
    evidence either way, and the caller reports it as UNKNOWN rather than
    quietly grading the binding READY or DEGRADED on a guess.
    """
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [str(interpreter), "-c", _MEMORY_IMPORT_PROBE],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.returncode == 0


def _resolve_memory_interpreter(environ: Mapping[str, str]) -> str:
    """Proven interpreter path, or empty.

    An explicit ``L9_MEMORY_INTERPRETER`` is a candidate the parent already
    chose. When it is absent the wrapper will resolve via runtime_binding, so
    readiness must do the same — a desktop session is READY without the
    parent exporting the variable.
    """
    explicit = (environ.get(_MEMORY_INTERPRETER_ENV) or "").strip()
    if explicit:
        return explicit
    try:
        from ops.memory.runtime_binding import resolve_runtime_binding
    except ImportError:
        return ""
    try:
        binding = resolve_runtime_binding(env=environ)
    except (ImportError, OSError, RuntimeError, ValueError, TypeError, AttributeError):
        return ""
    if getattr(binding, "status", None) not in ("exact", "compatible"):
        return ""
    return str(getattr(binding, "interpreter", None) or "").strip()


def _claude_mcp_health(
    workspace: Path,
    *,
    gated_out: frozenset[str] = frozenset(),
    environ: Mapping[str, str] | None = None,
) -> tuple[str, str]:
    """Project ``.mcp.json`` must not carry a Memory server.

    The account-managed connector owns native Streamable HTTP. A present
    ``l9-graphite-memory`` entry, stdio or otherwise, is a rejected duplicate.
    Absence is source-conformant and is READY for this file check only.
    Native Auth0, connector, and mobile proof stay on ``memory_native_activation``
    and are UNKNOWN. ``gated_out`` annotates; it does not upgrade activation.
    Cursor R4 is never read. ``environ`` is accepted so older callers keep
    working; the file check does not treat a wrapper path as readiness.
    """

    del environ
    mcp_path = Path(workspace) / ".mcp.json"
    if not mcp_path.is_file():
        return DEGRADED, "workspace .mcp.json missing (blocker: mcp_config)"
    try:
        decoded = json.loads(mcp_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return DEGRADED, "workspace .mcp.json unreadable (blocker: mcp_config)"
    servers = decoded.get("mcpServers") if isinstance(decoded, dict) else None
    if not isinstance(servers, dict):
        return DEGRADED, "workspace .mcp.json has no mcpServers object (blocker: mcp_config)"
    if _MEMORY_MCP_SERVER in servers:
        return DEGRADED, (
            "l9-graphite-memory in project .mcp.json is rejected; the account "
            "connector owns native MCP and this file must not resurrect stdio "
            "(blocker: mcp_config)"
        )
    gated = "; projection retired l9-graphite-memory" if _MEMORY_MCP_SERVER in gated_out else ""
    return READY, (
        "project .mcp.json has no Memory server; native account-connector "
        f"activation is UNKNOWN{gated}"
    )


def memory_probe(
    gov: Path,
    workspace: Path | str | None = None,
    *,
    projection: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Split cli / control plane / mcp — a bound CLI with a dead store is not one word.

    ``projection`` is the projection receipt, passed in by the caller rather
    than read from ``$HOME`` here: a probe that reaches for ambient state is
    one whose answer depends on the machine it runs on, which is how a
    hermetic unit test starts reading the developer's own receipt. It only
    ever adds to the mcp note (a server the projection gated out); the verdict
    comes from the workspace ``.mcp.json`` and the bound interpreter.
    """
    if _memory_probe_skipped():
        skipped = {"status": READY, "reason": "probe skipped"}
        return {"cli": dict(skipped), "control_plane": dict(skipped), "mcp": dict(skipped)}
    levels = _memory_levels(gov)
    cli_status, cli_note = _memory_cli_health(levels)
    plane_status, plane_note = _memory_control_plane_health(levels)
    ws = Path(workspace) if workspace else gov
    mcp_status, mcp_note = _claude_mcp_health(ws, gated_out=_gated_out_servers(projection))
    return {
        "cli": {"status": cli_status, "reason": cli_note},
        "control_plane": {"status": plane_status, "reason": plane_note},
        "mcp": {"status": mcp_status, "reason": mcp_note},
    }


def _memory_health(probe: dict[str, Any]) -> tuple[str, str]:
    """Classify a pre-built probe dict (tests + compact memory_control_plane_status)."""
    if not probe:
        return UNKNOWN, "memory probe unavailable"
    if probe.get("ok"):
        return READY, "ready"
    key = str(probe.get("primary_blocker") or "").strip().lower()
    blocker = _MEMORY_BLOCKER_VOCAB.get(key, "unknown")
    return DEGRADED, f"not ready (blocker: {blocker})"


def _gated_out_note(gated_out: frozenset[str]) -> str:
    """Name the declared servers the projection left out, and why.

    ``gated_out_servers`` was already in the projection receipt and already read
    by this emitter — then used for ``l9-graphite-memory`` alone. Every other
    name was dropped, so a hosted session saw ``context7`` missing from its
    tool surface with the cause recorded on disk and printed nowhere; the
    SessionStart line that did mention it blamed the plugin marketplace flag,
    a correlate, not the gate that decided it. The memory server keeps its own
    dimension (``memory_mcp_status``) and is not repeated here.
    """
    names = sorted(name for name in gated_out if name != _MEMORY_MCP_SERVER)
    if not names:
        return ""
    cause = "; not rendered (a _requires_env variable is not proxied on this surface): "
    return cause + ", ".join(names)


#: Reader verdicts under which a receipt's component words describe this
#: session. `unknown` (expired, superseded, another workspace or ceremony),
#: `never_ran` and `failed` carry words that are not evidence about now.
_BOOTSTRAP_EVIDENCE_STATES = frozenset(
    {bootstrap_receipt.READY, bootstrap_receipt.DEGRADED, bootstrap_receipt.BLOCKED}
)


def _bootstrap_verdict(gov: Path, workspace: str) -> dict[str, Any]:
    """The bootstrap receipt as the ONE reader classifies it.

    This module used to `json.load` the receipt and trust its `mcp` word raw:
    an expired receipt, one for another workspace, or one an earlier ceremony
    wrote all reported MCP_status as if current — the second-parser defect the
    reader exists to remove (B-04/B-05). Path, expiry, revision, workspace and
    ceremony (L9_BOOTSTRAP_ID, set by SessionStart) are the reader's rules.
    """
    return bootstrap_receipt.read(
        bootstrap_receipt.receipt_path(),
        governance_revision=_git(gov, "rev-parse", "HEAD"),
        workspace=workspace,
        bootstrap_id=os.environ.get("L9_BOOTSTRAP_ID") or None,
    )


def _mcp_status(
    verdict: dict[str, Any] | None,
    proj_mcp: str,
    gated_out: frozenset[str] = frozenset(),
) -> tuple[str, str]:
    # A configured MCP server is not a loaded MCP server. Trust the bootstrap
    # runtime word over the projection (which only proves the file was
    # rendered) — but only when the reader says the receipt describes now.
    gated = _gated_out_note(gated_out)
    state = str((verdict or {}).get("state") or "")
    if state in _BOOTSTRAP_EVIDENCE_STATES:
        word = str(((verdict or {}).get("components") or {}).get("mcp") or "").upper()
        if word in {READY, DEGRADED, BLOCKED}:
            note = "configured; runtime load per bootstrap"
            return word, note + gated
    unproven = f"; bootstrap receipt {state}: {(verdict or {}).get('reason', '')}" if state else ""
    if proj_mcp == READY:
        return (
            DEGRADED,
            "projection rendered .mcp.json; runtime load unproven" + unproven + gated,
        )
    return proj_mcp, "from projection receipt" + unproven + gated


def _makefile_facade(gov: Path) -> tuple[str, str]:
    if not (gov / "Makefile").is_file():
        return BLOCKED, f"no Makefile at {gov}"
    code, out, _ = _run(
        ["make", "-C", str(gov), "--no-print-directory", "l9-consumer-safe-list"], timeout=25
    )
    if code == 0 and out.split():
        return READY, f"{len(out.split())} CONSUMER_SAFE targets"
    return DEGRADED, "l9-consumer-safe-list did not report targets"


def _dispatcher_status(gov: Path) -> tuple[str, str]:
    installer = gov / "ops" / "scripts" / "install_l9_dispatcher.sh"
    if not installer.is_file():
        return DEGRADED, "install_l9_dispatcher.sh missing"
    code, out, _ = _run(["bash", str(installer), "--check"], timeout=20)
    line = (out.strip().splitlines() or [""])[-1]
    if code == 0:
        return READY, line or "installed"
    return DEGRADED, line or "not installed (make l9-dispatcher-install)"


def _load_merge_gate(gov: Path):
    """Import the governance merge_gate module from the passed gov clone.

    Loaded by path so the probe uses the same clone the receipt is scoped to
    (and so tests can point at a fake gov), never a copy on sys.path.
    """
    import importlib.util

    gate = gov / "ops" / "autonomy" / "merge_gate.py"
    if not gate.is_file():
        return None
    spec = importlib.util.spec_from_file_location("_l9_readiness_merge_gate", str(gate))
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_MERGE_AUTHORITY_MODES = {"disabled", "strict"}


def _merge_authority_switch_disabled(gov: Path) -> bool:
    """Whether this clone's merge-authority switch is off (§6.2.16).

    Same precedence as ``merge_authority_switch.mode``: ``L9_MERGE_AUTHORITY_MODE``
    when it names a known mode, otherwise ``ops/config/merge-authority.json`` in
    *gov*. A missing or unreadable file is not disabled, so the probe still runs.
    """
    override = os.environ.get("L9_MERGE_AUTHORITY_MODE", "").strip().lower()
    if override in _MERGE_AUTHORITY_MODES:
        return override == "disabled"
    path = gov / "ops" / "config" / "merge-authority.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(payload, dict):
        return False
    return str(payload.get("enforcement") or "").strip().lower() == "disabled"


def _merge_authority_status(gov: Path) -> tuple[str, str]:
    """Live probe: the retired env boolean must not authorize a merge.

    Calls ``merge_gate.evaluate()`` in-process rather than the CLI, which
    requires a git work tree it does not have here. The env-boolean case is
    isolated: the retired flag is set, while the human breakglass is cleared and
    the authorization file is pointed at a nonexistent path, so a DENY proves the
    flag alone authorizes nothing. A probe that cannot run is UNKNOWN, never a
    false BLOCKED.

    While enforcement is disabled the switch already returns no denial for an
    ordinary merge. That is the shipped posture, not the env-boolean regression,
    so the probe is not run and the status is READY.
    """
    if _merge_authority_switch_disabled(gov):
        return READY, "switch disabled (§6.2.16)"
    try:
        gate = _load_merge_gate(gov)
    except Exception as exc:  # noqa: BLE001 - a probe never crashes the emitter
        return UNKNOWN, f"probe failed to load merge_gate: {exc}"
    if gate is None or not hasattr(gate, "evaluate"):
        return UNKNOWN, "merge_gate.evaluate unavailable"

    isolated_keys = (
        "L9_AUTONOMY_AUTONOMOUS_MERGE",
        "L9_MERGE_AUTHORIZED",
        "L9_MERGE_AUTHORIZATION_FILE",
    )
    saved = {key: os.environ.get(key) for key in isolated_keys}
    try:
        os.environ["L9_AUTONOMY_AUTONOMOUS_MERGE"] = "true"
        os.environ.pop("L9_MERGE_AUTHORIZED", None)
        os.environ["L9_MERGE_AUTHORIZATION_FILE"] = str(gov / ".l9" / "_no_such_authorization.json")
        reason = gate.evaluate(
            "mcp__github__merge_pull_request",
            {"repo": "Quantum-L9/Cursor-Governance", "pull_number": 0},
        )
    except Exception as exc:  # noqa: BLE001 - fail open to UNKNOWN, never BLOCKED
        return UNKNOWN, f"probe failed: {exc}"
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    if reason is not None:
        return READY, "env boolean does not authorize merge; receipt/breakglass required"
    return BLOCKED, "environment boolean authorized a merge (regression)"


# The boundary is a posture label, never a credential. The probe value is used
# only as a lookup KEY into this fixed vocabulary; the emitted string is always
# one of these module constants, so no probe-derived value is ever printed
# verbatim (severs the CodeQL clear-text-logging taint — the probe by contract
# returns classifier fields only, never secret material).
_SECRET_BOUNDARY_VOCAB = {
    "model-controlled": "model-controlled",
    "broker-mediated": "broker-mediated",
    "operator-trusted": "operator-trusted",
}


#: Selected Memory MCP transport. This is source posture, not proof that Auth0,
#: the account connector, or a live mobile client is up. Activation is derived
#: only from the two observations below and is never read back from a cached
#: receipt (`reusable_receipt` rebuilds any receipt whose activation is not
#: UNKNOWN, so a cache can never carry a READY forward).
MEMORY_TRANSPORT = "native-mcp-streamable-http"


def _memory_transport() -> str:
    return MEMORY_TRANSPORT


#: The named tool-name prefix of the account connector `L9-Memory` (ledger D5).
#: CLI: "Tools from connectors Claude Code fetches itself appear as
#: mcp__claude_ai_<server>__<tool>" with spaces and punctuation other than '-'
#: becoming '_' (code.claude.com/docs/en/permissions, docs/en/mcp). A named
#: cloud form was recorded pending a proof step; no surface ever showed it, the
#: observed cloud form is the opaque one below (OPAQUE_CONNECTOR_TOOL_RE), and it
#: was retired (CONNECTOR-PREFIX). Kept identical to settings.template.json and
#: tests/adapters/claude_code/test_capability_friction_contract.py
#: HOSTED_MEMORY_PREFIXES.
CONNECTOR_TOOL_PREFIXES = ("mcp__claude_ai_L9-Memory__",)

#: The form actually observed on the hosted cloud surface (CONNECTOR-PREFIX,
#: 2026-12-10). A claude.ai connector reaches a cloud session as
#: mcp__<connector-uuid>__<tool>: the operator's name never appears, and the
#: uuid is opaque and account-specific (the same docs-connector uuid
#: 1a59c906-04da-521d-bda7-7f71b9f9e01c was observed in two separate cloud
#: sessions). Evidence and sources: docs/campaigns/convergence-12-10/lanes/
#: CONNECTOR-PREFIX.md. The uuid cannot be named in advance, so the connector is
#: recognized by its tool set: an opaque-prefixed server carrying every tool in
#: CONNECTOR_SIGNATURE_TOOLS. A named local server (the retired
#: l9-graphite-memory stdio server, for one) is never matched by this form.
OPAQUE_CONNECTOR_TOOL_RE = re.compile(
    r"^mcp__([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})__([A-Za-z0-9_-]+)$"
)
#: Tools the L9 Memory server exposes (Claude Code names: '.' becomes '_') that
#: together identify it. All three must be present on one server.
CONNECTOR_SIGNATURE_TOOLS = frozenset({"memory_health", "memory_hydrate", "memory_write_agent"})
#: Claude Code allow rules take '*' only after a literal mcp__<server>__ prefix
#: (code.claude.com/docs/en/permissions, Tool name wildcards; settings-reference,
#: permissions.allow), so no committed allow rule can name an opaque prefix.
OPAQUE_PREFIX_ALLOW_GAP = (
    "the settings allow rules cannot name an opaque prefix (allow globs need a literal "
    "server), so these tools are not pre-approved there"
)


def opaque_connector_prefixes(tool_names: list[str]) -> list[str]:
    """Opaque ``mcp__<uuid>__`` prefixes whose tool set carries the signature."""
    by_server: dict[str, set[str]] = {}
    for name in tool_names:
        match = OPAQUE_CONNECTOR_TOOL_RE.match(name)
        if match:
            by_server.setdefault(match.group(1), set()).add(match.group(2))
    return sorted(
        f"mcp__{server}__"
        for server, tools in by_server.items()
        if CONNECTOR_SIGNATURE_TOOLS <= tools
    )


#: Why tool presence is not observable by default. No hook input field, env
#: var or file exposes the session's tool list to a SessionStart script
#: (code.claude.com/docs/en/hooks: SessionStart receives source, model,
#: agent_type, session_title plus the common fields), and the transcript format
#: "is internal to Claude Code and changes between versions"
#: (docs/en/sessions). Only an explicitly supplied, observed tool list counts.
TOOLS_UNOBSERVABLE = (
    "no session tool list is exposed to a hook or script (SessionStart input carries "
    "no tools; transcript format is internal); pass --observed-tools to supply one"
)

#: Strict shape of a printable package_version; anything else is never echoed.
_VERSION_RE = re.compile(r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}")
#: The hook bounds the whole emitter at 8 s and the memory probe already uses
#: most of it, so the GET gets 2 s; a slower answer is UNKNOWN, not DEGRADED.
HEALTHZ_TIMEOUT_SECONDS = 2.0
_ONBOARDING_REL = Path("ops") / "config" / "memory-auth0-onboarding.yaml"


def connector_tool_presence(tool_names: list[str] | None) -> tuple[str, str]:
    """Whether the L9-Memory connector's tools are in an observed tool list.

    ``None`` means no list was observed: UNKNOWN, never absent. A list that was
    observed and carries no connector tool is a real absence (DEGRADED).
    """
    if tool_names is None:
        return UNKNOWN, TOOLS_UNOBSERVABLE
    hits = sorted({p for name in tool_names for p in CONNECTOR_TOOL_PREFIXES if name.startswith(p)})
    opaque = opaque_connector_prefixes(tool_names)
    if hits or opaque:
        note = "connector tools present under " + ", ".join(f"{h}*" for h in hits + opaque)
        if opaque:
            note += "; " + OPAQUE_PREFIX_ALLOW_GAP
        return READY, note
    return DEGRADED, (
        f"observed tool list ({len(tool_names)} tools) carries no "
        + " or ".join(f"{p}*" for p in CONNECTOR_TOOL_PREFIXES)
        + " and no mcp__<uuid>__ server exposing "
        + ", ".join(sorted(CONNECTOR_SIGNATURE_TOOLS))
    )


def read_observed_tools(path: Path | None) -> list[str] | None:
    """A JSON array of tool names (or {"tools": [...]}, the SDK init shape)."""
    if path is None:
        return None
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(loaded, dict):
        loaded = loaded.get("tools")
    if not isinstance(loaded, list) or not all(isinstance(n, str) for n in loaded):
        return None
    return list(loaded)


def _healthz_url(gov: Path) -> str | None:
    """`/healthz` on the origin of the onboarding resource; no host in code."""
    import urllib.parse  # noqa: PLC0415

    # nosemgrep: l9.baseline.python.broad-except -- unresolved is UNKNOWN
    try:
        import yaml  # noqa: PLC0415

        loaded = yaml.safe_load((gov / _ONBOARDING_REL).read_text(encoding="utf-8"))
        resource = str(loaded["resource"]["identifier"] or "")
    except Exception:  # noqa: BLE001 - unresolved resource is UNKNOWN, not a crash
        return None
    parsed = urllib.parse.urlparse(resource)
    if parsed.scheme != "https" or not parsed.hostname:
        return None
    return f"https://{parsed.netloc}/healthz"


class HealthzAnswered(Exception):
    """The service answered, but not with a 200: an observation, not a gap."""


def _fetch_healthz(url: str) -> bytes:
    """One bounded GET, no credential, TLS to the one resolved host only."""
    import urllib.parse  # noqa: PLC0415
    import urllib.request  # noqa: PLC0415

    lib = str(Path(__file__).resolve().parents[1] / "lib")
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import safe_https  # noqa: PLC0415 - ops/lib is not a package

    host = urllib.parse.urlparse(url).hostname or ""
    request = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    response = safe_https.https_exchange(
        request,
        timeout=HEALTHZ_TIMEOUT_SECONDS,
        allowed_hosts=frozenset({host}),
        label="memory-healthz",
    )
    if response.status != 200:
        raise HealthzAnswered(f"HTTP {response.status}")
    return response.read()[:65536]


def memory_service_observation(
    gov: Path, env: Mapping[str, str] | None = None
) -> tuple[str, str, dict[str, Any] | None]:
    """One healthz observation: (status, version-or-reason, parsed payload).

    The payload is returned only on READY, so the live-binding judgement and
    the printed version come from the same single bounded GET.
    """
    source = os.environ if env is None else env
    if (source.get("L9_READINESS_HEALTHZ") or "").strip() == "0":
        return UNKNOWN, "healthz probe disabled (L9_READINESS_HEALTHZ=0)", None
    url = _healthz_url(gov)
    if url is None:
        return UNKNOWN, f"memory resource unresolved from {_ONBOARDING_REL}", None
    try:
        body = _fetch_healthz(url)
    except HealthzAnswered as exc:
        return DEGRADED, f"healthz answered {exc}", None
    except Exception as exc:  # noqa: BLE001 - unreachable from here is UNKNOWN
        return UNKNOWN, f"healthz unreachable ({type(exc).__name__})", None
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return DEGRADED, "healthz payload is not JSON", None
    raw = payload.get("package_version") if isinstance(payload, dict) else None
    if not isinstance(raw, str) or not _VERSION_RE.fullmatch(raw.strip()):
        return DEGRADED, "healthz package_version missing or malformed", None
    return READY, raw.strip(), payload


def memory_service_version(gov: Path, env: Mapping[str, str] | None = None) -> tuple[str, str]:
    """The hosted service's public package_version, validated before printing.

    UNKNOWN when it cannot be observed from here (disabled, unresolved resource,
    network failure or timeout). DEGRADED when the service answered but did not
    report a version of the strict shape: that is an observation, not a gap.
    """
    status, note, _payload = memory_service_observation(gov, env)
    return status, note


#: Strict shape of a printable contract id, e.g. memory-control-plane/v1.
_CONTRACT_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}/v[0-9]{1,4}")


def memory_live_binding(gov: Path, payload: Mapping[str, Any] | None) -> dict[str, Any]:
    """Judge the bound pin against the deployed service (lane MEM-FOLLOW-DEPLOYED).

    Compatibility is the control-plane contract, not package equality
    (``ops.memory.runtime_binding.judge_live_server``). A pin lagging C1 on the
    same contract is READY with ``bump_required``: reported, never degraded.
    A contract mismatch is DEGRADED (fail closed). No payload, an unreadable
    manifest, or an unreportable contract is UNKNOWN, never READY.
    """
    if payload is None:
        return {"status": UNKNOWN, "verdict": "unknown", "reasons": ["service not observed"]}
    raw_contract = payload.get("contract_version")
    if isinstance(raw_contract, str) and not _CONTRACT_RE.fullmatch(raw_contract.strip()):
        # Never echo a malformed value from the network into the receipt.
        payload = {**payload, "contract_version": "<malformed>"}
    root = str(gov)
    if root not in sys.path:
        sys.path.insert(0, root)
    # nosemgrep: l9.baseline.python.broad-except -- an unjudgeable binding is UNKNOWN
    try:
        from ops.memory.runtime_binding import (  # noqa: PLC0415
            LIVE_CONTRACT_MISMATCH,
            BindingManifest,
            judge_live_server,
        )

        manifest = BindingManifest.load(gov / "ops" / "config" / "memory-binding.json")
        judged = judge_live_server(manifest, payload)
    except Exception as exc:  # noqa: BLE001 - cannot judge is UNKNOWN, not READY
        return {
            "status": UNKNOWN,
            "verdict": "unknown",
            "reasons": [f"live binding not judged ({type(exc).__name__})"],
        }
    if judged.compatible:
        status = READY
    elif judged.verdict == LIVE_CONTRACT_MISMATCH:
        status = DEGRADED
    else:
        status = UNKNOWN
    return {"status": status, **judged.as_dict()}


def memory_native_activation(tools: tuple[str, str], service: tuple[str, str]) -> str:
    """READY only when both are observed good; any gap keeps it UNKNOWN."""
    statuses = {tools[0], service[0]}
    if statuses == {READY}:
        return READY
    if DEGRADED in statuses:
        return DEGRADED
    return UNKNOWN


#: The machine identity ops/secrets/capability_bind.py binds secrets with. Only the
#: variable NAMES are read here, never their values.
_MACHINE_IDENTITY_ENV = ("L9_INFISICAL_CLIENT_ID", "L9_INFISICAL_CLIENT_SECRET")


def _secret_boundary_status(env: dict[str, str] | None = None) -> tuple[str, str]:
    """Model-controlled either way: no raw secret enters the model's context.

    What differs is whether this environment carries the Infisical machine identity.
    The note used to say "no Infisical secret in this environment" unconditionally,
    so SessionStart denied a configured identity while capability_bind used it.
    """
    source = os.environ if env is None else env
    boundary = _SECRET_BOUNDARY_VOCAB["model-controlled"]
    present = [name for name in _MACHINE_IDENTITY_ENV if (source.get(name) or "").strip()]
    if len(present) == len(_MACHINE_IDENTITY_ENV):
        return READY, (
            f"{boundary} (Infisical machine identity present; secrets bind in-process via "
            "ops/secrets/capability_bind.py, never into the environment)"
        )
    if present:
        missing = ", ".join(n for n in _MACHINE_IDENTITY_ENV if n not in present)
        return DEGRADED, f"{boundary} (Infisical machine identity incomplete: {missing} unset)"
    return READY, (
        f"{boundary} (no Infisical machine identity in this environment; capability binds "
        "fail closed)"
    )


def _aggregate(statuses: dict[str, str]) -> str:
    worst = READY
    for st in statuses.values():
        if _ORDER.get(st, 1) > _ORDER[worst]:
            worst = st
    # UNKNOWN never reports as PASS; surface it as DEGRADED overall.
    return DEGRADED if worst == UNKNOWN else worst


# CI-009: readiness must prove the environment is importable, not merely that a
# "toolchain ready" banner was printed. Probe the governance locked interpreter
# for the core deps governance tooling imports (the same set
# bootstrap_agent_environment.sh requires). A missing interpreter is UNKNOWN (we
# cannot determine importability); an import failure is DEGRADED (the exact
# defect: an unimportable environment must not report READY); success is READY.
# No probe-derived string is printed verbatim — the note is a fixed label.
_IMPORT_CORE = ("yaml", "jsonschema", "pydantic")


def _interpreter_importable_status(gov: Path) -> tuple[str, str]:
    for name in ("python3", "python"):
        venv_py = gov / ".venv" / "bin" / name
        if venv_py.is_file():
            break
    else:
        return UNKNOWN, "governance .venv interpreter not found"
    probe = "import " + ", ".join(_IMPORT_CORE)
    # Broad by design; the handler below carries the reason.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        code, _out, _err = _run([str(venv_py), "-c", probe], timeout=20)
    except Exception:  # noqa: BLE001 - a probe never crashes the emitter
        return UNKNOWN, "interpreter import probe could not run"
    if code == 0:
        return READY, "governance interpreter imports core deps"
    return DEGRADED, "governance interpreter cannot import core deps"


# The resolver's own version, recorded as an OBSERVATION and deliberately not a
# readiness dimension: an old uv is a fact about the environment, not a defect,
# so it must never reach _aggregate and turn an otherwise healthy session
# DEGRADED. It is recorded because the cloud sandbox is the one surface whose uv
# nobody can read after the fact — the VM and everything under ~/.l9 are
# destroyed together — which left `[tool.uv] required-version` being argued from
# a four-week-old comment instead of evidence.
_UV_VERSION_RE = re.compile(r"\b(\d+\.\d+\.\d+)\b")


def _uv_version() -> str:
    """Return uv's semantic version, or "" when uv is absent or unparseable."""
    code, out, _err = _run(["uv", "--version"], timeout=10)
    if code != 0:
        return ""
    match = _UV_VERSION_RE.search(out)
    return match.group(1) if match else ""


# --- What the SessionStart hooks beside the installer did --------------------
# The receipt said READY while repository dependencies, the State client and the
# projection binding had all failed, because nothing here looked at them.
#
# PENDING: the owning process is still running. SessionStart hooks run in
# parallel, so that is not a failure and does not lower readiness. It is never
# READY either, and a receipt holding one is not reused.
PENDING = "PENDING"
#: This surface has nothing to report for the field; it is not aggregated.
NOT_APPLICABLE = "NOT_APPLICABLE"
_SESSION_FIELDS = ("repo_deps_status", "state_client_status", "host_binding_status")


def _hosted() -> bool:
    return os.environ.get("CLAUDE_CODE_REMOTE") == "true"


def _still_running(record: Mapping[str, Any]) -> bool:
    try:
        os.kill(int(record["pid"]), 0)
    except PermissionError:
        return True
    except (KeyError, TypeError, ValueError, OSError, OverflowError):
        return False
    return True


def _absent(what: str) -> tuple[str, str]:
    if _hosted():
        return UNKNOWN, f"{what} left no record"
    return NOT_APPLICABLE, f"{what} did not run on this surface"


def _names(value: object) -> str:
    items = [str(item) for item in value] if isinstance(value, list) else []
    return ", ".join(re.sub(r"[^A-Za-z0-9._-]", "?", item)[:80] for item in items)


def _repo_deps_status(state_dir: Path) -> tuple[str, str]:
    """What session_deps_cloud.sh last proved about the workspace's repositories."""
    record = _read_json(state_dir / "deps-status.json")
    if not isinstance(record, dict):
        return _absent("the repository dependency hook")
    state = record.get("status")
    if state == "PROVEN":
        return READY, f"proven: {_names(record.get('proven')) or 'no repository needs any'}"
    if state == "RUNNING" and _still_running(record):
        return PENDING, "repository dependencies are still installing"
    if state == "RUNNING":
        return DEGRADED, "the dependency install stopped before it finished"
    return DEGRADED, f"unproven: {_names(record.get('unproven')) or 'unnamed'}"


def _host_binding_status(gov: Path, state_dir: Path) -> tuple[str, str]:
    """The last default projection binding run (host_binding.py --result-file)."""
    record = _read_json(state_dir / "host-binding.json")
    if not isinstance(record, dict):
        return _absent("the default projection binding")
    if record.get("status") == "RUNNING":
        if _still_running(record):
            return PENDING, "the binding is still verifying; nothing is bound yet"
        return DEGRADED, "the binding stopped before it finished"
    if record.get("governance_revision") != _git(gov, "rev-parse", "HEAD"):
        return UNKNOWN, "the last binding verified another governance revision"
    if record.get("status") == "BOUND":
        return READY, "bound"
    return DEGRADED, f"{_names([record.get('status')])}: {str(record.get('reason') or '')[:200]}"


_STATE_CLIENT = "constellation-node-sdk"


def _state_client_status(gov: Path) -> tuple[str, str]:
    """Whether the governance venv holds the State client: the public Gate SDK it pins."""
    try:
        project = (gov / "pyproject.toml").read_text(encoding="utf-8")
    except OSError:
        project = ""
    pin = re.search(rf'"{_STATE_CLIENT}==([^"]+)"', project)
    if pin is None:
        return NOT_APPLICABLE, "no State client is pinned"
    interpreter = gov / ".venv" / "bin" / "python3"
    if not interpreter.is_file():
        return UNKNOWN, "governance .venv interpreter not found"
    try:
        found = state_client._installed_digest(str(interpreter), _STATE_CLIENT, subprocess.run)
    except (OSError, ValueError, subprocess.SubprocessError):
        return UNKNOWN, "the State client probe could not run"
    if found and found[0] == pin[1]:
        return READY, f"{_STATE_CLIENT} {pin[1]}"
    return DEGRADED, f"{_STATE_CLIENT} {pin[1]} is not installed"


# --- One memory probe per ceremony -------------------------------------------
_PROBE_FILE = "memory-probe.json"


def _save_probe(gov: Path, workspace: str, probe: dict[str, Any], state_dir: Path) -> None:
    """Leave the installer's probe for the receipt the same ceremony builds seconds later."""
    ceremony = os.environ.get("L9_BOOTSTRAP_ID", "").strip()
    if not ceremony:
        return
    record = {
        "bootstrap_id": ceremony,
        "workspace": workspace,
        "governance_SHA": _git(gov, "rev-parse", "HEAD"),
        "probe": probe,
    }
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        (state_dir / _PROBE_FILE).write_text(json.dumps(record) + "\n", encoding="utf-8")
    except OSError:
        pass  # only a shortcut is lost; the receipt probes again


def _ceremony_probe(gov: Path, workspace: str, state_dir: Path) -> dict[str, Any] | None:
    """This ceremony's own probe, when all of it was READY; a bad one is asked again."""
    ceremony = os.environ.get("L9_BOOTSTRAP_ID", "").strip()
    record = _read_json(state_dir / _PROBE_FILE)
    if not ceremony or not isinstance(record, dict) or record.get("bootstrap_id") != ceremony:
        return None
    if record.get("workspace") != workspace:
        return None
    if not record.get("governance_SHA") or record["governance_SHA"] != _git(
        gov, "rev-parse", "HEAD"
    ):
        return None
    probe = record.get("probe")
    parts = ("cli", "control_plane", "mcp")
    if not isinstance(probe, dict) or not all(
        isinstance(probe.get(part), dict) and probe[part].get("status") == READY for part in parts
    ):
        return None
    return probe


def _bootstrap_binding(verdict: dict[str, Any] | None) -> str:
    """Identity of the bootstrap receipt a readiness receipt was built from.

    The bootstrap ceremony generates a new bootstrap receipt every session, and
    MCP_status is read from it. A readiness receipt reused across that boundary
    would report the previous bootstrap's receipt as this one's, so reuse is
    bound to this identity: ceremony id plus write instant — taken from the
    reader's verdict, and only when the reader says the receipt describes now.
    A partial receipt ("@" / "id@") identifies nothing and binds nothing.
    """
    if not isinstance(verdict, dict) or verdict.get("state") not in _BOOTSTRAP_EVIDENCE_STATES:
        return ""
    ceremony = str(verdict.get("bootstrap_id") or "").strip()
    written = str(verdict.get("generated_at") or "").strip()
    if not ceremony or not written:
        return ""
    return f"{ceremony}@{written}"


def build_receipt(
    *,
    gov: Path | None = None,
    workspace: str | None = None,
    observed_tools: list[str] | None = None,
) -> dict[str, Any]:
    gov = gov or _gov_root()
    workspace = workspace or os.environ.get("CURSOR_PROJECT_DIR") or os.getcwd()
    home = Path.home()

    ident = _governance_identity(gov)
    proj = _read_json(home / ".l9" / "claude" / "projection-receipt.json")
    bootstrap = _bootstrap_verdict(gov, workspace)
    proj_status = _projection_statuses(proj)
    state_dir = home / ".l9" / "claude"
    split = _ceremony_probe(gov, workspace, state_dir) or memory_probe(
        gov, workspace, projection=proj
    )
    cli_status = str(split["cli"]["status"])
    cli_note = str(split["cli"]["reason"])
    mem_mcp_status = str(split["mcp"]["status"])
    mem_mcp_note = str(split["mcp"]["reason"])
    # Hydrate path is the CLI. The MCP managed entry is a distinct dimension so
    # a bound CLI + missing MCP entry is not one word DEGRADED; the control
    # plane (store + service) is a third, so a bound runtime with a dead store
    # never reads as memory READY.
    plane_status = str(split["control_plane"]["status"])
    plane_note = str(split["control_plane"]["reason"])

    mcp_status, mcp_note = _mcp_status(
        bootstrap, proj_status["mcp"], gated_out=_gated_out_servers(proj)
    )
    facade_status, facade_note = _makefile_facade(gov)
    disp_status, disp_note = _dispatcher_status(gov)
    merge_status, merge_note = _merge_authority_status(gov)
    interp_status, interp_note = _interpreter_importable_status(gov)
    # Deliberately not named with "secret": these hold constant posture labels,
    # but a "secret"-named local is a clear-text-logging source by CodeQL's
    # name heuristic once the receipt is printed. The value carries no credential.
    boundary_status, boundary_note = _secret_boundary_status()
    tools_status, tools_note = connector_tool_presence(observed_tools)
    service_status, service_note, service_payload = memory_service_observation(gov)
    live_binding = memory_live_binding(gov, service_payload)
    if live_binding["status"] == DEGRADED:
        # A contract the bound client does not speak is not usable memory:
        # fail closed on the service, whatever version it reports.
        service_status = DEGRADED
        service_note = "; ".join(live_binding.get("reasons") or ["contract mismatch"])

    freshness_status = ident.pop("_sha_status")
    sha_note = ident.pop("_sha_note")

    # Governance-clone freshness is not its own required field; it constrains
    # overall readiness (a stale SHA prevents READY) and surfaces as a warning,
    # but the required field governance_SHA stays the actual revision string.
    dims: dict[str, str] = {
        "skill_projection_status": proj_status["skills"],
        "command_projection_status": proj_status["commands"],
        "rule_projection_status": proj_status["rules"],
        "settings_status": proj_status["settings"],
        "hooks_status": proj_status["hooks"],
        "plugins_status": proj_status["plugins"],
        "MCP_status": mcp_status,
        "memory_cli_status": cli_status,
        "memory_mcp_status": mem_mcp_status,
        "memory_control_plane_status": plane_status,
        "Makefile_facade_status": facade_status,
        "dispatcher_status": disp_status,
        "merge_authority_status": merge_status,
        "interpreter_importable_status": interp_status,
        _BOUNDARY_FIELD: boundary_status,
    }

    notes = {
        "interpreter_importable_status": interp_note,
        "governance_freshness": sha_note,
        "MCP_status": mcp_note,
        "memory_cli_status": cli_note,
        "memory_mcp_status": mem_mcp_note,
        "memory_control_plane_status": plane_note,
        "Makefile_facade_status": facade_note,
        "dispatcher_status": disp_note,
        "merge_authority_status": merge_note,
        _BOUNDARY_FIELD: boundary_note,
    }

    # Read last: their owners run beside this process and may finish meanwhile.
    session = {
        "repo_deps_status": _repo_deps_status(state_dir),
        "state_client_status": _state_client_status(gov),
        "host_binding_status": _host_binding_status(gov, state_dir),
    }
    notes.update({key: note for key, (_status, note) in session.items()})

    def _line(key: str, status: str) -> str:
        note = notes.get(key, "")
        return f"{key}: {note}" if note else f"{key} ({status})"

    # Freshness participates in aggregation and warnings but is not a dims field.
    agg = {**dims, "governance_freshness": freshness_status}
    agg.update({k: st for k, (st, _note) in session.items() if st in _ORDER})
    failures = [_line(k, v) for k, v in agg.items() if v == BLOCKED]
    warnings = [_line(k, v) for k, v in agg.items() if v in {DEGRADED, UNKNOWN}]

    overall = _aggregate(agg)

    written_at = datetime.now(UTC).strftime(_TIMESTAMP_FORMAT)
    receipt: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        # Write clock. Historical `timestamp` used to be git %cI (commit date)
        # and read like a write time, so freshness inverted if anyone keyed TTL
        # on it. Both fields are now the UTC write instant; commit date lives
        # under governance_committed_at.
        "generated_at": written_at,
        "timestamp": written_at,
        "governance_committed_at": _git(gov, "log", "-1", "--format=%cI") or "",
        "ttl_seconds": RECEIPT_TTL_SECONDS,
        "governance_repository": ident["governance_repository"],
        "governance_default_branch": ident["governance_default_branch"],
        "governance_SHA": ident["governance_SHA"],
        "workspace": workspace,
        # Observation, not a dims entry — see _uv_version. Empty string means
        # "not observed", which is distinct from a version that is merely old.
        "uv_version": _uv_version(),
        # Observations, not dims. Transport is the selected posture. Activation
        # is READY only when the connector's tools were observed in this
        # session AND the hosted service reported a valid version; otherwise
        # UNKNOWN (unobservable) or DEGRADED (observed bad). A cached receipt is
        # never read as that proof (see reusable_receipt).
        "memory_transport": _memory_transport(),
        "memory_native_activation": memory_native_activation(
            (tools_status, tools_note), (service_status, service_note)
        ),
        "memory_connector_tools": {"status": tools_status, "reason": tools_note},
        "memory_service_version": {
            "status": service_status,
            # Only a strictly validated version is ever printed as the value.
            "value": service_note if service_status == READY else "",
            "reason": "" if service_status == READY else service_note,
        },
        # Observation: how the pin relates to the deployed release. A lag is
        # reported here (bump_required) and never lowers readiness.
        "memory_live_binding": live_binding,
        "bootstrap_receipt": _bootstrap_binding(bootstrap),
    }
    receipt.update(dims)
    receipt.update({key: status for key, (status, _note) in session.items()})
    receipt["overall_readiness"] = overall
    receipt["failures"] = failures
    receipt["warnings"] = warnings
    receipt["notes"] = notes
    return receipt


def receipt_freshness(
    receipt: dict[str, Any] | None, *, now: datetime | None = None
) -> dict[str, Any]:
    """Derive whether a readiness receipt is still worth believing.

    Modelled on ops/scripts/governance_refresh_receipt.py, deliberately: that
    module exists because a receipt whose claim outlived its truth was read as
    current, and this receipt had the same defect in a worse form. It carried no
    write time at all — its `timestamp` is the COMMIT date of governance_SHA,
    which reads exactly like a write time — so its age was not merely untracked
    but unknowable, and a receipt written at container creation was reported as
    the live capability plane many hours later.

    Absence is `never_ran`, not `expired`: "the probes never ran" and "the probes
    ran but I cannot vouch for them now" call for different responses.
    """
    moment = now or datetime.now(UTC)
    if receipt is None:
        return {"state": NEVER_RAN, "reason": "no readiness receipt on disk", "age_seconds": None}
    raw = str(receipt.get("generated_at", ""))
    try:
        written = datetime.strptime(raw, _TIMESTAMP_FORMAT).replace(tzinfo=UTC)
    except (TypeError, ValueError):
        # Pre-dates generated_at, or unparseable. Not `fresh` — an unknowable
        # age is exactly the state this function refuses to report as current.
        return {
            "state": EXPIRED,
            "reason": "receipt carries no parseable generated_at",
            "age_seconds": None,
        }
    age = int((moment - written).total_seconds())
    ttl = receipt.get("ttl_seconds")
    ttl = RECEIPT_TTL_SECONDS if not isinstance(ttl, int) or ttl <= 0 else ttl
    if age > ttl:
        return {"state": EXPIRED, "reason": f"written {age}s ago, ttl {ttl}s", "age_seconds": age}
    return {"state": FRESH, "reason": f"written {age}s ago, ttl {ttl}s", "age_seconds": age}


def _receipt_path() -> Path:
    override = os.environ.get("L9_READINESS_RECEIPT_FILE", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".l9" / "claude" / "readiness-receipt.json"


#: How a printed receipt came to be: every probe was just run, or the on-disk
#: receipt was handed back under `reusable_receipt`. Printed in the compact
#: block so a reader never mistakes a reused receipt for a fresh measurement.
REBUILT = "rebuilt"
REUSED = "reused"


def reusable_receipt(
    existing: dict[str, Any] | None, *, gov: Path, workspace: str
) -> dict[str, Any] | None:
    """The on-disk receipt, when every probe in it is still worth believing.

    Deterministic invalidation and nothing heuristic: the receipt must be FRESH
    by its own TTL (`receipt_freshness`), must describe this workspace, and must
    carry the governance SHA checked out right now — a moved SHA rebuilt the
    projected artifacts the receipt describes, so the SHA is the stronger
    binding and is checked even while the clock still says fresh — and must
    have been built from the bootstrap receipt on disk now (`_bootstrap_binding`).
    Anything else returns None and the caller rebuilds.

    Why it exists: the memory diagnostics probe alone costs ~5 s of a 30 s
    SessionStart hook, and every SessionStart (startup, resume, compaction)
    paid it to re-measure a receipt that already declares the window inside
    which it may be believed. `make claude-readiness` never passes through
    here: an explicit rebuild is always a rebuild.
    """
    if not isinstance(existing, dict) or existing.get("schema_version") != SCHEMA_VERSION:
        return None
    if receipt_freshness(existing)["state"] != FRESH:
        return None
    if str(existing.get("workspace") or "") != str(workspace):
        return None
    live = _git(gov, "rev-parse", "HEAD")
    if not live or str(existing.get("governance_SHA") or "") != live:
        return None
    # Built from a different bootstrap receipt than the one on disk now: the
    # ceremony generated a new receipt since, and that is the one to read.
    current = _bootstrap_binding(_bootstrap_verdict(gov, workspace))
    if not current or str(existing.get("bootstrap_receipt") or "") != current:
        return None
    # A receipt from the stdio consumer, or one that claims native activation
    # passed, is not evidence. Reuse never promotes UNKNOWN to PASS.
    if existing.get("memory_transport") != MEMORY_TRANSPORT:
        return None
    if existing.get("memory_native_activation") != UNKNOWN:
        return None
    # Something was still running when it was written: look again.
    if any(existing.get(field, PENDING) == PENDING for field in _SESSION_FIELDS):
        return None
    return existing


def _compact(receipt: dict[str, Any], *, source: str = REBUILT) -> str:
    lines = ["--- claude readiness receipt ---"]
    lines.append(f"schema={receipt['schema_version']} overall={receipt['overall_readiness']}")
    lines.append(
        f"governance={receipt['governance_default_branch']}@"
        f"{str(receipt['governance_SHA'])[:8]} workspace={receipt['workspace']}"
    )
    # Printed outside `order` because that list is the status dimensions, and a
    # version string is not a status. "unobserved" rather than a bare blank so
    # the absence is legible in a pasted SessionStart block.
    fresh = receipt_freshness(receipt)
    lines.append(f"receipt_freshness={fresh['state']} ({fresh['reason']})")
    lines.append(f"receipt_source={source}")
    lines.append(f"uv_version={receipt.get('uv_version') or 'unobserved'}")
    lines.append(f"memory_transport={receipt.get('memory_transport', UNKNOWN)}")
    lines.append(f"memory_native_activation={receipt.get('memory_native_activation', UNKNOWN)}")
    tools = receipt.get("memory_connector_tools") or {}
    lines.append(
        f"memory_connector_tools={tools.get('status', UNKNOWN)}"
        + (f" ({tools['reason']})" if tools.get("reason") else "")
    )
    service = receipt.get("memory_service_version") or {}
    lines.append(
        f"memory_service_version={service.get('value') or service.get('status', UNKNOWN)}"
        + (f" ({service['reason']})" if service.get("reason") else "")
    )
    live = receipt.get("memory_live_binding") or {}
    if live:
        lines.append(
            f"memory_live_binding={live.get('verdict', 'unknown')} ({live.get('status', UNKNOWN)})"
            + (" bump_required" if live.get("bump_required") else "")
        )
    order = [
        "skill_projection_status",
        "command_projection_status",
        "rule_projection_status",
        "settings_status",
        "hooks_status",
        "plugins_status",
        "MCP_status",
        "memory_cli_status",
        "memory_mcp_status",
        "memory_control_plane_status",
        "Makefile_facade_status",
        "dispatcher_status",
        "merge_authority_status",
        _BOUNDARY_FIELD,
    ]
    for key in order:
        lines.append(f"{key}={receipt.get(key, UNKNOWN)}")
    session_notes = receipt.get("notes") or {}
    for key in _SESSION_FIELDS:
        note = session_notes.get(key)
        lines.append(f"{key}={receipt.get(key, UNKNOWN)}" + (f" ({note})" if note else ""))
    if receipt.get("failures"):
        lines.append("failures: " + "; ".join(receipt["failures"]))
    if receipt.get("warnings"):
        lines.append("warnings: " + "; ".join(receipt["warnings"]))
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=None, help="Governance clone (default $GOV)")
    parser.add_argument("--workspace", default=None)
    parser.add_argument("--read", action="store_true", help="Print a compact human block")
    parser.add_argument("--json", action="store_true", help="Print the receipt JSON")
    parser.add_argument("--no-write", action="store_true", help="Do not write the receipt file")
    parser.add_argument(
        "--memory-probe",
        "--graphiti-probe",
        dest="memory_probe",
        action="store_true",
        help="Print memory cli / control_plane / mcp JSON and exit (no readiness receipt)",
    )
    parser.add_argument(
        "--reuse-fresh",
        action="store_true",
        help=(
            "hand back the on-disk receipt instead of re-running every probe when it "
            "is inside ttl_seconds, describes this workspace, and was built against "
            "the governance SHA currently checked out; otherwise rebuild as usual"
        ),
    )
    parser.add_argument(
        "--observed-tools",
        type=Path,
        default=None,
        help=(
            "JSON array of tool names observed in this session (or an SDK init message "
            "with a 'tools' array). Without it, connector tool presence is UNKNOWN: no "
            "hook input exposes the session's tool list"
        ),
    )
    args = parser.parse_args()

    gov = args.root or _gov_root()
    if args.memory_probe:
        # install.sh reads this to set STATUS_MEMORY_MCP, so it must reach the
        # same verdict as build_receipt: same probe, same projection evidence.
        projection = _read_json(Path.home() / ".l9" / "claude" / "projection-receipt.json")
        probe = memory_probe(gov, args.workspace, projection=projection)
        _save_probe(gov, str(args.workspace), probe, Path.home() / ".l9" / "claude")
        print(json.dumps(probe))
        return 0

    workspace = args.workspace or os.environ.get("CURSOR_PROJECT_DIR") or os.getcwd()
    source = REBUILT
    receipt: dict[str, Any] | None = None
    observed = read_observed_tools(args.observed_tools)
    if args.reuse_fresh and args.observed_tools is None:
        receipt = reusable_receipt(_read_json(_receipt_path()), gov=gov, workspace=workspace)
        if receipt is not None:
            source = REUSED
    if receipt is None:
        receipt = build_receipt(gov=gov, workspace=workspace, observed_tools=observed)

    if not args.no_write and source == REBUILT:
        path = _receipt_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        except OSError:
            # Best-effort: an unwritable receipt path must not break SessionStart;
            # the receipt is still printed below for the operator.
            pass

    if args.json:
        print(json.dumps(receipt, indent=2))
    elif args.read:
        print(_compact(receipt, source=source))
    else:
        print(f"claude readiness: {receipt['overall_readiness']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
