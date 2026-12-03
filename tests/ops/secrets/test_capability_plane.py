"""Zero-static-secret contract tests (contract §22 T1–T14, §23).

These are the regression barrier for the capability architecture. They assert
*negative* security properties — that a secret cannot be obtained.

The capability-broker experiment never shipped. Broker-side tests live with the
archived implementation under ops/secrets/_archived/capability-broker/tests/
and are not collected. Live tests prove the model-facing plane still refuses
secrets and reports UNAVAILABLE.

No network and no real credentials.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SECRETS_DIR = REPO_ROOT / "ops" / "secrets"
if str(SECRETS_DIR) not in sys.path:
    sys.path.insert(0, str(SECRETS_DIR))

cb = importlib.import_module("capability_bind")
import capability_client as cc  # noqa: E402
import surface_trust  # noqa: E402
import validate_capability_contract as vcc  # noqa: E402
from capability_registry import load_registry  # noqa: E402

MODEL_SURFACES = ["claude-code", "codex", "gemini", "manus", "cursor", "generic"]
UNKNOWN_SURFACES = ["", "unknown", "brand-new-adapter", "OPERATOR-ish", "trusted"]


# ---------------------------------------------------------------------------
# T3 / R2 — raw export denial
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("surface", MODEL_SURFACES + UNKNOWN_SURFACES)
def test_raw_export_denied_on_every_untrusted_surface(surface: str) -> None:
    """Known model surfaces AND unregistered ids must both be denied.

    The unregistered case is the one that matters most: trust must never be
    inferred from the absence of a known id.
    """
    result = subprocess.run(  # noqa: S603
        [
            "bash",
            str(SECRETS_DIR / "bootstrap_agent_env.sh"),
            "--surface",
            surface,
            "--export",
            "SONAR_TOKEN",
        ],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        timeout=120,
    )
    assert result.returncode == 3, result.stderr
    assert "DENIED: raw secret export is prohibited" in result.stderr
    assert "export SONAR_TOKEN=" not in result.stdout


def test_operator_claim_from_model_runtime_is_refused() -> None:
    """An LLM can pass --surface operator as easily as a human can."""
    trust = surface_trust.classify("operator", env={"CLAUDECODE": "1"})
    assert trust.trust_class == surface_trust.MODEL_CONTROLLED
    assert not trust.raw_secret_allowed
    assert "claim refused" in trust.reason


def test_operator_trusted_only_in_a_clean_runtime() -> None:
    trust = surface_trust.classify("operator", env={"PATH": "/usr/bin"})
    assert trust.raw_secret_allowed


def test_value_path_is_guarded_against_direct_import() -> None:
    """Bypassing the CLI by importing the provider must not bypass the boundary."""
    import hydrate_infisical as hi

    with pytest.raises(PermissionError, match="DENIED"):
        hi.fetch_values(
            {
                "host": "h",
                "client_id": "c",
                "client_secret": "s",
                "project_id": "p",
                "environment": "prod",
                "secret_path": "/",
            },
            surface="claude-code",
        )


# ---------------------------------------------------------------------------
# S4 / T4 — no raw-secret API anywhere in the plane
# ---------------------------------------------------------------------------


def test_client_exposes_no_secret_returning_api() -> None:
    for forbidden in ("get_secret", "resolve_secret", "export_secret", "secret_value", "hydrate"):
        assert not hasattr(cc, forbidden), f"capability_client exposes {forbidden}"
    assert not hasattr(cc.CapabilityClient, "get_secret")


def test_retired_broker_stub_serves_no_secret_route() -> None:
    """Live capability_broker.py is a refuse stub, not a server."""
    source = (SECRETS_DIR / "capability_broker.py").read_text(encoding="utf-8")
    assert "never shipped" in source
    for route in ("/secret/", "/resolve-secret", "/print-secret", "/export"):
        assert f'self.path == "{route}"' not in source


def test_capability_registry_declares_no_secret_values() -> None:
    registry = load_registry()
    raw = (SECRETS_DIR / "capabilities.yaml").read_text(encoding="utf-8")
    assert registry.secret_refs() <= {
        "SONAR_TOKEN",
        "SEMGREP_APP_TOKEN",
        "GRAPHITI_MCP_TOKEN",
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "CONTEXT7_API_KEY",
        "GITGUARDIAN_API_KEY",
    }
    for marker in ("BEGIN PRIVATE KEY", "Bearer ey", "sqp_", "github_pat_"):
        assert marker not in raw


def test_repository_scoped_params_are_not_caller_supplied() -> None:
    """project/organization/group_id must not be caller-supplied."""
    registry = load_registry()
    for capability, protected in (
        ("sonar.read_issues", ("project", "organization")),
        ("semgrep.appsec_scan", ("repo",)),
    ):
        spec = registry.get(capability)
        assert spec is not None
        for name in protected:
            assert name not in spec.caller_params(), f"{capability}.{name} is caller-supplied"


# ---------------------------------------------------------------------------
# §18 — failure semantics: an outage is never a pass
# ---------------------------------------------------------------------------


def test_retired_broker_is_unavailable_and_never_enabled() -> None:
    env = {"L9_GOVERNANCE_SURFACE": "claude-code", "CLAUDECODE": "1"}
    client = cc.CapabilityClient(env=env)
    status = client.status("sonar.read_issues")
    assert status.status == cc.UNAVAILABLE
    assert status.status != cc.ENABLED
    assert "retired" in status.detail


def test_required_capability_check_is_nonzero_when_not_enabled() -> None:
    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(SECRETS_DIR / "capability_client.py"),
            "--check",
            "--require",
            "sonar.read_issues",
        ],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        timeout=120,
        env={**os.environ, "L9_CAPABILITY_BROKER_URL": ""},
    )
    assert result.returncode == 1


def test_advisory_capabilities_declare_degrade_semantics() -> None:
    registry = load_registry()
    assert registry.get("sonar.read_issues").is_advisory


def test_memory_is_not_a_brokered_capability() -> None:
    """Stage C9: memory is the canonical control plane, never a brokered upstream."""
    registry = load_registry()
    for retired in ("graphiti.query", "graphiti.write_governed"):
        assert registry.get(retired) is None, f"{retired} must not be registered"
    raw = (SECRETS_DIR / "capabilities.yaml").read_text(encoding="utf-8")
    assert "secret_refs: [GRAPHITI_MCP_TOKEN]" not in raw


# ---------------------------------------------------------------------------
# T1 / T2 / §23 — no credentials in surface environments or examples
# ---------------------------------------------------------------------------


def test_no_adapter_example_carries_a_credential() -> None:
    """T1/§23: no future agent may reintroduce REPLACE_WITH_* secrets."""
    violations = vcc.scan_env_examples(REPO_ROOT)
    assert violations == [], "\n".join(v.render() for v in violations)


def test_no_llm_facing_code_reaches_for_raw_secrets() -> None:
    violations = vcc.scan_code(REPO_ROOT)
    assert violations == [], "\n".join(v.render() for v in violations)


def test_validator_catches_a_reintroduced_secret(tmp_path: Path) -> None:
    """The validator must actually fail on the thing it claims to prevent."""
    example = tmp_path / "environment" / "agents" / "adapters" / "evil"
    example.mkdir(parents=True)
    (example / "environment.env.example").write_text(
        "GRAPHITI_MCP_TOKEN=REPLACE_WITH_GRAPHITI_MCP_BEARER_TOKEN\n"
        "INFISICAL_CLIENT_SECRET=REPLACE_WITH_INFISICAL_UA_CLIENT_SECRET\n"
        "GH_TOKEN=github_pat_realtokenvalue\n"
    )
    violations = vcc.scan_env_examples(tmp_path)
    flagged = {v.line for v in violations}
    assert flagged == {1, 2, 3}, [v.render() for v in violations]


def test_validator_allows_proxy_injected_github(tmp_path: Path) -> None:
    example = tmp_path / "environment" / "agents" / "adapters" / "ok"
    example.mkdir(parents=True)
    (example / "environment.env.example").write_text("GH_TOKEN=proxy-injected\n")
    assert vcc.scan_env_examples(tmp_path) == []


def _literal_bearers(node: object) -> list[str]:
    """Bearer arguments in `node` that are not a bare ``${VAR}`` reference.

    §12 forbids a credential VALUE in the wiring, not the naming of a variable.
    ``Bearer ${GRAPHITI_MCP_TOKEN}`` is expanded by the MCP client at load from
    a value the platform proxies, so nothing is stored; a resolved token is the
    thing that must never appear.
    """
    if isinstance(node, str):
        match = re.fullmatch(r"Bearer\s+(.+)", node)
        if match and not re.fullmatch(r"\$\{[A-Z0-9_]+\}", match.group(1)):
            return [node]
        return []
    if isinstance(node, dict):
        return [hit for value in node.values() for hit in _literal_bearers(value)]
    if isinstance(node, list):
        return [hit for item in node for hit in _literal_bearers(item)]
    return []


def test_mcp_config_carries_no_bearer() -> None:
    """§12: Claude's MCP wiring must not hold a Graphiti token VALUE."""
    config = json.loads((REPO_ROOT / ".mcp.json").read_text(encoding="utf-8"))
    assert _literal_bearers(config["mcpServers"]) == []


#: The one memory MCP key an adapter may declare, and only in the hosted OAuth
#: shape below. Any other shape under this key is the retired stdio/bearer door.
MEMORY_SERVER_KEY = "l9-graphite-memory"
#: Keys that turn a memory entry into a stdio launcher or a stored credential.
#: ``command``/``args`` are the stdio launcher (JSON ``mcpServers`` and Codex
#: TOML alike); the rest carry or name a bearer or a client secret.
_MEMORY_FORBIDDEN_KEYS = frozenset(
    {
        "command",
        "args",
        "bearer_token",
        "bearer_token_env_var",
        "bearerToken",
        "clientSecret",
        "client_secret",
    }
)
#: Header maps (Gemini/Claude JSON, Codex TOML) that must not carry Authorization.
_HEADER_KEYS = frozenset({"headers", "http_headers", "env_http_headers"})
#: Keys naming the Streamable HTTP endpoint (Gemini ``httpUrl``, Codex ``url``).
_URL_KEYS = ("httpUrl", "url")


def _memory_resource_identifier() -> str:
    import yaml

    onboarding = yaml.safe_load(
        (REPO_ROOT / "ops/config/memory-auth0-onboarding.yaml").read_text(encoding="utf-8")
    )
    identifier = onboarding["resource"]["identifier"]
    assert isinstance(identifier, str) and identifier.startswith("https://")
    return identifier


def _memory_entry_violations(entry: object, resource: str) -> list[str]:
    """Why a declared memory MCP entry is not the admitted hosted OAuth shape.

    Admitted: a Streamable HTTP URL equal to the published resource identifier,
    OAuth enabled, no stdio launcher, no bearer, no Authorization header, no
    client secret. Everything else is refused.
    """

    if not isinstance(entry, dict):
        return ["memory entry is not a mapping"]
    problems: list[str] = []

    def walk(node: object, path: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                here = f"{path}.{key}" if path else str(key)
                if key in _MEMORY_FORBIDDEN_KEYS:
                    problems.append(f"forbidden key {here}")
                if key in _HEADER_KEYS and isinstance(value, dict):
                    if any(str(name).lower() == "authorization" for name in value):
                        problems.append(f"Authorization header in {here}")
                walk(value, here)
        elif isinstance(node, list):
            for index, item in enumerate(node):
                walk(item, f"{path}[{index}]")
        elif isinstance(node, str) and re.match(r"\s*Bearer\s", node, re.I):
            problems.append(f"bearer value at {path}")

    walk(entry, "")
    urls = [entry[key] for key in _URL_KEYS if key in entry]
    if len(urls) != 1:
        problems.append("exactly one of httpUrl/url is required")
    elif urls[0] != resource:
        problems.append(f"url {urls[0]!r} is not the resource identifier {resource!r}")
    if "url" in entry and str(entry.get("type", "")).lower() == "sse":
        problems.append("SSE transport is not Streamable HTTP")
    if str(entry.get("transport", "")).lower() == "stdio":
        problems.append("stdio transport")
    auth = entry.get("auth")
    if auth is not None and auth != "oauth":
        problems.append(f"auth={auth!r} is not oauth")
    oauth = entry.get("oauth")
    if not isinstance(oauth, dict):
        problems.append("oauth block is required")
    elif oauth.get("enabled") is False:
        problems.append("oauth is disabled")
    elif "enabled" not in oauth and "client_id" not in oauth:
        problems.append("oauth block names neither enabled nor client_id")
    return problems


_RESOURCE = "https://memory.quantumaipartners.com/mcp"
_GEMINI_OK = {
    "httpUrl": _RESOURCE,
    "oauth": {"enabled": True, "clientId": "c", "scopes": ["memory.read"]},
}
_CODEX_OK = {"url": _RESOURCE, "scopes": ["memory.read"], "oauth": {"client_id": "c"}}


@pytest.mark.parametrize("entry", [_GEMINI_OK, _CODEX_OK, {**_CODEX_OK, "auth": "oauth"}])
def test_hosted_oauth_memory_entry_is_admitted(entry: dict) -> None:
    assert _memory_entry_violations(entry, _RESOURCE) == []


@pytest.mark.parametrize(
    ("entry", "reason"),
    [
        ({"command": "python", "args": ["-m", "l9_graphite_memory.server"]}, "forbidden key"),
        ({**_GEMINI_OK, "command": "python"}, "forbidden key command"),
        ({**_CODEX_OK, "bearer_token_env_var": "L9_MEMORY_TOKEN__CODEX"}, "bearer_token_env_var"),
        ({**_CODEX_OK, "bearer_token": "abc"}, "bearer_token"),
        ({**_GEMINI_OK, "headers": {"Authorization": "Bearer abc"}}, "Authorization header"),
        ({**_CODEX_OK, "http_headers": {"authorization": "x"}}, "Authorization header"),
        ({**_CODEX_OK, "env_http_headers": {"Authorization": "TOKEN_VAR"}}, "Authorization"),
        ({**_GEMINI_OK, "headers": {"X-Token": "Bearer ${TOKEN}"}}, "bearer value"),
        (
            {**_GEMINI_OK, "oauth": {"enabled": True, "clientSecret": "s"}},
            "forbidden key oauth.clientSecret",
        ),
        ({**_CODEX_OK, "oauth": {"client_id": "c", "client_secret": "s"}}, "client_secret"),
        ({**_GEMINI_OK, "httpUrl": "https://memory.quantumaipartners.com"}, "not the resource"),
        ({**_GEMINI_OK, "httpUrl": "https://evil.example/mcp"}, "not the resource"),
        ({"oauth": {"enabled": True}}, "exactly one of httpUrl/url"),
        ({**_GEMINI_OK, "url": _RESOURCE}, "exactly one of httpUrl/url"),
        ({"httpUrl": _RESOURCE}, "oauth block is required"),
        ({**_GEMINI_OK, "oauth": {"enabled": False}}, "oauth is disabled"),
        ({**_CODEX_OK, "auth": "chatgpt"}, "is not oauth"),
        ({**_GEMINI_OK, "transport": "stdio"}, "stdio transport"),
        ({"url": _RESOURCE, "type": "sse", "oauth": {"enabled": True}}, "SSE"),
    ],
)
def test_memory_entry_outside_the_hosted_oauth_shape_is_refused(entry: dict, reason: str) -> None:
    problems = _memory_entry_violations(entry, _RESOURCE)
    assert any(reason in problem for problem in problems), problems


#: Committed adapter templates name the resource by this token, never by the
#: literal host: the one committed copy of the identifier is the onboarding
#: file (allowlisted by the memory egress boundary). Rendering substitutes it.
MEMORY_RESOURCE_TOKEN = "REPLACE_WITH_MEMORY_RESOURCE_IDENTIFIER"


def _render_memory_entry(entry: object, resource: str) -> object:
    """The entry as an operator renders it: the resource token -> the identifier."""
    if isinstance(entry, dict):
        return {key: _render_memory_entry(value, resource) for key, value in entry.items()}
    if isinstance(entry, list):
        return [_render_memory_entry(item, resource) for item in entry]
    return resource if entry == MEMORY_RESOURCE_TOKEN else entry


def _template_entry_violations(entry: object, resource: str) -> list[str]:
    """A committed template must point at the identifier, not repeat it, and
    render to the admitted hosted OAuth shape."""
    problems: list[str] = []
    if isinstance(entry, dict):
        urls = [entry[key] for key in _URL_KEYS if key in entry]
        if urls and urls[0] != MEMORY_RESOURCE_TOKEN:
            problems.append(f"template url must be {MEMORY_RESOURCE_TOKEN}, not {urls[0]!r}")
    return problems + _memory_entry_violations(_render_memory_entry(entry, resource), resource)


def test_template_resource_token_renders_to_the_onboarding_identifier() -> None:
    template = {**_GEMINI_OK, "httpUrl": MEMORY_RESOURCE_TOKEN}
    assert _template_entry_violations(template, _RESOURCE) == []
    literal = _template_entry_violations(_GEMINI_OK, _RESOURCE)
    assert any("template url must be" in problem for problem in literal), literal
    assert _template_entry_violations({"httpUrl": MEMORY_RESOURCE_TOKEN}, _RESOURCE) == [
        "oauth block is required"
    ]


def test_no_adapter_mcp_template_carries_a_provider_transport_or_bearer() -> None:
    """No adapter carrier declares a provider transport, a bearer, or a stdio Memory server.

    No in-file bearer, no broker URL, no provider URL, no retired
    ``graphiti-memory`` front door. A ``l9-graphite-memory`` entry is admitted
    only in the hosted OAuth Streamable HTTP shape bound to the published
    resource identifier (CANONICAL_LAW §8.10), named by MEMORY_RESOURCE_TOKEN
    and rendered from the onboarding file; any other shape under that key is
    the rejected stdio/bearer posture.
    """
    resource = _memory_resource_identifier()
    adapters = REPO_ROOT / "environment" / "agents" / "adapters"
    offenders: list[str] = []
    checked = 0
    for path in sorted(adapters.rglob("*.json")):
        try:
            config = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if not isinstance(config, dict):
            continue
        wiring = {k: v for k, v in config.items() if not k.startswith("_")}
        if "mcpServers" not in wiring and "transport" not in wiring:
            continue
        checked += 1
        rendered = json.dumps(wiring)
        rel = str(path.relative_to(REPO_ROOT))
        if _literal_bearers(wiring):
            offenders.append(f"{rel}: literal bearer")
        if "L9_CAPABILITY_BROKER_URL" in rendered:
            offenders.append(f"{rel}: broker url")
        if "GRAPHITI_MCP_" in rendered:
            offenders.append(f"{rel}: provider transport")
        servers = wiring.get("mcpServers") or {}
        if "graphiti-memory" in servers:
            offenders.append(f"{rel}: retired graphiti-memory front door")
        if MEMORY_SERVER_KEY in servers:
            for problem in _template_entry_violations(servers[MEMORY_SERVER_KEY], resource):
                offenders.append(f"{rel}: {MEMORY_SERVER_KEY}: {problem}")
    assert checked >= 5, f"adapter template discovery found only {checked} configs"
    assert offenders == [], offenders


#: Native-client coordinates each adapter template points at, never repeats.
#: token -> (onboarding client, the template's (path, key) for the client id,
#: and the callback key in the template / in onboarding host_config).
_NATIVE_TEMPLATES = (
    (
        "environment/agents/adapters/codex/config.toml.example",
        "codex-native",
        "REPLACE_WITH_CODEX_NATIVE_CLIENT_ID",
        ("client_id", ("callback_url", "callback_port")),
    ),
    (
        "environment/agents/adapters/gemini/settings.template.json",
        "gemini-native",
        "REPLACE_WITH_GEMINI_NATIVE_CLIENT_ID",
        ("clientId", ("redirectUri",)),
    ),
)
_HOST_CONFIG_KEY = {
    "callback_url": "callback_url",
    "callback_port": "callback_port",
    "redirectUri": "redirect_uri",
}


def _load_template_entry(rel: str) -> dict:
    import tomllib

    text = (REPO_ROOT / rel).read_text(encoding="utf-8")
    if rel.endswith(".json"):
        return json.loads(text)["mcpServers"][MEMORY_SERVER_KEY]
    return tomllib.loads(text)["mcp_servers"][MEMORY_SERVER_KEY]


@pytest.mark.parametrize(("rel", "client", "token", "keys"), _NATIVE_TEMPLATES)
def test_native_client_coordinates_are_derived_from_onboarding(
    rel: str, client: str, token: str, keys: tuple
) -> None:
    """Client id and callback come from memory-auth0-onboarding.yaml, not the template.

    The template names the client id by a token and the onboarding file holds
    the one committed value; once provisioned it renders to that public id.
    The fixed callback must equal the client's registered host_config and be
    one of its redirect_uris.
    """
    import yaml

    onboarding = yaml.safe_load(
        (REPO_ROOT / "ops/config/memory-auth0-onboarding.yaml").read_text(encoding="utf-8")
    )
    registered = onboarding["clients"][client]
    assert registered["client_type"] == "public"
    assert registered.get("client_secret") == "forbidden"
    oauth = _load_template_entry(rel)["oauth"]
    id_key, callback_keys = keys
    assert oauth[id_key] == token, f"{rel}: client id must be the {token} pointer"
    onboarded_id = registered.get("client_id")
    if onboarded_id is not None:
        assert isinstance(onboarded_id, str) and onboarded_id
        assert onboarded_id not in (REPO_ROOT / rel).read_text(encoding="utf-8")
    host_config = registered["host_config"]
    for key in callback_keys:
        assert oauth[key] == host_config[_HOST_CONFIG_KEY[key]], (rel, key)
    callback = oauth[callback_keys[0]]
    assert callback in registered["redirect_uris"], (rel, callback)


def test_no_adapter_codex_toml_carries_a_stdio_or_bearer_memory_server() -> None:
    """Codex reads MCP servers from TOML; the same memory-entry contract applies."""
    import tomllib

    resource = _memory_resource_identifier()
    adapters = REPO_ROOT / "environment" / "agents" / "adapters"
    offenders: list[str] = []
    checked = 0
    for path in sorted(adapters.rglob("*.toml*")):
        config = tomllib.loads(path.read_text(encoding="utf-8"))
        servers = config.get("mcp_servers") or {}
        if not servers:
            continue
        checked += 1
        rel = str(path.relative_to(REPO_ROOT))
        if "graphiti-memory" in servers or "l9-shared-memory" in servers:
            offenders.append(f"{rel}: retired memory front door")
        if _literal_bearers(servers):
            offenders.append(f"{rel}: literal bearer")
        if MEMORY_SERVER_KEY in servers:
            for problem in _template_entry_violations(servers[MEMORY_SERVER_KEY], resource):
                offenders.append(f"{rel}: {MEMORY_SERVER_KEY}: {problem}")
    assert checked >= 1, "the Codex config.toml.example was not discovered"
    assert offenders == [], offenders


# ---------------------------------------------------------------------------
# §13 — Sonar consumer uses an env token that is already present; never leaks it
# ---------------------------------------------------------------------------


def test_sonar_consumer_uses_an_env_token_on_a_model_surface_without_leaking_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Operator directive 2026-09-04: Sonar findings are resolved with the API key.

    The token reached the process outside ops/secrets (operator env, CI, a
    governed session import), so reading it is not an export. It must still
    never surface in a serialized transport or a receipt.
    """
    sys.path.insert(0, str(REPO_ROOT / "skills" / "l9-pr-remediation" / "scripts"))
    import sonar_fetch

    monkeypatch.setenv("SONAR_TOKEN", "CANARY_TOKEN_VALUE")
    monkeypatch.setenv("L9_GOVERNANCE_SURFACE", "claude-code")
    monkeypatch.setenv("CLAUDECODE", "1")
    transport = sonar_fetch.build_transport("https://sonarcloud.io/api")
    assert transport.authenticated
    assert transport.surface_trust == surface_trust.MODEL_CONTROLLED
    assert "CANARY_TOKEN_VALUE" not in json.dumps(vars(transport), default=str)
    assert "CANARY_TOKEN_VALUE" not in repr(transport)


def test_sonar_consumer_reports_unauthenticated_when_no_token_is_present(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sys.path.insert(0, str(REPO_ROOT / "skills" / "l9-pr-remediation" / "scripts"))
    import sonar_fetch

    monkeypatch.delenv("SONAR_TOKEN", raising=False)
    monkeypatch.delenv("SONARCLOUD_TOKEN", raising=False)
    # `_machine_profile` is private on purpose and has no public override: it
    # reads the SessionStart machine profile from a fixed on-disk path. Patching
    # it to None isolates this test from any real profile present on the
    # machine running the suite, so "no token anywhere" is the state under test
    # and a failure here points at the transport, not at the host's secrets.
    cb.reset_cache()
    monkeypatch.setattr(cb, "_machine_profile", lambda: None)
    transport = sonar_fetch.build_transport("https://sonarcloud.io/api")
    assert not transport.authenticated


def test_secret_plane_export_is_still_denied_on_a_model_surface(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Using a present token is not the same as resolving one: export stays denied."""
    monkeypatch.setenv("CLAUDECODE", "1")
    with pytest.raises(PermissionError):
        surface_trust.require_trusted("operator")


@pytest.mark.parametrize("adapter", ["codex", "gemini"])
def test_adapter_files_name_the_memory_host_only_through_onboarding(adapter: str) -> None:
    """Every codex/gemini adapter file names the resource through the onboarding
    pointer; none repeats the host, prose included."""
    from urllib.parse import urlsplit

    host = urlsplit(_memory_resource_identifier()).hostname
    assert host
    root = REPO_ROOT / "environment" / "agents" / "adapters" / adapter
    offenders = [
        str(path.relative_to(REPO_ROOT))
        for path in sorted(root.rglob("*"))
        if path.is_file() and host in path.read_text(encoding="utf-8")
    ]
    assert offenders == [], offenders
