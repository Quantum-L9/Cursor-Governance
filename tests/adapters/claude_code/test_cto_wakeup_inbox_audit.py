"""INBOX-READ audit: a cut inbox section says only what is true.

F2565-1: after a resync State gives no cursor and the command says that the whole inbox is
shown. When the wake-up text leaves messages out, that sentence is no longer true.
F2565-2: an answer without any message, such as a long error, holds no unread message.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "ops" / "autonomy")]

import cto_campaign  # noqa: E402

HOOK = ROOT / "environment/agents/adapters/claude-code/hooks/cto_wakeup_state.py"


@pytest.fixture
def hook(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ModuleType:
    """The hook, started in a folder whose ``cto_campaign.py`` runs ``body.py``."""
    spec = importlib.util.spec_from_file_location("cto_wakeup_state_inbox_audit", HOOK)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    return module


def _inbox_section(hook: ModuleType, root: Path, body: str) -> str:
    script = root / "ops" / "autonomy" / "cto_campaign.py"
    script.parent.mkdir(parents=True)
    script.write_text(body, encoding="utf-8")
    return str(hook._run(["inbox", "read", "--session", "s"], 30.0, root))


def test_a_cut_resync_does_not_say_the_whole_inbox_is_shown(
    hook: ModuleType, tmp_path: Path
) -> None:
    messages = [f"DIRECTIVE M-{n:03} from session_cto campaign=c1 {'x' * 60}" for n in range(200)]
    page = {"session": "s", "messages": messages, "next_cursor": None, "coverage": "resync"}
    printed = "\n".join([*messages, *cto_campaign.inbox_notes(page)])
    text = _inbox_section(hook, tmp_path, f"print({printed!r})")
    shown = [line for line in text.splitlines() if line.startswith("DIRECTIVE")]
    assert 0 < len(shown) < 200
    assert str(200 - len(shown)) in text  # the number left out is named
    assert "the whole inbox is shown" not in text


def test_a_long_error_is_not_counted_as_an_unread_message(hook: ModuleType, tmp_path: Path) -> None:
    error = "STATE_REQUIRED: state.events l9.cto.inbox/s: " + "y" * 5000
    text = _inbox_section(hook, tmp_path, f"import sys\nsys.exit({error!r})")
    assert len(text) <= hook.MAX_SECTION_CHARS
    assert "unread" not in text
    assert text.startswith("STATE_REQUIRED: state.events l9.cto.inbox/s: ")


def test_the_backend_describes_how_an_inbox_is_read_now() -> None:
    """F2565-3: one page costs at most three calls, so no event has a read of its own."""
    import cto_state_backend  # noqa: PLC0415

    text = " ".join((cto_state_backend.__doc__ or "").split())
    assert "each event is followed by ``state.get``" not in text
