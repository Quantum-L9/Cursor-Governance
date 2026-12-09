"""PE-COMPILER (FACTORY-RELIABILITY-01) findings (a)-(c) in the architecture compiler.

(a) A section's bulleted write paths compiled as ``read_only``: a bullet that is
    only a path carries no normative signal, so its file seam was informational,
    never joined the section's task, and the task fell back to an inspection.
(b) Validations were capped at 6: the source's own commands were padded with
    repository-native ones and the list was then truncated.
(c) ``_PATH_RE`` missed root dotfiles (``.gitignore``) and ``lstrip("./")``
    stripped characters, not a prefix, so ``.github/x.yml`` became ``github/x.yml``.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pytest
import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ARCH = _load(
    "compile_architecture_intent_findings_test", PE_ROOT / "scripts/compile_architecture_intent.py"
)
from compiler import architecture_extractor, architecture_to_campaign  # noqa: E402

TARGET = "Quantum-L9/LLM-Router"
COMMANDS = [f"pytest tests/test_{name}.py" for name in "abcdefgh"]

BULLETED = """# Router workflow hardening for Quantum-L9/LLM-Router

## Workflow hardening

The workflow MUST pin every action to a full commit sha.

- `.github/workflows/ci.yml`
- `.gitignore`
- `src/router/core.py`
"""

EIGHT_VALIDATIONS = (
    """# Router validation for Quantum-L9/LLM-Router

## Router core

The router MUST reject an unpinned provider in src/router/core.py.

```
"""
    + "\n".join(COMMANDS)
    + """
```
"""
)


def _compile(tmp: Path, text: str, checkout: Path | None = None) -> dict[str, Any]:
    intent = tmp / "architecture.md"
    intent.write_text(text, encoding="utf-8")
    receipt = ARCH.compile_architecture_intent(
        intent,
        target=TARGET,
        admission=ARCH.ArchitectureAdmission.CLASSIFIED,
        repo_root=None,
        target_checkout=checkout,
        cache_root=tmp / "primed",
        extractor_name="deterministic",
        stamp="2026-12-08T00:00:00+00:00",
    )
    return yaml.safe_load(Path(receipt["campaign_source"]).read_text(encoding="utf-8"))


def _work_task(source: dict[str, Any]) -> dict[str, Any]:
    tasks = [task for task in source["tasks"] if task.get("input_evidence_ids") == []]
    assert len(tasks) == 1, [task["id"] for task in source["tasks"]]
    return tasks[0]


# --- (a) bulleted write paths are write paths --------------------------------------


def test_bulleted_write_paths_compile_as_a_writing_task() -> None:
    with TemporaryDirectory() as raw:
        task = _work_task(_compile(Path(raw), BULLETED))
    assert task["execution_kind"] == "repo_local"
    assert task["authorization_ceiling"]["local_write"] is True
    assert set(task["paths"]) == {".github/workflows/ci.yml", ".gitignore", "src/router/core.py"}


# --- (c) root dotfiles survive compilation unchanged ---------------------------------


def test_dotfile_write_paths_survive_compilation_unchanged() -> None:
    with TemporaryDirectory() as raw:
        task = _work_task(_compile(Path(raw), BULLETED))
    assert ".github/workflows/ci.yml" in task["paths"]
    assert ".gitignore" in task["paths"]
    assert "github/workflows/ci.yml" not in task["paths"]
    assert "gitignore" not in task["paths"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Edit `.gitignore` here.", [".gitignore"]),
        ("Pin `.github/workflows/ci.yml` now.", [".github/workflows/ci.yml"]),
        ("Pin .github/workflows/ci.yml now.", [".github/workflows/ci.yml"]),
        (
            "See `.env.example` and `.pre-commit-config.yaml`.",
            [".env.example", ".pre-commit-config.yaml"],
        ),
        ("Version 1.2 ships e.g. in .NET land.", []),
    ],
)
def test_the_path_extractor_keeps_root_dotfiles(text: str, expected: list[str]) -> None:
    assert sorted(architecture_extractor.extract_paths(text)) == sorted(expected)


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        (".github/x.yml", ".github/x.yml"),
        ("./.github/x.yml", ".github/x.yml"),
        (".gitignore", ".gitignore"),
        ("././src/a.py", "src/a.py"),
        ("  src/a.py ", "src/a.py"),
        ("./", ""),
    ],
)
def test_path_cleaning_strips_a_prefix_not_characters(raw: str, clean: str) -> None:
    assert architecture_to_campaign.clean_path(raw) == clean


# --- (b) every validation the source states, no padding, no truncation --------------


def _commands(task: dict[str, Any]) -> list[str]:
    return [entry.get("command") for entry in task["validation"] if entry.get("command")]


def test_more_than_six_validations_compile_without_truncation() -> None:
    with TemporaryDirectory() as raw:
        task = _work_task(_compile(Path(raw), EIGHT_VALIDATIONS))
    assert _commands(task) == COMMANDS


def test_source_validations_are_not_padded_with_repository_native_commands() -> None:
    with TemporaryDirectory() as raw:
        checkout = Path(raw) / "repo"
        (checkout / "src").mkdir(parents=True)
        (checkout / "package.json").write_text(
            json.dumps({"scripts": {"test": "vitest run", "lint": "eslint src/"}}),
            encoding="utf-8",
        )
        task = _work_task(_compile(Path(raw), EIGHT_VALIDATIONS, checkout))
    assert _commands(task) == COMMANDS
    assert "npm test" not in _commands(task)
