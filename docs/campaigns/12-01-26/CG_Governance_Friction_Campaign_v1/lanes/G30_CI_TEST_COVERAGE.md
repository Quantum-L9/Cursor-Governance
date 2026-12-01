# Lane G30: Every collected test file runs in at least one pull-request CI job

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G30` (CI_TEST_COVERAGE), priority P1-HIGH,
  master-approved (CTO ASSIGN CI-COVERAGE-AUDIT, 2026-12-01).
- Spec authored by the independent auditor (lane-g), red test first. The builder (lane-f) copies the
  test verbatim and changes CI so it passes. The auditor does not write the fix.
- Base: `main` @ `77d2dca46d23a2110cbac38cf2996d1f316b2f8f`. Write: `Quantum-L9/Cursor-Governance` only.

## FINDING

PR #1260 (G29) changed `resolve_admission`. Four existing tests in `tests/test_coding_projection.py`
regressed (BOUND -> BLOCKED), yet every check on the PR head was green: no CI job that runs on
`pull_request` collects that file. The regression was caught only by the auditor running the module
by hand (audit 1260 at `a1aab293`, F1).

Pull-request test selection today, derived by the guard below from `.github/workflows` and the Make
graph (not hand-listed):

| workflow : job : step | paths collected |
|---|---|
| `l9-lint-test.yml:test:pytest bounded selection (make test-fast)` -> `make repo-test-fast` (`Repo.mk` `REPO_TEST_FAST_PATHS`) | `tests/ops/autonomy` `tests/ops/scripts` `ops/skill_routing/tests` `environment/agents/adapters/cursor/tests` |
| `governance-self-check.yml:governance-self-check` (two steps) | `ops/skill_routing/tests` `environment/agents/adapters/cursor/tests` `environment/agents/adapters/claude-code/tests` |
| `claude-preservation.yml:claude-preservation` | `environment/agents/adapters/claude-code/tests/test_claude_preservation_contract.py` |
| `memory-cross-repo.yml:proof` | `tests/ops/memory/test_cross_repo_lifecycle.py` |
| `validate-org-policy.yml:validate-org-policy` (`unittest discover -p 'test_*.py'`) | `tests/org_policy` |

The whole registry suite (`run_python_test_suites.py --profile ci`) runs only on `schedule` and
`workflow_dispatch` (`l9-lint-test.yml`, `sonarcloud.yml`), never on a pull request (issue #1162:
Core's expense judge requires a BOUNDED, literal selection on pull_request, merge_group and push).
Result: **294 of 468** collected test files run on no pull request.

## GUARD DESIGN

One test module, `tests/ops/scripts/test_pr_ci_test_coverage.py` (inside `tests/ops/scripts`, so the
guard itself runs in `make test-fast` on every pull request). It runs no test suite and imports no
test module; it reads files.

- **Universe** (what the repository collects): tracked `*.py` files matching pytest's `python_files`
  (default `test_*.py`, `*_test.py`) under `testpaths` from `pyproject.toml`
  `[tool.pytest.ini_options]`, minus `norecursedirs`, minus addopts `--ignore`, minus the root
  `conftest.py` `collect_ignore` entries (read with `ast`); plus test files under the `owned_paths` of
  every other `kind: pytest` suite in `ops/config/python-contract.json` (today
  `claude-code-autonomy`).
- **Covered set** (what pull requests run): every workflow in `.github/workflows` whose `on` includes
  `pull_request` or `pull_request_target`; every job and step whose `if:` holds for a pull request;
  in each `run:` script, every `pytest` / `python -m pytest` invocation (positional paths, `--ignore`,
  `cd`, `working-directory`, `for VAR in …; do` loops, simple `VAR=value`) and every
  `python -m unittest discover -s DIR -p PATTERN`; and every `make` / `$(MAKE)` call, followed
  through prerequisites and recipes with variables expanded from the root `Makefile` and its includes.
  Local reusable workflows (`uses: ./…`) are followed. Heredoc bodies are skipped.
- **Conditions**: an `if:` that only compares `github.event_name` is evaluated for `pull_request`;
  any other condition (changed-files outputs, inputs) counts as running, because that job does run on
  the pull requests it applies to. A `schedule`/`workflow_dispatch`-only workflow never counts.
- **Fail-safe direction**: a path the deriver cannot resolve (an unknown variable, a script that runs
  pytest internally) is not counted as covered, so the guard errs red, never green.
- **Self-tests**: the module also pins the deriver: the universe honours the pytest config;
  `make test-fast` is followed to `REPO_TEST_FAST_PATHS`; schedule-only steps do not count; event
  conditions; loops, `cd`, nested make, `--ignore`, unittest patterns and heredocs on a synthetic
  fixture; trigger shapes (including YAML 1.1's bare `on` key read as `True`).

It never runs `ops/scripts/tests` as a directory (it runs nothing). Note for the builder: 39 of the
uncovered files are under `ops/scripts/tests`; however they are brought into a pull-request job,
that directory must not be collected as one directory in the same invocation as `tests/ops/scripts`
(the basename-collision note in `pyproject.toml`), and any addition to `REPO_TEST_FAST_PATHS` must
stay a literal list (Core's expense judge, `Repo.mk:195-200`).

## TEST (verbatim; create `tests/ops/scripts/test_pr_ci_test_coverage.py` with exactly this content)

```python
"""Every collected test file runs in at least one CI job on pull requests (G30).

Finding (campaign CG-GOV-FRICTION-2026-12-01-v1, lane G30): no job that runs on
pull_request collected tests/test_coding_projection.py, so four regressions on
PR #1260 went green in CI and were caught only by the independent audit.

The job -> path map is derived, never hand-listed:

* the universe is what this repository's pytest configuration collects from the
  root (pyproject ``[tool.pytest.ini_options]``: testpaths, norecursedirs,
  python_files and the ``--ignore`` options in addopts; plus the root conftest's
  ``collect_ignore``), together with the files under ``owned_paths`` of every
  other ``pytest`` suite in ``ops/config/python-contract.json``;
* the covered set is what the steps of every job in ``.github/workflows`` that
  triggers on ``pull_request`` run: ``pytest`` and ``python -m unittest discover``
  invocations in ``run:`` scripts, and the same invocations in the recipes of
  every ``make`` target those scripts call (prerequisites and nested ``$(MAKE)``
  calls included), with Make variables expanded from the repository's Makefiles.

A step or job ``if:`` that only compares ``github.event_name`` is evaluated for
``pull_request``; any other condition (changed-files outputs and the like) is
counted as running, because such a job does run on the pull requests it is for.
A job a ``workflow_dispatch``/``schedule``-only workflow owns never counts.

This module runs no test suite and imports no test module; it reads files.
"""

from __future__ import annotations

import ast
import fnmatch
import json
import re
import shlex
import subprocess
import tomllib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
PR_EVENTS = frozenset({"pull_request", "pull_request_target"})
DEFAULT_PYTHON_FILES = ("test_*.py", "*_test.py")
# pytest options that consume the following argument (so it is not a path).
PYTEST_VALUE_OPTIONS = frozenset(
    {
        "-p",
        "-k",
        "-m",
        "-c",
        "-o",
        "-n",
        "-W",
        "--junitxml",
        "--junit-xml",
        "--dist",
        "--timeout",
        "--tb",
        "--cov",
        "--cov-report",
        "--cov-fail-under",
        "--ignore",
        "--ignore-glob",
        "--deselect",
        "--rootdir",
        "--basetemp",
        "--maxfail",
        "--durations",
        "--import-mode",
        "--confcutdir",
        "--log-level",
        "--color",
        "--capture",
        "--override-ini",
        "--maxprocesses",
        "--numprocesses",
    }
)
_SHELL_VAR = re.compile(r"\$\{(\w+)\}|\$(\w+)")
_MAKE_VAR = re.compile(r"\$\(([A-Za-z_][A-Za-z0-9_]*)\)|\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


# --------------------------------------------------------------------------- universe


def _tracked(root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", "*.py"],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p]


def _pytest_ini(root: Path) -> dict[str, Any]:
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    ini = data.get("tool", {}).get("pytest", {}).get("ini_options", {})
    return ini if isinstance(ini, dict) else {}


def _addopts_ignores(addopts: str) -> list[str]:
    tokens = shlex.split(addopts)
    found: list[str] = []
    for i, tok in enumerate(tokens):
        if tok.startswith("--ignore="):
            found.append(tok.split("=", 1)[1])
        elif tok == "--ignore" and i + 1 < len(tokens):
            found.append(tokens[i + 1])
    return found


def _conftest_collect_ignore(root: Path) -> list[str]:
    """String entries of the root conftest's ``collect_ignore`` (=, +=, append, extend)."""
    path = root / "conftest.py"
    if not path.exists():
        return []
    found: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        value: ast.expr | None = None
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == "collect_ignore" for t in targets):
                value = node.value
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "collect_ignore"
            and node.func.attr in {"append", "extend"}
            and node.args
        ):
            value = node.args[0]
        if value is None:
            continue
        for const in ast.walk(value):
            if isinstance(const, ast.Constant) and isinstance(const.value, str):
                found.append(const.value)
    return found


def _under(path: str, prefix: str) -> bool:
    prefix = prefix.strip("/").removeprefix("./")
    return prefix in ("", ".") or path == prefix or path.startswith(prefix + "/")


def collected_test_files(root: Path = REPO) -> set[str]:
    """What the repository's pytest configuration and suite registry collect."""
    ini = _pytest_ini(root)
    testpaths = [str(p) for p in ini.get("testpaths", ["."])]
    norecurse = [str(p) for p in ini.get("norecursedirs", [])]
    patterns = ini.get("python_files", list(DEFAULT_PYTHON_FILES))
    if isinstance(patterns, str):
        patterns = patterns.split()
    ignored = _addopts_ignores(str(ini.get("addopts", ""))) + _conftest_collect_ignore(root)

    def is_test_file(path: str) -> bool:
        return any(fnmatch.fnmatch(PurePosixPath(path).name, p) for p in patterns)

    def collectable(path: str) -> bool:
        parts = PurePosixPath(path).parts
        if any(fnmatch.fnmatch(d, pat) for d in parts[:-1] for pat in norecurse):
            return False
        return is_test_file(path) and any(_under(path, t) for t in testpaths)

    tracked = _tracked(root)
    universe = {p for p in tracked if collectable(p) and not any(_under(p, i) for i in ignored)}
    contract = root / "ops" / "config" / "python-contract.json"
    if contract.exists():
        for suite in json.loads(contract.read_text(encoding="utf-8")).get("suites", []):
            if suite.get("kind") != "pytest" or suite.get("id") == "repo-root":
                continue
            for owned in suite.get("owned_paths", []):
                universe |= {p for p in tracked if _under(p, owned) and is_test_file(p)}
    return universe


# --------------------------------------------------------------------------- make graph


@dataclass
class MakeGraph:
    variables: dict[str, str] = field(default_factory=dict)
    rules: dict[str, tuple[list[str], list[str]]] = field(default_factory=dict)

    def expand(self, text: str, depth: int = 0) -> str:
        if depth > 20:
            return text

        def repl(match: re.Match[str]) -> str:
            name = match.group(1) or match.group(2)
            if name == "CURDIR":
                return "."
            if name in self.variables:
                return self.expand(self.variables[name], depth + 1)
            return match.group(0)

        return _MAKE_VAR.sub(repl, text)


def _logical_lines(text: str) -> Iterator[str]:
    buffer = ""
    for raw in text.splitlines():
        if raw.endswith("\\"):
            buffer += raw[:-1] + " "
            continue
        yield buffer + raw
        buffer = ""
    if buffer:
        yield buffer


_ASSIGN = re.compile(
    r"^(?:override\s+|export\s+)?([A-Za-z_][A-Za-z0-9_.]*)\s*(:=|::=|\?=|\+=|=)(.*)$"
)
_RULE = re.compile(r"^([^\t#=:][^=:]*?)\s*::?(?!=)\s*(.*)$")
_DIRECTIVE = re.compile(r"^(ifeq|ifneq|ifdef|ifndef|else|endif|define|endef|\$\()")


def load_make_graph(makefile: Path) -> MakeGraph:
    """Variables and rules of *makefile* and everything it includes (all branches)."""
    graph = MakeGraph()
    seen: set[Path] = set()

    def parse(path: Path) -> None:
        if path in seen or not path.is_file():
            return
        seen.add(path)
        current: list[str] = []
        for line in _logical_lines(path.read_text(encoding="utf-8")):
            if line.startswith("\t"):
                for target in current:
                    graph.rules.setdefault(target, ([], []))[1].append(line[1:])
                continue
            stripped = line.split("#", 1)[0].strip()
            if not stripped:
                continue
            include = re.match(r"^-?s?include\s+(.+)$", stripped)
            if include:
                current = []
                for name in graph.expand(include.group(1)).split():
                    matches = sorted(makefile.parent.glob(name)) or [makefile.parent / name]
                    for candidate in matches:
                        parse(candidate)
                continue
            if _DIRECTIVE.match(stripped):
                current = []
                continue
            assign = _ASSIGN.match(stripped)
            if assign:
                name, op, value = assign.group(1), assign.group(2), assign.group(3).strip()
                if op == "+=":
                    graph.variables[name] = f"{graph.variables.get(name, '')} {value}".strip()
                elif op == "?=":
                    graph.variables.setdefault(name, value)
                else:
                    graph.variables[name] = value
                current = []
                continue
            rule = _RULE.match(stripped)
            if not rule:
                current = []
                continue
            rest = rule.group(2)
            if _ASSIGN.match(rest.strip()):  # target-specific variable
                current = []
                continue
            prereqs, _, inline = rest.partition(";")
            current = [t for t in graph.expand(rule.group(1)).split() if not t.startswith(".")]
            for target in current:
                entry = graph.rules.setdefault(target, ([], []))
                entry[0].extend(prereqs.split())
                if inline.strip():
                    entry[1].append(inline.strip())

    parse(makefile)
    return graph


# --------------------------------------------------------------------------- shell commands


@dataclass(frozen=True)
class Run:
    """One test-runner invocation: the repo-relative paths it collects from."""

    paths: tuple[str, ...]
    ignores: tuple[str, ...] = ()
    unittest_pattern: str | None = None
    origin: str = ""


def _norm(cwd: str, path: str) -> str:
    parts: list[str] = []
    for part in (PurePosixPath(cwd) / path.split("::", 1)[0]).parts:
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
            continue
        parts.append(part)
    return "/".join(parts) or "."


def _subst(token: str, env: dict[str, str]) -> str | None:
    """*token* with shell variables substituted, or None when one is unknown."""
    unresolved = False

    def repl(match: re.Match[str]) -> str:
        nonlocal unresolved
        name = match.group(1) or match.group(2)
        if name in env:
            return env[name]
        unresolved = True
        return match.group(0)

    value = _SHELL_VAR.sub(repl, token)
    return None if unresolved else value


def _segments(line: str) -> list[str]:
    return [s for s in re.split(r"\s*(?:&&|\|\||;|\|)\s*", line) if s.strip()]


def _pytest_run(tokens: list[str], cwd: str, env: dict[str, str], origin: str) -> Run | None:
    for i, tok in enumerate(tokens):
        as_module = tok == "pytest" and i > 0 and tokens[i - 1] == "-m"
        as_binary = PurePosixPath(tok).name in {"pytest", "py.test"} and not as_module
        if not (as_module or as_binary):
            continue
        paths: list[str] = []
        ignores: list[str] = []
        args = tokens[i + 1 :]
        j = 0
        while j < len(args):
            arg = args[j]
            if arg.startswith("--ignore="):
                ignores.append(arg.split("=", 1)[1])
            elif arg in PYTEST_VALUE_OPTIONS:
                if arg == "--ignore" and j + 1 < len(args):
                    ignores.append(args[j + 1])
                j += 1
            elif not arg.startswith("-"):
                value = _subst(arg, env)
                if value:  # an unresolved variable selects nothing it can prove
                    paths.extend(value.split())
            j += 1
        return Run(
            tuple(_norm(cwd, p) for p in paths or ["."]),
            tuple(_norm(cwd, p) for p in ignores),
            origin=origin,
        )
    return None


def _unittest_run(tokens: list[str], cwd: str, origin: str) -> Run | None:
    if "unittest" not in tokens:
        return None
    index = tokens.index("unittest")
    args = tokens[index + 1 :]
    if index == 0 or tokens[index - 1] != "-m" or "discover" not in args:
        return None
    start, pattern = ".", "test*.py"
    for j, arg in enumerate(args[:-1]):
        if arg in ("-s", "--start-directory"):
            start = args[j + 1]
        if arg in ("-p", "--pattern"):
            pattern = args[j + 1]
    return Run((_norm(cwd, start),), unittest_pattern=pattern, origin=origin)


def _make_call(tokens: list[str]) -> tuple[str, list[str]] | None:
    for i, tok in enumerate(tokens):
        if PurePosixPath(tok).name != "make" and tok not in ("$(MAKE)", "${MAKE}"):
            continue
        directory, targets = ".", []
        args = tokens[i + 1 :]
        j = 0
        while j < len(args):
            arg = args[j]
            if arg in ("-C", "--directory") and j + 1 < len(args):
                directory = args[j + 1]
                j += 1
            elif arg in ("-f", "--file", "--makefile", "-j", "-l") and j + 1 < len(args):
                j += 1
            elif not arg.startswith("-") and "=" not in arg:
                targets.append(arg)
            j += 1
        return directory, targets
    return None


class Deriver:
    """Derives the test runs that shell scripts (and the make targets they call) perform."""

    def __init__(self, root: Path = REPO) -> None:
        self.root = root
        self._graphs: dict[str, MakeGraph | None] = {}

    def graph(self, directory: str) -> MakeGraph | None:
        if directory not in self._graphs:
            makefile = self.root / directory / "Makefile"
            self._graphs[directory] = load_make_graph(makefile) if makefile.is_file() else None
        return self._graphs[directory]

    def make_runs(
        self, directory: str, targets: list[str], origin: str, seen: set[str]
    ) -> list[Run]:
        graph = self.graph(directory)
        if graph is None:
            return []
        runs: list[Run] = []
        for target in targets or list(graph.rules)[:1]:
            key = f"{directory}:{target}"
            if key in seen or target not in graph.rules:
                continue
            seen.add(key)
            prereqs, recipe = graph.rules[target]
            expanded = [p for prereq in prereqs for p in graph.expand(prereq).split()]
            runs += self.make_runs(directory, expanded, origin, seen)
            script = "\n".join(graph.expand(line).lstrip("@-+ ") for line in recipe)
            runs += self.script_runs(script, f"{origin} -> make {target}", directory, seen)
        return runs

    def script_runs(
        self, script: str, origin: str, cwd: str = ".", seen: set[str] | None = None
    ) -> list[Run]:
        seen = set() if seen is None else seen
        env: dict[str, str] = {}
        runs: list[Run] = []
        loops: list[tuple[str, list[str]]] = []
        heredoc: str | None = None
        for line in _logical_lines(script):
            text = line.strip()
            if heredoc is not None:
                if text == heredoc:
                    heredoc = None
                continue
            marker = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", text)
            if marker:
                heredoc = marker.group(1)
            if not text or text.startswith("#"):
                continue
            loop = re.match(r"^for\s+(\w+)\s+in\s+(.*?)\s*;\s*do\b(.*)$", text)
            if loop:
                loops.append((loop.group(1), loop.group(2).split()))
                text = loop.group(3).strip()
            if re.match(r"^done\b", text):
                if loops:
                    loops.pop()
                continue
            for segment in _segments(text):
                try:
                    tokens = shlex.split(segment, comments=True)
                except ValueError:
                    continue
                assign = re.match(r"^(\w+)=(\S*)$", tokens[0]) if tokens else None
                if assign and len(tokens) == 1:
                    value = _subst(assign.group(2), env)
                    if value is not None:
                        env[assign.group(1)] = value
                    continue
                while tokens and re.match(r"^\w+=", tokens[0]):  # VAR=x command
                    tokens = tokens[1:]
                if not tokens:
                    continue
                if tokens[0] == "cd" and len(tokens) > 1:
                    cwd = _norm(cwd, tokens[1])
                    continue
                call = _make_call(tokens)
                if call:
                    runs += self.make_runs(_norm(cwd, call[0]), call[1], origin, seen)
                    continue
                bindings = [{name: v} for name, values in loops[-1:] for v in values] or [{}]
                for binding in bindings:
                    scope = {**env, **binding}
                    found = _pytest_run(tokens, cwd, scope, origin) or _unittest_run(
                        tokens, cwd, origin
                    )
                    if found:
                        runs.append(found)
        return runs


# --------------------------------------------------------------------------- workflows


def triggers_on_pull_request(document: dict[Any, Any]) -> bool:
    on = document.get("on", document.get(True))  # YAML 1.1 reads a bare `on` key as True
    if isinstance(on, str):
        return on in PR_EVENTS
    if isinstance(on, (list, dict)):
        return any(event in PR_EVENTS for event in on)
    return False


_EVENT_CMP = re.compile(r"github\.event_name\s*(==|!=)\s*'([^']*)'")


def runs_on_pull_request(condition: Any) -> bool:
    """Evaluate an ``if:`` for a pull_request; a non-event condition counts as running."""
    if condition is None or condition is True:
        return True
    if condition is False:
        return False
    text = re.sub(r"^\$\{\{\s*|\s*\}\}$", "", str(condition).strip())
    if "github.event_name" not in text:
        return True
    text = _EVENT_CMP.sub(
        lambda m: str((m.group(1) == "==") == (m.group(2) == "pull_request")), text
    )
    if re.sub(r"True|False|&&|\|\||!|\(|\)|\s", "", text):
        return True
    expression = text.replace("&&", " and ").replace("||", " or ").replace("!", " not ")
    return bool(eval(expression, {"__builtins__": {}}, {}))  # noqa: S307 - True/False/and/or/not only


def _workflow_runs(root: Path, path: Path, document: dict[Any, Any], deriver: Deriver) -> list[Run]:
    runs: list[Run] = []
    for job_id, job in (document.get("jobs") or {}).items():
        if not isinstance(job, dict) or not runs_on_pull_request(job.get("if")):
            continue
        uses = job.get("uses")
        if isinstance(uses, str):
            called = root / uses.split("@", 1)[0]
            if uses.startswith("./") and called.is_file():
                inner = yaml.safe_load(called.read_text(encoding="utf-8"))
                runs += _workflow_runs(root, called, inner, deriver)
            continue
        default_cwd = ((job.get("defaults") or {}).get("run") or {}).get("working-directory", ".")
        for step in job.get("steps") or []:
            if not isinstance(step, dict) or "run" not in step:
                continue
            if not runs_on_pull_request(step.get("if")):
                continue
            cwd = _norm(".", str(step.get("working-directory", default_cwd)))
            origin = f"{path.relative_to(root)}:{job_id}:{step.get('name', '')}"
            runs += deriver.script_runs(str(step["run"]), origin, cwd)
    return runs


def pull_request_runs(root: Path = REPO) -> list[Run]:
    deriver = Deriver(root)
    runs: list[Run] = []
    for path in sorted((root / ".github" / "workflows").glob("*.y*ml")):
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(document, dict) and triggers_on_pull_request(document):
            runs += _workflow_runs(root, path, document, deriver)
    return runs


def covered_by(runs: Iterable[Run], universe: set[str]) -> dict[str, list[str]]:
    covered: dict[str, list[str]] = {}
    for run in runs:
        for path in universe:
            if not any(_under(path, target) for target in run.paths):
                continue
            if any(_under(path, ignore) for ignore in run.ignores):
                continue
            name = PurePosixPath(path).name
            if run.unittest_pattern and not fnmatch.fnmatch(name, run.unittest_pattern):
                continue
            covered.setdefault(path, []).append(run.origin)
    return covered


# --------------------------------------------------------------------------- the guard


def test_every_collected_test_file_runs_on_pull_requests() -> None:
    universe = collected_test_files()
    uncovered = sorted(universe - set(covered_by(pull_request_runs(), universe)))
    assert not uncovered, (
        f"{len(uncovered)} of {len(universe)} collected test files run in no CI job that "
        "triggers on pull_request; add them to a pull-request job (for example Repo.mk "
        "REPO_TEST_FAST_PATHS):\n" + "\n".join(uncovered)
    )


# --------------------------------------------------------------------------- the deriver itself


def test_universe_honours_the_pytest_configuration() -> None:
    universe = collected_test_files()
    assert "tests/test_coding_projection.py" in universe
    assert "workflows/dags/test_pipeline_dag.py" not in universe  # addopts --ignore
    assert not any(p.startswith("tests/environment/program_execution/") for p in universe)
    assert not any("_archived" in PurePosixPath(p).parts for p in universe)  # norecursedirs


def test_make_test_fast_is_followed_to_its_literal_paths() -> None:
    runs = [r for r in pull_request_runs() if "-> make repo-test-fast" in r.origin]
    assert runs, "the pull_request job's `make test-fast` was not followed to repo-test-fast"
    expected = set(load_make_graph(REPO / "Makefile").expand("$(REPO_TEST_FAST_PATHS)").split())
    assert expected and expected <= {p for r in runs for p in r.paths}


def test_schedule_only_steps_and_workflows_do_not_count() -> None:
    origins = [r.origin for r in pull_request_runs()]
    assert not any("pytest full suite" in o for o in origins)  # schedule/dispatch step
    assert not any(o.startswith(".github/workflows/sonarcloud.yml") for o in origins)


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        (None, True),
        ("github.event_name != 'schedule' && github.event_name != 'workflow_dispatch'", True),
        ("github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'", False),
        ("${{ github.event_name == 'pull_request' }}", True),
        ("steps.changes.outputs.any == 'true'", True),
        ("github.event_name == 'push' && steps.x.outputs.y == 'true'", True),
    ],
)
def test_event_conditions(condition: object, expected: bool) -> None:
    assert runs_on_pull_request(condition) is expected


def test_deriver_reads_loops_cd_make_and_unittest(tmp_path: Path) -> None:
    (tmp_path / "Makefile").write_text(
        "PATHS := \\\n\ta/tests \\\n\tb/test_b.py\n"
        "fast: inner\n\t$(PYTHON) -m pytest $(PATHS) --ignore=a/tests/skip -q\n"
        "inner:\n\t@$(MAKE) --no-print-directory deep\n"
        "deep:\n\tpytest c\n"
    )
    script = (
        "set -e\n"
        "for t in d/test_one.py d/test_two.py; do\n"
        '  python3 -m pytest -q "$t"\n'
        "done\n"
        "make --no-print-directory fast\n"
        "python3 - <<'PY'\nimport pytest\npytest.main(['ignored'])\nPY\n"
        "cd e && python -m unittest discover -s tests -p 'test_*.py'\n"
    )
    runs = Deriver(tmp_path).script_runs(script, "wf")
    paths = {p for r in runs for p in r.paths}
    assert paths == {"d/test_one.py", "d/test_two.py", "e/tests", "a/tests", "b/test_b.py", "c"}
    universe = {
        "a/tests/test_a.py",
        "a/tests/skip/test_s.py",
        "e/tests/test_e.py",
        "e/tests/helper_test.py",
        "f/test_f.py",
    }
    assert set(covered_by(runs, universe)) == {"a/tests/test_a.py", "e/tests/test_e.py"}


def test_pull_request_trigger_shapes() -> None:
    assert triggers_on_pull_request({True: {"pull_request": None}})
    assert triggers_on_pull_request({"on": ["push", "pull_request"]})
    assert triggers_on_pull_request({"on": "pull_request"})
    assert not triggers_on_pull_request({True: {"schedule": [], "workflow_dispatch": None}})
```

## RED OUTPUT on `77d2dca46d23a2110cbac38cf2996d1f316b2f8f`

Command: `.venv/bin/python -m pytest tests/ops/scripts/test_pr_ci_test_coverage.py -q -p no:cacheprovider --tb=short`

```text
F...........                                                             [100%]
=================================== FAILURES ===================================
_____________ test_every_collected_test_file_runs_on_pull_requests _____________
tests/ops/scripts/test_pr_ci_test_coverage.py:577: in test_every_collected_test_file_runs_on_pull_requests
    assert not uncovered, (
E   AssertionError: 294 of 468 collected test files run in no CI job that triggers on pull_request; add them to a pull-request job (for example Repo.mk REPO_TEST_FAST_PATHS):
E     autonomy/tests/chaos/test_lease_identity.py
E     autonomy/tests/negative/test_adapter_bypass.py
E     autonomy/tests/test_claim_overlap.py
E     autonomy/tests/test_cursor_admission_binding.py
E     autonomy/tests/test_cursor_host_bridge.py
E     autonomy/tests/test_cursor_result_contract.py
    … (the 294 paths listed below) …
=========================== short test summary info ============================
FAILED tests/ops/scripts/test_pr_ci_test_coverage.py::test_every_collected_test_file_runs_on_pull_requests
1 failed, 11 passed in 2.61s
```

The eleven deriver self-tests pass on main; only the guard fails. It names
`tests/test_coding_projection.py`.

Re-measured on `main` @ `2bf696fe58d8745752871134692cf942c494d056` (after #1260 merged): the same
result, 1 failed and 11 passed, and the same 294 files.

## UNCOVERED ON `77d2dca4` (294 files)

```text
autonomy/tests/chaos/test_lease_identity.py
autonomy/tests/negative/test_adapter_bypass.py
autonomy/tests/test_claim_overlap.py
autonomy/tests/test_cursor_admission_binding.py
autonomy/tests/test_cursor_host_bridge.py
autonomy/tests/test_cursor_result_contract.py
autonomy/tests/test_cursor_role_conformance.py
autonomy/tests/test_peer_neutral_autonomy.py
autonomy/tests/test_policy_embedding.py
autonomy/tests/test_swarm_contracts.py
autonomy/tests/test_swarm_scheduling.py
autonomy/tests/test_wave1.py
autonomy/tests/test_wave2.py
autonomy/tests/test_wave3.py
environment/agents/adapters/claude-agent-sdk/tests/test_l9_agent.py
environment/agents/adapters/manus/tests/test_capability_derivation.py
environment/agents/adapters/manus/tests/test_infisical_mcp_server.py
environment/agents/adapters/manus/tests/test_manus_adapter.py
environment/agents/adapters/manus/tests/test_mcp_server.py
environment/agents/adapters/manus/tests/test_memory_authority.py
environment/agents/adapters/manus/tests/test_memory_lifecycle.py
environment/agents/adapters/manus/tests/test_native_memory_boundary.py
environment/agents/adapters/manus/tests/test_render_infisical_mcp_connector.py
environment/agents/adapters/manus/tests/test_session_env.py
environment/agents/adapters/manus/tests/test_session_start.py
environment/agents/adapters/manus/tests/test_tools_binding.py
environment/agents/adapters/manus/tests/test_tools_capabilities.py
environment/agents/adapters/manus/tests/test_tools_commands.py
environment/agents/adapters/manus/tests/test_tools_contracts.py
environment/agents/adapters/manus/tests/test_tools_diff.py
environment/agents/adapters/manus/tests/test_tools_resolve.py
environment/agents/adapters/manus/tests/test_tools_validate_artifact.py
environment/agents/cursor-subagents/tests/test_result_bridge.py
environment/agents/cursor-subagents/tests/test_result_correlation.py
environment/agents/deployment/tests/test_deployment.py
environment/agents/generated-data/ingress/tests/test_ingress.py
environment/agents/generated-data/ingress/tests/test_ingress_receipt_contract.py
environment/agents/generated-data/ingress/tests/test_pipeline_import_order.py
environment/agents/generated-data/ingress/tests/test_receipt_paths.py
environment/agents/generated-data/tests/conformance/test_wave3_conformance.py
environment/agents/generated-data/tests/golden/test_golden_pipeline.py
environment/agents/generated-data/tests/instantiation/test_final_instantiation.py
environment/agents/generated-data/tests/integration/test_memory_delivery_protocol.py
environment/agents/generated-data/tests/integration/test_memory_outbox_drain.py
environment/agents/generated-data/tests/negative/test_fail_closed.py
environment/agents/generated-data/tests/routing/test_end_to_end_routing.py
environment/agents/generated-data/tests/test_ingest_memory_candidate.py
environment/agents/integration/test_agent_closed_loop.py
environment/agents/integration/test_generated_data_execution.py
environment/agents/lifecycle/tests/test_host_lifecycle.py
environment/agents/lifecycle/tests/test_host_native_lifecycle.py
environment/agents/lifecycle/tests/test_host_role_flows.py
environment/agents/lifecycle/tests/test_lifecycle.py
environment/agents/lifecycle/tests/test_receipt_ids.py
environment/agents/readiness/tests/test_readiness.py
environment/agents/results/tests/test_cursor_subagent_adapter.py
environment/agents/results/tests/test_gateway.py
environment/agents/runtime_paths_test.py
environment/agents/tools/test_executable_peers.py
environment/agents/tools/test_peer_neutral_autonomy_binding.py
environment/agents/tools/test_validators.py
environment/program-execution/peer_execution/autonomy/tests/test_authority_semantics.py
environment/program-execution/peer_execution/autonomy/tests/test_bootstrap.py
environment/program-execution/peer_execution/autonomy/tests/test_claim_lease.py
environment/program-execution/peer_execution/autonomy/tests/test_cli.py
environment/program-execution/peer_execution/autonomy/tests/test_join_merge.py
environment/program-execution/peer_execution/autonomy/tests/test_scheduler.py
environment/program-execution/peer_execution/autonomy/tests/test_state_dir.py
environment/program-execution/peer_execution/autonomy/tests/test_state_store.py
environment/program-execution/peer_execution/autonomy/tests/test_worker_lane.py
ops/graphiti/hydration/test_archive_transcript.py
ops/graphiti/hydration/test_hydration.py
ops/graphiti/hydration/test_pickup_restatement.py
ops/scripts/test_pr_gate_attribution.py
ops/scripts/test_python_contract.py
ops/scripts/test_required_contexts_report.py
ops/scripts/test_root_file_protection.py
ops/scripts/test_workspace_clean.py
ops/scripts/tests/test_bootstrap_diagnostic_contract.py
ops/scripts/tests/test_bootstrap_invariants.py
ops/scripts/tests/test_capability_plane_counts_degraded.py
ops/scripts/tests/test_check_rules_standard.py
ops/scripts/tests/test_classify_hydrate_state.py
ops/scripts/tests/test_claude_projection.py
ops/scripts/tests/test_compose_issue_body.py
ops/scripts/tests/test_compose_pr_body.py
ops/scripts/tests/test_compose_pr_intent_drift.py
ops/scripts/tests/test_compose_pr_reviewer_intent.py
ops/scripts/tests/test_cursor_shared_bootstrap_edge.py
ops/scripts/tests/test_fixture_wrapper_reentry_guard.py
ops/scripts/tests/test_governance_refresh_receipt.py
ops/scripts/tests/test_governance_self_check_adr_gate.py
ops/scripts/tests/test_l9_analysis_governance.py
ops/scripts/tests/test_merge_driver_generated.py
ops/scripts/tests/test_org_dotgithub.py
ops/scripts/tests/test_pr_overlap_check.py
ops/scripts/tests/test_pr_threads.py
ops/scripts/tests/test_probe_network_posture.py
ops/scripts/tests/test_project_llm_rules.py
ops/scripts/tests/test_reconcile_claude_commands.py
ops/scripts/tests/test_reconcile_rule_adapters_ownership.py
ops/scripts/tests/test_reconcile_skills_ownership.py
ops/scripts/tests/test_resolve_stack_tip.py
ops/scripts/tests/test_rule_frontmatter.py
ops/scripts/tests/test_run_skill_self_tests.py
ops/scripts/tests/test_runtime_readiness_receipt.py
ops/scripts/tests/test_select_pr_pytest_paths.py
ops/scripts/tests/test_session_git_excludes.py
ops/scripts/tests/test_session_start_runtime_report.py
ops/scripts/tests/test_sonarcloud_workflow.py
ops/scripts/tests/test_stack_pr.py
ops/scripts/tests/test_sync_org_pr_template.py
ops/scripts/tests/test_user_scope_settings.py
ops/scripts/tests/test_validate_gh_package_deps.py
ops/scripts/tests/test_validate_governance_contract_surface.py
ops/scripts/tests/test_validate_legacy_doctrine_residue.py
ops/scripts/tests/test_validate_workflow_action_pins.py
ops/secrets/test_aws_cli_preflight.py
ops/secrets/test_aws_secrets.py
ops/secrets/test_capability_exit_codes.py
ops/secrets/test_capability_hosts.py
ops/secrets/test_session_start_secrets.py
ops/ui-operator/test_ui_operator.py
skills/l9-claude-coding-contract-compiler/scripts/test_target_validation.py
skills/l9-coding-agent/tests/test_coding_agent_canonical_binding.py
skills/l9-dag-authoring/tests/test_skill.py
skills/l9-git-work-preserve/scripts/pack_self_test.py
skills/l9-intelligence-harvest/tests/test_acceptance_boundaries.py
skills/l9-intelligence-harvest/tests/test_evidence_closure.py
skills/l9-intelligence-harvest/tests/test_harvested_invariants.py
skills/l9-intelligence-harvest/tests/test_portability_authority.py
skills/l9-intelligence-harvest/tests/test_qualification.py
skills/l9-intelligence-harvest/tests/test_ranking.py
skills/l9-intelligence-harvest/tests/test_security_and_activation.py
skills/l9-intelligence-harvest/tests/test_source_acquisition.py
skills/l9-pipeline-audit/scripts/shelf_plans_self_test.py
skills/l9-skill-compiler/tests/test_topology_cli.py
skills/l9-skill-compiler/tests/test_topology_decision.py
skills/l9-strategic-plan/scripts/test_evaluate_behavior.py
skills/l9-strategic-plan/scripts/test_policy.py
skills/l9-strategic-plan/scripts/test_sv_assessment.py
skills/l9-strategic-plan/scripts/test_sv_binding.py
skills/l9-strategic-plan/scripts/test_sv_compare.py
skills/l9-strategic-plan/scripts/test_validate_working_plan.py
skills/l9-update-agent-docs/tests/test_adr_compile.py
skills/l9-update-agent-docs/tests/test_consumer_contracts.py
skills/l9-update-agent-docs/tests/test_filetree.py
skills/l9-update-agent-docs/tests/test_module_readmes.py
skills/l9-update-agent-docs/tests/test_operational_surfaces.py
skills/l9-update-agent-docs/tests/test_pyproject_analyzer.py
skills/l9-update-agent-docs/tests/test_readme_evidence.py
skills/l9-update-agent-docs/tests/test_readme_plan.py
skills/l9-update-agent-docs/tests/test_readme_renderers.py
skills/l9-update-agent-docs/tests/test_readme_targets.py
skills/l9-update-agent-docs/tests/test_repo_docs.py
skills/l9-update-agent-docs/tests/test_signal_ledger.py
skills/l9-update-agent-docs/tests/test_source_evidence_quality.py
skills/l9-update-agent-docs/tests/test_surface_contract_analyzers.py
skills/l9-violations/tests/test_check_register.py
tests/adapters/claude_code/test_capability_friction_contract.py
tests/adapters/claude_code/test_l9_hook_exec_guard.py
tests/adapters/claude_code/test_single_owner_capability_planes.py
tests/commands/test_gmp_slash_contract.py
tests/contracts/test_rules_contract_compiler.py
tests/environment/adapters/test_l9_hook_exec_refresh.py
tests/environment/adapters/test_session_deps_cloud.py
tests/environment/adapters/test_session_start_context7_cause.py
tests/environment/adapters/test_session_start_refresh_guard.py
tests/github_workflows/test_branch_hygiene_squash_merged.py
tests/github_workflows/test_codeql_reusable_detect.py
tests/governance/policy/test_compile_governance_policy.py
tests/governance/policy/test_resolve_governance_model.py
tests/ops/ci_parity/test_baseline.py
tests/ops/ci_parity/test_core_gate.py
tests/ops/ci_parity/test_core_scope.py
tests/ops/ci_parity/test_findings.py
tests/ops/ci_parity/test_fixtures.py
tests/ops/ci_parity/test_manifest_install.py
tests/ops/ci_parity/test_run.py
tests/ops/ci_parity/test_summarize_full_block_list.py
tests/ops/hooks/test_before_shell_execution_gate.py
tests/ops/hooks/test_plan_memory_prefetch.py
tests/ops/hooks/test_pr_publish_memory_write.py
tests/ops/hooks/test_session_start_close_gap.py
tests/ops/hooks/test_session_start_memory_binding.py
tests/ops/hooks/test_subagent_prefetch_close.py
tests/ops/lib/test_safe_https.py
tests/ops/memory/test_agent_assertion.py
tests/ops/memory/test_agent_identity.py
tests/ops/memory/test_agent_lane.py
tests/ops/memory/test_agent_memory_identity.py
tests/ops/memory/test_agent_write.py
tests/ops/memory/test_agent_write_schema.py
tests/ops/memory/test_agent_write_semantics.py
tests/ops/memory/test_assertion_export_fail_closed.py
tests/ops/memory/test_assigned_groups_lockstep.py
tests/ops/memory/test_auth0_native_oauth.py
tests/ops/memory/test_canonical_epoch.py
tests/ops/memory/test_canonical_validation.py
tests/ops/memory/test_cli.py
tests/ops/memory/test_close.py
tests/ops/memory/test_control_plane_client.py
tests/ops/memory/test_diagnostics.py
tests/ops/memory/test_egress_boundary.py
tests/ops/memory/test_environment_heal.py
tests/ops/memory/test_governance_handoff.py
tests/ops/memory/test_handoff_schemas.py
tests/ops/memory/test_hook_envelope.py
tests/ops/memory/test_hook_relay.py
tests/ops/memory/test_hosted_hook_carrier.py
tests/ops/memory/test_hydration.py
tests/ops/memory/test_legacy_reconciliation.py
tests/ops/memory/test_mcp_instantiation.py
tests/ops/memory/test_mcp_surfaces.py
tests/ops/memory/test_namespace_context.py
tests/ops/memory/test_no_agent_lane_interposition.py
tests/ops/memory/test_no_local_memory_cognition.py
tests/ops/memory/test_receipt_contract.py
tests/ops/memory/test_receipts.py
tests/ops/memory/test_relay_continuation_supersession.py
tests/ops/memory/test_run_memory_mcp.py
tests/ops/memory/test_runtime_binding.py
tests/ops/memory/test_seal_artifact_provenance.py
tests/ops/memory/test_search_identity.py
tests/ops/memory/test_secret_isolation.py
tests/ops/memory/test_session_contracts.py
tests/ops/memory/test_session_handoff.py
tests/ops/memory/test_session_state.py
tests/ops/memory/test_store_compat.py
tests/ops/memory/test_surface_identity_bootstrap.py
tests/ops/memory/test_transport_boundary.py
tests/ops/memory/test_venv_ready.py
tests/ops/reports/test_handoff_delivery.py
tests/ops/reports/test_no_live_delivery_guard.py
tests/ops/reports/test_publish.py
tests/ops/secrets/test_capability_bind.py
tests/ops/secrets/test_capability_contract_inventory.py
tests/ops/secrets/test_capability_exec.py
tests/ops/secrets/test_capability_plane.py
tests/ops/secrets/test_gh_npm.py
tests/ops/secrets/test_gitguardian_single_name.py
tests/ops/secrets/test_hydrate_infisical.py
tests/ops/secrets/test_intelligence_corpus_infisical.py
tests/ops/secrets/test_manus_identity_plane.py
tests/ops/secrets/test_memory_prod_secret_refs.py
tests/ops/secrets/test_memory_secret_registration.py
tests/ops/secrets/test_operator_only_iam.py
tests/ops/secrets/test_provision_memory_hook_principal.py
tests/ops/secrets/test_provision_memory_operator_grants.py
tests/ops/secrets/test_sync_actions_secrets.py
tests/ops/secrets/test_sync_org_secrets.py
tests/ops/secrets/test_vault_mcp_bridge.py
tests/ops/test_authority_drift_detection.py
tests/ops/test_precommit_hash_pack_exclude.py
tests/ops/test_precommit_helm_yaml_exclude.py
tests/ops/test_precommit_markdown_hardbreak.py
tests/scripts/test_generate_subsystem_readmes.py
tests/skills/l9_global_architect/test_architecture_intelligence_binding.py
tests/skills/l9_global_architect/test_validate_product_architecture_decision.py
tests/skills/l9_global_architect/test_validate_runtime_alignment.py
tests/skills/l9_issue_remediation/test_post_issue_comment.py
tests/skills/l9_plan/test_plan_kernel_either_or.py
tests/skills/l9_plan_simple/test_plan_pipeline.py
tests/skills/l9_plan_simple/test_receipt_outside_governance.py
tests/skills/l9_plan_simple/test_renderer_fill.py
tests/skills/l9_plan_simple/test_section_receipt.py
tests/skills/l9_pr_audit/test_audit_pipeline.py
tests/skills/l9_pr_audit/test_canonical_authority_binding.py
tests/skills/l9_pr_integration_testing/test_runner_contract.py
tests/skills/l9_pr_integration_testing/test_scratch_git_isolation.py
tests/skills/l9_pr_remediation/test_ingest_signals_rest.py
tests/skills/l9_pr_remediation/test_protocol.py
tests/skills/l9_pr_remediation/test_reply_threads_transport.py
tests/skills/l9_release_publication/test_release_publication.py
tests/skills/test_l9_plan_campaign_source.py
tests/skills/test_l9_plan_simple_embedded.py
tests/skills/test_l9_repo_sync.py
tests/test_canonical_identity_projection.py
tests/test_coding_projection.py
tests/test_extract_bundle_data.py
tests/test_operating_plane_v2_projection.py
tests/tools/authority/test_produce_binding_bundle.py
tests/workflows/test_dag_authoring_alignment.py
tests/workflows/test_dags_discovery_boundary.py
tests/workflows/test_gmp_executor_authorized.py
tests/workflows/test_gmp_executor_todos.py
tests/workflows/test_intelligence_harvest_dag.py
tests/workflows/test_intelligence_harvest_langgraph.py
tests/workflows/test_langgraph_durable_resume.py
tests/workflows/test_migrate_executor_safety.py
tests/workflows/test_plan_simple_build_dag.py
tests/workflows/test_pr_train_dag.py
tests/workflows/test_runner_no_shell.py
tests/workflows/test_runner_validation.py
```

## BUILDER WRITE PATHS

- `tests/ops/scripts/test_pr_ci_test_coverage.py` (the test above, verbatim)
- `Repo.mk` (`REPO_TEST_FAST_PATHS`, literal; Repo.mk is additive_only, so append or amend under its
  protection rule) and/or `.github/workflows/*.yml` pull-request jobs, as the builder's map decides.

Anything that changes Core's expense-judge bound, removes a file from the universe (a new
`collect_ignore`/`--ignore`/`norecursedirs` entry), or edits the guard is a CTO-QUESTION, not a fix.

## DONE

- The guard and its eleven self-tests pass at the builder's head; `make test-fast` stays BOUNDED
  (Core's required check green) and within the workflow timeout.
- No test is skipped, deselected or removed from the universe to get green.
- The auditor re-audits the builder's PR at its exact head.

## NON-GOALS

- No change to what the nightly registry suite runs. No change to Core or `Quantum-L9/.github`.


## AMENDMENT 1 (2026-12-01): shrink-only pinned baseline

Supersedes the TEST, DONE and BUILDER WRITE PATHS sections above. The earlier text stays as written.

**Decision.** The master chose option (a): a shrink-only baseline. The binding conditions:

1. The guard fails on any collected test file that runs in no pull-request job **and** is not pinned.
2. The pinned list is frozen. The live list must be a subset of the frozen copy; removals pass, any
   addition fails. A **stale** entry also fails: a pinned file that now runs on pull requests, or is no
   longer collected (deleted, moved or ignored). So the list only ever shrinks, toward the truth.
3. The list names every file explicitly: no globs, no directories.
4. Discovery is unchanged: the universe is what the pytest configuration collects (the module above).
5. The list records the date and the `main` sha it was taken at: `2026-12-01`, `68dea6eca798f541462359466a94027ae995bc9f`.
6. The four root files `tests/test_coding_projection.py`, `tests/test_canonical_identity_projection.py`,
   `tests/test_extract_bundle_data.py` and `tests/test_operating_plane_v2_projection.py` are **not**
   pinned. On `main` the guard is red naming exactly those four, and it turns green once Lane F wires
   them into `REPO_TEST_FAST_PATHS`.

**Design.** The live list is data, `ops/config/pr-test-coverage-baseline.json` (schema
`l9.pr-test-coverage-baseline/v1`, `taken_at`, `main_sha`, `files`). The frozen copy is
`FROZEN_BASELINE` in the guard module, with `FROZEN_TAKEN_AT`, `FROZEN_MAIN_SHA` and `NEVER_PINNED`
(the four root files). The same pattern as G29's grandfather list: the guard module carries the frozen
truth, and the data file may only shrink against it. Re-measured on `68dea6eca798f541462359466a94027ae995bc9f`: universe 468, covered
174, uncovered 294 (the same 294 files as on `77d2dca4`). Pinned: those 294 minus the four, which is
290 files.

Five tests replace `test_every_collected_test_file_runs_on_pull_requests`:

| test | condition |
|---|---|
| `test_every_collected_test_file_runs_on_pull_requests_or_is_pinned` | 1, 6 |
| `test_baseline_records_when_and_where_it_was_taken` | 5 |
| `test_baseline_only_shrinks` (no duplicates, live ⊆ frozen, none of the four) | 2, 6 |
| `test_baseline_names_every_file_explicitly` (no `*?[]{}`, a `.py` file, a normalised path) | 3 |
| `test_baseline_has_no_stale_entry` (every entry still collected and still not run on PRs) | 2 |

The eleven deriver self-tests are unchanged.

### BUILDER WRITE PATHS (amended)

- `tests/ops/scripts/test_pr_ci_test_coverage.py`: the module below, verbatim (the guard path).
- `ops/config/pr-test-coverage-baseline.json`: the file below, verbatim. Afterwards only entry
  removals (which the stale check forces when a file starts running on pull requests).
- `Repo.mk` `REPO_TEST_FAST_PATHS` (literal; Core's expense judge): add the four root files.

Adding a baseline entry, editing `FROZEN_*` or `NEVER_PINNED`, or changing the universe is a
CTO-QUESTION, never a fix.

### TEST (verbatim: `tests/ops/scripts/test_pr_ci_test_coverage.py`)

```python
"""Every collected test file runs in at least one CI job on pull requests (G30, amended).

Finding (campaign CG-GOV-FRICTION-2026-12-01-v1, lane G30): no job that runs on
pull_request collected tests/test_coding_projection.py, so four regressions on
PR #1260 went green in CI and were caught only by the independent audit.

The job -> path map is derived, never hand-listed:

* the universe is what this repository's pytest configuration collects from the
  root (pyproject ``[tool.pytest.ini_options]``: testpaths, norecursedirs,
  python_files and the ``--ignore`` options in addopts; plus the root conftest's
  ``collect_ignore``), together with the files under ``owned_paths`` of every
  other ``pytest`` suite in ``ops/config/python-contract.json``;
* the covered set is what the steps of every job in ``.github/workflows`` that
  triggers on ``pull_request`` run: ``pytest`` and ``python -m unittest discover``
  invocations in ``run:`` scripts, and the same invocations in the recipes of
  every ``make`` target those scripts call (prerequisites and nested ``$(MAKE)``
  calls included), with Make variables expanded from the repository's Makefiles.

A step or job ``if:`` that only compares ``github.event_name`` is evaluated for
``pull_request``; any other condition (changed-files outputs and the like) is
counted as running, because such a job does run on the pull requests it is for.
A job a ``workflow_dispatch``/``schedule``-only workflow owns never counts.

Baseline (G30 amendment, master decision (a)): the files that ran in no pull-request job when
the baseline was taken (main @ 68dea6ec, 2026-12-01) are pinned by explicit path in
``ops/config/pr-test-coverage-baseline.json``. The pinned list only shrinks: it may not grow
beyond the frozen copy below, and an entry that now runs on pull requests or is no longer
collected is stale and fails until it is removed.

This module runs no test suite and imports no test module; it reads files.
"""

from __future__ import annotations

import ast
import fnmatch
import json
import re
import shlex
import subprocess
import tomllib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
PR_EVENTS = frozenset({"pull_request", "pull_request_target"})
DEFAULT_PYTHON_FILES = ("test_*.py", "*_test.py")
# pytest options that consume the following argument (so it is not a path).
PYTEST_VALUE_OPTIONS = frozenset(
    {
        "-p",
        "-k",
        "-m",
        "-c",
        "-o",
        "-n",
        "-W",
        "--junitxml",
        "--junit-xml",
        "--dist",
        "--timeout",
        "--tb",
        "--cov",
        "--cov-report",
        "--cov-fail-under",
        "--ignore",
        "--ignore-glob",
        "--deselect",
        "--rootdir",
        "--basetemp",
        "--maxfail",
        "--durations",
        "--import-mode",
        "--confcutdir",
        "--log-level",
        "--color",
        "--capture",
        "--override-ini",
        "--maxprocesses",
        "--numprocesses",
    }
)
_SHELL_VAR = re.compile(r"\$\{(\w+)\}|\$(\w+)")
_MAKE_VAR = re.compile(r"\$\(([A-Za-z_][A-Za-z0-9_]*)\)|\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


# --------------------------------------------------------------------------- universe


def _tracked(root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", "*.py"],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p]


def _pytest_ini(root: Path) -> dict[str, Any]:
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    ini = data.get("tool", {}).get("pytest", {}).get("ini_options", {})
    return ini if isinstance(ini, dict) else {}


def _addopts_ignores(addopts: str) -> list[str]:
    tokens = shlex.split(addopts)
    found: list[str] = []
    for i, tok in enumerate(tokens):
        if tok.startswith("--ignore="):
            found.append(tok.split("=", 1)[1])
        elif tok == "--ignore" and i + 1 < len(tokens):
            found.append(tokens[i + 1])
    return found


def _conftest_collect_ignore(root: Path) -> list[str]:
    """String entries of the root conftest's ``collect_ignore`` (=, +=, append, extend)."""
    path = root / "conftest.py"
    if not path.exists():
        return []
    found: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        value: ast.expr | None = None
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == "collect_ignore" for t in targets):
                value = node.value
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "collect_ignore"
            and node.func.attr in {"append", "extend"}
            and node.args
        ):
            value = node.args[0]
        if value is None:
            continue
        for const in ast.walk(value):
            if isinstance(const, ast.Constant) and isinstance(const.value, str):
                found.append(const.value)
    return found


def _under(path: str, prefix: str) -> bool:
    prefix = prefix.strip("/").removeprefix("./")
    return prefix in ("", ".") or path == prefix or path.startswith(prefix + "/")


def collected_test_files(root: Path = REPO) -> set[str]:
    """What the repository's pytest configuration and suite registry collect."""
    ini = _pytest_ini(root)
    testpaths = [str(p) for p in ini.get("testpaths", ["."])]
    norecurse = [str(p) for p in ini.get("norecursedirs", [])]
    patterns = ini.get("python_files", list(DEFAULT_PYTHON_FILES))
    if isinstance(patterns, str):
        patterns = patterns.split()
    ignored = _addopts_ignores(str(ini.get("addopts", ""))) + _conftest_collect_ignore(root)

    def is_test_file(path: str) -> bool:
        return any(fnmatch.fnmatch(PurePosixPath(path).name, p) for p in patterns)

    def collectable(path: str) -> bool:
        parts = PurePosixPath(path).parts
        if any(fnmatch.fnmatch(d, pat) for d in parts[:-1] for pat in norecurse):
            return False
        return is_test_file(path) and any(_under(path, t) for t in testpaths)

    tracked = _tracked(root)
    universe = {p for p in tracked if collectable(p) and not any(_under(p, i) for i in ignored)}
    contract = root / "ops" / "config" / "python-contract.json"
    if contract.exists():
        for suite in json.loads(contract.read_text(encoding="utf-8")).get("suites", []):
            if suite.get("kind") != "pytest" or suite.get("id") == "repo-root":
                continue
            for owned in suite.get("owned_paths", []):
                universe |= {p for p in tracked if _under(p, owned) and is_test_file(p)}
    return universe


# --------------------------------------------------------------------------- make graph


@dataclass
class MakeGraph:
    variables: dict[str, str] = field(default_factory=dict)
    rules: dict[str, tuple[list[str], list[str]]] = field(default_factory=dict)

    def expand(self, text: str, depth: int = 0) -> str:
        if depth > 20:
            return text

        def repl(match: re.Match[str]) -> str:
            name = match.group(1) or match.group(2)
            if name == "CURDIR":
                return "."
            if name in self.variables:
                return self.expand(self.variables[name], depth + 1)
            return match.group(0)

        return _MAKE_VAR.sub(repl, text)


def _logical_lines(text: str) -> Iterator[str]:
    buffer = ""
    for raw in text.splitlines():
        if raw.endswith("\\"):
            buffer += raw[:-1] + " "
            continue
        yield buffer + raw
        buffer = ""
    if buffer:
        yield buffer


_ASSIGN = re.compile(
    r"^(?:override\s+|export\s+)?([A-Za-z_][A-Za-z0-9_.]*)\s*(:=|::=|\?=|\+=|=)(.*)$"
)
_RULE = re.compile(r"^([^\t#=:][^=:]*?)\s*::?(?!=)\s*(.*)$")
_DIRECTIVE = re.compile(r"^(ifeq|ifneq|ifdef|ifndef|else|endif|define|endef|\$\()")


def load_make_graph(makefile: Path) -> MakeGraph:
    """Variables and rules of *makefile* and everything it includes (all branches)."""
    graph = MakeGraph()
    seen: set[Path] = set()

    def parse(path: Path) -> None:
        if path in seen or not path.is_file():
            return
        seen.add(path)
        current: list[str] = []
        for line in _logical_lines(path.read_text(encoding="utf-8")):
            if line.startswith("\t"):
                for target in current:
                    graph.rules.setdefault(target, ([], []))[1].append(line[1:])
                continue
            stripped = line.split("#", 1)[0].strip()
            if not stripped:
                continue
            include = re.match(r"^-?s?include\s+(.+)$", stripped)
            if include:
                current = []
                for name in graph.expand(include.group(1)).split():
                    matches = sorted(makefile.parent.glob(name)) or [makefile.parent / name]
                    for candidate in matches:
                        parse(candidate)
                continue
            if _DIRECTIVE.match(stripped):
                current = []
                continue
            assign = _ASSIGN.match(stripped)
            if assign:
                name, op, value = assign.group(1), assign.group(2), assign.group(3).strip()
                if op == "+=":
                    graph.variables[name] = f"{graph.variables.get(name, '')} {value}".strip()
                elif op == "?=":
                    graph.variables.setdefault(name, value)
                else:
                    graph.variables[name] = value
                current = []
                continue
            rule = _RULE.match(stripped)
            if not rule:
                current = []
                continue
            rest = rule.group(2)
            if _ASSIGN.match(rest.strip()):  # target-specific variable
                current = []
                continue
            prereqs, _, inline = rest.partition(";")
            current = [t for t in graph.expand(rule.group(1)).split() if not t.startswith(".")]
            for target in current:
                entry = graph.rules.setdefault(target, ([], []))
                entry[0].extend(prereqs.split())
                if inline.strip():
                    entry[1].append(inline.strip())

    parse(makefile)
    return graph


# --------------------------------------------------------------------------- shell commands


@dataclass(frozen=True)
class Run:
    """One test-runner invocation: the repo-relative paths it collects from."""

    paths: tuple[str, ...]
    ignores: tuple[str, ...] = ()
    unittest_pattern: str | None = None
    origin: str = ""


def _norm(cwd: str, path: str) -> str:
    parts: list[str] = []
    for part in (PurePosixPath(cwd) / path.split("::", 1)[0]).parts:
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
            continue
        parts.append(part)
    return "/".join(parts) or "."


def _subst(token: str, env: dict[str, str]) -> str | None:
    """*token* with shell variables substituted, or None when one is unknown."""
    unresolved = False

    def repl(match: re.Match[str]) -> str:
        nonlocal unresolved
        name = match.group(1) or match.group(2)
        if name in env:
            return env[name]
        unresolved = True
        return match.group(0)

    value = _SHELL_VAR.sub(repl, token)
    return None if unresolved else value


def _segments(line: str) -> list[str]:
    return [s for s in re.split(r"\s*(?:&&|\|\||;|\|)\s*", line) if s.strip()]


def _pytest_run(tokens: list[str], cwd: str, env: dict[str, str], origin: str) -> Run | None:
    for i, tok in enumerate(tokens):
        as_module = tok == "pytest" and i > 0 and tokens[i - 1] == "-m"
        as_binary = PurePosixPath(tok).name in {"pytest", "py.test"} and not as_module
        if not (as_module or as_binary):
            continue
        paths: list[str] = []
        ignores: list[str] = []
        args = tokens[i + 1 :]
        j = 0
        while j < len(args):
            arg = args[j]
            if arg.startswith("--ignore="):
                ignores.append(arg.split("=", 1)[1])
            elif arg in PYTEST_VALUE_OPTIONS:
                if arg == "--ignore" and j + 1 < len(args):
                    ignores.append(args[j + 1])
                j += 1
            elif not arg.startswith("-"):
                value = _subst(arg, env)
                if value:  # an unresolved variable selects nothing it can prove
                    paths.extend(value.split())
            j += 1
        return Run(
            tuple(_norm(cwd, p) for p in paths or ["."]),
            tuple(_norm(cwd, p) for p in ignores),
            origin=origin,
        )
    return None


def _unittest_run(tokens: list[str], cwd: str, origin: str) -> Run | None:
    if "unittest" not in tokens:
        return None
    index = tokens.index("unittest")
    args = tokens[index + 1 :]
    if index == 0 or tokens[index - 1] != "-m" or "discover" not in args:
        return None
    start, pattern = ".", "test*.py"
    for j, arg in enumerate(args[:-1]):
        if arg in ("-s", "--start-directory"):
            start = args[j + 1]
        if arg in ("-p", "--pattern"):
            pattern = args[j + 1]
    return Run((_norm(cwd, start),), unittest_pattern=pattern, origin=origin)


def _make_call(tokens: list[str]) -> tuple[str, list[str]] | None:
    for i, tok in enumerate(tokens):
        if PurePosixPath(tok).name != "make" and tok not in ("$(MAKE)", "${MAKE}"):
            continue
        directory, targets = ".", []
        args = tokens[i + 1 :]
        j = 0
        while j < len(args):
            arg = args[j]
            if arg in ("-C", "--directory") and j + 1 < len(args):
                directory = args[j + 1]
                j += 1
            elif arg in ("-f", "--file", "--makefile", "-j", "-l") and j + 1 < len(args):
                j += 1
            elif not arg.startswith("-") and "=" not in arg:
                targets.append(arg)
            j += 1
        return directory, targets
    return None


class Deriver:
    """Derives the test runs that shell scripts (and the make targets they call) perform."""

    def __init__(self, root: Path = REPO) -> None:
        self.root = root
        self._graphs: dict[str, MakeGraph | None] = {}

    def graph(self, directory: str) -> MakeGraph | None:
        if directory not in self._graphs:
            makefile = self.root / directory / "Makefile"
            self._graphs[directory] = load_make_graph(makefile) if makefile.is_file() else None
        return self._graphs[directory]

    def make_runs(
        self, directory: str, targets: list[str], origin: str, seen: set[str]
    ) -> list[Run]:
        graph = self.graph(directory)
        if graph is None:
            return []
        runs: list[Run] = []
        for target in targets or list(graph.rules)[:1]:
            key = f"{directory}:{target}"
            if key in seen or target not in graph.rules:
                continue
            seen.add(key)
            prereqs, recipe = graph.rules[target]
            expanded = [p for prereq in prereqs for p in graph.expand(prereq).split()]
            runs += self.make_runs(directory, expanded, origin, seen)
            script = "\n".join(graph.expand(line).lstrip("@-+ ") for line in recipe)
            runs += self.script_runs(script, f"{origin} -> make {target}", directory, seen)
        return runs

    def script_runs(
        self, script: str, origin: str, cwd: str = ".", seen: set[str] | None = None
    ) -> list[Run]:
        seen = set() if seen is None else seen
        env: dict[str, str] = {}
        runs: list[Run] = []
        loops: list[tuple[str, list[str]]] = []
        heredoc: str | None = None
        for line in _logical_lines(script):
            text = line.strip()
            if heredoc is not None:
                if text == heredoc:
                    heredoc = None
                continue
            marker = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", text)
            if marker:
                heredoc = marker.group(1)
            if not text or text.startswith("#"):
                continue
            loop = re.match(r"^for\s+(\w+)\s+in\s+(.*?)\s*;\s*do\b(.*)$", text)
            if loop:
                loops.append((loop.group(1), loop.group(2).split()))
                text = loop.group(3).strip()
            if re.match(r"^done\b", text):
                if loops:
                    loops.pop()
                continue
            for segment in _segments(text):
                try:
                    tokens = shlex.split(segment, comments=True)
                except ValueError:
                    continue
                assign = re.match(r"^(\w+)=(\S*)$", tokens[0]) if tokens else None
                if assign and len(tokens) == 1:
                    value = _subst(assign.group(2), env)
                    if value is not None:
                        env[assign.group(1)] = value
                    continue
                while tokens and re.match(r"^\w+=", tokens[0]):  # VAR=x command
                    tokens = tokens[1:]
                if not tokens:
                    continue
                if tokens[0] == "cd" and len(tokens) > 1:
                    cwd = _norm(cwd, tokens[1])
                    continue
                call = _make_call(tokens)
                if call:
                    runs += self.make_runs(_norm(cwd, call[0]), call[1], origin, seen)
                    continue
                bindings = [{name: v} for name, values in loops[-1:] for v in values] or [{}]
                for binding in bindings:
                    scope = {**env, **binding}
                    found = _pytest_run(tokens, cwd, scope, origin) or _unittest_run(
                        tokens, cwd, origin
                    )
                    if found:
                        runs.append(found)
        return runs


# --------------------------------------------------------------------------- workflows


def triggers_on_pull_request(document: dict[Any, Any]) -> bool:
    on = document.get("on", document.get(True))  # YAML 1.1 reads a bare `on` key as True
    if isinstance(on, str):
        return on in PR_EVENTS
    if isinstance(on, (list, dict)):
        return any(event in PR_EVENTS for event in on)
    return False


_EVENT_CMP = re.compile(r"github\.event_name\s*(==|!=)\s*'([^']*)'")


def runs_on_pull_request(condition: Any) -> bool:
    """Evaluate an ``if:`` for a pull_request; a non-event condition counts as running."""
    if condition is None or condition is True:
        return True
    if condition is False:
        return False
    text = re.sub(r"^\$\{\{\s*|\s*\}\}$", "", str(condition).strip())
    if "github.event_name" not in text:
        return True
    text = _EVENT_CMP.sub(
        lambda m: str((m.group(1) == "==") == (m.group(2) == "pull_request")), text
    )
    if re.sub(r"True|False|&&|\|\||!|\(|\)|\s", "", text):
        return True
    expression = text.replace("&&", " and ").replace("||", " or ").replace("!", " not ")
    return bool(eval(expression, {"__builtins__": {}}, {}))  # noqa: S307 - True/False/and/or/not only


def _workflow_runs(root: Path, path: Path, document: dict[Any, Any], deriver: Deriver) -> list[Run]:
    runs: list[Run] = []
    for job_id, job in (document.get("jobs") or {}).items():
        if not isinstance(job, dict) or not runs_on_pull_request(job.get("if")):
            continue
        uses = job.get("uses")
        if isinstance(uses, str):
            called = root / uses.split("@", 1)[0]
            if uses.startswith("./") and called.is_file():
                inner = yaml.safe_load(called.read_text(encoding="utf-8"))
                runs += _workflow_runs(root, called, inner, deriver)
            continue
        default_cwd = ((job.get("defaults") or {}).get("run") or {}).get("working-directory", ".")
        for step in job.get("steps") or []:
            if not isinstance(step, dict) or "run" not in step:
                continue
            if not runs_on_pull_request(step.get("if")):
                continue
            cwd = _norm(".", str(step.get("working-directory", default_cwd)))
            origin = f"{path.relative_to(root)}:{job_id}:{step.get('name', '')}"
            runs += deriver.script_runs(str(step["run"]), origin, cwd)
    return runs


def pull_request_runs(root: Path = REPO) -> list[Run]:
    deriver = Deriver(root)
    runs: list[Run] = []
    for path in sorted((root / ".github" / "workflows").glob("*.y*ml")):
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(document, dict) and triggers_on_pull_request(document):
            runs += _workflow_runs(root, path, document, deriver)
    return runs


def covered_by(runs: Iterable[Run], universe: set[str]) -> dict[str, list[str]]:
    covered: dict[str, list[str]] = {}
    for run in runs:
        for path in universe:
            if not any(_under(path, target) for target in run.paths):
                continue
            if any(_under(path, ignore) for ignore in run.ignores):
                continue
            name = PurePosixPath(path).name
            if run.unittest_pattern and not fnmatch.fnmatch(name, run.unittest_pattern):
                continue
            covered.setdefault(path, []).append(run.origin)
    return covered


# --------------------------------------------------------------------------- the baseline

BASELINE = REPO / "ops" / "config" / "pr-test-coverage-baseline.json"
BASELINE_SCHEMA = "l9.pr-test-coverage-baseline/v1"
FROZEN_TAKEN_AT = "2026-12-01"
FROZEN_MAIN_SHA = "68dea6eca798f541462359466a94027ae995bc9f"
#: The root projection tests the baseline must never pin (master condition 6).
NEVER_PINNED = frozenset(
    {
        "tests/test_canonical_identity_projection.py",
        "tests/test_coding_projection.py",
        "tests/test_extract_bundle_data.py",
        "tests/test_operating_plane_v2_projection.py",
    }
)
#: The pinned files as taken at FROZEN_MAIN_SHA. Shrink-only: the live baseline is a subset.
FROZEN_BASELINE = frozenset(
    {
        "autonomy/tests/chaos/test_lease_identity.py",
        "autonomy/tests/negative/test_adapter_bypass.py",
        "autonomy/tests/test_claim_overlap.py",
        "autonomy/tests/test_cursor_admission_binding.py",
        "autonomy/tests/test_cursor_host_bridge.py",
        "autonomy/tests/test_cursor_result_contract.py",
        "autonomy/tests/test_cursor_role_conformance.py",
        "autonomy/tests/test_peer_neutral_autonomy.py",
        "autonomy/tests/test_policy_embedding.py",
        "autonomy/tests/test_swarm_contracts.py",
        "autonomy/tests/test_swarm_scheduling.py",
        "autonomy/tests/test_wave1.py",
        "autonomy/tests/test_wave2.py",
        "autonomy/tests/test_wave3.py",
        "environment/agents/adapters/claude-agent-sdk/tests/test_l9_agent.py",
        "environment/agents/adapters/manus/tests/test_capability_derivation.py",
        "environment/agents/adapters/manus/tests/test_infisical_mcp_server.py",
        "environment/agents/adapters/manus/tests/test_manus_adapter.py",
        "environment/agents/adapters/manus/tests/test_mcp_server.py",
        "environment/agents/adapters/manus/tests/test_memory_authority.py",
        "environment/agents/adapters/manus/tests/test_memory_lifecycle.py",
        "environment/agents/adapters/manus/tests/test_native_memory_boundary.py",
        "environment/agents/adapters/manus/tests/test_render_infisical_mcp_connector.py",
        "environment/agents/adapters/manus/tests/test_session_env.py",
        "environment/agents/adapters/manus/tests/test_session_start.py",
        "environment/agents/adapters/manus/tests/test_tools_binding.py",
        "environment/agents/adapters/manus/tests/test_tools_capabilities.py",
        "environment/agents/adapters/manus/tests/test_tools_commands.py",
        "environment/agents/adapters/manus/tests/test_tools_contracts.py",
        "environment/agents/adapters/manus/tests/test_tools_diff.py",
        "environment/agents/adapters/manus/tests/test_tools_resolve.py",
        "environment/agents/adapters/manus/tests/test_tools_validate_artifact.py",
        "environment/agents/cursor-subagents/tests/test_result_bridge.py",
        "environment/agents/cursor-subagents/tests/test_result_correlation.py",
        "environment/agents/deployment/tests/test_deployment.py",
        "environment/agents/generated-data/ingress/tests/test_ingress.py",
        "environment/agents/generated-data/ingress/tests/test_ingress_receipt_contract.py",
        "environment/agents/generated-data/ingress/tests/test_pipeline_import_order.py",
        "environment/agents/generated-data/ingress/tests/test_receipt_paths.py",
        "environment/agents/generated-data/tests/conformance/test_wave3_conformance.py",
        "environment/agents/generated-data/tests/golden/test_golden_pipeline.py",
        "environment/agents/generated-data/tests/instantiation/test_final_instantiation.py",
        "environment/agents/generated-data/tests/integration/test_memory_delivery_protocol.py",
        "environment/agents/generated-data/tests/integration/test_memory_outbox_drain.py",
        "environment/agents/generated-data/tests/negative/test_fail_closed.py",
        "environment/agents/generated-data/tests/routing/test_end_to_end_routing.py",
        "environment/agents/generated-data/tests/test_ingest_memory_candidate.py",
        "environment/agents/integration/test_agent_closed_loop.py",
        "environment/agents/integration/test_generated_data_execution.py",
        "environment/agents/lifecycle/tests/test_host_lifecycle.py",
        "environment/agents/lifecycle/tests/test_host_native_lifecycle.py",
        "environment/agents/lifecycle/tests/test_host_role_flows.py",
        "environment/agents/lifecycle/tests/test_lifecycle.py",
        "environment/agents/lifecycle/tests/test_receipt_ids.py",
        "environment/agents/readiness/tests/test_readiness.py",
        "environment/agents/results/tests/test_cursor_subagent_adapter.py",
        "environment/agents/results/tests/test_gateway.py",
        "environment/agents/runtime_paths_test.py",
        "environment/agents/tools/test_executable_peers.py",
        "environment/agents/tools/test_peer_neutral_autonomy_binding.py",
        "environment/agents/tools/test_validators.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_authority_semantics.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_bootstrap.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_claim_lease.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_cli.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_join_merge.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_scheduler.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_state_dir.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_state_store.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_worker_lane.py",
        "ops/graphiti/hydration/test_archive_transcript.py",
        "ops/graphiti/hydration/test_hydration.py",
        "ops/graphiti/hydration/test_pickup_restatement.py",
        "ops/scripts/test_pr_gate_attribution.py",
        "ops/scripts/test_python_contract.py",
        "ops/scripts/test_required_contexts_report.py",
        "ops/scripts/test_root_file_protection.py",
        "ops/scripts/test_workspace_clean.py",
        "ops/scripts/tests/test_bootstrap_diagnostic_contract.py",
        "ops/scripts/tests/test_bootstrap_invariants.py",
        "ops/scripts/tests/test_capability_plane_counts_degraded.py",
        "ops/scripts/tests/test_check_rules_standard.py",
        "ops/scripts/tests/test_classify_hydrate_state.py",
        "ops/scripts/tests/test_claude_projection.py",
        "ops/scripts/tests/test_compose_issue_body.py",
        "ops/scripts/tests/test_compose_pr_body.py",
        "ops/scripts/tests/test_compose_pr_intent_drift.py",
        "ops/scripts/tests/test_compose_pr_reviewer_intent.py",
        "ops/scripts/tests/test_cursor_shared_bootstrap_edge.py",
        "ops/scripts/tests/test_fixture_wrapper_reentry_guard.py",
        "ops/scripts/tests/test_governance_refresh_receipt.py",
        "ops/scripts/tests/test_governance_self_check_adr_gate.py",
        "ops/scripts/tests/test_l9_analysis_governance.py",
        "ops/scripts/tests/test_merge_driver_generated.py",
        "ops/scripts/tests/test_org_dotgithub.py",
        "ops/scripts/tests/test_pr_overlap_check.py",
        "ops/scripts/tests/test_pr_threads.py",
        "ops/scripts/tests/test_probe_network_posture.py",
        "ops/scripts/tests/test_project_llm_rules.py",
        "ops/scripts/tests/test_reconcile_claude_commands.py",
        "ops/scripts/tests/test_reconcile_rule_adapters_ownership.py",
        "ops/scripts/tests/test_reconcile_skills_ownership.py",
        "ops/scripts/tests/test_resolve_stack_tip.py",
        "ops/scripts/tests/test_rule_frontmatter.py",
        "ops/scripts/tests/test_run_skill_self_tests.py",
        "ops/scripts/tests/test_runtime_readiness_receipt.py",
        "ops/scripts/tests/test_select_pr_pytest_paths.py",
        "ops/scripts/tests/test_session_git_excludes.py",
        "ops/scripts/tests/test_session_start_runtime_report.py",
        "ops/scripts/tests/test_sonarcloud_workflow.py",
        "ops/scripts/tests/test_stack_pr.py",
        "ops/scripts/tests/test_sync_org_pr_template.py",
        "ops/scripts/tests/test_user_scope_settings.py",
        "ops/scripts/tests/test_validate_gh_package_deps.py",
        "ops/scripts/tests/test_validate_governance_contract_surface.py",
        "ops/scripts/tests/test_validate_legacy_doctrine_residue.py",
        "ops/scripts/tests/test_validate_workflow_action_pins.py",
        "ops/secrets/test_aws_cli_preflight.py",
        "ops/secrets/test_aws_secrets.py",
        "ops/secrets/test_capability_exit_codes.py",
        "ops/secrets/test_capability_hosts.py",
        "ops/secrets/test_session_start_secrets.py",
        "ops/ui-operator/test_ui_operator.py",
        "skills/l9-claude-coding-contract-compiler/scripts/test_target_validation.py",
        "skills/l9-coding-agent/tests/test_coding_agent_canonical_binding.py",
        "skills/l9-dag-authoring/tests/test_skill.py",
        "skills/l9-git-work-preserve/scripts/pack_self_test.py",
        "skills/l9-intelligence-harvest/tests/test_acceptance_boundaries.py",
        "skills/l9-intelligence-harvest/tests/test_evidence_closure.py",
        "skills/l9-intelligence-harvest/tests/test_harvested_invariants.py",
        "skills/l9-intelligence-harvest/tests/test_portability_authority.py",
        "skills/l9-intelligence-harvest/tests/test_qualification.py",
        "skills/l9-intelligence-harvest/tests/test_ranking.py",
        "skills/l9-intelligence-harvest/tests/test_security_and_activation.py",
        "skills/l9-intelligence-harvest/tests/test_source_acquisition.py",
        "skills/l9-pipeline-audit/scripts/shelf_plans_self_test.py",
        "skills/l9-skill-compiler/tests/test_topology_cli.py",
        "skills/l9-skill-compiler/tests/test_topology_decision.py",
        "skills/l9-strategic-plan/scripts/test_evaluate_behavior.py",
        "skills/l9-strategic-plan/scripts/test_policy.py",
        "skills/l9-strategic-plan/scripts/test_sv_assessment.py",
        "skills/l9-strategic-plan/scripts/test_sv_binding.py",
        "skills/l9-strategic-plan/scripts/test_sv_compare.py",
        "skills/l9-strategic-plan/scripts/test_validate_working_plan.py",
        "skills/l9-update-agent-docs/tests/test_adr_compile.py",
        "skills/l9-update-agent-docs/tests/test_consumer_contracts.py",
        "skills/l9-update-agent-docs/tests/test_filetree.py",
        "skills/l9-update-agent-docs/tests/test_module_readmes.py",
        "skills/l9-update-agent-docs/tests/test_operational_surfaces.py",
        "skills/l9-update-agent-docs/tests/test_pyproject_analyzer.py",
        "skills/l9-update-agent-docs/tests/test_readme_evidence.py",
        "skills/l9-update-agent-docs/tests/test_readme_plan.py",
        "skills/l9-update-agent-docs/tests/test_readme_renderers.py",
        "skills/l9-update-agent-docs/tests/test_readme_targets.py",
        "skills/l9-update-agent-docs/tests/test_repo_docs.py",
        "skills/l9-update-agent-docs/tests/test_signal_ledger.py",
        "skills/l9-update-agent-docs/tests/test_source_evidence_quality.py",
        "skills/l9-update-agent-docs/tests/test_surface_contract_analyzers.py",
        "skills/l9-violations/tests/test_check_register.py",
        "tests/adapters/claude_code/test_capability_friction_contract.py",
        "tests/adapters/claude_code/test_l9_hook_exec_guard.py",
        "tests/adapters/claude_code/test_single_owner_capability_planes.py",
        "tests/commands/test_gmp_slash_contract.py",
        "tests/contracts/test_rules_contract_compiler.py",
        "tests/environment/adapters/test_l9_hook_exec_refresh.py",
        "tests/environment/adapters/test_session_deps_cloud.py",
        "tests/environment/adapters/test_session_start_context7_cause.py",
        "tests/environment/adapters/test_session_start_refresh_guard.py",
        "tests/github_workflows/test_branch_hygiene_squash_merged.py",
        "tests/github_workflows/test_codeql_reusable_detect.py",
        "tests/governance/policy/test_compile_governance_policy.py",
        "tests/governance/policy/test_resolve_governance_model.py",
        "tests/ops/ci_parity/test_baseline.py",
        "tests/ops/ci_parity/test_core_gate.py",
        "tests/ops/ci_parity/test_core_scope.py",
        "tests/ops/ci_parity/test_findings.py",
        "tests/ops/ci_parity/test_fixtures.py",
        "tests/ops/ci_parity/test_manifest_install.py",
        "tests/ops/ci_parity/test_run.py",
        "tests/ops/ci_parity/test_summarize_full_block_list.py",
        "tests/ops/hooks/test_before_shell_execution_gate.py",
        "tests/ops/hooks/test_plan_memory_prefetch.py",
        "tests/ops/hooks/test_pr_publish_memory_write.py",
        "tests/ops/hooks/test_session_start_close_gap.py",
        "tests/ops/hooks/test_session_start_memory_binding.py",
        "tests/ops/hooks/test_subagent_prefetch_close.py",
        "tests/ops/lib/test_safe_https.py",
        "tests/ops/memory/test_agent_assertion.py",
        "tests/ops/memory/test_agent_identity.py",
        "tests/ops/memory/test_agent_lane.py",
        "tests/ops/memory/test_agent_memory_identity.py",
        "tests/ops/memory/test_agent_write.py",
        "tests/ops/memory/test_agent_write_schema.py",
        "tests/ops/memory/test_agent_write_semantics.py",
        "tests/ops/memory/test_assertion_export_fail_closed.py",
        "tests/ops/memory/test_assigned_groups_lockstep.py",
        "tests/ops/memory/test_auth0_native_oauth.py",
        "tests/ops/memory/test_canonical_epoch.py",
        "tests/ops/memory/test_canonical_validation.py",
        "tests/ops/memory/test_cli.py",
        "tests/ops/memory/test_close.py",
        "tests/ops/memory/test_control_plane_client.py",
        "tests/ops/memory/test_diagnostics.py",
        "tests/ops/memory/test_egress_boundary.py",
        "tests/ops/memory/test_environment_heal.py",
        "tests/ops/memory/test_governance_handoff.py",
        "tests/ops/memory/test_handoff_schemas.py",
        "tests/ops/memory/test_hook_envelope.py",
        "tests/ops/memory/test_hook_relay.py",
        "tests/ops/memory/test_hosted_hook_carrier.py",
        "tests/ops/memory/test_hydration.py",
        "tests/ops/memory/test_legacy_reconciliation.py",
        "tests/ops/memory/test_mcp_instantiation.py",
        "tests/ops/memory/test_mcp_surfaces.py",
        "tests/ops/memory/test_namespace_context.py",
        "tests/ops/memory/test_no_agent_lane_interposition.py",
        "tests/ops/memory/test_no_local_memory_cognition.py",
        "tests/ops/memory/test_receipt_contract.py",
        "tests/ops/memory/test_receipts.py",
        "tests/ops/memory/test_relay_continuation_supersession.py",
        "tests/ops/memory/test_run_memory_mcp.py",
        "tests/ops/memory/test_runtime_binding.py",
        "tests/ops/memory/test_seal_artifact_provenance.py",
        "tests/ops/memory/test_search_identity.py",
        "tests/ops/memory/test_secret_isolation.py",
        "tests/ops/memory/test_session_contracts.py",
        "tests/ops/memory/test_session_handoff.py",
        "tests/ops/memory/test_session_state.py",
        "tests/ops/memory/test_store_compat.py",
        "tests/ops/memory/test_surface_identity_bootstrap.py",
        "tests/ops/memory/test_transport_boundary.py",
        "tests/ops/memory/test_venv_ready.py",
        "tests/ops/reports/test_handoff_delivery.py",
        "tests/ops/reports/test_no_live_delivery_guard.py",
        "tests/ops/reports/test_publish.py",
        "tests/ops/secrets/test_capability_bind.py",
        "tests/ops/secrets/test_capability_contract_inventory.py",
        "tests/ops/secrets/test_capability_exec.py",
        "tests/ops/secrets/test_capability_plane.py",
        "tests/ops/secrets/test_gh_npm.py",
        "tests/ops/secrets/test_gitguardian_single_name.py",
        "tests/ops/secrets/test_hydrate_infisical.py",
        "tests/ops/secrets/test_intelligence_corpus_infisical.py",
        "tests/ops/secrets/test_manus_identity_plane.py",
        "tests/ops/secrets/test_memory_prod_secret_refs.py",
        "tests/ops/secrets/test_memory_secret_registration.py",
        "tests/ops/secrets/test_operator_only_iam.py",
        "tests/ops/secrets/test_provision_memory_hook_principal.py",
        "tests/ops/secrets/test_provision_memory_operator_grants.py",
        "tests/ops/secrets/test_sync_actions_secrets.py",
        "tests/ops/secrets/test_sync_org_secrets.py",
        "tests/ops/secrets/test_vault_mcp_bridge.py",
        "tests/ops/test_authority_drift_detection.py",
        "tests/ops/test_precommit_hash_pack_exclude.py",
        "tests/ops/test_precommit_helm_yaml_exclude.py",
        "tests/ops/test_precommit_markdown_hardbreak.py",
        "tests/scripts/test_generate_subsystem_readmes.py",
        "tests/skills/l9_global_architect/test_architecture_intelligence_binding.py",
        "tests/skills/l9_global_architect/test_validate_product_architecture_decision.py",
        "tests/skills/l9_global_architect/test_validate_runtime_alignment.py",
        "tests/skills/l9_issue_remediation/test_post_issue_comment.py",
        "tests/skills/l9_plan/test_plan_kernel_either_or.py",
        "tests/skills/l9_plan_simple/test_plan_pipeline.py",
        "tests/skills/l9_plan_simple/test_receipt_outside_governance.py",
        "tests/skills/l9_plan_simple/test_renderer_fill.py",
        "tests/skills/l9_plan_simple/test_section_receipt.py",
        "tests/skills/l9_pr_audit/test_audit_pipeline.py",
        "tests/skills/l9_pr_audit/test_canonical_authority_binding.py",
        "tests/skills/l9_pr_integration_testing/test_runner_contract.py",
        "tests/skills/l9_pr_integration_testing/test_scratch_git_isolation.py",
        "tests/skills/l9_pr_remediation/test_ingest_signals_rest.py",
        "tests/skills/l9_pr_remediation/test_protocol.py",
        "tests/skills/l9_pr_remediation/test_reply_threads_transport.py",
        "tests/skills/l9_release_publication/test_release_publication.py",
        "tests/skills/test_l9_plan_campaign_source.py",
        "tests/skills/test_l9_plan_simple_embedded.py",
        "tests/skills/test_l9_repo_sync.py",
        "tests/tools/authority/test_produce_binding_bundle.py",
        "tests/workflows/test_dag_authoring_alignment.py",
        "tests/workflows/test_dags_discovery_boundary.py",
        "tests/workflows/test_gmp_executor_authorized.py",
        "tests/workflows/test_gmp_executor_todos.py",
        "tests/workflows/test_intelligence_harvest_dag.py",
        "tests/workflows/test_intelligence_harvest_langgraph.py",
        "tests/workflows/test_langgraph_durable_resume.py",
        "tests/workflows/test_migrate_executor_safety.py",
        "tests/workflows/test_plan_simple_build_dag.py",
        "tests/workflows/test_pr_train_dag.py",
        "tests/workflows/test_runner_no_shell.py",
        "tests/workflows/test_runner_validation.py",
    }
)


def _baseline() -> dict[str, Any]:
    document = json.loads(BASELINE.read_text(encoding="utf-8"))
    assert isinstance(document, dict) and document.get("schema") == BASELINE_SCHEMA, BASELINE
    assert isinstance(document.get("files"), list), "baseline files must be a list"
    return document


def _pinned() -> list[str]:
    return list(_baseline()["files"])


# --------------------------------------------------------------------------- the guard


def test_every_collected_test_file_runs_on_pull_requests_or_is_pinned() -> None:
    universe = collected_test_files()
    uncovered = universe - set(covered_by(pull_request_runs(), universe))
    unpinned = sorted(uncovered - set(_pinned()))
    assert not unpinned, (
        f"{len(unpinned)} collected test files run in no CI job that triggers on "
        "pull_request and are not on the pinned baseline; add them to a pull-request job "
        "(for example Repo.mk REPO_TEST_FAST_PATHS), never to the baseline:\n" + "\n".join(unpinned)
    )


def test_baseline_records_when_and_where_it_was_taken() -> None:
    document = _baseline()
    assert (document.get("taken_at"), document.get("main_sha")) == (
        FROZEN_TAKEN_AT,
        FROZEN_MAIN_SHA,
    )


def test_baseline_only_shrinks() -> None:
    pinned = _pinned()
    assert len(pinned) == len(set(pinned)), "duplicate baseline entry"
    added = sorted(set(pinned) - FROZEN_BASELINE)
    assert not added, f"the pinned baseline may only shrink; added: {added}"
    assert not set(pinned) & NEVER_PINNED, "a root projection test may never be pinned"


def test_baseline_names_every_file_explicitly() -> None:
    for entry in _pinned():
        assert isinstance(entry, str) and entry == entry.strip(), repr(entry)
        assert not any(ch in entry for ch in "*?[]{}"), f"glob in baseline entry: {entry}"
        assert entry.endswith(".py") and not entry.endswith("/"), f"not a file: {entry}"
        assert entry == _norm(".", entry), f"not a normalised repository path: {entry}"


def test_baseline_has_no_stale_entry() -> None:
    universe = collected_test_files()
    covered = set(covered_by(pull_request_runs(), universe))
    gone = sorted(p for p in _pinned() if p not in universe)
    now_run = sorted(p for p in _pinned() if p in covered)
    assert not gone, f"pinned files no longer collected (remove them): {gone}"
    assert not now_run, f"pinned files now run on pull requests (remove them): {now_run}"


# --------------------------------------------------------------------------- the deriver itself


def test_universe_honours_the_pytest_configuration() -> None:
    universe = collected_test_files()
    assert "tests/test_coding_projection.py" in universe
    assert "workflows/dags/test_pipeline_dag.py" not in universe  # addopts --ignore
    assert not any(p.startswith("tests/environment/program_execution/") for p in universe)
    assert not any("_archived" in PurePosixPath(p).parts for p in universe)  # norecursedirs


def test_make_test_fast_is_followed_to_its_literal_paths() -> None:
    runs = [r for r in pull_request_runs() if "-> make repo-test-fast" in r.origin]
    assert runs, "the pull_request job's `make test-fast` was not followed to repo-test-fast"
    expected = set(load_make_graph(REPO / "Makefile").expand("$(REPO_TEST_FAST_PATHS)").split())
    assert expected and expected <= {p for r in runs for p in r.paths}


def test_schedule_only_steps_and_workflows_do_not_count() -> None:
    origins = [r.origin for r in pull_request_runs()]
    assert not any("pytest full suite" in o for o in origins)  # schedule/dispatch step
    assert not any(o.startswith(".github/workflows/sonarcloud.yml") for o in origins)


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        (None, True),
        ("github.event_name != 'schedule' && github.event_name != 'workflow_dispatch'", True),
        ("github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'", False),
        ("${{ github.event_name == 'pull_request' }}", True),
        ("steps.changes.outputs.any == 'true'", True),
        ("github.event_name == 'push' && steps.x.outputs.y == 'true'", True),
    ],
)
def test_event_conditions(condition: object, expected: bool) -> None:
    assert runs_on_pull_request(condition) is expected


def test_deriver_reads_loops_cd_make_and_unittest(tmp_path: Path) -> None:
    (tmp_path / "Makefile").write_text(
        "PATHS := \\\n\ta/tests \\\n\tb/test_b.py\n"
        "fast: inner\n\t$(PYTHON) -m pytest $(PATHS) --ignore=a/tests/skip -q\n"
        "inner:\n\t@$(MAKE) --no-print-directory deep\n"
        "deep:\n\tpytest c\n"
    )
    script = (
        "set -e\n"
        "for t in d/test_one.py d/test_two.py; do\n"
        '  python3 -m pytest -q "$t"\n'
        "done\n"
        "make --no-print-directory fast\n"
        "python3 - <<'PY'\nimport pytest\npytest.main(['ignored'])\nPY\n"
        "cd e && python -m unittest discover -s tests -p 'test_*.py'\n"
    )
    runs = Deriver(tmp_path).script_runs(script, "wf")
    paths = {p for r in runs for p in r.paths}
    assert paths == {"d/test_one.py", "d/test_two.py", "e/tests", "a/tests", "b/test_b.py", "c"}
    universe = {
        "a/tests/test_a.py",
        "a/tests/skip/test_s.py",
        "e/tests/test_e.py",
        "e/tests/helper_test.py",
        "f/test_f.py",
    }
    assert set(covered_by(runs, universe)) == {"a/tests/test_a.py", "e/tests/test_e.py"}


def test_pull_request_trigger_shapes() -> None:
    assert triggers_on_pull_request({True: {"pull_request": None}})
    assert triggers_on_pull_request({"on": ["push", "pull_request"]})
    assert triggers_on_pull_request({"on": "pull_request"})
    assert not triggers_on_pull_request({True: {"schedule": [], "workflow_dispatch": None}})
```

### BASELINE (verbatim: `ops/config/pr-test-coverage-baseline.json`)

```json
{
  "schema": "l9.pr-test-coverage-baseline/v1",
  "description": "Collected test files that ran in no pull-request CI job when this baseline was taken. Shrink-only (tests/ops/scripts/test_pr_ci_test_coverage.py): remove an entry when its file runs on pull requests or is no longer collected; never add one.",
  "taken_at": "2026-12-01",
  "main_sha": "68dea6eca798f541462359466a94027ae995bc9f",
  "files": [
    "autonomy/tests/chaos/test_lease_identity.py",
    "autonomy/tests/negative/test_adapter_bypass.py",
    "autonomy/tests/test_claim_overlap.py",
    "autonomy/tests/test_cursor_admission_binding.py",
    "autonomy/tests/test_cursor_host_bridge.py",
    "autonomy/tests/test_cursor_result_contract.py",
    "autonomy/tests/test_cursor_role_conformance.py",
    "autonomy/tests/test_peer_neutral_autonomy.py",
    "autonomy/tests/test_policy_embedding.py",
    "autonomy/tests/test_swarm_contracts.py",
    "autonomy/tests/test_swarm_scheduling.py",
    "autonomy/tests/test_wave1.py",
    "autonomy/tests/test_wave2.py",
    "autonomy/tests/test_wave3.py",
    "environment/agents/adapters/claude-agent-sdk/tests/test_l9_agent.py",
    "environment/agents/adapters/manus/tests/test_capability_derivation.py",
    "environment/agents/adapters/manus/tests/test_infisical_mcp_server.py",
    "environment/agents/adapters/manus/tests/test_manus_adapter.py",
    "environment/agents/adapters/manus/tests/test_mcp_server.py",
    "environment/agents/adapters/manus/tests/test_memory_authority.py",
    "environment/agents/adapters/manus/tests/test_memory_lifecycle.py",
    "environment/agents/adapters/manus/tests/test_native_memory_boundary.py",
    "environment/agents/adapters/manus/tests/test_render_infisical_mcp_connector.py",
    "environment/agents/adapters/manus/tests/test_session_env.py",
    "environment/agents/adapters/manus/tests/test_session_start.py",
    "environment/agents/adapters/manus/tests/test_tools_binding.py",
    "environment/agents/adapters/manus/tests/test_tools_capabilities.py",
    "environment/agents/adapters/manus/tests/test_tools_commands.py",
    "environment/agents/adapters/manus/tests/test_tools_contracts.py",
    "environment/agents/adapters/manus/tests/test_tools_diff.py",
    "environment/agents/adapters/manus/tests/test_tools_resolve.py",
    "environment/agents/adapters/manus/tests/test_tools_validate_artifact.py",
    "environment/agents/cursor-subagents/tests/test_result_bridge.py",
    "environment/agents/cursor-subagents/tests/test_result_correlation.py",
    "environment/agents/deployment/tests/test_deployment.py",
    "environment/agents/generated-data/ingress/tests/test_ingress.py",
    "environment/agents/generated-data/ingress/tests/test_ingress_receipt_contract.py",
    "environment/agents/generated-data/ingress/tests/test_pipeline_import_order.py",
    "environment/agents/generated-data/ingress/tests/test_receipt_paths.py",
    "environment/agents/generated-data/tests/conformance/test_wave3_conformance.py",
    "environment/agents/generated-data/tests/golden/test_golden_pipeline.py",
    "environment/agents/generated-data/tests/instantiation/test_final_instantiation.py",
    "environment/agents/generated-data/tests/integration/test_memory_delivery_protocol.py",
    "environment/agents/generated-data/tests/integration/test_memory_outbox_drain.py",
    "environment/agents/generated-data/tests/negative/test_fail_closed.py",
    "environment/agents/generated-data/tests/routing/test_end_to_end_routing.py",
    "environment/agents/generated-data/tests/test_ingest_memory_candidate.py",
    "environment/agents/integration/test_agent_closed_loop.py",
    "environment/agents/integration/test_generated_data_execution.py",
    "environment/agents/lifecycle/tests/test_host_lifecycle.py",
    "environment/agents/lifecycle/tests/test_host_native_lifecycle.py",
    "environment/agents/lifecycle/tests/test_host_role_flows.py",
    "environment/agents/lifecycle/tests/test_lifecycle.py",
    "environment/agents/lifecycle/tests/test_receipt_ids.py",
    "environment/agents/readiness/tests/test_readiness.py",
    "environment/agents/results/tests/test_cursor_subagent_adapter.py",
    "environment/agents/results/tests/test_gateway.py",
    "environment/agents/runtime_paths_test.py",
    "environment/agents/tools/test_executable_peers.py",
    "environment/agents/tools/test_peer_neutral_autonomy_binding.py",
    "environment/agents/tools/test_validators.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_authority_semantics.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_bootstrap.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_claim_lease.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_cli.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_join_merge.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_scheduler.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_state_dir.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_state_store.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_worker_lane.py",
    "ops/graphiti/hydration/test_archive_transcript.py",
    "ops/graphiti/hydration/test_hydration.py",
    "ops/graphiti/hydration/test_pickup_restatement.py",
    "ops/scripts/test_pr_gate_attribution.py",
    "ops/scripts/test_python_contract.py",
    "ops/scripts/test_required_contexts_report.py",
    "ops/scripts/test_root_file_protection.py",
    "ops/scripts/test_workspace_clean.py",
    "ops/scripts/tests/test_bootstrap_diagnostic_contract.py",
    "ops/scripts/tests/test_bootstrap_invariants.py",
    "ops/scripts/tests/test_capability_plane_counts_degraded.py",
    "ops/scripts/tests/test_check_rules_standard.py",
    "ops/scripts/tests/test_classify_hydrate_state.py",
    "ops/scripts/tests/test_claude_projection.py",
    "ops/scripts/tests/test_compose_issue_body.py",
    "ops/scripts/tests/test_compose_pr_body.py",
    "ops/scripts/tests/test_compose_pr_intent_drift.py",
    "ops/scripts/tests/test_compose_pr_reviewer_intent.py",
    "ops/scripts/tests/test_cursor_shared_bootstrap_edge.py",
    "ops/scripts/tests/test_fixture_wrapper_reentry_guard.py",
    "ops/scripts/tests/test_governance_refresh_receipt.py",
    "ops/scripts/tests/test_governance_self_check_adr_gate.py",
    "ops/scripts/tests/test_l9_analysis_governance.py",
    "ops/scripts/tests/test_merge_driver_generated.py",
    "ops/scripts/tests/test_org_dotgithub.py",
    "ops/scripts/tests/test_pr_overlap_check.py",
    "ops/scripts/tests/test_pr_threads.py",
    "ops/scripts/tests/test_probe_network_posture.py",
    "ops/scripts/tests/test_project_llm_rules.py",
    "ops/scripts/tests/test_reconcile_claude_commands.py",
    "ops/scripts/tests/test_reconcile_rule_adapters_ownership.py",
    "ops/scripts/tests/test_reconcile_skills_ownership.py",
    "ops/scripts/tests/test_resolve_stack_tip.py",
    "ops/scripts/tests/test_rule_frontmatter.py",
    "ops/scripts/tests/test_run_skill_self_tests.py",
    "ops/scripts/tests/test_runtime_readiness_receipt.py",
    "ops/scripts/tests/test_select_pr_pytest_paths.py",
    "ops/scripts/tests/test_session_git_excludes.py",
    "ops/scripts/tests/test_session_start_runtime_report.py",
    "ops/scripts/tests/test_sonarcloud_workflow.py",
    "ops/scripts/tests/test_stack_pr.py",
    "ops/scripts/tests/test_sync_org_pr_template.py",
    "ops/scripts/tests/test_user_scope_settings.py",
    "ops/scripts/tests/test_validate_gh_package_deps.py",
    "ops/scripts/tests/test_validate_governance_contract_surface.py",
    "ops/scripts/tests/test_validate_legacy_doctrine_residue.py",
    "ops/scripts/tests/test_validate_workflow_action_pins.py",
    "ops/secrets/test_aws_cli_preflight.py",
    "ops/secrets/test_aws_secrets.py",
    "ops/secrets/test_capability_exit_codes.py",
    "ops/secrets/test_capability_hosts.py",
    "ops/secrets/test_session_start_secrets.py",
    "ops/ui-operator/test_ui_operator.py",
    "skills/l9-claude-coding-contract-compiler/scripts/test_target_validation.py",
    "skills/l9-coding-agent/tests/test_coding_agent_canonical_binding.py",
    "skills/l9-dag-authoring/tests/test_skill.py",
    "skills/l9-git-work-preserve/scripts/pack_self_test.py",
    "skills/l9-intelligence-harvest/tests/test_acceptance_boundaries.py",
    "skills/l9-intelligence-harvest/tests/test_evidence_closure.py",
    "skills/l9-intelligence-harvest/tests/test_harvested_invariants.py",
    "skills/l9-intelligence-harvest/tests/test_portability_authority.py",
    "skills/l9-intelligence-harvest/tests/test_qualification.py",
    "skills/l9-intelligence-harvest/tests/test_ranking.py",
    "skills/l9-intelligence-harvest/tests/test_security_and_activation.py",
    "skills/l9-intelligence-harvest/tests/test_source_acquisition.py",
    "skills/l9-pipeline-audit/scripts/shelf_plans_self_test.py",
    "skills/l9-skill-compiler/tests/test_topology_cli.py",
    "skills/l9-skill-compiler/tests/test_topology_decision.py",
    "skills/l9-strategic-plan/scripts/test_evaluate_behavior.py",
    "skills/l9-strategic-plan/scripts/test_policy.py",
    "skills/l9-strategic-plan/scripts/test_sv_assessment.py",
    "skills/l9-strategic-plan/scripts/test_sv_binding.py",
    "skills/l9-strategic-plan/scripts/test_sv_compare.py",
    "skills/l9-strategic-plan/scripts/test_validate_working_plan.py",
    "skills/l9-update-agent-docs/tests/test_adr_compile.py",
    "skills/l9-update-agent-docs/tests/test_consumer_contracts.py",
    "skills/l9-update-agent-docs/tests/test_filetree.py",
    "skills/l9-update-agent-docs/tests/test_module_readmes.py",
    "skills/l9-update-agent-docs/tests/test_operational_surfaces.py",
    "skills/l9-update-agent-docs/tests/test_pyproject_analyzer.py",
    "skills/l9-update-agent-docs/tests/test_readme_evidence.py",
    "skills/l9-update-agent-docs/tests/test_readme_plan.py",
    "skills/l9-update-agent-docs/tests/test_readme_renderers.py",
    "skills/l9-update-agent-docs/tests/test_readme_targets.py",
    "skills/l9-update-agent-docs/tests/test_repo_docs.py",
    "skills/l9-update-agent-docs/tests/test_signal_ledger.py",
    "skills/l9-update-agent-docs/tests/test_source_evidence_quality.py",
    "skills/l9-update-agent-docs/tests/test_surface_contract_analyzers.py",
    "skills/l9-violations/tests/test_check_register.py",
    "tests/adapters/claude_code/test_capability_friction_contract.py",
    "tests/adapters/claude_code/test_l9_hook_exec_guard.py",
    "tests/adapters/claude_code/test_single_owner_capability_planes.py",
    "tests/commands/test_gmp_slash_contract.py",
    "tests/contracts/test_rules_contract_compiler.py",
    "tests/environment/adapters/test_l9_hook_exec_refresh.py",
    "tests/environment/adapters/test_session_deps_cloud.py",
    "tests/environment/adapters/test_session_start_context7_cause.py",
    "tests/environment/adapters/test_session_start_refresh_guard.py",
    "tests/github_workflows/test_branch_hygiene_squash_merged.py",
    "tests/github_workflows/test_codeql_reusable_detect.py",
    "tests/governance/policy/test_compile_governance_policy.py",
    "tests/governance/policy/test_resolve_governance_model.py",
    "tests/ops/ci_parity/test_baseline.py",
    "tests/ops/ci_parity/test_core_gate.py",
    "tests/ops/ci_parity/test_core_scope.py",
    "tests/ops/ci_parity/test_findings.py",
    "tests/ops/ci_parity/test_fixtures.py",
    "tests/ops/ci_parity/test_manifest_install.py",
    "tests/ops/ci_parity/test_run.py",
    "tests/ops/ci_parity/test_summarize_full_block_list.py",
    "tests/ops/hooks/test_before_shell_execution_gate.py",
    "tests/ops/hooks/test_plan_memory_prefetch.py",
    "tests/ops/hooks/test_pr_publish_memory_write.py",
    "tests/ops/hooks/test_session_start_close_gap.py",
    "tests/ops/hooks/test_session_start_memory_binding.py",
    "tests/ops/hooks/test_subagent_prefetch_close.py",
    "tests/ops/lib/test_safe_https.py",
    "tests/ops/memory/test_agent_assertion.py",
    "tests/ops/memory/test_agent_identity.py",
    "tests/ops/memory/test_agent_lane.py",
    "tests/ops/memory/test_agent_memory_identity.py",
    "tests/ops/memory/test_agent_write.py",
    "tests/ops/memory/test_agent_write_schema.py",
    "tests/ops/memory/test_agent_write_semantics.py",
    "tests/ops/memory/test_assertion_export_fail_closed.py",
    "tests/ops/memory/test_assigned_groups_lockstep.py",
    "tests/ops/memory/test_auth0_native_oauth.py",
    "tests/ops/memory/test_canonical_epoch.py",
    "tests/ops/memory/test_canonical_validation.py",
    "tests/ops/memory/test_cli.py",
    "tests/ops/memory/test_close.py",
    "tests/ops/memory/test_control_plane_client.py",
    "tests/ops/memory/test_diagnostics.py",
    "tests/ops/memory/test_egress_boundary.py",
    "tests/ops/memory/test_environment_heal.py",
    "tests/ops/memory/test_governance_handoff.py",
    "tests/ops/memory/test_handoff_schemas.py",
    "tests/ops/memory/test_hook_envelope.py",
    "tests/ops/memory/test_hook_relay.py",
    "tests/ops/memory/test_hosted_hook_carrier.py",
    "tests/ops/memory/test_hydration.py",
    "tests/ops/memory/test_legacy_reconciliation.py",
    "tests/ops/memory/test_mcp_instantiation.py",
    "tests/ops/memory/test_mcp_surfaces.py",
    "tests/ops/memory/test_namespace_context.py",
    "tests/ops/memory/test_no_agent_lane_interposition.py",
    "tests/ops/memory/test_no_local_memory_cognition.py",
    "tests/ops/memory/test_receipt_contract.py",
    "tests/ops/memory/test_receipts.py",
    "tests/ops/memory/test_relay_continuation_supersession.py",
    "tests/ops/memory/test_run_memory_mcp.py",
    "tests/ops/memory/test_runtime_binding.py",
    "tests/ops/memory/test_seal_artifact_provenance.py",
    "tests/ops/memory/test_search_identity.py",
    "tests/ops/memory/test_secret_isolation.py",
    "tests/ops/memory/test_session_contracts.py",
    "tests/ops/memory/test_session_handoff.py",
    "tests/ops/memory/test_session_state.py",
    "tests/ops/memory/test_store_compat.py",
    "tests/ops/memory/test_surface_identity_bootstrap.py",
    "tests/ops/memory/test_transport_boundary.py",
    "tests/ops/memory/test_venv_ready.py",
    "tests/ops/reports/test_handoff_delivery.py",
    "tests/ops/reports/test_no_live_delivery_guard.py",
    "tests/ops/reports/test_publish.py",
    "tests/ops/secrets/test_capability_bind.py",
    "tests/ops/secrets/test_capability_contract_inventory.py",
    "tests/ops/secrets/test_capability_exec.py",
    "tests/ops/secrets/test_capability_plane.py",
    "tests/ops/secrets/test_gh_npm.py",
    "tests/ops/secrets/test_gitguardian_single_name.py",
    "tests/ops/secrets/test_hydrate_infisical.py",
    "tests/ops/secrets/test_intelligence_corpus_infisical.py",
    "tests/ops/secrets/test_manus_identity_plane.py",
    "tests/ops/secrets/test_memory_prod_secret_refs.py",
    "tests/ops/secrets/test_memory_secret_registration.py",
    "tests/ops/secrets/test_operator_only_iam.py",
    "tests/ops/secrets/test_provision_memory_hook_principal.py",
    "tests/ops/secrets/test_provision_memory_operator_grants.py",
    "tests/ops/secrets/test_sync_actions_secrets.py",
    "tests/ops/secrets/test_sync_org_secrets.py",
    "tests/ops/secrets/test_vault_mcp_bridge.py",
    "tests/ops/test_authority_drift_detection.py",
    "tests/ops/test_precommit_hash_pack_exclude.py",
    "tests/ops/test_precommit_helm_yaml_exclude.py",
    "tests/ops/test_precommit_markdown_hardbreak.py",
    "tests/scripts/test_generate_subsystem_readmes.py",
    "tests/skills/l9_global_architect/test_architecture_intelligence_binding.py",
    "tests/skills/l9_global_architect/test_validate_product_architecture_decision.py",
    "tests/skills/l9_global_architect/test_validate_runtime_alignment.py",
    "tests/skills/l9_issue_remediation/test_post_issue_comment.py",
    "tests/skills/l9_plan/test_plan_kernel_either_or.py",
    "tests/skills/l9_plan_simple/test_plan_pipeline.py",
    "tests/skills/l9_plan_simple/test_receipt_outside_governance.py",
    "tests/skills/l9_plan_simple/test_renderer_fill.py",
    "tests/skills/l9_plan_simple/test_section_receipt.py",
    "tests/skills/l9_pr_audit/test_audit_pipeline.py",
    "tests/skills/l9_pr_audit/test_canonical_authority_binding.py",
    "tests/skills/l9_pr_integration_testing/test_runner_contract.py",
    "tests/skills/l9_pr_integration_testing/test_scratch_git_isolation.py",
    "tests/skills/l9_pr_remediation/test_ingest_signals_rest.py",
    "tests/skills/l9_pr_remediation/test_protocol.py",
    "tests/skills/l9_pr_remediation/test_reply_threads_transport.py",
    "tests/skills/l9_release_publication/test_release_publication.py",
    "tests/skills/test_l9_plan_campaign_source.py",
    "tests/skills/test_l9_plan_simple_embedded.py",
    "tests/skills/test_l9_repo_sync.py",
    "tests/tools/authority/test_produce_binding_bundle.py",
    "tests/workflows/test_dag_authoring_alignment.py",
    "tests/workflows/test_dags_discovery_boundary.py",
    "tests/workflows/test_gmp_executor_authorized.py",
    "tests/workflows/test_gmp_executor_todos.py",
    "tests/workflows/test_intelligence_harvest_dag.py",
    "tests/workflows/test_intelligence_harvest_langgraph.py",
    "tests/workflows/test_langgraph_durable_resume.py",
    "tests/workflows/test_migrate_executor_safety.py",
    "tests/workflows/test_plan_simple_build_dag.py",
    "tests/workflows/test_pr_train_dag.py",
    "tests/workflows/test_runner_no_shell.py",
    "tests/workflows/test_runner_validation.py"
  ]
}
```

### RED OUTPUT on `68dea6eca798f541462359466a94027ae995bc9f` with the two files above added and nothing else changed

Command: `.venv/bin/python -m pytest tests/ops/scripts/test_pr_ci_test_coverage.py -q -p no:cacheprovider --tb=short`

```text
F...............                                                         [100%]
=================================== FAILURES ===================================
______ test_every_collected_test_file_runs_on_pull_requests_or_is_pinned _______
tests/ops/scripts/test_pr_ci_test_coverage.py:907: in test_every_collected_test_file_runs_on_pull_requests_or_is_pinned
    assert not unpinned, (
E   AssertionError: 4 collected test files run in no CI job that triggers on pull_request and are not on the pinned baseline; add them to a pull-request job (for example Repo.mk REPO_TEST_FAST_PATHS), never to the baseline:
E     tests/test_canonical_identity_projection.py
E     tests/test_coding_projection.py
E     tests/test_extract_bundle_data.py
E     tests/test_operating_plane_v2_projection.py
E   assert not ['tests/test_canonical_identity_projection.py', 'tests/test_coding_projection.py', 'tests/test_extract_bundle_data.py', 'tests/test_operating_plane_v2_projection.py']
=========================== short test summary info ============================
FAILED tests/ops/scripts/test_pr_ci_test_coverage.py::test_every_collected_test_file_runs_on_pull_requests_or_is_pinned
1 failed, 15 passed in 1.08s
```

### Proof of the conditions (each a temporary edit on that tree, then restored)

| edit | result |
|---|---|
| none (as above) | 1 failed (the guard, naming exactly the four), 15 passed |
| the four added to `REPO_TEST_FAST_PATHS` | 16 passed |
| also `tests/workflows` added to `REPO_TEST_FAST_PATHS`, baseline not shrunk | `test_baseline_has_no_stale_entry` fails |
| `tests/test_coding_projection.py` appended to the baseline | `test_baseline_only_shrinks` fails |
| a glob entry `autonomy/tests/*.py` | `test_baseline_names_every_file_explicitly` fails (and shrink, stale) |
| an entry for a file that does not exist | `test_baseline_only_shrinks` and `test_baseline_has_no_stale_entry` fail |
| `main_sha` changed | `test_baseline_records_when_and_where_it_was_taken` fails |

### DONE (amended)

- At the builder's head all 16 tests pass, with the four root files in `REPO_TEST_FAST_PATHS` and the
  baseline unchanged or shrunk (never grown). `make test-fast` stays BOUNDED.
- The auditor re-audits the builder's PR at its exact head.


## AMENDMENT 2 (2026-12-01): no `eval` in the `if:` evaluator

Supersedes AMENDMENT 1's TEST section only. Everything else in AMENDMENT 1 stands: the baseline file
and its content, the builder write paths, the conditions and DONE. The earlier text stays as written.

**Finding.** Lane F's publish is blocked by `Analyze (central Core)`. Core's Semgrep rule
`l9.baseline.python.exec-eval-use` (`l9_ci/rulesets/semgrep/python/l9-baseline-security.yml`) flags
the `eval` in `runs_on_pull_request` (AMENDMENT 1 module, line 525). Reproduced locally with Core's
rule set: AMENDMENT 1's module gives 1 result, `exec-eval-use` at line 525. The module below gives 0.
No `nosemgrep` suppression is used.

**Change** (behaviour otherwise identical):

- `eval` is replaced by an explicit parser. `_bool_tokens` accepts only `True`, `False`, `&&`, `||`,
  `!`, `(` and `)` (after the existing `github.event_name ==/!= '…'` substitution). `_bool_value`
  evaluates with GitHub's precedence: `!` binds tighter than `&&`, and `&&` tighter than `||`.
- Anything else, or a malformed expression, returns "counts as running" (`True`), exactly the rule in
  GUARD DESIGN. AMENDMENT 1's `eval` raised `SyntaxError` on a malformed expression such as an
  unclosed `(`. That is the only behaviour difference.
- Five cases are added to `test_event_conditions`: negation, `||` and an unclosed parenthesis. Nothing
  else in the module changes.

**Equivalence.** The old and new evaluators agree on all 40 well-formed conditions: every `if:` in
`.github/workflows`, every case in `test_event_conditions` and an absent condition. 16 of the 40
compare `github.event_name`.
They differ only on the malformed case, where the old one raised `SyntaxError`.

### TEST (verbatim: `tests/ops/scripts/test_pr_ci_test_coverage.py`)

The baseline `ops/config/pr-test-coverage-baseline.json` is unchanged from AMENDMENT 1 (byte-identical).

```python
"""Every collected test file runs in at least one CI job on pull requests (G30, amended twice).

Finding (campaign CG-GOV-FRICTION-2026-12-01-v1, lane G30): no job that runs on
pull_request collected tests/test_coding_projection.py, so four regressions on
PR #1260 went green in CI and were caught only by the independent audit.

The job -> path map is derived, never hand-listed:

* the universe is what this repository's pytest configuration collects from the
  root (pyproject ``[tool.pytest.ini_options]``: testpaths, norecursedirs,
  python_files and the ``--ignore`` options in addopts; plus the root conftest's
  ``collect_ignore``), together with the files under ``owned_paths`` of every
  other ``pytest`` suite in ``ops/config/python-contract.json``;
* the covered set is what the steps of every job in ``.github/workflows`` that
  triggers on ``pull_request`` run: ``pytest`` and ``python -m unittest discover``
  invocations in ``run:`` scripts, and the same invocations in the recipes of
  every ``make`` target those scripts call (prerequisites and nested ``$(MAKE)``
  calls included), with Make variables expanded from the repository's Makefiles.

A step or job ``if:`` that only compares ``github.event_name`` is evaluated for
``pull_request``; any other condition (changed-files outputs and the like) is
counted as running, because such a job does run on the pull requests it is for.
A job a ``workflow_dispatch``/``schedule``-only workflow owns never counts.

Baseline (G30 amendment, master decision (a)): the files that ran in no pull-request job when
the baseline was taken (main @ 68dea6ec, 2026-12-01) are pinned by explicit path in
``ops/config/pr-test-coverage-baseline.json``. The pinned list only shrinks: it may not grow
beyond the frozen copy below, and an entry that now runs on pull requests or is no longer
collected is stale and fails until it is removed.

This module runs no test suite and imports no test module; it reads files.
"""

from __future__ import annotations

import ast
import fnmatch
import json
import re
import shlex
import subprocess
import tomllib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
PR_EVENTS = frozenset({"pull_request", "pull_request_target"})
DEFAULT_PYTHON_FILES = ("test_*.py", "*_test.py")
# pytest options that consume the following argument (so it is not a path).
PYTEST_VALUE_OPTIONS = frozenset(
    {
        "-p",
        "-k",
        "-m",
        "-c",
        "-o",
        "-n",
        "-W",
        "--junitxml",
        "--junit-xml",
        "--dist",
        "--timeout",
        "--tb",
        "--cov",
        "--cov-report",
        "--cov-fail-under",
        "--ignore",
        "--ignore-glob",
        "--deselect",
        "--rootdir",
        "--basetemp",
        "--maxfail",
        "--durations",
        "--import-mode",
        "--confcutdir",
        "--log-level",
        "--color",
        "--capture",
        "--override-ini",
        "--maxprocesses",
        "--numprocesses",
    }
)
_SHELL_VAR = re.compile(r"\$\{(\w+)\}|\$(\w+)")
_MAKE_VAR = re.compile(r"\$\(([A-Za-z_][A-Za-z0-9_]*)\)|\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


# --------------------------------------------------------------------------- universe


def _tracked(root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", "*.py"],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p]


def _pytest_ini(root: Path) -> dict[str, Any]:
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    ini = data.get("tool", {}).get("pytest", {}).get("ini_options", {})
    return ini if isinstance(ini, dict) else {}


def _addopts_ignores(addopts: str) -> list[str]:
    tokens = shlex.split(addopts)
    found: list[str] = []
    for i, tok in enumerate(tokens):
        if tok.startswith("--ignore="):
            found.append(tok.split("=", 1)[1])
        elif tok == "--ignore" and i + 1 < len(tokens):
            found.append(tokens[i + 1])
    return found


def _conftest_collect_ignore(root: Path) -> list[str]:
    """String entries of the root conftest's ``collect_ignore`` (=, +=, append, extend)."""
    path = root / "conftest.py"
    if not path.exists():
        return []
    found: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        value: ast.expr | None = None
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == "collect_ignore" for t in targets):
                value = node.value
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "collect_ignore"
            and node.func.attr in {"append", "extend"}
            and node.args
        ):
            value = node.args[0]
        if value is None:
            continue
        for const in ast.walk(value):
            if isinstance(const, ast.Constant) and isinstance(const.value, str):
                found.append(const.value)
    return found


def _under(path: str, prefix: str) -> bool:
    prefix = prefix.strip("/").removeprefix("./")
    return prefix in ("", ".") or path == prefix or path.startswith(prefix + "/")


def collected_test_files(root: Path = REPO) -> set[str]:
    """What the repository's pytest configuration and suite registry collect."""
    ini = _pytest_ini(root)
    testpaths = [str(p) for p in ini.get("testpaths", ["."])]
    norecurse = [str(p) for p in ini.get("norecursedirs", [])]
    patterns = ini.get("python_files", list(DEFAULT_PYTHON_FILES))
    if isinstance(patterns, str):
        patterns = patterns.split()
    ignored = _addopts_ignores(str(ini.get("addopts", ""))) + _conftest_collect_ignore(root)

    def is_test_file(path: str) -> bool:
        return any(fnmatch.fnmatch(PurePosixPath(path).name, p) for p in patterns)

    def collectable(path: str) -> bool:
        parts = PurePosixPath(path).parts
        if any(fnmatch.fnmatch(d, pat) for d in parts[:-1] for pat in norecurse):
            return False
        return is_test_file(path) and any(_under(path, t) for t in testpaths)

    tracked = _tracked(root)
    universe = {p for p in tracked if collectable(p) and not any(_under(p, i) for i in ignored)}
    contract = root / "ops" / "config" / "python-contract.json"
    if contract.exists():
        for suite in json.loads(contract.read_text(encoding="utf-8")).get("suites", []):
            if suite.get("kind") != "pytest" or suite.get("id") == "repo-root":
                continue
            for owned in suite.get("owned_paths", []):
                universe |= {p for p in tracked if _under(p, owned) and is_test_file(p)}
    return universe


# --------------------------------------------------------------------------- make graph


@dataclass
class MakeGraph:
    variables: dict[str, str] = field(default_factory=dict)
    rules: dict[str, tuple[list[str], list[str]]] = field(default_factory=dict)

    def expand(self, text: str, depth: int = 0) -> str:
        if depth > 20:
            return text

        def repl(match: re.Match[str]) -> str:
            name = match.group(1) or match.group(2)
            if name == "CURDIR":
                return "."
            if name in self.variables:
                return self.expand(self.variables[name], depth + 1)
            return match.group(0)

        return _MAKE_VAR.sub(repl, text)


def _logical_lines(text: str) -> Iterator[str]:
    buffer = ""
    for raw in text.splitlines():
        if raw.endswith("\\"):
            buffer += raw[:-1] + " "
            continue
        yield buffer + raw
        buffer = ""
    if buffer:
        yield buffer


_ASSIGN = re.compile(
    r"^(?:override\s+|export\s+)?([A-Za-z_][A-Za-z0-9_.]*)\s*(:=|::=|\?=|\+=|=)(.*)$"
)
_RULE = re.compile(r"^([^\t#=:][^=:]*?)\s*::?(?!=)\s*(.*)$")
_DIRECTIVE = re.compile(r"^(ifeq|ifneq|ifdef|ifndef|else|endif|define|endef|\$\()")


def load_make_graph(makefile: Path) -> MakeGraph:
    """Variables and rules of *makefile* and everything it includes (all branches)."""
    graph = MakeGraph()
    seen: set[Path] = set()

    def parse(path: Path) -> None:
        if path in seen or not path.is_file():
            return
        seen.add(path)
        current: list[str] = []
        for line in _logical_lines(path.read_text(encoding="utf-8")):
            if line.startswith("\t"):
                for target in current:
                    graph.rules.setdefault(target, ([], []))[1].append(line[1:])
                continue
            stripped = line.split("#", 1)[0].strip()
            if not stripped:
                continue
            include = re.match(r"^-?s?include\s+(.+)$", stripped)
            if include:
                current = []
                for name in graph.expand(include.group(1)).split():
                    matches = sorted(makefile.parent.glob(name)) or [makefile.parent / name]
                    for candidate in matches:
                        parse(candidate)
                continue
            if _DIRECTIVE.match(stripped):
                current = []
                continue
            assign = _ASSIGN.match(stripped)
            if assign:
                name, op, value = assign.group(1), assign.group(2), assign.group(3).strip()
                if op == "+=":
                    graph.variables[name] = f"{graph.variables.get(name, '')} {value}".strip()
                elif op == "?=":
                    graph.variables.setdefault(name, value)
                else:
                    graph.variables[name] = value
                current = []
                continue
            rule = _RULE.match(stripped)
            if not rule:
                current = []
                continue
            rest = rule.group(2)
            if _ASSIGN.match(rest.strip()):  # target-specific variable
                current = []
                continue
            prereqs, _, inline = rest.partition(";")
            current = [t for t in graph.expand(rule.group(1)).split() if not t.startswith(".")]
            for target in current:
                entry = graph.rules.setdefault(target, ([], []))
                entry[0].extend(prereqs.split())
                if inline.strip():
                    entry[1].append(inline.strip())

    parse(makefile)
    return graph


# --------------------------------------------------------------------------- shell commands


@dataclass(frozen=True)
class Run:
    """One test-runner invocation: the repo-relative paths it collects from."""

    paths: tuple[str, ...]
    ignores: tuple[str, ...] = ()
    unittest_pattern: str | None = None
    origin: str = ""


def _norm(cwd: str, path: str) -> str:
    parts: list[str] = []
    for part in (PurePosixPath(cwd) / path.split("::", 1)[0]).parts:
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
            continue
        parts.append(part)
    return "/".join(parts) or "."


def _subst(token: str, env: dict[str, str]) -> str | None:
    """*token* with shell variables substituted, or None when one is unknown."""
    unresolved = False

    def repl(match: re.Match[str]) -> str:
        nonlocal unresolved
        name = match.group(1) or match.group(2)
        if name in env:
            return env[name]
        unresolved = True
        return match.group(0)

    value = _SHELL_VAR.sub(repl, token)
    return None if unresolved else value


def _segments(line: str) -> list[str]:
    return [s for s in re.split(r"\s*(?:&&|\|\||;|\|)\s*", line) if s.strip()]


def _pytest_run(tokens: list[str], cwd: str, env: dict[str, str], origin: str) -> Run | None:
    for i, tok in enumerate(tokens):
        as_module = tok == "pytest" and i > 0 and tokens[i - 1] == "-m"
        as_binary = PurePosixPath(tok).name in {"pytest", "py.test"} and not as_module
        if not (as_module or as_binary):
            continue
        paths: list[str] = []
        ignores: list[str] = []
        args = tokens[i + 1 :]
        j = 0
        while j < len(args):
            arg = args[j]
            if arg.startswith("--ignore="):
                ignores.append(arg.split("=", 1)[1])
            elif arg in PYTEST_VALUE_OPTIONS:
                if arg == "--ignore" and j + 1 < len(args):
                    ignores.append(args[j + 1])
                j += 1
            elif not arg.startswith("-"):
                value = _subst(arg, env)
                if value:  # an unresolved variable selects nothing it can prove
                    paths.extend(value.split())
            j += 1
        return Run(
            tuple(_norm(cwd, p) for p in paths or ["."]),
            tuple(_norm(cwd, p) for p in ignores),
            origin=origin,
        )
    return None


def _unittest_run(tokens: list[str], cwd: str, origin: str) -> Run | None:
    if "unittest" not in tokens:
        return None
    index = tokens.index("unittest")
    args = tokens[index + 1 :]
    if index == 0 or tokens[index - 1] != "-m" or "discover" not in args:
        return None
    start, pattern = ".", "test*.py"
    for j, arg in enumerate(args[:-1]):
        if arg in ("-s", "--start-directory"):
            start = args[j + 1]
        if arg in ("-p", "--pattern"):
            pattern = args[j + 1]
    return Run((_norm(cwd, start),), unittest_pattern=pattern, origin=origin)


def _make_call(tokens: list[str]) -> tuple[str, list[str]] | None:
    for i, tok in enumerate(tokens):
        if PurePosixPath(tok).name != "make" and tok not in ("$(MAKE)", "${MAKE}"):
            continue
        directory, targets = ".", []
        args = tokens[i + 1 :]
        j = 0
        while j < len(args):
            arg = args[j]
            if arg in ("-C", "--directory") and j + 1 < len(args):
                directory = args[j + 1]
                j += 1
            elif arg in ("-f", "--file", "--makefile", "-j", "-l") and j + 1 < len(args):
                j += 1
            elif not arg.startswith("-") and "=" not in arg:
                targets.append(arg)
            j += 1
        return directory, targets
    return None


class Deriver:
    """Derives the test runs that shell scripts (and the make targets they call) perform."""

    def __init__(self, root: Path = REPO) -> None:
        self.root = root
        self._graphs: dict[str, MakeGraph | None] = {}

    def graph(self, directory: str) -> MakeGraph | None:
        if directory not in self._graphs:
            makefile = self.root / directory / "Makefile"
            self._graphs[directory] = load_make_graph(makefile) if makefile.is_file() else None
        return self._graphs[directory]

    def make_runs(
        self, directory: str, targets: list[str], origin: str, seen: set[str]
    ) -> list[Run]:
        graph = self.graph(directory)
        if graph is None:
            return []
        runs: list[Run] = []
        for target in targets or list(graph.rules)[:1]:
            key = f"{directory}:{target}"
            if key in seen or target not in graph.rules:
                continue
            seen.add(key)
            prereqs, recipe = graph.rules[target]
            expanded = [p for prereq in prereqs for p in graph.expand(prereq).split()]
            runs += self.make_runs(directory, expanded, origin, seen)
            script = "\n".join(graph.expand(line).lstrip("@-+ ") for line in recipe)
            runs += self.script_runs(script, f"{origin} -> make {target}", directory, seen)
        return runs

    def script_runs(
        self, script: str, origin: str, cwd: str = ".", seen: set[str] | None = None
    ) -> list[Run]:
        seen = set() if seen is None else seen
        env: dict[str, str] = {}
        runs: list[Run] = []
        loops: list[tuple[str, list[str]]] = []
        heredoc: str | None = None
        for line in _logical_lines(script):
            text = line.strip()
            if heredoc is not None:
                if text == heredoc:
                    heredoc = None
                continue
            marker = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", text)
            if marker:
                heredoc = marker.group(1)
            if not text or text.startswith("#"):
                continue
            loop = re.match(r"^for\s+(\w+)\s+in\s+(.*?)\s*;\s*do\b(.*)$", text)
            if loop:
                loops.append((loop.group(1), loop.group(2).split()))
                text = loop.group(3).strip()
            if re.match(r"^done\b", text):
                if loops:
                    loops.pop()
                continue
            for segment in _segments(text):
                try:
                    tokens = shlex.split(segment, comments=True)
                except ValueError:
                    continue
                assign = re.match(r"^(\w+)=(\S*)$", tokens[0]) if tokens else None
                if assign and len(tokens) == 1:
                    value = _subst(assign.group(2), env)
                    if value is not None:
                        env[assign.group(1)] = value
                    continue
                while tokens and re.match(r"^\w+=", tokens[0]):  # VAR=x command
                    tokens = tokens[1:]
                if not tokens:
                    continue
                if tokens[0] == "cd" and len(tokens) > 1:
                    cwd = _norm(cwd, tokens[1])
                    continue
                call = _make_call(tokens)
                if call:
                    runs += self.make_runs(_norm(cwd, call[0]), call[1], origin, seen)
                    continue
                bindings = [{name: v} for name, values in loops[-1:] for v in values] or [{}]
                for binding in bindings:
                    scope = {**env, **binding}
                    found = _pytest_run(tokens, cwd, scope, origin) or _unittest_run(
                        tokens, cwd, origin
                    )
                    if found:
                        runs.append(found)
        return runs


# --------------------------------------------------------------------------- workflows


def triggers_on_pull_request(document: dict[Any, Any]) -> bool:
    on = document.get("on", document.get(True))  # YAML 1.1 reads a bare `on` key as True
    if isinstance(on, str):
        return on in PR_EVENTS
    if isinstance(on, (list, dict)):
        return any(event in PR_EVENTS for event in on)
    return False


_EVENT_CMP = re.compile(r"github\.event_name\s*(==|!=)\s*'([^']*)'")
_BOOL_TOKEN = re.compile(r"\s*(True|False|&&|\|\||!|\(|\))")


def _bool_tokens(text: str) -> list[str] | None:
    """Tokens of a True/False/&&/||/!/() expression, or None when anything else is present."""
    tokens: list[str] = []
    position = 0
    text = text.rstrip()
    while position < len(text):
        match = _BOOL_TOKEN.match(text, position)
        if match is None:
            return None
        tokens.append(match.group(1))
        position = match.end()
    return tokens


def _bool_value(tokens: list[str]) -> bool | None:
    """Evaluate with GitHub precedence (``!`` over ``&&`` over ``||``); None if malformed."""
    position = 0

    def peek() -> str | None:
        return tokens[position] if position < len(tokens) else None

    def take() -> str | None:
        nonlocal position
        token = peek()
        position += 1
        return token

    def disjunction() -> bool | None:
        value = conjunction()
        while value is not None and peek() == "||":
            take()
            right = conjunction()
            value = None if right is None else (value or right)
        return value

    def conjunction() -> bool | None:
        value = negation()
        while value is not None and peek() == "&&":
            take()
            right = negation()
            value = None if right is None else (value and right)
        return value

    def negation() -> bool | None:
        if peek() == "!":
            take()
            value = negation()
            return None if value is None else not value
        return atom()

    def atom() -> bool | None:
        token = take()
        if token in ("True", "False"):
            return token == "True"
        if token == "(":
            value = disjunction()
            return value if take() == ")" else None
        return None

    value = disjunction()
    return value if position == len(tokens) else None


def runs_on_pull_request(condition: Any) -> bool:
    """Evaluate an ``if:`` for a pull_request; a non-event condition counts as running."""
    if condition is None or condition is True:
        return True
    if condition is False:
        return False
    text = re.sub(r"^\$\{\{\s*|\s*\}\}$", "", str(condition).strip())
    if "github.event_name" not in text:
        return True
    text = _EVENT_CMP.sub(
        lambda m: str((m.group(1) == "==") == (m.group(2) == "pull_request")), text
    )
    tokens = _bool_tokens(text)
    value = None if tokens is None else _bool_value(tokens)
    return True if value is None else value


def _workflow_runs(root: Path, path: Path, document: dict[Any, Any], deriver: Deriver) -> list[Run]:
    runs: list[Run] = []
    for job_id, job in (document.get("jobs") or {}).items():
        if not isinstance(job, dict) or not runs_on_pull_request(job.get("if")):
            continue
        uses = job.get("uses")
        if isinstance(uses, str):
            called = root / uses.split("@", 1)[0]
            if uses.startswith("./") and called.is_file():
                inner = yaml.safe_load(called.read_text(encoding="utf-8"))
                runs += _workflow_runs(root, called, inner, deriver)
            continue
        default_cwd = ((job.get("defaults") or {}).get("run") or {}).get("working-directory", ".")
        for step in job.get("steps") or []:
            if not isinstance(step, dict) or "run" not in step:
                continue
            if not runs_on_pull_request(step.get("if")):
                continue
            cwd = _norm(".", str(step.get("working-directory", default_cwd)))
            origin = f"{path.relative_to(root)}:{job_id}:{step.get('name', '')}"
            runs += deriver.script_runs(str(step["run"]), origin, cwd)
    return runs


def pull_request_runs(root: Path = REPO) -> list[Run]:
    deriver = Deriver(root)
    runs: list[Run] = []
    for path in sorted((root / ".github" / "workflows").glob("*.y*ml")):
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(document, dict) and triggers_on_pull_request(document):
            runs += _workflow_runs(root, path, document, deriver)
    return runs


def covered_by(runs: Iterable[Run], universe: set[str]) -> dict[str, list[str]]:
    covered: dict[str, list[str]] = {}
    for run in runs:
        for path in universe:
            if not any(_under(path, target) for target in run.paths):
                continue
            if any(_under(path, ignore) for ignore in run.ignores):
                continue
            name = PurePosixPath(path).name
            if run.unittest_pattern and not fnmatch.fnmatch(name, run.unittest_pattern):
                continue
            covered.setdefault(path, []).append(run.origin)
    return covered


# --------------------------------------------------------------------------- the baseline

BASELINE = REPO / "ops" / "config" / "pr-test-coverage-baseline.json"
BASELINE_SCHEMA = "l9.pr-test-coverage-baseline/v1"
FROZEN_TAKEN_AT = "2026-12-01"
FROZEN_MAIN_SHA = "68dea6eca798f541462359466a94027ae995bc9f"
#: The root projection tests the baseline must never pin (master condition 6).
NEVER_PINNED = frozenset(
    {
        "tests/test_canonical_identity_projection.py",
        "tests/test_coding_projection.py",
        "tests/test_extract_bundle_data.py",
        "tests/test_operating_plane_v2_projection.py",
    }
)
#: The pinned files as taken at FROZEN_MAIN_SHA. Shrink-only: the live baseline is a subset.
FROZEN_BASELINE = frozenset(
    {
        "autonomy/tests/chaos/test_lease_identity.py",
        "autonomy/tests/negative/test_adapter_bypass.py",
        "autonomy/tests/test_claim_overlap.py",
        "autonomy/tests/test_cursor_admission_binding.py",
        "autonomy/tests/test_cursor_host_bridge.py",
        "autonomy/tests/test_cursor_result_contract.py",
        "autonomy/tests/test_cursor_role_conformance.py",
        "autonomy/tests/test_peer_neutral_autonomy.py",
        "autonomy/tests/test_policy_embedding.py",
        "autonomy/tests/test_swarm_contracts.py",
        "autonomy/tests/test_swarm_scheduling.py",
        "autonomy/tests/test_wave1.py",
        "autonomy/tests/test_wave2.py",
        "autonomy/tests/test_wave3.py",
        "environment/agents/adapters/claude-agent-sdk/tests/test_l9_agent.py",
        "environment/agents/adapters/manus/tests/test_capability_derivation.py",
        "environment/agents/adapters/manus/tests/test_infisical_mcp_server.py",
        "environment/agents/adapters/manus/tests/test_manus_adapter.py",
        "environment/agents/adapters/manus/tests/test_mcp_server.py",
        "environment/agents/adapters/manus/tests/test_memory_authority.py",
        "environment/agents/adapters/manus/tests/test_memory_lifecycle.py",
        "environment/agents/adapters/manus/tests/test_native_memory_boundary.py",
        "environment/agents/adapters/manus/tests/test_render_infisical_mcp_connector.py",
        "environment/agents/adapters/manus/tests/test_session_env.py",
        "environment/agents/adapters/manus/tests/test_session_start.py",
        "environment/agents/adapters/manus/tests/test_tools_binding.py",
        "environment/agents/adapters/manus/tests/test_tools_capabilities.py",
        "environment/agents/adapters/manus/tests/test_tools_commands.py",
        "environment/agents/adapters/manus/tests/test_tools_contracts.py",
        "environment/agents/adapters/manus/tests/test_tools_diff.py",
        "environment/agents/adapters/manus/tests/test_tools_resolve.py",
        "environment/agents/adapters/manus/tests/test_tools_validate_artifact.py",
        "environment/agents/cursor-subagents/tests/test_result_bridge.py",
        "environment/agents/cursor-subagents/tests/test_result_correlation.py",
        "environment/agents/deployment/tests/test_deployment.py",
        "environment/agents/generated-data/ingress/tests/test_ingress.py",
        "environment/agents/generated-data/ingress/tests/test_ingress_receipt_contract.py",
        "environment/agents/generated-data/ingress/tests/test_pipeline_import_order.py",
        "environment/agents/generated-data/ingress/tests/test_receipt_paths.py",
        "environment/agents/generated-data/tests/conformance/test_wave3_conformance.py",
        "environment/agents/generated-data/tests/golden/test_golden_pipeline.py",
        "environment/agents/generated-data/tests/instantiation/test_final_instantiation.py",
        "environment/agents/generated-data/tests/integration/test_memory_delivery_protocol.py",
        "environment/agents/generated-data/tests/integration/test_memory_outbox_drain.py",
        "environment/agents/generated-data/tests/negative/test_fail_closed.py",
        "environment/agents/generated-data/tests/routing/test_end_to_end_routing.py",
        "environment/agents/generated-data/tests/test_ingest_memory_candidate.py",
        "environment/agents/integration/test_agent_closed_loop.py",
        "environment/agents/integration/test_generated_data_execution.py",
        "environment/agents/lifecycle/tests/test_host_lifecycle.py",
        "environment/agents/lifecycle/tests/test_host_native_lifecycle.py",
        "environment/agents/lifecycle/tests/test_host_role_flows.py",
        "environment/agents/lifecycle/tests/test_lifecycle.py",
        "environment/agents/lifecycle/tests/test_receipt_ids.py",
        "environment/agents/readiness/tests/test_readiness.py",
        "environment/agents/results/tests/test_cursor_subagent_adapter.py",
        "environment/agents/results/tests/test_gateway.py",
        "environment/agents/runtime_paths_test.py",
        "environment/agents/tools/test_executable_peers.py",
        "environment/agents/tools/test_peer_neutral_autonomy_binding.py",
        "environment/agents/tools/test_validators.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_authority_semantics.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_bootstrap.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_claim_lease.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_cli.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_join_merge.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_scheduler.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_state_dir.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_state_store.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_worker_lane.py",
        "ops/graphiti/hydration/test_archive_transcript.py",
        "ops/graphiti/hydration/test_hydration.py",
        "ops/graphiti/hydration/test_pickup_restatement.py",
        "ops/scripts/test_pr_gate_attribution.py",
        "ops/scripts/test_python_contract.py",
        "ops/scripts/test_required_contexts_report.py",
        "ops/scripts/test_root_file_protection.py",
        "ops/scripts/test_workspace_clean.py",
        "ops/scripts/tests/test_bootstrap_diagnostic_contract.py",
        "ops/scripts/tests/test_bootstrap_invariants.py",
        "ops/scripts/tests/test_capability_plane_counts_degraded.py",
        "ops/scripts/tests/test_check_rules_standard.py",
        "ops/scripts/tests/test_classify_hydrate_state.py",
        "ops/scripts/tests/test_claude_projection.py",
        "ops/scripts/tests/test_compose_issue_body.py",
        "ops/scripts/tests/test_compose_pr_body.py",
        "ops/scripts/tests/test_compose_pr_intent_drift.py",
        "ops/scripts/tests/test_compose_pr_reviewer_intent.py",
        "ops/scripts/tests/test_cursor_shared_bootstrap_edge.py",
        "ops/scripts/tests/test_fixture_wrapper_reentry_guard.py",
        "ops/scripts/tests/test_governance_refresh_receipt.py",
        "ops/scripts/tests/test_governance_self_check_adr_gate.py",
        "ops/scripts/tests/test_l9_analysis_governance.py",
        "ops/scripts/tests/test_merge_driver_generated.py",
        "ops/scripts/tests/test_org_dotgithub.py",
        "ops/scripts/tests/test_pr_overlap_check.py",
        "ops/scripts/tests/test_pr_threads.py",
        "ops/scripts/tests/test_probe_network_posture.py",
        "ops/scripts/tests/test_project_llm_rules.py",
        "ops/scripts/tests/test_reconcile_claude_commands.py",
        "ops/scripts/tests/test_reconcile_rule_adapters_ownership.py",
        "ops/scripts/tests/test_reconcile_skills_ownership.py",
        "ops/scripts/tests/test_resolve_stack_tip.py",
        "ops/scripts/tests/test_rule_frontmatter.py",
        "ops/scripts/tests/test_run_skill_self_tests.py",
        "ops/scripts/tests/test_runtime_readiness_receipt.py",
        "ops/scripts/tests/test_select_pr_pytest_paths.py",
        "ops/scripts/tests/test_session_git_excludes.py",
        "ops/scripts/tests/test_session_start_runtime_report.py",
        "ops/scripts/tests/test_sonarcloud_workflow.py",
        "ops/scripts/tests/test_stack_pr.py",
        "ops/scripts/tests/test_sync_org_pr_template.py",
        "ops/scripts/tests/test_user_scope_settings.py",
        "ops/scripts/tests/test_validate_gh_package_deps.py",
        "ops/scripts/tests/test_validate_governance_contract_surface.py",
        "ops/scripts/tests/test_validate_legacy_doctrine_residue.py",
        "ops/scripts/tests/test_validate_workflow_action_pins.py",
        "ops/secrets/test_aws_cli_preflight.py",
        "ops/secrets/test_aws_secrets.py",
        "ops/secrets/test_capability_exit_codes.py",
        "ops/secrets/test_capability_hosts.py",
        "ops/secrets/test_session_start_secrets.py",
        "ops/ui-operator/test_ui_operator.py",
        "skills/l9-claude-coding-contract-compiler/scripts/test_target_validation.py",
        "skills/l9-coding-agent/tests/test_coding_agent_canonical_binding.py",
        "skills/l9-dag-authoring/tests/test_skill.py",
        "skills/l9-git-work-preserve/scripts/pack_self_test.py",
        "skills/l9-intelligence-harvest/tests/test_acceptance_boundaries.py",
        "skills/l9-intelligence-harvest/tests/test_evidence_closure.py",
        "skills/l9-intelligence-harvest/tests/test_harvested_invariants.py",
        "skills/l9-intelligence-harvest/tests/test_portability_authority.py",
        "skills/l9-intelligence-harvest/tests/test_qualification.py",
        "skills/l9-intelligence-harvest/tests/test_ranking.py",
        "skills/l9-intelligence-harvest/tests/test_security_and_activation.py",
        "skills/l9-intelligence-harvest/tests/test_source_acquisition.py",
        "skills/l9-pipeline-audit/scripts/shelf_plans_self_test.py",
        "skills/l9-skill-compiler/tests/test_topology_cli.py",
        "skills/l9-skill-compiler/tests/test_topology_decision.py",
        "skills/l9-strategic-plan/scripts/test_evaluate_behavior.py",
        "skills/l9-strategic-plan/scripts/test_policy.py",
        "skills/l9-strategic-plan/scripts/test_sv_assessment.py",
        "skills/l9-strategic-plan/scripts/test_sv_binding.py",
        "skills/l9-strategic-plan/scripts/test_sv_compare.py",
        "skills/l9-strategic-plan/scripts/test_validate_working_plan.py",
        "skills/l9-update-agent-docs/tests/test_adr_compile.py",
        "skills/l9-update-agent-docs/tests/test_consumer_contracts.py",
        "skills/l9-update-agent-docs/tests/test_filetree.py",
        "skills/l9-update-agent-docs/tests/test_module_readmes.py",
        "skills/l9-update-agent-docs/tests/test_operational_surfaces.py",
        "skills/l9-update-agent-docs/tests/test_pyproject_analyzer.py",
        "skills/l9-update-agent-docs/tests/test_readme_evidence.py",
        "skills/l9-update-agent-docs/tests/test_readme_plan.py",
        "skills/l9-update-agent-docs/tests/test_readme_renderers.py",
        "skills/l9-update-agent-docs/tests/test_readme_targets.py",
        "skills/l9-update-agent-docs/tests/test_repo_docs.py",
        "skills/l9-update-agent-docs/tests/test_signal_ledger.py",
        "skills/l9-update-agent-docs/tests/test_source_evidence_quality.py",
        "skills/l9-update-agent-docs/tests/test_surface_contract_analyzers.py",
        "skills/l9-violations/tests/test_check_register.py",
        "tests/adapters/claude_code/test_capability_friction_contract.py",
        "tests/adapters/claude_code/test_l9_hook_exec_guard.py",
        "tests/adapters/claude_code/test_single_owner_capability_planes.py",
        "tests/commands/test_gmp_slash_contract.py",
        "tests/contracts/test_rules_contract_compiler.py",
        "tests/environment/adapters/test_l9_hook_exec_refresh.py",
        "tests/environment/adapters/test_session_deps_cloud.py",
        "tests/environment/adapters/test_session_start_context7_cause.py",
        "tests/environment/adapters/test_session_start_refresh_guard.py",
        "tests/github_workflows/test_branch_hygiene_squash_merged.py",
        "tests/github_workflows/test_codeql_reusable_detect.py",
        "tests/governance/policy/test_compile_governance_policy.py",
        "tests/governance/policy/test_resolve_governance_model.py",
        "tests/ops/ci_parity/test_baseline.py",
        "tests/ops/ci_parity/test_core_gate.py",
        "tests/ops/ci_parity/test_core_scope.py",
        "tests/ops/ci_parity/test_findings.py",
        "tests/ops/ci_parity/test_fixtures.py",
        "tests/ops/ci_parity/test_manifest_install.py",
        "tests/ops/ci_parity/test_run.py",
        "tests/ops/ci_parity/test_summarize_full_block_list.py",
        "tests/ops/hooks/test_before_shell_execution_gate.py",
        "tests/ops/hooks/test_plan_memory_prefetch.py",
        "tests/ops/hooks/test_pr_publish_memory_write.py",
        "tests/ops/hooks/test_session_start_close_gap.py",
        "tests/ops/hooks/test_session_start_memory_binding.py",
        "tests/ops/hooks/test_subagent_prefetch_close.py",
        "tests/ops/lib/test_safe_https.py",
        "tests/ops/memory/test_agent_assertion.py",
        "tests/ops/memory/test_agent_identity.py",
        "tests/ops/memory/test_agent_lane.py",
        "tests/ops/memory/test_agent_memory_identity.py",
        "tests/ops/memory/test_agent_write.py",
        "tests/ops/memory/test_agent_write_schema.py",
        "tests/ops/memory/test_agent_write_semantics.py",
        "tests/ops/memory/test_assertion_export_fail_closed.py",
        "tests/ops/memory/test_assigned_groups_lockstep.py",
        "tests/ops/memory/test_auth0_native_oauth.py",
        "tests/ops/memory/test_canonical_epoch.py",
        "tests/ops/memory/test_canonical_validation.py",
        "tests/ops/memory/test_cli.py",
        "tests/ops/memory/test_close.py",
        "tests/ops/memory/test_control_plane_client.py",
        "tests/ops/memory/test_diagnostics.py",
        "tests/ops/memory/test_egress_boundary.py",
        "tests/ops/memory/test_environment_heal.py",
        "tests/ops/memory/test_governance_handoff.py",
        "tests/ops/memory/test_handoff_schemas.py",
        "tests/ops/memory/test_hook_envelope.py",
        "tests/ops/memory/test_hook_relay.py",
        "tests/ops/memory/test_hosted_hook_carrier.py",
        "tests/ops/memory/test_hydration.py",
        "tests/ops/memory/test_legacy_reconciliation.py",
        "tests/ops/memory/test_mcp_instantiation.py",
        "tests/ops/memory/test_mcp_surfaces.py",
        "tests/ops/memory/test_namespace_context.py",
        "tests/ops/memory/test_no_agent_lane_interposition.py",
        "tests/ops/memory/test_no_local_memory_cognition.py",
        "tests/ops/memory/test_receipt_contract.py",
        "tests/ops/memory/test_receipts.py",
        "tests/ops/memory/test_relay_continuation_supersession.py",
        "tests/ops/memory/test_run_memory_mcp.py",
        "tests/ops/memory/test_runtime_binding.py",
        "tests/ops/memory/test_seal_artifact_provenance.py",
        "tests/ops/memory/test_search_identity.py",
        "tests/ops/memory/test_secret_isolation.py",
        "tests/ops/memory/test_session_contracts.py",
        "tests/ops/memory/test_session_handoff.py",
        "tests/ops/memory/test_session_state.py",
        "tests/ops/memory/test_store_compat.py",
        "tests/ops/memory/test_surface_identity_bootstrap.py",
        "tests/ops/memory/test_transport_boundary.py",
        "tests/ops/memory/test_venv_ready.py",
        "tests/ops/reports/test_handoff_delivery.py",
        "tests/ops/reports/test_no_live_delivery_guard.py",
        "tests/ops/reports/test_publish.py",
        "tests/ops/secrets/test_capability_bind.py",
        "tests/ops/secrets/test_capability_contract_inventory.py",
        "tests/ops/secrets/test_capability_exec.py",
        "tests/ops/secrets/test_capability_plane.py",
        "tests/ops/secrets/test_gh_npm.py",
        "tests/ops/secrets/test_gitguardian_single_name.py",
        "tests/ops/secrets/test_hydrate_infisical.py",
        "tests/ops/secrets/test_intelligence_corpus_infisical.py",
        "tests/ops/secrets/test_manus_identity_plane.py",
        "tests/ops/secrets/test_memory_prod_secret_refs.py",
        "tests/ops/secrets/test_memory_secret_registration.py",
        "tests/ops/secrets/test_operator_only_iam.py",
        "tests/ops/secrets/test_provision_memory_hook_principal.py",
        "tests/ops/secrets/test_provision_memory_operator_grants.py",
        "tests/ops/secrets/test_sync_actions_secrets.py",
        "tests/ops/secrets/test_sync_org_secrets.py",
        "tests/ops/secrets/test_vault_mcp_bridge.py",
        "tests/ops/test_authority_drift_detection.py",
        "tests/ops/test_precommit_hash_pack_exclude.py",
        "tests/ops/test_precommit_helm_yaml_exclude.py",
        "tests/ops/test_precommit_markdown_hardbreak.py",
        "tests/scripts/test_generate_subsystem_readmes.py",
        "tests/skills/l9_global_architect/test_architecture_intelligence_binding.py",
        "tests/skills/l9_global_architect/test_validate_product_architecture_decision.py",
        "tests/skills/l9_global_architect/test_validate_runtime_alignment.py",
        "tests/skills/l9_issue_remediation/test_post_issue_comment.py",
        "tests/skills/l9_plan/test_plan_kernel_either_or.py",
        "tests/skills/l9_plan_simple/test_plan_pipeline.py",
        "tests/skills/l9_plan_simple/test_receipt_outside_governance.py",
        "tests/skills/l9_plan_simple/test_renderer_fill.py",
        "tests/skills/l9_plan_simple/test_section_receipt.py",
        "tests/skills/l9_pr_audit/test_audit_pipeline.py",
        "tests/skills/l9_pr_audit/test_canonical_authority_binding.py",
        "tests/skills/l9_pr_integration_testing/test_runner_contract.py",
        "tests/skills/l9_pr_integration_testing/test_scratch_git_isolation.py",
        "tests/skills/l9_pr_remediation/test_ingest_signals_rest.py",
        "tests/skills/l9_pr_remediation/test_protocol.py",
        "tests/skills/l9_pr_remediation/test_reply_threads_transport.py",
        "tests/skills/l9_release_publication/test_release_publication.py",
        "tests/skills/test_l9_plan_campaign_source.py",
        "tests/skills/test_l9_plan_simple_embedded.py",
        "tests/skills/test_l9_repo_sync.py",
        "tests/tools/authority/test_produce_binding_bundle.py",
        "tests/workflows/test_dag_authoring_alignment.py",
        "tests/workflows/test_dags_discovery_boundary.py",
        "tests/workflows/test_gmp_executor_authorized.py",
        "tests/workflows/test_gmp_executor_todos.py",
        "tests/workflows/test_intelligence_harvest_dag.py",
        "tests/workflows/test_intelligence_harvest_langgraph.py",
        "tests/workflows/test_langgraph_durable_resume.py",
        "tests/workflows/test_migrate_executor_safety.py",
        "tests/workflows/test_plan_simple_build_dag.py",
        "tests/workflows/test_pr_train_dag.py",
        "tests/workflows/test_runner_no_shell.py",
        "tests/workflows/test_runner_validation.py",
    }
)


def _baseline() -> dict[str, Any]:
    document = json.loads(BASELINE.read_text(encoding="utf-8"))
    assert isinstance(document, dict) and document.get("schema") == BASELINE_SCHEMA, BASELINE
    assert isinstance(document.get("files"), list), "baseline files must be a list"
    return document


def _pinned() -> list[str]:
    return list(_baseline()["files"])


# --------------------------------------------------------------------------- the guard


def test_every_collected_test_file_runs_on_pull_requests_or_is_pinned() -> None:
    universe = collected_test_files()
    uncovered = universe - set(covered_by(pull_request_runs(), universe))
    unpinned = sorted(uncovered - set(_pinned()))
    assert not unpinned, (
        f"{len(unpinned)} collected test files run in no CI job that triggers on "
        "pull_request and are not on the pinned baseline; add them to a pull-request job "
        "(for example Repo.mk REPO_TEST_FAST_PATHS), never to the baseline:\n" + "\n".join(unpinned)
    )


def test_baseline_records_when_and_where_it_was_taken() -> None:
    document = _baseline()
    assert (document.get("taken_at"), document.get("main_sha")) == (
        FROZEN_TAKEN_AT,
        FROZEN_MAIN_SHA,
    )


def test_baseline_only_shrinks() -> None:
    pinned = _pinned()
    assert len(pinned) == len(set(pinned)), "duplicate baseline entry"
    added = sorted(set(pinned) - FROZEN_BASELINE)
    assert not added, f"the pinned baseline may only shrink; added: {added}"
    assert not set(pinned) & NEVER_PINNED, "a root projection test may never be pinned"


def test_baseline_names_every_file_explicitly() -> None:
    for entry in _pinned():
        assert isinstance(entry, str) and entry == entry.strip(), repr(entry)
        assert not any(ch in entry for ch in "*?[]{}"), f"glob in baseline entry: {entry}"
        assert entry.endswith(".py") and not entry.endswith("/"), f"not a file: {entry}"
        assert entry == _norm(".", entry), f"not a normalised repository path: {entry}"


def test_baseline_has_no_stale_entry() -> None:
    universe = collected_test_files()
    covered = set(covered_by(pull_request_runs(), universe))
    gone = sorted(p for p in _pinned() if p not in universe)
    now_run = sorted(p for p in _pinned() if p in covered)
    assert not gone, f"pinned files no longer collected (remove them): {gone}"
    assert not now_run, f"pinned files now run on pull requests (remove them): {now_run}"


# --------------------------------------------------------------------------- the deriver itself


def test_universe_honours_the_pytest_configuration() -> None:
    universe = collected_test_files()
    assert "tests/test_coding_projection.py" in universe
    assert "workflows/dags/test_pipeline_dag.py" not in universe  # addopts --ignore
    assert not any(p.startswith("tests/environment/program_execution/") for p in universe)
    assert not any("_archived" in PurePosixPath(p).parts for p in universe)  # norecursedirs


def test_make_test_fast_is_followed_to_its_literal_paths() -> None:
    runs = [r for r in pull_request_runs() if "-> make repo-test-fast" in r.origin]
    assert runs, "the pull_request job's `make test-fast` was not followed to repo-test-fast"
    expected = set(load_make_graph(REPO / "Makefile").expand("$(REPO_TEST_FAST_PATHS)").split())
    assert expected and expected <= {p for r in runs for p in r.paths}


def test_schedule_only_steps_and_workflows_do_not_count() -> None:
    origins = [r.origin for r in pull_request_runs()]
    assert not any("pytest full suite" in o for o in origins)  # schedule/dispatch step
    assert not any(o.startswith(".github/workflows/sonarcloud.yml") for o in origins)


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        (None, True),
        ("github.event_name != 'schedule' && github.event_name != 'workflow_dispatch'", True),
        ("github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'", False),
        ("${{ github.event_name == 'pull_request' }}", True),
        ("steps.changes.outputs.any == 'true'", True),
        ("github.event_name == 'push' && steps.x.outputs.y == 'true'", True),
        ("!(github.event_name == 'schedule')", True),
        ("!(github.event_name == 'pull_request')", False),
        ("github.event_name == 'push' || github.event_name == 'pull_request'", True),
        ("github.event_name != 'pull_request' || github.event_name == 'push'", False),
        ("(github.event_name == 'schedule'", True),
    ],
)
def test_event_conditions(condition: object, expected: bool) -> None:
    assert runs_on_pull_request(condition) is expected


def test_deriver_reads_loops_cd_make_and_unittest(tmp_path: Path) -> None:
    (tmp_path / "Makefile").write_text(
        "PATHS := \\\n\ta/tests \\\n\tb/test_b.py\n"
        "fast: inner\n\t$(PYTHON) -m pytest $(PATHS) --ignore=a/tests/skip -q\n"
        "inner:\n\t@$(MAKE) --no-print-directory deep\n"
        "deep:\n\tpytest c\n"
    )
    script = (
        "set -e\n"
        "for t in d/test_one.py d/test_two.py; do\n"
        '  python3 -m pytest -q "$t"\n'
        "done\n"
        "make --no-print-directory fast\n"
        "python3 - <<'PY'\nimport pytest\npytest.main(['ignored'])\nPY\n"
        "cd e && python -m unittest discover -s tests -p 'test_*.py'\n"
    )
    runs = Deriver(tmp_path).script_runs(script, "wf")
    paths = {p for r in runs for p in r.paths}
    assert paths == {"d/test_one.py", "d/test_two.py", "e/tests", "a/tests", "b/test_b.py", "c"}
    universe = {
        "a/tests/test_a.py",
        "a/tests/skip/test_s.py",
        "e/tests/test_e.py",
        "e/tests/helper_test.py",
        "f/test_f.py",
    }
    assert set(covered_by(runs, universe)) == {"a/tests/test_a.py", "e/tests/test_e.py"}


def test_pull_request_trigger_shapes() -> None:
    assert triggers_on_pull_request({True: {"pull_request": None}})
    assert triggers_on_pull_request({"on": ["push", "pull_request"]})
    assert triggers_on_pull_request({"on": "pull_request"})
    assert not triggers_on_pull_request({True: {"schedule": [], "workflow_dispatch": None}})
```

### RED OUTPUT on `main` @ `78af226ffe492b14354934405a1b44a16f52a4a5` with the two files added and nothing else changed

Command: `.venv/bin/python -m pytest tests/ops/scripts/test_pr_ci_test_coverage.py -q -p no:cacheprovider --tb=short`

```text
F....................                                                    [100%]
=================================== FAILURES ===================================
______ test_every_collected_test_file_runs_on_pull_requests_or_is_pinned _______
tests/ops/scripts/test_pr_ci_test_coverage.py:970: in test_every_collected_test_file_runs_on_pull_requests_or_is_pinned
    assert not unpinned, (
E   AssertionError: 4 collected test files run in no CI job that triggers on pull_request and are not on the pinned baseline; add them to a pull-request job (for example Repo.mk REPO_TEST_FAST_PATHS), never to the baseline:
E     tests/test_canonical_identity_projection.py
E     tests/test_coding_projection.py
E     tests/test_extract_bundle_data.py
E     tests/test_operating_plane_v2_projection.py
E   assert not ['tests/test_canonical_identity_projection.py', 'tests/test_coding_projection.py', 'tests/test_extract_bundle_data.py', 'tests/test_operating_plane_v2_projection.py']
=========================== short test summary info ============================
FAILED tests/ops/scripts/test_pr_ci_test_coverage.py::test_every_collected_test_file_runs_on_pull_requests_or_is_pinned
1 failed, 20 passed in 0.90s
```

### Proof of the conditions, repeated on `78af226f` (each a temporary edit, then restored)

| edit | result |
|---|---|
| none (as above) | 1 failed (the guard, naming exactly the four root files), 20 passed |
| the four added to `REPO_TEST_FAST_PATHS` | 21 passed |
| also `tests/workflows` added, baseline not shrunk | `test_baseline_has_no_stale_entry` fails |
| `tests/test_coding_projection.py` appended to the baseline | `test_baseline_only_shrinks` fails |
| a glob entry `autonomy/tests/*.py` | `test_baseline_names_every_file_explicitly` fails (and shrink, stale) |
| an entry for a file that does not exist | `test_baseline_only_shrinks` and `test_baseline_has_no_stale_entry` fail |
| `main_sha` changed | `test_baseline_records_when_and_where_it_was_taken` fails |
| Core Semgrep python rules on the module | 0 results (AMENDMENT 1's module: 1, `exec-eval-use` at line 525) |

The G31 test (`lanes/G31_TOOLS_PACKAGE_SHADOW.md`) also gives 0 results under the same rules.


## AMENDMENT 3 (2026-12-01): wire `tests/ops/memory` and the Manus adapter tests; re-take the baseline on `92d7ed71`

Supersedes AMENDMENT 2's TEST section, and AMENDMENT 1's BASELINE, BUILDER WRITE PATHS and DONE. The
conditions of AMENDMENT 1 stand, and AMENDMENT 2's evaluator is unchanged. The earlier text stays as
written.

**Decision (master ruling 2026-12-01T17:58Z, CTO ASSIGN G30-AMEND3).** G30's builder also adds
`tests/ops/memory` and `environment/agents/adapters/manus/tests` to `Repo.mk` `REPO_TEST_FAST_PATHS`
(literal, Core's expense judge). The pinned list shrinks by every file those two paths now cover
(shrink-only); nothing is added.

**Re-measured on `main` @ `92d7ed71a8a77ea16eff7689b0aace32c00d3631` (2026-12-01)** with AMENDMENT 2's deriver: universe 471,
covered 176, uncovered 295. AMENDMENT 1's 290 pinned files are all still uncovered (none stale before
wiring). Uncovered and not pinned: the four root files and one new file,
`tests/ops/memory/test_claude_account_connector_descriptor.py`. The two directories hold 64 collected
test files, 63 uncovered (`tests/ops/memory/test_cross_repo_lifecycle.py` already runs in
`memory-cross-repo.yml`). With the six paths wired, 62 of the 290 pinned files become covered (all under
the two directories; lane-a's "62 stale baseline entries" reproduces), leaving **228** pinned files.

**Changes to the guard module** (otherwise identical to AMENDMENT 2):

- `FROZEN_MAIN_SHA = "92d7ed71a8a77ea16eff7689b0aace32c00d3631"` (`FROZEN_TAKEN_AT` stays `2026-12-01`); the docstring names the new sha.
- `FROZEN_BASELINE` is the 228 files below.
- New `NEVER_PINNED_DIRS = ("tests/ops/memory", "environment/agents/adapters/manus/tests")`:
  `test_baseline_only_shrinks` also fails on any pinned file under them, so neither directory can be
  pinned back in place of wiring it.

### BUILDER WRITE PATHS (amended again)

- `tests/ops/scripts/test_pr_ci_test_coverage.py`: the module below, verbatim (the auditor owns it).
- `ops/config/pr-test-coverage-baseline.json`: the file below, verbatim. Afterwards only entry removals.
- `Repo.mk` `REPO_TEST_FAST_PATHS` (literal): add the four root files and the two directories.

Adding a baseline entry, editing `FROZEN_*`, `NEVER_PINNED` or `NEVER_PINNED_DIRS`, or changing the
universe is a CTO-QUESTION, never a fix.

### TEST (verbatim: `tests/ops/scripts/test_pr_ci_test_coverage.py`)

```python
"""Every collected test file runs in at least one CI job on pull requests (G30, amended twice).

Finding (campaign CG-GOV-FRICTION-2026-12-01-v1, lane G30): no job that runs on
pull_request collected tests/test_coding_projection.py, so four regressions on
PR #1260 went green in CI and were caught only by the independent audit.

The job -> path map is derived, never hand-listed:

* the universe is what this repository's pytest configuration collects from the
  root (pyproject ``[tool.pytest.ini_options]``: testpaths, norecursedirs,
  python_files and the ``--ignore`` options in addopts; plus the root conftest's
  ``collect_ignore``), together with the files under ``owned_paths`` of every
  other ``pytest`` suite in ``ops/config/python-contract.json``;
* the covered set is what the steps of every job in ``.github/workflows`` that
  triggers on ``pull_request`` run: ``pytest`` and ``python -m unittest discover``
  invocations in ``run:`` scripts, and the same invocations in the recipes of
  every ``make`` target those scripts call (prerequisites and nested ``$(MAKE)``
  calls included), with Make variables expanded from the repository's Makefiles.

A step or job ``if:`` that only compares ``github.event_name`` is evaluated for
``pull_request``; any other condition (changed-files outputs and the like) is
counted as running, because such a job does run on the pull requests it is for.
A job a ``workflow_dispatch``/``schedule``-only workflow owns never counts.

Baseline (G30 amendment, master decision (a)): the files that ran in no pull-request job when
the baseline was taken (main @ 92d7ed71, 2026-12-01; re-taken by AMENDMENT 3) are pinned by
explicit path in ``ops/config/pr-test-coverage-baseline.json``. The pinned list only shrinks:
it may not grow beyond the frozen copy below, and an entry that now runs on pull requests or is
no longer collected is stale and fails until it is removed.

This module runs no test suite and imports no test module; it reads files.
"""

from __future__ import annotations

import ast
import fnmatch
import json
import re
import shlex
import subprocess
import tomllib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
PR_EVENTS = frozenset({"pull_request", "pull_request_target"})
DEFAULT_PYTHON_FILES = ("test_*.py", "*_test.py")
# pytest options that consume the following argument (so it is not a path).
PYTEST_VALUE_OPTIONS = frozenset(
    {
        "-p",
        "-k",
        "-m",
        "-c",
        "-o",
        "-n",
        "-W",
        "--junitxml",
        "--junit-xml",
        "--dist",
        "--timeout",
        "--tb",
        "--cov",
        "--cov-report",
        "--cov-fail-under",
        "--ignore",
        "--ignore-glob",
        "--deselect",
        "--rootdir",
        "--basetemp",
        "--maxfail",
        "--durations",
        "--import-mode",
        "--confcutdir",
        "--log-level",
        "--color",
        "--capture",
        "--override-ini",
        "--maxprocesses",
        "--numprocesses",
    }
)
_SHELL_VAR = re.compile(r"\$\{(\w+)\}|\$(\w+)")
_MAKE_VAR = re.compile(r"\$\(([A-Za-z_][A-Za-z0-9_]*)\)|\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


# --------------------------------------------------------------------------- universe


def _tracked(root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", "*.py"],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p]


def _pytest_ini(root: Path) -> dict[str, Any]:
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    ini = data.get("tool", {}).get("pytest", {}).get("ini_options", {})
    return ini if isinstance(ini, dict) else {}


def _addopts_ignores(addopts: str) -> list[str]:
    tokens = shlex.split(addopts)
    found: list[str] = []
    for i, tok in enumerate(tokens):
        if tok.startswith("--ignore="):
            found.append(tok.split("=", 1)[1])
        elif tok == "--ignore" and i + 1 < len(tokens):
            found.append(tokens[i + 1])
    return found


def _conftest_collect_ignore(root: Path) -> list[str]:
    """String entries of the root conftest's ``collect_ignore`` (=, +=, append, extend)."""
    path = root / "conftest.py"
    if not path.exists():
        return []
    found: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        value: ast.expr | None = None
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == "collect_ignore" for t in targets):
                value = node.value
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "collect_ignore"
            and node.func.attr in {"append", "extend"}
            and node.args
        ):
            value = node.args[0]
        if value is None:
            continue
        for const in ast.walk(value):
            if isinstance(const, ast.Constant) and isinstance(const.value, str):
                found.append(const.value)
    return found


def _under(path: str, prefix: str) -> bool:
    prefix = prefix.strip("/").removeprefix("./")
    return prefix in ("", ".") or path == prefix or path.startswith(prefix + "/")


def collected_test_files(root: Path = REPO) -> set[str]:
    """What the repository's pytest configuration and suite registry collect."""
    ini = _pytest_ini(root)
    testpaths = [str(p) for p in ini.get("testpaths", ["."])]
    norecurse = [str(p) for p in ini.get("norecursedirs", [])]
    patterns = ini.get("python_files", list(DEFAULT_PYTHON_FILES))
    if isinstance(patterns, str):
        patterns = patterns.split()
    ignored = _addopts_ignores(str(ini.get("addopts", ""))) + _conftest_collect_ignore(root)

    def is_test_file(path: str) -> bool:
        return any(fnmatch.fnmatch(PurePosixPath(path).name, p) for p in patterns)

    def collectable(path: str) -> bool:
        parts = PurePosixPath(path).parts
        if any(fnmatch.fnmatch(d, pat) for d in parts[:-1] for pat in norecurse):
            return False
        return is_test_file(path) and any(_under(path, t) for t in testpaths)

    tracked = _tracked(root)
    universe = {p for p in tracked if collectable(p) and not any(_under(p, i) for i in ignored)}
    contract = root / "ops" / "config" / "python-contract.json"
    if contract.exists():
        for suite in json.loads(contract.read_text(encoding="utf-8")).get("suites", []):
            if suite.get("kind") != "pytest" or suite.get("id") == "repo-root":
                continue
            for owned in suite.get("owned_paths", []):
                universe |= {p for p in tracked if _under(p, owned) and is_test_file(p)}
    return universe


# --------------------------------------------------------------------------- make graph


@dataclass
class MakeGraph:
    variables: dict[str, str] = field(default_factory=dict)
    rules: dict[str, tuple[list[str], list[str]]] = field(default_factory=dict)

    def expand(self, text: str, depth: int = 0) -> str:
        if depth > 20:
            return text

        def repl(match: re.Match[str]) -> str:
            name = match.group(1) or match.group(2)
            if name == "CURDIR":
                return "."
            if name in self.variables:
                return self.expand(self.variables[name], depth + 1)
            return match.group(0)

        return _MAKE_VAR.sub(repl, text)


def _logical_lines(text: str) -> Iterator[str]:
    buffer = ""
    for raw in text.splitlines():
        if raw.endswith("\\"):
            buffer += raw[:-1] + " "
            continue
        yield buffer + raw
        buffer = ""
    if buffer:
        yield buffer


_ASSIGN = re.compile(
    r"^(?:override\s+|export\s+)?([A-Za-z_][A-Za-z0-9_.]*)\s*(:=|::=|\?=|\+=|=)(.*)$"
)
_RULE = re.compile(r"^([^\t#=:][^=:]*?)\s*::?(?!=)\s*(.*)$")
_DIRECTIVE = re.compile(r"^(ifeq|ifneq|ifdef|ifndef|else|endif|define|endef|\$\()")


def load_make_graph(makefile: Path) -> MakeGraph:
    """Variables and rules of *makefile* and everything it includes (all branches)."""
    graph = MakeGraph()
    seen: set[Path] = set()

    def parse(path: Path) -> None:
        if path in seen or not path.is_file():
            return
        seen.add(path)
        current: list[str] = []
        for line in _logical_lines(path.read_text(encoding="utf-8")):
            if line.startswith("\t"):
                for target in current:
                    graph.rules.setdefault(target, ([], []))[1].append(line[1:])
                continue
            stripped = line.split("#", 1)[0].strip()
            if not stripped:
                continue
            include = re.match(r"^-?s?include\s+(.+)$", stripped)
            if include:
                current = []
                for name in graph.expand(include.group(1)).split():
                    matches = sorted(makefile.parent.glob(name)) or [makefile.parent / name]
                    for candidate in matches:
                        parse(candidate)
                continue
            if _DIRECTIVE.match(stripped):
                current = []
                continue
            assign = _ASSIGN.match(stripped)
            if assign:
                name, op, value = assign.group(1), assign.group(2), assign.group(3).strip()
                if op == "+=":
                    graph.variables[name] = f"{graph.variables.get(name, '')} {value}".strip()
                elif op == "?=":
                    graph.variables.setdefault(name, value)
                else:
                    graph.variables[name] = value
                current = []
                continue
            rule = _RULE.match(stripped)
            if not rule:
                current = []
                continue
            rest = rule.group(2)
            if _ASSIGN.match(rest.strip()):  # target-specific variable
                current = []
                continue
            prereqs, _, inline = rest.partition(";")
            current = [t for t in graph.expand(rule.group(1)).split() if not t.startswith(".")]
            for target in current:
                entry = graph.rules.setdefault(target, ([], []))
                entry[0].extend(prereqs.split())
                if inline.strip():
                    entry[1].append(inline.strip())

    parse(makefile)
    return graph


# --------------------------------------------------------------------------- shell commands


@dataclass(frozen=True)
class Run:
    """One test-runner invocation: the repo-relative paths it collects from."""

    paths: tuple[str, ...]
    ignores: tuple[str, ...] = ()
    unittest_pattern: str | None = None
    origin: str = ""


def _norm(cwd: str, path: str) -> str:
    parts: list[str] = []
    for part in (PurePosixPath(cwd) / path.split("::", 1)[0]).parts:
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
            continue
        parts.append(part)
    return "/".join(parts) or "."


def _subst(token: str, env: dict[str, str]) -> str | None:
    """*token* with shell variables substituted, or None when one is unknown."""
    unresolved = False

    def repl(match: re.Match[str]) -> str:
        nonlocal unresolved
        name = match.group(1) or match.group(2)
        if name in env:
            return env[name]
        unresolved = True
        return match.group(0)

    value = _SHELL_VAR.sub(repl, token)
    return None if unresolved else value


def _segments(line: str) -> list[str]:
    return [s for s in re.split(r"\s*(?:&&|\|\||;|\|)\s*", line) if s.strip()]


def _pytest_run(tokens: list[str], cwd: str, env: dict[str, str], origin: str) -> Run | None:
    for i, tok in enumerate(tokens):
        as_module = tok == "pytest" and i > 0 and tokens[i - 1] == "-m"
        as_binary = PurePosixPath(tok).name in {"pytest", "py.test"} and not as_module
        if not (as_module or as_binary):
            continue
        paths: list[str] = []
        ignores: list[str] = []
        args = tokens[i + 1 :]
        j = 0
        while j < len(args):
            arg = args[j]
            if arg.startswith("--ignore="):
                ignores.append(arg.split("=", 1)[1])
            elif arg in PYTEST_VALUE_OPTIONS:
                if arg == "--ignore" and j + 1 < len(args):
                    ignores.append(args[j + 1])
                j += 1
            elif not arg.startswith("-"):
                value = _subst(arg, env)
                if value:  # an unresolved variable selects nothing it can prove
                    paths.extend(value.split())
            j += 1
        return Run(
            tuple(_norm(cwd, p) for p in paths or ["."]),
            tuple(_norm(cwd, p) for p in ignores),
            origin=origin,
        )
    return None


def _unittest_run(tokens: list[str], cwd: str, origin: str) -> Run | None:
    if "unittest" not in tokens:
        return None
    index = tokens.index("unittest")
    args = tokens[index + 1 :]
    if index == 0 or tokens[index - 1] != "-m" or "discover" not in args:
        return None
    start, pattern = ".", "test*.py"
    for j, arg in enumerate(args[:-1]):
        if arg in ("-s", "--start-directory"):
            start = args[j + 1]
        if arg in ("-p", "--pattern"):
            pattern = args[j + 1]
    return Run((_norm(cwd, start),), unittest_pattern=pattern, origin=origin)


def _make_call(tokens: list[str]) -> tuple[str, list[str]] | None:
    for i, tok in enumerate(tokens):
        if PurePosixPath(tok).name != "make" and tok not in ("$(MAKE)", "${MAKE}"):
            continue
        directory, targets = ".", []
        args = tokens[i + 1 :]
        j = 0
        while j < len(args):
            arg = args[j]
            if arg in ("-C", "--directory") and j + 1 < len(args):
                directory = args[j + 1]
                j += 1
            elif arg in ("-f", "--file", "--makefile", "-j", "-l") and j + 1 < len(args):
                j += 1
            elif not arg.startswith("-") and "=" not in arg:
                targets.append(arg)
            j += 1
        return directory, targets
    return None


class Deriver:
    """Derives the test runs that shell scripts (and the make targets they call) perform."""

    def __init__(self, root: Path = REPO) -> None:
        self.root = root
        self._graphs: dict[str, MakeGraph | None] = {}

    def graph(self, directory: str) -> MakeGraph | None:
        if directory not in self._graphs:
            makefile = self.root / directory / "Makefile"
            self._graphs[directory] = load_make_graph(makefile) if makefile.is_file() else None
        return self._graphs[directory]

    def make_runs(
        self, directory: str, targets: list[str], origin: str, seen: set[str]
    ) -> list[Run]:
        graph = self.graph(directory)
        if graph is None:
            return []
        runs: list[Run] = []
        for target in targets or list(graph.rules)[:1]:
            key = f"{directory}:{target}"
            if key in seen or target not in graph.rules:
                continue
            seen.add(key)
            prereqs, recipe = graph.rules[target]
            expanded = [p for prereq in prereqs for p in graph.expand(prereq).split()]
            runs += self.make_runs(directory, expanded, origin, seen)
            script = "\n".join(graph.expand(line).lstrip("@-+ ") for line in recipe)
            runs += self.script_runs(script, f"{origin} -> make {target}", directory, seen)
        return runs

    def script_runs(
        self, script: str, origin: str, cwd: str = ".", seen: set[str] | None = None
    ) -> list[Run]:
        seen = set() if seen is None else seen
        env: dict[str, str] = {}
        runs: list[Run] = []
        loops: list[tuple[str, list[str]]] = []
        heredoc: str | None = None
        for line in _logical_lines(script):
            text = line.strip()
            if heredoc is not None:
                if text == heredoc:
                    heredoc = None
                continue
            marker = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", text)
            if marker:
                heredoc = marker.group(1)
            if not text or text.startswith("#"):
                continue
            loop = re.match(r"^for\s+(\w+)\s+in\s+(.*?)\s*;\s*do\b(.*)$", text)
            if loop:
                loops.append((loop.group(1), loop.group(2).split()))
                text = loop.group(3).strip()
            if re.match(r"^done\b", text):
                if loops:
                    loops.pop()
                continue
            for segment in _segments(text):
                try:
                    tokens = shlex.split(segment, comments=True)
                except ValueError:
                    continue
                assign = re.match(r"^(\w+)=(\S*)$", tokens[0]) if tokens else None
                if assign and len(tokens) == 1:
                    value = _subst(assign.group(2), env)
                    if value is not None:
                        env[assign.group(1)] = value
                    continue
                while tokens and re.match(r"^\w+=", tokens[0]):  # VAR=x command
                    tokens = tokens[1:]
                if not tokens:
                    continue
                if tokens[0] == "cd" and len(tokens) > 1:
                    cwd = _norm(cwd, tokens[1])
                    continue
                call = _make_call(tokens)
                if call:
                    runs += self.make_runs(_norm(cwd, call[0]), call[1], origin, seen)
                    continue
                bindings = [{name: v} for name, values in loops[-1:] for v in values] or [{}]
                for binding in bindings:
                    scope = {**env, **binding}
                    found = _pytest_run(tokens, cwd, scope, origin) or _unittest_run(
                        tokens, cwd, origin
                    )
                    if found:
                        runs.append(found)
        return runs


# --------------------------------------------------------------------------- workflows


def triggers_on_pull_request(document: dict[Any, Any]) -> bool:
    on = document.get("on", document.get(True))  # YAML 1.1 reads a bare `on` key as True
    if isinstance(on, str):
        return on in PR_EVENTS
    if isinstance(on, (list, dict)):
        return any(event in PR_EVENTS for event in on)
    return False


_EVENT_CMP = re.compile(r"github\.event_name\s*(==|!=)\s*'([^']*)'")
_BOOL_TOKEN = re.compile(r"\s*(True|False|&&|\|\||!|\(|\))")


def _bool_tokens(text: str) -> list[str] | None:
    """Tokens of a True/False/&&/||/!/() expression, or None when anything else is present."""
    tokens: list[str] = []
    position = 0
    text = text.rstrip()
    while position < len(text):
        match = _BOOL_TOKEN.match(text, position)
        if match is None:
            return None
        tokens.append(match.group(1))
        position = match.end()
    return tokens


def _bool_value(tokens: list[str]) -> bool | None:
    """Evaluate with GitHub precedence (``!`` over ``&&`` over ``||``); None if malformed."""
    position = 0

    def peek() -> str | None:
        return tokens[position] if position < len(tokens) else None

    def take() -> str | None:
        nonlocal position
        token = peek()
        position += 1
        return token

    def disjunction() -> bool | None:
        value = conjunction()
        while value is not None and peek() == "||":
            take()
            right = conjunction()
            value = None if right is None else (value or right)
        return value

    def conjunction() -> bool | None:
        value = negation()
        while value is not None and peek() == "&&":
            take()
            right = negation()
            value = None if right is None else (value and right)
        return value

    def negation() -> bool | None:
        if peek() == "!":
            take()
            value = negation()
            return None if value is None else not value
        return atom()

    def atom() -> bool | None:
        token = take()
        if token in ("True", "False"):
            return token == "True"
        if token == "(":
            value = disjunction()
            return value if take() == ")" else None
        return None

    value = disjunction()
    return value if position == len(tokens) else None


def runs_on_pull_request(condition: Any) -> bool:
    """Evaluate an ``if:`` for a pull_request; a non-event condition counts as running."""
    if condition is None or condition is True:
        return True
    if condition is False:
        return False
    text = re.sub(r"^\$\{\{\s*|\s*\}\}$", "", str(condition).strip())
    if "github.event_name" not in text:
        return True
    text = _EVENT_CMP.sub(
        lambda m: str((m.group(1) == "==") == (m.group(2) == "pull_request")), text
    )
    tokens = _bool_tokens(text)
    value = None if tokens is None else _bool_value(tokens)
    return True if value is None else value


def _workflow_runs(root: Path, path: Path, document: dict[Any, Any], deriver: Deriver) -> list[Run]:
    runs: list[Run] = []
    for job_id, job in (document.get("jobs") or {}).items():
        if not isinstance(job, dict) or not runs_on_pull_request(job.get("if")):
            continue
        uses = job.get("uses")
        if isinstance(uses, str):
            called = root / uses.split("@", 1)[0]
            if uses.startswith("./") and called.is_file():
                inner = yaml.safe_load(called.read_text(encoding="utf-8"))
                runs += _workflow_runs(root, called, inner, deriver)
            continue
        default_cwd = ((job.get("defaults") or {}).get("run") or {}).get("working-directory", ".")
        for step in job.get("steps") or []:
            if not isinstance(step, dict) or "run" not in step:
                continue
            if not runs_on_pull_request(step.get("if")):
                continue
            cwd = _norm(".", str(step.get("working-directory", default_cwd)))
            origin = f"{path.relative_to(root)}:{job_id}:{step.get('name', '')}"
            runs += deriver.script_runs(str(step["run"]), origin, cwd)
    return runs


def pull_request_runs(root: Path = REPO) -> list[Run]:
    deriver = Deriver(root)
    runs: list[Run] = []
    for path in sorted((root / ".github" / "workflows").glob("*.y*ml")):
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(document, dict) and triggers_on_pull_request(document):
            runs += _workflow_runs(root, path, document, deriver)
    return runs


def covered_by(runs: Iterable[Run], universe: set[str]) -> dict[str, list[str]]:
    covered: dict[str, list[str]] = {}
    for run in runs:
        for path in universe:
            if not any(_under(path, target) for target in run.paths):
                continue
            if any(_under(path, ignore) for ignore in run.ignores):
                continue
            name = PurePosixPath(path).name
            if run.unittest_pattern and not fnmatch.fnmatch(name, run.unittest_pattern):
                continue
            covered.setdefault(path, []).append(run.origin)
    return covered


# --------------------------------------------------------------------------- the baseline

BASELINE = REPO / "ops" / "config" / "pr-test-coverage-baseline.json"
BASELINE_SCHEMA = "l9.pr-test-coverage-baseline/v1"
FROZEN_TAKEN_AT = "2026-12-01"
FROZEN_MAIN_SHA = "92d7ed71a8a77ea16eff7689b0aace32c00d3631"
#: The root projection tests the baseline must never pin (master condition 6).
NEVER_PINNED = frozenset(
    {
        "tests/test_canonical_identity_projection.py",
        "tests/test_coding_projection.py",
        "tests/test_extract_bundle_data.py",
        "tests/test_operating_plane_v2_projection.py",
    }
)
#: Directories wired into REPO_TEST_FAST_PATHS by AMENDMENT 3 (master ruling 2026-12-01T17:58Z):
#: no test file under them may ever be pinned.
NEVER_PINNED_DIRS = ("tests/ops/memory", "environment/agents/adapters/manus/tests")
#: The pinned files as taken at FROZEN_MAIN_SHA. Shrink-only: the live baseline is a subset.
FROZEN_BASELINE = frozenset(
    {
        "autonomy/tests/chaos/test_lease_identity.py",
        "autonomy/tests/negative/test_adapter_bypass.py",
        "autonomy/tests/test_claim_overlap.py",
        "autonomy/tests/test_cursor_admission_binding.py",
        "autonomy/tests/test_cursor_host_bridge.py",
        "autonomy/tests/test_cursor_result_contract.py",
        "autonomy/tests/test_cursor_role_conformance.py",
        "autonomy/tests/test_peer_neutral_autonomy.py",
        "autonomy/tests/test_policy_embedding.py",
        "autonomy/tests/test_swarm_contracts.py",
        "autonomy/tests/test_swarm_scheduling.py",
        "autonomy/tests/test_wave1.py",
        "autonomy/tests/test_wave2.py",
        "autonomy/tests/test_wave3.py",
        "environment/agents/adapters/claude-agent-sdk/tests/test_l9_agent.py",
        "environment/agents/cursor-subagents/tests/test_result_bridge.py",
        "environment/agents/cursor-subagents/tests/test_result_correlation.py",
        "environment/agents/deployment/tests/test_deployment.py",
        "environment/agents/generated-data/ingress/tests/test_ingress.py",
        "environment/agents/generated-data/ingress/tests/test_ingress_receipt_contract.py",
        "environment/agents/generated-data/ingress/tests/test_pipeline_import_order.py",
        "environment/agents/generated-data/ingress/tests/test_receipt_paths.py",
        "environment/agents/generated-data/tests/conformance/test_wave3_conformance.py",
        "environment/agents/generated-data/tests/golden/test_golden_pipeline.py",
        "environment/agents/generated-data/tests/instantiation/test_final_instantiation.py",
        "environment/agents/generated-data/tests/integration/test_memory_delivery_protocol.py",
        "environment/agents/generated-data/tests/integration/test_memory_outbox_drain.py",
        "environment/agents/generated-data/tests/negative/test_fail_closed.py",
        "environment/agents/generated-data/tests/routing/test_end_to_end_routing.py",
        "environment/agents/generated-data/tests/test_ingest_memory_candidate.py",
        "environment/agents/integration/test_agent_closed_loop.py",
        "environment/agents/integration/test_generated_data_execution.py",
        "environment/agents/lifecycle/tests/test_host_lifecycle.py",
        "environment/agents/lifecycle/tests/test_host_native_lifecycle.py",
        "environment/agents/lifecycle/tests/test_host_role_flows.py",
        "environment/agents/lifecycle/tests/test_lifecycle.py",
        "environment/agents/lifecycle/tests/test_receipt_ids.py",
        "environment/agents/readiness/tests/test_readiness.py",
        "environment/agents/results/tests/test_cursor_subagent_adapter.py",
        "environment/agents/results/tests/test_gateway.py",
        "environment/agents/runtime_paths_test.py",
        "environment/agents/tools/test_executable_peers.py",
        "environment/agents/tools/test_peer_neutral_autonomy_binding.py",
        "environment/agents/tools/test_validators.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_authority_semantics.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_bootstrap.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_claim_lease.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_cli.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_join_merge.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_scheduler.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_state_dir.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_state_store.py",
        "environment/program-execution/peer_execution/autonomy/tests/test_worker_lane.py",
        "ops/graphiti/hydration/test_archive_transcript.py",
        "ops/graphiti/hydration/test_hydration.py",
        "ops/graphiti/hydration/test_pickup_restatement.py",
        "ops/scripts/test_pr_gate_attribution.py",
        "ops/scripts/test_python_contract.py",
        "ops/scripts/test_required_contexts_report.py",
        "ops/scripts/test_root_file_protection.py",
        "ops/scripts/test_workspace_clean.py",
        "ops/scripts/tests/test_bootstrap_diagnostic_contract.py",
        "ops/scripts/tests/test_bootstrap_invariants.py",
        "ops/scripts/tests/test_capability_plane_counts_degraded.py",
        "ops/scripts/tests/test_check_rules_standard.py",
        "ops/scripts/tests/test_classify_hydrate_state.py",
        "ops/scripts/tests/test_claude_projection.py",
        "ops/scripts/tests/test_compose_issue_body.py",
        "ops/scripts/tests/test_compose_pr_body.py",
        "ops/scripts/tests/test_compose_pr_intent_drift.py",
        "ops/scripts/tests/test_compose_pr_reviewer_intent.py",
        "ops/scripts/tests/test_cursor_shared_bootstrap_edge.py",
        "ops/scripts/tests/test_fixture_wrapper_reentry_guard.py",
        "ops/scripts/tests/test_governance_refresh_receipt.py",
        "ops/scripts/tests/test_governance_self_check_adr_gate.py",
        "ops/scripts/tests/test_l9_analysis_governance.py",
        "ops/scripts/tests/test_merge_driver_generated.py",
        "ops/scripts/tests/test_org_dotgithub.py",
        "ops/scripts/tests/test_pr_overlap_check.py",
        "ops/scripts/tests/test_pr_threads.py",
        "ops/scripts/tests/test_probe_network_posture.py",
        "ops/scripts/tests/test_project_llm_rules.py",
        "ops/scripts/tests/test_reconcile_claude_commands.py",
        "ops/scripts/tests/test_reconcile_rule_adapters_ownership.py",
        "ops/scripts/tests/test_reconcile_skills_ownership.py",
        "ops/scripts/tests/test_resolve_stack_tip.py",
        "ops/scripts/tests/test_rule_frontmatter.py",
        "ops/scripts/tests/test_run_skill_self_tests.py",
        "ops/scripts/tests/test_runtime_readiness_receipt.py",
        "ops/scripts/tests/test_select_pr_pytest_paths.py",
        "ops/scripts/tests/test_session_git_excludes.py",
        "ops/scripts/tests/test_session_start_runtime_report.py",
        "ops/scripts/tests/test_sonarcloud_workflow.py",
        "ops/scripts/tests/test_stack_pr.py",
        "ops/scripts/tests/test_sync_org_pr_template.py",
        "ops/scripts/tests/test_user_scope_settings.py",
        "ops/scripts/tests/test_validate_gh_package_deps.py",
        "ops/scripts/tests/test_validate_governance_contract_surface.py",
        "ops/scripts/tests/test_validate_legacy_doctrine_residue.py",
        "ops/scripts/tests/test_validate_workflow_action_pins.py",
        "ops/secrets/test_aws_cli_preflight.py",
        "ops/secrets/test_aws_secrets.py",
        "ops/secrets/test_capability_exit_codes.py",
        "ops/secrets/test_capability_hosts.py",
        "ops/secrets/test_session_start_secrets.py",
        "ops/ui-operator/test_ui_operator.py",
        "skills/l9-claude-coding-contract-compiler/scripts/test_target_validation.py",
        "skills/l9-coding-agent/tests/test_coding_agent_canonical_binding.py",
        "skills/l9-dag-authoring/tests/test_skill.py",
        "skills/l9-git-work-preserve/scripts/pack_self_test.py",
        "skills/l9-intelligence-harvest/tests/test_acceptance_boundaries.py",
        "skills/l9-intelligence-harvest/tests/test_evidence_closure.py",
        "skills/l9-intelligence-harvest/tests/test_harvested_invariants.py",
        "skills/l9-intelligence-harvest/tests/test_portability_authority.py",
        "skills/l9-intelligence-harvest/tests/test_qualification.py",
        "skills/l9-intelligence-harvest/tests/test_ranking.py",
        "skills/l9-intelligence-harvest/tests/test_security_and_activation.py",
        "skills/l9-intelligence-harvest/tests/test_source_acquisition.py",
        "skills/l9-pipeline-audit/scripts/shelf_plans_self_test.py",
        "skills/l9-skill-compiler/tests/test_topology_cli.py",
        "skills/l9-skill-compiler/tests/test_topology_decision.py",
        "skills/l9-strategic-plan/scripts/test_evaluate_behavior.py",
        "skills/l9-strategic-plan/scripts/test_policy.py",
        "skills/l9-strategic-plan/scripts/test_sv_assessment.py",
        "skills/l9-strategic-plan/scripts/test_sv_binding.py",
        "skills/l9-strategic-plan/scripts/test_sv_compare.py",
        "skills/l9-strategic-plan/scripts/test_validate_working_plan.py",
        "skills/l9-update-agent-docs/tests/test_adr_compile.py",
        "skills/l9-update-agent-docs/tests/test_consumer_contracts.py",
        "skills/l9-update-agent-docs/tests/test_filetree.py",
        "skills/l9-update-agent-docs/tests/test_module_readmes.py",
        "skills/l9-update-agent-docs/tests/test_operational_surfaces.py",
        "skills/l9-update-agent-docs/tests/test_pyproject_analyzer.py",
        "skills/l9-update-agent-docs/tests/test_readme_evidence.py",
        "skills/l9-update-agent-docs/tests/test_readme_plan.py",
        "skills/l9-update-agent-docs/tests/test_readme_renderers.py",
        "skills/l9-update-agent-docs/tests/test_readme_targets.py",
        "skills/l9-update-agent-docs/tests/test_repo_docs.py",
        "skills/l9-update-agent-docs/tests/test_signal_ledger.py",
        "skills/l9-update-agent-docs/tests/test_source_evidence_quality.py",
        "skills/l9-update-agent-docs/tests/test_surface_contract_analyzers.py",
        "skills/l9-violations/tests/test_check_register.py",
        "tests/adapters/claude_code/test_capability_friction_contract.py",
        "tests/adapters/claude_code/test_l9_hook_exec_guard.py",
        "tests/adapters/claude_code/test_single_owner_capability_planes.py",
        "tests/commands/test_gmp_slash_contract.py",
        "tests/contracts/test_rules_contract_compiler.py",
        "tests/environment/adapters/test_l9_hook_exec_refresh.py",
        "tests/environment/adapters/test_session_deps_cloud.py",
        "tests/environment/adapters/test_session_start_context7_cause.py",
        "tests/environment/adapters/test_session_start_refresh_guard.py",
        "tests/github_workflows/test_branch_hygiene_squash_merged.py",
        "tests/github_workflows/test_codeql_reusable_detect.py",
        "tests/governance/policy/test_compile_governance_policy.py",
        "tests/governance/policy/test_resolve_governance_model.py",
        "tests/ops/ci_parity/test_baseline.py",
        "tests/ops/ci_parity/test_core_gate.py",
        "tests/ops/ci_parity/test_core_scope.py",
        "tests/ops/ci_parity/test_findings.py",
        "tests/ops/ci_parity/test_fixtures.py",
        "tests/ops/ci_parity/test_manifest_install.py",
        "tests/ops/ci_parity/test_run.py",
        "tests/ops/ci_parity/test_summarize_full_block_list.py",
        "tests/ops/hooks/test_before_shell_execution_gate.py",
        "tests/ops/hooks/test_plan_memory_prefetch.py",
        "tests/ops/hooks/test_pr_publish_memory_write.py",
        "tests/ops/hooks/test_session_start_close_gap.py",
        "tests/ops/hooks/test_session_start_memory_binding.py",
        "tests/ops/hooks/test_subagent_prefetch_close.py",
        "tests/ops/lib/test_safe_https.py",
        "tests/ops/reports/test_handoff_delivery.py",
        "tests/ops/reports/test_no_live_delivery_guard.py",
        "tests/ops/reports/test_publish.py",
        "tests/ops/secrets/test_capability_bind.py",
        "tests/ops/secrets/test_capability_contract_inventory.py",
        "tests/ops/secrets/test_capability_exec.py",
        "tests/ops/secrets/test_capability_plane.py",
        "tests/ops/secrets/test_gh_npm.py",
        "tests/ops/secrets/test_gitguardian_single_name.py",
        "tests/ops/secrets/test_hydrate_infisical.py",
        "tests/ops/secrets/test_intelligence_corpus_infisical.py",
        "tests/ops/secrets/test_manus_identity_plane.py",
        "tests/ops/secrets/test_memory_prod_secret_refs.py",
        "tests/ops/secrets/test_memory_secret_registration.py",
        "tests/ops/secrets/test_operator_only_iam.py",
        "tests/ops/secrets/test_provision_memory_hook_principal.py",
        "tests/ops/secrets/test_provision_memory_operator_grants.py",
        "tests/ops/secrets/test_sync_actions_secrets.py",
        "tests/ops/secrets/test_sync_org_secrets.py",
        "tests/ops/secrets/test_vault_mcp_bridge.py",
        "tests/ops/test_authority_drift_detection.py",
        "tests/ops/test_precommit_hash_pack_exclude.py",
        "tests/ops/test_precommit_helm_yaml_exclude.py",
        "tests/ops/test_precommit_markdown_hardbreak.py",
        "tests/scripts/test_generate_subsystem_readmes.py",
        "tests/skills/l9_global_architect/test_architecture_intelligence_binding.py",
        "tests/skills/l9_global_architect/test_validate_product_architecture_decision.py",
        "tests/skills/l9_global_architect/test_validate_runtime_alignment.py",
        "tests/skills/l9_issue_remediation/test_post_issue_comment.py",
        "tests/skills/l9_plan/test_plan_kernel_either_or.py",
        "tests/skills/l9_plan_simple/test_plan_pipeline.py",
        "tests/skills/l9_plan_simple/test_receipt_outside_governance.py",
        "tests/skills/l9_plan_simple/test_renderer_fill.py",
        "tests/skills/l9_plan_simple/test_section_receipt.py",
        "tests/skills/l9_pr_audit/test_audit_pipeline.py",
        "tests/skills/l9_pr_audit/test_canonical_authority_binding.py",
        "tests/skills/l9_pr_integration_testing/test_runner_contract.py",
        "tests/skills/l9_pr_integration_testing/test_scratch_git_isolation.py",
        "tests/skills/l9_pr_remediation/test_ingest_signals_rest.py",
        "tests/skills/l9_pr_remediation/test_protocol.py",
        "tests/skills/l9_pr_remediation/test_reply_threads_transport.py",
        "tests/skills/l9_release_publication/test_release_publication.py",
        "tests/skills/test_l9_plan_campaign_source.py",
        "tests/skills/test_l9_plan_simple_embedded.py",
        "tests/skills/test_l9_repo_sync.py",
        "tests/tools/authority/test_produce_binding_bundle.py",
        "tests/workflows/test_dag_authoring_alignment.py",
        "tests/workflows/test_dags_discovery_boundary.py",
        "tests/workflows/test_gmp_executor_authorized.py",
        "tests/workflows/test_gmp_executor_todos.py",
        "tests/workflows/test_intelligence_harvest_dag.py",
        "tests/workflows/test_intelligence_harvest_langgraph.py",
        "tests/workflows/test_langgraph_durable_resume.py",
        "tests/workflows/test_migrate_executor_safety.py",
        "tests/workflows/test_plan_simple_build_dag.py",
        "tests/workflows/test_pr_train_dag.py",
        "tests/workflows/test_runner_no_shell.py",
        "tests/workflows/test_runner_validation.py",
    }
)


def _baseline() -> dict[str, Any]:
    document = json.loads(BASELINE.read_text(encoding="utf-8"))
    assert isinstance(document, dict) and document.get("schema") == BASELINE_SCHEMA, BASELINE
    assert isinstance(document.get("files"), list), "baseline files must be a list"
    return document


def _pinned() -> list[str]:
    return list(_baseline()["files"])


# --------------------------------------------------------------------------- the guard


def test_every_collected_test_file_runs_on_pull_requests_or_is_pinned() -> None:
    universe = collected_test_files()
    uncovered = universe - set(covered_by(pull_request_runs(), universe))
    unpinned = sorted(uncovered - set(_pinned()))
    assert not unpinned, (
        f"{len(unpinned)} collected test files run in no CI job that triggers on "
        "pull_request and are not on the pinned baseline; add them to a pull-request job "
        "(for example Repo.mk REPO_TEST_FAST_PATHS), never to the baseline:\n" + "\n".join(unpinned)
    )


def test_baseline_records_when_and_where_it_was_taken() -> None:
    document = _baseline()
    assert (document.get("taken_at"), document.get("main_sha")) == (
        FROZEN_TAKEN_AT,
        FROZEN_MAIN_SHA,
    )


def test_baseline_only_shrinks() -> None:
    pinned = _pinned()
    assert len(pinned) == len(set(pinned)), "duplicate baseline entry"
    added = sorted(set(pinned) - FROZEN_BASELINE)
    assert not added, f"the pinned baseline may only shrink; added: {added}"
    assert not set(pinned) & NEVER_PINNED, "a root projection test may never be pinned"
    wired = sorted(p for p in pinned if any(_under(p, d) for d in NEVER_PINNED_DIRS))
    assert not wired, f"a file under a wired directory may never be pinned: {wired}"


def test_baseline_names_every_file_explicitly() -> None:
    for entry in _pinned():
        assert isinstance(entry, str) and entry == entry.strip(), repr(entry)
        assert not any(ch in entry for ch in "*?[]{}"), f"glob in baseline entry: {entry}"
        assert entry.endswith(".py") and not entry.endswith("/"), f"not a file: {entry}"
        assert entry == _norm(".", entry), f"not a normalised repository path: {entry}"


def test_baseline_has_no_stale_entry() -> None:
    universe = collected_test_files()
    covered = set(covered_by(pull_request_runs(), universe))
    gone = sorted(p for p in _pinned() if p not in universe)
    now_run = sorted(p for p in _pinned() if p in covered)
    assert not gone, f"pinned files no longer collected (remove them): {gone}"
    assert not now_run, f"pinned files now run on pull requests (remove them): {now_run}"


# --------------------------------------------------------------------------- the deriver itself


def test_universe_honours_the_pytest_configuration() -> None:
    universe = collected_test_files()
    assert "tests/test_coding_projection.py" in universe
    assert "workflows/dags/test_pipeline_dag.py" not in universe  # addopts --ignore
    assert not any(p.startswith("tests/environment/program_execution/") for p in universe)
    assert not any("_archived" in PurePosixPath(p).parts for p in universe)  # norecursedirs


def test_make_test_fast_is_followed_to_its_literal_paths() -> None:
    runs = [r for r in pull_request_runs() if "-> make repo-test-fast" in r.origin]
    assert runs, "the pull_request job's `make test-fast` was not followed to repo-test-fast"
    expected = set(load_make_graph(REPO / "Makefile").expand("$(REPO_TEST_FAST_PATHS)").split())
    assert expected and expected <= {p for r in runs for p in r.paths}


def test_schedule_only_steps_and_workflows_do_not_count() -> None:
    origins = [r.origin for r in pull_request_runs()]
    assert not any("pytest full suite" in o for o in origins)  # schedule/dispatch step
    assert not any(o.startswith(".github/workflows/sonarcloud.yml") for o in origins)


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        (None, True),
        ("github.event_name != 'schedule' && github.event_name != 'workflow_dispatch'", True),
        ("github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'", False),
        ("${{ github.event_name == 'pull_request' }}", True),
        ("steps.changes.outputs.any == 'true'", True),
        ("github.event_name == 'push' && steps.x.outputs.y == 'true'", True),
        ("!(github.event_name == 'schedule')", True),
        ("!(github.event_name == 'pull_request')", False),
        ("github.event_name == 'push' || github.event_name == 'pull_request'", True),
        ("github.event_name != 'pull_request' || github.event_name == 'push'", False),
        ("(github.event_name == 'schedule'", True),
    ],
)
def test_event_conditions(condition: object, expected: bool) -> None:
    assert runs_on_pull_request(condition) is expected


def test_deriver_reads_loops_cd_make_and_unittest(tmp_path: Path) -> None:
    (tmp_path / "Makefile").write_text(
        "PATHS := \\\n\ta/tests \\\n\tb/test_b.py\n"
        "fast: inner\n\t$(PYTHON) -m pytest $(PATHS) --ignore=a/tests/skip -q\n"
        "inner:\n\t@$(MAKE) --no-print-directory deep\n"
        "deep:\n\tpytest c\n"
    )
    script = (
        "set -e\n"
        "for t in d/test_one.py d/test_two.py; do\n"
        '  python3 -m pytest -q "$t"\n'
        "done\n"
        "make --no-print-directory fast\n"
        "python3 - <<'PY'\nimport pytest\npytest.main(['ignored'])\nPY\n"
        "cd e && python -m unittest discover -s tests -p 'test_*.py'\n"
    )
    runs = Deriver(tmp_path).script_runs(script, "wf")
    paths = {p for r in runs for p in r.paths}
    assert paths == {"d/test_one.py", "d/test_two.py", "e/tests", "a/tests", "b/test_b.py", "c"}
    universe = {
        "a/tests/test_a.py",
        "a/tests/skip/test_s.py",
        "e/tests/test_e.py",
        "e/tests/helper_test.py",
        "f/test_f.py",
    }
    assert set(covered_by(runs, universe)) == {"a/tests/test_a.py", "e/tests/test_e.py"}


def test_pull_request_trigger_shapes() -> None:
    assert triggers_on_pull_request({True: {"pull_request": None}})
    assert triggers_on_pull_request({"on": ["push", "pull_request"]})
    assert triggers_on_pull_request({"on": "pull_request"})
    assert not triggers_on_pull_request({True: {"schedule": [], "workflow_dispatch": None}})
```

### BASELINE (verbatim: `ops/config/pr-test-coverage-baseline.json`)

```json
{
  "schema": "l9.pr-test-coverage-baseline/v1",
  "description": "Collected test files that ran in no pull-request CI job when this baseline was taken. Shrink-only (tests/ops/scripts/test_pr_ci_test_coverage.py): remove an entry when its file runs on pull requests or is no longer collected; never add one.",
  "taken_at": "2026-12-01",
  "main_sha": "92d7ed71a8a77ea16eff7689b0aace32c00d3631",
  "files": [
    "autonomy/tests/chaos/test_lease_identity.py",
    "autonomy/tests/negative/test_adapter_bypass.py",
    "autonomy/tests/test_claim_overlap.py",
    "autonomy/tests/test_cursor_admission_binding.py",
    "autonomy/tests/test_cursor_host_bridge.py",
    "autonomy/tests/test_cursor_result_contract.py",
    "autonomy/tests/test_cursor_role_conformance.py",
    "autonomy/tests/test_peer_neutral_autonomy.py",
    "autonomy/tests/test_policy_embedding.py",
    "autonomy/tests/test_swarm_contracts.py",
    "autonomy/tests/test_swarm_scheduling.py",
    "autonomy/tests/test_wave1.py",
    "autonomy/tests/test_wave2.py",
    "autonomy/tests/test_wave3.py",
    "environment/agents/adapters/claude-agent-sdk/tests/test_l9_agent.py",
    "environment/agents/cursor-subagents/tests/test_result_bridge.py",
    "environment/agents/cursor-subagents/tests/test_result_correlation.py",
    "environment/agents/deployment/tests/test_deployment.py",
    "environment/agents/generated-data/ingress/tests/test_ingress.py",
    "environment/agents/generated-data/ingress/tests/test_ingress_receipt_contract.py",
    "environment/agents/generated-data/ingress/tests/test_pipeline_import_order.py",
    "environment/agents/generated-data/ingress/tests/test_receipt_paths.py",
    "environment/agents/generated-data/tests/conformance/test_wave3_conformance.py",
    "environment/agents/generated-data/tests/golden/test_golden_pipeline.py",
    "environment/agents/generated-data/tests/instantiation/test_final_instantiation.py",
    "environment/agents/generated-data/tests/integration/test_memory_delivery_protocol.py",
    "environment/agents/generated-data/tests/integration/test_memory_outbox_drain.py",
    "environment/agents/generated-data/tests/negative/test_fail_closed.py",
    "environment/agents/generated-data/tests/routing/test_end_to_end_routing.py",
    "environment/agents/generated-data/tests/test_ingest_memory_candidate.py",
    "environment/agents/integration/test_agent_closed_loop.py",
    "environment/agents/integration/test_generated_data_execution.py",
    "environment/agents/lifecycle/tests/test_host_lifecycle.py",
    "environment/agents/lifecycle/tests/test_host_native_lifecycle.py",
    "environment/agents/lifecycle/tests/test_host_role_flows.py",
    "environment/agents/lifecycle/tests/test_lifecycle.py",
    "environment/agents/lifecycle/tests/test_receipt_ids.py",
    "environment/agents/readiness/tests/test_readiness.py",
    "environment/agents/results/tests/test_cursor_subagent_adapter.py",
    "environment/agents/results/tests/test_gateway.py",
    "environment/agents/runtime_paths_test.py",
    "environment/agents/tools/test_executable_peers.py",
    "environment/agents/tools/test_peer_neutral_autonomy_binding.py",
    "environment/agents/tools/test_validators.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_authority_semantics.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_bootstrap.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_claim_lease.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_cli.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_join_merge.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_scheduler.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_state_dir.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_state_store.py",
    "environment/program-execution/peer_execution/autonomy/tests/test_worker_lane.py",
    "ops/graphiti/hydration/test_archive_transcript.py",
    "ops/graphiti/hydration/test_hydration.py",
    "ops/graphiti/hydration/test_pickup_restatement.py",
    "ops/scripts/test_pr_gate_attribution.py",
    "ops/scripts/test_python_contract.py",
    "ops/scripts/test_required_contexts_report.py",
    "ops/scripts/test_root_file_protection.py",
    "ops/scripts/test_workspace_clean.py",
    "ops/scripts/tests/test_bootstrap_diagnostic_contract.py",
    "ops/scripts/tests/test_bootstrap_invariants.py",
    "ops/scripts/tests/test_capability_plane_counts_degraded.py",
    "ops/scripts/tests/test_check_rules_standard.py",
    "ops/scripts/tests/test_classify_hydrate_state.py",
    "ops/scripts/tests/test_claude_projection.py",
    "ops/scripts/tests/test_compose_issue_body.py",
    "ops/scripts/tests/test_compose_pr_body.py",
    "ops/scripts/tests/test_compose_pr_intent_drift.py",
    "ops/scripts/tests/test_compose_pr_reviewer_intent.py",
    "ops/scripts/tests/test_cursor_shared_bootstrap_edge.py",
    "ops/scripts/tests/test_fixture_wrapper_reentry_guard.py",
    "ops/scripts/tests/test_governance_refresh_receipt.py",
    "ops/scripts/tests/test_governance_self_check_adr_gate.py",
    "ops/scripts/tests/test_l9_analysis_governance.py",
    "ops/scripts/tests/test_merge_driver_generated.py",
    "ops/scripts/tests/test_org_dotgithub.py",
    "ops/scripts/tests/test_pr_overlap_check.py",
    "ops/scripts/tests/test_pr_threads.py",
    "ops/scripts/tests/test_probe_network_posture.py",
    "ops/scripts/tests/test_project_llm_rules.py",
    "ops/scripts/tests/test_reconcile_claude_commands.py",
    "ops/scripts/tests/test_reconcile_rule_adapters_ownership.py",
    "ops/scripts/tests/test_reconcile_skills_ownership.py",
    "ops/scripts/tests/test_resolve_stack_tip.py",
    "ops/scripts/tests/test_rule_frontmatter.py",
    "ops/scripts/tests/test_run_skill_self_tests.py",
    "ops/scripts/tests/test_runtime_readiness_receipt.py",
    "ops/scripts/tests/test_select_pr_pytest_paths.py",
    "ops/scripts/tests/test_session_git_excludes.py",
    "ops/scripts/tests/test_session_start_runtime_report.py",
    "ops/scripts/tests/test_sonarcloud_workflow.py",
    "ops/scripts/tests/test_stack_pr.py",
    "ops/scripts/tests/test_sync_org_pr_template.py",
    "ops/scripts/tests/test_user_scope_settings.py",
    "ops/scripts/tests/test_validate_gh_package_deps.py",
    "ops/scripts/tests/test_validate_governance_contract_surface.py",
    "ops/scripts/tests/test_validate_legacy_doctrine_residue.py",
    "ops/scripts/tests/test_validate_workflow_action_pins.py",
    "ops/secrets/test_aws_cli_preflight.py",
    "ops/secrets/test_aws_secrets.py",
    "ops/secrets/test_capability_exit_codes.py",
    "ops/secrets/test_capability_hosts.py",
    "ops/secrets/test_session_start_secrets.py",
    "ops/ui-operator/test_ui_operator.py",
    "skills/l9-claude-coding-contract-compiler/scripts/test_target_validation.py",
    "skills/l9-coding-agent/tests/test_coding_agent_canonical_binding.py",
    "skills/l9-dag-authoring/tests/test_skill.py",
    "skills/l9-git-work-preserve/scripts/pack_self_test.py",
    "skills/l9-intelligence-harvest/tests/test_acceptance_boundaries.py",
    "skills/l9-intelligence-harvest/tests/test_evidence_closure.py",
    "skills/l9-intelligence-harvest/tests/test_harvested_invariants.py",
    "skills/l9-intelligence-harvest/tests/test_portability_authority.py",
    "skills/l9-intelligence-harvest/tests/test_qualification.py",
    "skills/l9-intelligence-harvest/tests/test_ranking.py",
    "skills/l9-intelligence-harvest/tests/test_security_and_activation.py",
    "skills/l9-intelligence-harvest/tests/test_source_acquisition.py",
    "skills/l9-pipeline-audit/scripts/shelf_plans_self_test.py",
    "skills/l9-skill-compiler/tests/test_topology_cli.py",
    "skills/l9-skill-compiler/tests/test_topology_decision.py",
    "skills/l9-strategic-plan/scripts/test_evaluate_behavior.py",
    "skills/l9-strategic-plan/scripts/test_policy.py",
    "skills/l9-strategic-plan/scripts/test_sv_assessment.py",
    "skills/l9-strategic-plan/scripts/test_sv_binding.py",
    "skills/l9-strategic-plan/scripts/test_sv_compare.py",
    "skills/l9-strategic-plan/scripts/test_validate_working_plan.py",
    "skills/l9-update-agent-docs/tests/test_adr_compile.py",
    "skills/l9-update-agent-docs/tests/test_consumer_contracts.py",
    "skills/l9-update-agent-docs/tests/test_filetree.py",
    "skills/l9-update-agent-docs/tests/test_module_readmes.py",
    "skills/l9-update-agent-docs/tests/test_operational_surfaces.py",
    "skills/l9-update-agent-docs/tests/test_pyproject_analyzer.py",
    "skills/l9-update-agent-docs/tests/test_readme_evidence.py",
    "skills/l9-update-agent-docs/tests/test_readme_plan.py",
    "skills/l9-update-agent-docs/tests/test_readme_renderers.py",
    "skills/l9-update-agent-docs/tests/test_readme_targets.py",
    "skills/l9-update-agent-docs/tests/test_repo_docs.py",
    "skills/l9-update-agent-docs/tests/test_signal_ledger.py",
    "skills/l9-update-agent-docs/tests/test_source_evidence_quality.py",
    "skills/l9-update-agent-docs/tests/test_surface_contract_analyzers.py",
    "skills/l9-violations/tests/test_check_register.py",
    "tests/adapters/claude_code/test_capability_friction_contract.py",
    "tests/adapters/claude_code/test_l9_hook_exec_guard.py",
    "tests/adapters/claude_code/test_single_owner_capability_planes.py",
    "tests/commands/test_gmp_slash_contract.py",
    "tests/contracts/test_rules_contract_compiler.py",
    "tests/environment/adapters/test_l9_hook_exec_refresh.py",
    "tests/environment/adapters/test_session_deps_cloud.py",
    "tests/environment/adapters/test_session_start_context7_cause.py",
    "tests/environment/adapters/test_session_start_refresh_guard.py",
    "tests/github_workflows/test_branch_hygiene_squash_merged.py",
    "tests/github_workflows/test_codeql_reusable_detect.py",
    "tests/governance/policy/test_compile_governance_policy.py",
    "tests/governance/policy/test_resolve_governance_model.py",
    "tests/ops/ci_parity/test_baseline.py",
    "tests/ops/ci_parity/test_core_gate.py",
    "tests/ops/ci_parity/test_core_scope.py",
    "tests/ops/ci_parity/test_findings.py",
    "tests/ops/ci_parity/test_fixtures.py",
    "tests/ops/ci_parity/test_manifest_install.py",
    "tests/ops/ci_parity/test_run.py",
    "tests/ops/ci_parity/test_summarize_full_block_list.py",
    "tests/ops/hooks/test_before_shell_execution_gate.py",
    "tests/ops/hooks/test_plan_memory_prefetch.py",
    "tests/ops/hooks/test_pr_publish_memory_write.py",
    "tests/ops/hooks/test_session_start_close_gap.py",
    "tests/ops/hooks/test_session_start_memory_binding.py",
    "tests/ops/hooks/test_subagent_prefetch_close.py",
    "tests/ops/lib/test_safe_https.py",
    "tests/ops/reports/test_handoff_delivery.py",
    "tests/ops/reports/test_no_live_delivery_guard.py",
    "tests/ops/reports/test_publish.py",
    "tests/ops/secrets/test_capability_bind.py",
    "tests/ops/secrets/test_capability_contract_inventory.py",
    "tests/ops/secrets/test_capability_exec.py",
    "tests/ops/secrets/test_capability_plane.py",
    "tests/ops/secrets/test_gh_npm.py",
    "tests/ops/secrets/test_gitguardian_single_name.py",
    "tests/ops/secrets/test_hydrate_infisical.py",
    "tests/ops/secrets/test_intelligence_corpus_infisical.py",
    "tests/ops/secrets/test_manus_identity_plane.py",
    "tests/ops/secrets/test_memory_prod_secret_refs.py",
    "tests/ops/secrets/test_memory_secret_registration.py",
    "tests/ops/secrets/test_operator_only_iam.py",
    "tests/ops/secrets/test_provision_memory_hook_principal.py",
    "tests/ops/secrets/test_provision_memory_operator_grants.py",
    "tests/ops/secrets/test_sync_actions_secrets.py",
    "tests/ops/secrets/test_sync_org_secrets.py",
    "tests/ops/secrets/test_vault_mcp_bridge.py",
    "tests/ops/test_authority_drift_detection.py",
    "tests/ops/test_precommit_hash_pack_exclude.py",
    "tests/ops/test_precommit_helm_yaml_exclude.py",
    "tests/ops/test_precommit_markdown_hardbreak.py",
    "tests/scripts/test_generate_subsystem_readmes.py",
    "tests/skills/l9_global_architect/test_architecture_intelligence_binding.py",
    "tests/skills/l9_global_architect/test_validate_product_architecture_decision.py",
    "tests/skills/l9_global_architect/test_validate_runtime_alignment.py",
    "tests/skills/l9_issue_remediation/test_post_issue_comment.py",
    "tests/skills/l9_plan/test_plan_kernel_either_or.py",
    "tests/skills/l9_plan_simple/test_plan_pipeline.py",
    "tests/skills/l9_plan_simple/test_receipt_outside_governance.py",
    "tests/skills/l9_plan_simple/test_renderer_fill.py",
    "tests/skills/l9_plan_simple/test_section_receipt.py",
    "tests/skills/l9_pr_audit/test_audit_pipeline.py",
    "tests/skills/l9_pr_audit/test_canonical_authority_binding.py",
    "tests/skills/l9_pr_integration_testing/test_runner_contract.py",
    "tests/skills/l9_pr_integration_testing/test_scratch_git_isolation.py",
    "tests/skills/l9_pr_remediation/test_ingest_signals_rest.py",
    "tests/skills/l9_pr_remediation/test_protocol.py",
    "tests/skills/l9_pr_remediation/test_reply_threads_transport.py",
    "tests/skills/l9_release_publication/test_release_publication.py",
    "tests/skills/test_l9_plan_campaign_source.py",
    "tests/skills/test_l9_plan_simple_embedded.py",
    "tests/skills/test_l9_repo_sync.py",
    "tests/tools/authority/test_produce_binding_bundle.py",
    "tests/workflows/test_dag_authoring_alignment.py",
    "tests/workflows/test_dags_discovery_boundary.py",
    "tests/workflows/test_gmp_executor_authorized.py",
    "tests/workflows/test_gmp_executor_todos.py",
    "tests/workflows/test_intelligence_harvest_dag.py",
    "tests/workflows/test_intelligence_harvest_langgraph.py",
    "tests/workflows/test_langgraph_durable_resume.py",
    "tests/workflows/test_migrate_executor_safety.py",
    "tests/workflows/test_plan_simple_build_dag.py",
    "tests/workflows/test_pr_train_dag.py",
    "tests/workflows/test_runner_no_shell.py",
    "tests/workflows/test_runner_validation.py"
  ]
}
```

### RED OUTPUT on `main` @ `92d7ed71a8a77ea16eff7689b0aace32c00d3631` with the two files above added and nothing else changed

Command: `.venv/bin/python -m pytest tests/ops/scripts/test_pr_ci_test_coverage.py -q -p no:cacheprovider --tb=short`

```text
F....................                                                    [100%]
=================================== FAILURES ===================================
______ test_every_collected_test_file_runs_on_pull_requests_or_is_pinned _______
tests/ops/scripts/test_pr_ci_test_coverage.py:911: in test_every_collected_test_file_runs_on_pull_requests_or_is_pinned
    assert not unpinned, (
E   AssertionError: 67 collected test files run in no CI job that triggers on pull_request and are not on the pinned baseline; add them to a pull-request job (for example Repo.mk REPO_TEST_FAST_PATHS), never to the baseline:
E     environment/agents/adapters/manus/tests/test_capability_derivation.py
E     environment/agents/adapters/manus/tests/test_infisical_mcp_server.py
E     environment/agents/adapters/manus/tests/test_manus_adapter.py
E     environment/agents/adapters/manus/tests/test_mcp_server.py
E     environment/agents/adapters/manus/tests/test_memory_authority.py
E     environment/agents/adapters/manus/tests/test_memory_lifecycle.py
E     environment/agents/adapters/manus/tests/test_native_memory_boundary.py
E     environment/agents/adapters/manus/tests/test_render_infisical_mcp_connector.py
E     environment/agents/adapters/manus/tests/test_session_env.py
E     environment/agents/adapters/manus/tests/test_session_start.py
E     environment/agents/adapters/manus/tests/test_tools_binding.py
E     environment/agents/adapters/manus/tests/test_tools_capabilities.py
E     environment/agents/adapters/manus/tests/test_tools_commands.py
E     environment/agents/adapters/manus/tests/test_tools_contracts.py
E     environment/agents/adapters/manus/tests/test_tools_diff.py
E     environment/agents/adapters/manus/tests/test_tools_resolve.py
E     environment/agents/adapters/manus/tests/test_tools_validate_artifact.py
E     tests/ops/memory/test_agent_assertion.py
E     tests/ops/memory/test_agent_identity.py
E     tests/ops/memory/test_agent_lane.py
E     tests/ops/memory/test_agent_memory_identity.py
E     tests/ops/memory/test_agent_write.py
E     tests/ops/memory/test_agent_write_schema.py
E     tests/ops/memory/test_agent_write_semantics.py
E     tests/ops/memory/test_assertion_export_fail_closed.py
E     tests/ops/memory/test_assigned_groups_lockstep.py
E     tests/ops/memory/test_auth0_native_oauth.py
E     tests/ops/memory/test_canonical_epoch.py
E     tests/ops/memory/test_canonical_validation.py
E     tests/ops/memory/test_claude_account_connector_descriptor.py
E     tests/ops/memory/test_cli.py
E     tests/ops/memory/test_close.py
E     tests/ops/memory/test_control_plane_client.py
E     tests/ops/memory/test_diagnostics.py
E     tests/ops/memory/test_egress_boundary.py
E     tests/ops/memory/test_environment_heal.py
E     tests/ops/memory/test_governance_handoff.py
E     tests/ops/memory/test_handoff_schemas.py
E     tests/ops/memory/test_hook_envelope.py
E     tests/ops/memory/test_hook_relay.py
E     tests/ops/memory/test_hosted_hook_carrier.py
E     tests/ops/memory/test_hydration.py
E     tests/ops/memory/test_legacy_reconciliation.py
E     tests/ops/memory/test_mcp_instantiation.py
E     tests/ops/memory/test_mcp_surfaces.py
E     tests/ops/memory/test_namespace_context.py
E     tests/ops/memory/test_no_agent_lane_interposition.py
E     tests/ops/memory/test_no_local_memory_cognition.py
E     tests/ops/memory/test_receipt_contract.py
E     tests/ops/memory/test_receipts.py
E     tests/ops/memory/test_relay_continuation_supersession.py
E     tests/ops/memory/test_run_memory_mcp.py
E     tests/ops/memory/test_runtime_binding.py
E     tests/ops/memory/test_seal_artifact_provenance.py
E     tests/ops/memory/test_search_identity.py
E     tests/ops/memory/test_secret_isolation.py
E     tests/ops/memory/test_session_contracts.py
E     tests/ops/memory/test_session_handoff.py
E     tests/ops/memory/test_session_state.py
E     tests/ops/memory/test_store_compat.py
E     tests/ops/memory/test_surface_identity_bootstrap.py
E     tests/ops/memory/test_transport_boundary.py
E     tests/ops/memory/test_venv_ready.py
E     tests/test_canonical_identity_projection.py
E     tests/test_coding_projection.py
E     tests/test_extract_bundle_data.py
E     tests/test_operating_plane_v2_projection.py
E   assert not ['environment/agents/adapters/manus/tests/test_capability_derivation.py', 'environment/agents/adapters/manus/tests/tes...dapters/manus/tests/test_memory_authority.py', 'environment/agents/adapters/manus/tests/test_memory_lifecycle.py', ...]
=========================== short test summary info ============================
FAILED tests/ops/scripts/test_pr_ci_test_coverage.py::test_every_collected_test_file_runs_on_pull_requests_or_is_pinned
1 failed, 20 passed in 1.01s
```

The 67 named files are exactly the four root files plus the 63 uncovered files under the two
directories.

### Proof of the conditions on `92d7ed71` (each a temporary edit, then restored)

| edit | result |
|---|---|
| none (as above) | 1 failed (the guard, naming the 67), 20 passed |
| the six paths added to `REPO_TEST_FAST_PATHS` | 21 passed |
| only the four root files added | 1 failed: the guard names 63 (the two directories' files) |
| six wired, AMENDMENT 1's baseline kept (not shrunk) | `test_baseline_records_when_and_where_it_was_taken`, `test_baseline_only_shrinks`, `test_baseline_has_no_stale_entry` fail |
| six wired, `environment/agents/adapters/manus/tests/test_tools_binding.py` appended to the baseline | `test_baseline_only_shrinks` (added entry and `NEVER_PINNED_DIRS`) and `test_baseline_has_no_stale_entry` fail |
| six wired, `main_sha` set back to `68dea6ec…` | `test_baseline_records_when_and_where_it_was_taken` fails |

Ruff check and format: clean. Core Semgrep python rules: NOT RUN for this amendment (the change adds
no call; AMENDMENT 2's module gave 0 results).

### MEASUREMENT: the fast lane with the six paths, CI invocation, on `92d7ed71`

Tree: `92d7ed71` unmodified (this branch changes docs only), 4 CPUs, `-n auto` = 4 workers. Command
(`Repo.mk` `repo-test-fast` recipe, with the six paths spelled out):

```bash
TESTING=true PYTHONPATH="$PWD" .venv/bin/python -m pytest \
  tests/ops/autonomy tests/ops/scripts ops/skill_routing/tests environment/agents/adapters/cursor/tests \
  tests/test_coding_projection.py tests/test_canonical_identity_projection.py \
  tests/test_extract_bundle_data.py tests/test_operating_plane_v2_projection.py \
  tests/ops/memory environment/agents/adapters/manus/tests \
  -n auto --dist=loadgroup --timeout=300 --tb=short -q -p no:cacheprovider \
  --cov=. --cov-report=term --cov-fail-under=55
```

```text
TOTAL                    84960  24619    71%
Required test coverage of 55% reached. Total coverage: 71.02%
5675 passed, 2 skipped, 110 subtests passed in 211.49s (0:03:31)
exit 0, wall 213 s
```

| source | passed | wall | coverage |
|---|---|---|---|
| this measurement (six paths, `92d7ed71`) | 5675 (2 skipped) | 211 s (pytest), 213 s (wall) | 71.02% |
| lane-a (as relayed by the CTO, `92d7ed71`) | 5675 | 222 s | 71.02% |
| memory campaign (as relayed) | 5579 | 335 s | 70% |

lane-a's figures reproduce exactly (time within run-to-run noise). The memory campaign's do **not**:
5579 vs 5675 passed (96 fewer) and 335 s vs 211 s. Its tree, path set and worker count are UNKNOWN
to this auditor, so the difference is not attributed. The guard module and the baseline above are
not part of this run (they are not on `92d7ed71`); with them added the run gains the guard's 21 tests.

### DONE (amended)

- At the builder's head all 21 tests pass, with the six paths in `REPO_TEST_FAST_PATHS` and the
  baseline byte-identical to the block above or shrunk from it (never grown). `make test-fast` stays
  BOUNDED and green at `--cov-fail-under=55`.
- The auditor re-audits the builder's PR at its exact head.
