"""End-session is memory, not briefs (lane END-SESSION-MEMORY).

Operator, 2026-12-11, relayed by master M-DIR-CG-52 (verbatim): "EndSession should be a
memory thing no more briefs it was built to be that from the start just needs activating".

Covers: end-session and stand-down pass with zero brief files; the CTO findings and the
structured handoff items are built as atomic l9.agent_memory_write.v2 records and handed
to a writer (a fake one here); records reference, never supersede; and every rendered
CTO, child and auditor prompt is free of the brief requirement.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
sys.path.insert(0, str(AUTONOMY))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402
import session_debt  # noqa: E402
from test_session_debt import as_governance, make_clone, make_origin  # noqa: E402

SESSION = "session_EndSessionMemoryTest"
NAMESPACE = "cursor-governance"
CONTINUATION = "6f1c2b9e-4d2a-4b7e-9a1f-3c5d7e9f0a12"
RULING = (
    "EndSession should be a memory thing no more briefs it was built to be that from the "
    "start just needs activating"
)
#: The retired obligations, as the prompts used to state them.
RETIRED = (
    "publishes its 2 end-session briefs",
    "End-session writes three briefs",
    "Every CTO session gets a third end-session brief",
)
STAND_DOWN = "stand-down = memory close + clean ARCHIVE-CHECK"
FINDINGS: dict[str, Any] = {
    "run_outcome": ["four lanes merged; one held on an engine dependency"],
    "coordination_stalls": ["relay stalled an admission for 2.5 hours"],
    "waste": ["two sessions idled 40 minutes on a hosted memory timeout"],
    "ranked_changes": [
        {
            "change": "carry owner decisions as receipts",
            "files": ["governance/cto-mode/MODE.yaml", "commands/lcto.md"],
        }
    ],
}
#: Claude Code CLI host markers: the identity is derived from them, never configured.
CLAUDE_ENV = {"CLAUDE_CODE_ENTRYPOINT": "cli", "CLAUDECODE": "1"}


def _flat(text: str) -> str:
    return " ".join(text.split())


def _repo_brief(**sections: Any) -> dict[str, Any]:
    return {"pr_number": 42, "objective": "ship it", "status": "CI green", **sections}


def _records(**kw: Any) -> list[dict[str, Any]]:
    params: dict[str, Any] = {
        "namespace": NAMESPACE,
        "repository": "Quantum-L9/Cursor-Governance",
        "agent_id": "claude-code",
        "session_id": SESSION,
        "cto_mode": "lcto",
        "cto_findings": FINDINGS,
    }
    params.update(kw)
    brief = params.pop("repo_brief", _repo_brief())
    return session_debt.build_memory_records(brief, **params)


# --- records -------------------------------------------------------------------------


def test_cto_findings_become_insight_and_decision_records() -> None:
    records = _records()
    by_section = {next(t for t in r["tags"] if t.startswith("cto-brief:")): r for r in records}
    assert by_section["cto-brief:ranked_changes"]["memory_class"] == "decision"
    for key in ("run_outcome", "coordination_stalls", "waste"):
        assert by_section[f"cto-brief:{key}"]["memory_class"] == "insight"
    assert "governance/cto-mode/MODE.yaml" in by_section["cto-brief:ranked_changes"]["content"]


def test_every_record_is_a_valid_agent_write_payload_that_never_supersedes() -> None:
    agent_write = session_debt._memory_module("agent_write")
    records = _records(references=[CONTINUATION])
    assert records
    for record in records:
        assert agent_write.validate(record) == record
        assert "supersedes" not in record
        assert record["references"] == [CONTINUATION]
        assert record["namespace"] == NAMESPACE
        assert "agent:claude-code" in record["tags"]
        assert session_debt.END_SESSION_TAG in record["tags"]
        assert "\n" not in record["content"]


def test_a_non_cto_session_writes_only_handoff_records() -> None:
    brief = _repo_brief(
        not_completed=[{"item": "feat/x unpushed", "reason": "waiting on CI"}],
        decisions=[{"decision": "kept the gate fail-closed", "rationale": "L9-UNKNOWN-001"}],
    )
    records = _records(repo_brief=brief, cto_mode=None)
    classes = sorted(r["memory_class"] for r in records)
    assert classes == ["decision", "episodic"]
    assert not any(t.startswith("cto-brief:") for r in records for t in r["tags"])


def test_the_writer_receives_every_record_in_order() -> None:
    seen: list[dict[str, Any]] = []

    def fake_writer(payload: dict[str, Any]) -> dict[str, Any]:
        seen.append(payload)
        return {"status": "admitted", "receipt_id": f"r{len(seen)}"}

    records = _records()
    results = session_debt.write_memory_records(records, fake_writer)
    assert seen == records
    assert [r["receipt_id"] for r in results] == [f"r{i}" for i in range(1, len(records) + 1)]


# --- CLI: zero brief files -------------------------------------------------------------


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    work = make_clone(make_origin(tmp_path / "origin.git"), tmp_path / "work")
    as_governance(work)
    return work


def _mark_cto(workspace: Path) -> None:
    path = workspace / ".l9" / "cto-mode" / "session.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"schema": "l9.cto-mode-session/v1", "session_id": SESSION}), encoding="utf-8"
    )


def _handoff(root: Path, *extra: str, env: dict[str, str] | None = None) -> Any:
    return subprocess.run(
        [
            sys.executable,
            str(AUTONOMY / "session_debt.py"),
            "handoff",
            "--pr",
            "7",
            "--objective",
            "ship it",
            "--status",
            "CI running",
            "--session-id",
            SESSION,
            *extra,
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env={
            "PATH": "/usr/bin:/bin",
            "HOME": str(root),
            "L9_SESSION_DEBT_ROOTS": str(root),
            **(env or {}),
        },
    )


BRIEF_NAMES = {
    session_debt.REPOSITORY_BRIEF,
    session_debt.GOVERNANCE_BRIEF,
    session_debt.CTO_PROTOCOL_BRIEF,
}


def _brief_files(root: Path) -> list[Path]:
    return [p for p in root.rglob("*.md") if p.name in BRIEF_NAMES]


def test_cto_end_session_writes_memory_records_and_zero_brief_files(clone: Path) -> None:
    _mark_cto(clone)
    findings = clone / "cto-findings.json"
    findings.write_text(json.dumps(FINDINGS), encoding="utf-8")
    result = _handoff(
        clone,
        "--cto-brief-input",
        str(findings),
        "--memory-namespace",
        NAMESPACE,
        "--memory-reference",
        CONTINUATION,
        env=CLAUDE_ENV,
    )
    assert result.returncode == 0, result.stderr
    assert _brief_files(clone) == []
    document = json.loads((clone / session_debt.END_SESSION_RECORDS_REL).read_text("utf-8"))
    assert document["schema"] == session_debt.END_SESSION_RECORDS_SCHEMA
    assert document["tool"].endswith("memory_write_agent")
    classes = {r["memory_class"] for r in document["records"]}
    assert {"insight", "decision"} <= classes
    assert all("supersedes" not in r for r in document["records"])
    assert all(r["references"] == [CONTINUATION] for r in document["records"])


def test_end_session_without_identity_still_passes_with_zero_briefs(clone: Path) -> None:
    result = _handoff(clone, "--memory-namespace", NAMESPACE)
    assert result.returncode == 0, result.stderr
    assert "NOT WRITTEN" in result.stderr
    assert _brief_files(clone) == []
    assert not (clone / session_debt.END_SESSION_RECORDS_REL).exists()


def test_briefs_root_stays_an_explicit_opt_in(clone: Path) -> None:
    root = clone / "briefs"
    result = _handoff(clone, "--briefs-root", str(root), "--no-memory-records")
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in (root / SESSION).iterdir()) == [
        session_debt.REPOSITORY_BRIEF,
        session_debt.GOVERNANCE_BRIEF,
    ]


# --- prompts and contracts ---------------------------------------------------------------


def _surfaces() -> dict[str, str]:
    contract = cto_mode.load_contract()
    invariants = contract["operating_protocol"]["invariants"]
    return {
        "master": _flat("\n".join(f"{k}: {v}" for k, v in invariants.items())),
        "reporting": _flat(projection_mode.render_reporting_cto_prompt(contract, "session_m")),
        "pec": _flat(
            cto_mode.render_lcto_pec_prompt(cto_mode.load_lcto_pec_contract(), "session_m")
        ),
        "child": _flat(str(contract["operating_protocol"]["child_system_prompt"])),
        "auditor": _flat(str(contract["operating_protocol"]["auditor_system_prompt"])),
        "lcto_md": _flat((REPO / "commands" / "lcto.md").read_text(encoding="utf-8")),
        "lcto_pec_md": _flat((REPO / "commands" / "lcto-pec.md").read_text(encoding="utf-8")),
        "end_session_md": _flat((REPO / "commands" / "end-session.md").read_text(encoding="utf-8")),
        "end_session_skill": _flat(
            (REPO / "skills" / "l9-end-session" / "SKILL.md").read_text(encoding="utf-8")
        ),
    }


@pytest.mark.parametrize("surface", sorted(_surfaces()))
def test_no_prompt_or_contract_requires_a_brief(surface: str) -> None:
    text = _surfaces()[surface]
    present = [phrase for phrase in RETIRED if _flat(phrase) in text]
    assert not present, f"{surface} still requires a brief: {present}"


@pytest.mark.parametrize("surface", ["master", "reporting", "pec", "lcto_md", "lcto_pec_md"])
def test_stand_down_is_memory_close_plus_clean_archive_check(surface: str) -> None:
    assert STAND_DOWN in _surfaces()[surface]


@pytest.mark.parametrize(
    "surface", ["master", "lcto_md", "lcto_pec_md", "end_session_md", "end_session_skill"]
)
def test_the_ruling_is_cited_verbatim(surface: str) -> None:
    assert _flat(RULING) in _surfaces()[surface]


def test_the_contract_records_the_retirement_as_an_invariant() -> None:
    invariants = cto_mode.load_contract()["operating_protocol"]["invariants"]
    text = _flat(str(invariants["end_session_is_memory"]))
    assert "M-DIR-CG-52" in text
    assert _flat(RULING) in text
    assert "references, never supersedes" in text
    assert STAND_DOWN in text
