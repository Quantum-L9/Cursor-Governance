"""Auditor test for GATE-FX-2 (#1674): the ff-only exemption is judged on what it merges.

Spec item 2: allow a CTO's ``git merge --ff-only origin/main`` in its own clean clone "by
effect": a fast-forward to the integration branch writes only what is already merged on
origin/main. ``cto_ff_sync`` checks that ``refs/remotes/origin/main`` exists, but git resolves
the word ``origin/main`` through ``refs/heads/origin/main`` (and ``refs/tags/origin/main``)
before ``refs/remotes/origin/main``. With a local branch of that name, the allowed command
fast-forwards to whatever that branch holds: code that is not on origin/main.

It reuses the lane suite's fixtures by loading its module.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "_gate_fx_2_lane_for_audit", Path(__file__).with_name("test_gate_fx_2.py")
)
assert _spec and _spec.loader
_LANE = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _LANE
_spec.loader.exec_module(_LANE)

clones = _LANE.clones


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, PR #1674 @2d31ea7d)
@pytest.mark.parametrize("namespace", ["refs/heads", "refs/tags"])
def test_audit_the_ff_sync_is_refused_when_origin_main_names_a_local_ref(
    clones: tuple[Path, Path], namespace: str
) -> None:
    own, _other = clones
    git = _LANE._git
    # A commit that is not on origin/main, reachable as `origin/main` through a local ref.
    tree = git(own, "rev-parse", "origin/main^{tree}").strip()
    parent = git(own, "rev-parse", "HEAD").strip()
    foreign = subprocess.run(
        ["git", "-C", str(own), "commit-tree", tree, "-p", parent, "-m", "not on origin/main"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    git(own, "update-ref", f"{namespace}/origin/main", foreign)
    resolved = git(own, "rev-parse", "origin/main").strip()
    assert resolved == foreign, "git resolves origin/main through the local ref"
    assert resolved != git(own, "rev-parse", "refs/remotes/origin/main").strip()
    decision = _LANE._bash("git merge --ff-only origin/main", own)
    assert not decision.allow, (
        f"the ff-only exemption allowed a fast-forward to {namespace}/origin/main, "
        "which is not origin/main"
    )


# AUDITOR-SECTION-END
