#!/usr/bin/env python3
"""Canonical, fail-closed orchestrator for Cursor-Governance Python test suites.

This is the single implementation of suite orchestration. It reads the declarative
registry at ops/config/python-contract.json, strictly validates it, and executes the
declared suites in order under two profiles:

    --profile local   forwards operator pytest arguments (default);
                      with --changed-file, injects ``-n auto --dist loadgroup``
                      when two or more pytest files are selected (CI already
                      declares xdist)
    --profile ci      applies the locked coverage / xdist / timeout arguments.
                      Refused when GITHUB_EVENT_NAME=pull_request.

Guarantees:
  * repository root is resolved from this script's location, never the caller's cwd
  * working directories and owned paths are confined under the repository root
  * each suite runs with its own declared env and working directory, so package
    PYTHONPATH collisions are isolated per suite
  * pytest, opaque command, and fresh-process command_sequence suites are supported
  * user pytest arguments are appended only to suites that explicitly permit it
  * exit status is propagated exactly; the first nonzero suite result is preserved
  * a red run ends stderr with the failed suites and, for pytest suites, the names
    of their failed, errored and unfinished tests
  * cancellation, timeout, missing command, malformed registry, and unknown state
    are never reinterpreted as success
  * a suite whose ``optional_consumer_root`` folder is absent is reported ABSENT and
    not run; with the folder present the drift validator requires every listed path

The registry is topology only. Exact dependency versions live in pyproject.toml and
are mirrored in requirements.txt; this runner never edits repository files.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

# Default: the governance root this script was loaded from. That is correct when
# the tree being tested is the tree the runner lives in, which is every consumer
# publish and every CI run.
#
# It is wrong in exactly one shape, and that shape is supported doctrine (rule 49
# §7): publishing from a second clone of the governance repo. There `make pr`
# runs the Makefile from $GOV while the changed files -- and their tests -- live
# in $WS. Selection then reads one tree and execution runs in another, so a test
# added in the workspace is reported as "no tests ran" and the gate fails on work
# that is present and passing. Measured 2026-08-27: three selected test files,
# repo_root=$GOV, exit 4.
#
# --repo-root closes that gap by letting the caller name the tree, the same way
# sync_generated_artifacts.py already takes --root "$WS" from the same gate.
REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = REPO_ROOT / "ops" / "config" / "python-contract.json"


def _rebind_repo_root(root: Path) -> str | None:
    """Point the runner at `root`. Returns an error string, or None on success.

    Fails closed rather than falling back: a caller that names a root which is
    not a governance tree has a wiring bug, and silently testing a different
    tree than the one requested is the failure mode this whole change exists to
    remove.
    """
    global REPO_ROOT, REGISTRY_PATH  # noqa: PLW0603 - module-level contract, set once at startup

    resolved = root.expanduser().resolve()
    if not resolved.is_dir():
        return f"--repo-root is not a directory: {resolved}"
    registry = resolved / "ops" / "config" / "python-contract.json"
    if not registry.is_file():
        return (
            f"--repo-root is not a governance root (no ops/config/python-contract.json): {resolved}"
        )

    REPO_ROOT = resolved
    REGISTRY_PATH = registry
    return None


PROFILES = ("local", "ci")
SUITE_KINDS = ("pytest", "command", "command_sequence")
XDIST_MIN_SCOPED_FILES = 2
ALLOWED_ENV_SUBSTITUTIONS = {"REPO_ROOT"}
ALLOWED_ARGV_SUBSTITUTIONS = {"REPO_ROOT", "PYTHON"}
REQUIRED_SUITE_FIELDS = (
    "id",
    "kind",
    "working_directory",
    "owned_paths",
    "env",
    "append_user_pytest_args",
    "allow_exit_5",
    "profiles",
)
REQUIRED_TOP_LEVEL = (
    "schema_version",
    "import_map",
    "required_dev_distributions",
    "non_test_exclusions",
    "suites",
)

_SUBSTITUTION_RE = re.compile(r"\$\{([A-Z_]+)\}")

# Bounded timeout for a single subprocess. A safety net only: the CI job and the
# per-test pytest --timeout already bound normal execution well below this.
#
# 2100 s (2026-12-13, operator-approved temporary protection; was 1800). Under a
# merge group Core escalates to the whole suite, and repo-root under --profile ci
# measured 841 s in one group and 1521 s in another under queue load (merge-group
# runs 49135385713 and 49137276990), 85% of the old backstop. The enclosing Core
# "Analyze (central Core)" job is bounded at timeout-minutes: 45 (2700 s), and the
# rest of that job (setup, validate, check and the five later suites) measured
# about 500 s, so a backstop above roughly 2200 s would never fire there: the job
# would be cancelled first, without this runner's named suite and exit 124. 2100 s
# keeps the suite's own failure ahead of the job limit. This is not the CI
# performance fix (splitting repo-root is); per-test --timeout is unchanged.
SUITE_TIMEOUT_SECONDS = 2100

#: The pytest plugin a full run of a shard suite loads (ops/pytest_shard.py),
#: with its --l9-shard option. Nothing else loads it.
SHARD_PLUGIN = "ops.pytest_shard"

#: The pytest plugin run_suites loads into every pytest suite to learn which
#: tests failed, and its directory. The directory is this runner's own, not the
#: tree under test, so an older --repo-root tree still gets names.
FAILED_TESTS_PLUGIN = "l9_failed_tests"
FAILED_TESTS_PLUGIN_DIR = Path(__file__).resolve().parents[1] / "pytest_plugins"

# Core's release builder reports the last 2000 characters of stderr. The whole
# closing summary stays under this limit; the rest is for the lines make adds.
STDERR_SUMMARY_LIMIT = 1700
FAILED_TESTS_SHOWN = 10
NODE_ID_LIMIT = 200

# Bound for the short pre-suite drift validator and the docs-only critical witness.
# Kept at the previous 1800 s: the suite backstop above moved for repo-root, not
# for these runs, which fail closed with exit 2 on TimeoutExpired.
AUXILIARY_TIMEOUT_SECONDS = 1800


class RegistryError(Exception):
    """Raised when the registry is structurally invalid. Always fail closed."""


def _load_json(path: Path) -> Any:
    if not path.is_file():
        msg = f"registry not found: {path}"
        raise RegistryError(msg)
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as exc:
        msg = f"registry is not valid JSON: {exc}"
        raise RegistryError(msg) from exc


def _confined(relative: str) -> Path:
    """Resolve a repository-relative path and prove it stays under REPO_ROOT."""
    if os.path.isabs(relative):
        msg = f"path must be repository-relative, not absolute: {relative!r}"
        raise RegistryError(msg)
    resolved = (REPO_ROOT / relative).resolve()
    if resolved != REPO_ROOT and REPO_ROOT not in resolved.parents:
        msg = f"path escapes repository root: {relative!r}"
        raise RegistryError(msg)
    return resolved


def _check_substitutions(value: str, allowed: set[str], context: str) -> None:
    for name in _SUBSTITUTION_RE.findall(value):
        if name not in allowed:
            msg = f"unsupported substitution ${{{name}}} in {context}"
            raise RegistryError(msg)


def _substitute(value: str, mapping: dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in mapping:
            msg = f"unsupported substitution ${{{name}}}"
            raise RegistryError(msg)
        return mapping[name]

    return _SUBSTITUTION_RE.sub(replace, value)


def _validate_argv_tokens(tokens: Any, context: str) -> None:
    if not isinstance(tokens, list) or not tokens:
        msg = f"{context} must be a non-empty argv list"
        raise RegistryError(msg)
    for token in tokens:
        if not isinstance(token, str) or token == "":
            msg = f"{context} contains a non-string or empty argv token"
            raise RegistryError(msg)
        _check_substitutions(token, ALLOWED_ARGV_SUBSTITUTIONS, context)


def validate_registry(registry: Any) -> list[dict[str, Any]]:
    """Strictly validate the registry and return the ordered suite list."""
    if not isinstance(registry, dict):
        msg = "registry root must be a JSON object"
        raise RegistryError(msg)
    for key in REQUIRED_TOP_LEVEL:
        if key not in registry:
            msg = f"registry missing required top-level key: {key}"
            raise RegistryError(msg)

    suites = registry["suites"]
    if not isinstance(suites, list) or not suites:
        msg = "registry 'suites' must be a non-empty list"
        raise RegistryError(msg)

    seen_ids: set[str] = set()
    for index, suite in enumerate(suites):
        if not isinstance(suite, dict):
            msg = f"suite #{index} is not an object"
            raise RegistryError(msg)
        for field in REQUIRED_SUITE_FIELDS:
            if field not in suite:
                msg = f"suite #{index} missing required field: {field}"
                raise RegistryError(msg)

        suite_id = suite["id"]
        if not isinstance(suite_id, str) or not suite_id:
            msg = f"suite #{index} has an invalid id"
            raise RegistryError(msg)
        if suite_id in seen_ids:
            msg = f"duplicate suite id: {suite_id}"
            raise RegistryError(msg)
        seen_ids.add(suite_id)

        kind = suite["kind"]
        if kind not in SUITE_KINDS:
            msg = f"suite {suite_id} has unknown kind: {kind}"
            raise RegistryError(msg)

        if not isinstance(suite["allow_exit_5"], bool):
            msg = f"suite {suite_id} allow_exit_5 must be a boolean"
            raise RegistryError(msg)
        if not isinstance(suite["append_user_pytest_args"], bool):
            msg = f"suite {suite_id} append_user_pytest_args must be a boolean"
            raise RegistryError(msg)
        if kind != "pytest" and suite["append_user_pytest_args"]:
            msg = f"suite {suite_id} may not append user pytest args to a {kind} suite"
            raise RegistryError(msg)

        _confined(suite["working_directory"])

        owned = suite["owned_paths"]
        if not isinstance(owned, list) or not owned:
            msg = f"suite {suite_id} owned_paths must be a non-empty list"
            raise RegistryError(msg)
        for owned_path in owned:
            if not isinstance(owned_path, str) or not owned_path:
                msg = f"suite {suite_id} has an invalid owned_path"
                raise RegistryError(msg)
            _confined(owned_path)

        env = suite["env"]
        if not isinstance(env, dict):
            msg = f"suite {suite_id} env must be an object"
            raise RegistryError(msg)
        for env_key, env_value in env.items():
            if not isinstance(env_key, str) or not isinstance(env_value, str):
                msg = f"suite {suite_id} env entries must be strings"
                raise RegistryError(msg)
            _check_substitutions(env_value, ALLOWED_ENV_SUBSTITUTIONS, f"{suite_id} env")

        profiles = suite["profiles"]
        if not isinstance(profiles, dict):
            msg = f"suite {suite_id} profiles must be an object"
            raise RegistryError(msg)
        for profile in PROFILES:
            if profile not in profiles:
                msg = f"suite {suite_id} missing profile: {profile}"
                raise RegistryError(msg)
            argv = profiles[profile].get("argv") if isinstance(profiles[profile], dict) else None
            context = f"{suite_id}:{profile}"
            if kind == "command_sequence":
                if not isinstance(argv, list) or not argv:
                    msg = f"{context} command_sequence argv must be a non-empty list of commands"
                    raise RegistryError(msg)
                for command in argv:
                    _validate_argv_tokens(command, context)
            elif kind == "command":
                _validate_argv_tokens(argv, context)
            else:  # pytest
                if not isinstance(argv, list):
                    msg = f"{context} pytest argv must be a list"
                    raise RegistryError(msg)
                for token in argv:
                    if not isinstance(token, str):
                        msg = f"{context} pytest argv contains a non-string token"
                        raise RegistryError(msg)

        if "shard" in suite:
            _validate_shard(suite_id, kind, suite["shard"])

    return suites


def _optional_consumer_absent(suite: dict[str, Any]) -> bool:
    """True when the suite's optional consumer is not installed: its root is absent."""
    consumer = suite.get("optional_consumer_root")
    if not isinstance(consumer, str) or not consumer:
        return False
    path = REPO_ROOT / consumer
    return not path.exists() and not path.is_symlink()


def _load_shard_module() -> Any:
    """``ops/pytest_shard.py`` of the tree under test."""

    script = REPO_ROOT / "ops" / "pytest_shard.py"
    if not script.is_file():
        script = Path(__file__).resolve().parents[1] / "pytest_shard.py"
    spec = importlib.util.spec_from_file_location("l9_pytest_shard", script)
    if spec is None or spec.loader is None:
        msg = f"pytest shard module missing: {script}"
        raise RegistryError(msg)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _validate_shard(suite_id: str, kind: str, spec: Any) -> None:
    """A shard is a pytest suite with a ``<index>/<count>`` spec."""

    if kind != "pytest":
        msg = f"suite {suite_id} is a {kind} suite; only a pytest suite is sharded"
        raise RegistryError(msg)
    shards = _load_shard_module()
    try:
        shards.parse(spec)
    except shards.ShardSpecError as exc:
        msg = f"suite {suite_id}: {exc}"
        raise RegistryError(msg) from exc


def _shard_index(suite: dict[str, Any]) -> int | None:
    spec = suite.get("shard")
    if spec is None:
        return None
    index, _count = _load_shard_module().parse(spec)
    return int(index)


# Host `make pr` may export these. A poisoned parent must not skip overlap
# tests or change remediates/stacking mid-suite. Empty is not unset: the
# checker treats empty PR_OVERLAP as block, but ignore must be dropped.
CEREMONY_KNOBS: tuple[str, ...] = (
    "PR_OVERLAP",
    "PR_OVERLAP_TELEMETRY",
    "PR_STACK",
    "PR_REMEDIATE",
)


def local_changed_file_xdist_args(
    profile: str,
    scoped_paths: list[str] | None,
    user_args: list[str],
) -> list[str]:
    """Return local xdist args for changed-file runs with two or more tests.

    CI profiles already declare xdist in registry argv. command and
    command_sequence suites never see these args (append_user_pytest_args is
    false). A one-file selection stays serial so worker spawn cannot dominate.

    ``--dist loadgroup`` honors ``pytest.mark.xdist_group`` so files that share
    one on-disk state file (GMP executor state) do not clobber each other.
    """
    if profile != "local" or scoped_paths is None:
        return []
    if "-n" in user_args:
        return []
    files = [path for path in scoped_paths if path.endswith((".py", ".pyi"))]
    if len(files) < XDIST_MIN_SCOPED_FILES:
        return []
    return ["-n", "auto", "--dist", "loadgroup"]


def strip_ceremony_knobs(env: dict[str, str]) -> dict[str, str]:
    """Return a copy with publish-path knobs removed (not set empty)."""
    out = dict(env)
    for key in CEREMONY_KNOBS:
        out.pop(key, None)
    return out


def _suite_env(suite: dict[str, Any], mapping: dict[str, str]) -> dict[str, str]:
    env = strip_ceremony_knobs(dict(os.environ))
    for key, value in suite["env"].items():
        env[key] = _substitute(value, mapping)
    return env


def _run_subprocess(argv: list[str], cwd: Path, env: dict[str, str]) -> int:
    try:
        completed = subprocess.run(  # noqa: S603 - argv is a validated list, never a shell string
            argv,
            cwd=str(cwd),
            env=env,
            timeout=SUITE_TIMEOUT_SECONDS,
            check=False,
        )
    except FileNotFoundError:
        print(f"[runner] ERROR: command not found: {argv[0]}", file=sys.stderr)
        return 127
    except subprocess.TimeoutExpired:
        print(f"[runner] ERROR: timed out after {SUITE_TIMEOUT_SECONDS}s: {argv}", file=sys.stderr)
        return 124
    return completed.returncode


def _run_recording_failed_tests(
    argv: list[str], cwd: Path, env: dict[str, str], failed_tests: list[tuple[str, str]]
) -> int:
    """Run ``python -m pytest ...`` and add its failed tests to ``failed_tests``."""
    paths = [env["PYTHONPATH"]] if env.get("PYTHONPATH") else []
    env = {**env, "PYTHONPATH": os.pathsep.join([*paths, str(FAILED_TESTS_PLUGIN_DIR)])}
    with tempfile.TemporaryDirectory(prefix="l9-failed-tests-") as directory:
        record = Path(directory) / "events.jsonl"
        plugin = ["-p", FAILED_TESTS_PLUGIN, f"--l9-failed-tests={record}"]
        code = _run_subprocess([*argv[:3], *plugin, *argv[3:]], cwd, env)
        failed_tests.extend(_read_failed_tests(record))
    return code


def _plain_node_id(node_id: str) -> str:
    """The node id without the ``@group`` xdist's loadgroup scheduler appends."""
    at = node_id.rfind("@")
    if at > max(node_id.rfind("]"), node_id.rfind("::")) >= 0:
        node_id = node_id[:at]
    return node_id.encode("ascii", "backslashreplace").decode("ascii")


def _read_failed_tests(record: Path) -> list[tuple[str, str]]:
    """``(label, node id)`` of each red test, in order, each test once.

    A test that started and did not finish is UNFINISHED only when the session
    never ended: the process was killed or exited while that test ran.
    """
    try:
        lines = record.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    failed: dict[str, str] = {}
    running: dict[str, None] = {}
    ended = False
    for line in lines:
        try:
            event, node_id = json.loads(line)
        except ValueError:  # a line cut short by the kill
            continue
        node_id = _plain_node_id(node_id)
        if event == "START":
            running[node_id] = None
        elif event == "FINISH":
            running.pop(node_id, None)
        elif event == "END":
            ended = True
        else:
            failed.setdefault(node_id, event)
    if not ended:
        for node_id in running:
            failed.setdefault(node_id, "UNFINISHED")
    return [(label, node_id) for node_id, label in failed.items()]


def _clip(text: str, limit: int) -> str:
    """``text`` in at most ``limit`` characters, keeping the file and the test name."""
    if len(text) <= limit:
        return text
    head = (limit - 3) // 2
    return f"{text[:head]}...{text[-(limit - 3 - head) :]}"


def _failed_test_lines(failed_tests: list[tuple[str, str]], room: int) -> list[str]:
    """At most FAILED_TESTS_SHOWN names in ``room`` characters, then ``and N more``."""

    def more(count: int) -> str:
        return f"[runner]   and {count} more"

    lines: list[str] = []
    for label, node_id in failed_tests[:FAILED_TESTS_SHOWN]:
        left = len(failed_tests) - len(lines) - 1
        available = room - (len(more(left)) + 1 if left else 0)
        prefix = f"[runner]   {label} "
        width = NODE_ID_LIMIT
        if not lines:  # the first name is always shown, clipped to fit
            width = min(width, max(available - len(prefix) - 1, 20))
        line = prefix + _clip(node_id, width)
        if lines and len(line) + 1 > available:
            break
        lines.append(line)
        room -= len(line) + 1
    if len(lines) < len(failed_tests):
        lines.append(more(len(failed_tests) - len(lines)))
    return lines


def _failure_summary(red: list[tuple[str, int, list[tuple[str, str]]]], closing: str) -> list[str]:
    """The last stderr lines of a red run, within STDERR_SUMMARY_LIMIT.

    The room left by the suite lines is shared evenly by the suites that have
    names to print; what one leaves unused goes to the next.
    """
    headers = [f"[runner] FAILED suite={suite_id} exit={code}" for suite_id, code, _ in red]
    room = STDERR_SUMMARY_LIMIT - sum(len(line) + 1 for line in [*headers, closing])
    waiting = sum(1 for _, _, names in red if names)
    summary: list[str] = []
    for header, (_, _, names) in zip(headers, red, strict=True):
        summary.append(header)
        if names:
            lines = _failed_test_lines(names, room // waiting)
            room -= sum(len(line) + 1 for line in lines)
            waiting -= 1
            summary += lines
    return [*summary, closing]


def _normalize_exit(code: int, allow_exit_5: bool, suite_id: str) -> int:
    if code == 5 and allow_exit_5:
        print(f"[runner] NOTICE: suite {suite_id} collected zero tests (exit 5, allowed)")
        return 0
    return code


def _load_selector() -> Any:
    script = REPO_ROOT / "ops" / "scripts" / "select_pr_pytest_paths.py"
    if not script.is_file():
        script = Path(__file__).with_name("select_pr_pytest_paths.py")
    spec = importlib.util.spec_from_file_location("select_pr_pytest_paths", script)
    if spec is None or spec.loader is None:
        msg = f"pytest path selector missing: {script}"
        raise RegistryError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _read_changed(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


_IGNORE_PREFIX = "--ignore="


def _root_suite_ignores(suite: dict[str, Any]) -> list[str]:
    """Roots the dot-owned suite excludes from its own full run, every profile."""
    roots: list[str] = []
    for profile in (suite.get("profiles") or {}).values():
        for token in profile.get("argv") or []:
            if isinstance(token, str) and token.startswith(_IGNORE_PREFIX):
                root = token[len(_IGNORE_PREFIX) :].strip().rstrip("/")
                if root and root not in roots:
                    roots.append(root)
    return roots


def _non_dot_roots(suites: list[dict[str, Any]], selector: Any) -> list[str]:
    """Roots the repo-root suite must never receive as an explicit argument.

    A scoped run hands the dot-owned suite its paths as explicit pytest
    arguments, and pytest's `--ignore` does not apply to an explicit argument.
    So a root that suite ignores in its full run has to be withheld here, or the
    scoped run collects what the full run never would, under root pytest's cwd
    and import mode. Owned paths of the other pytest suites are withheld for the
    same reason; a `command` / `command_sequence` owner's root is withheld only
    when the repo-root suite ignores it, because `skills` is owned by such a
    suite and is still collected by root pytest on purpose. Filtering on kind
    alone handed the Program Execution Controller test directory (owned by a
    command_sequence suite that runs from the template directory, where its
    tests import `helpers` as a sibling) to root pytest, where every module
    errored on collection while the Controller suite also ran it.
    """
    roots: list[str] = []
    for suite in suites:
        if selector.is_dot_owned(suite):
            for root in _root_suite_ignores(suite):
                if root not in roots:
                    roots.append(root)
            continue
        if suite.get("kind") != "pytest":
            continue
        for root in suite.get("owned_paths") or []:
            text = str(root)
            if text and text != "." and text not in roots:
                roots.append(text)
    return roots


def _suite_intersects(
    suite: dict[str, Any],
    selected: list[str],
    changed: list[str],
    selector: Any,
) -> bool:
    if selector.is_dot_owned(suite):
        return True
    owned = [str(root) for root in (suite.get("owned_paths") or [])]
    # A command_sequence suite (skill self-tests) runs when a changed file is
    # under its owned paths. A pytest file selected because it mentions a path
    # is not that file: one skills test in the selected set used to turn on
    # every skill self-test.
    candidates = list(changed) if suite.get("kind") == "command_sequence" else [*selected, *changed]
    return any(
        selector.path_under(item, root) or item == root or selector.path_under(root, item)
        for item in candidates
        for root in owned
    )


def _root_suite_paths(selected: list[str], non_dot_roots: list[str], selector: Any) -> list[str]:
    return [
        path
        for path in selected
        if not any(selector.path_under(path, root) or path == root for root in non_dot_roots)
    ]


_OPTIONS_WITH_VALUE = frozenset(
    {
        "-o",
        "-n",
        "-k",
        "-m",
        "--dist",
        "--timeout",
        "--tb",
        "--ignore",
        "--cov",
        "--cov-report",
        "--cov-fail-under",
    }
)


def _pytest_option_tokens(tokens: list[str]) -> list[str]:
    """Keep profile options and drop positional collection directories."""
    kept: list[str] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == "." or not token.startswith("-"):
            index += 1
            continue
        kept.append(token)
        if (
            token in _OPTIONS_WITH_VALUE
            and index + 1 < len(tokens)
            and not tokens[index + 1].startswith("-")
        ):
            kept.append(tokens[index + 1])
            index += 2
            continue
        index += 1
    return kept


def _path_belongs_to_suite(suite: dict[str, Any], path: str, selector: Any) -> bool:
    owned = [
        str(root) for root in (suite.get("owned_paths") or []) if str(root) and str(root) != "."
    ]
    if any(
        selector.path_under(path, root) or path == root or selector.path_under(root, path)
        for root in owned
    ):
        return True
    cwd = str(suite.get("working_directory") or ".").strip() or "."
    if cwd in {".", ""}:
        return False
    joined = f"{cwd.rstrip('/')}/{path.lstrip('./')}"
    return any(selector.path_under(joined, root) or joined == root for root in owned)


def _suite_relative_path(suite: dict[str, Any], path: str) -> str:
    """Rewrite a repository-relative selected path for the suite working directory."""
    cwd = str(suite.get("working_directory") or ".").strip() or "."
    if cwd in {".", ""}:
        return path
    prefix = cwd.rstrip("/") + "/"
    if path == cwd:
        return "."
    if path.startswith(prefix):
        return path[len(prefix) :]
    suite_candidate = REPO_ROOT / cwd / path
    if suite_candidate.exists():
        return path
    repo_candidate = REPO_ROOT / path
    if repo_candidate.exists():
        return str(repo_candidate)
    return path


def _suite_scoped_paths(suite: dict[str, Any], selected: list[str], selector: Any) -> list[str]:
    paths: list[str] = []
    for path in selected:
        if not _path_belongs_to_suite(suite, path, selector):
            continue
        rewritten = _suite_relative_path(suite, path)
        if rewritten not in paths:
            paths.append(rewritten)
    return paths


def run_suite(
    suite: dict[str, Any],
    profile: str,
    user_args: list[str],
    mapping: dict[str, str],
    *,
    scoped_paths: list[str] | None = None,
    selector: Any | None = None,
    non_dot_roots: list[str] | None = None,
    failed_tests: list[tuple[str, str]] | None = None,
) -> int:
    """Run one suite. A pytest suite's failed tests are added to ``failed_tests``."""
    suite_id = suite["id"]
    kind = suite["kind"]
    cwd = _confined(suite["working_directory"])
    env = _suite_env(suite, mapping)
    argv_spec = suite["profiles"][profile]["argv"]
    shard = _shard_index(suite)
    if shard is not None and scoped_paths is not None and shard != 1:
        # A scoped run hands the scoped paths to one root pytest, exactly as
        # before the split: shard 1 runs them unsharded, the others add nothing.
        print(f"[runner] SKIP  suite={suite_id} reason=scoped_run_is_shard_1")
        return 0

    print(
        f"[runner] START suite={suite_id} kind={kind} "
        f"profile={profile} cwd={suite['working_directory']}"
    )
    started = time.monotonic()

    if kind == "pytest":
        tokens = [_substitute(a, mapping) for a in argv_spec]
        extra_args = list(user_args)
        if scoped_paths is not None:
            tokens = [token for token in tokens if token != "."]
            if selector is not None and selector.is_dot_owned(suite):
                paths = _root_suite_paths(scoped_paths, non_dot_roots or [], selector)
                if not paths:
                    print(f"[runner] SKIP  suite={suite_id} reason=no_scoped_root_paths")
                    return 0
                print(f"[runner] scoped suite={suite_id} selected_count={len(paths)} paths={paths}")
                extra_args = [*user_args, *paths]
            elif selector is not None:
                paths = _suite_scoped_paths(suite, scoped_paths, selector)
                print(f"[runner] scoped suite={suite_id} selected_count={len(paths)} paths={paths}")
                if not paths:
                    print(f"[runner] SKIP  suite={suite_id} reason=no_scoped_suite_paths")
                    return 0
                tokens = [*_pytest_option_tokens(tokens), *paths]
                extra_args = list(user_args)
            elif not extra_args:
                extra_args = list(user_args)
        if shard is not None and scoped_paths is None:
            tokens = ["-p", SHARD_PLUGIN, f"--l9-shard={suite['shard']}", *tokens]
        # importlib mode: scoped PRs can pass two skill scripts/self_test.py paths.
        argv = [mapping["PYTHON"], "-m", "pytest", "--import-mode=importlib", *tokens]
        if suite["append_user_pytest_args"] and extra_args:
            argv.extend(extra_args)
        if failed_tests is None:
            code = _run_subprocess(argv, cwd, env)
        else:
            code = _run_recording_failed_tests(argv, cwd, env, failed_tests)
    elif kind == "command":
        argv = [_substitute(token, mapping) for token in argv_spec]
        code = _run_subprocess(argv, cwd, env)
    else:  # command_sequence
        code = 0
        for command in argv_spec:
            argv = [_substitute(token, mapping) for token in command]
            code = _run_subprocess(argv, cwd, env)
            if code != 0:
                # Stop on the first failed command; preserve its exact exit status.
                break

    result = _normalize_exit(code, suite["allow_exit_5"], suite_id)
    label = "PASS" if result == 0 else f"FAIL(exit={result})"
    elapsed = time.monotonic() - started
    print(f"[runner] END   suite={suite_id} result={label} seconds={elapsed:.1f}")
    return result


def _run_drift_validator() -> int:
    """Run the fail-closed drift validator before any suite. Missing = fail closed."""
    validator_path = REPO_ROOT / "ops" / "scripts" / "validate_python_contract.py"
    if not validator_path.is_file():
        print(f"[runner] FATAL: drift validator missing: {validator_path}", file=sys.stderr)
        return 2
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [sys.executable, str(validator_path)],
            timeout=AUXILIARY_TIMEOUT_SECONDS,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        print(f"[runner] FATAL: drift validator did not complete: {exc}", file=sys.stderr)
        return 2
    return completed.returncode


def _pull_request_event() -> bool:
    return os.environ.get("GITHUB_EVENT_NAME") == "pull_request"


def _refuse_pull_request_deep(profile: str) -> int | None:
    """Refuse a full-suite override on a pull request before any suite starts.

    The one pull_request ``ci`` run allowed is Core's whole-suite fail-safe,
    ``L9_CORE_TEST_SCOPE=full`` exactly, which ``run_pytest_suites.sh`` answers
    with ``--profile ci`` (l9-ci-core docs/core-test-scope.md). Any other value,
    and ``L9_CI_FULL_SUITE=1`` in every case, is still refused.
    """
    if not _pull_request_event():
        return None
    if os.environ.get("L9_CI_FULL_SUITE") == "1":
        print("POLICY_PR_DEEP_FORBIDDEN: L9_CI_FULL_SUITE=1", file=sys.stderr)
        return 2
    if profile == "ci" and os.environ.get("L9_CORE_TEST_SCOPE") != "full":
        print("POLICY_PR_DEEP_FORBIDDEN: --profile ci", file=sys.stderr)
        return 2
    return None


def _run_critical_witness() -> int:
    """Docs-only scope: one contract witness, never the full suite."""
    # The workflow-governance contract (no repo-local Core caller). It replaced the
    # SonarCloud workflow contract when SonarCloud was retired (CL4=A, D3-SONAR).
    witness = REPO_ROOT / "ops" / "scripts" / "tests" / "test_l9_analysis_governance.py"
    print(
        "[runner] NOT_APPLICABLE: documentation-only change; "
        f"witness={witness.relative_to(REPO_ROOT)}"
    )
    if not witness.is_file():
        print(f"[runner] FATAL: critical witness missing: {witness}", file=sys.stderr)
        return 2
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [sys.executable, str(witness)],
            cwd=str(REPO_ROOT),
            timeout=AUXILIARY_TIMEOUT_SECONDS,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        print(f"[runner] FATAL: critical witness did not complete: {exc}", file=sys.stderr)
        return 2
    if completed.returncode != 0:
        print("[runner] FATAL: critical witness failed", file=sys.stderr)
        return completed.returncode or 1
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the canonical Cursor-Governance Python test suites.",
    )
    parser.add_argument("--profile", choices=PROFILES, default="local")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help=(
            "Repository root to test. Defaults to the tree this script lives in. "
            "Pass the workspace when publishing from a second governance clone, "
            "so suite selection and suite execution name the same tree."
        ),
    )
    parser.add_argument(
        "--changed-file",
        type=Path,
        default=None,
        help="changed-file selector for local make pr and pull_request CI. Never emits '.'.",
    )
    parser.add_argument("pytest_args", nargs="*", help="pytest args after --")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    # Before the drift validator, the registry read, or any path confinement --
    # all of which resolve against REPO_ROOT.
    if args.repo_root is not None:
        rebind_error = _rebind_repo_root(args.repo_root)
        if rebind_error is not None:
            print(f"[runner] FATAL: {rebind_error}", file=sys.stderr)
            return 2

    profile, user_args = args.profile, args.pytest_args
    refused = _refuse_pull_request_deep(profile)
    if refused is not None:
        return refused
    if args.changed_file is not None and profile != "local":
        print("[runner] FATAL: --changed-file is valid only with --profile local", file=sys.stderr)
        return 2

    # Fail-closed drift gate before any suite runs. This is why make test,
    # make pr-full, and CI all receive the drift check through this one runner.
    drift_code = _run_drift_validator()
    if drift_code != 0:
        print("[runner] FATAL: python contract drift check failed; suites not run", file=sys.stderr)
        return drift_code

    try:
        registry = _load_json(REGISTRY_PATH)
        suites = validate_registry(registry)
    except RegistryError as exc:
        print(f"[runner] FATAL: {exc}", file=sys.stderr)
        return 2

    mapping = {"REPO_ROOT": str(REPO_ROOT), "PYTHON": sys.executable}
    scoped_paths: list[str] | None = None
    selector: Any | None = None
    non_dot_roots: list[str] = []
    changed: list[str] = []
    if args.changed_file is not None:
        if not args.changed_file.is_file():
            print(f"[runner] FATAL: changed-file missing: {args.changed_file}", file=sys.stderr)
            return 2
        try:
            selector = _load_selector()
            changed = _read_changed(args.changed_file)
            if not changed and not _pull_request_event():
                scoped_paths = []
            else:
                status, scoped_paths = selector.classify_pr_scope(changed)
                if status == "UNKNOWN":
                    refusal = selector.scope_refusal(changed) or "unclassified changed-file list"
                    print(f"[runner] PR_SCOPE_UNKNOWN: {refusal}", file=sys.stderr)
                    return 2
                if status == "CRITICAL_ONLY":
                    return _run_critical_witness()
        except (OSError, SystemExit, RegistryError) as exc:
            print(f"[runner] FATAL: scoped pytest selection failed: {exc}", file=sys.stderr)
            return 2
        if "." in scoped_paths:
            print("[runner] FATAL: selector emitted repo-root '.'", file=sys.stderr)
            return 2
        non_dot_roots = _non_dot_roots(suites, selector)
        print(
            f"[runner] scoped_pr_check paths={scoped_paths or ['<none>']} "
            f"never_pass_repo_root_dot=true"
        )
        xdist_args = local_changed_file_xdist_args(profile, scoped_paths, user_args)
        if xdist_args:
            n_files = len([p for p in scoped_paths if p.endswith((".py", ".pyi"))])
            print(f"[runner] local xdist={' '.join(xdist_args)} scoped_pytest_files={n_files}")
            user_args = [*user_args, *xdist_args]

    print(f"[runner] profile={profile} suites={len(suites)} repo_root={REPO_ROOT}")
    return run_suites(
        suites,
        profile,
        user_args,
        mapping,
        scoped_paths=scoped_paths,
        selector=selector,
        changed=changed,
        non_dot_roots=non_dot_roots,
    )


def run_suites(
    suites: list[dict[str, Any]],
    profile: str,
    user_args: list[str],
    mapping: dict[str, str],
    *,
    scoped_paths: list[str] | None = None,
    selector: Any | None = None,
    changed: list[str] | None = None,
    non_dot_roots: list[str] | None = None,
) -> int:
    """Run declared suites. Local profile stops at the first red suite."""
    results: list[tuple[str, int | None]] = []
    red: list[tuple[str, int, list[tuple[str, str]]]] = []
    first_nonzero = 0
    for suite in suites:
        if _optional_consumer_absent(suite):
            print(
                f"[runner] ABSENT suite={suite['id']} "
                f"reason=optional_consumer_not_installed root={suite['optional_consumer_root']}"
            )
            results.append((suite["id"], None))
            continue
        if scoped_paths is not None and selector is not None:
            if not _suite_intersects(suite, scoped_paths, changed or [], selector):
                print(
                    f"[runner] SKIP  suite={suite['id']} "
                    "reason=owned_paths_do_not_intersect_changed"
                )
                results.append((suite["id"], 0))
                continue
        failed_tests: list[tuple[str, str]] = []
        try:
            code = run_suite(
                suite,
                profile,
                user_args,
                mapping,
                scoped_paths=scoped_paths,
                selector=selector,
                non_dot_roots=non_dot_roots,
                failed_tests=failed_tests,
            )
        except RegistryError as exc:
            print(f"[runner] FATAL: {exc}", file=sys.stderr)
            code = 2
        results.append((suite["id"], code))
        if code != 0:
            red.append((suite["id"], code, failed_tests))
        if code != 0 and first_nonzero == 0:
            first_nonzero = code
            if profile == "local":
                break

    print("[runner] ===== summary =====")
    for suite_id, outcome in results:
        if outcome is None:
            status = "ABSENT (not run)"
        else:
            status = "PASS" if outcome == 0 else f"FAIL(exit={outcome})"
        print(f"[runner]   {suite_id}: {status}")
    overall = "PASS" if first_nonzero == 0 else f"FAIL(exit={first_nonzero})"
    print(f"[runner] overall: {overall}")
    if first_nonzero != 0:
        # Core's release builder (l9-ci-core tools/l9_release/build.py `_run`)
        # reports only the last 2000 characters of stderr when stderr is not
        # empty. Under --profile ci the later suites keep running after a red
        # one, so their stderr pushed the failing suite's timeout line out of
        # that tail and the release log named no suite (run 50834320932).
        # Repeat the red suites last, on stderr, so the tail always names them,
        # each with its failed tests: runs 52053442178 and 52064406967 named the
        # suite (repo-root-3) but no test.
        for line in _failure_summary(red, f"[runner] overall: {overall}"):
            print(line, file=sys.stderr)
    return first_nonzero


if __name__ == "__main__":
    raise SystemExit(main())
