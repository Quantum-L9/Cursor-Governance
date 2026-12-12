"""The auditor is a role of the organization-policy binding (no ROLE_UNKNOWN).

``governance/auditor-mode/MODE.yaml`` declares ``organization_policy.role: auditor``, but
``org_policy_binding.ROLES`` had no ``auditor`` and ``org-invariants.yaml`` had no auditor view,
so ``auditor_mode.py status`` reported ``ROLE_UNKNOWN: auditor`` / ``MISSING``. The org policy in
``Quantum-L9/.github`` carries no roles section, so the role is Cursor-Governance's to declare.
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import auditor_mode  # noqa: E402
import org_policy_binding  # noqa: E402
import projection_mode  # noqa: E402

MODE = ROOT / "governance" / "auditor-mode" / "MODE.yaml"


def _mode() -> dict:
    return yaml.safe_load(MODE.read_text(encoding="utf-8"))


def test_auditor_is_a_known_role() -> None:
    assert "auditor" in org_policy_binding.ROLES
    assert _mode()["organization_policy"]["role"] == "auditor"


def test_the_auditor_view_is_bound_and_names_what_the_mode_selects() -> None:
    item = org_policy_binding.bind("auditor", ROOT)
    assert item["status"] == "BOUND", item
    assert item["applies"]
    # The view mirrors the mode's bindings: every selected projection is named in it.
    for entry in _mode()["selection"]["projections"]:
        assert entry["ref"].split("@")[0] in item["applies"], entry["ref"]
    assert "author organization policy" in item["must_not"]


def test_the_auditor_view_is_its_own_constraint() -> None:
    mine = tuple(org_policy_binding.bind("auditor", ROOT)["must_not"])
    others = {
        tuple(org_policy_binding.bind(role, ROOT)["must_not"])
        for role in org_policy_binding.ROLES
        if role != "auditor"
    }
    assert mine and mine not in others


def test_auditor_mode_status_no_longer_reports_role_unknown(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    auditor_mode.MODE.request(ws, session_id="s")

    def admitted(_binding: object, _root: object) -> dict[str, str]:
        return {"status": projection_mode.ADMITTED, "reason": "test"}

    report = auditor_mode.MODE.evaluate(ws, verify=admitted, session_id="s")
    policy = report["organization_policy"]
    assert policy["status"] == "BOUND", policy
    assert policy["role"] == "auditor"
    assert "ROLE_UNKNOWN" not in str(policy)


def test_the_auditor_denies_every_organization_policy_authority_claim() -> None:
    denials = projection_mode._policy_denials("auditor")  # noqa: SLF001
    assert [item["action"] for item in denials] == list(org_policy_binding.AUTHORITY_CLAIMS)
    assert all(item["allowed"] is False for item in denials)
