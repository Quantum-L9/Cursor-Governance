"""The switch over automatic Memory I/O after a publication (CANONICAL_LAW MEMORY_ON_V1).

Read by the two Stop hooks that act on a publication: ``memory_writeback.py`` (the
post-publish close and the hosted relay drain) and ``governance_handoff_writeback.py``. On
unless it is exactly ``0``. The publication itself writes nothing to Memory: its facts are the
session's State record (CG-CAMPAIGN-BINDING-CLOSURE-01).
"""

from __future__ import annotations

import os

WRITES_SWITCH = "L9_MEMORY_PR_PUBLISH_WRITES"


def writes_enabled() -> bool:
    return os.environ.get(WRITES_SWITCH, "").strip() != "0"
