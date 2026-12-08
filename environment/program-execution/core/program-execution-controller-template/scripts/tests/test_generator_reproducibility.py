"""Declared generators: reproducible at verify, network by name (lane PEC-GENERATORS).

Spec: docs/campaigns/ci-core-analyze-01/lanes/PEC-GENERATORS.md. Through the real
`register-contract` -> `run-generator` / `verify` path:

* `pec verify` re-runs every declared generator in a clean checkout of the
  worker's result and requires byte-identity: a generated file the worker
  hand-edited fails `generators_reproducible`, naming the path; one the
  generator reproduces passes.
* A generator reaching a host its `network` list does not declare is refused by
  name, at `run-generator` and at verify (`generator_network`); a declared host
  is not a refusal.
* A generator command that is also a validation command is refused when the
  Source Contract is registered.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from helpers import (
    CONTROLLER_ROOT,
    SCRIPTS,
    cleanup_worktree,
    commit_candidate,
    make_blueprint,
    make_repo,
    run_cli,
    source_contract,
    write_json,
)

TASK = "TASK-001"
OUTPUT = "docs/result.txt"
GENERATED = "gen/out.txt"
NET_HOST = "pkg.example.invalid"

GEN_OUT = (
    "from pathlib import Path\n"
    "Path('gen').mkdir(exist_ok=True)\n"
    "Path('gen/out.txt').write_text('generated\\n')\n"
)
# Reaches a package index the way pip and uv do (proxy environment), tolerates
# the refusal, and still writes its output: the run is refused by the network
# rule, never by a crash.
GEN_NET = (
    "import urllib.request\n"
    "from pathlib import Path\n"
    "try:\n"
    f"    urllib.request.urlopen('http://{NET_HOST}/simple/', timeout=10).read()\n"
    "except Exception:\n"
    "    pass\n"
    "Path('gen').mkdir(exist_ok=True)\n"
    "Path('gen/out.txt').write_text('generated\\n')\n"
)
GEN_FAIL = "import sys\nsys.exit(3)\n"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _seed(repo: Path) -> None:
    files = {
        "tools/gen_out.py": GEN_OUT,
        "tools/gen_net.py": GEN_NET,
        "tools/gen_fail.py": GEN_FAIL,
        ".gitignore": "*.cache\n",
    }
    for rel, content in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    _git(repo, "add", *files)
    _git(repo, "commit", "-q", "-m", "seed generators")


def _pec(*args: str) -> tuple[int, dict[str, Any]]:
    env = {**os.environ, "L9_ALLOW_PEC_DIRECT": "1"}
    completed = subprocess.run(
        [sys.executable, str(SCRIPTS / "pec.py"), *args],
        cwd=CONTROLLER_ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=120,
        env=env,
    )
    return completed.returncode, json.loads(completed.stdout or "{}")


class _Task:
    """A registered, started task whose contract declares `generators`."""

    def __init__(self, temp: Path, generators: list[dict[str, Any]]) -> None:
        blueprint = make_blueprint(temp / "blueprint")
        self.repo = make_repo(temp / "repo")
        _seed(self.repo)
        self.temp = temp
        self.workspace = temp / "runtime"
        ws = str(self.workspace)
        run_cli("bootstrap", "--workspace", ws, "--blueprint", str(blueprint))
        run_cli("reconcile", "--workspace", ws, "--repository", f"repo-a={self.repo}")
        contract = source_contract(TASK, OUTPUT)
        contract["writable_paths"] = [OUTPUT, "gen/**"]
        contract["generators"] = generators
        path = write_json(temp / "source.json", contract)
        run_cli(
            "register-contract", TASK, "--workspace", ws,
            "--file", str(path), "--actor", "operator",
        )  # fmt: skip
        run_cli("claim", TASK, "--workspace", ws, "--holder", "worker")
        prepared = run_cli("prepare", TASK, "--workspace", ws)
        self.rendered = run_cli("render-contract", TASK, "--workspace", ws)
        run_cli("start", TASK, "--workspace", ws, "--actor", "worker")
        self.worktree = Path(prepared["worktree"])

    def write(self, files: dict[str, str]) -> None:
        for rel, content in files.items():
            target = self.worktree / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

    def verify(self, changed: list[str]) -> dict[str, Any]:
        contract = json.loads(Path(self.rendered["contract"]).read_text(encoding="utf-8"))
        receipt = {
            "schema": "program-execution-controller.attempt-receipt.v2",
            "task_id": TASK,
            "contract_digest": contract["contract_digest"],
            "program_digest": contract["program_digest"],
            "base_sha": contract["base_sha"],
            "candidate_sha": None,
            "changed_files": sorted(changed),
            "validation_results": [
                {"command": c, "status": "PASS", "exit_code": 0, "evidence": "worker"}
                for c in contract["validation_commands"]
            ],
            "produced_evidence": [],
            "residual_unknowns": [],
            "claimed_status": "completed",
        }
        path = write_json(self.temp / "attempt.json", receipt)
        ws = str(self.workspace)
        run_cli("record-attempt", TASK, "--workspace", ws, "--receipt", str(path))
        commit_candidate(self.worktree)
        return run_cli("verify", TASK, "--workspace", ws)

    def close(self) -> None:
        cleanup_worktree(self.repo, self.workspace, TASK)


class GeneratorReproducibility(unittest.TestCase):
    def _verify(
        self, generators: list[dict[str, Any]], generated: str | None
    ) -> tuple[dict[str, Any], _Task]:
        raw = TemporaryDirectory()
        self.addCleanup(raw.cleanup)
        task = _Task(Path(raw.name), generators)
        self.addCleanup(task.close)
        files = {OUTPUT: "ok\n"}
        if generated is not None:
            files[GENERATED] = generated
        task.write(files)
        return task.verify(list(files)), task

    def _findings(self, result: dict[str, Any], gate: str) -> list[dict[str, str]]:
        return [item for item in result["declared_check_findings"] if item["gate"] == gate]

    def test_a_reproducible_generated_file_passes(self) -> None:
        result, _task = self._verify(
            [{"command": "python3 tools/gen_out.py", "outputs": ["gen/**"]}], "generated\n"
        )
        self.assertEqual(result["gates"]["generators_reproducible"], "PASS", result)
        self.assertEqual(result["verdict"], "PASSED_LOCAL", result["gates"])
        self.assertEqual(result["declared_check_findings"], [])

    def test_a_hand_edited_generated_file_fails_naming_the_path(self) -> None:
        result, task = self._verify(
            [{"command": "python3 tools/gen_out.py", "outputs": ["gen/**"]}], "hand edited\n"
        )
        self.assertEqual(result["gates"]["generators_reproducible"], "FAIL", result["gates"])
        self.assertEqual(result["verdict"], "FAILED")
        findings = self._findings(result, "generators_reproducible")
        self.assertEqual([item["path"] for item in findings], [GENERATED], findings)
        self.assertIn("python3 tools/gen_out.py", findings[0]["detail"])
        # The proof ran in a clean checkout: the worker's file is untouched.
        self.assertEqual((task.worktree / GENERATED).read_text(encoding="utf-8"), "hand edited\n")

    def test_a_generated_file_the_worker_never_wrote_fails(self) -> None:
        result, _task = self._verify(
            [{"command": "python3 tools/gen_out.py", "outputs": ["gen/**"]}], None
        )
        findings = self._findings(result, "generators_reproducible")
        self.assertEqual([item["path"] for item in findings], [GENERATED], findings)

    def test_a_generator_that_fails_in_the_clean_checkout_fails_verify(self) -> None:
        result, _task = self._verify(
            [{"command": "python3 tools/gen_fail.py", "outputs": ["gen/**"]}], None
        )
        self.assertEqual(result["gates"]["generators_reproducible"], "FAIL", result["gates"])
        findings = self._findings(result, "generators_reproducible")
        self.assertTrue(findings and "exited 3" in findings[0]["detail"], findings)

    def test_no_declared_generator_adds_no_generator_gate(self) -> None:
        result, _task = self._verify([], None)
        self.assertNotIn("generators_reproducible", result["gates"])
        self.assertNotIn("generator_network", result["gates"])

    def test_an_undeclared_network_need_fails_verify_by_name(self) -> None:
        result, _task = self._verify(
            [{"command": "python3 tools/gen_net.py", "outputs": ["gen/**"]}], "generated\n"
        )
        self.assertEqual(result["gates"]["generator_network"], "FAIL", result["gates"])
        findings = self._findings(result, "generator_network")
        self.assertTrue(findings, result["declared_check_findings"])
        self.assertIn(NET_HOST, findings[0]["detail"])
        self.assertIn("python3 tools/gen_net.py", findings[0]["detail"])

    def test_a_declared_network_host_is_not_a_refusal(self) -> None:
        result, _task = self._verify(
            [
                {
                    "command": "python3 tools/gen_net.py",
                    "outputs": ["gen/**"],
                    "network": [NET_HOST],
                }
            ],
            "generated\n",
        )
        self.assertEqual(result["gates"]["generator_network"], "PASS", result["gates"])
        self.assertEqual(result["gates"]["generators_reproducible"], "PASS", result["gates"])


class GeneratorNetworkAtRunGenerator(unittest.TestCase):
    def _task(self, generators: list[dict[str, Any]]) -> _Task:
        raw = TemporaryDirectory()
        self.addCleanup(raw.cleanup)
        task = _Task(Path(raw.name), generators)
        self.addCleanup(task.close)
        return task

    def test_an_undeclared_network_need_is_refused_by_name(self) -> None:
        task = self._task([{"command": "python3 tools/gen_net.py", "outputs": ["gen/**"]}])
        code, payload = _pec(
            "run-generator", TASK, "--workspace", str(task.workspace), "--generator", "0"
        )
        self.assertNotEqual(code, 0, payload)
        self.assertTrue(payload["error"].startswith("GENERATOR_NETWORK_UNDECLARED"), payload)
        self.assertIn(NET_HOST, payload["error"])
        self.assertIn("python3 tools/gen_net.py", payload["error"])
        _code, attributions = _pec("attributions", TASK, "--workspace", str(task.workspace))
        self.assertEqual(attributions["attributed"], [])

    def test_a_declared_network_host_runs_and_is_attributed(self) -> None:
        task = self._task(
            [{"command": "python3 tools/gen_net.py", "outputs": ["gen/**"], "network": [NET_HOST]}]
        )
        code, record = _pec(
            "run-generator", TASK, "--workspace", str(task.workspace), "--generator", "0"
        )
        self.assertEqual(code, 0, record)
        self.assertEqual([item["path"] for item in record["outputs"]], [GENERATED])
        self.assertEqual(record["network"], [NET_HOST])


class GeneratorDeclarationRefusals(unittest.TestCase):
    def _register(self, generators: list[dict[str, Any]], expect: int) -> dict[str, Any]:
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            blueprint = make_blueprint(temp / "blueprint")
            repo = make_repo(temp / "repo")
            workspace = temp / "runtime"
            ws = str(workspace)
            run_cli("bootstrap", "--workspace", ws, "--blueprint", str(blueprint))
            run_cli("reconcile", "--workspace", ws, "--repository", f"repo-a={repo}")
            contract = source_contract(TASK, OUTPUT)
            contract["writable_paths"] = [OUTPUT, "gen/**"]
            contract["generators"] = generators
            path = write_json(temp / "source.json", contract)
            return run_cli(
                "register-contract", TASK, "--workspace", ws,
                "--file", str(path), "--actor", "operator", expect=expect,
            )  # fmt: skip

    def test_a_generator_that_is_also_a_validation_command_is_refused(self) -> None:
        validation = source_contract(TASK, OUTPUT)["validation_commands"][0]
        # Equal as argv (shlex tokens), whatever the spacing between tokens.
        for command in (validation, "  " + validation.replace("python3 -c", "python3   -c") + " "):
            with self.subTest(command=command):
                result = self._register([{"command": command, "outputs": ["gen/**"]}], expect=2)
                self.assertEqual(result["error_type"], "ContractError")
                self.assertIn("validation command", result["error"])

    def test_malformed_network_declarations_are_refused(self) -> None:
        for network in ([], ["https://pkg.example.invalid"], ["*.example.com"], ["a b"], [""]):
            with self.subTest(network=network):
                result = self._register(
                    [
                        {
                            "command": "python3 tools/gen_out.py",
                            "outputs": ["gen/**"],
                            "network": network,
                        }
                    ],
                    expect=2,
                )
                self.assertEqual(result["error_type"], "ContractError")
                self.assertIn("network", result["error"])

    def test_a_well_formed_network_declaration_registers(self) -> None:
        self._register(
            [{"command": "python3 tools/gen_out.py", "outputs": ["gen/**"], "network": [NET_HOST]}],
            expect=0,
        )


if __name__ == "__main__":
    unittest.main()
