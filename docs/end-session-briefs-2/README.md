# End-session briefs (CTO swarm sessions)

Each session that publishes here owns exactly one folder named by its own Claude
session id:

```text
docs/roadmap/end-session-briefs/<session-id>/
  01-repository-handoff.md          # session_debt.py handoff — "Still to do"
  02-governance-friction-handoff.md # session_debt.py handoff — environment friction
  03-cto-protocol-brief.md          # CTO lens on /lcto and /lcto-pec themselves
```

## Rules that keep concurrent sessions from conflicting

- Write only inside your own `<session-id>/` folder. A session id is unique, so two
  sessions never write the same path. Never edit another session's folder or this
  README.
- Generate briefs 1 and 2 with
  `ops/autonomy/session_debt.py handoff --pr <n> --workspace <checkout> --out <file>`.
  Record friction first with `session_debt.py friction`. Do not hand-write them.
- Commit on top of the PR branch's current head, then push. If the push is rejected
  because another session pushed first, run
  `git fetch origin docs/roadmap-l9-blue-sky-series` and
  `git merge --no-edit FETCH_HEAD`, then push again. Never rebase and never
  force-push. Disjoint folders always merge cleanly.
- One commit per session, with the subject
  `docs(end-session): <role> briefs for <session-id>`.
