"""The deploy routes of l9-release-publication yield to a skill whose own word is in the prompt.

A signal scores 8 and the deploy routes have the lower priority, so a prompt that only
mentions a deploy keeps the skill it is about. That holds as long as no single phrase
matches two signals of one deploy route.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# The package exports a function of the same name, so the module is asked for by its path.
router = importlib.import_module("ops.skill_routing.route_prompt")

SKILL = "l9-release-publication"
REGISTRY = router.load_registry(ROOT)
#: Its deploy routes: everything but the release words, which may add up.
DEPLOY_ROUTES = {
    route["id"]: route["positive_signals"]
    for route in REGISTRY["routing"]["routes"]
    if route["primary"] == SKILL and route["id"] != "release_publication"
}


@pytest.mark.parametrize("name", sorted(DEPLOY_ROUTES))
def test_no_phrase_counts_twice(name):
    signals = DEPLOY_ROUTES[name]
    for signal in signals:
        for host in ("", " to c1", " to c2", " on c1", " on c2", " to production"):
            prompt = router.normalize(signal + host)
            assert [other for other in signals if router.phrase_hit(prompt, other)] == [signal]


@pytest.mark.parametrize(
    "prompt",
    [
        "make a plan to build the image and deploy it to C2",
        "make a plan to build the landing page and deploy it",
        "I will merge this and deploy it tomorrow, what should I do next?",
        "sev1: rollback is not possible, so we fix forward and deploy it to C2",
    ],
)
def test_and_deploy_it_in_passing_keeps_the_other_skill(prompt):
    decision = router.route_prompt(prompt, REGISTRY)
    assert decision is not None and decision["primary"] != SKILL


def test_a_release_with_its_deploy_reaches_the_skill_beside_another_skills_word():
    decision = router.route_prompt(
        "analyze this code, then release Cursor-Governance and deploy it to C2", REGISTRY
    )
    assert decision is not None and decision["primary"] == SKILL
