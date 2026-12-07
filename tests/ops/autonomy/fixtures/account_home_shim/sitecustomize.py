"""Test-only shim: the password-database home of this account reads as ``$HOME``.

D-02 F15 put every merge-authority store under ``account_home.account_home()`` (the
password-database home), so a hook subprocess a test isolates by ``HOME`` alone would write
the real account's store. ``tests/ops/autonomy/account_home_isolation.py`` puts this
directory first on ``PYTHONPATH`` for such subprocesses; production never loads it.
Any other ``sitecustomize`` on the path is still loaded after the patch.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import pwd
import sys
from pathlib import Path

_HERE = str(Path(__file__).resolve().parent)
_real_getpwuid = pwd.getpwuid


def _getpwuid(uid: int) -> pwd.struct_passwd:
    entry = _real_getpwuid(uid)
    home = os.environ.get("HOME", "")
    if not home or uid != os.getuid():
        return entry
    return pwd.struct_passwd(
        (
            entry.pw_name,
            entry.pw_passwd,
            entry.pw_uid,
            entry.pw_gid,
            entry.pw_gecos,
            home,
            entry.pw_shell,
        )
    )


pwd.getpwuid = _getpwuid

_others = [p for p in sys.path if p and str(Path(p).resolve()) != _HERE]
_spec = importlib.machinery.PathFinder.find_spec("sitecustomize", _others)
if _spec is not None and _spec.loader is not None:
    _module = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_module)
