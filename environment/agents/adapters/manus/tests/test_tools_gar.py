"""The GAR tools carry the pack; they add no rule and never turn silence into a pass."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml
from tools.base import RuntimeContext, ToolInputError

from tools import gar

REVISION = "a" * 40


class Runner:
    """Answers each script by name; remembers the commands and any document they were given."""

    def __init__(self, **answers: dict[str, Any]) -> None:
        self.answers, self.calls, self.documents = answers, [], []

    def __call__(
        self, command: list[str], *, cwd: Path, timeout: int = 120, full_output: bool = False
    ) -> dict[str, Any]:
        self.calls.append(command)
        for part in command:
            if part.endswith("document.json"):
                self.documents.append(json.loads(Path(part).read_text(encoding="utf-8")))
        base = {"status": "completed", "exit_code": 0, "stdout": "", "stderr": ""}
        for needle, answer in self.answers.items():
            if any(Path(part).stem == needle for part in command):
                return {**base, **answer}
        return base


@pytest.fixture(autouse=True)
def _host(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    authority = tmp_path / "authority"
    authority.mkdir()
    monkeypatch.setenv("L9_AUTHORITY_ROOT", str(authority))
    monkeypatch.setenv("L9_SOURCE_REVISION", REVISION)
    return authority


def _context(repo_root: Path, **answers: dict[str, Any]) -> tuple[RuntimeContext, Runner]:
    runner = Runner(**answers)
    return RuntimeContext(repo_root, runner=runner), runner


def test_the_whole_runtime_is_served_in_manifest_order(repo_root: Path) -> None:
    context, _runner = _context(repo_root)
    first = gar.runtime(context, {})
    files = list(first["files"])
    for page in range(2, first["pages"] + 1):
        files += gar.runtime(context, {"page": page})["files"]
    pack = repo_root / gar.PACK
    manifest = yaml.safe_load((pack / "runtime/MANIFEST.yaml").read_text(encoding="utf-8"))
    served = [item["path"] for item in files]
    assert served[:2] == ["SKILL.md", "runtime/MANIFEST.yaml"]
    assert [ref for ref in served if ref in manifest["load_order"]] == manifest["load_order"]
    assert "references/reasoning-foursome/04_SIGNAL_LEVERAGE_KERNEL.md" in served
    assert first["order"] == served
    for item in files:
        assert item["content"] == (pack / item["path"]).read_text(encoding="utf-8")
        assert item["sha256"] == hashlib.sha256((pack / item["path"]).read_bytes()).hexdigest()
    assert first["runtime"]["version"] == manifest["manifest"]["version"]
    assert first["source"]["revision"] == REVISION


def test_the_load_order_digest_is_the_packs_own(repo_root: Path) -> None:
    context, _runner = _context(repo_root)
    receipt = gar._run_receipt(repo_root / gar.PACK)
    expected = receipt.load_order_digest(receipt.load_order_entries())
    assert gar.runtime(context, {})["runtime"]["load_order_digest"] == expected


def test_a_failing_alignment_validator_is_shown(repo_root: Path) -> None:
    context, _ = _context(
        repo_root, validate_runtime_alignment={"exit_code": 1, "stdout": "FAIL: drift"}
    )
    assert gar.runtime(context, {})["alignment"] == {
        "validator": f"{gar.PACK}/scripts/validate_runtime_alignment.py",
        "status": "FAIL",
        "output": "FAIL: drift",
    }


@pytest.mark.parametrize(
    "arguments", [{"page": 0}, {"page": 99}, {"page": True}, {"optional": "x"}]
)
def test_an_unknown_page_or_set_is_refused(repo_root: Path, arguments: dict[str, Any]) -> None:
    with pytest.raises(ToolInputError):
        gar.runtime(_context(repo_root)[0], arguments)


def test_every_optional_set_loads_under_its_own_condition(repo_root: Path) -> None:
    context, _runner = _context(repo_root)
    for name, when in gar.runtime(context, {})["optional"].items():
        loaded = gar.runtime(context, {"optional": name})
        assert loaded["files"] and loaded["load_when"] == when


def _mode(composed: Path, mode: str = "ACTIVE", **extra: Any) -> dict[str, Any]:
    load = [{"ref": "l9.projection/architecture@1", "views": [str(composed)]}]
    return {"stdout": json.dumps({"mode": mode, "load": load, **extra})}


def test_a_view_is_released_only_by_an_active_mode(repo_root: Path, tmp_path: Path) -> None:
    composed = tmp_path / "composed.json"
    composed.write_text(
        json.dumps({"composition_digest": "sha256:1", "payload": {"rules": {"a": 1}, "b": []}})
    )
    wanted = {"projection": "l9.projection/architecture@1", "source_class": "rules"}
    context, runner = _context(repo_root, architect_mode=_mode(composed))
    got = gar.view(context, wanted)
    assert got["content"] == {"a": 1} and got["composition_digest"] == "sha256:1"
    command = next(call for call in runner.calls if any("architect_mode" in part for part in call))
    assert command[command.index("--session-id") + 1].startswith("mcp-")
    assert not Path(command[command.index("--workspace") + 1]).exists(), "scratch is removed"

    blocked = _mode(composed, "BLOCKED", blockers=[{"code": "PROJECTION_NOT_CURRENT"}])
    got = gar.view(_context(repo_root, architect_mode=blocked)[0], wanted)
    assert "content" not in got and got["blockers"] == [{"code": "PROJECTION_NOT_CURRENT"}]

    silent = gar.view(
        _context(repo_root, architect_mode={"exit_code": 2, "stderr": "x"})[0], wanted
    )
    assert "content" not in silent and silent["mode"] == "UNKNOWN" and silent["blockers"]


@pytest.mark.parametrize(
    "wanted",
    [{"projection": "nope"}, {"projection": "l9.projection/architecture@1", "source_class": "x"}],
)
def test_an_unknown_view_is_refused(
    repo_root: Path, tmp_path: Path, wanted: dict[str, Any]
) -> None:
    composed = tmp_path / "composed.json"
    composed.write_text(json.dumps({"payload": {"rules": {}}}))
    with pytest.raises(ToolInputError):
        gar.view(_context(repo_root, architect_mode=_mode(composed))[0], wanted)


@pytest.mark.parametrize("name", sorted(set(gar.CHECKS) - {"architecture_intelligence"}))
def test_each_check_runs_the_packs_own_validator(repo_root: Path, _host: Path, name: str) -> None:
    script, flags, reads = gar.CHECKS[name]
    report = {"status": "PASS", "findings": []}
    context, runner = _context(repo_root, **{Path(script).stem: {"stdout": json.dumps(report)}})
    got = gar.check(context, {"check": name, "document": {"a": 1}})
    assert got["passed"] is True and got["report"] == report
    assert runner.documents == [{"a": 1}]
    command = next(call for call in runner.calls if any(part.endswith(script) for part in call))
    assert Path(command[1]) == repo_root / gar.PACK / "scripts" / script
    assert all(flag in command for flag in flags)
    assert (f"{gar.AUTHORITY_REPOSITORY}={_host}" in command) is reads


def _git(root: Path, *args: str) -> str:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
    done = subprocess.run(
        ["git", "-C", str(root), *identity, *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def test_a_check_reads_authority_main_not_the_revision_the_host_sits_on(
    repo_root: Path, _host: Path
) -> None:
    """The image keeps HEAD at its bundles' pin while authority main moves on."""
    _git(_host, "init", "-q")
    for name in ("pinned", "main"):
        _git(_host, "commit", "-q", "--allow-empty", "-m", name)
    main = _git(_host, "rev-parse", "HEAD")
    _git(_host, "update-ref", "refs/remotes/origin/main", main)
    _git(_host, "checkout", "-q", "--detach", "HEAD~1")
    seen: list[str] = []

    class Head(Runner):
        def __call__(self, command: list[Any], **options: Any) -> dict[str, Any]:
            if command[0] == "git":
                return {"exit_code": 0, "stdout": _git(_host, *command[3:])}
            if "--authority-root" in command:
                root = Path(command[command.index("--authority-root") + 1])
                seen.append(_git(root, "rev-parse", "HEAD"))
            return super().__call__([str(part) for part in command], **options)

    gar.check(
        RuntimeContext(repo_root, runner=Head()), {"check": "run_state", "document": {"a": 1}}
    )
    assert seen == [main]
    assert _git(_host, "rev-parse", "HEAD") != main, "the host's own checkout is not moved"


@pytest.mark.parametrize(
    "answer",
    [
        {"exit_code": 1, "stdout": json.dumps({"status": "FAIL"})},
        {"exit_code": 3, "stdout": json.dumps({"status": "BLOCKED"})},
        {"status": "timed_out", "exit_code": None},
        {"exit_code": 1, "stdout": "Traceback"},
    ],
)
def test_anything_but_a_clean_exit_is_not_a_pass(repo_root: Path, answer: dict[str, Any]) -> None:
    context, _ = _context(repo_root, validate_run_state=answer)
    got = gar.check(context, {"check": "run_state", "document": {}})
    assert got["passed"] is False
    assert got["report"]["status"] in {"FAIL", "BLOCKED", "UNKNOWN"}


@pytest.mark.parametrize(
    "arguments",
    [
        {"check": "shell", "document": {}},
        {"check": "run_state"},
        {"check": "run_state", "document": []},
        {"check": "run_state", "document": {}, "cite": "invariants:/x"},
        {"check": "architecture_intelligence", "document": {}},
        {"check": "run_state", "document": {"x": "y" * gar.MAX_DOCUMENT_CHARS}},
    ],
)
def test_a_malformed_request_is_refused_before_anything_runs(
    repo_root: Path, arguments: dict[str, Any]
) -> None:
    context, runner = _context(repo_root)
    with pytest.raises(ToolInputError):
        gar.check(context, arguments)
    assert not any("scripts" in part for call in runner.calls for part in call)


def test_a_real_false_convergence_is_refused_by_the_real_validator(repo_root: Path) -> None:
    """End to end through the pack: a run that only claims CONVERGED does not pass."""
    context = RuntimeContext(repo_root)
    document = {"run_state": {"machine": {"state": "CONVERGED"}}, "evaluations": []}
    got = gar.check(context, {"check": "run_state", "document": document})
    assert got["passed"] is False
    assert got["report"]["kind"] == "gar_run_state_conformance"
    assert got["report"]["status"] != "PASS"
