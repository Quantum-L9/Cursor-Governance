#!/usr/bin/env python3
"""Name the Claude Code hook that did not answer in time.

When a hook outlives its registered ``timeout`` Claude Code kills it, lets the
action run unchecked, and prints "A hook didn't answer in time" without naming
the hook. The launcher every L9 hook runs through
(``environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh``) appends a
``start`` and an ``end`` record per run to ``~/.l9/claude/hook-timings.jsonl``.
This module joins them with each hook's registered timeout from the live
``.claude/settings.json`` and reports every run that was killed, never ended,
or took longer than its limit, plus per-hook latency statistics.

Usage:
  python3 ops/scripts/hook_timings.py report [--since 1h] [--session ID] [--json]
  python3 ops/scripts/hook_timings.py continuity [--json]

``continuity`` reads what the session and memory hooks left on this machine
(``~/.l9/session-state``, ``~/.l9/memory-retrieval``): sessions State holds, and what task
retrieval found and cost. It counts this machine only; the
fleet's view is ``ops/autonomy/session_succession.py coverage``, read from State. Reuse is a
Memory record an agent writes and is not visible here, so it is reported as unknown.

The PostToolUse observer ``hook_timeout_posttool.py`` imports the same
functions to surface a timed-out PreToolUse gate in the conversation.

Read-only: it never writes the ledger and never changes a hook or a timeout.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

#: Claude Code's documented default when a command hook declares no timeout.
DEFAULT_TIMEOUT_S = 60.0
LEDGER_ENV = "L9_HOOK_TIMING_LOG"
_HOOK_IN_COMMAND = re.compile(r"--class\s+(?:gate|observer)\s+([A-Za-z0-9_.-]+)")
_SINCE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([smhd]?)\s*$")
_UNIT_S = {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}


def ledger_path() -> Path:
    """The ledger the launcher writes (``L9_HOOK_TIMING_LOG`` or the default)."""
    override = os.environ.get(LEDGER_ENV)
    if override:
        return Path(override)
    return Path.home() / ".l9" / "claude" / "hook-timings.jsonl"


def _parse_lines(lines: Iterable[str]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue  # a torn line from a concurrent append
        if isinstance(obj, dict) and obj.get("kind") in ("start", "end") and obj.get("run"):
            records.append(obj)
    return records


def read_records(path: Path, *, include_rotated: bool = True) -> list[dict[str, Any]]:
    """Every parseable record, the rotated ``<ledger>.1`` first."""
    records: list[dict[str, Any]] = []
    candidates = [Path(f"{path}.1"), path] if include_rotated else [path]
    for candidate in candidates:
        try:
            with candidate.open(encoding="utf-8", errors="replace") as handle:
                records.extend(_parse_lines(handle))
        except OSError:
            continue
    return records


def read_tail(path: Path, max_bytes: int = 262144) -> list[dict[str, Any]]:
    """Records in the last ``max_bytes`` of the ledger; the first line may be partial."""
    try:
        with path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(0, size - max_bytes))
            data = handle.read()
    except OSError:
        return []
    lines = data.decode("utf-8", errors="replace").splitlines()
    if size > max_bytes and lines:
        lines = lines[1:]
    return _parse_lines(lines)


def settings_candidates() -> list[Path]:
    """Live settings files, most specific first."""
    paths: list[Path] = []
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    if project:
        paths.append(Path(project) / ".claude" / "settings.json")
    paths.append(Path.cwd() / ".claude" / "settings.json")
    paths.append(Path.home() / ".claude" / "settings.json")
    paths.append(Path(__file__).resolve().parents[2] / ".claude" / "settings.json")
    seen: set[Path] = set()
    unique: list[Path] = []
    for path in paths:
        if path not in seen:
            seen.add(path)
            unique.append(path)
    return unique


def registered_timeouts(settings_paths: Iterable[Path]) -> dict[tuple[str, str], float]:
    """``{(event, hook script): timeout seconds}`` from the first readable settings file
    that registers each pair. A hook with no ``timeout`` gets the host default."""
    table: dict[tuple[str, str], float] = {}
    for path in settings_paths:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        hooks = data.get("hooks") if isinstance(data, dict) else None
        if not isinstance(hooks, dict):
            continue
        for event, groups in hooks.items():
            for group in groups if isinstance(groups, list) else []:
                entries = group.get("hooks") if isinstance(group, dict) else None
                for entry in entries if isinstance(entries, list) else []:
                    if not isinstance(entry, dict):
                        continue
                    match = _HOOK_IN_COMMAND.search(str(entry.get("command", "")))
                    if not match:
                        continue
                    try:
                        timeout = float(entry.get("timeout", DEFAULT_TIMEOUT_S))
                    except (TypeError, ValueError):
                        timeout = DEFAULT_TIMEOUT_S
                    table.setdefault((str(event), match.group(1)), timeout)
    return table


def timeout_for(table: dict[tuple[str, str], float], event: str, hook: str) -> float | None:
    """The registered limit for ``hook`` on ``event``; else the largest it has anywhere."""
    if (event, hook) in table:
        return table[(event, hook)]
    limits = [limit for (_, name), limit in table.items() if name == hook]
    return max(limits) if limits else None


@dataclass
class Run:
    run: str
    start: dict[str, Any] | None = None
    end: dict[str, Any] | None = None

    def field(self, key: str) -> str:
        for record in (self.start, self.end):
            if record and record.get(key):
                return str(record[key])
        return ""

    @property
    def start_ms(self) -> int:
        if self.start and isinstance(self.start.get("ts_ms"), int):
            return int(self.start["ts_ms"])
        if self.end and isinstance(self.end.get("ts_ms"), int):
            elapsed = self.end.get("elapsed_ms")
            return int(self.end["ts_ms"]) - (elapsed if isinstance(elapsed, int) else 0)
        return 0


def join_runs(records: Iterable[dict[str, Any]]) -> list[Run]:
    runs: dict[str, Run] = {}
    for record in records:
        run = runs.setdefault(str(record["run"]), Run(str(record["run"])))
        if record["kind"] == "start":
            run.start = record
        else:
            run.end = record
    return sorted(runs.values(), key=lambda r: r.start_ms)


@dataclass
class Finding:
    run: Run
    reason: str  # killed | no-end | over-limit
    elapsed_s: float
    timeout_s: float | None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def event(self) -> str:
        return self.run.field("event") or "?"

    @property
    def hook(self) -> str:
        return self.run.field("hook") or "?"

    @property
    def tool(self) -> str:
        return self.run.field("tool") or "-"

    def consequence(self) -> str:
        if self.event == "PreToolUse":
            return "action NOT checked"
        return "hook result dropped"

    def line(self) -> str:
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.run.start_ms / 1000))
        limit = f"{self.timeout_s:g}s" if self.timeout_s is not None else "?s"
        detail = {
            "killed": "killed",
            "no-end": "no end record",
            "over-limit": "over limit",
        }[self.reason]
        tuid = self.run.field("tool_use_id")
        suffix = f" [tool_use_id {tuid}]" if tuid else ""
        return (
            f"{stamp} {self.event} {self.hook} on {self.tool}: {self.elapsed_s:.1f}s > {limit} "
            f"({self.consequence()}; {detail}){suffix}"
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "run": self.run.run,
            "start_ms": self.run.start_ms,
            "event": self.event,
            "hook": self.hook,
            "tool": self.tool,
            "tool_use_id": self.run.field("tool_use_id"),
            "session": self.run.field("session"),
            "reason": self.reason,
            "elapsed_s": round(self.elapsed_s, 3),
            "timeout_s": self.timeout_s,
            "consequence": self.consequence(),
            "line": self.line(),
        }


def classify(
    run: Run, table: dict[tuple[str, str], float], now_ms: int | None = None
) -> Finding | None:
    """A Finding when the run was killed, never ended past its limit, or ran over it."""
    limit = timeout_for(table, run.field("event"), run.field("hook"))
    if run.end is not None:
        elapsed_s = float(run.end.get("elapsed_ms", 0)) / 1000.0
        if run.end.get("outcome") == "killed":
            return Finding(run, "killed", elapsed_s, limit)
        if limit is not None and elapsed_s > limit:
            return Finding(run, "over-limit", elapsed_s, limit)
        return None
    if run.start is None:
        return None
    now = int(time.time() * 1000) if now_ms is None else now_ms
    elapsed_s = (now - run.start_ms) / 1000.0
    # No end yet: still running until its limit has passed; after that the host
    # has abandoned it (a SIGKILL leaves exactly this shape).
    effective = limit if limit is not None else DEFAULT_TIMEOUT_S
    if elapsed_s >= effective:
        return Finding(run, "no-end", elapsed_s, limit)
    return None


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, max(0, round(pct / 100.0 * (len(ordered) - 1))))
    return ordered[index]


def hook_stats(runs: Iterable[Run], table: dict[tuple[str, str], float]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[float]] = {}
    for run in runs:
        if run.end is None or not isinstance(run.end.get("elapsed_ms"), int):
            continue
        key = (run.field("event") or "?", run.field("hook") or "?")
        grouped.setdefault(key, []).append(run.end["elapsed_ms"] / 1000.0)
    rows: list[dict[str, Any]] = []
    for (event, hook), values in sorted(grouped.items()):
        limit = timeout_for(table, event, hook)
        worst = max(values)
        rows.append(
            {
                "event": event,
                "hook": hook,
                "count": len(values),
                "p50_s": round(_percentile(values, 50), 3),
                "p95_s": round(_percentile(values, 95), 3),
                "max_s": round(worst, 3),
                "timeout_s": limit,
                "margin_s": round(limit - worst, 3) if limit is not None else None,
            }
        )
    return rows


def parse_since(text: str | None) -> float | None:
    """``90``, ``30s``, ``15m``, ``1h``, ``2d`` → seconds."""
    if not text:
        return None
    match = _SINCE.match(text)
    if not match:
        raise argparse.ArgumentTypeError(f"--since: cannot parse {text!r} (want e.g. 30m, 1h, 2d)")
    return float(match.group(1)) * _UNIT_S[match.group(2)]


def build_report(
    records: list[dict[str, Any]],
    table: dict[tuple[str, str], float],
    *,
    since_s: float | None = None,
    session: str | None = None,
    now_ms: int | None = None,
) -> dict[str, Any]:
    now = int(time.time() * 1000) if now_ms is None else now_ms
    runs = join_runs(records)
    if since_s is not None:
        runs = [r for r in runs if r.start_ms >= now - since_s * 1000]
    if session:
        runs = [r for r in runs if r.field("session") == session]
    findings = [f for f in (classify(r, table, now) for r in runs) if f is not None]
    return {
        "schema": "l9.hook-timings.report/v1",
        "runs": len(runs),
        "findings": [f.as_dict() for f in findings],
        "hooks": hook_stats(runs, table),
    }


def render_text(report: dict[str, Any], ledger: Path) -> str:
    out = [f"hook timings: {report['runs']} run(s) from {ledger}"]
    if report["findings"]:
        out.append(f"{len(report['findings'])} hook run(s) did not answer in time:")
        out.extend(f"  {f['line']}" for f in report["findings"])
    else:
        out.append("no hook was killed, left unfinished, or ran past its timeout")
    if report["hooks"]:
        out.append("")
        out.append(
            f"  {'event':<18} {'hook':<36} {'n':>5} {'p50':>7} {'p95':>7} {'max':>7} "
            f"{'limit':>6} {'margin':>7}"
        )
        for row in report["hooks"]:
            limit = "?" if row["timeout_s"] is None else f"{row['timeout_s']:g}"
            margin = "?" if row["margin_s"] is None else f"{row['margin_s']:.2f}"
            out.append(
                f"  {row['event']:<18} {row['hook']:<36} {row['count']:>5} "
                f"{row['p50_s']:>7.3f} {row['p95_s']:>7.3f} {row['max_s']:>7.3f} "
                f"{limit:>6} {margin:>7}"
            )
    return "\n".join(out)


def _json_files(directory: Path, pattern: str) -> list[dict[str, Any]]:
    found = []
    for path in sorted(directory.glob(pattern)):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            found.append(data)
    return found


def build_continuity(home: Path) -> dict[str, Any]:
    """Session registration and task retrieval as this machine's hooks recorded them."""
    markers = home / ".l9" / "session-state"
    held = [m for m in _json_files(markers, "*.json") if m.get("committed")]
    ledgers = _json_files(home / ".l9" / "memory-retrieval", "*.json")
    events = [e for ledger in ledgers for e in ledger.get("events") or [] if isinstance(e, dict)]
    states = [str(e.get("state")) for e in events]
    latencies = [float(e["latency_ms"]) / 1000 for e in events if "latency_ms" in e]
    return {
        "schema": "l9.continuity.report/v1",
        "scope": "this machine",
        "sessions": {
            "seen": len(list(markers.glob("*.json"))),
            "held_by_state": len(held),
            "with_objective": sum(bool(m.get("objective")) for m in held),
        },
        "retrieval": {
            "sessions": len(ledgers),
            "searches": len(events),
            "found": states.count("HIT"),
            "nothing_relevant": states.count("NO_HIT"),
            "no_answer": states.count("DEGRADED"),
            "records_shown": sum(len(e.get("record_ids") or []) for e in events),
            "p50_s": round(_percentile(latencies, 50), 3) if latencies else None,
            "p95_s": round(_percentile(latencies, 95), 3) if latencies else None,
        },
        "reuse": "unknown: read it from Memory (memory.record_reuse events)",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    report = sub.add_parser("report", help="list hooks that did not answer in time")
    report.add_argument("--since", type=parse_since, default=None, help="e.g. 30m, 1h, 2d")
    report.add_argument("--session", default=None, help="only runs from this session id")
    report.add_argument("--json", action="store_true", help="machine-readable output")
    report.add_argument("--ledger", type=Path, default=None, help="ledger path override")
    report.add_argument(
        "--settings",
        type=Path,
        action="append",
        default=None,
        help="settings.json to read timeouts from (repeatable; default: live files)",
    )
    continuity = sub.add_parser("continuity", help="session State and task retrieval, locally")
    continuity.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    if args.command == "continuity":
        found = build_continuity(Path.home())
        if args.json:
            print(json.dumps(found, indent=2, sort_keys=True))
        else:
            for section in ("sessions", "retrieval"):
                facts = ", ".join(f"{k} {v}" for k, v in found[section].items())
                print(f"{section} ({found['scope']}): {facts}")
            print(f"reuse: {found['reuse']}")
        return 0

    ledger = args.ledger or ledger_path()
    table = registered_timeouts(args.settings or settings_candidates())
    result = build_report(read_records(ledger), table, since_s=args.since, session=args.session)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(render_text(result, ledger))
    return 0


if __name__ == "__main__":
    sys.exit(main())
