"""Ledger contract for campaign CU-HARVEST-12-17.

Every tests/campaigns/cu_harvest_12_17/*/findings.jsonl row must validate against
schema l9.cu-harvest.finding/v1, carry exactly one disposition, cite local
evidence whose sha256 matches the committed bytes, reference an existing cause
when it carries ``repeat_of``, and contain no dollar amounts or "billed" text
(CI minutes are wall-clock runner minutes, never cost).
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = Path(__file__).resolve().parent / "cu_harvest_12_17"
SCHEMA_PATH = CAMPAIGN / "schema" / "finding.schema.json"
DOLLAR = re.compile(r"\$\s?\d")
BILLED = re.compile(r"\bbilled\b", re.IGNORECASE)
DISPOSITIONS = {"ROUTED", "MEASURED", "PARKED"}


def _validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def _ledgers() -> list[Path]:
    return sorted(CAMPAIGN.glob("*/findings.jsonl"))


def _numbered_rows(path: Path) -> list[tuple[int, object]]:
    """Return every non-blank JSONL line as ``(line number, parsed value)``."""
    rows: list[tuple[int, object]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append((number, json.loads(line)))
        except json.JSONDecodeError as exc:
            pytest.fail(f"{path}:{number}: not JSON: {exc}")
    return rows


def _rows(path: Path) -> list[dict]:
    return [row for _, row in _numbered_rows(path) if isinstance(row, dict)]


def _contained_evidence_path(where: str, root: Path) -> tuple[Path, str | None]:
    """Resolve a local evidence path; return an error when it leaves ``root``.

    The schema requires repository-relative paths: an absolute path, or one whose
    ``..`` segments (or symlinks) resolve outside ``root``, is a contract error.
    """
    if not where or Path(where).is_absolute() or where.startswith(("/", "\\")):
        return root, f"evidence path is not repository-relative: {where[:200]}"
    try:
        base = root.resolve()
        local = (base / where).resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        return root, f"evidence path unresolvable: {where[:200]} ({exc})"
    if not local.is_relative_to(base):
        return root, f"evidence path escapes the repository: {where[:200]}"
    return local, None


def row_errors(row: dict, validator: Draft202012Validator, root: Path = REPO_ROOT) -> list[str]:
    """Return every contract violation for one ledger row (empty means valid)."""
    errors = [f"schema: {e.message} at {list(e.absolute_path)}" for e in validator.iter_errors(row)]
    disposition = row.get("disposition")
    if not isinstance(disposition, dict) or disposition.get("type") not in DISPOSITIONS:
        errors.append("row has no disposition (ROUTED, MEASURED or PARKED)")
    for item in row.get("evidence") or []:
        if not isinstance(item, dict):
            continue
        where = str(item.get("path_or_url", ""))
        if re.match(r"^https?://", where):
            continue
        local, problem = _contained_evidence_path(where, root)
        if problem:
            errors.append(problem)
            continue
        try:
            if not local.is_file():
                errors.append(f"evidence path missing: {where}")
                continue
            actual = hashlib.sha256(local.read_bytes()).hexdigest()
        except OSError as exc:
            errors.append(f"evidence path unreadable: {where[:200]} ({exc.strerror or exc})")
            continue
        if actual != item.get("sha256"):
            errors.append(f"evidence sha256 differs: {where} is {actual}")
    text = json.dumps(row, ensure_ascii=False)
    if DOLLAR.search(text):
        errors.append("row contains a dollar amount")
    if BILLED.search(text):
        errors.append('row contains "billed"')
    return errors


def ledger_errors(path: Path) -> list[str]:
    validator = _validator()
    errors: list[str] = []
    rows: list[dict] = []
    for number, row in _numbered_rows(path):
        if isinstance(row, dict):
            rows.append(row)
        else:
            errors.append(f"{path}:{number}: row is not a JSON object ({type(row).__name__})")
    ids = [r.get("id") for r in rows]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        errors.append(f"duplicate id {dup}")
    known = {i for i in ids if isinstance(i, str)}
    for row in rows:
        rid = row.get("id")
        errors += [f"{rid}: {e}" for e in row_errors(row, validator)]
        parent = row.get("repeat_of")
        if parent is not None and not isinstance(parent, str):
            errors.append(f"{rid}: repeat_of must be a row id string, not {type(parent).__name__}")
            continue
        if parent is not None and parent not in known:
            errors.append(f"{rid}: repeat_of {parent} names no row in this ledger")
    errors += repeat_of_cycle_errors(rows)
    return errors


def repeat_of_cycle_errors(rows: list[dict]) -> list[str]:
    """Return an error for every row whose repeat_of chain is a self-link or a cycle.

    A symptom points at its upstream cause, and a cause carries no repeat_of, so
    every chain must end at a row without repeat_of.
    """
    parent_of = {
        r.get("id"): r.get("repeat_of")
        for r in rows
        if isinstance(r.get("id"), str) and isinstance(r.get("repeat_of"), str)
    }
    errors: list[str] = []
    for start in sorted(parent_of):
        seen = [start]
        node = parent_of[start]
        while node is not None:
            if node in seen:
                kind = "self-link" if node == start and len(seen) == 1 else "cycle"
                errors.append(f"{start}: repeat_of {kind} {' -> '.join([*seen, node])}")
                break
            seen.append(node)
            node = parent_of.get(node)
    return errors


def test_schema_is_valid_draft_2020_12() -> None:
    _validator()


def test_at_least_one_ledger_is_committed() -> None:
    assert _ledgers(), "no tests/campaigns/cu_harvest_12_17/*/findings.jsonl found"


@pytest.mark.parametrize("ledger", _ledgers(), ids=lambda p: p.parent.name)
def test_committed_ledger_satisfies_contract(ledger: Path) -> None:
    assert _rows(ledger), f"{ledger} is empty"
    assert ledger_errors(ledger) == []


@pytest.mark.parametrize("ledger", _ledgers(), ids=lambda p: p.parent.name)
def test_deleting_a_disposition_fails(ledger: Path) -> None:
    validator = _validator()
    row = copy.deepcopy(_rows(ledger)[0])
    del row["disposition"]
    errors = row_errors(row, validator)
    assert any("no disposition" in e for e in errors)


def test_evidence_sha_mismatch_and_cost_text_fail(tmp_path: Path) -> None:
    validator = _validator()
    (tmp_path / "e.json").write_text("{}", encoding="utf-8")
    row = {
        "id": "L1-probe",
        "lane": "L1",
        "subject": {"repo": "o/r", "kind": "run", "ref": "1", "sha": "UNKNOWN"},
        "class": "unknown",
        "evidence": [{"kind": "file", "path_or_url": "e.json", "sha256": "0" * 64}],
        "source_bound": False,
        "owner": "o/r",
        "disposition": {"type": "PARKED", "reason": "billed $5"},
        "unknowns": [],
    }
    errors = row_errors(row, validator, root=tmp_path)
    assert any("sha256 differs" in e for e in errors)
    assert any("dollar" in e for e in errors)
    assert any("billed" in e for e in errors)
    row["evidence"][0]["path_or_url"] = "absent.json"
    assert any("missing" in e for e in row_errors(row, validator, root=tmp_path))


@pytest.mark.parametrize(
    ("where", "fragment"),
    [
        ("/etc/hostname", "not repository-relative"),
        ("../../../../../../etc/hostname", "escapes the repository"),
        ("sub/../../outside.json", "escapes the repository"),
        ("", "not repository-relative"),
    ],
)
def test_evidence_path_outside_the_repository_fails(
    tmp_path: Path, where: str, fragment: str
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside.json"
    outside.write_text("{}", encoding="utf-8")
    row = _cause_row("L1-escape")
    digest = hashlib.sha256(outside.read_bytes()).hexdigest()
    row["evidence"] = [{"kind": "file", "path_or_url": where, "sha256": digest}]
    errors = row_errors(row, _validator(), root=root)
    assert any(fragment in e for e in errors), errors


def test_evidence_symlink_escaping_the_repository_fails(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside.json"
    outside.write_text("{}", encoding="utf-8")
    (root / "link.json").symlink_to(outside)
    row = _cause_row("L1-link")
    digest = hashlib.sha256(outside.read_bytes()).hexdigest()
    row["evidence"] = [{"kind": "file", "path_or_url": "link.json", "sha256": digest}]
    assert any("escapes the repository" in e for e in row_errors(row, _validator(), root=root))


def test_oversized_evidence_path_is_a_contract_error_not_an_exception(tmp_path: Path) -> None:
    row = _cause_row("L1-long")
    row["evidence"] = [{"kind": "file", "path_or_url": "x" * 100_000, "sha256": "0" * 64}]
    errors = row_errors(row, _validator(), root=tmp_path)
    assert any("evidence path" in e for e in errors), errors


def test_non_string_repeat_of_is_a_contract_error_not_an_exception(tmp_path: Path) -> None:
    rows = [_cause_row("L1-C"), _cause_row("L1-S")]
    rows[1]["repeat_of"] = ["L1-C"]
    errors = ledger_errors(_write_ledger(tmp_path, rows))
    assert any("repeat_of must be a row id string" in e for e in errors), errors


def _cause_row(rid: str, repeat_of: str | None = None) -> dict:
    row = {
        "id": rid,
        "lane": "L1",
        "subject": {"repo": "o/r", "kind": "run", "ref": "1", "sha": "UNKNOWN"},
        "class": "unknown",
        "evidence": [
            {"kind": "url", "path_or_url": "https://example.invalid/x", "sha256": "0" * 64}
        ],
        "source_bound": False,
        "owner": "o/r",
        "disposition": {"type": "PARKED", "reason": "fixture"},
        "unknowns": [],
    }
    if repeat_of is not None:
        row["repeat_of"] = repeat_of
    return row


@pytest.mark.parametrize("line", ["[1, 2]", '"x"', "7", "null"])
def test_non_object_ledger_line_is_a_contract_error_not_an_exception(
    tmp_path: Path, line: str
) -> None:
    path = _write_ledger(tmp_path, [_cause_row("L1-A")])
    path.write_text(path.read_text(encoding="utf-8") + line + "\n", encoding="utf-8")
    errors = ledger_errors(path)
    assert any(f"{path}:2: row is not a JSON object" in e for e in errors), errors


def _write_ledger(tmp_path: Path, rows: list[dict]) -> Path:
    path = tmp_path / "findings.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def test_repeat_of_self_link_fails(tmp_path: Path) -> None:
    ledger = _write_ledger(tmp_path, [_cause_row("L1-A", repeat_of="L1-A")])
    assert any("repeat_of self-link L1-A -> L1-A" in e for e in ledger_errors(ledger))


def test_repeat_of_two_row_cycle_fails(tmp_path: Path) -> None:
    rows = [_cause_row("L1-A", repeat_of="L1-B"), _cause_row("L1-B", repeat_of="L1-A")]
    errors = ledger_errors(_write_ledger(tmp_path, rows))
    assert any("repeat_of cycle L1-A -> L1-B -> L1-A" in e for e in errors)
    assert any("repeat_of cycle L1-B -> L1-A -> L1-B" in e for e in errors)


def test_repeat_of_chain_ending_at_a_cause_passes(tmp_path: Path) -> None:
    rows = [_cause_row("L1-C"), _cause_row("L1-S", repeat_of="L1-C")]
    assert repeat_of_cycle_errors(rows) == []


@pytest.mark.parametrize("ledger", _ledgers(), ids=lambda p: p.parent.name)
def test_committed_ledger_has_no_repeat_of_cycle(ledger: Path) -> None:
    assert repeat_of_cycle_errors(_rows(ledger)) == []


# The L1 T0 counts cover only the six repositories this session could read over
# REST at T0. The 13 others are read-only by Founder decision CU7 and are
# recorded as UNKNOWN rows, so nothing here describes the whole organization.
L1_REACHABLE_REPOS = {
    "Cursor-Governance",
    "l9-constellation-topology",
    "l9-deploy",
    "l9-meta-injector",
    "l9-repo-template",
    "l9-state",
}
L1_SNAPSHOT = CAMPAIGN / "L1" / "evidence" / "snapshot-t0.json"


def test_l1_t0_counts_are_scoped_to_the_six_reachable_repos() -> None:
    snapshot = json.loads(L1_SNAPSHOT.read_text(encoding="utf-8"))
    reachable = {name for name, repo in snapshot["repos"].items() if repo["status"] == "OK"}
    assert reachable == L1_REACHABLE_REPOS
    repos = [snapshot["repos"][name] for name in sorted(reachable)]
    assert sum(len(r["open_prs"]) for r in repos) == 31
    assert sum(len(pr.get("red", [])) for r in repos for pr in r["open_prs"]) == 10
    assert sum(len(r["failed_default_runs"]) for r in repos) == 170
