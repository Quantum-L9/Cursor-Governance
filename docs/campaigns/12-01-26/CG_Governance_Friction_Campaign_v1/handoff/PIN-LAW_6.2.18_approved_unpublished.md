# PIN-LAW: CANONICAL_LAW §6.2.18 (approved, UNPUBLISHED)

Status: operator-APPROVED on 2026-12-01 with the master's corrections, which MUST be applied at publication: (1) title
says automation "MAY merge"; (2) ancestry is checked from the upstream default branch; (3) the exclusions cover
third-party dependencies AND tool versions; (4) automation MAY merge via a named workflow and the agent path remains;
the canary is a named check on the exact upstream commit; add the rule-48 sentence. Publish after §6.2.17, and after
the PIN-4 checker (l9-ci-core), `stack_safe_merge.py --pin-only` and the trigger workflow have merged. The trigger
credential is an open operator decision (see state/cto-notes-unpublished.md). Text below is the CTO's draft exactly as
sent for approval, before those corrections.

TEXT, appended to CANONICAL_LAW.md:
-----BEGIN-----
## 6.2.18 Pin-only pull requests merge without an agent turn (YYYY-MM-DD), a narrow exception to 6.2.126.2.16 for internal pin moves only

Operator decision M13 (2026-12-01): internal pins float. The consumer canary gate moves upstream, and "allow a narrow auto-merge for pin-only PRs".

1. **Scope.** A pull request is pin-only when the mechanical checker owned by l9-ci-core (lane PIN-4) classifies it so at the exact head. Its diff must be exactly the single-source manifest line or lines naming an internal Quantum-L9 dependency, plus files a render tool reproduces byte for byte. Excluded by name: third-party dependencies, third-party GitHub actions, production release tags, and Semantic Foundation admission records.
2. **Route.** A pin-only PR is merged by `ops/autonomy/stack_safe_merge.py --run` invoked by automation, never by an agent turn and never by GitHub native auto-merge. The tool rechecks the live head, reruns the checker at that head, and refuses on any mismatch. Native auto-merge stays denied (6.2.12 item 4, 6.2.16 item 3, 6.2.17 item 2).
3. **Conditions.** Every required check is green at the head. Required thread resolution is met. The upstream consumer canary for the moved pin passed. The 6.2.17 item 4 non-bypass clause applies: the tool never merges through a credential's bypass right.
4. **Per repository, off by default.** The operator enables it per repository in a committed configuration file. Disabling it, or deleting the file, restores 6.2.126.2.17 unchanged.
5. **Unchanged.** Merge authority for every other PR; `--admin`, force-push, hard reset, forced clean; `make pr` and campaigns never merge.
-----END-----

Rule 48 needs one added sentence after the 6.2.17 sentence: "Pin-only pull requests (CANONICAL_LAW 6.2.18) are merged by automation through the same tool; agents do not enable auto-merge for them."
