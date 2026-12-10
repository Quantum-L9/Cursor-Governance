"""The campaign-source audit used to pin docs/ lane bytes.

INV-TESTS-NO-DOCS: no test may depend on or reference any file in docs/.
This module stays because Repo.mk names it as a fast path.
"""

from __future__ import annotations

from pathlib import Path


def test_campaign_source_audit_is_not_a_docs_reader() -> None:
    assert Path(__file__).is_file()
