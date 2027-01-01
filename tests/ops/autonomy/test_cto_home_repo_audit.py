"""HOME-REPO audit, F2572-1: a missing home record refuses, whatever the other repositories hold.

Rule 2 of the lane document: "A home record that is missing or cannot be read is unknown. The
launch gate refuses then". A record elsewhere that names no HOLD does not answer for the home
record, which is the one place where this code sets a HOLD.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "_cto_home_repo_audited", Path(__file__).with_name("test_cto_home_repo.py")
)
assert _SPEC and _SPEC.loader
_home = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _home
_SPEC.loader.exec_module(_home)

built, rest, campaign, fresh = _home.built, _home.rest, _home.campaign, _home.fresh
ws, gh, gate_reads_the_double = _home.ws, _home.gh, _home.gate_reads_the_double


def test_a_lost_home_record_does_not_end_a_hold(
    campaign: Path, rest: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The other repository has the record of the earlier release, and that one names no HOLD."""
    assert _home._drop._cli(campaign, "hold") == 0
    assert _home._gate(campaign)[0] == "held"
    _home._forget(rest, _home.HOME)
    assert _home._gate(campaign)[0] == "unknown"
    assert _home._ready_hold(campaign, monkeypatch)[0].startswith("CAMPAIGN_HOLD_UNKNOWN")


def test_a_claim_elsewhere_is_not_the_home_record(
    fresh: Path, rest: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new campaign gets its home record before its first launch, also after a claim."""
    assert _home._gate(fresh)[0] == "unknown"
    assert _home._drop._register(rest, _home.OTHER) == 0
    assert _home._gate(fresh)[0] == "unknown"
    assert _home._ready_hold(fresh, monkeypatch)[0].startswith("CAMPAIGN_HOLD_UNKNOWN")
    assert _home._drop._cli(fresh, "decide", "push") == 0
    assert _home._gate(fresh) == ("clear", "")
