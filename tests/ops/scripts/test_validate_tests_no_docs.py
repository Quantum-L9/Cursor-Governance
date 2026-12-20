"""INV-TESTS-NO-DOCS: no test resolves a path under this repository's docs/."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "scripts"))

import validate_tests_no_docs as v  # noqa: E402


def test_this_checkout_has_no_docs_dependency() -> None:
    assert v.collect_defects(ROOT) == []
    assert v.main(["--root", str(ROOT)]) == 0


def test_a_checkout_root_join_into_docs_fails(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_reads.py").write_text(
        "from pathlib import Path\n"
        "ROOT = Path(__file__).resolve().parents[1]\n"
        'DOC = ROOT / "docs" / "NOTE.md"\n',
        encoding="utf-8",
    )
    defects = v.collect_defects(tmp_path)
    assert len(defects) == 1
    assert defects[0].startswith("tests/test_reads.py:")
    assert v.main(["--root", str(tmp_path)]) == 1


def test_publication_path_scans_only_changed_tests(tmp_path: Path, monkeypatch) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_clean.py").write_text(
        "def test_ok() -> None:\n    assert True\n", encoding="utf-8"
    )
    (tests / "test_reads.py").write_text(
        "from pathlib import Path\n"
        "ROOT = Path(__file__).resolve().parents[1]\n"
        'DOC = ROOT / "docs" / "NOTE.md"\n',
        encoding="utf-8",
    )
    changed = tmp_path / "changed.txt"
    changed.write_text("tests/test_clean.py\n", encoding="utf-8")
    monkeypatch.setenv("L9_PRECOMMIT_CHANGED_FILE", str(changed))
    assert v.main(["--root", str(tmp_path)]) == 0
    changed.write_text("tests/test_reads.py\n", encoding="utf-8")
    assert v.main(["--root", str(tmp_path)]) == 1


def test_publication_path_parses_only_python_like_the_full_scan(
    tmp_path: Path, monkeypatch
) -> None:
    """A changed non-Python file under tests/ is not parsed as Python (the full
    scan globs only *.py); a changed .py test that resolves docs/ still fails."""
    tests = tmp_path / "tests" / "fixtures"
    tests.mkdir(parents=True)
    (tests / "tags.txt").write_text("v1.0.0\nv2.0.0\n", encoding="utf-8")
    (tests / "collect.sh").write_text("#!/usr/bin/env bash\necho 'it''s\n", encoding="utf-8")
    (tests / "driver.js").write_text('const x = `a`;\nconsole.log("docs/x");\n', encoding="utf-8")
    (tests / "test_notes.txt").write_text("not python: (\n", encoding="utf-8")
    (tests / "test_reads.py").write_text(
        "from pathlib import Path\n"
        "ROOT = Path(__file__).resolve().parents[2]\n"
        'DOC = ROOT / "docs" / "NOTE.md"\n',
        encoding="utf-8",
    )
    changed = tmp_path / "changed.txt"
    changed.write_text(
        "tests/fixtures/tags.txt\ntests/fixtures/collect.sh\n"
        "tests/fixtures/driver.js\ntests/fixtures/test_notes.txt\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("L9_PRECOMMIT_CHANGED_FILE", str(changed))
    assert v.collect_changed_defects(tmp_path, changed.read_text().split()) == []
    assert v.main(["--root", str(tmp_path)]) == 0
    changed.write_text(changed.read_text() + "tests/fixtures/test_reads.py\n", encoding="utf-8")
    defects = v.collect_changed_defects(tmp_path, changed.read_text().split())
    assert len(defects) == 1
    assert defects[0].startswith("tests/fixtures/test_reads.py:")
    assert v.main(["--root", str(tmp_path)]) == 1


def test_an_undecodable_test_is_reported_not_raised(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "bin.py").write_bytes(b"\xff\xfe\x00bad")
    for defects in (
        v.collect_defects(tmp_path),
        v.collect_changed_defects(tmp_path, ["tests/bin.py"]),
    ):
        assert len(defects) == 1
        assert defects[0].startswith("tests/bin.py: unreadable (")
    assert v.main(["--root", str(tmp_path)]) == 1


def test_publication_path_fails_closed_on_an_empty_changed_list(
    tmp_path: Path, monkeypatch
) -> None:
    changed = tmp_path / "changed.txt"
    changed.write_text("", encoding="utf-8")
    monkeypatch.setenv("L9_PRECOMMIT_CHANGED_FILE", str(changed))
    assert v.main(["--root", str(tmp_path)]) == 2


def test_full_verification_still_scans_every_test(tmp_path: Path, monkeypatch) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_reads.py").write_text(
        "from pathlib import Path\n"
        "ROOT = Path(__file__).resolve().parents[1]\n"
        'DOC = ROOT / "docs" / "NOTE.md"\n',
        encoding="utf-8",
    )
    monkeypatch.delenv("L9_PRECOMMIT_CHANGED_FILE", raising=False)
    assert v.main(["--root", str(tmp_path)]) == 1


def test_a_temporary_docs_tree_is_not_this_repository(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_tmp.py").write_text(
        "def test_ok(tmp_path):\n"
        '    note = tmp_path / "docs" / "NOTE.md"\n'
        "    note.parent.mkdir()\n"
        '    note.write_text("x")\n'
        '    assert "docs/b.md"\n',
        encoding="utf-8",
    )
    assert v.collect_defects(tmp_path) == []
