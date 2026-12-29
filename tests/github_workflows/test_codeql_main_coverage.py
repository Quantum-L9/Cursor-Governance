"""``main`` keeps a nightly CodeQL scan at least as wide as the push scan was.

``codeql.yml`` ran the default suite on every push to ``main`` (122 runs in the
seven days to 2026-12-29, about 6 billed minutes each). It is now on demand
only. That is sound only while ``codeql-nightly.yml`` analyses ``main`` every
night with the same languages, a suite that contains the default one, and no
extra ignored path. These tests hold that, and hold the removed triggers, so
neither side moves alone.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
CODEQL = ROOT / ".github" / "codeql"
REUSABLE = re.compile(
    r"^Quantum-L9/Cursor-Governance/\.github/workflows/codeql-reusable\.yml@([0-9a-f]{40})$"
)


def _load(path: Path) -> dict:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(document, dict), path
    return document


def _triggers(name: str) -> dict:
    # PyYAML reads the bare key ``on`` as the boolean True.
    triggers = _load(WORKFLOWS / name)[True]
    assert isinstance(triggers, dict), triggers
    return triggers


def _caller_job(name: str) -> dict:
    jobs = _load(WORKFLOWS / name)["jobs"]
    assert list(jobs) == ["codeql"], jobs
    return jobs["codeql"]


def _reusable_ref(name: str) -> str:
    match = REUSABLE.match(_caller_job(name)["uses"])
    assert match, f"{name} must call codeql-reusable.yml at a full commit SHA"
    return match.group(1)


def test_the_default_suite_scan_runs_on_demand_only() -> None:
    assert set(_triggers("codeql.yml")) == {"workflow_dispatch"}, (
        "codeql.yml runs on demand only: pull requests are Core's (CI-DEDUP-CG) "
        "and main is the nightly's. A push trigger brings back about 6 billed "
        "minutes per merge."
    )


def test_main_is_scanned_every_night() -> None:
    triggers = _triggers("codeql-nightly.yml")
    assert "pull_request" not in triggers
    crons = [entry["cron"] for entry in triggers["schedule"]]
    assert len(crons) == 1, crons
    minute, hour, day, month, weekday = crons[0].split()
    assert minute.isdigit() and hour.isdigit(), "one fixed time a day"
    assert (day, month, weekday) == ("*", "*", "*"), (
        "the nightly is the repository's own scan of main; it must run every day"
    )


def test_the_nightly_can_upload_its_results() -> None:
    for scope in (_load(WORKFLOWS / "codeql-nightly.yml"), _caller_job("codeql-nightly.yml")):
        assert scope["permissions"]["security-events"] == "write"
        assert scope["permissions"]["contents"] == "read"


def test_the_nightly_analyses_the_same_languages_as_the_on_demand_scan() -> None:
    # Languages come from the reusable workflow's detect job, so the same pin
    # means the same language matrix for the same tree.
    assert _reusable_ref("codeql-nightly.yml") == _reusable_ref("codeql.yml")
    text = (WORKFLOWS / "codeql-reusable.yml").read_text(encoding="utf-8")
    assert '"Python": "python"' in text
    assert '"JavaScript": "javascript-typescript"' in text
    assert '"TypeScript": "javascript-typescript"' in text
    assert "github/codeql-action/analyze@" in text


def test_the_nightly_suite_contains_the_default_suite() -> None:
    job = _caller_job("codeql-nightly.yml")
    assert job["with"]["config-file"] == "./.github/codeql/codeql-config-nightly.yml"
    nightly = _load(CODEQL / "codeql-config-nightly.yml")
    assert nightly["queries"] == [{"uses": "security-extended"}], (
        "security-extended contains the default suite; a narrower or filtered "
        "suite would let main lose queries the push scan ran"
    )
    assert "query-filters" not in nightly, (
        "an exclusion narrows the nightly below the default suite"
    )
    default = _load(CODEQL / "codeql-config.yml")
    assert "queries" not in default and "query-filters" not in default


def test_the_nightly_ignores_no_path_the_default_scan_analysed() -> None:
    nightly = set(_load(CODEQL / "codeql-config-nightly.yml").get("paths-ignore", []))
    default = set(_load(CODEQL / "codeql-config.yml").get("paths-ignore", []))
    assert nightly <= default, sorted(nightly - default)
    assert "paths" not in _load(CODEQL / "codeql-config-nightly.yml"), (
        "a paths allow-list would stop the nightly reading the whole tree"
    )
