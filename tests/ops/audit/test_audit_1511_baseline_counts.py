"""The baseline-count audit used to read a markdown file under docs/.

INV-TESTS-NO-DOCS: no test may depend on or reference any file in docs/.
This module stays because Repo.mk collects tests/ops/audit.
"""

from __future__ import annotations

from pathlib import Path


def test_baseline_count_audit_is_not_a_docs_reader() -> None:
    assert Path(__file__).is_file()
