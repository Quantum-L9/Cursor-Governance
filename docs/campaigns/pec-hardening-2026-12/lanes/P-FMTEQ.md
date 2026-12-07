# Lane P-FMTEQ — PEC declared validation method `formatter_equivalence`

Brief-Kind: builder

## EVIDENCE
The Memory CTO reported this through the master CTO, 2026-12-07 at 00:24 EST. Validation commands cannot assert "this file equals transform(base)", because intake refuses pipes and inline code (peer_execution/validation_command.py). As a result, format-only validation is impossible. CG #1582 got an AUDIT FAIL for exactly that. The Memory CTO's verification receipt is the interim binding until this lands.

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P-FMTEQ.md`
1. A declared validation method `formatter_equivalence` takes a formatter id and a list of paths. It runs the pinned formatter over each path's base bytes and byte-compares the output with the head bytes.
2. Fail closed when:
   - the formatter is unpinned;
   - the formatter is unavailable;
   - the formatter's version differs from its pin;
   - a path is outside the task's write scope.
3. The pipe and inline-code refusal in validation_command.py is not relaxed. This is a new declared method, not a command-string escape.
4. Tests run in both directions:
   - must pass: a format-only change;
   - must fail: a content change, an unpinned formatter, a missing formatter;
   - must still hold: the pipe and inline-code refusal.

## Lane decisions

Recorded by the builder; the CTO (session_01FYrDGZjJbJujMWivKHEk5R) owns any change.
