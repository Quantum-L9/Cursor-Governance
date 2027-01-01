#!/usr/bin/env python3
"""Shared intelligence index: where the Executive Intelligence Brief lands, and how it is read.

FP-4 (MC-A332). The morning Executive Intelligence Brief is produced outside this
repository. This module fixes one committed location and one machine-readable index
that the Master, the Planner and every CTO read.

Who delivers: the session that receives the daily brief writes the delta as its last
step, and a builder opens the pull request. The full brief is not committed; a committed
one is still read.

Delivery contract (proposed in docs/progress-reports/03-autonomous-engineering-
cycle-and-intelligence-delivery.md, adopted here):

  docs/progress-reports/YYYY-MM-DD/executive-brief.md   the brief (prose)
  docs/progress-reports/YYYY-MM-DD/cto-delta.yaml       the delta (findings with stable ids)

Index: docs/campaigns/Daily Brief Intelligence/intelligence-index.json, schema
l9.intelligence-index/v1, beside its human companion INTELLIGENCE_INDEX.md. It was created
under docs/progress-reports/ and filed to the campaign folder by #2241 (2026-12-20); the
briefs and deltas stay under docs/progress-reports/.
Each entry names its date, path, git blob sha, sections and findings. A finding's
id is the delta's own ``signals[].id``; a prose brief carries no ids, and the index
says so (``finding_ids: none_in_source``) instead of inventing them.

The index is advisory evidence. It grants no permission and admits nothing.

Usage:
  intelligence_index.py build    [--root DIR]   rewrite the index from the sources
  intelligence_index.py check    [--root DIR]   exit 1 when the committed index is stale
  intelligence_index.py latest   [--root DIR] [--json]   print the newest brief's entries
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

SCHEMA = "l9.intelligence-index/v1"
#: The committed index (beside INTELLIGENCE_INDEX.md). #2241 filed it here from
#: docs/progress-reports/ on 2026-12-20 and this reader kept the old path, so ``latest`` printed
#: INTEL UNKNOWN and ``check`` reported STALE for every reader until 2026-12-24.
#: tests/ops/scripts/test_intelligence_index.py pins this path to the committed file.
INDEX_REL = "docs/campaigns/Daily Brief Intelligence/intelligence-index.json"
REPORTS_REL = "docs/progress-reports"
BRIEF_NAME = "executive-brief.md"
DELTA_NAME = "cto-delta.yaml"
DATE_DIR = re.compile(r"^\d{4}-\d{2}-\d{2}$")

#: Briefs committed before the delivery contract, by hand, under the folders they
#: landed in (census at 6067eef5). Each is pinned to the date it covers.
LEGACY_SOURCES: tuple[tuple[str, str, str], ...] = (
    (
        "2026-12-07",
        "brief",
        "docs/progress-reports/12-06-26/04-daily-executive-intelligence-brief-2026-12-07.md",
    ),
    (
        "2026-12-07",
        "delta",
        "docs/progress-reports/12-06-26/Quantum-L9_Master-CTO_Daily-Intelligence-Delta_2026-12-07.yaml",
    ),
    ("2026-12-09", "brief", "docs/progress-reports/12-09-26/01-first-light-ii-executive-report.md"),
    (
        "2026-12-09",
        "delta",
        "docs/progress-reports/12-09-26/Quantum-L9_Master-CTO_Daily-Intelligence-Delta_2026-12-09.yaml",
    ),
    (
        "2026-12-10",
        "brief",
        "docs/campaigns/convergence-qualification-activation/02-executive-intelligence-brief.md",
    ),
    ("2026-12-12", "brief", "docs/12-12-26/02-daily-executive-intelligence-brief.md"),
    (
        "2026-12-12",
        "brief",
        "docs/12-12-26/05-executive-intelligence-brief-autonomous-engineering-factory.md",
    ),
    # The weekly brief is dated by the week it covers, not by its file name.
    (
        "2026-12-11",
        "brief",
        "docs/progress-reports/12-18-20/amorning brief - December 17, 2026 - 1.md",
    ),
    (
        "2026-12-17",
        "brief",
        "docs/progress-reports/12-18-20/amorning brief - December 17, 2026 - 2.md",
    ),
)

_HEADING = re.compile(r"^#{1,3}\s+(?P<title>.+?)\s*#*\s*$")
_LETTERED = re.compile(r"^(?P<letter>[A-Z])\.\s+(?P<title>[^.].{0,100})$")


class IndexError_(Exception):
    """A source the index names is missing or unreadable."""


def blob_sha(data: bytes) -> str:
    """The git blob id of ``data`` (what ``git hash-object`` prints)."""
    # A content address, not a security hash: git's own object id is SHA-1.
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def brief_sections(text: str) -> list[str]:
    """Section titles of a prose brief: markdown headings, else lettered A.–Z. lines."""
    sections: list[str] = []
    for raw in text.splitlines():
        line = raw.strip().strip("*").strip()
        match = _HEADING.match(raw.strip())
        if match:
            sections.append(match.group("title").strip("*").strip())
            continue
        lettered = _LETTERED.match(line)
        if lettered:
            sections.append(f"{lettered.group('letter')}. {lettered.group('title').strip()}")
    return sections


def delta_findings(document: Any) -> tuple[list[str], list[dict[str, str]]]:
    """Top-level keys and ``signals`` of a delta, each signal reduced to id and classification."""
    if not isinstance(document, dict):
        raise IndexError_("delta is not a mapping")
    sections = [str(k) for k in document]
    findings: list[dict[str, str]] = []
    for signal in document.get("signals") or []:
        if not isinstance(signal, dict) or not isinstance(signal.get("id"), str):
            raise IndexError_("a delta signal has no string id")
        facts = signal.get("observed_facts") or []
        summary = (
            facts[0] if isinstance(facts, list) and facts and isinstance(facts[0], str) else ""
        )
        findings.append(
            {
                "id": signal["id"],
                "classification": str(signal.get("classification", "")),
                "summary": summary[:200],
            }
        )
    return sections, findings


def discover(root: Path) -> list[tuple[str, str, str]]:
    """(date, kind, path) for every legacy source and every contract-path source."""
    sources = list(LEGACY_SOURCES)
    reports = root / REPORTS_REL
    if reports.is_dir():
        for folder in sorted(p for p in reports.iterdir() if p.is_dir() and DATE_DIR.match(p.name)):
            for kind, name in (("brief", BRIEF_NAME), ("delta", DELTA_NAME)):
                if (folder / name).is_file():
                    sources.append((folder.name, kind, f"{REPORTS_REL}/{folder.name}/{name}"))
    return sources


def entry(root: Path, date: str, kind: str, rel: str) -> dict[str, Any]:
    path = root / rel
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise IndexError_(f"{rel}: {exc}") from exc
    if kind == "delta":
        try:
            document = yaml.safe_load(data.decode("utf-8"))
        except (UnicodeDecodeError, yaml.YAMLError) as exc:
            raise IndexError_(f"{rel}: {exc}") from exc
        sections, findings = delta_findings(document)
        finding_ids = "stable"
    else:
        sections = brief_sections(data.decode("utf-8", errors="replace"))
        findings = []
        finding_ids = "none_in_source"
    return {
        "date": date,
        "kind": kind,
        "path": rel,
        "blob_sha": blob_sha(data),
        "sections": sections,
        "finding_ids": finding_ids,
        "findings": findings,
    }


def build(root: Path) -> dict[str, Any]:
    entries = [entry(root, d, k, p) for d, k, p in discover(root)]
    entries.sort(key=lambda e: (e["date"], e["kind"], e["path"]))
    return {
        "schema": SCHEMA,
        "status": "advisory_non_admitted",
        "grants_permission": False,
        "contract": {
            "brief_path": f"{REPORTS_REL}/YYYY-MM-DD/{BRIEF_NAME}",
            "delta_path": f"{REPORTS_REL}/YYYY-MM-DD/{DELTA_NAME}",
            "finding_id_source": "cto-delta.yaml signals[].id",
            "build": "python3 ops/scripts/intelligence_index.py build",
        },
        "entries": entries,
    }


def render(index: dict[str, Any]) -> str:
    return json.dumps(index, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def latest(index: dict[str, Any]) -> list[dict[str, Any]]:
    entries = index.get("entries") or []
    if not entries:
        return []
    newest = max(e["date"] for e in entries)
    return [e for e in entries if e["date"] == newest]


def latest_lines(index: dict[str, Any]) -> list[str]:
    rows = latest(index)
    if not rows:
        return ["INTEL none: the shared intelligence index has no entries"]
    lines = []
    for e in rows:
        lines.append(
            f"INTEL {e['date']} {e['kind']} {e['path']}@{e['blob_sha'][:12]} "
            f"sections={len(e['sections'])} findings={len(e['findings'])} ids={e['finding_ids']}"
        )
        lines.extend(f"  FINDING {f['id']} [{f['classification']}]" for f in e["findings"])
    return lines


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=("build", "check", "latest"))
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", action="store_true", help="latest: print JSON entries")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    index_path = root / INDEX_REL
    try:
        if args.command == "build":
            rendered = render(build(root))
            index_path.parent.mkdir(parents=True, exist_ok=True)
            index_path.write_text(rendered, encoding="utf-8")
            print(f"wrote {INDEX_REL}")
            return 0
        if args.command == "check":
            fresh = render(build(root))
            current = index_path.read_text(encoding="utf-8") if index_path.is_file() else ""
            if current != fresh:
                print(f"STALE {INDEX_REL}: run python3 ops/scripts/intelligence_index.py build")
                return 1
            print(f"OK {INDEX_REL}")
            return 0
        index = json.loads(index_path.read_text(encoding="utf-8"))
    except (IndexError_, OSError, json.JSONDecodeError) as exc:
        print(f"INTEL UNKNOWN: {exc}")
        return 2
    if args.json:
        print(json.dumps(latest(index), indent=2, ensure_ascii=False))
    else:
        print("\n".join(latest_lines(index)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
