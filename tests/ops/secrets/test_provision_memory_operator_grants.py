"""Operator grants derived from the org registry: dry run by default, ordered, no values out."""

from __future__ import annotations

import json
import sys
import urllib.parse
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SECRETS_DIR = REPO_ROOT / "ops" / "secrets"
if str(SECRETS_DIR) not in sys.path:
    sys.path.insert(0, str(SECRETS_DIR))

import provision_memory_operator_grants as prov  # noqa: E402

from ops.memory import auth0_native_oauth as oauth  # noqa: E402

SUBJECT = "google-oauth2|subject-000000-SENTINEL"
SECRET_SENTINEL = "actor-binding-SECRET-sentinel"
COVERED = frozenset({"cursor-governance", "dot-github", "quantum-l9-github", "seo-bot"})
TYPED = ["cursor-governance", "quantum-l9-github"]


class FakeInfisical:
    def __init__(self, grants: dict[str, Any], actors: dict[str, Any] | None = None) -> None:
        self.store = {
            prov.GRANTS_NAME: json.dumps(grants),
            prov.ACTORS_NAME: json.dumps(
                actors if actors is not None else {SUBJECT: {"k": SECRET_SENTINEL}}
            ),
        }
        self.writes: list[dict[str, Any]] = []

    def __call__(self, method: str, path: str, body: dict[str, Any] | None) -> tuple[int, Any]:
        if method == "GET":
            name = path.split("/api/v3/secrets/raw/", 1)[1].split("?", 1)[0]
            return 200, {"secret": {"secretValue": self.store[name]}}
        assert method == "PATCH" and path == f"/api/v4/secrets/{prov.GRANTS_NAME}"
        assert body is not None
        assert body["projectId"] == "mem" and body["environment"] == "prod"
        self.writes.append(body)
        self.store[prov.GRANTS_NAME] = body["secretValue"]
        return 200, {"secret": {}}


def make(
    infisical: FakeInfisical,
    *,
    apply: bool = False,
    live: str | None = "3.0.0",
    refs: list[str] | None = None,
    **flags: bool,
) -> tuple[prov.Provisioner, list[str]]:
    lines: list[str] = []
    provisioner = prov.Provisioner(
        project="mem",
        infisical=infisical,
        covered=COVERED,
        live_version=lambda: live,
        profile_refs=lambda: refs if refs is not None else ["refs/tags/v3.1.0"],
        apply=apply,
        log=lines.append,
        **flags,
    )
    return provisioner, lines


def grant(read: list[str], write: list[str]) -> dict[str, Any]:
    return {
        SUBJECT: {
            "read_namespaces": read,
            "write_namespaces": write,
            "promote_namespaces": ["cursor-governance"],
            "roles": [],
        }
    }


def test_dry_run_reports_the_derivation_and_writes_nothing() -> None:
    fake = FakeInfisical(grant(TYPED, TYPED))
    provisioner, lines = make(fake)
    assert provisioner.run() == prov.EXIT_OK
    assert fake.writes == []
    assert any("would change" in line for line in lines)
    out = "\n".join(lines)
    assert SUBJECT not in out and SECRET_SENTINEL not in out
    assert "…NTINEL" in out


def test_apply_refuses_while_the_live_service_predates_the_token() -> None:
    fake = FakeInfisical(grant(TYPED, TYPED))
    provisioner, _ = make(fake, apply=True, live="3.0.0")
    with pytest.raises(prov.Stop, match="predates 3.1.0"):
        provisioner.run()
    assert fake.writes == []


def test_apply_refuses_when_the_live_version_is_unknown() -> None:
    fake = FakeInfisical(grant(TYPED, TYPED))
    provisioner, _ = make(fake, apply=True, live=None)
    with pytest.raises(prov.Stop, match="UNKNOWN"):
        provisioner.run()
    assert fake.writes == []


def test_apply_on_a_capable_service_writes_only_the_token_and_keeps_promote() -> None:
    fake = FakeInfisical(grant(TYPED, TYPED))
    provisioner, _ = make(fake, apply=True, live="3.1.0")
    assert provisioner.run() == prov.EXIT_OK
    written = json.loads(fake.store[prov.GRANTS_NAME])[SUBJECT]
    assert written["read_namespaces"] == list(prov.DESIRED)
    assert written["write_namespaces"] == list(prov.DESIRED)
    assert written["promote_namespaces"] == ["cursor-governance"]


def test_ahead_of_release_needs_a_profile_admitting_only_new_tags() -> None:
    fake = FakeInfisical(grant(TYPED, TYPED))
    old, _ = make(
        fake, apply=True, ahead_of_release=True, refs=["refs/tags/v3.1.0", "refs/tags/v3.0.1"]
    )
    with pytest.raises(prov.Stop, match="every admitted ref"):
        old.run()
    assert fake.writes == []
    ok, _ = make(fake, apply=True, ahead_of_release=True, refs=["refs/tags/v3.1.0"])
    assert ok.run() == prov.EXIT_OK
    assert len(fake.writes) == 1


def test_extras_stop_apply_until_a_decision_is_named() -> None:
    fake = FakeInfisical(grant(["custom-ns", *TYPED], TYPED))
    provisioner, lines = make(fake, apply=True, live="3.1.0")
    with pytest.raises(prov.Stop, match="extras present"):
        provisioner.run()
    assert any(
        "extra (not an org registry namespace)" in line and "custom-ns" in line for line in lines
    )
    keep, _ = make(fake, apply=True, live="3.1.0", keep_extra=True)
    assert keep.run() == prov.EXIT_OK
    written = json.loads(fake.store[prov.GRANTS_NAME])[SUBJECT]
    assert written["read_namespaces"] == [*prov.DESIRED, "custom-ns"]


def test_already_derived_grant_is_a_no_op() -> None:
    fake = FakeInfisical(grant(list(prov.DESIRED), list(prov.DESIRED)))
    provisioner, lines = make(fake, apply=True, live="3.0.0")
    assert provisioner.run() == prov.EXIT_OK
    assert fake.writes == []
    assert any("nothing to change" in line for line in lines)


def test_no_operator_subject_stops() -> None:
    fake = FakeInfisical(grant(TYPED, TYPED), actors={})
    provisioner, _ = make(fake)
    with pytest.raises(prov.Stop, match="binds no operator subject"):
        provisioner.run()


def test_registry_namespaces_reads_ids_and_only_their_legacy_names(tmp_path: Path) -> None:
    authority = tmp_path / "authority"
    (authority / "semantics").mkdir(parents=True)
    (authority / "semantics" / "repository_registry.yaml").write_text(
        "repositories:\n  - id: dot-github\n  - id: seo-bot\n", encoding="utf-8"
    )
    groups = tmp_path / "group_registry.yaml"
    groups.write_text(
        "repos:\n"
        "  dot-github: {legacy_namespaces: [quantum-l9-github]}\n"
        "  outside-org: {legacy_namespaces: [should-not-appear]}\n",
        encoding="utf-8",
    )
    covered = prov.registry_namespaces(authority, groups)
    assert covered == {"dot-github", "seo-bot", "quantum-l9-github"}


def test_empty_registry_refuses_to_derive(tmp_path: Path) -> None:
    (tmp_path / "semantics").mkdir()
    (tmp_path / "semantics" / "repository_registry.yaml").write_text(
        "repositories: []\n", encoding="utf-8"
    )
    with pytest.raises(prov.Stop, match="names no repository"):
        prov.registry_namespaces(tmp_path, tmp_path / "missing.yaml")


@pytest.mark.parametrize(
    ("text", "expected"),
    [("3.1.0", (3, 1, 0)), ("v3.0.1", (3, 0, 1)), ("3.1", None), (None, None)],
)
def test_parse_version(text: str | None, expected: tuple[int, int, int] | None) -> None:
    assert prov.parse_version(text) == expected


def test_healthz_url_comes_from_the_resource_origin() -> None:
    assert (
        prov.healthz_url("https://memory.example.test/mcp") == "https://memory.example.test/healthz"
    )
    with pytest.raises(prov.Stop, match="not an https URL"):
        prov.healthz_url("http://memory.example.test/mcp")


# --- --native-clients: Auth0 apps, user-lane grants, actor bindings ---------

NATIVE_DOMAIN = "tenant.example.invalid"
AUDIENCE = "https://memory.example.invalid/mcp"
MGMT_SECRET = "synthetic-management-secret"
NATIVE_SUBJECT = "auth0|synthetic-operator-000001"
CURSOR = "synthetic-cursor-public"
CLAUDE = "synthetic-claude-public"
MANUS = "synthetic-manus-public"
EXISTING = {
    NATIVE_SUBJECT: {
        CURSOR: {
            "actor_ref": "l9.actor-registry/global@1#cursor",
            "surface_ref": "l9.surface-registry/global@1#cursor-ide",
        },
        CLAUDE: {"actor_ref": "l9.actor-registry/global@1#claude-code"},
    }
}
ACTORS = frozenset({"cursor", "claude-code", "manus", "codex", "gemini", "chatgpt"})
SURFACES = frozenset({"cursor-ide", "manus-cloud", "codex-cli", "gemini-cli", "chatgpt-web"})


def _onboarding() -> dict[str, Any]:
    document = oauth.load_onboarding()
    document["issuer"]["domain"] = NATIVE_DOMAIN
    document["issuer"]["issuer_url"] = f"https://{NATIVE_DOMAIN}/"
    document["resource"]["identifier"] = AUDIENCE
    document["clients"]["cursor-native"]["client_id"] = CURSOR
    document["clients"]["claude-account-connector"]["client_id"] = CLAUDE
    document["clients"]["manus-native"]["client_id"] = MANUS
    # These tests model the tenant before the native apps exist: the shipped
    # onboarding records the real ids, which the fakes never hold.
    document["clients"]["codex-native"]["client_id"] = None
    document["clients"]["gemini-native"]["client_id"] = None
    document["clients"]["chatgpt-account-connector"]["client_id"] = None
    return document


class FakeAuth0:
    def __init__(self, apps: list[dict[str, Any]] | None = None) -> None:
        self.apps = apps if apps is not None else []
        self.grants: list[dict[str, Any]] = [
            {
                "id": "cgr_synthetic-manus-user",
                "client_id": MANUS,
                "audience": AUDIENCE,
                "subject_type": "user",
                "scope": ["memory.read", "memory.write"],
            },
            {
                "id": "cgr_synthetic-manus-m2m",
                "client_id": MANUS,
                "audience": AUDIENCE,
                "subject_type": "client",
                "scope": ["memory.read", "memory.write"],
            },
        ]
        self.calls: list[tuple[str, str, Any]] = []
        self.created = 0

    def __call__(self, method: str, url: str, headers: Any, body: bytes | None) -> tuple[int, Any]:
        parsed = urllib.parse.urlparse(url)
        assert parsed.hostname == NATIVE_DOMAIN
        payload = json.loads(body) if body and parsed.path != "/oauth/token" else None
        self.calls.append((method, parsed.path, payload))
        query = dict(urllib.parse.parse_qsl(parsed.query))
        if parsed.path == "/oauth/token":
            return 200, {"access_token": "synthetic-management-token"}
        if parsed.path == "/api/v2/clients" and method == "GET":
            return 200, list(self.apps)
        if parsed.path == "/api/v2/clients" and method == "POST":
            self.created += 1
            client = {**payload, "client_id": f"synthetic-new-client-{self.created:02d}"}
            self.apps.append(client)
            return 201, client
        if parsed.path == "/api/v2/client-grants" and method == "GET":
            return 200, [g for g in self.grants if g["client_id"] == query.get("client_id")]
        if parsed.path == "/api/v2/client-grants" and method == "POST":
            grant = {**payload, "id": f"cgr_synthetic-new-{len(self.grants):02d}"}
            self.grants.append(grant)
            return 201, grant
        if parsed.path.startswith("/api/v2/client-grants/") and method == "DELETE":
            grant_id = urllib.parse.unquote(parsed.path.rsplit("/", 1)[1])
            before = len(self.grants)
            self.grants = [g for g in self.grants if g.get("id") != grant_id]
            return (204, {}) if len(self.grants) < before else (404, {})
        return 404, {}


class FakeActorsInfisical:
    def __init__(self, actors: dict[str, Any] | str) -> None:
        self.raw = (
            actors
            if isinstance(actors, str)
            else json.dumps(actors, separators=(",", ":"), sort_keys=True)
        )
        self.writes: list[dict[str, Any]] = []

    def __call__(self, method: str, path: str, body: dict[str, Any] | None) -> tuple[int, Any]:
        if method == "GET" and prov.ACTORS_NAME in path:
            return 200, {"secret": {"secretValue": self.raw}}
        if method == "PATCH":
            assert body is not None
            self.writes.append(body)
            self.raw = body["secretValue"]
            return 200, {"secret": {}}
        return 404, {}


def _native(
    auth0: FakeAuth0, infisical: FakeInfisical, *, apply: bool, log: list[str]
) -> prov.Provisioner:
    return prov.NativeClientProvisioner(
        onboarding=_onboarding(),
        domain=NATIVE_DOMAIN,
        management_id="synthetic-management-id",
        management_secret=MGMT_SECRET,
        http=auth0,
        infisical=infisical,
        memory_project="synthetic-memory-project",
        actors=ACTORS,
        surfaces=SURFACES,
        apply=apply,
        log=log.append,
    )


def test_dry_run_plans_every_change_and_writes_nothing() -> None:
    auth0, infisical, log = FakeAuth0(), FakeActorsInfisical(EXISTING), []
    assert _native(auth0, infisical, apply=False, log=log).run() == prov.EXIT_OK
    assert {method for method, path, _ in auth0.calls if path != "/oauth/token"} == {"GET"}
    assert infisical.writes == []
    text = "\n".join(log)
    assert "auth0 app codex-native: absent — would create" in text
    assert "auth0 app gemini-native: absent — would create" in text
    assert "auth0 app chatgpt-account-connector: absent — would create" in text
    assert '"subject_type": "user"' in text
    assert "manus-native …blic: absent — would bind manus on manus-cloud" in text
    assert "codex-native (client pending): would bind codex on codex-cli" in text
    assert "gemini-native (client pending): would bind gemini on gemini-cli" in text
    assert "chatgpt-account-connector (client pending): would bind chatgpt on chatgpt-web" in text
    assert "2 existing binding(s) kept unchanged" in text
    assert "stored form is canonical JSON" in text
    for value in (MGMT_SECRET, NATIVE_SUBJECT, CURSOR, CLAUDE, MANUS, "synthetic-management-token"):
        assert value not in text


def test_dry_run_refuses_any_write_request() -> None:
    log: list[str] = []
    provisioner = _native(FakeAuth0(), FakeActorsInfisical(EXISTING), apply=False, log=log)
    with pytest.raises(prov.Stop, match="dry run attempted POST"):
        provisioner._api("token", "POST", "/api/v2/clients", {})  # noqa: SLF001


def test_apply_creates_public_apps_user_grants_and_appends_bindings() -> None:
    auth0, infisical, log = FakeAuth0(), FakeActorsInfisical(EXISTING), []
    assert _native(auth0, infisical, apply=True, log=log).run() == prov.EXIT_OK
    created = [
        payload
        for method, path, payload in auth0.calls
        if (method, path) == ("POST", "/api/v2/clients")
    ]
    assert [c["name"] for c in created] == [
        "L9 Memory - Codex Native",
        "L9 Memory - Gemini Native",
        "L9 Memory - ChatGPT Account Connector",
    ]
    for app in created:
        assert app["app_type"] == "native"
        assert app["token_endpoint_auth_method"] == "none"
        assert app["grant_types"] == ["authorization_code", "refresh_token"]
        assert "client_secret" not in app
    assert created[0]["callbacks"] == ["http://127.0.0.1:8788/callback"]
    assert created[1]["callbacks"] == ["http://localhost:8789/oauth/callback"]
    assert created[2]["callbacks"] == ["https://chatgpt.com/connector_platform_oauth_redirect"]
    grants = [p for m, path, p in auth0.calls if (m, path) == ("POST", "/api/v2/client-grants")]
    assert grants == [
        {
            "client_id": f"synthetic-new-client-{n:02d}",
            "audience": AUDIENCE,
            "subject_type": "user",
            "scope": ["memory.read", "memory.write"],
        }
        for n in (1, 2, 3)
    ]
    assert len(infisical.writes) == 1
    written = json.loads(infisical.writes[0]["secretValue"])
    for client_id, binding in EXISTING[NATIVE_SUBJECT].items():
        assert written[NATIVE_SUBJECT][client_id] == binding
    assert written[NATIVE_SUBJECT][MANUS] == {
        "actor_ref": "l9.actor-registry/global@1#manus",
        "surface_ref": "l9.surface-registry/global@1#manus-cloud",
    }
    assert written[NATIVE_SUBJECT]["synthetic-new-client-01"]["actor_ref"].endswith("#codex")
    assert written[NATIVE_SUBJECT]["synthetic-new-client-02"]["surface_ref"].endswith("#gemini-cli")
    assert written[NATIVE_SUBJECT]["synthetic-new-client-03"]["actor_ref"].endswith("#chatgpt")
    chatgpt_binding = written[NATIVE_SUBJECT]["synthetic-new-client-03"]
    assert chatgpt_binding["surface_ref"].endswith("#chatgpt-web")
    assert MGMT_SECRET not in "\n".join(log)


def test_second_apply_is_idempotent() -> None:
    auth0, infisical = FakeAuth0(), FakeActorsInfisical(EXISTING)
    _native(auth0, infisical, apply=True, log=[]).run()
    log: list[str] = []
    assert _native(auth0, infisical, apply=True, log=log).run() == prov.EXIT_OK
    assert len(infisical.writes) == 1
    assert auth0.created == 3
    assert "nothing (already provisioned)" in log[-1]


def test_a_conflicting_existing_binding_is_never_overwritten() -> None:
    actors = json.loads(json.dumps(EXISTING))
    actors[NATIVE_SUBJECT][MANUS] = {"actor_ref": "l9.actor-registry/global@1#cursor"}
    infisical = FakeActorsInfisical(actors)
    with pytest.raises(prov.Stop, match="bound to another actor"):
        _native(FakeAuth0(), infisical, apply=True, log=[]).run()
    assert infisical.writes == []


def test_an_ambiguous_operator_subject_stops() -> None:
    actors = json.loads(json.dumps(EXISTING))
    actors["auth0|synthetic-other-000002"] = {
        CLAUDE: {"actor_ref": "l9.actor-registry/global@1#claude-code"}
    }
    with pytest.raises(prov.Stop, match="ambiguous"):
        _native(FakeAuth0(), FakeActorsInfisical(actors), apply=False, log=[]).run()


def test_an_existing_app_that_drifted_from_the_declaration_stops() -> None:
    drifted = {
        "client_id": "synthetic-existing-codex",
        "name": "L9 Memory - Codex Native",
        "app_type": "spa",
        "token_endpoint_auth_method": "none",
        "grant_types": ["authorization_code", "refresh_token"],
        "callbacks": ["http://127.0.0.1:8788/callback"],
    }
    with pytest.raises(prov.Stop, match=r"differs from the declaration: \['app_type'\]"):
        _native(FakeAuth0([drifted]), FakeActorsInfisical(EXISTING), apply=False, log=[]).run()


def test_an_actor_outside_the_canonical_registry_stops() -> None:
    provisioner = _native(FakeAuth0(), FakeActorsInfisical(EXISTING), apply=False, log=[])
    provisioner.surfaces = frozenset({"cursor-ide"})
    with pytest.raises(prov.Stop, match="not a current canonical"):
        provisioner.run()


def test_shipped_canonical_identity_names_every_bound_actor_and_surface() -> None:
    actors, surfaces = prov.canonical_identity_ids()
    for actor, surface in prov.ACTOR_BINDINGS.values():
        assert actor in actors
        assert surface in surfaces


def test_dry_run_names_the_manus_client_lane_grant_removal() -> None:
    auth0, log = FakeAuth0(), []
    _native(auth0, FakeActorsInfisical(EXISTING), apply=False, log=log).run()
    text = "\n".join(log)
    assert (
        "remove manus-native client-lane grant: would delete grant …-m2m "
        "(subject_type client, scope ['memory.read', 'memory.write'])"
    ) in text
    assert "remove manus-native client-lane grant" in log[-1]
    assert not [call for call in auth0.calls if call[0] == "DELETE"]
    assert len(auth0.grants) == 2


def test_apply_deletes_only_the_manus_client_lane_grant() -> None:
    auth0 = FakeAuth0()
    _native(auth0, FakeActorsInfisical(EXISTING), apply=True, log=[]).run()
    deletes = [path for method, path, _ in auth0.calls if method == "DELETE"]
    assert deletes == ["/api/v2/client-grants/cgr_synthetic-manus-m2m"]
    manus = [g for g in auth0.grants if g["client_id"] == MANUS]
    assert [g["subject_type"] for g in manus] == ["user"]
    log: list[str] = []
    _native(auth0, FakeActorsInfisical(EXISTING), apply=True, log=log).run()
    assert "remove manus-native client-lane grant: none present" in log


def test_client_lane_removal_refuses_without_a_user_lane() -> None:
    auth0 = FakeAuth0()
    auth0.grants = [g for g in auth0.grants if g["subject_type"] == "client"]
    provisioner = _native(auth0, FakeActorsInfisical(EXISTING), apply=True, log=[])
    with pytest.raises(prov.Stop, match="no user-lane grant; removal would end its login"):
        provisioner.remove_client_lane_grants("token", "manus-native", MANUS)
    assert not [call for call in auth0.calls if call[0] == "DELETE"]
