#!/usr/bin/env python3
"""Select local publication-gate pytest paths. Never emit repo-root '.'."""

from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import re
import shlex
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = REPO_ROOT / "ops" / "config" / "python-contract.json"

# Documentation suffixes. Selection matches tests by the changed file's name, so
# prose over-selects: a `README.md` edit otherwise names 25 unrelated suites.
DOC_SUFFIXES = (".md",)

# Basenames that appear in too many tests to mean "this file changed".
# Full-path matches still count (`ops/scripts/run_pr_gate.sh` in a test).
_GENERIC_BASENAMES = frozenset(
    {
        "Makefile",
        "makefile",
        "LICENSE",
        "Dockerfile",
        "setup.sh",
        "install.sh",
        "hooks.json",
        ".mcp.json",
        "pyproject.toml",
        "requirements.txt",
        ".gitignore",
        "uv.lock",
        "package.json",
        "tsconfig.json",
        ".pre-commit-config.yaml",
        "CODEOWNERS",
        "CMakeLists.txt",
        "CONTRIBUTING.md",
        "SECURITY.md",
        "AGENTS.md",
        "README.md",
        "TODO.md",
        # A comment that names this workflow is not evidence the workflow's
        # owned suite changed. Full-path matches still count.
        "governance-self-check.yml",
        "expect.yaml",
        "source.yaml",
        "MANIFEST.yaml",
        "MANIFEST.json",
        # Popular hook/settings names appear in too many suites to mean
        # "this file changed". Full-path matches still count. The contract
        # `local_pr_check.generic_basenames` is unioned at select time.
        "l9_hook_exec.sh",
        "session_start_claude_governance.sh",
        "settings.json",
        "settings.template.json",
    }
)

_SKIP_TEST_PARTS = frozenset({".venv", ".git", "node_modules", "fixtures"})


def _load_contract(registry: Path) -> dict:
    data = json.loads(registry.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit("python-contract.json must be an object")
    return data


def _load_suites(registry: Path) -> list[dict]:
    suites = _load_contract(registry).get("suites") or []
    if not isinstance(suites, list):
        raise SystemExit("python-contract.json suites must be a list")
    return [item for item in suites if isinstance(item, dict)]


def _local_pr_check(registry: Path) -> dict:
    block = _load_contract(registry).get("local_pr_check") or {}
    return block if isinstance(block, dict) else {}


def _generic_basenames(registry: Path) -> frozenset[str]:
    extra = _local_pr_check(registry).get("generic_basenames") or []
    if not isinstance(extra, list):
        extra = []
    return _GENERIC_BASENAMES | frozenset(str(item).strip() for item in extra if str(item).strip())


def _shell_owners(registry: Path) -> dict[str, list[str]]:
    raw = _local_pr_check(registry).get("shell_owners") or {}
    if not isinstance(raw, dict):
        return {}
    owners: dict[str, list[str]] = {}
    for path, tests in raw.items():
        key = str(path).strip()
        if not key or not isinstance(tests, list):
            continue
        owners[key] = [str(item).strip() for item in tests if str(item).strip()]
    return owners


def _velocity_exclude(registry: Path) -> frozenset[str]:
    raw = _local_pr_check(registry).get("velocity_exclude") or []
    if not isinstance(raw, list):
        return frozenset()
    return frozenset(str(item).strip() for item in raw if str(item).strip())


def is_dot_owned(suite: dict) -> bool:
    owned = [str(path) for path in (suite.get("owned_paths") or [])]
    return "." in owned


def path_under(path: str, root: str) -> bool:
    if root in {".", ""}:
        return False
    return path == root or path.startswith(root.rstrip("/") + "/")


def skill_mirror_tests(changed: str, *, repo_root: Path = REPO_ROOT) -> str | None:
    """`tests/skills/<name>/` for a change under `skills/<name>/scripts/`.

    Skill tests live in a mirror tree whose directory spells the skill name with
    underscores, so stem inference never finds them. A change to
    `skills/l9-pr-remediation/scripts/protocol.py` selected only the
    skill-contracts `skills` target, and PR #688 merged a constant that broke
    four tests in `tests/skills/l9_pr_remediation/` without running them.
    """
    parts = Path(changed).parts
    if len(parts) < 4 or parts[0] != "skills" or parts[2] != "scripts":
        return None
    mirror = Path("tests") / "skills" / parts[1].replace("-", "_")
    return mirror.as_posix() if (repo_root / mirror).is_dir() else None


def infer_test_path(changed: str, *, repo_root: Path = REPO_ROOT) -> str | None:
    name = Path(changed).name
    if not changed.endswith(".py"):
        return None
    if name.startswith("test_") or "/tests/" in changed:
        return changed
    stem = Path(changed).stem
    parent = Path(changed).parent
    candidates = [
        Path("tests") / parent / f"test_{stem}.py",
        parent / "tests" / f"test_{stem}.py",
        parent / f"test_{stem}.py",
    ]
    for candidate in candidates:
        if (repo_root / candidate).is_file():
            return candidate.as_posix()
    return None


def root_collect_ignores(repo_root: Path = REPO_ROOT) -> list[str]:
    """`collect_ignore` from the root conftest — what the repo-root suite never collects.

    Read rather than restated so there is one list, not two that drift. The
    conftest assigns a literal, so the value is taken from the AST instead of
    importing the module.
    """
    conftest = repo_root / "conftest.py"
    if not conftest.is_file():
        return []
    try:
        tree = ast.parse(conftest.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return []
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else []
        if not any(isinstance(item, ast.Name) and item.id == "collect_ignore" for item in targets):
            continue
        try:
            value = ast.literal_eval(node.value)
        except ValueError:
            return []
        return [str(item) for item in value if isinstance(item, str)]
    return []


def root_addopts_ignores(repo_root: Path = REPO_ROOT) -> list[str]:
    """`--ignore=` paths from pyproject `addopts` — the other half of what root pytest skips.

    The root conftest's `collect_ignore` and pytest's `addopts --ignore=` are two
    spellings of one contract: `non_test_exclusions` in
    `ops/config/python-contract.json`. Reading only the conftest half is exactly
    the drift `root_collect_ignores` warns about, and it had a live consequence.

    `workflows/dags/test_pipeline_dag.py` is declared a non-test exclusion and
    implemented in `addopts`, so `_drop_unrunnable` never saw it. A PR touching
    that file therefore selected it as its own target (`infer_test_path` returns
    any `test_*.py` unchanged), and an explicitly-named argument overrides
    `--ignore` — so pytest imported the DAG module that `--ignore` exists to keep
    out. Under xdist each worker imported it after `workflows.dags` was already
    loaded, raising "DAG with ID 'test-pipeline-v1' already registered" once per
    worker.
    """
    pyproject = repo_root / "pyproject.toml"
    if not pyproject.is_file():
        return []
    try:
        config = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return []
    addopts = config.get("tool", {}).get("pytest", {}).get("ini_options", {}).get("addopts", "")
    if isinstance(addopts, list):
        tokens: list[str] = [str(item) for item in addopts]
    elif isinstance(addopts, str):
        try:
            tokens = shlex.split(addopts)
        except ValueError:
            return []
    else:
        return []
    ignores: list[str] = []
    for index, token in enumerate(tokens):
        if token.startswith("--ignore="):
            ignores.append(token.split("=", 1)[1])
        elif token == "--ignore" and index + 1 < len(tokens):
            ignores.append(tokens[index + 1])
    return [item for item in ignores if item]


def root_norecursedirs(repo_root: Path = REPO_ROOT) -> list[str]:
    """`norecursedirs` globs from pyproject — the third form of what root pytest skips.

    pytest never descends into a directory whose basename matches one of these
    patterns, but an explicitly named file beneath it is still collected. The
    conftest ``collect_ignore`` list and ``addopts --ignore`` were honoured and
    this was not, so a changed path that a test under ``skills/_archived/``
    mentioned by name selected that archived test, and repo-root pytest failed
    importing it (``skills/_archived/l9-idea-foundry/.../test_factory_qualification.py``,
    whose sibling module only resolves under its own loader).
    """
    pyproject = repo_root / "pyproject.toml"
    if not pyproject.is_file():
        return []
    try:
        config = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return []
    raw = config.get("tool", {}).get("pytest", {}).get("ini_options", {}).get("norecursedirs", [])
    if isinstance(raw, str):
        raw = raw.split()
    return [str(item) for item in raw if str(item)]


def _under_norecursedir(path: str, patterns: list[str]) -> bool:
    """True when a directory component of *path* matches a `norecursedirs` glob."""
    return any(
        fnmatch.fnmatch(part, pattern) for part in Path(path).parts[:-1] for pattern in patterns
    )


def _has_pytest_owner(path: str, suites: list[dict]) -> bool:
    """A non-root *pytest* suite owns ``path`` and can collect it.

    A ``command`` / ``command_sequence`` suite (skill self-tests, the Wave 3
    orchestrator) runs its owned paths through its own entrypoint and takes no
    pytest file arguments, so its ownership does not make a root-ignored path
    collectable: handed to repo-root pytest, the explicit argument overrides
    ``collect_ignore`` and the import fails (``skills/_archived/**`` tests).
    """
    return any(
        not is_dot_owned(suite)
        and str(suite.get("kind") or "pytest") == "pytest"
        and any(
            path_under(path, str(root)) or path_under(str(root), path) or path == str(root)
            for root in (suite.get("owned_paths") or [])
        )
        for suite in suites
    )


def _drop_unrunnable(selected: list[str], suites: list[dict]) -> tuple[list[str], list[str]]:
    """Split off targets no pytest suite can actually collect.

    A path the root conftest excludes belongs to a dedicated suite (Program
    Execution's tests run under their own python-contract suites).
    Handing it to the repo-root suite as an explicit argument overrides that
    exclusion and fails on import, so it is not a valid scoped publication-gate target unless a
    non-root suite owns it.

    Every spelling of the exclusion counts. A path ignored via pyproject
    `addopts` or under a `norecursedirs` directory is as unrunnable as one in the
    conftest's `collect_ignore`, and an explicit argument overrides each of them.
    """
    ignores = root_collect_ignores() + root_addopts_ignores()
    norecurse = root_norecursedirs()
    keep: list[str] = []
    dropped: list[str] = []
    for path in selected:
        ignored = any(path_under(path, root) or path == root for root in ignores)
        ignored = ignored or _under_norecursedir(path, norecurse)
        if ignored and not _has_pytest_owner(path, suites):
            dropped.append(path)
        else:
            keep.append(path)
    return keep, dropped


def tests_referencing(changed: str, tests_dir: Path, *, repo_root: Path = REPO_ROOT) -> list[str]:
    """Test files that actually name this module.

    A source file with no `test_<stem>.py` twin used to pull in its entire
    sibling tests/ directory. One unmatched file under
    environment/program-execution/scripts/ therefore selected every PE script
    test — smoke campaigns and worker lifecycles included — for a change that
    touched none of them. Tests that mention the module by name are the ones
    that can plausibly break. When none do, return empty — do not fall back
    to the whole directory.
    """
    stem = Path(changed).stem
    if not stem:
        return []
    # Leading boundary only. A trailing \b would miss `campaign_input_module`,
    # which is exactly how the tests that exercise `campaign_input` name it —
    # and missing them is what sends the whole directory back into the run.
    needle = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(stem)}")
    found: list[str] = []
    for path in sorted(tests_dir.rglob("test_*.py")):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if needle.search(text):
            found.append(path.relative_to(repo_root).as_posix())
    return found


def _iter_test_modules(repo_root: Path) -> list[Path]:
    """Test modules that can name a changed file. Skip venv, git, fixtures."""
    found: list[Path] = []
    roots = [
        repo_root / "tests",
        repo_root / "ops" / "scripts" / "tests",
        repo_root / "environment",
        repo_root / "skills",
    ]
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("test_*.py"):
            if any(part in _SKIP_TEST_PARTS for part in path.parts):
                continue
            found.append(path)
    return found


def tests_naming_path(
    changed: str,
    *,
    repo_root: Path = REPO_ROOT,
    generic_basenames: frozenset[str] | None = None,
) -> list[str]:
    """Test files that name a non-Python changed file.

    A shell script, workflow, or config file has no `test_<stem>.py` twin, so
    stem inference finds nothing and the file used to contribute no targets at
    all. Tests still assert *about* such files by naming them — the swallowed
    failure ratchet keys SWALLOW_BASELINE on 'ops/scripts/run_pr_gate.sh', and
    a change to that script is exactly what it exists to catch.

    Full-path matches always count. Basename-only matches also count when the
    basename is not generic, including a path that already names its
    directory. Generic names (`Makefile`, `hooks.json`, …) never match by
    basename.
    Documentation markdown is excluded (same as before).
    """

    target = changed.strip()
    if not target:
        return []
    if target.endswith(".md"):
        return []
    names = _GENERIC_BASENAMES if generic_basenames is None else generic_basenames
    basename = Path(target).name
    if basename in names and "/" not in target:
        return []
    skip_basename = basename in names
    by_path: list[str] = []
    by_name: list[str] = []
    for path in sorted(_iter_test_modules(repo_root)):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        relative = path.relative_to(repo_root).as_posix()
        if target in text:
            by_path.append(relative)
        elif basename and not skip_basename and basename in text:
            by_name.append(relative)
    return by_path + [item for item in by_name if item not in by_path]


def select_pr_pytest_paths(changed: list[str], *, registry: Path = REGISTRY_PATH) -> list[str]:
    """Return explicit pytest targets for the local publication-gate profile."""
    py_changed = [path for path in changed if path.endswith(".py")]
    # A non-Python change is not an untested change. Shell scripts, workflows
    # and config files are asserted about by name, so they select the tests
    # that name them; without this a `.sh` edit selected nothing and shipped
    # straight to CI.
    #
    # Prose is the exception. Documentation is not executable, and matching by
    # name over-selects wildly: 25 test files mention `README.md`, so a
    # README-only edit pulled in 25 unrelated suites and broke the
    # markdown-only-is-an-empty-mapped-set contract that lets CI skip pytest
    # for a docs PR. Selection is by name, so a doc's name is not evidence.
    other_changed = [
        path for path in changed if not path.endswith(".py") and not path.endswith(DOC_SUFFIXES)
    ]
    if not py_changed and not other_changed:
        return []
    suites = _load_suites(registry)
    generic = _generic_basenames(registry)
    owners = _shell_owners(registry)
    exclude = _velocity_exclude(registry)
    selected: list[str] = []
    missing: list[str] = []
    for path in other_changed:
        for target in tests_naming_path(path, generic_basenames=generic):
            if target not in selected:
                selected.append(target)
        for owner in owners.get(path, []):
            if owner not in selected:
                selected.append(owner)
    for path in py_changed:
        if Path(path).name == "conftest.py":
            # Fixture module, not a collectable test. Passing it as an explicit
            # target collides with tests/**/conftest.py (import file mismatch).
            continue
        # Added on top of every other selection: the branches below each end
        # in `continue` and know nothing of the mirror tree.
        mirror = skill_mirror_tests(path)
        if mirror and mirror not in selected:
            selected.append(mirror)
        inferred = infer_test_path(path)
        if inferred:
            if inferred not in selected:
                selected.append(inferred)
            continue
        tests_dir = Path(path).parent / "tests"
        if (REPO_ROOT / tests_dir).is_dir():
            referencing = tests_referencing(path, REPO_ROOT / tests_dir)
        else:
            referencing = []
        if referencing:
            for target in referencing:
                if target not in selected:
                    selected.append(target)
            # The source file itself is not a pytest target: collecting a
            # non-test module yields nothing and only lengthens the command.
            missing.append(path)
            continue
        owners = [
            suite
            for suite in suites
            if not is_dot_owned(suite)
            and any(path_under(path, str(root)) for root in (suite.get("owned_paths") or []))
        ]
        if owners:
            for suite in owners:
                for root in suite.get("owned_paths") or []:
                    text = str(root)
                    if text and text != "." and text not in selected:
                        selected.append(text)
            continue
        missing.append(path)
    if "." in selected:
        raise SystemExit("select_pr_pytest_paths refused to emit repo-root '.'")
    # A directory target already collects everything beneath it; listing the
    # files too just makes the command longer than the work it describes.
    directories = [item for item in selected if not item.endswith(".py")]
    selected = [
        item
        for item in selected
        if item in directories or not any(path_under(item, root) for root in directories)
    ]
    selected, unrunnable = _drop_unrunnable(selected, suites)
    if exclude:
        selected = [item for item in selected if item not in exclude]
    if missing:
        still_missing = [path for path in missing if path not in unrunnable]
        if still_missing:
            print(
                "NOTE: no inferred test for "
                + ", ".join(still_missing)
                + "; no directory fallback (named tests only)",
                file=sys.stderr,
            )
    if unrunnable:
        print(
            "NOTE: not a repo-root pytest target (excluded by root conftest collect_ignore "
            "or pyproject addopts --ignore, owned by a non-pytest loader): "
            + ", ".join(unrunnable),
            file=sys.stderr,
        )
    # Sorted, so every directory's targets are contiguous. pytest builds its
    # collection tree in argument order: `a/memory/x.py a/y.py a/memory/z.py`
    # yields two `Dir memory` nodes, and the second one does not carry that
    # directory's conftest fixtures (`fixture 'bound' not found` across
    # tests/ops/memory). Lexicographic order cannot interleave a parent
    # directory's file between two of a child directory's.
    return sorted(selected)


def _read_changed(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def unsafe_changed_path(path: str) -> str | None:
    """Reject a changed-file entry that could escape the workspace or be a pytest flag."""
    if path.startswith("-"):
        return "path must not be a pytest argument"
    if path.startswith(("/", "\\")):
        return "path must be repository-relative"
    if "\x00" in path:
        return "path contains NUL"
    parts = path.replace("\\", "/").split("/")
    if any(part == ".." for part in parts):
        return "path escapes the workspace"
    return None


def scope_refusal(changed: list[str]) -> str | None:
    """Return why a changed-file list cannot be selected, or None when it can."""
    if not changed:
        return "changed-file list is empty"
    for path in changed:
        reason = unsafe_changed_path(path)
        if reason is not None:
            return f"{reason}: {path}"
    return None


def classify_pr_scope(
    changed: list[str], *, registry: Path = REGISTRY_PATH
) -> tuple[str, list[str]]:
    """Classify one changed-file list as SELECTED, CRITICAL_ONLY, or UNKNOWN.

    SELECTED carries the explicit pytest targets. CRITICAL_ONLY is a
    documentation-only list: no suite is selected and the caller runs the
    bound contract witness. UNKNOWN is an empty or unsafe list; the caller
    exits nonzero and must not substitute ``--profile ci``.
    """
    if scope_refusal(changed) is not None:
        return "UNKNOWN", []
    selected = select_pr_pytest_paths(changed, registry=registry)
    # A deleted file is still a change: it selects the tests that name or import
    # it, so a test still importing a deleted module runs and fails. A deleted
    # test file itself is not a target pytest can collect. Suite directories
    # come from the registry, which the drift validator owns.
    gone = [item for item in selected if item.endswith(".py") and not (REPO_ROOT / item).exists()]
    if gone:
        selected = [item for item in selected if item not in gone]
        print("NOTE: deleted, not a pytest target: " + ", ".join(gone), file=sys.stderr)
    if selected:
        return "SELECTED", selected
    if all(path.endswith(DOC_SUFFIXES) for path in changed):
        return "CRITICAL_ONLY", []
    return "SELECTED", selected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--changed-file", type=Path, required=True)
    parser.add_argument("--registry", type=Path, default=REGISTRY_PATH)
    args = parser.parse_args(argv)
    for item in select_pr_pytest_paths(_read_changed(args.changed_file), registry=args.registry):
        print(item)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
