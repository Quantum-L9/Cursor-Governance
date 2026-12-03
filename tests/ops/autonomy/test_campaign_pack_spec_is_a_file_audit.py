"""G27 audit (#1374 @ 4248d7e7): a cited lane spec must be a file, not a directory.

Auditor-authored red tests (decisions AUDIT-FLOW / SPEC-IN-PR). Builders must not edit this file.
l9-auditor-authored

``campaign_pack.check`` (which ``audit_verdict.verify`` uses for a verdict's ``Lane spec:`` line)
accepts any path that GitHub's contents endpoint answers, and that endpoint also answers for a
directory. A read against GitHub at this head gives ``PUBLISHED`` for
``Quantum-L9/Cursor-Governance:docs@<sha>``, for the ``lanes`` directory and for ``.`` (the
repository root). ``parse_ref`` also accepts ``.``. A verdict can therefore cite the repository
root as its "published lane spec" and pass ``verify``. ``resolve`` refuses a directory locally
(``is_file``); ``check`` must agree.

The fake ``gh`` below answers the way ``gh api`` does: the contents endpoint returns a JSON
object with ``"type": "file"`` for a file and a JSON array for a directory, and ``--silent``
prints nothing. The mechanism is the builder's choice.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import campaign_pack  # noqa: E402

REPO = "acme/widgets"
SHA = "d" * 40
FILE = "docs/lanes/L1_SPEC.md"
DIRECTORIES = ("docs", "docs/lanes", ".")


def _fake_gh(args: list[str]) -> tuple[int, str, str]:
    path = next(a for a in args if a.startswith("repos/"))
    if path == f"repos/{REPO}/commits/{SHA}":
        body = json.dumps({"sha": SHA})
    elif path.startswith(f"repos/{REPO}/contents/"):
        rel = path.split("/contents/", 1)[1].split("?", 1)[0]
        if rel == FILE:
            body = json.dumps({"type": "file", "path": FILE, "sha": "e" * 40})
        elif rel in DIRECTORIES or rel in ("", "%2E"):
            body = json.dumps([{"type": "file", "path": FILE}])
        else:
            return 1, "", "gh: Not Found (HTTP 404)"
    else:
        return 1, "", "gh: Not Found (HTTP 404)"
    return 0, ("" if "--silent" in args else body), ""


ORIGIN = campaign_pack.GhRestOrigin(run=_fake_gh)


@pytest.mark.parametrize("directory", DIRECTORIES)
def test_a_directory_is_not_a_published_spec(directory: str) -> None:
    result = campaign_pack.check(REPO, directory, SHA, ORIGIN)
    assert isinstance(result, campaign_pack.Unpublished), result


def test_a_file_is_a_published_spec() -> None:  # control
    result = campaign_pack.check(REPO, FILE, SHA, ORIGIN)
    assert isinstance(result, campaign_pack.PackSpec), result
    assert result.ref == f"{REPO}:{FILE}@{SHA}"


def test_a_missing_path_stays_unpublished() -> None:  # control
    result = campaign_pack.check(REPO, "docs/lanes/NOPE.md", SHA, ORIGIN)
    assert isinstance(result, campaign_pack.Unpublished), result
