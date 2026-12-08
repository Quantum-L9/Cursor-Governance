"""Auditor criteria for lane A2 (conformance-auditor-2026-12-08), CANONICAL_LAW.md §6.2.22.

Spec: docs/campaigns/12-08-26/conformance-auditor/A2-law-amendment.md, Decision 3
("Supersession is exact ... names §6.2.10 (2026-10-04) items 2 and 3 and §6.2.20 item 1").
A later dated heading is how a reader finds what an amendment supersedes (rule 01: "scan the
tail of the file for a later dated section naming it"), so the heading must name every item
the body disapplies.
"""

from __future__ import annotations

import re
from pathlib import Path

LAW = Path(__file__).resolve().parents[2] / "CANONICAL_LAW.md"
MARKER = "<!-- AUTHORIZED_INDEPENDENT_VERIFICATION_CONTRIBUTIONS_V1 -->"


def _section() -> tuple[str, str]:
    text = LAW.read_text(encoding="utf-8")
    assert text.count(MARKER) == 1, "exactly one §6.2.22 marker"
    tail = text.split(MARKER, 1)[1].lstrip("\n")
    heading, _, body = tail.partition("\n")
    end = re.search(r"\n<!-- [A-Z0-9_]+ -->\n", body)
    return heading, body[: end.start()] if end else body


def test_heading_is_section_6_2_22() -> None:
    heading, _ = _section()
    assert heading.startswith("## 6.2.22 ")


def _superseded_in_body(body: str) -> set[str]:
    found: set[str] = set()
    if re.search(r"§6\.2\.10 \(2026-10-04\) item 2 rule", body):
        found.add("§6.2.10 (2026-10-04) item 2")
    if re.search(r"item 3's scope-expansion denial does not apply", body):
        found.add("§6.2.10 (2026-10-04) item 3")
    if re.search(r"§6\.2\.20 item 1 is satisfied", body):
        found.add("§6.2.20 item 1")
    return found


def test_body_supersedes_the_three_items_the_spec_names() -> None:
    _, body = _section()
    assert _superseded_in_body(body) == {
        "§6.2.10 (2026-10-04) item 2",
        "§6.2.10 (2026-10-04) item 3",
        "§6.2.20 item 1",
    }


def test_heading_names_every_item_the_body_supersedes() -> None:
    heading, body = _section()
    supersession = heading.split("supersedes", 1)[1] if "supersedes" in heading else ""
    named = set()
    if re.search(r"§6\.2\.10 \(2026-10-04\) items? 2", supersession):
        named.add("§6.2.10 (2026-10-04) item 2")
    if re.search(r"§6\.2\.10 \(2026-10-04\) items? (?:2(?:,| and) )?3", supersession):
        named.add("§6.2.10 (2026-10-04) item 3")
    if re.search(r"§6\.2\.20 item 1", supersession):
        named.add("§6.2.20 item 1")
    missing = _superseded_in_body(body) - named
    assert not missing, f"§6.2.22 heading omits superseded items: {sorted(missing)}"
