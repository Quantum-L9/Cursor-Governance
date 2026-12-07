"""#1077: whitespace fixers must not rewrite stored unified diffs.

A `.patch` / `.diff` file is byte-exact: a hunk that ends on a blank context
line is a line holding one space. trailing-whitespace emptied it and
end-of-file-fixer then dropped it, so `git apply` reported "corrupt patch".
Both hooks exclude identify type `diff` (`.patch`, `.diff`) and keep their
earlier exclusions. `exclude_types` is purely additive: the config is an
additive-only root file.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml
from identify import identify

REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = REPO_ROOT / ".pre-commit-config.yaml"
FIXERS = ("end-of-file-fixer", "trailing-whitespace")


def _hook(hook_id: str) -> dict:
    doc = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    for repo in doc["repos"]:
        for hook in repo.get("hooks", []):
            if hook["id"] == hook_id:
                return hook
    raise AssertionError(f"{hook_id} not in {CONFIG}")


def _excluded(hook_id: str, path: str) -> bool:
    """Mirror pre-commit's filter: the `exclude` regex or any `exclude_types` tag."""
    hook = _hook(hook_id)
    pattern = hook.get("exclude")
    if pattern and re.search(pattern, path) is not None:
        return True
    return bool(set(hook.get("exclude_types") or ()) & identify.tags_from_filename(path))


@pytest.mark.parametrize("hook_id", FIXERS)
@pytest.mark.parametrize(
    "path",
    [
        "docs/campaigns/11-20-26/x/candidates/sdk-adr-index.patch",
        "fixtures/change.diff",
        "top.patch",
    ],
)
def test_stored_diffs_are_excluded(hook_id: str, path: str) -> None:
    assert _excluded(hook_id, path), f"{hook_id} would rewrite {path}"


@pytest.mark.parametrize("hook_id", FIXERS)
@pytest.mark.parametrize("path", ["dist/index.js", "docs/plans/claude-code/pack/MANIFEST.yaml"])
def test_earlier_exclusions_are_kept(hook_id: str, path: str) -> None:
    assert _excluded(hook_id, path)


@pytest.mark.parametrize("hook_id", FIXERS)
@pytest.mark.parametrize(
    "path",
    ["ops/scripts/foo.py", "docs/notes.md", "docs/plans/claude-code/x.plan.md", "a.patch.md"],
)
def test_ordinary_files_are_still_fixed(hook_id: str, path: str) -> None:
    assert not _excluded(hook_id, path)
