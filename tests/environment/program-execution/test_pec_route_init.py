"""PEC-DELEG, route deliverable: governed, idempotent DeepSeek route initialization.

``environment/program-execution/container/route_init.py`` is the one writer of
the host route file ``pec-container.yaml`` mounts (``~/.l9/pe/inference-route.json``).
It is:

* idempotent: two runs give identical bytes, the second writes nothing;
* bound through ``ops/secrets/capability_bind.py`` (``bind_status``: name and
  source only, never a value);
* credential-by-name: the file names ``DEEPSEEK_API_KEY`` and holds no value;
* the only writer: the container entrypoint never writes the route file, so
  no agent hand-writes it; an absent file is refused and the refusal names
  this command.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
CONTAINER = REPO / "environment" / "program-execution" / "container"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


route_init = _load("pec_route_init_under_test", CONTAINER / "route_init.py")
pec = _load("pec_route_init_container", CONTAINER / "pec_container.py")


def _bound(name: str) -> dict:
    return {"name": name, "bound": True, "source": "infisical"}


def test_route_init_is_idempotent_and_names_the_credential_only(tmp_path: Path) -> None:
    target = tmp_path / "pe" / "inference-route.json"
    first = route_init.ensure(target, status=_bound)
    content = target.read_bytes()
    second = route_init.ensure(target, status=_bound)
    assert (first["status"], second["status"]) == ("written", "unchanged")
    assert target.read_bytes() == content
    assert first["sha256"] == second["sha256"] == hashlib.sha256(content).hexdigest()
    document = json.loads(content)
    entry = document["providers"]["claude-code-direct"]
    assert entry["credential"] == {"name": "DEEPSEEK_API_KEY", "env": "ANTHROPIC_AUTH_TOKEN"}
    assert first["credential"] == "DEEPSEEK_API_KEY" and first["credential_bound"] is True


def test_route_file_holds_no_secret_value(tmp_path: Path) -> None:
    sentinel = "SENTINEL-DEEPSEEK-KEY-c0de"
    calls: list[str] = []

    def status(name: str) -> dict:
        calls.append(name)
        return {"name": name, "bound": True, "source": "infisical"}

    target = tmp_path / "route.json"
    report = route_init.ensure(target, status=status)
    assert calls == ["DEEPSEEK_API_KEY"]
    text = target.read_text(encoding="utf-8")
    assert sentinel not in text and sentinel not in json.dumps(report)
    # Every value is a committed constant: the file is the canonical document, byte for byte.
    assert target.read_bytes() == route_init.canonical_bytes()
    entry = json.loads(text)["providers"]["claude-code-direct"]
    assert set(entry) == {"env", "credential", "clear_env"}
    assert set(entry["credential"].values()) == {"DEEPSEEK_API_KEY", "ANTHROPIC_AUTH_TOKEN"}


def test_route_init_refuses_an_unbound_credential(tmp_path: Path) -> None:
    target = tmp_path / "route.json"
    with pytest.raises(route_init.RouteInitError) as caught:
        route_init.ensure(target, status=lambda n: {"name": n, "bound": False, "source": "unbound"})
    assert caught.value.code == "ROUTE_CREDENTIAL_UNBOUND"
    assert not target.exists()


def test_route_init_never_silently_overwrites_a_diverged_file(tmp_path: Path) -> None:
    target = tmp_path / "route.json"
    target.write_text("{}", encoding="utf-8")
    with pytest.raises(route_init.RouteInitError) as caught:
        route_init.ensure(target, status=_bound)
    assert caught.value.code == "ROUTE_FILE_DIVERGED"
    assert target.read_text(encoding="utf-8") == "{}"
    assert route_init.ensure(target, status=_bound, replace=True)["status"] == "replaced"
    assert route_init.ensure(target, status=_bound)["status"] == "unchanged"


def test_route_init_check_writes_nothing(tmp_path: Path) -> None:
    target = tmp_path / "route.json"
    assert route_init.ensure(target, status=_bound, check_only=True)["status"] == "would_write"
    assert not target.exists()


def test_canonical_route_is_what_the_worker_reader_accepts() -> None:
    route = route_init.validate(route_init.canonical_bytes())
    assert route.credential_name == "DEEPSEEK_API_KEY"
    assert route.env["ANTHROPIC_BASE_URL"] == "https://api.deepseek.com/anthropic"


def test_binding_goes_through_capability_bind() -> None:
    """Without an injected reader, the binding check is capability_bind.bind_status."""
    status = route_init._default_status()
    assert status.__name__ == "bind_status"
    assert (
        Path(status.__code__.co_filename).resolve()
        == (REPO / "ops" / "secrets" / "capability_bind.py").resolve()
    )


def test_the_container_entrypoint_never_writes_the_route(tmp_path: Path) -> None:
    """An absent route is refused, the refusal names route_init.py, and nothing is written."""
    route = tmp_path / "pe" / "inference-route.json"
    ws = tmp_path / "ws"
    (ws / ".git").mkdir(parents=True)
    campaign = tmp_path / "CAMPAIGN_SOURCE.yaml"
    campaign.write_text("metadata: {campaign_id: X}\n", encoding="utf-8")
    config = yaml.safe_load((CONTAINER / "pec-container.yaml").read_text(encoding="utf-8"))
    config["inference_route"]["host_path"] = str(route)
    plan = pec.build_plan(
        config,
        campaign=campaign,
        workspace=ws,
        workers=None,
        environ={
            "PATH": os.environ.get("PATH", ""),
            "L9_PE_OPERATOR_INVOCATION": "run X now please",
        },
    )
    (blocker,) = [b for b in plan.blockers if b["code"] == "INFERENCE_ROUTE_FILE_MISSING"]
    assert "route_init.py" in blocker["detail"]
    assert not route.exists()


def test_flash_model_is_set_through_the_documented_claude_code_variables() -> None:
    """Q2: Claude Code documents CLAUDE_CODE_SUBAGENT_MODEL ("The default model for
    subagents") and ANTHROPIC_DEFAULT_HAIKU_MODEL ("background functionality") at
    https://code.claude.com/docs/en/model-config and /sub-agents. The worker model
    stays deepseek-v4-pro[1m]."""
    route = route_init.validate(route_init.canonical_bytes())
    assert route.env["ANTHROPIC_MODEL"] == "deepseek-v4-pro[1m]"
    assert route.env["CLAUDE_CODE_SUBAGENT_MODEL"] == "deepseek-flash[1m]"
    assert route.env["ANTHROPIC_DEFAULT_HAIKU_MODEL"] == "deepseek-flash[1m]"
    assert "ANTHROPIC_SMALL_FAST_MODEL" not in route.env  # deprecated in the docs
