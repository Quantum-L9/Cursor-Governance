"""Lane PR-G (B8, G-OVL): the overlap gate excludes PRs stacked on this branch.

Witness: master CTO session_01FYrDGZqNxLcMEnYvoD6VhW, ``master-overlap-gate-descendants``
(docs/roadmap/end-session-briefs/session_01FYrDGZqNxLcMEnYvoD6VhW/
02-governance-friction-handoff.md on #1518). ``pr_overlap_check.py`` blocked a parent PR
against PRs stacked on its own branch over shared generated manifests, which stalled #1502
and #1503. The fix is to exclude descendants and fail closed on a chain the gate cannot
place, rather than waive it.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[3] / "ops" / "scripts"
sys.path.insert(0, str(SCRIPTS / "tests"))
sys.path.insert(0, str(SCRIPTS))

import pr_overlap_check  # noqa: E402
from test_pr_overlap_check import (  # noqa: E402
    SHARED_BASE,
    FakeGh,
    _commit,
    _gate,
    _init_world,
    _run,
)


def _rows(*rows: tuple[int, str, str]) -> list[dict]:
    return [{"number": n, "head": h, "base": b} for n, h, b in rows]


class DescendantPrsTests(unittest.TestCase):
    def test_a_pr_based_on_this_branch_is_a_descendant(self) -> None:
        prs = _rows((2, "feat-child", "feat-ours"), (3, "feat-other", "main"))
        self.assertEqual(pr_overlap_check.descendant_prs(prs, "feat-ours"), {2})

    def test_descendants_are_followed_through_the_chain(self) -> None:
        prs = _rows(
            (2, "feat-child", "feat-ours"),
            (3, "feat-grandchild", "feat-child"),
            (4, "feat-sibling", "main"),
        )
        self.assertEqual(pr_overlap_check.descendant_prs(prs, "feat-ours"), {2, 3})

    def test_a_head_two_open_prs_share_is_never_excluded(self) -> None:
        prs = _rows(
            (2, "feat-child", "feat-ours"),
            (5, "feat-child", "main"),
            (3, "feat-grandchild", "feat-child"),
        )
        # feat-child cannot be placed (two open PRs), so neither it nor what sits on it
        # through it is excluded.
        self.assertEqual(pr_overlap_check.descendant_prs(prs, "feat-ours"), set())

    def test_a_parent_or_sibling_is_not_a_descendant(self) -> None:
        prs = _rows((1, "feat-parent", "main"), (2, "feat-ours", "feat-parent"))
        self.assertEqual(pr_overlap_check.descendant_prs(prs, "feat-ours"), set())

    def test_a_cycle_terminates(self) -> None:
        prs = _rows((2, "a", "feat-ours"), (3, "b", "a"), (4, "a2", "b"))
        self.assertEqual(pr_overlap_check.descendant_prs(prs, "feat-ours"), {2, 3, 4})


def _line(text: str, old: str, new: str) -> str:
    return text.replace(old, new)


class OverlapGateDescendantTests(unittest.TestCase):
    def _stacked_world(self) -> tuple[Path, dict[str, str], str]:
        """feat-ours, a child PR stacked on it, then feat-ours moves the same line again."""
        bare, work, env = _init_world()
        _run(["git", "checkout", "-q", "-b", "feat-ours"], work, env)
        (work / "shared.txt").write_text(
            _line(SHARED_BASE, "line2", "line2-ours-v1"), encoding="utf-8"
        )
        _commit(work, env, "ours v1")
        _run(["git", "push", "-q", "-u", "origin", "feat-ours"], work, env)
        _run(["git", "checkout", "-q", "-b", "feat-child"], work, env)
        (work / "shared.txt").write_text(
            _line(SHARED_BASE, "line2", "line2-child"), encoding="utf-8"
        )
        _commit(work, env, "child")
        _run(["git", "push", "-q", "-u", "origin", "feat-child"], work, env)
        child_sha = subprocess.run(
            ["git", "rev-parse", "feat-child"],
            cwd=work,
            capture_output=True,
            text=True,
            env=env,
            check=True,
        ).stdout.strip()
        subprocess.run(
            ["git", "update-ref", "refs/pull/2/head", child_sha], cwd=bare, env=env, check=True
        )
        _run(["git", "checkout", "-q", "feat-ours"], work, env)
        (work / "shared.txt").write_text(
            _line(SHARED_BASE, "line2", "line2-ours-v2"), encoding="utf-8"
        )
        _commit(work, env, "ours v2")
        return work, env, child_sha

    def test_a_stacked_child_does_not_block_its_parent(self) -> None:
        work, env, _sha = self._stacked_world()
        fake = FakeGh(
            Path(tempfile.mkdtemp(prefix="l9-gh-")),
            pulls="2\tfeat-child\tfeat-ours\n",
            files={"2": "shared.txt\n"},
        )
        result = _gate(work, fake.env(env))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PR #2 is stacked on feat-ours", result.stdout)

    def test_the_same_pr_based_elsewhere_still_blocks(self) -> None:
        # The identical conflicting branch, opened against main instead: a real collision.
        work, env, _sha = self._stacked_world()
        fake = FakeGh(
            Path(tempfile.mkdtemp(prefix="l9-gh-")),
            pulls="2\tfeat-child\tmain\n",
            files={"2": "shared.txt\n"},
        )
        result = _gate(work, fake.env(env))
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("PR #2", result.stdout)

    def test_an_ambiguous_chain_still_blocks(self) -> None:
        work, env, _sha = self._stacked_world()
        fake = FakeGh(
            Path(tempfile.mkdtemp(prefix="l9-gh-")),
            pulls="2\tfeat-child\tfeat-ours\n7\tfeat-child\tmain\n",
            files={"2": "shared.txt\n", "7": "shared.txt\n"},
        )
        result = _gate(work, fake.env(env))
        self.assertEqual(result.returncode, 1, result.stdout)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
