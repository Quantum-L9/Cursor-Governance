# CG-RELEASE-READINESS — pre-release cleanup for Cursor-Governance

Campaign cg-consolidation-12-11, CTO session_017xwbxvJ7QdzetnFhzKPGCJ, master M-ASN-CG-295.
Triage run 2026-12-12 against `origin/main` @ `8659c747` (main tip `362fffb6` at the checks read).

Operator, verbatim: "See what PR's can be merged and what issues are stale and can be closed I
wanna Cut a release for Cursor-Governance — it's on a box and Manus uses it — not immediately,
after some cleanup, but it's on the agenda".

This lane built nothing and cut no release. What it did: classified the open PRs (A), triaged
all 172 open issues and closed the 34 provably resolved or superseded ones with an evidence
comment each (B), and wrote the release proposal (C).

## Summary

| Area | Result |
|---|---|
| Open PRs | 14: **ours 9** (merge-now 1, held 8, close-as-superseded 0), **not ours 4** (listed only), **#1877** (operator, no trailer): recommendation below |
| Issues triaged | 172 |
| Closed RESOLVED | 32 |
| Closed SUPERSEDED | 2 |
| STALE-NEEDS-DECISION (kept open, for the operator) | 69 |
| LIVE (kept open) | 69 |
| Open issues after triage | 138 |
| Proposed version | **v4.0.0** (major) |

## (A) Open pull requests

Ownership test: a PR is ours when one of its commits carries `Claude-Session: …session_017xwbxvJ7QdzetnFhzKPGCJ`
(this CTO) or `…session_017xwbxwDPvH4MJLZ28guzpY` (the master). States read 2026-12-12 ~07:30Z.

### Ours (9)

| PR | Title | Head | Class | On what / evidence |
|---|---|---|---|---|
| #2067 | docs(end-session): publish the CTO end-session briefs (CTO-BRIEFS-PUBLISH) | `8f98c6a4f` | **merge-now** | every check green, 0 open threads, base main (GitHub had not yet computed mergeability at the read) |
| #2059 | feat(memory): organization namespace quantum-l9 and provenance.repository (CG-ORG-NS, Memory ADR-111) | `87f331a15` | **held** | 1 unresolved review thread (`ops/secrets/provision_memory_hook_principal.py:75`), Analyze (central Core) still running. It is a consumer-facing change (memory namespace); decide whether it ships in the release (see C) |
| #2052 | HELD: architecture_intelligence relock | `d91f18c3d` | **held** | v3.57.1 admission (M-NOT-CG-242); branch behind main |
| #2050 | HELD: auditor-execution@2 rebind | `5b0fec0e7` | **held** | compiler repin and auditor qualification (M-NOT-CG-184); behind main |
| #2044 | HELD: autonomy@1 + technical-coordination@3 | `36905a5aa` | **held** | operator admission (M-ASN-FND-170); `verify (technical_coordination)` red; behind main |
| #2038 | HELD: MEM-ON full (memory ON in code) | `52a6d49e2` | **held** | auditor-owned test updates; behind main |
| #2036 | HELD: PUBLISH-REMEDIATE-ON slice B (refuse PR_REMEDIATE=0) | `726710c37` | **held** | auditor fixture change; behind main |
| #2030 | fix(ci): trusted replay on pull_request with a same-repository guard (TRUSTED-REPLAY-TRIGGER) | `e26ee849f` | **held** | red: `replay (domain_contracts_conformance, …contracts-conformance@2)` and `replay (architecture_intelligence, …@1)`; behind main |
| #2011 | fix(generated): regenerate stale contracts-conformance@2 receipts (DCC-RECEIPT-REGEN) | `5a33e2c86` | **held** | stacked on #2030 (base `agent/replay-builder/TRUSTED-REPLAY-TRIGGER`); red `replay (architecture_intelligence)`; lands after #2030 |

No PR of ours is provably superseded, so none is proposed for closing.

### Not ours (listed only; never commented, merged, updated or closed)

| PR | Title | Trailer session |
|---|---|---|
| #2066 | fix(merge-policy): name the read faults the SAFE-MERGE-CHAIN handlers tolerate (CIR-L7) | `session_01FYrDGVa1sSX6LpkrdxbRQw` |
| #2063 | fix(cir-l6): repair the two hydration tests #2033 broke | `session_01FYrDGVa1sSX6LpkrdxbRQw` |
| #2056 | test(cir-l4b): isolate scratchpad claims in test_gate_effect | `session_01FYrDGVa1sSX6LpkrdxbRQw` |
| #2055 | docs(cir-l4): root cause of the test_refusal_commands_runnable merge_group failure | `session_01FYrDGVa1sSX6LpkrdxbRQw` |

The reliability CTO is named in the brief as `session_01FYrDGXgUsiwoTgubfRH1DL`; its CIR lane PRs carry
`session_01FYrDGVa1sSX6LpkrdxbRQw` (its lane sessions). Both are outside this campaign.

### #1877 — recommendation only (not acted on)

docs(roadmap): SCU series, COG cognitive-runtime series and the sealed L9-Ops-MCP Renaissance v2.0 pack.
Author: the operator (`cryptoxdog`, commits authored 2026-12-10), no Claude-Session trailer; 15 files,
+7,658 lines, all under `docs/roadmap/`, plus 11 merges of main by the owner on 2026-12-12.
Its only red check is Analyze (central Core): the two uncollected-test failures from
`tests/github_workflows/test_lint_test_nightly_concurrency.py` (#2047), fixed on main by #2049; the branch
is behind main, so the next merge of main turns it green.

**Recommend: merge** (docs-only, the operator's own roadmap) once it carries main, with one call to
make first: it adds a binary `docs/roadmap/L9-Ops-MCP Renaissance/L9-Ops-MCP-Renaissance-Architecture-v2.0.zip`.
Either extract it to Markdown (reviewable, diffable) or accept the binary deliberately.

## (B) Issue triage

All 172 open issues, as of 2026-12-12. 171 were opened by the operator account (`cryptoxdog`,
which agent sessions also post through) and 1 by `l9-nightly-dispatch[bot]`. 161 are
`[session-friction]` trackers whose body says "Close this issue when the cause is fixed".

**Method.** Read-only helper agents (six, one per batch of ~29) gathered candidate evidence: issue
body and comments, `git log origin/main`, merged-PR search, the PR's changed files and the current
code. Every verdict below is mine. For each RESOLVED and SUPERSEDED close I verified myself that the
PR is merged, read its merge SHA, and checked that it merged **after** the issue's last report (an
issue whose friction recurred after the fix stays open). One candidate failed that check and stays
open: #1700 (the repo guard was fixed by #1736, but the same report was also refused at the session
proxy, which no repo change addresses).

**Ownership guard.** No open issue's body or comments name `session_01FYrDGXgUsiwoTgubfRH1DL` or
`session_01FYrDGVa1sSX6LpkrdxbRQw`, or a CIR lane id, so no issue is attributable to the reliability
CTO; none was excluded on that basis.

**Closes.** Each closed issue got exactly one comment naming the PR number and merge SHA and what
changed, ending with the Claude Code footer; RESOLVED closed `completed`, SUPERSEDED `not_planned`.
No close or comment was refused.

**Release-blocking label.** No open issue carries a release-blocking label (labels in use:
`session-friction`, `bug`, `type:feature`, `needs:triage`, `registry`, `l9-cto-registry`).

| Issue | Title | Class | Evidence | Action |
|---|---|---|---|---|
| #690 | feat: project the repo skill manifest onto every Claude skill surface (including | STALE-NEEDS-DECISION | repo work merged in #737; held open for HOST_VERIFICATION_BLOCKED (fresh-container first start) and retiring 8 org plugins on claude.ai (admin action) (#737 `3193b94ab`) | kept open |
| #789 | Rotate OPENAI_API_KEY in the Infisical Cursor-Governance vault (OpenAI returns 4 | STALE-NEEDS-DECISION | operator credential rotation in Infisical; no repo change can fix it | kept open |
| #870 | Secret drift: GitHub org secrets (SDK_TOKEN, SONAR_TOKEN) rotated outside Infisi | STALE-NEEDS-DECISION | #998 added sync_actions_secrets.py --org --check drift mode; the recorded SDK_TOKEN drift still needs an operator to reconcile (SONAR_TOKEN moot after #1655) (#998 `890c2bab1`) | kept open |
| #886 | [session-friction] make-test-gate-vs-admission-gate | STALE-NEEDS-DECISION | execution gate refuses in-session make test (rule 88) while the .github admission skill runs it: policy conflict | kept open |
| #903 | [session-friction] setup-stub-drift-in-session | STALE-NEEDS-DECISION | #1626 binds each Setup stub revision to its bytes; the account Setup field must still be re-pasted by the user (#1626 `180b364b6`) | kept open |
| #1000 | [session-friction] context7-unauthorized | STALE-NEEDS-DECISION | plugin:context7 MCP needs user OAuth authorization (still observed); no repo fix | kept open |
| #1070 | [session-friction] host-denied-gov-publish | STALE-NEEDS-DECISION | host auto-mode classifier denied make pr on an operator-authored branch: host/operator scope | kept open |
| #1106 | Resolve the 29 Semgrep findings on main surfaced by org CI | LIVE | sections fixed by #1104/#1108; closes at zero findings but nightly #1131 (2026-12-12) still reports 2 Semgrep alerts | kept open |
| #1123 | [session-friction] nightly-app-permissions | STALE-NEEDS-DECISION | GitHub App 5854787 lacks security-events:write and issues:write: org-admin grant | kept open |
| #1131 | Nightly findings (Core central scan) | LIVE | standing nightly findings tracker (2 open Semgrep alerts on 2026-12-12) | kept open |
| #1143 | [session-friction] actions-pr-creation-disabled | STALE-NEEDS-DECISION | Actions 'create or approve pull requests' disabled; settings API 403 via proxy: admin decision | kept open |
| #1144 | [session-friction] sonarcloud-autoscan-failing | SUPERSEDED | SonarCloud retired (CL4=A): #1655 deleted sonarcloud.yml and sonar properties; l9-graphiti-memory#261 removed it there (#1655 `1fba472c5`) | closed (evidence comment) |
| #1184 | [session-friction] gh-api-scope-l9-ci-core | STALE-NEEDS-DECISION | session repo set excludes l9-ci-core: host/session configuration | kept open |
| #1186 | [session-friction] nightly-maintenance-unconfigured | STALE-NEEDS-DECISION | l9-graphiti-memory maintenance env lacks DSN and namespace vars; DSN targets C1 unreachable from hosted runners: infra decision | kept open |
| #1198 | L9 CTO lane registry | LIVE | standing L9 CTO lane registry (cto_claims.py); open by design | kept open |
| #1266 | [session-friction] tests-first-no-first-push | STALE-NEEDS-DECISION | #1931 admits an auditor's stacked PR only against an existing lane PR; auditor-first tests with no PR (l9-ci-core) need a protocol decision | kept open |
| #1401 | [session-friction] pec-no-build-capable-python | RESOLVED | #1619 commit d99b4f9e0: PEC default target pins build, setuptools and wheel (#1619 `f77678d37`) | closed (evidence comment) |
| #1411 | [session-friction] infisical-cross-project-copy-denied | STALE-NEEDS-DECISION | cross-project Infisical copy denied by host classifier: operator approval | kept open |
| #1421 | [session-friction] sonarcloud-loc-limit | SUPERSEDED | SonarCloud retired: operator dropped it (l9-graphiti-memory#261); #1655 removed it here (#1655 `1fba472c5`) | closed (evidence comment) |
| #1448 | [session-friction] pec-evidence-refs-not-declarable | RESOLVED | #1619 commit 11b217a1a: declared evidence_refs fetched into every program worktree (#1619 `f77678d37`) | closed (evidence comment) |
| #1470 | [session-friction] pec-specimen-currency | RESOLVED | #1619 commit a9ede75cf: specimens carry revision/blob, intake refuses stale ones (#1619 `f77678d37`) | closed (evidence comment) |
| #1473 | [session-friction] reply-cited-unpublished-commit | RESOLVED | #1619: validate_cited_commits applied to review replies, fail closed on unpublished citations (#1619 `f77678d37`) | closed (evidence comment) |
| #1484 | [session-friction] auditor-tests-refused-by-file-scope-push-gate | RESOLVED | #1931: auditor publishes its own stacked PR through make pr; file-scope push gate admits it (#1931 `8f4552847`) | closed (evidence comment) |
| #1541 | Hooks: retrieve-before-work step so captured Memory discoveries reach the next a | LIVE | no retrieve-before-work hook merged; #2027 only adds a hydrate instruction to MODE.yaml | kept open |
| #1623 | [auditor-attestation] parent 'registered CTO' checked as equality only; unregist | RESOLVED | #1708 commit 8c7baeff5: auditor parent proven a commissioned CTO via launch record + commissioning event (#1708 `5c7422949`) | closed (evidence comment) |
| #1661 | Operator-authorized deletion of merged stack branches has no sanctioned route (m | LIVE | #1740 guards REST DELETE of a merged branch, but merge_gate.py still never-waives git push --delete and the proxy 403s REST ref DELETE | kept open |
| #1667 | P0: swarm role gate fails open when the hook times out (create_session / CTO ASS | RESOLVED | #1684: swarm role gate decides inside the hook budget and fails closed; #2015 onFailure block (#1684 `3b731191d`) | closed (evidence comment) |
| #1678 | [session-friction] red-locked-harness-blocks-first-pr | LIVE | no route for a fix that turns locked harness tests red to publish a first PR; only the CL20 git am relay workaround | kept open |
| #1679 | [session-friction] binding-gate-false-match-on-command-text | RESOLVED | #1736 GATE-EFFECT: binding gate judges effect, not command text (#1736 `168ad0918`) | closed (evidence comment) |
| #1680 | [session-friction] session-role-mypy-union-attr | LIVE | reported lines fixed, but mypy on origin/main session_role.py still reports union-attr at 815 and arg-type at 902 | kept open |
| #1688 | [session-friction] push-gate-redirect-as-refspec | LIVE | merge_gate _push_ancestry_detail/_ff_push_detail still keeps '2>&1' as a refspec on origin/main (probe: "source '2>&1' does not resolve to a commit") | kept open |
| #1689 | [session-friction] binding-gate-wrong-cwd | STALE-NEEDS-DECISION | #1736 fixed the leading relative cd; the bare 'pip install -e .' in persisted cwd form is not shown fixed | kept open |
| #1698 | [session-friction] ci-core-canary-private-token-403 | STALE-NEEDS-DECISION | transient 403 on L9_GITHUB_READ_TOKEN in l9-ci-core's canary: another repo's secret | kept open |
| #1699 | [session-friction] cto-grants-brief-digest-required | RESOLVED | #1733: validate_cto_grants.py --auditor-entry computes brief_sha256 from the committed brief (#1733 `49fc0db3e`) | closed (evidence comment) |
| #1700 | [session-friction] merged-branch-delete-needs-human | STALE-NEEDS-DECISION | #1736 made REST DELETE of a merged branch a guard in git_guardrails, but the report was also refused at the session proxy (outside the repo); no proof the delete now succeeds (#1736 `168ad0918`) | kept open |
| #1701 | [session-friction] builder-merge-of-auditor-commit | STALE-NEEDS-DECISION | merge vs cherry-pick provenance for auditor commits: CTO-QUESTION pending (#1736 lane doc) | kept open |
| #1702 | [session-friction] push-scope-adr0052 | RESOLVED | #1736 F7: footprint judged on the refspec's source revision (#1736 `168ad0918`) | closed (evidence comment) |
| #1703 | [session-friction] canary-read-token-403 | STALE-NEEDS-DECISION | 403 on L9_GITHUB_READ_TOKEN in l9-ci-core promotion canary: another repo/secret | kept open |
| #1705 | [session-friction] footprint-stacked-base | RESOLVED | #1736 F6: base-merge commits excluded from scope expansion (#1736 `168ad0918`) | closed (evidence comment) |
| #1706 | [session-friction] auditor-file-authorship-deadlock | RESOLVED | #1736 F13: auditor owns only fenced AUDITOR-SECTION blocks (#1736 `168ad0918`) | closed (evidence comment) |
| #1707 | [session-friction] flaky-core-binary-lock | RESOLVED | #1771: test_core_binary_lock.py uses .is_symlink() (#1771 `9db9bbef8`) | closed (evidence comment) |
| #1750 | [session-friction] npx-biome-wrong-package | STALE-NEEDS-DECISION | cause in l9-meta-injector (@biomejs/biome not a devDependency) | kept open |
| #1751 | [session-friction] gate-pending-before-publish | STALE-NEEDS-DECISION | CTO GATE notification reached the child after it published: protocol timing decision | kept open |
| #1752 | [session-friction] cto-claims-no-orphan-release | RESOLVED | #2018: cto_claims.py reclaim adopts an orphaned claim with not-found evidence and an adoption record (#2018 `53cce6ff0`) | closed (evidence comment) |
| #1753 | [session-friction] pe-worker-validation-claim-self-refusal | LIVE | PE validation_honest fails when the worker's own permission layer refuses a validation command; no fix | kept open |
| #1754 | [session-friction] auditor-path-gate-false-positive | STALE-NEEDS-DECISION | #1736 allows a docs heredoc naming an auditor test; #1828 refuses inline heredocs for swarm children by design; reported form unknown | kept open |
| #1755 | [session-friction] scratchpad-write-gate | RESOLVED | #1736 F2: scratchpad file-tool writes skip the child-mode precondition (#1736 `168ad0918`) | closed (evidence comment) |
| #1761 | [session-friction] adr0052-footprint-vs-cto-ruling | STALE-NEEDS-DECISION | whether a CTO ruling may waive the ADR-0052 footprint gate: operator decision | kept open |
| #1762 | [session-friction] g13-heredoc-false-positive | STALE-NEEDS-DECISION | python heredoc refusal is now policy for swarm children (#1828); Write tool is the sanctioned route: close as by-design? | kept open |
| #1763 | [session-friction] lockfile-npm-major-churn | STALE-NEEDS-DECISION | l9-meta-injector brief npm 10 vs lockfile written by npm 11: brief/toolchain decision | kept open |
| #1766 | [session-friction] gate-fetch-head-wrong-repo | LIVE | binding gate resolves FETCH_HEAD in the primary checkout, not the command cwd; no fix | kept open |
| #1767 | [session-friction] gate-auditor-range-blocks-ff | LIVE | ff/merge whose range holds an integrated unregistered auditor commit is refused; provenance question pending | kept open |
| #1768 | [session-friction] gate-scratch-write-needs-mode | RESOLVED | #1736 F2: scratchpad writes no longer need coding-agent mode (#1736 `168ad0918`) | closed (evidence comment) |
| #1769 | [session-friction] gate-redirect-as-refspec | LIVE | same '2>&1' refspec misparse as #1688 | kept open |
| #1770 | [session-friction] auditor-new-file-adr0052 | RESOLVED | #1844 commit c638010e8: verified registered-auditor test commits admitted by the footprint check (#1844 `8676e5c5f`) | closed (evidence comment) |
| #1776 | [session-friction] secrets-api-403 | STALE-NEEDS-DECISION | session proxy refuses REST reads of Actions secret names: platform/credential scope | kept open |
| #1777 | [session-friction] gate-redirect-misparsed-as-forcepush | LIVE | '2>&1' refspec misparse and '$VAR command word' refusal (merge_gate._ff_expand) both still fire | kept open |
| #1778 | [session-friction] push-scope-gate-rename | LIVE | footprint treats a rename of in-PR files to new paths as out of scope; no fix | kept open |
| #1779 | [session-friction] int129-auditor-file-lock | RESOLVED | #1736 F13: lines outside AUDITOR-SECTION fences are builder-editable (#1736 `168ad0918`) | closed (evidence comment) |
| #1780 | [session-friction] int129-footprint-gate | RESOLVED | #1844: CTO-granted out-of-footprint file admitted on the lane's own PR (#1844 `8676e5c5f`) | closed (evidence comment) |
| #1783 | [session-friction] gate-heredoc-path-match | STALE-NEEDS-DECISION | heredoc path false match not fixed; #1828 refuses inline heredocs for swarm children by design: close as by-design? | kept open |
| #1784 | [session-friction] gate-redirect-as-ref | LIVE | '2>&1' after git push still parsed as a refspec by merge_gate (reproduced on origin/main) | kept open |
| #1785 | [session-friction] adr0052-footprint-vs-one-pr-per-lane | RESOLVED | #1844: CTO grants admit a REMEDIATE file on the open lane PR (#1844 `8676e5c5f`) | closed (evidence comment) |
| #1786 | [session-friction] overlap-gate-superseded-pr | STALE-NEEDS-DECISION | overlap gate vs open superseded PR: policy (close first vs exempt) | kept open |
| #1787 | [session-friction] stop-hook-superseded-branch | STALE-NEEDS-DECISION | session_debt is not a governance Stop gate since #599; the demanding Stop hook is not attributable to this repo | kept open |
| #1788 | [session-friction] adr0052-base-merge-scope-expansion | LIVE | footprint still counts files a base merge brings in as scope expansion in some paths; #1844 admits only granted/spec/auditor paths | kept open |
| #1789 | [session-friction] make-pr-no-base-retarget | LIVE | make pr does not retarget a PR whose stacked base merged | kept open |
| #1790 | [session-friction] code-scanning-alerts-403 | STALE-NEEDS-DECISION | code-scanning REST 403 on l9-meta-injector: integration permission decision | kept open |
| #1809 | [session-friction] b17-waived-publish-refused | STALE-NEEDS-DECISION | refusal came from the host auto-mode classifier: waiver/override policy | kept open |
| #1810 | [session-friction] validate-cto-grants-consumer-root | RESOLVED | #1733: validate_cto_grants.py loads schema/gate from the governance checkout (#1733 `49fc0db3e`) | closed (evidence comment) |
| #1811 | [session-friction] ci-m3b-gitleaks-subcommand-misread | LIVE | merge_gate misreads 'gitleaks git --config <file>' as a push alias (reproduced) | kept open |
| #1812 | [session-friction] ci-m3b-commit-message-unreadable | LIVE | swarm-child refusal of heredoc/file commit messages not fixed after c6e6a74b | kept open |
| #1813 | [session-friction] ci-m3b-scratchpad-write-gated | RESOLVED | #1828: session scratchpad writable by its owning session (#1828 `1518f93cc`) | closed (evidence comment) |
| #1814 | [session-friction] ci-m3b-cherry-pick-own-commit-gated | LIVE | swarm child cannot cherry-pick its own unpushed commit through the binding gate | kept open |
| #1815 | [session-friction] ci-m3b-inventory-squash-closed-branch | STALE-NEEDS-DECISION | orphan commit on a closed superseded branch: operator delete-or-backup decision | kept open |
| #1817 | [session-friction] pr-board-checkruns-page1 | RESOLVED | #2009: pr_board.py pages check-runs and statuses (#2009 `029ed7fe0`) | closed (evidence comment) |
| #1820 | [session-friction] push-gate-redirect-refspec | LIVE | trailing '2>&1' on git push read as a refspec (reproduced) | kept open |
| #1821 | [session-friction] validate-cto-grants-root | RESOLVED | #1733: validator reads schema/gate from the governance checkout regardless of --root (#1733 `49fc0db3e`) | closed (evidence comment) |
| #1829 | [session-friction] binding-gate-grants-repo | STALE-NEEDS-DECISION | registered_auditors still reads grants at the lane repo's main, not Cursor-Governance: confirm intended registry location | kept open |
| #1830 | [session-friction] pr-stack-auto-chain-tip | STALE-NEEDS-DECISION | CTO disposition: PR_STACK=auto works as designed; close as by-design or feature request | kept open |
| #1831 | [session-friction] footprint-blocks-approved-file | RESOLVED | #1844 (carries #1743 FR-M2): granted remediation paths admitted on the lane PR (#1844 `8676e5c5f`) | closed (evidence comment) |
| #1845 | [session-friction] gate-pythonpath-refused | RESOLVED | #1900: end-session docs run python -m from $GOV with no PYTHONPATH (#1900 `3ca5f6664`) | closed (evidence comment) |
| #1846 | [session-friction] gate-am-cherrypick-variable-path | LIVE | binding gate cannot read am/cherry-pick commits from a variable mbox path or with 2>&1 | kept open |
| #1847 | [session-friction] pretooluse-hook-timeout | RESOLVED | #2015: 12s gate deadline denies on overrun; timeout 15, onFailure block (#2015 `0f89cf480`) | closed (evidence comment) |
| #1856 | [session-friction] gate-pytest-flags-misread | LIVE | pytest invocation still misclassified as inline python | kept open |
| #1857 | [session-friction] eie-install-locked-loses-uv | STALE-NEEDS-DECISION | defect in Cognitive.Engine.Graphs install_locked.sh: re-home to that repo | kept open |
| #1858 | [session-friction] code-scanning-403 | STALE-NEEDS-DECISION | code-scanning REST 403: integration permission scope decision | kept open |
| #1860 | [session-friction] receipt-whitespace-hooks | LIVE | governance .pre-commit-config.yaml still has no exclusion for test-run receipts on whitespace/EOF fixers | kept open |
| #1861 | [session-friction] uv-version-pin-drift | LIVE | container still ships uv 0.11.32; no session install of the pinned 0.13.8 on main (environment image/setup change) | kept open |
| #1862 | [session-friction] worktree-mode-not-inherited | LIVE | coding_agent_mode.py stores mode per workspace; worktrees do not inherit it (#2004 only starts lanes fresh) | kept open |
| #1863 | [session-friction] uv-version-mismatch | LIVE | same cause as #1861 (container uv 0.11.32 vs 0.13.8 pin) | kept open |
| #1864 | [session-friction] swarm-child-pytest-p-flag | LIVE | coding_agent_binding_gate.py _PROGRAM_OPTIONS still contains -p; recurred on #1980 | kept open |
| #1865 | [session-friction] swarm-child-pythonpath-end-session | RESOLVED | PR #1900 rewrote commands/end-session.md and the skill reference to drop PYTHONPATH (python -m from $GOV); #1901 did the same for end-session.yaml (#1900 `3ca5f6664`) | closed (evidence comment) |
| #1866 | [session-friction] container-uv-version-mismatch | LIVE | same cause as #1861 | kept open |
| #1867 | [session-friction] binding-gate-relative-root | LIVE | binding gate resolves relative paths against the session start dir; no gate commit since the report | kept open |
| #1868 | [session-friction] worktree-mode-not-rebound | LIVE | same cause as #1862 (mode must be re-run per worktree; not automated) | kept open |
| #1869 | [session-friction] uv-pin-mismatch | LIVE | same cause as #1861; recurred on l9-state#31 | kept open |
| #1870 | [session-friction] squash-merge-inventory | LIVE | branch_inventory.py:28-29 records squash-merged deleted-remote branches as UNPUSHED (known residual) | kept open |
| #1878 | [session-friction] lane-spec-outside-pr-footprint | STALE-NEEDS-DECISION | lane brief vs ADR-0052 file-scope gate: policy decision | kept open |
| #1879 | [session-friction] push-gate-refspec-parse | LIVE | push refusal observed after the #1743 refspec fixes; refusing path not identified, no later fix | kept open |
| #1880 | [session-friction] sdk-archive-403 | STALE-NEEDS-DECISION | session proxy 403 on GitHub archive tarballs: environment network setting | kept open |
| #1881 | [session-friction] gate-relative-path-cwd | LIVE | same cause as #1867 | kept open |
| #1882 | [session-friction] conv1210-spec-in-pr-footprint | STALE-NEEDS-DECISION | brief vs ADR-0052 footprint (as #1878): policy decision | kept open |
| #1883 | [session-friction] conv1210-codeql-moved-finding | STALE-NEEDS-DECISION | Core CodeQL changed-line judge in l9-ci-core; parked pending operator ruling (HELD-ITEMS H1) | kept open |
| #1891 | [session-friction] gitleaks-event-scope-flags-history | STALE-NEEDS-DECISION | FRICTION-TRIAGE #1912 left it open: gitleaks scope lives in l9-ci-core; narrowing relaxes a security gate | kept open |
| #1892 | [session-friction] legacy-plan-edit-needs-pipeline-receipt | STALE-NEEDS-DECISION | #1912 fixed only the stale/ shelf; backlog/ and partial/ receipts are policy (shelf law) | kept open |
| #1893 | [session-friction] context7-gate-on-markdown-spec-edit | STALE-NEEDS-DECISION | context7 gate api-key match on Markdown; exempting is a gate relaxation (triage class b) | kept open |
| #1895 | [session-friction] l5-overlap-waiver-denied | STALE-NEEDS-DECISION | relayed CTO waiver for PR_OVERLAP=ignore refused for swarm child: authority policy | kept open |
| #1896 | [session-friction] l2-attest-branch-proof | STALE-NEEDS-DECISION | l9-ci-core control-plane-attestation main-only attest is a deliberate policy choice in another repo | kept open |
| #1897 | [session-friction] l2-footprint-gate-classification | STALE-NEEDS-DECISION | ADR-0052 footprint refuses new file on open PR by design; stacked child sanctioned: policy | kept open |
| #1898 | [session-friction] l2-base-update-refused | STALE-NEEDS-DECISION | base-update routes refused by footprint gate, classifier and refspec fetch: operator/policy decision | kept open |
| #1899 | [session-friction] l2-proxy-unreadable-settings | STALE-NEEDS-DECISION | session proxy 403 on actions/secrets, environments, org rulesets: gateway scope | kept open |
| #1902 | [session-friction] binding-gate-grep-e | LIVE | _PROGRAM_OPTIONS still includes -p and -E; no gate fix since report | kept open |
| #1907 | [session-friction] dotgithub-settings-schema-no-releases | STALE-NEEDS-DECISION | fix belongs in Quantum-L9/.github settings schema; immutable releases toggled manually | kept open |
| #1908 | [session-friction] footprint-gate-consumer-derived-manifests | LIVE | first_publication_gate exempts only is_generated_path; not consumer MANIFEST.md / L9_META.jsonl / FINAL_TREE.md | kept open |
| #1909 | [session-friction] memory-pin-drift-l17 | STALE-NEEDS-DECISION | #1948/#2017/#2024 moved the pin to follow C1; issue held open until a fresh-container health=OK proof (still a GAP) | kept open |
| #1910 | [session-friction] l16-harness-bot-identity | STALE-NEEDS-DECISION | cause in l9-harness: bot PRs change tracked files without regenerating the tree binding; needs a decision there | kept open |
| #1918 | [session-friction] gate-rel-sdk-archive-403 | STALE-NEEDS-DECISION | web-container proxy 403 on Gate_SDK archive tarball: environment/network setting | kept open |
| #1921 | [session-friction] connector-prefix-stack-base-deleted | LIVE | governance-self-check.yml unchanged; a stacked child whose parent branch was deleted still fails on rerun | kept open |
| #1922 | [session-friction] memory-binding-workspace-pin-skew | LIVE | #1978 narrowed the drift heal to checkouts whose own uv.lock pins the expected version; stale workspace clone not healed | kept open |
| #1923 | [session-friction] projection-producer-compiler-install | LIVE | no merged route for a swarm child to run produce_projection_bundle.py against a checked-out compiler | kept open |
| #1927 | [session-friction] repair-write-idempotency-conflict | LIVE | pickup_write.py:238-240 fixed repair close key unchanged; MEM-LIFECYCLE-QUAL records it as an unfixed workflow defect | kept open |
| #1928 | [session-friction] agent-check-config-v2-mismatch | STALE-NEEDS-DECISION | defect in l9-observability-core agent-check vs v2 repo-workflow descriptor | kept open |
| #1932 | [session-friction] fresh-container-memory-pin-race | STALE-NEEDS-DECISION | #1948 makes the pinned interpreter wait on the install lock; issue held open for a live fresh-container proof (#1948 `45f3e3565`) | kept open |
| #1933 | [session-friction] swarm-child-relay-never-flushed | RESOLVED | PR #1946 (MEM-CHILD-DRAIN) runs _relay_gate before the swarm-child skip in memory_writeback.py, so a child's queued relay records drain (#1946 `c589e8386`) | closed (evidence comment) |
| #1934 | [session-friction] b11-l9-exclude-blocks-tracked-l9 | LIVE | session_git_excludes.sh:21 still writes blanket /.l9/ into info/exclude | kept open |
| #1935 | [session-friction] b11-codex-review-quota | STALE-NEEDS-DECISION | org Codex review usage limit: billing/org setting | kept open |
| #1936 | [session-friction] b11-inline-python-gate-pytest-o | STALE-NEEDS-DECISION | binding gate unchanged; on code read -m pytest -o may not reproduce: needs a live repro | kept open |
| #1937 | [session-friction] b11-uv-pin-mismatch | STALE-NEEDS-DECISION | l9-state uv ==0.13.8 vs container 0.11.32: image or pin decision | kept open |
| #1938 | [session-friction] memory-interpreter-stale-after-pin | LIVE | #1978 restricts the heal; a primary checkout at an old lock pin is not healed | kept open |
| #1940 | [session-friction] end-session-repair-idempotency-conflict | LIVE | same fixed repair close key as #1927 | kept open |
| #1949 | [session-friction] b12-footprint-gate | STALE-NEEDS-DECISION | ADR-0052 footprint gate is designed policy; grant route exists: policy call | kept open |
| #1950 | [session-friction] b12-overlap-stacked-children | STALE-NEEDS-DECISION | overlap gate vs stacked children (rule 53) designed; waiver denied: policy decision | kept open |
| #1951 | [session-friction] b12-swarm-cherry-pick-gate | LIVE | binding gate still treats cherry-pick as a write verb for swarm children | kept open |
| #1953 | [session-friction] endsession-close-conflict | LIVE | same fixed repair close key; recurred 2026-12-11 | kept open |
| #1958 | [session-friction] swarm-child-inline-flag-false-positive | LIVE | _PROGRAM_OPTIONS still contains -p and -e; python -m pytest -p judged inline | kept open |
| #1963 | [session-friction] repair-write-close-conflict | LIVE | same fixed repair close key; reported across three repos | kept open |
| #1964 | [session-friction] uv-pip-exclude-pytest | STALE-NEEDS-DECISION | [tool.uv] exclude-dependencies in consumer repos with pytest owned by Core: cross-repo packaging decision | kept open |
| #1966 | [session-friction] end-session-repair-conflict | LIVE | end-session.md gives no path for a close_conflicted receipt; fixed key unchanged | kept open |
| #1967 | [session-friction] context7-gate-blocks-evidence-md | LIVE | context7_stack_pretool.py STACK_BODY_RE matches prose in any file; no docs exemption | kept open |
| #1968 | [session-friction] swarm-child-cherry-pick-refused | LIVE | same as #1951 (cherry-pick refused) | kept open |
| #1969 | [session-friction] brief-unreleased-changelog-vs-release-identity | STALE-NEEDS-DECISION | CTO brief vs l9-semantic-compiler-engine release-identity test: brief/policy decision in another repo | kept open |
| #1970 | [session-friction] adr0052-blocks-lane-ci-fix | STALE-NEEDS-DECISION | ADR-0052 refusal is designed; grant route admits it: policy decision | kept open |
| #1971 | [session-friction] overlap-gate-blocks-own-superseded-pr | STALE-NEEDS-DECISION | overlap gate vs own superseded open PR is designed; documented workaround: policy call | kept open |
| #1972 | [session-friction] swarm-child-no-cherry-pick | LIVE | binding gate still refuses unverifiable cherry-pick; coding_agent_binding_gate.py unchanged since 58bbff848 (2026-12-10) | kept open |
| #1973 | [session-friction] uv-venv-lacks-pip | LIVE | cause in l9-semantic-compiler-engine wheel test (pip in uv venv); no fix in Cursor-Governance | kept open |
| #1976 | [session-friction] auditor-test-write-not-gated | LIVE | Write tool not gated on auditor-authored tests; gate files unchanged since before the report | kept open |
| #1977 | [session-friction] pretooluse-gate-timeout | RESOLVED | PR #2015: local_execution_gate_wrap.py 12s decision deadline denies on overrun; settings timeout 15 with onFailure block (fails closed) (#2015 `0f89cf480`) | closed (evidence comment) |
| #1981 | [session-friction] biome-npx-wrong-package | LIVE | npx --no-install biome resolves an unrelated package in lane worktrees; no pinning change on main | kept open |
| #1982 | [session-friction] footprint-check-forces-republish | LIVE | ADR-0052 footprint check (first_publication_gate.py) unchanged since 01d16633c; still refuses required regenerated files | kept open |
| #1983 | [session-friction] make-pr-race-opens-duplicate | LIVE | open_pr_after_gate.sh guards only the spent-branch case (#935); no tree-equals-main refusal | kept open |
| #1984 | [session-friction] mypy-gate-lints-worktree-wiring | LIVE | cause in l9-ci-debt-lsp test_mypy_gate linting untracked .cursor wiring; no fix found | kept open |
| #1985 | [session-friction] footprint-gate-inventory-files | LIVE | footprint check has no exemption for repo-required inventory files; gate unchanged | kept open |
| #1986 | [session-friction] conformance-update-moves-pinned-binding | LIVE | l9-meta-injector topology-conformance --update rewrites the pinned consumer revision; defect upstream | kept open |
| #1987 | [session-friction] r-hobs-cache-residue | LIVE | l9-harness make repo-check leaves .ruff_cache that validate_repository flags (V-QUALITY-002) | kept open |
| #1988 | [session-friction] r-sdk-exec-gate-timeout | RESOLVED | PR #2015: same cause as #1977; 12s gate deadline denies on overrun, hook timeout 15s onFailure block (#2015 `0f89cf480`) | closed (evidence comment) |
| #1989 | [session-friction] r-sdk-binding-gate-false-positive | LIVE | binding gate refused semgrep --test as inline program; gate unchanged since 2026-12-10 | kept open |
| #1990 | [session-friction] r-sdk-adr0052-vs-one-pr-per-lane | STALE-NEEDS-DECISION | ADR-0052 footprint rule vs one-PR-per-lane: policy decision | kept open |
| #1991 | [session-friction] branch-inventory-squash-merge | LIVE | branch_inventory.py (last 2fe550354) still reports squash-merged branches UNPUSHED | kept open |
| #1992 | [session-friction] rest-scope-unattached-public-repo | STALE-NEEDS-DECISION | gateway REST scope limited to attached repos: platform/access decision | kept open |
| #1993 | [session-friction] mem-topo-qual-footprint-vs-one-pr | STALE-NEEDS-DECISION | ADR-0052 footprint vs one-PR-per-lane: policy decision | kept open |
| #1994 | [session-friction] topology-compile-workflow-never-run | LIVE | Topology repo compile.yml release workflow never run; action needed in that repo | kept open |
| #1995 | [session-friction] swarm-child-pytest-path | LIVE | binding gate still refuses PYTHONPATH / python -m pytest forms for swarm children; gate unchanged | kept open |
| #1996 | [session-friction] aud-bind-footprint-new-file | STALE-NEEDS-DECISION | ADR-0052 footprint vs one-PR-per-lane (new file in lane path): policy decision | kept open |
| #1997 | [session-friction] stacked-pr-no-analyze | STALE-NEEDS-DECISION | org-ci required Analyze runs only on PRs to main: org CI policy decision | kept open |
| #1998 | [session-friction] swarm-child-cherry-pick-denied | LIVE | same cause as #1972 (cherry-pick refused); gate unchanged | kept open |
| #1999 | [session-friction] auditor-test-gate-edit-vs-sed | LIVE | G13 blocks sed on auditor test but Edit tool allowed: inconsistent enforcement; gate unchanged | kept open |
| #2000 | [session-friction] main-red-unregistered-test | RESOLVED | PR #1980 added tests/skills/l9_coding_agent to REPO_TEST_FAST_PATHS in Repo.mk, registering the test that turned main red (#1980 `0681c6995`) | closed (evidence comment) |
| #2005 | [session-friction] retire-ceg-footprint-vs-one-pr | STALE-NEEDS-DECISION | ADR-0052 footprint vs one-PR-per-lane: CTO/policy decision | kept open |
| #2006 | [session-friction] retire-ceg-pr-stack-auto-siblings | LIVE | PR_STACK=auto cannot resolve a tip with unrelated dependabot PRs open; unchanged | kept open |
| #2007 | [session-friction] rel-registry-free-gate-footprint | LIVE | footprint refusal of root-cause fix + swarm-child cherry-pick refusal; both gates unchanged | kept open |
| #2008 | SCE-CONVERGE-0.21: founder-applied auditor test patches (R1 + v0.21.0 convergenc | STALE-NEEDS-DECISION | founder-applied auditor test patches not on main; waits on .github#364 admission | kept open |

## (C) Release proposal (no cut)

### Where the last release stands

| Ref | Commit | Date | GitHub Release |
|---|---|---|---|
| `v3.0.0` | `ab031c741` | 2026-11-23 | yes ("Governance control plane, three surfaces, Memory 3.0 gated") |
| `v3.1.0` | `99fb481e9` | 2026-11-23 | **no** (annotated tag only: Manus registry-backed tool surface, session receipt, versioned systemd units) |
| `v3.1.1` | `d6bc3163c` | 2026-11-23 | **no** (annotated tag only: Manus binding-line fix) |

`v3.1.1` is on main; since it, **546 PRs** have merged (161 fix, 151 docs, 73 feat, 19 test, 8 ci,
7 chore, plus 6 audited trains and one owner-answer record). The deployed box and Manus most
likely run a `v3.1.x` build, since those tags carried the Manus surface.

### Proposed version: **v4.0.0**

Judged by consumer-facing breaking changes since `v3.1.1`, not by volume:

1. **Memory transport and write contract changed for consumers.**
   - Claude Code stdio Memory permissions and door text are retired (#1293), as is the hosted stdio signed-door provisioning (#1314).
   - Manus moves to a hosted-native Memory connector with its own OAuth client (#1298) and an agent-driven memory lifecycle (#1299). Codex and Gemini get the same lifecycle (#1306).
   - Agent writes follow contract v2: callers stop sending provenance tags, and the server stamps them (#1340).
   - A deployed consumer still wired to the old route or tags must change.
2. **Memory pin follows the release deployed on C1** (#2020, #2024) instead of a hand-pinned version.
3. **Retired surfaces a consumer may call.**
   - SonarCloud workflow and config (#1655).
   - CI-parity on the PR path (#1434).
   - The PEC operator-invocation gate (#1656).
   - The end-session brief obligations (#2026).
   - The `mcp__L9-Memory__` connector prefix (#1914).
4. **Stricter merge and publish behaviour.**
   - Fix-first: any pending or failing check blocks merge (#1645, #2042).
   - CTO swarm children publish with `PR_REMEDIATE=1` (#2032).
   - The execution gate denies when it cannot decide in time (#2015).

Items 1 and 3 remove behaviour a deployed consumer can depend on, which is a major bump under
SemVer. If the operator judges that no deployed consumer used the retired memory routes, `v3.2.0`
is the alternative. If **#2059** (organization memory namespace `quantum-l9` plus
`provenance.repository`, Memory ADR-111) lands before the cut, the release is major on that alone.

### Changelog since v3.1.1, grouped by intent

| Intent | What changed | Representative PRs |
|---|---|---|
| Memory | hosted OAuth door for Codex, Gemini and Manus; ChatGPT admitted; write contract v2; memory ON (SessionStart hydrate); pin follows C1; CTO ledger as atomic memory records; generated-data reuse attribution | #1281, #1283, #1298, #1299, #1306, #1340, #1498, #1650, #2020, #2024, #2039 |
| CTO / swarm operating protocol | CTO modes (/lcto-pec, master and sub-CTO), one PR per lane carrying spec + code, auditor lifecycle and attestation, decision ledger, claims registry + reclaim, fresh worktree per lane, State consumer behind a switch | #1165, #1194, #1238, #1334, #1478, #1611, #1683, #1708, #1911, #2004, #2018, #2041, #2057 |
| Publication and merge gates | ADR-0052 footprint with CTO grants, fix-first merge, stack-safe merge queue, gate decision deadline, PR gate runs Core phases before publishing | #1588, #1645, #1736, #1844, #1931, #2015, #2042, #2058 |
| Program Execution (PEC) | parallel scope-disjoint mutation, mediated writes, owner decisions with provenance, evidence refs, validation hardening | #1501, #1503, #1504, #1619, #1639, #1782, #1803 |
| Authority / projections | technical-coordination@2 and operating-plane@3 bound at .github v3.56.0; vocabulary bundles converged to v3.55.0; bounded autonomy on shared surfaces | #1850, #1916, #1960 |
| CI ownership | Core owns test-fast and PR CodeQL; CI-parity retired from the PR path; SonarCloud retired; CI-CLASS test roots declared | #1358, #1423, #1434, #1631, #1655 |
| Secrets | box credentials registered by name; per-project routing | #1168, #1170, #1171 |
| Fixes and docs | 161 fix and 151 docs PRs: gate false positives, session-friction fixes (32 issues closed in this triage), lane specs and evidence | see B |

### Release machinery (existing only)

`make release` / `l9 release` → `ops/scripts/l9_release.py`, the front door to Core's release engine
(`tools/l9_release` in Quantum-L9/l9-ci-core, pinned in `ops/config/release-core.json` at `c11817bc`).
It has three modes:
- `plan`: read-only.
- `DRY_RUN=1`: a local reproducible build.
- `DISPATCH=1`: dispatches `Quantum-L9/l9-repo-template` `release-schedule.yml`, which calls Core's reusable `release-runner.yml`.

Cursor-Governance has no release workflow of its own and never tags or publishes; see `docs/L9_RELEASE.md`
and the `l9-release-publication` skill (#1837).

### Blockers before the cut

1. **No release declaration.** The engine releases a repository only once it carries
   `.l9/release.json` (`l9.release/v1`): `adapter: python-uv`, `version_authority: pyproject.toml`,
   `changelog: CHANGELOG.md`, `major_tag`. Cursor-Governance has none, so the engine would refuse it.
2. **Version authority is stale.**
   - `pyproject.toml` says `version = "2.0.0"` while the tags are at `v3.1.1`. It must be bumped to the chosen version.
   - `CHANGELOG.md` needs a dated `## 4.0.0 - YYYY-MM-DD` section. Its `[Unreleased]` section does not cover the 546 PRs.
   - `v3.1.0` and `v3.1.1` have tags but no GitHub Releases. Decide whether to backfill them or leave the tags as the record.
3. **Core pin unverified.** Release-core pin `c11817bc`: whether that Core commit carries the current
   engine was not verified here (shallow read of l9-ci-core). UNKNOWN; run `l9 release` (plan) first.
4. **Held PRs.** Decide for each whether it is in or out of the release:
   - #2059 (a consumer-facing namespace change, held on 1 open thread);
   - #2030 and #2011 (red trusted-replay checks);
   - #2044, #2050, #2052 (waiting on admissions);
   - #2036, #2038 (waiting on auditor test changes).
   - #2067 can merge now.
5. **Main checks.** Main `362fffb6` was green at the read; Test Suite was still running. The nightly
   tracker #1131 reports 2 open Semgrep alerts, and #1106 stays open until zero.
6. **Issues.** None carries a release-blocking label. The operator should look at:
   - The LIVE gate cluster: the `2>&1` refspec misparse (#1688, #1769, #1777, #1784, #1820) and swarm-child cherry-pick and pytest-flag refusals.
   - The 69 STALE-NEEDS-DECISION items, most of them ADR-0052 policy or org and platform settings.

### Consumer note: the deployed box and Manus

What changes for a deployed consumer upgrading from `v3.1.x`:

- **Memory route.**
  - Claude Code and Manus use the hosted, OAuth-authenticated Memory connector. The stdio Memory server and signed-door provisioning are gone (#1293, #1314).
  - Manus has its own native OAuth client and drives the memory lifecycle itself, because it has no hooks (#1298, #1299).
  - The Memory package pin now follows the release deployed on C1 (#2020, #2024); do not hand-pin.
- **Namespace and provenance.**
  - Writes no longer carry caller provenance tags; the server stamps them (contract v2, #1340).
  - If #2059 ships, agent and hook memory moves to one organization namespace, `quantum-l9`, with `provenance.repository` on every write. That must deploy together with the Memory release carrying ADR-111.
- **`PR_REMEDIATE`.** The standing publish is `PR_REMEDIATE=0 make pr`; CTO swarm children publish with `PR_REMEDIATE=1` (#2032). Do not pin `PR_REMEDIATE` in the box's environment (`verify_account_env.py` fails on a pin).
- **State switch.** `L9_CTO_STATE_BACKEND` is new and off by default (#2041, #2057). Leave it unset until l9-state is live on C1; on, it needs `l9_state` and `constellation_node_sdk` installed and Gate configured from the platform environment.
- **Settings.**
  - The Claude Code execution gate now has a 12s decision deadline, registered at hook timeout 15 with `onFailure: block` (#2015). Re-render `.claude/settings.json` from the template.
  - Memory is ON at SessionStart (MEMORY_ON_V1).

Upgrade steps on the box:
1. Catch the governance clone up with `/ff`.
2. Re-run the bootstrap (`make start`, or a new session for SessionStart) so settings and rule projections re-render.
3. On Manus, re-run `make manus-install`, then `make manus-start`, and confirm the binding report reads BOUND.
4. Run `make memory-readiness`.
5. Leave `L9_CTO_STATE_BACKEND` unset.
