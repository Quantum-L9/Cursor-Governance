# D3 — authority lifecycle: routing defect, durable campaign authorization

Master CTO directives MC-M11 D3, MC-M13, MC-M14, MC-M16, MC-A48 (2026-12-14). Read
against Cursor-Governance `main` 6067eef. This document is a proposal: it adds no
authority until the Founder ruling at the end is recorded and merged under the rules
in force (CANONICAL_LAW §6.2.14 item 8).

## 1. Incident and root cause (fixed in this PR)

The CONSTELLATION-ADVANCE CTO session's prompt hook recorded cancellations
`6680b14364a85923` (Quantum-L9/.github#201) and `02f9d4475e706211` (Quantum-L9/.github#227),
excerpt "do not merge.", from this prompt (sha256 `c670424e…e670d`):

> CA9: RELEASE — merge l9-semantic-compiler-engine#201 and dispatch the v0.22.0 release.
> CA8: RELEASE — merge l9-meta-injector#227 (tag v4.7.0, GitHub Release, move v4; no npm).
> CA11: prepare the Foundation admission packet as a push-only PR to Quantum-L9/.github via
> a .github-scoped builder lane; do not merge.

Both records are preserved untouched as evidence in that container's
`~/.l9/autonomy/operator-merge-instructions.json` (file sha256 `1d2c737e…`). The
replay in `tests/ops/autonomy/test_operator_authority_witnesses.py` reproduces them byte
for byte on 6067eef, whatever the workspace.

Three defects in `ops/autonomy/operator_merge_instruction.py`, all required:

1. `_PR_REF`'s bare `#` branch had no lookbehind, so `l9-meta-injector#227` read as `#227`
   and the repository name was dropped. The two merges therefore resolved to no
   repository and recorded nothing.
2. A bare negative clause ("do not merge.") with no reference of its own took every
   reference named earlier in the prompt (`_parse_cancellation`'s `prompt_refs`
   fallback), so CA11's negation reached CA9's and CA8's pull requests.
3. Those bare numbers then bound to the prompt's one owner-qualified repository
   (`_resolve_repo`, `len(prompt_slugs) == 1`): `Quantum-L9/.github`.

Fix (law-conformant: §6.2.15 item 4 already says "a name that resolves to none records
nothing" for an authorization's target; a cancellation stays under §6.2.14 item 6, which
§6.2.15 item 8 leaves unchanged):

- `name#N` keeps its name (`RepoName`) and binds only to the one known `owner/name` of
  exactly that name (`_repo_by_exact_name`), never to another repository the prompt,
  conversation or workspace names. An authorization with an unresolved name records the
  existing inert unresolved entry, and a note names it. A cancellation with an unresolved
  name has no resolvable object, so under §6.2.14 item 6 it withdraws every operator
  authority recorded before it (a global stop), and a note names it; it is never dropped.
- A bare cancellation whose own sentence names a repository but no pull request cancels
  nothing and says so. A bare cancellation that follows its antecedent ("Merge o/r#13.
  Actually, don't merge it yet.") and the global stop ("Stop, don't merge anything yet.")
  are unchanged.

### Why MERGE-INSTRUCTION-PARSE did not prevent it

`docs/campaigns/ci-core-analyze-01/lanes/MERGE-INSTRUCTION-PARSE.md` (M-111, #1690) hardened
authorization lists only and stated "Revocations stand … refusing an authorization never
widens authority". Cancellations were treated as harmless by default, so none of its
binding and no-widening rules reached the revoke path. Its phrasing set had no owner-less
`name#N`; its PROTO-SWARM list refusal fires only on a non-reference token, and `name#227`
matched as a reference; its "named but not bound" notes fired but did not stop the record;
and no test covered one clause's negation reaching another directive's subjects or the same
number in two repositories. A mis-bound cancellation is an authority record against a
subject the operator never named, and it never lapses (§6.2.14 item 6).

## 2. Regression witnesses

`tests/ops/autonomy/test_operator_authority_witnesses.py` (21 cases). Eight fail on 6067eef
and pass here; thirteen pin behaviour that must not change.

| MC-M16 witness | Case | Status |
|---|---|---|
| incident | exact prompt bytes; no cancellation, nothing for `.github`, in 3 workspaces; names bind when known | executable |
| 1 identical numbers | `o/a#5` vs `o/b#5`; name-only never binds elsewhere; exact name only; ambiguous name binds nothing | executable |
| 2 mixed directives | release + merge + admission "do not merge" | executable |
| 3 quoted vs direct | quoted span and block quote record nothing | executable (pins existing) |
| 4 exclusion vs cancellation | "don't merge anything else" is no cancellation; "don't merge o/r#12" is | executable |
| 5 revocation | global stop, antecedent cancellation, per-repository coverage | executable |
| 6 cross-account continuation | needs the campaign authorization record (§3) | acceptance test of lane CAR-3 |
| 7 changed head / revoked campaign | unresolved entry covers nothing (executable); head move and campaign revocation need CAR-3 | partly executable |
| 8 relayed or fabricated | cross-session message, task notification, webhook event record nothing | executable (pins existing) |

Existing head binding (a grant dies when the head moves) is already covered by
`tests/ops/autonomy/test_merge_gate.py` and `test_stack_safe_merge.py`.

## 3. Durable campaign authorization (proposal)

### Today

Every merge-capable authority is session-bound, machine-local and short-lived: the
instruction receipt (8 h, `operator_merge_instruction.py:167`), the fleet invocation
(§6.2.15, 8 h), the grant (≤4 h, one repo/PR/head, `authorize_merge.py:92-94`), the
REPARENT receipt (8 h, single use). Relay is worthless by law (§6.2.13 items 2–3,
§6.2.14 item 5, §6.2.15 items 6–7, L9-ORG-007, MODE.yaml L-1). The one record every
session can verify itself is the GitHub record (`github_merge_authorization.py`; the
2026-12-07 amendment calls it "the primary channel"), but it names one PR at one head.
The only committed, campaign-scoped record is `docs/campaigns/<c>/cto-grants.json`
(`first_publication_gate._granted_remediation`): paths only, no expiry, no revocation.
MODE.yaml `protocol_lessons` L-1 already proposes the remedy: one operator-signed record
each root session verifies instead of a paste per session.

### Design: the campaign authorization record (CAR), on existing machinery

1. **Record.** `docs/campaigns/<c>/founder-authorization.json`, schema
   `l9.founder-authorization/v1`: `campaign`, `repositories` (explicit `owner/name`),
   `effects` (`merge`, `enqueue`), optional `pull_requests` or `paths`, `excluded`
   (`Quantum-L9/.github` unless a PR is named; reserved decisions), `participants`
   (the CTO pool roles that may act), and a required `not_after` within a bound the ruling
   fixes. Read only at the verified remote `main`, exactly as `cto-grants.json` is
   (`verified_remote_main`); a copy anywhere else is nothing.
2. **Attestation (the Founder grants once).** Valid only while a write-or-higher human has
   posted, not through a GitHub App, `authorize campaign <c>@<sha256 of the record bytes>`
   on the record's PR or the campaign issue: the same evidence rules
   `github_merge_authorization.py` applies to `authorize merge`. Any session or account
   verifies GitHub itself, so nothing is relayed.
3. **Revocation (immediate).** `revoke campaign <c>` by such a human, a PR removing the
   record or lowering `not_after`, or any byte change, which breaks the attestation. The
   record is verified when a grant is minted and again when the merge runs, so a
   revocation stops the next merge. The existing local cancellation store still applies,
   and an emergency global stop (§6.2.14) still records.
4. **Execution grant (short-lived, exact subject).** The parent agent runs
   `authorize_merge.py --campaign <c> --repo --pr --head-sha`, minting the existing grant:
   one repo, one PR, one live 40-hex head, issuer `human` with
   `instruction.source = campaign_record`, at most four hours and never after `not_after`.
   Every existing check stays: live head, mergeability, stack order, §6.2.17 queue rule,
   `.github` exclusion, children and subagents never mint.
5. **Delegation.** A CTO named by role in `participants`, whose role record names the
   campaign, mints for its pool. Successor sessions, including on another account, need
   no REPARENT paste for merges: they read the same GitHub record. Role registration still
   narrows only.
6. **Binding.** Every record binds explicit `owner/name`, action, subject and scope; a
   reference that names a repository it cannot resolve authorizes nothing, and a
   cancellation naming one withdraws every prior authority (§6.2.14 item 6, this PR).

Not changed: no TTL is removed or extended; cancellation parsing stays on; relayed text,
Memory and State confer nothing; agents never author, post or relay an attestation
(L9-ORG-007). The CAR matters only while `ops/config/merge-authority.json` reads `strict`;
it reads `disabled` today, a separate operator decision.

### Implementation lanes (after the ruling; push-only, no merge)

| Lane | Change |
|---|---|
| CAR-0 | Append the ruling to CANONICAL_LAW; MODE.yaml L-1 to implemented |
| CAR-1 | `governance/cto-mode/schemas/founder-authorization.schema.json` and validator |
| CAR-2 | `ops/autonomy/campaign_authorization.py` verifier reusing `verified_remote_main` and `github_merge_authorization` (fail closed on any read error) |
| CAR-3 | `authorize_merge.py --campaign`; `merge_gate` and `stack_safe_merge` accept and re-verify the source; witnesses 6 and 7 |
| CAR-4 | AGENTS.md operating form, rule 48 projection, `l9-pr-remediation` step |

## 4. Founder ruling (the single smallest change)

Append to CANONICAL_LAW.md, merged under the rules in force:

> **§6.2.23 Campaign authorization records (Founder ruling, 2026-12-__).**
> 1. A Campaign Authorization Record is `docs/campaigns/<c>/founder-authorization.json`
>    (`l9.founder-authorization/v1`) as read at the verified remote `main`. It names one
>    campaign, explicit `owner/name` repositories, effects, an optional PR or path scope,
>    participants by role, exclusions, and a `not_after` no more than <N> days after its
>    attestation.
> 2. It authorizes only while a human with write or higher permission on each named
>    repository has posted, not through a GitHub App, an issue comment reading exactly
>    `authorize campaign <c>@<sha256 of the record bytes>`, and no later
>    `revoke campaign <c>` by such a human exists. Revocation never lapses; any change to
>    the record's bytes voids the attestation.
> 3. From a valid record a participant's parent agent may mint the §6.2.12 item 2 grant for
>    one repository, one PR and one exact head, issuer `human`, expiring within four hours
>    and never after `not_after`. The record is verified when the grant is minted and when
>    the merge executes. All other obligations of §6.2.12–§6.2.17 and §6.2.21 apply.
>    §6.2.13 item 3 does not apply to this source: its evidence is the GitHub record each
>    session reads itself.
> 4. A record never covers `Quantum-L9/.github` unless it names the PR, never covers
>    admission, breakglass, ruleset, ownership or protected-root changes or any reserved
>    decision, and is never authority beyond its campaign, scope and `not_after`.
> 5. A relayed message, a Memory or State record and any agent-authored record confer
>    nothing; an agent verifies and executes, never authors, posts, attests or relays.
> 6. Every operator authorization or cancellation binds an explicit `owner/name`, action,
>    subject and scope; an authorization naming a repository that resolves to no single
>    `owner/name` records nothing, and a cancellation naming one withdraws every operator
>    authority recorded before it (§6.2.14 item 6, unchanged).
> 7. §6.2.15 item 7 ("never standing authority") excepts a valid record within these bounds.
