"""catch_up.py: behind PRs are caught up to their base, parent before child, REST only.

The gh transport is faked: a small in-memory GitHub serving pulls, compare, branch
rules, commits and update-branch. No network, no git.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "skills" / "l9-pr-remediation" / "scripts"))

import catch_up  # noqa: E402

SLUG = "o/r"


def _sha(n: int, gen: int = 0) -> str:
    return f"{n:02x}{gen:02x}" * 10


class FakeGitHub:
    def __init__(self) -> None:
        self.prs: dict[int, dict[str, Any]] = {}
        self.behind: dict[int, int] = {}
        self.queue_bases: set[str] = set()
        #: Bases whose rules require an up-to-date head; None is every base.
        self.strict_bases: set[str] | None = None
        self.conflict: set[int] = set()
        self.commits: dict[str, list[str]] = {}
        self.calls: list[list[str]] = []
        self.puts: list[tuple[int, str]] = []

    def add(self, number: int, head: str, base: str, behind: int = 0, **extra: Any) -> None:
        self.prs[number] = {
            "number": number,
            "state": "open",
            "merged": False,
            "merge_commit_sha": None,
            "head": {"ref": head, "sha": _sha(number)},
            "base": {"ref": base},
            "mergeable": True,
            "mergeable_state": "clean",
            **extra,
        }
        self.behind[number] = behind

    def _by_head(self, sha: str) -> int:
        return next(n for n, pr in self.prs.items() if pr["head"]["sha"] == sha)

    def gh(self, argv: list[str]) -> tuple[int, str]:
        self.calls.append(argv)
        method = argv[argv.index("--method") + 1]
        path = next(a for a in argv if a.startswith("repos/"))
        rest = path[len(f"repos/{SLUG}/") :]
        if method == "PUT":
            number = int(rest.split("/")[1])
            expected = argv[-1].split("=", 1)[1]
            pr = self.prs[number]
            if expected != pr["head"]["sha"]:
                return 1, '{"message":"expected_head_sha does not match"}\ngh: (HTTP 422)'
            if number in self.conflict:
                return 1, '{"message":"merge conflict between base and head"}\ngh: (HTTP 422)'
            self.puts.append((number, expected))
            gen = int(pr["head"]["sha"][2:4], 16) + 1
            pr["head"]["sha"] = _sha(number, gen)
            self.behind[number] = 0
            # The base moved for every child of this branch.
            for child in self.prs.values():
                if child["base"]["ref"] == pr["head"]["ref"]:
                    self.behind[child["number"]] += 1
            return 0, '{"message":"Updating pull request branch."}'
        if rest.startswith("pulls/"):
            return 0, json.dumps(self.prs[int(rest.split("/")[1])])
        if rest.startswith("compare/"):
            head = rest.split("...", 1)[1]
            return 0, json.dumps({"behind_by": self.behind[self._by_head(head)]})
        if rest.startswith("rules/branches/"):
            base = rest[len("rules/branches/") :]
            strict = self.strict_bases is None or base in self.strict_bases
            rules: list[dict[str, Any]] = [
                {
                    "type": "required_status_checks",
                    "parameters": {
                        "strict_required_status_checks_policy": True,
                        # A strict ruleset that names no check is one GitHub does not enforce.
                        "required_status_checks": [{"context": "ci"}] if strict else [],
                    },
                }
            ]
            if base in self.queue_bases:
                rules.append({"type": "merge_queue"})
            return 0, json.dumps(rules)
        if rest.startswith("commits/"):
            sha = rest.split("/", 1)[1]
            return 0, json.dumps({"sha": sha, "parents": [{"sha": p} for p in self.commits[sha]]})
        raise AssertionError(f"unexpected gh call {argv}")


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    fake = FakeGitHub()
    monkeypatch.setattr(catch_up, "_run_gh", fake.gh)
    monkeypatch.setattr(catch_up, "POLL_S", 0.0)
    return fake


def _fleet(github: FakeGitHub, edges: list[dict[str, int]] | None = None) -> dict[str, Any]:
    prs = [
        {"number": n, "createdAt": f"2026-12-{n:02d}T00:00:00Z", "contains": []}
        for n in sorted(github.prs)
    ]
    return {"repo": SLUG, "prs": prs, "stack_edges": edges or []}


def test_parent_is_updated_before_its_child_and_the_child_waits_for_the_move(
    github: FakeGitHub,
) -> None:
    # Census order puts the child first; the stack must still win.
    github.add(1, "feat/child", "feat/parent", behind=1)
    github.add(2, "feat/parent", "main", behind=3)
    github.prs[1]["number"] = 1
    fleet = {
        "repo": SLUG,
        "prs": [
            {"number": 1, "createdAt": "2026-12-01T00:00:00Z"},
            {"number": 2, "createdAt": "2026-12-02T00:00:00Z"},
        ],
    }
    receipt = catch_up.run(SLUG, fleet, parent_wait=1.0)
    assert receipt["order"] == [2, 1]
    assert [n for n, _ in github.puts] == [2, 1]
    # The child's PUT came after the parent's head moved.
    assert receipt["new_heads"]["2"] == _sha(2, 1)
    assert [item["pr"] for item in receipt["updated"]] == [2, 1]


def test_the_pinned_live_head_is_sent(github: FakeGitHub) -> None:
    github.add(5, "feat/a", "main", behind=2)
    catch_up.run(SLUG, _fleet(github), parent_wait=1.0)
    put = next(argv for argv in github.calls if "PUT" in argv)
    assert put[-2:] == ["-f", f"expected_head_sha={_sha(5)}"]
    assert put[put.index("--method") + 2] == f"repos/{SLUG}/pulls/5/update-branch"


def test_a_422_conflict_is_recorded_and_its_children_wait(github: FakeGitHub) -> None:
    github.add(1, "feat/parent", "main", behind=1)
    github.add(2, "feat/child", "feat/parent", behind=1)
    github.conflict.add(1)
    receipt = catch_up.run(SLUG, _fleet(github), parent_wait=1.0)
    assert [item["pr"] for item in receipt["conflicted"]] == [1]
    assert "conflict" in receipt["conflicted"][0]["reason"]
    assert {"pr": 2, "reason": "parent #1 catch-up conflicted; its lane resolves it first"} in (
        receipt["skipped"]
    )
    assert github.puts == []


def test_a_moved_head_is_skipped_not_conflicted(github: FakeGitHub, monkeypatch) -> None:
    github.add(1, "feat/a", "main", behind=1)
    real = catch_up.update_branch
    monkeypatch.setattr(catch_up, "update_branch", lambda repo, n, head: real(repo, n, "f" * 40))
    receipt = catch_up.run(SLUG, _fleet(github), parent_wait=1.0)
    assert receipt["conflicted"] == []
    assert "head moved" in receipt["skipped"][0]["reason"]


def test_a_merge_queue_base_is_skipped(github: FakeGitHub) -> None:
    github.add(1, "feat/a", "main", behind=4)
    github.queue_bases.add("main")
    receipt = catch_up.run(SLUG, _fleet(github), parent_wait=1.0)
    assert github.puts == []
    assert "merge queue" in receipt["skipped"][0]["reason"]


def test_a_child_of_a_squash_merged_parent_is_skipped(github: FakeGitHub) -> None:
    github.add(1, "feat/parent", "main")
    github.prs[1].update(state="closed", merged=True, merge_commit_sha="c" * 40)
    github.commits["c" * 40] = ["d" * 40]  # one parent: squash
    github.add(2, "feat/child", "main", behind=5)  # GitHub retargeted it to main
    receipt = catch_up.run(SLUG, _fleet(github, [{"child": 2, "parent": 1}]), parent_wait=1.0)
    assert github.puts == []
    reasons = {item["pr"]: item["reason"] for item in receipt["skipped"]}
    assert "squash-merged" in reasons[2] and "rebase --onto" in reasons[2]
    assert reasons[1].startswith("not open")


def test_a_child_of_a_merge_committed_parent_is_caught_up(github: FakeGitHub) -> None:
    github.add(1, "feat/parent", "main")
    github.prs[1].update(state="closed", merged=True, merge_commit_sha="c" * 40)
    github.commits["c" * 40] = ["d" * 40, "e" * 40]  # a true merge commit
    github.add(2, "feat/child", "main", behind=5)
    catch_up.run(SLUG, _fleet(github, [{"child": 2, "parent": 1}]), parent_wait=1.0)
    assert [n for n, _ in github.puts] == [2]


def test_not_behind_is_skipped(github: FakeGitHub) -> None:
    github.add(1, "feat/a", "main", behind=0)
    receipt = catch_up.run(SLUG, _fleet(github), parent_wait=1.0)
    assert github.puts == []
    assert receipt["skipped"] == [{"pr": 1, "reason": "not behind its base"}]


def test_behind_a_base_that_does_not_mind_starts_no_ci_run(github: FakeGitHub) -> None:
    """Every update-branch is a new head and so a new CI run."""
    github.strict_bases = set()
    github.add(1, "feat/a", "main", behind=38)
    receipt = catch_up.run(SLUG, _fleet(github), parent_wait=1.0)
    assert github.puts == [] and receipt["updated"] == []
    assert "its CI result stands" in receipt["skipped"][0]["reason"]


def test_a_conflict_goes_to_its_lane_without_a_call(github: FakeGitHub) -> None:
    github.strict_bases = set()
    github.add(1, "feat/a", "main", behind=2, mergeable=False, mergeable_state="dirty")
    receipt = catch_up.run(SLUG, _fleet(github), parent_wait=1.0)
    assert github.puts == []
    assert [item["pr"] for item in receipt["conflicted"]] == [1]


def test_github_reporting_behind_is_enough(github: FakeGitHub) -> None:
    """Classic protection requires it too, and no ruleset says so."""
    github.strict_bases = set()
    github.add(1, "feat/a", "main", behind=2, mergeable_state="behind")
    catch_up.run(SLUG, _fleet(github), parent_wait=1.0)
    assert [n for n, _ in github.puts] == [1]


def test_unknown_mergeability_is_reported_never_assumed_clean(
    github: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(catch_up, "MERGEABLE_WAIT_S", 0.0)
    github.strict_bases = set()
    github.add(1, "feat/a", "main", behind=2, mergeable=None, mergeable_state="unknown")
    receipt = catch_up.run(SLUG, _fleet(github), parent_wait=1.0)
    assert github.puts == [] and receipt["conflicted"] == []
    assert "has not said" in receipt["skipped"][0]["reason"]


def test_pr_limits_the_run_to_the_named_pull_requests(github: FakeGitHub) -> None:
    github.add(1, "feat/a", "main", behind=1)
    github.add(2, "feat/b", "main", behind=1)
    receipt = catch_up.run(SLUG, _fleet(github), parent_wait=1.0, only=frozenset({2}))
    assert [n for n, _ in github.puts] == [2]
    assert {"pr": 1, "reason": "not named by --pr"} in receipt["skipped"]


def test_dry_run_sends_no_put(github: FakeGitHub) -> None:
    github.add(1, "feat/a", "main", behind=2)
    receipt = catch_up.run(SLUG, _fleet(github), dry_run=True)
    assert github.puts == []
    assert not any("PUT" in argv for argv in github.calls)
    assert receipt["dry_run"] is True and receipt["updated"][0]["pr"] == 1


def test_receipt_shape(github: FakeGitHub, tmp_path: Path) -> None:
    github.add(1, "feat/a", "main", behind=1)
    github.add(2, "feat/b", "main", behind=0)
    fleet_path = tmp_path / ".l9" / "pr" / "fleet.json"
    fleet_path.parent.mkdir(parents=True)
    fleet_path.write_text(json.dumps(_fleet(github)), encoding="utf-8")
    assert catch_up.main(["--repo", SLUG, "--workspace", str(tmp_path), "--dry-run"]) == 0
    doc = json.loads((tmp_path / ".l9" / "pr" / "catch-up.json").read_text(encoding="utf-8"))
    assert doc["schema"] == "l9.pr-remediation.catch-up.v1"
    assert set(doc) >= {"repo", "order", "updated", "conflicted", "skipped", "new_heads"}
    assert all("reason" in item for item in doc["skipped"])


def test_a_fleet_for_another_repository_is_refused(github: FakeGitHub, tmp_path: Path) -> None:
    fleet_path = tmp_path / "fleet.json"
    fleet_path.write_text(json.dumps({"repo": "x/y", "prs": []}), encoding="utf-8")
    assert catch_up.main(["--repo", SLUG, "--fleet", str(fleet_path), "--dry-run"]) == 2


def test_no_merge_transport_and_no_git(github: FakeGitHub) -> None:
    """Base into head only: update-branch is the one write, and no merge endpoint is hit."""
    github.add(1, "feat/a", "main", behind=1)
    catch_up.run(SLUG, _fleet(github), parent_wait=1.0)
    for argv in github.calls:
        joined = " ".join(argv)
        assert argv[0] == "gh"
        assert "/merge" not in joined and "auto_merge" not in joined
    source = (REPO / "skills/l9-pr-remediation/scripts/catch_up.py").read_text(encoding="utf-8")
    assert '"git"' not in source and "force" not in source.split('"""', 2)[2]
