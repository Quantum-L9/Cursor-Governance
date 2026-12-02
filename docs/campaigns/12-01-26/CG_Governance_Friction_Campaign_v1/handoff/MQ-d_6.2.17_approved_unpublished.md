# MQ-d: CANONICAL_LAW §6.2.17 (approved, UNPUBLISHED)

Status: operator-APPROVED on 2026-12-01 with the item-4 non-bypass clause KEPT. The master corrected the heading: the
section ALSO adds "enqueue outside the tool" to §6.2.16 item 3's never-waive set, on queue branches only; apply that
to the heading and item 2 at publication. Publish LAST, through the protected-root (append-only) procedure, only after
every implementation piece it describes has merged (MQ-a, MQ-c, MQ-e, MQ-f, G34). Re-check that §6.2.17 is still free
on main (§8.15 was added by #1287; §6.2.17 and §6.2.18 were free at 23:02Z). Text below is the CTO's draft exactly as
sent for approval.

-----BEGIN CANONICAL_LAW APPEND-----
## 6.2.17 The merge tool is the sole sanctioned enqueue (YYYY-MM-DD)  amends 6.2.12 item 4's last sentence and the "auto-merge enablement stay(s) denied" clauses of 6.2.13, 6.2.14, 6.2.15 and 6.2.16 item 3, for branches with a GitHub merge queue only

Operator decision M10 (2026-12-01, "MQ: confirmed"): Cursor-Governance `main` may run a GitHub merge queue, merge method MERGE, activated by the operator after the supporting code has merged.

1. **One enqueue route.** On a branch with a merge queue, `ops/autonomy/stack_safe_merge.py --queue` (and `--run`, which enqueues there) is the only sanctioned way to put a pull request into the queue. It rechecks the live head, applies the stack-safe method selection, refuses what a non-bypassing actor could not merge under the branch's rules, and reads the result back.
2. **Every other enqueue stays denied.** `merge_gate.py` denies GraphQL `enqueuePullRequest`, `gh pr merge` on a queue base, and raw `PUT /pulls/{n}/ccr/auto_merge` outside the tool, in every enforcement mode of 6.2.16. Auto-merge enablement on a branch without a merge queue stays denied as before.
3. **Why 6.2.12 item 4's objection does not apply.** That item denied auto-merge because it "merges at a future head that no grant can bind". A merge queue merges the head it was given, tested again in a merge group on top of the current base. The tool enqueues only the head it rechecked, and a head that moves leaves the queue.
4. **Unchanged.** Merge authority (6.2.126.2.16 and the switch), `--admin`, force-push, hard reset and forced clean stay as written. `make pr` and campaigns never merge or enqueue. GitHub's required checks, the merge group's checks and thread resolution remain GitHub's refusal and are never bypassed by the tool, whatever bypass right its credential holds.
5. **Reversal.** Turning the queue off removes this exception: 6.2.12 item 4 and the denials above apply again unchanged.
-----END CANONICAL_LAW APPEND-----
(B) rules/48-make-pr-remediation.mdc, replacing the sentence at line 109 (rules are not append-only; this is G11's file):
FROM: `hard-reset, \`--admin\`, and auto-merge enablement stay denied.`
TO: `hard-reset and \`--admin\` stay denied. Auto-merge enablement stays denied, except that on a branch with a merge queue \`stack_safe_merge.py --queue/--run\` is the sole sanctioned enqueue (CANONICAL_LAW 6.2.17); every other enqueue route is denied.`
Then regenerate environment/generated/llm-rules/ and RULES-MANIFEST.* with the repository's generator.
Two notes for the operator:
(i) Item 4's "never bypassed by the tool, whatever bypass right its credential holds" makes G34's behaviour law. Strike it if the operator wants that to remain tool behaviour only.
(ii) The date is filled in at publication.
