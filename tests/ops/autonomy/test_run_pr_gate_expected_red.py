"""A3b SPEC §2.4 / CA-Q3 Q3: the local gate's expected-red branch.

``_gate_expected_red`` is lifted out of ``ops/scripts/run_pr_gate.sh`` and run by bash. The
contribution decision and the scoped suite runner are stand-ins (their own behaviour is tested
elsewhere); the per-file runs are REAL pytest on real files, because "a contributed criterion
fails, it is not broken" is exactly what this branch must tell apart.

Expected-red holds only for an admitted auditor contribution whose every file fails (exit 1)
and whose removal leaves the run green. Anything else fails the stage as before.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GATE = ROOT / "ops" / "scripts" / "run_pr_gate.sh"

FAILING = "def test_defect():\n    assert 1 + 1 == 3\n"
PASSING = "def test_fine():\n    assert True\n"
BROKEN = "def test_broken(:\n"


def _function(name: str) -> str:
    text = GATE.read_text(encoding="utf-8")
    match = re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", text, re.M | re.S)
    assert match, name
    return match.group(0)


def _run(
    tmp_path: Path,
    *,
    decision_rc: int = 0,
    contributed: dict[str, str] | None = None,
    rest_rc: int = 0,
    addopts: str | None = None,
) -> dict:
    ws = tmp_path / "ws"
    (ws / "tests").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "lane", str(ws)], check=True)
    for path, body in (contributed or {}).items():
        (ws / path).parent.mkdir(parents=True, exist_ok=True)
        (ws / path).write_text(body, encoding="utf-8")
    gov = tmp_path / "gov"
    (gov / "ops" / "autonomy").mkdir(parents=True)
    calls = tmp_path / "calls.txt"
    (gov / "ops" / "autonomy" / "first_publication_gate.py").write_text(
        "import json, sys\n"
        f"open({str(calls)!r}, 'a').write('decision ' + ' '.join(sys.argv[1:]) + '\\n')\n"
        f"print(json.dumps({{'admitted': {decision_rc == 0}, "
        f"'contributed': {sorted(contributed or {})!r}}}))\n"
        f"sys.exit({decision_rc})\n",
        encoding="utf-8",
    )
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "run_python_test_suites.py").write_text(
        "import sys\n"
        f"open({str(calls)!r}, 'a').write('suite ' + ' '.join(sys.argv[1:]) + '\\n')\n"
        f"sys.exit({rest_rc} if any(a.startswith('--ignore=') for a in sys.argv) else 1)\n",
        encoding="utf-8",
    )
    changed = tmp_path / "changed.txt"
    changed.write_text("tests/x.py\n", encoding="utf-8")
    marker = tmp_path / "expected-red.json"
    script = "\n".join(
        [
            "set -euo pipefail",
            _function("_gate_expected_red"),
            f'WS="{ws}"; GOV_ROOT="{gov}"; SCRIPT_DIR="{scripts}"',
            f'_pytest_py="{sys.executable}"; changed_file="{changed}"',
            f'_EXPECTED_RED="{marker}"',
            "_pytest_repo_root_args=(); pytest_args=(--tb=short -q)",
            "if _gate_expected_red; then echo RC=0; else echo RC=1; fi",
        ]
    )
    proc = subprocess.run(
        ["bash", "-c", script],
        cwd=ws,
        env={**os.environ, **({"PYTEST_ADDOPTS": addopts} if addopts is not None else {})},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    return {
        "ok": "RC=0" in proc.stdout,
        "out": proc.stdout + proc.stderr,
        "marker": json.loads(marker.read_text()) if marker.exists() else None,
        "calls": calls.read_text().splitlines() if calls.exists() else [],
    }


def test_an_admitted_failing_criterion_is_expected_red(tmp_path: Path) -> None:
    result = _run(tmp_path, contributed={"tests/test_audit.py": FAILING})
    assert result["ok"], result["out"]
    assert "EXPECTED-RED: tests/test_audit.py" in result["out"]
    assert "implementation REJECTED" in result["out"]
    assert result["marker"]["contributed"] == ["tests/test_audit.py"]
    assert any("--ignore=tests/test_audit.py" in c for c in result["calls"])


def test_an_inherited_addopts_selection_never_joins_the_per_file_run(tmp_path: Path) -> None:
    """CIR-L9: Core's pr-test-scope sets PYTEST_ADDOPTS to an argsfile naming every
    selected repository test file by absolute path. Inherited by the per-file run,
    those files ran with the contributed one and decided its exit code (a broken
    one here makes it 2; in CI, the whole selection ran and timed out)."""
    other = tmp_path / "elsewhere" / "test_other.py"
    other.parent.mkdir()
    other.write_text(BROKEN, encoding="utf-8")
    result = _run(tmp_path, contributed={"tests/test_audit.py": FAILING}, addopts=str(other))
    assert result["ok"], result["out"]
    assert "EXPECTED-RED: tests/test_audit.py" in result["out"]


def test_a_session_without_a_receipt_is_not_expected_red(tmp_path: Path) -> None:
    result = _run(tmp_path, decision_rc=3, contributed={"tests/test_audit.py": FAILING})
    assert not result["ok"] and result["marker"] is None


def test_a_contribution_the_decision_refuses_is_not_expected_red(tmp_path: Path) -> None:
    result = _run(tmp_path, decision_rc=1, contributed={"tests/test_audit.py": FAILING})
    assert not result["ok"] and result["marker"] is None


def test_a_broken_contributed_file_is_not_a_criterion(tmp_path: Path) -> None:
    result = _run(tmp_path, contributed={"tests/test_audit.py": BROKEN})
    assert not result["ok"] and result["marker"] is None
    assert "not a failing criterion" in result["out"]


def test_a_contributed_file_that_passes_cannot_explain_the_red(tmp_path: Path) -> None:
    result = _run(tmp_path, contributed={"tests/test_audit.py": PASSING})
    assert not result["ok"] and result["marker"] is None


def test_a_failure_outside_the_contribution_keeps_the_stage_red(tmp_path: Path) -> None:
    result = _run(tmp_path, contributed={"tests/test_audit.py": FAILING}, rest_rc=1)
    assert not result["ok"] and result["marker"] is None
    assert "still fails without the contributed files" in result["out"]


def test_no_contributed_file_is_not_expected_red(tmp_path: Path) -> None:
    result = _run(tmp_path, contributed={})
    assert not result["ok"] and result["marker"] is None


def test_expected_red_writes_no_pass_receipt_and_no_latch() -> None:
    # Structural: the end-of-gate block runs before any PASS receipt is written, removes
    # the receipt and the failure latch, and exits without calling _gate_write_receipt.
    text = GATE.read_text(encoding="utf-8")
    block = text[text.index('if [[ -f "$_EXPECTED_RED" ]]; then') :]
    block = block[: block.index("\nfi\n")]
    assert 'rm -f "$_GATE_RECEIPT" "$_GATE_FAILURE"' in block
    assert "_gate_write_receipt" not in block and "exit 0" in block
    assert text.index('if [[ -f "$_EXPECTED_RED" ]]; then') < text.rindex(
        "_gate_write_receipt pass"
    )
    assert 'rm -f "$_EXPECTED_RED"' in text  # a stale marker never carries over
