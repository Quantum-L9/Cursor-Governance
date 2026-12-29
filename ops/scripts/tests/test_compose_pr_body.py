#!/usr/bin/env python3
"""Autonomous PR-body compile fills measured facts; no judgment leftover."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "scripts"))

from compose_pr_body import (  # noqa: E402
    BODY_BUDGET,
    COMPACT_FIX_NOTE,
    COMPACT_INTENT_NOTE,
    COMPACT_INVENTORY_NOTE,
    COMPLETION_DERIVED,
    COMPLETION_NOT_APPLICABLE,
    COMPLETION_UNVERIFIED,
    COMPLETION_VERIFIED,
    COMPOSER_MARKER,
    EDIT_MODE_STALE_PREFIX,
    ERROR_FENCE,
    GATE_UNVERIFIED,
    GITHUB_BODY_LIMIT,
    LEGACY_THIN_PROBLEM_NOTE,
    NO_OWN_COMMIT,
    NO_SUBJECT,
    PROTECTED_REMOTE_NOTICE_PREFIX,
    PROTECTED_REMOTE_UNMEASURED,
    PROTECTED_STAMP,
    REGION_EVIDENCE,
    REGION_FILES,
    REGION_INTENT,
    REGION_PROTECTED_PATHS,
    REVIEWER_MEASURED,
    REVIEWER_PLACEHOLDER,
    REVIEWER_UNRESOLVED,
    SCHEMA,
    SEMANTIC_FIELD_UNRESOLVED,
    SEMANTIC_NA,
    THIN_PROBLEM_NOTE,
    TYPE_INFERRED,
    TYPE_UNRESOLVED,
    UNMEASURED,
    GitRangeError,
    MechanicalFacts,
    TemplateError,
    _issue_numbers,
    check_inventory,
    collect_mechanical,
    compose_pr_body,
    diff_rows,
    measure_additive_only,
    parse_row,
    permissions_enumerated,
    range_title,
    read_derived_stamp,
    refresh_body,
    region_content,
    render_evidence,
    resolve_template,
    semantic_paths,
    validate_template,
    write_handoff,
)

TEMPLATE = """<!-- L9_PROTECTED_ROOT_PR -->

## Protected-root

### Paths

- ` `

### Edit mode (pick one per path)

- [ ] **Append-only** — existing lines kept
- [ ] **Justified rewrite** — commit contains ALLOW-ROOT-DELETION

### Why a root file

<!-- What cannot be done in a non-root path. Composer fills. -->

### Proof of necessity (rewrites only)

<!-- Issue, failing gate, or law citation. Empty if every path is append-only. -->

## Problem

```
paste the error / failing output here, or delete this block and describe the gap
```

Closes #

## Type of Change

- [ ] Bug fix
- [ ] Feature / enhancement
- [ ] Refactor (no behavior change)
- [ ] Documentation
- [ ] CI / governance change
- [ ] Breaking change (see rollback below)

## Fix

<!-- What you changed -->

## Risk

- [ ] Low — additive, reversible, no data or contract change
- [ ] Medium — touches shared code, config, or a public interface
- [ ] High — breaking change, migration, IAM/network, or irreversible

Blast radius:
Rollback:

## Evidence

```
$ pytest -q
$ ruff check . && pyright
```

## Gates

- [ ] Regression test added that fails without this fix
- [ ] No secrets, tokens, or customer data in code, tests, fixtures, or logs

## Reviewer focus

<!-- Where to look hardest. Trade-offs accepted. Deferred follow-ups, with issue links. -->

## Changes by intent

**Added**
- `path/to/new_file.py` — why this file needs to exist

**Modified**
- `path/to/existing.py` — what changed in it and why

**Deleted**
- `path/to/dead.py` — why it is safe to remove

## Files touched

<!-- FILES-TOUCHED:START -->
_pending — the bot fills this in on push_
<!-- FILES-TOUCHED:END -->
"""


class ComposePrBodyTests(unittest.TestCase):
    def test_autonomous_fill_checks_risk_and_type(self) -> None:
        facts = MechanicalFacts(
            commits=["fix: fill PR body from receipts"],
            changed_files=["M\tops/scripts/open_pr_after_gate.sh"],
            issue_closes=[172],
            gate_receipt={
                "schema": "l9.pr_gate_receipt.v2",
                "head": "abc",
                "passed_at": "2026-08-21T00:00:00Z",
            },
            l4_receipt={"phase": "release_authorized", "head_sha": "abc"},
            template_path=".github/pull_request_template.md",
            path_subjects={"ops/scripts/open_pr_after_gate.sh": "fix: fill PR body from receipts"},
        )
        result = compose_pr_body(facts, TEMPLATE)
        self.assertIn("fix: fill PR body from receipts", result.body)
        self.assertIn("- `open_pr_after_gate.sh` — modified", result.body)
        self.assertIn("Closes #172", result.body)
        self.assertIn("gate-receipt.json present", _section(result.body, "Evidence"))
        self.assertIn("L4 receipt present", _section(result.body, "Evidence"))
        # One inventory: no appended second file list or receipt checklist.
        for heading in ("## Changed files", "## Test plan", "## Commits"):
            self.assertNotIn(heading, result.body)
        self.assertIn(
            "- [x] Medium — touches shared code, config, or a public interface", result.body
        )
        # Type comes from the conventional-commit type, not from where the path lives.
        self.assertIn("- [x] Bug fix", result.body)
        self.assertNotIn("- [x] CI / governance change", result.body)
        self.assertIn("Rollback: revert this PR", result.body)
        # Nobody checked the receipts' binding here, so neither is evidence.
        self.assertIn("UNVERIFIED (no caller checked its binding)", result.body)
        self.assertNotIn("- [x] No secrets", result.body)
        self.assertIn(
            "`ops/scripts/open_pr_after_gate.sh` — fix: fill PR body from receipts", result.body
        )
        self.assertIn("- N/A — no additive_only root files", result.body)
        # Nothing is left for an author: the subject-only Problem is composed
        # from the diff and the Reviewer focus is ranked from it, and the
        # handoff says so field by field.
        self.assertEqual(result.needs_completion, [])
        self.assertEqual(result.fields["problem"]["status"], COMPLETION_DERIVED)
        self.assertEqual(result.fields["reviewer_focus"]["status"], COMPLETION_DERIVED)
        self.assertIn(THIN_PROBLEM_NOTE, _section(result.body, "Problem"))
        self.assertIn(
            "Measured: 1 path(s) — 1 modified — in `ops/`", _section(result.body, "Problem")
        )
        self.assertIn(
            "- Changed paths: `ops/scripts/open_pr_after_gate.sh`",
            _section(result.body, "Reviewer focus"),
        )
        self.assertIn("commits", result.mechanical_filled)

    def test_one_template_fills_summary_and_protected_top(self) -> None:
        root = (REPO / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
        facts = MechanicalFacts(
            commits=["docs: compose PR body"],
            changed_files=["M\tAGENTS.md"],
            issue_closes=[172],
            gate_receipt={"schema": "l9.pr_gate_receipt.v2", "head": "abc", "passed_at": "t"},
            l4_receipt={"phase": "release_authorized", "head_sha": "abc"},
            additive_only_paths=["AGENTS.md"],
        )
        result = compose_pr_body(facts, root)
        self.assertIn("<!-- L9_PROTECTED_ROOT_PR -->", result.body)
        self.assertIn("- `AGENTS.md`", result.body)
        self.assertIn("- [x] **Append-only**", result.body)
        self.assertIn("docs: compose PR body", result.body)
        self.assertIn("Closes #172", result.body)
        self.assertIn("append-only — none.", result.body)
        self.assertEqual(result.fields["protected_root"]["status"], COMPLETION_VERIFIED)
        self.assertIn("AGENTS.md; edit mode Append-only", result.fields["protected_root"]["detail"])
        # The append-only root file leads the measured Reviewer focus.
        focus = _section(result.body, "Reviewer focus")
        self.assertIn("- Append-only root files: `AGENTS.md`", focus)
        self.assertEqual(result.needs_completion, [])
        self.assertIn("protected-root", result.mechanical_filled)

    def test_template_without_closes_placeholder_writes_measured_closes_only(self) -> None:
        template = (
            "## Problem\n\n"
            "```\n"
            "paste the error / failing output here, or delete this block and describe the gap\n"
            "```\n\n"
            "## Risk\n"
        )
        rows = ["M\tops/x.py"]
        closing = MechanicalFacts(commits=["fix: x"], changed_files=rows, issue_closes=[9])
        self.assertIn("Closes #9", _section(compose_pr_body(closing, template).body, "Problem"))
        silent = MechanicalFacts(commits=["fix: x"], changed_files=rows)
        self.assertNotIn("Closes", compose_pr_body(silent, template).body)

    def test_protected_rewrite_checks_justified(self) -> None:
        facts = MechanicalFacts(
            commits=["fix: rewrite agents fragment"],
            changed_files=["M\tAGENTS.md"],
            additive_only_paths=["AGENTS.md"],
            deletion_markers={"AGENTS.md": "fold stale pointer"},
        )
        result = compose_pr_body(facts, TEMPLATE)
        self.assertIn("- [x] **Justified rewrite**", result.body)
        self.assertIn("AGENTS.md: fold stale pointer", result.body)
        self.assertIn("- [x] Breaking change", result.body)

    def test_missing_receipts_do_not_self_certify(self) -> None:
        facts = MechanicalFacts(commits=["wip"], changed_files=["A\tfoo.py"])
        result = compose_pr_body(facts, TEMPLATE)
        evidence = _section(result.body, "Evidence")
        self.assertIn("gate-receipt.json absent", evidence)
        self.assertIn("L4 receipt absent", evidence)
        self.assertNotIn("- [x] No secrets", result.body)

    def test_no_template_still_lists_commits_and_files(self) -> None:
        facts = MechanicalFacts(
            commits=["subject one"],
            changed_files=["A\tnew.py"],
            campaign_body="Campaign note",
            path_subjects={"new.py": "subject one"},
        )
        result = compose_pr_body(facts, None)
        self.assertIn("Campaign note", result.body)
        self.assertIn("subject one", result.body)
        self.assertIn("- `new.py` — added", result.body)
        self.assertIn("- `new.py` — subject one", result.body)

    def test_v2_gate_receipt_reports_its_content_digest_not_head(self) -> None:
        facts = MechanicalFacts(
            commits=["a"],
            changed_files=["M\tx"],
            gate_receipt={
                "schema": "l9.pr_gate_receipt.v2",
                "paths_digest": "111",
                "content_digest": "222",
                "pr_base": "origin/main",
                "passed_at": "2026-09-15T00:00:00Z",
            },
        )
        body = compose_pr_body(facts, TEMPLATE).body
        self.assertIn("content_digest=222", body)
        self.assertNotIn("head=None", body)

    def test_unmeasured_additive_only_does_not_claim_none(self) -> None:
        facts = MechanicalFacts(
            commits=["a"],
            changed_files=["M\tMakefile"],
            additive_only_paths=[],
            additive_only_measured=False,
        )
        body = compose_pr_body(facts, TEMPLATE).body
        self.assertIn("NOT MEASURED", body)
        self.assertNotIn("no additive_only root files", body)

    def test_measured_empty_additive_only_still_claims_none(self) -> None:
        facts = MechanicalFacts(commits=["a"], changed_files=["M\tops/x.py"])
        body = compose_pr_body(facts, TEMPLATE).body
        self.assertIn("no additive_only root files", body)
        self.assertNotIn("NOT MEASURED", body)

    def test_named_additive_only_file_must_exist(self) -> None:
        from compose_pr_body import _load_additive_only

        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "additive-only.txt"
            with self.assertRaises(FileNotFoundError):
                _load_additive_only(missing)

    def test_l4_receipt_evidence_binds_tree_digest_without_kernel_metadata(self) -> None:
        template = TEMPLATE + "\n## L4\n\n- [ ] **L4 local autonomy** — release authorized\n"
        released = MechanicalFacts(
            commits=["a"],
            changed_files=["M\tops/x.py"],
            l4_receipt={"phase": "release_authorized", "tree_digest": "d"},
            l4_binding="bound",
            l4_binding_detail="L4 release_authorized (receipt matches worktree content)",
        )
        body = compose_pr_body(released, template).body
        self.assertIn("L4 receipt present", body)
        self.assertIn("tree_digest=d", body)
        self.assertIn("BOUND (L4 release_authorized", body)
        self.assertIn("- [x] **L4 local autonomy**", body)
        # The phase name alone is not authorization of this tree.
        released.l4_binding = "stale"
        released.l4_binding_detail = "L4 receipt stale: authorized tree d, this worktree is e"
        stale = compose_pr_body(released, template).body
        self.assertIn("STALE (L4 receipt stale", stale)
        self.assertNotIn("- [x] **L4 local autonomy**", stale)
        self.assertNotIn("kernel_evidence", body)
        self.assertNotIn("Post-exec kernels", body)

    def test_breakglass_trail_is_reported_only_for_this_head(self) -> None:
        trail = {
            "schema": "l9.l4_breakglass.v1",
            "variable": "L9_LOCAL_PUSH_AUTHORIZED",
            "reason": "ops: hotfix",
            "head": "abc123",
            "used_at": "2026-09-15T00:00:00Z",
        }
        matching = MechanicalFacts(
            commits=["a"], changed_files=["M\tops/x.py"], breakglass=trail, head="abc123"
        )
        body = compose_pr_body(matching, TEMPLATE).body
        self.assertIn("BREAKGLASS L9_LOCAL_PUSH_AUTHORIZED=ops: hotfix", body)
        self.assertIn("head=abc123", body)

        # The file is never cleaned up: a trail from an earlier push is history,
        # not a statement about this PR.
        older = MechanicalFacts(
            commits=["a"], changed_files=["M\tops/x.py"], breakglass=trail, head="fff999"
        )
        self.assertNotIn("BREAKGLASS", compose_pr_body(older, TEMPLATE).body)

        # No head measured -> no claim either way.
        unknown = MechanicalFacts(
            commits=["a"], changed_files=["M\tops/x.py"], breakglass=trail, head=""
        )
        self.assertNotIn("BREAKGLASS", compose_pr_body(unknown, TEMPLATE).body)

        none = MechanicalFacts(commits=["a"], changed_files=["M\tops/x.py"], head="abc123")
        self.assertNotIn("BREAKGLASS", compose_pr_body(none, TEMPLATE).body)

    def test_multi_commit_range_is_told_oldest_first_not_tip_only(self) -> None:
        facts = MechanicalFacts(
            commits=["first: bind receipts", "second: add ratchet", "third: delegate digest"],
            commit_bodies=["The gate read a stale field.\n\nCloses #1", "", ""],
            changed_files=["M\tops/a.py", "A\tops/b.py", "M\tAGENTS.md"],
            path_subjects={
                "ops/a.py": "first: bind receipts",
                "ops/b.py": "second: add ratchet",
                "AGENTS.md": "third: delegate digest",
            },
            additive_only_paths=["AGENTS.md"],
        )
        body = compose_pr_body(facts, TEMPLATE).body
        # Problem is where the work started, plus how much follows.
        self.assertIn("first: bind receipts (+2 more commits below)", body)
        self.assertIn("The gate read a stale field.", body)
        self.assertNotIn("Closes #1\n\n## ", body.split("## Problem")[1].split("## Type")[0])
        # Fix lists every subject, in the order they were made.
        fix_section = body.split("## Fix")[1].split("## Risk")[0]
        self.assertLess(fix_section.index("- first:"), fix_section.index("- second:"))
        self.assertLess(fix_section.index("- second:"), fix_section.index("- third:"))
        # Each path is explained by the commit that touched it.
        self.assertIn("`ops/a.py` — first: bind receipts", body)
        self.assertIn("`ops/b.py` — second: add ratchet", body)
        self.assertIn("`AGENTS.md` — third: delegate digest", body)
        # Why a root file names the commit that touched the root file, not the tip
        # or the oldest subject by accident.
        why_section = body.split("### Why a root file")[1].split("### Proof")[0]
        self.assertIn("third: delegate digest", why_section)
        self.assertNotIn("first: bind receipts", why_section)

    def test_single_commit_range_reads_as_before(self) -> None:
        facts = MechanicalFacts(
            commits=["only: one"],
            changed_files=["M\tops/x.py"],
            path_subjects={"ops/x.py": "only: one"},
        )
        body = compose_pr_body(facts, TEMPLATE).body
        self.assertNotIn("more commit", body)
        self.assertNotIn("- only: one", body.split("## Fix")[1].split("## Risk")[0])
        self.assertIn("`ops/x.py` — only: one", body)

    def test_collect_mechanical_orders_oldest_first_and_attributes_paths(self) -> None:
        import subprocess

        from compose_pr_body import collect_mechanical

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)

            def git(*args: str) -> None:
                subprocess.run(
                    ["git", "-C", str(repo), *args],
                    check=True,
                    capture_output=True,
                    env={
                        "PATH": __import__("os").environ["PATH"],
                        "GIT_AUTHOR_NAME": "t",
                        "GIT_AUTHOR_EMAIL": "t@x",
                        "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@x",
                        "HOME": tmp,
                    },
                )

            git("init", "-q", "-b", "main")
            (repo / "base.txt").write_text("base\n")
            git("add", "base.txt")
            git("commit", "-q", "-m", "base")
            git("checkout", "-q", "-b", "feat")
            (repo / "a.py").write_text("a\n")
            git("add", "a.py")
            git("commit", "-q", "-m", "one: add a", "-m", "Why a exists.\n\nCloses #7")
            (repo / "b.py").write_text("b\n")
            (repo / "a.py").write_text("a2\n")
            git("add", "a.py", "b.py")
            cycle = "Issue-Remediation-Cycle: Quantum-L9/{}/cycle-1"
            trailers = "\n".join(cycle.format(name) for name in ("app#187", "other#5"))
            git("commit", "-q", "-m", "two: touch a and b", "-m", trailers)
            facts = collect_mechanical(repo, pr_base="main")
        self.assertEqual(facts.commits, ["one: add a", "two: touch a and b"])
        self.assertEqual(facts.commit_bodies[0].splitlines()[0], "Why a exists.")
        self.assertEqual(facts.commit_bodies[1], trailers)
        # The trailer names a tracker and another repository's issue; neither is closed here.
        self.assertEqual(facts.issue_closes, [7])
        # Newest commit that touched a path wins the attribution.
        self.assertEqual(facts.path_subjects["a.py"], "two: touch a and b")
        self.assertEqual(facts.path_subjects["b.py"], "two: touch a and b")

    def test_stacked_range_excludes_inherited_mainline_and_merge_commits(self) -> None:
        """PR #602's title quoted a `main` commit that was never this branch's.

        The stack parent had been cut before its own base was refreshed, so
        `parent..HEAD` inherited a mainline commit and the merges that carried
        it. The narrative range must be this branch's own non-merge commits.
        """
        import subprocess

        from compose_pr_body import collect_mechanical

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            env = {
                "PATH": __import__("os").environ["PATH"],
                "GIT_AUTHOR_NAME": "t",
                "GIT_AUTHOR_EMAIL": "t@x",
                "GIT_COMMITTER_NAME": "t",
                "GIT_COMMITTER_EMAIL": "t@x",
                "HOME": tmp,
            }

            def git(*args: str) -> None:
                subprocess.run(
                    ["git", "-C", str(repo), *args], check=True, capture_output=True, env=env
                )

            git("init", "-q", "-b", "main")
            (repo / "base.txt").write_text("base\n")
            git("add", "base.txt")
            git("commit", "-q", "-m", "base")
            # The stack root (#600) is cut from main …
            git("checkout", "-q", "-b", "root")
            (repo / "root.py").write_text("r\n")
            git("add", "root.py")
            git("commit", "-q", "-m", "root: its own work")
            # … the parent (#601) is cut from the root …
            git("checkout", "-q", "-b", "parent")
            (repo / "parent.py").write_text("p\n")
            git("add", "parent.py")
            git("commit", "-q", "-m", "parent: its own work")
            # … then main moves on, and the root catches up to it — after the
            # parent was cut, so the parent has neither of those commits.
            git("checkout", "-q", "main")
            (repo / "mainline.py").write_text("m\n")
            git("add", "mainline.py")
            git("commit", "-q", "-m", "mainline: somebody else's fix (#599)")
            git("checkout", "-q", "root")
            git("merge", "-q", "--no-edit", "main")
            (repo / "root.py").write_text("r2\n")
            git("add", "root.py")
            git("commit", "-q", "-m", "root: regenerate manifests after merging #599")
            # The child (#602) starts from the parent, catches up to the root's
            # new tip by merge, and does its own work.
            git("checkout", "-q", "-b", "child", "parent")
            git("merge", "-q", "--no-edit", "root")
            (repo / "child.py").write_text("c\n")
            git("add", "child.py")
            git("commit", "-q", "-m", "child: first real change")
            (repo / "child.py").write_text("c2\n")
            git("add", "child.py")
            git("commit", "-q", "-m", "child: second real change")
            # The composer sees mainline and the chain through remote-tracking
            # names, and the chain itself through the stack-base receipt.
            git("update-ref", "refs/remotes/origin/main", "main")
            git("update-ref", "refs/remotes/origin/root", "root")
            git("update-ref", "refs/remotes/origin/parent", "parent")
            (repo / ".l9" / "pr").mkdir(parents=True)
            (repo / ".l9" / "pr" / "stack-base.json").write_text(
                json.dumps(
                    {
                        "schema": "l9.stack_base.v1",
                        "pr_stack": "auto",
                        "pr_base": "origin/parent",
                        "chain": ["root", "parent"],
                    }
                )
            )

            facts = collect_mechanical(repo, pr_base="origin/parent")
            # Without the chain, the root's later commit is "inherited" too: the
            # receipt is what lets the composer tell whose it is.
            (repo / ".l9" / "pr" / "stack-base.json").unlink()
            without_chain = collect_mechanical(repo, pr_base="origin/parent")
            (repo / ".l9" / "pr" / "stack-base.json").write_text(
                json.dumps({"schema": "l9.stack_base.v1", "chain": ["root", "parent"]})
            )
            # The title the shell asks for goes through the same range, so it can
            # never again quote a commit the body would not tell.
            title = subprocess.run(
                [
                    sys.executable,
                    str(REPO / "ops" / "scripts" / "compose_pr_body.py"),
                    "--workspace",
                    str(repo),
                    "--pr-base",
                    "origin/parent",
                    "--print-title",
                ],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            ).stdout.strip()

        self.assertEqual(facts.commits, ["child: first real change", "child: second real change"])
        self.assertEqual(title, "child: first real change")
        self.assertEqual(range_title(facts), title)
        self.assertEqual(range_title(MechanicalFacts()), "")
        self.assertNotIn("mainline.py", facts.path_subjects)
        self.assertNotIn("root.py", facts.path_subjects)
        self.assertEqual(facts.path_subjects["child.py"], "child: second real change")
        # The diff is still the real diff against the parent: the inherited
        # mainline and root files are in it, it is only the *story* that
        # leaves them out.
        self.assertIn("A\tmainline.py", facts.changed_files)
        self.assertIn("M\troot.py", facts.changed_files)
        # Mainline and merges are excluded even with no receipt; the root's own
        # later commit is exactly what the chain adds.
        self.assertEqual(
            without_chain.commits,
            [
                "root: regenerate manifests after merging #599",
                "child: first real change",
                "child: second real change",
            ],
        )

    def test_subject_only_problem_is_marked_thin(self) -> None:
        """A Problem with no commit body paragraph says so, in the body and the handoff.

        The composer has no prose source beyond subjects and the oldest commit's
        first body paragraph. When that paragraph is absent the Problem is a
        subject line, which read as a finished description until a reviewer
        noticed (#614). The note is the floor made visible.
        """
        thin = MechanicalFacts(
            commits=["fix(x): first", "fix(x): second"],
            commit_bodies=["", ""],
            changed_files=["M\tx"],
            template_path=".github/pull_request_template.md",
        )
        result = compose_pr_body(thin, TEMPLATE)
        problem = result.body.split("## Problem")[1].split("## Type")[0]
        self.assertIn("fix(x): first (+1 more commit below)", problem)
        self.assertIn(THIN_PROBLEM_NOTE, problem)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "handoff.json"
            write_handoff(path, result=result, facts=thin, pr_number=1)
            self.assertTrue(json.loads(path.read_text(encoding="utf-8"))["thin_problem"])

        told = MechanicalFacts(
            commits=["fix(x): first", "fix(x): second"],
            commit_bodies=["The gate read a stale field.\n\nCloses #1", ""],
            changed_files=["M\tx"],
            template_path=".github/pull_request_template.md",
        )
        result = compose_pr_body(told, TEMPLATE)
        problem = result.body.split("## Problem")[1].split("## Type")[0]
        self.assertIn("The gate read a stale field.", problem)
        self.assertNotIn(THIN_PROBLEM_NOTE, result.body)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "handoff.json"
            write_handoff(path, result=result, facts=told, pr_number=1)
            self.assertFalse(json.loads(path.read_text(encoding="utf-8"))["thin_problem"])

    def test_template_does_not_cite_a_workflow_that_does_not_exist(self) -> None:
        root = (REPO / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
        self.assertNotIn("pr-gates.yml", root)
        self.assertFalse((REPO / ".github" / "workflows" / "pr-gates.yml").exists())

    def test_handoff_carries_the_bodys_completion_state(self) -> None:
        facts = MechanicalFacts(
            commits=["a"],
            changed_files=["M\tx"],
            template_path=".github/pull_request_template.md",
        )
        result = compose_pr_body(facts, TEMPLATE)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pr-body-completion.json"
            write_handoff(path, result=result, facts=facts, pr_number=12)
            doc = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], SCHEMA)
        self.assertEqual(doc["pr_number"], 12)
        self.assertEqual(doc["commit_count"], 1)
        # "a" is no conventional-commit type and has no body paragraph, and the
        # template asks for Reviewer focus: each is composed from the diff, so
        # the handoff lists nothing for an author and names how each was derived.
        self.assertEqual(doc["needs_completion"], [])
        for name in ("problem", "reviewer_focus", "type_of_change"):
            self.assertEqual(doc["fields"][name]["status"], COMPLETION_DERIVED, name)
        self.assertIn("Feature / enhancement", doc["fields"]["type_of_change"]["detail"])
        self.assertEqual(doc["fields"], result.fields)


# The org PR-body validators judge every body make pr composes. They are
# vendored byte-exact under fixtures/org_pr_gates (manifest.json names the
# source ref and sha256) and executed with node, so these tests prove
# compatibility with a named validator version instead of a hand-kept copy of
# its rules. Moving the pin means refreshing the file and its digest together.
ORG_GATES = Path(__file__).resolve().parent / "fixtures" / "org_pr_gates"


def _run_org_validator(workflow: str, body: str, name_status: list[str] | None = None) -> dict:
    node = shutil.which("node")
    if node is None:
        # Not a skip: without node these tests cannot prove the composer
        # passes the real validator, and silence would read as a pass.
        raise AssertionError("node is required to run the vendored org PR validators")
    with tempfile.TemporaryDirectory() as tmp:
        body_file = Path(tmp) / "body.md"
        body_file.write_text(body, encoding="utf-8")
        args = [
            node,
            str(ORG_GATES / "run_workflow_script.js"),
            str(ORG_GATES / workflow),
            str(body_file),
        ]
        if name_status is not None:
            changed = Path(tmp) / "changed.txt"
            changed.write_text("".join(f"{line}\n" for line in name_status), encoding="utf-8")
            args.append(str(changed))
        proc = subprocess.run(args, capture_output=True, text=True, check=False, timeout=60)
    if proc.returncode != 0:
        raise AssertionError(f"{workflow} runner failed: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def _section(body: str, heading: str) -> str:
    """Text under one ``## heading`` — for assertions, not a validator rule."""
    match = re.search(rf"^## {re.escape(heading)}\n([\s\S]*?)(?=^## |\Z)", body, re.M)
    return match.group(1) if match else ""


class OrgPrGateContractTests(unittest.TestCase):
    NAME_STATUS = [
        "M\tops/scripts/compose_pr_body.py",
        "A\ttests/test_new.py",
        "R100\told/name.py\tnew/name.py",
        "M\tMakefile",
    ]

    def _facts(self) -> MechanicalFacts:
        return MechanicalFacts(
            commits=["fix(pr): align composer with org gates", "test: cover it"],
            commit_bodies=["Every composed body failed the org Gate reason check.", ""],
            changed_files=list(self.NAME_STATUS),
            gate_receipt={"schema": "l9.pr_gate_receipt.v2", "content_digest": "d"},
        )

    def test_vendored_validators_match_their_manifest(self) -> None:
        manifest = json.loads((ORG_GATES / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], "l9.org_pr_gate_fixtures.v1")
        for entry in manifest["fixtures"]:
            with self.subTest(fixture=entry["file"]):
                self.assertRegex(entry["ref"], r"^[0-9a-f]{40}$")
                digest = hashlib.sha256((ORG_GATES / entry["file"]).read_bytes()).hexdigest()
                self.assertEqual(digest, entry["sha256"])

    def test_composed_body_passes_pinned_governance_pr(self) -> None:
        for label, template in (
            ("inline", TEMPLATE),
            ("governance fork", (REPO / ".github" / "pull_request_template.md").read_text()),
        ):
            with self.subTest(template=label):
                body = compose_pr_body(self._facts(), template).body
                result = _run_org_validator("governance-pr.yml", body)
                self.assertEqual(result["failures"], [])
                self.assertEqual(result["findings"], [])

    def test_validator_runner_still_rejects(self) -> None:
        # Guards the harness: a runner that silently passed everything would
        # make the test above vacuous.
        result = _run_org_validator("governance-pr.yml", TEMPLATE)
        self.assertTrue(result["failures"])

    def test_unmeasured_gates_are_not_claimed_not_applicable(self) -> None:
        body = compose_pr_body(self._facts(), TEMPLATE).body
        gates = _section(body, "Gates")
        regression = "Regression test added that fails without this fix"
        # Measured, never "not applicable": the test files this diff changes are
        # named, and failing-without-the-fix is said to be unmeasured.
        self.assertIn(
            f"- [ ] {regression} — measured: 1 test file(s) changed: `tests/test_new.py`; "
            "failing without the fix is not measured",
            gates,
        )
        self.assertNotIn(GATE_UNVERIFIED, gates)
        self.assertNotIn("not this change", gates)
        self.assertNotIn(UNMEASURED, gates)

    def test_rename_declares_the_canonical_row_key_for_pr_files(self) -> None:
        body = compose_pr_body(self._facts(), TEMPLATE).body
        intent = _section(body, "Changes by intent")
        self.assertIn("- `old/name.py -> new/name.py` — ", intent)
        # Only the row key: a bare endpoint is not a row, and pr-files would
        # report it as declared but not in the diff.
        self.assertNotIn("`new/name.py`", intent)
        self.assertNotIn("`old/name.py`", intent)
        result = _run_org_validator("pr-files.yml", body, self.NAME_STATUS)
        self.assertEqual(result["failures"], [])
        self.assertNotIn("Declared but not in the diff", result["updatedBody"])
        # The strict matcher is what makes the declaration meaningful: the same
        # body declaring only the new path must still fail.
        endpoint = body.replace("`old/name.py -> new/name.py`", "`new/name.py`")
        self.assertTrue(_run_org_validator("pr-files.yml", endpoint, self.NAME_STATUS)["failures"])


CANONICAL_TEMPLATE = (ORG_GATES / "pull_request_template.md").read_text(encoding="utf-8")
COMPOSER = REPO / "ops" / "scripts" / "compose_pr_body.py"
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@x",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@x",
    "GIT_CONFIG_NOSYSTEM": "1",
}


class _Repo:
    """A throwaway git repository: main with a base commit, then a branch."""

    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.env = {**GIT_ENV, "PATH": __import__("os").environ["PATH"], "HOME": str(root)}
        self.git("init", "-q", "-b", "main")

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.root), *args],
            check=True,
            capture_output=True,
            text=True,
            env=self.env,
        ).stdout

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message: str, *paths: str) -> None:
        self.git("add", "-A", "--", *(paths or ["."]))
        self.git("commit", "-q", "-m", message)


BODY_TEXT = "".join(f"line {n} of a file that is long enough to be a rename\n" for n in range(40))
# Distinct bytes, so git cannot pair the copy with the rename source.
COPY_TEXT = "".join(f"copy source row {n}\n" for n in range(40))


class DiffRowTests(unittest.TestCase):
    """F3: the inventory is the diff — every status, every awkward path, once."""

    def test_every_status_and_awkward_path_is_one_exact_row(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp))
            repo.write("keep.txt", "a\n")
            repo.write("gone.txt", "bye\n")
            repo.write("move_me.py", BODY_TEXT)
            repo.write("copy_src.py", COPY_TEXT)
            repo.write("Makefile", "all:\n")
            repo.commit("base")
            repo.git("checkout", "-q", "-b", "feat")
            repo.write("keep.txt", "b\n")
            repo.git("rm", "-q", "gone.txt")
            (repo.root / "pkg").mkdir()
            repo.git("mv", "move_me.py", "pkg/moved.py")
            repo.write("copy_src.py", COPY_TEXT + "tail\n")
            repo.write("copy_dst.py", COPY_TEXT)
            repo.write("nested/deep/new.py", "x\n")
            repo.write("LICENSE-EXTRA", "extensionless root file\n")
            repo.write("docs/über façade.md", "unicode\n")
            repo.write("Makefile", "all:\n\techo hi\n")
            repo.commit("feat: every status")
            rows = diff_rows(repo.root, "main")

        keys = {row.key: row.status[:1] for row in rows}
        self.assertEqual(keys["keep.txt"], "M")
        self.assertEqual(keys["gone.txt"], "D")
        self.assertEqual(keys["move_me.py -> pkg/moved.py"], "R")
        self.assertEqual(keys["copy_src.py -> copy_dst.py"], "C")
        self.assertEqual(keys["nested/deep/new.py"], "A")
        self.assertEqual(keys["LICENSE-EXTRA"], "A")
        self.assertEqual(keys["docs/über façade.md"], "A")  # byte-exact, never C-quoted
        self.assertEqual(keys["Makefile"], "M")
        self.assertEqual(len(keys), len(rows), "a row was reported twice")
        # A rename is one row, not an add plus a delete.
        self.assertNotIn("pkg/moved.py", keys)
        self.assertNotIn("move_me.py", keys)
        # Round trip through the string form the facts carry.
        self.assertEqual([parse_row(row.line()) for row in rows], rows)

    def test_unresolvable_base_raises_instead_of_listing_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp))
            repo.write("a.txt", "a\n")
            repo.commit("base")
            with self.assertRaises(GitRangeError):
                diff_rows(repo.root, "origin/not-fetched")
            proc = subprocess.run(
                [sys.executable, str(COMPOSER), "--workspace", tmp, "--pr-base", "nope"],
                capture_output=True,
                text=True,
                check=False,
                env=repo.env,
            )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("ERROR: git diff", proc.stderr)
        self.assertEqual(proc.stdout, "")

    def test_large_inventory_is_complete_and_collapsed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp))
            repo.write("seed.txt", "s\n")
            repo.commit("base")
            repo.git("checkout", "-q", "-b", "big")
            for n in range(75):
                repo.write(f"gen/part_{n:03d}.txt", f"{n}\n")
            repo.commit("feat: 75 files")
            facts = collect_mechanical(repo.root, pr_base="main")
        body = compose_pr_body(facts, CANONICAL_TEMPLATE).body
        files = region_content(body, REGION_FILES) or ""
        self.assertTrue(files.startswith("**75 files** — 75 files changed"))
        self.assertIn("<details><summary>Expand file list</summary>", files)
        self.assertEqual(files.count("— added"), 75)
        self.assertEqual(
            check_inventory(body, [parse_row(r) for r in facts.changed_files]), ([], [])
        )


def _facts(changed: list[str], **extra: object) -> MechanicalFacts:
    base: dict[str, object] = {
        "commits": ["feat: first", "feat: second"],
        "commit_bodies": ["Why the work started.", ""],
        "changed_files": changed,
        "path_subjects": {
            "ops/a.py": "feat: first",
            "ops/b.py": "feat: second",
            "ops/c.py": "feat: second",
            "new/x.py": "feat: second",
        },
        "head": "a" * 40,
        "shortstat": f"{len(changed)} files changed",
    }
    base.update(extra)
    return MechanicalFacts(**base)  # type: ignore[arg-type]


class RefreshTests(unittest.TestCase):
    """D5/E4/E5/F4/F5: regions move with the diff; people's text does not."""

    FIRST = ["M\tops/a.py", "A\tops/b.py"]
    LATER = ["M\tops/a.py", "A\tops/c.py", "R100\told/x.py\tnew/x.py"]

    def _reviewed(self) -> str:
        body = compose_pr_body(_facts(self.FIRST), CANONICAL_TEMPLATE).body
        body = body.replace("Why the work started.", "Reviewer-rewritten problem statement.")
        body = body.replace("- `ops/a.py` — feat: first", "- `ops/a.py` — hand-written why")
        body = body.replace(
            "<!-- EVIDENCE:END -->", "<!-- EVIDENCE:END -->\n\nManual: ran the soak for 2h."
        )
        # A reviewer adds their own focus beside the composed region; refresh
        # rewrites only the region and must keep their words.
        return body.replace(
            "<!-- REVIEWER-FOCUS:END -->",
            "<!-- REVIEWER-FOCUS:END -->\n\nLook hardest at the retry loop.",
        )

    def test_refresh_moves_paths_and_keeps_reviewer_text(self) -> None:
        reviewed = self._reviewed()
        self.assertIn("hand-written why", reviewed)
        later = _facts(self.LATER, head="b" * 40)
        body, status = refresh_body(reviewed, later)
        self.assertEqual(status, "updated")
        for kept in (
            "Reviewer-rewritten problem statement.",
            "Look hardest at the retry loop.",
            "Manual: ran the soak for 2h.",
            "- `ops/a.py` — hand-written why",
        ):
            self.assertIn(kept, body)
        self.assertNotIn("`ops/b.py`", body)
        # The composed focus follows the push: it names the new range, not the old.
        self.assertIn("`ops/c.py`", region_content(body, "REVIEWER-FOCUS") or "")
        self.assertIn("- `ops/c.py` — ", body)
        self.assertIn("- `old/x.py -> new/x.py` — ", body)
        self.assertEqual(check_inventory(body, [parse_row(r) for r in self.LATER]), ([], []))

    def test_refresh_is_idempotent(self) -> None:
        later = _facts(self.LATER, head="b" * 40)
        once, _ = refresh_body(self._reviewed(), later)
        twice, status = refresh_body(once, later)
        self.assertEqual(status, "unchanged")
        self.assertEqual(twice, once)
        remote_once, _ = refresh_body(once, _facts(self.LATER, head="c" * 40), remote=True)
        remote_twice, status = refresh_body(
            remote_once, _facts(self.LATER, head="c" * 40), remote=True
        )
        self.assertEqual(status, "unchanged")
        self.assertEqual(remote_twice, remote_once)

    def test_refresh_remeasures_the_composers_own_unresolved_marker(self) -> None:
        """PR738-F1: NO_OWN_COMMIT is a measurement, not reviewer prose. Once an
        own commit touches the path the bullet carries that subject; a why a
        person wrote for another path still survives the same refresh."""
        changed = ["M\tops/a.py", "M\tREADME.md", "R100\told/y.py\tnew/y.py"]
        body = compose_pr_body(_facts(changed), CANONICAL_TEMPLATE).body
        self.assertIn(f"- `README.md` — {NO_OWN_COMMIT}", body)
        self.assertIn(f"- `old/y.py -> new/y.py` — {NO_OWN_COMMIT} (renamed)", body)
        body = body.replace("- `ops/a.py` — feat: first", "- `ops/a.py` — hand-written why")
        later = _facts(
            changed,
            head="b" * 40,
            commits=["feat: first", "feat: second", "docs: touch readme"],
            commit_bodies=["Why the work started.", "", ""],
            path_subjects={
                "ops/a.py": "feat: first",
                "README.md": "docs: touch readme",
                "new/y.py": "docs: touch readme",
            },
        )
        for remote in (False, True):
            with self.subTest(remote=remote):
                refreshed, status = refresh_body(body, later, remote=remote)
                self.assertEqual(status, "updated")
                self.assertNotIn(NO_OWN_COMMIT, refreshed)
                self.assertIn("- `README.md` — docs: touch readme", refreshed)
                self.assertIn("- `old/y.py -> new/y.py` — docs: touch readme (renamed)", refreshed)
                self.assertIn("- `ops/a.py` — hand-written why", refreshed)
        # Still unmeasured on refresh: the marker stays, and stays exactly once.
        same, _ = refresh_body(body, _facts(changed, head="b" * 40))
        self.assertEqual(same.count(f"- `README.md` — {NO_OWN_COMMIT}"), 1)

    def test_unmanaged_body_is_never_edited(self) -> None:
        human = "## Problem\n\nWritten by a person, no template.\n"
        self.assertEqual(refresh_body(human, _facts(self.LATER)), (human, "unmanaged"))
        # An older-template body a person wrote: only its inventory region moves.
        older = (
            "## Changes by intent\n\n- `ops/a.py` — mine\n\n## Files touched\n\n"
            "<!-- FILES-TOUCHED:START -->\n_pending_\n<!-- FILES-TOUCHED:END -->\n"
        )
        body, status = refresh_body(older, _facts(self.LATER))
        self.assertEqual(status, "updated")
        self.assertIn("- `ops/a.py` — mine\n\n## Files touched", body)
        self.assertIn("- `c.py` — added", body)

    def test_remote_refresh_marks_unmeasured_head_stale_and_never_claims(self) -> None:
        composed = compose_pr_body(
            _facts(
                self.FIRST,
                gate_receipt={"schema": "l9.pr_gate_receipt.v2", "content_digest": "d1"},
            ),
            CANONICAL_TEMPLATE,
        ).body
        pushed = _facts(self.LATER, head="b" * 40)
        body, _ = refresh_body(composed, pushed, remote=True)
        evidence = region_content(body, REGION_EVIDENCE) or ""
        self.assertIn(f"STALE: receipts below were composed at {'a' * 40}", evidence)
        self.assertIn(f"PR head is now {'b' * 40}", evidence)
        self.assertIn("content_digest=d1", evidence)  # history kept, not deleted
        # A remote refresh of the head the receipts were composed at changes nothing.
        same, _ = refresh_body(composed, _facts(self.FIRST), remote=True)
        self.assertEqual(
            region_content(same, REGION_EVIDENCE), region_content(composed, REGION_EVIDENCE)
        )
        # A later make pr at the new head replaces the stale block with measurements.
        measured, _ = refresh_body(
            body,
            _facts(
                self.LATER,
                head="b" * 40,
                gate_receipt={"schema": "l9.pr_gate_receipt.v2", "content_digest": "d2"},
            ),
        )
        fresh = region_content(measured, REGION_EVIDENCE) or ""
        self.assertNotIn("STALE", fresh)
        self.assertIn("content_digest=d2", fresh)

    def test_local_refresh_recomposes_protected_root_when_measured_claims_move(self) -> None:
        composed = compose_pr_body(_facts(self.FIRST), CANONICAL_TEMPLATE).body
        touched = _facts(["M\tAGENTS.md"], additive_only_paths=["AGENTS.md"])
        # A measured change recomposes every claim in the section, not just
        # the path list: Edit mode, Why and Proof described the old range.
        local, _ = refresh_body(composed, touched, template=lambda: CANONICAL_TEMPLATE)
        self.assertEqual(region_content(local, REGION_PROTECTED_PATHS), "- `AGENTS.md`")
        self.assertIn(PROTECTED_STAMP, local)
        section = _section(local, "Protected-root")
        self.assertIn("- [x] **Append-only**", section)
        self.assertNotIn("N/A — no additive_only root files in this diff.", section)
        rewritten = _facts(
            ["M\tAGENTS.md"],
            additive_only_paths=["AGENTS.md"],
            deletion_markers={"AGENTS.md": "fold stale pointer"},
        )
        again, _ = refresh_body(local, rewritten, template=lambda: CANONICAL_TEMPLATE)
        self.assertIn("- [x] **Justified rewrite**", _section(again, "Protected-root"))
        self.assertIn("AGENTS.md: fold stale pointer", _section(again, "Protected-root"))

    def test_protected_root_change_without_template_fails_closed(self) -> None:
        composed = compose_pr_body(_facts(self.FIRST), CANONICAL_TEMPLATE).body
        touched = _facts(["M\tAGENTS.md"], additive_only_paths=["AGENTS.md"])
        with self.assertRaisesRegex(TemplateError, "recompose Edit mode, Why and Proof"):
            refresh_body(composed, touched)

    def test_unchanged_protected_root_keeps_reviewer_text(self) -> None:
        facts = _facts(["M\tAGENTS.md"], additive_only_paths=["AGENTS.md"])
        composed = compose_pr_body(facts, CANONICAL_TEMPLATE).body
        why = _section(composed, "Protected-root").split("### Why a root file")[1].split("###")[0]
        edited = composed.replace(why.strip(), "Reviewer: only AGENTS.md can carry this pointer.")

        def must_not_load() -> str:
            raise AssertionError("no measured change, so the template is not needed")

        body, _ = refresh_body(edited, facts, template=must_not_load)
        self.assertIn("Reviewer: only AGENTS.md can carry this pointer.", body)

    def test_legacy_composer_body_is_migrated_once(self) -> None:
        legacy = "\n".join(
            [
                COMPOSER_MARKER,
                "## Problem",
                "",
                "Something broke.",
                "",
                "## Evidence",
                "",
                "```",
                "gate-receipt.json present: schema=x content_digest=1",
                "```",
                "",
                "## Changes by intent",
                "",
                "**Modified**",
                "- `ops/a.py` — reviewer prose from before regions",
                "- `ops/b.py` — about to disappear",
                "",
                "## Files touched",
                "",
                "<!-- FILES-TOUCHED:START -->",
                "**2 files**",
                "<!-- FILES-TOUCHED:END -->",
                "",
                "## Commits",
                "",
                "- feat: first",
                "",
                "## Test plan",
                "",
                "- [x] `make pr` local gate receipt present",
                "",
                "## Changed files",
                "",
                "- M\tops/a.py",
                "- A\tops/b.py",
                "",
            ]
        )
        later = _facts(self.LATER, head="b" * 40)
        body, status = refresh_body(legacy, later, remote=True)
        self.assertEqual(status, "migrated")
        for gone in ("## Commits", "## Test plan", "## Changed files", "`ops/b.py`"):
            self.assertNotIn(gone, body)
        self.assertIn("- `ops/a.py` — reviewer prose from before regions", body)
        self.assertIn("Something broke.", body)
        self.assertIn("STALE: receipts below were composed at an unrecorded head", body)
        self.assertEqual(check_inventory(body, [parse_row(r) for r in self.LATER]), ([], []))
        self.assertEqual(refresh_body(body, later, remote=True), (body, "unchanged"))


class InventoryGuardTests(unittest.TestCase):
    """F7 negative controls: each guard fails a known-bad body and passes the fix."""

    ROWS = ["M\tops/a.py", "A\tops/b.py", "R100\told/x.py\tnew/x.py"]

    def test_stale_body_after_out_of_band_push_fails_until_refreshed(self) -> None:
        rows = [parse_row(r) for r in self.ROWS]
        stale = compose_pr_body(_facts(self.ROWS[:1]), CANONICAL_TEMPLATE).body
        undeclared, phantom = check_inventory(stale, rows)
        self.assertEqual(undeclared, ["ops/b.py", "old/x.py -> new/x.py"])
        self.assertEqual(phantom, [])
        fixed, _ = refresh_body(stale, _facts(self.ROWS))
        self.assertEqual(check_inventory(fixed, rows), ([], []))

    def test_truncated_or_phantom_inventory_fails(self) -> None:
        rows = [parse_row(r) for r in self.ROWS]
        good = compose_pr_body(_facts(self.ROWS), CANONICAL_TEMPLATE).body
        self.assertEqual(check_inventory(good, rows), ([], []))
        truncated = re.sub(r"^- `ops/b.py` — .*\n", "", good, flags=re.M)
        self.assertEqual(check_inventory(truncated, rows), (["ops/b.py"], []))
        phantom = good.replace("- `ops/a.py` — ", "- `ops/ghost.py` — x\n- `ops/a.py` — ", 1)
        self.assertEqual(check_inventory(phantom, rows), ([], ["ops/ghost.py"]))
        # A rename declared by its endpoint alone is both missing and phantom.
        endpoint = good.replace("`old/x.py -> new/x.py`", "`new/x.py`")
        self.assertEqual(check_inventory(endpoint, rows), (["old/x.py -> new/x.py"], ["new/x.py"]))


#: A workspace with no repository template (not even a git repository), so the
#: org and pinned paths are what a test exercises.
NO_TEMPLATE = Path(tempfile.mkdtemp(prefix="l9-no-template-"))


class TemplateResolutionTests(unittest.TestCase):
    """B4/D2/F2: one canonical template, at one exact org commit, or an error."""

    SHA = "1" * 40

    def _gh(self, template: str, calls: list[str]):
        encoded = __import__("base64").b64encode(template.encode()).decode()

        def gh(endpoint: str) -> object:
            calls.append(endpoint)
            if endpoint == "repos/Quantum-L9/.github":
                return {"default_branch": "main"}
            if endpoint == "repos/Quantum-L9/.github/commits/main":
                return {"sha": self.SHA}
            if endpoint.startswith("repos/Quantum-L9/.github/contents/"):
                return {"type": "file", "encoding": "base64", "content": encoded}
            raise TemplateError(f"unexpected {endpoint}")

        return gh

    def test_the_repository_template_comes_first_and_needs_no_network(self) -> None:
        """Operator directive 2026-11-17: the org template is a fallback only."""

        def no_network(endpoint: str) -> object:
            raise AssertionError(f"read {endpoint} although the repository has a template")

        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp))
            repo.write(".github/pull_request_template.md", CANONICAL_TEMPLATE)
            repo.commit("template")
            head = repo.git("rev-parse", "HEAD").strip()
            repo.write(".github/pull_request_template.md", "## Scratch\n")  # uncommitted
            source = resolve_template(
                repo.root, "Quantum-L9", "consumer", gh=no_network, pinned=lambda o: None
            )
        self.assertEqual(source.text, CANONICAL_TEMPLATE)
        self.assertEqual(source.revision, f"Quantum-L9/consumer@{head}")

    def test_an_unusable_repository_template_falls_back_to_the_org(self) -> None:
        calls: list[str] = []
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp))
            repo.write(".github/pull_request_template.md", "## Divergent\n")
            repo.commit("template")
            source = resolve_template(
                repo.root, "Quantum-L9", "consumer", gh=self._gh(CANONICAL_TEMPLATE, calls)
            )
        self.assertEqual(source.text, CANONICAL_TEMPLATE)
        self.assertEqual(source.revision, f"Quantum-L9/.github@{self.SHA}")
        self.assertIn(
            f"repos/Quantum-L9/.github/contents/.github/pull_request_template.md?ref={self.SHA}",
            calls,
        )
        facts = _facts(["M\tops/a.py"], template_revision=source.revision)
        body = compose_pr_body(facts, source.text).body
        self.assertIn(f"<!-- l9-pr-template: Quantum-L9/.github@{self.SHA} -->", body)
        self.assertNotIn("## Divergent", body)

    def test_a_repository_without_a_template_uses_the_org_template(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp))
            repo.write("README.md", "x\n")
            repo.commit("init")
            source = resolve_template(
                repo.root, "Quantum-L9", "consumer", gh=self._gh(CANONICAL_TEMPLATE, [])
            )
        self.assertEqual(source.revision, f"Quantum-L9/.github@{self.SHA}")

    def test_template_missing_a_region_and_its_placeholder_is_rejected(self) -> None:
        for name, start, end in (
            (REGION_EVIDENCE, "<!-- EVIDENCE:START -->", "<!-- EVIDENCE:END -->"),
            (REGION_INTENT, "<!-- CHANGES-BY-INTENT:START -->", "<!-- CHANGES-BY-INTENT:END -->"),
            (
                REGION_PROTECTED_PATHS,
                "<!-- PROTECTED-ROOT-PATHS:START -->",
                "<!-- PROTECTED-ROOT-PATHS:END -->",
            ),
        ):
            with self.subTest(region=name):
                # Markers gone and the placeholder edited: nothing left to fill.
                head, rest = CANONICAL_TEMPLATE.split(start, 1)
                _inner, tail = rest.split(end, 1)
                broken = head + "edited by hand\n" + tail
                self.assertTrue(any(name in e for e in validate_template(broken)))
                # Markers present around new pending text: fillable in place.
                self.assertEqual(validate_template(CANONICAL_TEMPLATE), [])
        # Markers gone but the exact legacy placeholders kept (the pre-region
        # template, TEMPLATE above): still fillable, so older org revisions work.
        self.assertEqual(validate_template(TEMPLATE), [])

    def test_unreachable_or_invalid_template_fails_closed(self) -> None:
        def down(endpoint: str) -> object:
            raise TemplateError(f"gh api {endpoint} failed: HTTP 502")

        def git_down(owner: str, path: str) -> tuple[str, str]:
            raise TemplateError(f"git ls-remote https://github.com/{owner}/.github failed")

        # Both transports unreachable and no usable pinned copy: no template.
        with self.assertRaisesRegex(TemplateError, "git transport also failed.*no pinned template"):
            resolve_template(
                NO_TEMPLATE, "Quantum-L9", "consumer", gh=down, git=git_down, pinned=lambda o: None
            )
        broken = CANONICAL_TEMPLATE.replace("## Files touched", "## Files")
        with self.assertRaisesRegex(TemplateError, "missing heading '## Files touched'"):
            resolve_template(NO_TEMPLATE, "Quantum-L9", "consumer", gh=self._gh(broken, []))
        with self.assertRaises(TemplateError):
            resolve_template(NO_TEMPLATE, "", "consumer", gh=self._gh(CANONICAL_TEMPLATE, []))

    def test_rest_unreachable_reads_the_same_commit_over_git(self) -> None:
        """A gateway that scopes REST to the session's repos still serves git for the org repo."""

        def scoped(endpoint: str) -> object:
            raise TemplateError(f"gh api {endpoint} failed: HTTP 403")

        owners: list[str] = []

        def git(owner: str, path: str) -> tuple[str, str]:
            owners.append(f"{owner}:{path}")
            return self.SHA, CANONICAL_TEMPLATE

        source = resolve_template(NO_TEMPLATE, "Quantum-L9", "consumer", gh=scoped, git=git)
        self.assertEqual(owners, ["Quantum-L9:.github/pull_request_template.md"])
        self.assertEqual(source.text, CANONICAL_TEMPLATE)
        self.assertEqual(source.revision, f"Quantum-L9/.github@{self.SHA}")
        # Bytes read over git are validated exactly like bytes read over REST.
        broken = CANONICAL_TEMPLATE.replace("## Files touched", "## Files")
        with self.assertRaisesRegex(TemplateError, "missing heading '## Files touched'"):
            resolve_template(
                NO_TEMPLATE, "Quantum-L9", "consumer", gh=scoped, git=lambda *_: (self.SHA, broken)
            )

        # REST reachable: git is never consulted.
        def no_git(owner: str, path: str) -> tuple[str, str]:
            raise AssertionError("git transport used while REST answered")

        resolve_template(
            NO_TEMPLATE, "Quantum-L9", "consumer", gh=self._gh(CANONICAL_TEMPLATE, []), git=no_git
        )

    def test_org_repository_composes_from_its_own_head(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp))
            repo.write(".github/pull_request_template.md", CANONICAL_TEMPLATE)
            repo.commit("template")
            head = repo.git("rev-parse", "HEAD").strip()
            # Uncommitted bytes are not the PR's template.
            repo.write(".github/pull_request_template.md", "## Scratch\n")

            def no_network(endpoint: str) -> object:
                raise AssertionError(f"the org repo must not fetch itself: {endpoint}")

            source = resolve_template(repo.root, "Quantum-L9", ".github", gh=no_network)
        self.assertEqual(source.text, CANONICAL_TEMPLATE)
        self.assertEqual(source.revision, f"Quantum-L9/.github@{head}")

    def test_vendored_canonical_template_is_valid_and_passes_org_gate(self) -> None:
        self.assertEqual(validate_template(CANONICAL_TEMPLATE), [])
        for name in (REGION_PROTECTED_PATHS, REGION_EVIDENCE, REGION_INTENT, REGION_FILES):
            self.assertIsNotNone(region_content(CANONICAL_TEMPLATE, name), name)
        facts = MechanicalFacts(
            commits=["fix(pr): canonical regions"],
            commit_bodies=["The body drifted from the diff after later pushes."],
            changed_files=list(OrgPrGateContractTests.NAME_STATUS),
            gate_receipt={"schema": "l9.pr_gate_receipt.v2", "content_digest": "d"},
        )
        body = compose_pr_body(facts, CANONICAL_TEMPLATE).body
        result = _run_org_validator("governance-pr.yml", body)
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["findings"], [])


class CheckTemplateTests(unittest.TestCase):
    """CG-06: make pr pushed the branch before the composer read the org
    template, so an unreadable template left a pushed branch and no PR. The
    pre-push proof resolves through the same resolve_template the body uses."""

    SHA = "2" * 40

    def _run(self, gh, git, pinned=lambda owner: None) -> tuple[int, str, str]:
        import contextlib
        import io
        from unittest import mock

        import compose_pr_body as module

        real = module.resolve_template
        out, err = io.StringIO(), io.StringIO()
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(
                module,
                "resolve_template",
                lambda ws, o, n: real(ws, o, n, gh=gh, git=git, pinned=pinned),
            ),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            rc = module.main(
                [
                    "--workspace",
                    tmp,
                    "--check-template",
                    "--org-owner",
                    "Quantum-L9",
                    "--repo-name",
                    "consumer",
                ]
            )
        return rc, out.getvalue(), err.getvalue()

    def test_a_readable_template_is_proven_with_its_exact_revision(self) -> None:
        encoded = __import__("base64").b64encode(CANONICAL_TEMPLATE.encode()).decode()

        def gh(endpoint: str) -> object:
            if endpoint == "repos/Quantum-L9/.github":
                return {"default_branch": "main"}
            if endpoint == "repos/Quantum-L9/.github/commits/main":
                return {"sha": self.SHA}
            return {"type": "file", "encoding": "base64", "content": encoded}

        def no_git(owner: str, path: str) -> tuple[str, str]:
            raise AssertionError("REST answered; the git transport must not be tried")

        rc, out, _ = self._run(gh, no_git)
        self.assertEqual(rc, 0)
        self.assertEqual(out.strip(), f"TEMPLATE_OK Quantum-L9/.github@{self.SHA}")

    def test_an_unreadable_template_fails_before_anything_is_sent(self) -> None:
        def gh(endpoint: str) -> object:
            raise TemplateError(f"HTTP 404 on {endpoint}")

        def git_down(owner: str, path: str) -> tuple[str, str]:
            raise TemplateError(f"git ls-remote https://github.com/{owner}/.github failed")

        # Both transports refused: the proof fails, so nothing is pushed.
        rc, out, err = self._run(gh, git_down)
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("HTTP 404", err)


class PinnedTemplateTests(unittest.TestCase):
    """2026-11-17: Quantum-L9/.github is private and most agent sessions cannot reach
    it (add_repo refuses dot-named repositories), so make pr refused to push in every
    one of them. A copy pinned in this governance tree at an exact commit is the
    fallback, used only while its bytes match their receipt."""

    SHA = "3" * 40

    def _pin(self, root: Path, text: str, *, sha256: str | None = None) -> None:
        import hashlib

        target = root / "Quantum-L9"
        target.mkdir(parents=True)
        (target / "pull_request_template.md").write_text(text, encoding="utf-8")
        digest = sha256 or "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()
        (target / "pull_request_template.receipt.json").write_text(
            json.dumps({"revision": self.SHA, "sha256": digest}), encoding="utf-8"
        )

    @staticmethod
    def _unreachable():
        def gh(endpoint: str) -> object:
            raise TemplateError(
                f"gh api {endpoint} failed: not enabled for this session (HTTP 403)"
            )

        def git(owner: str, path: str) -> tuple[str, str]:
            raise TemplateError("git ls-remote failed: could not read Username")

        return gh, git

    def test_unreachable_live_template_falls_back_to_the_pinned_copy(self) -> None:
        from compose_pr_body import pinned_template

        gh, git = self._unreachable()
        with tempfile.TemporaryDirectory() as tmp:
            self._pin(Path(tmp), CANONICAL_TEMPLATE)
            source = resolve_template(
                NO_TEMPLATE,
                "Quantum-L9",
                "consumer",
                gh=gh,
                git=git,
                pinned=lambda owner: pinned_template(owner, Path(tmp)),
            )
        self.assertEqual(source.text, CANONICAL_TEMPLATE)
        self.assertEqual(source.revision, f"Quantum-L9/.github@{self.SHA} (pinned)")

    def test_the_live_template_wins_when_it_is_reachable(self) -> None:
        def never(owner: str) -> tuple[str, str]:
            raise AssertionError("pinned copy read while the live template answered")

        source = resolve_template(
            NO_TEMPLATE,
            "Quantum-L9",
            "consumer",
            gh=TemplateResolutionTests._gh(TemplateResolutionTests(), CANONICAL_TEMPLATE, []),
            pinned=never,
        )
        self.assertNotIn("(pinned)", source.revision)

    def test_a_pinned_copy_that_no_longer_matches_its_receipt_is_refused(self) -> None:
        from compose_pr_body import pinned_template

        gh, git = self._unreachable()
        with tempfile.TemporaryDirectory() as tmp:
            self._pin(Path(tmp), CANONICAL_TEMPLATE, sha256="sha256:" + "0" * 64)
            with self.assertRaisesRegex(TemplateError, "no pinned template"):
                resolve_template(
                    NO_TEMPLATE,
                    "Quantum-L9",
                    "consumer",
                    gh=gh,
                    git=git,
                    pinned=lambda owner: pinned_template(owner, Path(tmp)),
                )

    def test_an_invalid_pinned_template_is_refused(self) -> None:
        from compose_pr_body import pinned_template

        gh, git = self._unreachable()
        broken = CANONICAL_TEMPLATE.replace("## Files touched", "## Files")
        with tempfile.TemporaryDirectory() as tmp:
            self._pin(Path(tmp), broken)
            with self.assertRaisesRegex(TemplateError, r"\(pinned\).*missing heading"):
                resolve_template(
                    NO_TEMPLATE,
                    "Quantum-L9",
                    "consumer",
                    gh=gh,
                    git=git,
                    pinned=lambda owner: pinned_template(owner, Path(tmp)),
                )

    def test_the_pinned_owner_matches_case_insensitively(self) -> None:
        from compose_pr_body import pinned_template

        with tempfile.TemporaryDirectory() as tmp:
            self._pin(Path(tmp), CANONICAL_TEMPLATE)
            held = pinned_template("quantum-l9", Path(tmp))
        self.assertIsNotNone(held)

    def test_the_committed_pin_is_a_valid_template_matching_its_receipt(self) -> None:
        from compose_pr_body import pinned_template

        held = pinned_template("Quantum-L9")
        self.assertIsNotNone(held, "generated/governance/org_pr_template/Quantum-L9 is missing")
        assert held is not None
        from compose_pr_body import validate_template

        self.assertEqual(validate_template(held[1]), [])

    def test_check_template_passes_on_the_pinned_copy_so_make_pr_can_push(self) -> None:
        from compose_pr_body import pinned_template

        gh, git = self._unreachable()
        with tempfile.TemporaryDirectory() as tmp:
            self._pin(Path(tmp), CANONICAL_TEMPLATE)
            rc, out, err = CheckTemplateTests._run(
                CheckTemplateTests(), gh, git, lambda owner: pinned_template(owner, Path(tmp))
            )
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip(), f"TEMPLATE_OK Quantum-L9/.github@{self.SHA} (pinned)")
        self.assertIn("unreachable from this session", err)


class CliTests(unittest.TestCase):
    """The modes governance-pr.yml and make pr call, end to end."""

    def test_remote_refresh_and_check_body(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp) / "repo")
            repo.write("a.py", "a\n")
            repo.commit("base")
            repo.git("checkout", "-q", "-b", "feat")
            repo.write("b.py", "b\n")
            repo.commit("feat: add b")
            facts = collect_mechanical(repo.root, pr_base="main")
            first = compose_pr_body(facts, CANONICAL_TEMPLATE).body
            repo.write("c.py", "c\n")
            repo.commit("feat: add c from another client")
            body_file = Path(tmp) / "body.md"
            body_file.write_text(first, encoding="utf-8")

            def run(*extra: str) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [
                        sys.executable,
                        str(COMPOSER),
                        "--workspace",
                        str(repo.root),
                        "--pr-base",
                        "main",
                        *extra,
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                    env=repo.env,
                )

            stale = run("--check-body", str(body_file))
            self.assertEqual(stale.returncode, 1)
            self.assertIn("UNDECLARED: c.py", stale.stderr)
            status = Path(tmp) / "status.json"
            refreshed = run(
                "--refresh-body", str(body_file), "--remote", "--status-file", str(status)
            )
            self.assertEqual(refreshed.returncode, 0, refreshed.stderr)
            self.assertEqual(json.loads(status.read_text())["status"], "updated")
            self.assertIn("- `c.py` — feat: add c from another client", refreshed.stdout)
            self.assertIn("STALE:", refreshed.stdout)
            body_file.write_text(refreshed.stdout, encoding="utf-8")
            self.assertEqual(run("--check-body", str(body_file)).returncode, 0)
            again = run("--refresh-body", str(body_file), "--remote", "--status-file", str(status))
            self.assertEqual(json.loads(status.read_text())["status"], "unchanged")
            self.assertEqual(again.stdout, refreshed.stdout)


#: Visible ``## `` headings of a composed canonical body, in order. Files
#: touched leads; Protected-root disclosures close the body.
CANONICAL_ORDER = [
    "Files touched",
    "Changes by intent",
    "Problem",
    "Type of Change",
    "Fix",
    "Risk",
    "Evidence",
    "Gates",
    "Semantic change",
    "Reviewer focus",
    "Protected-root",
]


def _headings(body: str) -> list[str]:
    return re.findall(r"^## (.+?)\s*$", body, re.M)


class CanonicalCompletenessTests(unittest.TestCase):
    """Mechanical completeness and truthfulness of a body composed from the
    canonical template: every changed file at the top, nothing dummy left,
    nothing claimed that was not measured."""

    NAME_STATUS = [
        "A\tops/new_tool.py",
        "M\tREADME.md",
        "D\tops/dead.py",
        "R100\told/name.py\tnew/name.py",
        "C075\tsrc/base.py\tsrc/copy of base.py",
    ]

    def _facts(self, **extra: object) -> MechanicalFacts:
        base: dict[str, object] = {
            "commits": ["chore: rework the tool", "test: cover it"],
            "commit_bodies": ["The tool kept dropping rows on large inputs.", ""],
            "changed_files": list(self.NAME_STATUS),
            "path_subjects": {"ops/new_tool.py": "chore: rework the tool"},
            "head": "a" * 40,
            "shortstat": "5 files changed",
        }
        base.update(extra)
        return MechanicalFacts(**base)  # type: ignore[arg-type]

    def test_changed_files_lead_and_sections_follow_the_canonical_order(self) -> None:
        body = compose_pr_body(self._facts(), CANONICAL_TEMPLATE).body
        self.assertEqual(_headings(body), CANONICAL_ORDER)
        files = region_content(body, REGION_FILES) or ""
        self.assertTrue(files.startswith("**5 files**"), files)
        for row in [parse_row(line) for line in self.NAME_STATUS]:
            self.assertIn(f"`{row.path.rsplit('/', 1)[-1]}`", files)
        self.assertIn("~~`dead.py`~~ — deleted", files)
        self.assertIn("— renamed from `old/name.py`", files)
        self.assertIn("— copied from `src/base.py`", files)

    def test_no_dummy_or_dangling_template_content_survives(self) -> None:
        body = compose_pr_body(self._facts(), CANONICAL_TEMPLATE).body
        for dummy in (
            "path/to/",
            "paste the error / failing output here",
            "_pending",
            "_not measured — make pr records its receipts here_",
            "$ pytest -q",
            "- ` `",
        ):
            self.assertNotIn(dummy, body)
        self.assertIsNone(re.search(r"Closes #(?!\d)", body), "dangling Closes #")
        self.assertIsNone(re.search(r"^(Blast radius|Rollback):\s*$", body, re.M))
        self.assertIsNone(re.search(r"^- [^\[\n][^\n]*:\s*$", body, re.M), "bare field label")
        for name in (REGION_FILES, REGION_INTENT, REGION_EVIDENCE, REGION_PROTECTED_PATHS):
            start, end = (f"<!-- {name}:START -->", f"<!-- {name}:END -->")
            self.assertEqual((body.count(start), body.count(end)), (1, 1), name)
        self.assertEqual(body.count("## Files touched"), 1)
        risk = re.findall(r"^- \[[xX]\] ", _section(body, "Risk"), re.M)
        self.assertEqual(len(risk), 1)

    def test_inventory_has_every_row_and_no_phantom(self) -> None:
        body = compose_pr_body(self._facts(), CANONICAL_TEMPLATE).body
        rows = [parse_row(line) for line in self.NAME_STATUS]
        self.assertEqual(check_inventory(body, rows), ([], []))
        # A path no own commit touched says so, not explained with some other
        # commit's subject.
        self.assertIn(f"- `README.md` — {NO_OWN_COMMIT}", body)
        self.assertIn("is the subject of the newest commit in this branch that touched it", body)

    def test_composed_body_passes_the_org_gates_and_is_deterministic(self) -> None:
        first = compose_pr_body(self._facts(), CANONICAL_TEMPLATE).body
        second = compose_pr_body(self._facts(), CANONICAL_TEMPLATE).body
        self.assertEqual(first, second)
        result = _run_org_validator("governance-pr.yml", first)
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["findings"], [])

    def test_closes_only_for_issues_a_commit_names(self) -> None:
        none = compose_pr_body(self._facts(), CANONICAL_TEMPLATE).body
        self.assertNotIn("Closes", _section(none, "Problem"))
        named = compose_pr_body(self._facts(issue_closes=[12, 40]), CANONICAL_TEMPLATE).body
        # GitHub closes only the issues that carry a keyword of their own.
        self.assertRegex(_section(named, "Problem"), r"(?m)^Closes #12, closes #40$")
        # The older template's bare line is filled or removed, never left.
        older = compose_pr_body(self._facts(), TEMPLATE).body
        self.assertIsNone(re.search(r"Closes #(?!\d)", older))
        self.assertIn("Closes #7", compose_pr_body(self._facts(issue_closes=[7]), TEMPLATE).body)
        for template in (TEMPLATE, None):
            body = compose_pr_body(self._facts(issue_closes=[12, 40]), template).body
            self.assertRegex(body, r"(?m)^Closes #12, closes #40$")

    def test_every_issue_a_commit_closes_is_read(self) -> None:
        cases = {
            "Closes #12, closes #40": [12, 40],
            "Closes #12, #40": [12, 40],
            "fixes #12,#40 , #7": [12, 40, 7],
            "Closes #12\nFixes #40\ncloses #12": [12, 40],
            "Closes #12, see #40": [12],
            "Closes #12. Related: #40": [12],
            "discloses #12": [],
            "Refs #12, #40": [],
            "Fixes other/repo#5": [],
            "Issue-Remediation-Cycle: Quantum-L9/app#187/cycle-1": [],
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(_issue_numbers(text), expected)

    def test_closes_ends_the_problem_text_whatever_was_substituted_before_it(self) -> None:
        """PR738-F2: a Summary placeholder ahead of Problem is replaced by text
        of another length; Closes must still land on its own line at the end
        of the Problem text, and no other line may be cut."""
        risk = "- [ ] Low — additive, reversible, no data or contract change"
        template = (
            "## Summary\n\n<!-- One-sentence description of what this PR does. -->\n\n"
            "## Problem\n\n" + ERROR_FENCE + "\n\n## Risk\n\n" + risk + "\n"
        )
        body = compose_pr_body(self._facts(issue_closes=[5]), template).body
        self.assertEqual(body.count("Closes #5"), 1)
        self.assertRegex(body, r"(?m)^Closes #5$")
        self.assertTrue(_section(body, "Problem").rstrip().endswith("\n\nCloses #5"), body)
        self.assertIn("The tool kept dropping rows on large inputs.\n\nCloses #5", body)
        self.assertRegex(body, r"(?m)^- \[ \] Low — additive, reversible, no data or contract")
        self.assertEqual(_section(body, "Summary").strip(), "chore: rework the tool (+1 more)")

    def test_type_of_change_is_always_measured(self) -> None:
        body = compose_pr_body(self._facts(), CANONICAL_TEMPLATE).body
        section = _section(body, "Type of Change")
        # chore: and test: are conventional types now: CI / governance, Refactor.
        self.assertIn("- [x] CI / governance change\n", section + "\n")
        self.assertIn("- [x] Refactor (no behavior change)\n", section + "\n")
        self.assertNotIn(TYPE_UNRESOLVED, section)
        # No conventional type at all: the paths decide, and the box says so.
        bare = compose_pr_body(self._facts(commits=["rework the tool"]), CANONICAL_TEMPLATE).body
        section = _section(bare, "Type of Change")
        self.assertIn(f"- [x] Feature / enhancement — {TYPE_INFERRED}", section)
        self.assertNotIn(TYPE_UNRESOLVED, section)
        docs = compose_pr_body(
            self._facts(commits=["update guide"], changed_files=["M\tdocs/guide.md"]),
            CANONICAL_TEMPLATE,
        ).body
        self.assertIn("- [x] Documentation", _section(docs, "Type of Change"))
        fixed = compose_pr_body(
            self._facts(commits=["fix(io)!: stop dropping rows"]), CANONICAL_TEMPLATE
        ).body
        section = _section(fixed, "Type of Change")
        self.assertIn("- [x] Bug fix", section)
        self.assertIn("- [x] Breaking change", section)
        self.assertIn(
            "Feature / enhancement — not indicated by this branch's commit types", section
        )

    def test_semantic_change_is_classified_from_the_diff(self) -> None:
        body = compose_pr_body(self._facts(), CANONICAL_TEMPLATE).body
        section = _section(body, "Semantic change").strip()
        self.assertTrue(section.startswith("- [x] N/A"), section)
        self.assertNotIn("Foundation / release candidate affected", section)
        changed = [*self.NAME_STATUS, "M\tsemantics/registry.yaml"]
        applicable = compose_pr_body(self._facts(changed_files=changed), CANONICAL_TEMPLATE).body
        section = _section(applicable, "Semantic change")
        self.assertIn("- [ ] N/A", section)
        self.assertIn("not applicable: this diff changes `semantics/registry.yaml`", section)
        # Measured, not left for an author: the change kind and the coordinates.
        self.assertIn(
            "Foundation / release candidate affected: measured: no release-record directory "
            "in this diff; the change is to canonical semantic source",
            section,
        )
        self.assertIn("Prior exact coordinate or source identity", section)
        self.assertIn("measured at the merge base: `semantics/registry.yaml` blob", section)
        self.assertIn("measured at this head: `semantics/registry.yaml` blob", section)
        self.assertNotIn(SEMANTIC_FIELD_UNRESOLVED, section)
        self.assertNotIn("[x]", section)

    def test_judgment_fields_are_composed_from_measurements(self) -> None:
        body = compose_pr_body(self._facts(), CANONICAL_TEMPLATE).body
        focus = _section(body, "Reviewer focus")
        self.assertNotIn(REVIEWER_UNRESOLVED, focus)
        self.assertIn(REVIEWER_MEASURED, focus)
        # Ranked from the diff: the deleted and renamed/copied paths are named.
        self.assertIn("- Deleted or renamed: `ops/dead.py`", focus)
        self.assertIn("`old/name.py -> new/name.py`", focus)
        risk = _section(body, "Risk")
        self.assertIn("_Risk tick measured from the diff:", risk)
        self.assertNotIn("change it if it is wrong", risk)
        # Rollback names what a revert restores, measured from the rows.
        self.assertIn(
            "Rollback: revert this PR; the revert restores 1 deleted path(s): `ops/dead.py`", risk
        )
        self.assertIn("measured: no migration path in this diff", risk)
        self.assertIn("Blast radius: 5 changed files (Files touched) in ", risk)

    def test_duplicate_region_template_is_rejected(self) -> None:
        doubled = (
            CANONICAL_TEMPLATE + "\n<!-- FILES-TOUCHED:START -->\nx\n<!-- FILES-TOUCHED:END -->\n"
        )
        self.assertIn("region FILES-TOUCHED is declared more than once", validate_template(doubled))
        self.assertEqual(validate_template(CANONICAL_TEMPLATE), [])


class EvidenceBindingTests(unittest.TestCase):
    """A receipt is evidence only for the tree it was written for."""

    def _gate(self, repo: _Repo, security: str) -> None:
        proc = subprocess.run(
            ["bash", str(REPO / "ops" / "scripts" / "run_pr_gate.sh"), "--print-state-digest"],
            cwd=repo.root,
            env={**repo.env, "WS": str(repo.root), "PR_BASE": "main"},
            capture_output=True,
            text=True,
            check=True,
        )
        paths, content, base = proc.stdout.strip().split(" ", 2)
        receipt = {
            "schema": "l9.pr_gate_receipt.v2",
            "paths_digest": paths,
            "content_digest": content,
            "pr_base": base,
            "security": security,
            "head_sha": repo.git("rev-parse", "HEAD").strip(),
            "passed_at": "2026-10-15T00:00:00Z",
        }
        (repo.root / ".l9" / "pr").mkdir(parents=True, exist_ok=True)
        (repo.root / ".l9" / "pr" / "gate-receipt.json").write_text(json.dumps(receipt))

    def _repo(self, tmp: str) -> _Repo:
        repo = _Repo(Path(tmp) / "r")
        repo.write(".gitignore", ".l9/\n")
        repo.write("a.py", "a\n")
        repo.commit("base")
        repo.git("checkout", "-q", "-b", "feat")
        repo.write("a.py", "b\n")
        repo.commit("fix: change a")
        return repo

    def _secrets_ticked(self, facts: MechanicalFacts) -> bool:
        body = compose_pr_body(facts, CANONICAL_TEMPLATE).body
        return "- [x] No secrets" in body and "- [x] `semgrep` clean" in body

    def test_bound_passing_receipt_ticks_security_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(tmp)
            self._gate(repo, "pass")
            facts = collect_mechanical(repo.root, pr_base="main")
        self.assertEqual(facts.gate_binding, "bound", facts.gate_binding_detail)
        self.assertTrue(self._secrets_ticked(facts))
        self.assertIn("BOUND (digest matches this tree", render_evidence(facts))

    def test_receipt_from_an_earlier_head_is_stale_and_proves_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(tmp)
            self._gate(repo, "pass")
            repo.write("a.py", "c\n")
            repo.commit("fix: change a again")
            facts = collect_mechanical(repo.root, pr_base="main")
        self.assertEqual(facts.gate_binding, "stale")
        self.assertFalse(self._secrets_ticked(facts))
        self.assertIn("STALE (", render_evidence(facts))

    def test_advisory_or_unrecorded_security_is_not_a_clean_scan(self) -> None:
        for security in ("advisory", "not_run", ""):
            with self.subTest(security=security), tempfile.TemporaryDirectory() as tmp:
                repo = self._repo(tmp)
                self._gate(repo, security)
                facts = collect_mechanical(repo.root, pr_base="main")
                self.assertEqual(facts.gate_binding, "bound")
                self.assertFalse(self._secrets_ticked(facts))

    def test_missing_receipt_is_explicitly_unmeasured(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            facts = collect_mechanical(self._repo(tmp).root, pr_base="main")
        self.assertEqual(facts.gate_binding, "")
        self.assertIn("gate-receipt.json absent", render_evidence(facts))
        self.assertFalse(self._secrets_ticked(facts))


class HumanBodyRefreshTests(unittest.TestCase):
    """A PR opened from the template in the web UI, then refreshed by the
    governance-pr workflow: inventory filled, nothing claimed."""

    def test_remote_refresh_of_a_template_body_claims_no_evidence(self) -> None:
        human = CANONICAL_TEMPLATE.replace(REVIEWER_PLACEHOLDER, "Look at the parser.")
        # No validator on the runner: the range is unmeasured, and says so.
        facts = _facts(["M\tops/a.py"], head="c" * 40, additive_only_measured=False)
        body, status = refresh_body(human, facts, remote=True)
        self.assertEqual(status, "updated")
        evidence = region_content(body, REGION_EVIDENCE) or ""
        self.assertIn("UNVERIFIED: no make pr receipt was recorded", evidence)
        self.assertNotIn("STALE", evidence)
        self.assertNotIn("_not measured — make pr records", evidence)
        self.assertEqual(region_content(body, REGION_PROTECTED_PATHS), PROTECTED_REMOTE_UNMEASURED)
        self.assertIn("- `ops/a.py` — feat: first", body)
        self.assertIn("Look at the parser.", body)
        again, status = refresh_body(body, facts, remote=True)
        self.assertEqual((again, status), (body, "unchanged"))
        # Measured by the repository's own validator: the list is a fact, and
        # the untouched template boxes below it claim nothing.
        measured = _facts(["M\tAGENTS.md"], head="c" * 40, additive_only_paths=["AGENTS.md"])
        body, _ = refresh_body(human, measured, remote=True)
        self.assertEqual(region_content(body, REGION_PROTECTED_PATHS), "- `AGENTS.md`")
        self.assertNotIn("[x] **", body)
        self.assertIn("<!-- What cannot be done in a non-root path. Composer fills. -->", body)


#: ``git diff -M -C --name-status main...head`` of Quantum-L9/l9-graphiti-memory
#: PR #99 (head 89714d3): the change that retired that repository's file
#: inventory and re-bound the hosted Memory Dependency. It rewrote the
#: authoritative ProductTopology, the derived ProductManifest and the release
#: binding, and the composer ticked "Semantic change N/A" for it because no
#: path started with semantics/ or docs/semantic-foundation/ (F1).
MEMORY_PR_99_NAME_STATUS = [
    "M\t.github/workflows/ci.yml",
    "M\t.github/workflows/publish.yml",
    "M\tALIGNMENT.md",
    "M\tARCHITECTURE.md",
    "M\tMANIFEST.in",
    "D\tMANIFEST.md",
    "M\tMIGRATION.md",
    "M\tQUICKSTART.md",
    "M\tREADME.md",
    "M\tRUNBOOK.md",
    "M\tSECURITY.md",
    "M\tVALIDATION.md",
    "M\tclients/typescript/README.md",
    "M\tclients/typescript/package-lock.json",
    "M\tclients/typescript/package.json",
    "M\tclients/typescript/src/index.ts",
    "M\tclients/typescript/tests/client.test.ts",
    "M\tconfig/memory.yaml.example",
    "M\tdeployment/generated-data/activation-runbook.md",
    "M\tdocs/COMPATIBILITY_MATRIX.md",
    "M\tdocs/CURSOR_INSTANTIATION.md",
    "M\tdocs/META_SCHEMA_REFERENCE.md",
    "A\tdocs/REMOTE_MCP_CONTRACT.md",
    "M\tdocs/activation/CURSOR_FULL_ACTIVATION_PLAYBOOK.md",
    "M\tdocs/adr/ADR-022-release-publishing-and-rollback.md",
    "M\tdocs/adr/ADR-038-sdk-mcp-cli-and-http-surface.md",
    "M\tdocs/adr/ADR-062-l9-meta-and-file-provenance.md",
    "M\tdocs/adr/ADR-064-cursor-client-instantiation-and-proof-boundary.md",
    "M\tdocs/adr/ADR-082-consumer-control-plane-transport-parity.md",
    "M\tdocs/adr/ADR-083-server-side-local-authorization-and-one-class-vocabulary.md",
    "M\tdocs/adr/ADR-094-product-topology-and-release-governance.md",
    "A\tdocs/adr/ADR-098-remote-mcp-transport-and-signed-agent-http-identity.md",
    "A\tdocs/adr/ADR-099-retire-repository-inventory-and-l9-meta-enforcement.md",
    "M\tdocs/adr/README.md",
    "D\tmanifest.json",
    "M\tproduct-topology.yaml",
    "M\tpyproject.toml",
    "M\trelease-work/product-manifest.json",
    "M\trelease-work/product-release-binding.yaml",
    "M\tscripts/preflight.sh",
    "M\tscripts/validate_release.sh",
    "M\tsrc/l9_graphite_memory/adapters/postgres_store.py",
    "M\tsrc/l9_graphite_memory/authz/authenticator.py",
    "A\tsrc/l9_graphite_memory/authz/remote_agent.py",
    "M\tsrc/l9_graphite_memory/authz/signed_assertion.py",
    "M\tsrc/l9_graphite_memory/config/loader.py",
    "M\tsrc/l9_graphite_memory/config/models.py",
    "M\tsrc/l9_graphite_memory/contracts/capabilities.py",
    "M\tsrc/l9_graphite_memory/resources/repository_corpus.receipt.yaml",
    "M\tsrc/l9_graphite_memory/resources/repository_corpus.yaml",
    "M\tsrc/l9_graphite_memory/server.py",
    "M\tsrc/l9_graphite_memory/version.py",
    "M\ttests/conformance/test_shared_canonical_store.py",
    "A\ttests/integration/remote_mcp_harness.py",
    "M\ttests/integration/test_installed_wheel_lifecycle.py",
    "A\ttests/integration/test_remote_mcp_http.py",
    "A\ttests/integration/test_remote_mcp_postgres_multiprocess.py",
    "M\ttests/regression/test_cursor_instantiation_assurance.py",
    "D\ttests/regression/test_l9_meta_assurance.py",
    "A\ttests/regression/test_manifest_retirement.py",
]


class SemanticClassificationTests(unittest.TestCase):
    """F1: an authoritative product artifact in the diff is a semantic change."""

    def _semantic(self, changed: list[str], **extra: object) -> str:
        body = compose_pr_body(_facts(changed, **extra), CANONICAL_TEMPLATE).body
        return _section(body, "Semantic change")

    def test_memory_pr_99_changed_files_are_a_semantic_change(self) -> None:
        facts = _facts(MEMORY_PR_99_NAME_STATUS, commits=["feat(release)!: retire the inventory"])
        result = compose_pr_body(facts, CANONICAL_TEMPLATE)
        section = _section(result.body, "Semantic change")
        self.assertNotIn(SEMANTIC_NA, result.body)
        self.assertIn("- [ ] N/A", section)
        self.assertNotIn("[x]", section)
        for path, kind in (
            ("product-topology.yaml", "ProductTopology"),
            ("release-work/product-manifest.json", "ProductManifest"),
            ("release-work/product-release-binding.yaml", "product release binding"),
        ):
            self.assertIn(f"`{path}` ({kind})", section)
        self.assertEqual(
            semantic_paths(facts),
            [
                "product-topology.yaml",
                "release-work/product-manifest.json",
                "release-work/product-release-binding.yaml",
            ],
        )
        # Every field carries a measurement — the change kinds and the blob
        # coordinates at both ends — never a fabricated revalidation or admission.
        self.assertIn(
            "Foundation / release candidate affected: measured: no release-record directory",
            section,
        )
        self.assertIn("Prior exact coordinate or source identity", section)
        self.assertIn("measured at the merge base: `product-topology.yaml` blob", section)
        self.assertNotIn(SEMANTIC_FIELD_UNRESOLVED, section)
        self.assertNotIn(UNMEASURED, section)
        self.assertEqual(result.fields["semantic_change"]["status"], COMPLETION_DERIVED)
        self.assertEqual(result.needs_completion, [])
        # The composed body still passes the org gate: the classification is a
        # reason on the N/A box, not a bare unchecked line.
        self.assertEqual(_run_org_validator("governance-pr.yml", result.body)["failures"], [])

    def test_each_authoritative_artifact_alone_is_applicable(self) -> None:
        for path in (
            "product-topology.yaml",
            "release-work/product-manifest.json",
            "release-work/product-release-binding.yaml",
            "semantics/contracts.yaml",
            "docs/semantic-foundation/v3.21.0/HASHES.sha256",
        ):
            with self.subTest(path=path):
                section = self._semantic(["M\tREADME.md", f"M\t{path}"])
                self.assertNotIn(SEMANTIC_NA, section)
                self.assertIn(f"`{path}`", section)
                self.assertNotIn("[x]", section)

    def test_unrelated_paths_keep_the_precise_na(self) -> None:
        # Documentation, other YAML/JSON, a scaffold, a sibling directory and a
        # basename match elsewhere are not the authoritative artifact.
        unrelated = [
            "M\tREADME.md",
            "M\tdocs/adr/ADR-094-product-topology-and-release-governance.md",
            "M\tconfig/memory.yaml.example",
            "M\tclients/typescript/package.json",
            "M\ttemplates/semantic-authoring/product-topology.yaml",
            "M\trelease-work/handoffs/latest.md",
            "A\tproduct-topology.yaml.bak",
            "M\tsrc/pkg/product-topology.yaml",
            "M\tsemantics-notes/draft.yaml",
            "M\tdocs/semantic-foundation.md",
        ]
        section = self._semantic(unrelated).strip()
        self.assertEqual(section, SEMANTIC_NA)
        result = compose_pr_body(_facts(unrelated), CANONICAL_TEMPLATE)
        self.assertEqual(result.fields["semantic_change"]["status"], COMPLETION_NOT_APPLICABLE)
        self.assertFalse(any(e.startswith("semantic_change:") for e in result.needs_completion))

    def test_rename_counts_both_endpoints(self) -> None:
        moved_out = self._semantic(["R100\tproduct-topology.yaml\tarchive/product-topology.yaml"])
        self.assertNotIn(SEMANTIC_NA, moved_out)
        self.assertIn("`product-topology.yaml` (ProductTopology)", moved_out)
        moved_in = self._semantic(["R090\tdrafts/topology.yaml\tproduct-topology.yaml"])
        self.assertNotIn(SEMANTIC_NA, moved_in)
        self.assertIn("`product-topology.yaml` (ProductTopology)", moved_in)
        unrelated = self._semantic(["R100\told/name.py\tnew/name.py"]).strip()
        self.assertEqual(unrelated, SEMANTIC_NA)

    def test_foundation_version_and_every_field_are_measured(self) -> None:
        section = self._semantic(
            [
                "M\tdocs/semantic-foundation/v3.21.0/RELEASE_VALIDATION.md",
                "A\tdocs/semantic-foundation/v3.22.0/HASHES.sha256",
                "M\tsemantics/product_kinds.yaml",
            ]
        )
        self.assertIn(
            "Foundation / release candidate affected: measured in this diff: "
            "`docs/semantic-foundation/v3.21.0/`, `docs/semantic-foundation/v3.22.0/`",
            section,
        )
        self.assertIn("New exact coordinate (when applicable): measured at this head:", section)
        self.assertIn(
            "measured: release-record files in this diff: "
            "`docs/semantic-foundation/v3.21.0/RELEASE_VALIDATION.md`",
            section,
        )
        # Claims stay unticked, each with what was measured; none is left blank.
        for claim in ("revalidated", "result pasted", "updated when canonical", "checked ("):
            line = next(ln for ln in section.splitlines() if claim in ln)
            self.assertTrue(line.startswith("- [ ] "), line)
            self.assertIn(" — measured: ", line)
        self.assertNotIn(SEMANTIC_FIELD_UNRESOLVED, section)

    def test_stacked_pr_classifies_its_own_range_only(self) -> None:
        """The parent of a stack touched the ProductTopology; the child did not.

        The child's diff is against the parent, so the artifact is not in it
        and the child's body says N/A; a child that touches it is applicable.
        """
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp))
            repo.write("product-topology.yaml", "schema: l9.product-topology/v1\n")
            repo.write("src/a.py", "a\n")
            repo.commit("base")
            repo.git("checkout", "-q", "-b", "parent")
            repo.write("product-topology.yaml", "schema: l9.product-topology/v1\nkind: node\n")
            repo.commit("feat(topology): declare the kind")
            repo.git("checkout", "-q", "-b", "child")
            repo.write("src/a.py", "a2\n")
            repo.commit("fix: child work")
            repo.git("update-ref", "refs/remotes/origin/main", "main")
            repo.git("update-ref", "refs/remotes/origin/parent", "parent")
            child = collect_mechanical(repo.root, pr_base="origin/parent")
            repo.write(
                "product-topology.yaml", "schema: l9.product-topology/v1\nkind: dependency\n"
            )
            repo.commit("fix(topology): the child re-binds the kind")
            touching = collect_mechanical(repo.root, pr_base="origin/parent")
            whole = collect_mechanical(repo.root, pr_base="origin/main")
        self.assertEqual(semantic_paths(child), [])
        self.assertEqual(
            _section(compose_pr_body(child, CANONICAL_TEMPLATE).body, "Semantic change").strip(),
            SEMANTIC_NA,
        )
        self.assertEqual(semantic_paths(touching), ["product-topology.yaml"])
        self.assertEqual(semantic_paths(whole), ["product-topology.yaml"])


class ProtectedRootRemoteRefreshTests(unittest.TestCase):
    """F3: a head that moved without make pr keeps no protected-root claim as
    current verified truth; the remote refresh remeasures or withdraws."""

    OLD = "a" * 40
    NEW = "b" * 40

    def _composed(self, paths: list[str], **extra: object) -> str:
        changed = [f"M\t{p}" for p in paths] or ["M\tops/a.py"]
        facts = _facts(changed, additive_only_paths=paths, head=self.OLD, **extra)
        return compose_pr_body(facts, CANONICAL_TEMPLATE).body

    def _pushed(self, paths: list[str], **extra: object) -> MechanicalFacts:
        changed = [f"M\t{p}" for p in paths] or ["M\tops/a.py"]
        return _facts(changed, additive_only_paths=paths, head=self.NEW, **extra)

    def _edit_mode_lines(self, body: str) -> list[str]:
        section = _section(body, "Protected-root")
        return [
            ln
            for ln in section.splitlines()
            if "**Append-only**" in ln or "**Justified rewrite**" in ln
        ]

    def test_previous_na_followed_by_a_protected_root_change(self) -> None:
        composed = self._composed([])
        self.assertIn("N/A — no additive_only root files in this diff.", composed)
        body, status = refresh_body(composed, self._pushed(["AGENTS.md"]), remote=True)
        self.assertEqual(status, "updated")
        region = region_content(body, REGION_PROTECTED_PATHS) or ""
        self.assertTrue(
            region.startswith("- `AGENTS.md`\n" + PROTECTED_REMOTE_NOTICE_PREFIX + self.NEW), region
        )
        self.assertIn(f"composed by make pr at {self.OLD}", region)
        self.assertIn("no ALLOW-ROOT-DELETION marker for these paths", region)
        self.assertNotIn("N/A — no additive_only root files", region)
        self.assertIn(PROTECTED_STAMP, body)
        for line in self._edit_mode_lines(body):
            self.assertTrue(line.startswith("- [ ] "), line)
            self.assertIn(EDIT_MODE_STALE_PREFIX, line)
            self.assertNotIn("n/a — not this change", line)
        # The old Why/Proof text is left as written, named unverified above.
        self.assertIn("N/A — no additive_only root files in this diff.", body)
        again, status = refresh_body(body, self._pushed(["AGENTS.md"]), remote=True)
        self.assertEqual((again, status), (body, "unchanged"))
        # The next make pr at the new head measures and recomposes the section.
        local, _ = refresh_body(
            body, self._pushed(["AGENTS.md"]), template=lambda: CANONICAL_TEMPLATE
        )
        self.assertEqual(region_content(local, REGION_PROTECTED_PATHS), "- `AGENTS.md`")
        self.assertIn("- [x] **Append-only**", _section(local, "Protected-root"))
        self.assertNotIn(EDIT_MODE_STALE_PREFIX, local)

    def test_previous_declaration_followed_by_removal_of_that_change(self) -> None:
        composed = self._composed(["AGENTS.md"])
        self.assertIn("- [x] **Append-only**", composed)
        body, _ = refresh_body(composed, self._pushed([]), remote=True)
        region = region_content(body, REGION_PROTECTED_PATHS) or ""
        self.assertTrue(
            region.startswith(
                "- N/A — no additive_only root files\n" + PROTECTED_REMOTE_NOTICE_PREFIX
            ),
            region,
        )
        self.assertIn("no additive_only root file in this diff", region)
        self.assertNotIn("[x] **", _section(body, "Protected-root"))
        self.assertTrue(all(EDIT_MODE_STALE_PREFIX in ln for ln in self._edit_mode_lines(body)))

    def test_append_only_becoming_a_justified_rewrite(self) -> None:
        composed = self._composed(["AGENTS.md"])
        marked = self._pushed(["AGENTS.md"], deletion_markers={"AGENTS.md": "fold stale pointer"})
        body, _ = refresh_body(composed, marked, remote=True)
        region = region_content(body, REGION_PROTECTED_PATHS) or ""
        self.assertIn("ALLOW-ROOT-DELETION marker in this branch's commits for `AGENTS.md`", region)
        section = _section(body, "Protected-root")
        self.assertNotIn("- [x] **Append-only**", section)
        # Not ticked either: a remote refresh verifies no edit mode.
        self.assertNotIn("- [x] **Justified rewrite**", section)
        self.assertTrue(all(EDIT_MODE_STALE_PREFIX in ln for ln in self._edit_mode_lines(body)))

    def test_unmeasured_remote_refresh_never_produces_a_verified_claim(self) -> None:
        composed = self._composed(["AGENTS.md"])
        unmeasured = _facts(["M\tAGENTS.md"], head=self.NEW, additive_only_measured=False)
        body, _ = refresh_body(composed, unmeasured, remote=True)
        region = region_content(body, REGION_PROTECTED_PATHS) or ""
        self.assertTrue(region.startswith(PROTECTED_REMOTE_UNMEASURED), region)
        self.assertIn(f"composed at {self.OLD} are unverified for {self.NEW}", region)
        self.assertNotIn("`AGENTS.md`", region)
        self.assertNotIn("[x] **", _section(body, "Protected-root"))
        again, status = refresh_body(body, unmeasured, remote=True)
        self.assertEqual((again, status), (body, "unchanged"))
        # The head make pr composed at, unmeasured: nothing moved, nothing withdrawn.
        same = _facts(["M\tAGENTS.md"], head=self.OLD, additive_only_measured=False)
        kept, _ = refresh_body(composed, same, remote=True)
        self.assertEqual(_section(kept, "Protected-root"), _section(composed, "Protected-root"))

    def test_unchanged_set_is_left_untouched_and_is_idempotent(self) -> None:
        composed = self._composed(["AGENTS.md"])
        body, status = refresh_body(composed, self._pushed(["AGENTS.md"]), remote=True)
        # Evidence moved (STALE for the new head); the protected-root section did not.
        self.assertEqual(status, "updated")
        self.assertEqual(_section(body, "Protected-root"), _section(composed, "Protected-root"))
        self.assertIn("- [x] **Append-only**", body)
        again, status = refresh_body(body, self._pushed(["AGENTS.md"]), remote=True)
        self.assertEqual((again, status), (body, "unchanged"))
        none = self._composed([])
        body, _ = refresh_body(none, self._pushed([]), remote=True)
        self.assertEqual(_section(body, "Protected-root"), _section(none, "Protected-root"))

    def test_human_written_justification_survives_refresh(self) -> None:
        composed = self._composed(["AGENTS.md"])
        prose = "Reviewer: only AGENTS.md can carry this pointer; see CANONICAL_LAW §6."
        why = _section(composed, "Protected-root").split("### Why a root file")[1].split("###")[0]
        edited = composed.replace(why.strip(), prose)
        self.assertIn(prose, edited)
        unchanged, _ = refresh_body(edited, self._pushed(["AGENTS.md"]), remote=True)
        self.assertIn(prose, unchanged)
        withdrawn, _ = refresh_body(edited, self._pushed([]), remote=True)
        self.assertIn(prose, withdrawn)
        self.assertIn(PROTECTED_REMOTE_NOTICE_PREFIX, withdrawn)
        marked = self._pushed(["AGENTS.md"], deletion_markers={"AGENTS.md": "fold"})
        rewritten, _ = refresh_body(edited, marked, remote=True)
        self.assertIn(prose, rewritten)

    def test_cli_remote_refresh_measures_with_the_repositorys_own_validator(self) -> None:
        validator = REPO / "ops" / "scripts" / "validate_root_file_protection.py"
        config = {
            "schema_version": "1.1.0",
            "protected_files": [
                {"path": "AGENTS.md", "tier": "canonical", "rule": "additive_only"}
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp) / "repo")
            repo.write(".gitignore", ".l9/\n")
            repo.write("AGENTS.md", "# Agents\n")
            repo.write("ops/config/root-file-protection.json", json.dumps(config))
            (repo.root / "ops" / "scripts").mkdir(parents=True)
            shutil.copy(validator, repo.root / "ops" / "scripts" / validator.name)
            repo.write("src/a.py", "a\n")
            repo.commit("base")
            base = repo.git("rev-parse", "HEAD").strip()
            repo.git("checkout", "-q", "-b", "feat")
            repo.write("src/a.py", "b\n")
            repo.commit("fix: change a")
            # No policy -> measured empty; policy without validator -> unmeasured.
            self.assertEqual(measure_additive_only(Path(tmp), base), ([], True))
            self.assertEqual(measure_additive_only(repo.root, base), ([], True))
            first = compose_pr_body(
                collect_mechanical(repo.root, pr_base=base), CANONICAL_TEMPLATE
            ).body
            self.assertIn("- N/A — no additive_only root files", first)
            repo.write("AGENTS.md", "# Agents\n\nAppended line.\n")
            repo.commit("docs: append to AGENTS.md from another client")
            self.assertEqual(measure_additive_only(repo.root, base), (["AGENTS.md"], True))
            body_file = Path(tmp) / "body.md"
            body_file.write_text(first, encoding="utf-8")
            status = Path(tmp) / "status.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(COMPOSER),
                    "--workspace",
                    str(repo.root),
                    "--pr-base",
                    base,
                    "--refresh-body",
                    str(body_file),
                    "--remote",
                    "--status-file",
                    str(status),
                ],
                capture_output=True,
                text=True,
                check=False,
                env=repo.env,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(status.read_text())["status"], "updated")
            region = region_content(proc.stdout, REGION_PROTECTED_PATHS) or ""
            self.assertTrue(
                region.startswith("- `AGENTS.md`\n" + PROTECTED_REMOTE_NOTICE_PREFIX), region
            )
            self.assertNotIn("[x] **", _section(proc.stdout, "Protected-root"))
            # The validator gone (policy kept): the same push is unmeasured, not "none".
            (repo.root / "ops" / "scripts" / validator.name).unlink()
            self.assertEqual(measure_additive_only(repo.root, base), ([], False))
            proc = subprocess.run(
                [
                    sys.executable,
                    str(COMPOSER),
                    "--workspace",
                    str(repo.root),
                    "--pr-base",
                    base,
                    "--refresh-body",
                    str(body_file),
                    "--remote",
                ],
                capture_output=True,
                text=True,
                check=False,
                env=repo.env,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn(PROTECTED_REMOTE_UNMEASURED, proc.stdout)
            self.assertNotIn(
                "`AGENTS.md`", region_content(proc.stdout, REGION_PROTECTED_PATHS) or ""
            )


class CompletionHandoffTests(unittest.TestCase):
    """Every field is composed: the handoff reports each as verified, derived
    (composed from measurements), not applicable or unverified, and never as
    left for an author — ``needs_completion`` is always empty."""

    COMPLETE_TEMPLATE = TEMPLATE.replace(
        "## Reviewer focus\n\n" + REVIEWER_PLACEHOLDER + "\n\n", ""
    )

    def _complete_facts(self, **extra: object) -> MechanicalFacts:
        base: dict[str, object] = {
            "commits": ["fix(io): stop dropping rows"],
            "commit_bodies": ["Large inputs lost rows past the buffer boundary."],
            "changed_files": ["M\tops/a.py"],
            "path_subjects": {"ops/a.py": "fix(io): stop dropping rows"},
            "head": "a" * 40,
        }
        base.update(extra)
        return MechanicalFacts(**base)  # type: ignore[arg-type]

    def test_genuinely_complete_content_needs_nothing(self) -> None:
        self.assertNotIn("Reviewer focus", self.COMPLETE_TEMPLATE)
        result = compose_pr_body(self._complete_facts(), self.COMPLETE_TEMPLATE)
        self.assertEqual(result.needs_completion, [])
        self.assertEqual(result.fields["problem"]["status"], COMPLETION_VERIFIED)
        self.assertEqual(result.fields["type_of_change"]["status"], COMPLETION_VERIFIED)
        self.assertIn("Bug fix", result.fields["type_of_change"]["detail"])
        self.assertEqual(result.fields["protected_root"]["status"], COMPLETION_NOT_APPLICABLE)
        # Unverified is reported, never promoted to done; the risk tick is
        # derived from the diff, not verified.
        self.assertEqual(result.fields["risk"]["status"], COMPLETION_DERIVED)
        for name in ("gate_receipt", "l4_receipt", "security_gates"):
            self.assertEqual(result.fields[name]["status"], COMPLETION_UNVERIFIED, name)
        self.assertNotIn("semantic_change", result.fields)  # the older template has no section

    def test_every_judgment_field_is_composed_not_left(self) -> None:
        cases = {
            "reviewer_focus": (
                self._complete_facts(),
                TEMPLATE,
                REVIEWER_MEASURED,
                REVIEWER_UNRESOLVED,
            ),
            "type_of_change": (
                self._complete_facts(commits=["stop dropping rows"]),
                self.COMPLETE_TEMPLATE,
                TYPE_INFERRED,
                TYPE_UNRESOLVED,
            ),
            "problem": (
                self._complete_facts(commit_bodies=[""]),
                self.COMPLETE_TEMPLATE,
                THIN_PROBLEM_NOTE,
                LEGACY_THIN_PROBLEM_NOTE,
            ),
            "semantic_change": (
                self._complete_facts(changed_files=["M\tproduct-topology.yaml"]),
                CANONICAL_TEMPLATE,
                "measured at this head: `product-topology.yaml` blob",
                SEMANTIC_FIELD_UNRESOLVED,
            ),
        }
        for name, (facts, template, composed, retired) in cases.items():
            with self.subTest(field=name):
                result = compose_pr_body(facts, template)
                self.assertIn(composed, result.body)
                self.assertNotIn(retired, result.body)
                self.assertEqual(result.fields[name]["status"], COMPLETION_DERIVED)
                self.assertEqual(result.needs_completion, [])

    def test_empty_own_range_composes_problem_from_the_diff(self) -> None:
        """PR738-F3: with no own commit there is no subject to verify; the
        Problem is composed from the measured diff and reported as derived."""
        empty = self._complete_facts(commits=[], commit_bodies=[], path_subjects={})
        result = compose_pr_body(empty, CANONICAL_TEMPLATE)
        problem = _section(result.body, "Problem")
        self.assertIn(NO_SUBJECT, problem)
        self.assertIn("Measured: 1 path(s) — 1 modified — in `ops/`", problem)
        self.assertEqual(result.fields["problem"]["status"], COMPLETION_DERIVED)
        self.assertEqual(result.needs_completion, [])

    def test_verified_evidence_is_only_a_bound_receipt(self) -> None:
        bound = self._complete_facts(
            gate_receipt={
                "schema": "l9.pr_gate_receipt.v2",
                "content_digest": "d",
                "security": "pass",
            },
            gate_binding="bound",
            gate_binding_detail="digest matches this tree",
            l4_receipt={"phase": "release_authorized", "tree_digest": "t"},
            l4_binding="stale",
            l4_binding_detail="authorized tree t, this worktree is u",
        )
        result = compose_pr_body(bound, CANONICAL_TEMPLATE)
        self.assertEqual(result.fields["gate_receipt"]["status"], COMPLETION_VERIFIED)
        self.assertEqual(result.fields["security_gates"]["status"], COMPLETION_VERIFIED)
        self.assertIn("- [x] No secrets", result.body)
        self.assertEqual(result.fields["l4_receipt"]["status"], COMPLETION_UNVERIFIED)
        self.assertIn("STALE (authorized tree t", result.body)
        unmeasured = self._complete_facts(additive_only_measured=False)
        self.assertEqual(
            compose_pr_body(unmeasured, CANONICAL_TEMPLATE).fields["protected_root"]["status"],
            COMPLETION_UNVERIFIED,
        )

    def test_json_handoff_and_markdown_tell_one_truth(self) -> None:
        facts = self._complete_facts(
            commits=["retire the inventory"],
            commit_bodies=[""],
            changed_files=MEMORY_PR_99_NAME_STATUS,
        )
        result = compose_pr_body(facts, CANONICAL_TEMPLATE)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pr-body-completion.json"
            write_handoff(path, result=result, facts=facts, pr_number=99)
            doc = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], SCHEMA)
        self.assertEqual(doc["needs_completion"], result.needs_completion)
        self.assertEqual(doc["needs_completion"], [])
        markers = {
            "problem": THIN_PROBLEM_NOTE,
            "reviewer_focus": REVIEWER_MEASURED,
            "semantic_change": "measured at the merge base:",
            "type_of_change": TYPE_INFERRED,
        }
        for name, marker in markers.items():
            self.assertEqual(doc["fields"][name]["status"], COMPLETION_DERIVED)
            self.assertIn(marker, result.body)
        for retired in (REVIEWER_UNRESOLVED, SEMANTIC_FIELD_UNRESOLVED, TYPE_UNRESOLVED):
            self.assertNotIn(retired, result.body)
        self.assertTrue(doc["thin_problem"])
        self.assertNotIn(
            COMPLETION_VERIFIED,
            {
                doc["fields"][n]["status"]
                for n in ("gate_receipt", "l4_receipt", "security_gates", "risk")
            },
        )


class AuthorIntentTests(unittest.TestCase):
    """The author's prose has a sanctioned input: .l9/pr/pr-intent.json, bound to HEAD.

    The composer's only prose sources were commit subjects and the oldest
    commit's first body paragraph. A 24-commit contract branch therefore opened
    titled with its first commit, with that commit's message as Problem and
    Reviewer focus unresolved, and the agent had to PATCH both over REST (EIE
    PR #259 governance handoff). Re-running make pr could not fix it: refresh
    never touches those sections.
    """

    HEAD = "c" * 40
    INTENT = {
        "schema": "l9.pr_intent.v1",
        "head": HEAD,
        "title": "EIE C1: developer gates, convergence correctness, side-effect foundations",
        "problem": "Thirteen audited work units were broken at baseline; see the contract.",
        "reviewer_focus": "Look hardest at the side-effect key precedence in WU-01.",
    }

    def _intent(self, doc: dict[str, object] | None = None, head: str | None = None):  # noqa: ANN202
        from compose_pr_body import load_intent

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pr-intent.json"
            path.write_text(json.dumps(doc or self.INTENT), encoding="utf-8")
            return load_intent(path, head or self.HEAD)

    def test_intent_supplies_title_problem_and_reviewer_focus(self) -> None:
        intent = self._intent()
        self.assertIsNotNone(intent)
        facts = _facts(["M\tops/a.py"], head=self.HEAD, intent=intent)
        self.assertEqual(range_title(facts), self.INTENT["title"])
        result = compose_pr_body(facts, CANONICAL_TEMPLATE)
        self.assertIn(self.INTENT["problem"], _section(result.body, "Problem"))
        focus = _section(result.body, "Reviewer focus")
        self.assertIn(self.INTENT["reviewer_focus"], focus)
        self.assertNotIn(REVIEWER_UNRESOLVED, focus)
        self.assertNotIn("problem", result.needs_completion)
        self.assertNotIn("reviewer_focus", result.needs_completion)
        self.assertIn("pr-intent", result.fields["problem"]["detail"])
        self.assertIn("pr-intent", result.fields["reviewer_focus"]["detail"])

    def test_intent_for_another_head_is_ignored(self) -> None:
        self.assertIsNone(self._intent(head="d" * 40))

    def test_intent_head_may_be_an_abbreviation_of_head(self) -> None:
        self.assertIsNotNone(self._intent({**self.INTENT, "head": self.HEAD[:12]}))

    def test_intent_with_the_wrong_schema_is_ignored(self) -> None:
        self.assertIsNone(self._intent({**self.INTENT, "schema": "something-else"}))

    def test_partial_intent_keeps_the_composer_floor_for_the_rest(self) -> None:
        intent = self._intent({"schema": "l9.pr_intent.v1", "head": self.HEAD, "title": "T"})
        facts = _facts(["M\tops/a.py"], head=self.HEAD, intent=intent)
        self.assertEqual(range_title(facts), "T")
        result = compose_pr_body(facts, CANONICAL_TEMPLATE)
        # No intent Reviewer focus: the composer's measured floor, never a blank.
        self.assertIn(REVIEWER_MEASURED, _section(result.body, "Reviewer focus"))
        self.assertEqual(result.fields["reviewer_focus"]["status"], COMPLETION_DERIVED)
        self.assertIn("Why the work started.", _section(result.body, "Problem"))

    def test_refresh_replaces_only_the_composers_own_text(self) -> None:
        thin = _facts(["M\tops/a.py"], commit_bodies=["", ""], head="b" * 40)
        opened = compose_pr_body(thin, CANONICAL_TEMPLATE).body
        self.assertIn(THIN_PROBLEM_NOTE, opened)
        self.assertIn(REVIEWER_MEASURED, opened)
        intent = self._intent()
        later = _facts(["M\tops/a.py"], commit_bodies=["", ""], head=self.HEAD, intent=intent)
        body, status = refresh_body(opened, later)
        self.assertEqual(status, "updated")
        self.assertNotIn(THIN_PROBLEM_NOTE, body)
        # The composer's ranked region gives way to the author's focus.
        self.assertNotIn(REVIEWER_MEASURED, body)
        self.assertNotIn("REVIEWER-FOCUS:START", body)
        self.assertIn(self.INTENT["problem"], _section(body, "Problem"))
        self.assertIn(self.INTENT["reviewer_focus"], _section(body, "Reviewer focus"))

    def test_refresh_never_overwrites_text_a_person_wrote(self) -> None:
        opened = compose_pr_body(_facts(["M\tops/a.py"], head="b" * 40), CANONICAL_TEMPLATE).body
        start = opened.index("<!-- REVIEWER-FOCUS:START -->")
        end = opened.index("<!-- REVIEWER-FOCUS:END -->") + len("<!-- REVIEWER-FOCUS:END -->")
        # A person replaced the composer's region with their own focus: it is
        # theirs now, and a later intent does not overwrite it.
        reviewed = opened[:start] + "Reviewer wrote this." + opened[end:]
        later = _facts(["M\tops/a.py"], head=self.HEAD, intent=self._intent())
        body, _ = refresh_body(reviewed, later)
        self.assertIn("Reviewer wrote this.", body)
        self.assertNotIn(self.INTENT["reviewer_focus"], body)
        # Text a person writes beside the region also survives the intent swap.
        beside = opened.replace(
            "<!-- REVIEWER-FOCUS:END -->", "<!-- REVIEWER-FOCUS:END -->\n\nAlso check the retries."
        )
        body, _ = refresh_body(beside, later)
        self.assertIn("Also check the retries.", body)

    def test_refresh_replaces_a_commit_derived_problem_on_a_grown_branch(self) -> None:
        """PR #798 itself: opened with no intent, its Problem was the oldest commit's
        message with "(+5 more commits below)". That text is the composer's, not a
        person's, so a later intent replaces it even though the count has moved."""
        opened = compose_pr_body(_facts(["M\tops/a.py"], head="b" * 40), CANONICAL_TEMPLATE).body
        self.assertIn("feat: first (+1 more commit below)", _section(opened, "Problem"))
        later = _facts(
            ["M\tops/a.py"],
            commits=["feat: first", "feat: second", "feat: third"],
            commit_bodies=["Why the work started.", "", ""],
            head=self.HEAD,
            intent=self._intent(),
        )
        body, status = refresh_body(opened, later)
        self.assertEqual(status, "updated")
        problem = _section(body, "Problem")
        self.assertIn(self.INTENT["problem"], problem)
        self.assertNotIn("Why the work started.", problem)
        self.assertNotIn("more commit", problem)

    def test_refresh_keeps_a_problem_a_person_edited(self) -> None:
        opened = compose_pr_body(_facts(["M\tops/a.py"], head="b" * 40), CANONICAL_TEMPLATE).body
        edited = opened.replace("Why the work started.", "A person explained it better.")
        later = _facts(["M\tops/a.py"], head=self.HEAD, intent=self._intent())
        body, _ = refresh_body(edited, later)
        self.assertIn("A person explained it better.", _section(body, "Problem"))
        self.assertNotIn(self.INTENT["problem"], body)

    def test_cli_print_title_reads_the_intent_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp) / "repo")
            repo.write("a.py", "a\n")
            repo.commit("base")
            repo.git("checkout", "-q", "-b", "feat")
            repo.write("b.py", "b\n")
            repo.commit("feat: add b")
            head = repo.git("rev-parse", "HEAD").strip()
            intent_file = Path(tmp) / "pr-intent.json"
            intent_file.write_text(json.dumps({**self.INTENT, "head": head}), encoding="utf-8")

            def title(*extra: str) -> str:
                return subprocess.run(
                    [
                        sys.executable,
                        str(COMPOSER),
                        "--workspace",
                        str(repo.root),
                        "--pr-base",
                        "main",
                        *extra,
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                    env=repo.env,
                ).stdout.strip()

            self.assertEqual(title("--print-title"), "feat: add b")
            self.assertEqual(
                title("--print-title", "--intent-file", str(intent_file)), self.INTENT["title"]
            )
            self.assertEqual(
                title("--print-intent-title", "--intent-file", str(intent_file)),
                self.INTENT["title"],
            )
            self.assertEqual(
                title("--print-intent-title", "--intent-file", str(Path(tmp) / "absent.json")),
                "",
            )


class TypeEvidenceReportTests(unittest.TestCase):
    """The handoff says where a Type of Change came from: a commit type is
    verified; a docs/-only or .github/-only diff is measured from the paths and
    never reported as read from a commit."""

    def test_path_only_types_are_derived_not_verified(self) -> None:
        for path, label in (
            ("docs/guide.md", "Documentation"),
            (".github/workflows/ci.yml", "CI / governance change"),
        ):
            with self.subTest(path=path):
                facts = MechanicalFacts(
                    commits=["update the guide"],
                    changed_files=[f"M\t{path}"],
                    workflow_permissions={path: True} if path.endswith(".yml") else {},
                )
                field = compose_pr_body(facts, CANONICAL_TEMPLATE).fields["type_of_change"]
                self.assertEqual(field["status"], COMPLETION_DERIVED, field)
                self.assertNotIn("commit types", field["detail"])
                self.assertIn(label, field["detail"])

    def test_a_commit_type_is_verified(self) -> None:
        facts = MechanicalFacts(commits=["docs: update the guide"], changed_files=["M\tdocs/a.md"])
        field = compose_pr_body(facts, CANONICAL_TEMPLATE).fields["type_of_change"]
        self.assertEqual(field["status"], COMPLETION_VERIFIED, field)
        self.assertIn("commit types", field["detail"])


def _big_facts(paths: int, commits: int, body_lines: int) -> MechanicalFacts:
    """A range shaped like a long-running campaign merge: many paths and long commit bodies."""
    changed = [
        f"M\tplasticos_module_{i % 7}/models/feature_file_number_{i:04d}.py" for i in range(paths)
    ]
    subjects = [
        f"feat(module): change number {i} with a reasonably descriptive subject"
        for i in range(commits)
    ]
    bodies = [
        "Why the work started.\n\n"
        + "\n".join(f"Detail line {j} explaining the change in prose." for j in range(body_lines))
        for _ in range(commits)
    ]
    return MechanicalFacts(
        commits=subjects,
        commit_bodies=bodies,
        changed_files=changed,
        path_subjects={row.split("\t")[1]: subjects[i % commits] for i, row in enumerate(changed)},
        head="d" * 40,
        shortstat=f"{paths} files changed",
    )


class GithubBodyLimitTests(unittest.TestCase):
    """GitHub refuses a PR body over 65,536 characters with HTTP 422; the composer must fit."""

    def test_small_body_is_not_compacted(self) -> None:
        facts = _facts(["M\tops/a.py", "A\tops/b.py"])
        result = compose_pr_body(facts, CANONICAL_TEMPLATE)
        self.assertEqual(facts.compact, 0)
        self.assertNotIn(COMPACT_FIX_NOTE, result.body)
        self.assertNotIn(COMPACT_INTENT_NOTE, result.body)
        self.assertIn("Why the work started.", result.body)

    def test_long_commit_bodies_compact_only_the_fix(self) -> None:
        facts = _big_facts(paths=40, commits=120, body_lines=12)
        result = compose_pr_body(facts, CANONICAL_TEMPLATE)
        self.assertLessEqual(len(result.body), BODY_BUDGET)
        self.assertEqual(facts.compact, 1)
        self.assertIn(COMPACT_FIX_NOTE, result.body)
        self.assertNotIn(COMPACT_INTENT_NOTE, result.body)
        self.assertNotIn("Detail line 3 explaining", result.body)
        for subject in facts.commits:
            self.assertIn(f"- {subject}", result.body)
        self.assertTrue(any("compacted to GitHub" in item for item in result.mechanical_filled))

    def test_moderate_paths_drop_reasons_and_keep_every_path(self) -> None:
        facts = _big_facts(paths=290, commits=150, body_lines=6)
        result = compose_pr_body(facts, CANONICAL_TEMPLATE)
        self.assertLessEqual(len(result.body), BODY_BUDGET)
        self.assertLess(BODY_BUDGET, GITHUB_BODY_LIMIT)
        self.assertEqual(facts.compact, 2)
        self.assertIn(COMPACT_INTENT_NOTE, result.body)
        intent = region_content(result.body, REGION_INTENT) or ""
        for row in facts.changed_files:
            self.assertIn(f"`{row.split(chr(9))[1]}`", intent)
        self.assertEqual(
            check_inventory(result.body, [parse_row(r) for r in facts.changed_files]), ([], [])
        )

    def test_refresh_of_an_oversized_range_stays_under_the_limit(self) -> None:
        small = compose_pr_body(_facts(["M\tops/a.py"]), CANONICAL_TEMPLATE).body
        later = _big_facts(paths=290, commits=150, body_lines=6)
        body, status = refresh_body(small, later)
        self.assertIn(status, ("updated", "migrated"))
        self.assertLessEqual(len(body), BODY_BUDGET)
        self.assertEqual(
            check_inventory(body, [parse_row(r) for r in later.changed_files]), ([], [])
        )

    def test_path_list_itself_collapses_to_a_measured_token(self) -> None:
        long = "docs/plans/" + ("directory_" * 12)
        changed = [f"D\t{long}/removed_plan_{i:04d}.md" for i in range(400)]
        facts = MechanicalFacts(
            commits=["chore: remove a large filed plan shelf"],
            commit_bodies=["The path list alone is larger than the GitHub body budget."],
            changed_files=changed,
            path_subjects={
                row.split("\t")[1]: "chore: remove a large filed plan shelf" for row in changed
            },
            head="d" * 40,
            shortstat="400 files changed",
        )
        result = compose_pr_body(facts, CANONICAL_TEMPLATE)
        rows = [parse_row(r) for r in facts.changed_files]
        self.assertLessEqual(len(result.body), BODY_BUDGET)
        self.assertEqual(facts.compact, 3)
        self.assertIn(COMPACT_INVENTORY_NOTE, result.body)
        self.assertEqual(check_inventory(result.body, rows), ([], []))
        mismatched = check_inventory(result.body, rows[:10])
        self.assertEqual(mismatched[0], [row.key for row in rows[:10]])


if __name__ == "__main__":
    unittest.main()


class MeasuredFieldTests(unittest.TestCase):
    """Every field the composer used to leave for an author is measured: the
    Gates boxes from the added lines, Reviewer focus ranked from the diff, and
    the line facts collected from real git."""

    WORKFLOW = (
        "on: push\n"
        "permissions:\n"
        "  contents: write\n"
        "jobs:\n"
        "  x:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "      - uses: actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b  # v5\n"
        "      - uses: ./.github/actions/local\n"
    )

    def _collected(self) -> MechanicalFacts:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp))
            repo.write("src/app.py", "a = 1\n")
            repo.commit("base")
            repo.git("checkout", "-q", "-b", "work")
            repo.write(".github/workflows/ci.yml", self.WORKFLOW)
            repo.write("src/app.py", "a = 2\nb = 3\n")
            repo.write("tests/test_app.py", "def test_a():\n    assert True\n")
            repo.commit("ci: add the pipeline")
            return collect_mechanical(repo.root, pr_base="main", verify=False)

    def test_line_facts_are_collected_from_git(self) -> None:
        facts = self._collected()
        self.assertEqual(facts.numstat["src/app.py"], (2, 1))
        self.assertEqual(facts.numstat[".github/workflows/ci.yml"], (10, 0))
        self.assertIn("  contents: write", facts.added_lines[".github/workflows/ci.yml"])

    def test_gates_are_measured_from_the_added_lines(self) -> None:
        body = compose_pr_body(self._collected(), CANONICAL_TEMPLATE).body
        gates = _section(body, "Gates")
        # A local action is not a third-party reference; a tag is not a pin.
        self.assertIn(
            "- [ ] Third-party actions pinned to a full commit SHA — measured: 1 added "
            "reference(s) not pinned to a full commit SHA or image digest: `actions/checkout@v4`",
            gates,
        )
        self.assertIn(
            "- [ ] New IAM / workflow permissions are least privilege and enumerated — "
            "measured: permission or IAM change to review: "
            "`.github/workflows/ci.yml`: `permissions:`; "
            "`.github/workflows/ci.yml`: `contents: write`",
            gates,
        )
        self.assertIn(
            "- [ ] Regression test added that fails without this fix — measured: 1 test file(s) "
            "changed: `tests/test_app.py`",
            gates,
        )
        self.assertNotIn(GATE_UNVERIFIED, gates)
        # A changed workflow permission makes the risk High.
        self.assertIn("- [x] High", _section(body, "Risk"))
        result = _run_org_validator("governance-pr.yml", body)
        self.assertEqual(result["failures"], [])

    def test_gates_tick_only_what_the_diff_proves(self) -> None:
        pinned = MechanicalFacts(
            commits=["ci: pin"],
            changed_files=["M\t.github/workflows/ci.yml"],
            added_lines={
                ".github/workflows/ci.yml": [
                    "      - uses: actions/checkout@0b93645e9fea7318ecaed2b359559ac225c90a2b"
                ]
            },
            workflow_permissions={".github/workflows/ci.yml": True},
        )
        gates = _section(compose_pr_body(pinned, CANONICAL_TEMPLATE).body, "Gates")
        self.assertIn(
            "- [x] Third-party actions pinned to a full commit SHA — measured: all 1 added "
            "action reference(s) pin a full commit SHA or image digest",
            gates,
        )
        self.assertIn(
            "- [x] New IAM / workflow permissions are least privilege and enumerated — "
            "measured: 1 changed workflow(s) each declare their permissions, and this diff "
            "adds no permission line",
            gates,
        )
        # Never ticked from a diff: secrets, semgrep and observability need a
        # receipt or are not visible in changed lines.
        for label in ("No secrets", "`semgrep` clean", "Observability exists"):
            line = next(ln for ln in gates.splitlines() if label in ln)
            self.assertTrue(line.startswith("- [ ] "), line)
        interface = MechanicalFacts(commits=["feat: api"], changed_files=["M\tapi/openapi.yaml"])
        gates = _section(compose_pr_body(interface, CANONICAL_TEMPLATE).body, "Gates")
        self.assertIn(
            "- [ ] Public interface change is documented and versioned — measured: interface "
            "file(s) changed, documentation and versioning to review: `api/openapi.yaml`",
            gates,
        )

    def test_reviewer_focus_ranks_the_riskiest_paths_and_follows_refresh(self) -> None:
        facts = self._collected()
        body = compose_pr_body(facts, CANONICAL_TEMPLATE).body
        focus = region_content(body, "REVIEWER-FOCUS") or ""
        lines = focus.splitlines()
        self.assertEqual(lines[0], REVIEWER_MEASURED)
        self.assertTrue(lines[2].startswith("- Workflow permissions added:"), focus)
        self.assertIn(
            "- Action references not pinned to a SHA or digest: `actions/checkout@v4`", focus
        )
        self.assertIn("- Largest changes: `.github/workflows/ci.yml` (+10/-0)", focus)
        # A later push with only a doc change re-ranks the region.
        later = MechanicalFacts(
            commits=["docs: note"], changed_files=["M\tdocs/a.md"], head="b" * 40
        )
        refreshed, status = refresh_body(body, later)
        self.assertEqual(status, "updated")
        self.assertNotIn("Workflow permissions", region_content(refreshed, "REVIEWER-FOCUS") or "")
        self.assertIn("`docs/a.md`", region_content(refreshed, "REVIEWER-FOCUS") or "")


class WorkflowPermissionTests(unittest.TestCase):
    """A workflow with no permissions block inherits the repository default
    token: that is neither enumerated nor least privilege, so the Gates box
    stays unticked. Container actions are pinned only by an image digest."""

    def test_permissions_enumerated_reads_top_level_and_every_job(self) -> None:
        top = "on: push\npermissions:\n  contents: read\njobs:\n  a:\n    runs-on: x\n"
        self.assertTrue(permissions_enumerated(top))
        every = (
            "on: push\njobs:\n  a:\n    runs-on: x\n    permissions:\n      contents: read\n"
            "  b:\n    permissions: {}\n    runs-on: x\n"
        )
        self.assertTrue(permissions_enumerated(every))
        one_missing = (
            "on: push\njobs:\n  a:\n    runs-on: x\n    permissions:\n      contents: read\n"
            "  b:\n    runs-on: x\n    steps:\n      - run: echo\n"
        )
        self.assertFalse(permissions_enumerated(one_missing))
        # A `permissions:` key nested in a step's inputs is not the job's.
        nested = (
            "on: push\njobs:\n  a:\n    runs-on: x\n    steps:\n      - uses: a/b@c\n"
            "        with:\n          permissions: write\n"
        )
        self.assertFalse(permissions_enumerated(nested))
        self.assertFalse(permissions_enumerated("on: push\n"))
        self.assertFalse(permissions_enumerated(""))

    def _gates_for(self, workflow: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _Repo(Path(tmp))
            repo.write("README.md", "x\n")
            repo.commit("base")
            repo.git("checkout", "-q", "-b", "work")
            repo.write(".github/workflows/ci.yml", workflow)
            repo.commit("ci: add the pipeline")
            facts = collect_mechanical(repo.root, pr_base="main", verify=False)
        return _section(compose_pr_body(facts, CANONICAL_TEMPLATE).body, "Gates")

    def test_omitted_permissions_leave_the_gate_unticked(self) -> None:
        gates = self._gates_for(
            "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo\n"
        )
        self.assertIn(
            "- [ ] New IAM / workflow permissions are least privilege and enumerated — "
            "measured: 1 changed workflow(s) declare no permissions, so they inherit the "
            "repository's default token: `.github/workflows/ci.yml`",
            gates,
        )

    def test_an_unread_workflow_is_not_claimed(self) -> None:
        facts = MechanicalFacts(commits=["ci: x"], changed_files=["M\t.github/workflows/ci.yml"])
        gates = _section(compose_pr_body(facts, CANONICAL_TEMPLATE).body, "Gates")
        line = next(ln for ln in gates.splitlines() if "least privilege" in ln)
        self.assertTrue(line.startswith("- [ ] "), line)
        self.assertIn("was not read at this head", line)

    def test_a_removed_workflow_grants_nothing(self) -> None:
        facts = MechanicalFacts(commits=["ci: x"], changed_files=["D\t.github/workflows/ci.yml"])
        gates = _section(compose_pr_body(facts, CANONICAL_TEMPLATE).body, "Gates")
        self.assertIn("measured: workflow file(s) only removed", gates)

    def test_only_workflows_and_action_manifests_carry_action_refs(self) -> None:
        facts = MechanicalFacts(
            commits=["ci: x"],
            changed_files=["M\tconfig/deps.yml", "M\t.github/actions/setup/action.yml"],
            added_lines={
                "config/deps.yml": ["uses: some/lib@v1"],
                ".github/actions/setup/action.yml": ["    - uses: actions/cache@v4"],
            },
        )
        gates = _section(compose_pr_body(facts, CANONICAL_TEMPLATE).body, "Gates")
        line = next(ln for ln in gates.splitlines() if "Third-party actions" in ln)
        self.assertIn("`actions/cache@v4`", line)
        self.assertNotIn("some/lib", line)

    def test_container_actions_need_an_image_digest(self) -> None:
        digest = "sha256:" + "a" * 64
        for ref, pinned in (("docker://alpine:3.20", False), (f"docker://alpine@{digest}", True)):
            with self.subTest(ref=ref):
                facts = MechanicalFacts(
                    commits=["ci: x"],
                    changed_files=["M\t.github/workflows/ci.yml"],
                    added_lines={".github/workflows/ci.yml": [f"      - uses: {ref}"]},
                    workflow_permissions={".github/workflows/ci.yml": True},
                )
                gates = _section(compose_pr_body(facts, CANONICAL_TEMPLATE).body, "Gates")
                line = next(ln for ln in gates.splitlines() if "Third-party actions" in ln)
                self.assertEqual(line.startswith("- [x] "), pinned, line)
                if not pinned:
                    self.assertIn(f"`{ref}`", line)


class DerivedSectionRefreshTests(unittest.TestCase):
    """Type of Change, Fix, Risk, Gates and Semantic change describe the head
    they were composed for. A refresh for a new head recomposes each one the
    composer still owns (its text matches the digest recorded at compose) and
    leaves a section a person edited as theirs."""

    def _facts(self, head: str, **extra: object) -> MechanicalFacts:
        base: dict[str, object] = {
            "commits": ["docs: note"],
            "commit_bodies": ["The guide left out the release step."],
            "changed_files": ["M\tdocs/guide.md"],
            "head": head,
        }
        base.update(extra)
        return MechanicalFacts(**base)  # type: ignore[arg-type]

    def _later(self) -> MechanicalFacts:
        # The next push adds a workflow that writes contents.
        return self._facts(
            "b" * 40,
            commits=["docs: note", "ci: publish"],
            commit_bodies=["The guide left out the release step.", ""],
            changed_files=["M\tdocs/guide.md", "A\t.github/workflows/pub.yml"],
            added_lines={".github/workflows/pub.yml": ["permissions:", "  contents: write"]},
            workflow_permissions={".github/workflows/pub.yml": True},
        )

    def test_composed_body_records_a_digest_per_derived_section(self) -> None:
        body = compose_pr_body(self._facts("a" * 40), CANONICAL_TEMPLATE).body
        stamp = read_derived_stamp(body) or {}
        self.assertEqual(stamp.get("head"), "a" * 12)
        for key in ("type-of-change", "fix", "risk", "gates", "semantic-change"):
            self.assertIn(key, stamp)

    def test_new_head_recomposes_owned_sections(self) -> None:
        composed = compose_pr_body(self._facts("a" * 40), CANONICAL_TEMPLATE).body
        self.assertIn("- [x] Low", _section(composed, "Risk"))
        body, status = refresh_body(
            composed, self._later(), remote=True, template=lambda: CANONICAL_TEMPLATE
        )
        self.assertEqual(status, "updated")
        self.assertIn("- [x] High", _section(body, "Risk"))
        self.assertNotIn("- [x] Low", _section(body, "Risk"))
        gates = _section(body, "Gates")
        self.assertIn("- [ ] New IAM / workflow permissions", gates)
        self.assertIn("`contents: write`", gates)
        self.assertEqual((read_derived_stamp(body) or {}).get("head"), "b" * 12)
        result = _run_org_validator("governance-pr.yml", body)
        self.assertEqual(result["failures"], [])
        # Idempotent: the same head again changes nothing.
        again, status = refresh_body(
            body, self._later(), remote=True, template=lambda: CANONICAL_TEMPLATE
        )
        self.assertEqual((again, status), (body, "unchanged"))

    def test_a_section_a_person_edited_stays_theirs(self) -> None:
        composed = compose_pr_body(self._facts("a" * 40), CANONICAL_TEMPLATE).body
        risk = _section(composed, "Risk")
        edited = composed.replace(risk, risk + "\nReviewer: rollout is staged per region.\n", 1)
        body, _ = refresh_body(
            edited, self._later(), remote=True, template=lambda: CANONICAL_TEMPLATE
        )
        self.assertIn("Reviewer: rollout is staged per region.", _section(body, "Risk"))
        self.assertIn("- [x] Low", _section(body, "Risk"))
        # Every section it did not touch still follows the head.
        self.assertIn("`contents: write`", _section(body, "Gates"))

    def test_same_head_and_unstamped_bodies_do_not_load_the_template(self) -> None:
        def must_not_load() -> str:
            raise AssertionError("nothing to recompose")

        facts = self._facts("a" * 40)
        composed = compose_pr_body(facts, CANONICAL_TEMPLATE).body
        self.assertEqual(
            refresh_body(composed, facts, remote=True, template=must_not_load)[1], "unchanged"
        )
        legacy = re.sub(r"^<!-- l9-derived: [^\n]*-->\n", "", composed, flags=re.M)
        body, _ = refresh_body(legacy, self._later(), remote=True, template=must_not_load)
        self.assertIn("- [x] Low", _section(body, "Risk"))
