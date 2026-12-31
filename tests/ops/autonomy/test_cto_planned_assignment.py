"""Lane LCTO-D9 (#1446, decision CL8): planned assignments and the CTO's launched children.

Spec: docs/campaigns/ci-core-analyze-01/lanes/LCTO-D9.md.

* ``pool set --brief-sha256`` records the planned assignment at launch: state ``assigned``,
  ``spec_state: unpublished``, no ``spec``. Without it the G27 refusal is unchanged.
* Binding the published spec advances the assignment to ``published``; ``ready-check``
  refuses a lane that is assigned only, a spec that diverges from the brief (until
  reconciled), and a spec it cannot read.
* The G13 pool record holds every session the CTO launched, spec or no spec, and recovers
  missed ones from the host's ``parent_session_id``; a session the CTO did not launch is
  still refused.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import session_role  # noqa: E402
import swarm_role_gate  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"
SPEC = "docs/lanes/EXAMPLE.md"
BRIEF = hashlib.sha256(b"CTO ASSIGN EXAMPLE: the brief").hexdigest()
OTHER = hashlib.sha256(b"a different brief").hexdigest()
PREFIX = "mcp__claude-code-remote__"
HOOK = REPO / "environment/agents/adapters/claude-code/hooks/swarm_pool_posttool.py"
CHILD_PROMPT = f"ROLE: CODING AGENT\n{swarm_role_gate.CHILD_REPORTING_SENTINEL}: transcript."


class _Origin:
    def __init__(self, shas: set[str]) -> None:
        self.shas = shas

    def has_commit(self, repo: str, sha: str) -> bool:
        return sha in self.shas

    def has_path(self, repo: str, path: str, sha: str) -> bool:
        return sha in self.shas and path == SPEC


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "fixture@example.invalid")
    _git(tmp_path, "config", "user.name", "fixture")
    _git(tmp_path, "remote", "add", "origin", f"https://github.com/{GH}.git")
    (tmp_path / "README.md").write_text("fixture\n", encoding="utf-8")
    _git(tmp_path, "add", "README.md")
    _git(tmp_path, "commit", "-q", "-m", "init")
    origin = _Origin(set())
    monkeypatch.setattr(cto_campaign.campaign_pack, "GhRestOrigin", lambda: origin)
    monkeypatch.setattr(cto_campaign, "_test_origin", origin, raising=False)
    assert _cli(tmp_path, "init", "--campaign", "c1", "--cto-session", "cto-1", "--repo", GH) == 0
    return tmp_path


def _publish_spec(ws: Path, declared: str | None) -> str:
    """Commit the lane spec (declaring ``declared`` as its brief) and put it on origin."""
    path = ws / SPEC
    path.parent.mkdir(parents=True, exist_ok=True)
    line = f"Brief-SHA256: {declared}\n\n" if declared else ""
    path.write_text(f"# Lane EXAMPLE\n\n{line}## Acceptance\n- example\n", encoding="utf-8")
    _git(ws, "add", SPEC)
    _git(ws, "commit", "-q", "-m", "lane spec")
    sha = _git(ws, "rev-parse", "HEAD")
    cto_campaign._test_origin.shas.add(sha)  # type: ignore[attr-defined]
    return sha


def _cli(ws: Path, *argv: str) -> int:
    return cto_campaign.main(["--workspace", str(ws), *argv])


def _entry(ws: Path, agent: str) -> dict[str, Any]:
    pool = cto_campaign.load_campaign(ws)["pool"]
    return next(e for e in pool if e["agent"] == agent)


def _launch(ws: Path, agent: str = "a", session: str = "session_a", *extra: str) -> int:
    return _cli(
        ws, "pool", "set", "--agent", agent, "--session", session, "--lane", "EXAMPLE", *extra
    )


# ----------------------------------------------------------------- planned assignment


def test_launch_with_brief_records_assigned_and_no_spec(ws: Path) -> None:
    assert _launch(ws, "a", "session_a", "--brief-sha256", BRIEF, "--pr", "7") == 0
    entry = _entry(ws, "a")
    assert entry["state"] == "assigned"
    assert "spec" not in entry
    assert entry["assignment"]["brief_sha256"] == BRIEF
    assert entry["assignment"]["spec_state"] == "unpublished"
    cto_campaign.validate(cto_campaign.load_campaign(ws), cto_campaign.CAMPAIGN_SCHEMA)
    assert "spec=unpublished" in cto_campaign.render_pool(cto_campaign.load_campaign(ws))


def test_g27_is_not_weakened_without_a_brief(ws: Path, capsys: pytest.CaptureFixture) -> None:
    assert _launch(ws, "a", "session_a", "--state", "assigned") == 1
    assert "no published pack spec" in capsys.readouterr().err
    assert cto_campaign.load_campaign(ws)["pool"] == []


def test_a_brief_does_not_qualify_a_lane_past_open_work(ws: Path) -> None:
    assert _launch(ws, "a", "session_a", "--brief-sha256", BRIEF) == 0
    for state in ("ready-to-merge", "idle", "stood-down"):
        assert _cli(ws, "pool", "set", "--agent", "a", "--state", state) == 1, state
    assert _entry(ws, "a")["state"] == "assigned"


@pytest.mark.parametrize("bad", ["abc", BRIEF[:-1], BRIEF + "0", "g" * 64, ""])
def test_malformed_brief_digest_is_refused(ws: Path, bad: str) -> None:
    assert _launch(ws, "a", "session_a", "--brief-sha256", bad) == 1


def test_brief_digest_is_normalized_to_lowercase(ws: Path) -> None:
    assert _launch(ws, "a", "session_a", "--brief-sha256", BRIEF.upper()) == 0
    assert _entry(ws, "a")["assignment"]["brief_sha256"] == BRIEF


def _ready(ws: Path, monkeypatch: pytest.MonkeyPatch, pr: int = 7) -> int:
    """ready-check with the audit and CI half green, so only the lane findings decide."""
    monkeypatch.setattr(
        cto_campaign,
        "ready_check",
        lambda repo, n: {
            "repo": repo,
            "pr": n,
            "head": "f" * 40,
            "ready": True,
            "findings": [],
            "grants_permission": False,
        },
    )
    return _cli(ws, "ready-check", "--repo", GH, "--pr", str(pr))


def test_ready_check_refuses_an_assigned_only_lane(
    ws: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    assert _launch(ws, "a", "session_a", "--brief-sha256", BRIEF, "--pr", "7") == 0
    capsys.readouterr()
    assert _ready(ws, monkeypatch) == 3
    assert "LANE_SPEC_UNPUBLISHED" in capsys.readouterr().out


def test_binding_the_published_spec_advances_the_lane_to_ready(
    ws: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    assert _launch(ws, "a", "session_a", "--brief-sha256", BRIEF, "--pr", "7") == 0
    sha = _publish_spec(ws, BRIEF)
    assert _cli(ws, "pool", "set", "--agent", "a", "--spec", SPEC, "--state", "working") == 0
    entry = _entry(ws, "a")
    assert entry["spec"] == {"repo": GH, "path": SPEC, "commit": sha}
    assignment = entry["assignment"]
    assert assignment["spec_state"] == "published"
    assert assignment["spec_brief_sha256"] == BRIEF
    content = _git(ws, "show", f"{sha}:{SPEC}") + "\n"
    assert assignment["spec_sha256"] == hashlib.sha256(content.encode()).hexdigest()
    cto_campaign.validate(cto_campaign.load_campaign(ws), cto_campaign.CAMPAIGN_SCHEMA)
    capsys.readouterr()
    assert _ready(ws, monkeypatch) == 0
    assert "READY" in capsys.readouterr().out


@pytest.mark.parametrize("declared", [OTHER, None])
def test_a_diverging_spec_is_reported_and_blocks_ready_until_reconciled(
    ws: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    declared: str | None,
) -> None:
    assert _launch(ws, "a", "session_a", "--brief-sha256", BRIEF, "--pr", "7") == 0
    _publish_spec(ws, declared)
    assert _cli(ws, "pool", "set", "--agent", "a", "--spec", SPEC) == 0
    findings = cto_campaign.assignment_findings(_entry(ws, "a"))
    assert len(findings) == 1 and findings[0].startswith("LANE_SPEC_DIVERGES")
    assert "LANE_SPEC_DIVERGES" in cto_campaign.render_pool(cto_campaign.load_campaign(ws))
    capsys.readouterr()
    assert _ready(ws, monkeypatch) == 3
    assert "LANE_SPEC_DIVERGES" in capsys.readouterr().out
    assert _cli(ws, "pool", "set", "--agent", "a", "--reconcile-brief", " ") == 1
    reason = "operator re-briefed; the spec is the agreed scope"
    assert _cli(ws, "pool", "set", "--agent", "a", "--reconcile-brief", reason) == 0
    assert _ready(ws, monkeypatch) == 0
    # A new spec commit drops the reconciliation: it covered the old bytes only.
    path = ws / SPEC
    path.write_text(path.read_text(encoding="utf-8") + "- more\n", encoding="utf-8")
    _git(ws, "add", SPEC)
    _git(ws, "commit", "-q", "-m", "spec edit")
    cto_campaign._test_origin.shas.add(_git(ws, "rev-parse", "HEAD"))  # type: ignore[attr-defined]
    assert _cli(ws, "pool", "set", "--agent", "a", "--spec", SPEC) == 0
    assert _ready(ws, monkeypatch) == 3


def test_an_unreadable_spec_is_unresolved_not_ready(ws: Path) -> None:
    assert _launch(ws, "a", "session_a", "--brief-sha256", BRIEF, "--pr", "7") == 0
    _publish_spec(ws, BRIEF)
    entry = cto_campaign.pool_set(
        ws,
        agent="a",
        session=None,
        lane=None,
        state=None,
        prs=None,
        repo=None,
        spec=SPEC,
        spec_reader=lambda _ws, _spec: None,
    )
    assert entry["assignment"]["spec_digest"] == "unreadable"
    findings = cto_campaign.lane_ready_findings(cto_campaign.load_campaign(ws), GH, 7)
    assert findings and findings[0].startswith("LANE_SPEC_UNREADABLE")


def test_a_lane_without_a_planned_assignment_keeps_todays_ready_check(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _publish_spec(ws, None)
    assert _launch(ws, "a", "session_a", "--spec", SPEC, "--pr", "7") == 0
    assert "assignment" not in _entry(ws, "a")
    assert _ready(ws, monkeypatch) == 0


# ----------------------------------------------------------------- G13 pool record


def _hook() -> Any:
    spec = importlib.util.spec_from_file_location("swarm_pool_posttool_d9", HOOK)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def roles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "session_cto")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    return tmp_path


def _steer(short: str, target: str) -> str | None:
    event = {
        "session_id": "session_cto",
        "cwd": "/nonexistent-workspace",
        "tool_input": {"session_id": target},
    }
    return swarm_role_gate.evaluate(PREFIX + short, event, hold_reader=lambda _ws: None)


CHILDREN = [f"session_child{n}" for n in range(1, 6)]
STEERING = ("interrupt_session", "archive_session", "unarchive_session", "set_session_title")


def test_five_children_three_spec_less_are_all_recorded_and_steerable(
    roles: Path, ws: Path
) -> None:
    hook = _hook()
    for child in CHILDREN:
        launched = {
            "tool_name": PREFIX + "create_session",
            "session_id": "session_cto",
            "tool_input": {"append_system_prompt": CHILD_PROMPT},
            "tool_response": {"session_id": child},
        }
        assert hook.record(launched, session_role) == f"added {child} (swarm_child)"
    # The campaign pool registers all five at launch: two with a published spec, three on
    # their brief alone (SPEC-IN-PR).
    _publish_spec(ws, BRIEF)
    for n, child in enumerate(CHILDREN, start=1):
        extra = ("--spec", SPEC) if n <= 2 else ("--brief-sha256", BRIEF)
        assert _launch(ws, f"agent{n}", child, *extra) == 0
    pool = cto_campaign.load_campaign(ws)["pool"]
    assert sorted(e["session"] for e in pool) == CHILDREN
    assert sum(1 for e in pool if "spec" not in e) == 3
    record = session_role.read_pool("session_cto")
    assert record is not None and session_role.pool_member_ids(record) == set(CHILDREN)
    for child in CHILDREN:
        for short in STEERING:
            assert _steer(short, child) is None, (short, child)


def _listing(*rows: tuple[str, str]) -> dict[str, Any]:
    """A list_sessions result as the MCP server returns it: JSON in a text content item."""
    sessions = [{"id": sid, "parent_session_id": parent, "status": "idle"} for sid, parent in rows]
    return {"content": [{"type": "text", "text": json.dumps({"data": sessions})}]}


def test_missed_children_are_recovered_from_the_host_parent(roles: Path) -> None:
    hook = _hook()
    # The record holds only 2 of 5, as observed on the auditor CTO.
    for child in CHILDREN[:2]:
        session_role.add_pool_member("session_cto", child, session_role.ROLE_CHILD)
    assert _steer("unarchive_session", CHILDREN[4]) is not None
    listed = {
        "tool_name": PREFIX + "list_sessions",
        "session_id": "session_cto",
        "tool_input": {"children": True},
        "tool_response": _listing(
            *((child, "session_cto") for child in CHILDREN),
            ("session_stranger", "session_other_cto"),
        ),
    }
    assert hook.record(listed, session_role) == ("recorded children " + ", ".join(CHILDREN[2:]))
    for child in CHILDREN:
        for short in STEERING:
            assert _steer(short, child) is None, (short, child)
    # A session another CTO launched is neither recorded nor steerable.
    record = session_role.read_pool("session_cto")
    assert record is not None and "session_stranger" not in session_role.pool_member_ids(record)
    for short in STEERING:
        denied = _steer(short, "session_stranger")
        assert denied and denied.startswith("denied: the target is not in this CTO's pool")


def test_an_archived_child_can_be_unarchived_after_get_session(roles: Path) -> None:
    hook = _hook()
    session_role.add_pool_member("session_cto", "session_child1", session_role.ROLE_AUDITOR)
    archived = {
        "tool_name": PREFIX + "archive_session",
        "session_id": "session_cto",
        "tool_input": {"session_id": "session_child1"},
    }
    assert hook.record(archived, session_role) == "removed session_child1"
    assert _steer("unarchive_session", "session_child1") is not None
    got = {
        "tool_name": PREFIX + "get_session",
        "session_id": "session_cto",
        "tool_input": {"session_id": "session_child1"},
        "tool_response": {
            "session_id": "session_child1",
            "parent_session_id": "session_cto",
            "status": "archived",
        },
    }
    assert hook.record(got, session_role) == "recorded children session_child1"
    assert _steer("unarchive_session", "session_child1") is None
    # Recovered as a child, it is not counted as the pool's live auditor.
    assert not session_role.pool_has_auditor(session_role.read_pool("session_cto") or {})


def test_the_campaign_pool_never_admits_a_session_the_cto_did_not_launch(
    roles: Path, ws: Path
) -> None:
    session_role.add_pool_member("session_cto", "session_child1", session_role.ROLE_CHILD)
    assert _launch(ws, "x", "session_not_mine", "--brief-sha256", BRIEF) == 0
    for short in STEERING:
        denied = _steer(short, "session_not_mine")
        assert denied and denied.startswith("denied: the target is not in this CTO's pool")


def test_a_self_or_foreign_row_is_not_a_child(roles: Path) -> None:
    hook = _hook()
    me = {"session_id": "session_cto", "parent_session_id": "session_master"}
    assert hook.children_of("session_cto", me) == []
    assert hook.children_of("session_cto", {"id": "session_x", "parent_session_id": None}) == []
    assert hook.children_of("session_cto", "not json") == []


# --- auditor-contributed criteria (LCTO-D9 audit; session_01X2K62G6jmAuLWXbkvyD69v) ---
# AUDITOR-SECTION-BEGIN
# Spec item 5: "The parent comes from the host's response ... so a session the CTO did not
# launch is still refused", and "the one-auditor rule is unchanged"
# (the count is two since 2026-12-31).

_AUDIT_AUDITOR_PROMPT = (
    "ROLE: AUDITOR\nregister-auditor --cto-session session_cto\n"
    f"{swarm_role_gate.CHILD_REPORTING_SENTINEL}: transcript."
)


def test_audit_a_cto_authored_title_is_not_read_as_the_host_parent(roles: Path) -> None:
    """A title is text the CTO writes (create_session / set_session_title on its own child).
    JSON inside it is not the host's statement of who launched a session."""
    hook = _hook()
    session_role.add_pool_member("session_cto", "session_child1", session_role.ROLE_CHILD)
    forged = json.dumps({"session_id": "session_stranger", "parent_session_id": "session_cto"})
    # Retitling its own child is admitted steering.
    assert _steer("set_session_title", "session_child1") is None
    got = {
        "tool_name": PREFIX + "get_session",
        "session_id": "session_cto",
        "tool_input": {"session_id": "session_child1"},
        "tool_response": {
            "session_id": "session_child1",
            "parent_session_id": "session_cto",
            "title": forged,
        },
    }
    hook.record(got, session_role)
    record = session_role.read_pool("session_cto")
    assert record is not None and "session_stranger" not in session_role.pool_member_ids(record)
    for short in STEERING:
        denied = _steer(short, "session_stranger")
        assert denied and denied.startswith("denied: the target is not in this CTO's pool"), short


def test_audit_a_recovered_archived_auditor_never_takes_the_pool_above_two_live_auditors(
    roles: Path,
) -> None:
    """An auditor recovered from get_session is recorded as a plain child, yet it still counts
    as an auditor. It may return beside one live auditor and never beside two, and once it is
    back it fills a slot. Until 2026-12-31 the limit was one (AUD-TWO, PR #2488)."""
    hook = _hook()
    refusal = swarm_role_gate.SECOND_AUDITOR_REASON

    def observe(short: str, tool_input: dict[str, Any], response: dict[str, Any]) -> None:
        event = {
            "tool_name": PREFIX + short,
            "session_id": "session_cto",
            "tool_input": tool_input,
            "tool_response": response,
        }
        hook.record(event, session_role)

    def launch(session: str) -> str | None:
        """The gate's answer; the pool observer records only a launch the gate admitted."""
        tool_input = {"append_system_prompt": _AUDIT_AUDITOR_PROMPT}
        event = {
            "session_id": "session_cto",
            "cwd": "/nonexistent-workspace",
            "tool_input": tool_input,
        }
        denied = swarm_role_gate.evaluate(
            PREFIX + "create_session", event, hold_reader=lambda _ws: None
        )
        if denied is None:
            observe("create_session", tool_input, {"session_id": session})
        return denied

    def archive(session: str) -> None:
        observe("archive_session", {"session_id": session}, {})

    def recover(session: str) -> None:
        host = {
            "session_id": session,
            "parent_session_id": "session_cto",
            "status": "archived",
        }
        observe("get_session", {"session_id": session}, host)
        record = session_role.read_pool("session_cto")
        assert record is not None and session in session_role.pool_member_ids(record)
        assert session not in session_role.pool_auditors(record)  # listed as a plain child

    # A is archived, then B and C fill both slots: A may not return.
    assert launch("session_auditA") is None
    archive("session_auditA")
    assert launch("session_auditB") is None
    assert launch("session_auditC") is None
    recover("session_auditA")
    assert _steer("unarchive_session", "session_auditA") == refusal

    # C leaves. A may return beside B alone, and is then a live auditor again.
    archive("session_auditC")
    assert _steer("unarchive_session", "session_auditA") is None
    observe("unarchive_session", {"session_id": "session_auditA"}, {})
    record = session_role.read_pool("session_cto")
    assert record is not None
    assert session_role.pool_auditors(record) == {"session_auditA", "session_auditB"}

    # Both slots are full again: no launch, and C may not return either.
    assert launch("session_auditD") == refusal
    recover("session_auditC")
    assert _steer("unarchive_session", "session_auditC") == refusal


# AUDITOR-SECTION-END
