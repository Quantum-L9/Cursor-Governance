"""E3 audit round 2 (#1324 @ 791863e2): extension-less code files and a decorated heading.

Auditor-authored red tests (decisions TEST-FIRST / ONE-PR). Builders must not edit this file.

The fix reads every token on every ``## WRITE PATHS`` line but counts a bare token as a path only
when it has a ``/`` or a file extension, so an extension-less code file at the root (``Makefile``,
``Dockerfile``) is not seen and the docs exemption is granted. A ``## WRITE PATHS:`` heading (with
a colon) is not recognised as the section, so its code path is ignored when a second, clean
``## WRITE PATHS`` follows. Contract (``cto_mode.py`` docstring): the exemption holds only while
every write path named in the section is documentation, fail closed.
Harness: ``test_cto_mode_launch_spec_acceptance.py``, loaded by path.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_HARNESS = Path(__file__).with_name("test_cto_mode_launch_spec_acceptance.py")
_spec = importlib.util.spec_from_file_location("_e3_launch_harness2", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)


@pytest.mark.parametrize(
    "body",
    [
        "## WRITE PATHS\n- docs/campaigns/x/SPEC.md\n- Makefile\n",
        "## WRITE PATHS\n- docs/campaigns/x/SPEC.md\n- Dockerfile\n",
        "## WRITE PATHS:\n- ops/autonomy/cto_mode.py\n\n"
        "## WRITE PATHS\n- docs/campaigns/x/SPEC.md\n",
    ],
    ids=["bare-makefile", "bare-dockerfile", "colon-heading"],
)
def test_docs_brief_naming_code_is_refused(tmp_path: Path, body: str) -> None:
    text = "# Docs lane\nBrief-Kind: docs\n\n" + body
    result = _harness._launch(tmp_path, brief=_harness._brief(tmp_path, text))
    _harness._refused(result, "BRIEF_DOCS_KIND_WRITES_CODE")


def test_a_code_span_extensionless_file_is_already_refused(tmp_path: Path) -> None:  # control
    text = "# Docs lane\nBrief-Kind: docs\n\n## WRITE PATHS\n- docs/x/SPEC.md\n- `Dockerfile`\n"
    result = _harness._launch(tmp_path, brief=_harness._brief(tmp_path, text))
    _harness._refused(result, "BRIEF_DOCS_KIND_WRITES_CODE")
