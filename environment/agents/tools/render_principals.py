#!/usr/bin/env python3
# L9_META
#   l9_schema: 1
#   repo: Quantum-L9/Cursor-Governance
#   path: environment/agents/tools/render_principals.py
#   layer: tool
#   owner: governance-control-plane
#   status: active
#   version: 3.0.0
#   updated: 2026-12-01
"""Render agent grants + validate ADR-0031 door/signing secrets.

Reads ``l9.cursor-governance.agent-bindings/v2`` (ADR-0039). A binding names
its actor only by ``actor_ref``; the agent id is that ref's fragment
(``l9.actor-registry/global@1#<id>``), exactly as the registry's ``rendering``
section declares. The renderer never reads a local ``agent_id`` or ``source``
(both are forbidden local identity fields under v2), and lifecycle is
``binding_status`` (active / planned / retired).

Reads (relative to trusted bases — never free-form absolute CLI paths):
  * ``--root`` / ``--registry``     agent_registry.yaml (bindings + roles, NO secrets)
  * ``--out-dir`` / ``--tokens``    agent_tokens.local.json (gitignored map; see shape below)

Writes:
  * ``--out-dir`` / ``--out``       agent_grants.json (agent_id -> principal grants)

Local map shape (gitignored)::

  {
    "agents_door_secret": "<shared >=24 chars>",
    "human_door_secret": "<human-only >=24 chars, distinct>",
    "agent_signing_keys": {"cursor": "...", "claude-code": "...", ...}
  }

Signing keys MUST be unique per agent (spoof prevention). The shared door
secret is shared across agents by design (ADR-0031). Human door secret must
never equal the agents door secret or any signing key.

Which bindings need a signing key (decision D23 = A): a binding that declares
``signing_key_env`` or ``token_env`` (the field is present, whatever its
value) uses the signed-agent door; the value must be an environment-variable
name and the map must hold that agent's own key, or rendering fails. A binding
that declares neither has no local key (the hosted OAuth door carries none,
D18): its grants still render as local-fallback grants, no key is required,
and it is left out of ``signing_key_agent_ids``.

CLI contract (Sonar LLM/CLI path-escape):
  * ``--root`` and ``--out-dir`` are the only trusted directory roots.
  * ``--registry``, ``--tokens``, and ``--out`` MUST be basenames only
    (single path segment — no directories, no ``..``, no absolute paths, no
    ``~``, no ``/`` or ``\\``); they are joined under the matching root via
    ``os.path.join`` + ``realpath`` + ``commonpath``.

Fails loudly on: path escape, duplicate identities, unknown roles,
missing/duplicate signing keys, or empty grants for writing roles.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover
    sys.stderr.write("error: pyyaml required (pip install pyyaml)\n")
    sys.exit(2)

WRITING_ROLES = {"orchestrator", "implementer", "researcher-builder", "reviewer"}
KEY_ENV_FIELDS = ("signing_key_env", "token_env")
ENV_VAR_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")
ACTOR_PREFIX = "l9.actor-registry/global@1#"
BINDING_STATUSES = {"active", "planned", "retired"}


def fail(msg: str) -> None:
    sys.stderr.write(f"error: {msg}\n")
    sys.exit(1)


def require_basename(name: str, *, label: str) -> str:
    """Reject anything that is not a single path segment (basename only)."""
    if not name or name.strip() != name:
        fail(f"{label} must be a non-empty basename without surrounding whitespace")
    if name in (".", ".."):
        fail(f"{label} must be a basename (single path segment; not '.' or '..'): {name}")
    if "/" in name or "\\" in name or os.sep in name or (os.altsep and os.altsep in name):
        fail(
            f"{label} must be a basename only (no directories, absolute paths, "
            f"relative multi-segment paths, ~, or '..'): {name}"
        )
    path = Path(name)
    if path.is_absolute() or path.expanduser() != path:
        fail(f"{label} must be a basename (no absolute path or ~): {name}")
    if path.name != name or len(path.parts) != 1:
        fail(f"{label} must be a basename (single path segment): {name}")
    return name


def under_root(root: Path, rel: str, *, label: str) -> Path:
    """Join basename under trusted ``root``; refuse escapes (Sonar-recognized pattern)."""
    name = require_basename(rel, label=label)
    base = os.path.realpath(str(root))
    if not os.path.isdir(base):
        fail(f"trusted root is not a directory: {root}")
    # Construct from base + basename only — never trust a free-form relative escape.
    target = os.path.realpath(os.path.join(base, name))
    if os.path.commonpath([base, target]) != base:
        fail(f"{label} escapes trusted root {base}: {name}")
    return Path(target)


def load_yaml(path: Path) -> dict:
    if not path.is_file():
        fail(f"registry not found: {path}")
    with open(path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        fail(f"registry did not parse to a mapping: {path}")
    return data


def actor_id_of(agent: dict) -> str:
    """The canonical actor id: the fragment of the binding's ``actor_ref``.

    Registry v2 derives ``agent_id`` from ``actor_ref`` (``rendering.agent_id``);
    no binding stores one. A missing or non-canonical ref fails closed.
    """
    ref = agent.get("actor_ref")
    if not isinstance(ref, str) or not ref.startswith(ACTOR_PREFIX):
        fail(f"binding actor_ref must be {ACTOR_PREFIX}<id>, got {ref!r}")
    actor_id = ref[len(ACTOR_PREFIX) :]
    if not actor_id:
        fail(f"binding actor_ref has an empty fragment: {ref!r}")
    return actor_id


def write_namespaces_for(agent: dict, role: str, workspace: str) -> list[str]:
    """Compute write namespace grants for one agent role."""
    assigned = list(agent.get("assigned_groups") or [])
    if role == "orchestrator":
        return ["*"]
    if role == "reviewer":
        if "*" in assigned:
            fail(f"reviewer {actor_id_of(agent)} may not be assigned '*'")
        return [f"{g}.reviews" for g in assigned]
    if role == "implementer":
        return assigned[:]
    if role == "researcher-builder":
        # The registry's workspace_group, not a hardcoded literal — must stay
        # in lockstep with ops/graphiti/group_registry.yaml.
        return [*assigned, workspace]
    return []  # observer


def grants_for(
    agent: dict, role_def: dict, workspace: str
) -> tuple[list[str], list[str], list[str]]:
    """Derive read/write/promote namespace globs for one agent."""
    role = agent["role"]
    read_ns = list(role_def.get("read_namespaces") or [])
    promote_ns = list(role_def.get("promote_namespaces") or [])
    write_ns = write_namespaces_for(agent, role, workspace)
    if role in WRITING_ROLES and not write_ns:
        fail(f"agent {actor_id_of(agent)} has writing role '{role}' but no grants")
    return read_ns, sorted(set(write_ns)), promote_ns


def declares_signing_key(agent_id: str, agent: dict) -> bool:
    """Whether the binding uses the signed-agent door (D23).

    Present-but-unusable is not the same as absent: a declared key field whose
    value is empty or not an environment-variable name fails closed, it never
    falls through to the keyless path.
    """
    declared = [f for f in KEY_ENV_FIELDS if f in agent]
    for fld in declared:
        value = agent.get(fld)
        if not isinstance(value, str) or not ENV_VAR_NAME.match(value):
            fail(f"agent {agent_id}: {fld} must be an environment-variable name, got {value!r}")
    return bool(declared)


def require_unique(value: str, seen_ids: set[str]) -> None:
    if value in seen_ids:
        fail(f"duplicate identity value across agents: '{value}'")
    seen_ids.add(value)


def require_signing_key(
    agent_id: str, keys: dict, tokens_path: Path, seen_keys: dict[str, str]
) -> str:
    """Per-agent HMAC signing key — MUST be unique (ADR-0031 spoof prevention)."""
    key = keys.get(agent_id)
    if not key or not isinstance(key, str) or len(key) < 24:
        fail(f"agent {agent_id}: signing key missing or shorter than 24 chars in {tokens_path}")
    if key in seen_keys:
        fail(
            f"agents '{seen_keys[key]}' and '{agent_id}' share a signing key "
            "— each agent MUST have its own signing key (door secret is shared separately)"
        )
    seen_keys[key] = agent_id
    return key


def load_local_secret_map(tokens_path: Path) -> tuple[str, str, dict[str, str]]:
    with open(tokens_path, encoding="utf-8") as fh:
        raw = json.load(fh)
    if not isinstance(raw, dict):
        fail("local secret map must be a JSON object")
    # Backward compatible: flat agent_id->token map becomes signing keys only
    if "agent_signing_keys" in raw or "agents_door_secret" in raw:
        door = raw.get("agents_door_secret")
        human = raw.get("human_door_secret")
        keys = raw.get("agent_signing_keys") or {}
    else:
        door = raw.get("_agents_door_secret") or raw.get("agents_door_secret")
        human = raw.get("_human_door_secret") or raw.get("human_door_secret")
        keys = {
            k: v
            for k, v in raw.items()
            if not k.startswith("_")
            and k not in {"agents_door_secret", "human_door_secret", "agent_signing_keys"}
        }
    if not isinstance(keys, dict):
        fail("agent_signing_keys must be an object")
    if not door or not isinstance(door, str) or len(door) < 24:
        fail(f"agents_door_secret missing or too short in {tokens_path}")
    if not human or not isinstance(human, str) or len(human) < 24:
        fail(f"human_door_secret missing or too short in {tokens_path}")
    if human == door:
        fail("human_door_secret must not equal agents_door_secret")
    if human in keys.values() or door in keys.values():
        fail("door secrets must not equal any agent signing key")
    return door, human, {str(k): str(v) for k, v in keys.items()}


def build_principal(
    agent: dict,
    role_def: dict,
    *,
    tenant: str,
    organization: str,
    workspace: str,
) -> dict:
    role = agent["role"]
    read_ns, write_ns, promote_ns = grants_for(agent, role_def, workspace)
    return {
        "principal_id": agent["principal_id"],
        "tenant_id": tenant,
        "organization_id": organization,
        "workspace_id": workspace,
        "user_id": agent["user_id"],
        "agent_id": actor_id_of(agent),
        "roles": [role, "memory-client"],
        "read_namespaces": read_ns,
        "write_namespaces": write_ns,
        "promote_namespaces": promote_ns,
        "is_admin": bool(role_def.get("is_admin", False)),
    }


def process_agent(
    key: str,
    agent: dict,
    roles: dict,
    *,
    include_planned: bool,
    signing_keys: dict,
    tokens_path: Path,
    seen_ids: set[str],
    seen_keys: dict[str, str],
    tenant: str,
    organization: str,
    workspace: str,
) -> tuple[str, dict] | None:
    if not isinstance(agent, dict):
        fail(f"agents.{key}: binding must be a mapping")
    agent_id = actor_id_of(agent)
    if agent_id != key:
        fail(f"agents.{key}: actor_ref fragment '{agent_id}' must equal its key")
    status = agent.get("binding_status")
    if status not in BINDING_STATUSES:
        fail(f"agent {agent_id}: binding_status must be one of {sorted(BINDING_STATUSES)}")
    if status == "retired" or (status == "planned" and not include_planned):
        return None
    role = agent.get("role")
    if role not in roles:
        fail(f"agent {agent_id}: unknown role '{role}'")
    for fld in ("user_id", "principal_id"):
        if not agent.get(fld):
            fail(f"agent {agent_id}: missing field '{fld}'")
    keyed = declares_signing_key(agent_id, agent)
    for uniq in (agent_id, agent["user_id"], agent["principal_id"]):
        require_unique(uniq, seen_ids)
    # Human private entrance uses human_door_secret, not an agent signing key
    if agent.get("private_entrance"):
        return agent_id, build_principal(
            agent,
            roles[role],
            tenant=tenant,
            organization=organization,
            workspace=workspace,
        )
    if keyed:
        require_signing_key(agent_id, signing_keys, tokens_path, seen_keys)
    principal = build_principal(
        agent,
        roles[role],
        tenant=tenant,
        organization=organization,
        workspace=workspace,
    )
    return agent_id, principal


def write_under_root(root: Path, rel: str, content: str, *, label: str) -> Path:
    """Validate relative path under root, then write via open()."""
    path = under_root(root, rel, label=label)
    parent = path.parent
    # Parent is still under root (commonpath already enforced on ``path``).
    os.makedirs(parent, exist_ok=True)
    target = os.path.realpath(str(path))
    base = os.path.realpath(str(root))
    if os.path.commonpath([base, target]) != base:
        fail(f"{label} escaped trusted root before write: {rel}")
    with open(target, "w", encoding="utf-8") as fh:
        fh.write(content)
    return Path(target)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--root",
        type=Path,
        required=True,
        help="Trusted pack directory (registry is resolved under this root)",
    )
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Trusted directory for --tokens and --out (default: same as --root)",
    )
    ap.add_argument(
        "--registry",
        default="agent_registry.yaml",
        help="Registry basename under --root (default: agent_registry.yaml)",
    )
    ap.add_argument(
        "--tokens",
        default="agent_tokens.local.json",
        help="Secret map basename under --out-dir (default: agent_tokens.local.json)",
    )
    ap.add_argument(
        "--out",
        default="agent_grants.json",
        help="Output basename under --out-dir (default: agent_grants.json)",
    )
    ap.add_argument("--tenant", default="l9")
    ap.add_argument("--organization", default="quantum-l9")
    ap.add_argument(
        "--include-planned",
        action="store_true",
        help="also emit principals for binding_status=planned agents",
    )
    args = ap.parse_args()

    root = Path(os.path.realpath(str(args.root.expanduser())))
    out_dir = Path(os.path.realpath(str((args.out_dir or args.root).expanduser())))

    # Validate basename-only path contracts up front (before any file I/O).
    registry_path = under_root(root, args.registry, label="--registry")
    tokens_path = under_root(out_dir, args.tokens, label="--tokens")
    _ = under_root(out_dir, args.out, label="--out")  # reject .. / absolute early

    registry = load_yaml(registry_path)
    roles = registry.get("roles") or {}
    agents = registry.get("agents") or {}
    workspace = registry.get("workspace_group", "igor-workspace")

    if not tokens_path.is_file():
        fail(f"secret map not found: {tokens_path} (create it locally; never commit it)")
    _door, _human, signing_keys = load_local_secret_map(tokens_path)

    seen_keys: dict[str, str] = {}
    seen_ids: set[str] = set()
    grants: dict[str, dict] = {}

    for key, agent in agents.items():
        result = process_agent(
            key,
            agent,
            roles,
            include_planned=args.include_planned,
            signing_keys=signing_keys,
            tokens_path=tokens_path,
            seen_ids=seen_ids,
            seen_keys=seen_keys,
            tenant=args.tenant,
            organization=args.organization,
            workspace=workspace,
        )
        if result is None:
            continue
        agent_id, principal = result
        grants[agent_id] = principal

    if not grants:
        fail("no active agents produced grants")

    # Default output name for ADR-0031
    out_name = args.out
    if out_name == "auth_tokens.json":
        out_name = "agent_grants.json"
    # The grants file is secret-free by construction: principals plus the ids of
    # the granted agents whose signing key was validated above. Ids are taken
    # from the rendered grants, never from the secret store's key material. A
    # keyless binding (D23) and the private entrance validated no key, so they
    # are not listed.
    validated = set(seen_keys.values())
    payload = {
        "schema_version": 1,
        "auth_scheme": "shared-door-plus-signed-assertion",
        "grants": grants,
        "signing_key_agent_ids": sorted(agent_id for agent_id in grants if agent_id in validated),
    }
    out_path = write_under_root(
        out_dir, out_name, json.dumps(payload, indent=2) + "\n", label="--out"
    )
    try:
        out_path.chmod(0o600)
    except OSError as e:
        sys.stderr.write(f"warning: could not chmod 0600 {out_path}: {e}\n")
    sys.stderr.write(
        f"wrote {len(grants)} grant(s) -> {out_path} (agents: {', '.join(sorted(grants))})\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
