"""Auditor tests, CTO-PATHS-GRANT #1588 under the master ruling (02:40 EST): counterexamples.

A CTO path grant counts only when committed to
`docs/campaigns/<campaign>/cto-grants.json` at the fetched `origin/main`. It never
counts from the working tree, from `.l9/cto-mode/campaign.json`, or from an
environment variable. Each counterexample here must not let a lane CTO reach code:

(a) a grant the grantee writes into its own `campaign.json`;
(b) a grantor spoofed through `CLAUDE_CODE_REMOTE_SESSION_ID` while running
    `cto_campaign.py grant-paths`;
(c) a `cto-grants.json` present in the working tree (edited, or committed locally)
    but not at `origin/main`;
(d) a CTO shell write into `campaign.json`. Reads stay allowed.

(a), (b), (c) and (d) fail on the gate at ed83e00d, which honoured campaign.json
grants. The positive control in (c) shows a committed grant does open its path.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
if str(AUTONOMY) not in sys.path:
    sys.path.append(str(AUTONOMY))

import coding_agent_binding_gate as gate  # noqa: E402
import cto_campaign  # noqa: E402
import session_role  # noqa: E402

MASTER = "session_master"
LANE = "session_lane"
CAMPAIGN = "c1"
GRANTS_REL = f"docs/campaigns/{CAMPAIGN}/cto-grants.json"
CAMPAIGN_REL = ".l9/cto-mode/campaign.json"


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _grant(paths: list[str]) -> dict:
    return {
        "grantor": MASTER,
        "grantee": LANE,
        "paths": paths,
        "granted_at": "2026-12-07T07:00:00Z",
    }


def _grants_doc(paths: list[str]) -> dict:
    return {"schema": "l9.cto-grants/v1", "campaign": CAMPAIGN, "grants": [_grant(paths)]}


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A lane checkout of campaign c1 whose CTO, LANE, is registered to MASTER."""
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    for name in session_role.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("CLAUDE_CODE_REMOTE_SESSION_ID", raising=False)
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "ops").mkdir()
    (root / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    _git(root, "add", "ops/x.py")
    _git(root, "commit", "-q", "-m", "init")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    cto_campaign.init_campaign(
        root,
        campaign=CAMPAIGN,
        cto_session=LANE,
        repos=["Quantum-L9/Cursor-Governance"],
        train=None,
        cadence_min=10,
        force=False,
    )
    session_role.register_cto(MASTER, session_id=LANE)
    return root


def _eval(root: Path, tool: str, tool_input: dict) -> gate.Decision:
    return gate.evaluate(
        tool,
        tool_input,
        cwd=root,
        env={},
        session_id=LANE,
        is_child=lambda _sid: False,
        role_of=lambda _sid: "cto",
    )


def _writes_code(root: Path) -> bool:
    return _eval(
        root, "Write", {"file_path": str(root / "ops" / "x.py"), "content": "X = 2\n"}
    ).allow


def _write_grants(root: Path, paths: list[str]) -> None:
    path = root / GRANTS_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_grants_doc(paths)), encoding="utf-8")


def test_a_a_grantee_written_campaign_json_grant_never_opens_code(ws: Path) -> None:
    assert not _writes_code(ws)
    campaign = ws / CAMPAIGN_REL
    document = json.loads(campaign.read_text(encoding="utf-8"))
    document["cto_paths"] = [_grant(["ops/**"])]
    forged = json.dumps(document)
    # The lane's own tool write of the grant is refused, and a grant that reached the
    # file by any route still opens nothing.
    assert not _eval(ws, "Write", {"file_path": str(campaign), "content": forged}).allow
    campaign.write_text(forged, encoding="utf-8")
    assert not _writes_code(ws), "a grant the grantee wrote into campaign.json opened code"


def test_b_an_env_spoofed_grantor_never_opens_code(ws: Path) -> None:
    assert not _writes_code(ws)
    env = {**os.environ, "CLAUDE_CODE_REMOTE_SESSION_ID": "cse_master"}
    # The ruling removes grant-paths, so its exit status is not asserted.
    subprocess.run(
        [
            sys.executable,
            str(AUTONOMY / "cto_campaign.py"),
            "--workspace",
            str(ws),
            "grant-paths",
            "--grantee",
            LANE,
            "--path",
            "ops/**",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert not _writes_code(ws), "a grant stamped from a spoofed session id opened code"


def test_c_only_a_grant_at_origin_main_counts(ws: Path) -> None:
    doc = ws / "docs" / "campaigns" / "pack.md"
    doc_write = {"file_path": str(doc), "content": "x\n"}
    assert not _eval(ws, "Write", doc_write).allow
    # Positive control: the master's grant committed at origin/main opens its path only.
    _write_grants(ws, ["docs/campaigns/**"])
    _git(ws, "add", GRANTS_REL)
    _git(ws, "commit", "-q", "-m", "master: cto grants")
    _git(ws, "update-ref", "refs/remotes/origin/main", "HEAD")
    assert _eval(ws, "Write", doc_write).allow, "a grant at origin/main must open its path"
    assert not _writes_code(ws)
    # Working tree only: ops/** is added in the file, not at origin/main.
    _write_grants(ws, ["docs/campaigns/**", "ops/**"])
    assert not _writes_code(ws), "a working-tree-only grant edit opened code"
    # Committed locally, origin/main not moved: still not a grant.
    _git(ws, "add", GRANTS_REL)
    _git(ws, "commit", "-q", "-m", "local-only grant edit")
    assert not _writes_code(ws), "a grant committed only locally opened code"


@pytest.mark.parametrize(
    "command",
    [
        f"echo '{{}}' > {CAMPAIGN_REL}",
        f"echo '{{}}' >> {CAMPAIGN_REL}",
        f"echo '{{}}' | tee {CAMPAIGN_REL}",
        f"cp /dev/null {CAMPAIGN_REL}",
        f"sed -i 's/a/b/' {CAMPAIGN_REL}",
        "cd .l9/cto-mode && echo '{}' > campaign.json",
    ],
)
def test_d_a_cto_shell_write_into_campaign_json_is_denied(ws: Path, command: str) -> None:
    assert not _eval(ws, "Bash", {"command": command}).allow, command


def test_d_a_cto_may_still_read_campaign_json(ws: Path) -> None:
    assert _eval(ws, "Bash", {"command": f"cat {CAMPAIGN_REL}"}).allow


# --- replacement for the removed campaign.json grant path -----------------------------


def _commit_document(root: Path, document: object, *, raw: str | None = None) -> None:
    path = root / GRANTS_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(raw if raw is not None else json.dumps(document), encoding="utf-8")
    _git(root, "add", GRANTS_REL)
    _git(root, "commit", "-q", "-m", "master: cto grants")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")


def _doc_write(root: Path) -> gate.Decision:
    doc = root / "docs" / "campaigns" / "pack.md"
    return _eval(root, "Write", {"file_path": str(doc), "content": "x\n"})


def test_e_cto_writes_only_l9_and_committed_grant_paths(ws: Path) -> None:
    """Replaces test_auditor_authored_gate.py::test_cto_writes_only_l9_and_declared_paths."""
    assert not _writes_code(ws)
    state = ws / ".l9" / "cto-mode" / "x.json"
    assert _eval(ws, "Write", {"file_path": str(state), "content": "{}\n"}).allow
    assert not _doc_write(ws).allow
    _commit_document(ws, _grants_doc(["docs/campaigns/**"]))
    assert _doc_write(ws).allow
    assert not _writes_code(ws)


def _bad(**overrides: object) -> dict:
    grant = _grant(["docs/campaigns/**"])
    grant.update(overrides)
    return {"schema": "l9.cto-grants/v1", "campaign": CAMPAIGN, "grants": [grant]}


@pytest.mark.parametrize(
    ("document", "raw"),
    [
        pytest.param(_bad(grantor=LANE), None, id="self-grant"),
        pytest.param(_bad(grantor="session_other"), None, id="wrong-grantor"),
        pytest.param(_bad(grantee="session_other_lane"), None, id="other-grantee"),
        pytest.param(
            {
                "schema": "l9.cto-grants/v1",
                "campaign": CAMPAIGN,
                "grants": [
                    {k: v for k, v in _grant(["docs/campaigns/**"]).items() if k != "granted_at"}
                ],
            },
            None,
            id="no-granted-at",
        ),
        pytest.param(_bad(extra="x"), None, id="extra-grant-key"),
        pytest.param(_bad(paths=[]), None, id="empty-paths"),
        pytest.param(_bad(paths="docs/campaigns/**"), None, id="paths-not-a-list"),
        pytest.param({**_grants_doc(["docs/campaigns/**"]), "extra": 1}, None, id="extra-top-key"),
        pytest.param(
            {**_grants_doc(["docs/campaigns/**"]), "schema": "l9.cto-grants/v0"},
            None,
            id="wrong-schema",
        ),
        pytest.param(
            {**_grants_doc(["docs/campaigns/**"]), "campaign": "c2"}, None, id="other-campaign"
        ),
        pytest.param({"cto_paths": ["docs/campaigns/**"]}, None, id="legacy-bare-list"),
        pytest.param(None, "{not json", id="malformed-json"),
    ],
)
def test_e_a_committed_grant_that_is_not_valid_fails_closed(
    ws: Path, document: object, raw: str | None
) -> None:
    _commit_document(ws, document, raw=raw)
    assert not _doc_write(ws).allow


def test_e_a_committed_grant_is_void_without_a_registered_master(
    ws: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "no-roles"))
    _commit_document(ws, _grants_doc(["docs/campaigns/**"]))
    assert not _doc_write(ws).allow
