"""[M-89-A] PEC-MULTI-SUBCTO: a master CTO may launch several /lcto-pec sub-CTOs.

Operator directive "PEC Maximum Velocity" (2026-12-08), relayed by the master CTO: a master
CTO may launch multiple /lcto-pec sub-CTOs within one campaign, deciding how many from
campaign decomposition, independent workstreams, resource capacity and maximum velocity.
There is no single-CTO-PEC limit and no additional operator approval because another
CTO-PEC is already active. It amends the earlier single-sub-CTO decision; no other numeric
cap replaces it.

Preserved, and pinned here: the master launches every sub-CTO and each stays nested under
it; the CTO-PEC worker restrictions; ordinary /lcto launch, unchanged.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
sys.path.insert(0, str(AUTONOMY))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402
import swarm_role_gate  # noqa: E402
from test_lcto_pec_mode import AUDITOR_BRIEF, BUILDER, MASTER, MODEL, _env, _run  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_session_records(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(cto_mode.LCTO_PEC_SESSION_DIR_ENV, str(tmp_path / "pec-sessions"))


def _launch(workspace: Path, lane: str, *extra: str) -> dict:
    workspace.mkdir(parents=True, exist_ok=True)
    result = _run(
        "launch-spec",
        "--cto-session",
        MASTER,
        "--lane-repo",
        lane,
        "--model",
        MODEL,
        "--workspace",
        str(workspace),
        *extra,
        env=_env(),
    )
    assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
    return json.loads(result.stdout)


def _sub_cto_on(workspace: Path, session: str) -> None:
    """A sub-CTO turns /lcto-pec on in its own session; its receipt is recorded."""
    workspace.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(workspace), "init", "-q"], check=True)
    _run(
        "on",
        "--mode",
        "lcto-pec",
        "--workspace",
        str(workspace),
        env=_env(CLAUDE_CODE_SESSION_ID=session),
    )
    assert (workspace / ".l9" / "lcto-pec-mode" / "session.json").is_file()


# --- the contract carries no single-sub-CTO limit --------------------------------------------


def test_the_contract_lets_the_master_decide_how_many_sub_ctos() -> None:
    launch = cto_mode.load_lcto_pec_contract()["launch"]
    assert launch["launched_by"] == "master_cto"
    assert launch["sub_ctos_per_master_campaign"] == "decided_by_master"
    numeric = {key: value for key, value in launch.items() if isinstance(value, int)}
    assert numeric == {}, f"a numeric cap remains in launch: {numeric}"


def test_a_contract_that_restores_a_cap_of_one_is_refused(tmp_path: Path) -> None:
    text = cto_mode.LCTO_PEC_CONTRACT.read_text(encoding="utf-8").replace(
        "sub_ctos_per_master_campaign: decided_by_master", "sub_ctos_per_master_campaign: 1"
    )
    capped = tmp_path / "MODE.yaml"
    capped.write_text(text, encoding="utf-8")
    with pytest.raises(cto_mode.ContractError, match="sub_ctos_per_master_campaign"):
        cto_mode.load_lcto_pec_contract(capped)


# --- a second concurrent CTO-PEC under the same master and campaign --------------------------


@pytest.mark.optional_consumer
def test_a_second_concurrent_cto_pec_launches_under_the_same_master(tmp_path: Path) -> None:
    master_ws = tmp_path / "master"
    first = _launch(master_ws, "acme/lane-a", "--role", "cto", "--mode", "lcto-pec")
    # The first sub-CTO is live: it turned the mode on in its own session and workspace.
    _sub_cto_on(tmp_path / "sub-1", "sub-1")
    second = _launch(master_ws, "acme/lane-b", "--role", "cto", "--mode", "lcto-pec")
    for spec in (first, second):
        assert spec["mode"] == "lcto-pec" and spec["role"] == "cto"
        create = spec["create_session"]
        # Nested under the master: its tag and its prompt name the master session.
        assert f"cto:{MASTER}" in create["tags"]
        assert MASTER in create["append_system_prompt"]
        # The worker restriction is unchanged for every sub-CTO.
        assert "Never call create_session for a coding agent" in create["append_system_prompt"]
    assert [r["repo"] for r in first["add_repo"]] == ["lane-a"]
    assert [r["repo"] for r in second["add_repo"]] == ["lane-b"]


@pytest.mark.optional_consumer
def test_a_live_sub_cto_still_launches_no_session_of_its_own(tmp_path: Path) -> None:
    """Sub-CTOs come only from the master: a CTO-PEC never launches another one."""
    sub_ws = tmp_path / "sub"
    _sub_cto_on(sub_ws, "sub-1")
    result = _run(
        "launch-spec",
        "--cto-session",
        MASTER,
        "--lane-repo",
        "acme/lane",
        "--model",
        MODEL,
        "--workspace",
        str(sub_ws),
        "--role",
        "cto",
        "--mode",
        "lcto-pec",
        env=_env(CLAUDE_CODE_SESSION_ID="sub-1"),
    )
    assert result.returncode == 4
    assert json.loads(result.stdout)["reason"] == "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION"


# --- ordinary /lcto is unchanged --------------------------------------------------------------


def test_ordinary_lcto_launch_is_unchanged(tmp_path: Path) -> None:
    spec = _launch(tmp_path / "master", "acme/lane", "--role", "cto")
    assert spec.get("mode") != "lcto-pec"
    create = spec["create_session"]
    assert "mode:lcto-pec" not in create["tags"]
    assert create["append_system_prompt"] == projection_mode.render_reporting_cto_prompt(
        cto_mode.load_contract(), MASTER
    )


# --- no single-CTO-PEC restriction anywhere in active governance ------------------------------

#: Active governance: contracts, commands, gates and law. Campaign briefs under docs/ are a
#: historical record of the decision this directive amends, not active governance.
ACTIVE = (
    "governance",
    "commands",
    "ops/autonomy",
    "rules",
    "environment/generated/llm-rules",
    "skills",
    "hooks",
    "CANONICAL_LAW.md",
    "AGENTS.md",
)
#: Phrasings that state the limit. The amendment's own wording ("no single-CTO-PEC limit",
#: "supersedes the single-sub-CTO reading") names the limit to remove it, so a bare
#: "single-CTO-PEC" is not a hit; a limit is "exactly/only/at most one" sub-CTO or CTO-PEC.
SINGLE_SUB_CTO = re.compile(
    r"(?:exactly|only|at\s+most|no\s+more\s+than)\s+one\**\s+(?:/lcto-pec\s+)?(?:sub-CTO|CTO-PEC)"
    r"|launches\s+exactly\s+one\**\s"
    r"|\bthe\s+one\s+(?:/lcto-pec\s+)?sub-CTO"
    r"|\bone\s+sub-CTO\s+whose\s+workers"
    r"|sub_ctos_per_master_campaign\s*[:=]+\s*1\b",
    re.IGNORECASE,
)


def _active_files() -> list[Path]:
    files: list[Path] = []
    for name in ACTIVE:
        path = REPO / name
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            files.extend(
                p
                for p in path.rglob("*")
                if p.is_file() and p.suffix in {".md", ".mdc", ".yaml", ".yml", ".py", ".json"}
            )
    return files


def test_no_single_cto_pec_restriction_in_active_governance() -> None:
    this = Path(__file__).resolve()
    hits = []
    for path in _active_files():
        if path.resolve() == this:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in SINGLE_SUB_CTO.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            hits.append(f"{path.relative_to(REPO)}:{line}: {match.group(0)!r}")
    assert hits == [], "single-CTO-PEC restriction still active:\n" + "\n".join(hits)


# --- P1-MODE: the container runner is absent, in a temporary copy ---------------------------
# Program Execution is optional. Without it a sub-CTO has no workers, so nothing that would
# create one may succeed; /lcto and the restriction a receipt carries do not change.

SUB_CTO = "sub-cto-1"
UNAVAILABLE = "LCTO_PEC_RUNNER_UNAVAILABLE"
REGISTRY_REL = "environment/contracts/autonomy/MANIFEST.yaml"
HOOKS = "environment/agents/adapters/claude-code/hooks"
IGNORE = shutil.ignore_patterns("__pycache__", ".venv")
START_COMMANDS = ("launch-spec", "child-prompt", "on")
MODE_FLAG = ("--mode", cto_mode.LCTO_PEC)
#: One worker holds these tests, so the copy is made once per run and not once per worker.
one_copy = pytest.mark.xdist_group("absent_consumer_copy")


def _provides(doc: dict) -> dict[str, str]:
    """The registry's modules of the one consumer that provides the container runner.

    Empty only when that consumer is uninstalled; its tree without its entry is a failure.
    """
    for entry in doc["artifacts"]:
        if cto_mode.LCTO_PEC_RUNNER_POINT in entry.get("provides", {}):
            return entry["provides"]
    assert not (REPO / cto_mode.LCTO_PEC_RUNNER_CONFIG).exists(), "installed, not registered"
    return {}


def _registry(root: Path) -> dict:
    return yaml.safe_load((root / REGISTRY_REL).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def absent(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Root's own files without Program Execution: neither its tree nor its registry entry."""
    root = tmp_path_factory.mktemp("absent") / "clone"
    for rel in (
        "ops",
        "governance",
        "generated",
        "tools",
        "skills/l9-coding-agent/scripts",  # the projection verifiers
        "skills/l9-global-architect/scripts",
        "environment/contracts",
        "environment/agents",
    ):
        shutil.copytree(REPO / rel, root / rel, ignore=IGNORE)
    shutil.copy(REPO / "ORG_INVARIANTS.yaml", root)
    doc = _registry(root)
    provided = _provides(doc)
    if provided:
        doc["artifacts"] = [x for x in doc["artifacts"] if x.get("provides") != provided]
    (root / REGISTRY_REL).write_text(yaml.safe_dump(doc), encoding="utf-8")
    assert not [path for path in provided.values() if (root / path).exists()]
    return root


def _hold_receipt(workspace: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The receipt `on` leaves, written by the function `on` calls.

    `on` itself needs the runner. A session can hold a receipt from before it was removed.
    """
    for name in set(os.environ) - set(_env()):  # this host's own session is not the sub-CTO
        monkeypatch.delenv(name)
    cto_mode.request_lcto_pec(workspace, SUB_CTO)


@pytest.fixture
def ws(tmp_path: Path) -> Path:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    subprocess.run(["git", "-C", str(workspace), "init", "-q"], check=True)
    return workspace


def _at(
    root: Path, *argv: str, script: str = "cto_mode.py", stdin: str = ""
) -> subprocess.CompletedProcess[str]:
    """``root``'s own copy of a script, run as ``SUB_CTO``; nothing else is on its path."""
    env = _env(CLAUDE_CODE_SESSION_ID=SUB_CTO)
    env.pop("PYTHONPATH", None)
    return subprocess.run(
        [sys.executable, "-B", str(root / "ops" / "autonomy" / script), *argv],
        capture_output=True,
        text=True,
        input=stdin,
        env=env,
        cwd=root,
        timeout=120,
    )


#: Each command line in turn, in one process: a Python start per command is most of the cost.
RUN_EACH = """
import contextlib, io, json, sys
sys.path.insert(0, "ops/autonomy")
import cto_mode
done = []
for argv in json.load(sys.stdin):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cto_mode.main(argv)
    done.append([code, out.getvalue()])
print(json.dumps(done))
"""


def _each(root: Path, *argvs: list[str]) -> list[subprocess.CompletedProcess[str]]:
    """``root``'s own cto_mode.py run once per command line, as ``SUB_CTO``."""
    env = _env(CLAUDE_CODE_SESSION_ID=SUB_CTO)
    env.pop("PYTHONPATH", None)
    done = subprocess.run(
        [sys.executable, "-B", "-c", RUN_EACH],
        capture_output=True,
        text=True,
        input=json.dumps(argvs),
        env=env,
        cwd=root,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    return [
        subprocess.CompletedProcess(argv, code, stdout=out, stderr=done.stderr)
        for argv, (code, out) in zip(argvs, json.loads(done.stdout), strict=True)
    ]


def _launch_argv(ws: Path, *extra: str) -> list[str]:
    head = ["launch-spec", "--cto-session", SUB_CTO, "--lane-repo", "acme/lane"]
    return [*head, "--model", MODEL, "--workspace", str(ws), *extra]


def _start_argv(ws: Path, command: str) -> list[str]:
    if command == "launch-spec":
        return _launch_argv(ws, "--role", "cto", *MODE_FLAG)
    session = ["--cto-session", SUB_CTO] if command == "child-prompt" else []
    return [command, *session, "--workspace", str(ws), *MODE_FLAG]


def _brief_file(tmp_path: Path, name: str, text: str) -> str:
    (tmp_path / name).write_text(text, encoding="utf-8")
    return str(tmp_path / name)


def _written(ws: Path) -> list[str]:
    """Every receipt or record a mode command can leave."""
    places = (ws / ".l9", ws.parent / "pec-sessions")
    return sorted(str(p) for place in places for p in place.rglob("*") if p.is_file())


def _assert_refused(result: subprocess.CompletedProcess[str], *parts: str) -> None:
    assert result.returncode == 4, (result.returncode, result.stdout, result.stderr)
    verdict = json.loads(result.stdout)
    assert set(verdict) == {"mode", "reason"} and verdict["mode"] == "REFUSED"
    assert all(part in verdict["reason"] for part in parts), verdict


@one_copy
def test_without_the_runner_each_starting_command_refuses_and_writes_nothing(
    absent: Path, ws: Path
) -> None:
    for result in _each(absent, *(_start_argv(ws, command) for command in START_COMMANDS)):
        _assert_refused(
            result, f"{UNAVAILABLE}: no registered consumer provides 'container-runner'"
        )
    assert _written(ws) == []


@one_copy
def test_a_registered_runner_missing_on_disk_is_refused_too(absent: Path, ws: Path) -> None:
    """The entry is kept and the container fill is there; only the runner itself is gone."""
    root = ws.parent / "partial"
    for rel in ("ops/autonomy", "ops/scripts", "governance", "environment/contracts"):
        shutil.copytree(absent / rel, root / rel, ignore=IGNORE)
    doc = _registry(REPO)
    if provided := _provides(doc):
        shutil.copy(REPO / REGISTRY_REL, root / REGISTRY_REL)
        fill = provided["container-fill"]
        (root / fill).parent.mkdir(parents=True)
        shutil.copy(REPO / fill, root / fill)
    else:  # no consumer is installed here: register one of the same shape
        provides = {
            "container-fill": "consumer/fill.py",
            cto_mode.LCTO_PEC_RUNNER_POINT: "consumer/runner.py",
        }
        doc["artifacts"].append({"artifact_id": "a-consumer", "provides": provides})
        (root / REGISTRY_REL).write_text(yaml.safe_dump(doc), encoding="utf-8")
        (root / "consumer").mkdir()
        (root / "consumer" / "fill.py").touch()
    for result in _each(root, *(_start_argv(ws, command) for command in START_COMMANDS)):
        _assert_refused(result, f"{UNAVAILABLE}: ", "names a missing module file")
    assert _written(ws) == []


@one_copy
def test_without_the_runner_off_and_status_still_work(absent: Path, ws: Path) -> None:
    argvs = [[command, *MODE_FLAG, "--workspace", str(ws)] for command in ("status", "off")]
    for here, there in zip(_each(REPO, *argvs), _each(absent, *argvs), strict=True):
        assert there.returncode == here.returncode, there.stderr
        assert there.stdout.replace(str(absent), str(REPO)) == here.stdout
    assert cto_mode.lcto_pec_receipt(ws, SUB_CTO) is None


@one_copy
def test_without_the_runner_a_receipt_holder_keeps_every_restriction(
    absent: Path, ws: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _hold_receipt(ws, monkeypatch)
    held = _written(ws)
    assert len(held) == 2, held
    builder = _brief_file(tmp_path, "BUILDER.md", BUILDER)
    audit = _brief_file(tmp_path, "AUDIT.md", AUDITOR_BRIEF)
    launches = _each(
        absent,
        _launch_argv(ws, "--brief", builder),
        _launch_argv(ws, "--role", "cto"),
        _start_argv(ws, "launch-spec"),
    )
    for result in launches:
        _assert_refused(result, "LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION")
    *reports, again, auditor = _each(
        absent,
        *([command, *MODE_FLAG, "--workspace", str(ws)] for command in ("off", "status")),
        _start_argv(ws, "on"),
        _launch_argv(ws, "--role", "auditor", "--brief", audit),
    )
    for report in reports:  # neither lifts it, and both report it
        assert f'"session_id": "{SUB_CTO}"' in report.stdout, report.stderr
    assert cto_mode.lcto_pec_receipt(ws, SUB_CTO)["session_id"] == SUB_CTO
    _assert_refused(again, UNAVAILABLE)
    assert set(held) <= set(_written(ws))
    # Its auditors stay the one launch it has.
    assert auditor.returncode == 0, (auditor.stdout, auditor.stderr)


@one_copy
@pytest.mark.parametrize("held", [True, False])
def test_without_the_runner_the_role_gate_decides_the_same(
    absent: Path, ws: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, held: bool
) -> None:
    if held:
        _hold_receipt(ws, monkeypatch)
    (tmp_path / "home").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    prompt = projection_mode.render_child_prompt(cto_mode.load_contract(), SUB_CTO)
    event = {
        "tool_name": "mcp__claude-code-remote__create_session",
        "session_id": SUB_CTO,
        "cwd": str(ws),
        "tool_input": {"append_system_prompt": prompt},
    }
    here, there = (
        _at(root, script="swarm_role_gate.py", stdin=json.dumps(event)) for root in (REPO, absent)
    )
    assert (there.returncode, there.stdout) == (here.returncode, here.stdout), there.stderr
    restriction = swarm_role_gate.LCTO_PEC_REASON.split("(")[0]
    assert (restriction in there.stdout) is held, there.stdout


@one_copy
def test_without_the_runner_lcto_and_its_launches_are_unchanged(
    absent: Path, ws: Path, tmp_path: Path
) -> None:
    builder = _brief_file(tmp_path, "BUILDER.md", BUILDER)
    audit = _brief_file(tmp_path, "AUDIT.md", AUDITOR_BRIEF)
    argvs = [
        _launch_argv(ws, "--brief", builder),
        _launch_argv(ws, "--role", "auditor", "--brief", audit),
        _launch_argv(ws, "--role", "cto"),
        ["child-prompt", "--cto-session", SUB_CTO, "--workspace", str(ws)],
        ["status", "--workspace", str(ws)],
        ["on", "--workspace", str(tmp_path / "on")],  # its receipt must not reach `status`
    ]
    (tmp_path / "on").mkdir()
    *here, on_here = _each(REPO, *argvs)
    *there, on_there = _each(absent, *argvs)
    for mine, theirs in zip(here, there, strict=True):
        assert theirs.returncode == mine.returncode == 0, (theirs.args, theirs.stdout)
        assert theirs.stdout.replace(str(absent), str(REPO)) == mine.stdout, theirs.args
    # `on` depends on this host's authority checkout; both copies must reach one verdict.
    verdicts = [(x.returncode, json.loads(x.stdout)["mode"]) for x in (on_here, on_there)]
    assert verdicts[0] == verdicts[1], on_there.stdout[-600:]


# --- the audited worker predicates keep their answers without Program Execution -------------


def _probe(root: Path, body: str) -> str:
    done = subprocess.run(
        [sys.executable, "-B", "-c", body],
        capture_output=True,
        text=True,
        env=_env(),
        cwd=root,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


@one_copy
def test_without_the_runner_no_session_is_a_verified_worker(absent: Path) -> None:
    """session_debt_wrap.py: its verifiers are gone, so the debt gate runs as for anyone."""
    body = (
        f"import sys; sys.path.insert(0, {HOOKS!r}); import session_debt_wrap as w\n"
        "print(w.verified_pec_worker(['.']))"
    )
    assert _probe(absent, body) == "None"


@one_copy
def test_without_the_runner_capability_evidence_still_knows_a_worker(absent: Path) -> None:
    body = (
        "import sys; sys.path.insert(0, 'ops/autonomy'); import capability_evidence as c\n"
        "print(c.is_pe_worker({}), c.is_pe_worker({'cwd': '/h/.l9/gov-worktrees/x'}))"
    )
    assert _probe(absent, body) == "False True"


@one_copy
def test_without_the_runner_session_start_still_leaves_a_worker_alone(
    absent: Path, tmp_path: Path
) -> None:
    worktree = tmp_path / "home" / ".l9" / "gov-worktrees" / "x"  # a worker's own worktree
    worktree.mkdir(parents=True)
    env = {**_env(), "HOME": str(tmp_path / "home"), "CLAUDE_PROJECT_DIR": str(worktree)}
    done = subprocess.run(
        ["bash", str(absent / HOOKS / "session_start_claude_governance.sh")],
        input="{}",
        capture_output=True,
        text=True,
        env=env,
        cwd=worktree,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert "PE worker isolate: SessionStart bootstrap skipped" in done.stdout
