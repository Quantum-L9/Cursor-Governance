"""No autonomy test may read or write the account's operator-instruction store.

``tests/ops/autonomy/conftest.py`` redirects both the recorder's write path
(``default_store_path``) and the readers' path (``account_store_path``) to a temporary
store for every test. On 2026-12-24 a test file called ``capture_*`` without a ``path``
while only the read path was redirected, and left test receipts in the real store. These
tests fail if that isolation is ever removed.
"""

from __future__ import annotations

import os
import pwd
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import operator_merge_instruction as omi  # noqa: E402

SESSION = "11111111-2222-3333-4444-555555555555"
LINE = "admit strategic plan plan:l9 candidate sha256:" + "a" * 64 + " graph sha256:" + "b" * 64


def _real_homes() -> set[Path]:
    """The account's home from the password database and ``$HOME``, as the code resolves them."""
    homes = {Path.home().resolve()}
    try:
        homes.add(Path(pwd.getpwuid(os.getuid()).pw_dir).resolve())
    except (KeyError, OSError):
        pass
    return homes


def _inside_a_real_home(path: Path) -> bool:
    resolved = path.resolve()
    return any(home == resolved or home in resolved.parents for home in _real_homes())


def test_the_recorders_store_paths_never_resolve_inside_the_real_home() -> None:
    for path in (omi.default_store_path(), omi.account_store_path()):
        assert not _inside_a_real_home(path), path
    assert omi.default_store_path() == omi.account_store_path()


def test_a_capture_without_a_path_writes_the_temporary_store(
    _isolated_operator_instruction_store: Path,
) -> None:
    real = [home / ".l9" / "autonomy" / omi.INSTRUCTION_FILE_NAME for home in _real_homes()]
    before = {path: (path.stat().st_mtime_ns if path.exists() else None) for path in real}
    provenance = {
        "hook_event_name": "UserPromptSubmit",
        "session_id": SESSION,
        "transcript_path": "/nonexistent/transcript.jsonl",
        "cwd": "/ws",
    }
    recorded = omi.capture_plan_admissions(
        LINE, host="claude-code", session_id=SESSION, provenance=provenance
    )["recorded"]
    assert len(recorded) == 1
    assert _isolated_operator_instruction_store.is_file()
    stored = omi.load_instructions(_isolated_operator_instruction_store)
    assert [entry["id"] for entry in stored] == [recorded[0]["id"]]
    after = {path: (path.stat().st_mtime_ns if path.exists() else None) for path in real}
    assert after == before, "a test wrote the account's operator-instruction store"
