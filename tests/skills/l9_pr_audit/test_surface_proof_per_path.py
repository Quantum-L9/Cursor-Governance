"""PRAUDIT-SURF regression: implementation-surface proof is matched per path.

AUD2 at dfe5daf5: a finding with implementation_surfaces ["src/a.py", "src/b.py"] whose only
record was about src/b.py finalized, and src/a.py was certified by E-F-2-1-1, a record about
src/b.py. A surface is certified only by a record about that exact path that declares
implementation_surface (references/semantic-lane.md).

The run-directory fixture comes from the sibling pipeline suite, loaded by path (the repository
runs pytest with --import-mode=importlib).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "l9_pr_audit_pipeline_helpers_surf", Path(__file__).with_name("test_audit_pipeline.py")
)
assert _SPEC and _SPEC.loader
pipeline = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = pipeline
_SPEC.loader.exec_module(pipeline)

HEAD = pipeline.HEAD
run_dir = pipeline.run_dir  # the two-PR fixture, reused as-is


def set_finding(run_dir: Path, **changes: object) -> None:
    path = run_dir / "lanes" / "all.json"
    doc = json.loads(path.read_text())
    doc["findings"][0].update(changes)
    path.write_text(json.dumps(doc))


def record(path: str, fact: str) -> dict:
    return {**pipeline.evidence(f"{path}:1@{HEAD[2]}", fact), "path": path}


def test_surface_without_a_record_about_its_path_is_refused(run_dir: Path) -> None:
    set_finding(
        run_dir,
        implementation_surfaces=["src/a.py", "src/b.py"],
        evidence=[record("src/b.py", "signature changed")],
    )
    msg = pipeline.refused(run_dir)
    assert "['src/a.py']" in msg and "proving implementation_surface" in msg


def test_each_surface_is_certified_only_by_its_own_record(run_dir: Path) -> None:
    set_finding(
        run_dir,
        implementation_surfaces=["src/a.py", "src/b.py"],
        evidence=[
            record("src/b.py", "signature changed"),
            record("src/a.py", "caller of b() still passes no argument"),
        ],
    )
    audit = pipeline.assembled(run_dir)
    surface = next(s for s in audit["remediation_surface_index"] if s["finding_id"] == "F-2-1")
    cited = {r["path"]: r["evidence_ids"] for r in surface["surface_evidence"]}
    assert cited == {"src/a.py": ["E-F-2-1-2"], "src/b.py": ["E-F-2-1-1"]}
