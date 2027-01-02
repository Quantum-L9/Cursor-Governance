"""The L9-Ops-MCP surface sign-in provisioning: dry run by default, idempotent, no values out."""

from __future__ import annotations

import json
import sys
import urllib.parse
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
SECRETS_DIR = REPO_ROOT / "ops" / "secrets"
sys.path.insert(0, str(SECRETS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import provision_memory_hook_principal as base  # noqa: E402
import provision_ops_mcp_surface as prov  # noqa: E402
from test_provision_memory_hook_principal import FakeInfisical  # noqa: E402

DOMAIN = "tenant.example.test"
CG = "cg-project"
NEW_ID = "opsclientid00000WXYZ"
NEW_SECRET = "ops-SECRET-sentinel-never-printed"
MGMT_SECRET = "mgmt-SECRET-sentinel-never-printed"
SURFACE = prov.load_surface("claude-code")
TARGETS = base.Targets(audience="unused", cg_project=CG, memory_project="unused")


class FakeAuth0:
    def __init__(self, *, app: bool = False, grant: list[str] | None = None) -> None:
        self.app, self.grant = app, grant
        self.calls: list[tuple[str, str, Any]] = []

    def __call__(self, method: str, url: str, headers: Any, body: bytes | None) -> tuple[int, Any]:
        parsed = urllib.parse.urlparse(url)
        assert parsed.scheme == "https" and parsed.hostname == DOMAIN
        payload: Any = None
        if body and headers.get("Content-Type") == "application/json":
            payload = json.loads(body)
        elif body:
            payload = dict(urllib.parse.parse_qsl(body.decode()))
        self.calls.append((method, parsed.path, payload))
        if parsed.path == "/oauth/token":
            if payload["client_id"] == "mgmt-id":
                return 200, {"access_token": "mgmt-token"}
            assert payload["audience"] == SURFACE.audience
            assert payload["client_secret"] == NEW_SECRET
            return 200, {"access_token": "surface-token"}
        if method == "GET" and parsed.path == "/api/v2/clients":
            mine = [{"client_id": NEW_ID, "name": "l9-ops-mcp-claude-code"}] if self.app else []
            return 200, [{"client_id": "other", "name": base.APP_NAME}, *mine]
        if method == "POST" and parsed.path == "/api/v2/clients":
            assert payload["name"] == "l9-ops-mcp-claude-code"
            assert payload["grant_types"] == ["client_credentials"]
            self.app = True
            return 201, {"client_id": NEW_ID, "client_secret": NEW_SECRET}
        if method == "GET" and parsed.path == "/api/v2/client-grants":
            found = self.grant is not None
            return 200, [{"audience": SURFACE.audience, "scope": self.grant}] if found else []
        if method == "POST" and parsed.path == "/api/v2/client-grants":
            assert payload == {
                "client_id": NEW_ID,
                "audience": SURFACE.audience,
                "scope": ["state:read", "state:write"],
            }
            self.grant = payload["scope"]
            return 201, {}
        raise AssertionError(f"unexpected {method} {parsed.path}")

    def writes(self) -> list[tuple[str, str]]:
        return [(m, p) for m, p, _ in self.calls if m == "POST" and p != "/oauth/token"]


def _run(auth0: FakeAuth0, infisical: FakeInfisical, **options: Any) -> tuple[int, str]:
    lines: list[str] = []
    provisioner = prov.SurfaceProvisioner(
        targets=TARGETS,
        domain=DOMAIN,
        management_id="mgmt-id",
        management_secret=MGMT_SECRET,
        http=auth0,
        infisical=infisical,
        log=lines.append,
        surface=SURFACE,
        **{"apply": False, **options},
    )
    try:
        code = provisioner.run()
    except base.Stop as stop:
        lines.append(f"STOP: {stop}")
        code = stop.code
    return code, "\n".join(lines)


def _no_values(out: str) -> None:
    for value in (NEW_SECRET, MGMT_SECRET, "mgmt-token", "surface-token", NEW_ID):
        assert value not in out


def test_a_dry_run_changes_nothing_and_says_what_it_would_do() -> None:
    auth0, infisical = FakeAuth0(), FakeInfisical()
    code, out = _run(auth0, infisical)
    assert code == base.EXIT_OK and "DRY RUN" in out
    assert auth0.writes() == [] and infisical.writes == []
    assert "would create" in out and "L9_OPS_MCP_CLIENT_SECRET_CLAUDE_CODE" in out
    _no_values(out)


def test_apply_creates_the_app_the_grant_and_both_secrets_then_is_idempotent() -> None:
    auth0, infisical = FakeAuth0(), FakeInfisical()
    code, out = _run(auth0, infisical, apply=True)
    assert code == base.EXIT_OK
    assert auth0.writes() == [("POST", "/api/v2/clients"), ("POST", "/api/v2/client-grants")]
    assert infisical.writes == [
        (CG, "L9_OPS_MCP_CLIENT_ID_CLAUDE_CODE"),
        (CG, "L9_OPS_MCP_CLIENT_SECRET_CLAUDE_CODE"),
    ], "nothing is written to L9-Ops-MCP's or Memory's project"
    _no_values(out)

    again_code, again = _run(auth0, infisical, apply=True)
    assert again_code == base.EXIT_OK and "nothing (already provisioned)" in again
    assert len(auth0.writes()) == 2 and len(infisical.writes) == 2


def test_the_binding_row_is_printed_only_on_request_and_holds_no_secret() -> None:
    auth0, infisical = FakeAuth0(), FakeInfisical()
    _run(auth0, infisical, apply=True)
    _, out = _run(auth0, infisical, show_binding=True)
    row = json.loads(out.split("no secret): ")[1].splitlines()[0])
    assert row == {
        "subject": f"{NEW_ID}@clients",
        "client_id": NEW_ID,
        "actor": "claude-code",
        "surface": "claude-code-web",
        "grant": "machine",
    }
    assert NEW_SECRET not in out


def test_an_existing_app_without_a_stored_secret_or_with_other_permissions_stops() -> None:
    code, out = _run(FakeAuth0(app=True), FakeInfisical(), apply=True)
    assert code == base.EXIT_STOP and "operator decision" in out

    stored = {
        (CG, "L9_OPS_MCP_CLIENT_ID_CLAUDE_CODE"): NEW_ID,
        (CG, "L9_OPS_MCP_CLIENT_SECRET_CLAUDE_CODE"): NEW_SECRET,
    }
    wide = FakeAuth0(app=True, grant=["state:read", "state:write", "enrichment:run"])
    code, out = _run(wide, FakeInfisical(stored), apply=True)
    assert code == base.EXIT_STOP and "other permissions" in out
    assert wide.writes() == []


def test_only_the_surfaces_the_binding_names_can_be_provisioned() -> None:
    assert {prov.load_surface(actor).actor for actor in prov.SURFACE_OF} == set(prov.SURFACE_OF)
    try:
        prov.load_surface("chatgpt")
    except base.Stop as stop:
        assert "chatgpt" in str(stop)
    else:
        raise AssertionError("chatgpt signs in as a person, never as a machine client")
