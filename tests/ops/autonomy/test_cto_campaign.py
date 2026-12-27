"""CTO campaign state, tick delta and operator-decision ledger (ops/autonomy/cto_campaign.py)."""

from __future__ import annotations

import importlib.util
import json
import shlex
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_claims  # noqa: E402


def _claims_fakes() -> Any:
    """test_cto_claims.py's in-memory GitHub REST, loaded by path (one fake, not two)."""
    name = "_l9_cto_claims_fakes"
    module = sys.modules.get(name)
    if module is None:
        path = Path(__file__).resolve().parent / "test_cto_claims.py"
        spec = importlib.util.spec_from_file_location(name, path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return module


GH = "Quantum-L9/Cursor-Governance"
SHA_A = "a" * 40
SHA_B = "b" * 40


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    _publish_lane_spec(tmp_path, monkeypatch)  # fixture updated for G27
    return tmp_path


# G27: registering or launching a lane needs its pack spec published on origin. The fixture
# checkout commits a synthesised spec and the origin client is a fake that holds it.
LANE_SPEC = "docs/lanes/EXAMPLE.md"


class _PublishedOrigin:
    def __init__(self, sha: str) -> None:
        self.sha = sha

    def has_commit(self, repo: str, sha: str) -> bool:
        return sha == self.sha

    def has_path(self, repo: str, path: str, sha: str) -> bool:
        return sha == self.sha and path == LANE_SPEC


def _head(root: Path) -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True
    ).stdout.strip()


def _publish_lane_spec(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=root, check=True, capture_output=True, text=True
        ).stdout.strip()

    git("init", "-q")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "user.name", "fixture")
    git("remote", "add", "origin", f"https://github.com/{GH}.git")
    (root / LANE_SPEC).parent.mkdir(parents=True, exist_ok=True)
    (root / LANE_SPEC).write_text("# Lane\n\n## Acceptance\n- example\n", encoding="utf-8")
    git("add", LANE_SPEC)
    git("commit", "-q", "-m", "lane spec")
    sha = git("rev-parse", "HEAD")
    monkeypatch.setattr(cto_campaign.campaign_pack, "GhRestOrigin", lambda: _PublishedOrigin(sha))


def _init(ws: Path, *, repos: tuple[str, ...] = (GH,), train: str | None = None) -> None:
    argv = ["--workspace", str(ws), "init", "--campaign", "c1", "--cto-session", "session_cto"]
    for repo in repos:
        argv += ["--repo", repo]
    if train:
        argv += ["--train", train]
    assert cto_campaign.main(argv) == 0


def _cli(ws: Path, *argv: str) -> int:
    return cto_campaign.main(["--workspace", str(ws), *argv])


def _observation(
    pr: int,
    *,
    head: str = SHA_A,
    state: str = "open",
    board: str = "wait",
    failing: tuple[str, ...] = (),
) -> dict[str, Any]:
    return {
        "key": f"{GH}#{pr}",
        "state": state,
        "head": head,
        "mergeable_state": "blocked",
        "draft": False,
        "merge_commit": "c" * 40 if state == "merged" else "",
        "board": board if state == "open" else None,
        "failing": list(failing),
        "pending": [],
    }


class FakeGitHub:
    """Stands in for the REST pull read and pr_board's verdict."""

    def __init__(self) -> None:
        self.pulls: dict[int, dict[str, Any]] = {}
        self.boards: dict[int, dict[str, Any]] = {}

    def fetch_pull(self, repo: str, pr: int) -> dict[str, Any]:
        if pr not in self.pulls:
            raise cto_campaign.CampaignError(f"gh api repos/{repo}/pulls/{pr} failed: 404")
        return dict(self.pulls[pr])

    def board(self, repo: str, pr: int) -> dict[str, Any]:
        return dict(self.boards.get(pr, {"board": "wait", "reason": "pending"}))

    def open(self, pr: int, head: str = SHA_A, failing: tuple[str, ...] = ()) -> None:
        self.pulls[pr] = {
            "state": "open",
            "head": head,
            "mergeable_state": "blocked",
            "draft": False,
            "merge_commit": "",
        }
        self.boards[pr] = {
            "board": "fix" if failing else "wait",
            "reason": "r",
            "failing_required": list(failing),
            "pending_required": [],
        }


@pytest.fixture
def gh(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FakeGitHub:
    fake = FakeGitHub()
    monkeypatch.setattr(cto_campaign, "fetch_pull", fake.fetch_pull)
    monkeypatch.setattr(cto_campaign, "board_verdict", fake.board)
    monkeypatch.setattr(cto_campaign, "TRIAGE_TOOL", tmp_path / "absent" / "ci_triage.py")
    # tick also reads the registry for notices; never the live one in a test.
    monkeypatch.setattr(cto_campaign, "registry_rest", lambda: _claims_fakes().FakeRest())
    # tick (CLI) also reads each open head's audit verdict; never the live one in a test. These
    # heads count as audited, so AUDIT-LIVENESS adds no line (test_cto_audit_liveness.py covers it).
    monkeypatch.setattr(cto_campaign, "audit_state", lambda repo, pr, head, client=None: "PASS")
    return fake


# ---------------------------------------------------------------- campaign + pool


def test_init_writes_schema_valid_campaign(ws: Path) -> None:
    _init(ws)
    document = json.loads(cto_campaign.campaign_path(ws).read_text())
    cto_campaign.validate(document, cto_campaign.CAMPAIGN_SCHEMA)
    assert document["grants_permission"] is False
    assert document["checkin"] == {"cadence_min": 10, "last_tick_at": None, "last_digest": None}


def test_init_refuses_to_overwrite_without_force(
    ws: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    assert _cli(ws, "init", "--campaign", "c2", "--cto-session", "s", "--repo", GH) == 1
    assert "exists" in capsys.readouterr().err
    assert _cli(ws, "init", "--campaign", "c2", "--cto-session", "s", "--repo", GH, "--force") == 0


def test_pool_set_upserts_and_lane_set_updates(
    ws: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    assert (
        _cli(
            ws,
            "pool",
            "set",
            "--agent",
            "agent-e",
            "--session",
            "s-e",
            "--lane",
            "E",
            "--spec",
            LANE_SPEC,
        )
        == 0
    )
    assert _cli(ws, "pool", "set", "--agent", "agent-e", "--state", "working") == 0
    assert _cli(ws, "lane", "set", "--lane", "E", "--add-pr", "12", "--add-pr", "12") == 0
    assert (
        _cli(ws, "lane", "set", "--lane", "E", "--add-pr", "13", "--state", "ready-to-merge") == 0
    )
    capsys.readouterr()
    assert _cli(ws, "pool", "show", "--json") == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["grants_permission"] is False
    assert shown["pool"] == [
        {
            "agent": "agent-e",
            "session": "s-e",
            "lane": "E",
            "state": "ready-to-merge",
            "prs": [f"{GH}#12", f"{GH}#13"],  # C6: stored with their repository
            # G27: the entry records the published spec it was registered against.
            "spec": {"repo": GH, "path": LANE_SPEC, "commit": _head(ws)},
        }
    ]


def test_clearing_the_lane_of_a_launched_entry_is_refused(
    ws: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    assert (
        _cli(
            ws,
            "pool",
            "set",
            "--agent",
            "agent-e",
            "--session",
            "s-e",
            "--lane",
            "E",
            "--spec",
            LANE_SPEC,
        )
        == 0
    )
    assert _cli(ws, "pool", "set", "--agent", "agent-e", "--state", "working") == 0
    saved = cto_campaign.campaign_path(ws).read_text(encoding="utf-8")
    assert _cli(ws, "pool", "set", "--agent", "agent-e", "--lane", "") == 1
    assert "launches a lane" in capsys.readouterr().err
    assert cto_campaign.campaign_path(ws).read_text(encoding="utf-8") == saved


def test_clearing_the_lane_while_leaving_the_launch_state_is_allowed(ws: Path) -> None:
    _init(ws)
    assert (
        _cli(
            ws,
            "pool",
            "set",
            "--agent",
            "agent-e",
            "--session",
            "s-e",
            "--lane",
            "E",
            "--spec",
            LANE_SPEC,
        )
        == 0
    )
    assert _cli(ws, "pool", "set", "--agent", "agent-e", "--state", "working") == 0
    assert _cli(ws, "pool", "set", "--agent", "agent-e", "--lane", "", "--state", "idle") == 0
    entry = json.loads(cto_campaign.campaign_path(ws).read_text(encoding="utf-8"))["pool"][0]
    assert entry["lane"] is None
    assert entry["state"] == "idle"
    assert "spec" not in entry


def test_new_pool_agent_needs_a_session(ws: Path) -> None:
    _init(ws)
    assert _cli(ws, "pool", "set", "--agent", "agent-x", "--lane", "X") == 1


def test_lane_set_unknown_lane_is_an_error(ws: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _init(ws)
    assert _cli(ws, "lane", "set", "--lane", "Z", "--state", "working") == 1
    assert "no pool agent holds lane" in capsys.readouterr().err


def test_invalid_state_on_disk_is_refused_not_used(
    ws: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    path = cto_campaign.campaign_path(ws)
    document = json.loads(path.read_text())
    document["grants_permission"] = True
    path.write_text(json.dumps(document))
    assert _cli(ws, "pool", "show") == 1
    assert "grants_permission" in capsys.readouterr().err


def test_campaign_schema_rejects_unknown_pool_state() -> None:
    document = {
        "schema": "l9.cto-campaign/v1",
        "grants_permission": False,
        "campaign": "c",
        "cto_session": "s",
        "repos": [GH],
        "pool": [{"agent": "a", "session": "s", "lane": None, "state": "napping", "prs": []}],
        "train": None,
        "checkin": {"cadence_min": 10, "last_tick_at": None, "last_digest": None},
        "updated_at": "2026-11-23T00:00:00Z",
    }
    with pytest.raises(cto_campaign.CampaignError, match="napping"):
        cto_campaign.validate(document, cto_campaign.CAMPAIGN_SCHEMA)


def test_multi_repo_pool_prs_need_a_repo(ws: Path, gh: FakeGitHub) -> None:
    """A bare PR number in a multi-repo campaign is never observed against a guessed repo.

    FP-2 item 1 (MC-A344): the tick no longer aborts. It names the unplaceable PR every
    tick, observes nothing for it, and observes it once its repository is recorded.
    """
    _init(ws, repos=(GH, "Quantum-L9/other"))
    assert _cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", "5") == 0
    with pytest.raises(cto_campaign.CampaignError, match="several"):
        cto_campaign.campaign_prs(cto_campaign.load_campaign(ws), None)
    first = cto_campaign.tick(ws)
    assert first["observations"] == {}
    assert "UNPLACED a: #5: no repository; record it as owner/name#n" in first["lines"]
    assert _cli(ws, "pool", "set", "--agent", "a", "--repo", GH) == 0
    gh.open(5)
    assert cto_campaign.tick(ws)["observations"].keys() == {f"{GH}#5"}


def test_one_agent_holds_prs_in_several_repositories(ws: Path, gh: FakeGitHub) -> None:
    """FP-2 item 1: owner/name#n places each PR in its own repository."""
    _init(ws, repos=(GH, "Quantum-L9/other"))
    argv = ["pool", "set", "--agent", "a", "--session", "s", "--repo", GH]
    assert _cli(ws, *argv, "--pr", "5", "--pr", "Quantum-L9/other#9") == 0
    assert cto_campaign.load_campaign(ws)["pool"][0]["prs"] == [f"{GH}#5", "Quantum-L9/other#9"]
    targets = cto_campaign.campaign_prs(cto_campaign.load_campaign(ws), None)
    assert targets == [(GH, 5), ("Quantum-L9/other", 9)]
    assert _cli(ws, "pool", "set", "--agent", "a", "--pr", "not-a-pr") == 1


# ---------------------------------------------------------------- tick delta


def _tick_text(ws: Path, capsys: pytest.CaptureFixture[str]) -> str:
    capsys.readouterr()
    assert _cli(ws, "tick") == 0
    return capsys.readouterr().out


def test_tick_unchanged_state_prints_nothing(
    ws: Path, gh: FakeGitHub, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    _cli(
        ws,
        "pool",
        "set",
        "--agent",
        "a",
        "--session",
        "s",
        "--lane",
        "E",
        "--spec",
        LANE_SPEC,
        "--pr",
        "7",
    )
    gh.open(7)
    first = _tick_text(ws, capsys)
    assert f"NEW {GH}#7 open head aaaaaaa" in first
    assert "list_sessions" in first  # the pool reminder rides with every delta
    assert _tick_text(ws, capsys) == ""
    campaign = cto_campaign.load_campaign(ws)
    assert campaign["checkin"]["last_digest"].startswith("sha256:")
    assert campaign["checkin"]["last_tick_at"]


def test_tick_head_move_prints_exactly_one_line(
    ws: Path, gh: FakeGitHub, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    _cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", "7", "--pr", "8")
    gh.open(7)
    gh.open(8)
    _tick_text(ws, capsys)
    gh.open(7, head=SHA_B)
    out = _tick_text(ws, capsys).splitlines()
    assert out[:-1] == [f"HEAD {GH}#7 aaaaaaa -> bbbbbbb"]
    assert "list_sessions" in out[-1]


def test_tick_reports_merge_and_board_change(ws: Path, gh: FakeGitHub) -> None:
    _init(ws)
    _cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", "7", "--pr", "8")
    gh.open(7)
    gh.open(8)
    cto_campaign.tick(ws)
    gh.pulls[7]["state"] = "merged"
    gh.pulls[7]["merge_commit"] = "c" * 40
    gh.boards[8] = {"board": "merge", "reason": "green", "failing_required": []}
    lines = cto_campaign.tick(ws)["lines"]
    assert lines == [
        f"MERGED {GH}#7 head aaaaaaa merge ccccccc",
        f"BOARD {GH}#8 wait -> merge (green)",
    ]


def test_tick_unknown_telemetry_stays_explicit(ws: Path, gh: FakeGitHub) -> None:
    _init(ws)
    _cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", "9")
    result = cto_campaign.tick(ws)
    assert result["observations"][f"{GH}#9"]["state"] == "unknown"
    assert result["lines"][0].startswith(f"UNKNOWN {GH}#9 ")
    assert cto_campaign.tick(ws)["lines"] == []


def test_tick_red_check_without_triage_tool_is_marked_unavailable(ws: Path, gh: FakeGitHub) -> None:
    _init(ws)
    _cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", "7")
    gh.open(7)
    cto_campaign.tick(ws)
    gh.open(7, failing=("CI Gate",))
    result = cto_campaign.tick(ws)
    assert result["triage_available"] is False
    assert (
        f"RED {GH}#7 'CI Gate' at aaaaaaa triage=UNAVAILABLE (ci_triage.py absent)"
        in result["lines"]
    )
    gh.open(7)
    assert f"CLEARED {GH}#7 'CI Gate'" in cto_campaign.tick(ws)["lines"]


def _fake_triage(tmp_path: Path, body: str) -> Path:
    tool = tmp_path / "bin" / "ci_triage.py"
    tool.parent.mkdir(parents=True, exist_ok=True)
    tool.write_text(textwrap.dedent(body), encoding="utf-8")
    return tool


def test_tick_red_check_with_triage_tool_carries_verdict(
    ws: Path, gh: FakeGitHub, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _fake_triage(
        tmp_path,
        """
        import json, sys
        args = sys.argv[1:]
        assert args[0] == "classify" and "--json" in args
        print(json.dumps({
            "schema": "l9.ci-triage/v1", "repo": args[args.index("--repo") + 1],
            "pr": int(args[args.index("--pr") + 1]), "head": args[args.index("--sha") + 1],
            "grants_permission": False,
            "checks": [{"name": "CI Gate", "conclusion": "failure", "verdict": "billing",
                        "evidence": "spending limit", "failing_paths": [],
                        "owner_hint": "operator"}],
        }))
        """,
    )
    monkeypatch.setattr(cto_campaign, "TRIAGE_TOOL", tool)
    _init(ws)
    _cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", "7")
    gh.open(7, failing=("CI Gate", "lint"))
    result = cto_campaign.tick(ws)
    assert result["triage_available"] is True
    assert f"RED {GH}#7 'CI Gate' at aaaaaaa triage=billing owner=operator" in result["lines"]
    # A failing check the classifier did not return stays unknown, not green.
    assert f"RED {GH}#7 'lint' at aaaaaaa triage=unknown" in result["lines"]


def test_tick_triage_failure_is_explicit_unknown(
    ws: Path, gh: FakeGitHub, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _fake_triage(tmp_path, "import sys\nsys.exit(3)\n")
    monkeypatch.setattr(cto_campaign, "TRIAGE_TOOL", tool)
    _init(ws)
    _cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", "7")
    gh.open(7, failing=("CI Gate",))
    line = next(x for x in cto_campaign.tick(ws)["lines"] if x.startswith("RED"))
    assert "triage=UNKNOWN (ci_triage exited 3" in line


def test_tick_reads_train_prs(ws: Path, gh: FakeGitHub) -> None:
    train = {
        "schema": "l9.cto-train/v1",
        "campaign": "c1",
        "repo": GH,
        "base": "main",
        "prs": [{"number": 21, "lane": "A", "proven_head": None}],
        "order": [21],
        "pairs": [],
        "integration_receipt": None,
        "runtime": None,
        "static": [],
        "suite": [],
    }
    path = cto_campaign.default_train_path(ws)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(train))
    _init(ws)
    gh.open(21)
    result = cto_campaign.tick(ws)
    assert result["train"] == str(path)
    assert list(result["observations"]) == [f"{GH}#21"]


def test_tick_named_missing_train_is_an_error(ws: Path, gh: FakeGitHub) -> None:
    _init(ws, train="nowhere/train.json")
    with pytest.raises(cto_campaign.CampaignError, match="does not exist"):
        cto_campaign.tick(ws)


def test_tick_lost_snapshot_rebaselines_explicitly(ws: Path, gh: FakeGitHub) -> None:
    _init(ws)
    _cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", "7")
    gh.open(7)
    cto_campaign.tick(ws)
    cto_campaign.snapshot_path(ws).unlink()
    gh.open(7, head=SHA_B)
    lines = cto_campaign.tick(ws)["lines"]
    assert lines == [f"NEW {GH}#7 open head bbbbbbb board=wait mergeable=blocked"]


def test_tick_json_output_grants_no_permission(
    ws: Path, gh: FakeGitHub, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    capsys.readouterr()
    assert _cli(ws, "tick", "--json") == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "l9.cto-campaign-tick/v1"
    assert payload["grants_permission"] is False
    assert payload["changed"] is False
    assert "list_sessions" in payload["reminder"]


def test_checkin_text_is_fixed_and_offline(ws: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _cli(ws, "tick", "--checkin-text") == 0
    text = capsys.readouterr().out.strip()
    assert text.startswith(cto_campaign.CHECKIN_PREFIX)
    assert f'cto_campaign.py" --workspace {ws.resolve()} tick and act' in text
    assert text.endswith("and act on its delta.")
    assert text == cto_campaign.checkin_text(ws.resolve())


def _checkin_intel_argv(text: str) -> list[str]:
    """The argv of the shared-intelligence read step, after the interpreter and script."""
    step = text.removeprefix(cto_campaign.CHECKIN_PREFIX).split(cto_campaign.CHECKIN_TICK)[0]
    tokens = shlex.split(step)
    assert tokens[0].endswith("/.venv/bin/python"), tokens
    assert tokens[1].endswith("/ops/scripts/intelligence_index.py"), tokens
    return tokens[2:]


def test_checkin_reads_shared_intelligence_before_the_tick(ws: Path) -> None:
    """FP-4: the read step comes first and names the index reader the repository ships."""
    text = cto_campaign.checkin_text(ws.resolve())
    assert text.index("intelligence_index.py") < text.index("cto_campaign.py")
    assert _checkin_intel_argv(text) == ["latest"]
    script = Path(cto_campaign.__file__).resolve().parents[2] / "ops/scripts/intelligence_index.py"
    assert script.is_file()
    assert cto_campaign.INTEL_SCRIPT.endswith("/ops/scripts/intelligence_index.py")


def _checkin_argv(text: str) -> list[str]:
    """The argv the check-in line tells the CTO to run, after the interpreter and script."""
    command = text.split(cto_campaign.CHECKIN_TICK, 1)[1].removesuffix(" and act on its delta.")
    tokens = shlex.split(command)
    assert tokens[0].endswith("/.venv/bin/python"), tokens
    assert tokens[1].endswith("/ops/autonomy/cto_campaign.py"), tokens
    return tokens[2:]


def test_emitted_checkin_line_runs_through_the_real_parser(
    tmp_path: Path,
    gh: FakeGitHub,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ws = tmp_path / "work space"  # a space proves the path is quoted, not split
    ws.mkdir()
    _publish_lane_spec(ws, monkeypatch)  # fixture updated for G27
    _init(ws)
    _cli(
        ws,
        "pool",
        "set",
        "--agent",
        "a",
        "--session",
        "s",
        "--lane",
        "E",
        "--spec",
        LANE_SPEC,
        "--pr",
        "7",
    )
    gh.open(7)
    argv = _checkin_argv(cto_campaign.checkin_text(ws.resolve()))
    assert argv == ["--workspace", str(ws.resolve()), "tick"]
    capsys.readouterr()
    assert cto_campaign.main(argv) == 0
    assert f"NEW {GH}#7 open head aaaaaaa" in capsys.readouterr().out
    assert cto_campaign.load_campaign(ws)["checkin"]["last_tick_at"]


def test_tick_accepts_workspace_after_the_subcommand_and_both_forms_agree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = tmp_path / "ws"
    other = tmp_path / "cwd"
    other.mkdir()
    monkeypatch.chdir(other)  # the top-level default is cwd; neither form may fall back to it
    parser = cto_campaign.build_parser()
    before = parser.parse_args(["--workspace", str(ws), "tick"])
    after = parser.parse_args(["tick", "--workspace", str(ws)])
    assert before.workspace == after.workspace == ws
    assert before.command == after.command == "tick"
    # Given in both places, the subcommand's spelling is the one a scheduled line meant.
    both = parser.parse_args(["--workspace", str(other), "tick", "--workspace", str(ws)])
    assert both.workspace == ws


def test_legacy_checkin_order_still_ticks(
    ws: Path, gh: FakeGitHub, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    capsys.readouterr()
    assert cto_campaign.main(["tick", "--workspace", str(ws)]) == 0
    assert cto_campaign.load_campaign(ws)["checkin"]["last_tick_at"]


def test_delta_of_identical_snapshots_is_empty() -> None:
    snap = {f"{GH}#1": _observation(1, failing=("x",))}
    assert cto_campaign.delta(snap, json.loads(json.dumps(snap))) == []


def test_delta_red_check_is_new_again_on_a_new_head() -> None:
    old = {f"{GH}#1": _observation(1, failing=("x",))}
    new = {f"{GH}#1": _observation(1, head=SHA_B, failing=("x",))}
    new[f"{GH}#1"]["triage"] = {"available": False}
    assert cto_campaign.delta(old, new) == [
        f"HEAD {GH}#1 aaaaaaa -> bbbbbbb",
        f"RED {GH}#1 'x' at bbbbbbb triage=UNAVAILABLE (ci_triage.py absent)",
    ]


# ---------------------------------------------------------------- decisions


def _ask(ws: Path, decision_id: str = "D23", *extra: str) -> int:
    return _cli(
        ws,
        "decide",
        "ask",
        "--id",
        decision_id,
        "--question",
        "Ship the version driver now?",
        "--option",
        "A:Ship now",
        "--option",
        "B:Wait for lane C",
        "--recommended",
        "A",
        *extra,
    )


def test_decision_lifecycle(ws: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _ask(ws) == 0
    asked = capsys.readouterr().out
    assert asked.splitlines() == [
        "D23 — Ship the version driver now?",
        "  1. A: Ship now (recommended)",
        "  2. B: Wait for lane C",
        'Reply with the option key, e.g. "D23: A".',
    ]
    assert _cli(ws, "decide", "pending") == 0
    assert capsys.readouterr().out.strip() == asked.strip()  # re-askable after a restart

    assert (
        _cli(ws, "decide", "answer", "--id", "D23", "--answer", "B", "--note", "after C lands") == 0
    )
    capsys.readouterr()
    assert _cli(ws, "decide", "pending") == 0
    assert capsys.readouterr().out == ""
    assert _cli(ws, "decide", "answer", "--id", "D23", "--answer", "A") == 1  # already answered

    document = json.loads(cto_campaign.decisions_path(ws).read_text())
    cto_campaign.validate(document, cto_campaign.DECISIONS_SCHEMA)
    (decision,) = document["decisions"]
    assert decision["state"] == "answered"
    assert decision["answer"] == "B"
    assert decision["note"] == "after C lands"


def test_decision_ask_rejects_duplicates_and_bad_recommendation(ws: Path) -> None:
    assert _ask(ws) == 0
    assert _ask(ws) == 1
    assert (
        _cli(
            ws,
            "decide",
            "ask",
            "--id",
            "D24",
            "--question",
            "q",
            "--option",
            "A:x",
            "--recommended",
            "Z",
        )
        == 1
    )
    assert _cli(ws, "decide", "ask", "--id", "D25", "--question", "q", "--option", "nocolon") == 1


@pytest.mark.parametrize("bad_id", ["15", "1D", "_D1", ".D", "D 1"])
def test_decision_ask_refuses_an_id_not_starting_with_a_letter_up_front(
    ws: Path, bad_id: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """#1351: the schema wants ^[A-Za-z][A-Za-z0-9_.-]*$; say so before anything else."""
    assert _ask(ws, bad_id) == 1
    err = capsys.readouterr().err
    assert "must start with a letter" in err, err
    assert bad_id in err
    assert cto_campaign._find(cto_campaign.load_decisions(ws), bad_id) is None


def test_decide_ask_help_documents_the_id_format(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        cto_campaign.main(["decide", "ask", "--help"])
    out = " ".join(capsys.readouterr().out.split())
    assert "start with a letter" in out, out


def test_decision_answer_outside_options_needs_free(ws: Path) -> None:
    assert _ask(ws) == 0
    assert _cli(ws, "decide", "answer", "--id", "D23", "--answer", "C") == 1
    assert _cli(ws, "decide", "answer", "--id", "D23", "--answer", "Do both", "--free") == 0


def test_supersede_answered_decision_on_answer(ws: Path) -> None:
    assert _ask(ws, "D1") == 0
    assert _cli(ws, "decide", "answer", "--id", "D1", "--answer", "A") == 0
    assert _ask(ws, "D2", "--supersedes", "D1") == 0
    # D1 stays in force until its replacement is answered.
    assert cto_campaign.load_decisions(ws)["decisions"][0]["state"] == "answered"
    assert _cli(ws, "decide", "answer", "--id", "D2", "--answer", "B") == 0
    d1, d2 = cto_campaign.load_decisions(ws)["decisions"]
    assert (d1["state"], d1["superseded_by"]) == ("superseded", "D2")
    assert d2["supersedes"] == "D1"


def test_supersede_pending_decision_withdraws_it(ws: Path) -> None:
    assert _ask(ws, "D1") == 0
    assert _ask(ws, "D2", "--supersedes", "D1") == 0
    assert [d["id"] for d in cto_campaign.pending(ws)] == ["D2"]


def test_brief_block_is_verbatim_and_omits_superseded(
    ws: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _cli(ws, "decide", "brief") == 0
    assert capsys.readouterr().out.splitlines()[1] == "(none recorded)"
    _ask(ws, "D1")
    _cli(ws, "decide", "answer", "--id", "D1", "--answer", "A")
    _ask(ws, "D2", "--supersedes", "D1")
    _cli(ws, "decide", "answer", "--id", "D2", "--answer", "B", "--note", "operator, 2026-11-23")
    _ask(ws, "D3")  # pending: never in a brief
    capsys.readouterr()
    assert _cli(ws, "decide", "brief") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("OPERATOR DECISIONS (verbatim from decisions.json")
    body = "\n".join(lines[1:])
    assert "D1 " not in body
    assert "D3 " not in body
    assert "D2 [" in body
    assert "  Answer: B — Wait for lane C" in lines
    assert "  Note: operator, 2026-11-23" in lines
    assert "  Supersedes: D1" in lines


def test_decide_json_outputs_grant_no_permission(
    ws: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for argv in (
        ("decide", "ask", "--id", "D9", "--question", "q", "--option", "A:x", "--json"),
        ("decide", "pending", "--json"),
        ("decide", "brief", "--json"),
        ("decide", "answer", "--id", "D9", "--answer", "A", "--json"),
        ("decide", "show"),
    ):
        capsys.readouterr()
        assert _cli(ws, *argv) == 0
        assert json.loads(capsys.readouterr().out)["grants_permission"] is False


def test_decisions_schema_requires_answer_when_answered() -> None:
    document = {
        "schema": "l9.cto-decisions/v1",
        "grants_permission": False,
        "decisions": [
            {
                "id": "D1",
                "asked_at": "t",
                "question": "q",
                "options": [{"key": "A", "text": "x"}],
                "recommended": None,
                "state": "answered",
                "answer": None,
                "answered_at": None,
                "supersedes": None,
            }
        ],
    }
    with pytest.raises(cto_campaign.CampaignError, match="decisions/0/answer"):
        cto_campaign.validate(document, cto_campaign.DECISIONS_SCHEMA)


# ---------------------------------------------------------------- G04a (campaign CG-GOV-FRICTION)
# Lane decision ids, close, tick --all-open and an events digest. The registry-backed
# ledger mirror and HOLD/GO wait on G04b's v2 registry writer.


def _answer(ws: Path, decision_id: str, answer: str = "A") -> int:
    return _cli(ws, "decide", "answer", "--id", decision_id, "--answer", answer)


def _brief_ids(ws: Path, ids: str, capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    capsys.readouterr()
    rc = _cli(ws, "decide", "brief", "--ids", ids)
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def test_decide_brief_ids_emits_exactly_those_decisions(
    ws: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for decision_id in ("D1", "D2", "D6"):
        assert _ask(ws, decision_id) == 0
        assert _answer(ws, decision_id) == 0
    rc, out, _ = _brief_ids(ws, "D1,D6", capsys)
    assert rc == 0
    ids = [line.split(" ", 1)[0] for line in out.splitlines() if line.startswith("D")]
    assert ids == ["D1", "D6"]
    assert "D2" not in out


def test_decide_brief_ids_refuses_an_unanswered_or_unknown_id(
    ws: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _ask(ws, "D1") == 0
    assert _answer(ws, "D1") == 0
    assert _ask(ws, "D3") == 0  # still pending with the operator
    rc, out, err = _brief_ids(ws, "D1,D3", capsys)
    assert rc == 1 and out == ""
    assert "D3 is pending" in err
    rc, out, err = _brief_ids(ws, "D1,D9", capsys)
    assert rc == 1 and "no decision D9" in err


def test_lane_record_carries_decision_ids_and_brief_follows_the_lane(
    ws: Path, registry: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    _claim(registry)
    for decision_id in ("D1", "D2", "D6"):
        assert _ask(ws, decision_id) == 0
        assert _answer(ws, decision_id) == 0
    assert (
        _cli(
            ws,
            "pool",
            "set",
            "--agent",
            "a",
            "--session",
            "s",
            "--lane",
            "G04a",
            "--spec",
            LANE_SPEC,
        )
        == 0
    )
    assert _cli(ws, "lane", "set", "--lane", "G04a", "--decision", "D6", "--decision", "D1") == 0
    entry = cto_campaign.load_campaign(ws)["pool"][0]
    assert entry["decisions"] == ["D6", "D1"]
    capsys.readouterr()
    assert _cli(ws, "decide", "brief", "--lane", "G04a") == 0
    out = capsys.readouterr().out
    ids = [line.split(" ", 1)[0] for line in out.splitlines() if line.startswith("D")]
    assert ids == ["D6", "D1"]


def test_campaign_schema_accepts_entries_without_decision_ids(ws: Path) -> None:
    _init(ws)
    assert (
        _cli(
            ws, "pool", "set", "--agent", "a", "--session", "s", "--lane", "E", "--spec", LANE_SPEC
        )
        == 0
    )
    assert "decisions" not in cto_campaign.load_campaign(ws)["pool"][0]


def _tracked(ws: Path, *prs: int) -> None:
    _init(ws)
    argv = ["pool", "set", "--agent", "a", "--session", "s", "--lane", "E", "--spec", LANE_SPEC]
    for pr in prs:
        argv += ["--pr", str(pr)]
    assert _cli(ws, *argv) == 0


def _close_receipt(ws: Path, heads: dict[str, str], **fields: Any) -> str:
    """A receipt as ``cto_integrate.py run`` writes it; returns its workspace-relative path."""
    doc = {
        "schema": "l9.cto-integration-receipt/v1",
        "grants_permission": False,
        "campaign": "c1",
        "repo": GH,
        "base_ref": "origin/main",
        "base_sha": "d" * 40,
        "candidate": "c1-close",
        "heads": heads,
        "tree_sha": "e" * 40,
        "resolutions": [],
        "results": {
            "static": {"ok": True, "detail": "ok"},
            "suite": {"ok": True, "passed": 3, "failed": 0, "skipped": 0},
            "runtime": None,
        },
        "purpose": "campaign_close",
        "verdict": "pass",
        "created_at": "2026-12-27T00:00:00Z",
        **fields,
    }
    path = ws / f"receipt-{len(list(ws.glob('receipt-*')))}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path.name


def test_close_refuses_an_open_unowned_pr(
    ws: Path, gh: FakeGitHub, capsys: pytest.CaptureFixture[str]
) -> None:
    _tracked(ws, 7, 8)
    gh.open(7)
    gh.pulls[8] = {**gh.pulls[7], "state": "merged"}
    capsys.readouterr()
    assert _cli(ws, "close") == 1
    assert f"{GH}#7" in capsys.readouterr().err
    assert "closed" not in cto_campaign.load_campaign(ws)


def test_close_passes_when_every_pr_is_merged_closed_or_owned(ws: Path, gh: FakeGitHub) -> None:
    _tracked(ws, 7, 8, 9)
    gh.open(7)
    gh.pulls[8] = {**gh.pulls[7], "state": "merged"}
    gh.pulls[9] = {**gh.pulls[7], "state": "closed"}
    receipt = _close_receipt(ws, {"8": SHA_A})
    assert _cli(ws, "close", "--owner", "7=session_next", "--receipt", receipt) == 0
    closed = cto_campaign.load_campaign(ws)["closed"]
    assert closed["handoffs"] == {f"{GH}#7": "session_next"}
    assert closed["at"]


def test_close_with_an_unreadable_pr_is_undetermined(
    ws: Path, gh: FakeGitHub, capsys: pytest.CaptureFixture[str]
) -> None:
    _tracked(ws, 7, 404)
    gh.pulls[7] = {"state": "merged", "head": SHA_A, "mergeable_state": "unknown", "draft": False}
    capsys.readouterr()
    assert _cli(ws, "close") == 3
    assert "undetermined" in capsys.readouterr().err
    assert "closed" not in cto_campaign.load_campaign(ws)


def test_close_owner_for_an_untracked_pr_is_an_error(ws: Path, gh: FakeGitHub) -> None:
    _tracked(ws, 7)
    gh.pulls[7] = {"state": "merged", "head": SHA_A, "mergeable_state": "unknown", "draft": False}
    assert _cli(ws, "close", "--owner", "99=s") == 1


def test_tick_all_open_lists_a_foreign_open_pr_on_the_base(
    ws: Path, gh: FakeGitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _tracked(ws, 7)
    gh.open(7)

    def lister(repo: str) -> list[dict[str, Any]]:
        assert repo == GH
        return [
            {"number": 7, "head": "agent/a/e", "base": "main", "title": "ours"},
            {"number": 1187, "head": "agent/claude/x", "base": "main", "title": "theirs"},
        ]

    monkeypatch.setattr(cto_campaign, "list_open_pulls", lister)
    capsys.readouterr()
    assert _cli(ws, "tick", "--all-open") == 0
    out = capsys.readouterr().out
    assert f"FOREIGN {GH}#1187 head agent/claude/x -> main 'theirs'" in out
    assert f"FOREIGN {GH}#7 " not in out


def test_tick_all_open_unreadable_listing_is_unknown_not_empty(
    ws: Path, gh: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    _tracked(ws, 7)
    gh.open(7)

    def broken(repo: str) -> list[dict[str, Any]]:
        raise cto_campaign.CampaignError("gh api failed: 403")

    monkeypatch.setattr(cto_campaign, "list_open_pulls", broken)
    result = cto_campaign.tick(ws, all_open=True)
    assert result["foreign"] == [f"FOREIGN UNKNOWN {GH}: gh api failed: 403"]


def test_tick_without_all_open_never_lists_foreign_prs(
    ws: Path, gh: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    _tracked(ws, 7)
    gh.open(7)

    def must_not_run(repo: str) -> list[dict[str, Any]]:
        raise AssertionError("listed open PRs without --all-open")

    monkeypatch.setattr(cto_campaign, "list_open_pulls", must_not_run)
    assert "foreign" not in cto_campaign.tick(ws)


_EVENTS = {
    "session_lane_c": {
        "data": [
            {
                "created_at": "2026-12-01T00:10:00Z",
                "data": {
                    "assistant": {
                        "message": {
                            "content": [
                                {
                                    "type": "text",
                                    "text": "Working.\nCTO-STATUS: ready-to-merge 1210 abc",
                                }
                            ]
                        }
                    }
                },
            },
            {
                "created_at": "2026-12-01T00:20:00Z",
                "data": {"tool_progress": {"text": "pytest 63 passed"}},
            },
            {
                "created_at": "2026-11-30T23:00:00Z",
                "data": {"assistant": {"text": "CTO-QUESTION: old question"}},
            },
        ]
    },
    "session_lane_d": {
        "data": [
            {
                "created_at": "2026-12-01T00:30:00Z",
                "data": {"assistant": {"text": "CTO-BLOCKER: x"}},
            },
            {"data": {"assistant": {"text": "CTO-STATUS: undated"}}},
        ]
    },
}


def test_digest_prints_only_cto_lines_per_session(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dump = tmp_path / "events.json"
    dump.write_text(json.dumps(_EVENTS), encoding="utf-8")
    capsys.readouterr()
    rc = cto_campaign.main(["digest", "--events", str(dump), "--since", "2026-12-01T00:00:00Z"])
    assert rc == 0
    out = capsys.readouterr().out.splitlines()
    assert out == [
        "session_lane_c 2026-12-01T00:10:00Z CTO-STATUS: ready-to-merge 1210 abc",
        "session_lane_d 2026-12-01T00:30:00Z CTO-BLOCKER: x",
        "NOTE 1 undated event(s) skipped under --since",
    ]


def test_digest_of_one_session_dump_without_since_keeps_undated(tmp_path: Path) -> None:
    lines = cto_campaign.events_digest(_EVENTS["session_lane_d"], since=None, session="lane-d")
    assert lines == ["lane-d 2026-12-01T00:30:00Z CTO-BLOCKER: x", "lane-d - CTO-STATUS: undated"]


def test_digest_of_an_unreadable_dump_is_an_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dump = tmp_path / "events.json"
    dump.write_text("{not json", encoding="utf-8")
    assert cto_campaign.main(["digest", "--events", str(dump)]) == 1


# ---------------------------------------------------------------- G04a part 2 (on G04b's registry)


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch) -> Any:
    rest = _claims_fakes().FakeRest()
    monkeypatch.setattr(cto_campaign, "registry_rest", lambda: rest)
    return rest


def _claim(rest: Any, campaign: str = "c1", session: str = "session_cto") -> None:
    cto_claims.register(
        rest,
        repo=GH,
        campaign=campaign,
        session=session,
        lane="G04a",
        paths=["ops/autonomy/cto_campaign.py"],
    )


def _record(rest: Any) -> dict[str, Any]:
    return cto_claims.read_records(rest, repo=GH, campaign="c1")


def test_ask_and_answer_mirror_the_ledger_into_the_registry(ws: Path, registry: Any) -> None:
    _init(ws)
    _claim(registry)
    assert _ask(ws, "D1") == 0
    assert [d["state"] for d in _record(registry)["decisions"]] == ["pending"]
    assert _answer(ws, "D1") == 0
    assert _record(registry)["decisions"] == cto_campaign.load_decisions(ws)["decisions"]


def test_ledger_survives_deletion_of_the_local_file(ws: Path, registry: Any) -> None:
    _init(ws)
    _claim(registry)
    for decision_id in ("D1", "D6"):
        assert _ask(ws, decision_id) == 0
        assert _answer(ws, decision_id) == 0
    before = cto_campaign.load_decisions(ws)["decisions"]
    cto_campaign.decisions_path(ws).unlink()
    assert cto_campaign.load_decisions(ws)["decisions"] == []  # the container lost it
    assert _cli(ws, "decide", "restore") == 0
    assert cto_campaign.load_decisions(ws)["decisions"] == before


def test_restore_never_overwrites_a_local_ledger(ws: Path, registry: Any) -> None:
    _init(ws)
    _claim(registry)
    assert _ask(ws, "D1") == 0
    assert _cli(ws, "decide", "restore") == 1


def test_mirror_failure_keeps_the_local_answer_and_exits_4(
    ws: Path, registry: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)

    def refuse_writes(method: str, path: str, body: dict[str, Any]) -> Any:
        raise cto_claims.ClaimsError(f"gh api {path}: HTTP 403 (write refused)")

    registry.send = refuse_writes  # the registry is readable but refuses every write
    capsys.readouterr()
    assert _ask(ws, "D1") == 4
    assert "decide push" in capsys.readouterr().err
    assert [d["id"] for d in cto_campaign.load_decisions(ws)["decisions"]] == ["D1"]


def test_decide_show_remote_reports_a_local_remote_mismatch(
    ws: Path, registry: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    _claim(registry)
    assert _ask(ws, "D1") == 0
    document = cto_campaign.load_decisions(ws)
    document["decisions"][0]["question"] = "edited locally only"
    cto_campaign.save_decisions(ws, document)
    capsys.readouterr()
    assert _cli(ws, "decide", "show", "--remote") == 5
    out = capsys.readouterr().out
    assert f"MISMATCH {GH} D1" in out
    assert _cli(ws, "decide", "push") == 0
    capsys.readouterr()
    assert _cli(ws, "decide", "show", "--remote") == 0


def test_hold_then_release_needs_an_answered_decision(
    ws: Path, registry: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    _claim(registry)
    assert _cli(ws, "hold") == 0
    assert _record(registry)["hold"]["held"] is True
    assert _ask(ws, "D7") == 0
    capsys.readouterr()
    assert _cli(ws, "release", "--decision", "D7") == 1  # pending: refused
    assert "D7 is pending" in capsys.readouterr().err
    assert _cli(ws, "release", "--decision", "D99") == 1  # unknown: refused
    assert _record(registry)["hold"]["held"] is True
    assert _answer(ws, "D7") == 0
    assert _cli(ws, "release", "--decision", "D7") == 0
    hold = _record(registry)["hold"]
    assert hold["held"] is False and hold["released_by"] == "D7"


def _foreign_notice(rest: Any) -> None:
    cto_claims.register(
        rest,
        repo=GH,
        campaign="c-other",
        session="session_other",
        lane="X",
        paths=["ops/autonomy/other.py"],
    )
    cto_claims.notice(
        rest,
        repo=GH,
        campaign="c-other",
        session="session_other",
        kind="interface-change",
        paths=["ops/autonomy/cto_campaign.py"],
        text="cto_claims v2 lands",
    )


def test_tick_prints_a_notice_for_this_campaign_once(
    ws: Path, gh: FakeGitHub, registry: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    _claim(registry)
    _foreign_notice(registry)
    first = _tick_text(ws, capsys)
    assert "NOTICE interface-change from c-other (session_other): cto_claims v2 lands" in first
    assert "NOTICE" not in _tick_text(ws, capsys)


def test_tick_with_an_unreadable_registry_reports_notices_unknown(
    ws: Path, gh: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    _init(ws)

    class Broken:
        def get(self, path: str) -> Any:
            raise cto_claims.ClaimsError("gh api: 403")

        def send(self, method: str, path: str, body: dict[str, Any]) -> Any:
            raise AssertionError("tick never writes the registry")

    monkeypatch.setattr(cto_campaign, "registry_rest", Broken)
    lines = cto_campaign.tick(ws)["lines"]
    assert lines == [f"NOTICE UNKNOWN {GH}: gh api: 403"]


def test_decide_brief_trailer_names_the_lane_decisions(
    ws: Path, registry: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    _init(ws)
    _claim(registry)
    for decision_id in ("D1", "D6"):
        assert _ask(ws, decision_id) == 0
        assert _answer(ws, decision_id) == 0
    assert (
        _cli(
            ws,
            "pool",
            "set",
            "--agent",
            "a",
            "--session",
            "s",
            "--lane",
            "G04a",
            "--spec",
            LANE_SPEC,
        )
        == 0
    )
    assert _cli(ws, "lane", "set", "--lane", "G04a", "--decision", "D1,D6") == 0
    capsys.readouterr()
    assert _cli(ws, "decide", "brief", "--lane", "G04a", "--trailer") == 0
    assert capsys.readouterr().out.strip() == "Decisions: D1, D6"


def test_tick_binds_its_snapshot_to_the_campaign_tick(ws: Path, gh: FakeGitHub) -> None:
    """F-fpintel-03: the snapshot `tick` writes names campaign.json's last_tick_at."""
    _init(ws)
    assert _cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", "5") == 0
    gh.open(5)
    cto_campaign.tick(ws)
    snapshot = json.loads(cto_campaign.snapshot_path(ws).read_text(encoding="utf-8"))
    last = cto_campaign.load_campaign(ws)["checkin"]["last_tick_at"]
    assert last is not None
    assert snapshot["campaign_tick_at"] == last


def _root_cto(ws: Path, monkeypatch: pytest.MonkeyPatch, sid: str = "session_cto") -> None:
    import cto_mode

    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", sid)
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    cto_mode.request(ws, session_id=sid)
    _init(ws)


def test_ledger_add_dispatch_export_import_and_no_mirror(
    ws: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _root_cto(ws, monkeypatch)
    item = cto_campaign.ledger_add(
        ws, kind="plan", request="ship the plan", source_quote="do the plan"
    )
    assert item["id"] == "L-1"
    assert item["authorization"]["status"] == "requested"
    with pytest.raises(cto_campaign.LedgerError, match="LEDGER_NOT_AUTHORIZED"):
        cto_campaign.ledger_dispatch(
            ws, item_id="L-1", to="session_a", send_id="M-1", kind="ASSIGN"
        )
    cto_campaign.ledger_set(
        ws,
        item_id="L-1",
        authorization_status="approved",
        evidence="approved, ship it",
    )
    first = cto_campaign.ledger_dispatch(
        ws, item_id="L-1", to="session_a", send_id="M-1", kind="ASSIGN"
    )
    again = cto_campaign.ledger_dispatch(
        ws, item_id="L-1", to="session_a", send_id="M-1", kind="ASSIGN"
    )
    assert first["send"] == again["send"] == "M-1"
    cto_campaign.ledger_sent(ws, item_id="L-1", send_id="M-1")
    export = tmp_path / "ledger-export.json"
    payload = cto_campaign.ledger_export(ws, export)
    assert payload["ledger"]["items"][0]["id"] == "L-1"
    log = subprocess.run(
        ["git", "-C", str(ws / "cto-ledger"), "log", "--oneline"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "ledger" in log.stdout
    remotes = subprocess.run(
        ["git", "-C", str(ws / "cto-ledger"), "remote"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert remotes.stdout.strip() == ""
    other = tmp_path / "successor"
    other.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=other, check=True)
    subprocess.run(
        ["git", "config", "user.email", "fixture@example.invalid"], cwd=other, check=True
    )
    subprocess.run(["git", "config", "user.name", "fixture"], cwd=other, check=True)
    import cto_mode

    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "session_next")
    cto_mode.request(other, session_id="session_next")
    cto_campaign.main(
        [
            "--workspace",
            str(other),
            "init",
            "--campaign",
            "c1",
            "--cto-session",
            "session_next",
            "--repo",
            GH,
        ]
    )
    imported = cto_campaign.ledger_import(other, export, from_session="session_cto")
    assert imported["items"][0]["id"] == "L-1"
    assert imported["items"][0]["history"]
    again_import = cto_campaign.ledger_import(other, export, from_session="session_cto")
    assert again_import["items"][0]["id"] == "L-1"


def test_ledger_refuses_unverified_caller(ws: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _init(ws)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    with pytest.raises(cto_campaign.LedgerError, match="LEDGER_CALLER_UNVERIFIED"):
        cto_campaign.ledger_add(ws, kind="request", request="x", source_quote="x")


def test_tick_without_tree_or_ledger_stays_quiet_on_sweep(ws: Path, gh: FakeGitHub) -> None:
    _init(ws)
    gh.open(5)
    assert _cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", "5") == 0
    result = cto_campaign.tick(ws)
    assert result["sweep_lines"] == []


def test_tick_tree_prints_session_census(ws: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _root_cto(ws, monkeypatch)
    tree = {
        "data": [
            {"id": "session_cto", "parent_session_id": "", "status": "idle"},
            {
                "id": "session_child",
                "parent_session_id": "session_cto",
                "status": "idle",
                "tags": ["role:coding"],
            },
        ]
    }
    result = cto_campaign.tick(ws, tree=tree, children=tree)
    sessions = [line for line in result["sweep_lines"] if line.startswith("SESSION ")]
    assert any("session_cto" in line for line in sessions)
    assert any("session_child" in line for line in sessions)
    assert any(line.startswith("CAPACITY session_cto ") for line in result["sweep_lines"])


def test_ledger_missing_pointer_is_missing_not_empty(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _root_cto(ws, monkeypatch)
    cto_campaign.ledger_add(ws, kind="request", request="keep", source_quote="keep")
    ledger = ws / "cto-ledger" / "ledger.json"
    ledger.unlink()
    status = cto_campaign.campaign_ledger_status(ws, "session_cto")
    assert status["status"] == "missing"
    assert status["command"] == "ledger recover"
