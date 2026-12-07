"""CTO-PATHS-GRANT: a master CTO grants a lane CTO paths; the gate honours only that grant.

Lane spec ``docs/campaigns/CG-ARC-01/lanes/CTO-PATHS-GRANT.md``. Defect (Memory CTO, routed by
the master): the gate read ``cto_paths`` from campaign.json, the schema had no such field, so
no schema-valid campaign could carry a grant and nothing could write one.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import cto_campaign  # noqa: E402
import session_role  # noqa: E402

MASTER = "session_master"
LANE = "session_lane"
GH = "Quantum-L9/Cursor-Governance"


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    for name in session_role.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("CLAUDE_CODE_REMOTE_SESSION_ID", raising=False)
    root = tmp_path / "lane"
    root.mkdir()
    # A lane checkout: the gate judges a path relative to its repository root.
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    cto_campaign.init_campaign(
        root,
        campaign="c1",
        cto_session=LANE,
        repos=[GH],
        train=None,
        cadence_min=10,
        force=False,
    )
    return root


def _grant(**overrides: Any) -> dict[str, Any]:
    grant = {
        "grantor": MASTER,
        "grantee": LANE,
        "paths": ["docs/campaigns/**"],
        "granted_at": "2026-12-07T06:00:00Z",
    }
    grant.update(overrides)
    return grant


def _write_grants(ws: Path, grants: list[Any]) -> None:
    path = cto_campaign.campaign_path(ws)
    document = json.loads(path.read_text(encoding="utf-8"))
    document["cto_paths"] = grants
    path.write_text(json.dumps(document), encoding="utf-8")


def _write_allowed(ws: Path, rel: str, session: str = LANE) -> bool:
    target = ws / rel
    return gate.evaluate(
        "Write",
        {"file_path": str(target), "content": "x\n"},
        cwd=ws,
        env={},
        session_id=session,
        is_child=lambda _sid: False,
        role_of=lambda _sid: "cto",
    ).allow


# --- schema ----------------------------------------------------------------------------


def test_a_campaign_carrying_a_grant_is_schema_valid(ws: Path) -> None:
    _write_grants(ws, [_grant()])
    cto_campaign.validate(cto_campaign.load_campaign(ws), cto_campaign.CAMPAIGN_SCHEMA)


@pytest.mark.parametrize(
    "bad",
    [
        "docs/campaigns/**",
        {"grantor": MASTER, "grantee": LANE, "paths": ["docs/**"]},
        _grant(paths=[]),
        _grant(extra="x"),
        _grant(grantor=""),
    ],
    ids=["bare-string", "no-granted_at", "no-paths", "extra-key", "empty-grantor"],
)
def test_a_malformed_grant_is_schema_invalid(ws: Path, bad: Any) -> None:
    document = cto_campaign.load_campaign(ws)
    document["cto_paths"] = [bad]
    with pytest.raises(cto_campaign.CampaignError):
        cto_campaign.validate(document, cto_campaign.CAMPAIGN_SCHEMA)


# --- writer ----------------------------------------------------------------------------


def test_grant_paths_stamps_the_running_session_as_grantor(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cto_campaign, "granting_session", lambda: MASTER)
    entry = cto_campaign.grant_paths(ws, grantee=LANE, paths=["docs/campaigns/**"])
    assert entry["grantor"] == MASTER and entry["grantee"] == LANE
    again = cto_campaign.grant_paths(ws, grantee=LANE, paths=["docs/roadmap/**"])
    assert again["paths"] == ["docs/campaigns/**", "docs/roadmap/**"]
    document = cto_campaign.load_campaign(ws)
    assert len(document["cto_paths"]) == 1
    cto_campaign.validate(document, cto_campaign.CAMPAIGN_SCHEMA)


def test_grant_paths_refuses_a_self_grant(ws: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cto_campaign, "granting_session", lambda: LANE)
    with pytest.raises(cto_campaign.CampaignError, match="self-grant"):
        cto_campaign.grant_paths(ws, grantee=LANE, paths=["docs/**"])
    assert "cto_paths" not in cto_campaign.load_campaign(ws)


@pytest.mark.parametrize("bad", ["/etc/passwd", "../outside/**", "docs/../../x", " "])
def test_grant_paths_refuses_paths_outside_the_repository(
    ws: Path, monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    monkeypatch.setattr(cto_campaign, "granting_session", lambda: MASTER)
    with pytest.raises(cto_campaign.CampaignError):
        cto_campaign.grant_paths(ws, grantee=LANE, paths=[bad])


def test_grant_paths_needs_a_known_session(ws: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cto_campaign, "granting_session", lambda: "")
    with pytest.raises(cto_campaign.CampaignError, match="grantor"):
        cto_campaign.grant_paths(ws, grantee=LANE, paths=["docs/**"])


def test_grant_paths_cli_has_no_grantor_flag(ws: Path) -> None:
    with pytest.raises(SystemExit):
        cto_campaign.main(
            [
                "--workspace",
                str(ws),
                "grant-paths",
                "--grantee",
                LANE,
                "--path",
                "docs/**",
                "--grantor",
                MASTER,
            ]
        )


# --- gate ------------------------------------------------------------------------------


def test_a_master_grant_opens_the_granted_path_only(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _write_grants(ws, [_grant()])
    assert _write_allowed(ws, "docs/campaigns/pack.md")
    assert not _write_allowed(ws, "ops/autonomy/x.py")


def test_a_self_grant_is_denied(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _write_grants(ws, [_grant(grantor=LANE)])
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_a_grant_from_another_session_is_denied(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _write_grants(ws, [_grant(grantor="session_other_master")])
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_a_grant_to_another_cto_is_denied(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _write_grants(ws, [_grant(grantee="session_other_lane")])
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_a_cto_with_no_registered_master_gets_nothing(ws: Path) -> None:
    _write_grants(ws, [_grant()])
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


@pytest.mark.parametrize(
    "bad",
    [
        "docs/campaigns/**",
        {"grantor": MASTER, "grantee": LANE, "paths": ["docs/campaigns/**"]},
        _grant(paths="docs/campaigns/**"),
        _grant(paths=[]),
        _grant(extra="x"),
    ],
    ids=["legacy-bare-path", "no-granted_at", "paths-not-a-list", "no-paths", "extra-key"],
)
def test_a_malformed_grant_is_denied(ws: Path, bad: Any) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _write_grants(ws, [bad])
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_an_unreadable_campaign_is_denied(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    cto_campaign.campaign_path(ws).write_text("{not json", encoding="utf-8")
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_the_grant_widens_nothing_else(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _write_grants(ws, [_grant()])
    # .l9 state and the CTO's own briefs stay writable; any other path stays closed.
    assert _write_allowed(ws, ".l9/cto-mode/x.json")
    assert _write_allowed(ws, f"docs/roadmap/end-session-briefs/{LANE}/03.md")
    assert not _write_allowed(ws, "docs/roadmap/end-session-briefs/session_other/03.md")
    assert not _write_allowed(ws, "governance/cto-mode/MODE.yaml")


# --- audit F1, gate half: the grantee never writes the grant file ------------------------


def _bash_allowed(ws: Path, command: str, role: str = "cto") -> bool:
    return gate.evaluate(
        "Bash",
        {"command": command},
        cwd=ws,
        env={},
        session_id=LANE,
        is_child=lambda _sid: False,
        role_of=lambda _sid: role,
    ).allow


def test_a_cto_file_tool_write_to_the_grant_file_is_denied(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    assert not _write_allowed(ws, ".l9/cto-mode/campaign.json")
    edit = gate.evaluate(
        "Edit",
        {
            "file_path": str(ws / ".l9/cto-mode/campaign.json"),
            "old_string": "{",
            "new_string": "{",
        },
        cwd=ws,
        env={},
        session_id=LANE,
        is_child=lambda _sid: False,
        role_of=lambda _sid: "cto",
    )
    assert not edit.allow
    # The rest of .l9 stays the CTO's to write.
    assert _write_allowed(ws, ".l9/cto-mode/decisions.json")


@pytest.mark.parametrize(
    "command",
    [
        "echo '{}' > .l9/cto-mode/campaign.json",
        "printf x >> ./.l9/cto-mode/campaign.json",
        "cd .l9 && echo x > cto-mode/campaign.json",
        "echo x | tee .l9/cto-mode/campaign.json",
        "cp /tmp/forged.json .l9/cto-mode/campaign.json",
        "sed -i s/a/b/ .l9/cto-mode/campaign.json",
        "python3 - <<'PY'\nopen('.l9/cto-mode/campaign.json', 'w').write('{}')\nPY",
    ],
    ids=["redirect", "append", "relative-after-cd", "tee", "cp", "sed-i", "python-heredoc"],
)
def test_a_cto_bash_write_to_the_grant_file_is_denied(ws: Path, command: str) -> None:
    assert not _bash_allowed(ws, command)


@pytest.mark.parametrize(
    "command",
    [
        "cat .l9/cto-mode/campaign.json",
        "grep cto_paths .l9/cto-mode/campaign.json",
        "python3 ops/autonomy/cto_campaign.py pool show",
        "git show HEAD:.l9/cto-mode/campaign.json",
    ],
    ids=["cat", "grep", "cto-campaign", "git-show"],
)
def test_a_cto_may_still_read_the_grant_file(ws: Path, command: str) -> None:
    assert _bash_allowed(ws, command)


def test_the_grant_file_rule_binds_only_a_cto(ws: Path) -> None:
    assert _bash_allowed(ws, "echo '{}' > .l9/cto-mode/campaign.json", role="swarm_child")
