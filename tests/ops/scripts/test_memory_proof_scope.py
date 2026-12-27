"""The memory lifecycle proof runs when a change touches what it covers, and nightly."""

from __future__ import annotations

import ast
import fnmatch
import importlib.util
import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "memory_proof_scope.py"
WORKFLOW = yaml.safe_load(
    (ROOT / ".github" / "workflows" / "memory-cross-repo.yml").read_text(encoding="utf-8")
)
SPEC = importlib.util.spec_from_file_location("memory_proof_scope", SCRIPT)
assert SPEC and SPEC.loader
scope = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scope)

PYPROJECT = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
LOCK = (ROOT / "uv.lock").read_text(encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / ".git" / "output"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / ".git" / "summary"))
    git(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path, {"pyproject.toml": PYPROJECT, "uv.lock": LOCK, "README.md": "x\n"})
    return tmp_path


def git(repo: Path, *arguments: str) -> str:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
    command = ["git", *identity, *arguments]
    done = subprocess.run(command, cwd=repo, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def commit(repo: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "c")


def decision(repo: Path, base: str = "HEAD^1") -> str:
    output = repo / ".git" / "output"
    output.unlink(missing_ok=True)
    assert scope.main([base]) == 0
    return output.read_text().strip()


def replaced(text: str, old: str, new: str) -> str:
    assert old in text, f"{old!r} is no longer there; the case would change nothing"
    return text.replace(old, new)


def test_memory_code_runs_it_and_other_code_does_not(repo: Path) -> None:
    for name in ("ops/memory/cli.py", "ops/scripts/lib/session_git_excludes.sh", ".python-version"):
        commit(repo, {name: "x = 1\n"})
        assert decision(repo) == "run=true", name
    commit(repo, {"ops/autonomy/merge_gate.py": "x = 1\n", "docs/memory.md": "x\n"})
    assert decision(repo) == "run=false"


def test_removing_or_moving_covered_code_runs_it(repo: Path) -> None:
    commit(repo, {"ops/memory/old.py": "x = 1\n"})
    (repo / "elsewhere").mkdir()
    git(repo, "mv", "ops/memory/old.py", "elsewhere/new.py")
    commit(repo, {})
    assert decision(repo) == "run=true"


def test_the_lock_counts_only_by_its_memory_pins(repo: Path) -> None:
    lock = scope.locked(LOCK)
    assert {"l9-graphite-memory", "pydantic", "psycopg2-binary"} <= set(lock)
    assert "ruff" not in lock
    entry = 'name = "{}"\nversion = "{}"'
    ruff = next(p for p in scope.tomllib.loads(LOCK)["package"] if p["name"] == "ruff")
    old = entry.format("ruff", ruff["version"])
    commit(repo, {"uv.lock": replaced(LOCK, old, entry.format("ruff", "99.0.0"))})
    assert decision(repo) == "run=false"
    old = entry.format("pydantic", lock["pydantic"]["version"])
    commit(repo, {"uv.lock": replaced(LOCK, old, entry.format("pydantic", "99.0.0"))})
    assert decision(repo) == "run=true"


def test_pyproject_counts_only_by_its_memory_pin(repo: Path) -> None:
    commit(repo, {"pyproject.toml": PYPROJECT + "\n[tool.unrelated]\nx = 1\n"})
    assert decision(repo) == "run=false"
    pin = next(line for line in PYPROJECT.splitlines() if "l9-graphite-memory==" in line)
    commit(repo, {"pyproject.toml": replaced(PYPROJECT, pin, '    "l9-graphite-memory==0.0.1",')})
    assert decision(repo) == "run=true"


def test_a_change_it_cannot_determine_runs_it(repo: Path) -> None:
    assert decision(repo, "0" * 40) == "run=true"
    commit(repo, {"uv.lock": "not toml ["})
    assert decision(repo) == "run=true"


def _imports(path: Path) -> set[Path]:
    """The repository files *path* imports, directly."""
    package = path.relative_to(ROOT).parent.parts
    names: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else ()
            module = ".".join([*base, *filter(None, [node.module])])
            names += [module, *(f"{module}.{alias.name}" for alias in node.names)]
    found = set()
    for name in names:
        parts = name.split(".")
        for end in range(1, len(parts) + 1):
            target = ROOT.joinpath(*parts[:end])
            for candidate in (target.with_suffix(".py"), target / "__init__.py"):
                if candidate.is_file():
                    found.add(candidate)
    return found


#: Named by the proof's modules and not covered, with the reason.
NOT_READ = {
    "CANONICAL_LAW.md": "a marker: only its presence says where the repository root is",
    "ops/autonomy/cto_campaign.py": "a command name: the session hook looks for it in a Bash command, never opens it",
}


def _named_files(path: Path, tracked: dict[str, list[str]]) -> set[str]:
    """The tracked files a string literal of *path* names, by whole path or by tail."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        tail = node.value.lstrip("/")
        if "." in tail and not any(character.isspace() for character in tail):
            names = tracked.get(tail.rsplit("/", 1)[-1], [])
            matches = [n for n in names if n == tail or n.endswith(f"/{tail}")]
            if len(matches) == 1:
                found.add(matches[0])
    return found


def test_every_module_the_proof_imports_and_file_it_names_is_covered() -> None:
    todo = [
        ROOT / "tests/ops/memory/test_cross_repo_lifecycle.py",
        ROOT / "tests/ops/memory/conftest.py",
        ROOT / "conftest.py",
        ROOT / "ops/memory/diagnostics.py",
    ]
    seen: set[Path] = set()
    while todo:
        path = todo.pop()
        if path not in seen:
            seen.add(path)
            todo += _imports(path)
    names = {str(path.relative_to(ROOT)) for path in seen}
    assert len(names) > 20, "the derivation found nearly nothing; it is broken"
    tracked: dict[str, list[str]] = {}
    for name in git(ROOT, "ls-files").splitlines():
        tracked.setdefault(name.rsplit("/", 1)[-1], []).append(name)
    # The root conftest.py names the test files it ignores, which it does not read.
    data = set().union(*(_named_files(p, tracked) for p in seen - {ROOT / "conftest.py"}))
    assert "environment/agents/agent_registry.yaml" in data
    names |= data - set(scope.PINS) - set(NOT_READ)
    missing = [
        n for n in sorted(names) if not any(fnmatch.fnmatchcase(n, p) for p in scope.COVERED)
    ]
    assert not missing, f"add to COVERED in ops/scripts/memory_proof_scope.py: {missing}"
    for pattern in scope.COVERED:
        assert git(ROOT, "ls-files", "--", pattern), f"{pattern} matches no file"


def _decide(repo: Path, **event: str) -> str:
    (step,) = [s for s in WORKFLOW["jobs"]["scope"]["steps"] if s.get("id") == "scope"]
    output = repo / ".git" / "step-output"
    environment = {
        "PATH": os.environ["PATH"],
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(repo / ".git" / "step-summary"),
        "BEFORE": "",
        **event,
    }
    output.unlink(missing_ok=True)
    subprocess.run(["bash", "-c", step["run"]], cwd=repo, env=environment, check=True)
    return output.read_text().strip()


def test_the_workflow_runs_it_nightly_and_compares_a_push_with_the_previous_tip(
    repo: Path,
) -> None:
    assert WORKFLOW[True]["schedule"]
    script = {"ops/scripts/memory_proof_scope.py": SCRIPT.read_text(encoding="utf-8")}
    commit(repo, script)
    before = git(repo, "rev-parse", "HEAD")
    commit(repo, {"ops/memory/cli.py": "x = 1\n"})
    commit(repo, {"README.md": "y\n"})
    assert _decide(repo, EVENT_NAME="pull_request") == "run=false"
    # Two commits pushed at once: the first one is the memory change.
    assert _decide(repo, EVENT_NAME="push", BEFORE=before) == "run=true"
    for event in ("schedule", "workflow_dispatch"):
        assert _decide(repo, EVENT_NAME=event) == "run=true"


def test_only_a_decided_no_skips_the_proof() -> None:
    proof = WORKFLOW["jobs"]["proof"]
    assert proof["needs"] == "scope"
    assert proof["if"] == "${{ !cancelled() && needs.scope.outputs.run != 'false' }}"


def test_a_later_push_never_cancels_the_proof_of_an_earlier_one() -> None:
    """The later one may touch nothing the proof covers, and then proves nothing."""
    concurrency = WORKFLOW["concurrency"]
    assert concurrency["group"].endswith("${{ github.event.pull_request.number || github.run_id }}")
    assert concurrency["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"
