"""Auditor finding RECON-1 on #2150: episode assembly counts unvalidated inputs as triggers.

``strategic_reconcile.py episode --trigger FILE`` reads each file as JSON and reports
``trigger_sources_accepted: len(triggers)`` whatever the file holds, so a file that is not a
``trigger`` output (no ``trigger_source``, or not even an object) is reported accepted and
``NO_TRIGGER_SOURCES`` is suppressed. Unverified input must stay explicit, never counted as
accepted evidence (L9-UNKNOWN-001; l9.contract/evidence-and-receipt@1 claim scope).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
MODULE = REPO / "ops" / "autonomy" / "strategic_reconcile.py"


def _module() -> Any:
    spec = importlib.util.spec_from_file_location("aud2_strategic_reconcile", MODULE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_inputs_that_are_not_trigger_sources_are_not_counted_as_accepted() -> None:
    verdict = _module().episode_refusal(None, [{"not": "a trigger"}, [1, 2]])
    assert verdict["status"] == "REFUSED"
    assert verdict["trigger_sources_accepted"] == 0, verdict
    assert "NO_TRIGGER_SOURCES" in verdict["reasons"], verdict
