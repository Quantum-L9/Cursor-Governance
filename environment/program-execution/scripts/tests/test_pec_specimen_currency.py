"""An evidence specimen carries its revision and is checked current at intake (#1470).

A campaign cited evidence specimens that were stale against the revision it ran
on. A campaign source now declares ``specimens[]`` with the revision each was
taken at and the blob it held; ``preflight_campaign_source_document`` (the one
check ``campaign-check-input`` and ``run_campaign`` share) reads the target
checkout and refuses a specimen whose file changed since. Proved on a real repo.
"""

from __future__ import annotations

import copy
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
REPOSITORY = "Quantum-L9/Cursor-Governance"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


compile_source = _load(
    "compile_campaign_source_specimens", PE_ROOT / "scripts/compile_campaign_source.py"
)
TEMPLATE = yaml.safe_load(
    (PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml").read_text(encoding="utf-8")
)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True, env=ENV
    ).stdout.strip()


class SpecimenCurrencyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name) / "target"
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True)
        (self.repo / "evidence").mkdir()
        (self.repo / "evidence/report.json").write_text('{"v": 1}\n', encoding="utf-8")
        (self.repo / "other.txt").write_text("o\n", encoding="utf-8")
        _git(self.repo, "add", ".")
        _git(self.repo, "commit", "-q", "-m", "taken")
        self.taken = _git(self.repo, "rev-parse", "HEAD")
        self.blob = _git(self.repo, "rev-parse", "HEAD:evidence/report.json")
        self.document = copy.deepcopy(TEMPLATE)
        self.document["specimens"] = [
            {
                "id": "SPEC-1",
                "target_id": "TARGET-001",
                "path": "evidence/report.json",
                "revision": self.taken,
                "blob": self.blob,
            }
        ]

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _commit(self, path: str, text: str) -> str:
        (self.repo / path).write_text(text, encoding="utf-8")
        _git(self.repo, "add", path)
        _git(self.repo, "commit", "-q", "-m", path)
        return _git(self.repo, "rev-parse", "HEAD")

    def _preflight(self) -> list[str]:
        return compile_source.preflight_campaign_source_document(
            self.document, target_trees={REPOSITORY.lower(): self.repo}
        )

    def test_a_current_specimen_passes(self) -> None:
        self._commit("other.txt", "changed\n")  # an unrelated file may move
        self._preflight()

    def test_a_specimen_whose_file_changed_since_is_stale(self) -> None:
        self._commit("evidence/report.json", '{"v": 2}\n')
        with self.assertRaises(compile_source.CompileError) as caught:
            self._preflight()
        self.assertIn("stale", str(caught.exception))

    def test_currency_is_judged_at_the_pinned_expected_revision(self) -> None:
        self._commit("evidence/report.json", '{"v": 2}\n')
        self.document["targets"][0]["expected_revision"] = self.taken
        self._preflight()  # the campaign runs against the revision the specimen was taken at

    def test_a_blob_that_was_never_at_the_revision_is_refused(self) -> None:
        self.document["specimens"][0]["blob"] = "0" * 40
        with self.assertRaises(compile_source.CompileError) as caught:
            self._preflight()
        self.assertIn("declares blob", str(caught.exception))

    def test_a_revision_the_checkout_lacks_fails_closed(self) -> None:
        self.document["specimens"][0]["revision"] = "f" * 40
        with self.assertRaises(compile_source.CompileError) as caught:
            self._preflight()
        self.assertIn("has no commit", str(caught.exception))

    def test_a_deleted_specimen_file_is_stale(self) -> None:
        _git(self.repo, "rm", "-q", "evidence/report.json")
        _git(self.repo, "commit", "-q", "-m", "rm")
        with self.assertRaises(compile_source.CompileError):
            self._preflight()

    def test_no_checkout_is_a_warning_not_a_pass(self) -> None:
        warnings = compile_source.preflight_campaign_source_document(self.document, target_trees={})
        self.assertTrue(any("SPEC-1" in w and "could not be checked" in w for w in warnings))

    def test_an_unknown_target_or_repeated_id_is_refused(self) -> None:
        self.document["specimens"][0]["target_id"] = "TARGET-404"
        with self.assertRaises(compile_source.CompileError):
            self._preflight()
        self.document["specimens"][0]["target_id"] = "TARGET-001"
        self.document["specimens"].append(dict(self.document["specimens"][0]))
        with self.assertRaises(compile_source.CompileError):
            self._preflight()

    def test_the_schema_requires_revision_and_blob(self) -> None:
        for field in ("revision", "blob", "path", "target_id"):
            with self.subTest(field=field):
                entry = dict(self.document["specimens"][0])
                del entry[field]
                document = copy.deepcopy(self.document)
                document["specimens"] = [entry]
                self.assertNotEqual(compile_source.validate_campaign_source(document), [])
        document = copy.deepcopy(self.document)
        document["specimens"][0]["revision"] = self.taken[:7]
        self.assertNotEqual(compile_source.validate_campaign_source(document), [])


if __name__ == "__main__":
    unittest.main()
