"""#1279: the PR-intent directory exists before `make pr`.

Rule 48 tells the agent to write `.l9/pr/pr-intent.json` before `make pr`, but
only `make pr` (pr_preflight.sh) created `.l9/pr`, so in a fresh clone the
intent could not be written and the PR was published with the composer's
default prose. Every surface runs `l4_local.py begin` / `authorize-release`
before `make pr`; both now create the directory.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

from l4_local import authorize_release, begin, release_allows_remote  # noqa: E402


@pytest.fixture(autouse=True)
def _l4_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("L9_LOCAL_PUSH_AUTHORIZED", raising=False)
    monkeypatch.delenv("L9_AUTONOMY_STATE_DIR", raising=False)
    monkeypatch.setenv("L9_L4_LOCAL_AUTONOMY", "1")


def test_begin_creates_the_pr_intent_directory(stacked_repo: Path) -> None:
    assert not (stacked_repo / ".l9" / "pr").exists()
    begin(stacked_repo, contract_id="c1")
    assert (stacked_repo / ".l9" / "pr").is_dir()


def test_authorize_release_creates_it_when_missing(stacked_repo: Path) -> None:
    begin(stacked_repo, contract_id="c1")
    shutil.rmtree(stacked_repo / ".l9" / "pr")
    authorize_release(stacked_repo)
    assert (stacked_repo / ".l9" / "pr").is_dir()


def test_an_intent_written_after_release_keeps_the_release(stacked_repo: Path) -> None:
    begin(stacked_repo, contract_id="c1")
    authorize_release(stacked_repo)
    (stacked_repo / ".l9" / "pr" / "pr-intent.json").write_text("{}\n", encoding="utf-8")
    allowed, reason = release_allows_remote(stacked_repo)
    assert allowed, reason
