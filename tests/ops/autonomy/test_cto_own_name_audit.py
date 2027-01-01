"""OWN-NAME audit: the count of writers says nothing false about what it could not see.

F2570-1: a record that State did not answer for is not listed as covered with "no writes".
F2570-2: State keeps no event for a claim, a renewal, a release or an acknowledgement, so the
count holds none of them, and its text says so.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_cto_own_name import (  # noqa: E402
    SINCE,
    _two_names,
    cli,
    state,
    store,
)

__all__ = ["cli", "state", "store"]


def test_a_record_that_was_not_read_is_not_covered_with_no_writes(
    cli: Any,  # noqa: F811
    store: Any,  # noqa: F811
    state: Any,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import session_state
    import session_succession

    _two_names(store, state)
    store.put(session_succession.index_scope(SINCE), "s-1", "session", {"a": 1}, label="one")
    unread = session_state.scope("s-1")
    answer = state._events
    monkeypatch.setattr(
        state,
        "_events",
        lambda r: state._problem("SCOPE_FORBIDDEN", r) if r["scope_ref"] == unread else answer(r),
    )
    lines = cli("state-writers", "--since", SINCE.isoformat()).splitlines()
    assert [line for line in lines if unread in line and "not read" in line]
    assert [line for line in lines if unread in line and "no writes" in line] == []


def test_the_text_names_the_mutations_that_have_no_event(
    cli: Any,  # noqa: F811
    store: Any,  # noqa: F811
    state: Any,  # noqa: F811
) -> None:
    _two_names(store, state)
    text = cli("state-writers", "--since", SINCE.isoformat()).lower()
    assert "claim" in text and "acknowledg" in text
