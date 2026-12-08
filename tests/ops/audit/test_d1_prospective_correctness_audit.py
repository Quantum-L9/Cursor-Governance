"""Auditor criteria for lane D1 (conformance-auditor-2026-12-08), prospective-correctness report.

Spec: docs/campaigns/12-08-26/conformance-auditor/D1-prospective-correctness.md. An aggregate the
report states must re-derive from its own per-case fields; a count that does not is an
unsupported metric (L9-UNKNOWN-001, L9-EVIDENCE-001).
"""

from __future__ import annotations

import re
from pathlib import Path

REPORT = (
    Path(__file__).resolve().parents[3]
    / "docs/campaigns/12-08-26/conformance-auditor/D1-prospective-correctness.md"
)


def _cases() -> dict[str, str]:
    parts = re.split(r"\n### (C\d\d) ", REPORT.read_text(encoding="utf-8"))[1:]
    return dict(zip(parts[0::2], parts[1::2], strict=True))


def _field(body: str, label: str) -> str:
    match = re.search(rf"\*\*{re.escape(label)}:\*\* ([^\n]*)", body)
    assert match, label
    return match.group(1)


def _agent_attributable(cases: dict[str, str]) -> list[str]:
    return sorted(
        c for c, b in cases.items() if not _field(b, "2 Behavior").startswith("not_agent")
    )


def _delivery(body: str) -> str:
    value = _field(body, "4 Delivered")
    if value.startswith("yes"):
        return "yes"
    if value.startswith("no"):
        return "no"
    return "UNKNOWN"  # UNKNOWN, or a partial answer whose lesson delivery is unknown (C11)


def test_twenty_cases_fourteen_agent_attributable() -> None:
    cases = _cases()
    assert len(cases) == 20
    assert len(_agent_attributable(cases)) == 14


def test_delivery_unknown_row_matches_the_cases() -> None:
    cases = _cases()
    agent = _agent_attributable(cases)
    unknown = sum(_delivery(cases[c]) == "UNKNOWN" for c in agent)
    row = re.search(
        r"^\| UNKNOWN \(delivery\) \| (\d+) of (\d+) \|", REPORT.read_text(encoding="utf-8"), re.M
    )
    assert row, "UNKNOWN (delivery) row"
    assert (int(row.group(1)), int(row.group(2))) == (unknown, len(agent)), (
        f"row says {row.group(1)} of {row.group(2)}; the cases give {unknown} of {len(agent)}"
    )


def _pushes(body: str) -> int:
    match = re.search(r"(\d+) failing push(?:es)? before green", body)
    assert match, "failing pushes before green"
    return int(match.group(1))


def test_repair_cost_row_matches_the_cases() -> None:
    cases = _cases()
    agent = _agent_attributable(cases)
    total = sum(_pushes(body) for body in cases.values())
    agent_total = sum(_pushes(cases[c]) for c in agent)
    row = re.search(
        r"^\| Repair and audit cost per accepted change \| Sample: (\d+) failing pushes across "
        r"(\d+) PRs \(mean ([\d.]+) before green; (\d+) agent-attributable cases: (\d+) pushes",
        REPORT.read_text(encoding="utf-8"),
        re.M,
    )
    assert row, "repair-cost row"
    stated = (int(row[1]), int(row[2]), float(row[3]), int(row[4]), int(row[5]))
    derived = (total, len(cases), round(total / len(cases), 2), len(agent), agent_total)
    assert stated == derived, f"row says {stated}; the cases give {derived}"
