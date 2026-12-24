"""The release and deployment declarations agree with each other (CG-RELEASE-C2).

.l9/release.json, .l9/deployment.yaml, the container entrypoint and the
governance MCP each name a piece of one release; these tests fail when one
drifts from the others.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import yaml

REPOSITORY = Path(__file__).resolve().parents[3]
RELEASE = REPOSITORY / ".l9" / "release.json"
PROFILE = REPOSITORY / ".l9" / "deployment.yaml"
ENTRYPOINT = REPOSITORY / "ops" / "container" / "entrypoint.sh"


def _profile() -> dict:
    return yaml.safe_load(PROFILE.read_text(encoding="utf-8"))


def _image_user() -> tuple[int, int]:
    """The uid and gid the image runs as: its last ``USER``, which must name both."""
    dockerfile = (REPOSITORY / "Dockerfile").read_text(encoding="utf-8")
    users = re.findall(r"(?m)^USER\s+(\S+)\s*$", dockerfile)
    assert users, "the image declares no USER"
    match = re.fullmatch(r"(\d+):(\d+)", users[-1])
    assert match, f"USER {users[-1]!r} is not uid:gid"
    return int(match[1]), int(match[2])


def test_release_declaration_matches_core_engine_fields() -> None:
    release = json.loads(RELEASE.read_text(encoding="utf-8"))
    assert release == {
        "schema": "l9.release/v1",
        "adapter": "python-uv",
        "version_authority": "pyproject.toml",
        "changelog": "CHANGELOG.md",
        "major_tag": False,
    }


def test_the_changelog_has_the_dated_section_for_the_pyproject_version() -> None:
    version = tomllib.loads((REPOSITORY / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]
    changelog = (REPOSITORY / "CHANGELOG.md").read_text(encoding="utf-8")
    # l9-ci-core tools/l9_release/identity.py CHANGELOG_HEADING.
    heading = re.compile(
        rf"^##\s+\[?{re.escape(version)}\]?\s+[-–—]\s+[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}\b",
        re.MULTILINE,
    )
    assert heading.search(changelog), f"no dated CHANGELOG section for {version}"


def test_the_profile_serves_the_governance_mcp_container() -> None:
    profile = _profile()
    assert profile["schema"] == "l9.deployment-profile/v2"
    assert profile["project"]["id"] == "cursor-governance"
    assert profile["project"]["runtime_profile"] == "container-service"
    runtime = profile["runtime"]
    assert runtime["user"] == "non_root"
    assert runtime["container_port"] == int(runtime["environment"]["L9_MANUS_MCP_PORT"])
    assert runtime["environment"]["L9_BINDING_STRICT"] == "1"
    for phase in ("startup", "post_deploy"):
        assert profile["health"][phase]["path"] == "/health"
    assert profile["health"]["post_deploy"]["version_field"] == "version"


def test_the_runtime_secret_project_is_not_the_operator_project() -> None:
    secrets = _profile()["secrets"]
    assert secrets["authority"] == "infisical"
    assert secrets["runtime_mode"] == "deploy_render"
    assert secrets["project_slug"] != "cursor-governance"


def test_every_target_takes_only_release_tags_and_binds_no_public_port() -> None:
    # Absent until the Founder's ingress ruling and the C2 apply; once present,
    # every target must release only tags and publish on loopback behind Caddy.
    for name, target in (_profile().get("targets") or {}).items():
        assert target["allowed_source_refs"] == ["refs/tags/v*"], name
        assert target["ingress"]["mode"] in {"external", "caddy", "none"}, name


def test_the_entrypoint_uses_the_profile_paths() -> None:
    environment = _profile()["runtime"]["environment"]
    entrypoint = ENTRYPOINT.read_text(encoding="utf-8")
    assert f"L9_GOVERNANCE_ROOT:-{environment['L9_GOVERNANCE_ROOT']}" in entrypoint
    assert f"L9_AUTHORITY_ROOT:-{environment['L9_AUTHORITY_ROOT']}" in entrypoint


def test_a_non_root_profile_runs_the_image_as_the_numeric_uid_it_creates() -> None:
    """l9-deploy verifies runtime.user non_root only from a numeric USER: a named
    user's uid cannot be checked, and the C2 deploy of v4.0.0 refused `USER l9`
    (l9-deploy run 51022289937). The final USER must be uid:gid, non-zero, and
    the uid the image's useradd creates."""
    assert _profile()["runtime"]["user"] == "non_root"
    dockerfile = (REPOSITORY / "Dockerfile").read_text(encoding="utf-8")
    users = re.findall(r"(?m)^USER\s+(\S+)\s*$", dockerfile)
    assert users, "the image declares no USER"
    final = users[-1]
    match = re.fullmatch(r"(\d+)(?::(\d+))?", final)
    assert match, f"USER {final!r} is not numeric uid[:gid]"
    uid, gid = match.group(1), match.group(2)
    assert uid != "0" and gid != "0", f"USER {final!r} is root"
    created = re.search(r"useradd\b[^\n]*--uid\s+(\d+)", dockerfile)
    assert created, "the image creates no user with an explicit --uid"
    assert uid == created.group(1), f"USER uid {uid} is not the created uid"


def test_scratch_is_the_only_persistent_volume() -> None:
    profile = _profile()
    environment = profile["runtime"]["environment"]
    mounts = {v["name"]: v["mount_path"] for v in profile["storage"]["persistent_volumes"]}
    assert mounts == {"scratch": environment["L9_CONTAINER_SCRATCH"]}
    dockerfile = (REPOSITORY / "Dockerfile").read_text(encoding="utf-8")
    for path in mounts.values():
        assert path in dockerfile, path  # the image creates each mount point for user l9
    # A cold start re-derives every historical admission; the budget must cover it.
    startup = profile["health"]["startup"]
    assert startup["attempts"] * startup["interval_seconds"] >= 240


def test_the_command_center_application_left_this_release() -> None:
    """Quantum-L9/l9-command-center owns the collector, the page and the snapshots."""
    entrypoint = ENTRYPOINT.read_text(encoding="utf-8").lower()
    assert "command_center" not in entrypoint and "command-center" not in entrypoint
    assert not any("COMMAND_CENTER" in name for name in _profile()["runtime"]["environment"])
    assert not (REPOSITORY / "ops" / "command_center").exists()


def test_the_image_takes_its_authority_revision_from_the_tree_lock() -> None:
    dockerfile = (REPOSITORY / "Dockerfile").read_text(encoding="utf-8")
    assert "generated/governance/operating_plane_v2/bundle.lock.json" in dockerfile
    assert "ARG AUTHORITY_REVISION" not in dockerfile
    assert "--depth" not in dockerfile  # the verifiers refuse a shallow checkout


def test_production_targets_c2_privately_with_a_pinned_host_key_and_public_caddy() -> None:
    target = _profile()["targets"]["production"]
    server = target["server"]
    # C2 on l9-management (l9-deploy C2-PROVISION) as l9-deploy ADR 0013's login.
    assert server["address"] == "10.90.20.10"
    assert server["ssh"] == {"user": "l9deploy", "port": 22}
    # Pinned from Host Ops Read run 50788032357; one ed25519 key, never a fingerprint.
    assert re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/]+={0,3}", server["host_key"])
    # l9-deploy ADR-0014: each persistent volume's host directory is created
    # owned by the image's numeric uid, or the non_root container cannot write it.
    uid, gid = _image_user()
    assert target["host"] == {
        "docker": "managed",
        "backup_tools": "none",
        "prerequisites": {
            "directories": [
                {
                    "path": "/srv/l9/data/cursor-governance/scratch",
                    "owner": uid,
                    "group": gid,
                    "mode": "0700",
                }
            ]
        },
    }
    volumes = [v["name"] for v in _profile()["storage"]["persistent_volumes"]]
    declared = [d["path"] for d in target["host"]["prerequisites"]["directories"]]
    assert declared == [f"/srv/l9/data/cursor-governance/{name}" for name in volumes]
    assert target["ingress"] == {
        "mode": "caddy",
        "hostnames": ["governance.quantumaipartners.com"],
    }
    assert target["secrets_environment"] == "prod"
