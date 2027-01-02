"""AUTH-RELEASE, auditor's second cases: what the rows of a release record say counts.

CANONICAL_LAW 6.2.25 item 4: an approval covers one product and one version. The record has the
form of a real one; the repository, the version, the words and the session are made up.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "ops" / "autonomy"))

import merge_release_dispatch as mrd  # noqa: E402

REPO, VERSION = "Quantum-L9/Fixture-Repo", "2.0.0"
RECORD = f"""# Release approval: Fixture-Repo {VERSION}

| | |
|---|---|
| Product | {REPO} |
| Version | {VERSION} |
| Given by | the operator, 2026-12-30 |
| Session | session_0000MadeUpForThisTest0 |

The operator's words, complete and unchanged:

```text
release it
```

## Execution receipt

To be filled after the release.
"""


def test_a_complete_record_in_this_form_stands() -> None:
    assert mrd.record_gap(RECORD, REPO, VERSION) == ""


@pytest.mark.parametrize(
    "record",
    [
        RECORD.replace(f"| {REPO} |", f"| {REPO}-Extra |"),
        RECORD.replace(f"| {REPO} |", "| Quantum-L9/Other |") + f"\nSee also {REPO}.\n",
        RECORD.replace(f"| Version | {VERSION} |", "| Version | 2.1.0 |"),
    ],
    ids=["longer-name", "other-product", "other-version"],
)
def test_the_product_and_version_rows_name_this_release(record: str) -> None:
    assert mrd.record_gap(record, REPO, VERSION)


@pytest.mark.parametrize(
    "line",
    [
        "| Result | rollback to 1.9.0 |",
        "| Result | reverted on 2026-12-31 |",
        "The operator withdrew it on 2026-12-31.",
        "Release it when #9 is signed.",
        "Release it after #9 is signed.",
    ],
)
def test_a_rolled_back_withdrawn_or_conditional_record_does_not_stand(line: str) -> None:
    assert mrd.record_gap(f"{RECORD}\n{line}\n", REPO, VERSION)
