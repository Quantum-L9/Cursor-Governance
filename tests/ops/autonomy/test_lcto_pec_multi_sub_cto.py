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
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
sys.path.insert(0, str(AUTONOMY))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402
from test_lcto_pec_mode import MASTER, MODEL, _env, _run  # noqa: E402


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
