Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P2-TEXTLAW
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: d58275bf2dafcb50709a348f512dcc5bd0081d77fbad63717acaec2a3e7ff491

# P2-TEXTLAW: four texts corrected to what CANONICAL_LAW already says

## CONTEXT
Lane P2-DOCTRINE listed six places where our texts contradict each other. The master decided one rule for all: a text may be corrected to what `CANONICAL_LAW.md` already says, and nothing an agent may do changes. The lower text yields, and the lane cites the section for each. I checked the law for the open points; check it again yourself.

## WRITE PATHS
- the source of the route note for `/l9-pr-remediation` (Q1), its generated files, and its baseline attestation through the existing tool only
- `skills/l9-bounded-autonomy/` and `commands/gmp.md` (Q3)
- `skills/l9-pipeline-orchestrator/` (Q4)
- `AGENTS.md`: exactly one dated section at the end (Q2). Append only; no existing line changes
- other generated files that the existing generators rewrite, and tests that state the old text
- `docs/campaigns/12-31-26/autonomy/lanes/P2-TEXTLAW.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P2-TEXTLAW.md`, with the `Brief-SHA256:` line in its header.

- Q1: the route note says that its merge authorization rules apply in strict mode, and that `ops/config/merge-authority.json` says which mode is on (section 6.2.16).
- Q2: the `AGENTS.md` section cites 6.2.8 items 2 and 3, 6.2.10 item 1 and 6.2.24. It says that an already open pull request may be advanced by `make precommit-repo` and `git push`, or by `make pr`; that `/l9-pr-remediation` uses `make pr`; and that it supersedes only "Do not run `make pr` or `make pr-check` from this skill" as far as it names `make pr`. The skill itself does not change.
- Q3: both texts name the execution profile as the source of the task limits. They state no number of their own.
- Q4: the text marks the part that turns on GitHub auto-merge as unavailable and cites 6.2.17. Do not design a replacement.
- Not changed: the five skills that ask for their own commit or push approval (Q5), and `AGENTS.md` section 4.1 on waiting for an overlap (Q6, because only rules and INVARIANTS forbid it, not the law). Name the five skills in your transcript, one line each.

Acceptance criteria:
- For each of the four: file, old text, new text and the exact law section.
- No permission, gate, hook or configuration value changes. Show it from the diff.
- If a point turns out not to be settled by the law, leave that text and report it. Do the others.
- The routing baseline is attested again only for the changed note; show that no route changed.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- This repository is public. A finding that one of our own controls does less than it promises goes to me in your transcript only: never into a file, commit, test, pull request or comment, and not as a hint.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

---

# Record of this lane

Base: main `47a1a9bb`. "Law" is `CANONICAL_LAW.md`.

| | File | Old text | New text | Law |
|---|---|---|---|---|
| Q1 | `skills/AUTONOMY_MANIFEST.yaml`, note of the route `pr_remediation_until_green` | begins with "The operator typing /l9-pr-remediation is merge authority" | the same note, after this new beginning: "While ops/config/merge-authority.json says disabled (as shipped), a merge outside Quantum-L9/.github needs the operator's request, in chat or by their own /l9-pr-remediation; an agent's own call is not one (§6.2.16 item 2). Into Quantum-L9/.github, a green pull request is then queued with no instruction naming it (§6.2.26 item 2). In any other mode, the authorization rules of that mode decide instead. In every mode, a listed path of Quantum-L9/.github needs the operator's recorded instruction (§6.2.26), and a merge that starts a release needs the operator's instruction to release that product, which also covers its version pull request (CANONICAL_LAW §6.2.25 items 3 and 9), or their general order to release, for a release named under it (§6.2.28). What this note says next about merge authorization is the rule of strict mode" | §6.2.13 item 2, §6.2.16 items 1, 2 and 4, §6.2.25 items 3 and 9, §6.2.26 items 1 and 2, §6.2.28 items 2 and 6 |
| Q1, end of the note (added by the CTO, AD-R20) | the same note | "Verify with make precommit-repo; publish with git push of the already-open PR branch. Do not run the campaign publication ceremony or its gate-only diagnosis." | "Publish with make pr, as the skill does; git push of an already open pull request, after make precommit-repo, is allowed too (CANONICAL_LAW §6.2.8). Do not run the gate-only diagnosis." | §6.2.8 items 2 and 3 |
| Q1, the same sentence (added by the CTO, AD-Q69) | `skills/AUTONOMY_MANIFEST.yaml`, reason of `l9-pr-remediation` | "make pr is not the remediator publish path." | "Publish with make pr, as the skill does; git push of an already open pull request, after make precommit-repo, is allowed too (CANONICAL_LAW §6.2.8)." | §6.2.8 items 2 and 3 |
| Q2 | `AGENTS.md`, one new section at the end | 2026-08-28: "Do not run `make pr` or `make pr-check` from this skill" | an open pull request is advanced by `make precommit-repo` and `git push`, or by `make pr`; `/l9-pr-remediation` uses `make pr` | §6.2.8 items 2 and 3, §6.2.10 (2026-10-04) item 1, §6.2.24 |
| Q3 | `skills/l9-bounded-autonomy/`: `SKILL.md` ("Lanes"), `references/doctrine-map.md` (`concurrency_budget`), `references/parallel-nondependent.md` (rule 4 and "Lane budget"); `commands/gmp.md` ("Bounds") | at most 4 tasks, 2 of them writing | the execution profile is the source; the host's own launch limit still applies | `rules/07-max-velocity-research.mdc`; AGENTS.md 2026-09-10; `ops/autonomy/surface_profile.yaml` `claude_execution_profiles` |
| Q4 | `skills/l9-pipeline-orchestrator/`: `README.md` (section "Native auto-merge"), `SKILL.md` ("Requires"), a comment in `branch_protection.example.yaml`, the docstring of `apply_branch_protection.py` | call `enable_pr_auto_merge` once protection is in place | that part is unavailable; do not call it | §6.2.17 item 2 |

## Only text changed

- `AGENTS.md` on main is an exact prefix of the new file.
- In `AUTONOMY_MANIFEST.yaml` only that note and that reason differ. In both `skill-registry.json` files it is the note, the reason, the digests of the two changed packs, and the digests of the whole. `branch_protection.example.yaml` has the same values, and `apply_branch_protection.py` is equal without its docstring.
- The Claude baseline was written again by `ops/scripts/claude_projection_snapshot.py --write-baseline`. Before that, `--check` named one difference, the definition of `pr_remediation_until_green`; it is the only value that changed in the file. No route, signal, weight, primary skill or tier differs.

## Two additions outside the lane's paths (CTO answer AD-A40)

- `skills/l9-code-maintenance/SKILL.md`, one sentence from #2522: `ops/scripts/validate_git_denial_residue.py` read it as a claim that every `git push` is denied, so eight tests failed on main.
- The release sentence of the paragraph from #2522, in `ops/autonomy/surface_profile.yaml`, `skills/l9-pr-remediation/` (two YAML files), `skills/l9-issue-remediation/references/handoff-to-pr-remediation.md` and the `l9-pr-remediation` reason: since §6.2.28 item 6 a general order to release is enough too, for a release named under it.

## Q3

The law names no task limit, so the basis here is not a section of it. The master approved the change (CTO answer AD-Q61): rule 07 already sets the limits on every surface and forbids 4 and 2. What may be launched, who may write, and the admission of a Task are unchanged.

## Unchanged, as the brief says

Q5 (four skills, in five places) and Q6.
