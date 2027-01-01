"""AUTH-RELEASE: ``stack_safe_merge.py --run`` asks before the merge whether it starts a release.

CANONICAL_LAW 6.2.25 item 9: such a merge happens only under the operator's instruction for
that release. The tool looks for the record the law names and asks nobody. An ordinary merge
meets three reads and no engine.

Seam: the fake ``gh`` of test_stack_safe_merge_strict_rules.py, which logs every call, and a
planner that answers by commit. Every repository, version, person and record here is made up.
"""

from __future__ import annotations

import base64
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "ops" / "autonomy"))
sys.path.insert(0, str(HERE))

import merge_release_dispatch as mrd  # noqa: E402
import operator_merge_instruction as omi  # noqa: E402
import stack_safe_merge as ssm  # noqa: E402
import test_stack_safe_merge_strict_rules as g34  # noqa: E402
from test_dotgithub_queue import _record, _store  # noqa: E402

#: The real reads. conftest.py replaces them in every other test of this directory.
PULL_FACTS = getattr(mrd, "_pull_facts", None)
CHANGED_FILES = getattr(mrd, "_changed_files", None)
DECLARED = getattr(mrd, "_declaration", None)

SLUG, PR, SHA, BASE_SHA = g34.SLUG, g34.PR, g34.SHA, g34.BASE_SHA
VERSION = "2.0.0"
TEST_MERGE = "d" * 40
RUN = "https://github.com/o/r/actions/runs/1"
FILES = f"repos/{SLUG}/pulls/{PR}/files"
DECLARATION = f"repos/{SLUG}/contents/.l9/release.json"
RECORD = f"repos/Quantum-L9/l9-state/contents/release-approvals/Fixture-Repo-{VERSION}.md"
COMMENTS = f"repos/{SLUG}/issues/{PR}/comments"

NEW = {"create_tag": "true", "version": VERSION, "exact_tag": f"v{VERSION}"}
OLD = {"create_tag": "false", "version": "1.0.0", "exact_tag": "v1.0.0"}
NOT_FOUND = {"__error__": {"stderr": "gh: Not Found (HTTP 404)", "stdout": "{}"}}
FORBIDDEN = {"__error__": {"stderr": "gh: not enabled for this session (HTTP 403)"}}

APPROVAL = f"""# Release approval: Fixture-Repo {VERSION}

| | |
|---|---|
| Repository, version | {SLUG} {VERSION}, pull request #{PR} |
| Approved | release, and deployment to the declared host |

The operator's words, 2026-12-30, in session `session_0000MadeUpForThisTest0`: "release it".
"""
COMMENT = (
    f"**Release approval (CANONICAL_LAW 6.2.25)** Fixture-Repo {VERSION}, 2026-12-30: "
    '"yes, release it". Session: https://example.invalid/session_0000MadeUpForThisTest0'
)


def _file(text: str) -> dict[str, str]:
    return {"encoding": "base64", "content": base64.b64encode(text.encode()).decode()}


class World:
    """One pull request of a declaring, public repository that brings version 2.0.0."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
        self.tmp_path, self.monkeypatch, self.capsys = tmp_path, monkeypatch, capsys
        self.routes = g34._scenario(rules=g34.NON_STRICT_RULES)
        self.routes[f"repos/{SLUG}"]["visibility"] = "public"
        self.pull["base"]["repo"]["default_branch"] = "main"
        self.change("pyproject.toml", "CHANGELOG.md")
        declaration = {"version_authority": "pyproject.toml", "changelog": "CHANGELOG.md"}
        self.routes[DECLARATION] = _file(json.dumps(declaration))
        self.routes[f"repos/{SLUG}/contents/pyproject.toml"] = _file(
            f'[project]\nversion = "{VERSION}"\n'
        )
        self.routes[COMMENTS] = []
        self.plans: dict[str, Any] = {
            SHA: (0, NEW, ""),
            "main": (0, OLD, ""),
            g34.MERGE_COMMIT: (0, NEW, ""),
            BASE_SHA: (0, OLD, ""),
        }
        self.planned: list[str] = []
        self.dispatched: list[str] = []
        self.store = _store(monkeypatch, tmp_path)
        monkeypatch.setattr(mrd, "_pull_facts", PULL_FACTS, raising=False)
        monkeypatch.setattr(mrd, "_changed_files", CHANGED_FILES, raising=False)
        monkeypatch.setattr(mrd, "_declaration", DECLARED, raising=False)
        monkeypatch.setattr(mrd, "live_plan", self._plan)
        monkeypatch.setattr(mrd.l9_release, "_api", self._api)
        monkeypatch.setattr(mrd.l9_release, "dispatch", self._dispatch)

    @property
    def pull(self) -> dict[str, Any]:
        return self.routes[f"repos/{SLUG}/pulls/{PR}"]

    def change(self, *paths: str) -> None:
        self.routes[FILES] = [{"filename": path} for path in paths]
        self.pull["changed_files"] = len(paths)

    def private(self, *comments: str, body: str = "") -> None:
        self.routes[f"repos/{SLUG}"]["visibility"] = "private"
        self.pull["body"] = body
        self.routes[COMMENTS] = [
            {"id": n, "body": text, "user": {"type": "User"}} for n, text in enumerate(comments)
        ]

    def says(self, prompt: str) -> None:
        assert _record(self.store, self.tmp_path, prompt), prompt

    def _plan(self, repo: str, sha: str, pin: dict[str, str]) -> Any:
        self.planned.append(sha)
        return self.plans[sha]

    def _api(self, path: str) -> dict[str, Any]:
        if path.endswith(f"commits/{g34.MERGE_COMMIT}"):
            return {"parents": [{"sha": BASE_SHA}]}
        return self.pull

    def _dispatch(self, pin: dict[str, str], slug: str) -> dict[str, str]:
        self.dispatched.append(slug)
        return {"html_url": RUN}

    def run(self) -> tuple[int, list[list[str]], str]:
        return g34._run_merge(self.tmp_path, self.monkeypatch, self.routes, self.capsys)

    def merges(self) -> str:
        code, calls, output = self.run()
        assert code == 0, output
        assert len(g34._merges(calls)) == 1
        return output

    def refuses(self, *said: str) -> str:
        code, calls, output = self.run()
        g34._assert_refused(code, calls, output, "RELEASE_NEEDS_RECORDED_APPROVAL", *said)
        writes = [c for c in calls if {"PUT", "PATCH", "POST", "DELETE"} & set(c)]
        assert (writes, self.dispatched) == ([], [])
        return output


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> World:
    return World(tmp_path, monkeypatch, capsys)


def _released_once(world: World, output: str, kind: str) -> None:
    assert world.dispatched == [SLUG]
    assert f'"kind": "{kind}"' in output and f'"covers": "{SLUG} {VERSION}"' in output


# --- a merge that starts a release ---------------------------------------------------------


def test_without_a_record_it_is_refused_before_anything_changes(world: World) -> None:
    output = world.refuses(SLUG, VERSION)
    assert "recorded instruction to release or deploy" in output
    assert f"release-approvals/Fixture-Repo-{VERSION}.md" in output
    assert "6.2.25 item 2" in output


def test_the_private_record_of_a_public_repository_covers_it(world: World) -> None:
    world.routes[RECORD] = _file(APPROVAL)
    _released_once(world, world.merges(), "private_record")


@pytest.mark.parametrize("place", ["comment", "description"])
def test_the_record_in_a_private_repositorys_pull_request_covers_it(world, place: str) -> None:
    if place == "comment":
        world.private("Trial passed.", COMMENT)
    else:
        world.private(body=COMMENT)
    _released_once(world, world.merges(), "pull_request_record")


def test_the_operators_recorded_order_covers_it(world: World) -> None:
    world.says(f"merge {SLUG}#{PR} and release it")
    _released_once(world, world.merges(), "operator_instruction")


def test_a_general_merge_order_does_not_cover_it(world: World) -> None:
    world.says(f"merge {SLUG}#{PR}")
    world.refuses("orders no release")


@pytest.mark.parametrize(
    ("record", "missing"),
    [
        (APPROVAL.replace(SLUG, "Quantum-L9/Other"), "the repository"),
        (APPROVAL.replace(VERSION, "2.0.1"), "the version"),
        (APPROVAL.replace(VERSION, "2.0.0-rc.1"), "the version"),
        (APPROVAL.replace('"release it"', "yes"), "the operator's words"),
        (APPROVAL.replace('"release it".', "\n\n```text\n```\n"), "the operator's words"),
        (APPROVAL.replace("2026-12-30", "yesterday"), "the date"),
        (APPROVAL.replace("session_0000MadeUpForThisTest0", "ours"), "the session"),
        (APPROVAL + "| Condition | the signature on #9. Not there yet |\n", '"Condition" row'),
        (APPROVAL + "| Condition | must be met by 2027-01-05 |\n", '"Condition" row'),
        (APPROVAL + "| Condition | not met on 2026-12-30 |\n", '"Condition" row'),
    ],
    ids=(
        "repository version pre-release words empty-block date session "
        "open-condition must-be-met not-met"
    ).split(),
)
def test_a_private_record_with_a_gap_names_the_gap(world, record: str, missing: str) -> None:
    world.routes[RECORD] = _file(record)
    world.refuses(json.dumps(missing)[1:-1] if '"' in missing else missing)


@pytest.mark.parametrize(
    "words",
    ["\n\n```text\nrelease it\n```\n", "\n\n> release it\n", "“release it”"],
    ids=["code-block", "block-quote", "curly"],
)
def test_the_words_count_however_the_record_quotes_them(world: World, words: str) -> None:
    world.routes[RECORD] = _file(APPROVAL.replace('"release it".', words))
    world.merges()


@pytest.mark.parametrize("state", ["the signature on #9, met on 2026-12-31", "none"])
def test_a_condition_that_is_met_does_not_refuse(world: World, state: str) -> None:
    world.routes[RECORD] = _file(APPROVAL + f"| Condition | {state} |\n")
    world.merges()


@pytest.mark.parametrize(
    "text",
    [
        COMMENT.replace(VERSION, "1.9.0"),
        COMMENT.replace("6.2.25", "the law"),
        COMMENT.replace("session_0000MadeUpForThisTest0", ""),
        "HELD until the operator answers. " + COMMENT,
    ],
    ids=["other-version", "no-law", "no-session", "held"],
)
def test_a_text_that_is_not_the_record_does_not_cover_it(world: World, text: str) -> None:
    world.private(text, f"{VERSION} is next.", "See CANONICAL_LAW 6.2.25.")
    world.refuses("none there")


def test_a_bots_comment_is_not_the_record(world: World) -> None:
    world.private(COMMENT)
    world.routes[COMMENTS][0]["user"]["type"] = "Bot"
    world.refuses("none there")


@pytest.mark.parametrize("answer", [NOT_FOUND, FORBIDDEN], ids=["absent", "not-attached"])
def test_a_record_that_cannot_be_read_is_a_refusal_with_the_remedy(world, answer) -> None:
    world.routes[RECORD] = answer
    world.refuses("attach the repository that holds the record")


def test_a_repository_of_unknown_visibility_counts_as_public(world: World) -> None:
    world.private(COMMENT)
    del world.routes[f"repos/{SLUG}"]["visibility"]
    world.refuses("the private record")


# --- whether it starts one is unknown --------------------------------------------------------


@pytest.mark.parametrize("unknown", ["engine", "files", "declaration", "behind"])
def test_an_unknown_answer_is_refused_unless_a_record_covers_the_version(world, unknown) -> None:
    if unknown == "engine":
        world.plans[SHA] = (2, None, "transport failure")
    elif unknown == "files":
        world.pull["changed_files"] = 3
    elif unknown == "declaration":
        world.routes[DECLARATION] = FORBIDDEN
    else:
        world.routes[f"repos/{SLUG}/compare"]["behind_by"] = 2
    world.refuses("is unknown")
    world.routes[RECORD] = _file(APPROVAL)
    if unknown == "declaration":
        world.refuses("could not be read")  # the version stands in no file it can name
    else:
        world.merges()


def test_a_head_behind_its_base_is_judged_by_what_the_merge_makes(world: World) -> None:
    """The base has the version, the head brings its changelog section: only both release."""
    world.change("CHANGELOG.md")
    world.routes[f"repos/{SLUG}/compare"]["behind_by"] = 1
    world.pull["merge_commit_sha"] = TEST_MERGE
    world.routes[f"repos/{SLUG}/commits/main"] = {"sha": BASE_SHA}
    world.routes[f"repos/{SLUG}/commits/{TEST_MERGE}"] = {
        "parents": [{"sha": BASE_SHA}, {"sha": SHA}]
    }
    world.plans |= {SHA: (0, OLD, ""), TEST_MERGE: (0, NEW, "")}
    world.refuses(VERSION)
    assert world.planned == [TEST_MERGE, "main"]


# --- every other merge -----------------------------------------------------------------------


def _reads(calls: list[list[str]]) -> list[str]:
    return [" ".join(call) for call in calls]


@pytest.mark.parametrize("declares", [True, False], ids=["declares-a-release", "declares-none"])
def test_an_ordinary_merge_makes_the_calls_it_always_made(world: World, declares: bool) -> None:
    """Three reads are new: the pull request, its files and the declaration. No other call."""
    world.change("ops/tool.py", "docs/notes.md")
    world.plans |= {g34.MERGE_COMMIT: (0, OLD, "")}
    if not declares:
        world.routes[DECLARATION] = NOT_FOUND
        world.plans[g34.MERGE_COMMIT] = (0, {"configured": "false"}, "")
    code, calls, output = world.run()
    assert code == 0, output

    world.planned.clear()
    world.monkeypatch.setattr(
        mrd, "_pull_facts", lambda *a: {"base": {"ref": "main"}}, raising=False
    )
    world.monkeypatch.setattr(mrd, "_changed_files", lambda *a: [], raising=False)
    world.monkeypatch.setattr(mrd, "_declaration", lambda *a: None, raising=False)
    code, before, output = world.run()
    assert code == 0, output
    assert not Counter(_reads(before)) - Counter(_reads(calls))
    new = Counter(_reads(calls)) - Counter(_reads(before))
    assert new.total() <= 3
    assert all(f"pulls/{PR}" in read or DECLARATION in read for read in new), new
    assert not [c for c in calls if {"PUT", "PATCH", "POST", "DELETE"} & set(c) and c not in before]
    assert world.planned == [g34.MERGE_COMMIT]  # after_merge's own plan, and no other
    assert world.dispatched == []


def test_a_change_to_the_changelog_alone_asks_the_engine_and_merges(world: World) -> None:
    world.change("CHANGELOG.md")
    world.plans |= {SHA: (0, OLD, ""), g34.MERGE_COMMIT: (0, OLD, "")}
    world.merges()
    assert world.dispatched == []


def test_a_merge_into_another_branch_is_not_asked(world: World) -> None:
    world.pull["base"]["repo"]["default_branch"] = "trunk"
    code, calls, output = world.run()
    assert code == 0, output
    assert not [c for c in _reads(calls) if FILES in c or DECLARATION in c]
    assert world.dispatched == []


def test_a_repository_with_its_own_release_receipt_is_not_asked() -> None:
    answer = mrd.merge_starts_release("Quantum-L9/l9-graphiti-memory", PR, SHA)
    assert not answer.starts and "receipt" in answer.reason


def test_a_base_with_a_merge_queue_keeps_its_way(world: World) -> None:
    world.routes[f"repos/{SLUG}/rules/branches/main"] = [
        *g34.NON_STRICT_RULES,
        {"type": "merge_queue", "parameters": {"merge_method": "MERGE"}},
    ]
    queued: list[Any] = []

    def enqueue(repo: str, items: list[tuple[str, str]], **_: Any) -> list[dict[str, Any]]:
        queued.extend(items)
        return [{"pr": int(PR), "status": "MERGED"}]

    world.monkeypatch.setattr(ssm, "run_queue", enqueue)
    code, calls, output = world.run()
    assert (code, queued) == (0, [(PR, SHA)]), output
    assert world.planned == [] and not [c for c in _reads(calls) if FILES in c]


# --- what an order to release looks like ------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "orders"),
    [
        ("yes, merge 53 and deploy Fixture 2.0.0 to C2", True),
        ("Merge o/r#53. Then release it.", True),
        ("release and deploy o/r, merge #53", True),
        ("merge #53 and release 1.9.0", False),
        ("merge o/r#53", False),
        ("merge the release PR #53", False),
        ("merge #53, it deploys by itself", False),
        ("merge #53 but do not deploy it", False),
        ("merge #53. Should we release it?", False),
        ('merge #53. The report says: "release now"', False),
    ],
)
def test_orders_release(text: str, orders: bool) -> None:
    entry = {"scope": "pr", "source": "prompt", "excerpt": text}
    assert omi.orders_release(entry, VERSION) is orders


@pytest.mark.parametrize("entry", [{"scope": "open_cohort"}, {"source": omi.SOURCE_SKILL}])
def test_an_order_for_many_pull_requests_orders_no_release(entry: dict[str, str]) -> None:
    given = {"scope": "pr", "excerpt": "merge them all and release them", **entry}
    assert omi.orders_release(given, VERSION) is False


def test_a_record_under_a_general_order_covers_the_named_release(world: World) -> None:
    """6.2.28 item 5: the private record, for a private repository as well."""
    world.routes[RECORD] = _file(APPROVAL + "| Assignment | names this release |\n")
    world.merges()
    world.private("Trial passed.")
    world.merges()
