"""CTO-PATHS-GRANT: a master CTO grants a lane CTO paths; the gate honours only that grant.

Lane spec ``docs/campaigns/CG-ARC-01/lanes/CTO-PATHS-GRANT.md``. A grant lives only in the
master-authored ``docs/campaigns/<campaign>/cto-grants.json`` as committed at the fetched
``origin/main``; the gate never reads the working tree or an environment variable for it, and
a registered CTO never writes its local ``.l9/cto-mode/campaign.json`` by hand.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import cto_campaign  # noqa: E402
import session_role  # noqa: E402

MASTER = "session_master"
LANE = "session_lane"
CAMPAIGN = "c1"
GH = "Quantum-L9/Cursor-Governance"
GRANTS_REL = f"docs/campaigns/{CAMPAIGN}/cto-grants.json"
SCHEMA = json.loads(
    (REPO / "governance" / "cto-mode" / "schemas" / "cto-grants.schema.json").read_text(
        encoding="utf-8"
    )
)


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    for name in session_role.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "README.md").write_text("lane\n", encoding="utf-8")
    _git(root, "add", "README.md")
    _git(root, "commit", "-q", "-m", "init")
    cto_campaign.init_campaign(
        root,
        campaign=CAMPAIGN,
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


def _document(grants: list[Any], **overrides: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "schema": "l9.cto-grants/v1",
        "campaign": CAMPAIGN,
        "grants": grants,
    }
    document.update(overrides)
    return document


def _commit_to_origin_main(root: Path, document: Any, *, raw: str | None = None) -> None:
    """Commit the grant file and point the fetched origin/main at that commit."""
    path = root / GRANTS_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(raw if raw is not None else json.dumps(document), encoding="utf-8")
    _git(root, "add", GRANTS_REL)
    _git(root, "commit", "-q", "-m", "master: cto grants")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")


def _write_allowed(ws: Path, rel: str, session: str = LANE) -> bool:
    return gate.evaluate(
        "Write",
        {"file_path": str(ws / rel), "content": "x\n"},
        cwd=ws,
        env={},
        session_id=session,
        is_child=lambda _sid: False,
        role_of=lambda _sid: "cto",
    ).allow


# --- the grant file's schema -------------------------------------------------------------


def test_a_grant_file_validates() -> None:
    jsonschema.validate(_document([_grant()]), SCHEMA)


@pytest.mark.parametrize(
    "document",
    [
        _document(["docs/campaigns/**"]),
        _document([{"grantor": MASTER, "grantee": LANE, "paths": ["docs/**"]}]),
        _document([_grant(paths=[])]),
        _document([_grant(extra="x")]),
        _document([_grant(grantor="")]),
        _document([_grant()], extra="x"),
        _document([_grant()], schema="l9.cto-grants/v2"),
        _document([_grant()], campaign="../x"),
    ],
    ids=[
        "bare-string",
        "no-granted_at",
        "no-paths",
        "grant-extra-key",
        "empty-grantor",
        "document-extra-key",
        "wrong-schema",
        "bad-campaign",
    ],
)
def test_a_malformed_grant_file_is_schema_invalid(document: dict[str, Any]) -> None:
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(document, SCHEMA)


def test_the_local_campaign_record_carries_no_grants(ws: Path) -> None:
    document = cto_campaign.load_campaign(ws)
    document["cto_paths"] = [_grant()]
    with pytest.raises(cto_campaign.CampaignError):
        cto_campaign.validate(document, cto_campaign.CAMPAIGN_SCHEMA)


def test_no_writer_stamps_a_grantor() -> None:
    assert not hasattr(cto_campaign, "grant_paths")
    assert not hasattr(cto_campaign, "granting_session")
    with pytest.raises(SystemExit):
        cto_campaign.build_parser().parse_args(["grant-paths", "--grantee", LANE])


# --- the gate: committed grants only ----------------------------------------------------


def test_a_grant_committed_to_origin_main_is_honoured(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _commit_to_origin_main(ws, _document([_grant()]))
    assert _write_allowed(ws, "docs/campaigns/pack.md")
    assert not _write_allowed(ws, "ops/autonomy/x.py")


def test_an_unreadable_origin_main_denies(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    path = ws / GRANTS_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_document([_grant()])), encoding="utf-8")
    _git(ws, "add", GRANTS_REL)
    _git(ws, "commit", "-q", "-m", "local only: no origin/main ref")
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_a_working_tree_only_grant_denies(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _commit_to_origin_main(ws, _document([_grant(paths=["docs/other/**"])]))
    (ws / GRANTS_REL).write_text(json.dumps(_document([_grant()])), encoding="utf-8")
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_a_grant_missing_from_origin_main_denies(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _git(ws, "update-ref", "refs/remotes/origin/main", "HEAD")
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


@pytest.mark.parametrize(
    ("document", "raw"),
    [
        (None, "{not json"),
        (_document([_grant()], schema="l9.cto-grants/v2"), None),
        (_document([_grant()], campaign="c2"), None),
        (_document([_grant()], extra="x"), None),
        (_document([_grant(), "docs/campaigns/**"]), None),
        (_document([_grant(paths="docs/campaigns/**")]), None),
        ({"grants": [_grant()]}, None),
    ],
    ids=[
        "not-json",
        "wrong-schema",
        "other-campaign",
        "extra-key",
        "bare-path-entry",
        "paths-not-a-list",
        "no-header",
    ],
)
def test_a_malformed_committed_file_denies(ws: Path, document: Any, raw: str | None) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _commit_to_origin_main(ws, document, raw=raw)
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


@pytest.mark.parametrize(
    "grant",
    [_grant(grantor=LANE), _grant(grantor="session_other_master"), _grant(grantee="session_x")],
    ids=["self-grant", "wrong-grantor", "other-grantee"],
)
def test_a_committed_grant_for_someone_else_denies(ws: Path, grant: dict[str, Any]) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _commit_to_origin_main(ws, _document([grant]))
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_a_cto_with_no_registered_master_gets_nothing(ws: Path) -> None:
    _commit_to_origin_main(ws, _document([_grant()]))
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_an_unresolved_campaign_denies(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _commit_to_origin_main(ws, _document([_grant()]))
    cto_campaign.campaign_path(ws).write_text("{not json", encoding="utf-8")
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_a_git_read_past_its_budget_denies(ws: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _commit_to_origin_main(ws, _document([_grant()]))

    def too_slow(*args: object, **kwargs: object) -> object:
        raise session_role.AuthorshipBudgetExceeded("git show ran past the budget")

    monkeypatch.setattr(session_role, "_git_bounded", too_slow)
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_an_environment_variable_grants_nothing(ws: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", MASTER)
    cto_campaign.campaign_path(ws).write_text(
        json.dumps({**cto_campaign.load_campaign(ws), "cto_paths": [_grant()]}), encoding="utf-8"
    )
    assert not _write_allowed(ws, "docs/campaigns/pack.md")


def test_the_grant_widens_nothing_else(ws: Path) -> None:
    session_role.register_cto(MASTER, session_id=LANE)
    _commit_to_origin_main(ws, _document([_grant()]))
    # .l9 state and the CTO's own briefs stay writable; any other path stays closed.
    assert _write_allowed(ws, ".l9/cto-mode/x.json")
    assert _write_allowed(ws, f"docs/roadmap/end-session-briefs/{LANE}/03.md")
    assert not _write_allowed(ws, "docs/roadmap/end-session-briefs/session_other/03.md")
    assert not _write_allowed(ws, "governance/cto-mode/MODE.yaml")


# --- defence in depth: the CTO never writes its local campaign record ---------------------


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


def test_a_cto_file_tool_write_to_the_campaign_record_is_denied(ws: Path) -> None:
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
def test_a_cto_bash_write_to_the_campaign_record_is_denied(ws: Path, command: str) -> None:
    assert not _bash_allowed(ws, command)


@pytest.mark.parametrize(
    "command",
    [
        "cat .l9/cto-mode/campaign.json",
        "grep campaign .l9/cto-mode/campaign.json",
        "python3 ops/autonomy/cto_campaign.py pool show",
        "git show HEAD:.l9/cto-mode/campaign.json",
    ],
    ids=["cat", "grep", "cto-campaign", "git-show"],
)
def test_a_cto_may_still_read_the_campaign_record(ws: Path, command: str) -> None:
    assert _bash_allowed(ws, command)


def test_the_campaign_record_rule_binds_only_a_cto(ws: Path) -> None:
    assert _bash_allowed(ws, "echo '{}' > .l9/cto-mode/campaign.json", role="swarm_child")
