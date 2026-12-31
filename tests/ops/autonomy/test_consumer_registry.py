"""P1-FILL: root reaches an optional consumer's module by extension point, or not at all.

The dependency is one-way: Program Execution consumes root governance and root never needs
it. ``cto_campaign`` used to import a Program Execution module at load, so every ``/lcto``
session loaded it. These tests hold the other shape: nothing of Program Execution loads
until ``pec-fill`` or ``tick --pec-queue`` asks, and with it absent root still works and
says what is missing. Absence is always tested in a temporary copy, never in this checkout.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
CONSUMER = "program-execution-autonomy-consumer"
POINT = "container-fill"
MANIFEST_REL = "environment/contracts/autonomy/MANIFEST.yaml"
PE_REL = "environment/program-execution"


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    """The files root needs, with the manifest as tracked and no Program Execution tree."""
    root = tmp_path / "clone"
    for rel in ("ops/autonomy", "ops/config", "governance", "environment/contracts/autonomy"):
        shutil.copytree(REPO / rel, root / rel, ignore=shutil.ignore_patterns("__pycache__"))
    assert not (root / PE_REL).exists()
    return root


def _run(root: Path, *argv: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, *argv],
        cwd=root,
        env={**os.environ, **(env or {})},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def _provides(root: Path, value: object) -> None:
    path = root / MANIFEST_REL
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    entry = next(x for x in manifest["artifacts"] if x["artifact_id"] == CONSUMER)
    entry["provides"] = {POINT: value}
    path.write_text(yaml.safe_dump(manifest), encoding="utf-8")


def _remove_consumer(root: Path) -> None:
    path = root / MANIFEST_REL
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    manifest["artifacts"] = [x for x in manifest["artifacts"] if x["artifact_id"] != CONSUMER]
    path.write_text(yaml.safe_dump(manifest), encoding="utf-8")


ASK = f"""
import sys
sys.path.insert(0, "ops/autonomy")
import consumer_registry as registry
try:
    print("LOADED", registry.provider({POINT!r}).__file__)
except registry.ProviderUnavailable as exc:
    print("REFUSED", exc)
"""


def _ask(root: Path, **env: str) -> str:
    done = _run(root, "-c", ASK, env=env)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


# --- the reader ---------------------------------------------------------------------


@pytest.mark.optional_consumer
def test_the_tracked_manifest_provides_the_fill() -> None:
    assert _ask(REPO) == f"LOADED {REPO / PE_REL / 'container' / 'pec_fill.py'}"


def test_a_missing_file_is_refused_with_its_name(clone: Path) -> None:
    _provides(clone, "environment/absent/fill.py")
    answer = _ask(clone)
    assert answer.startswith("REFUSED") and CONSUMER in answer
    assert "names a missing module file: environment/absent/fill.py" in answer


@pytest.mark.parametrize("how", ["parent", "absolute", "symlink"])
def test_a_path_outside_the_clone_is_refused_and_never_run(
    clone: Path, tmp_path: Path, how: str
) -> None:
    outside = tmp_path / "outside.py"
    outside.write_text("print('EXECUTED')\n", encoding="utf-8")
    declared = {"parent": "../outside.py", "absolute": str(outside), "symlink": "link.py"}[how]
    if how == "symlink":
        (clone / "link.py").symlink_to(outside)
    _provides(clone, declared)
    answer = _ask(clone)
    assert answer.startswith("REFUSED")
    assert f"names a path outside the governance clone: {declared}" in answer
    assert "EXECUTED" not in answer


def test_a_value_that_is_not_a_path_is_refused(clone: Path) -> None:
    _provides(clone, ["a.py"])
    assert "names no module path" in _ask(clone)


def test_an_unprovided_point_and_an_unreadable_manifest_are_named(clone: Path) -> None:
    _remove_consumer(clone)
    assert _ask(clone) == f"REFUSED no registered consumer provides {POINT!r}"
    for text in ("artifacts: [", "[]", "artifacts: [1]"):
        (clone / MANIFEST_REL).write_text(text, encoding="utf-8")
        assert _ask(clone).startswith("REFUSED consumer manifest unreadable")
    (clone / MANIFEST_REL).unlink()
    assert _ask(clone).startswith("REFUSED consumer manifest unreadable")


def test_two_providers_of_one_point_are_refused(clone: Path) -> None:
    path = clone / MANIFEST_REL
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    manifest["artifacts"][0]["provides"] = {POINT: "ops/autonomy/lane_graph.py"}
    path.write_text(yaml.safe_dump(manifest), encoding="utf-8")
    assert "more than one consumer provides" in _ask(clone)


def test_a_module_that_fails_to_load_is_unavailable_not_a_crash(clone: Path) -> None:
    (clone / "broken.py").write_text("raise ValueError('half installed')\n", encoding="utf-8")
    _provides(clone, "broken.py")
    assert "failed to load broken.py: ValueError: half installed" in _ask(clone)


# --- root loads nothing of Program Execution until it is asked ------------------------

LOADED = f"""
import json, sys
sys.path.insert(0, "ops/autonomy")
import cto_campaign
def loaded():
    files = [getattr(m, "__file__", None) or "" for m in list(sys.modules.values())]
    return [f for f in files if {PE_REL!r} in f]
before = loaded()
code = cto_campaign.main(["--workspace", sys.argv[1], "tick"])
ticked = loaded()
cto_campaign.consumer_registry.provider(cto_campaign.FILL_POINT)
print(json.dumps({{"import": before, "tick": ticked, "code": code, "asked": len(loaded())}}))
"""


@pytest.mark.optional_consumer
def test_importing_cto_campaign_and_an_ordinary_tick_load_no_program_execution(
    tmp_path: Path,
) -> None:
    ws = _campaign(REPO, tmp_path)
    done = _run(REPO, "-c", LOADED, str(ws))
    assert done.returncode == 0, done.stderr
    seen = json.loads(done.stdout.strip().splitlines()[-1])
    # "asked" proves the probe can see a Program Execution module once one is loaded.
    assert seen == {"import": [], "tick": [], "code": 0, "asked": 1}


def test_root_names_no_program_execution_file_for_the_fill() -> None:
    offenders = [
        f"{path.name}: {token}"
        for path in sorted((REPO / "ops" / "autonomy").glob("*.py"))
        for token in ("pec_container", "campaign_host.py", "container/pec_fill")
        if token in path.read_text(encoding="utf-8")
    ]
    for name in ("cto_campaign.py", "consumer_registry.py"):
        if PE_REL in (REPO / "ops" / "autonomy" / name).read_text(encoding="utf-8"):
            offenders.append(f"{name}: {PE_REL}")
    assert offenders == []


# --- Program Execution absent, in a copy ----------------------------------------------


def _cli(root: Path, ws: Path, *argv: str, env: dict[str, str] | None = None):
    return _run(root, "ops/autonomy/cto_campaign.py", "--workspace", str(ws), *argv, env=env)


def _campaign(root: Path, tmp_path: Path) -> Path:
    ws = tmp_path / "ws"
    ws.mkdir()
    done = _cli(root, ws, "init", "--campaign", "c-1", "--cto-session", "s1", "--repo", "o/r")
    assert done.returncode == 0, done.stderr
    return ws


def _queue(tmp_path: Path) -> Path:
    """One lane that would launch at once if anything could launch it."""
    (tmp_path / "lane.md").write_text("# spec\n", encoding="utf-8")
    path = tmp_path / "queue" / "pec-queue.json"
    path.parent.mkdir()
    lane = {"lane": "A", "state": "queued", "spec": "lane.md", "paths": ["src/a/"]}
    document = {
        "schema": "l9.pec-lane-queue/v1",
        "grants_permission": False,
        "root": str(tmp_path),
        "repo": "o/r",
        "lanes": [{**lane, "campaign_source": "c.md", "ws": str(tmp_path)}],
    }
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


@pytest.mark.parametrize("entry", ["kept", "removed"])
def test_without_program_execution_root_works_and_says_what_is_missing(
    clone: Path, tmp_path: Path, entry: str
) -> None:
    if entry == "removed":
        _remove_consumer(clone)
    ws = _campaign(clone, tmp_path)
    queue = _queue(tmp_path)
    before = queue.read_bytes()

    ordinary = _cli(clone, ws, "tick", "--json")
    assert ordinary.returncode == 0, ordinary.stderr
    assert "pec_fill" not in json.loads(ordinary.stdout)

    asked = _cli(clone, ws, "tick", "--pec-queue", str(queue), "--json")
    assert asked.returncode == 0, asked.stderr
    plain, result = json.loads(ordinary.stdout), json.loads(asked.stdout)
    assert result["pec_fill"] is None
    named = [x for x in result["liveness"] if x.startswith("PEC_QUEUE UNAVAILABLE")]
    assert len(named) == 1 and CONSUMER in named[0] and str(queue) in named[0]
    # Everything else the tick reports is still there.
    assert set(result) == set(plain) | {"pec_fill"}
    assert [x for x in result["liveness"] if x not in named] == plain["liveness"]

    # A launch would run make and a count would run docker; both only leave a mark here.
    fakes, mark = tmp_path / "bin", tmp_path / "ran"
    fakes.mkdir()
    for tool in ("make", "docker", "gh"):
        (fakes / tool).write_text(f"#!/bin/sh\necho {tool} >> {mark}\n", encoding="utf-8")
        (fakes / tool).chmod(0o755)
    path = f"{fakes}{os.pathsep}{os.environ['PATH']}"
    refused = _cli(clone, ws, "pec-fill", "--queue", str(queue), env={"PATH": path})
    assert refused.returncode == 1 and refused.stdout == ""
    lines = refused.stderr.strip().splitlines()
    assert len(lines) == 1, lines
    assert "pec-fill unavailable, nothing launched" in lines[0] and CONSUMER in lines[0]
    assert not mark.exists() and queue.read_bytes() == before
    assert [x.name for x in queue.parent.iterdir()] == [queue.name]


# --- the contract validator judges the same key -----------------------------------------


def _validate(root: Path) -> list[str]:
    done = _run(REPO, "ops/scripts/validate_autonomy_contracts.py", "--root", str(root))
    return [x for x in done.stderr.splitlines() if x.startswith("FAIL")]


@pytest.fixture
def contract_tree(clone: Path) -> Path:
    """``clone`` plus every root path the manifest's own entries must resolve to."""
    shutil.copytree(
        REPO / "autonomy", clone / "autonomy", ignore=shutil.ignore_patterns("__pycache__")
    )
    return clone


def test_the_validator_passes_without_the_consumer_and_its_tree(contract_tree: Path) -> None:
    _remove_consumer(contract_tree)
    assert _validate(contract_tree) == []


def test_the_validator_refuses_a_missing_or_outside_provider(contract_tree: Path) -> None:
    for declared, reason in (
        ("environment/absent/fill.py", "names a missing module file"),
        ("../outside.py", "names a path outside the governance clone"),
    ):
        _provides(contract_tree, declared)
        assert any(f"provides {POINT!r} {reason}" in x for x in _validate(contract_tree))
