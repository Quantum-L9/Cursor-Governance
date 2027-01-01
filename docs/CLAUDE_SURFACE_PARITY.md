# Claude surface parity matrix

Every Claude cloud surface — Desktop (Cloud mode), Mobile, Web, and
`claude --cloud` CLI — bootstraps the **same** governance adapter
(`environment/agents/adapters/claude-code/`) against the **same** ephemeral
runtime clone of `Quantum-L9/Cursor-Governance`. They therefore share one
environment contract. Cursor shares the same *behavioral* contract (same rules,
skills, commands, governance revision) but a **different transport**
implementation (Cursor loads `.mdc` rules through the `l9-governance` plugin;
Claude mounts the projected `.md` tree at `.claude/rules`).

Expected, per `l9.claude_operational_parity_convergence.v1`:

- Claude cloud surfaces share one environment contract → **true**
- Cursor shares the behavioral contract → **true**
- Cursor and Claude share the transport implementation → **false**

## The one contract (shared across all Claude cloud surfaces)

| Axis | Contract | Authority |
|---|---|---|
| Canonical governance revision | GitHub default branch `main`, resolved live | `origin/main`; readiness `governance_SHA` |
| Enabled skills | projected per-skill symlinks from the skill registry | `claude_projection.py` (skills) |
| Enabled commands | per-command symlinks from `commands/COMMANDS_MANIFEST.yaml` | `claude_projection.py` (commands) |
| Rules contract | `environment/generated/llm-rules/**` mounted at `.claude/rules` | `claude_projection.py` (rules) |
| Plugin required state | Desktop: `plugins.desired.json` (core + desktop_only). Hosted: marketplace skip is READY, not a required plane. | `claude_projection.py` (plugins) |
| MCP contract | `.mcp.json` is a projection of `mcp.template.json` (single MCP authority) | `claude_projection.py` (mcp) |
| Memory backend | Cursor Graphiti front door only (`ops/graphiti`); no side door | rule 03; CANONICAL_LAW §8 |
| Memory capability | Canonical `l9-graphite-memory` control plane over stdio (`ops/memory`); `memory.cli` / control plane / `memory.mcp`; no URL, no bearer, broker retired | `emit_claude_readiness.py --memory-probe`; adapter `mcp.template.json` (stdio, gated on `L9_MEMORY_INTERPRETER`) |
| Secret boundary | `model-controlled` — no broker/Infisical/Graphiti secret on the surface | `verify_account_env.py` prohibited set |
| Makefile facade | one Governance Makefile; `l9` dispatcher exposes CONSUMER_SAFE targets | `L9_CONSUMER_SAFE_TARGETS`; `docs/L9_DISPATCHER.md` |
| PR validation | governance Makefile `pr` via `l9 pr` / `make -C "$GOV" pr WS="$PWD"` → `open_pr_after_gate.sh` (REST); changed-files gate; consumer repo needs no local `pr` target (a repository declared native in `ops/config/publish-authority.json`, today IB-Odoo_19 → base `Staging`, is delegated to its own `make pr` once). Gate-only diagnosis is `OPEN_PR=0 l9 pr`. Same finish as Cursor: authorize-release then `PR_REMEDIATE=0 make pr` / `l9 pr`. No surface runs tree kernels here (AGENTS.md, 2026-10-06 L4 / publication assurance correction). | governance Makefile `pr` (`docs/L9_DISPATCHER.md`); Profile `session_start_block` |
| Push authority | available when repo release law + L4 release receipt allow | `l4_local.py`; `open_pr_after_gate.sh` |
| Merge authority | as shipped (`ops/config/merge-authority.json` `disabled`, §6.2.16) not checked: a ready PR is merged when the operator asks; exceptions in §6.2.25 item 9 and §6.2.26. Unless it says `disabled`: per-PR exact-head human authorization (§6.2.13–§6.2.15) or human breakglass. No standing env boolean in either | `merge_gate.py`; `authorize_merge.py` |
| Readiness schema | `l9.claude-readiness.v1` (this repo) | `emit_claude_readiness.py` |

## Parity matrix (E2E observation)

`E2E result` is **OBSERVED** only when this execution environment can actually
launch or inspect that surface. A surface this environment cannot drive is
**BLOCKED pending real execution** — never marked PASS from config files alone
(contract `external_surface_rule`, stop condition
`do_not_claim_mobile_desktop_web_parity_without_runtime_evidence`).

| Surface | Environment contract | Transport | E2E result | Evidence |
|---|---|---|---|---|
| `claude --cloud` CLI | shared (above) | Claude adapter → runtime clone | **OBSERVED** | this session; live readiness receipt |
| Claude Desktop (Cloud) | shared (above) | Claude adapter → runtime clone | **BLOCKED** | not launchable from here — run the probe below |
| Claude Mobile | shared (above) | Claude adapter → runtime clone | **BLOCKED** | not launchable from here — run the probe below |
| Claude Web | shared (above) | Claude adapter → runtime clone | **BLOCKED** | not launchable from here — run the probe below |
| Cursor (reference) | shared behavioral contract | Cursor plugin (`.mdc`); **different transport by design** | **BLOCKED** | not launchable from here — run the probe below |

### Observed surface: `claude --cloud` CLI (this session)

The live readiness receipt (`~/.l9/claude/readiness-receipt.json`, schema
`l9.claude-readiness.v1`) is the evidence. On this hosted surface it reports
`overall_readiness = DEGRADED`: the structural contract (projection, Makefile
facade, dispatcher, merge-authority posture, secret boundary) is READY, while
the capability dimensions (MCP loaded, authenticated Graphiti) are DEGRADED
because the platform issues no broker-verifiable session identity — a
`BLOCKED_BY_EXTERNAL_DEPENDENCY` documented in `docs/DEGRADED_MODE_CONTRACT.md`,
not a parity defect. Parity is judged on the **contract** fields, which match.

## Parity probe procedure (run on each BLOCKED surface)

On the surface under test, once its SessionStart has run:

```bash
# 1. Emit that surface's readiness receipt (or read the one SessionStart wrote).
make -C "$HOME/.cursor-governance" claude-readiness

# 2. Capture the machine-readable receipt.
cat ~/.l9/claude/readiness-receipt.json
```

The surface **passes parity** when its receipt shows, against the `claude --cloud`
reference:

- the same `governance_repository` and `governance_default_branch`;
- `governance_SHA` freshness READY (or an equal SHA);
- `skill_/command_/rule_projection_status`, `settings_status`, `hooks_status`
  all READY;
- the same MCP contract (`.mcp.json` a projection of `mcp.template.json`);
- `merge_authority_status = READY` (no environment boolean authorizes merge);
- `secret_boundary_status = READY` (`model-controlled`);
- `Makefile_facade_status = READY` and `dispatcher_status = READY`;
- `interpreter_importable_status = READY` (the governance locked interpreter
  imports the core deps — an unimportable environment is DEGRADED, never READY);
- `schema_version = l9.claude-readiness.v1`.

Capability dimensions (`MCP_status`, `Graphiti_reachability`) may read
DEGRADED where the platform issues no identity; that is a shared, expected
degraded mode across the cloud surfaces, not a parity divergence. Record the
receipt from each surface here as it is observed; until then those surfaces stay
**BLOCKED pending real execution**.

## Completion status

Repository-side convergence is COMPLETE and its evidence is the passing test
suites and the observed `claude --cloud` receipt. Cross-surface certification is
**PARTIALLY_COMPLETE**: Desktop, Mobile, Web, and Cursor E2E parity is BLOCKED
pending real execution on those surfaces, per the probe above.
