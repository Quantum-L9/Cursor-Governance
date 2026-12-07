"""Isolate a merge-authority subprocess's account home in tests (D-02 F15).

``account_home.account_home()`` reads the password database, not ``$HOME``, so setting
``HOME`` alone no longer isolates the grant and receipt stores of a hook a test runs as a
subprocess. ``isolate_account_home(env)`` returns ``env`` with the test-only
``fixtures/account_home_shim`` first on ``PYTHONPATH``; its ``sitecustomize`` makes the
password-database lookup return that environment's ``HOME``.
"""

from __future__ import annotations

import os
from pathlib import Path

SHIM = Path(__file__).resolve().parent / "fixtures" / "account_home_shim"


def isolate_account_home(env: dict[str, str]) -> dict[str, str]:
    if not env.get("HOME"):
        raise ValueError("isolate_account_home needs the test HOME in env")
    current = env.get("PYTHONPATH", "")
    return {**env, "PYTHONPATH": os.pathsep.join(p for p in (str(SHIM), current) if p)}
