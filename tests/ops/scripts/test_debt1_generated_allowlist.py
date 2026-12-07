"""Lane DEBT-1: the generated-allowlist validator knows a prefix another generator owns.

Witness: session_debt finding ``generated-allowlist-decisions-readme-drift`` (coding agent v0,
lane PR-G, #1560): ``validate_generated_allowlist.py`` failed on main because
``docs/decisions/README.md`` is in GENERATED_PATH_PREFIXES (for the merge driver and the
overlap exemption) but is written by ``validate_adr_identity.py``, not by the
sync-generated-artifacts writer whose ``output_prefixes`` the validator compared against.

``GENERATED_ELSEWHERE`` names that path and its generator; the validator accepts it only when
that generator's check proves the committed file current, and still fails every other
undeclared prefix.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "ops" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import sync_generated_artifacts as sga  # noqa: E402
import validate_generated_allowlist as allowlist  # noqa: E402

README = "docs/decisions/README.md"


def test_the_validator_passes_on_the_repository() -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "validate_generated_allowlist.py"), "--no-sync"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_the_readme_is_declared_with_its_own_generator() -> None:
    assert README in sga.GENERATED_PATH_PREFIXES
    assert sga.GENERATED_ELSEWHERE[README] == ("ops/scripts/validate_adr_identity.py",)
    assert allowlist.check_contract_prefixes(REPO_ROOT) == []
    assert allowlist.check_generated_elsewhere(REPO_ROOT) == []


def test_without_the_declaration_the_readme_drift_is_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The state on origin/main before this lane.
    monkeypatch.setattr(allowlist, "GENERATED_ELSEWHERE", {})
    (error,) = allowlist.check_contract_prefixes(REPO_ROOT)
    assert repr(README) in error and "not declared" in error


def test_any_other_undeclared_prefix_still_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        allowlist, "GENERATED_PATH_PREFIXES", (*sga.GENERATED_PATH_PREFIXES, "ops/new/output.json")
    )
    (error,) = allowlist.check_contract_prefixes(REPO_ROOT)
    assert "'ops/new/output.json'" in error


def test_a_declared_path_outside_the_prefix_list_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        allowlist,
        "GENERATED_ELSEWHERE",
        {**sga.GENERATED_ELSEWHERE, "docs/other.md": ("ops/scripts/validate_adr_identity.py",)},
    )
    assert any(
        "not in GENERATED_PATH_PREFIXES" in e for e in allowlist.check_contract_prefixes(REPO_ROOT)
    )


def test_a_path_with_two_generators_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        allowlist,
        "GENERATED_ELSEWHERE",
        {**sga.GENERATED_ELSEWHERE, "commands/COMMANDS_MANIFEST.yaml": ("x.py",)},
    )
    assert any("one generator" in e for e in allowlist.check_contract_prefixes(REPO_ROOT))


def test_a_stale_readme_fails(tmp_path: Path) -> None:
    import validate_adr_identity as adr

    root = tmp_path / "repo"
    generator = root / "ops" / "scripts" / "validate_adr_identity.py"
    generator.parent.mkdir(parents=True)
    generator.write_bytes((SCRIPTS / "validate_adr_identity.py").read_bytes())
    for directory in adr.SCAN_DIRS:
        source = REPO_ROOT / directory
        if not source.is_dir():
            continue
        (root / directory).mkdir(parents=True, exist_ok=True)
        for path in source.iterdir():
            if path.is_file():
                (root / directory / path.name).write_bytes(path.read_bytes())
    assert allowlist.check_generated_elsewhere(root) == []
    readme = root / README
    text = readme.read_text(encoding="utf-8")
    readme.write_text(text.replace("| Number |", "| Num |", 1), encoding="utf-8")
    (error,) = allowlist.check_generated_elsewhere(root)
    assert repr(README) in error and "not current" in error


def test_a_missing_generator_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(allowlist, "GENERATED_ELSEWHERE", {README: ("ops/scripts/absent.py",)})
    (error,) = allowlist.check_generated_elsewhere(REPO_ROOT)
    assert "does not exist" in error
