<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: merge_authority_strict
tags: [pr, merge, authorization, strict, grant, transcription, merge-pending]
owner: igor_beylin
status: active
version: 1.0.0
updated: 2026-12-18
/L9_META -->

# Merge authority — strict mode

**Load condition.** `runtime/MANIFEST.yaml` `optional_load.strict_merge_authority`: load this file only when `ops/config/merge-authority.json` says `"enforcement": "strict"`. A missing or unreadable file, `chat`, and any value other than `disabled` or `scoped` also read as `strict` (`ops/autonomy/merge_authority_switch.py`). While the switch says `disabled` (the shipped default, CANONICAL_LAW §6.2.16) nothing in this file applies: skip `authorize_merge.py`, grants, receipts and MERGE_PENDING-for-want-of-authorization, and any agent (parent or merge worker) may run the one merge command.

Everything here is **added** to the rest of the pack. The merge command does not change: every merge or enqueue is still `stack_safe_merge.py ... --head-sha {live} --run` ([merge-advise.md](merge-advise.md)). Strict mode adds who may cause it to merge.

## Purpose under strict

Converge is failing → green → merged **under human authorization** — the operator's direct `/l9-pr-remediation` invocation, their recorded chat instruction, or a GitHub record — else MERGE_PENDING. A PR merges once no audit finding holds it **and** a human authorization covers it at its current head (a direct operator invocation covers every PR in its snapshot); otherwise the PR is reported MERGE_PENDING.

**The operator typing `/l9-pr-remediation` is merge authority for its repository's open PRs (CANONICAL_LAW §6.2.15).** The host's `UserPromptExpansion` hook records it — the event fires only for a command the user typed — as the open-PR snapshot of the target repo (argument, else workspace remote), each member merging once `pr_board.py` says `merge` at its live head. Do not ask the operator for PR numbers or for any further approval; if the repo is ambiguous, ask only which repository. Arguments asking for Diagnose, review-only, dry-run or no merge record nothing. An agent's own Skill call is not merge authority for any PR, nor is Converge reached any other way. A stacked successor PR this remediation opens on a member's branch is covered once `authorize_merge.py` proves its lineage on GitHub; an unrelated later PR is not. **Only the invoking (parent) agent transcribes** (`authorize_merge.py --operator-instruction`, one PR and live head at a time); merge workers never transcribe (`merge_gate.py` denies a subagent) and run only `stack_safe_merge.py --run` against that grant. Otherwise Converge stops at **MERGE_PENDING** until a human authorization covers that PR at its current head. Other records count too: on GitHub, an APPROVED review on that head or the exact line `authorize merge <owner>/<name>#<n>@<sha>` from a human with write access; or the operator's merge instruction in their own words in chat ("merge these PRs", "fix and merge #96 through #99 when green", "merge all open PR’s in https://github.com/<owner>/<name>"), recorded by the host prompt hook at submission and transcribed by the agent with `authorize_merge.py --operator-instruction` once the PR is ready. In chat, "fix", "remediate" or "babysit" without merge intent records no instruction; "finish and land the open PRs", "get these PRs merged", "get them into main" and "run PR remediation on <repo>" do. The operator may be the PR author and the PR may touch L9-ORG-007 paths (CANONICAL_LAW §6.2.14). Never ask the operator to repeat a recorded instruction, to use special wording, or to post a GitHub comment; the hook's `additionalContext` says what was recorded or why nothing was. No terminal transcription. Campaigns and `make pr` only publish. They do not merge.

Intent table additions: Converge runs oldest-safe merge trains under human authorization (direct operator invocation, recorded chat instruction, or GitHub record), else MERGE_PENDING.

## Deterministic owners (strict rows)

| Concern | Owner | Never |
|---|---|---|
| Merge execution under authorization | `ops/autonomy/stack_safe_merge.py --head-sha {sha} --run` behind `ops/autonomy/merge_gate.py`: merges only when a human authorization covers that repo, PR and head; exit 3 = MERGE_PENDING | never merging without human authorization |
| Human GitHub authorization (repo + PR + exact head) | APPROVED review on that head, or the exact line `authorize merge owner/name#n@sha` | posting the line, `--approve`, `--all-open` (denied by `merge_gate.py`) |
| Operator-prompt authorization (repo + PR, head bound at transcription) | host prompt hook (`UserPromptSubmit` for chat, `UserPromptExpansion` for a typed `/l9-pr-remediation`) → `ops/autonomy/operator_merge_instruction.py` receipt; the invoking (parent) agent — never a subagent — transcribes with `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/authorize_merge.py" --operator-instruction --repo {owner}/{repo} --pr {n} --head-sha {live}` | running the terminal mode, writing `merge-authorization.json` or `operator-merge-instructions.json`, inventing an instruction, asking the operator to repeat a recorded one |

Kernel bind (Recursive Alignment), strict wording: one merge authority — human authorization (direct invocation, recorded chat instruction or GitHub record) bound to repo, PR and head, enforced by `merge_gate` + `stack_safe_merge`; oldest-first stack-safe.

## The three records (CANONICAL_LAW §6.2.13–§6.2.15)

A PR merges only when FIRST_MERGE_GATE holds (full open-PR inventory, overlap matrix, stack probe, remediations published) **and** human authorization covers that PR at its current head. The authorization is the human's act, never the agent's. No terminal transcription. Three records count:

0. **Direct invocation.** The operator typed `/l9-pr-remediation [repo]`.
   The host's `UserPromptExpansion` hook — fired only for a typed command,
   never for a model Skill call — recorded the repository's open-PR snapshot,
   each member merging once `pr_board.py` says `merge` at its live head. No PR
   numbers and no further approval are asked for. A stacked successor this
   remediation opened on a member's branch is covered once
   `authorize_merge.py` proves its lineage on GitHub (opened after the
   invocation, by the authorizing operator's account, on a member's branch);
   any other later PR is not. Transcribe it exactly like item 2.

1. **GitHub.** The human submits an APPROVED review on the current head or
   posts this exact line on the pull request:

   ```text
   authorize merge {owner}/{repo}#{number}@{sha}
   ```

2. **Operator prompt.** The operator asked for the merge in their own words
   in chat — "merge these PRs", "fix and merge #{number} when green", "merge
   all open PR’s in https://github.com/{owner}/{repo}", "finish and land the
   open PRs", "get them into main" — and the host prompt hook recorded it at
   submission (CANONICAL_LAW §6.2.14). Once the PR is green, mergeable and
   thread-clean, **the invoking (parent) agent** transcribes it — a merge
   worker never does (`merge_gate.py` denies a subagent) and runs only
   `stack_safe_merge.py --run` against the parent's grant:

   ```bash
   "$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/authorize_merge.py" --operator-instruction --repo {owner}/{repo} --pr {number} --head-sha {sha}
   ```

   It refuses a moved head (re-run for the live head after readiness), a
   closed PR, a PR the instruction does not cover (a cohort covers only PRs
   open when it was spoken), and an operator without admin, maintain or write
   authority over the repository. The refusal names the
   prerequisite; it is MERGE_PENDING, not a reason to try another transport.

The operator may be the PR author and the PR may touch L9-ORG-007 paths: an
authorized owner's own instruction is the authorization (CANONICAL_LAW §6.2.14,
policy 4.0.0). Never ask them to repeat a recorded instruction, to use special
wording, or to post a GitHub comment. A head that moves after the record returns the PR to
MERGE_PENDING; a still-live instruction re-grants the verified final head
without asking the operator again. The agent does not post the line, does
not approve, and never writes the grant file or the instruction receipt.

`stack_safe_merge.py --json` also reports whether human authorization (a grant or a GitHub record) covers the live head (`AUTHORIZED` / `MERGE_PENDING`); `--run` merges only under that grant.

## Laws (strict parts)

Law numbers are those of [converge-laws.md](converge-laws.md).

- **Law 10 (own until merged), strict part.** Without human authorization for that head the merge lane's `stack_safe_merge.py --head-sha {head} --run` returns MERGE_PENDING (exit 3) and the lane reports it — it never retries, never self-authorizes, never transcribes. When a recorded operator instruction or direct invocation covers the PR, **the parent remediator** transcribes it first (`authorize_merge.py --operator-instruction`, live head, operator repository authority recheck) and then launches the lane; that grant is what the lane's run is judged by. A head that moves after the grant → the parent re-checks readiness and re-grants the new head from the same instruction; a grant that expires (four hours) → the parent re-grants it; neither asks the operator again.
- **Law 15 (FIRST_MERGE_GATE + MERGE_NOW), strict part.** Merge only under human authorization for that head (GitHub record, or a grant transcribed from the operator's recorded prompt instruction); otherwise report MERGE_PENDING (law 19).
- **Law 19. MERGE_PENDING is the autonomous end state of a green PR without human authorization (CANONICAL_LAW §6.2.13–§6.2.15).** An agent's own Skill call, Converge reached without a typed invocation, green CI, `board=merge`, an L4 release, `make pr`, and any agent-written instruction or receipt are **not** merge permission. Three human records are: the operator typing `/l9-pr-remediation` (recorded at `UserPromptExpansion` as the repo's open-PR snapshot, each member when ready), the operator's own explicit merge instruction in chat recorded by the host prompt hook, or a GitHub record (APPROVED review on the head, or the exact `authorize merge` line from a human with write access). With a recorded instruction or invocation, the parent remediator runs `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/authorize_merge.py" --operator-instruction --repo {owner}/{repo} --pr {n} --head-sha {live}` once the PR is green, mergeable and thread-clean; it refuses a moved head, a closed PR, a PR the instruction does not cover, or an operator without admin, maintain or write authority over the repository, and a refusal is MERGE_PENDING, not a reason to try another transport. Never run the terminal mode of `authorize_merge.py`, never write `merge-authorization.json` or `operator-merge-instructions.json`, never invent or paraphrase an instruction, never post `authorize merge`, never submit an approving review, never enable auto-merge — `merge_gate.py` denies them. For each merge-ready PR without any record, emit one MERGE_PENDING record — `{repo}#{pr}`, exact head SHA, required-check status, review/thread status, position in `merge_order`, and the missing line `stack_safe_merge.py --json` reports — then keep remediating independent PRs. Authorization is per PR and head; a head that moves after it returns the PR to MERGE_PENDING, and an instruction that still covers the PR re-grants the verified final head without asking the operator again.

## Hot path (strict parts)

Step numbers are those of [hot-path.md](hot-path.md).

- **Step 0.** A typed `/l9-pr-remediation` is the operator's fleet merge authorization (§6.2.15) — read the hook's `additionalContext` for what it recorded; no grant is written in this step, and none ever by a subagent (law 19).
- **Step 2.** A `--kind merge` lane is launched only after the parent has transcribed the covering instruction for that live head (law 10). The lane's `stack_safe_merge.py --head-sha {head} --run` merges only under that grant or a human GitHub record and otherwise returns MERGE_PENDING for the lane to report.
- **Step 10.** `board=merge` and in `merge_now` → if a recorded instruction or invocation covers it, the parent transcribes it for `{head}`; then `stack_safe_merge.py --json --head-sha {head}`: `AUTHORIZED` → launch `--kind merge`; `MERGE_PENDING` → record it (law 19) and continue.
- **Step 10, batch.** Every `--batch {n}@{head}` item needs its own grant for that exact head, as a queued item does; `merge_gate.py` refuses the call otherwise, and `--run` checks it again.
- **Step 10, merge queue.** The batch enqueue takes only PRs the parent has authorized for that head. `EJECTED` → back to remediation, then re-enqueue under the same instruction once green (the parent re-grants the new head); a head that moves while queued is dequeued and reported MERGE_PENDING. The `--train` form applies only where no per-head grant is required (every PR routine).
- **Merge command comment.** The helper merges only under human authorization (a grant the parent transcribed, or a GitHub record) for `{head}`; otherwise it prints MERGE_PENDING and exits 3.

Run-contract and wave additions: the `merge` command surface runs only under human authorization (a grant the parent transcribed, or a GitHub record) for that head, else MERGE_PENDING. FIRST_MERGE_GATE additionally requires that human authorization covers the PR at its current head (CANONICAL_LAW §6.2.13–§6.2.15): the operator's direct `/l9-pr-remediation` invocation or recorded chat instruction, transcribed by the parent remediator with `authorize_merge.py --operator-instruction`, or a GitHub record — otherwise the PR is MERGE_PENDING and the train reports it. When the only blocker is required checks in progress, poll until `CLEAN`, then merge if human authorization covers that head, else report MERGE_PENDING. A merge lane runs against the grant the parent transcribed from the operator's invocation or chat instruction, or a GitHub record; the lane never transcribes.

## Done When (strict parts)

- Every PR still open is reported MERGE_PENDING (awaiting human authorization (a grant the parent transcribed, or a GitHub record)) or `board=leftover`; each one names the `pr_board.py` receipt or MERGE_PENDING record that keeps it open.
- Green mergeable PRs merged oldest first, stack-safe, each under human authorization (a grant the parent transcribed, or a GitHub record) for its head — or reported MERGE_PENDING.

## Defaults (strict keys)

```yaml
merge_on_converge: false                # Converge alone (an agent's own Skill call) is not merge authority
merge_on_direct_invocation: true        # CANONICAL_LAW §6.2.15 — the operator typing /l9-pr-remediation authorizes the repo's open-PR snapshot, each when ready
merge_authority: human_github_record_or_operator_prompt_instruction  # incl. the direct invocation; repo + PR + exact head SHA, expiring
grant_issuer: parent_remediator          # authorize_merge.py --operator-instruction; merge_gate denies a subagent (agent_id)
successor_lineage: stacked_on_member_by_authorizing_principal  # proven live by authorize_merge.py; unrelated later PRs excluded
operator_instruction_transcription: authorize_merge.py --operator-instruction  # live head + operator repository authority (§6.2.14)
operator_instruction_revocation: latest_operator_instruction_wins  # "do not merge #n" is MERGE_PENDING on gate, writer and executor
operator_instruction_cohort: open_prs_snapshot_at_instruction_time  # recorded from GitHub; a later or reopened PR is outside it
operator_channel_hosts: {claude-code: session_bound, cursor: BLOCKED_HOST_ORIGIN}
merge_pending_status: MERGE_PENDING
self_issue_merge_grant: forbidden       # never the terminal mode, never write the grant or instruction file
merge_kind_authorization: parent_grant_or_github_record  # the assigned merge lane runs only under the parent's grant or a GitHub record
```

## Failure Handling (strict parts)

- User asks to merge during Diagnose → refuse; point at Converge, which stops at MERGE_PENDING until human authorization (a grant the parent transcribed, or a GitHub record) exists
- `stack_safe_merge.py` exit 3 / `merge_gate` MERGE_PENDING → record the MERGE_PENDING line (law 19) and continue independent PRs; the parent transcribes a recorded operator instruction or invocation if one covers the PR (a worker never does), otherwise never run `authorize_merge.py`, never retry with another transport
- `authorize_merge.py --operator-instruction` exit 4 → the refusal names the prerequisite (moved head: re-run for the live head after readiness; outside the authorized scope: the session's GitHub identity lacks write authority on that repository — report it; no instruction: the operator has not asked for this merge — ask whether they want it, in plain words, never for special wording; `revoked`: the operator cancelled — stop, do not re-run; `BLOCKED_HOST_ORIGIN`: this host's prompt channel is unverifiable, the GitHub record is the only authorization; `not corroborated by the host transcript`: the receipt is not this session's — report it, never rewrite a receipt or a transcript); never forge or paraphrase

## Final Status (strict parts)

MERGE_PENDING records carry PR, head SHA, CI/review status, stack order and the grant command.

## Forbidden (strict)

- Merge without human authorization for the PR's current head (CANONICAL_LAW §6.2.13)
- An agent running the terminal mode of `authorize_merge.py`, writing `merge-authorization.json` or `operator-merge-instructions.json`, inventing an operator instruction, posting `authorize merge`, submitting an approving review, or enabling auto-merge
