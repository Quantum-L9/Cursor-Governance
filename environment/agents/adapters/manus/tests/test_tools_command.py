"""governance_command: one mechanism for every slash command, and it never fakes a mode."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import pytest
import yaml
from tools.base import RuntimeContext, ToolInputError

from tools import command, commands

REVISION = "a" * 40
SESSION = "l9.session/chatgpt-0001"
BOUND = {"stdout": json.dumps({"host": "chatgpt", "status": "BOUND", "blockers": []})}
GAR = "skills/l9-global-architect"


class Runner:
    """Answers each script by name; remembers the commands and the documents they were given."""

    def __init__(self, **answers: dict[str, Any]) -> None:
        self.answers, self.calls, self.documents = answers, [], {}

    def __call__(
        self, line: list[str], *, cwd: Path, timeout: int = 120, full_output: bool = False
    ) -> dict[str, Any]:
        self.calls.append(line)
        for part in line:
            if "command-run-" in part:
                path = Path(part)
                self.documents[path.stem] = json.loads(path.read_text(encoding="utf-8"))
        base = {"status": "completed", "exit_code": 0, "stdout": "", "stderr": ""}
        for needle, answer in self.answers.items():
            if any(Path(part).stem == needle for part in line):
                return {**base, **answer}
        return base

    def line(self, script: str) -> list[str]:
        return next(call for call in self.calls if any(Path(p).stem == script for p in call))


@pytest.fixture(autouse=True)
def _host(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    authority = tmp_path / "authority"
    authority.mkdir()
    monkeypatch.setenv("L9_AUTHORITY_ROOT", str(authority))
    monkeypatch.setenv("L9_SOURCE_REVISION", REVISION)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    return authority


def _context(repo_root: Path, **answers: dict[str, Any]) -> tuple[RuntimeContext, Runner]:
    runner = Runner(**{"host_binding": BOUND, **answers})
    return RuntimeContext(repo_root, runner=runner), runner


def _call(context: RuntimeContext, action: str, slash: str = "/architect", **more: Any) -> Any:
    arguments = {"command": slash, "action": action, "host": "chatgpt", "session": SESSION}
    return command.handle(context, {**arguments, **more})


def test_the_fast_loader_reads_every_mode_contract_as_the_safe_one_does(repo_root: Path) -> None:
    contracts = sorted((repo_root / "governance").glob("*-mode/MODE.yaml"))
    assert contracts
    for path in contracts:
        text = path.read_text(encoding="utf-8")
        assert yaml.load(text, Loader=command.FAST_LOADER) == yaml.safe_load(text), path
    # It is a safe loader too: a tag that would build a Python object is refused.
    with pytest.raises(yaml.constructor.ConstructorError):
        yaml.load("!!python/object/apply:os.getcwd []", Loader=command.FAST_LOADER)


@pytest.fixture
def composed(tmp_path: Path) -> Path:
    path = tmp_path / "composed.json"
    path.write_text(
        json.dumps({"composition_digest": "sha256:1", "payload": {"rules": {"a": 1}, "b": []}})
    )
    return path


def _mode(path: Path, mode: str = "ACTIVE", **extra: Any) -> dict[str, Any]:
    load = [
        {"ref": "l9.projection/architecture@1", "composed_view": str(path), "views": [str(path)]}
    ]
    return {"stdout": json.dumps({"mode": mode, "load": load, "workspace": "/x", **extra})}


# --- catalog and eligibility --------------------------------------------------------------


def test_only_a_command_whose_contract_names_the_host_is_runnable(repo_root: Path) -> None:
    listed = commands.handle(_context(repo_root)[0], {"host": "chatgpt", "limit": 200})["commands"]
    manifest = yaml.safe_load((repo_root / "commands/COMMANDS_MANIFEST.yaml").read_text())
    assert [item["slash"] for item in listed] == [item["slash"] for item in manifest["commands"]]
    execution = {item["slash"]: item["execution"] for item in listed}
    assert {slash for slash, item in execution.items() if item["runnable"]} == {
        "/architect",
        "/planner",
    }
    assert execution["/lcto"]["reason"] == "HOST_NOT_DECLARED"
    assert execution["/gmp"]["reason"] == "NO_MODE_CONTROL"


@pytest.mark.parametrize("action", command.ACTIONS)
def test_a_command_the_host_may_not_run_runs_nothing(repo_root: Path, action: str) -> None:
    context, runner = _context(repo_root)
    got = _call(context, action, "/lcto")
    assert (got["status"], got["reason"]) == ("CAPABILITY_LIMITED", "HOST_NOT_DECLARED")
    assert not runner.calls or all(call[0] == "git" for call in runner.calls)
    assert command.handle(context, {"command": "/architect", "action": action})["reason"] == (
        "HOST_NOT_DECLARED"
    ), "manus, the default host, is not a declared consumer of architect mode"


def test_every_hosted_contract_names_programs_that_exist(repo_root: Path) -> None:
    for path in (repo_root / "governance").glob("*-mode/MODE.yaml"):
        contract = yaml.safe_load(path.read_text(encoding="utf-8"))
        hosted = contract.get("hosted_execution")
        hosts = (contract.get("intended_consumer") or {}).get("hosts") or []
        assert ("chatgpt" in hosts) == bool(hosted), path
        for name, spec in (hosted or {}).get("operations", {}).items():
            assert (repo_root / spec["run"][0]).is_file(), name
            assert set(spec.get("optional") or ()) <= set(spec.get("documents") or {}), name
            assert set(spec) <= {
                "run",
                "documents",
                "optional",
                "options",
                "authority",
                "repositories",
                "session",
            }, name


# --- on, status, off, sessions ------------------------------------------------------------


def test_on_binds_the_canonical_control_to_this_session_only(
    repo_root: Path, composed: Path
) -> None:
    context, runner = _context(repo_root, architect_mode=_mode(composed))
    got = _call(context, "on")
    assert got["mode"] == "ACTIVE" and got["binding"] == "BOUND"
    assert got["contract"]["control"] == "ops/autonomy/architect_mode.py"
    assert got["load"][0]["source_classes"] == {"rules": 8, "b": 2}
    assert "workspace" not in got["report"] and str(composed) not in json.dumps(got)
    line = runner.line("architect_mode")
    workspace = Path(line[line.index("--workspace") + 1])
    identity = line[line.index("--session-id") + 1]
    assert identity.startswith("chatgpt-") and SESSION not in " ".join(line)
    assert workspace.is_dir() and repo_root not in workspace.parents
    _call(context, "status", session="l9.session/chatgpt-0002")
    other = [call for call in runner.calls if "--session-id" in call][-1]
    assert other[other.index("--session-id") + 1] != identity


@pytest.mark.parametrize(
    "report", [{"host": "chatgpt", "status": "DEGRADED"}, {"host": "manus", "status": "BOUND"}]
)
def test_an_unbound_host_turns_nothing_on(repo_root: Path, report: dict[str, str]) -> None:
    context, runner = _context(repo_root, host_binding={"stdout": json.dumps(report)})
    got = _call(context, "on")
    assert (got["mode"], got["reason"]) == ("BLOCKED", "HOST_NOT_BOUND") and got["blockers"]
    assert not any("architect_mode" in part for call in runner.calls for part in call)


@pytest.mark.parametrize("session", [None, "short", "../../../etc/passwd", "a b c d e f g h"])
def test_a_missing_or_odd_session_is_refused(repo_root: Path, session: Any) -> None:
    with pytest.raises(ToolInputError, match="session"):
        _call(_context(repo_root)[0], "on", session=session)


def test_a_silent_control_is_never_active(repo_root: Path) -> None:
    context, _ = _context(repo_root, architect_mode={"exit_code": 2, "stderr": "x"})
    got = _call(context, "status")
    assert got["mode"] == "UNKNOWN" and got["blockers"] and "load" not in got


def test_an_old_session_is_forgotten_and_a_live_one_kept(
    repo_root: Path, composed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    context, _ = _context(repo_root, architect_mode=_mode(composed))
    _call(context, "on", session="session-old")
    monkeypatch.setattr(command, "SESSION_DAYS", -1)
    _call(context, "on", session="session-new")
    assert len(list(command._sessions_root().iterdir())) == 1


# --- runtime ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("slash", "pack"), [("/architect", GAR), ("/planner", "skills/l9-strategic-plan")]
)
def test_the_whole_runtime_is_served_as_the_repository_holds_it(
    repo_root: Path, slash: str, pack: str
) -> None:
    context, _runner = _context(repo_root)
    first = _call(context, "runtime", slash)
    files = list(first["files"])
    for page in range(2, first["pages"] + 1):
        files += _call(context, "runtime", slash, page=page)["files"]
    served = [item["path"] for item in files]
    name = slash.strip("/")
    assert served[:3] == [
        f"commands/{name}.md",
        f"governance/{name}-mode/MODE.yaml",
        f"{pack}/SKILL.md",
    ]
    assert first["order"] == served and first["source"]["revision"] == REVISION
    for item in files:
        data = (repo_root / item["path"]).read_bytes()
        assert item["content"].encode() == data
        assert item["sha256"] == "sha256:" + hashlib.sha256(data).hexdigest()


def test_a_pack_with_a_manifest_keeps_its_own_order_and_digest(repo_root: Path) -> None:
    context, _ = _context(repo_root)
    first = _call(context, "runtime")
    manifest = yaml.safe_load((repo_root / GAR / "runtime/MANIFEST.yaml").read_text())
    order = [ref.removeprefix(f"{GAR}/") for ref in first["order"]]
    assert [ref for ref in order if ref in manifest["load_order"]] == manifest["load_order"]
    assert "references/reasoning-foursome/04_SIGNAL_LEVERAGE_KERNEL.md" in order
    receipt = command._module(repo_root / GAR / "scripts/write_plan_run.py")
    expected = receipt.load_order_digest(receipt.load_order_entries())
    assert first["pack_runtime"]["load_order_digest"] == expected
    assert first["pack_runtime"]["version"] == manifest["manifest"]["version"]
    for name, when in first["optional"].items():
        loaded = _call(context, "runtime", optional=name)
        assert loaded["files"] and loaded["load_when"] == when


def test_a_failing_pack_validator_is_shown(repo_root: Path) -> None:
    failing = {"exit_code": 1, "stdout": "FAIL: drift"}
    context, _ = _context(repo_root, validate_runtime_alignment=failing)
    validation = _call(context, "runtime")["pack_validation"]
    assert (validation["status"], validation["output"]) == ("FAIL", "FAIL: drift")


@pytest.mark.parametrize("more", [{"page": 0}, {"page": 999}, {"page": True}, {"optional": "x"}])
def test_an_unknown_page_or_set_is_refused(repo_root: Path, more: dict[str, Any]) -> None:
    with pytest.raises(ToolInputError):
        _call(_context(repo_root)[0], "runtime", **more)


def test_status_says_what_this_session_was_handed(repo_root: Path, composed: Path) -> None:
    context, _ = _context(repo_root, architect_mode=_mode(composed))
    assert _call(context, "on")["runtime"]["files_served"] == 0
    page = _call(context, "runtime")
    _call(context, "view", projection="l9.projection/architecture@1", source_class="rules")
    seen = _call(context, "status")
    assert seen["runtime"]["files_served"] == len(page["files"])
    assert seen["load"][0]["served"] == ["rules"]
    composed.write_text(json.dumps({"composition_digest": "sha256:2", "payload": {"rules": {}}}))
    assert _call(context, "status")["load"][0]["served"] == [], "a moved view must be read again"
    other = _call(context, "status", session="another-session")
    assert other["runtime"]["files_served"] == 0


# --- view ---------------------------------------------------------------------------------


def test_a_view_is_released_only_by_an_active_mode(repo_root: Path, composed: Path) -> None:
    wanted = {"projection": "l9.projection/architecture@1", "source_class": "rules"}
    got = _call(_context(repo_root, architect_mode=_mode(composed))[0], "view", **wanted)
    assert got["content"] == {"a": 1}
    for mode in ("BLOCKED", "STALE", "OFF"):
        report = _mode(composed, mode, reason="WHY", blockers=[{"code": "X"}])
        got = _call(_context(repo_root, architect_mode=report)[0], "view", **wanted)
        assert "content" not in got and got["state"] == mode and got["blockers"] == [{"code": "X"}]
    silent = _context(repo_root, architect_mode={"exit_code": 2})[0]
    assert "content" not in _call(silent, "view", **wanted)


@pytest.mark.parametrize(
    "wanted",
    [{}, {"projection": "x"}, {"projection": "l9.projection/architecture@1", "source_class": "x"}],
)
def test_an_unknown_view_is_refused(repo_root: Path, composed: Path, wanted: Any) -> None:
    with pytest.raises(ToolInputError):
        _call(_context(repo_root, architect_mode=_mode(composed))[0], "view", **wanted)


def test_a_view_that_is_behind_says_so_wherever_it_is_shown(
    repo_root: Path, composed: Path
) -> None:
    behind = {"admitted_release": "3.63.0", "newer_releases": ["3.64.0"]}
    item = {
        "ref": "l9.projection/architecture@1",
        "views": [str(composed)],
        "rebind_pending": behind,
    }
    active = {"stdout": json.dumps({"mode": "ACTIVE", "load": [item]})}
    context, runner = _context(repo_root, architect_mode=active)
    assert _call(context, "on")["load"][0]["rebind_pending"] == behind
    read = {"projection": item["ref"], "source_class": "rules"}
    assert _call(context, "view", **read)["projection"]["rebind_pending"] == behind
    planner = yaml.safe_load((repo_root / "governance/planner-mode/MODE.yaml").read_text())
    ref = planner["conditional_projections"]["projections"][0]["ref"]
    loaded = {"status": "LOADED", "load": {**item, "ref": ref}}
    runner.answers["planner_mode"] = {"stdout": json.dumps(loaded)}
    read = {"projection": ref, "source_class": "rules", "task_requirement": "needed"}
    got = _call(context, "view", "/planner", **read)
    assert got["projection"]["rebind_pending"] == behind


def test_a_conditional_view_needs_a_stated_requirement(repo_root: Path, composed: Path) -> None:
    ref = "l9.projection/identity-attribution@1"
    loaded = {"status": "LOADED", "load": {"ref": ref, "views": [str(composed)]}}
    context, runner = _context(repo_root, planner_mode={"stdout": json.dumps(loaded)})
    with pytest.raises(ToolInputError, match="task_requirement"):
        _call(context, "view", "/planner", projection=ref)
    more = {"projection": ref, "task_requirement": "--who acts", "source_class": "rules"}
    assert _call(context, "view", "/planner", **more)["content"] == {"a": 1}
    line = runner.line("planner_mode")
    assert "load-conditional" in line and "--task-requirement=--who acts" in line
    refused = {"stdout": json.dumps({"status": "REFUSED", "reason": "NOT_ACTIVE"})}
    got = _call(_context(repo_root, planner_mode=refused)[0], "view", "/planner", **more)
    assert "content" not in got and (got["state"], got["reason"]) == ("REFUSED", "NOT_ACTIVE")


# --- run ----------------------------------------------------------------------------------


def _operations() -> list[tuple[str, str]]:
    root = Path(__file__).resolve().parents[5]
    return [
        (f"/{name}", operation)
        for name in ("architect", "planner")
        for operation in yaml.safe_load((root / f"governance/{name}-mode/MODE.yaml").read_text())[
            "hosted_execution"
        ]["operations"]
    ]


@pytest.mark.parametrize(("slash", "operation"), _operations())
def test_each_operation_runs_the_program_its_contract_names(
    repo_root: Path, _host: Path, slash: str, operation: str
) -> None:
    contract = repo_root / f"governance/{slash[1:]}-mode/MODE.yaml"
    spec = yaml.safe_load(contract.read_text())["hosted_execution"]["operations"][operation]
    script = Path(spec["run"][0])
    report = {"status": "PASS", "findings": []}
    context, runner = _context(repo_root, **{script.stem: {"stdout": json.dumps(report)}})
    documents = {name: {"name": name} for name in spec.get("documents") or {}}
    got = _call(context, "run", slash, operation=operation, documents=documents)
    assert (
        got["passed"] is True
        and got["report"] == report
        and set(runner.documents) == set(documents)
    )
    line = runner.line(script.stem)
    assert Path(line[1]) == repo_root / script and line[2 : len(spec["run"]) + 1] == spec["run"][1:]
    assert ("--authority-root" in line) is bool(spec.get("authority"))
    assert (f"{command.AUTHORITY_REPOSITORY}={_host}" in line) is bool(spec.get("repositories"))
    assert ("--session-id" in line) is bool(spec.get("session"))


def test_what_the_contract_does_not_host_says_why(repo_root: Path) -> None:
    context, runner = _context(repo_root)
    got = _call(context, "run", "/planner", operation="admit")
    assert got["status"] == "CAPABILITY_LIMITED" and "operator" in got["reason"]
    assert not any("strategic_plan" in part for call in runner.calls for part in call)


@pytest.mark.parametrize(
    "more",
    [
        {"operation": "shell"},
        {"operation": "run_state"},
        {"operation": "run_state", "documents": {"run": []}},
        {"operation": "run_state", "documents": {"run": {}, "other": {}}},
        {"operation": "run_state", "documents": {"run": {}}, "options": {"cite": "x"}},
        {"operation": "architecture_intelligence", "options": {"cite": 1}},
        {"operation": "run_state", "documents": {"run": {"x": "y" * command.MAX_DOCUMENT_CHARS}}},
    ],
)
def test_a_malformed_run_is_refused_before_anything_runs(repo_root: Path, more: Any) -> None:
    context, runner = _context(repo_root)
    with pytest.raises(ToolInputError):
        _call(context, "run", **more)
    assert not any("scripts" in part for call in runner.calls for part in call)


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
    got = _call(context, "run", operation="run_state", documents={"run": {}})
    assert got["passed"] is False
    assert got["report"]["status"] in {"FAIL", "BLOCKED", "UNKNOWN"}


def _git(root: Path, *args: str) -> str:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
    done = subprocess.run(
        ["git", "-C", str(root), *identity, *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def test_an_operation_reads_authority_main_not_the_revision_the_host_sits_on(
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
        def __call__(self, line: list[Any], **options: Any) -> dict[str, Any]:
            if line[0] == "git":
                return {"exit_code": 0, "stdout": _git(_host, *line[3:])}
            if "--authority-root" in line:
                root = Path(line[line.index("--authority-root") + 1])
                seen.append(_git(root, "rev-parse", "HEAD"))
            return super().__call__([str(part) for part in line], **options)

    context = RuntimeContext(repo_root, runner=Head())
    _call(context, "run", operation="run_state", documents={"run": {"a": 1}})
    assert seen == [main]
    assert _git(_host, "rev-parse", "HEAD") != main, "the host's own checkout is not moved"


# --- through the real programs ------------------------------------------------------------


def test_a_real_false_convergence_is_refused_by_the_real_validator(repo_root: Path) -> None:
    run = {"run_state": {"machine": {"state": "CONVERGED"}}, "evaluations": []}
    got = _call(RuntimeContext(repo_root), "run", operation="run_state", documents={"run": run})
    assert got["passed"] is False
    assert got["report"]["kind"] == "gar_run_state_conformance"
    assert got["report"]["status"] != "PASS"


@pytest.mark.parametrize("slash", ["/architect", "/planner"])
def test_the_real_controls_keep_sessions_apart(repo_root: Path, slash: str) -> None:
    """The control's own state decides: requested here, off elsewhere, off again after off."""
    context = RuntimeContext(repo_root)
    probe = command._Command(
        context, {"command": slash, "host": "chatgpt", "session": SESSION, "action": "on"}
    )
    command._open_session(probe)
    # The authority here is an empty directory, so nothing can be admitted: BLOCKED, not ACTIVE.
    assert probe.control("on")["mode"] == "BLOCKED"
    status = _call(context, "status", slash)
    assert status["mode"] == "BLOCKED" and status["blockers"] and "load" not in status
    assert _call(context, "status", slash, session="another-session")["mode"] == "OFF"
    assert _call(context, "off", slash)["mode"] == "OFF"
    assert _call(context, "status", slash)["reason"] == "NOT_REQUESTED_IN_THIS_WORKSPACE"
