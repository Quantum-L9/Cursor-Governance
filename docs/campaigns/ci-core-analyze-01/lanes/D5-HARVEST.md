# D5-HARVEST: execution-governance harvest close-out

Campaign `ci-core-analyze-01`. Builder lane, assigned by the CTO on 2026-12-08.
Decision CL6=A. Issue #1106 stays open (this lane does not close it).

## Task

1. Read `docs/plans/partially-built/execution-governance_harvest_1ea3bede.plan.md`
   and `execution-governance/_archived/api/governance-api.py`.
2. Record a disposition for every harvest item against its real canonical
   owner: **already present**, **port**, or **obsolete**.
3. Port only intelligence that is genuinely missing, into the existing owner.
4. Prove with grep that the archived file has no active consumers, delete it,
   and close out the plan with the dispositions.
5. Verify CodeQL alerts #179-186 are resolved, via REST.

## Dispositions: `governance-api.py`

The file could never run here: it loads its dependencies from
`execution/validation/governance-validator.py` and
`execution/monitoring/governance-monitor.py`, a tree that no longer exists, and
it imports `flask` / `flask_cors`, which no manifest of this repository
declares (`pyproject.toml`, `uv.lock`).

| Item | What it did | Disposition | Canonical owner (evidence) |
|---|---|---|---|
| `GET /governance/status` | compliance rate and file counts from `GovernanceMonitor` | already present | `make claude-env` (`ops/make/adapters.mk` `claude-env`), `ops/scripts/claude_bootstrap_receipt.py`, `ops/scripts/governance_refresh_receipt.py` |
| `POST /governance/validate` | run `GovernanceValidator.enforce_compliance()` | already present | `ops/scripts/check_governance_wiring.sh`, `ops/scripts/validate_governance_symlinks.sh`, `ops/scripts/validate_root_file_protection.py`, run by the `make pr` gate |
| `GET /governance/rules` | read `foundation/logic/rule-registry.json` | already present | `rules/RULES-MANIFEST.json` from `ops/scripts/generate_rules_manifest.py`; `commands/COMMANDS_MANIFEST.yaml`; `ops/generated/skill-registry.json` |
| `POST /governance/rules` | unauthenticated HTTP write of a rule into the registry | obsolete | Rules change only by pull request through `make pr` (CANONICAL_LAW publication path). The registry it wrote is archived (`foundation/_archived/logic/rule-registry.json`). |
| `GET /governance/metrics` | detailed metrics from `GovernanceMonitor` | obsolete | The monitor's LaunchAgent was deliberately unloaded (`docs/plans/BUILT/disable_broken_startup_systems_920c0410.plan.md`); live state is the receipts above. |
| `GET /governance/health` | component and registry health | already present | `make claude-env` (`STRUCTURAL_PASS` plus the `RUNTIME:` line), the bootstrap and refresh receipts |
| `POST /governance/learning/extract` | extract learning patterns from a conversation | already present | `skills/l9-chat-extraction/SKILL.md`; sessionEnd hand-off to `l9-memory distill` (CANONICAL_LAW §8.6) |
| `POST /governance/learning/auto-process` | process "current conversation" from a placeholder string | obsolete | It never read a real conversation (`"Current conversation context placeholder"`); superseded by the sessionEnd distill above. |
| The Flask server itself | `CORS(app)` for every origin, `app.run(host="0.0.0.0", port=8080)` | obsolete | Governance exposes no HTTP surface. This server is the code the CodeQL alerts point at. |

**Port: none.** Every capability is either owned by a live surface or is
obsolete. Nothing was ported.

## Dispositions: the rest of the harvest plan

The plan (`execution-governance_harvest_1ea3bede`) named five donor concepts.
Only `governance-api.py` is deleted in this lane; the other archived donor files
stay where they are.

| Concept (donor file) | Disposition | Canonical owner |
|---|---|---|
| Runtime governance validation (`validation/governance-validator.py`) | already present | the live validators above, wired through `make pr`; the plan itself records the beneficiary as stronger |
| Cross-layer governance test framework (`testing/governance-test-suite.py`) | already present | the pytest catalog run by `make pr` and required CI (Analyze (central Core)) |
| Registry query (`api/registry-viewer-intelligence.py`) | already present | `commands/COMMANDS_MANIFEST.yaml`, `ops/generated/skill-registry.json`, `rules/RULES-MANIFEST.json` |
| Compliance monitoring (`monitoring/governance-monitor.py`) and the REST + dashboard surface (`dashboard/governance-dashboard.html`) | obsolete | the LaunchAgent was unloaded on purpose; no HTTP surface is wanted |
| Corpus self-audit, active-versus-orphan utilization (`README.md`) | already present (per artifact) | reachability is proved per artifact by `skills/l9-wire-into-repo/SKILL.md`, and rule references by `ops/scripts/audit_rule_references.py`. The README's 19.5 % / 44 % figures describe a tree that no longer exists, so the numbers are obsolete. |

## No active consumers (grep)

`git grep -n -I "governance-api\|governance_api\|/governance/status\|/governance/validate\|/governance/rules\|/governance/metrics\|/governance/health\|/governance/learning"`,
excluding the file itself, finds only:

- other archived donor files: `execution-governance/_archived/dashboard/governance-dashboard.html`,
  `execution-governance/_archived/monitoring/governance-monitor.py`,
  `execution-governance/_archived/testing/governance-test-suite.py`;
- `environment/_archived/env-manager.py` (archived);
- `foundation/security/_archived/signatures/governance-api.py.sig.json` (an archived signature);
- prose: this plan and `intelligence/reasoning/cursor-native-reasoning.md`.

The two `ops/scripts` hits for `.cursor/governance/rules.yaml` are an unrelated
path. No active code imports, loads, serves or calls it.

## CodeQL alerts #179-186

`GET /repos/Quantum-L9/Cursor-Governance/code-scanning/alerts/{179..186}`
returns `403 Resource not accessible by integration` from this session, so
their state is **UNKNOWN** here. The deletion removes the only file they can
point at. Verification needs a reader with `security-events: read`.

## Blast radius and rollback

- Deletes one archived, unimportable file. No live surface, import, workflow
  or test reads it.
- Moves the harvest plan to `docs/plans/BUILT/` with its todos closed.
- Rollback: revert this PR.
