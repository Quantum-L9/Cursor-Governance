# End-session brief 3 of 3: rulings in force and the CTO protocol (ci-core-analyze-01)

Session `session_01X2K62HQm161oxvQHXctmSb` · 2026-12-08 · halted under [M-163]. A new sub-CTO for this campaign applies these as standing.

## Operator directives (relayed by the master; persisted through PROTO-PERSIST #1681 where noted)

- **Fix-first:** never route a PR with a known failure for merge. A failing check, required or not, is fixed at its root cause.
- **Read-only access** to any Quantum-L9 repository is pre-approved.
- **One auditor per CTO.** Audit helpers (read-only subagents) are allowed (item n).
- **Idle builders:** end-session, publish 2 briefs, inventory, stand down, archived in the same turn. Fresh agents are launched for new work, and existing sessions are reused first.
- **CL16:** PEC invocation is unrestricted by identity or role, and invocation confers no authority.
- **`.github`:** merged only on an operator instruction naming the PR, and only through the merge queue. Never pushed directly.
- **Publication** is `make pr` only. Release and deploy approval is the operator's GitHub environment button only. No breakglass or typed approval is ever requested from the operator ([M-136], item p). The master owns unblocking.
- **Item m:** after every audit verdict, act in the same turn, either a ready line to the master or a fix back to the builder. No builder waits on a CTO answer. The audited head must equal the live head, and ready-check runs before every ready line.
- **Item o:** hourly trigger floor plus a send_later pulse (~20 min, or 7 min while audits are pending).
- **PEC velocity [M-89]:** 8-container ceiling, work-conserving fill. Effective capacity is min(ceiling, host floor).

## Master rulings issued today (the most recent ones)

| Ruling | Content |
|---|---|
| [M-134] | MAIN-RED: PE-A fixes test_core_binary_lock itself; a G13 refusal is reported verbatim |
| [M-144] | #1649 merged; FAIL fix-backs; core#463 canary is WB-DEDUPE's |
| [M-149] | grants P0 (core, sdk, engine); CORE-RELEASE-BIRTH; CG pycache; EIE lists |
| [M-152] | Memory CTO `session_01X2K62JwcApdtpWG9MUL29H`, which confirmed no memory grant PR is needed |
| [M-153]/[M-155] | CORE-AGENTS-UV-ROW goes to a Claude builder (HX3 bars PEC from AGENTS.md), stacked on UV-PIN-RANGE |
| [M-156] | CG#1623 auditor attestation; #1616 is already closed |
| [M-158] | #1684 P0: builder updates 3 tests to deny-only; auditor-2 audits #1684 then #1692; host-launch qualification after merge |
| [M-160] | PE-HARDEN (P0 verify fail-open), base_ref agreement, CORE-IDENTITY-CHECK; HOLD #1654 for CodeQL #179-186 |
| [M-163] | OPERATOR HALT: no new work; finish, push, end-session, archive, handoffs |

## My rulings (CTO ANSWER) today

- **CORE-427** (OPS-1499) overlaps core#454: stack it with PR_STACK=auto; no overlap waiver.
- **WB-DEDUPE's L9_GITHUB_READ_TOKEN failure:** use `gh api` REST, wait out the rate-limit reset once, and otherwise send a verbatim blocker. Never ask for a token.
- **PE-B's missing brief digest:** recover it from CTO-PEC (option b). No schema amendment.
- **PEC host cap:** does not scale with nproc. Per-target baseline cost goes in pec-container.yaml.

## Protocol mechanics a new CTO needs

- **Ready:** `"$GOV/.venv/bin/python" ops/autonomy/cto_campaign.py ready-check --repo <o/r> --pr <n>`. Only READY gets a `CTO-STATUS: ready-to-merge <repo>#<n> <sha>` line to the master. The master merges; this host's classifier denied `stack_safe_merge --run` for the sub-CTO.
- **Launch:** `cto_mode.py launch-spec --cto-session <me> --lane-repo <r> --brief .l9/cto-mode/briefs/<LANE>.md --title "builder <LANE>" --model opus` writes the spec JSON. Then `create_session` with those fields, and the brief text as the prompt. The brief must have TASK, SPEC (with `Spec file: …lanes/<LANE>.md`), RULES and PUBLISH (`PR_REMEDIATE=0 make pr`).
- **Auditor patches** travel as base64 + sha256 in CTO-PATCH lines and are applied with `git am` (AUD-PATCH-ROUTE #1647). Grants: `docs/campaigns/ci-core-analyze-01/cto-grants.json`.
- **Never push** the bypass-authored commit 7d9602f in a local l9-ci-core clone.
