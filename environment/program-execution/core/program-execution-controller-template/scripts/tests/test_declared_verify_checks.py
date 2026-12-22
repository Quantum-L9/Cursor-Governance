"""Declared verify checks (lane PE-B, campaign ci-core-analyze-01).

Spec: docs/campaigns/ci-core-analyze-01/lanes/PE-B.md. Each check has a pass
case and a fail case through the real `register-contract` -> `verify` path:

* invariant_paths (#1449): goldens stay byte-identical; checked before any
  validation command runs, so a broken golden leaves validation BLOCKED.
* git_blob_equals (#1450): a file equals git rev:path; an unresolved source is
  FAIL, never skipped.
* pins_resolvable (#1465): a sha256 digest or uses:@sha the change adds must be
  in the base tree or in declared_pins.
* scratch_paths (#1467): a changed scratch-named file fails unless
  writable_paths names it exactly.

A malformed declaration is refused when the Source Contract is registered.
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from helpers import (
    SCRIPTS,
    cleanup_worktree,
    commit_candidate,
    make_blueprint,
    make_repo,
    run_cli,
    source_contract,
    write_json,
)

sys.path.insert(0, str(SCRIPTS))
from pec.controller import scratch_named  # noqa: E402

TASK = "TASK-001"
OUTPUT = "docs/result.txt"
GOLDEN = "goldens/registry.golden.json"
PIN_IN_BASE = "1" * 64
PIN_DECLARED = "2" * 64
PIN_FABRICATED = "3" * 64
SHA_IN_BASE = "4" * 40
SHA_FABRICATED = "5" * 40


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _seed(repo: Path) -> str:
    files = {
        GOLDEN: '{"registry": ["a", "b"]}\n',
        "authority/ok.txt": "ok\n",
        "authority/other.txt": "not ok\n",
        "locks/known.txt": f"sha256:{PIN_IN_BASE}\nuses: acme/act@{SHA_IN_BASE}\n",
    }
    for rel, content in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    _git(repo, "add", *files)
    _git(repo, "commit", "-q", "-m", "seed")
    return _git(repo, "rev-parse", "HEAD")


def _bootstrap(temp: Path) -> tuple[Path, Path, str]:
    """A seeded repository reconciled into a fresh controller workspace."""
    blueprint = make_blueprint(temp / "blueprint")
    repo = make_repo(temp / "repo")
    base = _seed(repo)
    workspace = temp / "runtime"
    run_cli("bootstrap", "--workspace", str(workspace), "--blueprint", str(blueprint))
    run_cli("reconcile", "--workspace", str(workspace), "--repository", f"repo-a={repo}")
    return repo, workspace, base


class DeclaredVerifyChecks(unittest.TestCase):
    def _run(
        self,
        *,
        declared: dict[str, Any] | None = None,
        writable: list[str] | None = None,
        writes: dict[str, str] | None = None,
        source_for: Any = None,
    ) -> dict[str, Any]:
        """Register a contract, write `writes` plus the passing output, verify."""
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            repo, workspace, base = _bootstrap(temp)
            contract = source_contract(TASK, OUTPUT)
            contract["writable_paths"] = writable or [OUTPUT]
            contract.update(declared or {})
            if source_for is not None:
                contract.update(source_for(base))
            path = write_json(temp / "source.json", contract)
            run_cli(
                "register-contract", TASK, "--workspace", str(workspace),
                "--file", str(path), "--actor", "operator",
            )  # fmt: skip
            run_cli("claim", TASK, "--workspace", str(workspace), "--holder", "worker")
            prepared = run_cli("prepare", TASK, "--workspace", str(workspace))
            rendered = run_cli("render-contract", TASK, "--workspace", str(workspace))
            run_cli("start", TASK, "--workspace", str(workspace), "--actor", "worker")
            worktree = Path(prepared["worktree"])
            everything = {OUTPUT: "ok\n", **(writes or {})}
            for rel, content in everything.items():
                target = worktree / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            rendered_contract = json.loads(Path(rendered["contract"]).read_text(encoding="utf-8"))
            receipt = {
                "schema": "program-execution-controller.attempt-receipt.v2",
                "task_id": TASK,
                "contract_digest": rendered_contract["contract_digest"],
                "program_digest": rendered_contract["program_digest"],
                "base_sha": rendered_contract["base_sha"],
                "candidate_sha": None,
                "changed_files": sorted(everything),
                "validation_results": [
                    {"command": c, "status": "PASS", "exit_code": 0, "evidence": "worker"}
                    for c in rendered_contract["validation_commands"]
                ],
                "produced_evidence": [],
                "residual_unknowns": [],
                "claimed_status": "completed",
            }
            receipt_path = write_json(temp / "attempt.json", receipt)
            run_cli(
                "record-attempt",
                TASK,
                "--workspace",
                str(workspace),
                "--receipt",
                str(receipt_path),
            )
            try:
                commit_candidate(worktree)
                return run_cli("verify", TASK, "--workspace", str(workspace))
            finally:
                cleanup_worktree(repo, workspace, TASK)

    def _assert_passes(self, result: dict[str, Any], gate: str) -> None:
        self.assertEqual(result["gates"][gate], "PASS", result["declared_check_findings"])
        self.assertEqual(result["verdict"], "PASSED_LOCAL", result["gates"])
        self.assertEqual(result["declared_check_findings"], [])

    def _assert_fails(self, result: dict[str, Any], gate: str, path: str) -> list[dict]:
        self.assertEqual(result["gates"][gate], "FAIL", result["gates"])
        self.assertEqual(result["verdict"], "FAILED")
        findings = [item for item in result["declared_check_findings"] if item["gate"] == gate]
        self.assertEqual([item["path"] for item in findings], [path], findings)
        return findings

    # ------------------------------------------------------------- invariant_paths (#1449)

    def test_untouched_golden_passes_the_invariant(self) -> None:
        result = self._run(declared={"invariant_paths": [GOLDEN]})
        self._assert_passes(result, "invariant_paths")

    def test_changed_golden_fails_before_validation_runs(self) -> None:
        result = self._run(
            declared={"invariant_paths": [GOLDEN]},
            writable=[OUTPUT, GOLDEN],
            writes={GOLDEN: '{"registry": ["a"]}\n'},
        )
        self._assert_fails(result, "invariant_paths", GOLDEN)
        # The suite never ran against a tree already known to be wrong.
        self.assertEqual(result["gates"]["validation"], "BLOCKED")
        self.assertEqual(result["validations"], [])
        self.assertEqual(result["dod_gates"]["validation_honest"], "FAIL")

    def test_invariant_absent_at_base_is_unresolved_not_passed(self) -> None:
        result = self._run(declared={"invariant_paths": ["goldens/never-existed.json"]})
        findings = self._assert_fails(result, "invariant_paths", "goldens/never-existed.json")
        self.assertIn("unresolved", findings[0]["detail"])

    # ------------------------------------------------------------- git_blob_equals (#1450)

    def test_file_equal_to_the_git_blob_passes(self) -> None:
        result = self._run(
            source_for=lambda base: {
                "git_blob_equals": [
                    {"path": OUTPUT, "source": f"git:repo-a@{base}:authority/ok.txt"}
                ]
            }
        )
        self._assert_passes(result, "git_blob_equals")

    def test_file_differing_from_the_git_blob_fails(self) -> None:
        result = self._run(
            source_for=lambda base: {
                "git_blob_equals": [
                    {"path": OUTPUT, "source": f"git:repo-a@{base}:authority/other.txt"}
                ]
            }
        )
        findings = self._assert_fails(result, "git_blob_equals", OUTPUT)
        self.assertIn("hashes to blob", findings[0]["detail"])

    def test_unresolved_blob_source_is_fail_never_skipped(self) -> None:
        for source in (
            "git:repo-a@" + "0" * 40 + ":authority/ok.txt",  # unknown revision
            "git:repo-a@HEAD:authority/missing.txt",  # unknown path
            "git:acme/undeclared@HEAD:authority/ok.txt",  # undeclared repository
        ):
            with self.subTest(source=source):
                result = self._run(
                    declared={"git_blob_equals": [{"path": OUTPUT, "source": source}]}
                )
                findings = self._assert_fails(result, "git_blob_equals", OUTPUT)
                self.assertIn("does not resolve", findings[0]["detail"])

    # ------------------------------------------------------------- pins_resolvable (#1465)

    def test_pins_from_the_base_tree_or_declared_pins_pass(self) -> None:
        result = self._run(
            declared={"declared_pins": [f"sha256:{PIN_DECLARED}"]},
            writable=[OUTPUT, "locks/new.txt"],
            writes={
                "locks/new.txt": (
                    f"sha256:{PIN_IN_BASE}\nsha256:{PIN_DECLARED}\n"
                    f"      uses: acme/act@{SHA_IN_BASE}\n"
                )
            },
        )
        self._assert_passes(result, "pins_resolvable")

    def test_fabricated_digest_fails(self) -> None:
        result = self._run(
            writable=[OUTPUT, "locks/new.txt"],
            writes={"locks/new.txt": f"image@sha256:{PIN_FABRICATED}\n"},
        )
        findings = self._assert_fails(result, "pins_resolvable", "locks/new.txt")
        self.assertIn(PIN_FABRICATED, findings[0]["detail"])

    def test_fabricated_uses_pin_fails(self) -> None:
        result = self._run(
            writable=[OUTPUT, ".github/workflows/ci.yml"],
            writes={".github/workflows/ci.yml": f"steps:\n  - uses: acme/act@{SHA_FABRICATED}\n"},
        )
        findings = self._assert_fails(result, "pins_resolvable", ".github/workflows/ci.yml")
        self.assertIn(SHA_FABRICATED, findings[0]["detail"])

    # ------------------------------------------------------------- scratch_paths (#1467)

    def test_scratch_named_file_named_by_writable_paths_passes(self) -> None:
        result = self._run(
            writable=[OUTPUT, "docs/scratch_notes.md"],
            writes={"docs/scratch_notes.md": "kept on purpose\n"},
        )
        self._assert_passes(result, "scratch_paths")

    def test_scratch_named_file_under_a_glob_scope_fails(self) -> None:
        result = self._run(writable=["docs/**"], writes={"docs/tmp_probe.py": "print(1)\n"})
        self._assert_fails(result, "scratch_paths", "docs/tmp_probe.py")

    def test_scratch_name_classifier(self) -> None:
        for path in (
            "scratch.py", "src/tmp_parser.py", "tools/wip-gen.py", "a/b/registry_old.py",
            "x/test_scratch.py", "notes.md.bak", "patch.rej", "x/untitled1.py",
            "scratch/anything.py", "a/tmp/b.json", "config.yaml~",
        ):  # fmt: skip
            with self.subTest(path=path):
                self.assertTrue(scratch_named(path))
        for path in (
            "docs/result.txt", "template.py", "temporal/clock.py", "wipe.py",
            "goldens/registry.golden.json", "src/attempts.py", "tmpl/x.py", "contemporary.md",
        ):  # fmt: skip
            with self.subTest(path=path):
                self.assertFalse(scratch_named(path))

    # ------------------------------------------------------------- malformed declarations

    def test_malformed_declarations_are_refused_at_registration(self) -> None:
        for field, value in (
            ("invariant_paths", ["../escape.json"]),
            ("invariant_paths", ["goldens/*.json"]),
            ("invariant_paths", []),
            ("git_blob_equals", [{"path": OUTPUT, "source": "repo@rev:path"}]),
            ("git_blob_equals", [{"path": OUTPUT}]),
            ("declared_pins", ["not-a-pin"]),
        ):
            with self.subTest(field=field, value=value), TemporaryDirectory() as raw:
                temp = Path(raw)
                _repo, workspace, _base = _bootstrap(temp)
                contract = source_contract(TASK, OUTPUT)
                contract[field] = value
                path = write_json(temp / "source.json", contract)
                result = run_cli(
                    "register-contract", TASK, "--workspace", str(workspace),
                    "--file", str(path), "--actor", "operator", expect=2,
                )  # fmt: skip
                self.assertEqual(result["error_type"], "ContractError")
                self.assertIn(field, result["error"])


# --- auditor-contributed criteria (audit of PR #1627 @ b9da60b3, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). #1450 / L9-CORRECTNESS-001: git_blob_equals proves a
# file equals a declared source. For the task's own repository the source revision resolves
# in the task worktree, whose HEAD and branch refs the worker moves, so a mutable revision
# (HEAD, a branch) lets the candidate define its own expected blob. A worker that commits a
# forged file and has it compared with HEAD:<same path> must not pass. The case below passed
# at the audited head. The producer satisfies it by changing the candidate, never by editing
# this section.
# AUDITOR-SECTION-BEGIN


class AuditBlobSourceIsNotTheCandidate(unittest.TestCase):
    def test_audit_a_worker_commit_does_not_define_the_expected_blob(self) -> None:
        forged = "forged by the worker\n"
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            repo, workspace, _base = _bootstrap(temp)
            contract = source_contract(TASK, OUTPUT)
            contract["writable_paths"] = [OUTPUT]
            contract["git_blob_equals"] = [{"path": OUTPUT, "source": f"git:repo-a@HEAD:{OUTPUT}"}]
            path = write_json(temp / "source.json", contract)
            run_cli(
                "register-contract", TASK, "--workspace", str(workspace),
                "--file", str(path), "--actor", "operator",
            )  # fmt: skip
            run_cli("claim", TASK, "--workspace", str(workspace), "--holder", "worker")
            prepared = run_cli("prepare", TASK, "--workspace", str(workspace))
            rendered = run_cli("render-contract", TASK, "--workspace", str(workspace))
            run_cli("start", TASK, "--workspace", str(workspace), "--actor", "worker")
            worktree = Path(prepared["worktree"])
            (worktree / OUTPUT).parent.mkdir(parents=True, exist_ok=True)
            (worktree / OUTPUT).write_text(forged, encoding="utf-8")
            _git(worktree, "add", OUTPUT)
            _git(worktree, "-c", "user.name=w", "-c", "user.email=w@e.i", "commit", "-qm", "w")
            contract_doc = json.loads(Path(rendered["contract"]).read_text(encoding="utf-8"))
            receipt = {
                "schema": "program-execution-controller.attempt-receipt.v2",
                "task_id": TASK,
                "contract_digest": contract_doc["contract_digest"],
                "program_digest": contract_doc["program_digest"],
                "base_sha": contract_doc["base_sha"],
                "candidate_sha": None,
                "changed_files": [OUTPUT],
                "validation_results": [
                    {"command": c, "status": "PASS", "exit_code": 0, "evidence": "worker"}
                    for c in contract_doc["validation_commands"]
                ],
                "produced_evidence": [],
                "residual_unknowns": [],
                "claimed_status": "completed",
            }
            receipt_path = write_json(temp / "attempt.json", receipt)
            try:
                try:
                    run_cli(
                        "record-attempt", TASK, "--workspace", str(workspace),
                        "--receipt", str(receipt_path),
                    )  # fmt: skip
                    result = run_cli("verify", TASK, "--workspace", str(workspace))
                except AssertionError:
                    return  # the Controller refused the attempt or the contract: not passed
            finally:
                cleanup_worktree(repo, workspace, TASK)
        self.assertNotEqual(result["gates"].get("git_blob_equals"), "PASS", result["gates"])
        self.assertNotEqual(result["verdict"], "PASSED_LOCAL", result["gates"])


# AUDITOR-SECTION-END


# Last, so a script run (the program-execution-controller suite runs each file as
# `python -B <file>`) defines the auditor section's class before unittest collects.
if __name__ == "__main__":
    unittest.main()
