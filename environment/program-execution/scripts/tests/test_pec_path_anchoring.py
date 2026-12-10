"""PEC scope and do_not_build patterns are anchored at the repository root.

Lane L1-P1A (campaign pec-hardening-2026-12). Two defects:

* ``path_allowed`` fell back to ``PurePosixPath.match``, which is right-anchored,
  so the do_not_build pattern ``.github/**`` also matched
  ``authority/admitted/.github/x.yml``. The fallback is gone; these tests prove
  the false match is gone and that every true match and true refusal survives.
* A bare-directory writable scope (``tests/``) passed ``--check-input`` and was
  refused at write time, because the Source Contract normalizes it to the exact
  path ``tests``. It is now refused at intake with the fix ``tests/**``.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
PEC_SCRIPTS = PE_ROOT / "core/program-execution-controller-template/scripts"
FIXTURE_SOURCE = PE_ROOT / "campaigns/bounded-replanning-v1/CAMPAIGN_SOURCE.yaml"

if str(PEC_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PEC_SCRIPTS))
from pec.contracts import path_allowed, validate_source_contract  # noqa: E402


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class RootAnchoredMatchTests(unittest.TestCase):
    def test_dnb_pattern_does_not_match_a_nested_same_named_directory(self) -> None:
        self.assertFalse(path_allowed("authority/admitted/.github/x.yml", [".github/**"]))

    def test_dnb_pattern_still_matches_at_the_root(self) -> None:
        self.assertTrue(path_allowed(".github/workflows/x.yml", [".github/**"]))
        self.assertTrue(path_allowed(".github/x.yml", [".github/**"]))

    def test_single_star_pattern_is_root_anchored(self) -> None:
        self.assertFalse(path_allowed("a/docs/x.md", ["docs/*.md"]))
        self.assertTrue(path_allowed("docs/x.md", ["docs/*.md"]))

    def test_exact_file_pattern_matches_only_that_file(self) -> None:
        self.assertTrue(path_allowed("Makefile", ["Makefile"]))
        self.assertFalse(path_allowed("sub/Makefile", ["Makefile"]))
        self.assertTrue(path_allowed("docs/a.md", ["docs/a.md"]))
        self.assertFalse(path_allowed("x/docs/a.md", ["docs/a.md"]))
        self.assertFalse(path_allowed("docs/a.md.bak", ["docs/a.md"]))

    def test_double_star_semantics_unchanged_for_root_anchored_paths(self) -> None:
        self.assertTrue(path_allowed("a/b/c.py", ["a/**"]))
        self.assertTrue(path_allowed("a/b/x.py", ["a/**/x.py"]))
        self.assertTrue(path_allowed("a/b/c/x.py", ["a/**/x.py"]))
        # Leading ** is the explicit way to match at any depth; it still works.
        self.assertTrue(path_allowed("x/c", ["**/c"]))
        self.assertTrue(path_allowed("authority/admitted/.github/x.yml", ["**/.github/**"]))

    def test_trailing_slash_directory_pattern_still_matches_its_contents(self) -> None:
        scope = ["environment/program-execution/"]
        self.assertTrue(path_allowed("environment/program-execution/x.py", scope))
        self.assertFalse(path_allowed("other/environment/program-execution/x.py", scope))


class ControllerGateShapeTests(unittest.TestCase):
    """The two controller gates call path_allowed exactly this way."""

    def _dnb_hit(self, changed: list[str], prohibited: list[str]) -> bool:
        return any(path_allowed(path, [pattern]) for path in changed for pattern in prohibited)

    def test_true_dnb_hit_is_still_refused(self) -> None:
        self.assertTrue(self._dnb_hit([".github/workflows/ci.yml"], [".github/**"]))

    def test_false_dnb_hit_is_gone(self) -> None:
        self.assertFalse(self._dnb_hit(["authority/admitted/.github/x.yml"], [".github/**"]))

    def test_one_root_dnb_entry_replaces_the_six_split_workaround_entries(self) -> None:
        """Ledger E2: DNB-001a..f were split from `.github/**` only to dodge the
        suffix match. One root-anchored entry refuses all six and nothing nested."""
        prohibited = [".github/**"]
        for path in (
            ".github/workflows/x.yml",
            ".github/ISSUE_TEMPLATE/a.md",
            ".github/PULL_REQUEST_TEMPLATE/b.md",
            ".github/ci.yml",
            ".github/README.md",
            ".github/CODEOWNERS",
        ):
            with self.subTest(path=path):
                self.assertTrue(self._dnb_hit([path], prohibited))
        self.assertFalse(self._dnb_hit(["authority/admitted/.github/x.yml"], prohibited))

    def test_scope_gate_rejects_a_nested_match_of_a_root_scope(self) -> None:
        patterns = ["docs/*.md"]
        self.assertTrue(all(path_allowed(p, patterns) for p in ["docs/a.md"]))
        self.assertFalse(all(path_allowed(p, patterns) for p in ["docs/a.md", "x/docs/b.md"]))


#: The validations the fixture's target (Quantum-L9/Cursor-Governance) owes for a
#: Python scope since lane PE-A registered its families
#: (registry/TARGET_VALIDATION_DEFAULTS.yaml). An accepted-scope case declares
#: them so the assertion stays about path anchoring, not about the families.
def _owed_python_validations(source: dict, target: str, *, exact: bool) -> None:
    commands = [f"ruff check --no-cache {target}"]
    if exact:
        commands.append(f"ruff format --check --no-cache {target}")
    commands += [
        "python3 ops/scripts/validate_python_contract.py",
        f"bandit -lll -q {target}",
    ]
    validation = source["tasks"][0].setdefault("validation", [])
    for index, command in enumerate(commands, len(validation) + 1):
        validation.append(
            {
                "id": f"VAL-PEA-{index:03d}",
                "method": "command",
                "command_or_inspection": command,
                "environment": "repo_local",
                "expected_result": "PASS",
            }
        )


def _source_with_scope(paths: list[str]) -> dict:
    source = yaml.safe_load(FIXTURE_SOURCE.read_text(encoding="utf-8"))
    for index, task in enumerate(source.get("tasks") or [], start=1):
        if not task.get("paths") and not task.get("outputs"):
            task["paths"] = [f"docs/program-execution/notes/task-{index:03d}.md"]
    source["tasks"][0]["paths"] = list(paths)
    # Owner decision D1 = C (lane P1-E): check-input refuses an `accepted` decision without
    # the owner's own statement. No owner statement exists for this fixture's decisions,
    # and no task here requires them, so they are pending; the path checks are unchanged.
    for decision in source.get("decisions") or []:
        decision["status"] = "pending"
    return source


class CheckInputBareDirectoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.compiler = _load(
            "compile_campaign_source_path_anchoring",
            PE_ROOT / "scripts/compile_campaign_source.py",
        )
        self.front_door = _load(
            "campaign_input_path_anchoring", PE_ROOT / "scripts/campaign_input.py"
        )

    def _check_input(self, source: dict) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "CAMPAIGN_SOURCE.yaml"
            path.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = self.front_door.main([str(path)])
        return code, out.getvalue()

    def test_bare_directory_scope_is_refused_at_check_input(self) -> None:
        code, output = self._check_input(_source_with_scope(["tests/"]))
        self.assertNotEqual(code, 0, output)
        self.assertIn("'tests/'", output)
        self.assertIn("'tests/**'", output)

    def test_bare_directory_output_location_is_refused(self) -> None:
        source = _source_with_scope(["docs/a.md"])
        source["tasks"][0]["outputs"] = [{"location": "migrations/versions/"}]
        with self.assertRaises(self.compiler.CompileError) as ctx:
            self.compiler.preflight_campaign_source_document(source)
        self.assertIn("'migrations/versions/**'", str(ctx.exception))

    def test_glob_scope_is_accepted_at_check_input(self) -> None:
        source = _source_with_scope(["tests/**"])
        _owed_python_validations(source, "tests", exact=False)
        code, output = self._check_input(source)
        self.assertEqual(code, 0, output)

    def test_exact_file_scope_is_accepted_at_check_input(self) -> None:
        source = _source_with_scope(["tests/test_x.py"])
        _owed_python_validations(source, "tests/test_x.py", exact=True)
        code, output = self._check_input(source)
        self.assertEqual(code, 0, output)

    def test_refusal_matches_what_write_time_would_do(self) -> None:
        """The defect being moved to intake: `tests/` normalizes to `tests`."""
        task = {
            "id": "TASK-001",
            "target_id": "T",
            "repository_id": "R",
            "execution_kind": "repo_local",
            "authorization_ceiling": {"local_write": True},
            "risk_tier": "T1",
            "verification_mechanisms": [],
        }
        contract = {
            "schema": "program-execution-controller.source-contract.v2",
            "task_id": "TASK-001",
            "target_id": "T",
            "repository_id": "R",
            "objective": "o",
            "requested_actions": ["local_write"],
            "acceptance_obligation_ids": [],
            "writable_paths": ["tests/"],
            "verification_mechanisms": [],
            "validation_commands": [],
            "required_gate_ids": [],
            "required_evidence_ids": [],
            "risk_tier": "T1",
            "remote_mutation": "denied",
            "stop_conditions": ["scope violation"],
            "rollback": "revert the local commit",
        }
        rendered = validate_source_contract(contract, task)
        self.assertEqual(rendered["writable_paths"], ["tests"])
        self.assertFalse(path_allowed("tests/test_x.py", rendered["writable_paths"]))


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _target_repo(root: Path) -> tuple[Path, str]:
    """A throwaway target tree: `tests/` is a directory, `Makefile` a file."""
    repo = root / "target"
    (repo / "tests").mkdir(parents=True)
    (repo / "tests" / "test_a.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "Makefile").write_text("all:\n", encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "add", "tests/test_a.py", "Makefile")
    _git(
        repo,
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.invalid",
        "commit",
        "-q",
        "-m",
        "seed",
    )
    return repo, _git(repo, "rev-parse", "HEAD")


class SlashlessDirectoryScopeTests(unittest.TestCase):
    """`tests` (no slash, no glob) naming a directory in the target tree is refused."""

    def setUp(self) -> None:
        self.front_door = _load("campaign_input_slashless", PE_ROOT / "scripts/campaign_input.py")
        self.runner = _load("run_campaign_slashless", PE_ROOT / "scripts/run_campaign.py")
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.repo, self.head = _target_repo(self.root)

    def _check(self, paths: list[str], *, revision: str = "UNKNOWN", via_runner=False):
        source = _source_with_scope(paths)
        for target in source["targets"]:
            target["expected_revision"] = revision
        path = self.root / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            if via_runner:
                code = self.runner.main(
                    ["--check-input", str(path), "--target-checkout", str(self.repo)]
                )
            else:
                code = self.front_door.main([str(path), "--target-checkout", str(self.repo)])
        return code, out.getvalue()

    def test_directory_name_is_refused_with_the_glob_fix(self) -> None:
        code, output = self._check(["tests"])
        self.assertNotEqual(code, 0, output)
        self.assertIn("'tests/**'", output)

    def test_runner_check_input_passes_the_target_checkout_through(self) -> None:
        code, output = self._check(["tests"], via_runner=True)
        self.assertNotEqual(code, 0, output)
        self.assertIn("'tests/**'", output)

    def test_existing_file_name_stays_accepted(self) -> None:
        code, output = self._check(["Makefile"])
        self.assertEqual(code, 0, output)

    def test_name_that_exists_nowhere_stays_accepted(self) -> None:
        code, output = self._check(["docs/new-file.md"])
        self.assertEqual(code, 0, output)

    def test_decision_reads_the_pinned_revision_not_the_worktree(self) -> None:
        # `tests` is a directory at the pinned commit; the worktree no longer has it.
        _git(self.repo, "rm", "-q", "-r", "tests")
        code, output = self._check(["tests"], revision=self.head)
        self.assertNotEqual(code, 0, output)
        self.assertIn(self.head, output)

    def test_pinned_revision_missing_from_the_checkout_fails_closed(self) -> None:
        code, output = self._check(["Makefile"], revision="0" * 40)
        self.assertNotEqual(code, 0, output)
        self.assertIn("has no commit", output)

    def test_without_a_tree_for_the_target_nothing_changes(self) -> None:
        source = _source_with_scope(["tests"])
        compiler = _load(
            "compile_campaign_source_slashless", PE_ROOT / "scripts/compile_campaign_source.py"
        )
        self.assertIsInstance(compiler.preflight_campaign_source_document(source), list)
        other = {"quantum-l9/some-other-repo": self.repo}
        self.assertIsInstance(
            compiler.preflight_campaign_source_document(source, target_trees=other), list
        )


if __name__ == "__main__":
    unittest.main()
