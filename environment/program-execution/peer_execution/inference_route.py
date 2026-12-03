"""Host-local inference route for Program Execution workers (ADR-0020).

ADR-0020 keeps provider and model selection out of canonical Program
artifacts: a different inference backend is runtime configuration, never
adapter code. This module is that configuration's one reader, shared by every
provider adapter, so an adapter stays thin (PEER_EXECUTION_THIN_ADAPTER_LAW):
it asks for its route and merges what comes back into its worker's
environment.

The route is a non-secret JSON document named by ``L9_PE_INFERENCE_ROUTE``::

    {"schema": "l9.pe-inference-route.v1",
     "providers": {"claude-code-direct": {
         "env": {"ANTHROPIC_BASE_URL": "https://api.deepseek.com/anthropic",
                 "ANTHROPIC_MODEL": "deepseek-v4-pro[1m]"},
         "credential": {"name": "DEEPSEEK_API_KEY", "env": "ANTHROPIC_AUTH_TOKEN"},
         "clear_env": ["ANTHROPIC_API_KEY"]}}}

The credential is a declared capability (PE-LAW-012). Its value is bound
in-process by ``ops/secrets/capability_bind.py`` (Infisical, as this host's
machine identity) and returned only inside the worker environment. It never
enters this process's ``os.environ``, argv, the route file, a receipt or a log;
``subprocess_runner`` already drops ``*TOKEN*``/``*KEY*`` names from the
environment fingerprint. An unbound credential is BLOCKED, never a silent fall
back to the default backend: a run that asked for one model and got another
would be evidence about the wrong thing.

No route variable means no change: the worker inherits the host's backend.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from peer_execution.imports import load_module

SCHEMA = "l9.pe-inference-route.v1"
ROUTE_VARIABLE = "L9_PE_INFERENCE_ROUTE"

#: Vault names a route may bind. A route is host configuration, so it cannot
#: name an arbitrary secret to be handed to a model-driven worker.
ALLOWED_CREDENTIALS = frozenset({"DEEPSEEK_API_KEY"})

#: Worker variables a credential may be delivered in.
CREDENTIAL_TARGETS = frozenset({"ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY"})

#: Non-secret worker variables a route may set. Anything else is refused, so a
#: route cannot reconfigure hooks, settings sources, governance or authority.
ROUTE_ENV_KEYS = frozenset(
    {
        "ANTHROPIC_BASE_URL",
        "ANTHROPIC_MODEL",
        "ANTHROPIC_DEFAULT_OPUS_MODEL",
        "ANTHROPIC_DEFAULT_SONNET_MODEL",
        "ANTHROPIC_DEFAULT_HAIKU_MODEL",
        "ANTHROPIC_SMALL_FAST_MODEL",
        "CLAUDE_CODE_SUBAGENT_MODEL",
        "CLAUDE_CODE_EFFORT_LEVEL",
        "CLAUDE_CODE_AUTO_COMPACT_WINDOW",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC",
        "API_TIMEOUT_MS",
    }
)

#: Inherited variables a route may blank so they cannot outrank the credential
#: (Claude Code prefers an API key or OAuth token it finds in its environment).
CLEARABLE_ENV_KEYS = frozenset(
    {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN"}
)

_CAPABILITY_BIND = Path(__file__).resolve().parents[3] / "ops" / "secrets" / "capability_bind.py"

Binder = Callable[[str], "str | None"]


class InferenceRouteError(ValueError):
    """The route document is present but not a valid route."""


class InferenceRouteUnbound(RuntimeError):
    """The route's declared credential is not bound on this host."""


@dataclass(frozen=True)
class InferenceRoute:
    provider_id: str
    source: str
    env: Mapping[str, str]
    credential_name: str | None
    credential_env: str | None
    clear_env: tuple[str, ...]

    def metadata(self) -> dict[str, object]:
        """Facts safe for probes and receipts. Never a credential value."""
        base_url = self.env.get("ANTHROPIC_BASE_URL")
        return {
            "inference_route": SCHEMA,
            "route_source": self.source,
            "route_host": urlparse(base_url).hostname if base_url else None,
            "route_model": self.env.get("ANTHROPIC_MODEL"),
            "route_credential": self.credential_name,
        }


def _default_binder() -> Binder:
    return load_module(_CAPABILITY_BIND, "pes_capability_bind").bind


def _string_map(value: object, field: str) -> dict[str, str]:
    if not isinstance(value, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in value.items()
    ):
        raise InferenceRouteError(f"{field} must map strings to strings")
    return dict(value)


def load_route(provider_id: str, environ: Mapping[str, str] | None = None) -> InferenceRoute | None:
    """The route for ``provider_id``, or None when no route applies."""
    source = (os.environ if environ is None else environ).get(ROUTE_VARIABLE, "").strip()
    if not source:
        return None
    path = Path(source).expanduser()
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InferenceRouteError(f"{ROUTE_VARIABLE} is unreadable: {type(exc).__name__}") from exc
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise InferenceRouteError(f"route schema must be {SCHEMA}")
    providers = document.get("providers")
    if not isinstance(providers, dict):
        raise InferenceRouteError("route providers must be an object")
    entry = providers.get(provider_id)
    if entry is None:
        return None
    if not isinstance(entry, dict):
        raise InferenceRouteError(f"route for {provider_id} must be an object")
    unknown = set(entry) - {"env", "credential", "clear_env"}
    if unknown:
        raise InferenceRouteError(f"route fields not allowed: {sorted(unknown)}")
    env = _string_map(entry.get("env") or {}, "env")
    refused = sorted(set(env) - ROUTE_ENV_KEYS)
    if refused:
        raise InferenceRouteError(f"route env keys not allowed: {refused}")
    clear = entry.get("clear_env") or []
    if not isinstance(clear, list) or not set(clear) <= CLEARABLE_ENV_KEYS:
        raise InferenceRouteError(f"clear_env must be a subset of {sorted(CLEARABLE_ENV_KEYS)}")
    credential_name = credential_env = None
    if "credential" in entry:
        credential = _string_map(entry["credential"], "credential")
        credential_name = credential.get("name")
        credential_env = credential.get("env")
        if credential_name not in ALLOWED_CREDENTIALS:
            raise InferenceRouteError(f"credential must be one of {sorted(ALLOWED_CREDENTIALS)}")
        if credential_env not in CREDENTIAL_TARGETS:
            raise InferenceRouteError(f"credential env must be one of {sorted(CREDENTIAL_TARGETS)}")
    return InferenceRoute(
        provider_id=provider_id,
        source=str(path),
        env=env,
        credential_name=credential_name,
        credential_env=credential_env,
        clear_env=tuple(k for k in clear if k != credential_env),
    )


def credential_bound(route: InferenceRoute, *, bind: Binder | None = None) -> bool:
    """Whether the route's credential binds. True when it declares none."""
    if route.credential_name is None:
        return True
    return bool((bind or _default_binder())(route.credential_name))


def worker_environment(route: InferenceRoute, *, bind: Binder | None = None) -> dict[str, str]:
    """Overrides for ONE worker's environment. The credential exists only here."""
    environment = dict(route.env)
    for key in route.clear_env:
        environment[key] = ""
    if route.credential_name is not None and route.credential_env is not None:
        value = (bind or _default_binder())(route.credential_name)
        if not value:
            raise InferenceRouteUnbound(
                f"INFERENCE_ROUTE_CREDENTIAL_UNBOUND: {route.credential_name} "
                f"(route {route.source}); bind it in Infisical for this host's machine identity"
            )
        environment[route.credential_env] = value
    return environment
