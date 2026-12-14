#!/usr/bin/env python3
"""Refuse local edits of the six Core CI governance projections.

Each local file must equal the pinned Core default, derived from the Core
bytes vendored in PROJECTION.json (``core_source``) and checked against the
digests pinned below, except for projection metadata and the deltas its
overlay declares. A value weaker than Core is refused whether or not an
overlay is present.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
GOVERNANCE = ROOT / ".github" / "governance"
RECEIPT = GOVERNANCE / "PROJECTION.json"
PINNED_SOURCE = {
    "execution-profiles.yaml": "f9d9bbc6a6cad3593a3e13fa7f5554659c8d77695e72d4b4e8f220225f0628f6",
    "rule-modes.yaml": "f12cc7cac66624a1bdac0abb9be11a3e9226528730f0cd9077846074eb4009b8",
    "provider-requiredness.yaml": (
        "e958d26c9198e95a09247149af306b5dd6411202031808fe59bd87316ce6d562"
    ),
    "quality-thresholds.yaml": "98826699763663b7128054577d09d54bcd3c9e0bcaa6e66561db0bc1f7228ac5",
    "waivers.yaml": "fefa39bfbf355c58854c27735f3952d0a3e596d95f5b8cd26f0dfd6d5f7aaa07",
    "promotion-policy.yaml": "ce4697d2aaad3e41426cdc8537d09def619a73121cdc1dd016e0fc8886a98fa9",
}
CORE_REVISION = "afbaa1aab457683d71fa75f3dd9543b7eafaebed"
# Keys a projection adds to describe itself. Core's resolver reads none of them.
METADATA_KEYS = frozenset(
    {"projection", "core_revision", "source_path", "source_sha256", "overlay", "note"}
)
# file -> profile field an overlay may change -> overlay key recording Core's value.
OVERLAY_FIELDS = {
    "execution-profiles.yaml": {"strict": "upstream_strict"},
    "quality-thresholds.yaml": {"sdk_policy": "upstream_sdk_policy"},
}


def _deltas(core: Any, local: Any, path: tuple[str, ...] = ()) -> list[tuple[str, ...]]:
    """Return every path at which ``local`` differs from ``core``."""
    if isinstance(core, dict) and isinstance(local, dict):
        found: list[tuple[str, ...]] = []
        for key in sorted(set(core) | set(local)):
            if not path and key in METADATA_KEYS:
                continue
            if key not in core or key not in local:
                found.append((*path, key))
            else:
                found.extend(_deltas(core[key], local[key], (*path, key)))
        return found
    return [] if core == local and type(core) is type(local) else [path]


def _declared(name: str, delta: tuple[str, ...], core: dict, local: dict, overlay: Any) -> bool:
    """True when ``delta`` is a profile field the overlay records Core's value for.

    A declared ``strict`` delta must make the profile strict; a declared
    ``sdk_policy`` delta must name a non-empty file.
    """
    fields = OVERLAY_FIELDS.get(name, {})
    if not isinstance(overlay, dict) or len(delta) != 3 or delta[0] != "profiles":
        return False
    profile, field = delta[1], delta[2]
    if field not in fields or profile not in core.get("profiles", {}):
        return False
    local_value = (local.get("profiles") or {}).get(profile, {}).get(field)
    if field == "strict" and local_value is not True:
        return False
    if field == "sdk_policy" and not (isinstance(local_value, str) and local_value):
        return False
    recorded = overlay.get(fields[field])
    core_value = core["profiles"][profile].get(field)
    if isinstance(recorded, dict):
        return profile in recorded and recorded[profile] == core_value
    return recorded == core_value


def _weaker(name: str, core: dict, local: dict) -> list[str]:
    """Values weaker than Core, checked with or without an overlay."""
    if name != "execution-profiles.yaml":
        return []
    errors = []
    local_profiles = local.get("profiles") if isinstance(local.get("profiles"), dict) else {}
    for profile, core_profile in core.get("profiles", {}).items():
        local_profile = local_profiles.get(profile)
        if core_profile.get("strict") is True and (
            not isinstance(local_profile, dict) or local_profile.get("strict") is not True
        ):
            errors.append(f"{name}: strict for {profile} is weaker than Core")
    return errors


def check_file(name: str, core_source: Any, local_text: str) -> list[str]:
    """Compare one local projection with the vendored Core bytes."""
    if not isinstance(core_source, str):
        return [f"{name}: PROJECTION.json carries no vendored core_source"]
    if hashlib.sha256(core_source.encode("utf-8")).hexdigest() != PINNED_SOURCE[name]:
        return [f"{name}: vendored core_source does not match the pinned Core digest"]
    core = json.loads(core_source)
    try:
        local = json.loads(local_text)
    except json.JSONDecodeError as error:
        return [f"{name}: not a JSON document: {error}"]
    if not isinstance(local, dict):
        return [f"{name}: not a JSON object"]
    errors: list[str] = []
    if local.get("projection") is not True:
        errors.append(f"{name}: local file is not a generated projection")
    if local.get("core_revision") != CORE_REVISION:
        errors.append(f"{name}: core_revision does not match the pinned Core revision")
    if local.get("source_sha256") != PINNED_SOURCE[name]:
        errors.append(f"{name}: source_sha256 does not match the pinned Core default")
    overlay = local.get("overlay")
    if overlay is not None and (
        not isinstance(overlay, dict) or overlay.get("cannot_weaken") is not True
    ):
        errors.append(f"{name}: overlay must declare cannot_weaken")
    for delta in _deltas(core, local):
        if not _declared(name, delta, core, local, overlay):
            errors.append(f"{name}: undeclared delta from Core at {'.'.join(delta) or '<root>'}")
    errors.extend(_weaker(name, core, local))
    return errors


def main() -> int:
    if not RECEIPT.is_file():
        print("PROJECTION_RECEIPT_MISSING", file=sys.stderr)
        return 1
    try:
        receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        print(f"PROJECTION_RECEIPT_INVALID: {error}", file=sys.stderr)
        return 1
    errors: list[str] = []
    if not isinstance(receipt, dict) or receipt.get("core_revision") != CORE_REVISION:
        errors.append("projection receipt core_revision does not match the pinned Core revision")
        receipt = receipt if isinstance(receipt, dict) else {}
    recorded = receipt.get("files") if isinstance(receipt.get("files"), dict) else {}
    for name in PINNED_SOURCE:
        path = GOVERNANCE / name
        entry = recorded.get(name) if isinstance(recorded.get(name), dict) else {}
        if not path.is_file():
            errors.append(f"{name}: projection file missing")
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry.get("sha256"):
            errors.append(f"{name}: local edit refused; digest does not match PROJECTION.json")
        errors.extend(check_file(name, entry.get("core_source"), path.read_text(encoding="utf-8")))
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("CI governance projections match the pinned Core defaults.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
