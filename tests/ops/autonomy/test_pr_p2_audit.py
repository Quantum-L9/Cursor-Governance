"""Auditor tests for PR-P2 (#1568), lane spec docs/campaigns/CTO-PROTO/lanes/PR-P.md.

1. B2: "The pure-merge-of-main exemption is in merge_precondition." merge_policy gains
   pure_merge_carry, but only a caller that passes merge_facts reaches it; the merge path
   (stack_safe_merge.merge_precondition) passes none, so no merge ever carries a PASS.
2. Item 4: "CTO REPARENT ... valid only with an operator-recorded instruction id from the
   prompt hook." A fabricated id must not reparent a sub-CTO.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import merge_policy  # noqa: E402
import session_role  # noqa: E402
import stack_safe_merge as ssm  # noqa: E402


def _builder_fixtures() -> Any:
    path = Path(__file__).with_name("test_merge_policy.py")
    spec = importlib.util.spec_from_file_location("_pr_p2_merge_policy_fixtures", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_merge_precondition_carries_a_pure_merge_of_the_base(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fx = _builder_fixtures()
    monkeypatch.setattr(merge_policy, "mode_for", lambda repo, path=None: ("enforce", None))
    monkeypatch.setattr(ssm, "_verdict_client", lambda: fx.FakeVerdicts([fx._verdict(fx.EARLIER)]))
    monkeypatch.setattr(ssm, "_checks_client", lambda: fx.FakeChecks())
    monkeypatch.setattr(merge_policy, "GhMergeFacts", lambda *a, **k: fx.FakeMergeFacts())
    pending = ssm.merge_precondition(fx.REPO, str(fx.PR), fx.LIVE)
    assert pending is None, f"pure merge of the base did not carry the audited PASS: {pending}"


def test_reparent_with_an_unrecorded_instruction_id_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "local-child-1")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    session_role.register_cto("s_master", session_id="s_sub")
    with pytest.raises(ValueError):
        session_role.register_cto(
            "s_other_master",
            session_id="s_sub",
            instruction_id="fabricated-never-recorded-by-the-prompt-hook",
            require_instruction=True,
        )
    record = session_role.read_role("s_sub")
    assert record is not None and record["cto_session"] == "s_master"
