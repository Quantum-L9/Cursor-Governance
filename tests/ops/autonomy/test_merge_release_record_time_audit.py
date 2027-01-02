"""AUTH-RELEASE, auditor's third case: a record that gives its date as a point in time.

CANONICAL_LAW 6.2.25 item 2 asks for the date. Real records give it as a UTC time. The
repository, the version, the words and the session are made up.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "ops" / "autonomy"))

import merge_release_dispatch as mrd  # noqa: E402

REPO, VERSION = "Quantum-L9/Fixture-Repo", "2.0.0"


@pytest.mark.parametrize(
    "time", ["2026-12-30", "2026-12-30 03:01 UTC", "2026-12-30T03:01Z", "2026-12-30T03:01:03.359Z"]
)
def test_the_date_counts_however_exact_the_time_is(time: str) -> None:
    record = f"""| Product | {REPO} |
| Version | {VERSION} |
| Given by | the operator, typed in chat |
| Time | {time} |
| Session | session_0000MadeUpForThisTest0 |

The operator's words, complete and unchanged:

```text
release it
```
"""
    assert mrd.record_gap(record, REPO, VERSION) == ""
