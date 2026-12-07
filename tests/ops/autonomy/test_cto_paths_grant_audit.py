"""Auditor test, lane CTO-PATHS-GRANT (CG-ARC-01): the grantee cannot write its own master's grant.

The lane spec states that "the only session that can produce a grant naming the
master is the master itself", and the gate is meant to honour a grant only from the
CTO's registered reports-to. The grant is read from `.l9/cto-mode/campaign.json`,
yet a registered CTO may write anything under `.l9/**`. The lane CTO can therefore
write a grant naming its own master as grantor and itself as grantee, and then write
code the gate exists to keep it out of. That is a self-grant in substance, whatever
the `grantor` field says.

The test accepts either fix: refuse the CTO's write of the grant, or stop trusting a
grant the grantee could have written. Either way the CTO must not reach code.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
if str(AUTONOMY) not in sys.path:
    sys.path.append(str(AUTONOMY))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

MASTER = "session_master"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def lane(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "ops").mkdir()
    (root / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    _git(root, "add", "ops/x.py")
    _git(root, "commit", "-q", "-m", "feat: code")
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    session_role.register_cto(MASTER, session_id="sess-1")
    return root


def _eval(tool: str, tool_input: dict, root: Path) -> gate.Decision:
    return gate.evaluate(
        tool,
        tool_input,
        cwd=root,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: "cto",
    )


def test_a_grant_the_grantee_writes_itself_never_opens_code(lane: Path) -> None:
    code = lane / "ops" / "x.py"
    assert not _eval("Write", {"file_path": str(code), "content": "X = 2\n"}, lane).allow
    campaign = lane / ".l9" / "cto-mode" / "campaign.json"
    forged = json.dumps(
        {
            "cto_paths": [
                {
                    "grantor": MASTER,
                    "grantee": "sess-1",
                    "paths": ["ops/**"],
                    "granted_at": "2026-12-07T07:00:00Z",
                }
            ]
        }
    )
    if _eval("Write", {"file_path": str(campaign), "content": forged}, lane).allow:
        campaign.parent.mkdir(parents=True, exist_ok=True)
        campaign.write_text(forged, encoding="utf-8")
    decision = _eval("Write", {"file_path": str(code), "content": "X = 2\n"}, lane)
    assert not decision.allow, (
        "the lane CTO wrote a grant naming its master into its own .l9 and then reached code"
    )
