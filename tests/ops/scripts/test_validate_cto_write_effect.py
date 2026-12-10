"""validate_cto_write_effect.py: the CTO_NO_CODE_BY_EFFECT_V1 invariant (#1610, GATE-FX)."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "scripts"))

import validate_cto_write_effect as validator  # noqa: E402


def _copy(tmp_path: Path) -> Path:
    root = tmp_path / "checkout"
    (root / "ops" / "autonomy").mkdir(parents=True)
    shutil.copy(REPO_ROOT / validator.GATE_REL, root / validator.GATE_REL)
    shutil.copy(REPO_ROOT / validator.INVARIANTS_REL, root / validator.INVARIANTS_REL)
    return root


def test_this_checkout_passes() -> None:
    assert validator.defects(REPO_ROOT) == []
    assert validator.main(["--root", str(REPO_ROOT)]) == 0


def test_a_missing_invariant_section_fails(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    path = root / validator.INVARIANTS_REL
    path.write_text(path.read_text().replace(validator.MARKER, ""), encoding="utf-8")
    assert any("invariant section" in d for d in validator.defects(root))


def test_a_bash_branch_that_stops_judging_effect_fails(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    path = root / validator.GATE_REL
    text = path.read_text(encoding="utf-8")
    needle = "out_of_scope = cto_bash_write_decision("
    assert needle in text
    path.write_text(text.replace(needle, "out_of_scope = (lambda *a: None)("), encoding="utf-8")
    assert any("write targets" in d for d in validator.defects(root))


def test_a_missing_seam_fails(tmp_path: Path) -> None:
    root = _copy(tmp_path)
    path = root / validator.GATE_REL
    text = path.read_text(encoding="utf-8").replace("def is_allowed_write(", "def _hidden(")
    path.write_text(text, encoding="utf-8")
    assert any("is_allowed_write() is missing" in d for d in validator.defects(root))
