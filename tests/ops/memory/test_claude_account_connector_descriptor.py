"""The committed Claude account-connector descriptor equals the generated one.

`ops/memory/auth0_native_oauth.py` derives the descriptor from
`ops/config/memory-auth0-onboarding.yaml`; the committed YAML under
`environment/agents/adapters/claude-code/account/` is that projection on disk.
A drift (for example a `client_id: null` left behind after the onboarding file
was bound) means the operator registers the connector against stale values.
"""

from __future__ import annotations

from typing import Any

import yaml

from ops.memory import auth0_native_oauth as oauth


def _committed() -> dict[str, Any]:
    loaded = yaml.safe_load(oauth.CONNECTOR_PATH.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict), "connector descriptor is not a mapping"
    return loaded


def test_committed_descriptor_equals_generated_descriptor() -> None:
    assert _committed() == oauth.claude_account_connector()


def test_committed_client_id_is_the_onboarded_public_client() -> None:
    onboarding = oauth.load_onboarding()
    expected = onboarding["clients"]["claude-account-connector"]["client_id"]
    assert expected, "onboarding has no bound claude-account-connector client_id"
    assert _committed()["client_id"] == expected


def test_committed_descriptor_carries_no_secret() -> None:
    committed = _committed()
    assert committed["secret_fields"] == []
    assert oauth.contains_secret(committed) is False
    assert oauth.persisted_secret_hits(oauth.CONNECTOR_PATH.read_text(encoding="utf-8")) == []
