# Lane P-GITMV — PEC workers may delete or rename declared write paths
Brief-Kind: builder

## EVIDENCE
This comes from Memory #279, relayed by the master CTO at 00:35 EST on 2026-12-07. Three Native runs failed because PEC workers cannot delete or rename any file:
- `git mv` and `git rm` are rejected by the program-authority read-only git allowlist.
- `rm`, `mv` and `unlink` are rejected by the session permission allowlist.

This happens even for a declared path that the campaign's own branch added. In the master's queue this comes after P-LEASE and P-FMTEQ.

## WRITE PATHS
- The program-authority git allowlist.
- The worker permission renderer.
- The declared-command ceiling.
- The owning tests.
- The regenerated digest manifests.
- `docs/campaigns/pec-hardening-2026-12/lanes/P-GITMV.md`.

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P-GITMV.md`
1. `git rm` and `git mv` are granted only when every path argument resolves inside the task's declared write paths.
2. At minimum this covers paths the campaign branch introduced. If removing a path that came from the base is to be allowed, record the decision in the spec.
3. Fail closed outside the declared paths, on globs, on `--`-less ambiguous arguments, on `-r` over a directory outside scope, and on `--cached` tricks.
4. Plain `rm`, `mv` and `unlink` stay refused unless the same scope proof applies. Record the decision.
5. Tests run in both directions: an in-scope delete or rename succeeds; an out-of-scope or ambiguous one is refused. No existing refusal is weakened.

## PUBLISH
Run `authorize-release` as its own call, then `PR_REMEDIATE=0 make pr`. Report `CTO-STATUS: published P-GITMV <pr> <head>`. Do not merge.
