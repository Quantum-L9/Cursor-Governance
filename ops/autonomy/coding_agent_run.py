#!/usr/bin/env python3
"""Coding-agent run — the step from an ACTIVE mode to the l9-coding-agent execution lifecycle.

``/coding-agent`` (``coding_agent_mode.py``) binds the execution projection for a session.
The ``l9-coding-agent`` skill is the execution methodology; its intake opens a run on the
host (``skills/l9-coding-agent/integrations/L9_RUNTIME_BINDING.yaml`` ``run_state_files``),
which is what ``coding_agent_binding_gate.py`` enforces. This command opens, reports and
closes that run from the mode's own verified evidence, so the two records are one
lifecycle and the runbook's shell steps are not retyped by hand.

It composes existing owners and holds no convention of its own:

* the mode verdict: ``coding_agent_mode.evaluate`` (session-bound, verdict reuse);
* the bundle and its pin: the mode's binding and ``tools/authority/verify_coding_projection``;
* the binding record: ``skills/l9-coding-agent/scripts/verify_canonical_binding.py`` output,
  written unchanged;
* the live verdict: ``coding_agent_binding_gate.reverify``.

It grants nothing. A mode reporting ACTIVE is not execution-contract compliance, and an open
run is not either: the run binds the canonical invariants, and the skill's stages bind the
target, the execution contract, validation and the receipt.

Commands: begin | status | end. Exit codes: 0 run OPEN with a BOUND or CURRENT binding (begin),
reported (status), CLOSED on a CURRENT binding (end); 3 BLOCKED; 1 REJECTED; 4 STALE. ``end``
always closes the run, and exits with the pack verifier's code for the binding it re-checked,
so a run that ended on a binding that no longer holds is never reported as success.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import coding_agent_binding_gate as gate  # noqa: E402
import coding_agent_mode as mode  # noqa: E402
import projection_mode  # noqa: E402

REPO = projection_mode.REPO
SCHEMA = "l9.coding-agent-run-status/v1"
SKILL = "skills/l9-coding-agent"
AUTHORITY_DIR = "authority"
EXIT = {"OPEN": 0, "CLOSED": 0, "NOT_OPEN": 0, "BLOCKED": 3, "REJECTED": 1}
# The pack verifier's exit codes (verify_canonical_binding.EXIT); anything else is Unknown.
END_EXIT = {"BOUND": 0, "CURRENT": 0, "REJECTED": 1, "BLOCKED": 3, "STALE": 4}
NOT_COMPLIANCE = (
    "Mode ACTIVE and an open run bind what the session reads and the canonical invariants. "
    "Neither is execution-contract compliance: the l9-coding-agent stages bind the target, "
    "the execution contract, validation and the receipt."
)


def _projection_tools() -> Any:
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from tools.authority import verify_coding_projection  # noqa: PLC0415

    return verify_coding_projection


def run_dir(workspace: Path) -> Path:
    return workspace / gate.RUN_DIR


def mode_report(
    workspace: Path, session_id: str | None, authority_root: Path | None
) -> dict[str, Any]:
    """The session's mode verdict, answered from a reused verifier verdict when inputs match."""
    return mode.evaluate(
        workspace,
        authority_root=authority_root,
        session_id=session_id,
        verdict_store=projection_mode._verdict_store(),
    )


def bound_bundle(workspace: Path) -> Path:
    """The bundle the mode's binding names: the workspace's own copy, else the governance one."""
    contract = mode.load_contract()
    binding = yaml.safe_load(
        (REPO / contract["selection"]["projections"][0]["binding"]).read_text(encoding="utf-8")
    )
    rel = Path(binding["bundle"]["path"])
    local = workspace / rel
    return local if (local / "bundle.lock.json").is_file() else REPO / rel


def live_binding(workspace: Path) -> dict[str, Any]:
    """Run state as the gate sees it: NOT_OPEN, or the verifier's live verdict on the record."""
    directory = run_dir(workspace)
    run_path = directory / gate.RUN_FILE
    if not run_path.is_file():
        return {"run": "NOT_OPEN"}
    try:
        run = json.loads(run_path.read_text(encoding="utf-8"))
        record_path = directory / str(run.get("binding_record") or gate.RECORD_FILE)
        record = json.loads(record_path.read_text(encoding="utf-8"))
        verdict = gate.reverify(
            record_path=record_path,
            bundle=Path(record["bundle"]["path"]),
            authority_root=Path(run["authority_root"]),
            revision=record["authority_root"]["revision"],
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {"run": "OPEN", "binding": "BLOCKED", "reason": f"RUN_STATE_UNRESOLVED: {exc!r}"}
    return {
        "run": "OPEN",
        "started_at": run.get("started_at"),
        "binding": verdict.get("status"),
        "reason": verdict.get("reason"),
        "authority_revision": record["authority_root"]["revision"],
    }


def _report(workspace: Path, status: str, **fields: Any) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "workspace": str(workspace),
        "status": status,
        "execution_methodology": SKILL,
        "note": NOT_COMPLIANCE,
        **fields,
    }


def bind(authority_root: Path, bundle: Path, revision: str) -> str:
    """The pack verifier's printed binding record for *bundle* at the pinned authority."""
    proc = subprocess.run(
        [
            sys.executable,
            str(gate.VERIFIER),
            "--authority-root",
            str(authority_root),
            "--bundle",
            str(bundle),
            "--expect-revision",
            revision,
        ],
        capture_output=True,
        text=True,
        timeout=gate.VERIFIER_TIMEOUT_S,
        check=False,
    )
    return proc.stdout


def begin(workspace: Path, session_id: str | None, authority_root: Path | None) -> dict[str, Any]:
    report = mode_report(workspace, session_id, authority_root)
    if report.get("mode") != "ACTIVE":
        return _report(
            workspace,
            "BLOCKED",
            reason="MODE_NOT_ACTIVE",
            mode=report.get("mode"),
            mode_reason=report.get("reason"),
            blockers=report.get("blockers", []),
            fix="run coding_agent_mode.py on for this workspace in this session, then begin again",
        )
    directory = run_dir(workspace)
    if (directory / gate.RUN_FILE).is_file():
        return _report(
            workspace, "OPEN", mode="ACTIVE", already_open=True, **live_binding(workspace)
        )
    tools = _projection_tools()
    root = projection_mode.resolve_authority(authority_root, workspace)
    if root is None:
        return _report(workspace, "BLOCKED", mode="ACTIVE", reason="AUTHORITY_ROOT_UNRESOLVED")
    bundle = bound_bundle(workspace)
    pinned = directory / AUTHORITY_DIR
    try:
        revision = tools.read_lock(bundle)["authority"]["revision"]
        if tools.resolve(pinned, "HEAD") != revision:
            if pinned.exists():
                return _report(
                    workspace,
                    "BLOCKED",
                    mode="ACTIVE",
                    reason="PINNED_AUTHORITY_NOT_AT_BUNDLE_REVISION",
                    authority_root=str(pinned),
                    fix=f"remove {pinned} from the shell after inspecting it, then begin again",
                )
            directory.mkdir(parents=True, exist_ok=True)
            tools.checkout_pin(root, revision, pinned)
    except (tools.Rejected, tools.Unobserved) as exc:
        return _report(
            workspace, "BLOCKED", mode="ACTIVE", reason=f"BUNDLE_OR_PIN_UNRESOLVED: {exc}"
        )
    run = {
        "schema": gate.RUN_SCHEMA,
        "started_at": _dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "binding_record": gate.RECORD_FILE,
        "authority_root": str(pinned),
    }
    (directory / gate.RUN_FILE).write_text(json.dumps(run, sort_keys=True) + "\n", encoding="utf-8")
    stdout = bind(pinned, bundle, revision)
    # The record is the verifier's output, byte for byte; nothing here authors or edits it.
    (directory / gate.RECORD_FILE).write_text(stdout, encoding="utf-8")
    try:
        binding = json.loads(stdout).get("status")
    except (ValueError, AttributeError):
        binding = None
    if binding not in gate.BOUND_STATUSES:
        return _report(
            workspace,
            "BLOCKED",
            mode="ACTIVE",
            run="OPEN",
            binding=binding,
            reason="BINDING_NOT_BOUND",
            fix="the open run now denies file mutations; resolve the verifier reason in "
            f"{directory / gate.RECORD_FILE} and begin again, or run end",
        )
    return _report(
        workspace,
        "OPEN",
        mode="ACTIVE",
        run="OPEN",
        binding=binding,
        authority_revision=revision,
        authority_root=str(pinned),
        bundle=str(bundle),
        next=f"{SKILL}/runtime/BOOTSTRAP.yaml stages.intake, then bind the execution contract",
    )


def status(workspace: Path, session_id: str | None, authority_root: Path | None) -> dict[str, Any]:
    live = live_binding(workspace)
    report = mode_report(workspace, session_id, authority_root)
    return _report(
        workspace, live["run"], mode=report.get("mode"), mode_reason=report.get("reason"), **live
    )


def end(workspace: Path) -> dict[str, Any]:
    """Convergence re-check, then close the run; the binding record stays as evidence."""
    live = live_binding(workspace)
    if live["run"] == "NOT_OPEN":
        return _report(workspace, "NOT_OPEN")
    (run_dir(workspace) / gate.RUN_FILE).unlink()
    live.pop("run")
    return _report(workspace, "CLOSED", final_binding=live.pop("binding", None), **live)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["begin", "status", "end"])
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--authority-root", type=Path, default=None)
    parser.add_argument("--session-id", default=None)
    args = parser.parse_args(argv)
    workspace = args.workspace.resolve()
    if args.command == "begin":
        report = begin(workspace, args.session_id, args.authority_root)
    elif args.command == "status":
        report = status(workspace, args.session_id, args.authority_root)
    else:
        report = end(workspace)
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["status"] == "CLOSED":
        return END_EXIT.get(report["final_binding"], EXIT["BLOCKED"])
    return EXIT[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
