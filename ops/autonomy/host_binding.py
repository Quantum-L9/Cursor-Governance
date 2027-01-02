#!/usr/bin/env python3
"""Host default projection binding — what every session of a host reads without opting in.

Contract: governance/host-bindings/<host>.yaml (`l9.cursor-governance.host-binding/v1`), one
per host (`cursor`, `claude-code`, `manus`, `chatgpt`). Every host's SessionStart path calls this
module, so every bootstrapped session is bound automatically: no skill, command or opt-in is
involved, and a contract that does not declare `session_start.autobind: true` with
`depends_on_skill: false` is rejected. Cursor and Claude Code fire a host hook; Manus has no
hook, so its adapter bootstrap is the SessionStart path; ChatGPT has neither hook nor shell, so
the governance MCP's ``governance_session_start`` is. `autobind` means "no skill gates it",
not "the host fires a hook" — a Manus session whose bootstrap did not run is unbound.

The default binding is the admitted operating plane
(`l9.projection/cursor-governance-operating-plane@3`), verified by its own consumer adapter in
admitted mode. It is BOUND only when that adapter reports CURRENT; the session then reads its
source classes through the adapter, which releases a class only after re-verifying it. Any
other adapter status leaves the session NOT_BOUND with the exact reason, and nothing from the
operating plane may be cited.

On top of the base a contract may list domain projections (the Cursor contract mirrors
Quantum-L9/.github `l9.domain-consumer-binding/cursor@1`; the Claude Code and Manus contracts
bind the coding-agent execution projection through its own binding,
`governance/authority-bindings/coding-agent-execution.yaml`), each verified by the verifier its
binding declares — the same `projection_mode` reader the manual modes use, whichever binding
shape it is. `always` domains are loaded in every session; a conditional domain
(`hosted_skill_requirement`, `explicit_task_requirement`) is loaded only when that activation
is named, and is otherwise neither verified nor loaded.

Status, each only with the proof named:

* ``BOUND``      the base is CURRENT and every activated domain is ADMITTED_AND_CURRENT. One that
                 a newer Foundation release left behind counts when its verifier admits it at the
                 release before; it is then named in ``rebind_pending`` and in one NOTE line.
* ``DEGRADED``   the base is CURRENT and at least one activated domain is not; the base and
                 the domains that verified stay bound, the others are not.
* ``NOT_BOUND``  the base is not CURRENT (or the adapter could not be run); nothing is bound.
* ``REJECTED``   the contract or an activation is malformed; nothing is bound.

Failure is fail-open: a binding that failed or degraded never stops the session. The
SessionStart renderings say exactly what is and is not bound, never claim a projection that
did not verify, and exit 0 even if this module itself raises. It changes what a session
reads, never what it may do, and a projection bound here is not a mode: it never stands in
for the per-session state a mode writes. Other projections are bound only by the manual
modes the contract lists (`session_start.manual_bindings`).

Usage:
  host_binding.py [--host cursor|claude-code|manus|chatgpt] [--activate ACTIVATION ...]
                  [--workspace DIR] [--authority-root DIR] [--domains-only]
                  [--format json|markdown|line]
                  [--result-file PATH]

json exits 0 BOUND, 3 DEGRADED or NOT_BOUND, 1 REJECTED; markdown and line are SessionStart
renderings and always exit 0. ``--result-file`` additionally records the run (RUNNING while it
verifies, then the verdict) for a caller that does not wait for it; it changes no verdict.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import binding_law  # noqa: E402
import projection_mode  # noqa: E402
from projection_mode import (  # noqa: E402
    ADMITTED,  # noqa: F401 - read as host_binding.ADMITTED by this module's callers
    CODING_BINDING_SCHEMA,
    LOADABLE,
    REPO,
    ContractError,
    authority_main_checkout,
    binding_profile,
    binding_views,
    coding_verdict,
    loadable_verdict,
    resolve_authority,
    resolve_verifier,
)

try:
    import yaml
except ImportError:  # pragma: no cover - interpreter without PyYAML
    print(json.dumps({"status": "NOT_BOUND", "reason": "INTERPRETER_UNRESOLVED"}))
    sys.exit(3)

SCHEMA = "l9.cursor-governance.host-binding/v1"
HOSTS = ("cursor", "claude-code", "manus", "chatgpt")
ACTIVATIONS = ("always", "hosted_skill_requirement", "explicit_task_requirement")
EXIT = {"BOUND": 0, "DEGRADED": 3, "NOT_BOUND": 3, "REJECTED": 1}
BASE_CURRENT = "CURRENT"

Verify = Callable[[Path, Path | None], dict[str, Any]]
VerifyBase = Callable[[dict[str, Any], Path | None, Path | None], dict[str, Any]]


def contract_path(host: str) -> Path:
    return REPO / "governance" / "host-bindings" / f"{host}.yaml"


def _check_deliver(deliver: Any) -> None:
    """``base.deliver`` is optional: exact records to put in context, and where."""
    if deliver is None:
        return
    records = deliver.get("records") if isinstance(deliver, dict) else None
    if (
        not isinstance(records, list)
        or not records
        or not all(isinstance(r, str) and r for r in records)
        or len(set(records)) != len(records)
        or deliver.get("source_class") != "invariants"
        or deliver.get("at") not in (binding_law.AT_SESSION_START, binding_law.AT_WORK_BOUNDARY)
    ):
        raise ContractError("BASE_DELIVER_MALFORMED")


def load_contract(path: Path) -> dict[str, Any]:
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ContractError(f"HOST_BINDING_UNREADABLE: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        raise ContractError("HOST_BINDING_SCHEMA_MISMATCH")
    start = doc.get("session_start")
    if (
        not isinstance(start, dict)
        or start.get("autobind") is not True
        or start.get("depends_on_skill") is not False
    ):
        # The default binding is made by SessionStart itself; a skill never gates it.
        raise ContractError("SESSION_START_AUTOBIND_REQUIRED")
    base = doc.get("base")
    if not isinstance(base, dict) or base.get("required") is not True:
        raise ContractError("BASE_MUST_BE_REQUIRED")
    if not isinstance(base.get("ref"), str) or not base["ref"]:
        raise ContractError("BASE_REF_UNRESOLVED")
    for key in ("binding", "adapter"):
        if not isinstance(base.get(key), str) or not (REPO / base[key]).is_file():
            raise ContractError(f"BASE_{key.upper()}_UNRESOLVED")
    _check_deliver(base.get("deliver"))
    domains = doc.get("domains")
    if not isinstance(domains, list):
        # An empty list is valid: the host binds the operating plane alone.
        raise ContractError("DOMAINS_MALFORMED")
    seen: set[str] = set()
    for entry in domains:
        if not isinstance(entry, dict) or not all(
            isinstance(entry.get(k), str) and entry[k] for k in ("ref", "binding", "activation")
        ):
            raise ContractError("DOMAIN_ENTRY_MALFORMED")
        if entry["activation"] not in ACTIVATIONS:
            raise ContractError(f"ACTIVATION_UNKNOWN: {entry['ref']} {entry['activation']}")
        if entry["ref"] in seen or entry["ref"] == base["ref"]:
            raise ContractError(f"DOMAIN_DUPLICATE: {entry['ref']}")
        seen.add(entry["ref"])
        binding = REPO / entry["binding"]
        if not binding.is_file():
            raise ContractError(f"BINDING_ABSENT: {entry['binding']}")
        ref, _verifier = binding_profile(yaml.safe_load(binding.read_text(encoding="utf-8")) or {})
        if ref != entry["ref"]:
            raise ContractError(f"BINDING_REF_MISMATCH: {entry['binding']}")
    manual = start.get("manual_bindings")
    if not isinstance(manual, list) or not all(isinstance(m, str) and m for m in manual):
        raise ContractError("MANUAL_BINDINGS_MALFORMED")
    return doc


def run_verifier(binding: Path, authority_root: Path | None) -> dict[str, Any]:
    """The binding's own verifier, judged against *this* binding.

    A coding-projection binding's status reader defaults to the coding-agent execution
    binding, so it is always told which binding to judge (``--binding``): a successor
    binding is never reported with another binding's verdict while its own views load.
    The verdict names the binding the reader judged. Every other binding shape goes to the
    shared ``projection_mode`` reader, which already passes its binding.
    """
    doc = yaml.safe_load(binding.read_text(encoding="utf-8")) or {}
    if doc.get("schema") != CODING_BINDING_SCHEMA:
        return projection_mode.run_verifier(binding, authority_root)
    _ref, reader = binding_profile(doc)
    with authority_main_checkout(authority_root) as pinned:
        cmd = [
            sys.executable,
            str(resolve_verifier(binding, str(reader))),
            "--format",
            "json",
            "--binding",
            str(binding),
        ]
        if pinned is not None:
            cmd += ["--authority-root", str(pinned)]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    try:
        report = json.loads(proc.stdout)
    except json.JSONDecodeError:
        report = None
    if not isinstance(report, dict) or not isinstance(report.get("status"), str):
        return {
            "status": "BLOCKED",
            "reason": "VERIFIER_OUTPUT_UNREADABLE",
            "exit": proc.returncode,
            "binding": str(binding),
        }
    if report.get("binding") != str(binding):
        # A reader that did not judge this binding gives no verdict about it.
        return {
            "status": "BLOCKED",
            "reason": f"BINDING_NOT_JUDGED: reader judged {report.get('binding')}",
            "binding": str(binding),
        }
    return {**coding_verdict(report), "binding": report["binding"]}


def run_base(
    base: dict[str, Any], workspace: Path | None, authority: Path | None
) -> dict[str, Any]:
    """The base's own consumer adapter, admitted mode. No second verification lives here."""
    cmd = [sys.executable, str(REPO / base["adapter"]), "--mode", "admitted", "--format", "json"]
    cmd.append("--allow-prior-release")
    if base.get("deliver"):
        # The same run that verifies the base releases the class, so the text and the
        # verdict are of one verification.
        cmd += ["--source-class", base["deliver"]["source_class"]]
    if workspace is not None:
        cmd += ["--workspace", str(workspace)]
    if authority is not None:
        cmd += ["--authority-root", str(authority)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except OSError as exc:
        return {"status": "UNVERIFIED", "reason": f"ADAPTER_NOT_RUNNABLE: {exc}"}
    try:
        report = json.loads(proc.stdout)
    except json.JSONDecodeError:
        report = None
    if not isinstance(report, dict) or not isinstance(report.get("status"), str):
        return {
            "status": "UNVERIFIED",
            "reason": "ADAPTER_OUTPUT_UNREADABLE",
            "exit": proc.returncode,
        }
    return report


def delivered_law(base: dict[str, Any], result: dict[str, Any]) -> dict[str, Any] | None:
    """The records ``base.deliver`` names, as the adapter released them in this run.

    A named record the admitted projection does not hold is listed as ``absent``. It is
    picked up on the first verification after it is admitted and the bundle is rebound.
    """
    deliver = base.get("deliver")
    if not deliver:
        return None
    projection = result.get("projection")
    released = projection.get(deliver["source_class"]) if isinstance(projection, dict) else None
    held = {
        item["id"]: item["statement"]
        for item in (released if isinstance(released, list) else [])
        if isinstance(item, dict)
        and isinstance(item.get("id"), str)
        and isinstance(item.get("statement"), str)
    }
    return {
        "profile_ref": base["ref"],
        "at": deliver["at"],
        "records": [{"id": r, "statement": held[r]} for r in deliver["records"] if r in held],
        "absent": [r for r in deliver["records"] if r not in held],
    }


def default_binding(
    base: dict[str, Any],
    result: dict[str, Any],
    workspace: Path | None,
    authority: Path | None,
) -> dict[str, Any]:
    """The session's default binding: the base, BOUND only on its adapter's CURRENT."""
    if result.get("status") != BASE_CURRENT:
        return {
            "ref": base["ref"],
            "status": "NOT_BOUND",
            "reason": f"{result.get('status')}: {result.get('reason')}",
        }
    read = [sys.executable, str(REPO / base["adapter"]), "--mode", "admitted"]
    pending = result.get("rebind_pending")
    if pending:
        read.append("--allow-prior-release")
    if workspace is not None:
        read += ["--workspace", str(workspace)]
    if authority is not None:
        # The checkout the binding was verified against, so a read cannot resolve another.
        read += ["--authority-root", str(authority)]
    law = delivered_law(base, result)
    if law and pending:
        law["rebind_pending"] = pending
    return {
        "ref": base["ref"],
        "status": "BOUND",
        "automatic": True,
        "authority_main": result.get("authority_main"),
        "source_classes": result.get("source_classes") or [],
        # Releases one class (or one invariant/contract record) after re-verifying it.
        "read": [*read, "--source-class", "<class>"],
        **({"rebind_pending": pending} if pending else {}),
        **({"law": law} if law else {}),
    }


def evaluate(
    host: str = "cursor",
    *,
    activations: frozenset[str] = frozenset(),
    workspace: Path | None = None,
    authority_root: Path | None = None,
    domains_only: bool = False,
    path: Path | None = None,
    verify: Verify = run_verifier,
    verify_base: VerifyBase = run_base,
) -> dict[str, Any]:
    report: dict[str, Any] = {"schema": "l9.host-binding-status/v2", "host": host}
    unknown = sorted(activations - set(ACTIVATIONS) - {"always"})
    if unknown:
        return {**report, "status": "REJECTED", "reason": f"ACTIVATION_UNKNOWN: {unknown}"}
    try:
        contract = load_contract(path or contract_path(host))
    except ContractError as exc:
        return {**report, "status": "REJECTED", "reason": str(exc)}
    authority = resolve_authority(authority_root, workspace)
    active = {"always", *activations}
    blockers: list[dict[str, Any]] = []
    base = contract["base"]
    if domains_only:
        report["base"] = {"ref": base["ref"], "status": "NOT_EVALUATED", "reason": "DOMAINS_ONLY"}
        report["default"] = {"ref": base["ref"], "status": "NOT_EVALUATED"}
        base_bound = True
    else:
        result = verify_base(base, workspace, authority)
        report["base"] = {
            "ref": base["ref"],
            "status": result.get("status"),
            "reason": result.get("reason"),
        }
        report["default"] = default_binding(base, result, workspace, authority)
        base_bound = report["default"]["status"] == "BOUND"
        if not base_bound:
            blockers.append(report["base"])
    domains: list[dict[str, Any]] = []
    verified: list[dict[str, Any]] = []
    for entry in contract["domains"]:
        record: dict[str, Any] = {"ref": entry["ref"], "activation": entry["activation"]}
        if entry["activation"] not in active:
            domains.append({**record, "status": "NOT_ACTIVATED"})
            continue
        result = loadable_verdict(REPO / entry["binding"], authority, verify)
        record.update(status=result.get("status"), reason=result.get("reason"))
        if result.get("rebind_pending"):
            record["rebind_pending"] = result["rebind_pending"]
        if "binding" in result:
            record["judged_binding"] = result["binding"]
        if result.get("status") in LOADABLE:
            doc = yaml.safe_load((REPO / entry["binding"]).read_text("utf-8"))
            views = [str(path) for path in binding_views(doc)]
            item: dict[str, Any] = {"ref": entry["ref"], "views": views}
            if "input" in doc:
                # A domain binding has exactly one composed view.
                item["composed_view"] = views[0]
            verified.append(item)
            record.update({k: v for k, v in item.items() if k != "ref"})
        else:
            blockers.append(record)
        domains.append(record)
    if not base_bound:
        # The base is required: without it nothing is bound, whatever else verified.
        status, load = "NOT_BOUND", []
    else:
        status, load = ("BOUND" if not blockers else "DEGRADED"), verified
    for record in domains:
        if record["status"] != "NOT_ACTIVATED":
            record["bound"] = any(item["ref"] == record["ref"] for item in load)
    return {
        **report,
        "status": status,
        "fail_open": True,
        "canonical_binding_ref": contract.get("canonical_binding_ref"),
        "manual_bindings": contract["session_start"]["manual_bindings"],
        "activations": sorted(active),
        "authority_root": str(authority) if authority else None,
        "domains": domains,
        "blockers": blockers,
        "load": load,
    }


# Shown only when no contract could be read (REJECTED, or this module failed).
MANUAL = "/coding-agent, /lcto, /architect, /planner"
CONTINUES = "fail-open: the session continues"


def _quote(arg: str) -> str:
    return f'"{arg}"' if " " in arg else arg


def _headline(report: dict[str, Any]) -> str:
    status = report["status"]
    if status == "REJECTED":
        return (
            f"NOT BOUND — host binding contract rejected: {report['reason']} ({CONTINUES}; "
            "cite no operating-plane semantics)"
        )
    if status == "NOT_BOUND" and str(report.get("reason", "")).startswith("HOST_BINDING_ERROR"):
        return (
            f"NOT BOUND — the host binding failed: {report['reason']} ({CONTINUES}; "
            "cite no operating-plane semantics)"
        )
    if status == "NOT_BOUND":
        return (
            "NOT BOUND — the operating plane did not verify, so nothing is bound "
            f"({CONTINUES}; cite no operating-plane semantics)"
        )
    if status == "DEGRADED":
        failed = sum(1 for item in report["domains"] if item.get("bound") is False)
        return (
            "DEGRADED — partly bound: only the projections marked BOUND below are bound; "
            f"{failed} default domain(s) failed verification and are not ({CONTINUES})"
        )
    return "BOUND — every default projection verified and is bound for this session"


def _manual(report: dict[str, Any]) -> str:
    return ", ".join(report.get("manual_bindings") or []) or MANUAL


def _warn(item: dict[str, Any]) -> str:
    """The one named line a default domain that did not verify gets, while the base is bound."""
    return (
        f"WARN: {item['ref']} [{item['activation']}] NOT BOUND ({item['status']}: "
        f"{item.get('reason')}) — the session continues with what is marked BOUND "
        "(fail-open; cite nothing from it)"
    )


def _behind(ref: Any, pending: dict[str, Any]) -> str:
    """The one line a bound projection gets while its bundle waits to be rebuilt."""
    return (
        f"NOTE: {ref} is read at {pending['admitted_release']}, behind "
        f"{', '.join(pending['newer_releases'])} until its bundle is rebuilt "
        f"(`{pending['repair']}`)"
    )


def _law_items(law: dict[str, Any] | None) -> list[str]:
    """The governing records: their text here, or where the session will receive it."""
    if not law:
        return []
    items: list[str] = []
    if law["records"] and law["at"] == binding_law.AT_SESSION_START:
        items.append("  governing law for discretionary work (verified text; grants nothing):")
        items += [f"    {line}" for line in binding_law.record_lines(law)]
    elif law["records"]:
        ids = ", ".join(record["id"] for record in law["records"])
        items.append(f"  governing law {ids}: its text arrives with your first tool result")
    if law["absent"]:
        items.append(
            f"  not in the admitted projection, so not law here: {', '.join(law['absent'])}"
        )
    return items


def _items(report: dict[str, Any]) -> list[str]:
    """The binding as plain items; markdown prefixes them, line indents them."""
    items = [_headline(report)]
    if report["status"] == "REJECTED":
        return [*items, f"manual bindings: {_manual(report)}"]
    default = report.get("default") or {}
    ref = default.get("ref")
    if default.get("status") == "BOUND":
        main = str(default.get("authority_main") or "")[:12]
        items += [
            f"operating plane {ref}: BOUND at authority main {main}",
            "  source classes: " + ", ".join(default["source_classes"]),
            "  read a class before deciding a question it governs, and cite the profile and "
            "authority main: `" + " ".join(_quote(a) for a in default["read"]) + "`",
        ]
        if default.get("rebind_pending"):
            items.append("  " + _behind(ref, default["rebind_pending"]))
        items += _law_items(default.get("law"))
    elif default.get("status") == "NOT_BOUND":
        items.append(f"operating plane {ref}: NOT BOUND ({default['reason']})")
    else:
        items.append(f"operating plane {ref}: not evaluated here (domains only)")
    if report["domains"]:
        canonical = report.get("canonical_binding_ref")
        items.append(f"domains ({canonical}):" if canonical else "domains:")
        for item in report["domains"]:
            label = f"  {item['ref']} [{item['activation']}]"
            if item["status"] == "NOT_ACTIVATED":
                items.append(f"{label}: not activated, not bound (loads on {item['activation']})")
            elif item.get("bound"):
                items.append(f"{label}: BOUND — read {', '.join(item['views'])}")
                if item.get("rebind_pending"):
                    items.append("    " + _behind(item["ref"], item["rebind_pending"]))
            elif default.get("status") == "BOUND":
                items.append(_warn(item))
            else:
                why = item["status"] if item["status"] not in LOADABLE else "base not bound"
                items.append(f"{label}: NOT BOUND ({why}: {item.get('reason')})")
    items.append(f"manual bindings: {_manual(report)}")
    return items


def markdown(report: dict[str, Any]) -> str:
    """Cursor SessionStart rendering."""
    lines = [f"### default projection binding ({report['host']})"]
    for item in _items(report):
        nested = item.startswith("  ")
        lines.append(f"  - {item.strip()}" if nested else f"- {item}")
    return "\n".join(lines)


def line(report: dict[str, Any]) -> str:
    """Claude Code SessionStart rendering: one heading line, then indented items."""
    items = _items(report)
    head, rest = items[0], items[1:]
    out = [f"default projection binding ({report['host']}): {head}"]
    out += [f"  {item}" for item in rest]
    return "\n".join(out)


def failed_report(host: str, exc: BaseException) -> dict[str, Any]:
    """What a SessionStart rendering shows when this module itself fails: never a claim."""
    return {
        "schema": "l9.host-binding-status/v2",
        "host": host,
        "status": "NOT_BOUND",
        "fail_open": True,
        "reason": f"HOST_BINDING_ERROR: {type(exc).__name__}: {exc}",
        "default": {
            "ref": "l9.projection/cursor-governance-operating-plane@3",
            "status": "NOT_BOUND",
            "reason": f"HOST_BINDING_ERROR: {type(exc).__name__}",
        },
        "domains": [],
        "blockers": [],
        "load": [],
    }


RESULT_SCHEMA = "l9.host-binding-result/v1"


def _governance_revision() -> str | None:
    try:
        done = subprocess.run(
            ["git", "-C", str(REPO), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() or None if done.returncode == 0 else None


def write_result(path: Path, host: str, workspace: Path, report: dict[str, Any] | None) -> None:
    """Record this run at ``path``: RUNNING (no report yet) or the report's own verdict.

    A record of the run, never a cached verdict: nothing reads it to skip verification. Fail
    open: an unwritable path never changes what the binding prints.
    """
    default = (report or {}).get("default") or {}
    record = {
        "schema": RESULT_SCHEMA,
        "host": host,
        "workspace": str(workspace),
        "status": report["status"] if report else "RUNNING",
        "reason": (report.get("reason") or default.get("reason")) if report else None,
        "pid": os.getpid(),
        "recorded_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "governance_revision": _governance_revision(),
        "authority_main": default.get("authority_main"),
        "law": default.get("law"),
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        scratch = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        scratch.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        scratch.replace(path)
    except OSError as exc:
        print(f"host binding: result file not written ({exc})", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="cursor", choices=HOSTS)
    parser.add_argument(
        "--activate",
        action="append",
        default=[],
        choices=[a for a in ACTIVATIONS if a != "always"],
        help="load the conditional domains with this activation as well",
    )
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--authority-root", type=Path)
    parser.add_argument(
        "--domains-only",
        action="store_true",
        help="verify the domains without the base (diagnostics; SessionStart binds the base)",
    )
    parser.add_argument("--format", choices=("json", "markdown", "line"), default="json")
    parser.add_argument("--result-file", type=Path, help="also record this run's state here")
    parser.add_argument(
        "--session-id", default="", help="the session starting: it is given the law again"
    )
    args = parser.parse_args(argv)
    if args.session_id:
        try:
            binding_law.forget(args.session_id)
        except OSError as exc:
            print(f"host binding: delivery markers not cleared ({exc})", file=sys.stderr)
    if args.result_file:
        write_result(args.result_file, args.host, args.workspace.resolve(), None)
    rendering = args.format in ("markdown", "line")
    try:
        report = evaluate(
            args.host,
            activations=frozenset(args.activate),
            workspace=args.workspace.resolve(),
            authority_root=args.authority_root,
            domains_only=args.domains_only,
        )
    except Exception as exc:  # noqa: BLE001 - fail open: report it, never break SessionStart
        report = failed_report(args.host, exc)
    if args.result_file:
        write_result(args.result_file, args.host, args.workspace.resolve(), report)
    if rendering:
        print(markdown(report) if args.format == "markdown" else line(report))
        return 0
    print(json.dumps(report, indent=2, sort_keys=True))
    return EXIT[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
