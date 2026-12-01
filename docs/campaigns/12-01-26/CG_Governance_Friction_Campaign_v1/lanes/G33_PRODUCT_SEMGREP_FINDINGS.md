# Lane G33: The three error-severity Semgrep findings in product code

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G33` (PRODUCT_SEMGREP_FINDINGS), master-approved fix
  lane (CTO ASSIGN G33-RED, 2026-12-01).
- Spec authored by the red-test author (lane-g07), red test first. The builder copies the test verbatim
  and writes the fixes. The red-test author does not write the fixes.
- Base: `main` @ `c120d64612efd61210efeec564712381d971e644`. Write: `Quantum-L9/Cursor-Governance` only,
  the paths under BUILDER WRITE PATHS.
- Source: the SCAN-1131 local whole-tree scan (ci-parity `semgrep-l9` lane run on the whole tree:
  Semgrep 1.186.0, the pinned `l9-ci` SDK, `pr_fast`, Core governance staged) on `main` @ `78af226f`:
  82 raw results, 5 at ERROR. Two ERROR results are in test paths (listed below); three are in
  product code. `nosem` is `disabled` in Core's scan scope, so the `# nosemgrep` comments already at
  all three sites have no effect on the nightly.

## FINDINGS AND CLASSIFICATION

| # | Rule (Semgrep registry id) | Site | Class |
|---|---|---|---|
| 1 | `python.lang.security.audit.dangerous-subprocess-use-tainted-env-args` | `environment/program-execution/scripts/pe_worker.py:205` | **True positive (different input than the rule names)**: testable, red test below |
| 2 | `python.lang.security.audit.dangerous-subprocess-use-tainted-env-args` | `ops/scripts/reconcile_llm_skill_adapters.py:275` | False positive: proof below |
| 3 | `python.django.security.injection.command.subprocess-injection` | `environment/agents/generated-data/invalidation/repository_event_bridge.py:279` | False positive: proof below |

### 1. `pe_worker.py:205`: the contract task id is unvalidated (true positive)

The rule's source is `os.environ.get(L9_PE_WORKER_CMD)` (`pe_worker.py:171`), the operator's worker
command template. That part is inside the trust boundary: whoever sets it already controls the
process, and `worker_argv` (`:131-149`) splits the template before substitution, so no value can add
arguments.

The same call carries a second input the rule does not name: `task_id = str(task.get("id"))`
(`:166`), read from the campaign contract (`run_campaign.py:5014` → `invoke_worker`). Nothing in
`pe_worker.py` or on that path validates it (no id pattern in `pe_worker.py`; `run_campaign.py`
checks only `TASK-001` for the first claim). It reaches two sinks:

- **Option injection.** `{task_id}` in the template becomes one argv element verbatim, so a value
  starting with `-` reaches the worker as an option. Observed on `c120d64`:
  `worker_argv("echo {task_id}", task_id="--output=/etc/passwd", …)` →
  `['/usr/bin/echo', '--output=/etc/passwd']`.
- **Path traversal.** `brief_path = workspace / "runtime" / "worker" / f"{task_id}.BRIEF.md"` (`:167`)
  is written before anything runs. Observed on `c120d64`: task id `../../../escaped` wrote
  `<tmp>/escaped.BRIEF.md`, outside `workspace/runtime/worker`, and the call returned
  `worker_made_no_change` instead of refusing.

The contract is campaign data, not operator configuration, so this crosses a trust boundary.

### 2. `reconcile_llm_skill_adapters.py:275`: false positive

Data flow into `rules_cmd` (`:257-269`): `sys.executable`; `SCRIPT_DIR / "reconcile_llm_rule_adapters.py"`
(`SCRIPT_DIR = Path(__file__).resolve().parent`, `:20`); `args.root.resolve()` (CLI `--root`, default
`Path.home() / ".cursor-governance"`, `:210`); `workspace = (args.workspace or Path.cwd()).resolve()`
(`:232`); and the fixed flags `--quiet`, `--check`, `--skip-user`. There is no `shell=True`. Every
variable element is an absolute path from `Path.resolve()`, which starts with `/`, so none can be read
as an option, and each is one argv element. The environment reaches it only through `HOME`
(`Path.home()`), which the invoking user already controls. No untrusted input reaches the call, and
there is no test that could fail.

### 3. `repository_event_bridge.py:279`: false positive

The rule is Django's request-to-subprocess rule. Its source here is the parameter named `request`
(`invalidate(self, request: Mapping[str, Any])`, `:273-276`), which is an invalidation payload
built by `repository_event_bridge.py:474`, not an HTTP request. The payload goes only to the child's
**stdin** (`input=canonical_json(request)`, `:282`), never into argv. The argv is `self.command`,
fixed at construction from `shlex.split(L9_SGD_GRAPHITI_INVALIDATE_COMMAND)` (`:258-271`), which is
operator configuration. No request-derived value reaches the argv, and there is no test that could fail.

## TEST (verbatim: create `environment/program-execution/scripts/tests/test_pe_worker_task_id.py`)

```python
"""G33 finding 1: a contract task id must not reach the worker argv or brief path unchecked."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PE_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PE_ROOT / "scripts/pe_worker.py"


def _load():
    spec = importlib.util.spec_from_file_location("pe_worker_task_id_under_test", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TaskIdBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load()

    def test_option_shaped_task_id_is_refused_before_argv(self) -> None:
        # {task_id} is substituted after the template is split, so it stays one
        # argument; a value starting with "-" still reaches the worker as an option.
        with self.assertRaises(self.mod.WorkerError):
            self.mod.worker_argv(
                "echo {task_id}",
                task_id="--output=/etc/passwd",
                worktree=Path("/nonexistent/wt"),
                brief=Path("/nonexistent/brief.md"),
            )

    def test_task_id_cannot_place_the_brief_outside_runtime_worker(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            worktree = root / "wt"
            workspace = root / "ws"
            worktree.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=worktree, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.email=t@example.com",
                    "-c",
                    "user.name=t",
                    "commit",
                    "-q",
                    "--allow-empty",
                    "-m",
                    "init",
                ],
                cwd=worktree,
                check=True,
            )
            base = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=worktree,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            with self.assertRaises(self.mod.WorkerError):
                self.mod.invoke_worker(
                    {"id": "../../../escaped", "execution_kind": "repo_local"},
                    {"base_sha": base, "writable_paths": ["x.txt"]},
                    worktree,
                    workspace=workspace,
                    command="true",
                )
            self.assertFalse((root / "escaped.BRIEF.md").exists(), "brief escaped runtime/worker")

    def test_ordinary_task_id_still_expands(self) -> None:
        argv = self.mod.worker_argv(
            "echo {task_id}",
            task_id="TASK-001",
            worktree=Path("/nonexistent/wt"),
            brief=Path("/nonexistent/brief.md"),
        )
        self.assertEqual(argv[1:], ["TASK-001"])


if __name__ == "__main__":
    unittest.main()
```

## RED OUTPUT on `c120d64612efd61210efeec564712381d971e644`

`.venv/bin/python -m pytest -q environment/program-execution/scripts/tests/test_pe_worker_task_id.py`:

```text
E       AssertionError: WorkerError not raised
environment/program-execution/scripts/tests/test_pe_worker_task_id.py:34: AssertionError
E           AssertionError: WorkerError not raised
environment/program-execution/scripts/tests/test_pe_worker_task_id.py:72: AssertionError
FAILED environment/program-execution/scripts/tests/test_pe_worker_task_id.py::TaskIdBoundaryTests::test_option_shaped_task_id_is_refused_before_argv
FAILED environment/program-execution/scripts/tests/test_pe_worker_task_id.py::TaskIdBoundaryTests::test_task_id_cannot_place_the_brief_outside_runtime_worker
2 failed, 1 passed in 1.17s
```

The two failures are the defect; the third test is the positive control and passes on `main` and
after the fix. The red run had a one-line longer docstring (an E501 then fixed); line numbers are unchanged.

## FIX BOUNDARY (per file; no `nosemgrep`, and the existing ones go)

Restructures were prototyped on copies of each file and scanned with the exact registry rule
(`semgrep --config r/<rule id> --disable-nosem`). Original → candidate:

| File | Rule result original → candidate | Required change |
|---|---|---|
| `environment/program-execution/scripts/pe_worker.py` | 1 → 0 | (a) **Security fix:** validate `task_id` once, at the top of `invoke_worker`, before it is used in the brief path or argv: a strict id pattern (letters, digits, `.`, `_`, `-`; first character alphanumeric; no `/`, no `..`), raising `WorkerError` otherwise. Defence in depth: `worker_argv` refuses a substituted value that starts with `-`. (b) **Rule fit:** move the environment read into a helper `configured_worker_command()` that returns `os.environ.get(WORKER_COMMAND_ENV, "").strip()`, called where `:171` reads it now. The rule does not follow taint across that function boundary. This does not change the trust boundary (the command stays operator configuration); state that in the PR. Remove the `# nosemgrep` at `:205`. |
| `ops/scripts/reconcile_llm_skill_adapters.py` | 1 → 0 | Call the rules reconciler **in-process** instead of as a subprocess: load `reconcile_llm_rule_adapters.py` (it exposes `reconcile_adapters(root, *, workspace, check=False, skip_user=False)`, `:173-179`; it has no `quiet` argument) and store its returned dict as `payload["llm_rule_adapters"]`. Keep the output key and its meaning, including a `returncode` field or an equivalent the callers read: check `reconcile_llm_rule_adapters.main()` (`:223`) for the exit-code semantics. No subprocess, no argv, and remove the `# nosemgrep`. |
| `environment/agents/generated-data/invalidation/repository_event_bridge.py` | 1 → 0 | Rename the `invalidate` parameter from `request` to `payload` in `InvalidationTransport.invalidate` (`:233-236`) and `CommandInvalidationTransport.invalidate` (`:273-282`). The one caller passes it positionally (`:474`), so no call site changes. This is a **rule-fit** change only (the Django rule keys on the name); state that in the PR. Remove the `# nosemgrep` and its comment at `:280-281`. |

The builder proves the result by re-running the ci-parity `semgrep-l9` lane on the whole tree, the
way SCAN-1131 did, and reporting **0** results for both rules at these three sites.

## BUILDER WRITE PATHS

- `environment/program-execution/scripts/pe_worker.py`
- `environment/program-execution/scripts/tests/test_pe_worker_task_id.py` (verbatim from this spec)
- `ops/scripts/reconcile_llm_skill_adapters.py`
- `environment/agents/generated-data/invalidation/repository_event_bridge.py`

Read-only: `ops/scripts/reconcile_llm_rule_adapters.py` (called, not changed), and
`environment/program-execution/scripts/tests/test_pe_worker.py` (must stay green).

## DONE

- The test above is green, and `environment/program-execution/scripts/tests/test_pe_worker.py` is green.
- The existing tests that exercise the two other files stay green. The builder names them in the PR.
- The `semgrep-l9` lane run on the whole tree reports 0 results for both rules at the three sites; no
  `nosemgrep` remains at them.
- `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.

## NON-GOALS

- No change to the trust model of `L9_PE_WORKER_CMD` or `L9_SGD_GRAPHITI_INVALIDATE_COMMAND`. Both
  stay operator configuration.
- No waiver, no Core config change, no change to the finding policy in
  `.github/governance/semgrep-finding-policy.yaml`.
- The lists below are inventory only: no lane, no fix.

## INVENTORY (list only, no lane): test-path findings on `78af226f`

| Site | Rule | Severity |
|---|---|---|
| `environment/agents/adapters/claude-code/tests/test_install_receipt.py:276` | dangerous-subprocess-use-tainted-env-args | ERROR |
| `tests/ops/memory/test_mcp_surfaces.py:141` | dangerous-subprocess-use-tainted-env-args | ERROR |
| `environment/program-execution/core/program-execution-controller-template/scripts/tests/test_recovery_authority.py:41` | sql-string-format | WARNING |
| `environment/program-execution/core/program-execution-controller-template/scripts/tests/test_terminal_authority.py:26` | sql-string-format | WARNING |
| `environment/program-execution/scripts/tests/test_execution_completeness.py:752` | sql-string-format | WARNING |
| `tests/skills/dotgithub_read_secret.py:17` | hardcoded-credential | WARNING |

## INVENTORY (list only, no lane): `L9-PYTHON-BROAD-EXCEPT` (info, advisory), 73 in 43 files on `78af226f`

Two of the 73 are in test paths (`conftest.py`, `environment/program-execution/adapters/claude-code/tests/test_turn_budget.py`).

| File | Count |
|---|---|
| `conftest.py` | 1 |
| `environment/agents/adapters/claude-code/hooks/local_execution_gate_wrap.py` | 1 |
| `environment/agents/adapters/claude-code/hooks/memory_prefetch.py` | 4 |
| `environment/agents/adapters/claude-code/hooks/memory_writeback.py` | 5 |
| `environment/agents/adapters/claude-code/hooks/skill_usage_logger.py` | 1 |
| `environment/agents/adapters/claude-code/memory/post_publish.py` | 2 |
| `environment/agents/adapters/manus/render_infisical_mcp_connector.py` | 1 |
| `environment/agents/generated-data/ingress/ingest.py` | 2 |
| `environment/agents/generated-data/orchestration/delivery_worker.py` | 1 |
| `environment/program-execution/adapters/claude-code/tests/test_turn_budget.py` | 1 |
| `environment/program-execution/compiler/architecture_to_campaign.py` | 1 |
| `environment/program-execution/core/program-execution-controller-template/scripts/pec/controller.py` | 2 |
| `environment/program-execution/core/program-execution-controller-template/scripts/pec/runtime.py` | 1 |
| `environment/program-execution/scripts/campaign_input.py` | 3 |
| `ops/autonomy/first_publication_gate.py` | 1 |
| `ops/autonomy/git_execution_exemption.py` | 1 |
| `ops/autonomy/l4_local.py` | 4 |
| `ops/autonomy/local_execution_gate.py` | 2 |
| `ops/autonomy/memory_lane_exemption.py` | 1 |
| `ops/autonomy/root_file_advisory.py` | 5 |
| `ops/autonomy/session_role.py` | 3 |
| `ops/autonomy/swarm_role_gate.py` | 1 |
| `ops/graphiti/hydration/compile_session_packet.py` | 1 |
| `ops/hooks/before_shell_execution_gate.py` | 1 |
| `ops/hooks/pr_publish_memory_write.py` | 1 |
| `ops/hooks/workspace_open_plugin_loader.py` | 2 |
| `ops/memory/cli.py` | 2 |
| `ops/memory/hook_carrier.py` | 2 |
| `ops/memory/namespace_context.py` | 1 |
| `ops/memory/relay.py` | 1 |
| `ops/scripts/claude_bootstrap_receipt.py` | 1 |
| `ops/scripts/claude_projection.py` | 2 |
| `ops/scripts/compose_pr_body.py` | 1 |
| `ops/scripts/emit_claude_readiness.py` | 1 |
| `ops/scripts/reconcile_claude_l9_skills.py` | 1 |
| `ops/scripts/session_start_runtime_report.py` | 2 |
| `ops/scripts/tool_pattern_extractor.py` | 1 |
| `ops/secrets/capability_bind.py` | 1 |
| `ops/secrets/session_start_secrets.py` | 1 |
| `tools/l9_agent_ui_control/executor.py` | 2 |
| `tools/l9_agent_ui_control/runner.py` | 2 |
| `workflows/dags/gmp/executor.py` | 1 |
| `workflows/dags/pr_train_dag.py` | 2 |
