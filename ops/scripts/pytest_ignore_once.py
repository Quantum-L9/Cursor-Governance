"""pytest plugin: resolve the exact ``--ignore`` paths once, not once per visited path.

``make test-fast`` loads it by name (``-p ops.scripts.pytest_ignore_once``, Repo.mk).
pytest's own ``pytest_ignore_collect`` turns every ``--ignore`` into an absolute path
again for every path it visits, in every xdist worker. On a pull request Core's scope
passes one for each unselected test file beside a selected one: 613 on
Cursor-Governance#2471, where collecting the 27 selected files took each worker about
14 s and the phase stopped at Core's 120 s ceiling (job 163491945681).

This changes the cost and nothing else. It answers "ignored" for the paths pytest would,
by the comparison pytest makes, and leaves every other rule (``collect_ignore``,
``--ignore-glob``, ``norecursedirs``) to pytest's own hook. It lives here and not in the
root ``conftest.py``: the nightly loads that, and a conftest that defines this hook
cannot be read statically (``fast_selection_nightly_coverage.conftest_collect_ignore``).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

_IGNORED = pytest.StashKey[frozenset[str]]()


@pytest.hookimpl(tryfirst=True)
def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    ignored = config.stash.get(_IGNORED, None)
    if ignored is None:
        ignored = frozenset(os.path.abspath(path) for path in config.option.ignore or ())
        config.stash[_IGNORED] = ignored
        # pytest's hook runs next for every path not in the set; it has nothing left to
        # resolve. A worker parses its own command line, so this reaches no other process.
        config.option.ignore = []
    return True if str(collection_path) in ignored else None
