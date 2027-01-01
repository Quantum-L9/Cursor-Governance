"""Structural reachability tests for the modular Cursor-Governance Makefile.

The root Makefile owns only composition, the capability registry, dispatcher
classification, and introspection. Domain recipes live under ``ops/make``.
These assertions keep the root-to-fragment-to-consumer graph closed: adding a
fragment, a capability, or a consumer-safe target cannot silently bypass the
single registry.
"""

from __future__ import annotations

import collections
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "scripts"))
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
import cto_mode  # noqa: E402
from make_database import make_database  # noqa: E402

# The root Makefile is the generated l9-ci-core make-v2 facade (Repository
# Execution V2, issue #1162); the capability graph it used to own lives in Repo.mk.
MAKEFILE = ROOT / "Makefile"
REPO_MK = ROOT / "Repo.mk"
CONTRACT = ROOT / ".l9" / "repo-workflow.json"
FACADE_HEADER = "# GENERATED repository execution facade: make-v2. DO NOT EDIT.\n"
# l9-ci-core tools/l9_repo/facades/make-v2.mk, last changed 2308c2c (#358) and
# byte-identical at Core main 3d1288f. Core verifies the bytes on every PR; this
# pin makes a local edit fail here first.
FACADE_SHA256_PREFIX = "7ac0aec8e961d2b7"
# The same facade, read from Core itself rather than trusted through the prefix
# above: a Core-side change shows up here as a FAIL naming the drift, not only as
# a red required check. Re-pin FACADE_CORE_REF to the Core commit the root
# Makefile was regenerated from (byte-identical at Core main 20261b6, 2026-12-01).
FACADE_CORE_REPOSITORY = "Quantum-L9/l9-ci-core"
FACADE_CORE_REF = "20261b6ed1f07cb2d66b4c7165b8300e5f4dc921"
FACADE_CORE_PATH = "tools/l9_repo/facades/make-v2.mk"
FACADE_FETCH_TIMEOUT_S = 60
FACADE_PHASES = ("setup", "validate", "check", "test-fast", "test")
MAKE_DIR = ROOT / "ops" / "make"

ROOT_TARGETS = {
    "capabilities",
    "targets",
    "consumer-targets",
    "l9-consumer-safe-list",
    "repo-setup",
    "repo-validate",
    "repo-check",
    "repo-test",
    "repo-test-fast",
}
TARGET_RULE = re.compile(r"^(?P<targets>[A-Za-z0-9_. -]+):(?P<tail>.*)$")


def _assignment_targets(path: Path) -> list[str]:
    """Return every target registered in the file's ``L9_TARGETS`` clauses."""
    values: list[str] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if not re.match(r"^L9_TARGETS\s*(?::=|\+=)\s*(?:\\)?$", line):
            index += 1
            continue
        while True:
            index += 1
            assert index < len(lines), f"unterminated L9_TARGETS assignment in {path}"
            line = lines[index].strip()
            continued = line.endswith("\\")
            values.extend(line.removesuffix("\\").rstrip().split())
            if not continued:
                break
        index += 1
    return values


def _rule_owners(path: Path) -> dict[str, list[Path]]:
    """Map recipe/prerequisite-bearing targets to their owning Makefile.

    A target-specific export (for example ``pr: export PR_EARLY_OVERLAP = 1``)
    refines the same target but does not make a second recipe owner.
    """
    owned: dict[str, list[Path]] = collections.defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith(("#", "\t", ".")):
            continue
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*\s*(?::=|\+=|\?=)", line):
            continue
        match = TARGET_RULE.match(line)
        if match is None:
            continue
        tail = match.group("tail").strip()
        if tail.startswith("export ") or tail.startswith("private "):
            continue
        for target in match.group("targets").split():
            owned[target].append(path)
    return owned


def _make_fragments() -> list[str]:
    text = REPO_MK.read_text(encoding="utf-8")
    match = re.search(
        r"^MAKE_FRAGMENTS\s*:=\s*\\\n(?P<body>(?:.*\\\n)+?\s*ops/make/internal\.mk)$",
        text,
        re.MULTILINE,
    )
    assert match is not None, "Repo.mk must declare the fragment composition list"
    listed = [line.strip().removesuffix("\\").strip() for line in match.group("body").splitlines()]
    # Repo.mk is additive_only: a fragment registered after the list was frozen
    # is composed by an appended `include` line instead of a rewritten list.
    appended = re.findall(r"^include (ops/make/[A-Za-z0-9_.-]+\.mk)$", text, re.MULTILINE)
    return [*listed, *appended]


def _consumer_safe_targets() -> list[str]:
    text = REPO_MK.read_text(encoding="utf-8")
    match = re.search(
        r"^L9_CONSUMER_SAFE_TARGETS\s*:=\s*\\\n(?P<body>(?:.*\\\n)+?\s*workspace-clean)$",
        text,
        re.MULTILINE,
    )
    assert match is not None, "Repo.mk must own the consumer-safe target list"
    listed = [line.strip().removesuffix("\\").strip() for line in match.group("body").splitlines()]
    # Repo.mk is additive_only: a consumer-safe target registered after the list
    # was frozen is appended with a single-line `+=` in Repo.mk itself.
    appended = [
        target
        for line in re.findall(r"^L9_CONSUMER_SAFE_TARGETS \+= (.+)$", text, re.MULTILINE)
        for target in line.split()
    ]
    return [*listed, *appended]


# Program Execution's own fragment stays uncomposed: at the registered stage
# (CANONICAL_LAW PROGRAM_EXECUTION_REGISTERED_STAGE_V1) only `campaign` and
# `campaign-check-input` join the root graph, from ops/make/campaign.mk.
UNCOMPOSED_FRAGMENTS = {"ops/make/program-execution.mk"}


def test_root_composes_every_live_make_fragment_once() -> None:
    fragments = _make_fragments()
    live = sorted(
        rel
        for rel in (path.relative_to(ROOT).as_posix() for path in MAKE_DIR.glob("*.mk"))
        if rel not in UNCOMPOSED_FRAGMENTS
    )
    assert len(fragments) == len(set(fragments)), "fragment composition contains duplicates"
    assert sorted(fragments) == live
    assert not UNCOMPOSED_FRAGMENTS & set(fragments), "an uncomposed fragment is composed"

    root = REPO_MK.read_text(encoding="utf-8")
    assert "include $(MAKE_FRAGMENTS)" in root
    assert "_MISSING_MAKE_FRAGMENTS" in root
    assert "missing required Make fragments" in root


def test_every_registered_capability_has_one_live_recipe_owner() -> None:
    fragments = [ROOT / path for path in _make_fragments()]
    registered = _assignment_targets(REPO_MK)
    for fragment in fragments:
        registered.extend(_assignment_targets(fragment))

    counts = collections.Counter(registered)
    duplicates = sorted(target for target, count in counts.items() if count != 1)
    assert not duplicates, f"each capability must be registered exactly once: {duplicates}"

    owners: dict[str, list[Path]] = collections.defaultdict(list)
    for path in [REPO_MK, *fragments]:
        for target, target_owners in _rule_owners(path).items():
            owners[target].extend(target_owners)

    missing = sorted(target for target in registered if target not in owners)
    assert not missing, f"registered capabilities need a recipe/prerequisite owner: {missing}"

    duplicate_owners = {
        target: sorted({owner.relative_to(ROOT).as_posix() for owner in paths})
        for target, paths in owners.items()
        if target in registered and len(set(paths)) != 1
    }
    assert not duplicate_owners, f"capabilities have competing fragment owners: {duplicate_owners}"


def test_root_makefile_is_the_make_v2_facade_over_repo_mk() -> None:
    raw = MAKEFILE.read_bytes()
    assert hashlib.sha256(raw).hexdigest().startswith(FACADE_SHA256_PREFIX), (
        "the root Makefile is Core's make-v2 facade byte for byte; never edit it"
    )
    facade = raw.decode("utf-8")
    assert facade.startswith(FACADE_HEADER)
    assert ".DEFAULT_GOAL := help" in facade
    assert "\ninclude Repo.mk\n" in facade
    for phase in FACADE_PHASES:
        assert re.search(rf"^{phase}: repo-{phase} ## ", facade, re.MULTILINE), phase
    assert "L9_TARGETS" not in facade, "the facade carries no repository registry"


def compare_facade(local: bytes, core: bytes | None, reason: str = "") -> tuple[str, str]:
    """Verdict of the root Makefile against Core's facade bytes.

    PASS only on byte equality with bytes actually read from Core. No bytes is
    UNKNOWN, never PASS: an unread facade proves nothing about drift.
    """
    if core is None:
        return "UNKNOWN", reason or "Core facade not read"
    if local == core:
        return "PASS", f"byte-identical to {FACADE_CORE_REPOSITORY}@{FACADE_CORE_REF[:12]}"
    at = next(
        (i for i, (a, b) in enumerate(zip(local, core, strict=False)) if a != b),
        min(len(local), len(core)),
    )
    return "FAIL", (
        f"root Makefile differs from {FACADE_CORE_REPOSITORY}@{FACADE_CORE_REF[:12]}:"
        f"{FACADE_CORE_PATH} at byte {at} (local {len(local)} bytes, Core {len(core)} bytes)"
    )


def _run_bytes(argv: list[str], cwd: Path | None = None) -> tuple[bytes | None, str]:
    try:
        done = subprocess.run(
            argv, cwd=cwd, capture_output=True, timeout=FACADE_FETCH_TIMEOUT_S, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"{argv[0]}: {exc}"
    if done.returncode != 0:
        tail = done.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or ["no stderr"]
        return None, f"{argv[0]} exit {done.returncode}: {tail[0]}"
    return done.stdout, ""


def fetch_core_facade() -> tuple[bytes | None, str]:
    """Core's facade at the pinned ref: REST first, then the same commit over git.

    Returns ``(None, reason)`` when neither transport can read it; the caller
    reports that as UNKNOWN. Both transports name the exact commit, so they can
    only return the same bytes.
    """
    reasons: list[str] = []
    raw, why = _run_bytes(
        [
            "gh",
            "api",
            "-H",
            "Accept: application/vnd.github.raw",
            f"repos/{FACADE_CORE_REPOSITORY}/contents/{FACADE_CORE_PATH}?ref={FACADE_CORE_REF}",
        ]
    )
    if raw is not None:
        return raw, ""
    reasons.append(f"REST: {why}")
    with tempfile.TemporaryDirectory(prefix="core-facade-") as tmp:
        repo = Path(tmp)
        url = f"https://github.com/{FACADE_CORE_REPOSITORY}"
        for argv in (
            ["git", "init", "-q", "."],
            ["git", "fetch", "-q", "--depth", "1", "--filter=blob:none", url, FACADE_CORE_REF],
        ):
            out, why = _run_bytes(argv, cwd=repo)
            if out is None:
                reasons.append(f"git: {why}")
                return None, "; ".join(reasons)
        raw, why = _run_bytes(["git", "show", f"{FACADE_CORE_REF}:{FACADE_CORE_PATH}"], cwd=repo)
    if raw is None:
        reasons.append(f"git: {why}")
        return None, "; ".join(reasons)
    return raw, ""


def test_facade_compare_fails_on_a_one_byte_difference() -> None:
    core = MAKEFILE.read_bytes()
    drifted = bytearray(core)
    drifted[len(drifted) // 2] ^= 0x01
    verdict, detail = compare_facade(bytes(drifted), core)
    assert verdict == "FAIL", detail
    assert f"at byte {len(core) // 2}" in detail
    assert compare_facade(core + b"\n", core)[0] == "FAIL", "a trailing byte is drift too"
    assert compare_facade(core, core)[0] == "PASS"


def test_facade_compare_without_core_bytes_is_unknown_never_pass() -> None:
    for local in (MAKEFILE.read_bytes(), b""):
        verdict, detail = compare_facade(local, None, "REST: gh exit 1: HTTP 403")
        assert verdict == "UNKNOWN", detail
        assert "HTTP 403" in detail
    assert compare_facade(b"", None)[0] == "UNKNOWN", "no reason given is still not PASS"


def test_root_makefile_matches_core_facade_at_the_pinned_ref() -> None:
    """The root Makefile against Core's own bytes, not a remembered hash.

    Documented exception (rules/95): when neither REST nor git can read the
    pinned Core commit -- no network, no credential for Core -- the verdict is
    UNKNOWN and the test skips with the transport's reason. It never passes
    without reading Core. Removal trigger: a CI credential that always reaches
    Core. The offline compare tests above keep the logic itself covered, and
    test_root_makefile_is_the_make_v2_facade_over_repo_mk keeps the pinned hash
    gate, so no failure is hidden by the skip.
    """
    core, reason = fetch_core_facade()
    verdict, detail = compare_facade(MAKEFILE.read_bytes(), core, reason)
    if verdict == "UNKNOWN":
        pytest.skip(f"UNKNOWN: Core facade unreadable ({detail})")
    assert verdict == "PASS", detail


def test_contract_declares_make_v2_and_its_five_phases() -> None:
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert contract == {
        "schema": "l9.repo-execution/v2",
        "facade": "make-v2",
        "required_phases": list(FACADE_PHASES),
    }


def test_repo_mk_redefines_no_facade_verb() -> None:
    owned = set(_rule_owners(REPO_MK))
    for fragment in (ROOT / path for path in _make_fragments()):
        owned.update(_rule_owners(fragment))
    assert not owned & {"help", *FACADE_PHASES}, "Repo.mk implements leaves, never facade verbs"


def _repo_test_fast_paths() -> list[str]:
    text = REPO_MK.read_text(encoding="utf-8")
    match = re.search(
        r"^REPO_TEST_FAST_PATHS\s*:=\s*\\\n(?P<body>(?:\t.*\\\n)*\t.*)$", text, re.MULTILINE
    )
    assert match is not None, "Repo.mk must declare REPO_TEST_FAST_PATHS as a literal list"
    return [line.strip().removesuffix("\\").strip() for line in match.group("body").splitlines()]


def test_repo_test_fast_is_a_bounded_literal_selection() -> None:
    """Core's expense judge must read test-fast as BOUNDED (issue #1162)."""
    paths = _repo_test_fast_paths()
    assert paths, "the bounded selection is empty"
    for path in paths:
        assert "$" not in path and not path.startswith("@"), f"{path}: selection is not literal"
        assert path.strip("./") not in {"", "tests", "test"}, f"{path}: a full-suite root"
        target = ROOT / path
        assert target.exists(), f"{path}: selects nothing"
        tests = [target] if target.is_file() else list(target.rglob("test_*.py"))
        assert tests, f"{path}: contains no test file"
    text = REPO_MK.read_text(encoding="utf-8")
    recipe = text.split("\nrepo-test-fast:", 1)[1]
    assert "-m pytest $(REPO_TEST_FAST_PATHS)" in recipe
    assert "run_python_test_suites" not in recipe and "run_pytest_suites" not in recipe
    assert "--collect-only" not in recipe
    assert re.search(r"--cov-fail-under=\$\(REPO_TEST_FAST_COV_FAIL_UNDER\)", recipe)
    assert re.search(r"(?m)^REPO_TEST_FAST_COV_FAIL_UNDER := [1-9][0-9]$", text)
    assert text.index("REPO_TEST_FAST_PATHS :=") < text.index("\nrepo-test-fast:"), (
        "the judge expands variables in file order: define the list above the rule"
    )


def test_root_stays_a_composition_and_introspection_surface() -> None:
    root_owned = set(_rule_owners(REPO_MK))
    assert root_owned == ROOT_TARGETS
    text = REPO_MK.read_text(encoding="utf-8")
    assert "L9_TARGETS :=" in text
    assert "L9_CONSUMER_SAFE_TARGETS :=" in text


def test_consumer_safe_targets_are_registered_and_exposed_by_make() -> None:
    registered = set(_assignment_targets(REPO_MK))
    for fragment in (ROOT / path for path in _make_fragments()):
        registered.update(_assignment_targets(fragment))
    safe = _consumer_safe_targets()
    assert len(safe) == len(set(safe)), "consumer-safe registry contains duplicates"
    assert set(safe) <= registered

    result = subprocess.run(
        ["make", "--no-print-directory", "-n", "l9-consumer-safe-list"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "@echo" not in result.stdout
    assert "echo " + " ".join(safe) in result.stdout


def test_registered_targets_have_parseable_make_database_entries() -> None:
    targets = _assignment_targets(REPO_MK)
    for fragment in (ROOT / path for path in _make_fragments()):
        targets.extend(_assignment_targets(fragment))
    result = make_database(ROOT)
    assert result.returncode == 0, result.stderr
    for target in targets:
        assert re.search(rf"(?m)^{re.escape(target)}:", result.stdout), target


# ---------------------------------------------------------------------------
# Boundary: the local WIP subsystem was evicted (reports/wip-eviction/).
# These assertions protect the architectural property, not a lifecycle.
# ---------------------------------------------------------------------------

_WIP_ENGINE_PATHS = (
    "ops/scripts/wip_corpus.py",
    "ops/config/wip-corpus.yaml",
    "ops/config/wip-inventory.schema.yaml",
    "ops/config/wip-prune-receipt.schema.yaml",
    "ops/scripts/tests/test_wip_corpus.py",
)
_WIP_MAKE_TARGETS = {"wip-hygiene", "wip-inventory"}
_FF_CORPUS_KEEP_FILES = (
    "ops/scripts/lib/ssot_machine_local_keep.sh",
    "skills/l9-repo-sync/scripts/ff.sh",
    "skills/l9-repo-sync/scripts/ff_shelf.py",
)
_SCANNER_CONFIGS = (
    ".pre-commit-config.yaml",
    "pyproject.toml",
    ".ruffignore",
    "biome.json",
    ".biomeignore",
    ".semgrepignore",
    ".gitleaks.toml",
    ".cursorignore",
    ".github/codeql/codeql-config.yml",
    "ops/scripts/resolve_changed_files.sh",
    "ops/scripts/run_pr_security.sh",
)
_WIP_PATH_TOKEN = re.compile(r"(?<![A-Za-z0-9_./-])WIP(?:/|\b)")
_WIP_CI_TOKEN = re.compile(r"WIP/\*\*|\^WIP/|:!\*\*/WIP")
_WIP_POLICY_TOKENS = (
    "make wip-hygiene",
    "wip_corpus.py",
    "WIP/INVENTORY.yaml",
    "WIP/_receipts",
    "ssot_ff_corpus_skip_rel",
)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _frontmatter_globs(text: str) -> str:
    if not text.startswith("---"):
        return ""
    end = text.find("\n---", 3)
    head = text[3:end] if end != -1 else ""
    match = re.search(r"^globs:\s*(.*)$", head, re.MULTILINE)
    return match.group(1) if match else ""


def test_cursor_governance_has_no_local_wip_subsystem() -> None:
    tracked = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--", "WIP"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    assert tracked == "", "WIP/ must not exist as a tracked top-level directory"

    present = [rel for rel in _WIP_ENGINE_PATHS if (ROOT / rel).exists()]
    assert not present, f"retired WIP engine files reappeared: {present}"

    registered: set[str] = set()
    for fragment in sorted(MAKE_DIR.glob("*.mk")):
        registered.update(_assignment_targets(fragment))
        registered.update(_rule_owners(fragment))
    registered.update(_assignment_targets(REPO_MK))
    assert not (registered & _WIP_MAKE_TARGETS), "WIP Make targets must stay absent"

    for rel in _FF_CORPUS_KEEP_FILES:
        assert not _WIP_PATH_TOKEN.search(_read(rel)), f"{rel}: /ff must not special-case WIP"

    for rel in _SCANNER_CONFIGS:
        assert not _WIP_PATH_TOKEN.search(_read(rel)), f"{rel}: WIP scanner exemption reappeared"

    for workflow in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        assert not _WIP_CI_TOKEN.search(workflow.read_text(encoding="utf-8")), (
            f"{workflow.relative_to(ROOT)}: WIP CI paths-ignore reappeared"
        )

    for rule in sorted((ROOT / "rules").glob("*.mdc")):
        text = rule.read_text(encoding="utf-8")
        assert "WIP" not in _frontmatter_globs(text), f"{rule.name}: rule scoped to WIP/"
        hits = [token for token in _WIP_POLICY_TOKENS if token in text]
        assert not hits, f"{rule.name} prescribes retired WIP lifecycle: {hits}"

    assert "<!-- WIP_SUBSYSTEM_RETIRED_V1 -->" in _read("AGENTS.md"), (
        "AGENTS.md must carry the WIP retirement amendment"
    )
    assert "| `WIP/` |" not in _read("ARCHITECTURE.md"), "ARCHITECTURE.md lists WIP/ as a surface"
    assert (ROOT / "reports" / "wip-eviction" / "eviction-receipt.json").is_file()


def test_one_owner_synchronizes_the_locked_environment() -> None:
    """`venv` must delegate, not keep a second `uv sync` with weaker rules.

    `ensure_uv_environment.sh` is the writer side of the venv readiness
    contract: wheels-only (`--no-build`), serialized behind an environment
    lock, marked in-progress until the result imports, and guarded against an
    interpreter built for another architecture. A raw `uv sync` in this recipe
    had none of that, and `venv` is the one capability exempt from the
    `gov-python` auto-prereq, so the weaker door was the one a broken
    environment reached for: it compiled a cryptography sdist for an x86_64
    conda interpreter on an arm64 host instead of failing.
    """
    core = _read("ops/make/core.mk")
    recipe: list[str] = []
    in_recipe = False
    for line in core.splitlines():
        if line.startswith("venv:"):
            in_recipe = True
            continue
        if not in_recipe:
            continue
        if line.startswith("\t"):
            recipe.append(line.strip())
            continue
        break

    assert recipe, "ops/make/core.mk must still own a venv recipe"
    body = "\n".join(recipe)
    assert "ensure_uv_environment.sh" in body, body
    assert not re.search(r"^\s*uv\s+sync\b", body, re.MULTILINE), (
        "a second uv sync here bypasses --no-build, the lock and the arch guard"
    )
    assert "seal_artifact_provenance" not in body, (
        "the sync owner already seals the memory artifact"
    )


_LEGACY_RETIRED_PATHS = (
    "ops/secrets/capability_broker.py",
    "ops/secrets/capability_client.py",
    "ops/secrets/broker_identity.py",
    "ops/secrets/probe_broker.py",
    "ops/secrets/_archived/capability-broker",
    "ops/graphiti/docker-compose.yml",
    "ops/graphiti/config-docker-neo4j.yaml",
    "ops/graphiti/DEPLOY.md",
    "ops/graphiti/REUSE_MATRIX.md",
    "ops/graphiti/MEMORY_BANK_POLICY.md",
    "ops/graphiti/GATES-002-ACTIVATION.md",
    "ops/graphiti/docs",
    "ops/graphiti/memory-bank-template",
    "ops/hooks/ensure_graphiti_tunnel.sh",
    "intelligence/context-memory/show_context_graphiti.py",
)
_LEGACY_RETIRED_MAKE_TARGETS = frozenset(
    {"capability-check", "capability-broker-preflight", "broker-serve", "graphiti-health"}
)
_LEGACY_LIVE_PATHS = (
    "ops/memory/cli.py",
    "ops/graphiti/hydration/close_session.py",
    "ops/graphiti/hydration/archive_transcript.py",
    "ops/graphiti/hydration/redaction.py",
    "ops/graphiti/hydration/pickup_write.py",
    "ops/graphiti/group_registry.yaml",
    "ops/graphiti/graphiti_gate_lib.py",
    "ops/secrets/capability_bind.py",
    "ops/secrets/capabilities.yaml",
    "ops/secrets/surface_trust.py",
    "ops/secrets/bootstrap_agent_env.sh",
)


def test_legacy_provider_and_broker_are_retired() -> None:
    present = [rel for rel in _LEGACY_RETIRED_PATHS if (ROOT / rel).exists()]
    assert not present, f"retired provider or broker files reappeared: {present}"

    registered: set[str] = set()
    for fragment in sorted(MAKE_DIR.glob("*.mk")):
        registered.update(_assignment_targets(fragment))
        registered.update(_rule_owners(fragment))
    registered.update(_assignment_targets(REPO_MK))
    assert not (registered & _LEGACY_RETIRED_MAKE_TARGETS), "retired Make targets must stay absent"

    # The retirement must not take the live planes with it.
    missing = [rel for rel in _LEGACY_LIVE_PATHS if not (ROOT / rel).exists()]
    assert not missing, f"live Memory or secret-plane files are gone: {missing}"

    bootstrap = _read("ops/secrets/bootstrap_agent_env.sh")
    assert "capability_client" not in bootstrap
    assert "DENIED: raw secret export is prohibited" in bootstrap

    assert "<!-- LEGACY_PROVIDER_AND_BROKER_RETIRED_V1 -->" in _read("AGENTS.md")
    assert "<!-- LEGACY_PROVIDER_AND_BROKER_RETIRED_V1 -->" in _read("CANONICAL_LAW.md")
    assert (ROOT / "reports" / "legacy-retirement" / "retirement-receipt.json").is_file()


# --- Program Execution is an optional consumer of the root graph (P1-CI) ---------

_PE_DIR = "environment/program-execution"
_NOT_INSTALLED = "Program Execution is not installed"
_CAMPAIGN_SCRIPT = "run_campaign.py"


def _make_without_program_execution(tmp_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run make on copies of the root make files in a tree that holds nothing else."""
    if not (tmp_path / "Repo.mk").exists():
        for name in ("Makefile", "Repo.mk"):
            (tmp_path / name).write_bytes((ROOT / name).read_bytes())
        (tmp_path / "ops" / "make").mkdir(parents=True)
        for fragment in MAKE_DIR.glob("*.mk"):
            (tmp_path / "ops" / "make" / fragment.name).write_bytes(fragment.read_bytes())
        (tmp_path / "x.plan.md").write_text("plan\n", encoding="utf-8")
    # `make pr` runs this file: its MAKELEVEL, MAKEFLAGS and WS must not reach this make.
    inherited = ("MAKELEVEL", "MAKEFLAGS", "MFLAGS", "MAKEOVERRIDES", "WS", "INTENT", "TARGET")
    return subprocess.run(
        ["make", "--no-print-directory", *args],
        env={key: value for key, value in os.environ.items() if key not in inherited},
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def test_campaign_targets_refuse_in_one_line_without_program_execution(tmp_path: Path) -> None:
    for args in (
        ("campaign", "x.plan.md"),
        ("campaign",),
        ("campaign-check-input", "INTENT=x.plan.md"),
    ):
        done = _make_without_program_execution(tmp_path, *args)
        assert done.returncode != 0, args
        said = [ln for ln in done.stderr.splitlines() if not ln.startswith("make: ***")]
        assert len(said) == 1 and _NOT_INSTALLED in said[0], (args, done.stderr)
        assert _CAMPAIGN_SCRIPT not in done.stdout + done.stderr, args
    assert _make_without_program_execution(tmp_path, "help").returncode == 0


def test_campaign_targets_run_program_execution_when_it_is_installed(tmp_path: Path) -> None:
    (tmp_path / _PE_DIR).mkdir(parents=True)
    for args in (("campaign", "x.plan.md"), ("campaign-check-input", "INTENT=x.plan.md")):
        done = _make_without_program_execution(tmp_path, "-n", *args)
        assert done.returncode == 0, done.stderr
        assert f"{_PE_DIR}/scripts/run_campaign.py" in done.stdout
        assert _NOT_INSTALLED not in done.stdout


def _container_target(*args: str) -> tuple[str, ...]:
    return ("-f", cto_mode.LCTO_PEC_RUNNER_MAKEFILE, *args, cto_mode.LCTO_PEC_RUNNER_TARGET)


def test_the_container_target_refuses_in_one_line_without_program_execution(
    tmp_path: Path,
) -> None:
    # The interpreter given here leaves a file behind if the target starts anything.
    started = tmp_path / "started"
    interpreter = tmp_path / "interpreter"
    interpreter.write_text(f"#!/bin/sh\ntouch '{started}'\n", encoding="utf-8")
    interpreter.chmod(0o755)
    given = (f"PYTHON={interpreter}", "CAMPAIGN=x.plan.md", f"WS={tmp_path}")
    for args in ((), given, (*given, "DRY_RUN=1")):
        done = _make_without_program_execution(tmp_path, *_container_target(*args))
        assert done.returncode != 0, args
        said = [ln for ln in done.stderr.splitlines() if not ln.startswith("make: ***")]
        assert len(said) == 1 and _NOT_INSTALLED in said[0], (args, done.stderr)
        assert done.stdout == "", args
        assert not started.exists(), args


def test_the_container_target_starts_the_runner_when_it_is_installed(tmp_path: Path) -> None:
    text = (ROOT / cto_mode.LCTO_PEC_RUNNER_MAKEFILE).read_text(encoding="utf-8")
    declared = re.search(r"^PEC_RUNNER := \$\(wildcard \$\(PE_ROOT\)/(\S+)\)$", text, re.MULTILINE)
    assert declared is not None
    # The mode contract names the runner's settings file, which sits beside the runner.
    beside = tmp_path / cto_mode.LCTO_PEC_RUNNER_CONFIG
    runner = beside.with_name(Path(declared[1]).name)
    runner.parent.mkdir(parents=True)
    runner.write_text("import sys\nprint(sys.argv[1:])\n", encoding="utf-8")
    interpreter = f"PYTHON={sys.executable}"
    done = _make_without_program_execution(
        tmp_path, *_container_target(interpreter, "CAMPAIGN=x.plan.md", "WS=w", "DRY_RUN=1")
    )
    assert done.returncode == 0, done.stderr
    ran = ["run", "--campaign", "x.plan.md", "--workspace", "w", "--dry-run"]
    assert done.stdout.splitlines()[-1] == str(ran)
    done = _make_without_program_execution(tmp_path, *_container_target(interpreter, "WS=w"))
    assert done.returncode != 0 and done.stderr.startswith("CAMPAIGN= ")


def _operator_targets() -> list[str]:
    """Every target of the fragment that takes an operator's argument and starts Program
    Execution with it, the container target aside: that one has its own tests above.

    Read from the recipes and not from the guard, so a target without the guard is still
    here and fails.
    """
    text = (ROOT / cto_mode.LCTO_PEC_RUNNER_MAKEFILE).read_text(encoding="utf-8")
    rules = re.findall(r"(?m)^([\w-]+):[^=\n]*\n((?:(?:\t|ifeq|else|endif).*\n)+)", text)
    return [
        target
        for target, recipe in rules
        if "is required" in recipe
        and re.search(r"\$\(PE_ROOT\)/|" + re.escape(_PE_DIR), recipe)
        and target != cto_mode.LCTO_PEC_RUNNER_TARGET
    ]


#: By the target's last word: what stands before the interpreter, the script, its arguments.
_OPERATOR_COMMANDS: dict[str, tuple[list[str], str, list[str]]] = {
    "architecture": (
        ["TARGET=t"],
        _CAMPAIGN_SCRIPT,
        ["--intent", "i", "--until", "execute", "--target", "t", "--target-checkout", "k"],
    ),
    "check": (
        [],
        "compile_architecture_intent.py",
        ["--intent", "i", "--repo-root", "{cwd}", "--target", "t", "--target-checkout", "k"],
    ),
    "publish": ([], _CAMPAIGN_SCRIPT, ["publish", "--campaign", "c", "--task", "T"]),
    "retry": ([], _CAMPAIGN_SCRIPT, ["retry", "--campaign", "c", "--from-base"]),
}


def test_every_operator_target_has_its_expected_command() -> None:
    assert sorted(name.rsplit("-", 1)[1] for name in _operator_targets()) == sorted(
        _OPERATOR_COMMANDS
    )


@pytest.mark.parametrize("target", _operator_targets())
def test_an_operator_target_refuses_without_program_execution_and_is_unchanged_with_it(
    tmp_path: Path, target: str
) -> None:
    started = tmp_path / "started"
    interpreter = tmp_path / "interpreter"
    interpreter.write_text(f"#!/bin/sh\ntouch '{started}'\n", encoding="utf-8")
    interpreter.chmod(0o755)
    values = ("CAMPAIGN=c", "TASK=T", "INTENT=i", "TARGET=t", "TARGET_CHECKOUT=k")
    given = ("-f", cto_mode.LCTO_PEC_RUNNER_MAKEFILE, f"PYTHON={interpreter}", target)
    for args in (given, (*given, *values)):
        done = _make_without_program_execution(tmp_path, *args)
        said = [ln for ln in done.stderr.splitlines() if not ln.startswith("make: ***")]
        assert done.returncode == 2 and done.stdout == "", (args, done.stdout)
        assert len(said) == 1 and _NOT_INSTALLED in said[0], (args, done.stderr)
        assert not started.exists(), args

    # Installed: rendered with `make -n` and never run, because one of them publishes.
    beside = tmp_path / cto_mode.LCTO_PEC_RUNNER_CONFIG
    beside.parent.mkdir(parents=True)
    text = (ROOT / cto_mode.LCTO_PEC_RUNNER_MAKEFILE).read_text(encoding="utf-8")
    declared = re.search(r"^PEC_RUNNER := \$\(wildcard (\S+)\)$", text, re.MULTILINE)
    assert declared is not None
    beside.with_name(Path(declared[1]).name).touch()
    done = _make_without_program_execution(tmp_path, "-n", *given, *values)
    assert done.returncode == 0, done.stderr
    assert _NOT_INSTALLED not in done.stdout
    before, script, arguments = _OPERATOR_COMMANDS[target.rsplit("-", 1)[1]]
    rendered = done.stdout.rsplit("\n)\n", 1)[1].replace("\\\n", " ")
    words = shlex.split(rendered)
    at = len(before) + 1
    assert words[:at] == [*before, str(interpreter)]
    assert Path(words[at]).is_relative_to(_PE_DIR)
    assert Path(words[at]).parts[-2:] == ("scripts", script)
    assert words[at + 1 :] == [arg.format(cwd=tmp_path.resolve()) for arg in arguments]


def test_the_fast_selection_drops_only_the_absent_consumers_paths(tmp_path: Path) -> None:
    def fast() -> list[str]:
        database = _make_without_program_execution(tmp_path, "-pnq", "capabilities").stdout
        found = re.search(r"(?m)^REPO_TEST_FAST_PATHS :?= (.*)$", database)
        assert found is not None
        return found[1].split()

    without = fast()
    (tmp_path / _PE_DIR).mkdir(parents=True)
    installed = fast()  # an installed consumer keeps every path, even one that is missing
    assert set(installed) - set(without) == {
        f"{_PE_DIR}/conformance",
        f"{_PE_DIR}/scripts/tests",
        f"{_PE_DIR}/tests",
        "tests/environment/program_execution",
    }
    assert without == [path for path in installed if path in without]
