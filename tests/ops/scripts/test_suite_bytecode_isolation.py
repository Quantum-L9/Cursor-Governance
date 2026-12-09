"""Root pytest must not leave bytecode inside skill packs (NIGHTLY-FIX, CG-PYCACHE-RESIDUE).

The Core nightly full suite (l9-ci-core run 48038205167) runs this repository's
suites in order: repo-root pytest first, skill-contracts later. Tests in the root
suite import and execute ``skills/l9-pr-audit/scripts`` modules. With bytecode
writing on, they left ``skills/l9-pr-audit/scripts/__pycache__`` behind, and the
pack's own ``self_test.py`` refuses to validate a tree with bytecode residue, so
skill-contracts failed.

Two guards:

* contract: every suite that collects or runs code under ``skills/`` sets
  ``PYTHONDONTWRITEBYTECODE=1`` (the runner applies suite env to the pytest
  process and to every subprocess it spawns);
* behaviour: collecting the root tests that load pack scripts at import time
  writes no bytecode into the pack even when the interpreter would otherwise
  write it (a raw ``pytest`` run outside the runner).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CONTRACT = REPO / "ops/config/python-contract.json"
PACK = REPO / "skills/l9-pr-audit"

# Root test modules that load l9-pr-audit scripts at import (collection) time.
PACK_LOADERS = (
    "tests/skills/l9_pr_audit/test_swarm_auditor_profile.py",
    "tests/ops/autonomy/test_w1_commissioning.py",
)


def _covers_skills(owned_path: str) -> bool:
    normalized = owned_path.strip("/")
    return normalized in {"", "."} or normalized == "skills" or normalized.startswith("skills/")


def test_every_suite_over_skills_disables_bytecode() -> None:
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    offenders = [
        suite["id"]
        for suite in contract["suites"]
        if any(_covers_skills(path) for path in suite["owned_paths"])
        and suite["env"].get("PYTHONDONTWRITEBYTECODE") != "1"
    ]
    assert not offenders, (
        "suites that run code under skills/ must set PYTHONDONTWRITEBYTECODE=1, or they leave "
        f"__pycache__ that skill self-tests reject: {offenders}"
    )


def _residue() -> set[Path]:
    return {p for p in PACK.rglob("*") if p.suffix == ".pyc" or p.name == "__pycache__"}


def test_collecting_pack_loaders_writes_no_bytecode_into_the_pack() -> None:
    before = _residue()
    env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
    env.pop("PYTHONPYCACHEPREFIX", None)
    env["PYTHONPATH"] = str(REPO)
    done = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "-p",
            "no:cacheprovider",
            "-o",
            "addopts=",
            *PACK_LOADERS,
        ],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    leaked = _residue() - before
    # Remove only what this probe created, so a failure here cannot poison later suites.
    for path in sorted(leaked, key=lambda p: len(p.parts), reverse=True):
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink(missing_ok=True)
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    assert not leaked, "collection wrote bytecode into the pack: " + ", ".join(
        sorted(str(p.relative_to(REPO)) for p in leaked)
    )
