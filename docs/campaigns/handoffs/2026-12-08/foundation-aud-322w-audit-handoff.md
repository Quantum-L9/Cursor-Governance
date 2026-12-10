# AUD-322W audit handoff (relayed [M-87], 2026-12-08 19:38Z)

The Foundation CTO sent this to the master under [M-165].

Auditor: session_01X2K62L5EM1aWhc3b98jQs3. CTO: session_01X2K62FzELqx3Ahv8hFv8PP.
Lane spec: `Quantum-L9/Cursor-Governance:docs/campaigns/12-07-26/05-foundation-pr-audit-december-7-2026.md@a1c254493e71066f513d7442332a7e2287f016df`

The audit was read-only: no commits, pushes, PRs or merges.

## Verdicts in force

When a PR has more than one verdict, the last listed is in force.

| PR | Comment | Verdict | Head |
|---|---|---|---|
| #282 | 7505121925 | PASS | 5ef4d6b |
| #287 | 7518984760 | PASS | 2143799 |
| #294 | 7521583992 | PASS | 5953e11 |
| #295 | 7521584622 | PASS | 1a2f29e |
| #308 | 7518854929 | PASS | 8227e32 |
| #316 | 7524913658 | PASS | fc0ae28 |
| #317 | 7524914583 | PASS | d406998 |
| #319 | 7518855700 | PASS | 4118c6c |
| #320 | 7524915441 | PASS | bfbbb46 |
| #321 | 7524917133 | PASS | 2bad929 |
| #322 | 7501591184 | PASS | 97dcf5b (merged) |
| #323 | 7518856496 | PASS | bbccf24 |
| #324 | 7524916251 | PASS | 3815cd8 |
| #326 | 7524918021 | PASS | 886edc4 |
| #327 | 7524918968 | PASS | 048a735 |
| #329 | 7524919771 | PASS | cd603b1 |
| #330 | 7518857382 | PASS | 92a011f |
| #333 | 7519303973 | PASS | 4e81ab0 (5 earlier FAILs, then PASS 7509127732 at d7afb07) |
| #334 | 7518906347 | PASS | cbe4a60 |
| #335 | 7517050137 | PASS | 0277e10 (MERGED 575ed15, 2026-12-08 20:07Z) |
| #336 | 7527211409 | PASS | 9956293 (now HOLD, per operator review M-85.1) |
| #337 | 7520717071 | PASS | 320cfb6 |
| #338 | 7525945411 | PASS | fd3ed89 (supersedes FAIL 7525341608) |

Superseded earlier PASS verdicts:

| PR | Comment | Head |
|---|---|---|
| #308 | 7505122445 | 271e7d8 |
| #319 | 7505122913 | 99e293a |
| #323 | 7505123527 | dfa79a0 |
| #330 | 7505124115 | eeafd91 |
| #337 | 7519015993 | c426710 |

## Open items

- **ENGINE-F04-1 is open.** QUAL-316 is not qualified for it.
- **#335 merges first.** The train evidence is measured on L = merge(main 0203266, #335 0277e10) and T = merge(L, head). Without #335, the fallback ambiguity across the train is 3/3/5/8/8/9/9/9.
- **#328 is superseded.** It is excluded from the train.
- **#336 evidence limits:**
  - The 365/224/205 breakdown is UNKNOWN (not measured).
  - "23" is the non-dependency keys of the #337 subject.
  - The full suite was NOT RUN.
- **#338 nit.** README:110 describes only the `l9.schema/<stem>@1` form. Identities 1, 2, 8 and 9 use `l9.<stem>/global@1`.
- **`--require released`.** Stacked heads read REGISTERED (sequence gate). This was not a train criterion.
- **Moved heads.** A head that moves after a queue merge invalidates its verdict, and a new auditor re-measures it.

## Scratch harness

Root: `/tmp/claude-0/s/320789365523/scratchpad`. It is session-local and not durable (AUD-322W is archived).

| Path | Purpose |
|---|---|
| `a24/repo` | Shared clone |
| `q3/fw2.py`, `q3/fw3.py`, `q3/fw4.py` | #336 witnesses |
| `q3/k589.py` | Whole-subject recount |
| `p336/w336.py`, `p336/w337.py` | Real-history and #337 subject witnesses |
| `ff336/run.sh` | Failing-first runner |
| `train/*` | Train harness |
| `p338/g338b.py` | #338 union-key grep |

## Foundation findings from AUD-322W friction (M-95.2), folded into the W1/W2 briefs

- **F-AUD-F3:** `discover_admission_subject.py --write-subject` returns UNRESOLVED, rc 2, for a validly empty subject.
  - Owner: .github l9-projection-admission.
  - Fix: allow an explicit empty subject with a flag, or document the limitation in the skill. This is related to A50-1.
- **F-AUD-F4:** the skill tests error outside a git checkout, because RealHistory needs `.git`.
  - Fix: skip with a named reason when there is no `.git`, or document the clone requirement.

## F-M161: duplicate `id: gate-sdk` in .github semantics (M-161, from CTO-PEC)

- Where: `semantics/technology_capabilities.yaml:86` and `semantics/repository_registry.yaml:418` (origin/main, verified 2026-12-08 21:12Z). Introduced in a545115 (#254, ADR-040).
- Effect: architecture-intelligence@1 returns AMBIGUOUS_SEMANTICS, and CG's composed.json is hand-built as a workaround (CG a916a78d0). Blocker recorded in the G28 lane doc at :261 and :294.
- Fix: disambiguate at the source, in .github. No compiler workaround and no re-pin.
- Ownership: no open .github PR touches either file, so this is a new writer task that goes into the W1/W2 launch brief.
