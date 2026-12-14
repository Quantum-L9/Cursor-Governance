"""The consolidated lint hook is in the catalog and runs on the make pr path."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "run_precommit_lint.sh"
RUFF = ROOT / ".venv" / "bin" / "ruff"


def _config() -> dict:
    return yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8"))


def _hook(hook_id: str) -> dict:
    for repo in _config()["repos"]:
        for hook in repo.get("hooks", []):
            if hook.get("id") == hook_id:
                return hook
    raise AssertionError(f"missing hook {hook_id}")


def test_lint_pipeline_is_an_always_run_catalog_hook() -> None:
    hook = _hook("lint-pipeline")
    assert hook["entry"] == "bash ops/scripts/run_precommit_lint.sh"
    assert hook["pass_filenames"] is False
    assert hook["always_run"] is True
    text = SCRIPT.read_text(encoding="utf-8")
    assert "ruff check" in text or '"$RUFF" check' in text
    assert "format --check" in text
    assert "biome ci" in text or '"$BIOME" ci' in text
    assert "actionlint" in text
    assert "--fix" not in text


def test_make_pr_gate_invokes_the_precommit_catalog() -> None:
    gate = (ROOT / "ops" / "scripts" / "run_pr_gate.sh").read_text(encoding="utf-8")
    runner = (ROOT / "ops" / "scripts" / "run_pr_precommit.sh").read_text(encoding="utf-8")
    assert "run_pr_precommit.sh" in gate
    assert 'pre-commit run --config "$GOV_PRECOMMIT_CONFIG" --files' in runner
    assert "lint-pipeline" not in runner.split("_CORPUS_SKIP=", 1)[1].split("\n", 1)[0]


def _git_repo(path: Path) -> None:
    subprocess.run(["git", "init"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.name", "test"], cwd=path, check=True)


def _run_lint(cwd: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PATH"] = f"{ROOT / '.venv' / 'bin'}:{env.get('PATH', '')}"
    return subprocess.run(
        ["bash", str(SCRIPT)],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def test_lint_pipeline_passes_on_a_clean_tree(tmp_path: Path) -> None:
    _git_repo(tmp_path)
    (tmp_path / "ok.py").write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "ok.py"], cwd=tmp_path, check=True, capture_output=True)
    proc = _run_lint(tmp_path)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "OK: lint pipeline clean" in proc.stdout


def test_lint_pipeline_fails_on_ruff_check(tmp_path: Path) -> None:
    _git_repo(tmp_path)
    (tmp_path / "bad.py").write_text("import os\n", encoding="utf-8")
    subprocess.run(["git", "add", "bad.py"], cwd=tmp_path, check=True, capture_output=True)
    proc = _run_lint(tmp_path)
    assert proc.returncode != 0, proc.stdout + proc.stderr
    assert "FAIL: ruff check" in proc.stderr


def test_lint_pipeline_fails_on_ruff_format(tmp_path: Path) -> None:
    assert RUFF.is_file()
    _git_repo(tmp_path)
    (tmp_path / "fmt.py").write_text("VALUE=1\n", encoding="utf-8")
    subprocess.run(["git", "add", "fmt.py"], cwd=tmp_path, check=True, capture_output=True)
    proc = _run_lint(tmp_path)
    assert proc.returncode != 0, proc.stdout + proc.stderr
    assert "FAIL: ruff format --check" in proc.stderr


def test_lint_pipeline_fails_on_actionlint(tmp_path: Path) -> None:
    _git_repo(tmp_path)
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "bad.yml").write_text(
        "name: bad\non: [\n",
        encoding="utf-8",
    )
    subprocess.run(
        ["git", "add", ".github/workflows/bad.yml"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )
    proc = _run_lint(tmp_path)
    assert proc.returncode != 0, proc.stdout + proc.stderr
    assert "FAIL: actionlint" in proc.stderr or "FAIL: actionlint" in proc.stdout
