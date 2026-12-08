# Master CTO handoff (2026-12-08, ~21:15Z)

The operator halted the work because account usage is nearly exhausted. No new work starts. Every CTO has been told to finish its current step, push, run end-session, archive its clean children and publish its campaign handoff ([M-163]). This file is the master's brief, for picking up in a new account or session.

## Sessions

| Role | Session | Handoff |
|---|---|---|
| Master (this session) | session_01X2K62LK1ZCrB8z9G62ncGo | this file |
| CTO: Cursor-Governance (also owns the core, sdk and engine Claude lanes) | session_01X2K62HQm161oxvQHXctmSb | its own handoff (reply HALTED [M-163]) |
| CTO-PEC: l9-ci-core · l9-ci-sdk · Gate_SDK | session_01X2K62Gho9iFTjPiWxZt15v | its own handoff |
| CTO: Memory | session_01X2K62JwcApdtpWG9MUL29H | its own handoff |
| CTO: Foundation (.github) | session_01X2K62FzELqx3Ahv8hFv8PP | its handoff, plus `.l9/foundation-cto/aud-322w-audit-handoff.md` |
| MASTER CTO 2 (a separate campaign: meta-injector, topology, Resolver and others) | session_01X2K62Fs9h9Pq28LecUkEFs | not in this tree |

## How the master operates

- A 10-minute `send_later` pulse runs steps a–e of the master sweep. The plan is at `/root/.claude/plans/swift-mixing-llama-of-501df908-d50f-57b4-ba25-3dbb3e9bbe23.md`.
- The server refuses any recurring trigger that fires more often than once an hour.
- The hourly floor trigger was denied in this session.
- The last pulse was deleted at the halt.
- **Merges** go only through `cto_campaign.py ready-check` (READY), then `stack_safe_merge.py --run`.
- **.github** is enqueued only with `--queue PR@SHA`, and only once the operator's instruction is recorded in that session's store. The store is local to each container.

## Merged today (master)

| Repository | PRs |
|---|---|
| Cursor-Governance | 1624–1687 per the earlier log, then #1669, #1670, #1671, #1672, #1673, #1674, #1675, #1677, #1682, #1683, #1686, #1687, #1649 |
| core | #460, #461, #464 |
| Gate_SDK | #100, #101 |
| memory | #303, #304 |
| .github | #335, through the queue |

## Open, with next step

- **.github, 17 PRs.** They wait only on the operator's plain-text line (no quotes, no links), typed in the Foundation CTO session or the master session:
  `Merge #308, #319, #323, #330, #334, #287, #333, #337, #338, #316, #317, #320, #324, #321, #326, #327 and #329 in Quantum-L9/.github.`
  #336 is on HOLD: its count path fails open.
- **CG #1654.** It is READY but HELD for the operator's read of CodeQL #179–186. The alerts return 403 through the proxy (GitHub App permission). Do not infer closure from green CI.
- **CG audit FAILs, with builders:** #1684 (launch gate, P0: 3 tests to the deny-only contract), #1692, #1691 (PEC-GENERATORS-2), #1685, #1681, #1690, plus core#462.
- **In audit or pending:**
  - #1693 (MAIN-RED fix; CG main is red on "L9 Lint and Test");
  - #1694 (Master 2's PR; its head moved, so it needs a fresh audit);
  - core#454, core#463 (Promotion canary red), core#465 and #466 (need the grants: cto-grants.json is 404 on main), core#467 (R-459-E/F);
  - engine#148, sdk#165, sdk#166 (MANIFEST waits on PEC-GENERATORS-3).
- **memory:**
  - #305 is replaced by one superseding PR (MEM-I9b-R-S); close #305 once it opens.
  - P3 MEM-G6 and P4 3.4.7 publish via make pr.
- **Lanes ordered but not yet landed:**
  - PEC-GENERATORS-3 (exec-env, generator-output pins, origin refs in the replay);
  - PE-VERIFY-UNCOMMITTED (P0 fail-open: verify passes candidate == base);
  - PE-STACKED-BASE-REF;
  - CORE-IDENTITY-REFRESH-CHECK;
  - CORE-SEMGREP-POLICY-KEY (core#463), then SDK-156R;
  - UV-PIN-RANGE, plus the core AGENTS.md append (OPS-1499);
  - CORE-RELEASE-BIRTH (BIRTH_SOURCE_APP_* names);
  - CORE-427 gitleaks scope;
  - CORE-354 workflow_sha;
  - CG-PYCACHE and EIE stale tests (NIGHTLY-FIX);
  - CG #1623 auditor attestation (AUDITOR-ATTEST);
  - MERGE-INSTRUCTION-PARSE;
  - PROTO-PERSIST items o and p.

## CTO handoffs (as each CTO confirmed)

- **CTO-PEC: HALTED.** Handoff at `/home/user/Cursor-Governance/.l9/cto-mode/ci-core-pec-2026-12/HANDOFF.md` in its workspace, mirrored to `.l9/memory`.
  - Still draining four runs: R-459-E, PROJ-IDENTITY-REGEN, UV-PIN-RANGE r4, MEM-I9b-R-S r3.
  - R-459-F (core#467 F1) is ready but not launched.
- **Memory CTO: halt in progress.** Handoff at `Cursor-Governance:.l9/cto-mode/HANDOFF-memory-12-07-26.md` in its workspace.
- **Foundation CTO: HALTED.** Both its triggers are deleted. Its handoff is `/root/.cursor-governance/.l9/foundation-cto/campaign-handoff.md`, local to its container, so a copy is kept below.

### Foundation handoff (copy)

**Merge queue**
- #335 is MERGED as 575ed15.
- 17 PRs are waiting on the operator line, typed plainly in the session that will enqueue (the instruction store is local to each container):
  `Merge #308, #319, #323, #330, #334, #287, #333, #337, #338, #316, #317, #320, #324, #321, #326, #327 and #329 in Quantum-L9/.github.`
- To enqueue:
  1. `authorize_merge.py --operator-instruction --repo Quantum-L9/.github --pr N --head-sha <live>`
  2. `L9_QUEUE_REPO_PATH=<.github clone> stack_safe_merge.py --repo Quantum-L9/.github --queue N@sha`

**Order and audited heads**

| Group | PR and head |
|---|---|
| Batch 1 | #308 8227e32, #319 4118c6c, #323 bbccf24, #330 92a011f, #334 cbe4a60, #287 2143799, #333 4e81ab0 |
| Pair | #337 320cfb6, then #338 fd3ed89 (retargets after #337 lands) |
| Train, bottom-up | #316 fc0ae28, #317 d406998, #320 bfbbb46, #324 3815cd8, #321 2bad929, #326 886edc4, #327 048a735, #329 cd603b1 |

After each parent lands, run ready-check on the child at the same head. A head that has moved needs a re-audit first. Publishing a candidate is not admission; admitting v3.50–v3.55 is the operator's call.

**Held**
- **#336** (9956293) is on HOLD.
  - The vocabulary count path at `verify_admission_evidence.py:432-454` bypasses `_refuses`, and the "Decision*" heading parse is too loose.
  - Acceptance bar: h_q3 byte-identical across 13 releases, v3.44.0 passes, 589/19/[], Q3 5/5, G3 2/2.
- **#294:** manual dispatch must default to `dry_run: true`. It integrates after #295.
- **#295:** two review threads open. 4754692638 needs to cite the D19/D20 hold; 4840725604 needs the unused `ORG` deleted.
- **#282:** refresh its CI evidence.

**Retire**
- Close #325, #328, #293 and #296 once their replacements land and evidence preservation is verified.

**Launch requests (operator)**
- **W1 FND-VER2:** #336, plus F-AUD-F3 (`--write-subject` refuses an empty subject) and F-M161.
- **W2 FND-D7b:**
  - #294, #295 and #282;
  - F-D7-1, a stale comment at `ops/test-repo-class-profile.js:910-912`;
  - F-D7-2, the PR Labeler failing on every PR;
  - F-AUD-F4, skill tests that need a real `.git` checkout.
- **W3 AUD-322W2:** auditor for the new heads.

**Findings**
- **F-M161:** `id: gate-sdk` is duplicated at `semantics/technology_capabilities.yaml:86` and `semantics/repository_registry.yaml:418` (a545115, #254). Fix it at the source, through Q2 and audit.
- **CG parser:** a batch-list merge message records only the first imperative PR, and does so silently. Fixed by MERGE-INSTRUCTION-PARSE (in progress).

**Open**
- ENGINE-F04-1 is waiting on the CTO-PEC sha.
- QUAL-316 is unqualified.
- The A43 merge-up needs a writer now that #335 has landed.
- The CAND-C2 receipt cites the retired v3.53.0 path.
- **Cursor-Governance CTO: halt in progress.**
  - PE-HARDEN and CORE-IDENTITY-CHECK were created but never started; they hit the host session limit. They are archived under the halt.
  - Their lanes come first next session: the P0 verify fail-open, base_ref agreement, and the identity refresh `--check`.

## Operator-only items

1. The .github 17-PR line above.
2. **Vault-access fix A–F**, proposed and awaiting the operator's "go":
   - A: correct rule 62, CLAUDE.md and capabilities.yaml ("bound = authorized");
   - B: vault-first escalation rule;
   - C: `capability_bind --list/--for-host` plus `vault_http.py`;
   - D: existing gates kept;
   - E: GitHub App permissions for code-scanning:read and checks:write;
   - F: settings allow-rules so host classifiers stop refusing in-process binds.
3. **C1:** create Neo4j `l9_graph_reader` (read-only) and store it as `L9_MEMORY_GRAPH_NEO4J_USER/_PASSWORD`. Today the graph user is the writer's user with a different password. It blocks GRAPH-ON phase 2.
4. **Decisions:**
   - Core#442: close, recommended.
   - Core#427 part 2: no allowlist, recommended.
   - The expired mcp Semgrep exceptions: no recommendation.
5. **GitHub:** re-run the GitGuardian check on memory#302 (optional; #302 is already superseded). Delete the old MEM-GQ1 v1–v4 branches (optional).

## Standing rules in force this session

- No breakglass or typed approval lines to the operator. Publication goes through make pr. Releases and deploys are approved with the GitHub button.
- Vault-first: use the Infisical names that bind before escalating anything.
- Fix-first. Nothing merges red. No route around a gate.
- The master verifies live state on every sweep.

## Lessons

- **Idle agents** came from the master having no recurring check-in and from trusting reports. Fix: a pulse plus a live sweep.
- **Escalations to the operator** came from doctrine that wrongly says hosted surfaces hold no credentials. The vault fix (A–F) is pending.
- **Ready lines** from CTOs must be checked with ready-check. Several were malformed (prose lane spec) or stale (moved heads).
