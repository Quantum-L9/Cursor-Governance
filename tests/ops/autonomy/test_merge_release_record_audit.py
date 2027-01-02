"""AUTH-RELEASE, auditor's cases: which texts are the approval of one release.

CANONICAL_LAW 6.2.25 item 2 puts the operator's words, the date and the session in the
version's pull request; item 4 limits an instruction to the product it names. Every
repository, version and record here is made up, and no release, deploy or merge is started.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "ops" / "autonomy"))
sys.path.insert(0, str(HERE))

from test_merge_release_approval import (  # noqa: E402
    APPROVAL,
    COMMENT,
    DECLARATION,
    FILES,
    FORBIDDEN,
    NOT_FOUND,
    PR,
    RECORD,
    SLUG,
    VERSION,
    World,
    _file,
    g34,
)

SESSION = "https://example.invalid/session_0000MadeUpForThisTest0"
MERGE = f"merge {SLUG}#{PR}"


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> World:
    return World(tmp_path, monkeypatch, capsys)


@pytest.mark.parametrize(
    "text",
    [
        COMMENT.replace('"yes, release it"', "yes"),
        COMMENT.replace("2026-12-30", "yesterday"),
        f"Version {VERSION}. The approval of CANONICAL_LAW 6.2.25 is still to come.\n\n{SESSION}",
    ],
    ids=["no-words", "no-date", "still-to-come"],
)
def test_the_pull_request_record_holds_the_words_and_the_date(world: World, text: str) -> None:
    world.private(text)
    world.refuses("none there")


def test_a_private_record_that_is_held_is_not_an_approval(world: World) -> None:
    world.routes[RECORD] = _file(APPROVAL + "\nHELD until the operator answers.\n")
    world.refuses(VERSION)


@pytest.mark.parametrize(
    "order",
    [
        "and release Quantum-L9/Other",
        "and then deploy Other-Product 2.0.0 to C2",
        "and publish the report",
        "and release the lane claim",
        "and release after I confirm",
    ],
)
def test_an_order_for_something_else_is_not_an_order_for_this_release(world, order: str) -> None:
    world.says(f"{MERGE} {order}")
    world.refuses(SLUG, VERSION)


def test_a_repository_without_a_declaration_does_not_depend_on_the_file_list(world) -> None:
    """Neither the base nor the head declares a release, so this merge can start none."""
    world.routes[DECLARATION] = NOT_FOUND
    world.routes[FILES] = FORBIDDEN
    world.plans[g34.MERGE_COMMIT] = (0, {"configured": "false"}, "")
    world.merges()
    assert world.dispatched == []
