"""PIPAUDIT: `make pr`'s pip-audit step audits `requirements/*.lock` (cg-drain-12-16, DR17 item 5).

`run_pr_security.sh` `run_pip_audit` once audited only root lockfiles, so a repository whose locks
live in `requirements/*.lock` (Quantum-L9/gate_sdk) could not pass the gate. It now triggers on a
changed `requirements/*.lock` or `requirements/*.txt`, and when no root lockfile exists it passes
every `requirements/*.lock` to ONE pip-audit invocation as repeated `-r <file>`. The root order
(uv.lock, requirements.txt, requirements.lock, requirements-ci.txt) still wins.

These tests run the step itself against a throwaway workspace with fake `uv`, `uvx` and
`pip-audit` first on PATH. The fakes record their argv; the scanner's own behaviour is not under
test, only which files the gate hands it and how the gate reads its exit status.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SECURITY = ROOT / "ops" / "scripts" / "run_pr_security.sh"
PATTERNS = "uv.lock, requirements.txt, requirements.lock, requirements-ci.txt, requirements/*.lock"

FAKE = """#!{python}
import json, os, sys
name = os.path.basename(sys.argv[0])
args = sys.argv[1:]
with open(os.environ["FAKE_RECORD"], "a", encoding="utf-8") as fh:
    fh.write(json.dumps({{"tool": name, "argv": args}}) + "\\n")
if name == "uv" and "export" in args:
    out = args[args.index("-o") + 1]
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("idna==3.7\\n")
    sys.exit(0)
if "pip-audit" in args or name == "pip-audit":
    sys.exit(int(os.environ.get("FAKE_PIP_AUDIT_RC", "0")))
sys.exit(0)
"""


def _run(tmp_path: Path, files: dict[str, str], changed: list[str], rc: int = 0):
    ws = tmp_path / "ws"
    for rel, text in files.items():
        target = ws / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    ws.mkdir(exist_ok=True)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    for name in ("uv", "uvx", "pip-audit"):
        fake = bindir / name
        fake.write_text(FAKE.format(python=sys.executable), encoding="utf-8")
        fake.chmod(0o755)
    record = tmp_path / "record.jsonl"
    record.touch()
    changed_file = tmp_path / "changed.txt"
    changed_file.write_text("".join(f"{c}\n" for c in changed), encoding="utf-8")
    env = {
        **os.environ,
        "PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}",
        "PR_CHANGED_FILE": str(changed_file),
        "FAKE_RECORD": str(record),
        "FAKE_PIP_AUDIT_RC": str(rc),
        "PR_SECURITY_ADVISORY": "0",
    }
    proc = subprocess.run(  # noqa: S603
        ["bash", str(SECURITY), "--mode", "advisory", str(ws)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=600,
    )
    calls = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()]
    audits = [c["argv"] for c in calls if "pip-audit" in c["argv"] or c["tool"] == "pip-audit"]
    return proc, proc.stdout + proc.stderr, calls, audits


def _requirement_args(argv: list[str]) -> list[str]:
    return [argv[i + 1] for i, a in enumerate(argv) if a == "-r"]


def test_requirements_dir_locks_go_to_one_invocation(tmp_path: Path) -> None:
    proc, out, _, audits = _run(
        tmp_path,
        {"requirements/a.lock": "idna==3.7\n", "requirements/b.lock": "certifi==2024.7.4\n"},
        ["requirements/a.lock"],
    )
    assert len(audits) == 1, out
    assert _requirement_args(audits[0]) == ["requirements/a.lock", "requirements/b.lock"], audits
    assert "pip-audit: auditing requirements/a.lock requirements/b.lock" in out, out
    assert "PASS: pip-audit==" in out, out


def test_changed_requirements_dir_txt_triggers_the_audit(tmp_path: Path) -> None:
    _, out, _, audits = _run(
        tmp_path,
        {"requirements/a.lock": "idna==3.7\n", "requirements/dev.txt": "pytest\n"},
        ["requirements/dev.txt"],
    )
    assert len(audits) == 1, out
    assert _requirement_args(audits[0]) == ["requirements/a.lock"], audits


def test_root_uv_lock_still_wins(tmp_path: Path) -> None:
    _, out, calls, audits = _run(
        tmp_path,
        {"uv.lock": "version = 1\n", "requirements/a.lock": "idna==3.7\n"},
        ["requirements/a.lock"],
    )
    assert any(c["tool"] == "uv" and "export" in c["argv"] for c in calls), calls
    assert len(audits) == 1, out
    reqs = _requirement_args(audits[0])
    assert len(reqs) == 1 and "requirements/" not in reqs[0], audits
    assert "PASS: pip-audit==" in out, out


def test_no_lockfile_exits_2_and_names_the_patterns(tmp_path: Path) -> None:
    proc, out, _, audits = _run(
        tmp_path, {"pyproject.toml": "[project]\nname='x'\n"}, ["pyproject.toml"]
    )
    assert audits == [], audits
    ws = tmp_path / "ws"
    assert f"pip-audit: no supported lockfile in {ws} (looked for: {PATTERNS})" in out, out
    assert f"FAIL: pip-audit could not run (no supported lockfile: {PATTERNS})" in out, out
    assert proc.returncode == 1, out


def test_pip_audit_failure_fails_the_step(tmp_path: Path) -> None:
    proc, out, _, audits = _run(
        tmp_path,
        {"requirements/a.lock": "idna==3.6\n", "requirements/b.lock": "certifi==2024.7.4\n"},
        ["requirements/b.lock"],
        rc=1,
    )
    assert len(audits) == 1, out
    assert "FAIL: pip-audit found vulnerabilities" in out, out
    assert "PASS: pip-audit==" not in out, out
    assert proc.returncode == 1, out


def test_unrelated_change_does_not_trigger(tmp_path: Path) -> None:
    _, out, _, audits = _run(
        tmp_path, {"requirements/a.lock": "idna==3.7\n", "docs/x.md": "x\n"}, ["docs/x.md"]
    )
    assert audits == [], audits
    assert "SKIP: pip-audit (dependency manifests unchanged)" in out, out
