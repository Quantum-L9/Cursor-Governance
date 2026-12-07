"""#863: the plan pipeline refused inputs staged in the session scratchpad.

Inputs (plan JSON, plan markdown, receipts, GAR runs) may be read from the
system temp dir and from ``$CLAUDE_SCRATCHPAD``. Writes stay confined to the
working directory and the canonical plans store.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "skills" / "l9-plan-simple" / "scripts"


def _load(name: str):
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(f"plan_simple_{name}", SCRIPTS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def layout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    dirs = {name: tmp_path / name for name in ("cwd", "systmp", "scratch", "elsewhere")}
    for path in dirs.values():
        path.mkdir()
    monkeypatch.chdir(dirs["cwd"])
    monkeypatch.setattr(tempfile, "tempdir", str(dirs["systmp"]))
    monkeypatch.delenv("CLAUDE_SCRATCHPAD", raising=False)
    monkeypatch.setenv("L9_PLANS_STORE", str(tmp_path / "store"))
    return dirs


def test_input_in_the_system_temp_dir_is_readable(layout) -> None:
    paths = _load("paths")
    target = layout["systmp"] / "plan.json"
    assert paths.safe_cli_input_path(target) == target.resolve()


def test_input_in_the_claude_scratchpad_is_readable(layout, monkeypatch) -> None:
    paths = _load("paths")
    monkeypatch.setenv("CLAUDE_SCRATCHPAD", str(layout["scratch"]))
    target = layout["scratch"] / "plan.json"
    assert paths.safe_cli_input_path(target) == target.resolve()


def test_input_outside_every_root_is_still_refused(layout, monkeypatch) -> None:
    paths = _load("paths")
    monkeypatch.setenv("CLAUDE_SCRATCHPAD", str(layout["scratch"]))
    with pytest.raises(SystemExit, match="escapes"):
        paths.safe_cli_input_path(layout["elsewhere"] / "plan.json")


def test_write_confinement_is_unchanged(layout, monkeypatch) -> None:
    paths = _load("paths")
    monkeypatch.setenv("CLAUDE_SCRATCHPAD", str(layout["scratch"]))
    for root in ("systmp", "scratch"):
        with pytest.raises(SystemExit, match="escapes"):
            paths.safe_cli_path(layout[root] / "out.md")
    assert paths.safe_cli_path("out.md") == (layout["cwd"] / "out.md").resolve()


def test_receipt_validator_reads_a_scratchpad_receipt(layout, monkeypatch, capsys) -> None:
    """The CLI reaches the receipt check instead of refusing the path."""
    monkeypatch.setenv("CLAUDE_SCRATCHPAD", str(layout["scratch"]))
    receipt = layout["scratch"] / "plan.section-receipt.json"
    receipt.write_text("{}", encoding="utf-8")
    validator = _load("validate_plan_section_receipt")

    rc = validator.main([str(receipt)])

    out = capsys.readouterr().out
    assert f"FAIL: {receipt.resolve()}" in out or f"PASS: {receipt.resolve()}" in out
    assert rc in (0, 1)


def test_section_receipt_generator_writes_only_inside_cwd(layout, monkeypatch) -> None:
    monkeypatch.setenv("CLAUDE_SCRATCHPAD", str(layout["scratch"]))
    generator = _load("generate_plan_section_receipt")
    (layout["scratch"] / "plan.json").write_text("{}", encoding="utf-8")
    (layout["scratch"] / "plan.md").write_text("", encoding="utf-8")
    # Inputs pass; the refusal names the output, whose confinement is unchanged.
    with pytest.raises(SystemExit, match=r"escapes.*receipt\.json"):
        generator.main(
            [
                "--plan-json",
                str(layout["scratch"] / "plan.json"),
                "--plan-md",
                str(layout["scratch"] / "plan.md"),
                "--out",
                str(layout["scratch"] / "receipt.json"),
            ]
        )
