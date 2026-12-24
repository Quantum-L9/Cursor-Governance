"""FP-4 (MC-A332): the shared intelligence index and its reader."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "intelligence_index.py"


def _load():
    spec = importlib.util.spec_from_file_location("intelligence_index", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["intelligence_index"] = module
    spec.loader.exec_module(module)
    return module


ii = _load()

DELTA = """\
title: test delta
grants_permission: false
signals:
- id: repo:topic:first
  classification: changed_dependency_state
  observed_facts:
  - First fact.
- id: repo:topic:second
  classification: intelligence_quality_change
  observed_facts: []
"""

BRIEF = """\
# Daily Executive Intelligence Brief
A. Bottom Line
Something happened.
## Decision desk
"""


@pytest.fixture
def contract_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(ii, "LEGACY_SOURCES", ())
    day = tmp_path / "docs/progress-reports/2026-12-16"
    day.mkdir(parents=True)
    (day / "executive-brief.md").write_text(BRIEF, encoding="utf-8")
    (day / "cto-delta.yaml").write_text(DELTA, encoding="utf-8")
    older = tmp_path / "docs/progress-reports/2026-12-15"
    older.mkdir()
    (older / "executive-brief.md").write_text("# Older\n", encoding="utf-8")
    return tmp_path


def test_a_missing_legacy_source_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A source the index names but the tree lacks is UNKNOWN, never silently dropped."""
    monkeypatch.setattr(ii, "LEGACY_SOURCES", (("2026-12-07", "brief", "gone/brief.md"),))
    assert ii.main(["build", "--root", str(tmp_path)]) == 2
    assert "INTEL UNKNOWN" in capsys.readouterr().out


def test_blob_sha_is_the_git_object_id() -> None:
    # `printf 'hello\n' | git hash-object --stdin`
    assert ii.blob_sha(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"


def test_contract_path_briefs_and_deltas_are_indexed(contract_root: Path) -> None:
    index = ii.build(contract_root)
    assert index["schema"] == "l9.intelligence-index/v1"
    assert index["grants_permission"] is False
    by_key = {(e["date"], e["kind"]): e for e in index["entries"]}
    delta = by_key[("2026-12-16", "delta")]
    assert delta["path"] == "docs/progress-reports/2026-12-16/cto-delta.yaml"
    assert delta["finding_ids"] == "stable"
    assert [f["id"] for f in delta["findings"]] == ["repo:topic:first", "repo:topic:second"]
    assert delta["findings"][0]["summary"] == "First fact."
    brief = by_key[("2026-12-16", "brief")]
    assert brief["finding_ids"] == "none_in_source"
    assert brief["findings"] == []
    assert brief["sections"] == [
        "Daily Executive Intelligence Brief",
        "A. Bottom Line",
        "Decision desk",
    ]
    assert brief["blob_sha"] == ii.blob_sha(BRIEF.encode("utf-8"))


def test_latest_prints_only_the_newest_date_with_finding_ids(
    contract_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert ii.main(["build", "--root", str(contract_root)]) == 0
    capsys.readouterr()
    assert ii.main(["latest", "--root", str(contract_root)]) == 0
    out = capsys.readouterr().out
    assert "INTEL 2026-12-16 delta" in out and "INTEL 2026-12-16 brief" in out
    assert "2026-12-15" not in out
    assert "FINDING repo:topic:first [changed_dependency_state]" in out


def test_check_reports_a_stale_index(
    contract_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert ii.main(["build", "--root", str(contract_root)]) == 0
    (contract_root / "docs/progress-reports/2026-12-16/executive-brief.md").write_text(
        "# Changed\n", encoding="utf-8"
    )
    capsys.readouterr()
    assert ii.main(["check", "--root", str(contract_root)]) == 1
    assert "STALE" in capsys.readouterr().out


def test_a_signal_without_an_id_fails_closed(
    contract_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (contract_root / "docs/progress-reports/2026-12-16/cto-delta.yaml").write_text(
        "signals:\n- classification: x\n", encoding="utf-8"
    )
    assert ii.main(["build", "--root", str(contract_root)]) == 2
    assert "INTEL UNKNOWN" in capsys.readouterr().out


def test_latest_on_an_empty_index_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / ii.INDEX_REL
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps({"schema": ii.SCHEMA, "entries": []}), encoding="utf-8")
    assert ii.main(["latest", "--root", str(tmp_path)]) == 0
    assert "INTEL none" in capsys.readouterr().out


def test_the_tool_reads_the_index_where_it_is_committed() -> None:
    """A docs filing moved the index once and every reader went blind (#2241, fixed #2341)."""
    committed = ROOT / ii.INDEX_REL
    assert committed.is_file(), f"{ii.INDEX_REL} is not committed; update INDEX_REL with the move"
    assert json.loads(committed.read_text(encoding="utf-8"))["schema"] == ii.SCHEMA
    assert (committed.parent / "INTELLIGENCE_INDEX.md").is_file()
