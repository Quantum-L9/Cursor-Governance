"""Read-only export seam for the daily/weekly brief and the Chief of Staff.

The export is the served snapshot itself, with the same digest the dashboard
shows. A brief that cites the digest cites exactly what the dashboard showed;
it does not re-collect GitHub.
"""

from __future__ import annotations

from typing import Any

from ops.command_center import snapshot as store

VIEW_TITLES = {
    "executive": "Executive",
    "ci": "CI Intelligence",
    "agents": "Agents",
    "strategy": "Strategy",
    "infrastructure": "Infrastructure",
    "semantics": "Semantics",
}


def export_json(snapshot: dict[str, Any], fresh: dict[str, Any]) -> dict[str, Any]:
    return {
        "export": "l9.command-center-export.v1",
        "digest": snapshot["digest"],
        "generated_at": snapshot["generated_at"],
        "window": snapshot["window"],
        "freshness": fresh,
        "fleet": {
            k: snapshot["fleet"].get(k) for k in ("state", "kind", "source_locator", "observed_at")
        },
        "views": snapshot["views"],
        "comparison": snapshot.get("comparison"),
    }


def _value(obs: dict[str, Any]) -> str:
    if obs["state"] in ("unavailable", "not_applicable"):
        return "UNKNOWN" if obs["state"] == "unavailable" else "n/a"
    value = obs.get("value")
    text = f"{value} {obs.get('unit', '')}".strip()
    if obs["state"] != "available":
        text += f" ({obs['state'].upper()})"
    return text


def export_markdown(snapshot: dict[str, Any], fresh: dict[str, Any]) -> str:
    window = snapshot["window"]
    lines = [
        "# L9 Command Center export",
        "",
        f"- Snapshot digest: `{snapshot['digest']}`",
        f"- Generated: {snapshot['generated_at']}",
        f"- Window: {window['kind']} {window['start_utc']} .. {window['end_utc']} "
        f"({window['tz_label']} cutoff)",
        f"- Fleet scope: {snapshot['fleet'].get('state')} — "
        f"{snapshot['fleet'].get('source_locator')}",
        f"- Freshness: {'STALE — ' + '; '.join(fresh['reasons']) if fresh['stale'] else 'current'}",
        "- Authority: derived read model (ADR-0058). Cite the digest; do not re-collect.",
        "",
    ]
    for view, title in VIEW_TITLES.items():
        lines += [
            f"## {title}",
            "",
            "| Metric | Value | State | Reason / limitation | Source |",
            "|---|---|---|---|---|",
        ]
        for obs in snapshot["views"][view]:
            note = obs.get("reason") or "; ".join(obs.get("limitations") or [])
            coverage = obs.get("coverage") or {}
            if coverage:
                seen = f"{coverage['scope_observed']}/{coverage['scope_declared']}"
                note = f"coverage {seen}. {note}".strip()
            cells = [
                obs["label"],
                _value(obs),
                obs["state"],
                _cell(note),
                _cell(obs["source_locator"]),
            ]
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
    return "\n".join(lines)


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")[:300]


def load(window: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
    snap = store.load_current(window)
    if snap is None:
        return None
    return snap, store.freshness(snap)
