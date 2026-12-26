"""The `l9-debt-lsp` edit-time lane: hosted transport for the real LSP diagnosis.

The lane runs `l9-debt-lsp-check` (the headless client of the real L9 CI Debt
language server) and maps its JSON to the edit-time finding shape. Cursor-
Governance is transport only: these tests pin the mapping, the explicit
incompleteness, and the host predicate that keeps the lane off surfaces where
the native language-server plugin owns the same work.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PKG = REPO_ROOT / "ops" / "ci_parity"
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

import findings as fnd  # noqa: E402
import manifest  # noqa: E402
import run  # noqa: E402


def _diagnostic(code: str, start: int, end: int, severity: int = 3) -> dict:
    return {
        "code": code,
        "message": f"{code} message",
        "severity": severity,
        "range": {"start": {"line": start, "character": 0}, "end": {"line": end, "character": 0}},
        "data": {"canonical_rule_id": code, "rule_pack_version": "unconfigured"},
    }


def _result(entries: list[dict]) -> str:
    return json.dumps({"schema": "l9.lsp-check-result/v1", "files": entries})


def test_parser_maps_a_published_diagnostic_and_keeps_its_span(tmp_path: Path) -> None:
    text = _result(
        [
            {
                "path": str(tmp_path / "app.py"),
                "status": "published",
                "diagnostics": [_diagnostic("L9-PYTHON-BROAD-EXCEPT", 1, 4)],
            }
        ]
    )
    found, notices = fnd.parse_l9_debt_lsp(text, tmp_path, ["app.py"])
    assert notices == []
    (finding,) = found
    assert (finding.tool, finding.rule, finding.path, finding.line) == (
        "l9-debt-lsp",
        "L9-PYTHON-BROAD-EXCEPT",
        "app.py",
        2,
    )
    assert finding.severity == "note"
    # Lines 3..5 of the flagged span are related, so an edit inside it shows it.
    assert [line for _, line in finding.related] == [3, 4, 5]
    assert fnd.new_findings(found, {"app.py": [(4, 4)]}) == found


def test_parser_maps_lsp_severities() -> None:
    entries = [
        {
            "path": "a.py",
            "status": "published",
            "diagnostics": [_diagnostic("E", 0, 0, 1), _diagnostic("W", 0, 0, 2)],
        }
    ]
    found, _ = fnd.parse_l9_debt_lsp(_result(entries), Path("/nowhere"))
    assert [f.severity for f in found] == ["error", "warning"]


def test_incompleteness_is_a_notice_never_silence(tmp_path: Path) -> None:
    text = _result(
        [
            {
                "path": str(tmp_path / "a.py"),
                "status": "published",
                "diagnostics": [_diagnostic(fnd.L9_LSP_INCOMPLETE, 0, 0, 2)],
            },
            {"path": str(tmp_path / "b.py"), "status": "timeout", "reason": "not clean"},
            {"path": str(tmp_path / "c.md"), "status": "unsupported", "reason": "no evaluator"},
        ]
    )
    found, notices = fnd.parse_l9_debt_lsp(text, tmp_path, ["a.py", "b.py", "c.md"])
    assert found == []
    assert notices == [
        f"a.py: {fnd.L9_LSP_INCOMPLETE} message",
        "b.py: timeout: not clean",
        "c.md: unsupported: no evaluator",
    ]


def test_repository_manifest_declares_the_lane_as_the_exclusive_fallback() -> None:
    loaded = manifest.load()
    lane = loaded.lanes["l9-debt-lsp"]
    assert lane.tool == "l9-debt-lsp-check"
    # Silent wherever the native plugin delivers the same diagnosis.
    assert lane.extra.get("skip_when_native") == "l9-debt-lsp"
    assert "requires_env" not in lane.extra
    assert lane.block == ()  # advisory: independent CI stays authoritative
    # Only languages the LSP's SDK evaluator is witnessed on.
    assert lane.matches("pkg/app.py") and lane.matches("pkg/stub.pyi")
    assert not lane.matches("README.md") and not lane.matches("ci.yml")
    tool = loaded.tools["l9-debt-lsp-check"]
    assert tool.method == "uv_tool"
    assert tool.package == "git+https://github.com/Quantum-L9/l9-ci-debt-lsp"
    assert tool.binary == "l9-debt-lsp-check"


# --- end to end with a stand-in client ----------------------------------------

FAKE_CHECK = """#!/usr/bin/env python3
import json, sys
args = sys.argv[1:]
files = [a for i, a in enumerate(args) if not a.startswith("--")
         and (i == 0 or args[i - 1] not in ("--root", "--timeout"))]
out = []
for path in files:
    text = open(path).read()
    diags = []
    for n, line in enumerate(text.splitlines()):
        if "except:" in line:
            diags.append({"code": "L9-PYTHON-BROAD-EXCEPT", "message": "broad", "severity": 3,
                          "range": {"start": {"line": n, "character": 0},
                                    "end": {"line": n, "character": 9}}})
    out.append({"path": path, "status": "published", "diagnostics": diags})
print(json.dumps({"schema": "l9.lsp-check-result/v1", "files": out}))
"""


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        check=True,
        capture_output=True,
    )


@pytest.fixture
def world(tmp_path: Path) -> dict:
    fake = tmp_path / "fake-check"
    fake.write_text(FAKE_CHECK)
    fake.chmod(0o755)
    (tmp_path / "inst").mkdir()
    (tmp_path / "inst" / "state.json").write_text(
        json.dumps({"l9-debt-lsp-check": {"version": "v0", "path": str(fake)}})
    )
    yml = tmp_path / "tools.yaml"
    yml.write_text(
        "schema: l9.ci-parity.tools.v1\n"
        f"install_root: {tmp_path / 'inst'}\n"
        f"bin_dir: {tmp_path / 'bin'}\n"
        f"cache_root: {tmp_path / 'cache'}\n"
        "tools:\n  l9-debt-lsp-check:\n    version: v0\n    method: uv_tool\n"
        "    package: git+https://example.invalid/lsp\n"
        "    binary: l9-debt-lsp-check\n    version_cmd: [--version]\n    expect: v0\n"
        "lanes:\n  l9-debt-lsp:\n    tool: l9-debt-lsp-check\n    tier: fast\n"
        "    globs: ['*.py']\n    block: []\n    weight: 1\n"
        "    skip_when_native: l9-debt-lsp\n"
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    (repo / "app.py").write_text("def f():\n    return 1\n")
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-q", "-m", "base")
    return {"loaded": manifest.load(yml), "repo": repo}


EDITED = "def f():\n    try:\n        g()\n    except:\n        pass\n"


@pytest.mark.parametrize(
    "marker",
    [None, {"l9-debt-lsp": {"native": False, "conflicts": {".py": "pyright-lsp@x"}}}],
    ids=["no-native-plugin(hosted)", "native-blocked-by-pyright"],
)
def test_without_native_delivery_the_edit_surfaces_the_lsp_finding(
    world: dict,
    tmp_path: Path,
    marker: dict | None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "native.json"
    if marker is not None:
        path.write_text(json.dumps(marker))
    monkeypatch.setenv("L9_NATIVE_LSP_MARKER", str(path))
    repo = world["repo"]
    (repo / "app.py").write_text(EDITED)
    assert run.mode_file(world["loaded"], [str(repo / "app.py")]) == 0
    out = capsys.readouterr().out
    assert "app.py:4: [note] L9-PYTHON-BROAD-EXCEPT" in out


def test_with_native_delivery_the_lane_is_silent_so_nothing_runs_twice(
    world: dict,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "native.json"
    path.write_text(json.dumps({"l9-debt-lsp": {"native": True}}))
    monkeypatch.setenv("L9_NATIVE_LSP_MARKER", str(path))
    repo = world["repo"]
    (repo / "app.py").write_text(EDITED)
    assert run.mode_file(world["loaded"], [str(repo / "app.py")]) == 0
    assert capsys.readouterr().out == ""


# --- the lane's own budget ----------------------------------------------------


def test_the_lane_budget_fits_the_headless_client_and_the_hook() -> None:
    # The headless client needs about 6 s cold in a hosted container; the shared
    # 8 s file-mode budget timed it out on every edit, so nothing reached the
    # agent. Its own budget must exceed that and stay inside the hook's.
    lane = manifest.load().lanes["l9-debt-lsp"]
    budget = run.lane_timeout(lane, run.FILE_MODE_TIMEOUT)
    assert budget > run.FILE_MODE_TIMEOUT
    hooks = REPO_ROOT / "environment" / "agents" / "adapters" / "claude-code" / "hooks"
    if str(hooks) not in sys.path:
        sys.path.insert(0, str(hooks))
    import ci_parity_posttool  # noqa: PLC0415

    assert budget < ci_parity_posttool.FILE_TIMEOUT
    settings = json.loads(
        (REPO_ROOT / "environment/agents/adapters/claude-code/settings.template.json").read_text()
    )
    hook_timeouts = [
        hook.get("timeout")
        for group in settings["hooks"]["PostToolUse"]
        for hook in group["hooks"]
        if "ci_parity_posttool.py" in hook.get("command", "")
    ]
    assert hook_timeouts and all(ci_parity_posttool.FILE_TIMEOUT < t for t in hook_timeouts)


def test_a_lane_without_a_budget_keeps_the_default() -> None:
    lane = manifest.Lane(name="x", tool="t", tier="fast", globs=("*.py",), block=(), weight=1)
    assert run.lane_timeout(lane, 8) == 8


@pytest.mark.parametrize("bad", [0, -1, "15", True, 1.5])
def test_a_malformed_budget_is_refused(bad: object) -> None:
    lane = manifest.Lane(
        name="x", tool="t", tier="fast", globs=("*.py",), block=(), weight=1, extra={"timeout": bad}
    )
    with pytest.raises(ValueError, match="positive integer"):
        run.lane_timeout(lane, 8)


def test_a_slow_check_reports_its_own_budget(
    world: dict,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    loaded = world["loaded"]
    lane = loaded.lanes["l9-debt-lsp"]
    lanes = {
        **loaded.lanes,
        "l9-debt-lsp": manifest.Lane(
            name=lane.name,
            tool=lane.tool,
            tier=lane.tier,
            globs=lane.globs,
            block=lane.block,
            weight=lane.weight,
            extra={**lane.extra, "timeout": 15},
        ),
    }
    from dataclasses import replace  # noqa: PLC0415

    seen: list[int] = []

    def slow(argv, cwd, ctx, extra_env=None):  # noqa: ANN001, ANN202
        seen.append(ctx.timeout)
        raise subprocess.TimeoutExpired(argv[0], ctx.timeout)

    monkeypatch.setattr(run, "_run", slow)
    monkeypatch.setenv("L9_NATIVE_LSP_MARKER", str(world["repo"] / "absent.json"))
    repo = world["repo"]
    (repo / "app.py").write_text(EDITED)
    run.mode_file(replace(loaded, lanes=lanes), [str(repo / "app.py")])
    assert seen == [15]
    assert "l9-debt-lsp: timed out after 15s" in capsys.readouterr().out


def test_the_client_is_told_which_lines_the_agent_is_shown(tmp_path: Path, monkeypatch) -> None:
    # Only findings on changed lines are displayed, so only those may count as shown.
    seen: dict[str, str] = {}

    def client(argv, **kwargs):
        seen.update(kwargs["env"])
        return subprocess.CompletedProcess(argv, 0, _result([]), "")

    monkeypatch.setattr(run.subprocess, "run", client)
    monkeypatch.setattr(run.defense_pack, "stale", lambda _record: False)
    monkeypatch.setattr(run.defense_pack, "start_delivery", lambda _loaded: None)
    loaded = manifest.load()
    ctx = run.Context(
        loaded=loaded,
        scan_dir=tmp_path,
        slug="o/r",
        changed=["a.py", "b.py"],
        ranges={"a.py": [(3, 5)]},
    )
    run._lane_l9_debt_lsp(ctx, loaded.lanes["l9-debt-lsp"], tmp_path / "c", ["a.py", "b.py"])
    assert json.loads(seen["L9_DEBT_LSP_VISIBLE_LINES"]) == {
        str((tmp_path / "a.py").resolve()): [[3, 5]],
        str((tmp_path / "b.py").resolve()): [],
    }
