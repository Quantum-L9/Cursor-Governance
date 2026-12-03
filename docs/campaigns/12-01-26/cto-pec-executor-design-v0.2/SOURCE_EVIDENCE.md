# Source evidence and limitations

## Frozen observations for this candidate

Main branch refs were read through the GitHub connector for v0.1 and retained here as historical immutable anchors; v0.2 separately checked live repository metadata for the requested hosting/privacy revision. These are immutable evidence anchors, not a claim that they will remain current when implementation starts.

| Repo | SHA | Observation |
|---|---|---|
| Quantum-L9/Cursor-Governance | `0ece061e19e9f28f92a19d687e11adb527c5f62f` | Main includes #1337 classic-protection refusal fix; public repository; protocol v6 at inspected revision |
| Quantum-L9/.github | `d58d0042ff1e4cc2960e3d603b613ad0813b4b47` | #300 handoff merged; canonical registry and authority-model sources read; auditor candidate #299 not treated as admitted |
| Quantum-L9/l9-deploy | `4319719b0b5154367c50ebccd7e9015b097f40a4` | Private infrastructure/deployment control plane; existing profile-based provisioning, release and receipt boundaries |
| Quantum-L9/L9-Ops-MCP | `e372d303ee03cefc56f0179098eb6a2ebb011257` | Private context/kernel MCP control plane, not an established execution ingress |
| Quantum-L9/l9-state | `354a177e0fa7e3e50d7954df00ea9b5f796fccf7` | Previously inspected candidate topology/README/service; source implementation exists but admitted running realization not demonstrated; user explicitly states not usable |

## v0.2 operator decision and fresh metadata check

- Operator instruction: lock hosting on Hetzner; make Cursor-Governance private after the current deployment sprint and before deploying to a host; skip the workstation entirely. D04 and D07 record the decision; D06 expresses the minimal same-repository dispatch design recommendation. Do not reopen the locked host/privacy choice.
- Authenticated GitHub `get_repo` observation for [Quantum-L9/Cursor-Governance](https://github.com/Quantum-L9/Cursor-Governance): repository ID `1071079160`, default branch `main`, `visibility=public`. This is a fresh metadata observation, not a new source SHA or a visibility mutation. Post-sprint private visibility remains unproven. Re-resolve source revisions after sprint close and check the actual private repository identity and access policies before deploying.
- The prior public-repository objection is resolved as a design constraint, not as a completed settings change. Private conversion eliminates the proposed need for an ingress-only repository but does not by itself establish trusted-runner isolation. P1/P3/P6 now require independent positive and negative privacy/cutover evidence. Source revisions below remain the original observed evidence and are not silently promoted to current law.

## Cursor-Governance inspected owner anchors

Every path below is relative to the frozen Cursor-Governance SHA above. Link prefix: https://github.com/Quantum-L9/Cursor-Governance/blob/0ece061e19e9f28f92a19d687e11adb527c5f62f/

| Anchor | Blob SHA observed | Material fact |
|---|---|---|
| `environment/program-execution/README.md` | a9ac2346970da6740820e3807824684cafbcfa49 | One live campaign path, existing controller/provider boundary and terminal publication |
| `environment/program-execution/core/ARCHITECTURE.md` | 30f29b984e87b26813a74f73b1b395b2fe107665 | Separate definition/runtime/evidence/program verdict and controller authority |
| `environment/program-execution/peer_execution/README.md` | 0a322b7ca325cddd4c54af6ec2f5c380ade0f54a | One front door; ambiguous side effects not retried; provider claim is not verification |
| `environment/program-execution/registry/EXECUTION_CONCURRENCY_POLICY.yaml` | dee053be1d3ec86a6dba1b414a29c6dc4e573bf8 | 4 active, 2 mutating, 1 per lineage |
| `environment/program-execution/registry/EXECUTION_ROUTING_POLICY.yaml` | 9f0aa39ffbaf8f8e9ab6357cb3b71a00f7e44f7d | Match capabilities/authority; no mutation hedging; provider cannot self-verify |
| `environment/agents/PEER_RUNTIME_BINDINGS.yaml` | 3ad0a78ad4ba16ee6a93d86a0681cb549c03abd5 | One canonical peer/provider/profile binding; Claude CLI already bound |
| `environment/program-execution/adapters/claude-code/provider.py` | ab541f4ed7ef01507ff0aebe6d37c52353189f1f | Existing CLI invocation, permission rendering, timeout, model/backend hints |
| `environment/program-execution/peer_execution/subprocess_runner.py` | be52f61c99f5c9c152f6d7bb269a66c37b96e475 | Parent environment inheritance and timeout process-group termination |
| `environment/program-execution/peer_execution/runtime_store.py` | bae624b691992dd4a7b5e2c862ae5a459531b09a | Atomic JSON runtime storage; not proof of cross-host or transactionally fenced dedup |
| `environment/program-execution/peer_execution/execution.py` | 186e5d3639d71fde648d42f195800aca6e77acd1 | Request, provider evidence, receipts and lifecycle |
| `ops/make/campaign.mk` | f83c44f232b1d9c1f34094f90857de86bc6fb75b | Registered entry; explicit invocation and workspace binding |
| `environment/program-execution/scripts/campaign_authority.py` | 9ff584cd0b3600c42f44560779a77c2075abeaf0 | Explicit operator-only invocation, matching active coding projection and lane ceiling |
| `environment/program-execution/scripts/run_campaign.py` | eeaa7d14cd608d960c310b4e2124914ec6ae69e9 | Worktree/isolation/compiler/publication flow; refuses alternate publish routes |
| `environment/program-execution/scripts/campaign_publish.py` | 65a42575d6df184487d526b0ee19153874837047 | L4, SSOT publication; one campaign branch; refresh behavior; exact publication record |
| `Makefile`, `ops/make/publish.mk` | a34f34ff37c272b065987d8701b9a84fd3d07e0c; 29f3fada96988734ac6b6da77ff2d6bb124b9081 | Publish entry graph observed; detailed executable preflight not fully verified, so no runnable delegation emitted |
| `governance/cto-mode/MODE.yaml` | c1c5c628ccde5e2cdfc34fa5cb103929d724152a | v6 host transports and fixed pool; audit alongside CI |
| `ops/autonomy/cto_campaign.py` | 91c055e5bc1a678c67d929a17a7ce35022e0ab3b | Local advisory campaign, decisions and tick snapshot; no permission grant |

Current source .github anchors: `semantics/canonical_sources.yaml` blob 0567d2848aac6263c2d3a33832ea55cc482224fe; `semantics/authority_model.yaml` b0337e8912470d76ae64a7cbd0bd95752384f7b2; `semantics/projection_profiles.yaml` 2da3de91b7aff8c31cf088a981779e7bfc9f114a. Registry/profile declaration located at frozen authority revision. The actual GAR observer projection artifact and owner verification receipt were not obtained. Full AuthorityResolution/GARReceipt producer validation was not run. Therefore do not claim verified canonical projection consumption or architecture convergence. The implementation agent must resolve this before freezing a canonical binding or changing admitted law.

Prior handoff sources: https://github.com/Quantum-L9/Cursor-Governance/pull/1344 and https://github.com/Quantum-L9/Cursor-Governance/pull/1345. One-PR candidate: https://github.com/Quantum-L9/Cursor-Governance/pull/1334. G28 candidate: https://github.com/Quantum-L9/Cursor-Governance/pull/1325. Semantic admission candidate: https://github.com/Quantum-L9/.github/pull/299. Re-read live PR status, exact revision and authority before using any of these. These are evidence/spec references, not admission or execution grants.

## External primary sources (observed December 1, 2026)

- Hetzner published price change: https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/ (effective June 15 2026, EU examples, excluding IPv4/VAT).
- Hetzner cost-optimized capacity/availability: https://www.hetzner.com/cloud/cost-optimized/ ; shared/dedicated CPU distinction: https://docs.hetzner.com/cloud/servers/faq/ . Availability and account-specific price remain unverified.
- DeepSeek Anthropic compatibility and Claude Code integration reference: https://api-docs.deepseek.com/guides/anthropic_api/ . Current model and account settings must be independently chosen/verified. Compatibility behavior is not assurance that PEC works on the proposed host.
- Claude Code cloud and self-hosted environments: https://code.claude.com/docs/en/claude-code-on-the-web ; overview https://code.claude.com/docs/en/overview ; settings https://code.claude.com/docs/en/settings . Eligibility and CTO-to-local execution route not established.
- GitHub dispatch API: https://docs.github.com/en/rest/actions/workflows ; runner group access https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/manage-access ; runner security https://docs.github.com/en/actions/reference/security/secure-use . Fine-grained dispatch requires Actions write; exact actual cloud identity and selected workflow restriction must be proven.

## Evidence boundary

Observed source excerpts and immutable coordinates support this candidate, but the entire source tree, deployment contracts, security enforcement and real runtime have not been exhaustively audited. No repository changes, paid calls, host provisioning, dispatch, code implementation, test runs or release decisions occurred. The operator-reported prior local DeepSeek campaign success is not independently replayed and is not a rollout prerequisite. No exact execution grant, private conversion, approved workflow/runner configuration, host deployment or actual dispatch has been established. No additional dispatch repository is in scope. Package validation checks internal document references and coverage, not external behavior.
