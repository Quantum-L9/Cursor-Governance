"""Declared evidence refs are fetched into named refs in every program worktree (#1448).

A campaign that cited a PR head (pull/62/head) as evidence had no local ref to
name it by: the program worktree fetched only origin's branches. A campaign
source now declares ``evidence_refs``; the runner fetches each into
``refs/l9/evidence/<name>``, and task worktrees (linked worktrees of the program
worktree) see it. Proved against a real bare origin holding a pull ref.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
}


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True, env=ENV
    ).stdout.strip()


class FetchEvidenceRefsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load("run_campaign_evidence_refs", PE_ROOT / "scripts/run_campaign.py")

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.origin = root / "origin.git"
        seed = root / "seed"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", str(seed)], check=True)
        _git(seed, "remote", "add", "origin", str(self.origin))
        (seed / "a").write_text("a\n", encoding="utf-8")
        _git(seed, "add", "a")
        _git(seed, "commit", "-q", "-m", "a")
        _git(seed, "push", "-q", "origin", "main")
        _git(seed, "switch", "-q", "-c", "pr")
        (seed / "b").write_text("b\n", encoding="utf-8")
        _git(seed, "add", "b")
        _git(seed, "commit", "-q", "-m", "b")
        # A PR head: present on origin only under refs/pull/62/head, as GitHub serves it.
        _git(seed, "push", "-q", "origin", "HEAD:refs/pull/62/head")
        self.pr_head = _git(seed, "rev-parse", "HEAD")
        self.worktree = root / "program"
        subprocess.run(
            ["git", "clone", "-q", str(self.origin), str(self.worktree)], check=True, env=ENV
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_a_declared_pull_head_lands_in_a_named_ref(self) -> None:
        document = {"evidence_refs": [{"name": "pr62", "ref": "pull/62/head"}]}
        fetched = self.mod.fetch_evidence_refs(self.worktree, document)
        self.assertEqual(fetched, {"pr62": self.pr_head})
        self.assertEqual(_git(self.worktree, "rev-parse", "refs/l9/evidence/pr62"), self.pr_head)

    def test_a_task_worktree_sees_the_named_ref(self) -> None:
        self.mod.fetch_evidence_refs(
            self.worktree, {"evidence_refs": [{"name": "pr62", "ref": "pull/62/head"}]}
        )
        task = Path(self._tmp.name) / "task"
        _git(self.worktree, "worktree", "add", "-q", "-b", "pec/t", str(task), "HEAD")
        self.assertEqual(_git(task, "rev-parse", "refs/l9/evidence/pr62"), self.pr_head)

    def test_a_ref_origin_cannot_serve_is_refused(self) -> None:
        with self.assertRaises(self.mod.CampaignError) as caught:
            self.mod.fetch_evidence_refs(
                self.worktree, {"evidence_refs": [{"name": "gone", "ref": "pull/99/head"}]}
            )
        self.assertEqual(caught.exception.error_code, "EVIDENCE_REF_UNAVAILABLE")

    def test_a_malformed_or_repeated_entry_is_refused(self) -> None:
        for entries in (
            [{"name": "x", "ref": "main"}],
            [{"name": "../x", "ref": "pull/1/head"}],
            [{"name": "x", "ref": "pull/62/head"}, {"name": "x", "ref": "pull/62/head"}],
            "pull/62/head",
        ):
            with self.subTest(entries=entries), self.assertRaises(self.mod.CampaignError):
                self.mod.fetch_evidence_refs(self.worktree, {"evidence_refs": entries})

    def test_no_declaration_fetches_nothing(self) -> None:
        self.assertEqual(self.mod.fetch_evidence_refs(self.worktree, {}), {})


class EvidenceRefsSchemaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.compile = _load(
            "compile_campaign_source_evidence_refs", PE_ROOT / "scripts/compile_campaign_source.py"
        )
        template = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
        self.document = yaml.safe_load(template.read_text(encoding="utf-8"))

    def _errors(self, entries: Any) -> list[str]:
        self.document["evidence_refs"] = entries
        return self.compile.validate_campaign_source(self.document)

    def test_a_well_formed_declaration_is_valid(self) -> None:
        self.assertEqual(
            self._errors(
                [
                    {"name": "pr62", "ref": "pull/62/head"},
                    {"name": "rel", "ref": "refs/heads/release/1"},
                    {"name": "pin", "ref": "a" * 40},
                ]
            ),
            [],
        )

    def test_a_malformed_declaration_is_a_schema_error(self) -> None:
        for entry in (
            {"name": "pr62"},
            {"name": "pr62", "ref": "main"},
            {"name": "pr62", "ref": "abc1234"},
            {"name": "Bad Name", "ref": "pull/62/head"},
            {"name": "pr62", "ref": "pull/62/head", "extra": 1},
        ):
            with self.subTest(entry=entry):
                self.assertNotEqual(self._errors([entry]), [])

    def test_preflight_refuses_a_repeated_name(self) -> None:
        self.document["evidence_refs"] = [
            {"name": "pr62", "ref": "pull/62/head"},
            {"name": "pr62", "ref": "pull/63/head"},
        ]
        with self.assertRaises(self.compile.CompileError) as caught:
            self.compile.preflight_campaign_source_document(self.document)
        self.assertIn("more than once", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
