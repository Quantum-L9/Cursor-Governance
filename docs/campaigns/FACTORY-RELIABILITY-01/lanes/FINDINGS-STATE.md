# Lane FINDINGS-STATE — consolidated findings inventory and W6 state durability

Campaign: FACTORY-RELIABILITY-01 · Repository: Quantum-L9/Cursor-Governance · One PR,
based on fetched `origin/main`. Builder: coding agent (worktree
`agent/claude-code/FINDINGS-STATE`). Coordinator: CTO
session_0144YsRzwidan5yND3hXgRHp.

Brief-SHA256: 2bd79d5e0cb4 (prefix; full sha in the CTO's pool record)

## Brief, as received

1. Remediate CG #1710 (branch `master-cto/handoffs-1709`, base #1709's branch) and then
   #1709 (branch `agent/claude-code/CTO-HANDOFF-ci-core-analyze-01`): merge `origin/main`
   in, get Test Suite green at the root cause. Never merge either.
2. Create `docs/campaigns/FACTORY-RELIABILITY-01/findings.yaml`: one inventory of every
   2026-12-08 debrief finding, each with exactly one disposition — `fixed-verified`,
   `already-satisfied`, `invalid-superseded`, `routed` (owner + tracking ref) or
   `blocked` (exact unblocker) — with evidence links. Corpus: CG #1709, #1710, #1711,
   #1704; friction issues #1678–#1680, #1688–#1689, #1698–#1703, #1705–#1707; every other
   `docs/roadmap/end-session-briefs/*` dated 2026-12-08 on an open PR branch. Tag each
   with a workstream (W1–W7) and a lane owner (PE-HARDEN, PE-COMPILER, PEC-CONVERGE,
   SWARM-LAUNCH, AUDITOR-CONVERGE, CI-MAIN, GATE-EFFECT, VAULT-ACCESS, FINDINGS-STATE,
   PROTO-SWARM). A schema test validates every entry.
3. W6: campaign state must not live only in a container. `state/` holds the lane specs
   index and a `campaign.json` snapshot (content sent by the CTO), plus the refresh
   procedure below. Cursor-Governance consumes this state; it builds no competing store.

## Acceptance

- `findings.yaml` exists; `tests/governance/test_factory_reliability_findings.py`
  validates that every entry has exactly one allowed disposition, the fields that
  disposition requires, and non-empty evidence.
- #1710 and #1709 are green at their live heads with `origin/main` merged in.
- `state/` holds `lanes.yaml` (the lane specs index), `briefs.md` and `campaign.json` (the CTO's
  snapshot).

## Files in scope

`docs/campaigns/FACTORY-RELIABILITY-01/**`,
and `tests/governance/test_factory_reliability_findings.py`. The test is collected on
pull requests through CI-MAIN's `REPO_TEST_FAST_PATHS += tests/governance` (#1721); this
lane stacks on #1721 rather than adding a competing Repo.mk line.

## Inventory contract (`findings.yaml`)

Top level: `schema: l9.findings-inventory.v1`, `campaign`, `as_of`, `findings`.
Each finding:

| Field | Rule |
|---|---|
| `id` | `FR-NNN`, unique |
| `title` | one specific sentence |
| `sources` | non-empty list of corpus refs (`CG#<pr>:<path>`, `CG#<issue>`) |
| `workstream` | one of `W1`–`W7` |
| `lane` | one of the ten lane owners above |
| `disposition` | exactly one scalar of the five allowed values |
| `evidence` | non-empty list of non-empty links or `repo@sha:path` refs |
| `owner`, `tracking` | required for `routed`, forbidden otherwise |
| `unblocker` | required for `blocked`, forbidden otherwise |
| `wave` | optional operator-audit queue slot (`merged`, `merge-queue`, `wave-2`, `wave-3`, `re-audit`, `stack-child`, `qualification`, `wave-5`); every PR named in `operator-audit-2026-12-09.md` has a finding carrying one |
| `notes` | optional free text |

A disposition is a claim about current state (L9-ASSURANCE-001): `fixed-verified` cites
the merged change and the check that proves it; `already-satisfied` cites the existing
code or rule that already meets the finding; `invalid-superseded` cites what superseded
it. A finding whose state cannot be shown is `blocked` with the exact missing evidence,
never a guessed `fixed-verified`.

## Campaign state (`state/`)

- `state/lanes.yaml` — every lane of the campaign: id, workstream, session, brief sha256
  prefix, spec path (or `null` while the spec is unpublished), PR, branch; plus the pool
  auditor and `snapshot_sha256`.
- `state/campaign.json` — the CTO's campaign snapshot (pool, decisions, workstreams),
  rendered as JSON from the CTO ANSWER that carried it, values unchanged, Biome-formatted.
- `state/briefs.md` — the brief index (lane, session, brief sha256 prefix, spec). Full
  brief texts are committed by each lane's builder beside its own spec, never here.

The test binds `lanes.yaml` to `campaign.json` by digest, its sessions and brief prefixes
to the snapshot pool, and `findings.yaml`'s workstream map to the snapshot's.

### Refresh procedure

The CTO session owns the campaign state; this directory is its durable copy, so a lost
container does not lose the campaign.

1. The CTO sends the new snapshot (CTO ANSWER, or a commit on this lane's branch).
2. The FINDINGS-STATE builder renders it to `state/campaign.json` with values unchanged
   (`biome format --write`), updates `state/lanes.yaml` and `state/briefs.md` for any lane
   added, renamed or published, and records `snapshot_sha256` of the new `campaign.json`
   in `lanes.yaml`.
3. Run `.venv/bin/python -m pytest -q tests/governance/test_factory_reliability_findings.py`,
   commit both files by pathspec and push through the lane's open PR (or
   `PR_REMEDIATE=0 make pr` once it has merged).
4. Never hand-edit `campaign.json`; never keep a second copy elsewhere.
