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
# Core's bundled SDK finding policy at CORE_REVISION, vendored in PROJECTION.json
# (``sdk_policy_source``). An ``sdk_policy`` overlay replaces it, so the policy the
# overlay names is compared with these bytes rule by rule.
CORE_SDK_POLICY_PATH = ".github/actions/resolve-governance/semgrep-policy.yaml"
CORE_SDK_POLICY_SHA256 = "be401bbc9610bec07773527feb17e60ab92768631b054ea4aacd222e600f4b12"
# How strongly a finding-policy mode holds a finding (l9-ci-sdk RuleMode). A mode
# not listed here is refused. ``unresolved`` fails only a strict run (l9-ci-sdk
# l9_ci/integration/projection.py), so it counts as blocking under a strict
# profile and as advisory under any other.
MODE_RANK = {"disabled": 0, "shadow": 1, "advisory": 2, "blocking": 3}
UNRESOLVED = "unresolved"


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


def _rank(mode: Any, strict: bool) -> int | None:
    if mode == UNRESOLVED:
        return MODE_RANK["blocking"] if strict else MODE_RANK["advisory"]
    return MODE_RANK.get(mode) if isinstance(mode, str) else None


def _policy_modes(document: Any) -> tuple[Any, dict[str, Any]] | None:
    """(default mode, {rule id: mode}) of an ``l9.finding-policy/v1`` document."""
    if not isinstance(document, dict) or document.get("schema") != "l9.finding-policy/v1":
        return None
    defaults = document.get("defaults")
    rules = document.get("rules", {})
    if not isinstance(defaults, dict) or not isinstance(rules, dict):
        return None
    modes: dict[str, Any] = {}
    for rule_id, rule in rules.items():
        if not isinstance(rule, dict):
            return None
        modes[rule_id] = rule.get("mode")
    return defaults.get("mode", UNRESOLVED), modes


def check_sdk_policy(
    policy_name: str, core_source: Any, local_text: str, *, strict: bool
) -> list[str]:
    """Refuse an overlay ``sdk_policy`` that holds any finding less strongly than Core.

    Every finding Core classifies (its default and each of its rules) must be held
    at least as strongly by the named policy, and every rule the named policy adds
    must be at least as strong as Core's default, which is what Core would apply.
    """
    where = f"quality-thresholds.yaml: sdk_policy {policy_name}"
    if not isinstance(core_source, str) or (
        hashlib.sha256(core_source.encode("utf-8")).hexdigest() != CORE_SDK_POLICY_SHA256
    ):
        return [f"{where}: vendored Core sdk policy does not match the pinned Core digest"]
    core_modes = _policy_modes(json.loads(core_source))
    try:
        local_modes = _policy_modes(json.loads(local_text))
    except json.JSONDecodeError as error:
        return [f"{where}: not a JSON document: {error}"]
    if core_modes is None or local_modes is None:
        return [f"{where}: not an l9.finding-policy/v1 document with defaults and rules"]
    core_default, core_rules = core_modes
    local_default, local_rules = local_modes
    errors: list[str] = []

    def compare(label: str, core_mode: Any, local_mode: Any) -> None:
        core_rank, local_rank = _rank(core_mode, strict), _rank(local_mode, strict)
        if core_rank is None or local_rank is None:
            errors.append(
                f"{where}: {label} has an unknown mode ({local_mode!r} vs Core {core_mode!r})"
            )
        elif local_rank < core_rank:
            errors.append(
                f"{where}: {label} mode {local_mode!r} is weaker than Core's {core_mode!r}"
            )

    compare("default", core_default, local_default)
    for rule_id, core_mode in sorted(core_rules.items()):
        compare(f"rule {rule_id}", core_mode, local_rules.get(rule_id, local_default))
    for rule_id, local_mode in sorted(local_rules.items()):
        if rule_id not in core_rules:
            compare(f"rule {rule_id}", core_default, local_mode)
    return errors


def _sdk_policy_errors(receipt: dict) -> list[str]:
    """Check every overlay ``sdk_policy`` against Core's vendored policy."""
    try:
        thresholds = json.loads(
            (GOVERNANCE / "quality-thresholds.yaml").read_text(encoding="utf-8")
        )
        profiles = json.loads((GOVERNANCE / "execution-profiles.yaml").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return [f"quality-thresholds.yaml: cannot read profiles to check sdk_policy: {error}"]
    source = receipt.get("sdk_policy_source")
    source = source if isinstance(source, dict) else {}
    core_value = None
    files = receipt.get("files") if isinstance(receipt.get("files"), dict) else {}
    core_entry = files.get("quality-thresholds.yaml")
    if isinstance(core_entry, dict) and isinstance(core_entry.get("core_source"), str):
        core_value = json.loads(core_entry["core_source"])
    errors: list[str] = []
    local_profiles = thresholds.get("profiles") if isinstance(thresholds, dict) else None
    strict_profiles = profiles.get("profiles") if isinstance(profiles, dict) else None
    if not isinstance(local_profiles, dict):
        return errors
    for profile, local_profile in sorted(local_profiles.items()):
        if not isinstance(local_profile, dict):
            continue
        name = local_profile.get("sdk_policy")
        core_profile = (core_value or {}).get("profiles", {}).get(profile, {})
        if not isinstance(name, str) or name == core_profile.get("sdk_policy"):
            continue
        if source.get("path") != CORE_SDK_POLICY_PATH:
            errors.append(
                f"quality-thresholds.yaml: sdk_policy {name} for {profile}: PROJECTION.json "
                "carries no vendored Core sdk policy to prove it is no weaker"
            )
            continue
        policy_path = GOVERNANCE / name
        if Path(name).name != name or not policy_path.is_file():
            errors.append(
                f"quality-thresholds.yaml: sdk_policy {name} for {profile} "
                "is not a file in .github/governance"
            )
            continue
        strict = (
            isinstance(strict_profiles, dict)
            and isinstance(strict_profiles.get(profile), dict)
            and strict_profiles[profile].get("strict") is True
        )
        for error in check_sdk_policy(
            name,
            source.get("core_source"),
            policy_path.read_text(encoding="utf-8"),
            strict=strict,
        ):
            errors.append(f"{error} (profile {profile})")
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
    errors.extend(_sdk_policy_errors(receipt))
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("CI governance projections match the pinned Core defaults.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
