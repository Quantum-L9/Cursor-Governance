"""E3 audit (#1324 @ da0b4479): a docs brief is exempt only when every write path is documentation.

Auditor-authored red tests (decisions TEST-FIRST / ONE-PR). Builders must not edit this file.

The contract (``cto_mode.py`` docstring, lane E3): ``Brief-Kind: docs`` is exempt from the auditor
acceptance list "while every ``## WRITE PATHS`` item is documentation". ``judge_brief`` reads only
``- `` bullets directly under the heading and judges each bullet as one path, so a code path
listed in that section escapes the check when it is

- written on the same bullet as a documentation path,
- a ``*`` or numbered Markdown list item, or
- under a ``###`` sub-heading of ``## WRITE PATHS``.

Each brief below lists ``ops/autonomy/cto_mode.py`` as a write path; the launch must be refused
``BRIEF_DOCS_KIND_WRITES_CODE`` exactly as the existing one-code-path case (``test_a11``) is.
The harness is ``test_cto_mode_launch_spec_acceptance.py``'s, loaded by path and used unchanged.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_HARNESS = Path(__file__).with_name("test_cto_mode_launch_spec_acceptance.py")
_spec = importlib.util.spec_from_file_location("_e3_launch_harness", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)

CODE = "ops/autonomy/cto_mode.py"


@pytest.mark.parametrize(
    "paths",
    [
        f"- `{CODE}` and `docs/campaigns/x/SPEC.md`\n",
        f"- docs/campaigns/x/SPEC.md\n* {CODE}\n",
        f"- docs/campaigns/x/SPEC.md\n1. {CODE}\n",
        f"- docs/campaigns/x/SPEC.md\n\n### also\n- {CODE}\n",
    ],
    ids=["code-and-doc-on-one-bullet", "asterisk-item", "numbered-item", "sub-heading"],
)
def test_docs_brief_listing_a_code_path_is_refused(tmp_path: Path, paths: str) -> None:
    text = "# Docs lane\nBrief-Kind: docs\n\n## WRITE PATHS\n" + paths
    result = _harness._launch(tmp_path, brief=_harness._brief(tmp_path, text))
    _harness._refused(result, "BRIEF_DOCS_KIND_WRITES_CODE")


def test_docs_brief_with_only_documentation_stays_exempt(tmp_path: Path) -> None:  # control
    text = (
        "# Docs lane\nBrief-Kind: docs\n\n## WRITE PATHS\n"
        "- docs/campaigns/x/SPEC.md\n* docs/campaigns/x/NOTES.md\n"
    )
    result = _harness._launch(tmp_path, brief=_harness._brief(tmp_path, text))
    assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
