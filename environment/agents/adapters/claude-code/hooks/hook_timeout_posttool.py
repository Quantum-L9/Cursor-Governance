#!/usr/bin/env python3
"""PostToolUse observer: name the PreToolUse hook that did not answer in time.

Claude Code kills a PreToolUse hook that outlives its ``timeout``, runs the tool
anyway, and says only "A hook didn't answer in time, so it didn't check this
action". The launcher ``l9_hook_exec.sh`` records a start and an end per hook run
in ``~/.l9/claude/hook-timings.jsonl``. After each tool call this observer reads
the ledger's tail, finds this call's PreToolUse runs that were killed, never
ended, or ran past their registered limit, and names them in one
``additionalContext`` line, with the ``tool_use_id`` so the line can be matched
to the host's notice.

It also carries one delivery: the default binding's governing law, once a session and once a
native subagent, with the first tool result after the binding verified
(``ops/autonomy/binding_law.py``). It is done here because this observer already runs after
every tool call, and a session's verification ends after its first prompt.

Otherwise a normal run prints nothing. It is an observer: it never blocks, never decides,
and exits 0 on any error of its own. Analysis lives in ``ops/scripts/hook_timings.py``.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

for _scripts in (
    Path(__file__).resolve().parents[5] / "ops" / "scripts",
    Path.home() / ".cursor-governance" / "ops" / "scripts",
):
    if (_scripts / "hook_timings.py").is_file() and str(_scripts) not in sys.path:
        sys.path.insert(0, str(_scripts))
        break

for _autonomy in (
    Path(__file__).resolve().parents[5] / "ops" / "autonomy",
    Path.home() / ".cursor-governance" / "ops" / "autonomy",
):
    if (_autonomy / "binding_law.py").is_file() and str(_autonomy) not in sys.path:
        sys.path.insert(0, str(_autonomy))
        break

#: Without a tool_use_id to match on, a PreToolUse run belongs to this call
#: when it is the same session and tool and started this recently.
WINDOW_S = 120.0
#: Bytes of ledger tail read; a tool call's PreToolUse records are minutes old at most.
TAIL_BYTES = 262144
#: Runs already named, so the no-tool_use_id fallback never names one twice.
REPORTED_KEEP = 200


def _reported_path(ledger: Path) -> Path:
    return Path(f"{ledger}.reported")


def _load_reported(path: Path) -> list[str]:
    try:
        return [line for line in path.read_text(encoding="utf-8").splitlines() if line]
    except OSError:
        return []


def _save_reported(path: Path, runs: list[str]) -> None:
    try:
        path.write_text("\n".join(runs[-REPORTED_KEEP:]) + "\n", encoding="utf-8")
    except OSError:
        pass


def matching_runs(
    runs: list[Any], *, session: str, tool: str, tool_use_id: str, now_ms: int
) -> list[Any]:
    """This tool call's PreToolUse runs."""
    selected = []
    for run in runs:
        if run.field("event") != "PreToolUse" or run.field("session") != session:
            continue
        run_tuid = run.field("tool_use_id")
        if tool_use_id and run_tuid:
            if run_tuid == tool_use_id:
                selected.append(run)
            continue
        if run.field("tool") == tool and now_ms - run.start_ms <= WINDOW_S * 1000:
            selected.append(run)
    return selected


def describe(finding: Any, tool_use_id: str) -> str:
    limit = f"{finding.timeout_s:g}s" if finding.timeout_s is not None else "its limit"
    how = {
        "killed": "was killed",
        "no-end": "never finished",
        "over-limit": "ran past its timeout",
    }[finding.reason]
    tuid = tool_use_id or finding.run.field("tool_use_id")
    ident = f" (tool_use_id {tuid})" if tuid else ""
    return (
        f"hook-timing: PreToolUse hook {finding.hook} on {finding.tool}{ident} {how}: "
        f"{finding.elapsed_s:.1f}s against a {limit} limit, so this action was NOT checked "
        f"by that hook. `make hook-timings` lists every such run."
    )


def evaluate(payload: dict[str, Any], *, now_ms: int | None = None) -> str | None:
    import hook_timings as ht

    session = str(payload.get("session_id") or "")
    tool = str(payload.get("tool_name") or "")
    tool_use_id = str(payload.get("tool_use_id") or "")
    if not session or not tool:
        return None
    ledger = ht.ledger_path()
    now = int(time.time() * 1000) if now_ms is None else now_ms
    # Rotation can land between the timed-out run and this observer (in that
    # hook's own end handler or another hook's), moving the run's records to
    # "<ledger>.1"; read a bounded tail of both, older file first.
    records = ht.read_tail(Path(f"{ledger}.1"), TAIL_BYTES) + ht.read_tail(ledger, TAIL_BYTES)
    runs = matching_runs(
        ht.join_runs(records),
        session=session,
        tool=tool,
        tool_use_id=tool_use_id,
        now_ms=now,
    )
    if not runs:
        return None
    table = ht.registered_timeouts(ht.settings_candidates())
    findings = [f for f in (ht.classify(run, table, now) for run in runs) if f is not None]
    if not findings:
        return None
    reported_path = _reported_path(ledger)
    reported = _load_reported(reported_path)
    fresh = [f for f in findings if f.run.run not in reported]
    if not fresh:
        return None
    _save_reported(reported_path, reported + [f.run.run for f in fresh])
    return "\n".join(describe(f, tool_use_id) for f in fresh)


def governing_law(payload: dict[str, Any]) -> str | None:
    import binding_law

    return binding_law.pending(payload)


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    if not isinstance(payload, dict):
        return 0
    messages: list[str] = []
    # Each part on its own: a fault in one never loses the other.
    for part in (evaluate, governing_law):
        try:
            found = part(payload)
        except Exception as exc:  # an observer never blocks a tool call
            if os.environ.get("L9_HOOK_TIMING_DEBUG"):
                print(f"hook_timeout_posttool: {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        if found:
            messages.append(found)
    message = "\n\n".join(messages)
    if message:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PostToolUse",
                        "additionalContext": message,
                    }
                }
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
