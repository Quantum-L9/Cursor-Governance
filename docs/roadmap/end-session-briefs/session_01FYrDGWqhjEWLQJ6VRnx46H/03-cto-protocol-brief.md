# End-session brief 3 of 3 — CTO protocol brief

Session `session_01FYrDGWqhjEWLQJ6VRnx46H` (host session `698ed9ee-e451-58eb-bf20-ce30b90d0694`) · mode `/lcto` · PR #1591 · written 2026-12-07 05:03 EST

**Contract.** This brief ranks above briefs 1 and 2 in value. It turns the CTO operating lens on the protocol itself: `/lcto` (`governance/cto-mode/MODE.yaml`) and `/lcto-pec` (`governance/lcto-pec-mode/MODE.yaml`), with their commands, hooks and gates. Proposals here are proposals: none is admitted, and each needs the owner's decision before it changes a MODE file.

## Standing protocol lessons (governance/cto-mode/MODE.yaml protocol_lessons)

1. L-1 [proposal] PROPOSAL: a governed operator-broadcast record, one exact subject that the operator signs or records once (for example a GitHub record such as the merge line authorize_merge.py already checks). Each root session verifies that record instead of asking for its own paste, which ends the N manual confirmations. It needs an owner decision, and it adds no authority until admitted. — `governance/cto-mode/MODE.yaml`
2. L-2 [lane-pr-g] In lane PR-G: in ops/autonomy/coding_agent_binding_gate.py, admit exactly the three CP-1 brief files of one session folder for a CTO, and resolve a relative path at the workspace root. Every other CTO refusal is kept. — `ops/autonomy/coding_agent_binding_gate.py`

## Run outcome and timeline

- Compiler CTO, campaign scu-2026-12 (Semantic Capital Utilization), repositories Quantum-L9/l9-semantic-compiler-engine and Quantum-L9/Website-Bot, reporting to master CTO session_01FYrDGY19Xaq4HRy7MFRg3g. Pool: up to 10 coding agents plus one independent auditor. Merged in l9-semantic-compiler-engine: #124, #127-#146 (W2-0..W2-8, W2-1b/1c, W2-RG02/03/0405/06/08, W2-U01, D22W-MAP #136, IMPL-IR-V2 #138, P3 #126, CAND-EVIDENCE #146). Website-Bot: #411-#414. Every merge had AUDIT PASS at the exact head and green Analyze (central Core). Final state: no open PRs in my repositories; all workers stood down by operator instruction 2026-12-07. Held: CAND-A re-runs (CAND-C2 on .github #324, CAND-F02 byte identity on #329) pending the operator ruling on #324 and the Foundation's final heads. Blocked upstream on .github: RG-01 (#305 dependency target binding), RG-07 (WorkflowSpec schema/calculus admission), RG-09 (RC-047 result-algebra binding), and the RG-06 calculus l9.repository-projection/v1 (OPEN in the Foundation census). Open finding, owner Cursor-Governance CTO: composer does not replace a pre-#1574 intent-written ## Problem (COMPOSE-INTENT-2, ARC-G, awaiting operator authorization).

## Where coordination stalled

- Overlap gate on a single sorted Repo.mk test-registration line blocked several lanes (W2-RG02, W2-RG06, W2-RG08, #126) against sibling PRs; one builder session's classifier refused PR_OVERLAP=ignore, so publication waited on sibling merges.
- Usage-limit stop failed the auditor and three builders simultaneously around 04:00Z; the cadence trigger did not resume them, the master's RESUME did.
- Builders without cross-session messaging could not deliver receipts (CAND-A, CAND-B); every receipt needed a CTO relay, and the auditor could not read session scratchpads until bundles were committed to the repo (#146).
- Auditor-owned tests went red by design when a lane changed contract (W2-3, W2-RG06); resolved only once the auditor issued its own patch for the builder to git-am unchanged.

## Waste in time, tokens and sessions

- PR #126 cycled three heads on a PR-body defect that no lawful action could fix (composer did not replace an intent-written Problem); passed only under a narrow recorded audit exception.
- CAND receipts pinned to .github heads that the R2 audit later invalidated; re-runs held.
- W2-8 initial head failed on one claimed .github clause absent at its pinned sha (F143-1).

## What scaled

- One bounded change per lane plus an independent auditor at the exact head kept every merge provable; 22 compiler PRs (#124, #126, #127–#146) merged with no rework after merge.
- Candidate-only CAND receipts (CAND-A4/A5, C2, F02, E1-WITNESS, B2) gave the Foundation byte-pinned evidence without moving the admitted pin.

## Gaps in MODE.yaml, commands, hooks and gates

- No sanctioned way to register sibling test files without a guaranteed Repo.mk line conflict.
- No sanctioned body-correction route for a PR whose composer-written text is stale (rule 48 forbids PATCH; composer could not replace it).
- Receipts living only in a builder scratchpad are unverifiable by an independent auditor; evidence must be committed.
- Waiver authority recorded by message only, because decisions.json writes were refused in builder sessions.

## Changes ranked by leverage, each naming its files

1. Generate the Repo.mk test-fast registration list (or glob it) so sibling lanes never textually conflict. — `Repo.mk in l9-semantic-compiler-engine`
2. Composer migration: replace a pre-#1574 composer- or intent-written Problem when a HEAD-bound intent supplies problem (COMPOSE-INTENT-2). — `ops/scripts (PR composer)`
3. Make committed receipt bundles the default CAND output path so the auditor can always reproduce. — `docs/evidence/**`
4. Auto-resume failed children after a usage-limit reset from the CTO cadence trigger. — `governance/cto-mode`

## /lcto vs /lcto-pec: converge or separate

- Ran under /lcto with cloud coding agents; no PEC containers used.
