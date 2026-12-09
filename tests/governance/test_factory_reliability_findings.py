"""FINDINGS-STATE: the FACTORY-RELIABILITY-01 findings inventory and campaign state.

Every 2026-12-08 debrief finding has exactly one disposition, the fields that disposition
requires, and non-empty evidence (lane spec
``docs/campaigns/FACTORY-RELIABILITY-01/lanes/FINDINGS-STATE.md``). The campaign state
directory holds the lane index and the CTO's snapshot, bound by digest and to each other.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "docs" / "campaigns" / "FACTORY-RELIABILITY-01"
FINDINGS = ROOT / "findings.yaml"
LANES = ROOT / "state" / "lanes.yaml"
SNAPSHOT = ROOT / "state" / "campaign.json"

DISPOSITIONS = {
    "fixed-verified",
    "already-satisfied",
    "invalid-superseded",
    "routed",
    "blocked",
}
WORKSTREAMS = {f"W{n}" for n in range(1, 8)}
LANE_OWNERS = {
    "PE-HARDEN",
    "PE-COMPILER",
    "PEC-CONVERGE",
    "SWARM-LAUNCH",
    "AUDITOR-CONVERGE",
    "CI-MAIN",
    "GATE-EFFECT",
    "VAULT-ACCESS",
    "FINDINGS-STATE",
    "PROTO-SWARM",
}
REQUIRED = {"id", "title", "sources", "workstream", "lane", "disposition", "evidence"}
# Fields a disposition requires; every other disposition must not carry them.
DISPOSITION_FIELDS = {"routed": {"owner", "tracking"}, "blocked": {"unblocker"}}
CONDITIONAL = set().union(*DISPOSITION_FIELDS.values())
ALLOWED = REQUIRED | CONDITIONAL | {"notes", "wave"}
ID_RE = re.compile(r"^FR-\d{3}$")
# Optional: the operator-audit queue slot (operator-audit-2026-12-09.md, M-FR01-017).
WAVES = {
    "merged",
    "merge-queue",
    "wave-2",
    "wave-3",
    "re-audit",
    "stack-child",
    "qualification",
    "wave-5",
}


def _load_findings() -> list[dict]:
    doc = yaml.safe_load(FINDINGS.read_text(encoding="utf-8"))
    assert isinstance(doc, dict), "findings.yaml must be a mapping"
    assert doc.get("schema") == "l9.findings-inventory.v1"
    assert doc.get("campaign") == "FACTORY-RELIABILITY-01"
    findings = doc.get("findings")
    assert isinstance(findings, list) and findings, "findings must be a non-empty list"
    return findings


def _nonempty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _nonempty_str_list(value: object) -> bool:
    return isinstance(value, list) and bool(value) and all(_nonempty_str(v) for v in value)


def finding_errors(entry: object) -> list[str]:
    """Return every contract violation in one finding (empty when it conforms)."""
    if not isinstance(entry, dict):
        return ["entry is not a mapping"]
    errors: list[str] = []
    missing = REQUIRED - entry.keys()
    if missing:
        errors.append(f"missing {sorted(missing)}")
    unknown = entry.keys() - ALLOWED
    if unknown:
        errors.append(f"unknown fields {sorted(unknown)}")
    if not (isinstance(entry.get("id"), str) and ID_RE.match(entry["id"])):
        errors.append("id must match FR-NNN")
    if not _nonempty_str(entry.get("title")):
        errors.append("title must be a non-empty string")
    if not _nonempty_str_list(entry.get("sources")):
        errors.append("sources must be a non-empty list of non-empty strings")
    if entry.get("workstream") not in WORKSTREAMS:
        errors.append(f"workstream {entry.get('workstream')!r} not in W1-W7")
    if entry.get("lane") not in LANE_OWNERS:
        errors.append(f"lane {entry.get('lane')!r} is not a campaign lane")
    disposition = entry.get("disposition")
    # Exactly one disposition: a scalar from the allowed set, never a list or mapping.
    if not isinstance(disposition, str) or disposition not in DISPOSITIONS:
        errors.append(f"disposition {disposition!r} is not exactly one allowed value")
    if not _nonempty_str_list(entry.get("evidence")):
        errors.append("evidence must be a non-empty list of non-empty strings")
    if "wave" in entry and entry["wave"] not in WAVES:
        errors.append(f"wave {entry['wave']!r} is not an operator-audit queue slot")
    required_extra = (
        DISPOSITION_FIELDS.get(disposition, set()) if isinstance(disposition, str) else set()
    )
    for field in sorted(required_extra):
        if not _nonempty_str(entry.get(field)):
            errors.append(f"{disposition} requires non-empty {field}")
    for field in sorted((CONDITIONAL - required_extra) & entry.keys()):
        errors.append(f"{field} is only allowed for its own disposition, not {disposition!r}")
    return errors


def test_every_finding_conforms() -> None:
    problems = {
        str(entry.get("id") if isinstance(entry, dict) else index): errs
        for index, entry in enumerate(_load_findings())
        if (errs := finding_errors(entry))
    }
    assert not problems, problems


def test_finding_ids_are_unique() -> None:
    ids = [entry["id"] for entry in _load_findings()]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    assert not duplicates, duplicates


@pytest.mark.parametrize(
    ("entry", "fragment"),
    [
        ({"disposition": ["routed", "blocked"]}, "not exactly one"),
        ({"disposition": "done"}, "not exactly one"),
        ({"evidence": []}, "evidence must be"),
        ({"evidence": [""]}, "evidence must be"),
        ({"disposition": "routed"}, "routed requires non-empty owner"),
        ({"disposition": "blocked"}, "blocked requires non-empty unblocker"),
        ({"unblocker": "x"}, "unblocker is only allowed"),
        ({"workstream": "W8"}, "not in W1-W7"),
        ({"lane": "NOBODY"}, "not a campaign lane"),
        ({"wave": "wave-9"}, "not an operator-audit queue slot"),
    ],
)
def test_validator_refuses_a_nonconforming_entry(entry: dict, fragment: str) -> None:
    base = {
        "id": "FR-001",
        "title": "t",
        "sources": ["CG#1"],
        "workstream": "W1",
        "lane": "CI-MAIN",
        "disposition": "already-satisfied",
        "evidence": ["Quantum-L9/Cursor-Governance@abc:path"],
    }
    errors = finding_errors({**base, **entry})
    assert any(fragment in e for e in errors), errors


def test_validator_accepts_a_conforming_routed_entry() -> None:
    entry = {
        "id": "FR-002",
        "title": "t",
        "sources": ["CG#1"],
        "workstream": "W2",
        "lane": "PE-HARDEN",
        "disposition": "routed",
        "owner": "PE-HARDEN",
        "tracking": "Quantum-L9/Cursor-Governance#1",
        "evidence": ["https://github.com/Quantum-L9/Cursor-Governance/issues/1"],
    }
    assert finding_errors(entry) == []


def test_lane_index_lists_every_campaign_lane() -> None:
    doc = yaml.safe_load(LANES.read_text(encoding="utf-8"))
    lanes = doc["lanes"]
    ids = [lane["id"] for lane in lanes]
    assert sorted(ids) == sorted(LANE_OWNERS), ids
    for lane in lanes:
        spec = lane.get("spec")
        if spec is not None:
            assert (REPO / spec).is_file(), f"{lane['id']}: spec {spec} does not exist"


def test_campaign_snapshot_is_bound_by_digest() -> None:
    doc = yaml.safe_load(LANES.read_text(encoding="utf-8"))
    raw = SNAPSHOT.read_bytes()
    json.loads(raw)
    assert doc["snapshot_sha256"] == hashlib.sha256(raw).hexdigest()


def test_lane_index_matches_the_snapshot_pool() -> None:
    lanes = yaml.safe_load(LANES.read_text(encoding="utf-8"))
    snapshot = json.loads(SNAPSHOT.read_bytes())
    pool = {m["agent"]: m for m in snapshot["pool"]}
    for lane in lanes["lanes"]:
        member = pool[lane["id"]]
        assert lane["session"] == member["session"], lane["id"]
        assert lane["brief_sha256_prefix"] == member["brief_sha256_prefix"], lane["id"]
        assert lane["workstream"] in snapshot["workstreams"], lane["id"]
    assert lanes["auditor"]["session"] == pool["AUDITOR"]["session"]


def test_findings_use_the_campaign_workstreams() -> None:
    doc = yaml.safe_load(FINDINGS.read_text(encoding="utf-8"))
    snapshot = json.loads(SNAPSHOT.read_bytes())
    assert set(doc["workstreams"]) == WORKSTREAMS == set(snapshot["workstreams"])
    assert doc["workstreams"] == snapshot["workstreams"]


def test_every_pr_in_the_operator_audit_is_mapped_with_a_wave() -> None:
    """Each PR the operator audit queue names (M-FR01-017) has a finding with its wave."""
    text = (ROOT / "operator-audit-2026-12-09.md").read_text(encoding="utf-8")
    named = {int(n) for n in re.findall(r"#(\d{4})\b", text)}
    named |= {int(n) for pair in re.findall(r"\b(\d{4})→(\d{4})\b", text) for n in pair}
    pr_ref = re.compile(r"(?:CG #|/pull/)(\d{4})\b")
    mapped = {
        int(n)
        for entry in _load_findings()
        if "wave" in entry
        for n in pr_ref.findall(entry["title"] + " " + entry["evidence"][0])
    }
    assert named, "the operator audit names no PR"
    assert not sorted(named - mapped), sorted(named - mapped)
