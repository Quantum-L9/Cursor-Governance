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
    """Register ``value`` for the point, in the consumer's entry or, without one, in a new one."""
    path = root / MANIFEST_REL
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    entry = next((x for x in manifest["artifacts"] if x["artifact_id"] == CONSUMER), None)
    if entry is None:
        entry = {"artifact_id": CONSUMER}
        manifest["artifacts"].append(entry)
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
    _provides(clone, "ops/autonomy/lane_graph.py")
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


# --- P1-GEN: the consumer's generators are declared, not named by root ------------------

CONTROLLER = f"{PE_REL}/core/program-execution-controller-template"
BLUEPRINT = f"{PE_REL}/core/program-execution-blueprint-template"
CORE_GENERATOR = f"{PE_REL}/core/scripts/generate_manifest.py"
#: What l4_local.py and regen_refresh.py named themselves before the declaration.
COMMANDS = [
    [CORE_GENERATOR, CONTROLLER],
    [CORE_GENERATOR, BLUEPRINT],
    [CORE_GENERATOR, f"{PE_REL}/core"],
    [f"{PE_REL}/scripts/generate_manifest.py"],
]
OUTPUTS = [
    f"{CONTROLLER}/MANIFEST.yaml",
    f"{BLUEPRINT}/MANIFEST.yaml",
    f"{PE_REL}/core/MANIFEST.yaml",
    f"{PE_REL}/MANIFEST.json",
]
VALIDATORS = [
    [f"{PE_REL}/scripts/validate_manifest.py"],
    [f"{CONTROLLER}/scripts/validate_controller.py", CONTROLLER],
    [f"{BLUEPRINT}/scripts/validate_blueprint.py", BLUEPRINT],
    [f"{PE_REL}/core/scripts/validate_pair.py", f"{PE_REL}/core", "--mode", "template"],
]


def _import(name: str):
    sys.path.insert(0, str(REPO / "ops" / "autonomy"))
    try:
        return __import__(name)
    finally:
        sys.path.pop(0)


@pytest.mark.optional_consumer
def test_the_readers_cover_exactly_what_they_named_before() -> None:
    declared = _import("consumer_registry").generation()
    assert [list(step.command) for step in declared.steps] == COMMANDS
    assert [step.output for step in declared.steps] == OUTPUTS

    owner = _import("regen_refresh")._owner(OUTPUTS[0])
    assert [list(argv) for argv in owner.commands] == COMMANDS
    assert [list(argv) for argv in owner.validators] == VALIDATORS

    identity = _import("l4_local").pe_generator_identity(REPO)
    assert identity["commands"] == COMMANDS and identity["outputs"] == OUTPUTS
    assert sorted(identity["files"]) == sorted({argv[0] for argv in COMMANDS})


GATE = REPO / "ops" / "scripts" / "run_pr_gate.sh"


def _gate_function() -> str:
    text = GATE.read_text(encoding="utf-8")
    start = text.index("_gate_run_pe_manifests() {")
    return text[start : text.index("\n}\n", start) + 3]


def _gate_commands(function: str, tmp_path: Path, present: list[str]) -> list[list[str]]:
    """What the frozen gate's own function runs in a workspace holding ``present`` outputs."""
    shutil.rmtree(tmp_path / "gate", ignore_errors=True)
    ws, fakes = tmp_path / "gate" / "ws", tmp_path / "gate" / "bin"
    fakes.mkdir(parents=True)
    for rel in {argv[0] for argv in COMMANDS} | set(present):
        (ws / rel).parent.mkdir(parents=True, exist_ok=True)
        (ws / rel).write_text("", encoding="utf-8")
    log, changed = tmp_path / "gate" / "log", tmp_path / "gate" / "changed"
    changed.write_text(f"{PE_REL}/x\n", encoding="utf-8")
    fake = fakes / "python3"
    fake.write_text(f'#!/bin/sh\necho "$@" >> {log}\n', encoding="utf-8")
    fake.chmod(0o755)
    script = f'set -euo pipefail\nWS="{ws}"\nchanged_file="{changed}"\n{function}\n'
    subprocess.run(
        ["bash", "-c", script + "_gate_run_pe_manifests"],
        env={**os.environ, "PATH": f"{fakes}{os.pathsep}{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        check=True,
    )
    lines = log.read_text(encoding="utf-8").splitlines()
    return [line.replace(f"{ws}/", "").removeprefix("-B ").split() for line in lines]


def _drift(function: str, tmp_path: Path) -> list[str]:
    """Where the declaration and the gate disagree, with every output present and each absent."""
    steps = _import("consumer_registry").generation().steps
    out: list[str] = []
    for absent in (None, *(step.output for step in steps)):
        present = [step.output for step in steps if step.output != absent]
        declared = [
            list(step.command)
            for step in steps
            if step.output != absent or not step.only_if_output_exists
        ]
        ran = _gate_commands(function, tmp_path, present)
        if ran != declared:
            out.append(f"without {absent}: gate ran {ran}, declared {declared}")
    return out


@pytest.mark.optional_consumer
def test_the_declaration_and_the_frozen_gate_agree(tmp_path: Path) -> None:
    assert _drift(_gate_function(), tmp_path) == []


@pytest.mark.optional_consumer
@pytest.mark.parametrize(
    ("old", "new"),
    [
        (
            "core/program-execution-controller-template core/program-execution-blueprint-template",
            "core/program-execution-blueprint-template core/program-execution-controller-template",
        ),
        (" core/program-execution-blueprint-template", ""),
        ('if [[ -f "$pe/$target/MANIFEST.yaml" ]]; then', "if true; then"),
        ('"$pe/scripts/generate_manifest.py")', '"$pe/core/scripts/generate_manifest.py")'),
    ],
    ids=["order", "target", "condition", "generator"],
)
def test_a_planted_difference_is_drift(tmp_path: Path, old: str, new: str) -> None:
    function = _gate_function()
    assert function.count(old) == 1
    assert _drift(function.replace(old, new), tmp_path)


def _generates(root: Path, change) -> None:
    path = root / MANIFEST_REL
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    entry = next(x for x in manifest["artifacts"] if x["artifact_id"] == CONSUMER)
    change(entry)
    path.write_text(yaml.safe_dump(manifest), encoding="utf-8")


BROKEN = {
    "null": (lambda e: e.update(generates=None), "exactly the keys"),
    "no-steps": (lambda e: e["generates"].update(steps=[]), "steps must be a non-empty list"),
    "no-validators": (lambda e: e["generates"].pop("validators"), "exactly the keys"),
    "extra-key": (lambda e: e["generates"].update(order=1), "exactly the keys"),
    "missing-script": (
        lambda e: e["generates"]["steps"][0].update(command=["ops/absent.py"]),
        "names a missing module file: ops/absent.py",
    ),
    "outside-script": (
        lambda e: e["generates"]["validators"].append(["../x.py"]),
        "outside the governance clone",
    ),
    "outside-output": (
        lambda e: e["generates"]["steps"][0].update(output="../MANIFEST.yaml"),
        "not a repository path",
    ),
    "repeated-output": (
        lambda e: e["generates"]["steps"][0].update(output=OUTPUTS[1]),
        "one output twice",
    ),
    "flag": (
        lambda e: e["generates"]["steps"][0].update(only_if_output_exists="no"),
        "must be true or false",
    ),
}


@pytest.fixture
def root_clone(contract_tree: Path) -> Path:
    """``contract_tree`` plus root's scripts; nothing of the consumer's tree."""
    skip = shutil.ignore_patterns("__pycache__")
    shutil.copytree(REPO / "ops" / "scripts", contract_tree / "ops" / "scripts", ignore=skip)
    shutil.copy(REPO / ".pre-commit-config.yaml", contract_tree)
    return contract_tree


@pytest.fixture
def full_clone(root_clone: Path) -> Path:
    """``root_clone`` plus the scripts the consumer declares."""
    for rel in {argv[0] for argv in COMMANDS + VALIDATORS} | set(OUTPUTS):
        (root_clone / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, root_clone / rel)
    return root_clone


def _commit(root: Path) -> None:
    (root / ".gitignore").write_text(".l9/\n__pycache__/\n", encoding="utf-8")
    for args in (
        ["init", "-q", "-b", "main"],
        ["config", "user.email", "t@example.com"],
        ["config", "user.name", "t"],
        ["config", "commit.gpgsign", "false"],
        ["add", "."],
        ["commit", "-q", "-m", "base"],
        ["switch", "-q", "-c", "work"],
    ):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _l4(root: Path, *argv: str) -> subprocess.CompletedProcess:
    env = {"L9_AUTONOMY_STATE_DIR": "", "PR_BASE": "main"}
    return _run(root, "ops/autonomy/l4_local.py", "--workspace", str(root), *argv, env=env)


@pytest.mark.optional_consumer
@pytest.mark.parametrize("case", sorted(BROKEN))
def test_a_broken_declaration_fails_closed_in_every_reader(full_clone: Path, case: str) -> None:
    change, reason = BROKEN[case]
    _generates(full_clone, change)
    _commit(full_clone)

    assert _l4(full_clone, "begin").returncode == 0
    authorized = _l4(full_clone, "authorize-release")
    assert authorized.returncode == 1
    assert "generator declaration cannot be used" in authorized.stderr
    assert reason in authorized.stderr
    assert not list((full_clone / ".l9").rglob("l4-release-receipt.json"))

    ask = (
        "import sys; sys.path.insert(0, 'ops/autonomy'); import regen_refresh as r\n"
        "from pathlib import Path\n"
        "try: r.refresh('o/r', '1', clone=Path('.'))\n"
        "except r.Refused as exc: print('REFUSED', exc)\n"
    )
    refused = _run(full_clone, "-c", ask)
    assert refused.stdout.startswith("REFUSED") and reason in refused.stdout, refused.stderr
    assert any(reason in line for line in _validate(full_clone))


@pytest.mark.optional_consumer
def test_a_missing_consumer_tree_with_its_entry_kept_is_broken_not_absent(clone: Path) -> None:
    done = _run(clone, "ops/autonomy/consumer_registry.py")
    assert done.returncode == 1 and "names a missing module file" in done.stderr


def _add_authority_surfaces(root: Path) -> None:
    """The files validate_git_denial_residue.py reads, unedited."""
    for rel in ("rules", "skills", "commands", "environment/generated"):
        shutil.copytree(REPO / rel, root / rel, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("AGENTS.md", "CLAUDE.md", "CANONICAL_LAW.md"):
        shutil.copy(REPO / name, root)


def _residue(root: Path) -> tuple[int, list[str], list[str]]:
    """(exit code, failing locations, not-applicable lines) of the denial validator."""
    done = _run(root, "ops/scripts/validate_git_denial_residue.py")
    lines = done.stdout.splitlines()
    skipped = [x for x in lines if x.startswith("NOT APPLICABLE (Program Execution is absent)")]
    return done.returncode, [x for x in lines if x.startswith("  ")], skipped


def test_without_the_consumer_root_releases_regenerates_and_validates(root_clone: Path) -> None:
    assert not (root_clone / PE_REL).exists()
    _remove_consumer(root_clone)
    _add_authority_surfaces(root_clone)
    _commit(root_clone)

    assert _l4(root_clone, "begin").returncode == 0
    done = _l4(root_clone, "authorize-release")
    assert done.returncode == 0, done.stderr
    receipt = json.loads(done.stdout)
    assert receipt["pe_generator"] is None and receipt["generator"]["digest"]
    assert _l4(root_clone, "check-remote").returncode == 0

    ask = (
        "import sys; sys.path.insert(0, 'ops/autonomy'); import regen_refresh as r\n"
        "assert r.DECLARATION_ERROR is None and not r.PE_MANIFESTS\n"
        "print([g.name for g in r.REGENERATORS], r._owner('docs/decisions/README.md').name)\n"
    )
    names = _run(root_clone, "-c", ask)
    expected = "['sync-generated-artifacts', 'adr-identity'] adr-identity"
    assert names.stdout.strip() == expected, names.stderr

    assert _validate(root_clone) == []
    code, failing, skipped = _residue(root_clone)
    assert code == 0 and failing == []
    assert len(skipped) == 1 and "CANONICAL_LAW.md:" in skipped[0]

    # A general denial still fails with the consumer absent.
    with (root_clone / "AGENTS.md").open("a", encoding="utf-8") as handle:
        handle.write("\n\nA raw `git push` is denied.\n")
    code, failing, _skipped = _residue(root_clone)
    assert code == 1 and len(failing) == 1 and failing[0].startswith("  AGENTS.md:")


@pytest.mark.optional_consumer
@pytest.mark.parametrize(
    "state", ["present", "runner-missing", "tree-gone", "entry-gone", "point-gone", "broken"]
)
def test_the_runner_sentence_fails_unless_present_whole_or_absent_whole(
    full_clone: Path, state: str
) -> None:
    _add_authority_surfaces(full_clone)
    runner = f"{PE_REL}/scripts/run_campaign.py"
    shutil.copy(REPO / runner, full_clone / runner)
    if state == "runner-missing":
        (full_clone / runner).unlink()
    elif state == "tree-gone":
        shutil.rmtree(full_clone / PE_REL)
    elif state == "entry-gone":
        _remove_consumer(full_clone)
    elif state == "point-gone":
        _generates(full_clone, lambda e: e["provides"].pop("publication-refusal"))
    elif state == "broken":
        shutil.rmtree(full_clone / PE_REL)
        (full_clone / MANIFEST_REL).write_text("artifacts: [", encoding="utf-8")
    code, failing, skipped = _residue(full_clone)
    assert skipped == []
    if state == "present":
        assert code == 0 and failing == []
    else:
        assert code == 1 and len(failing) == 1 and failing[0].startswith("  CANONICAL_LAW.md:")


def test_root_code_names_no_generator_output_or_validator() -> None:
    """Constants in code, docstrings aside; the two readers name no path at all."""
    import ast

    named = {rel for argv in COMMANDS + VALIDATORS for rel in argv[:2]} | set(OUTPUTS)
    tails = {rel.removeprefix(f"{PE_REL}/") for rel in named} - {"core", "MANIFEST.json"}
    offenders = []
    for path in sorted((REPO / "ops" / "autonomy").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docs = {
            id(node.body[0].value)
            for node in ast.walk(tree)
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
            and isinstance(node.body[0], ast.Expr)
        }
        wanted = tails | ({PE_REL} if path.stem in {"l4_local", "regen_refresh"} else set())
        offenders += [
            f"{path.name}:{node.lineno}: {node.value[:80]}"
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docs
            and any(tail in node.value for tail in wanted)
        ]
    assert offenders == []
