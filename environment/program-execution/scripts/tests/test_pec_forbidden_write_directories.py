"""Lane PE-A remediation (#1468): no worker write lands under a forbidden directory.

The auditor of PR #1617 showed that a scope glob such as ``?l9/state.json`` passed
intake, because intake compared segments literally, while the Controller reads a
glob as every path ``fnmatchcase`` matches. Two layers now hold:

* intake (campaign_input) refuses a scope entry with a glob segment that can match
  a forbidden directory name; a segment of only ``*`` stays accepted;
* the Controller's matcher (pec.contracts.path_allowed) grants no path under a
  forbidden directory whatever scope is asked, which is what keeps a broad scope
  such as ``**/*.md`` out of ``.l9/``.
"""

from __future__ import annotations

import fnmatch
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
CONTROLLER_SCRIPTS = PE_ROOT / "core/program-execution-controller-template/scripts"
if str(CONTROLLER_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(CONTROLLER_SCRIPTS))

from pec import contracts, controller  # noqa: E402
from pec.contracts import ContractError  # noqa: E402

SCRIPT = PE_ROOT / "scripts/campaign_input.py"
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"


def _load_campaign_input():
    spec = importlib.util.spec_from_file_location("campaign_input_pe_a_forbidden", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class SingleListTests(unittest.TestCase):
    def test_intake_and_controller_name_the_same_directories(self) -> None:
        self.assertEqual(
            _load_campaign_input().EXCLUDED_SCOPE_DIRECTORIES,
            contracts.FORBIDDEN_WRITE_DIRECTORIES,
        )


class IntakeGlobTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ci = _load_campaign_input()

    def test_a_glob_segment_that_can_name_a_forbidden_directory_is_named(self) -> None:
        cases = {
            "?l9/state.json": ".l9",
            ".l*/x.md": ".l9",
            "src/.v?nv/lib.py": ".venv",
            "web/node_modules?/x.js": None,
            "pkg/__pycache_[_]/x.pyc": "__pycache__",
            ".cursor-command?/x.md": ".cursor-commands",
        }
        for entry, expected in cases.items():
            with self.subTest(entry=entry):
                self.assertEqual(self.ci._excluded_directory_named_by(entry), expected)

    def test_a_star_only_segment_defers_to_the_write_time_check(self) -> None:
        for entry in ("**/*.md", "docs/**", "*", "src/*/x.py"):
            with self.subTest(entry=entry):
                self.assertIsNone(self.ci._excluded_directory_named_by(entry))

    def test_a_broad_glob_scope_is_accepted_at_intake(self) -> None:
        document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
        document["tasks"][0]["paths"] = ["docs/**/*.md"]
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "CAMPAIGN_SOURCE.yaml"
            path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
            found = self.ci.classify(path)
            try:
                self.ci.preflight(found)
            except self.ci.CampaignInputRejected as exc:  # pragma: no cover - detail
                self.assertNotIn("writable scope enters", exc.reason)


class ControllerWriteTimeTests(unittest.TestCase):
    def test_a_broad_scope_does_not_reach_a_forbidden_directory(self) -> None:
        scope = ["**/*.md"]
        for path in (
            ".l9/notes.md",
            ".cursor-commands/notes.md",
            "docs/.venv/notes.md",
            "web/node_modules/pkg/readme.md",
            "pkg/__pycache__/notes.md",
            "vendor/.git/notes.md",
        ):
            with self.subTest(path=path):
                # fnmatchcase `*` crosses `/`, so the pattern itself matches.
                self.assertTrue(fnmatch.fnmatchcase(path, scope[0]))
                self.assertIsNotNone(contracts.forbidden_write_directory(path))
                self.assertFalse(contracts.path_allowed(path, scope))

    def test_an_ordinary_path_in_scope_is_still_allowed(self) -> None:
        self.assertTrue(contracts.path_allowed("docs/notes.md", ["**/*.md"]))
        self.assertTrue(contracts.path_allowed("docs/l9/notes.md", ["docs/**"]))
        self.assertFalse(contracts.path_allowed("src/x.py", ["**/*.md"]))

    def test_a_root_git_path_stays_a_contract_error(self) -> None:
        with self.assertRaises(ContractError):
            contracts.path_allowed(".git/config", ["**"])

    def test_a_mediated_write_under_a_forbidden_directory_is_refused(self) -> None:
        contract = {"writable_paths": ["?l9/state.json", "**/*.md"]}
        for dest in (".l9/state.json", "docs/node_modules/x.md"):
            with self.subTest(dest=dest):
                with self.assertRaises(Exception) as caught:
                    controller._scoped_dest(contract, dest)
                self.assertIn("where no worker write may land", str(caught.exception))
        self.assertEqual(controller._scoped_dest(contract, "docs/x.md"), "docs/x.md")


if __name__ == "__main__":
    unittest.main()
