"""CG#1699 (session friction ``cto-grants-brief-digest-required``), CG side only.

Lane AUDITOR-CONVERGE, campaign FACTORY-RELIABILITY-01 (CTO ANSWER M-FR01-003): the
per-repository ``cto-grants.json`` files belong to those repositories' owners; this repository
owns the schema and the validator. Two defects kept the owners from publishing a valid file:

1. ``validate_cto_grants.py --root <other checkout>`` read the schema and the binding gate from
   ``<root>``, so in any repository but this one it failed on an unreadable schema.
2. ``brief_sha256`` was required but never defined precisely, and nothing produced it: a CTO
   that kept no digest could not write a valid ``auditors`` entry. It is now defined as the
   ``brief.sha256`` ``cto_mode.py launch-spec`` prints (sha256 of the brief file's bytes), and
   ``--auditor-entry`` computes it. The schema keeps it required; nothing is weakened.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[3]
VALIDATOR = ROOT / "ops" / "scripts" / "validate_cto_grants.py"
SCHEMA = ROOT / "governance" / "cto-mode" / "schemas" / "cto-grants.schema.json"
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402

AUDITOR = "session_01AuditorPortable"
CTO = "session_01CtoPortable"
AUTHOR = "Claude <noreply@anthropic.com>"


def _run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *args],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=cwd,
    )


def _other_repo(tmp_path: Path, document: dict) -> Path:
    """A checkout of another repository: grant files only, no schema, no gate."""
    other = tmp_path / "l9-ci-core"
    campaign = other / "docs" / "campaigns" / document["campaign"]
    campaign.mkdir(parents=True)
    (campaign / "cto-grants.json").write_text(json.dumps(document), encoding="utf-8")
    return other


def _entry(brief_sha256: str) -> dict[str, str]:
    return {"session": AUDITOR, "cto_session": CTO, "author": AUTHOR, "brief_sha256": brief_sha256}


def _document(campaign: str, *auditors: dict[str, str]) -> dict:
    return {
        "schema": "l9.cto-grants/v1",
        "campaign": campaign,
        "grants": [],
        "auditors": [*auditors],
    }


def test_a_valid_file_in_another_repository_validates(tmp_path: Path) -> None:
    other = _other_repo(tmp_path, _document("ci-core-pec-2026-12", _entry("a" * 64)))
    done = _run("--root", str(other), cwd=tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "PASS" in done.stdout


def test_an_invalid_file_in_another_repository_still_fails_loudly(tmp_path: Path) -> None:
    other = _other_repo(tmp_path, _document("ci-core-pec-2026-12", _entry("nothex")))
    done = _run("--root", str(other), cwd=tmp_path)
    assert done.returncode == 1
    assert "schema" in done.stdout and "unreadable schema" not in done.stdout


def test_another_repository_with_no_grant_file_is_not_a_pass(tmp_path: Path) -> None:
    """Empty discovery is not evidence (rules/45): a repository with no file fails."""
    other = tmp_path / "l9-sdk"
    other.mkdir()
    done = _run("--root", str(other), cwd=tmp_path)
    assert done.returncode == 1
    assert "no docs/campaigns/*/cto-grants.json" in done.stdout


def test_this_repository_still_validates() -> None:
    done = _run("--root", str(ROOT))
    assert done.returncode == 0, done.stdout + done.stderr


def test_auditor_entry_computes_the_launch_spec_brief_digest(tmp_path: Path) -> None:
    brief = tmp_path / "AUDITOR.md"
    brief.write_bytes(b"# Audit lane X\nBrief-Kind: auditor\n\xe2\x80\x94 bytes, not text\n")
    done = _run(
        "--auditor-entry",
        "--session",
        AUDITOR,
        "--cto-session",
        CTO,
        "--author",
        AUTHOR,
        "--brief",
        str(brief),
    )
    assert done.returncode == 0, done.stdout + done.stderr
    entry = json.loads(done.stdout)
    assert entry == _entry(hashlib.sha256(brief.read_bytes()).hexdigest())
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.validate(_document("c", entry), schema)
    assert gate._valid_grant_document(_document("c", entry), "c")


@pytest.mark.parametrize(
    ("args", "reason"),
    [
        (["--session", AUDITOR, "--cto-session", CTO, "--author", AUTHOR], "--brief"),
        (["--session", CTO, "--cto-session", CTO, "--author", AUTHOR, "--brief", "{brief}"], "own"),
        (
            ["--session", "nope", "--cto-session", CTO, "--author", AUTHOR, "--brief", "{brief}"],
            "session",
        ),
        (
            [
                "--session",
                AUDITOR,
                "--cto-session",
                CTO,
                "--author",
                AUTHOR,
                "--brief",
                "{missing}",
            ],
            "brief",
        ),
    ],
    ids=["no-brief", "own-cto", "bad-session", "unreadable-brief"],
)
def test_auditor_entry_refuses_what_the_gate_would_refuse(
    tmp_path: Path, args: list[str], reason: str
) -> None:
    brief = tmp_path / "AUDITOR.md"
    brief.write_text("Brief-Kind: auditor\n", encoding="utf-8")
    argv = [a.format(brief=brief, missing=tmp_path / "missing.md") for a in args]
    done = _run("--auditor-entry", *argv)
    assert done.returncode == 2, done.stdout + done.stderr
    assert reason in json.loads(done.stdout)["error"]


def test_the_schema_defines_what_brief_sha256_hashes_and_keeps_it_required() -> None:
    auditor = json.loads(SCHEMA.read_text(encoding="utf-8"))["$defs"]["auditor"]
    assert "brief_sha256" in auditor["required"]
    assert auditor["properties"]["brief_sha256"]["pattern"] == "^[0-9a-f]{64}$"
    description = auditor["properties"]["brief_sha256"]["description"]
    assert "launch-spec" in description and "--auditor-entry" in description
