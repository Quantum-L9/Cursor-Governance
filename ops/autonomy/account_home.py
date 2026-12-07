"""The one home every merge-authority store lives under (D-02 F15).

The merge grant, the operator-instruction receipts and the unbound-merge ledger were
resolved two ways: ``merge_gate.py``, ``authorize_merge.py`` (the grant writer) and the
host prompt hook's receipt writer used ``$HOME`` (``Path.home()``), while
``stack_safe_merge.py``, ``authorize_merge.py --operator-instruction`` and the receipt
readers used the account's home from the password database. When the two differ, the gate
and the merge tool read different files, so a grant one honours is invisible to the other.

Every one of those sites calls ``autonomy_store()``: the account's home from the password
database, because this process's environment may belong to an agent; ``$HOME`` only when
the account has no password-database entry. The hook-environment test overrides
(``L9_MERGE_AUTHORIZATION_FILE``, ``L9_OPERATOR_INSTRUCTION_FILE``) are unchanged. Tests
isolate the store by patching ``account_home`` (in-process) or the password-database
lookup (subprocess), never by ``HOME`` alone.
"""

from __future__ import annotations

import os
import pwd
from pathlib import Path

AUTONOMY_REL = Path(".l9") / "autonomy"


def account_home() -> Path:
    """The invoking account's home from the password database, else ``$HOME``."""
    try:
        return Path(pwd.getpwuid(os.getuid()).pw_dir)
    except (KeyError, OSError):
        return Path.home()


def autonomy_store(name: str) -> Path:
    """``<account home>/.l9/autonomy/<name>``: where every merge-authority store lives."""
    return account_home() / AUTONOMY_REL / name
