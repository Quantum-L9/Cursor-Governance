#!/usr/bin/env python3
"""Fail if surface_profile.yaml again claims organization SSOT status."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "ops" / "autonomy" / "surface_profile.yaml"
FORBIDDEN = (
    "SSOT for adapter",
    "is the organization SSOT",
    "Profile SSOT:",
)


def main(profile: Path | None = None) -> int:
    target = PROFILE if profile is None else profile
    text = target.read_text(encoding="utf-8") if target.is_file() else ""
    header = "\n".join(text.splitlines()[:6])
    errors = [f"forbidden SSOT claim {token!r}" for token in FORBIDDEN if token in text]
    if "local operating binding" not in header:
        errors.append("header must name the local operating binding")
    if "Quantum-L9/.github" not in header:
        errors.append("header must cite Quantum-L9/.github organization policy")
    if errors:
        for error in errors:
            print(f"surface_profile authority check failed: {error}", file=sys.stderr)
        return 1
    print("surface_profile.yaml is a local operating binding.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
