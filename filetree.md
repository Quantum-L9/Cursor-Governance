# Filetree

**Repository:** `cursor-governance`

Projection only. Generated from the live tree. Not authority.

<!-- l9-filetree: generated-from-tree -->

## Root files

- `AGENTS.md`
- `ARCHITECTURE.md`
- `CANONICAL_LAW.md`
- `CHANGELOG.md`
- `CLAUDE.md`
- `CODEOWNERS`
- `CODE_OF_CONDUCT.md`
- `CONTRIBUTING.md`
- `Dockerfile`
- `INVARIANTS.md`
- `LICENSE`
- `Makefile`
- `ORG_INVARIANTS.yaml`
- `README.md`
- `Repo.mk`
- `SECURITY.md`
- `SUPPORT.md`
- `TODO.md`
- `activation-command.md`
- `biome.json`
- `conftest.py`
- `end-session.yaml`
- `filetree.md`
- `llm.txt`
- `product-topology.yaml`
- `pyproject.toml`
- `repository-spec.yaml`
- `requirements.txt`
- `semantics.lock.yaml`
- `uv.lock`
- `workflow-spec.yaml`

## Modules

| Path | Kind | Sources | README |
| --- | --- | --- | --- |
| `authority` | corpus | 7 | missing |
| `autonomy` | subsystem | 6 | present |
| `autonomy/adapters` | subsystem | 7 | missing |
| `autonomy/adapters/cursor` | subsystem | 4 | missing |
| `autonomy/compiler` | subsystem | 2 | missing |
| `autonomy/examples` | corpus | 3 | missing |
| `autonomy/examples/adapters` | corpus | 2 | missing |
| `autonomy/policies` | corpus | 5 | missing |
| `autonomy/runtime` | subsystem | 11 | missing |
| `autonomy/schemas` | corpus | 8 | missing |
| `autonomy/validation` | subsystem | 2 | missing |
| `commands` | corpus | 30 | present |
| `contracts/schemas` | corpus | 11 | missing |
| `environment` | index | 6 | missing |
| `environment/agents` | subsystem | 2 | present |
| `environment/agents/adapters` | index | 8 | missing |
| `environment/agents/adapters/claude-agent-sdk` | subsystem | 2 | present |
| `environment/agents/adapters/claude-code` | subsystem | 6 | present |
| `environment/agents/adapters/claude-code/cli` | module | 1 | missing |
| `environment/agents/adapters/claude-code/hooks` | subsystem | 32 | missing |
| `environment/agents/adapters/claude-code/memory` | subsystem | 4 | missing |
| `environment/agents/adapters/claude-code/web` | subsystem | 3 | present |
| `environment/agents/adapters/claude-desktop` | module | 1 | present |
| `environment/agents/adapters/codex` | corpus | 3 | present |
| `environment/agents/adapters/cursor` | subsystem | 2 | present |
| `environment/agents/adapters/cursor/skills/l9-skill-gateway` | skill | 0 | missing |
| `environment/agents/adapters/gemini` | corpus | 3 | present |
| `environment/agents/adapters/generic` | corpus | 2 | present |
| `environment/agents/adapters/manus` | subsystem | 16 | present |
| `environment/agents/adapters/manus/contracts` | corpus | 2 | missing |
| `environment/agents/adapters/manus/session` | subsystem | 2 | missing |
| `environment/agents/adapters/manus/tools` | subsystem | 9 | missing |
| `environment/agents/cursor-subagents` | module | 1 | present |
| `environment/agents/deployment` | subsystem | 4 | missing |
| `environment/agents/deployment/renderers` | subsystem | 2 | missing |
| `environment/agents/docs` | corpus | 5 | missing |
| `environment/agents/generated-data` | index | 11 | missing |
| `environment/agents/generated-data/adapters` | subsystem | 5 | missing |
| `environment/agents/generated-data/ingress` | subsystem | 4 | missing |
| `environment/agents/generated-data/integration` | subsystem | 2 | missing |
| `environment/agents/generated-data/invalidation` | subsystem | 2 | missing |
| `environment/agents/generated-data/operations` | subsystem | 5 | missing |
| `environment/agents/generated-data/orchestration` | subsystem | 7 | missing |
| `environment/agents/generated-data/retrieval` | subsystem | 4 | missing |
| `environment/agents/generated-data/roles` | corpus | 6 | missing |
| `environment/agents/generated-data/routes` | corpus | 6 | missing |
| `environment/agents/generated-data/runtime` | subsystem | 7 | missing |
| `environment/agents/generated-data/schemas` | corpus | 6 | missing |
| `environment/agents/integration` | module | 1 | missing |
| `environment/agents/lifecycle` | subsystem | 5 | missing |
| `environment/agents/readiness` | subsystem | 3 | missing |
| `environment/agents/results` | subsystem | 3 | missing |
| `environment/agents/results/adapters` | subsystem | 2 | missing |
| `environment/agents/tools` | subsystem | 3 | missing |
| `environment/contracts/autonomy/meta` | corpus | 5 | missing |
| `environment/contracts/execution` | index | 2 | present |
| `environment/contracts/execution/adr` | corpus | 13 | missing |
| `environment/contracts/execution/templates` | corpus | 2 | missing |
| `environment/ide` | corpus | 7 | present |
| `environment/mcp` | corpus | 2 | present |
| `environment/plugins` | corpus | 4 | present |
| `environment/program-execution` | subsystem | 2 | present |
| `environment/program-execution/adapters` | module | 1 | missing |
| `environment/program-execution/adapters/chatgpt` | subsystem | 3 | present |
| `environment/program-execution/adapters/ci` | index | 2 | missing |
| `environment/program-execution/adapters/ci/generic-shell` | subsystem | 2 | present |
| `environment/program-execution/adapters/ci/github-actions` | subsystem | 4 | present |
| `environment/program-execution/adapters/claude-code` | subsystem | 4 | present |
| `environment/program-execution/adapters/codex` | module | 1 | present |
| `environment/program-execution/adapters/common` | subsystem | 14 | missing |
| `environment/program-execution/adapters/cursor-background` | module | 1 | present |
| `environment/program-execution/adapters/cursor-foreground` | module | 1 | present |
| `environment/program-execution/adapters/deployment/target-specific` | subsystem | 3 | present |
| `environment/program-execution/adapters/gemini` | module | 1 | present |
| `environment/program-execution/adapters/github` | module | 1 | missing |
| `environment/program-execution/adapters/github/checks` | subsystem | 3 | present |
| `environment/program-execution/adapters/github/common` | subsystem | 5 | missing |
| `environment/program-execution/adapters/github/deployments` | subsystem | 3 | present |
| `environment/program-execution/adapters/github/remote-actions` | subsystem | 4 | present |
| `environment/program-execution/adapters/manus` | module | 1 | present |
| `environment/program-execution/archive/campaign-input-v1` | index | 2 | missing |
| `environment/program-execution/archive/campaign-input-v1/CG-PES-RUN2-HARDENING` | corpus | 4 | missing |
| `environment/program-execution/archive/campaign-input-v1/session-runtime-hydration-convergence-v1` | corpus | 3 | missing |
| `environment/program-execution/audits` | corpus | 2 | missing |
| `environment/program-execution/campaigns` | index | 9 | present |
| `environment/program-execution/campaigns/COMPLETED/level3-make-pr-single-path` | corpus | 4 | missing |
| `environment/program-execution/campaigns/bounded-replanning-v1` | corpus | 2 | present |
| `environment/program-execution/campaigns/cc-pe-intent-compiler-v1` | corpus | 4 | present |
| `environment/program-execution/campaigns/eie-inference-isolation-v1` | corpus | 2 | missing |
| `environment/program-execution/campaigns/l9-devpack-program-execution-hardening` | corpus | 5 | present |
| `environment/program-execution/campaigns/l9-ecosystem-fix-plan` | corpus | 6 | present |
| `environment/program-execution/campaigns/l9-ecosystem-fix-plan/history/v1.0.0` | corpus | 3 | present |
| `environment/program-execution/campaigns/pe-router-capability-safety-v4` | corpus | 2 | missing |
| `environment/program-execution/campaigns/pe-v3-hardening` | index | 2 | missing |
| `environment/program-execution/campaigns/pe-v3-hardening/audits` | corpus | 2 | missing |
| `environment/program-execution/campaigns/pe-v3-hardening/blueprint` | index | 2 | present |
| `environment/program-execution/campaigns/pe-v3-hardening/blueprint/schemas` | corpus | 23 | missing |
| `environment/program-execution/campaigns/pe-v3-hardening/blueprint/scripts` | subsystem | 2 | missing |
| `environment/program-execution/campaigns/scripts` | module | 1 | missing |
| `environment/program-execution/campaigns/session-runtime-hydration-convergence-v2` | corpus | 2 | missing |
| `environment/program-execution/compiler` | subsystem | 19 | present |
| `environment/program-execution/compiler/schemas` | corpus | 8 | missing |
| `environment/program-execution/conformance` | subsystem | 2 | present |
| `environment/program-execution/conformance/schemas` | corpus | 11 | missing |
| `environment/program-execution/container` | subsystem | 7 | present |
| `environment/program-execution/core` | index | 5 | present |
| `environment/program-execution/core/program-execution-blueprint-template` | index | 2 | present |
| `environment/program-execution/core/program-execution-blueprint-template/schemas` | corpus | 23 | missing |
| `environment/program-execution/core/program-execution-blueprint-template/scripts` | subsystem | 2 | missing |
| `environment/program-execution/core/program-execution-controller-template` | index | 4 | present |
| `environment/program-execution/core/program-execution-controller-template/policy` | corpus | 8 | missing |
| `environment/program-execution/core/program-execution-controller-template/references` | corpus | 12 | missing |
| `environment/program-execution/core/program-execution-controller-template/schemas` | corpus | 12 | missing |
| `environment/program-execution/core/program-execution-controller-template/scripts` | subsystem | 4 | missing |
| `environment/program-execution/core/program-execution-controller-template/scripts/pec` | subsystem | 20 | missing |
| `environment/program-execution/core/scripts` | subsystem | 5 | missing |
| `environment/program-execution/core/shared` | module | 1 | missing |
| `environment/program-execution/core/shared/schemas` | corpus | 6 | missing |
| `environment/program-execution/core/validation` | corpus | 2 | missing |
| `environment/program-execution/integrations` | module | 1 | missing |
| `environment/program-execution/integrations/agent-identity` | subsystem | 2 | present |
| `environment/program-execution/integrations/autonomy-control-plane` | subsystem | 6 | present |
| `environment/program-execution/integrations/bootstrap` | subsystem | 4 | present |
| `environment/program-execution/integrations/cursor-task-tools` | subsystem | 3 | present |
| `environment/program-execution/integrations/graphiti` | module | 1 | present |
| `environment/program-execution/integrations/subagent-generated-data` | subsystem | 4 | present |
| `environment/program-execution/mission` | subsystem | 2 | present |
| `environment/program-execution/mission/schemas` | corpus | 2 | missing |
| `environment/program-execution/peer_execution` | subsystem | 30 | present |
| `environment/program-execution/peer_execution/autonomy` | subsystem | 17 | present |
| `environment/program-execution/registry` | corpus | 9 | missing |
| `environment/program-execution/registry/stack-docs` | corpus | 6 | missing |
| `environment/program-execution/scripts` | subsystem | 39 | missing |
| `environment/program-execution/validation` | corpus | 2 | present |
| `environment/program-execution/validation/history` | corpus | 4 | missing |
| `environment/skill-adapters` | corpus | 2 | present |
| `governance` | index | 5 | missing |
| `governance/authority-bindings` | corpus | 6 | missing |
| `governance/cto-mode` | index | 2 | missing |
| `governance/cto-mode/schemas` | corpus | 7 | missing |
| `governance/cto-mode/state` | corpus | 2 | missing |
| `governance/cto-mode/state/schemas` | corpus | 6 | missing |
| `governance/host-bindings` | corpus | 4 | present |
| `governance/operator-alignment` | corpus | 2 | missing |
| `governance/policy/contracts` | corpus | 6 | missing |
| `governance/projection-bindings` | corpus | 19 | missing |
| `intelligence` | index | 2 | missing |
| `intelligence/models` | corpus | 3 | missing |
| `intelligence/reasoning` | module | 1 | missing |
| `kernels` | corpus | 17 | missing |
| `kernels/L9 Coding Control Plane` | corpus | 10 | present |
| `kernels/L9 Coding Control Plane/ai-control-plane` | corpus | 7 | missing |
| `learning` | index | 3 | missing |
| `learning/failures` | corpus | 6 | missing |
| `learning/failures/incidents` | corpus | 4 | missing |
| `learning/patterns` | corpus | 2 | missing |
| `learning/solutions` | corpus | 2 | missing |
| `ops` | subsystem | 3 | present |
| `ops/autonomy` | subsystem | 87 | present |
| `ops/ci_parity` | subsystem | 11 | present |
| `ops/config` | corpus | 32 | missing |
| `ops/config/vendor/l9-ci-core/binary-locks` | corpus | 2 | missing |
| `ops/container` | module | 1 | missing |
| `ops/contracts` | subsystem | 11 | missing |
| `ops/contracts/adapters` | module | 1 | missing |
| `ops/graphiti` | subsystem | 2 | missing |
| `ops/graphiti/hydration` | subsystem | 10 | missing |
| `ops/hooks` | subsystem | 29 | present |
| `ops/lib` | module | 1 | missing |
| `ops/memory` | subsystem | 39 | present |
| `ops/memory/schemas` | corpus | 6 | missing |
| `ops/pytest_plugins` | module | 1 | missing |
| `ops/reports` | subsystem | 4 | missing |
| `ops/schemas` | corpus | 3 | missing |
| `ops/scripts` | subsystem | 153 | present |
| `ops/scripts/adapters` | subsystem | 2 | missing |
| `ops/scripts/lib` | subsystem | 29 | present |
| `ops/secrets` | subsystem | 29 | present |
| `ops/skill_routing` | subsystem | 8 | missing |
| `ops/systemd` | module | 1 | present |
| `ops/ui-operator` | subsystem | 2 | present |
| `ops/ui-operator/cartridges` | corpus | 2 | missing |
| `ops/ui-operator/schemas` | corpus | 2 | missing |
| `pipeline` | corpus | 3 | missing |
| `profiles` | corpus | 12 | missing |
| `protocols` | corpus | 5 | missing |
| `releases` | corpus | 1 | present |
| `reports` | index | 3 | missing |
| `reports/end-session` | index | 2 | missing |
| `reports/end-session/governance-handoff` | corpus | 2 | missing |
| `reports/end-session/session-handoff` | corpus | 2 | missing |
| `reports/gmp` | corpus | 8 | missing |
| `reports/legacy-retirement` | corpus | 2 | missing |
| `rules` | corpus | 3 | missing |
| `schemas` | corpus | 1 | missing |
| `scripts` | subsystem | 5 | missing |
| `security` | corpus | 2 | missing |
| `skills` | index | 58 | present |
| `skills/l9-api-smoke-testing` | skill | 0 | missing |
| `skills/l9-architecture-decision-records` | skill | 0 | missing |
| `skills/l9-architecture-expression` | skill | 0 | missing |
| `skills/l9-architecture-expression/scripts` | subsystem | 10 | missing |
| `skills/l9-audit-plans` | skill | 0 | missing |
| `skills/l9-audit-plans/scripts` | subsystem | 3 | missing |
| `skills/l9-auditing-performance` | skill | 0 | missing |
| `skills/l9-auditing-security` | skill | 0 | missing |
| `skills/l9-bounded-autonomy` | skill | 0 | missing |
| `skills/l9-chat-extraction` | skill | 0 | missing |
| `skills/l9-claude-code-deepseek` | skill | 0 | missing |
| `skills/l9-claude-coding-contract-compiler` | skill | 0 | present |
| `skills/l9-claude-coding-contract-compiler/scripts` | subsystem | 6 | missing |
| `skills/l9-code-analysis` | skill | 0 | missing |
| `skills/l9-code-graph-rag-mcp` | skill | 0 | missing |
| `skills/l9-code-graph-rag-mcp/scripts` | subsystem | 5 | missing |
| `skills/l9-code-maintenance` | skill | 0 | missing |
| `skills/l9-code-maintenance/scripts` | subsystem | 3 | missing |
| `skills/l9-coding-agent` | skill | 0 | present |
| `skills/l9-coding-agent/scripts` | subsystem | 5 | missing |
| `skills/l9-component-verification` | skill | 0 | missing |
| `skills/l9-context7-docs` | skill | 0 | missing |
| `skills/l9-dag-authoring` | skill | 0 | missing |
| `skills/l9-dag-authoring/scripts` | subsystem | 11 | missing |
| `skills/l9-e2e-blocker-resolution` | skill | 0 | missing |
| `skills/l9-end-session` | skill | 0 | missing |
| `skills/l9-forge` | skill | 0 | missing |
| `skills/l9-gap-analysis` | skill | 0 | missing |
| `skills/l9-git-work-preserve` | skill | 0 | missing |
| `skills/l9-git-work-preserve/scripts` | subsystem | 10 | missing |
| `skills/l9-global-architect` | skill | 0 | missing |
| `skills/l9-global-architect/scripts` | subsystem | 7 | missing |
| `skills/l9-governance-symlinks` | skill | 0 | missing |
| `skills/l9-graphiti-memory` | skill | 0 | missing |
| `skills/l9-incident-response` | skill | 0 | missing |
| `skills/l9-intelligence-harvest` | skill | 0 | missing |
| `skills/l9-intelligence-harvest/scripts` | subsystem | 8 | missing |
| `skills/l9-issue-remediation` | skill | 0 | missing |
| `skills/l9-issue-remediation/scripts` | subsystem | 16 | missing |
| `skills/l9-kubernetes-deploying` | skill | 0 | missing |
| `skills/l9-mac-storage-triage` | skill | 0 | present |
| `skills/l9-mac-storage-triage/scripts` | subsystem | 14 | missing |
| `skills/l9-mac-storage-triage/scripts/actions` | subsystem | 8 | missing |
| `skills/l9-mac-storage-triage/scripts/lib` | module | 1 | missing |
| `skills/l9-memory-consumer-rebind` | skill | 0 | missing |
| `skills/l9-memory-consumer-rebind/scripts` | module | 1 | missing |
| `skills/l9-monitoring-terminal-errors` | skill | 0 | missing |
| `skills/l9-pipeline-audit` | skill | 0 | missing |
| `skills/l9-pipeline-audit/scripts` | subsystem | 8 | missing |
| `skills/l9-pipeline-orchestrator` | skill | 5 | present |
| `skills/l9-plan` | skill | 0 | missing |
| `skills/l9-plan-simple` | skill | 0 | missing |
| `skills/l9-plan-simple/scripts` | subsystem | 7 | missing |
| `skills/l9-plan/scripts` | subsystem | 12 | missing |
| `skills/l9-pr-audit` | skill | 0 | missing |
| `skills/l9-pr-audit/scripts` | subsystem | 15 | missing |
| `skills/l9-pr-digest` | skill | 0 | missing |
| `skills/l9-pr-digest/scripts` | subsystem | 6 | missing |
| `skills/l9-pr-integration-testing` | skill | 0 | missing |
| `skills/l9-pr-integration-testing/scripts` | subsystem | 6 | missing |
| `skills/l9-pr-remediation` | skill | 0 | present |
| `skills/l9-pr-remediation/scripts` | subsystem | 17 | present |
| `skills/l9-prompt-engineering` | skill | 0 | missing |
| `skills/l9-python-tdd-with-uv` | skill | 0 | missing |
| `skills/l9-recursive-optimization` | skill | 0 | missing |
| `skills/l9-release-publication` | skill | 0 | missing |
| `skills/l9-release-publication/scripts` | subsystem | 2 | missing |
| `skills/l9-repo-birth` | skill | 0 | missing |
| `skills/l9-repo-index` | skill | 0 | missing |
| `skills/l9-repo-sync` | skill | 0 | missing |
| `skills/l9-repo-sync/scripts` | subsystem | 4 | missing |
| `skills/l9-repository-renovation` | skill | 0 | present |
| `skills/l9-repository-renovation/scripts` | subsystem | 11 | missing |
| `skills/l9-secrets` | skill | 0 | missing |
| `skills/l9-setting-up-terraform` | skill | 0 | missing |
| `skills/l9-skill-compiler` | skill | 0 | present |
| `skills/l9-skill-compiler/scripts` | subsystem | 6 | missing |
| `skills/l9-strategic-plan` | skill | 0 | present |
| `skills/l9-strategic-plan/scripts` | subsystem | 7 | missing |
| `skills/l9-structured-reasoning` | skill | 0 | present |
| `skills/l9-structured-reasoning/scripts` | subsystem | 8 | missing |
| `skills/l9-ui-operator` | skill | 0 | missing |
| `skills/l9-update-agent-docs` | skill | 0 | missing |
| `skills/l9-update-agent-docs/scripts` | subsystem | 22 | present |
| `skills/l9-update-agent-docs/scripts/surface_analyzers` | subsystem | 6 | present |
| `skills/l9-violations` | skill | 0 | missing |
| `skills/l9-violations/scripts` | module | 1 | missing |
| `skills/l9-wire-into-repo` | skill | 0 | missing |
| `skills/l9-wire-into-repo/scripts` | subsystem | 2 | missing |
| `skills/l9-ynp` | skill | 0 | missing |
| `skills/l9-ynp/scripts` | module | 1 | missing |
| `tools` | module | 1 | missing |
| `tools/assurance` | module | 1 | missing |
| `tools/authority` | subsystem | 6 | missing |
| `tools/l9_agent_ui_control` | subsystem | 15 | present |
| `tools/l9_agent_ui_control/helpers` | subsystem | 2 | missing |
| `tools/l9_agent_ui_control/sql` | corpus | 6 | missing |
| `workflows` | subsystem | 11 | present |
| `workflows/dags` | subsystem | 13 | missing |
| `workflows/dags/_runtime` | subsystem | 2 | missing |
| `workflows/dags/gmp` | subsystem | 5 | missing |
| `workflows/dags/gmp/nodes` | subsystem | 2 | missing |
| `workflows/dags/intelligence_harvest` | subsystem | 6 | missing |
| `workflows/defs` | corpus | 4 | missing |
| `workflows/nodes` | subsystem | 7 | missing |
| `workflows/session` | subsystem | 3 | missing |

## Tree

```
.
authority/
  authority_model.yaml
  binding_catalog.yaml
  dependency_archetypes.yaml
  implementation_ir.schema.yaml
  product_kinds.yaml
  product_topology.schema.yaml
  technology_capabilities.yaml
autonomy/
  README.md
  __init__.py
  errors.py
  io.py
  models.py
  policy_loader.py
  versioning.py
  adapters/
    __init__.py
    bridge.py
    conformance.py
    contract_renderer.py
    orchestrator.py
    protocol.py
    tool_hook.py
    cursor/
      __init__.py
      adapter.py
      host_bridge.py
      mint_admission.py
  compiler/
    __init__.py
    graph_compiler.py
  examples/
    w7-actions.json
    w7-campaign.json
    w7-deployment.json
    adapters/
      claude-code.json
      cursor.json
  policies/
    adapter-requirements.json
    operation-aliases.json
    pipeline-invariants.json
    resource-classes.json
    role-capabilities.json
  runtime/
    __init__.py
    artifacts.py
    capability_gateway.py
    claims.py
    engine.py
    leases.py
    receipts.py
    scheduler.py
    store.py
    timeutil.py
    types.py
  schemas/
    adapter-config.schema.json
    agent-contract.schema.json
    agent-deployment.schema.json
    agent-lease.schema.json
    artifact-envelope.schema.json
    campaign-authorization.schema.json
    conformance-report.schema.json
    orchestration-receipt.schema.json
  validation/
    __init__.py
    graph_linter.py
commands/
  COMMANDS_MANIFEST.yaml
  _harvest-copy-REVIEW.md
  architect.md
  auditor.md
  clean.md
  coding-agent.md
  commands-index.md
  end-session.md
  ff.md
  gmp.md
  governance-backup.md
  harvest.md
  index.md
  inspect.md
  issues.md
  l9-plan-build.md
  lcto-pec.md
  lcto.md
  meta-planner.md
  migrate.md
  plan-audit.md
  planner.md
  pr-train.md
  pr.md
  refactor-sweep.md
  refactor.md
  spec.md
  start-session.md
  use-harvest.md
  wire.md
  emma-repo-commands/
config/
  subsystems/
contracts/
  schemas/
    canonical.schema.capability_contract.v1.yaml
    canonical.schema.contract_extraction_record.v1.yaml
    canonical.schema.contract_projection_binding.v1.yaml
    canonical.schema.contract_registry.v1.yaml
    canonical.schema.cursor_rules_manifest.v3.yaml
    canonical.schema.evidence_contract.v1.yaml
    canonical.schema.governance_contract.v1.yaml
    canonical.schema.invariant_contract.v1.yaml
    canonical.schema.policy_contract.v1.yaml
    canonical.schema.rule_activation_binding.v1.yaml
    canonical.schema.workflow_contract.v1.yaml
environment/
  agents/
    README.md
    runtime_paths.py
    runtime_paths_test.py
    adapters/
      ADAPTER_CONTRACT.md
      claude-agent-sdk/
        README.md
        l9_agent.py
        validate_agent_sdk_env.py
      claude-code/
        README.md
        install.sh
        overlay_hosted_settings_env.py
        validate_claude_env.py
        validate_memory_enforcement.py
        validate_skill_activation.py
        verify_account_env.py
        account/
        adapters/
        baseline/
        bin/
        cli/
          bootstrap.sh
        hooks/
          bootstrap_capability_preflight.sh
          capability_utilization_pretool.py
          capability_utilization_stop.py
          ci_parity_posttool.py
          coding_agent_binding_gate_wrap.py
          coding_agent_scope_backstop_wrap.py
          context7_stack_pretool.py
          cto_wakeup_state.py
          governance_handoff_writeback.py
          hook_timeout_posttool.py
          l9_hook_exec.sh
          local_execution_gate_wrap.py
          memory_gate.py
          memory_prefetch.py
          memory_writeback.py
          merge_gate_wrap.py
          operator_merge_instruction_wrap.py
          plan_memory_prefetch_wrap.py
          pr_summary_posttool.py
          root_file_advisory_wrap.py
          session_assignment_posttool.py
          session_authored_paths_wrap.py
          session_debt_wrap.py
          session_deps_cloud.sh
          session_end_close.py
          session_start_claude_governance.sh
          session_state_hook.py
          session_state_start.py
          skill_usage_logger.py
          swarm_pool_posttool.py
          swarm_role_gate_wrap.py
          user_prompt_skill_router.py
        memory/
          errors.py
          memory_bridge.py
          memory_state.py
          post_publish.py
        web/
          README.md
          setup.bootstrap.sh
          setup.bootstrap_steps.sh
          setup.sh
      claude-desktop/
        README.md
        render_claude_desktop_config.py
      codex/
        agents-block.md
        mcp.template.json
        setup.md
      cursor/
        README.md
        install.sh
        validate_skill_projection.py
        skills/
          l9-skill-gateway/
            SKILL.md
      gemini/
        gemini-block.md
        settings.template.json
        setup.md
      generic/
        bootstrap.template.md
        mcp.template.json
      manus/
        README.md
        callers.py
        capability_source.py
        infisical_mcp_server.py
        install.sh
        materialize_memory_authority.py
        mcp_server.py
        memory_lifecycle.py
        render_infisical_capabilities.py
        render_infisical_mcp_connector.py
        render_mcp_connector.py
        render_memory_mcp_connector.py
        serve_infisical_mcp.sh
        serve_mcp.sh
        serve_memory_mcp.sh
        session_env.sh
        validate_manus_adapter.py
        contracts/
          callers.v1.yaml
          tools.v1.yaml
        session/
          __init__.py
          session_start.py
        tools/
          __init__.py
          base.py
          binding.py
          capabilities.py
          command.py
          commands.py
          diff.py
          resolve.py
          validate_artifact.py
    cursor-subagents/
      README.md
      result_bridge.py
      schemas/
    deployment/
      __init__.py
      receipts.py
      reconcile.py
      validate.py
      renderers/
        __init__.py
        cursor.py
    docs/
      DEPLOY.md
      MEMORY_TOPOLOGY.md
      SONAR-FP-PATH-ESCAPE.md
      WORK_CLAIM_PROTOCOL.md
      network-allowlist.md
    generated-data/
      adapters/
        __init__.py
        graphiti_memory.py
        ingest_memory_candidate.py
        l9_python.py
        odoo.py
      config/
      ingress/
        __init__.py
        ingest.py
        receipts.py
        security_gate.py
      integration/
        __init__.py
        end_to_end_golden.py
      invalidation/
        __init__.py
        repository_event_bridge.py
      law/
      operations/
        __init__.py
        dead_letter.py
        health.py
        replay.py
        status.py
      orchestration/
        __init__.py
        delivery_worker.py
        module_loader.py
        processor.py
        receipts.py
        retry_policy.py
        state_store.py
      retrieval/
        __init__.py
        context_query.py
        context_selector.py
        reuse_recorder.py
      roles/
        executor.yaml
        poller.yaml
        recon.yaml
        reviewer.yaml
        synthesis.yaml
        verifier.yaml
      routes/
        architecture.yaml
        contracts.yaml
        memory.yaml
        opportunities.yaml
        patterns.yaml
        validation.yaml
      runtime/
        __init__.py
        classifier.py
        harvester.py
        learning_closure.py
        packet_validator.py
        promotion_gate.py
        routing_engine.py
      schemas/
        generated-data-ingress-receipt.schema.json
        generated-data-unit.schema.json
        learning-closure.schema.json
        provenance.schema.json
        routing-decision.schema.json
        subagent-data-packet.schema.json
    integration/
      __init__.py
    lifecycle/
      __init__.py
      compose_start.py
      compose_stop.py
      receipts.py
      schemas.py
    readiness/
      __init__.py
      compose.py
      probe_runtime.py
    results/
      __init__.py
      gateway.py
      receipts.py
      adapters/
        __init__.py
        cursor_subagent.py
      schemas/
    schemas/
    tools/
      render_principals.py
      validate_agents.py
      validate_executable_peers.py
  contracts/
    autonomy/
      meta/
        autonomy-surface-profile.meta.md
        context-sensitive-git-guardrails.meta.md
        l4-local-autonomy.meta.md
        program-execution-autonomy-consumer.meta.md
        root-autonomy-control-plane.meta.md
    execution/
      MANIFEST.yaml
      PEER_EXECUTION_THIN_ADAPTER_LAW.yaml
      adr/
        ADR-0017-peer-execution-core-upstream-of-adapters.md
        ADR-0018-separate-peer-identity-profile-transport-provider.md
        ADR-0019-canonical-execution-request-result-and-shared-transports.md
        ADR-0020-provider-neutral-inference-routing-deepseek-deferred.md
        ADR-0021-decompose-claude-code-thick-adapter.md
        ADR-0022-thin-adapter-conformance-is-merge-blocking.md
        ADR-0023-task-readiness-ordering-and-blocking-semantics.md
        ADR-0024-mission-parent-intent-and-controller-boundary.md
        ADR-0025-mission-revision-immutability-and-lifecycle-separation.md
        ADR-0026-exact-mission-program-binding-and-non-circular-blueprint-identity.md
        ADR-0027-mission-acceptance-separate-from-program-acceptance.md
        ADR-0049-universal-campaign-ingress-and-architecture-admission.md
        ADR-0050-compiler-owned-structure-target-resolution-and-program-owner.md
      templates/
        canonical.template.executable_plan.v1.plan.md
        canonical.template.executable_plan.v1.plan.md.meta.md
  ide/
    exceptions.yaml
    extensions.core.json
    extensions.eslint_owned.json
    policy.json
    render.cursor.json
    settings.base.json
    settings.python.json
  mcp/
    CHATGPT_GITMCP_DOGFOOD.md
    master.mcp.json
  plugins/
    exceptions.yaml
    policy.json
    render.claude.json
    render.cursor.json
  program-execution/
    README.md
    conftest.py
    program_policy.py
    adapters/
      __init__.py
      chatgpt/
        README.md
        artifact_collector.py
        envelope_renderer.py
        provider.py
      ci/
        generic-shell/
          README.md
          evidence_collector.py
          provider.py
        github-actions/
          README.md
          artifact_collector.py
          dispatcher.py
          monitor.py
          provider.py
      claude-code/
        README.md
        excerpts.py
        permission_renderer.py
        provider.py
        stream_parser.py
      codex/
        README.md
        provider.py
      common/
        __init__.py
        approvals.py
        base.py
        contracts.py
        core_receipts.py
        digests.py
        errors.py
        imports.py
        models.py
        protocol.py
        receipts.py
        runtime_store.py
        schema_registry.py
        subprocess_runner.py
      cursor-background/
        README.md
        provider.py
      cursor-foreground/
        README.md
        provider.py
      deployment/
        target-specific/
          README.md
          generate_target_adapter.py
          provider.py
          validate_target_adapter.py
      gemini/
        README.md
        provider.py
      github/
        __init__.py
        checks/
          README.md
          check_publisher.py
          provider.py
          status_reader.py
        common/
          __init__.py
          auth_probe.py
          gh_transport.py
          permission_probe.py
          response_normalizer.py
        deployments/
          README.md
          deployment_record.py
          environment_gate.py
          provider.py
        remote-actions/
          README.md
          branch.py
          provider.py
          pull_request.py
          push.py
      manus/
        README.md
        provider.py
    archive/
      campaign-input-v1/
        CG-PES-RUN2-HARDENING/
          ARCHIVE_RECORD.yaml
          CAMPAIGN_AUTHORIZATION.yaml
          CAMPAIGN_CHARTER.yaml
          CAMPAIGN_EXECUTION.yaml
        session-runtime-hydration-convergence-v1/
          ARCHIVE_RECORD.yaml
          CAMPAIGN_SOURCE.yaml
          source-integrity-receipt.json
    audits/
      pec-remediation-workpack.v1.yaml
      pipeline-assembly-audit.v1.yaml
    campaigns/
      CAMPAIGN_EXECUTION_POLICY.yaml
      CAMPAIGN_STATUS.yaml
      ECOSYSTEM_ODOO_ALIGNMENT.yaml
      PE_COMPILER_MODULE_ALIGNMENT.yaml
      COMPLETED/
        level3-make-pr-single-path/
          CAMPAIGN_SOURCE.yaml
          HOST_REGISTRATIONS.yaml
          INTENT.yaml
          source-integrity-receipt.json
      adr-identity-integrity-v1/
      bounded-replanning-v1/
        CAMPAIGN_SOURCE.yaml
        source-integrity-receipt.json
      cc-pe-intent-compiler-v1/
        AUTH-001-SUPERSESSION.yaml
        CAMPAIGN_SOURCE.yaml
        CONTRACT_SOURCE.md
        source-integrity-receipt.json
      eie-inference-isolation-v1/
        CAMPAIGN_SOURCE.yaml
        source-integrity-receipt.json
      l9-devpack-program-execution-hardening/
        AUTH-001-SUPERSESSION.yaml
        CAMPAIGN_SOURCE.yaml
        PROGRAM_SOURCE.md
        VALIDATION_EVIDENCE.md
        source-integrity-receipt.json
      l9-ecosystem-fix-plan/
        AUTH-001-SUPERSESSION.yaml
        CAMPAIGN_EXECUTION_BINDING.yaml
        CAMPAIGN_SOURCE.yaml
        CURRENT_STATE.yaml
        EXECUTION_FROM_ODOO.md
        source-integrity-receipt.json
        history/
          v1.0.0/
            CAMPAIGN_SOURCE.yaml
            handoff.json
            source-integrity-receipt.json
      pe-router-capability-safety-v4/
        CAMPAIGN_SOURCE.yaml
        source-integrity-receipt.json
      pe-v3-hardening/
        CAMPAIGN_SOURCE.yaml
        audits/
          recursive-alignment.md
          validate-repair.md
        baseline/
        blueprint/
          AGENT_EXECUTION_CONTRACT.md
          ARCHITECTURE.md
          AUTHORITY_REGISTRY.yaml
          CHANGELOG.md
          CONVERGENCE_GATES.yaml
          CURRENT_STATE_DELTA.yaml
          CUTOVER_AND_ROLLBACK.yaml
          DECISION_REGISTER.yaml
          DEFINITION_OF_DONE.md
          DEPENDENCY_GRAPH.yaml
          DESIGN_RATIONALE.md
          DO_NOT_BUILD.yaml
          EVIDENCE_CATALOG.yaml
          EXECUTION_INDEX.yaml
          EXECUTION_TARGETS.yaml
          EXECUTION_WAVES.yaml
          EXECUTIVE_DECISION.md
          HANDOFF.md
          INSTANTIATION_GUIDE.md
          MANIFEST.yaml
          OBSERVABILITY_PLAN.yaml
          OPERATING_MODEL.md
          PHASE0_USER_CONFIG.yaml
          PROGRAM.yaml
          RISK_REGISTER.yaml
          RUNBOOK.md
          SOURCE_TRACEABILITY.yaml
          TASK_CARDS.yaml
          TEMPLATE_VARIABLES.yaml
          UNKNOWN_REGISTER.yaml
          VALIDATION.md
          WAIVER_REGISTER.yaml
          WORKSTREAMS.yaml
          schemas/
            acceptance-receipt.schema.json
            authority-registry.schema.json
            convergence-gate.schema.json
            convergence-gates.schema.json
            current-state-delta.schema.json
            cutover-and-rollback.schema.json
            decision-register.schema.json
            dependency-graph.schema.json
            do-not-build.schema.json
            evidence-catalog.schema.json
            execution-index.schema.json
            execution-targets.schema.json
            execution-waves.schema.json
            observability-plan.schema.json
            phase0-user-config.schema.json
            program.schema.json
            risk-register.schema.json
            source-traceability.schema.json
            task-card.schema.json
            task-cards.schema.json
            unknown-register.schema.json
            waiver-register.schema.json
            workstreams.schema.json
          scripts/
            instantiate.py
            validate_blueprint.py
      scripts/
        close_campaign.py
      session-runtime-hydration-convergence-v2/
        CAMPAIGN_SOURCE.yaml
        source-integrity-receipt.json
    compiler/
      README.md
      __init__.py
      architecture_classification.py
      architecture_coverage.py
      architecture_extractor.py
      architecture_intent.py
      architecture_ir.py
      architecture_target.py
      architecture_to_campaign.py
      blueprint_validate.py
      cli.py
      intent.py
      mission_admission.py
      mission_binding.py
      policy.py
      program_action.py
      prohibition_kind.py
      repo_truth.py
      resolver.py
      synthesizer.py
      policies/
      schemas/
        architecture-extractor-request.schema.json
        architecture-extractor-response.schema.json
        architecture-intent.schema.json
        architecture-resolution.schema.json
        autonomy-policy.schema.json
        intent-resolution.schema.json
        intent.schema.json
        mission-context.schema.json
    conformance/
      README.md
      __init__.py
      helpers.py
      counterexamples/
      schemas/
        canonical-execution-request.schema.json
        canonical-provider-result.schema.json
        capability-receipt.schema.json
        context-manifest.schema.json
        deployment-receipt.schema.json
        executable-peer-readiness.schema.json
        execution-adapter-spec.schema.json
        execution-profile.schema.json
        host-envelope.schema.json
        lifecycle-receipt.schema.json
        remote-action-receipt.schema.json
    container/
      README.md
      campaign_preflight.py
      inner.sh
      pec_container.py
      pec_fill.py
      prove_make_pr.sh
      route_init.py
      route_preflight.py
    core/
      ALIGNMENT_REPORT.md
      ARCHITECTURE.md
      CANONICAL_VOCABULARY.yaml
      CHANGELOG.md
      COMPATIBILITY.yaml
      CONVERGENCE_REPORT.yaml
      DELTA_REPORT.md
      IMPROVEMENT_REPORT.md
      MANIFEST.yaml
      RELEASE_NOTES.md
      VALIDATION.md
      program-execution-blueprint-template/
        AGENT_EXECUTION_CONTRACT.md
        ARCHITECTURE.md
        AUTHORITY_REGISTRY.yaml
        CHANGELOG.md
        CONVERGENCE_GATES.yaml
        CURRENT_STATE_DELTA.yaml
        CUTOVER_AND_ROLLBACK.yaml
        DECISION_REGISTER.yaml
        DEFINITION_OF_DONE.md
        DEPENDENCY_GRAPH.yaml
        DESIGN_RATIONALE.md
        DO_NOT_BUILD.yaml
        EVIDENCE_CATALOG.yaml
        EXECUTION_INDEX.yaml
        EXECUTION_TARGETS.yaml
        EXECUTION_WAVES.yaml
        EXECUTIVE_DECISION.md
        HANDOFF.md
        INSTANTIATION_GUIDE.md
        MANIFEST.yaml
        OBSERVABILITY_PLAN.yaml
        OPERATING_MODEL.md
        PHASE0_USER_CONFIG.yaml
        PROGRAM.yaml
        RISK_REGISTER.yaml
        RUNBOOK.md
        SOURCE_TRACEABILITY.yaml
        TASK_CARDS.yaml
        TEMPLATE_VARIABLES.yaml
        UNKNOWN_REGISTER.yaml
        VALIDATION.md
        WAIVER_REGISTER.yaml
        WORKSTREAMS.yaml
        schemas/
          acceptance-receipt.schema.json
          authority-registry.schema.json
          convergence-gate.schema.json
          convergence-gates.schema.json
          current-state-delta.schema.json
          cutover-and-rollback.schema.json
          decision-register.schema.json
          dependency-graph.schema.json
          do-not-build.schema.json
          evidence-catalog.schema.json
          execution-index.schema.json
          execution-targets.schema.json
          execution-waves.schema.json
          observability-plan.schema.json
          phase0-user-config.schema.json
          program.schema.json
          risk-register.schema.json
          source-traceability.schema.json
          task-card.schema.json
          task-cards.schema.json
          unknown-register.schema.json
          waiver-register.schema.json
          workstreams.schema.json
        scripts/
          instantiate.py
          validate_blueprint.py
      program-execution-controller-template/
        ARCHITECTURE.md
        CHANGELOG.md
        CONTROLLER.yaml
        DESIGN_RATIONALE.md
        INSTANTIATION_GUIDE.md
        MANIFEST.yaml
        RUNBOOK.md
        SECURITY.md
        TEMPLATE_VARIABLES.yaml
        VALIDATION.md
        policy/
          authority.yaml
          autonomy.yaml
          evidence.yaml
          parallelism.yaml
          remote-actions.yaml
          risk-tiers.yaml
          stop-conditions.yaml
          waivers.yaml
        references/
          APPROVALS_WAIVERS_AND_HANDOFF.md
          AUTHORITY_AND_RISK.md
          AUTONOMY_BRIDGE.md
          BLUEPRINT_MAPPING.md
          CONTRACTS_AND_SCOPE.md
          NEGATIVE_TEST_MATRIX.md
          RECOVERY.md
          REMOTE_ACTIONS.md
          SCHEDULER_AND_LEASES.md
          STATE_MACHINE.md
          VERIFICATION_AND_RECEIPTS.md
          WORKER_ADAPTER.md
        schemas/
          approval.schema.json
          attempt-receipt.schema.json
          controller.schema.json
          event.schema.json
          gate-evaluation.schema.json
          handoff-receipt.schema.json
          program-lock.schema.json
          repository-registration.schema.json
          source-contract.schema.json
          task-contract.schema.json
          verification-receipt.schema.json
          waiver.schema.json
        scripts/
          instantiate.py
          pec.py
          run_negative_tests.py
          validate_controller.py
          pec/
            __init__.py
            attempts.py
            blueprint.py
            cli.py
            common.py
            contracts.py
            controller.py
            dispatch.py
            exec_env.py
            gates.py
            generator_network.py
            ledger.py
            preflight.py
            reasons.py
            replan.py
            runtime.py
            signals.py
            state.py
            validation_ceiling.py
            workspace_reset.py
      scripts/
        generate_manifest.py
        instantiate_pair.py
        run_negative_tests.py
        validate_pair.py
        validate_replan.py
      shared/
        blueprint_identity.py
        schemas/
          action-authorization.schema.json
          campaign-source.schema.json
          evidence-reference.schema.json
          gate-evaluation.schema.json
          handoff-receipt.schema.json
          replan-revision.schema.json
      validation/
        validation_report.yaml
        validation_summary.md
    environment/
      program-execution/
        campaigns/
          pe-v3-hardening/
            integrity/
    integrations/
      __init__.py
      agent-identity/
        README.md
        identity_binding.py
        registry_reader.py
      autonomy-control-plane/
        README.md
        bridge.py
        contract_mapper.py
        grant.py
        program_authority.py
        worker_effect_hook.py
        worker_process.py
      bootstrap/
        README.md
        context_renderer.py
        peer_context.py
        peer_readiness.py
        status_probe.py
      cursor-task-tools/
        README.md
        background_transport.py
        foreground_transport.py
        task_mapper.py
      graphiti/
        README.md
        context_reader.py
      subagent-generated-data/
        README.md
        campaign_summary.py
        compile_units.py
        outcome_publisher.py
        receipt_projection.py
    mission/
      README.md
      binding.py
      mission.py
      schemas/
        mission-program-binding.schema.json
        mission.schema.json
    peer_execution/
      README.md
      __init__.py
      approvals.py
      base.py
      bindings.py
      context.py
      contracts.py
      core_receipts.py
      digests.py
      driver_execution.py
      errors.py
      execution.py
      front_door.py
      golden_vectors.py
      imports.py
      inference_route.py
      models.py
      permissions.py
      profiles.py
      protocol.py
      provider.py
      receipts.py
      replan_projection.py
      runner.py
      runtime_store.py
      schema_registry.py
      subprocess_runner.py
      terminal_receipts.py
      validation_command.py
      validation_gate.py
      validation_methods.py
      autonomy/
        README.md
        __init__.py
        bootstrap.py
        campaign_host.py
        claim_lease.py
        cli.py
        join_controller.py
        merge_coordinator.py
        models.py
        readiness.py
        resource_locks.py
        scheduler.py
        scope_disjoint.py
        sequence_allocator.py
        state_dir.py
        state_store.py
        validate_autonomy.py
        worker_lane.py
        examples/
        profiles/
    registry/
      EXECUTION_ADAPTER_HEALTH.yaml
      EXECUTION_ADAPTER_REGISTRY.yaml
      EXECUTION_CAPABILITY_INDEX.yaml
      EXECUTION_CONCURRENCY_POLICY.yaml
      EXECUTION_ERROR_MAPPING.yaml
      EXECUTION_FAILOVER_POLICY.yaml
      EXECUTION_PROFILE_REGISTRY.yaml
      EXECUTION_ROUTING_POLICY.yaml
      TARGET_VALIDATION_DEFAULTS.yaml
      stack-docs/
        actionlint.json
        bandit.json
        biome.json
        docker.json
        neo4j.json
        semgrep.json
    scripts/
      __init__.py
      accept_blueprint.py
      adapter_cli.py
      apply_repository_alignment.py
      blueprint_ops.py
      campaign_authority.py
      campaign_exec.py
      campaign_input.py
      campaign_pr_copy.py
      campaign_publish.py
      campaign_stack.py
      collect_evidence.py
      compile_architecture_intent.py
      compile_campaign_source.py
      context7_stack_proof.py
      evidence_causality.py
      gate_s0_baseline.py
      generate_manifest.py
      launchability.py
      pe_prepare_state.py
      pe_timing.py
      pe_trace.py
      pe_worker.py
      peer_execution_cli.py
      probe_executable_peers.py
      probe_execution_adapters.py
      provider_loader.py
      render_adapter_matrix.py
      render_capability_index.py
      replay_campaign.py
      router.py
      run_campaign.py
      run_conformance.py
      run_parity_gate.py
      run_peer_task_pipeline.py
      validate_campaign_promotion.py
      validate_execution_adapters.py
      validate_manifest.py
      validate_thin_providers.py
    templates/
      campaign-source-v2/
    validation/
      VALIDATION.md
      adapter_matrix.yaml
      history/
        VALIDATION.pre_peer_execution_core.md
        collision_report.pre_peer_execution_core.yaml
        source_reuse_report.pre_peer_execution_core.yaml
        validation_report.pre_peer_execution_core.yaml
  skill-adapters/
    LLM_RULE_ADAPTER_ROOTS.yaml
    SKILL_ADAPTER_ROOTS.yaml
execution-governance/
governance/
  ASSERTION_TYPES.yaml
  CHANGE_PROCESS.md
  POLICY_MODEL.md
  TRUST_MODEL.md
  community-inheritance.json
  architect-mode/
  auditor-mode/
  authority-bindings/
    auditor-execution.yaml
    canonical-agent-identity.yaml
    coding-agent-domain-binding.yaml
    coding-agent-execution.yaml
    operating-plane-v2.yaml
    org-invariants.yaml
  coding-agent-mode/
  cto-mode/
    MODE.yaml
    ownership.yaml
    schemas/
      audit_verdict.schema.json
      campaign.schema.json
      claims.schema.json
      cto-grants.schema.json
      decisions.schema.json
      integration-receipt.schema.json
      train.schema.json
    state/
      consumer-contract.yaml
      retention-policy.json
      schemas/
        campaign-aggregate.schema.json
        inbox-aggregate.schema.json
        lane-aggregate.schema.json
        ledger-aggregate.schema.json
        reservations-aggregate.schema.json
        session-aggregate.schema.json
  host-bindings/
    chatgpt.yaml
    claude-code.yaml
    cursor.yaml
    manus.yaml
  lcto-pec-mode/
  meta-planner-mode/
  operator-alignment/
    STATUS.yaml
    operator-doctrine.receipt.json
  planner-mode/
  policy/
    contracts/
      governance-resolve-receipt.v1.schema.json
      org-invariants.compiled.v1.schema.json
      policy-change.v1.schema.json
      policy-compile-receipt.v1.schema.json
      repo-invariants.schema.json
      resolved-governance-model.v1.schema.json
  projection-bindings/
    architecture-v2.yaml
    architecture.yaml
    autonomy.yaml
    capabilities-dependencies-v2.yaml
    capabilities-dependencies.yaml
    contracts-conformance-v3.yaml
    contracts-conformance.yaml
    evidence-provenance-v2.yaml
    evidence-provenance.yaml
    governance-v2.yaml
    governance.yaml
    identity-attribution.yaml
    pr-audit.yaml
    signals.yaml
    strategic-metacognition.yaml
    strategic-planner-value.yaml
    strategic-planning-context.yaml
    strategic-value.yaml
    technical-coordination.yaml
intelligence/
  pre-build-question-framework.md
  models/
    command_execution_risk.md
    escalation_need.md
    file_compliance_risk.md
  reasoning/
    reasoning-snapshot-generator.py
  standards/
  workspace/
kernels/
  Build.md
  Diagnose First Kernel.md
  Flawless Victory.md
  GMP Rules Hardening — Execute.md
  Gold Nugget Extractor 🚀.md
  Improve.md
  Leverage.md
  Pre-flight.md
  Preflight 2.md
  Recursive Alignment.md
  Recursive Improvement (L9).md
  Recursive Leverage.md
  Rules Hardening Batch Orchestrator.md
  Skill Hardening Batch Orchestrator.md
  Validate & Eliminate Stubs.md
  Validate & Fill Gaps.md
  Validate & Repair.md
  L9 Coding Control Plane/
    AGENTS.md
    ARCHITECTURE.md
    CHANGELOG.md
    CONTRIBUTING.md
    MANIFEST.md
    ROADMAP.md
    SECURITY.md
    SPECIFICATION.md
    package.json
    pyproject.toml
    ai-control-plane/
      AUDIT.md
      BUILD.md
      CHANGE.md
      DEFINITION_OF_DONE.md
      PLAN.md
      RELEASE.md
      VALIDATION.md
    docs/
learning/
  credentials-policy.md
  failures/
    check-must-not-recreate-archived.md
    integrity-tool-must-not-heal.md
    learned-lessons-corpus.md
    precommit-hook-attribution.md
    repeated-mistakes.md
    worktree-make-pr-wiring.md
    incidents/
      INC-2026-09-14-001-falsified-kernel-receipts.md
      INC-2026-10-04-001-unauthorized-pr-merge.md
      INC-2026-12-03-001-merge-queue-stall.md
      incident-report-corpus.md
  patterns/
    anti-patterns.md
    quick-fixes.md
  solutions/
    authentication-fixes.md
    json-issues.md
ops/
  README.md
  __init__.py
  command_center_client.py
  pytest_shard.py
  autonomy/
    README.md
    __init__.py
    acceptance_dry_run.py
    account_home.py
    architect_mode.py
    audit_evidence.py
    audit_patch.py
    audit_verdict.py
    auditor_mode.py
    authorize_merge.py
    branch_inventory.py
    breakglass_receipt.py
    campaign_pack.py
    capability_evidence.py
    ci_receipts.py
    ci_triage.py
    coding_agent_binding_gate.py
    coding_agent_mode.py
    coding_agent_run.py
    command_parse.py
    consumer_registry.py
    cto_campaign.py
    cto_claims.py
    cto_integrate.py
    cto_land.py
    cto_memory_snapshot.py
    cto_mode.py
    cto_state_backend.py
    cto_supersede.py
    cto_train.py
    dotgithub_protected_paths.py
    eie_intelligence.py
    execution_profile.py
    first_publication_gate.py
    fix_first_checks.py
    git_execution_exemption.py
    git_guardrails.py
    github_merge_authorization.py
    github_merge_probe.py
    host_binding.py
    l4_local.py
    lane_graph.py
    ledger_history.py
    local_execution_gate.py
    memory_lane_exemption.py
    merge_authority_switch.py
    merge_gate.py
    merge_policy.py
    merge_release_dispatch.py
    meta_planner_mode.py
    open_pr_probe.py
    operator_alignment.py
    operator_merge_instruction.py
    operator_time.py
    org_policy_binding.py
    planner_ceg.py
    planner_mode.py
    planner_state.py
    pool_archive.py
    pr_board.py
    pr_fleet.py
    pr_watch.py
    profile_loader.py
    projection_mode.py
    publish_authority.py
    queue_membership.py
    queue_train.py
    receipt_binding.py
    regen_refresh.py
    resolve_execution_gate.py
    root_file_advisory.py
    session_continuation.py
    session_debt.py
    session_role.py
    session_state.py
    session_succession.py
    stack_safe_merge.py
    strategic_handoff.py
    strategic_plan.py
    strategic_reconcile.py
    strategic_views.py
    supersede_verify.py
    surface_detect.py
    swarm_role_gate.py
    topology_ceg.py
    up_to_date_rule.py
    verification_bypass_gate.py
    worktree_isolation_gate.py
  ci_parity/
    README.md
    defense_pack.py
    defense_pack_trust.py
    findings.py
    fixtures.py
    install.py
    lsp_plugin.py
    lsp_telemetry.py
    manifest.py
    run.py
    sonar_status.py
    validate_manifest.py
    lanes/
  config/
    auditor-hold.json
    ci-debt-lsp-binding.json
    ci-debt-lsp-telemetry-policy.json
    commit-verification-contract.json
    core-binary-locks.source.json
    core-org-runtime-contract.source.json
    doctrine-baseline.rules.yaml
    dotgithub-owner-authorized-paths.json
    governance-runtime-contract.yaml
    llm_rules_projection.yaml
    memory-auth0-onboarding.yaml
    memory-binding.json
    memory-canonical-epoch.json
    memory-egress-allowlist.json
    memory-hook-envelopes.json
    memory-receipt-contract.json
    merge-authority.json
    merge-policy.json
    merge-policy.schema.json
    merge-queue.json
    merge-queue.schema.json
    mypy-error-ceiling.json
    pr-class-test-roots.json
    pr-test-coverage-baseline.json
    precommit-hook-contract.json
    publish-authority.json
    python-contract.json
    release-core.json
    root-file-protection.json
    state-binding.json
    uv-pin.json
    workspace-clean-routing.yaml
    vendor/
      l9-ci-core/
        binary-locks/
          gh-2.106.1.json
          gitleaks-8.24.3.json
  container/
    entrypoint.sh
  contracts/
    build_doctrine_census.py
    build_rule_doctrine_census.py
    build_rules.py
    cluster_doctrine.py
    detect_hidden_doctrine.py
    extract_doctrine.py
    render_cursor_rule.py
    resolve_rule_contracts.py
    validate_doctrine_ratchet.py
    validate_rule_binding.py
    validate_rule_projections.py
    adapters/
      cursor_rules.py
  graphiti/
    __init__.py
    graphiti_gate_lib.py
    hydration/
      __init__.py
      archive_transcript.py
      cli.py
      close_session.py
      compile_session_packet.py
      identity.py
      pickup_write.py
      redaction.py
      session_latches.py
      transcript.py
  hooks/
    README.md
    before-shell-execution-gate.sh
    before_mcp_code_graph_gate.sh
    before_mcp_merge_gate.py
    before_shell_execution_gate.py
    before_submit_merge_instruction.py
    before_submit_skill_router.py
    child_conversation.py
    graphiti-gate-edits.sh
    graphiti-gate-shell.sh
    graphiti-gate-subagent.sh
    graphiti-mark-ok.sh
    graphiti-prefetch.sh
    graphiti-reset-generation.sh
    graphiti-session-end.sh
    graphiti_common.sh
    graphiti_gate_runner.sh
    l4-local-execution-gate-shell.sh
    lifecycle-subagent-start.sh
    lifecycle-subagent-stop.sh
    plan_kernel_gate.py
    plan_memory_prefetch.py
    pr_gate_failure_shell.sh
    pre_tool_use_code_graph_gate.sh
    session_authored_paths.py
    session_end_governance_backup.sh
    session_start_bootstrap.sh
    session_start_code_graph_health.sh
    session_start_memory_orchestrator.sh
    workspace_open_plugin_loader.py
  lib/
    safe_https.py
  make/
  memory/
    README.md
    __init__.py
    agent_assertion.py
    agent_identity.py
    agent_lane.py
    agent_write.py
    auth0_native_oauth.py
    canonical_validation.py
    cli.py
    control_plane_client.py
    diagnostics.py
    environment_heal.py
    export_agent_assertion_env.sh
    governance_handoff.py
    hook_carrier.py
    hook_envelope.py
    hosted_hook_transport.py
    hydration.py
    identity_projection.py
    legacy_reconciliation.py
    materialize_agent_authority.py
    mcp_instantiation.py
    namespace_context.py
    plan_write.py
    print_agent_assertion_env.py
    receipt_contract.py
    receipts.py
    relay.py
    run_memory_mcp.sh
    runtime_binding.py
    seal_artifact_provenance.py
    search_identity.py
    session_contracts.py
    session_handoff.py
    session_state.py
    state_ref.py
    state_session.py
    state_task.py
    store_compat.py
    venv_ready.py
    schemas/
      l9.agent_memory_write.v1.schema.json
      l9.agent_memory_write.v2.schema.json
      l9.agent_memory_write.v3.schema.json
      l9.governance_handoff.v1.schema.json
      l9.session_handoff.v1.schema.json
      l9.strategic-plan-write.v1.schema.json
  pytest_plugins/
    l9_failed_tests.py
  reports/
    __init__.py
    gmp.py
    handoff_delivery.py
    publish.py
  schemas/
    rule-manifest.schema.json
    rule-metadata.schema.json
    rule-selection.schema.json
  scripts/
    README.md
    agent_worktree_start.sh
    attribute_tree_writers.sh
    audit_corpus_reachability.py
    audit_rule_references.py
    audit_rules_corpus.py
    auditor_bundle_currency.py
    backup_gate.sh
    backup_to_github.sh
    bootstrap_agent_environment.sh
    build_claude_skill_registry.py
    capability_utilization_report.py
    capture_rules_cleanup_preflight.py
    check_governance_wiring.sh
    check_rules_standard.py
    check_skills_standard.py
    classify_generated_dirtiness.sh
    classify_hydrate_state.py
    claude_bootstrap_receipt.py
    claude_projection.py
    claude_projection_snapshot.py
    clean_pyc.sh
    closeout_prune.py
    coding_projection_status.py
    compile_governance_policy.py
    compose_issue_body.py
    compose_pr_body.py
    core_binary_lock.py
    core_contract.py
    cto_operating_metrics.py
    docker_sandbox.py
    emit_claude_readiness.py
    ensure_authority_checkout.sh
    ensure_git_merge_drivers.sh
    ensure_gov_python.sh
    ensure_uv_environment.sh
    ensure_workspace_wired.sh
    fast_selection_nightly_coverage.py
    generate_commands_manifest.py
    generate_rules_manifest.py
    git_merge_driver_generated.sh
    git_merge_driver_versions.py
    governance_activate_fresh.sh
    governance_refresh_receipt.py
    governance_sync.sh
    hook_timings.py
    install_commit_hook.sh
    install_cursor_hooks_bootstrap.sh
    install_ide_profile.sh
    install_l9_dispatcher.sh
    install_pinned_uv.py
    install_state_client.py
    intelligence_index.py
    inventory_cursor_extensions.py
    inventory_mcp_servers.py
    l9_release.py
    main_bound_check.py
    make_database.py
    memory_pin_refresh.py
    memory_proof_credential_gate.py
    memory_proof_scope.py
    migrate_claude_orphan_skills.py
    normalize_rules_frontmatter.py
    open_pr_after_gate.sh
    operating_plane_v2_projection.py
    org_dotgithub.py
    post_merge_reuse.py
    pr_gate_failure.py
    pr_overlap_check.py
    pr_preflight.sh
    pr_threads.py
    probe_network_posture.py
    project_llm_rules.py
    projection_reuse_probe.py
    projection_verdict_reuse.py
    pytest_cutoff_report.py
    pytest_ignore_once.py
    read_code_scanning_alerts.py
    reconcile_claude_commands.py
    reconcile_claude_l9_skills.py
    reconcile_claude_settings.py
    reconcile_hooks_registry.py
    reconcile_llm_rule_adapters.py
    reconcile_llm_skill_adapters.py
    regenerate_autonomy_policy_loader.py
    relocate_plugin_siblings.sh
    render_bootstrap_context.py
    repo_hygiene.py
    resolve_changed_files.sh
    resolve_governance_model.py
    resolve_governance_paths.sh
    resolve_stack_tip.py
    run_ff_post_shelf.sh
    run_improve.sh
    run_mypy_tree.py
    run_native_publish.sh
    run_pr_gate.sh
    run_pr_precommit.sh
    run_pr_security.sh
    run_precommit_lint.sh
    run_pytest_suites.sh
    run_python_test_suites.py
    run_rules_stabilization_validation.sh
    run_skill_self_tests.py
    run_workspace_clean.sh
    scan_launchagents.py
    scratch_hold.py
    select_pr_pytest_paths.py
    semantic_compiler_pin.py
    session_authored_ledger.py
    session_end_dirt_close.py
    session_end_preserve.py
    session_start_runtime_report.py
    setup_claude_code_plugins.sh
    setup_workspace_symlinks.sh
    stack_pr.py
    sync_generated_artifacts.py
    sync_org_pr_template.py
    sync_selected_rules.py
    topology_query.py
    uv_environment_lock.py
    validate_adr_identity.py
    validate_autonomy_contracts.py
    validate_ci_governance_projection.py
    validate_cited_commits.py
    validate_commands_manifest.py
    validate_commit_verification_contract.py
    validate_cto_grants.py
    validate_cto_write_effect.py
    validate_generated_allowlist.py
    validate_gh_package_deps.py
    validate_git_denial_residue.py
    validate_governance_contract_surface.py
    validate_governance_no_hardcoded_paths.sh
    validate_governance_symlinks.sh
    validate_legacy_doctrine_residue.py
    validate_max_velocity.py
    validate_memory_egress_boundary.py
    validate_org_policy.py
    validate_precommit_hook_contract.py
    validate_python_contract.py
    validate_root_file_protection.py
    validate_rules_manifest.py
    validate_surface_profile_authority.py
    validate_tests_no_docs.py
    validate_workflow_action_pins.py
    verify_docker.sh
    verify_projection_bundles.py
    verify_worktree_clean.py
    wire_governance_workspace.sh
    workspace_clean.py
    worktree_add_wired.sh
    write_pr_summary.py
    write_runtime_readiness_receipt.py
    adapters/
      agentdocs.sh
      cursor.sh
    lib/
      README.md
      __init__.py
      bind_memory_interpreter.sh
      ci_pr_scope.sh
      cursor_plans_store.sh
      dirtiness.py
      fetch_receipt.sh
      gh_auth_probe.sh
      gh_graphql.sh
      gh_subscribe_pr.sh
      git_remote_head.sh
      path_contracts.sh
      plugin_siblings.sh
      pr_thread_routes.py
      precommit_log.sh
      publish_memory_switch.py
      repo_write_lock.sh
      resolve_pr_stack.sh
      retire_leftover_launchagents.sh
      rule_frontmatter.py
      rules_overlay.sh
      run_with_timeout.sh
      session_git_excludes.py
      session_git_excludes.sh
      ssot_machine_local_keep.sh
      surface_detect.sh
      venv_ready.sh
      workspace_kind.sh
      workspace_link_health.sh
      workspace_roots.py
  secrets/
    README.md
    authed_npm.sh
    aws_cli_preflight.py
    bootstrap_agent_env.sh
    capability_bind.py
    capability_exec.py
    capability_registry.py
    gh_npm.sh
    hydrate_infisical.py
    infisical_cli_login.py
    infisical_http.py
    infisical_token_cache.py
    legacy_refs.py
    login_registry.py
    operator_only_iam.py
    port_aws_to_infisical.py
    provider_error.py
    provision_memory_hook_principal.py
    provision_memory_operator_grants.py
    register_box_secrets.sh
    resolve_secret.py
    run_vault_mcp_bridge.sh
    session_start_secrets.py
    surface_trust.py
    sync_actions_secrets.py
    sync_secrets_registry.py
    validate_capability_contract.py
    validate_capability_hosts.py
    vault_http.py
    vault_mcp_bridge.py
  skill_routing/
    __init__.py
    materialize.py
    receipt.py
    registry.py
    resolve.py
    route_prompt.py
    session_locator.py
    user_text.py
  systemd/
    README.md
    l9-session-binding.sh
    l9-cog.service.d/
    l9-governance.service.d/
  ui-operator/
    README.md
    console.py
    jit_drafter.py
    cartridges/
      github-packages-actions-access.yaml
      vercel-project-settings-stub.yaml
    schemas/
      cartridge.schema.yaml
      receipt.schema.yaml
pipeline/
  pipeline_kickstart.md
  pipeline_midstream.md
  pipeline_precommit.md
profiles/
  advanced-features.md
  dev_mode.md
  operational-health.md
  orchestrator.md
  reasoning_docs.md
  reasoning_l9.md
  reasoning_technical_operations.md
  security-access.md
  session-startup-protocol.md
  versioning.md
  workflow-governance.md
  ynp_mode.md
prompts/
protocols/
  GMP VARIABLE PROMPT.v1.1.md
  GMP VARIABLE SPEC.v1.1 .md
  GMP-Action-Prompt-Canonical-v1.0.md
  GMP-Audit-Prompt-Canonical-v1.0.md
  GMP-System-Prompt-v1.0.md
releases/
  POLICY_RELEASE.schema.yaml
reports/
  rules-cleanup-rename-map.yaml
  archive-retirement/
  end-session/
    governance-handoff/
      2026-11-07-pr839-db9c804b328b.md
      2026-11-12-pr955-a828df416670.md
    session-handoff/
      2026-11-07-pr839-db9c804b328b.md
      2026-11-12-pr955-a828df416670.md
  gmp/
    GMP-Report-129-Build-docs-plans-route-session-friction-5f1c2a9e-plan-md.md
    GMP-Report-130-Build-docs-plans-surface-profile-friction-7c3e9a14-plan-md.md
    GMP-Report-131-Build-authority-drift-detect-plan-md.md
    GMP-Report-132-Build-docs-campaigns-12-13-26-org-authority-closure-be53e47c.md
    GMP-Report-132-Build-scoped-pytest-performance-plan.md
    GMP-Report-132-Reuse-revision-bound-verified-Foundation-admission-evidence.md
    GMP-Report-133-Build-live-PR-watch-observation-owner.md
    GMP-Report-134-Build-docs-plans-lane-finding-threads-b4e91c27-plan-md.md
  historical-intelligence-retirement/
  legacy-retirement/
    measurements.md
    retirement-receipt.json
  wip-eviction/
rules/
  RULES-MANIFEST.json
  RULES-MANIFEST.md
  RULES-MANIFEST.yaml
schemas/
  org-invariants.schema.json
scripts/
  __init__.py
  claude-deepseek.sh
  generate_subsystem_readmes.py
  preflight.sh
  verify-routing.sh
security/
  api-key-verification.md
  security-audit.md
skills/
  AUTONOMY_MANIFEST.yaml
  l9-api-smoke-testing/
    SKILL.md
  l9-architecture-decision-records/
    SKILL.md
    references/
  l9-architecture-expression/
    SKILL.md
    agents/
    references/
      contract-examples/
    scripts/
      birth_questions.py
      closed_code.py
      declared_symbols.py
      executable_closure.py
      expression_fidelity.py
      law_chain.py
      native_compiler_bridge.py
      native_requirements.py
      qualify_compiler_input.py
      validate_expression.py
  l9-audit-plans/
    SKILL.md
    agents/
    references/
    scripts/
      refine_plans.py
      run_audit_plans.py
      self_test.py
  l9-auditing-performance/
    SKILL.md
    references/
  l9-auditing-security/
    SKILL.md
    references/
  l9-bounded-autonomy/
    SKILL.md
    references/
  l9-chat-extraction/
    SKILL.md
    references/
  l9-claude-code-deepseek/
    SKILL.md
  l9-claude-coding-contract-compiler/
    README.md
    SKILL.md
    agents/
    examples/
    references/
    schemas/
    scripts/
      compile_contract.py
      generate_claude_settings.py
      generate_preflight.py
      plan_decomposition.py
      validate_chain.py
      validate_contract.py
  l9-code-analysis/
    SKILL.md
    references/
  l9-code-graph-rag-mcp/
    SKILL.md
    scripts/
      code_graph_batch_index.sh
      code_graph_cli.py
      code_graph_gmp_baseline.sh
      code_graph_health.sh
      code_graph_plasticos_gate.py
  l9-code-maintenance/
    SKILL.md
    references/
    scripts/
      code_maintenance.py
      refactor_sweep.py
      self_test.py
  l9-coding-agent/
    README.md
    SKILL.md
    agents/
    catalogs/
    contracts/
    evals/
    integrations/
    kernels/
    references/
    runtime/
    schemas/
    scripts/
      admission_evidence.py
      validate_execution_contract.py
      validate_lazy_bootstrap.py
      validate_runtime_alignment.py
      verify_canonical_binding.py
  l9-component-verification/
    SKILL.md
    references/
  l9-context7-docs/
    SKILL.md
  l9-dag-authoring/
    SKILL.md
    agents/
    contracts/
    policies/
    references/
    scripts/
      classify_conversion_disposition.py
      classify_graph_kind.py
      convert_session_to_langgraph.py
      inspect_repo_surfaces.py
      probe_registration.py
      render_receipt.py
      self_test.py
      validate_command_trigger.py
      validate_langgraph_source.py
      validate_request.py
      validate_session_dag_source.py
  l9-e2e-blocker-resolution/
    SKILL.md
    references/
  l9-end-session/
    SKILL.md
    references/
  l9-forge/
    SKILL.md
    references/
  l9-gap-analysis/
    SKILL.md
    references/
  l9-git-work-preserve/
    SKILL.md
    agents/
    references/
    scripts/
      diagnose_ref_value.py
      extract_path_union.py
      git_fetch.py
      harvest_worktree_dirt.py
      inventory_git_work.py
      pack_self_test.py
      prune_execute.py
      prune_open_pr_copies.py
      triage_preserved_refs.py
      validate_pack_structure.py
  l9-global-architect/
    SKILL.md
    agents/
    bindings/
    catalogs/
    contracts/
    decisions/
    evals/
    integrations/
    kernels/
    references/
      reasoning-foursome/
        references/
    runtime/
    schemas/
    scripts/
      validate_architecture_synthesis.py
      validate_product_architecture_decision.py
      validate_run_state.py
      validate_runtime_alignment.py
      verify_architecture_intelligence.py
      verify_coding_delegation.py
      write_plan_run.py
  l9-governance-symlinks/
    SKILL.md
  l9-graphiti-memory/
    SKILL.md
  l9-incident-response/
    SKILL.md
    references/
  l9-intelligence-harvest/
    SKILL.md
    agents/
    contracts/
    meta/
    policies/
    references/
    scripts/
      _common.py
      bind_request.py
      inventory_source.py
      qualify_nuggets.py
      rank_nuggets.py
      render_brief.py
      self_test.py
      validate_harvest.py
  l9-issue-remediation/
    SKILL.md
    agents/
    references/
    schemas/
    scripts/
      close_resolved_issue.py
      cluster_rank.py
      converge_action.py
      converge_run.py
      dispositions.py
      fleet_discover.py
      issue_ingest.py
      open_issues_gate.py
      ownership.py
      pack_io.py
      post_issue_comment.py
      post_merge.py
      pr_landing.py
      secret_redact.py
      self_test.py
      session_ref.py
  l9-kubernetes-deploying/
    SKILL.md
    references/
  l9-mac-storage-triage/
    README.md
    SKILL.md
    agents/
    bin/
    config/
    handoffs/
      current/
      examples/
    references/
    scripts/
      00-diagnose.sh
      01-summarize.sh
      02-initialize-env.sh
      03-validate-env.sh
      04-plan.sh
      05-apply.sh
      06-verify.sh
      07-inventory-noise.sh
      08-focus-layout.sh
      09-emit-findings.sh
      emit-findings.py
      inspect-sparse-file.sh
      mode-run.sh
      scan-ncdu.sh
      actions/
        delete-verified-source.sh
        docker-prune-unused.sh
        empty-trash.sh
        mail-cache-remove.sh
        offload-rclone.sh
        purge-stale-caches.sh
        spotlight-exclusions.sh
        spotlight-reindex-prepare.sh
      lib/
        common.sh
    steps/
  l9-memory-consumer-rebind/
    SKILL.md
    references/
    scripts/
      verify_wheel_digest.py
  l9-monitoring-terminal-errors/
    SKILL.md
  l9-pipeline-audit/
    SKILL.md
    agents/
    references/
    scripts/
      audit_pipeline.py
      audit_plans.py
      audit_plans_self_test.py
      harvest_plan_invariants.py
      run_intelligence_harvest.py
      self_test.py
      shelf_plans.py
      shelf_plans_self_test.py
  l9-pipeline-orchestrator/
    README.md
    SKILL.md
    advance.py
    apply_branch_protection.py
    automerge_gate.py
    make_state.py
    verify_branch_protection.py
  l9-plan/
    SKILL.md
    agents/
    references/
    schemas/
    scripts/
      emit_gmp_phase0.py
      paths.py
      render_campaign_source.py
      render_plan_markdown.py
      render_plan_pe_autonomy.py
      route_plan.py
      self_test.py
      sync_cursor_plan_template.py
      validate_exemplary_skill.py
      validate_pack_structure.py
      validate_plan_document.py
      validate_plan_kernel_receipt.py
  l9-plan-simple/
    SKILL.md
    agents/
    references/
    schemas/
    scripts/
      admit_plan.py
      generate_plan_section_receipt.py
      paths.py
      plan_sections.py
      run_plan_pipeline.py
      self_test.py
      validate_plan_section_receipt.py
  l9-pr-audit/
    SKILL.md
    adapters/
    agents/
    integrations/
    references/
    schemas/
    scripts/
      assemble_audit.py
      build_audit_bundle.py
      build_change_ledger.py
      collect_snapshot.py
      deterministic_closure.py
      execute_mutation_probe.py
      finding_threads.py
      law_seeds.py
      probe_facts.py
      reproduce_findings.py
      run_audit.py
      run_tests.py
      self_test.py
      swarm_audit.py
      verify_canonical_authority.py
  l9-pr-digest/
    SKILL.md
    agents/
    references/
    scripts/
      pr_digest.py
      pr_digest_core.py
      pr_digest_render.py
      pr_evidence.py
      require_digest.py
      self_test.py
  l9-pr-integration-testing/
    SKILL.md
    references/
    scripts/
      apply_review.py
      bind_github.py
      integrate.py
      publish_integration_pr.py
      quick.py
      validate_evidence.py
  l9-pr-remediation/
    README.md
    SKILL.md
    agents/
    references/
    runtime/
    scripts/
      README.md
      accept_issue_handoff.py
      catch_up.py
      codeql_fetch.py
      debt_audit.py
      gate_receipt.py
      ingest_signals.py
      issue_handoff.py
      pr_live.py
      protocol.py
      publish_cycle.py
      reply_threads.py
      require_audit.py
      self_test.py
      semgrep_fetch.py
      sonar_fetch.py
      stack_propagate.py
      validate_plan.py
  l9-prompt-engineering/
    SKILL.md
  l9-python-tdd-with-uv/
    SKILL.md
  l9-recursive-optimization/
    SKILL.md
    references/
  l9-release-publication/
    SKILL.md
    scripts/
      verify_github_release.py
      verify_release_tag.py
  l9-repo-birth/
    SKILL.md
  l9-repo-index/
    SKILL.md
    references/
  l9-repo-sync/
    SKILL.md
    agents/
    references/
    scripts/
      ff.sh
      ff_shelf.py
      self_test.py
      validate_pack_structure.py
  l9-repository-renovation/
    README.md
    SKILL.md
    references/
    schemas/
    scripts/
      api_surface.py
      audit_repository.py
      common.py
      compare_audits.py
      compile_contract.py
      render_pr_body.py
      run_validation_matrix.py
      self_test.py
      validate_contract.py
      validate_exemplary_skill.py
      validate_pr_pack.py
  l9-secrets/
    SKILL.md
    agents/
    references/
  l9-setting-up-terraform/
    SKILL.md
  l9-skill-compiler/
    README.md
    SKILL.md
    adapters/
    policies/
    references/
    schemas/
    scripts/
      _common.py
      package_skill.py
      scan_skill_topology.py
      validate_exemplary_skill.py
      validate_skill_pack.py
      validate_smart_exemplary_spec.py
  l9-strategic-plan/
    README.md
    SKILL.md
    agents/
    references/
    scripts/
      check_sv_assessment.py
      compare_sv_claims.py
      conftest.py
      evaluate_behavior.py
      script_loader.py
      validate_working_plan.py
      verify_sv_binding.py
  l9-structured-reasoning/
    README.md
    SKILL.md
    agents/
    references/
    schemas/
    scripts/
      compare_runs.py
      evaluate_confidence_cases.py
      evaluate_fixtures.py
      route_reasoning.py
      self_test.py
      validate_exemplary_skill.py
      validate_ledger.py
      validate_skill.py
  l9-ui-operator/
    SKILL.md
    playbooks/
    references/
  l9-update-agent-docs/
    SKILL.md
    contracts/
    references/
    scripts/
      README.md
      adr_compile.py
      compile_semantic_obligations.py
      compiled_docs.py
      consumer_snapshot.py
      doc_change.py
      doc_filetree.py
      doc_llm.py
      doc_obligations.py
      doc_owned_write.py
      doc_policy.py
      doc_root.py
      doc_surface_analysis.py
      generate_module_readmes.py
      readme_evidence.py
      readme_model.py
      readme_quality.py
      readme_renderers.py
      repo_docs.py
      root_contracts.py
      self_test.py
      source_facts.py
      validate_pointer_headings.py
      surface_analyzers/
        README.md
        __init__.py
        makefile.py
        openapi.py
        pyproject.py
        python_project.py
        workflow.py
  l9-violations/
    SKILL.md
    records/
    references/
    scripts/
      check_register.py
  l9-wire-into-repo/
    SKILL.md
    references/
    scripts/
      self_test.py
      validate_wiring_fixture.py
  l9-ynp/
    SKILL.md
    references/
    scripts/
      self_test.py
tools/
  check_repo_hygiene.py
  assurance/
    check_canonical_identity_projection.py
  authority/
    extract_bundle_data.py
    prior_release.py
    produce_projection_bundle.py
    project_canonical_identity.py
    reconcile_projection_bundles.py
    verify_coding_projection.py
  l9_agent_ui_control/
    README.md
    __init__.py
    config.py
    decorators.py
    drive_ibpc_paste.py
    drive_ssms_extract.py
    executor.py
    install_local.sh
    install_remote_tunnel.sh
    integrity_check.py
    local_console.py
    phase_b_extract.sh
    reverse_tunnel.sh
    runner.py
    task_queue.py
    websocket_client.py
    helpers/
      __init__.py
      logging.py
    sql/
      01_catalog_tables.sql
      02_catalog_columns.sql
      03_discover_payment_like_tables.sql
      04_list_p0_dump_targets.sql
      05_probe_payment_tops.sql
      07_p0_sample_tops.sql
workflows/
  README.md
  __init__.py
  gmp_enforcer.py
  gmp_executor.py
  harvest_deploy.py
  harvest_executor.py
  lint_fix_executor.py
  migrate_executor.py
  runner.py
  state.py
  use_harvest_executor.py
  wire_executor.py
  dags/
    __init__.py
    dag_authoring_dag.py
    gmp_execution_dag.py
    gmp_langgraph_executor.py
    harvest_deploy_dag.py
    inspect_dag.py
    intelligence_harvest_dag.py
    plan_simple_build_dag.py
    pr_train_dag.py
    readme_pipeline_dag.py
    refactoring_dag.py
    slash_command_update_dag.py
    wire_dag.py
    _runtime/
      __init__.py
      durable_checkpointer.py
    gmp/
      __init__.py
      executor.py
      graph.py
      routing.py
      state.py
      nodes/
        __init__.py
        core.py
    intelligence_harvest/
      __init__.py
      executor.py
      graph.py
      nodes.py
      routing.py
      state.py
  defs/
    gmp-execution.yaml
    harvest-deploy.yaml
    readme-pipeline.yaml
    workflow-template.yaml
  nodes/
    __init__.py
    checkpoint.py
    deploy.py
    extract.py
    inject.py
    report.py
    validate.py
  session/
    __init__.py
    interface.py
    registry.py
```
