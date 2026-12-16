"""Bind the peer autonomy runtime by its unique package name.

Two packages are named ``autonomy``: the repository-root W7 control plane
(``autonomy/``) and this Claude Code bounded-concurrency runtime. The bare name
belongs to the root package. These tests import this runtime as
``peer_execution.autonomy`` so that a single pytest run collecting both trees
resolves each import to one package, whatever the collection order
(CG-AUTONOMY-COLLISION).

``peer_execution`` lives under ``environment/program-execution/``, which is not
itself a package, so that directory is APPENDED to ``sys.path`` -- never
inserted at the head, matching ``peer_execution.imports.pe_script`` -- and only
when absent.
"""

from __future__ import annotations

import sys
from pathlib import Path

_PROGRAM_EXECUTION = str(Path(__file__).resolve().parents[3])

if _PROGRAM_EXECUTION not in sys.path:
    sys.path.append(_PROGRAM_EXECUTION)
