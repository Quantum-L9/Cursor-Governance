"""Builder regressions for lane L3 defects named by CTO REMEDIATE CU-R8.

1. The CLI join counted a CLI token found anywhere in a running job as an
   execution (an exclusion flag such as ``--no-install-package l9-ci`` became
   EXECUTED) and reported shifted line numbers. EXECUTED now needs a command
   word in a ``run:`` step plus that step's own run outcome.
2. The calibration accepted fix commits dated after T0; the follow-up window
   is bounded by min(T0, merge + 72 h) and the commit query by T0.

Each test was red on 323d78ed and is green after the fix.
"""

from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

LANE = Path(__file__).resolve().parent
TOOLS = LANE / "evidence" / "tools"
CONSUMPTION_JS = TOOLS / "consumption.js"

sys.path.insert(0, str(TOOLS))
import build_findings  # noqa: E402
import calibrate  # noqa: E402

NODE = shutil.which("node")

JOB = """\
jobs:
  preflight:
    name: Preflight
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      # l9-ci is not invoked by this comment
      - name: Install
        run: uv sync --frozen --no-install-package l9-ci
      - name: Validate
        run: |
          echo "about to validate"
          uv run l9-ci validate --profile x
      - name: Skipped check
        if: false
        run: l9-ci check
      - run: l9-ci gate --strict
      - name: Probe
        run: '"$VENV/bin/l9-ci" --help >/dev/null'
      - name: Wrapper
        run: python3 tools/shadow.py --sdk "${BIN}/l9-ci" --out x
"""


def _node(expr: str) -> object:
    """Evaluate ``expr`` with ``m`` bound to consumption.js's exported helpers."""
    assert NODE, "node is required: the L3 census driver is a node script"
    program = (
        "const m = require(process.argv[1]);"
        "const job = require('fs').readFileSync(0, 'utf8');"
        f"process.stdout.write(JSON.stringify({expr}));"
    )
    done = subprocess.run(
        [NODE, "-e", program, str(CONSUMPTION_JS)],
        input=JOB,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(done.stdout)


def _invocations() -> list[dict]:
    return _node("m.cliInvocations(job.split('\\n'), 1, job.split('\\n').length, 'l9-ci')")


def test_an_exclusion_flag_is_not_an_invocation() -> None:
    names = [i["step_name"] for i in _invocations()]
    assert "Install" not in names


def test_a_help_probe_is_not_an_invocation() -> None:
    names = [i["step_name"] for i in _invocations()]
    assert "Probe" not in names


def test_a_cli_path_handed_to_a_wrapper_is_indirect_and_never_executed() -> None:
    wrapper = [i for i in _invocations() if i["step_name"] == "Wrapper"]
    assert len(wrapper) == 1 and wrapper[0]["indirect"] is True
    others = [i for i in _invocations() if i["step_name"] != "Wrapper"]
    assert all(i["indirect"] is False for i in others)


def test_invocations_keep_raw_source_lines() -> None:
    lines = {i["step_name"]: i["line"] for i in _invocations()}
    # 1-based raw lines in JOB; the comment line is not stripped before indexing.
    assert lines["Validate"] == 13
    assert lines["Skipped check"] == 16
    assert lines["Run l9-ci gate --strict"] == 17


def test_a_skipped_step_is_not_executed_and_a_real_invocation_is() -> None:
    api_steps = [
        {"name": "Install", "conclusion": "success"},
        {"name": "Validate", "conclusion": "success"},
        {"name": "Skipped check", "conclusion": "skipped"},
        {"name": "Run l9-ci gate --strict", "conclusion": "failure"},
    ]
    steps = json.dumps(api_steps)
    got = _node(
        "m.cliInvocations(job.split('\\n'), 1, job.split('\\n').length, 'l9-ci')"
        f".map((i) => [i.step_name, m.cliStepClass(true, m.apiStepFor(i, {steps}))])"
    )
    classes = dict(got)
    assert classes["Validate"] == "EXECUTED"
    assert classes["Run l9-ci gate --strict"] == "EXECUTED"
    assert classes["Skipped check"] == "DECLARED_ONLY"


def test_an_unmatched_step_is_unknown_not_executed() -> None:
    got = _node(
        "m.cliStepClass(true, m.apiStepFor({step_name: 'Validate', run_first_line: 'x'}, []))"
    )
    assert got == "UNKNOWN"


def test_the_committed_census_does_not_count_the_l9_ci_exclusion_as_executed() -> None:
    census = json.loads((LANE / "evidence" / "consumption.json").read_text(encoding="utf-8"))
    preflight = [
        r
        for r in census["records"]
        if r["method"] == "l3-cli-join"
        and r["consumer"]["repository"] == "Quantum-L9/l9-deploy"
        and r["consumer"]["workflow"] == ".github/workflows/deploy-preflight.yml"
        and r["consumed"]["path"] == "cli:l9-ci"
    ]
    assert all(r["class"] != "EXECUTED" for r in preflight)


def test_calibration_follow_ups_stop_at_t0() -> None:
    t0 = dt.datetime(2026, 12, 17, 0, 45, 26, tzinfo=dt.UTC)
    pr = {
        "number": 7,
        "merged_at": "2026-12-16T12:00:00Z",
        "merge_commit_sha": "a" * 40,
        "title": "Add thing",
    }
    log = [
        {"sha": "b" * 40, "date": "2026-12-16T20:00:00Z", "message": "fix: thing (#7)"},
        {"sha": "c" * 40, "date": "2026-12-18T01:00:00Z", "message": "fix: later thing (#7)"},
    ]
    out = calibrate.follow_ups(pr, [pr], log, t0)
    assert [f["sha"] for f in out["follow_ups"]] == ["b" * 40]
    assert out["window_complete"] is False
    assert calibrate.iso(out["horizon"]) == t0


def test_calibration_commit_query_is_bounded_by_t0(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def fake_get(path: str) -> bytes:
        seen.append(path)
        return b"[]"

    monkeypatch.setattr(calibrate, "gh_get", fake_get)
    calibrate.commits("l9-state", "2026-12-03T00:00:00Z", "2026-12-17T00:45:26Z")
    assert seen and all("until=2026-12-17T00:45:26Z" in p for p in seen)


# F-2200-3: external clone locations are arguments, and a missing clone or cited
# file fails closed instead of silently dropping the evidence record.
def test_build_findings_names_no_machine_path() -> None:
    assert "/home/" not in (TOOLS / "build_findings.py").read_text(encoding="utf-8")


def _clones(tmp_path: Path) -> dict[str, Path]:
    out = {}
    for repo in build_findings.EXTERNAL:
        clone = tmp_path / repo
        (clone / ".git").mkdir(parents=True)
        out[repo] = clone
    return out


def test_build_findings_refuses_a_clone_that_is_not_a_checkout(tmp_path: Path) -> None:
    clones = _clones(tmp_path)
    (clones["l9-ci-core"] / ".git").rmdir()
    with pytest.raises(SystemExit, match="not a git checkout"):
        build_findings.bind_clones(clones)


def test_build_findings_refuses_a_missing_clone_argument(tmp_path: Path) -> None:
    clones = _clones(tmp_path)
    del clones["Cognitive.Engine.Graphs"]
    with pytest.raises(SystemExit, match="no clone given"):
        build_findings.bind_clones(clones)


def test_build_findings_refuses_a_cited_file_absent_from_the_clone(tmp_path: Path) -> None:
    clones = _clones(tmp_path)
    build_findings.bind_clones(clones)
    head = build_findings.EIE_HEAD
    item = f"Enrichment.Inference.Engine@{head} docs/PRESENT.md docs/ABSENT.md"
    (clones["Enrichment.Inference.Engine"] / "docs").mkdir()
    (clones["Enrichment.Inference.Engine"] / "docs" / "PRESENT.md").write_text("x\n")
    with pytest.raises(SystemExit, match="cited file absent"):
        build_findings._evidence(item, tmp_path)
    (clones["Enrichment.Inference.Engine"] / "docs" / "ABSENT.md").write_text("y\n")
    ev = build_findings._evidence(item, tmp_path)
    assert [e["kind"] for e in ev] == ["file-at-commit", "file-at-commit"]
