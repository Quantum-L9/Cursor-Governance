# Lane P-FMTEQ — PEC declared validation method `formatter_equivalence`
Brief-Kind: builder

## EVIDENCE
The Memory CTO reported this through the master CTO at 00:24 EST on 2026-12-07, with backlog priority after P-LEASE.

Validation commands cannot assert "this file equals transform(base)", because intake refuses pipes and inline code (`peer_execution/validation_command.py`). That makes format-only validation impossible, and CG #1582 got an AUDIT FAIL because of it. Until this lane lands, the Memory CTO's verification receipt is the interim binding.

## WRITE PATHS
- `environment/program-execution/peer_execution/**`: the validation-method dispatch and a new `formatter_equivalence` method.
- The campaign-source schema entry for a declared validation method.
- The owning tests.
- The regenerated digest manifests.
- `docs/campaigns/pec-hardening-2026-12/lanes/P-FMTEQ.md`.

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P-FMTEQ.md`
1. A declared validation method `formatter_equivalence` takes a formatter id and a list of paths. It runs the pinned formatter over each path's base bytes and byte-compares the result with the head bytes.
2. Fail closed when the formatter is unpinned, unavailable, or at a version different from its pin, and when a path is outside the task's write scope.
3. The pipe and inline-code refusal in `validation_command.py` is not relaxed. This is a new declared method, not a command-string escape.
4. Tests run in both directions:
   - must pass: format-only change;
   - must fail: content change, unpinned formatter, missing formatter;
   - the pipe and inline-code refusal still holds.

## PUBLISH
Run `authorize-release` as its own call, then `PR_REMEDIATE=0 make pr`. Report `CTO-STATUS: published P-FMTEQ <pr> <head>`. Do not merge.
