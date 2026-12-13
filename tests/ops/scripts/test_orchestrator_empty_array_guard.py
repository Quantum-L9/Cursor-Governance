"""ops/hooks/session_start_memory_orchestrator.sh must expand BG_OPEN safely on bash 3.2.

The script runs under ``set -uo pipefail``. On bash 3.2 (the macOS system bash) expanding
an empty array as ``"${BG_OPEN[@]}"`` is an unbound-variable error, so the subshell that
opens the session latch died and its ``|| true`` hid it: SessionStart's open-latch
rotation silently never ran on macOS (#2093). Bash 4.4+ does not reproduce the error, so
the guard is pinned on the source: every expansion of BG_OPEN uses the
``${BG_OPEN[@]+"${BG_OPEN[@]}"}`` form.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "ops" / "hooks" / "session_start_memory_orchestrator.sh"
GUARDED = '${BG_OPEN[@]+"${BG_OPEN[@]}"}'


def test_the_script_runs_under_nounset() -> None:
    assert re.search(r"^set -[a-z]*u", SCRIPT.read_text(encoding="utf-8"), re.M)


def test_every_bg_open_expansion_is_guarded() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    expansions = re.findall(r"\$\{BG_OPEN\[@\]\}", text.replace(GUARDED, ""))
    assert GUARDED in text
    assert not expansions, "an unguarded ${BG_OPEN[@]} breaks on bash 3.2 under set -u"


def test_the_guarded_form_expands_empty_and_nonempty_arrays(tmp_path: Path) -> None:
    probe = tmp_path / "probe.sh"
    probe.write_text(
        "set -u\nBG_OPEN=()\nprintf '[%s]' x " + GUARDED + "\n"
        "BG_OPEN+=(--background)\nprintf '[%s]' x " + GUARDED + "\n",
        encoding="utf-8",
    )
    out = subprocess.run(["bash", str(probe)], capture_output=True, text=True, check=True)
    assert out.stdout == "[x][x][--background]"
