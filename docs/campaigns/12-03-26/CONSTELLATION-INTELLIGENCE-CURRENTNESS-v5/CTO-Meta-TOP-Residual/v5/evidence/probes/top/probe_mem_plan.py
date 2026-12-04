"""Probe: does Memory (read-only checkout) accept the TOP plan bundle produced by the CLI?"""

import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])  # Memory src
from l9_graphite_memory.ingestion import topology_publication as tp  # noqa: E402

plan_root = Path(sys.argv[2])
bundle = tp.load_verified_bundle(plan_root)
print("bundle verified; documents:", sorted(bundle.documents))
try:
    plan = tp.load_publication_plan(bundle)
    print("ACCEPTED plan_version", plan.plan_version)
except Exception as exc:  # report the exact refusal
    print("REFUSED", type(exc).__name__, str(exc)[:400])
