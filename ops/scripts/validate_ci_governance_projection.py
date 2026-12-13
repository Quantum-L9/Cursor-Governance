#!/usr/bin/env python3
"""Refuse local edits of the six Core CI governance projections."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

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


def main() -> int:
    if not RECEIPT.is_file():
        print("PROJECTION_RECEIPT_MISSING", file=sys.stderr)
        return 1
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    errors: list[str] = []
    if receipt.get("core_revision") != CORE_REVISION:
        errors.append("projection receipt core_revision does not match the pinned Core revision")
    recorded = receipt.get("files") if isinstance(receipt.get("files"), dict) else {}
    for name, source_sha in PINNED_SOURCE.items():
        path = GOVERNANCE / name
        if not path.is_file():
            errors.append(f"{name}: projection file missing")
            continue
        document = json.loads(path.read_text(encoding="utf-8"))
        if document.get("projection") is not True:
            errors.append(f"{name}: local file is not a generated projection")
        if document.get("core_revision") != CORE_REVISION:
            errors.append(f"{name}: core_revision does not match the pinned Core revision")
        if document.get("source_sha256") != source_sha:
            errors.append(f"{name}: source_sha256 does not match the pinned Core default")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        expected = recorded.get(name, {}).get("sha256")
        if digest != expected:
            errors.append(f"{name}: local edit refused; digest does not match PROJECTION.json")
        overlay = document.get("overlay")
        if isinstance(overlay, dict) and overlay.get("cannot_weaken") is not True:
            errors.append(f"{name}: overlay must declare cannot_weaken")
        if name == "execution-profiles.yaml":
            profiles = document.get("profiles") or {}
            upstream_strict = (overlay or {}).get("upstream_strict") or {}
            for profile_name, profile in profiles.items():
                if not isinstance(profile, dict):
                    continue
                if upstream_strict.get(profile_name) is True and profile.get("strict") is not True:
                    errors.append(f"{name}: overlay weakens strict for {profile_name}")
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("CI governance projections match the pinned Core defaults.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
