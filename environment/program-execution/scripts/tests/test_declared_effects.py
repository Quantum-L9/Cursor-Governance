"""P1-F at the worker effect hook: declared composites and task-private scratch.

Codex review on #1502 found two false refusals the permission renderer alone
could not fix, because `ProgramBoundEffectAuthorizer` judges every effect again:

1. a composite of declared commands (`a && b`) was refused as a whole by the
   validation grammar, although the host allowed it part by part;
2. a write into the task's scratch directory was refused as "outside the
   worktree", so the scratch grant could never be used.

Both are fixed without widening anything else. Each test below runs in both
directions: what is now admitted, and the neighbouring cases that must still
be refused.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

_PE_ROOT = Path(__file__).resolve().parents[2]
_GOV_ROOT = _PE_ROOT.parents[1]
_HERE = _PE_ROOT / "integrations" / "autonomy-control-plane"
# APPEND, never insert(0): see peer_execution.imports.pe_script.
for _root in (_GOV_ROOT, _PE_ROOT):
    if str(_root) not in sys.path:
        sys.path.append(str(_root))

from adapters.common.imports import load_module  # noqa: E402

# The live-authorizer fixtures (a canonical Program parent built by the
# Controller's own StateDB, and a real grant) are the bridge suite's; reuse
# them rather than fork a second copy that could drift.
_bridge = load_module(_HERE / "tests" / "test_bridge.py", "pes_test_declared_effects_bridge")

DECLARED = ["python3 tools/build_rehearsal_venv.py && pytest -q tests/rehearsal"]


def _program_authority():
    return load_module(_HERE / "program_authority.py", "pes_test_declared_program_authority")


def _digest(rendered: dict[str, object]) -> str:
    """The Controller's `digest_object`, over the rendered body."""
    body = {key: value for key, value in rendered.items() if key != "contract_digest"}
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _bound(workspace: Path, *, declared: list[str] | None = None):
    """A live Program parent whose rendered contract declares `declared`."""
    contract = _bridge._mutating_contract()
    if declared is not None:
        contract["allowed_commands"] = declared
    contract["contract_digest"] = _digest(contract)
    rendered = workspace / "contracts" / "rendered" / f"{contract['task_id']}.json"
    rendered.parent.mkdir(parents=True, exist_ok=True)
    rendered.write_text(json.dumps(contract), encoding="utf-8")
    _bridge._bind_program_parent(workspace, contract)
    grant = _bridge._grant().grant_task_mutation(_GOV_ROOT, workspace, contract, attempt_number=1)
    worktree = workspace / "worktrees" / str(contract["task_id"])
    (worktree / "docs").mkdir(parents=True, exist_ok=True)
    module = _program_authority()
    base = str(contract["base_sha"])
    authorizer = module.ProgramBoundEffectAuthorizer(
        grant["autonomy_authority"], head_reader=lambda _worktree: base
    )
    return module, grant, rendered, authorizer


class DeclaredCompositeGrammarTests(unittest.TestCase):
    """`canonical_shell_capability` on its own: the grammar half of finding 1."""

    def setUp(self) -> None:
        self.module = _program_authority()

    def test_all_declared_composite_is_test_run(self) -> None:
        self.assertEqual(
            self.module.canonical_shell_capability(DECLARED[0], tuple(DECLARED)), "test.run"
        )

    def test_declared_components_combine_in_any_order(self) -> None:
        # The host grants each component as its own rule, so the effect hook
        # judges components, not whole declared strings.
        self.assertEqual(
            self.module.canonical_shell_capability(
                "pytest -q tests/rehearsal && python3 tools/build_rehearsal_venv.py",
                tuple(DECLARED),
            ),
            "test.run",
        )

    def test_one_undeclared_component_is_refused(self) -> None:
        with self.assertRaises(self.module.ProgramAuthorityError) as caught:
            self.module.canonical_shell_capability(
                "python3 tools/build_rehearsal_venv.py && pytest -q", tuple(DECLARED)
            )
        self.assertIn("SHELL_COMPONENT_UNDECLARED", str(caught.exception))

    def test_composite_without_declaration_is_refused(self) -> None:
        with self.assertRaises(self.module.ProgramAuthorityError) as caught:
            self.module.canonical_shell_capability(DECLARED[0])
        self.assertIn("SHELL_COMPONENT_UNDECLARED", str(caught.exception))

    def test_operators_outside_the_grammar_are_refused(self) -> None:
        declared = tuple(DECLARED)
        for command in (
            "python3 tools/build_rehearsal_venv.py ; pytest -q tests/rehearsal",
            "python3 tools/build_rehearsal_venv.py | pytest -q tests/rehearsal",
            "python3 tools/build_rehearsal_venv.py || pytest -q tests/rehearsal",
            "python3 tools/build_rehearsal_venv.py & pytest -q tests/rehearsal",
            "python3 tools/build_rehearsal_venv.py &&& pytest -q tests/rehearsal",
            "python3 tools/build_rehearsal_venv.py && $(pytest -q tests/rehearsal)",
            "python3 tools/build_rehearsal_venv.py && `pytest -q tests/rehearsal`",
            "python3 tools/build_rehearsal_venv.py > out && pytest -q tests/rehearsal",
            "python3 tools/build_rehearsal_venv.py &&",
            "&& pytest -q tests/rehearsal",
        ):
            with self.subTest(command=command):
                with self.assertRaises(self.module.ProgramAuthorityError):
                    self.module.canonical_shell_capability(command, declared)

    def test_declared_component_must_still_pass_the_grammar(self) -> None:
        # A declaration cannot launder a command the grammar refuses.
        declared = ("pytest -q && git push origin HEAD",)
        with self.assertRaises(self.module.ProgramAuthorityError) as caught:
            self.module.canonical_shell_capability("pytest -q && git push origin HEAD", declared)
        self.assertIn("SHELL_COMMAND_NOT_CANONICAL", str(caught.exception))

    def test_single_commands_keep_their_existing_rule(self) -> None:
        self.assertEqual(self.module.canonical_shell_capability("pytest -q"), "test.run")
        with self.assertRaises(self.module.ProgramAuthorityError):
            self.module.canonical_shell_capability("git push origin HEAD", tuple(DECLARED))


class DeclaredCompositeAuthorizerTests(unittest.TestCase):
    """The live authorizer reads the declaration from the verified contract."""

    def test_declared_composite_passes_the_effect_grammar(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _module, _grant, _rendered, authorizer = _bound(Path(raw), declared=DECLARED)
            single = authorizer.authorize(tool_name="Bash", arguments={"command": "pytest -q"})
            composite = authorizer.authorize(tool_name="Bash", arguments={"command": DECLARED[0]})
            # The composite now gets exactly the verdict a single validation
            # command gets: it is no longer refused before the gateway is asked.
            self.assertEqual(composite.capability, "test.run")
            self.assertTrue(single.allowed, single.message)
            self.assertTrue(composite.allowed, composite.message)
            self.assertEqual(composite.code, single.code)

    def test_undeclared_component_is_refused_by_the_authorizer(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _module, _grant, _rendered, authorizer = _bound(Path(raw), declared=DECLARED)
            decision = authorizer.authorize(
                tool_name="Bash",
                arguments={"command": "python3 tools/build_rehearsal_venv.py && pytest -q"},
            )
            self.assertFalse(decision.allowed)
            self.assertEqual(decision.code, "SHELL_COMPONENT_UNDECLARED")

    def test_a_contract_that_does_not_match_the_recorded_digest_declares_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _module, _grant, rendered, authorizer = _bound(Path(raw), declared=DECLARED)
            tampered = json.loads(rendered.read_text(encoding="utf-8"))
            tampered["allowed_commands"] = [*DECLARED, "pytest -q && pytest -x"]
            rendered.write_text(json.dumps(tampered), encoding="utf-8")
            decision = authorizer.authorize(
                tool_name="Bash", arguments={"command": "pytest -q && pytest -x"}
            )
            self.assertFalse(decision.allowed)
            self.assertEqual(decision.code, "CONTRACT_DIGEST_MISMATCH")

    def test_missing_contract_refuses_composites(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            _module, _grant, rendered, authorizer = _bound(Path(raw), declared=DECLARED)
            rendered.unlink()
            decision = authorizer.authorize(tool_name="Bash", arguments={"command": DECLARED[0]})
            self.assertFalse(decision.allowed)
            self.assertEqual(decision.code, "CONTRACT_UNREADABLE")


class TaskScratchTests(unittest.TestCase):
    """Finding 3: this attempt's scratch is writable, nothing beside it is."""

    def _scratch(self, module, grant) -> Path:
        authority = grant["autonomy_authority"]
        scratch = module.worker_scratch_path(
            authority["workspace"], authority["task_id"], int(authority["attempt_number"])
        )
        scratch.mkdir(parents=True, exist_ok=True)
        return scratch

    def test_scratch_path_is_derived_from_recorded_authority(self) -> None:
        module = _program_authority()
        with tempfile.TemporaryDirectory() as raw:
            workspace = Path(raw).resolve()
            self.assertEqual(
                module.worker_scratch_path(workspace, "TASK-1", 2),
                workspace / "runtime" / "worker-scratch" / "TASK-1" / "attempt-002",
            )
            # A task id cannot steer the path anywhere but one directory level.
            self.assertEqual(
                module.worker_scratch_path(workspace, "../../etc", 1).parent.parent,
                workspace / "runtime" / "worker-scratch",
            )

    def test_this_attempts_scratch_is_writable_and_readable(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            module, grant, _rendered, authorizer = _bound(Path(raw))
            scratch = self._scratch(module, grant)
            for tool_name in ("Write", "Edit", "Read"):
                with self.subTest(tool_name=tool_name):
                    decision = authorizer.authorize(
                        tool_name=tool_name,
                        arguments={
                            "file_path": str(scratch / "venv" / "notes.txt"),
                            "content": "x",
                        },
                    )
                    self.assertTrue(decision.allowed, decision.message)
                    self.assertEqual(decision.code, "TASK_SCRATCH")

    def test_everything_beside_this_scratch_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            module, grant, _rendered, authorizer = _bound(Path(raw))
            scratch = self._scratch(module, grant)
            other_task = scratch.parent.parent / "TASK-OTHER" / "attempt-001"
            other_attempt = scratch.parent / "attempt-002"
            other_task.mkdir(parents=True)
            other_attempt.mkdir(parents=True)
            for path in (
                other_task / "notes.txt",
                other_attempt / "notes.txt",
                Path("/tmp/notes.txt"),
                scratch.parent / "notes.txt",
                Path(f"{scratch}/../attempt-002/notes.txt"),
                Path(raw) / "runtime" / "state.sqlite",
            ):
                with self.subTest(path=str(path)):
                    decision = authorizer.authorize(
                        tool_name="Write", arguments={"file_path": str(path), "content": "x"}
                    )
                    self.assertFalse(decision.allowed)
                    self.assertNotEqual(decision.code, "TASK_SCRATCH")

    def test_a_symlink_out_of_scratch_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            module, grant, _rendered, authorizer = _bound(Path(raw))
            scratch = self._scratch(module, grant)
            outside = Path(raw) / "outside"
            outside.mkdir()
            (scratch / "escape").symlink_to(outside, target_is_directory=True)
            (scratch / "leaf").symlink_to(outside / "file.txt")
            for path in (scratch / "escape" / "file.txt", scratch / "leaf"):
                with self.subTest(path=str(path)):
                    decision = authorizer.authorize(
                        tool_name="Write", arguments={"file_path": str(path), "content": "x"}
                    )
                    self.assertFalse(decision.allowed)
                    self.assertNotEqual(decision.code, "TASK_SCRATCH")

    def test_a_linked_scratch_root_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            module, grant, _rendered, authorizer = _bound(Path(raw))
            scratch = self._scratch(module, grant)
            scratch.rmdir()
            outside = Path(raw) / "outside"
            outside.mkdir()
            scratch.symlink_to(outside, target_is_directory=True)
            decision = authorizer.authorize(
                tool_name="Write",
                arguments={"file_path": str(scratch / "notes.txt"), "content": "x"},
            )
            self.assertFalse(decision.allowed)
            self.assertNotEqual(decision.code, "TASK_SCRATCH")

    def test_scratch_admits_no_capability_beyond_read_and_write(self) -> None:
        module = _program_authority()
        self.assertEqual(
            module.SCRATCH_CAPABILITIES, frozenset({"repository.read", "repository.write_scoped"})
        )
        with tempfile.TemporaryDirectory() as raw:
            module, grant, _rendered, authorizer = _bound(Path(raw))
            scratch = self._scratch(module, grant)
            decision = authorizer.authorize(
                tool_name="git_commit", arguments={"path": str(scratch)}
            )
            self.assertFalse(decision.allowed)
            self.assertEqual(decision.code, "CAPABILITY_NOT_EFFECT_AUTHORIZABLE")


if __name__ == "__main__":
    unittest.main()
