#!/usr/bin/env python3
"""Validate the Manus adapter's thin, provider-neutral surface contract."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ADAPTER_RELATIVE = Path("environment/agents/adapters/manus")
#: Canonical actor registry coordinate prefix (rule 64).
ACTOR_REF_PREFIX = "l9.actor-registry/global@1#"
REQUIRED_ENV = {
    "L9_GOVERNANCE_REPO": "Quantum-L9/Cursor-Governance",
    "L9_GOVERNANCE_SURFACE": "manus",
    "USER_ID": "manus_agent",
    "L9_MEMORY_AGENT_ID": "manus",
    "L9_MEMORY_SOURCE": "manus",
    "L9_AGENT_ROLE": "researcher-builder",
    "L9_AUTONOMY_ENABLED": "true",
    "L9_L4_LOCAL_AUTONOMY": "1",
    "L9_WORKTREE_ISOLATION": "1",
}
FORBIDDEN_ENV = {
    "GRAPHITI_MCP_URL",
    "GRAPHITI_MCP_TOKEN",
    "L9_MEMORY_HTTP_URL",
    "L9_MEMORY_CLIENT_TOKEN",
    "L9_CAPABILITY_BROKER_URL",
    "INFISICAL_CLIENT_SECRET",
    "INFISICAL_TOKEN",
    "SONAR_TOKEN",
    "SEMGREP_APP_TOKEN",
    "L9_MERGE_AUTHORIZED",
    "L9_PUBLISH_PATH_OVERRIDE",
}
REQUIRED_BOOTSTRAP_TEXT = (
    "L9_GOVERNANCE_SURFACE=manus",
    "CANONICAL_LAW.md",
    "AGENTS.md",
    "ops/autonomy/surface_profile.yaml",
    "PR_REMEDIATE=0 make pr",
)
# Repository authority chain (CLAUDE.md / rules 01-authority-chain), highest
# first. The bootstrap must state these rungs in exactly this order inside its
# "Apply authority in this order:" sentence; marker presence alone is not enough.
AUTHORITY_SENTENCE_PREFIX = "Apply authority in this order:"
AUTHORITY_ORDER = (
    "CANONICAL_LAW.md",
    "ops/autonomy/surface_profile.yaml",
    "AGENTS.md",
    "SKILL.md",
)


def authority_order_errors(bootstrap: str) -> list[str]:
    """Return violations of the declared authority order in ``bootstrap``.

    The check is order-sensitive: every rung of ``AUTHORITY_ORDER`` must appear
    in the authority sentence, and each must appear after the previous one.
    """
    start = bootstrap.find(AUTHORITY_SENTENCE_PREFIX)
    if start < 0:
        return [f"session bootstrap has no {AUTHORITY_SENTENCE_PREFIX!r} sentence"]
    end = bootstrap.find("\n\n", start)
    sentence = bootstrap[start:] if end < 0 else bootstrap[start:end]
    expected = " -> ".join(AUTHORITY_ORDER)
    positions: list[int] = []
    for rung in AUTHORITY_ORDER:
        index = sentence.find(rung)
        if index < 0:
            return [f"session bootstrap authority sentence omits {rung}; expected {expected}"]
        positions.append(index)
    if positions != sorted(positions) or len(set(positions)) != len(positions):
        return [f"session bootstrap authority order is wrong; expected {expected}"]
    return []


def _load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"YAML object required: {path}")
    return data


def _load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or not key:
            raise ValueError(f"invalid environment assignment in {path.name}: {raw!r}")
        values[key] = value
    return values


def _contains_forbidden_key(value: Any) -> bool:
    if isinstance(value, dict):
        for key, nested in value.items():
            if str(key).lower() in {"env", "headers", "url"}:
                return True
            if _contains_forbidden_key(nested):
                return True
    elif isinstance(value, list):
        return any(_contains_forbidden_key(item) for item in value)
    return False


def _renderer() -> Any:
    """The connector renderer from this adapter's own source checkout, never a caller root."""
    path = Path(__file__).resolve().parent / "render_memory_mcp_connector.py"
    spec = importlib.util.spec_from_file_location("manus_memory_connector_renderer", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def memory_connector_errors(repo_root: Path) -> list[str]:
    """The hosted Memory connector: rendered from onboarding, honest about admission."""
    renderer = _renderer()
    errors = list(renderer.drift_errors(repo_root))
    try:
        connector = renderer.committed(repo_root)
    except renderer.ConnectorError as exc:
        return errors or [str(exc)]
    if connector.get("transport") != "streamable-http":
        errors.append("memory MCP carrier must require hosted Streamable HTTP")
    authentication = connector.get("authentication") or {}
    if authentication.get("registration") != "manus-native":
        errors.append("memory connector must use the manus-native client registration")
    if authentication.get("client_secret") != "forbidden":
        errors.append("memory connector must forbid a client secret")
    form = connector.get("manus_form") or {}
    if form.get("sign_in_form_shape") != renderer.UNKNOWN_SIGN_IN_FORM:
        errors.append("Manus OAuth form shape must stay UNKNOWN while vendor docs are silent")
    if connector.get("identity") != {
        "actor_ref": ACTOR_REF_PREFIX + "manus",
        "surface_ref": "l9.surface-registry/global@1#manus-cloud",
        "registration_is_authentication": False,
    }:
        errors.append("memory identity registration must not imply authentication")
    errors.extend(renderer.actor_admission_errors(connector.get("actor_admission")))
    if (connector.get("readiness") or {}).get("live") != "UNKNOWN":
        errors.append("memory readiness must keep live UNKNOWN; the repository cannot prove it")
    if (
        set((connector.get("fallback") or {}).values()) != {"forbidden"}
        or len(connector.get("fallback") or {}) != 6
    ):
        errors.append("memory must forbid retired transport and operator fallbacks")
    if {"command", "args", "authority_delivery", "callback"}.intersection(connector):
        errors.append("memory carrier must not contain executable or invented client material")
    if "mcpServers" in connector or _contains_forbidden_key(connector):
        errors.append(
            "memory MCP carrier must not contain a literal URL key, headers, "
            "environment, or server entry"
        )
    return errors


def _memory_binding(repo_root: Path) -> dict[str, Any]:
    """Admission layer from the committed connector; unreadable means UNKNOWN."""
    try:
        connector = _renderer().committed(repo_root)
    except (ImportError, OSError, ValueError):
        connector = {}
    admission = (connector.get("actor_admission") or {}).get("status", "UNKNOWN")
    readiness = connector.get("readiness") or {}
    return {
        "status": readiness.get("status", "UNKNOWN"),
        "connector": "hosted-native",
        "native_client": (connector.get("authentication") or {}).get("registration", "UNKNOWN"),
        "actor_admission": admission,
        "writes": readiness.get("writes", "UNKNOWN"),
    }


def canonical_identity_errors(repo_root: Path) -> list[str]:
    """Delegate the complete canonical owner checks, including receipt bytes.

    Load trusted checker code from this adapter's source checkout, not a caller
    fixture; rebind its document paths only. No duplicated hashes or resolver.
    """
    source_root = Path(__file__).resolve().parents[4]
    owner_path = source_root / "tools/assurance/check_canonical_identity_projection.py"
    failures: list[str] = []
    saved = list(sys.path)
    try:
        sys.path.insert(0, str(source_root))
        spec = importlib.util.spec_from_file_location("manus_canonical_assurance", owner_path)
        if spec is None or spec.loader is None:
            return ["canonical identity assurance owner unavailable"]
        owner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(owner)
        # ROOT also controls receipt-verifier imports: retain the trusted source
        # checkout. The caller's repository is data only, never executable code.
        owner.BINDING_PATH = (
            repo_root / "governance/authority-bindings/canonical-agent-identity.yaml"
        )
        owner.AGENT_REGISTRY_PATH = repo_root / "environment/agents/agent_registry.yaml"
        owner.PROJECTION_PATH = repo_root / "generated/governance/canonical_identity.yaml"
        owner.RECEIPT_PATH = repo_root / "generated/governance/canonical_identity.receipt.yaml"
        binding = owner._load_yaml(owner.BINDING_PATH, failures)
        registry = owner._load_yaml(owner.AGENT_REGISTRY_PATH, failures)
        projection = owner._load_yaml(owner.PROJECTION_PATH, failures)
        receipt = owner._load_yaml(owner.RECEIPT_PATH, failures)
        if failures:
            return failures
        owner._validate_binding(binding, failures)
        owner._validate_projection(binding, projection, failures)
        owner._validate_receipt(binding, projection, receipt, failures)
        owner._validate_agent_registry(registry, projection, failures)
        from ops.memory.agent_identity import actor_ref_from_binding
        from ops.memory.identity_projection import verify_identity_projection

        manus = (registry.get("agents") or {}).get("manus")
        if not isinstance(manus, dict):
            failures.append("active Manus operating binding is required")
        else:
            if manus.get("binding_status") != "active":
                failures.append("Manus binding_status must be active")
            if {"agent_id", "source", "status"}.intersection(manus):
                failures.append("Manus binding forbids legacy agent_id/source/status overrides")
            if actor_ref_from_binding("manus", manus) != ACTOR_REF_PREFIX + "manus":
                failures.append("Manus actor_ref must name the exact canonical actor")
            if manus.get("surface_refs") != ["l9.surface-registry/global@1#manus-cloud"]:
                failures.append("Manus surface_refs must name the current manus-cloud assignment")
            failures.extend(
                verify_identity_projection(
                    projection,
                    receipt,
                    owner.PROJECTION_PATH.read_bytes(),
                    binding,
                    actor_id="manus",
                    surface_id="manus-cloud",
                )
            )
    except (ImportError, OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        failures.append(f"canonical identity assurance failed: {exc}")
    finally:
        sys.path[:] = saved
    return failures


def _structural_errors(repo_root: Path) -> list[str]:
    errors: list[str] = []
    adapter = repo_root / ADAPTER_RELATIVE
    required_files = {
        "README.md",
        "capability_source.py",
        "environment.env.example",
        "infisical-mcp-connector.json",
        "infisical_capabilities.json",
        "infisical_mcp_server.py",
        "install.sh",
        "mcp-connector.json",
        "mcp_server.py",
        "memory-mcp-connector.json",
        "memory_lifecycle.py",
        "materialize_memory_authority.py",
        "render_infisical_capabilities.py",
        "render_infisical_mcp_connector.py",
        "render_mcp_connector.py",
        "render_memory_mcp_connector.py",
        "serve_infisical_mcp.sh",
        "serve_mcp.sh",
        "serve_memory_mcp.sh",
        "session_bootstrap.md",
        "session_env.sh",
        "setup.md",
    }
    for filename in sorted(required_files):
        if not (adapter / filename).is_file():
            errors.append(f"missing adapter file: {filename}")
    if errors:
        return errors

    registry = _load_yaml(repo_root / "environment/agents/agent_registry.yaml")
    manus = (registry.get("agents") or {}).get("manus")
    if not isinstance(manus, dict):
        return ["agent registry has no manus entry"]

    env = _load_env(adapter / "environment.env.example")
    # Canonical actor identity is the actor_ref fragment (rule 64); the
    # operating registry no longer carries agent_id / source.
    actor_ref = str(manus.get("actor_ref") or "")
    actor_id = (
        actor_ref.removeprefix(ACTOR_REF_PREFIX) if actor_ref.startswith(ACTOR_REF_PREFIX) else None
    )
    expected_from_registry = {
        "USER_ID": manus.get("user_id"),
        "L9_MEMORY_AGENT_ID": actor_id,
        "L9_MEMORY_SOURCE": actor_id,
        "L9_AGENT_ROLE": manus.get("role"),
    }
    for key, expected in {**REQUIRED_ENV, **expected_from_registry}.items():
        if env.get(key) != expected:
            errors.append(f"environment {key}={env.get(key)!r}, expected {expected!r}")
    for key in sorted(FORBIDDEN_ENV & env.keys()):
        errors.append(f"environment must not declare {key}")
    if "L9_GOVERNANCE_DIR" in env:
        errors.append("environment must not declare L9_GOVERNANCE_DIR with a literal hosted path")

    connector = json.loads((adapter / "mcp-connector.json").read_text(encoding="utf-8"))
    if connector.get("transport") != "streamable-http":
        errors.append("MCP carrier must declare the streamable HTTP governance transport")
    if connector.get("endpoint_path") != "/mcp" or connector.get("health_path") != "/health":
        errors.append("MCP carrier must declare /mcp and /health endpoints")
    if connector.get("memory") != {
        "agent_lane": "hosted-native-oauth-streamable-http",
        "lifecycle": "bearer-protected-status-compatibility-stubs",
        "startup": "health-only-on-demand-no-write-precondition",
        "fallback": "fail-closed-no-local-operator-identity",
    }:
        errors.append("MCP carrier must declare the bounded Manus memory lifecycle boundary")
    if connector.get("safety") != {
        "no_shell": True,
        "no_credentials": True,
        "no_arbitrary_file_access": True,
        "no_repository_write_tools": True,
    }:
        errors.append("MCP carrier must preserve the governance MCP safety boundary")
    authentication = connector.get("authentication")
    if (
        not isinstance(authentication, dict)
        or authentication.get("bootstrap_requires") != "bearer-token-file"
    ):
        errors.append("MCP carrier must require bearer protection before bootstrap access")
    elif authentication.get("apply_bootstrap_requires") != (
        "bearer-token-file plus --allow-bootstrap-apply"
    ):
        errors.append("MCP carrier must require an explicit apply authorization flag")
    if "mcpServers" in connector or _contains_forbidden_key(connector):
        errors.append(
            "MCP carrier must not contain a deployment URL, headers, environment, or server entry"
        )

    errors.extend(memory_connector_errors(repo_root))

    infisical_connector = json.loads(
        (adapter / "infisical-mcp-connector.json").read_text(encoding="utf-8")
    )
    expected_connector = {
        "name": "l9-manus-infisical",
        "transport": "stdio",
        "status": "native-connector-template-requires-machine-identity",
        "launcher": "serve_infisical_mcp.sh",
        "renderer": "render_infisical_mcp_connector.py",
        "capability_manifest": "infisical_capabilities.json",
        "secret_delivery": "encrypted-connector-env",
        "secret_exposure": "forbidden",
    }
    for key, expected in expected_connector.items():
        if infisical_connector.get(key) != expected:
            errors.append(
                f"Infisical connector {key}={infisical_connector.get(key)!r}, expected {expected!r}"
            )
    if "mcpServers" in infisical_connector or _contains_forbidden_key(infisical_connector):
        errors.append(
            "Infisical connector carrier must not contain a URL, headers, environment, "
            "or server entry"
        )

    try:
        capabilities = json.loads(
            (adapter / "infisical_capabilities.json").read_text(encoding="utf-8")
        )
    except json.JSONDecodeError as exc:
        errors.append(f"Infisical capability manifest is invalid JSON: {exc}")
        capabilities = {}
    if capabilities.get("schema") != "l9.manus.infisical-capabilities.v1":
        errors.append("Infisical capability manifest has the wrong schema")
    # The manifest is a derived artefact. Digest equality with the canonical
    # registry is checked here as well as in the renderer's --check mode, so a
    # stale file fails even when the validator is run on its own.
    generated = capabilities.get("generated")
    if not isinstance(generated, dict) or generated.get("do_not_edit") is not True:
        errors.append(
            "Infisical capability manifest must declare generated.do_not_edit: true — "
            "it is derived from ops/secrets/capabilities.yaml, never hand-edited"
        )
    else:
        if generated.get("source") != "ops/secrets/capabilities.yaml":
            errors.append(
                "Infisical capability manifest must name ops/secrets/capabilities.yaml "
                "as its source"
            )
        registry_path = repo_root / "ops/secrets/capabilities.yaml"
        if not registry_path.is_file():
            errors.append("canonical capability registry ops/secrets/capabilities.yaml is missing")
        elif (
            generated.get("source_sha256") != hashlib.sha256(registry_path.read_bytes()).hexdigest()
        ):
            errors.append(
                "Infisical capability manifest is stale: generated.source_sha256 does not "
                "match ops/secrets/capabilities.yaml — re-run "
                "render_infisical_capabilities.py"
            )
    github = (capabilities.get("capabilities") or {}).get("github.get_repository")
    if not isinstance(github, dict):
        errors.append("Infisical capability manifest must declare github.get_repository")
    else:
        if github.get("secret_key") != "GITHUB_TOKEN":
            errors.append("github.get_repository must use the GITHUB_TOKEN inventory key")
        if github.get("origin") != "https://api.github.com" or github.get("method") != "GET":
            errors.append("github.get_repository must be a fixed GitHub HTTPS GET capability")

    server = (adapter / "infisical_mcp_server.py").read_text(encoding="utf-8")
    for marker in (
        "infisical_status",
        "infisical_list_secret_metadata",
        "infisical_invoke",
        '"viewSecretValue": "false"',
        "response was withheld",
    ):
        if marker not in server:
            errors.append(f"Infisical MCP server is missing safety marker: {marker}")
    for forbidden in ("os.environ[", "subprocess.", "shell=True", "GET /secret"):
        if forbidden in server:
            errors.append(
                f"Infisical MCP server contains a forbidden secret-exposure pattern: {forbidden}"
            )

    bootstrap = (adapter / "session_bootstrap.md").read_text(encoding="utf-8")
    for marker in REQUIRED_BOOTSTRAP_TEXT:
        if marker not in bootstrap:
            errors.append(f"session bootstrap is missing required authority marker: {marker}")
    errors.extend(authority_order_errors(bootstrap))
    for forbidden in ("Authorization:", "Bearer ", "GRAPHITI_MCP_URL", "https://memory."):
        if forbidden in bootstrap:
            errors.append(f"session bootstrap contains retired provider material: {forbidden}")

    server = (adapter / "mcp_server.py").read_text(encoding="utf-8")
    for marker in (
        "governance_status",
        "governance_validate",
        "governance_bootstrap",
        "memory_lifecycle_start",
        "memory_lifecycle_close",
        "--enable-memory-lifecycle",
        "streamable-http",
    ):
        if marker not in server:
            errors.append(f"MCP server is missing required governance tool marker: {marker}")
    for forbidden in ("shell=True", "os.system(", "GRAPHITI_MCP_URL", "L9_MEMORY_HTTP_URL"):
        if forbidden in server:
            errors.append(f"MCP server contains prohibited surface behavior: {forbidden}")

    lifecycle = (adapter / "memory_lifecycle.py").read_text(encoding="utf-8")
    for marker in (
        "native_memory_status",
        "hosted-native",
        "health-only",
        "close_session",
        "manus-session-start",
        "manus-session-end",
        "require_signed_agent_door",
    ):
        if marker not in lifecycle:
            errors.append(f"Manus memory lifecycle is missing canonical marker: {marker}")
    for forbidden in (
        "from ops.memory",
        "from ops.graphiti",
        "subprocess.",
        "tempfile.",
        "GRAPHITI_MCP_URL",
        "L9_MEMORY_HTTP_URL",
    ):
        if forbidden in lifecycle:
            errors.append(
                f"Manus memory lifecycle contains prohibited transport material: {forbidden}"
            )

    launcher = (adapter / "serve_mcp.sh").read_text(encoding="utf-8")
    for marker in (".venv/bin/python", "mcp_server.py", "--governance-root"):
        if marker not in launcher:
            errors.append(f"MCP launcher is missing required marker: {marker}")

    memory_launcher = (adapter / "serve_memory_mcp.sh").read_text(encoding="utf-8")
    for marker in ("RETIRED", "stdio/HMAC", "--governance", "exit 2"):
        if marker not in memory_launcher:
            errors.append(f"memory MCP launcher is missing required marker: {marker}")
    for forbidden in (
        "export_agent_assertion_env.sh",
        "materialize_memory_authority.py",
        "mktemp",
        "l9-memory-server",
        "source ",
        "exec ",
        "http://",
        "https://",
    ):
        if forbidden in memory_launcher:
            errors.append(
                f"memory MCP launcher contains prohibited transport material: {forbidden}"
            )
    if "export_agent_assertion_env.sh" in launcher:
        errors.append("governance launcher must not mint Memory assertions")
    if "${!L9_MEMORY_@}" not in launcher or "unset L9_MANUS_MEMORY_AUTHORITY_JSON" not in launcher:
        errors.append("governance launcher must strip inherited Memory authority")

    installer = (adapter / "install.sh").read_text(encoding="utf-8")
    for marker in (
        "validate_manus_adapter.py",
        "--repo-root",
        "--workspace",
        "bootstrap_agent_environment.sh",
        "--surface manus",
        "session_env.sh",
        "ensure_authority_checkout.sh",
    ):
        if marker not in installer:
            errors.append(f"installer is missing native-connector validation marker: {marker}")
    for forbidden in ("git clone", "curl ", "GRAPHITI_MCP_"):
        if forbidden in installer:
            errors.append(f"installer contains out-of-scope implementation: {forbidden}")
    return errors


def validation_report(repo_root: Path) -> dict[str, Any]:
    """Offline layers: contract/canonical PASS never means live ready."""
    try:
        structural = _structural_errors(repo_root)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as exc:
        structural = [f"adapter structural validation failed: {exc}"]
    canonical = canonical_identity_errors(repo_root)
    return {
        "schema": "l9.manus.adapter-validation.v1",
        "structural": {"status": "PASS" if not structural else "FAIL", "errors": structural},
        "canonical_identity": {"status": "PASS" if not canonical else "FAIL", "errors": canonical},
        "native_binding": _memory_binding(repo_root),
        "live": {"status": "UNKNOWN", "authentication": "unverified", "scope_access": "unverified"},
        "memory_ready": False,
        "coding_session_requires_memory": False,
        "errors": structural + canonical,
    }


def validate(repo_root: Path) -> list[str]:
    """Compatibility API: errors concern contracts, never live availability."""
    return validation_report(repo_root)["errors"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[4],
        help="repository root containing environment/agents",
    )
    parser.add_argument(
        "--json", action="store_true", help="Emit separated offline assurance layers"
    )
    args = parser.parse_args(argv)
    report = validation_report(args.repo_root.resolve())
    errors = report["errors"]
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    if errors:
        print("FAIL — Manus adapter contract violations:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    binding = report["native_binding"]
    print(
        "PASS — adapter structural/canonical assurance; Memory hosted-native "
        f"({binding['native_client']}), actor {binding['actor_admission']}, live UNKNOWN",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
